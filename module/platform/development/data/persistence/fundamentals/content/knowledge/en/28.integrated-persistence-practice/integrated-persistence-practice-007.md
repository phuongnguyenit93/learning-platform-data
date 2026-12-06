# Comparing Offset Pagination vs. Keyset Pagination

A Java application lets customers browse order history sorted newest-first. When the table has only 500 orders, both ways of fetching the first page are fast. A year later, the table holds tens of millions of rows, and users scrolling toward the end hit slow `OFFSET 500000` queries. While a user is browsing, a new order is inserted at the top of the list; loading the next page suddenly repeats an order already seen. The team swaps `OFFSET` for a “cursor” holding only the last ID, yet results remain wrong because the list is actually ordered by timestamp and multiple orders can share the same timestamp.

**Offset pagination** slices results into pages by skipping a number of sorted rows, typically via `LIMIT ... OFFSET ...`. **Keyset/seek pagination** fetches rows positioned **after an already-observed sort key**, using direct comparison predicates against that key. Both approaches are valid, yet they differ dramatically in cost, navigation flexibility, and behavior when data changes.

This lesson belongs to the **Integrated Persistence Practice** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners apply Java persistence design—data modeling, SQL/indexes, transactions, isolation, multi-tenant security, JDBC resource management, testing, and benchmarking—to implement both pagination APIs over **the same PostgreSQL dataset**, verify them with tests, and choose according to business needs.

**Expected outcome:** not only knowing how to write both SQL queries, but also explaining *why* latency scales differently at deep pages, *when* rows can duplicate or be skipped, *when* total page counts are needed, and *how cursors must be secured*.

## 1. Practice Model and Product Requirements

Suppose an order history API has these requirements:

1. Users may view only orders belonging to their **authenticated tenant** and authorized scope.
2. Filter by `status` and sort **newest first**, never letting orders with identical timestamps appear in nondeterministic order.
3. Return at most 50 records per request; the UI may offer **Page 1, 2, 3** buttons or **Load more** scrolling.
4. While users browse, new orders can be inserted, canceled, or change status.
5. The system must scale to large datasets without exposing secrets or customer data in cursor URLs.
6. The work must include real JDBC/PostgreSQL tests and measured benchmarks rather than guesswork.

Let us contrast two UX patterns:

| Experience | More Natural Fit | Why |
| --- | --- | --- |
| “Page 1 / 2 / 3 / … / 100” | Offset | Jumps to page N via positional arithmetic |
| “Load older orders” | Keyset | Continues right after the last row of the previous page |
| “Fetch next 50 rows after key X” | Keyset | Identifies continuation point by data key |
| “Export an entire report from one exact snapshot” | Neither alone suffices | Requires a snapshot/consistency contract and a dedicated export job |
| “Show total order/page count?” | Offset often paired with `COUNT` | `COUNT` is a separate query; it is not free |

No single “modern” technique replaces all pagination. Choose based on **product contract, stability, query cost, and key structure**.

## 2. Shared PostgreSQL Schema for Both Approaches

Illustrative table:

~~~sql
CREATE TABLE orders (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id   BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN (
                    'PENDING', 'PAID', 'SHIPPED', 'CANCELLED'
                )),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount NUMERIC(18, 2) NOT NULL
                 CHECK (total_amount >= 0)
);

-- Tailored to the demo query: tenant + status + newest to oldest.
CREATE INDEX orders_tenant_status_created_id_idx
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

The composite index starts with **equality** predicates `tenant_id` and `status`, followed by the two `ORDER BY` columns. PostgreSQL can traverse this index in near-desired order and avoid or reduce sorting depending on data size, selectivity, statistics, and the chosen query plan.

Intentional design choices:

- `id` is a unique tie-breaker, independent of whether two orders share the same `created_at`.
- `created_at` is non-NULL; tuple comparisons with NULL do not behave like a standard total order.
- `tenant_id` comes from the authenticated principal, **never arbitrarily** from a user-supplied query parameter.
- `status` is the main filter in this lesson. If the product offers an “all statuses” mode, benchmark a separate query/index; never assume an index with `status` in the middle stays optimal for every query.
- `id` does not necessarily match transaction **commit order**. Never substitute ID alone for `created_at` when the contract orders by creation time.

### Small Dataset for Visual Inspection

Assume the same tenant `501`, status `PAID`:

| id | created_at (UTC) |
| ---: | --- |
| 108 | 2026-11-22 09:00:02 |
| 107 | 2026-11-22 09:00:01 |
| 106 | 2026-11-22 09:00:01 |
| 105 | 2026-11-22 09:00:00 |
| 104 | 2026-11-22 08:59:59 |
| 103 | 2026-11-22 08:59:58 |

With `ORDER BY created_at DESC, id DESC`, the order is **108, 107, 106, 105, 104, 103**. If you only sort by `created_at DESC`, the relative order of 107 and 106 is **underspecified** and can change across plans, indexes, or executions.

## 3. Total Order: A Prerequisite Before Paginating

Pagination requires more than `LIMIT`; it needs a **stable, comparable order**.

~~~sql
-- INSUFFICIENT when multiple rows share created_at.
SELECT id, created_at
FROM orders
WHERE tenant_id = 501 AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 3;

-- Includes a unique tie-breaker.
SELECT id, created_at
FROM orders
WHERE tenant_id = 501 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 3;
~~~

A **total order** over the result scope clarifies which row precedes another for every pair. Adding a unique `id` to `ORDER BY` prevents tied timestamps from shifting unpredictably. Even so:

1. Ordering is evaluated **at query time**, not frozen across multiple requests.
2. If the sort column is updated, a row's position can move between pages.
3. If filtering on a mutable status, rows can enter or leave the result set.
4. String collations, `NULLS FIRST/LAST`, and tie-breakers must be carefully defined when using other keys.

In this lesson, we treat `created_at` as **immutable** once written. If an application allows editing creation timestamps, adjust pagination guarantees and add dedicated tests for moving rows.

## 4. Offset Pagination: How Many Rows to Skip?

SQL:

~~~sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :pageSize
OFFSET :offset;
~~~

With page size `3`, 1-indexed pages:

\[
\text{offset}=(\text{pageNumber}-1)\times\text{pageSize}
\]

Using the six-row dataset above:

~~~text
Page 1: LIMIT 3 OFFSET 0  -> 108, 107, 106
Page 2: LIMIT 3 OFFSET 3  -> 105, 104, 103
Page 3: LIMIT 3 OFFSET 6  -> no rows left
~~~

### Pros

- Simple syntax, intuitive, broadly supported across databases and ORMs.
- Jumps straight to page N without fetching earlier pages.
- Fits admin tables requiring page numbers and arbitrary page jumping.
- Pairs naturally with `COUNT(*)` for total items/pages, at measurable cost.

### Cons

- To reach a deep page, the engine typically has to scan or discard **many preceding rows**. `OFFSET 500000 LIMIT 50` does not process only 50 rows.
- When rows are inserted or deleted before the current position, **a fixed offset no longer points to the same logical spot**.
- Running `COUNT` on large tables or complex filters can add substantial independent overhead.
- Unchecked page numbers can overflow integer/offset limits in API calculations.

Cost is commonly described roughly as `O(offset + limit)` for ordered index scans, though that is not a theorem for every plan. Depending on selectivity, sorting, heap fetches, index-only scans, parallelism, and cache warmth, PostgreSQL may pick other plans. **Always inspect actual `EXPLAIN` output**.

## 5. Practicing Offset: Two Pages and `COUNT`

A typical query pair for a “Page N” API:

~~~sql
-- Page 2, page size 3.
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = 501 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 3 OFFSET 3;

-- Total rows matching the same filter.
SELECT COUNT(*) AS total_rows
FROM orders
WHERE tenant_id = 501 AND status = 'PAID';
~~~

With 6 rows, `total_rows=6` and page count is `CEIL(6 / 3.0) = 2`. If the product needs exact totals, accept that the list `SELECT` and `COUNT` are **two separate queries** that can observe **different snapshots** under `READ COMMITTED` when concurrent writes occur.

Never compute `totalPages` using an estimate from `pg_class.reltuples` and present it as a verified exact count. Approximate statistics can work for UI hints or planning when error margins are acceptable, provided they are clearly labeled as estimates.

### Validating Inputs Before Touching JDBC

~~~java
static long calculateOffset(int pageNumber, int pageSize) {
    if (pageNumber < 1 || pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid page/size");
    }
    // Use long to avoid int multiplication overflow.
    return (long) (pageNumber - 1) * pageSize;
}
~~~

If the driver or DB constrains offset types, enforce bounds within the supported range. Never accept a negative or huge `int pageNumber` and build SQL or allocate lists before validating.

## 6. Offset Pagination Under Concurrent `INSERT` and `DELETE`

This problem is independent of query speed.

Initially:

~~~text
Descending order:
108 107 106 | 105 104 103
Page 1 = 108 107 106
~~~

Before Page 2 is requested, a new order `109` is inserted **at the front**:

~~~text
109 108 107 | 106 105 104 | 103
Page 2 with OFFSET 3 = 106 105 104
                       ^^^
106 already appeared on Page 1 -> duplicate record.
~~~

If instead order `108` at the front is deleted:

~~~text
107 106 105 | 104 103
Page 2 with OFFSET 3 = 104 103
Order 105 never appeared on Page 1 and is skipped.
~~~

An `ORDER BY` with a unique secondary key **does not prevent positional shifting** caused by inserts or deletes. It only resolves tie-breaking when two rows share the same primary sort key.

### Does “Pinning One Snapshot” Help?

You can achieve greater consistency across pages by reading within **the same snapshot transaction** using an isolation level like PostgreSQL `REPEATABLE READ`. However, a UI issuing dozens of HTTP requests over several minutes **should not hold a database transaction open while a user scrolls**, because doing so ties up connections, pins old snapshots, and interferes with vacuuming and resource cleanup. Moreover, load balancers may route subsequent requests to different workers.

When the requirement is exporting an exact dataset at a point in time, a **dedicated export job with a snapshot/anchor or materialized ID set** fits far better than paging offset endpoints over HTTP.

## 7. Keyset Pagination: Starting from the Last Key of the Previous Page

Instead of “skip 3 rows,” keyset says: “give me rows whose sort key **comes after** the last row already seen.”

First page:

~~~sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

Next page using the last key from the previous page, e.g. `(2026-11-22 09:00:01+00, 106)` at the end of Page 1:

~~~sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (created_at, id) < (:cursorCreatedAt, :cursorId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

With `created_at DESC, id DESC`, rows **coming after** have strictly smaller tuples left-to-right. PostgreSQL supports row-value comparisons for B-tree-comparable types; the condition above is logically equivalent to:

~~~sql
AND (
    created_at < :cursorCreatedAt
    OR (
        created_at = :cursorCreatedAt
        AND id < :cursorId
    )
)
~~~

In SQL with repeated named placeholders, frameworks must bind every position properly; plain JDBC uses positional `?`. The row-value syntax in the first query suits PostgreSQL and is not universally portable across all SQL/NoSQL engines.

## 8. Practicing Keyset with the Sample Dataset

Page 1 with size 3:

~~~text
Rows:
  (09:00:02, 108)
  (09:00:01, 107)
  (09:00:01, 106)  <- last key

nextCursor = (created_at=09:00:01, id=106)
~~~

Page 2:

~~~sql
-- Literal values for readability; production uses bind parameters.
SELECT id, created_at
FROM orders
WHERE tenant_id = 501
  AND status = 'PAID'
  AND (created_at, id) <
      (TIMESTAMPTZ '2026-11-22 09:00:01+00', 106)
ORDER BY created_at DESC, id DESC
LIMIT 3;
~~~

Result: `105, 104, 103`. If a new order 109 is inserted at the front in the meantime, “less than key 106” still resumes from the exact logical spot in the list **at query time**; it does not repeat 106 just because a new row appeared above it.

~~~mermaid
flowchart TD
    A[Page 1: 108, 107, 106] --> B[Keep last key: time of 106, id 106]
    B --> C[Next page: WHERE tuple < lastKey]
    C --> D[105, 104, 103]
    E[Insert 109 at front] -. Does not shift key 106 .-> C
~~~

**Crucial condition:** the sort keys and filters must keep the same meaning as when the cursor was created. If `status` or `created_at` mutates, keyset does not automatically guarantee visiting every record once across a user session.

## 9. Keysets, Tie-Breakers, and Sort Directions

Rules:

| `ORDER BY` | “Next page after cursor” Condition |
| --- | --- |
| `created_at DESC, id DESC` | `(created_at, id) < (cursorTime, cursorId)` |
| `created_at ASC, id ASC` | `(created_at, id) > (cursorTime, cursorId)` |
| `score DESC, id DESC` | `(score, id) < (cursorScore, cursorId)` |
| `name ASC, id ASC` | Must match collation, `NULL` semantics, and corresponding index |
| `priority DESC, created_at ASC, id ASC` | Mixed directions **cannot** use a single uniform tuple comparison |

For mixed directions, such as `priority DESC, created_at ASC, id ASC`, write the predicate in **per-column lexicographical form**:

~~~sql
AND (
    priority < :priority
    OR (
        priority = :priority
        AND created_at > :createdAt
    )
    OR (
        priority = :priority
        AND created_at = :createdAt
        AND id > :id
    )
)
~~~

Adding a unique `id` is essential whenever `created_at` or `priority` can repeat. **Never write `WHERE id < lastId` alone** when ordering by `created_at DESC, id DESC`, because IDs might not align monotonically with timestamps and can vary with different ID generators.

### `NULL`s in Sort Keys

Row comparisons containing `NULL` can evaluate to `UNKNOWN`, silently dropping rows from results. Options:

1. Design seek keys as **`NOT NULL`**.
2. Define explicit `NULLS FIRST/LAST`, normalized sort expressions, and matching seek predicates.
3. Maintain a clear computed sort key with an appropriate index; test both `NULL` and non-`NULL` values.

Never use `COALESCE(created_at, '1970-01-01')` casually: sentinel timestamps can collide with real data or alter business semantics.

## 10. Java/JDBC: Offset API with Bounded Page Size

Example plain-JDBC adapter using `DataSource`. The snippet assumes the `orders` table from section 2 and a `tenantId` already authenticated at the use-case layer:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

record OrderRow(
        long id, Instant createdAt, String status, BigDecimal totalAmount) {}

public final class OffsetOrderReader {
    private final DataSource dataSource;

    public OffsetOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderRow> findPage(
            long authenticatedTenantId,
            String allowedStatus,
            int pageNumber,
            int pageSize) throws SQLException {
        if (authenticatedTenantId <= 0 ||
                pageNumber < 1 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid input");
        }
        if (!List.of("PENDING", "PAID", "SHIPPED", "CANCELLED")
                .contains(allowedStatus)) {
            throw new IllegalArgumentException("Invalid status");
        }
        long offset = (long) (pageNumber - 1) * pageSize;

        String sql = """
            SELECT id, created_at, status, total_amount
            FROM orders
            WHERE tenant_id = ? AND status = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?
            """;

        List<OrderRow> rows = new ArrayList<>(pageSize);
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, authenticatedTenantId);
            ps.setString(2, allowedStatus);
            ps.setInt(3, pageSize);
            ps.setLong(4, offset);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    rows.add(new OrderRow(
                            rs.getLong("id"),
                            rs.getObject(
                                    "created_at", OffsetDateTime.class)
                                    .toInstant(),
                            rs.getString("status"),
                            rs.getBigDecimal("total_amount")));
                }
            }
        }
        return List.copyOf(rows);
    }
}
~~~

Points to keep in mind:

- `OFFSET`/`LIMIT` are **numeric bound parameters**, never string-concatenated from requests. `ORDER BY` must likewise be fixed or selected from an **allowlist**; SQL parameters cannot represent arbitrary column names.
- `getObject(..., OffsetDateTime.class)` requires a JDBC driver supporting PostgreSQL `TIMESTAMPTZ` mapping. Verify against your actual driver version.
- `DataSource` manages the connection pool; the adapter closes `ResultSet`/statement/connection via `try-with-resources`. Never hold connections open while clients scroll between pages.
- `pageSize` is tightly bounded to prevent accidentally fetching millions of rows and exhausting JVM heap.
- Tenant permission must not come from a user-editable URL parameter. For customer-scoped queries, **also include `customer_id`** or the approved policy rather than assuming tenant scope alone suffices for all users.

**Limitation:** `List<OrderRow>` returns rows without `totalPages`. If the UI needs totals, run `COUNT(*)` separately and measure its cost; never infer totals from whether the current list equals `pageSize` rows.

## 11. Java/JDBC: A Complete Keyset API for “Load More”

A keyset response usually returns `items` and `nextCursor`. We separate:

- `SeekKey`: the sort-key pair of the last served row.
- `SeekPage`: the item list and continuation indicator.
- `CursorCodec`: encoding/signing and verifying cursors at the HTTP boundary (covered next).

The adapter below takes a **validated typed cursor object**; it does not directly parse untrusted strings:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

record SeekKey(Instant createdAt, long id) {}
record OrderItem(
        long id, Instant createdAt, String status, BigDecimal totalAmount) {}
record SeekPage(List<OrderItem> items, SeekKey nextKey) {}

public final class KeysetOrderReader {
    private final DataSource dataSource;

    public KeysetOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public SeekPage readAfter(
            long tenantId, String status, SeekKey after, int size)
            throws SQLException {
        if (tenantId <= 0 || size < 1 || size > 100 ||
                !List.of("PENDING", "PAID", "SHIPPED", "CANCELLED")
                        .contains(status)) {
            throw new IllegalArgumentException("Invalid scope/size");
        }
        if (after != null &&
                (after.createdAt() == null || after.id() <= 0)) {
            throw new IllegalArgumentException("Invalid cursor key");
        }

        // Two fixed SQL statements keep both cases clear to the optimizer;
        // avoid generic OR (? IS NULL) predicates.
        final String firstSql = """
            SELECT id, created_at, status, total_amount
            FROM orders
            WHERE tenant_id = ? AND status = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;
        final String nextSql = """
            SELECT id, created_at, status, total_amount
            FROM orders
            WHERE tenant_id = ? AND status = ?
              AND (created_at, id) < (?, ?)
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        List<OrderItem> fetched = new ArrayList<>(size + 1);
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     after == null ? firstSql : nextSql)) {
            ps.setLong(1, tenantId);
            ps.setString(2, status);
            if (after == null) {
                ps.setInt(3, size + 1);
            } else {
                ps.setObject(3, OffsetDateTime.ofInstant(
                        after.createdAt(), ZoneOffset.UTC));
                ps.setLong(4, after.id());
                ps.setInt(5, size + 1);
            }

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    fetched.add(new OrderItem(
                            rs.getLong("id"),
                            rs.getObject(
                                    "created_at", OffsetDateTime.class)
                                    .toInstant(),
                            rs.getString("status"),
                            rs.getBigDecimal("total_amount")));
                }
            }
        }

        boolean hasMore = fetched.size() > size;
        List<OrderItem> visible = List.copyOf(
                fetched.subList(0, Math.min(size, fetched.size())));
        SeekKey next = null;
        if (hasMore) {
            OrderItem lastVisible = visible.get(visible.size() - 1);
            next = new SeekKey(lastVisible.createdAt(), lastVisible.id());
        }
        return new SeekPage(visible, next);
    }
}
~~~

### Why Fetch `size + 1`?

Fetching only `size` rows cannot tell whether another page exists. Fetching **one extra probe row** determines `hasMore` without running `COUNT`. For size 3, the query fetches up to 4 rows; the API returns 3 rows, and `nextCursor` points to **the third visible row**, not the fourth probe row. Using the fourth row's key as the cursor would **skip the fourth row** on the next request.

On the last page, when the query returns at most `size` rows, `nextKey=null`. That only means **at query time, no further rows matched the same condition**; if data changes later, more rows may exist.

### A Characteristic to Measure

The query returns at most `size + 1` rows, yet that does not mean the DB always touches only that many rows; index visibility, heap fetches, filters, and plans still matter. For cursors deep in the dataset, an index lets PostgreSQL **seek near the continuation point** rather than scanning through all rows of preceding pages.

## 12. API Design: Page Numbers and Opaque Cursors

Two illustrative HTTP contracts:

~~~http
GET /api/orders?status=PAID&page=12&size=25

GET /api/orders?status=PAID&size=25&after=eyJ2IjoxLC4uLn0.signature
~~~

Offset response example:

~~~json
{
  "items": [{"id": 1001}, {"id": 1000}],
  "page": 12,
  "size": 25,
  "totalItems": 1000000,
  "totalPages": 40000
}
~~~

Keyset response example:

~~~json
{
  "items": [{"id": 1001}, {"id": 1000}],
  "nextCursor": "opaque-signed-token",
  "hasMore": true
}
~~~

The JSON payloads are illustrative contracts; `totalItems` and `totalPages` in offset responses should appear only when the API **actually computed them or pulled a clearly labeled estimate**. Numbers like `1000000` and `40000` are unrelated to the tiny dataset in section 2.

In keyset pagination, never return a bare `id=1000` as a cursor when sorting by both `created_at` and `id`. The cursor must carry **the full sort key**, contract version, and filter scope.

### What Should Be Encoded in the Cursor?

~~~json
{
  "v": 1,
  "sort": "created_at_desc_id_desc",
  "tenantId": 501,
  "status": "PAID",
  "limit": 25,
  "lastCreatedAt": "2026-11-22T09:00:01Z",
  "lastId": 106,
  "expiresAtEpochSeconds": 1795400000
}
~~~

The timestamp and expiry values here only illustrate structure, **not a valid signed token**. In production, encode fields canonically and **sign for integrity**; never treat raw client JSON as trusted input.

## 13. Cursor Security: Enforcing Scope and Preventing Tampering

A cursor is **client-returned data**, even when issued by the server. Design it as a scoped capability/continuation token, never an arbitrary SQL fragment.

Risks:

| Risk | Example | Control |
| --- | --- | --- |
| Client switches tenant | Changes `tenantId=501` to `502` | Compare cursor scope with authenticated principal, always bind `WHERE tenant` |
| Client switches filter | Page 1 `PAID`, Page 2 `SHIPPED` | Sign and verify filter/sort |
| Client inflates `pageSize` | Size 25 changed to 100000 | Bound and sign size |
| Tampered cursor | Injects arbitrary timestamp/ID | HMAC/AEAD and input validation |
| Overly long-lived token | Reused after schema/sort change | Version, expiry, key rotation |
| Sensitive data in token | Putting customer name, raw SQL, or JWT in JSON | Store minimal metadata only; encrypt if confidentiality needed |
| Token leaked in URL logs | Query params logged at proxies | Redact queries, omit PII, consider appropriate transport |

**Base64URL is encoding, not encryption or a signature**. A plain Base64 token can be read and forged unless integrity-authenticated. HMAC-SHA256 with a secret-manager key is a common integrity choice; AEAD helps if token contents must also stay **confidential**, not merely tamper-proof.

Upon receiving a token:

1. Parse per defined format, enforcing a max length to reject oversized payloads early.
2. Verify signature in constant time before trusting any payload field.
3. Validate version, expiry, sort/filter/page size, and tenant scope against the **server-authenticated principal**.
4. Validate timestamp/ID formats and bounds before passing to JDBC.
5. Even with a valid cursor, still enforce use-case authorization and `WHERE tenant_id=?`.
6. Return an invalid/expired cursor error per API contract without exposing stack traces or signing keys.

A tampered cursor must never cause arbitrary SQL generation. **Never take `ORDER BY` directly from a token string and concatenate it into SQL**; select from a server-side allowlist.

## 14. Going Back to the Previous Page with Keyset

Offset moves backward via `pageNumber - 1`. With keyset, to fetch the page **preceding** the current page, capture the **first key** of the current page and reverse both predicate and sort order to fetch immediately preceding rows:

~~~sql
-- Main list sorts DESC, while fetching the previous page
-- walks ASC from the current page's first key.
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (created_at, id) > (:firstCreatedAt, :firstId)
ORDER BY created_at ASC, id ASC
LIMIT :pageSize;
~~~

Rows returned by this query arrive in **ASC** order, so the application must **reverse the fetched list** before displaying it in the main `DESC` order.

For example, if the current page shows `105, 104, 103` (`firstKey=(time105, 105)`), querying “greater-than `firstKey`” sorted `ASC` returns `106, 107, 108`; reversing produces **`108, 107, 106`**, the exact previous page.

### Details Not to Overlook

- To check if another previous page exists, fetch `size + 1` in the reverse query and drop the extra probe row on the right end before reversing, mirroring forward logic carefully.
- `prevCursor` must use the **first key of the returned page**, not mistakenly `lastKey` of the current page.
- If rows are inserted or deleted while browsing, “previous page” is still a fresh read, not guaranteed byte-for-byte identical to what the user saw earlier.
- If the UI needs exact replay of previously visited pages, keep a **history of cursors** on the client or store a TTL-bounded server result snapshot. That is a different contract from stateless keyset pagination.
- Never claim keyset supports “jumping directly to page 10,000” naturally; deep jumps require seek anchors or auxiliary indexes.

## 15. Indexes for Offset and Keyset: More Than SQL Syntax

For the query:

~~~sql
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
~~~

Suggested index:

~~~sql
CREATE INDEX orders_tenant_status_created_id_idx
ON orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
~~~

### Why Column Order Matters

- `tenant_id` and `status` are filtered by equality, narrowing the key range per tenant/status when the planner picks the index.
- `created_at DESC, id DESC` matches the exact page ordering and also serves the seek predicate.
- Swapping column order or indexing `created_at` alone can force extra sorting or broader scans depending on statistics.
- B-tree indexes support backward scans where appropriate; you do not always need two separate indexes for `ASC` and `DESC` when all sort directions flip uniformly.

### Watch Out for Optional Filters

If the product allows omitting `status`, the query:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

may **not** get ideal ordering from `(tenant_id, status, created_at DESC, id DESC)`, because rows are grouped by `status` before sorting by `created_at`. You may need another index:

~~~sql
CREATE INDEX orders_tenant_created_id_idx
ON orders (tenant_id, created_at DESC, id DESC);
~~~

**Never add indexes indefinitely for every filter.** Each index increases storage, write I/O, and vacuum/maintenance overhead. Measure real queries, read/write ratios, and business-critical paths before deciding the index set.

### Are Covering Indexes Always Faster?

An index with `INCLUDE(status, total_amount)` or other projected columns can enable `Index Only Scan` when MVCC visibility permits, yet adding too many columns bloats the index and increases write amplification. `Index Only Scan` still touches the heap when the visibility map is incomplete; always check `Heap Fetches` and `BUFFERS` in `EXPLAIN`.

## 16. Reading `EXPLAIN` to Explain Why Deep Pages Slow Down

Two illustrative benchmark queries:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = 501 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 500000;

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = 501 AND status = 'PAID'
  AND (created_at, id) <
      (TIMESTAMPTZ '2026-11-22 09:00:01+00', 106)
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

**Never compare arbitrary cursor positions**: the keyset query must start near the exact deep-offset position to benchmark the same logical page. On large datasets, first look up the row key at the deep offset position **in your test environment**, then pass that exact key as the starting point for keyset; do not charge the cost of “finding the cursor” to every keyset next-page call when a normal API already received the cursor from the previous page.

Plan signals to inspect:

| Signal | What to Observe |
| --- | --- |
| `Index Scan`/`Index Only Scan`/`Seq Scan` | Which access path did the planner choose? |
| `actual rows` and `loops` | How many actual rows did each node process? |
| `Buffers: shared hit/read` | Buffer/cache touches—not equivalent to physical disk I/O |
| `Heap Fetches` | Does an index-only scan still access the heap heavily? |
| `Sort Method` and temp I/O | Is there an expensive sort or disk spill? |
| `Execution Time` | Server-side execution time, excluding network/JDBC/JSON overhead |
| `rows removed by filter` | Did the index narrow the range effectively? |

With a suitable index on large data, deep offset scans **must step past many entries before returning the page**, whereas keyset seeks near the cursor boundary. Yet actual timings depend on caching, data skew, query plans, filters, database versions, and indexing. A benchmark with only 100 rows rarely shows a meaningful difference.

**`EXPLAIN ANALYZE` actually executes the SQL statement.** The examples above are `SELECT`s, whereas `EXPLAIN ANALYZE UPDATE/DELETE` mutates data, acquires locks, and triggers side effects. Never run DML analyze in production outside controlled procedures.

## 17. Fair Benchmarking: Measuring Latency, Throughput, and Stability

A trustworthy benchmark covers at least three dimensions:

1. **Performance:** p50/p95/p99 latency, server execution time, buffer touches, rows read, CPU/I/O, pool wait.
2. **Correctness:** are rows duplicated or skipped across pages under a controlled timeline; do all eligible rows appear as expected?
3. **UX capability:** arbitrary page jumping, total pages, expired cursor handling, and back navigation under mutations.

Benchmark design:

| Experiment | Offset | Keyset | What to Compare |
| --- | --- | --- | --- |
| First page, size 50 | `OFFSET 0` | No cursor | Often comparable with a good index |
| Middle page, size 50 | `OFFSET 5000` | Seek from key prior to page | Buffers, runtime |
| Deep page, size 50 | `OFFSET 500000` | Seek from key prior to page | Cost of skipping vs. seeking |
| Insert at front after Page 1 | Page 2 with fixed offset | Page 2 with last key | Duplicates/skips |
| Delete at front after Page 1 | Page 2 with fixed offset | Page 2 with last key | Duplicates/skips |
| Update sort key/filter | New page | Seek page | Both can experience changes |

Use real data or a generator matching production distribution: large vs. small tenants, timestamp tie density, status ratios, old vs. new rows, index statistics, read/write mix, and network hops. Test cold vs. warm cache where relevant. Warm up properly and repeat runs instead of cherry-picking the single fastest `EXPLAIN`.

Never benchmark by chaining 500,000 “next cursor” calls and comparing against one deep offset query if your target is the cost of **one next-page request**. Conversely, if the real UX must jump straight to page 10,000 from page 1, include **the cost of locating the seek point**; keyset does not give arbitrary page jumps for free.

## 18. Keyset Does Not Automatically Provide Cross-Request Snapshots

Keyset handles “resume after last key” well when **insertions/deletions occur ahead of the cursor**, yet it does not freeze the entire list.

Cases to distinguish:

| Change After Viewing Page 1 | What Can Happen with Offset? | What Can Happen with Keyset? |
| --- | --- | --- |
| `INSERT` with key newer than all Page 1 rows | Page 2 easily repeats Page 1's last row | Next page avoids repeating by seeking from last key seen |
| `DELETE` of a row before current position | Page 2 can skip an unseen row | Seek predicate continues cleanly over remaining keys |
| `INSERT` with key **older** than last key | May appear on later pages | **May also** appear on later pages |
| `UPDATE` sort key of an already-seen row past the cursor | Can repeat on a later page | **Can also repeat** on a later page |
| `UPDATE` sort key of an unseen row ahead of the cursor | Can be skipped or shift pages | **Can be skipped** |
| `UPDATE status` moving a row into/out of the filter | Changes result set | **Also changes result set** |
| `DELETE` of a row after the cursor | Row disappears | Row disappears |

For example, row `id=99` appeared on Page 1 with `created_at=09:00:10`, and an admin later edits `created_at` to `08:50:00` (less than the active cursor). The next request with `WHERE created_at < cursorTime` can return row 99 again. That is why keyset feeds normally choose **immutable sort keys**.

### Consistent Snapshots Are a Separate Requirement

If the business needs **the exact dataset at one point in time**, consider:

- **An export job** running in an appropriate snapshot transaction streaming to a file with resource/timeout limits.
- **A materialized snapshot of IDs** with explicit TTL, job status, and access control.
- **A business snapshot/version fence**, e.g., reading only records up to a committed version/cutoff if all writers obey it.
- Dedicated database/CDC snapshot mechanisms when large-scale consistent point-in-time reconstruction is truly needed.

Holding a PostgreSQL `REPEATABLE READ` transaction open across dozens of HTTP requests is an operational hazard: long snapshots retain dead MVCC row versions, hold connections, and hinder vacuuming. Never pick that approach just to make an infinite-scroll UI “repeat less.”

## 19. High-Water Mark/Anchor: Bounding New Rows, Not Solving All Mutations

A complementary technique for keyset feeds is saving the **initial highest key** at session start and attaching it to subsequent pages:

~~~sql
-- Example anchor=(anchorCreatedAt, anchorId)
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (created_at, id) <= (:anchorCreatedAt, :anchorId)
  AND (created_at, id) <  (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

Meaning: rows inserted **after starting** with keys greater than the anchor do not enter later pages. The cursor must store both `anchorKey` and `lastKey`—never conflate the two concepts.

**Explicit limitations:**

1. If the application permits `INSERT`s with backdated `created_at` values, a new row **can still fall below the anchor** and appear on later pages.
2. PostgreSQL `DEFAULT CURRENT_TIMESTAMP` uses transaction start time in many cases; a transaction started before the anchor that commits afterward can produce a row with a smaller timestamp than the anchor. Monotonic creation timestamps **do not equate** to commit order.
3. Anchors do not block `UPDATE`/`DELETE`, preserve `status` filters, or restore deleted rows.
4. Anchors using auto-increment IDs do not enforce commit order either. Sequences/identities allocate IDs before commit, and transactions can roll back.
5. If the API lets users change filters freely, an anchor from an earlier filter is no longer valid.

Describe this as **bounding newly inserted rows at the top of the list**, not as a durable snapshot or “exactly-once traversal.” If the contract requires every row at an exact instant, use a real snapshot mechanism.

## 20. Pagination Across Replicas, Caches, and Distributed Systems

Suppose Page 1 reads from the primary, while Page 2 routes to a read replica lagging 5 seconds behind:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary PostgreSQL
    participant R as Read replica
    C->>P: Page 1, get lastKey K
    P-->>C: Items + cursor K
    C->>R: Page 2 with cursor K
    Note over R: Replica may be missing some commits
    R-->>C: Data from an older state
~~~

Reading across different data versions introduces further consistency issues:

- The replica has not yet received `INSERT`/`UPDATE`s already committed on the primary.
- A row visible on Page 1 may be absent or in a different state on the replica.
- With mutable `status` filters, Page 1 and Page 2 may reflect different replication progress.
- Never infer from `cursor K` that a replica has replayed up to the transaction that produced `K`.

Options:

| Read Contract | Approach |
| --- | --- |
| Feed accepts eventual consistency | Allow visible shifts and document semantics clearly |
| Read-your-writes required | Route to primary or wait until replica passes required replay LSN/watermark |
| Fixed read snapshot required | Materialized snapshot/job or dedicated snapshot mechanism |
| Page-level caching | Cache keys must include principal/tenant, filter, sort, cursor/version, and invalidation policy |

Never key caches solely by `page=2`, as that leaks and mixes results across tenants, filters, permissions, and timelines. If a cache stores results filtered by PostgreSQL RLS, **cache hits bypass RLS**; enforce authorization in the application before serving cached pages.

### Sharding and Multiple Databases

If orders are sharded, a globally ordered query requires **merging sorted streams** or using a globally comparable sort key. A cursor containing only Shard A's `id` cannot express read progress on Shard B. You may need multi-shard cursors, watermarks, and merge policies, or an external search/indexed read model.

Keyset pagination **does not create cross-database snapshots or transactions** when multiple independent databases are involved.

## 21. Integration Testing: Offset Duplicates/Skips vs. Keyset Continuation

A good test does not depend on random timing. Deliberately run `INSERT`/`DELETE` steps **between two API calls** using controlled data.

The example below uses **JUnit 5, Testcontainers PostgreSQL, and JDBC**. To be self-contained, the test creates a table with the required columns. In real projects, **never replace production migrations with ad-hoc DDL in tests**; run versioned migrations before testing the real repository.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class OrderPaginationIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    Connection connect() throws SQLException {
        return DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
    }

    @BeforeEach
    void seed() throws SQLException {
        try (Connection c = connect();
             Statement s = c.createStatement()) {
            s.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    tenant_id BIGINT NOT NULL,
                    customer_id BIGINT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL,
                    total_amount NUMERIC(18,2) NOT NULL
                )
                """);
            s.execute("""
                CREATE INDEX IF NOT EXISTS
                orders_tenant_status_created_id_idx
                ON orders (tenant_id, status, created_at DESC, id DESC)
                """);
            s.execute("DELETE FROM orders");
            s.execute("""
                INSERT INTO orders
                  (id, tenant_id, customer_id, status, created_at, total_amount)
                  OVERRIDING SYSTEM VALUE VALUES
                  (108,501,1,'PAID','2026-11-22 09:00:02+00',10.00),
                  (107,501,1,'PAID','2026-11-22 09:00:01+00',10.00),
                  (106,501,1,'PAID','2026-11-22 09:00:01+00',10.00),
                  (105,501,1,'PAID','2026-11-22 09:00:00+00',10.00),
                  (104,501,1,'PAID','2026-11-22 08:59:59+00',10.00),
                  (103,501,1,'PAID','2026-11-22 08:59:58+00',10.00)
                """);
        }
    }

    List<Long> offset(int skip, int limit) throws SQLException {
        try (Connection c = connect();
             PreparedStatement ps = c.prepareStatement("""
                SELECT id FROM orders
                WHERE tenant_id=501 AND status='PAID'
                ORDER BY created_at DESC, id DESC
                LIMIT ? OFFSET ?
                """)) {
            ps.setInt(1, limit);
            ps.setInt(2, skip);
            List<Long> found = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) found.add(rs.getLong(1));
            }
            return found;
        }
    }

    List<Long> after(
            OffsetDateTime createdAt, long id, int limit)
            throws SQLException {
        try (Connection c = connect();
             PreparedStatement ps = c.prepareStatement("""
                SELECT id FROM orders
                WHERE tenant_id=501 AND status='PAID'
                  AND (created_at, id) < (?, ?)
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """)) {
            ps.setObject(1, createdAt);
            ps.setLong(2, id);
            ps.setInt(3, limit);
            List<Long> found = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) found.add(rs.getLong(1));
            }
            return found;
        }
    }

    @Test
    void insertAtFrontShiftsOffsetButNotSeekPosition()
            throws SQLException {
        assertEquals(List.of(108L, 107L, 106L), offset(0, 3));

        try (Connection c = connect();
             Statement s = c.createStatement()) {
            s.execute("""
                INSERT INTO orders
                  (id,tenant_id,customer_id,status,created_at,total_amount)
                  OVERRIDING SYSTEM VALUE
                VALUES (109,501,1,'PAID',
                        '2026-11-22 09:00:03+00',10.00)
                """);
        }

        // Order 106 appeared on Page 1 and now repeats on Page 2 under offset.
        assertEquals(List.of(106L,105L,104L), offset(3, 3));
        // Keyset resumes cleanly after order 106's key.
        assertEquals(List.of(105L,104L,103L),
                after(OffsetDateTime.parse(
                        "2026-11-22T09:00:01Z"),106L,3));
    }

    @Test
    void deleteAtFrontShiftsOffsetAndSkipsUnseenOrder()
            throws SQLException {
        assertEquals(List.of(108L,107L,106L), offset(0,3));
        try (Connection c = connect();
             Statement s = c.createStatement()) {
            s.executeUpdate("DELETE FROM orders WHERE id=108");
        }
        // Unseen order 105 is skipped by OFFSET 3.
        assertEquals(List.of(104L,103L), offset(3,3));
        assertEquals(List.of(105L,104L,103L),
                after(OffsetDateTime.parse(
                        "2026-11-22T09:00:01Z"),106L,3));
    }

    @Test
    void sameTimestampNeedsUniqueTieBreaker() throws SQLException {
        assertEquals(List.of(106L,105L,104L),
                after(OffsetDateTime.parse(
                        "2026-11-22T09:00:01Z"),107L,3));
    }
}
~~~

### Expected Outcomes

| Scenario | Offset Page 2 | Keyset Page 2 | Conclusion |
| --- | --- | --- | --- |
| No concurrent writes | `105, 104, 103` | `105, 104, 103` | Identical sets |
| `INSERT` 109 before Page 2 | **`106, 105, 104`** | `105, 104, 103` | Offset repeats 106 |
| `DELETE` 108 before Page 2 | **`104, 103`** | `105, 104, 103` | Offset skips 105 |
| Tied timestamps 107/106 | Must have `ORDER BY id` | Seek after 107 returns 106 first | Unique tie-breaker is mandatory |

**Test limitations:** these tests apply a sequential schedule of `INSERT`/`DELETE` between two requests to simulate the effect of concurrent writes. They do **not** prove keyset behaves identically across every transaction interleaving, isolation level, sort-key mutation, or security edge case. Complement them with tests for concurrent writes, filter mutations, `NULL`s, reverse pagination, and cursor security as outlined next.

## 22. Coexisting Performance and Contract Tests

An adapter can be **correct yet slow**, or **fast yet wrong**. Keep assertions cleanly separated by layer:

| Test Layer | Goal |
| --- | --- |
| Cursor/filter unit tests | Encode/decode, expiry, tenant binding, sort version, validation |
| Repository integration tests | SQL and tie-breakers, `NULL` semantics, ordering, row limits |
| Concurrent mutation tests | `INSERT`/`DELETE` between pages, filter/sort-key mutations |
| Security tests | Tenant A's cursor rejected for Tenant B; tampering rejected |
| Snapshot/consistency tests | Verify the exact consistency guarantee promised by the API |
| Performance tests | `EXPLAIN`/`Buffers`, latency by offset depth, DB CPU/I/O |
| API contract tests | `hasMore`/`nextCursor`, `400`/`403` on invalid cursor, `404`/empty |
| Migration regressions | Indexes and sort fields stay compatible with existing cursors |

Never hard-assert that PostgreSQL **must** choose `Index Scan` on tiny CI datasets: on small tables, `Seq Scan` is often faster and expected. Performance regressions need representative data/load, reasonable thresholds, and stable measurements; functional tests assert **business results**, not a fixed execution plan string.

### `hasMore` and Races

Suppose a `size + 1` query returns `size` rows, so the API returns `hasMore=false`. Right after `SELECT` completes, a new row is inserted with a key smaller than `lastKey`. If the client later continues paging, that row would appear; yet the earlier response was accurate **for the query snapshot in which it ran**. If the contract demands real-time push, build a feed-push mechanism rather than expecting past pages to predict future `INSERT`s.

Never use `COUNT(*) > offset + size` from a different snapshot to determine whether a next page exists.

## 23. Encoding and Verifying Cursors with HMAC Signatures

An HTTP cursor can be issued as an **opaque Base64URL token** wrapping a signed payload. Below is a minimal Java 17 example using HMAC-SHA256 for **integrity protection** (without encryption):

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record CursorPayload(
        long tenantId,
        String status,
        int pageSize,
        Instant lastCreatedAt,
        long lastId,
        long expiresAtEpochSeconds) {}

public final class SignedCursorCodec {
    private static final String SORT = "created_at_desc_id_desc";
    private final byte[] hmacKey;
    private final Clock clock;

    // Load HMAC key from a secret manager; never hardcode in source code.
    public SignedCursorCodec(byte[] hmacKey, Clock clock) {
        if (hmacKey == null || hmacKey.length < 32) {
            throw new IllegalArgumentException("Signing key too short");
        }
        this.hmacKey = hmacKey.clone();
        this.clock = java.util.Objects.requireNonNull(clock);
    }

    public String encode(CursorPayload p) {
        validateValues(p);
        String raw = String.join("|",
                "1",
                Long.toString(p.tenantId()),
                p.status(),
                Integer.toString(p.pageSize()),
                SORT,
                p.lastCreatedAt().toString(),
                Long.toString(p.lastId()),
                Long.toString(p.expiresAtEpochSeconds()));
        String body = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(raw.getBytes(StandardCharsets.UTF_8));
        String signature = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(sign(body));
        return body + "." + signature;
    }

    public CursorPayload decodeAndValidate(
            String token, long authenticatedTenantId,
            String requestedStatus, int requestedPageSize) {
        if (token == null || token.length() > 2048) {
            throw new IllegalArgumentException("Invalid cursor");
        }
        try {
            String[] tokenParts = token.split("\\.", -1);
            if (tokenParts.length != 2) {
                throw new IllegalArgumentException("Token format");
            }
            byte[] supplied = Base64.getUrlDecoder()
                    .decode(tokenParts[1]);
            if (!MessageDigest.isEqual(
                    sign(tokenParts[0]), supplied)) {
                throw new IllegalArgumentException("Signature mismatch");
            }

            String raw = new String(Base64.getUrlDecoder()
                    .decode(tokenParts[0]), StandardCharsets.UTF_8);
            String[] p = raw.split("\\|", -1);
            if (p.length != 8 ||
                    !"1".equals(p[0]) || !SORT.equals(p[4])) {
                throw new IllegalArgumentException("Version/sort mismatch");
            }
            CursorPayload cursor = new CursorPayload(
                    Long.parseLong(p[1]),
                    p[2],
                    Integer.parseInt(p[3]),
                    Instant.parse(p[5]),
                    Long.parseLong(p[6]),
                    Long.parseLong(p[7]));
            validateValues(cursor);
            if (cursor.expiresAtEpochSeconds()
                    <= clock.instant().getEpochSecond()) {
                throw new IllegalArgumentException("Cursor expired");
            }
            if (cursor.tenantId() != authenticatedTenantId ||
                    !cursor.status().equals(requestedStatus) ||
                    cursor.pageSize() != requestedPageSize) {
                throw new IllegalArgumentException("Scope mismatch");
            }
            return cursor;
        } catch (IllegalArgumentException e) {
            // API can map to 400 or a defined token error code.
            throw new IllegalArgumentException(
                    "Invalid or expired cursor", e);
        }
    }

    private static void validateValues(CursorPayload p) {
        if (p == null || p.status() == null || p.tenantId() <= 0 ||
                p.lastId() <= 0 || p.pageSize() < 1 ||
                p.pageSize() > 100 || p.lastCreatedAt() == null ||
                p.expiresAtEpochSeconds() <= 0 ||
                !java.util.List.of(
                        "PENDING", "PAID", "SHIPPED", "CANCELLED")
                        .contains(p.status())) {
            throw new IllegalArgumentException("Cursor values invalid");
        }
    }

    private byte[] sign(String encodedBody) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            return mac.doFinal(
                    encodedBody.getBytes(StandardCharsets.US_ASCII));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC unavailable", e);
        }
    }
}
~~~

**Explanation and limitations:**

- This example demonstrates integrity + validation, **not payload encryption**. Anyone holding the token can Base64URL-decode and read tenant/status/timestamp. Never embed PII, secrets, or SQL text in the payload.
- All Java instances verifying cursors must share the signing secret; manage it via a secret manager with environment isolation, **key rotation**, and a policy for old tokens across rotations.
- For cursors supporting multiple sorts/filters, include every ordering/filtering parameter (e.g., customer scope, category, search term/fingerprint, anchor, version); this example includes only `status` because the practice filters on those two fields.
- Here HMAC authenticates the Base64URL-encoded string. Across multiple languages/services, agree on canonical encoding and types and test signatures across both producers and consumers.
- Never apply a new sort/filter query with a cursor from a different scope. When the user switches filters, **restart pagination from the beginning**.
- Never treat the tenant ID inside the payload as an authorization grant: always check against the trusted principal and bind `WHERE tenant_id=?`. HMAC stops tampering, not authorization bypasses.
- When security requires hiding tenant IDs or timestamps, use authenticated encryption (AEAD) with proper nonce/key management, or store opaque server-side cursor state instead of packing data into the token.

In production, also consider **schema version, key ID**, length/character limits, log redaction, expiry, deterministic serialization, and negative tests; never treat a single sample class as an audited token library.

## 24. Cursor Tests: Tampering, Cross-Tenant, Expiry, Filter/Sort Changes

A test suite needs at least:

| Scenario | Result |
| --- | --- |
| Valid token, matching tenant/status/pageSize | Parses into the exact `SeekKey` |
| Modify one character in payload | HMAC verification fails |
| Modify or strip signature | Rejected |
| Different tenant in request or different principal | Rejected even with valid signature |
| Switch `status` from `PAID` to `CANCELLED` | Rejected |
| Change `pageSize` from 25 to 100 | Rejected or requires restarting |
| Expired token | Rejected |
| Unsupported legacy payload version | Rejected safely or migrated per policy |
| Unparseable timestamp, negative or zero ID | Rejected |
| Oversized token | Rejected before heavy decoding |
| Raw cursor containing another tenant's key | `WHERE tenant_id=?` still isolates |
| Sort order changed while reusing old cursor | Never interpreted under the new comparator |

Minimal signature test:

~~~java
byte[] testKey = new byte[32];
java.util.Arrays.fill(testKey, (byte) 0x5A);
SignedCursorCodec codec = new SignedCursorCodec(
        testKey,
        java.time.Clock.fixed(
                java.time.Instant.parse("2026-11-22T08:00:00Z"),
                java.time.ZoneOffset.UTC));

CursorPayload payload = new CursorPayload(
        501L, "PAID", 25,
        java.time.Instant.parse("2026-11-22T07:59:00Z"),
        106L,
        java.time.Instant.parse("2026-11-22T09:00:00Z")
                .getEpochSecond());

String token = codec.encode(payload);
assertEquals(payload,
        codec.decodeAndValidate(token, 501L, "PAID", 25));
assertThrows(IllegalArgumentException.class, () ->
        codec.decodeAndValidate(token, 502L, "PAID", 25));
assertThrows(IllegalArgumentException.class, () ->
        codec.decodeAndValidate(token, 501L, "CANCELLED", 25));
~~~

Fixed dummy keys are fine in tests; in production never hardcode keys in source. Negative tests must go beyond flipping HMAC bytes—verify **real authorization** at the repository and service layers when a validly signed token belongs to a user whose access was revoked.

## 25. Transaction Lifecycle, Connection Pools, and Timeouts

A pagination API must return connections to the pool immediately after fetching a page:

~~~text
HTTP request N
  -> authenticate principal
  -> validate filter/cursor
  -> acquire JDBC connection
  -> SELECT ... LIMIT size+1
  -> consume ResultSet; map DTOs
  -> close ResultSet / PreparedStatement / Connection
  -> serialize HTTP response

HTTP request N+1
  -> re-authenticate principal and cursor
  -> acquire a connection (possibly a different one)
  -> SELECT next page, in a fresh transaction/snapshot
~~~

Practical points:

- **Never keep a `ResultSet` or JDBC connection in an HTTP session** waiting for the user to click “Next.”
- Avoid long transactions spanning multiple requests unless a strict snapshot requirement demands them, as they hold resources, snapshots, and locks.
- With ORMs, avoid returning managed entities directly so serializers do not lazy-load associations outside the transaction; use DTO projections and explicit fetching.
- Set statement/query timeouts, network timeouts, and page-size limits aligned with SLOs; monitor pool acquisition time separately from SQL execute/fetch time.
- On query timeout, never silently increment `OFFSET` or skip to another cursor; retry a read request **only with the same filter/cursor** when contract, deadline, and consistency allow.
- If JDBC drops mid-fetch, the response may be incomplete; fail and restart the page rather than stitching together two partial results from different snapshots.

**Transaction isolation perspective:** Each `SELECT` under `READ COMMITTED` in PostgreSQL generally sees a statement-level snapshot at query start. Seeing changes between request N and N+1 is expected. `REPEATABLE READ` inside **one request** does not extend that snapshot to the next request once the transaction ends.

## 26. Real-World Use Case: When Is `OFFSET` a Good Choice?

An admin table typically holds around 2,000 filtered rows, and operators need to:

- Jump directly to Page 7 or Page 19.
- See exact page and total counts at query time.
- Sort across various columns, mixing `ASC`/`DESC` and nullable fields.
- Work in short bursts over relatively slowly changing data.

Here, **offset is completely reasonable**. Best practices:

1. Use selective filters to keep the working set bounded.
2. Sort with a unique tie-breaker.
3. Index based on actual workload rather than blindly indexing every sortable column.
4. Cap `pageSize` and **maximum allowed offset depth**; for deep pages, guide users to narrower filters or exports.
5. Measure `COUNT(*)` cost and omit exact counts on every page when unnecessary.
6. When data mutates rapidly, clarify that Page 2 is a **fresh view**, not a guaranteed continuation of Page 1's snapshot.

Offset is not universally an anti-pattern; **unbounded offsets on huge tables paired with promises of duplicate-free stability under concurrent writes** is what breaks down.

## 27. Real-World Use Case: When Does `KEYSET` Shine?

An event feed or order history scrolling newest → oldest:

- Datasets span tens of millions of rows across years.
- Users rarely jump to “Page N,” instead clicking “Load more.”
- Sorting relies on stable timestamps and unique IDs covered by an index.
- New rows frequently arrive at the top of the list.
- Total row counts are not needed on every scroll.

**Keyset** shines because:

- Seek predicates let the DB start near the continuation key.
- Deep-page latency degrades far less than offset when queries and indexes align.
- New `INSERT`s ahead of the cursor do not cause subsequent pages to repeat seen rows.
- `nextCursor` requires only the last visible row's key plus one probe row.

Trade-offs to accept:

- Cannot jump straight to Page 10,000 without seek anchors.
- Cursors carry sort/filter/version state and must be validated.
- Backward paging requires extra care.
- Mutable sort keys, mutable filters, and replica lag still alter visible results.
- “Reached the end” means under query-time conditions, not permanently frozen.

## 28. Capstone Exercise: Choose and Prove

Design two endpoints:

~~~text
GET /api/orders?status=PAID&page=5&size=20
GET /api/orders?status=PAID&size=20&after=<signed-cursor>
~~~

Test dataset:

- Tenant 501: 1,000,000 orders, many sharing microsecond-identical timestamps.
- Tenant 502: 20,000 orders in the same physical table.
- Statuses `PENDING`, `PAID`, `SHIPPED`, and `CANCELLED` transition over the lifecycle.
- A historical import job creates orders with backdated `created_at`.
- A read replica lags behind the primary during write bursts.

**Tasks:**

1. Write the `CREATE INDEX` suited for tenant + status filtering and `DESC` ordering.
2. Explain why `ORDER BY created_at DESC` alone is insufficient.
3. Write the offset SQL for Page 5, size 20, and calculate the exact offset.
4. Write the keyset SQL when the cursor holds `created_at = 2026-11-22T09:00:01Z`, `id = 106`.
5. After Page 1 returns 20 rows, a new order appears at the top; how can Page 2 differ between the two approaches?
6. With tied timestamps, what bug does `created_at < cursorTime` **alone** introduce?
7. Why isn't `totalPages` “free” in keyset pagination?
8. With backdated historical imports, does a timestamp anchor stop all newly inserted rows from appearing?
9. If tenant 501's cursor is submitted by an actor in tenant 502, what must happen?
10. When switching from `status=PAID` to `status=SHIPPED`, may the old cursor be reused?
11. How do you verify deep keyset queries are faster without benchmarking the wrong position?
12. If the product requires exporting an exact point-in-time dataset, is looping `nextCursor` over HTTP enough?

### Suggested Answers

1. `(tenant_id, status, created_at DESC, id DESC)` fits the main workload; verify with `EXPLAIN`.
2. Tied timestamps leave ordering underspecified; `id DESC` is needed as a tie-breaker.
3. `(5 - 1) × 20 = 80`, using `LIMIT 20 OFFSET 80`.
4. Use `(created_at, id) < (cursorTime, 106)` with tenant/status filters, `ORDER BY created_at DESC, id DESC`, and `LIMIT size + 1`.
5. Offset can repeat a row due to shifting positions, whereas keyset resumes after the last seen key when sort keys are immutable.
6. It skips rows sharing the cursor's timestamp with smaller IDs; tuple comparison is required.
7. Keyset never counts the entire result set; exact totals still require a separate query or stats mechanism.
8. No. Backdated inserts below the anchor can still show up on later pages; anchors do not replace snapshots.
9. Reject out-of-scope tokens and always bind tenant from the trusted principal; never leak data via cursors.
10. No; filters are part of the cursor contract, so pagination must restart from the beginning.
11. Grab the key at the corresponding deep position in a test environment and compare both queries with identical filters/indexes/data; measure buffers, execution time, and end-to-end latency repeatedly.
12. No. You need a snapshot/export job with dedicated consistency and timeout rules; independent cursor requests do not freeze data.

## 29. Pre-Deployment Checklist for Both Pagination Approaches

1. **UI contract:** does the UX need arbitrary page jumps and page numbers, or just continuous scrolling?
2. **Sort:** does `ORDER BY` include all required keys plus a unique tie-breaker?
3. **Nullability:** can sort keys be `NULL`; if so, are `NULLS FIRST/LAST` and seek predicates aligned?
4. **Filters:** does every request bind tenant/customer scope from the trusted principal rather than arbitrary cursor payloads?
5. **Indexes:** have equality filters, sort directions, and projections been benchmarked on representative workloads?
6. **Offset:** are `pageSize`, `pageNumber`, and offset bounded without overflow, with deep-page plans measured?
7. **Keyset:** does the comparator match sort order, include the full tuple, and use the **last visible row** rather than the probe row?
8. **Cursor:** integrity-signed or server-side stateful, with version/expiry, filter/sort/tenant binding, and no secrets?
9. **Backward paging:** uses the first key, reverses the comparator, and reverses the returned list?
10. **`COUNT`:** is the total exact or estimated; which point/snapshot does it reflect?
11. **Concurrency:** tested `INSERT`/`DELETE`/`UPDATE` at the front, middle, and past the cursor?
12. **Snapshots:** is the consistency contract stated clearly—never promising exactly-once traversal on live mutable data?
13. **Replicas/caches:** are read-your-writes, lag handling, cache scoping, and invalidation addressed?
14. **JDBC/ORM:** bound parameters, resource cleanup, bounded fetch/page sizes, no unexpected N+1 or lazy loading?
15. **Timeouts:** query/connection timeouts, error handling, and safe read retries without altering cursors?
16. **Tests:** PostgreSQL integration tests covering tied timestamps, invalid cursors, and cross-tenant isolation?
17. **Benchmarks:** p50/p95 latency, `EXPLAIN BUFFERS`, skipped rows, CPU/I/O, and `COUNT` overhead measured?
18. **Operations:** monitoring slow queries, index bloat, page-size abuse, error rates, and post-migration plan shifts?

**Conclusion:** Offset and keyset are two protocols for **traversing sorted results**, not merely two SQL clauses. `LIMIT/OFFSET` is simple and supports arbitrary page jumps and total counts easily, yet deep pages pay row-skipping costs and shift under concurrent writes. Keyset uses a **total sort key** and a protected cursor to continue from the exact logical position; it excels for long “Load more” feeds with aligned indexes, yet does not create snapshots, does not provide free random jumps, and must handle changing sorts/filters. Good design chooses the strategy matching UX and correctness commitments, **verifies against real PostgreSQL/JDBC**, enforces tenant/cursor security, and benchmarks on representative data before tuning.
