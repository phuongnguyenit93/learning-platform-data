# Column Order in an Index and Query Predicate Shapes

In a Java application, two SQL statements referencing fields of the same table can have vastly different execution times. A common cause is that **column order in a composite index** does not align with the query's filter predicates and sort order. Understanding how a database traverses keys in an index helps design queries that scale as record counts grow, while avoiding unnecessary indexes.

This lesson belongs to the **Indexes** section of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The material is framed in the context of designing the Java persistence boundary: choosing data models and queries, optimizing access, preserving pagination correctness, and verifying performance on realistic data. Examples use **PostgreSQL and B-tree** syntax for concreteness; key-organization principles apply to many relational systems, though optimizer rules, index support, and execution plans may vary across engines.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Explain why a composite index **(a, b, c)** is usually most useful when queries constrain the leftmost columns first.
- Distinguish equality conditions, value lists, ranges, string prefixes, negations, and column expressions, and predict index usability.
- Choose column order based on **actual query sets**, including filter predicates, **ORDER BY**, and **LIMIT**.
- Build a parameterized query in Java using stable pagination and evaluate the execution plan before deciding to keep an index.

## 2. How a Multi-Column Index Orders Data

Suppose a table has a B-tree index on **(tenant_id, status, created_at)**. Index entries can be pictured as sorted by the key tuple:

1. Compare **tenant_id** first.
2. When **tenant_id** is equal, compare **status**.
3. When the first two columns are equal, compare **created_at**.

Example keys sorted in ascending order:

~~~text
(10, 'CANCELLED', 2026-01-03)
(10, 'PAID',      2026-01-01)
(10, 'PAID',      2026-01-04)
(20, 'CANCELLED', 2026-01-02)
(20, 'PAID',      2026-01-05)
~~~

With **tenant_id = 10 AND status = 'PAID'**, the database can locate a contiguous range of matching keys and read the records chronologically. With only **status = 'PAID'**, matching keys are scattered across tenants; this index cannot easily provide a small contiguous search range. Depending on the DBMS and statistics, the optimizer may still scan the index, use a technique like skip scan, or choose another access path. Thus, **the leftmost prefix rule is a design guideline, not a claim that every query missing the leading column can never use the index**.

Three roles of a column in an index must be distinguished:

| Capability | Meaning | Example |
| --- | --- | --- |
| **Bound the search region** | Helps pinpoint the start/end positions to read in the B-tree | `tenant_id = 10`, `status = 'PAID'` |
| **Filter during read** | Can discard entries after reaching a broader region, without necessarily narrowing the initial range | `tenant_id = 10 AND created_at >= cutoff`, when `status` lies between the two columns |
| **Provide order or data** | Can avoid re-sorting or support reading columns already present in the index | `ORDER BY created_at, id`; query selects only columns present in the index |

A column that no longer narrows the search range can still be helpful for the other two capabilities. The exact execution plan depends on the optimizer.

## 3. Leftmost Prefix, Equality Conditions, and Range Conditions

Consider a B-tree index **(a, b, c)**:

| `WHERE` condition | Typical index usage |
| --- | --- |
| `a = ?` | Has prefix **a**, locates key group by `a` |
| `a = ? AND b = ?` | Locates key group by **(a, b)** |
| `a = ? AND b = ? AND c = ?` | Can bound by all three columns |
| `a = ? AND b BETWEEN ? AND ?` | Uses equality on `a` and a range on `b`; trailing `c` usually does not further narrow a simple single search range |
| `a = ? AND c = ?` | `a` bounds the search region; `c` can be checked within that region, though `b` is unconstrained |
| `b = ? AND c = ?` | Lacks prefix `a`; may require a broad scan or a different plan |
| `a IN (?, ?) AND b = ?` | Can be processed as multiple lookup branches; not identical to a single equality value for `a` |

A pragmatic rule for range-search queries is **equality conditions on the prefix first, then the range column**. For example, with **(tenant_id, status, created_at)**:

~~~sql
WHERE tenant_id = 10
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-02-01 00:00:00+00'
~~~

The database can bound the scan region by tenant, then status, then timestamp. Conversely:

~~~sql
WHERE tenant_id = 10
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
~~~

with the same index lacks a predicate on **status**, causing records of multiple statuses within the tenant to interleave before **created_at** is considered. When this query is common, an index **(tenant_id, created_at)** is usually a better fit.

**Note on columns after a range predicate:** The statement "once a range condition appears, all subsequent columns are useless" is false. For instance, `(tenant_id, status, created_at DESC, id DESC)` can still return data in **(created_at DESC, id DESC)** order after filtering by tenant and status, even with a range predicate on **created_at**. What is typically restricted is the ability of columns after the range to **further narrow the search region**, not every use of those columns.

## 4. Order Query Case Study: Choosing Index Order by Query

Suppose a multi-tenant system has the table:

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    status       TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);
~~~

An operations screen needs to display the **50 newest PAID orders of a tenant** within a time window:

~~~sql
SELECT id, status, created_at, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-02-01 00:00:00+00'
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

A reasonable candidate:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

This structure is deliberate:

- **tenant_id** and **status** are two equality predicates that jump to the target key group.
- **created_at DESC** supports scanning newest orders first while also serving the time range.
- **id DESC** provides deterministic ordering when multiple orders share **created_at**; this matters for pagination.
- **LIMIT 50** enables early stopping once enough matching records are found; actual savings depend on the plan, predicates, and data distribution.

Visualizing the query path:

~~~text
Index (tenant_id, status, created_at DESC, id DESC)
          |         |           |              |
      equality   equality    range +       tie-breaker
                             sorting        sort key
~~~

This does not mean it is a good index for every query on **orders**. If another screen lists all newest orders **regardless of status**:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = 10
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

then `(tenant_id, status, created_at DESC, id DESC)` orders records by **status before created_at**. It does not guarantee all statuses are interleaved chronologically as requested. An index aligned with this need is:

~~~sql
CREATE INDEX idx_orders_tenant_recent
ON orders (tenant_id, created_at DESC, id DESC);
~~~

The two indexes serve different needs. Keep both only if query volume, measured performance, and write costs justify doing so.

### When Should Two Equality Columns Swap Order?

For example, **(tenant_id, status, created_at)** and **(status, tenant_id, created_at)** can both bound a query that always passes **tenant_id = ? AND status = ?**. Putting the "most selective column" first **is not an immutable rule**. Look at what other queries use the prefix **tenant_id** or **status** alone; in multi-tenant systems, tenant filtering is usually a pervasive access path and also a data boundary that must be consistently enforced.

## 5. How `WHERE` Predicate Shapes Change B-tree Usability

| Predicate shape | Characteristics and guidance |
| --- | --- |
| **=** | Usually best suited for fixing leading columns in a composite key |
| **IN (...)** | Can expand into multiple values/branches; effectiveness depends on list length, statistics, and accompanying predicates |
| **>, >=, <, <=, BETWEEN** | Forms range conditions; typically placed after equality columns. **BETWEEN** is inclusive on both ends, so for timestamps **>= start AND < end** is usually preferred |
| **IS NULL** | Many B-tree implementations, including PostgreSQL, store `NULL` keys and can search for `NULL`; still verify statistics and plans |
| **<> / != / NOT IN** | Usually poor at narrowing to a small region if most of the table matches; do not assume an index scan will be fast |
| **LIKE 'abc%'** | Prefix matching can use a B-tree with appropriate collation/operator class settings; verify per DBMS |
| **LIKE '%abc' or '%abc%'** | Standard B-trees cannot jump directly to substring starts; consider full-text or trigram indexes when substring search is needed |
| **OR** across multiple columns | Optimizer may combine multiple indexes, use bitmaps, or scan the table; a single composite index is not guaranteed to handle it optimally |
| **Functions/casts on columns** | Can prevent conditions from directly using the raw key order; consider rewriting the condition or an expression index |

### 5.1. Timestamp Example

The following predicate directly transforms the **created_at** column:

~~~sql
-- PostgreSQL example: the column is cast to DATE.
WHERE created_at::date = DATE '2026-01-15'
~~~

A standard B-tree index on **created_at** does not pre-store the expression result **created_at::date**. If the business defines days in **UTC**, convert the day into a half-open interval on the raw column:

~~~sql
WHERE created_at >= TIMESTAMPTZ '2026-01-15 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-01-16 00:00:00+00'
~~~

The half-open interval **[day_start, next_day_start)** avoids missing sub-second timestamps and removes the need to guess the "end-of-day instant." If the business uses a time zone other than UTC, convert **both local day boundaries** accurately to absolute instants; a day with daylight saving transitions may not be exactly 24 hours long.

When querying by a fixed expression is truly necessary, PostgreSQL also supports an **expression index**, though the query expression must match the index and DBMS rules. Do not add an expression index merely to patch a query that can be expressed as a simple range predicate.

### 5.2. `IN` Conditions and Sort Order

With the index **(tenant_id, status, created_at DESC)**, the clause:

~~~sql
WHERE tenant_id = 10
  AND status IN ('NEW', 'PAID')
ORDER BY created_at DESC
~~~

can retrieve data from multiple **status** groups. Each group is sorted by time, yet merging the two groups is **not automatically** globally ordered by time. The optimizer may have to sort or merge results. Do not treat a multi-value **IN** as equivalent to a single **=** when assessing **ORDER BY** support.

## 6. Combining `WHERE`, `ORDER BY`, and `LIMIT`

For an index to serve both filtering and output ordering simultaneously, **both key order and preceding fixed predicates** must be examined.

With the index **(tenant_id, status, created_at DESC, id DESC)**:

| Query | Observation |
| --- | --- |
| `tenant_id = ? AND status = ?; ORDER BY created_at DESC, id DESC` | Suitable for reading in exact order from the bounded key group |
| `tenant_id = ?; ORDER BY created_at DESC, id DESC` | `status` is not fixed, so tenant-wide chronological order is not guaranteed by this index |
| `tenant_id = ? AND status = ?; ORDER BY created_at ASC, id ASC` | PostgreSQL can scan the B-tree backward to invert both directions simultaneously |
| `tenant_id = ? AND status = ?; ORDER BY created_at DESC, id ASC` | Mixed directions differ from the key definition; may require a mixed-direction index or an extra sort step |
| `tenant_id = ? AND status = ?; ORDER BY total_amount DESC` | `total_amount` is not part of key order; usually requires a sort or another index |

The DBMS may support **backward scan**, **incremental sort**, or equivalent plan options. When **NULL** values, collations, or expressions appear in `ORDER BY`, check the exact ordering rules carefully.

### Stable Pagination With Keyset

Pagination like **OFFSET 100000 LIMIT 50** still has to process a large number of entries before the target page, even with a suitable index. For continuously growing datasets, **keyset/cursor** pagination is usually preferable when users primarily click "next/load more."

First page:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

Suppose the last record on the first page has **created_at = :lastCreatedAt** and **id = :lastId**. In PostgreSQL, the next page can use a tuple comparison:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

Named parameter syntax shown here is common in JPA/Spring Data; in plain JDBC, replace with **?** placeholders. Because both **created_at** and **id** are **NOT NULL** and sorted descending, the tuple comparison **<** means "comes after the cursor" in this order. Other DBMSs may require rewriting the condition or have different optimization behaviors.

Always pass **tenant_id** and all filter conditions from the previous page, and store both components of the cursor. Using **created_at** alone risks skipping or duplicating records with identical timestamps. Keyset pagination still needs a consistent rule for records inserted or modified between fetches; when a fixed data snapshot is required, combine it with an appropriate snapshot/transaction mechanism per business rules.

## 7. Bringing Queries Into Java Safely and Type-Correctly

The persistence layer should pass predicates as **parameters**, never concatenating user-supplied strings into SQL. The JDBC example below matches the index for the screen searching orders by status and time:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record OrderSummary(
            long id,
            String status,
            OffsetDateTime createdAt,
            BigDecimal totalAmount
    ) {}

    public List<OrderSummary> findRecent(
            long tenantId,
            String status,
            OffsetDateTime fromInclusive,
            OffsetDateTime toExclusive,
            int pageSize
    ) throws SQLException {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be within [1, 100]");
        }

        String sql = """
            SELECT id, status, created_at, total_amount
            FROM orders
            WHERE tenant_id = ?
              AND status = ?
              AND created_at >= ?
              AND created_at < ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        List<OrderSummary> result = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setString(2, status);
            statement.setObject(3, fromInclusive);
            statement.setObject(4, toExclusive);
            statement.setInt(5, pageSize);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    result.add(new OrderSummary(
                            rows.getLong("id"),
                            rows.getString("status"),
                            rows.getObject("created_at", OffsetDateTime.class),
                            rows.getBigDecimal("total_amount")
                    ));
                }
            }
        }
        return result;
    }
}
~~~

This sample assumes Java supports **text blocks/records** and PostgreSQL JDBC supports mapping **TIMESTAMPTZ ↔ OffsetDateTime**. Production applications must also authorize tenant access before calling the repository, validate date ranges, bound page sizes, and classify connection/query errors per the persistence layer policy. **Indexes improve speed; indexes do not replace access control or error handling.**

When using an ORM such as JPA, still inspect the final SQL emitted by the ORM, especially with dynamic queries, eager loading, joins, pagination, and type conversions. Repository method names do not tell you whether the query actually uses an index.

## 8. When One Index Isn't Enough: Balancing Reads, Writes, and Size

### 8.1. Different Query Patterns May Need Different Keys

| Frequent requirement | Candidate index |
| --- | --- |
| A tenant's orders for one status, newest first | **(tenant_id, status, created_at DESC, id DESC)** |
| All orders of a tenant, newest first | **(tenant_id, created_at DESC, id DESC)** |
| A customer's order history within a tenant | **(tenant_id, customer_id, created_at DESC, id DESC)** |
| Price range search within a category | **(category_id, price, id)** on an appropriate products table |

Do not create all four indexes based merely on a suggestion table. Measure frequency, returned row counts, target latency, value distribution, and write overhead. Every **INSERT**, **UPDATE** of an indexed column, or **DELETE** can create index maintenance work, consume storage, and affect cache behavior.

### 8.2. Covering Index and `INCLUDE` Columns

PostgreSQL allows storing columns solely for returning results without making them part of the key's sort order:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent_cover
ON orders (tenant_id, status, created_at DESC, id DESC)
INCLUDE (total_amount);
~~~

If a query needs only these columns, the DBMS **may** choose an index-only scan. In PostgreSQL, whether heap reads are actually avoided also depends on the MVCC visibility map; `INCLUDE` also enlarges the index. Treat this as a **replacement** candidate for the equivalent index without `INCLUDE` once measurements prove a benefit, rather than keeping both by default.

### 8.3. Partial Index and Parameterized Queries

If most traffic reads only paid orders and that group is a small fraction, PostgreSQL supports conditional indexes:

~~~sql
CREATE INDEX idx_orders_paid_recent
ON orders (tenant_id, created_at DESC, id DESC)
WHERE status = 'PAID';
~~~

This index contains only rows with **status = 'PAID'**. The optimizer must prove the query satisfies the partial index predicate; when `status` is passed as a parameter and PostgreSQL picks a **generic plan**, that proof is not always possible. Therefore, test with the exact way the application sends queries and with typical parameter values.

## 9. Verifying With Execution Plans

An index design is a **hypothesis to measure**, not proof that a query will be fast. On a test database with realistic data volume and distribution:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, created_at, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-02-01 00:00:00+00'
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

**EXPLAIN ANALYZE actually executes the statement**, so run it in an appropriate environment with controlled load. When reading the output, focus on:

- **Index Scan / Index Only Scan / Bitmap Heap Scan / Seq Scan:** which access path PostgreSQL chose; sequential scan is sometimes better when the table is small or the query retrieves a large fraction of records.
- **Index Cond** vs. **Filter:** which predicates bounded/filtered in the index access path, and which were only filtered afterward.
- **Sort:** whether a sort step occurred because the key order did not match; row counts and memory/disk used for sorting.
- **actual rows, loops, actual time, Buffers:** actual work and data read; compare against estimates to spot stale statistics or uneven distributions.
- **Parameter values and data skew:** very large tenants, common statuses, and small tenants may receive different plans. Measure both typical cases and worst cases.

An evaluation process can proceed as follows:

1. Record the actual slow query, actual SQL, data size, call frequency, and latency target.
2. Inspect the current plan; record sorts, scanned rows, returned rows, and I/O.
3. Propose column order from **WHERE + ORDER BY + LIMIT**; create one candidate index in a test environment.
4. Re-measure with the same dataset and parameters, including while data is actively updated; observe impact on other queries and write speed.
5. Deploy the index only when measured benefits are meaningful; monitor performance and storage afterward.

If **Index Scan** does not appear, that alone does not prove the index is wrong: small tables, low query selectivity, stale statistics, incompatible expressions, parameter types, or random I/O cost can all lead the optimizer to pick another plan.

## 10. Common Design Mistakes

1. **Putting range-filtered columns ahead of frequently used equality predicates.** For example, favoring **(created_at, tenant_id)** for a screen that always filters by tenant and date range can enlarge the scan range compared to **(tenant_id, created_at)**.
2. **Looking only at `WHERE` and ignoring `ORDER BY`.** An index with `status` before `created_at` cannot sort all of a tenant's orders chronologically.
3. **Mechanically applying "most selective column first."** With multiple equality conditions, real effectiveness also depends on which queries use each prefix and on sorting needs.
4. **Treating a range condition as the end of all utility.** Trailing columns can still serve sorting, extra filtering, or covering payload needs.
5. **Applying functions directly to key columns when a range condition is possible.** Casting `created_at` to a date can defeat standard B-tree lookups.
6. **Paginating by a single non-unique column.** When multiple rows share `created_at`, ordering without `id` is unstable.
7. **Adding batches of overlapping indexes without measuring.** Indexes consume storage, cache, and write cost; a read-optimized setup is not necessarily optimal overall.
8. **Relying on assumed safety from indexes or UI filters.** The application must enforce tenant permissions in the business/data-access layer and parameterize SQL.

## 11. Self-Check

**Scenario A.** An index **(department_id, salary, employee_id)** exists. A query filters **department_id = ? AND salary BETWEEN ? AND ?**, then sorts by **salary ASC, employee_id ASC**. What can the index support?

**Answer hint:** The equality condition fixes the department; `salary` bounds the range; ordering by `salary` then `employee_id` can be read straight from the index, avoiding a sort depending on the plan. **employee_id** does not necessarily narrow the `salary` range further, yet it helps provide deterministic sorting.

**Scenario B.** An index **(tenant_id, status, created_at DESC)** exists. A query filters **tenant_id = ?** and fetches the 20 newest orders **regardless of status**. Can you assume the index provides `ORDER BY created_at DESC`?

**Answer hint:** No. Keys are grouped by `status` first, so they do not form a single chronological sequence for the tenant. Consider **(tenant_id, created_at DESC, id DESC)** if this query shape is important.

**Scenario C.** The query **WHERE tenant_id = ? AND status IN ('NEW', 'PAID') ORDER BY created_at DESC LIMIT 30** is proposed to run on **(tenant_id, status, created_at DESC)**. What should be checked?

**Answer hint:** The two status groups may have to be merged and re-sorted by `created_at`; check for Sort/Merge steps, rows read, filter ratio, and cost relative to alternatives.

**Scenario D.** Someone asks to add both **(tenant_id, status, created_at)** and **(status, tenant_id, created_at)** because "both leading columns are very selective." How should you respond?

**Answer hint:** Analyze which prefixes queries actually use, their frequency, `ORDER BY`, and execution plans. If most queries always constrain both columns, the two indexes overlap heavily in purpose; adding both without measuring increases write overhead.

## 12. Persistence Design Takeaways

With composite B-trees, start from **actual query shapes**: which columns are equality-fixed, which form ranges, how results must be sorted, whether there is a `LIMIT` or pagination, and how data is distributed. From there, propose key order, write SQL to align with the index, and **verify with plans and measurements**. Column order determines which key regions can be reached efficiently; alignment among **WHERE, ORDER BY, and Java application access patterns** determines real-world benefit in production systems.
