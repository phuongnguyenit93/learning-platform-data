# Deterministic Ordering and Tie-Breaker Keys When Sort Values Repeat

## 1. Why Is Single-Column ORDER BY Sometimes Not Enough?

Suppose a Java API displays a list of orders from newest to oldest. The initial query is:

~~~sql
SELECT order_id, created_at, status
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC
LIMIT 20;
~~~

The statement has an **ORDER BY**, yet it may not produce a **deterministic order across all records**. If two orders share the same **created_at**, SQL only requires them to sit together in the same time group; it does not dictate which order must appear first within that group. The actual order can depend on the execution plan, data layout, indexes, or even change between runs.

The issue becomes especially visible when results are **limited**, **paginated**, **exported in batches**, or when the system needs to explain why one record precedes another. Two calls with the same filters can return different sets of rows across page boundaries, even when the underlying data has not changed, if the sort criteria do not distinguish every row.

The common solution is to append a **secondary key to break ties (tie-breaker)**, typically the primary key:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

This lesson belongs to the **Querying and Pagination** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. This knowledge helps learners design Java persistence layers with stable read contracts while understanding the effects of indexes, JOINs, transactions, and concurrent data changes.

After this lesson, you will be able to:

1. Distinguish **deterministic ordering within a dataset** from **results remaining unchanged as data mutates over time**.
2. Choose a secondary key that is genuinely unique within the query's scope.
3. Construct multi-criteria **ORDER BY** clauses with ASC/DESC and control NULL placement.
4. Explain why LIMIT/OFFSET can drop or duplicate records when sort values tie.
5. Write **keyset pagination** predicates matching the chosen ordering exactly.
6. Implement a Java/JDBC pagination API using cursors, page-size caps, and parameterized queries.
7. Recognize limitations caused by concurrent updates, JOINs, collations, and grouped queries.

## 2. Sample Data: Multiple Orders with the Same Timestamp

Minimal PostgreSQL table:

~~~sql
CREATE TABLE purchase_order (
    tenant_id    BIGINT NOT NULL,
    order_id     BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    created_at   TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    PRIMARY KEY (tenant_id, order_id)
);
~~~

Here, **order_id only needs to be unique within a tenant**; the pair **(tenant_id, order_id)** is the table-wide primary key. Every tenant-scoped list query must filter properly by **tenant_id**. That is part of the data contract and access policy, not merely a performance optimization.

Suppose the following rows are stored:

| tenant_id | order_id | created_at (UTC) | status |
| ---: | ---: | --- | --- |
| 10 | 105 | 2026-11-20 09:30:00 | PAID |
| 10 | 104 | 2026-11-20 09:30:00 | NEW |
| 10 | 103 | 2026-11-20 09:30:00 | PAID |
| 10 | 102 | 2026-11-19 16:00:00 | PAID |
| 10 | 101 | 2026-11-18 08:00:00 | CANCELLED |
| 20 | 201 | 2026-11-20 09:30:00 | NEW |

Orders **105**, **104**, and **103** share the same timestamp. If you sort only by **created_at DESC**, any permutation among these three orders satisfies the timestamp criterion. You cannot demand that SQL preserve the same order across runs on its own.

When using:

~~~sql
SELECT order_id, created_at, status
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC;
~~~

we establish the desired order:

~~~text
105 -> 104 -> 103 -> 102 -> 101
~~~

Tenant 20's order is excluded by WHERE. Orders with equal timestamps are further sorted from largest to smallest **order_id**, so no pair of rows in tenant 10 ties across the full sort key.

## 3. Partial Order vs. Total Order

Sorting by **created_at** alone only establishes a before/after relationship between rows with distinct timestamps. Rows with the same timestamp remain tied under that criterion.

We can visualize this as:

~~~text
ORDER BY created_at DESC

Newest group: [105, 104, 103]  <- internal order undefined
Next group:   [102]
Oldest group: [101]
~~~

When adding the secondary key, every row has a distinct **(created_at, order_id)** pair:

~~~text
ORDER BY created_at DESC, order_id DESC

105 > 104 > 103 > 102 > 101
~~~

Here, the **>** symbol in the diagram indicates display precedence from first to last; it is not a direct comparison of IDs ignoring timestamps. The two criteria are compared **from left to right** (*lexicographic order*): `created_at` takes priority; only when equal is `order_id` evaluated.

A sufficient condition for deterministic ordering on a result set is: **no two distinct result rows tie across all sort expressions**, under the active comparison/collation rules. Appending a unique identifier as the final criterion typically achieves this.

### 3.1. Deterministic Ordering Does Not Mean Immutable Data

Keep two claims separate:

- **At a single point in time, given the same row set and comparison rules**, an `ORDER BY` ending in a unique key determines the relative position of every row.
- **Between two requests**, if INSERT, DELETE, or UPDATE occurs, the row set and sort values can change. The `ORDER BY` clause remains deterministic, yet the result may differ.

A secondary key solves **equal sort values**. It does not freeze data. Paginating across multiple HTTP requests also requires considering **transactional consistency** and **concurrent mutations**.

### 3.2. Do Not Rely on Physical Order

The following **must not be treated as SQL ordering guarantees**:

- Insertion order.
- The return order observed in a previous execution.
- Primary key leading-column order when `ORDER BY` is omitted.
- Row placement on disk, storage page numbers, or the scan order of a coincidentally chosen index.
- Ordering inside a subquery when the outer query does not enforce that ordering intent.

Only the **ORDER BY on the outer query returning the result** expresses the output ordering contract; other layers such as Java lists should not be expected to preserve an order never declared in SQL.

## 4. Choosing the Right Secondary Key

A good secondary key has several traits:

| Criterion | Why is it needed? | Example |
| --- | --- | --- |
| **Unique within the sorted set** | Leaves no two rows tied | `order_id` within the same tenant |
| **Stable** | Reduces records changing position during pagination | An ID unmodified after creation |
| **Non-NULL**, if possible | Easy to compare in cursors | PRIMARY KEY |
| **Clear technical meaning** | Avoids relying on names or mutable values | Identifier key instead of `full_name` |
| **Index-friendly** | Supports filtering and sorting queries | `(tenant_id, created_at DESC, order_id DESC)` |

A secondary key does not have to increase chronologically. A **UUID** can also break ties if it is unique and has a well-defined comparison order; just avoid interpreting a UUID as creation order unless the system provides a corresponding guarantee.

### 4.1. Composite Primary Keys and Uniqueness Scope

With **PRIMARY KEY (tenant_id, order_id)**, the query:

~~~sql
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
~~~

is deterministic because **order_id** is unique *within tenant 10*. Conversely, in a cross-tenant query:

~~~sql
SELECT tenant_id, order_id, created_at
FROM purchase_order
ORDER BY created_at DESC, order_id DESC;
~~~

two rows from different tenants can share both **created_at** and **order_id**. In that case, add **tenant_id** as a final tie-breaker or include the entire composite key in the sort structure:

~~~sql
ORDER BY created_at DESC, tenant_id ASC, order_id DESC;
~~~

The key tuple **(created_at, tenant_id, order_id)** is unique because **(tenant_id, order_id)** is unique. Choosing ASC or DESC is a display preference; uniqueness does not depend on direction.

### 4.2. When the Secondary Key Is Still Not Unique

For example:

~~~sql
ORDER BY created_at DESC, status ASC
~~~

is still insufficient: three orders can share both **created_at** and **status**. For deterministic results, append a final unique identifier:

~~~sql
ORDER BY created_at DESC, status ASC, order_id DESC
~~~

within a fixed tenant.

Do not pick **customer_id** as the final tie-breaker for an order list, because a single customer can have multiple orders. The secondary key must distinguish **the output rows**, not merely show high cardinality in sample data.

## 5. Breaking Ties with Multiple Sort Criteria

### 5.1. Multiple Columns Are Compared in Priority Order

~~~sql
SELECT order_id, status, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 10
ORDER BY status ASC, created_at DESC, order_id DESC;
~~~

The database prioritizes **status**; within each status, it prioritizes **created_at**; if timestamps still tie, it prioritizes **order_id**.

Swapping column order completely changes the meaning:

~~~sql
ORDER BY created_at DESC, status ASC, order_id DESC;
~~~

Now timestamp outweighs status. **The declaration order of columns in ORDER BY is business priority order**, not an optimization detail that can be arbitrarily reordered.

### 5.2. Business Priority Order Differing from Alphabetical Order

If the requirement is **PAID before NEW before CANCELLED**, ordinary alphabetical sorting will not express that priority. Use a rule-based expression:

~~~sql
SELECT order_id, status, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY
    CASE status
        WHEN 'PAID' THEN 1
        WHEN 'NEW' THEN 2
        WHEN 'CANCELLED' THEN 3
        ELSE 4
    END ASC,
    created_at DESC,
    order_id DESC;
~~~

**CASE** establishes business rank; `created_at` and `order_id` break ties among rows of equal rank. If a Java service exposes this sort option, keep the mapping rule in one controlled place and write tests for the output.

CASE expressions can prevent indexes from directly satisfying ORDER BY. On a high-throughput read path, consider a consistently maintained rank column or an expression index supported by the DBMS, after measuring in practice.

### 5.3. ASC and DESC Do Not Have to Match

~~~sql
ORDER BY total_amount DESC, order_id ASC;
~~~

This query puts the highest total amount first, but on ties selects the **smaller ID** first. Even with opposing directions, the ordering remains completely deterministic because the final key is unique.

This becomes critical when implementing **keyset pagination**: the "rows after cursor" condition must follow **each criterion's exact direction**, not apply one comparison operator across all columns.

## 6. NULLs and Collation: Commonly Overlooked Sources of Ties

### 6.1. NULL Requires an Explicit Ordering Policy

Suppose we add a column **reviewed_at TIMESTAMPTZ NULL**. Unreviewed orders all have `reviewed_at = NULL`. If you sort with:

~~~sql
ORDER BY reviewed_at DESC
~~~

many rows tie on NULL. PostgreSQL defaults to **NULLS FIRST** for DESC and **NULLS LAST** for ASC; other database engines may have different defaults.

You can write this explicitly:

~~~sql
SELECT order_id, reviewed_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY reviewed_at DESC NULLS LAST, order_id DESC;
~~~

This puts the most recently reviewed orders first and unreviewed orders last; among rows with the same `reviewed_at` (including NULL), `order_id` determines order.

**Do not use simple tuple comparison for keyset when any cursor component can be NULL** without handling it explicitly. In SQL, comparing against NULL can return UNKNOWN; a seek predicate written like **(reviewed_at, order_id) < (?, ?)** does not automatically cover all NULLS LAST cases correctly. Design separate predicates for the NULL and non-NULL regions, or use a normalized sort key with clear semantics.

### 6.2. Collation Can Treat Distinct Strings as Equal When Sorting

Consider a customer list sorted by **display_name**. Some collation rules may treat strings differing in case or accents as equivalent at the comparison level used by ORDER BY. With only:

~~~sql
ORDER BY display_name ASC
~~~

rows with identical collation sort keys can still swap positions.

Append a unique ID:

~~~sql
ORDER BY display_name ASC, customer_id ASC
~~~

assuming the query is already filtered to a single tenant where **customer_id** is unique.

If the application needs consistent results across environments, align **collation, locale, and collation version**. A secondary key resolves ties within the same configuration; it does not guarantee the overall list sorts identically if collation or normalization rules change.

### 6.3. Expression Sorting Also Needs a Secondary Key

~~~sql
ORDER BY LOWER(full_name) ASC, customer_id ASC
~~~

Two names "AN" and "an" share the same **LOWER(full_name)** value; `customer_id` breaks the tie. However, the LOWER expression and collation must match the language requirements, and an expression index may be needed if this read path runs frequently over large datasets.

## 7. LIMIT and OFFSET: Where Tie Bugs Surface Easily

Suppose the application paginates **2 rows** at a time on tenant 10's data. Using only:

~~~sql
SELECT order_id, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC
LIMIT 2 OFFSET 0;
~~~

Orders 105, 104, and 103 all tie on timestamp. One execution plan might return **105, 104** for the first page; a subsequent query with **LIMIT 2 OFFSET 2** might traverse the tied group in a different order, leading to duplicated or omitted records between pages even with no new writes.

Add the secondary key:

~~~sql
-- Page 1
SELECT order_id, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 2 OFFSET 0;

-- Page 2
SELECT order_id, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 2 OFFSET 2;
~~~

If the data does not change, page 1 contains **105, 104**; page 2 contains **103, 102**; page 3 contains **101**.

### 7.1. A Secondary Key Still Does Not Solve INSERT/DELETE Between Requests

Consider a deterministically ordered initial list:

~~~text
[104, 103, 102, 101]
~~~

The API returns page 1, size 2:

~~~text
Page 1: [104, 103]
~~~

Before page 2 is fetched, a new order **105** is inserted at the top of the list:

~~~text
[105, 104, 103, 102, 101]
~~~

Page 2 using **OFFSET 2** returns:

~~~text
Page 2: [103, 102]
~~~

Order **103** is duplicated. This is a consequence of **offset positions shifting**, not a missing secondary key. Distinguish the two problems:

1. **A unique secondary key** solves ambiguous ordering among rows with equal sort keys.
2. **Pagination style and consistency policy** address the risk of the dataset mutating between reads.

OFFSET remains useful when jumping to arbitrary pages on rarely changing data or when the UI accepts live shifts. When the list changes continuously and users scroll sequentially from start to end, **keyset pagination** is often worth considering.

## 8. Keyset Pagination: The Cursor Must Carry the Full Sort Key

### 8.1. Querying the First Page

With ordering:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

the first page for tenant 10 can be fetched with:

~~~sql
SELECT order_id, status, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 2;
~~~

Result:

| order_id | created_at (UTC) |
| ---: | --- |
| 105 | 2026-11-20 09:30:00 |
| 104 | 2026-11-20 09:30:00 |

The **cursor** for the next page must record both fields of the last row: **created_at = 2026-11-20 09:30:00+00**, **order_id = 104**.

If the cursor contained only the timestamp, the system could not know which ID within the 09:30 group had already been reached. A condition **created_at < timestamp** would skip ID 103 at the same timestamp; **created_at <= timestamp** could re-return 105 and 104.

### 8.2. Querying the Next Page with DESC/DESC Order

PostgreSQL supports *row value comparison*:

~~~sql
SELECT order_id, status, created_at
FROM purchase_order
WHERE tenant_id = 10
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-11-20 09:30:00+00', 104)
ORDER BY created_at DESC, order_id DESC
LIMIT 2;
~~~

The predicate **(created_at, order_id) < (cursorTime, cursorId)** is equivalent, when both columns are NOT NULL, to:

~~~sql
AND (
     created_at < TIMESTAMPTZ '2026-11-20 09:30:00+00'
     OR (
         created_at = TIMESTAMPTZ '2026-11-20 09:30:00+00'
         AND order_id < 104
     )
)
~~~

With the sample dataset, page 2 returns **103, 102**. Page 3 using row 102's cursor returns **101**.

**Basic rule:** when sorting **all fields DESC**, use **<** on the tuple to advance to subsequent rows. When all fields are **ASC**, use **>**. Conditions must match the exact ordering and data types; never infer from ID alone if earlier criteria precede it.

### 8.3. Do Not Use a Single Tuple Comparison for Mixed Directions

If sorting:

~~~sql
ORDER BY total_amount DESC, order_id ASC
~~~

then rows following cursor **(lastAmount, lastId)** satisfy:

~~~sql
WHERE tenant_id = ?
  AND (
      total_amount < ?
      OR (total_amount = ? AND order_id > ?)
  )
ORDER BY total_amount DESC, order_id ASC
LIMIT ?;
~~~

**Smaller** total amounts come later, yet within tied amounts, **larger** IDs come later because ID is ASC.

Do not write **(total_amount, order_id) < (?, ?)** here: standard tuple comparison applies one direction to every component from left to right, so it cannot directly express mixed DESC/ASC. With more columns or NULLs, seek conditions may need to be built even more explicitly.

### 8.4. Filter, Sort, and Cursor Are Part of One Contract

A cursor created for **tenant 10, status PAID, ORDER BY created_at DESC, order_id DESC** cannot be arbitrarily reused when the user switches to **tenant 20**, changes status to NEW, or switches sort to **total_amount DESC**. The cursor no longer shares the same order and data scope.

The API should:

- Bind the cursor to a sort/filter rule version, the authorized tenant scope, and the key values.
- Validate structure, data types, size, and integrity of the cursor when tokens are exposed to clients.
- Generate the cursor from **the last row actually returned** in the current page.
- Never pass an unauthorized ID into a query based solely on client-tampered cursor data.
- Cap the number of rows per page; prevent malformed cursors or limits from triggering expensive queries.

If a cursor is encoded as a base64 token, **base64 is neither a signature nor secure encryption**. When the contract requires preventing client tampering, sign/authenticate the token or use a server-managed cursor identifier.

## 9. Java/JDBC Illustration: Reading Pages and Building Cursors

The following sample uses **Java 17+**, PostgreSQL, and **pgJDBC**. The method accepts **authorizedTenantId** from an already-authenticated permission layer, an optional cursor, and **pageSize**. It reads **pageSize + 1** rows to determine whether a next page exists, returning only the requested number of rows.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OrderPageRepository {

    public record Cursor(Instant createdAt, long orderId) {
        public Cursor {
            Objects.requireNonNull(createdAt, "createdAt");
            if (orderId <= 0) {
                throw new IllegalArgumentException("invalid orderId");
            }
        }
    }

    public record OrderRow(long orderId, String status, Instant createdAt) {}

    // nextCursor == null means there is no next page.
    public record Page(List<OrderRow> items, Cursor nextCursor) {}

    public Page readPage(
            Connection connection,
            long authorizedTenantId,
            Cursor cursor,
            int pageSize
    ) throws SQLException {

        if (authorizedTenantId <= 0) {
            throw new IllegalArgumentException("invalid tenant");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be 1..100");
        }

        String sql = cursor == null
                ? """
                  SELECT order_id, status, created_at
                  FROM purchase_order
                  WHERE tenant_id = ?
                  ORDER BY created_at DESC, order_id DESC
                  LIMIT ?
                  """
                : """
                  SELECT order_id, status, created_at
                  FROM purchase_order
                  WHERE tenant_id = ?
                    AND (created_at, order_id) < (?, ?)
                  ORDER BY created_at DESC, order_id DESC
                  LIMIT ?
                  """;

        List<OrderRow> fetched = new ArrayList<>();

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            int i = 1;
            ps.setLong(i++, authorizedTenantId);

            if (cursor != null) {
                OffsetDateTime time =
                        OffsetDateTime.ofInstant(cursor.createdAt(), ZoneOffset.UTC);
                ps.setObject(i++, time);
                ps.setLong(i++, cursor.orderId());
            }

            ps.setInt(i, pageSize + 1);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Instant createdAt =
                            rs.getObject("created_at", OffsetDateTime.class)
                              .toInstant();

                    fetched.add(new OrderRow(
                            rs.getLong("order_id"),
                            rs.getString("status"),
                            createdAt
                    ));
                }
            }
        }

        boolean hasNext = fetched.size() > pageSize;
        List<OrderRow> items = List.copyOf(
                fetched.subList(0, Math.min(pageSize, fetched.size()))
        );

        Cursor next = null;
        if (hasNext) {
            OrderRow lastVisible = items.get(items.size() - 1);
            next = new Cursor(lastVisible.createdAt(), lastVisible.orderId());
        }

        return new Page(items, next);
    }
}
~~~

Analyzing the key decisions:

1. **Two fixed SQL statements** ensure the first page omits the cursor predicate while subsequent pages apply the correctly oriented seek predicate.
2. **PreparedStatement** binds tenant, timestamp, ID, and limit; user data is never concatenated into SQL syntax.
3. **authorizedTenantId** comes from an authorized context. Never treat a self-declared `tenantId` inside a cursor as an authorization source.
4. **TIMESTAMPTZ** is read from pgJDBC as **OffsetDateTime** and converted to **Instant** to represent an absolute instant.
5. **pageSize + 1** exists solely to detect whether more rows follow. The extra row is stripped from the visible list.
6. **Cursor** is taken from the last **returned** row, not the extra probe row.
7. **nextCursor = null** indicates no remaining pages in the current query result. It does not assert that data will remain unchanged in the future.
8. **try-with-resources** closes `PreparedStatement` and `ResultSet`. **Connection** is managed by the caller according to transaction/pool lifecycle.

This example assumes **created_at is NOT NULL** and **order_id** is allocated positively per the business contract. It omits cursor token signing/verification, HTTP token encoding, timeouts, logging, retries, and cross-request snapshots; those belong to a complete service design.

### 9.1. What If the API Allows Multiple ORDER BY Options?

Never pass a raw **sort** string from the client into SQL. Map selections from an allowlist to **an ORDER BY + matching seek condition pair**. For example:

| API option | ORDER BY | Seek after cursor |
| --- | --- | --- |
| NEWEST | created_at DESC, order_id DESC | (created_at, order_id) < (cursorTime, cursorId) |
| OLDEST | created_at ASC, order_id ASC | (created_at, order_id) > (cursorTime, cursorId) |
| AMOUNT_HIGH | total_amount DESC, order_id ASC | total_amount < cursorAmount OR (total_amount = cursorAmount AND order_id > cursorId) |

Each option is a complete **sort contract**. You cannot change ORDER BY without updating the cursor condition; otherwise missing/duplicate pages or broken ordering will occur.

## 10. JOIN, DISTINCT, and Aggregated Data

### 10.1. An Output Row Must Have an Appropriate Identifier

Suppose **order_item** holds multiple lines per order. The query:

~~~sql
SELECT o.order_id, o.created_at, i.product_id
FROM purchase_order AS o
JOIN order_item AS i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.order_id
WHERE o.tenant_id = 10
ORDER BY o.created_at DESC, o.order_id DESC;
~~~

can produce multiple result rows sharing **created_at** and **order_id** because one order has multiple products. Even though the order's primary key is unique, **the sort key pair is no longer unique over the joined row set**.

If an **order line** list is required, include the line identifier in the ordering, such as:

~~~sql
ORDER BY o.created_at DESC, o.order_id DESC, i.line_no ASC;
~~~

assuming **(tenant_id, order_id, line_no)** is the unique key of `order_item`. If an **order** list is needed instead of order lines, avoid a row-multiplying JOIN, or use `EXISTS` or appropriate business aggregation.

### 10.2. DISTINCT Does Not Automatically Pick a Representative Row for a Group

~~~sql
SELECT DISTINCT o.customer_id, o.order_id, o.created_at
FROM purchase_order AS o
WHERE o.tenant_id = 10;
~~~

Because `order_id` values differ, DISTINCT does not pick "one latest order per customer." When the business wants one latest order per customer, specify the order within each group:

~~~sql
WITH ranked AS (
    SELECT
        customer_id,
        order_id,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM purchase_order
    WHERE tenant_id = 10
)
SELECT customer_id, order_id, created_at
FROM ranked
WHERE rn = 1
ORDER BY created_at DESC, order_id DESC;
~~~

Here, **ROW_NUMBER()** picks the newest order within each customer group, with **order_id** breaking ties inside the group. The **outermost ORDER BY** then determines the order of the final API rows. Do not assume an ORDER BY inside a window function automatically guarantees the output order of the outer SELECT.

### 10.3. GROUP BY Results Also Need a Secondary Key When Paginated

Aggregated query per customer:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM purchase_order
WHERE tenant_id = 10
GROUP BY customer_id
ORDER BY order_count DESC, customer_id ASC;
~~~

Multiple customers can have the same **order_count**. Adding **customer_id ASC** gives grouped results a deterministic order within the tenant. When paginating **groups**, the secondary key must distinguish **result groups**, not individual orders.

## 11. Indexes Supporting Filtering, Sorting, and Secondary Keys

For the primary read path:

~~~sql
SELECT order_id, status, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

you might consider a PostgreSQL index:

~~~sql
CREATE INDEX idx_po_tenant_created_order
ON purchase_order (tenant_id, created_at DESC, order_id DESC);
~~~

How to read this:

- **tenant_id** leads because the query filters by a specific equality value.
- **created_at DESC** matches the primary sort criterion.
- **order_id DESC** matches the secondary key, avoiding an extra sort step among rows sharing `created_at` in some execution plans.

If the API frequently needs **status**, PostgreSQL supports **INCLUDE(status)** for a covering index:

~~~sql
CREATE INDEX idx_po_listing_cover
ON purchase_order (tenant_id, created_at DESC, order_id DESC)
INCLUDE (status);
~~~

When all required columns reside in the index, PostgreSQL **can** choose an index-only scan if visibility/MVCC conditions permit. Covering indexes are not always faster; they also increase storage footprint and update overhead.

**Do not create both similar-purpose indexes just because both appear in the lesson.** Choose the design based on data volume, common queries, and measurements. If the API also filters **status = 'PAID'** before sorting, an index starting with **(tenant_id, status, created_at DESC, order_id DESC)** is worth considering, though it may be less suitable for queries that do not filter by `status`.

### 11.1. A Secondary Key Does Not Automatically Make Queries Much Heavier

Adding `order_id` to ORDER BY introduces an indexing/sorting requirement, though you cannot conclude it is always slower or always faster. If a matching index exists and `order_id` is already in the index, the cost may be negligible; conversely, sorting across complex expressions can require expensive sorts.

Use **EXPLAIN (ANALYZE, BUFFERS)** when measuring in an appropriate environment:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

Inspect index scans, sorts, actual rows read, buffer counts, and latency. **EXPLAIN ANALYZE** actually executes the query; pick an appropriate environment/load and do not treat a single run on a tiny table as a production performance conclusion.

## 12. Transactions and Concurrent Changes: Limits of Deterministic Ordering

### 12.1. Each Query May Be Correct, Yet Two Pages Differ in State

In PostgreSQL under **READ COMMITTED**, SELECT queries run in different statements typically have **their own data snapshots**. In HTTP APIs, two paginated requests also typically use separate transactions. Thus, a later page's results may reflect added or removed orders.

A secondary key only guarantees the order of **the rows the query sees**. It does not keep the list fixed between two reads.

### 12.2. Keyset Reduces Top-Insertion Drift, But Does Not Create a Snapshot

Suppose the first page returns **[105, 104]**, with cursor **(09:30, 104)**. If a new order **106** is inserted chronologically at the top, the next page query using **(created_at, order_id) < cursor** still proceeds to **103, 102**, without repeating 104 just because a newer row appeared ahead of it.

However, the following cases still require business decisions:

- **INSERT with a `created_at` older than the cursor** can appear on a later page even though it did not exist when reading the first page.
- **UPDATE `created_at`** on a record can move it from before the cursor to after the cursor or vice versa, causing duplicates or omissions across the pagination journey.
- **DELETE** of a row shortens the result or shifts expected page counts.
- **Changing filter-matching attributes** such as status NEW → PAID can move rows into or out of the result set between two requests.

If a use case needs a fixed dataset for auditing or report exports, you need a consistency strategy such as a **transaction holding an appropriate snapshot throughout the job**, **materializing data into an identified snapshot/staging set**, or **filtering by an immutable data version/boundary** designed cleanly. Keeping a database transaction open across multiple HTTP scroll requests is usually poor operational practice because it pins resources and complicates recovery.

### 12.3. Cursors Are Not an Absolute Clock Either

Do not assume a **larger order_id** means it committed later, nor assume a database-generated **created_at** always reflects commit order. Sequences/identities can have gaps, transactions can commit out of ID-allocation order, and timestamps can collide.

In this example, **created_at** expresses the display rule "newest by stored timestamp," while **order_id** serves solely as a tie-breaker for deterministic ordering. If the business genuinely needs **commit order** or global event order, build a matching mechanism rather than inferring it from a secondary key.

## 13. Security and Integrity of Paginated Queries

A cursor containing the last row's ID does not prove the caller has permission to view that row. In multi-tenant systems, every page must apply the **authenticated tenant_id** and proper authorization predicates in SQL.

Scope-safe example:

~~~sql
SELECT order_id, status, created_at
FROM purchase_order
WHERE tenant_id = :authorizedTenant
  AND (created_at, order_id) < (:cursorTime, :cursorId)
ORDER BY created_at DESC, order_id DESC
LIMIT :pageSize;
~~~

This SQL uses **named parameters** for illustration; raw JDBC uses **?** or a framework translating named parameters. Never pass a `tenantId` from a free-form input and treat it as verified access rights.

Additional requirements to enforce:

- **Authorization** applies on every read; permissions can change between requests.
- If the cursor is a token carrying tenant, filter, and sort metadata, verify it matches current permissions and parameters.
- Never accept **ORDER BY** as an arbitrary SQL string from the client; use an enum/allowlist to select the sort and seek pair.
- Never return sensitive columns just to build a cursor; fetch only the necessary keys and permitted DTO fields.
- If **pageSize** is a parameter, enforce a maximum limit and validate type/range.
- Configure timeouts and connection resource controls for high-latency query paths.

**PreparedStatement** protects bound value slots from SQL injection when used properly; it does not replace authentication, authorization, data minimization, or dynamic syntax controls.

## 14. Ordering and Pagination Test Matrix

When building the repository, test at minimum the following scenarios:

| Scenario | Setup | Result to verify |
| --- | --- | --- |
| Tied sort values | 3 orders sharing `created_at` | `order_id` determines order |
| Boundary inside tied group | `pageSize = 2` within a 3-row timestamp tie | No tied-timestamp row skipped on the next page |
| Empty data | Tenant has no orders | Returns empty list, generates no next cursor |
| Exact single page | Row count equals `pageSize` | `nextCursor` is null when no more rows exist |
| One extra row | `pageSize + 1` rows | `nextCursor` taken from last visible row |
| ASC instead of DESC | `ORDER BY created_at ASC, order_id ASC` | Seek uses `>`, results in ascending order |
| Mixed directions | `total_amount DESC, order_id ASC` | Seek uses OR with `<` for amount, `>` for ID |
| NULL in sort field | Nullable `reviewed_at` | Cursor comparisons do not drop rows via UNKNOWN |
| One-to-many JOIN | One order with multiple lines | Secondary key distinguishes **output rows**, not just parent rows |
| Sort value edited between requests | `UPDATE created_at` | Evaluate consistency contract; do not assume a snapshot |
| Row inserted at head | `INSERT` newer `created_at` | Keyset continues after old cursor |
| Multi-tenant | Same `order_id` across two tenants | Authorization filter and secondary key fit the scope |
| Collation | Accented/mixed-case names | Matches collation, with ID breaking ties |
| Malformed cursor parameter | Missing fields, wrong types, or wrong version | API rejects or resets per contract |
| Query plan | Sufficiently large data, suitable index | Measure EXPLAIN, row counts, and real latency |

For ordering tests, use **data intentionally containing many duplicate values**. A test suite where every `created_at` differs cannot prove the secondary key works properly.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `ORDER BY created_at` without secondary key | Rows with equal timestamps have unguaranteed order | Append unique identifier as final criterion |
| Using `customer_id` to break ties on order lists | Multiple orders from one customer still tie | Use `order_id` or the row's unique key |
| Trusting `LIMIT 1` to pick "newest" | Picks an indeterminate row if sort is missing | `ORDER BY` timestamp + secondary key before `LIMIT` |
| Cursor holding only timestamp | Skips/duplicates rows within tied-timestamp group | Cursor stores all values of the sort key tuple |
| Mixed DESC/ASC ORDER BY with tuple `<` | Filters subsequent rows incorrectly | Write OR predicate matching each key's direction |
| Nullable column using tuple seek like NOT NULL | Rows can vanish due to UNKNOWN | Separate NULL logic per sorting policy |
| Using only parent PK after 1:N JOIN | Child rows remain tied | Add unique key of output row or avoid JOIN |
| Trusting subquery ORDER BY to sort outer query | Final output order is not guaranteed | Put ORDER BY on the outermost query |
| Assuming deterministic order stays stable across UPDATEs | Can duplicate or skip rows | Design snapshot/cursor per business needs |
| Reusing old filter's cursor with new filter | Wrong scope/order on returned page | Bind cursor to filter and sort |
| Concatenating client ORDER BY strings | SQL injection or unexpected queries | Enum/allowlist for sort and seek |
| Unbounded `pageSize` | Heavy read load, resource exhaustion | Cap maximum row count |
| Adding too many indexes without measuring | Increases storage and write cost | Run EXPLAIN and evaluate workload |

## 16. Self-Check Exercises

### Exercise 1: Three Orders at the Same Timestamp

Three orders **105**, **104**, and **103** share the same `created_at`. Write an `ORDER BY` clause so they appear in order **103, 104, 105** within this group, while newer orders precede the group.

**Suggested answer:**

~~~sql
ORDER BY created_at DESC, order_id ASC
~~~

**created_at** remains the primary descending criterion, while **order_id** serves as an ascending tie-breaker when timestamps match.

### Exercise 2: Tenant-Scoped Secondary Key

A table has PRIMARY KEY **(tenant_id, order_id)**. A cross-tenant query uses:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

Does this guarantee a total order?

**Answer:** Not necessarily, because two tenants can share the same **order_id** and **created_at**. You can use:

~~~sql
ORDER BY created_at DESC, tenant_id ASC, order_id DESC
~~~

so the final key tuple distinguishes every row.

### Exercise 3: Choosing the Keyset Predicate

An API sorts by **score DESC, id DESC** and the last row of the previous page has **score = 80, id = 50**. What is the correct next-page condition when both columns are NOT NULL?

**Suggested answer:**

~~~sql
WHERE score < 80
   OR (score = 80 AND id < 50)
~~~

If the query also has tenant and access predicates, those conditions must still be combined with AND outside the OR group.

### Exercise 4: Mixed Directions

With **ORDER BY score DESC, id ASC**, which rows follow cursor **(80, 50)**?

**Answer:**

~~~sql
WHERE score < 80
   OR (score = 80 AND id > 50)
~~~

When `score` ties, **larger IDs** follow because `id` is ASC.

### Exercise 5: Why Does OFFSET Still Duplicate?

A deterministically sorted list is **[104, 103, 102, 101]**. The first page fetches 2 rows. Before fetching page two, record 105 is inserted at the head. Why does `OFFSET 2` return `[103, 102]`?

**Answer:** OFFSET skips two **positions in the current dataset**, rather than resuming from the previous last record. After the INSERT, 103 shifts to the third position. Keyset uses row 103's key to find what follows, avoiding this type of duplication, though it still does not create a fixed snapshot.

### Exercise 6: JOIN and Output Row Identity

An order has three product lines, each with its own **line_no**. Does a query selecting those lines with only `ORDER BY o.created_at DESC, o.order_id DESC` guarantee the order of the three lines?

**Answer:** No. You can append **i.line_no ASC** when the line key is unique within an order:

~~~sql
ORDER BY o.created_at DESC, o.order_id DESC, i.line_no ASC
~~~

### Exercise 7: Distinguishing Consistency Goals

An application exports a multi-million-row financial report page by page. During export, orders may be updated. Is adding a secondary key to `ORDER BY` enough to produce a report consistent at a single point in time?

**Answer:** No. A secondary key only defines the order of rows observed by each query. If the report must correspond to a single data point in time, you must design a **snapshot** strategy, transaction scope, or versioned dataset for reporting exports.

## 17. Key Takeaways

**`ORDER BY` on a non-unique field only orders rows with distinct values; rows with equal values can still swap positions.** To obtain deterministic ordering over a result set, append a **secondary key that is genuinely unique within the output rows**, typically the primary key or the remaining portion of a composite key. With multiple sort expressions, criteria are evaluated left to right and each criterion's ASC/DESC direction must be preserved.

In pagination, **LIMIT/OFFSET** requires deterministic ordering yet can still duplicate or omit rows as data changes. **Keyset pagination** uses the full sort key as a cursor and a matching seek predicate to resume after the last row; it also requires handling NULLs, mixed sort directions, and access permissions properly. If the business requires an immutable dataset across multiple reads, an appropriate consistency strategy must be added.

For the Java persistence layer, the practical rule is **sort explicitly, break ties with a unique key, bind all values, govern pagination, and measure with real queries**.
