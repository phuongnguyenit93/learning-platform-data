# Indexes for Sorting and Covering Queries

An index does more than help the database find records matching a `WHERE` predicate. When the order inside the index matches `ORDER BY`, the DBMS can return results in the desired order without re-sorting the entire record set. If the index also contains every column needed for filtering, sorting, and returning results, the query also has the opportunity to read data directly from the index, limiting base-table access.

These two techniques are especially valuable for list screens, transaction histories, dashboards, and Java APIs fetching a small number of recent records from a large dataset. They are related yet distinct:

- **Index-ordered scan:** leverages key order to reduce or eliminate a `Sort` operation.
- **Covering query:** all needed columns reside in the index; some DBMSs can perform an `Index Only Scan` or equivalent mechanism, reducing base-row reads.

The goal is to design indexes grounded in real queries, understand when the optimizer can use an index, and measure both the benefits and costs of that choice.

## 1. Why Can an Index Help With Sorting?

With a standard B-tree index, index entries are maintained in key order. For instance, a composite index `(customer_id, status, created_at DESC, order_id DESC)` orders data first by customer, then by status, then by descending creation time, and finally by descending order ID.

Suppose the application needs the 20 most recent paid orders for customer 42:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

With an appropriate index, the database can locate the region where `customer_id = 42` and `status = 'PAID'`, read in `created_at DESC, order_id DESC` order, and stop after finding 20 results. Without a suitable access path, the DBMS may have to filter many rows, sort them, and only then take the top 20.

```text
Without a suitable read path:
  Read candidate rows -> Filter -> Sort -> LIMIT 20

With a suitable index:
  Locate key region (customer_id, status)
      -> Read keys already sorted by created_at, order_id
      -> LIMIT 20
```

This is a **capability** of the index, not a guarantee of the execution plan. The optimizer still weighs row counts, selectivity, data statistics, I/O cost, and whether base-table fetches are needed. For small datasets or filters returning most of the table, scanning the table and sorting can sometimes be cheaper.

## 2. Matching Index Column Order With `WHERE` and `ORDER BY`

A commonly effective design rule for B-tree queries is:

1. Place columns frequently filtered by equality (`=`) at the front of the index key.
2. Place columns used for sorting next, in the exact order and direction the query needs.
3. Add columns that are only returned (not searched or sorted) only when read savings outweigh storage and write overhead.

The example below uses **PostgreSQL** to illustrate `INCLUDE` syntax. Other DBMSs have different syntax and access mechanisms.

```sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL,
    created_at   TIMESTAMP NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    note         TEXT
);

CREATE INDEX idx_orders_customer_status_recent
ON orders (
    customer_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (total_amount);
```

In this index, `customer_id` and `status` form a contiguous search region; `created_at` and `order_id` determine traversal order. `total_amount` is an included payload column (`INCLUDE`), serving queries that can read straight from the index when execution conditions allow. `INCLUDE` columns **do not** participate in key ordering or key-based search predicates.

| Query | Usability of the index above |
| --- | --- |
| `customer_id = 42 AND status = 'PAID' ORDER BY created_at DESC, order_id DESC` | Matches key region and sort order. |
| Same filter, `ORDER BY created_at DESC LIMIT 20` | Can read in order; `order_id` also makes order deterministic if included in `ORDER BY`. |
| `customer_id = 42 AND status IN ('PAID', 'SHIPPED') ORDER BY created_at DESC` | Data lies across separate `status` groups; lacks a single combined `created_at` order by default, so a merge/sort step may be needed. |
| `customer_id = 42 ORDER BY created_at DESC` | Missing a fixed `status` condition; index orders by `status` first, so global chronological order is not guaranteed. |
| `customer_id = 42 AND status = 'PAID' ORDER BY total_amount DESC` | `total_amount` is an `INCLUDE` column, so it does not provide the desired key order. |
| Same filter, `ORDER BY created_at DESC, order_id ASC` | Second key's direction differs from the index; an extra sort may be needed. |

Important caveats:

- **Column order matters.** Index `(customer_id, status, created_at)` differs from `(created_at, customer_id, status)`. Prefix search capability and sort preservation depend on the query predicates.
- **Sort directions must be compatible.** B-trees in many DBMSs can scan backward to invert all sort directions, whereas mixing `ASC` and `DESC` per column may need explicit declaration in the index. Details vary across DBMSs.
- **`NULL` values and collations matter.** `NULLS FIRST/LAST` rules and string collation order in the query must align with the index. This example uses `created_at NOT NULL` to avoid `NULL` placement issues.
- **Range predicates must be considered.** For instance, `created_at >= ...` combined with `ORDER BY created_at DESC` can still read an ordered key range when preceding columns are fixed; a range predicate on an earlier column can make it hard to preserve the desired order.
- **Expressions can break existing ordering.** `ORDER BY DATE(created_at)` is not equivalent to always letting the optimizer use an index on `created_at`. Some DBMSs support expression indexes for this need.

Do not design indexes by mechanically concatenating every column appearing in SQL. Query frequency, key distinctness, other access paths, and index size all affect the best design.

## 3. Covering Queries (Covering Index)

The query below needs only three output columns, two filter predicates, and two sort columns:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Every column the query uses is already present in `idx_orders_customer_status_recent`: the four key columns plus `total_amount` added via `INCLUDE`. Thus the query is **covered by the index** with respect to data. If executed purely from index entries, the DBMS avoids looking up individual rows in the table to fetch `total_amount`.

By contrast, the statement:

```sql
SELECT *
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

also needs `note`, which is not in the index. The plan may still use the index to filter or preserve order, yet must read table rows to return the missing column. Hence, when an API only displays order ID, timestamp, and amount, select those exact three fields instead of `SELECT *`.

An index is *covering* **with respect to a specific query**; no single column list guarantees covering every query. Also distinguish:

| Term | Meaning |
| --- | --- |
| `Index Scan` | Reads index entries to locate rows, though it may still access the base table. |
| `Covering index/query` | The index contains all columns a query needs. This is a property of the index–query pairing. |
| `Index Only Scan` (PostgreSQL) | Plan node attempting to fetch data from the index. PostgreSQL may still access the heap to verify MVCC row visibility. |
| `Using index` (MySQL/InnoDB) | Indicator commonly shown in `EXPLAIN` when required data is retrieved from the index; does not mean all sort operations were avoided. |

**PostgreSQL specifics:** an index-only scan still relies on the *visibility map*. When heap pages are not marked *all-visible*, PostgreSQL must check visibility on the heap; therefore an `Index Only Scan` plan can still report `Heap Fetches` greater than 0. Heavily updated tables may benefit less than mostly-read tables.

**MySQL/InnoDB specifics:** there is no `INCLUDE` syntax like PostgreSQL; to include `total_amount` in a secondary index, it may have to be added to the key column list after weighing index width. InnoDB secondary indexes also contain the primary key value to locate rows; that does not mean they contain every other column in the table.

**SQLite specifics:** `EXPLAIN QUERY PLAN` may show `USING COVERING INDEX` when a query reads enough data from the index. In SQLite, return-only columns are usually appended to the end of a multi-column index key.

## 4. Combining Both Benefits in a Java API

Suppose a repository must return the newest paid orders page by page (say, 20 orders). The API returns only fields displayed in the UI, so it can map directly to a DTO/record instead of loading full entities.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

public final class OrderReader {
    public record OrderSummary(long orderId, LocalDateTime createdAt,
                               BigDecimal totalAmount) {}

    public List<OrderSummary> findRecentPaidOrders(
            Connection connection, long customerId, int pageSize)
            throws SQLException {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be within 1..100");
        }

        String sql = """
            SELECT order_id, created_at, total_amount
            FROM orders
            WHERE customer_id = ? AND status = 'PAID'
            ORDER BY created_at DESC, order_id DESC
            LIMIT ?
            """;

        List<OrderSummary> result = new ArrayList<>();
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);
            statement.setInt(2, pageSize);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    result.add(new OrderSummary(
                        rows.getLong("order_id"),
                        rows.getObject("created_at", LocalDateTime.class),
                        rows.getBigDecimal("total_amount")));
                }
            }
        }
        return result;
    }
}
```

This snippet uses Java with `record` and text-block support, and a JDBC driver supporting `TIMESTAMP` to `LocalDateTime` mapping. `PreparedStatement` binds parameter values safely. The query includes the tie-breaker `order_id DESC` so two orders with the same timestamp do not yield nondeterministic ordering. Bounding page size caps transferred data, yet does not guarantee the database will pick the intended index: inspect the execution plan.

If column names or `ORDER BY` direction must vary based on user input, never concatenate untrusted strings into SQL. Placeholders `?` cannot replace column names or `ASC`/`DESC` keywords; the application must map valid choices to an allowlisted set of sort expressions, and evaluate indexes matching each supported sort mode.

## 5. Pagination: Even a Good Index May Have to Skip Many Rows

On large datasets, the statement below can incur substantial cost even when reading in exact index order:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

The DBMS usually must step over many matching entries before returning the 20 rows of this page. When the UI provides a "Load more" action, **keyset pagination** (seek pagination) can be used: store `(created_at, order_id)` of the last row on the previous page and query the next page.

```sql
-- PostgreSQL example; the two cursor values come from the previous page's last row.
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
  AND (created_at, order_id) < (:last_created_at, :last_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Parameters prefixed with `:` here are illustrative notation for application-layer binding; with JDBC `PreparedStatement`, use `?` placeholders accordingly. Because both sort columns are descending, the tuple condition `<` fetches keys following the cursor. A unique tie-breaker key (`order_id`) is required to avoid skipping or duplicating rows with the same `created_at`. In PostgreSQL, this tuple predicate can combine with a B-tree to start reading from an appropriate key position.

Keyset pagination typically reduces the number of rows skipped when paging deeply, though it does not create a fixed data snapshot: rows inserted, deleted, or whose sort keys are modified between calls can still shift the list. If the application needs consistent results across pages, design additional snapshot or cutoff-timestamp rules per business requirements.

## 6. Reading Execution Plans to Confirm

Never conclude that a query has eliminated sorting or table reads merely because an index was created. In PostgreSQL, run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

`EXPLAIN ANALYZE` **actually runs** the query, so use appropriate test data and measurement environments. Observe:

1. Whether the `Limit` node takes input from an `Index Scan` or `Index Only Scan` on the expected index.
2. Whether any `Sort`, `Incremental Sort`, or extra sort node appears. If so, locate which part of the ordering the index failed to satisfy.
3. `actual rows`, rows read/filtered, and discrepancies between estimated and actual rows.
4. `Buffers` and runtime; for `Index Only Scan`, also inspect `Heap Fetches` to see how many times the heap still had to be checked.
5. Results on a representative dataset, for both few-row and many-row filters; speed on a small table is insufficient to assess benefit.

In MySQL, use `EXPLAIN` / `EXPLAIN ANALYZE` and check for `Using filesort` (a separate sort operation) alongside `Using index` (typically indicating a covering index). In SQLite, `EXPLAIN QUERY PLAN` may report `USING COVERING INDEX` or `USE TEMP B-TREE FOR ORDER BY`. Labels are not strictly equivalent across DBMSs.

When comparing before and after a change, record the same SQL, parameters, data distribution, timing metrics, I/O counts, and plan. Stale statistics, fragmentation, or changing data can also cause the optimizer to pick a different plan.

## 7. Trade-offs in Designing Covering Indexes

Adding columns to an index increases its size, update cost, and the amount of data that must be maintained. An index serving only a rarely called API may not be worthwhile if the table receives heavy `INSERT`, `UPDATE`, or `DELETE` traffic.

| Decision | Potential benefit | Cost / limitation |
| --- | --- | --- |
| Include filter and sort columns in the composite key | Locates the right region and returns ordered results | Widens keys; serves queries with other prefixes poorly |
| Add `INCLUDE (total_amount)` in PostgreSQL | Opportunity to fetch output columns straight from the index without putting them into key order | Uses space; updating this column still affects the index; index-only scan still depends on MVCC |
| Add many columns just to cover `SELECT *` | Can reduce table reads on a few queries | Very wide index, increases I/O, cache pressure, and write cost; subject to per-engine size limits |
| Create multiple nearly identical indexes | Serves varied filters/sort orders | Increases storage, write time, and maintenance effort |
| Keep indexes small and select specific columns in `SELECT` | Reduces data transfer and keeps indexes compact | Queries needing other columns must still fetch from the table |

Optimizations must be judged against the **actual query workload**. For instance, PostgreSQL can use a dedicated index for `PAID` orders via a *partial index* when that filter is very common and matches planning constraints. Yet adding too many per-screen index variants makes the system hard to maintain.

In Java systems, keep SQL and data mapping at the repository/persistence boundary, distinguishing read DTOs from entities used for updates. When an API changes its returned column list or sort order, revisit covering assumptions and execution plans. Also monitor percentile query latencies, rows read, cache hit ratio, and write overhead—not just a single `EXPLAIN` run.

## 8. Checklist to Apply to a Query

Before adding a new index, ask yourself:

- Which `WHERE` filters are fixed with `=`? Which columns are sorted, in what order and direction? Is there a unique tie-breaker key to resolve duplicate values?
- Which columns genuinely must appear in `SELECT`? Does an existing index already cover them? Is extra table reading actually a measurable bottleneck?
- Does `EXPLAIN` confirm the optimizer scans the right index region, avoids unnecessary sorts, and limits heap/base-table accesses?
- Are there large `OFFSET`s, expressions on sort columns, multi-group `IN` lists, `JOIN`s, or `NULLS` / collation rules that break index-order alignment?
- Is the read benefit large enough relative to index storage size and write cost?

### Hands-on Exercise

An API fetches the 30 most recently published posts by an author:

```sql
SELECT post_id, published_at, title
FROM posts
WHERE author_id = 17 AND state = 'PUBLISHED'
ORDER BY published_at DESC, post_id DESC
LIMIT 30;
```

Propose a PostgreSQL index serving the filter and sort order above; also consider covering `title` if it is moderate in size. Then use `EXPLAIN (ANALYZE, BUFFERS)` to inspect the plan, and try changing the column list in `SELECT` to `*`. Predict how index-only scan eligibility will change, then compare against results on real data.

One starting candidate is:

```sql
CREATE INDEX idx_posts_author_state_recent
ON posts (author_id, state, published_at DESC, post_id DESC)
INCLUDE (title);
```

This candidate highlights two things that must be verified independently: **whether B-tree key order matches `ORDER BY`**, and **whether all columns needed by the query can be retrieved directly from the index**. Both deliver value only when the execution plan and real data characteristics support them.
