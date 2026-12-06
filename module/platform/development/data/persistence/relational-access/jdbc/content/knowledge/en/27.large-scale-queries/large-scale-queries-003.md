# Designing Stable `ORDER BY` with a Unique Pagination Key in JDBC

In the **Large-scale Queries** chapter, a Java application using JDBC often needs to return lists of orders, events, or transactions page by page. Pagination caps how many rows `PreparedStatement` and `ResultSet` must transfer back to the application, but **capping row count alone is not enough to guarantee accurate page contents**. If the SQL query does not define a deterministic order for every row, a user may see a record appear on two pages or on no page at all, even when the underlying data has not changed.

For example, an activity log screen sorts by `created_at DESC`. Multiple events can share the exact same creation timestamp. The DB is free to return events with identical `created_at` values in different orders across two executions. By appending a **unique key `id`** to `ORDER BY created_at DESC, id DESC`, the application establishes a *total order* across the result set. This is the foundation for building both `LIMIT/OFFSET` pagination and key-based pagination (*keyset/cursor pagination*).

This lesson focuses on choosing a pagination key, crafting the `ORDER BY` expression and corresponding next-page predicate, writing parameterized SQL in JDBC, checking indexes, and distinguishing **stable ordering** from a **consistent data snapshot** across requests. Examples use `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`; `LIMIT` syntax is noted for the DB families that support it and is not assumed to work verbatim across every DBMS.

## 1. Why does pagination need a total order?

Suppose an event table contains:

| `id` | `created_at` | `summary` |
| ---: | --- | --- |
| 101 | 2026-11-17 08:00:00 | Sign in |
| 102 | 2026-11-17 08:00:00 | Update profile |
| 103 | 2026-11-17 08:00:00 | Change password |
| 104 | 2026-11-17 07:59:00 | Sign out |
| 105 | 2026-11-17 07:58:00 | Sign in |

The query:

```sql
SELECT id, created_at, summary
FROM app_event
ORDER BY created_at DESC
LIMIT 2 OFFSET 0;
```

Only mandates that rows at `08:00:00` precede older rows. **It does not specify any order among `101`, `102`, and `103`.** One execution might return `101, 103`; on the next execution when fetching page 2, the DB could arrange the three tied-timestamp rows as `103, 102, 101`, causing `103` to appear again or `102` to be missed.

There is no implicit guarantee that the DB uses insertion order, primary-key order, on-disk order, or the same execution plan to break ties. Adding an index also **does not** turn `ORDER BY created_at DESC` into a contract specifying order among records with the same timestamp.

A stricter query:

```sql
SELECT id, created_at, summary
FROM app_event
ORDER BY created_at DESC, id DESC
LIMIT 2 OFFSET 0;
```

If `id` is a unique, non-`NULL` primary key, the rows follow:

```text
Page 1: (08:00:00, 103), (08:00:00, 102)
Page 2: (08:00:00, 101), (07:59:00, 104)
Page 3: (07:58:00, 105)
```

**Practical definition:** An `ORDER BY` suffices for stable pagination when its sort expressions define a **tie-free order between every pair of distinct rows in the result**. Usually appending the primary key to the end of the sort list is enough; when rows are multiplied by a `JOIN`, you need a key that is genuinely unique per **result row**, not merely the key of one table on the left.

## 2. Choosing a unique and immutable pagination key

A good pagination key generally has three properties:

1. **Unique within the result set:** no two rows remain tied after comparing every column in `ORDER BY`.
2. **Clear comparison order:** expressions have well-defined `ASC`/`DESC`, `NULL`, and collation rules.
3. **Rarely or never changes during pagination:** if a sort key is updated between two requests, rows can migrate across page boundaries.

Examples:

| Display requirement | `ORDER BY` to consider | Reason |
| --- | --- | --- |
| Newest events first | `created_at DESC, id DESC` | `id` breaks timestamp ties |
| Orders by ascending total amount | `total_amount ASC, id ASC` | Many orders share the same amount |
| Customers by name | `last_name ASC, first_name ASC, id ASC` | Names are not unique; collation rules apply |
| Log by auto-increment sequence | `sequence_id DESC` | Sufficient if `sequence_id` is unique and is the desired order |
| `GROUP BY tenant_id, status` | `COUNT(*) DESC, tenant_id ASC, status ASC` | Unique key belongs to the **grouped result**, not a source row ID |

Multi-tenant case: if `WHERE tenant_id = ?` already restricts results to one tenant and `id` is only unique **within a tenant**, `created_at, id` can still yield a total order within that scope. If a query omits the tenant filter, include the tenant identifier or a system-wide unique key.

**Note on immutability:** `created_at` should represent creation time and remain untouched by normal updates. `updated_at` is convenient for "recently modified" feeds, but allows rows to jump positions across page turns; if used, the application must accept or handle that movement.

## 3. Why is `ORDER BY id` alone not always enough?

`ORDER BY id DESC` is stable if `id` is unique, yet it may **fail the business requirement**. Users want "newest by `created_at`," not necessarily "highest ID." Sequences, data imports, concurrent writes, and ID-generation schemes can cause ID order to diverge from creation time.

The right approach puts the business criterion **first**, and appends the tie-breaker **last**:

```sql
-- Goal: display newest events.
ORDER BY created_at DESC, id DESC

-- Another goal: display by amount from lowest to highest.
ORDER BY total_amount ASC, id ASC
```

Do not assume a "unique primary key" is always a single column. A table with a composite primary key `(tenant_id, order_no)` must use a combination guaranteed unique within the **actual query scope**. If a `JOIN` with a child table produces multiple rows per `orders.id`, adding `orders.id` can still leave ties: include the child row key or aggregate/deduplicate according to the result definition.

With `DISTINCT` or `GROUP BY`, the pagination key must be values present in and distinguishing the **processed result rows**, not necessarily the source table's primary key. Databases also differ in which expressions are allowed in `ORDER BY` alongside `DISTINCT`.

## 4. `LIMIT/OFFSET`: stable order, yet pages can still drift

Position-based pagination commonly uses:

```sql
-- PostgreSQL/MySQL/SQLite and DBs supporting this syntax.
SELECT id, created_at, summary
FROM app_event
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ? OFFSET ?;
```

In JDBC, the three values for `tenant_id`, `LIMIT`, and `OFFSET` can be bound via `PreparedStatement` when the driver/DB supports parameters in those positions. **Column names and `ASC/DESC` directions are not `?` values**; if users can choose sort options, select from an application-defined allowlist of expressions.

With page size 20, `OFFSET 200000` typically forces the DB to scan or skip many rows before returning 20 rows, even with an index. Cost varies by execution plan and DB; a good index does not make deep offsets universally cheap.

More importantly, **a total order does not create a snapshot across multiple requests**. Example:

```text
T0: Data under ORDER BY id DESC: 9, 8, 7, 6, 5, 4
T1: Client fetches LIMIT 2 OFFSET 0 -> 9, 8
T2: Another transaction INSERTs id=10
T3: Client fetches LIMIT 2 OFFSET 2 -> 8, 7
                                          ^
                                      id=8 repeated
```

There is no tie in `ORDER BY`, yet inserting a new row **shifts every subsequent position**. Deleting rows or changing sort keys can also cause clients to miss or repeat data. Therefore, separate two questions:

- **Deterministic ordering:** within a specific data state, does every row have an unambiguous position?
- **Cross-request consistency:** do consecutive pages share the same data snapshot?

Adding a unique key solves the first question; the second requires an appropriate pagination strategy and consistency model.

## 5. Keyset/cursor pagination: fetching the next page via the last key tuple

Instead of "skip N rows," **keyset pagination** fetches rows positioned **after the sort keys of the previous page's last row**.

With ordering:

```sql
ORDER BY created_at DESC, id DESC
```

Suppose the last row of the current page is `(created_at = '2026-11-17 08:00:00', id = 102)`. The next page must satisfy:

```sql
WHERE created_at < ?
   OR (created_at = ? AND id < ?)
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

`<` is used because subsequent pages lie on the **smaller** side in descending order. The `=` in the second branch advances into rows with the **same timestamp but lower ID**. Using only `created_at < ?` would skip all unreturned rows sharing that timestamp.

In PostgreSQL and some DBs supporting tuple comparisons, this can be written concisely:

```sql
WHERE (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

**Do not treat tuple syntax as universally portable.** Row-value comparisons, `NULL` rules, and index utilization differ across DBs. The expanded `OR` form above is easier to explain and inspect; it may need tuning to achieve a good execution plan.

### Visualizing the boundary

```text
Sorted DESC by (created_at, id)

(08:00, 103)   -> page 1
(08:00, 102)   -> page 1, cursor=(08:00,102)
--------------------------------------------- boundary
(08:00, 101)   -> page 2
(07:59, 104)   -> page 2, cursor=(07:59,104)
--------------------------------------------- boundary
(07:58, 105)   -> page 3
```

Keyset is often more efficient than deep offsets when a suitable index exists and there are few sort columns. A row inserted **ahead of the cursor** after page 1 has been returned usually does not duplicate a row on page 2. Still, keyset **does not create a snapshot by itself**; deleted rows, modified keys, or rows inserted with older key values can still alter results across pages.

## 6. Complete JDBC example: paginating events with a composite key

Assume the table (illustrative PostgreSQL DDL):

```sql
CREATE TABLE app_event (
    id         BIGINT PRIMARY KEY,
    tenant_id  BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    summary    VARCHAR(255) NOT NULL
);

CREATE INDEX idx_app_event_page
ON app_event (tenant_id, created_at DESC, id DESC);
```

The example intentionally uses `TIMESTAMP` **without timezone** and `java.time.LocalDateTime` to illustrate tuple cursors; systems storing absolute instants should consider `TIMESTAMP WITH TIME ZONE`/`OffsetDateTime` per DB and define UTC rules. Key `id` is unique, and `created_at` and `tenant_id` are `NOT NULL`.

The following Java repository uses `DataSource`, bounds page size from 1 to 100, and fetches **one extra row** to detect whether a next page exists. SQL strings are predefined, never concatenating input into statements:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class EventPager {
    private static final String FIRST_PAGE = """
            SELECT id, created_at, summary
            FROM app_event
            WHERE tenant_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

    private static final String NEXT_PAGE = """
            SELECT id, created_at, summary
            FROM app_event
            WHERE tenant_id = ?
              AND (created_at < ?
                   OR (created_at = ? AND id < ?))
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

    public record EventRow(
            long id, LocalDateTime createdAt, String summary) {}

    // Cursor is only the technical key; HTTP tokens need API-layer protection.
    public record Cursor(LocalDateTime createdAt, long id) {}

    public record Page(
            List<EventRow> items, Optional<Cursor> nextCursor) {}

    private final DataSource dataSource;

    public EventPager(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Page fetch(long tenantId, int pageSize, Cursor after)
            throws SQLException {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be between 1 and 100");
        }
        if (after != null && after.createdAt() == null) {
            throw new IllegalArgumentException("Cursor missing createdAt");
        }

        String sql = after == null ? FIRST_PAGE : NEXT_PAGE;
        List<EventRow> items = new ArrayList<>(pageSize);
        boolean hasMore = false;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, tenantId);

            if (after == null) {
                ps.setInt(2, pageSize + 1);
            } else {
                ps.setObject(2, after.createdAt());
                ps.setObject(3, after.createdAt());
                ps.setLong(4, after.id());
                ps.setInt(5, pageSize + 1);
            }

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    if (items.size() == pageSize) {
                        hasMore = true; // Look-ahead row, not returned to client.
                        break;
                    }
                    LocalDateTime createdAt =
                            rs.getObject("created_at", LocalDateTime.class);
                    if (createdAt == null) {
                        throw new SQLException("created_at must not be NULL");
                    }
                    items.add(new EventRow(
                            rs.getLong("id"),
                            createdAt,
                            rs.getString("summary")));
                }
            }
        }

        Optional<Cursor> next = Optional.empty();
        if (hasMore) {
            EventRow last = items.get(items.size() - 1);
            next = Optional.of(new Cursor(last.createdAt(), last.id()));
        }
        return new Page(List.copyOf(items), next);
    }
}
```

The example uses **Java 16+** (`record` and text blocks); `setObject(LocalDateTime)` and `getObject(..., LocalDateTime.class)` require JDBC 4.2 mapping supported by the driver. `LIMIT ?` runs on PostgreSQL and drivers supporting that syntax; do not copy verbatim for every DB. Other DBs may require `FETCH NEXT`, `OFFSET … FETCH`, or vendor variants.

Core points:

1. **Keep the sort tuple identical** between first and subsequent pages: `created_at DESC, id DESC`.
2. **Next-page predicate matches the order:** `created_at < ? OR (created_at = ? AND id < ?)`.
3. **Bind all values:** tenant, cursor values, and page size are passed via `PreparedStatement`.
4. **Fetch one extra row:** `LIMIT pageSize + 1` checks for a next page without a full-table `COUNT(*)`.
5. **Take the cursor from the last returned row**, not the look-ahead row; taking it from the look-ahead row would accidentally skip that row on the next page.
6. **Close connections promptly:** `ResultSet` and `PreparedStatement` close before `Connection`, limiting pool checkout duration.

In production code, measure query timing and inspect `SQLException`/SQLState. If a DB/driver does not support typed conversion for `LocalDateTime`, use a verified compatible timestamp bind/read approach rather than concatenating date strings into SQL.

## 7. Choosing sort directions and expressing cursor conditions

Rule of thumb: **an element follows the cursor if it is smaller under `DESC` or larger under `ASC`**. With multiple columns, the keyset condition is left-to-right (*lexicographic*):

| `ORDER BY` | Condition for rows after cursor, non-`NULL` columns |
| --- | --- |
| `id ASC` | `id > :lastId` |
| `id DESC` | `id < :lastId` |
| `created_at DESC, id DESC` | `created_at < :lastTime OR (created_at = :lastTime AND id < :lastId)` |
| `score ASC, id ASC` | `score > :lastScore OR (score = :lastScore AND id > :lastId)` |
| `priority ASC, created_at DESC, id ASC` | `priority > :p OR (priority = :p AND (created_at < :t OR (created_at = :t AND id > :id)))` |

`:lastId` and the colon-prefixed names in the table are **illustrative placeholders**, not standard `java.sql.PreparedStatement` named parameters. In JDBC code, use `?` placeholders in the exact binding order; some frameworks provide separate named-parameter support.

Example mixing `ASC` and `DESC`:

```sql
SELECT id, priority, created_at
FROM task
WHERE priority > ?
   OR (priority = ? AND created_at < ?)
   OR (priority = ? AND created_at = ? AND id > ?)
ORDER BY priority ASC, created_at DESC, id ASC
LIMIT ?;
```

Here `priority` must be bound multiple times and `created_at` multiple times at the exact `?` positions. Each candidate row is checked by priority first, then timestamp, and finally the unique ID. **Never** use a simplified condition like `id > ?` when the actual ordering includes `priority` and `created_at`.

### Backward pagination

To find the page **preceding the first row's cursor on the current page** in descending order, invert the comparison directions and query in reverse order:

```sql
-- Non-NULL columns; cursor is the key of the FIRST row on the current page.
SELECT id, created_at, summary
FROM app_event
WHERE (created_at > ? OR (created_at = ? AND id > ?))
ORDER BY created_at ASC, id ASC
LIMIT ?;
```

After receiving the results, **reverse the list in Java** before displaying in the original `DESC` order. Test edge pages, sparse results, and concurrent inserts/deletes; do not reuse a trailing-row cursor for both directions without defining its semantics explicitly.

## 8. `NULL`, collation, and data types: subtle sources of instability

### Nullable sort columns

Comparisons like `col > ?`, `col < ?`, or `col = ?` evaluate to SQL **UNKNOWN** when an operand is `NULL`. Thus, if `created_at` can be `NULL`, the cursor patterns above will fail to cover `NULL` rows properly.

Options:

- **Prefer `NOT NULL` pagination columns** when business semantics allow.
- If `NULL` is unavoidable, specify **`NULLS FIRST`/`NULLS LAST`** explicitly (syntax varies by DB), and construct the cursor predicate to cover the `NULL` group.
- Normalize the sort key with an expression such as `CASE WHEN col IS NULL THEN ... ELSE ... END` or a well-defined generated column; ensure `ORDER BY`, cursor predicate, and index share identical semantics.

Do not arbitrarily replace `NULL` with a "very old" sentinel timestamp if that sentinel could occur as real data or if the DB/index does not handle the expression as expected.

### Strings and comparison rules

`ORDER BY last_name ASC, id ASC` only resolves ties deterministically if `id` is unique, while **character ordering can differ** across DBs, locales, collations, case-insensitivity rules, or collation versions. If a cursor carries string values, ensure cursor comparisons use the **exact same collation** as `ORDER BY`. Changing collation while older cursors remain active can shift page boundaries.

### Floating-point numbers and timestamps

- Avoid floating-point expressions prone to comparison discrepancies with `NaN`, rounding, or Java/DB type conversions; for money, typically choose `DECIMAL` and Java `BigDecimal`.
- For timestamps, align storage precision (seconds, milliseconds, microseconds) with the Java type. If serializing timestamps into cursor strings, truncating nanoseconds can break next-page conditions.
- Do not use `LocalDateTime` to represent an absolute instant without defining timezone rules. For multi-region apps, choose `Instant`/`OffsetDateTime` mappings and SQL types matching the DB.

## 9. Concurrent writes: stable ordering differs from a consistent snapshot

Even when `ORDER BY` has a unique key and uses keyset pagination, HTTP requests calling JDBC at **different times** usually do not read the same DB snapshot.

| Change during pagination | `OFFSET` | Keyset with immutable sort key |
| --- | --- | --- |
| New record inserted **before** current page | Can shift offset causing duplicates/skips | Usually avoids repeating returned rows, though new top rows may not appear in the active traversal |
| Row deleted before boundary | Offset shifts so rows can be skipped | Value boundary still works for remaining rows |
| New row inserted **after** cursor | Can shift order/positions | New row may appear on later pages; **not** a fixed snapshot |
| `created_at` or sort key modified | Can duplicate/skip | **Can still** duplicate/skip because the row moves across the cursor |
| `summary` edited without editing keys | Position stays stable, content may change | Position stays stable, content may change |

**Transaction isolation levels** must also be understood accurately. Within a single long transaction using a DB-provided snapshot, certain isolation levels/MVCC mechanisms let `SELECT` queries see consistent data. However, **you should not keep a transaction and connection open across multiple HTTP requests** just to sustain pages: that holds pool resources, puts pressure on the DB, and fails awkwardly if the user abandons the UI.

If the problem genuinely requires *a fixed list* for an entire export session, consider a snapshot/materialized result or a dedicated DB snapshot mechanism with an expiration policy. A filter like "only `created_at <= start_time`" blocks newer timestamps, yet is **insufficient** against backdated inserts or edits/deletes of older records.

For continuous feeds not requiring an absolute snapshot, keyset with an **immutable sort key** is usually a sound trade-off between performance and adequate consistency.

## 10. Indexes and performance: sorting right while staying fast

For the query in section 6:

```sql
SELECT id, created_at, summary
FROM app_event
WHERE tenant_id = ?
  AND (created_at < ?
       OR (created_at = ? AND id < ?))
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

A suitable index to start evaluating:

```sql
CREATE INDEX idx_app_event_page
ON app_event (tenant_id, created_at DESC, id DESC);
```

`tenant_id` comes first because it is filtered by equality, followed by the sort and boundary keys. This does not guarantee the optimizer chooses the index: table size, rows per tenant, timestamp distribution, selectivity, selected columns, and DB version all influence the plan.

Comparing the two strategies:

| Criterion | Offset pagination | Keyset pagination |
| --- | --- | --- |
| Jumping to an arbitrary page N | Easy to express `OFFSET (N-1)*pageSize` | Hard to jump randomly; usually steps via cursor |
| Very deep pages | May need to skip huge row counts | Can seek from key boundary using an index |
| Concurrent inserts/deletes ahead during traversal | Prone to shifting positions | Reduces some page-shift bugs, though not a snapshot |
| SQL condition | Simple | Complex with multiple columns, `NULL`, and mixed directions |
| UI fit | Lists with absolute page numbers | Feeds, "Load more," infinite scroll |

Test with `EXPLAIN`/`EXPLAIN ANALYZE` or the DB's equivalent plan tool, measuring **actual runtime**, rows scanned, sorts, memory, disk reads, and p95/p99 latency at shallow and deep offsets. Do not benchmark only a single query on a table with a few dozen rows.

`PreparedStatement.setFetchSize(...)` is a **driver fetch/transport hint**, not a substitute for `LIMIT` or cursor predicates. `Statement.setMaxRows(...)` caps returned rows at the JDBC layer, yet does not carry the same optimization semantics as SQL-level pagination limits. Neither fixes an `ORDER BY` lacking a unique key.

## 11. Designing safe cursors for real APIs

In Java, the cursor in section 6 contains `(createdAt, id)`. When exposed in an HTTP API, do not casually concatenate `created_at|id` and trust the client to send valid values back.

A cursor token typically needs to carry:

- Key values of the **last returned row** at full precision.
- Cursor format version for backward-compatible API upgrades.
- Binding context such as tenant, filters, sort mode, and traversal direction; or a digest verifying the cursor matches the active parameters.
- Expiration timestamp or snapshot version if product policy requires it.

**Token protection:** A Base64 string provides neither integrity nor confidentiality. When cursors round-trip through clients, validate fields and types, enforce tenant authorization server-side, and consider HMAC signing/AEAD (or server-side state) to detect tampering. Never treat a cursor as authorization proof. Never deserialize arbitrary Java objects received from clients.

Conceptual API protocol example:

```text
GET /events?tenant=42&size=20
-> items: [...]
-> nextCursor: "opaque-signed-token"

GET /events?tenant=42&size=20&cursor=opaque-signed-token
-> server validates token:
   - valid and not expired?
   - tenant / filters / sort match?
   - created_at / id have valid types and precision?
-> bind values via PreparedStatement, never concatenate into SQL.
```

When offering multiple sort options, use an **allowlist** to pick the complete `ORDER BY` and corresponding keyset predicate:

```java
String sql = switch (sortMode) {
    case NEWEST -> SQL_NEWEST;   // ORDER BY created_at DESC, id DESC
    case OLDEST -> SQL_OLDEST;   // ORDER BY created_at ASC, id ASC
};
// Both SQL_NEWEST and SQL_OLDEST are application SQL constants.
// Cursor values and WHERE predicates are still bound via ?.
```

This snippet illustrates an enum `sortMode` and SQL constants declared elsewhere; never inject raw strings from requests directly into `ORDER BY`. Sort directions (`ASC`/`DESC`) and column names **cannot be bound with `?` placeholders** in standard JDBC.

## 12. Regression testing and common bugs

### Test matrix

| Case | What to verify |
| --- | --- |
| Multiple rows with identical `created_at` | No duplicates or skips due to ties when data is static |
| Single row; exact page size; one more than page size | `nextCursor` appears only when more rows actually exist |
| No rows; cursor at the last page | Returns empty list or valid final page; never calls `last` on an empty list |
| Multi-tenant data | A cursor from one tenant never leaks data from another tenant |
| New row inserted at top between two requests | Compare offset vs. keyset; document differences rather than asserting a fake snapshot |
| Row deleted/edited after page 1 | Define display policy and row-movement handling |
| Nullable `created_at` (if schema allows) | Both `ORDER BY` and cursor predicate handle the `NULL` group consistently |
| High-precision date/time values | Cursor encode/decode does not silently truncate nano/microseconds |
| Duplicate customer names, different collations | Ordering and cursor predicates share the same collation |
| Upgrading driver/DB versions | `LIMIT/FETCH`, typed `getObject`, row comparison, and index plans keep working |
| Million-row table, page 1 and very deep pages | Measure scans, sorts, query latency, and pool pressure |

### Bugs to catch during code review

1. **`ORDER BY created_at DESC` without a tie-breaker:** ordering among tied timestamps is non-deterministic.
2. **`ORDER BY created_at DESC, id DESC` while the cursor stores only `created_at`:** skips rows sharing that timestamp on the next page.
3. **Using `>` for the next page of a `DESC` order:** re-reads older rows or moves in the wrong direction.
4. **Using deep `LIMIT/OFFSET` assuming an index eliminates latency:** skipping many rows can still be costly.
5. **Assuming offset + unique key yields a fixed snapshot:** concurrent writes still shift pages.
6. **Using a frequently mutated sort column without handling movement:** even keyset can duplicate or skip rows.
7. **Interpolating raw column names or `ASC/DESC` from requests into SQL:** opens SQL errors and injection risks.
8. **Confusing the look-ahead row with the last returned row:** the cursor can skip over a record.
9. **Not capping `pageSize`:** requests can hold connections long, load excessive data, and pressure the heap.
10. **Holding a transaction/connection across "Next page" clicks:** exhausts the connection pool and creates snapshot/lock overhead.

### Practice exercises

Given table `orders(id, customer_id, total_amount, created_at)`, design:

1. A query showing newest orders by `created_at DESC` using `id` as tie-breaker; build the first page and the keyset condition for the next page.
2. A query ordered by `total_amount ASC`. If two orders share the same amount, break ties with `id ASC` and write the corresponding cursor expression.
3. An index serving `WHERE customer_id = ? ORDER BY created_at DESC, id DESC`. Use `EXPLAIN` to verify the plan.
4. A test inserting 100 orders with the **same timestamp**, paginating with size 7, and verifying that under static data every ID appears **exactly once** across the entire traversal.
5. Insert/delete orders between two requests. Note what total ordering solves and what still requires a separate snapshot policy.

**Takeaway:** Correct JDBC pagination starts with an **`ORDER BY` defining a total order**: put business criteria first and append a **unique, preferably immutable** tie-breaker key. For large datasets, **keyset pagination** carrying the full key tuple of the last returned row usually beats deep `OFFSET` and avoids positional shifts on inserts. However, **stable ordering is not equivalent to a consistent snapshot across requests**; manage concurrency, data types, cursor protection, indexes, driver capabilities, and connection hold time according to real requirements.
