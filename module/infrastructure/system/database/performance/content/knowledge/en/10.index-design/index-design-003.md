# Combining Equality Predicates, Range Predicates, and Sort Order

A composite index can help a database filter data and return results in the required order within a single access path. To design indexes effectively, you need to understand how equality predicates, range predicates, and sort clauses (`ORDER BY`) interact with index column order. Placing the right columns in the right positions can reduce pages read, eliminate sort steps, and support pagination; placing them in the wrong order can cause the index to be only partially used or force the DBMS to read large amounts of data anyway.

This content belongs to the **Index Design** chapter of the DATABASE_PERFORMANCE module. The module instills a database performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanics. Therefore, index design must begin with actual query patterns and workloads, and then be verified with execution plans, rows read, latency, and write impact.

## 1. Composite Index Structure

In a composite B-tree index, keys are ordered from the first column to the next. Think of an index on `(customer_id, status, created_at)` as sorted lexicographically:

1. First by `customer_id`.
2. Among rows sharing the same `customer_id`, next by `status`.
3. Among rows sharing both `customer_id` and `status`, next by `created_at`.

This ordering creates contiguous key regions. If a query fixes the values of the first and second columns, the database can locate the corresponding region and read in `created_at` order. If it filters only by `status` without a predicate on `customer_id`, matching `status` values can be scattered across many regions, so the index generally cannot support a direct lookup as efficiently as an index starting with `status`.

Example index creation:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at);
~~~

This index can be useful for queries filtering on `customer_id`, or on both `customer_id` and `status`. It can also provide `created_at` ordering when leading columns are fixed by suitable predicates. Actual effectiveness depends on the DBMS, statistics, selectivity, and how queries consume the results.

### The Leftmost Prefix Rule

In a B-tree composite index, leading columns play a decisive role in defining the key region to read. An index `(A, B, C)` typically supports filter patterns such as:

- `A = ...`
- `A = ... AND B = ...`
- `A = ... AND B = ... AND C = ...`
- `A = ... AND` a range predicate on `B`, depending on the operator and key ordering.

Queries filtering only on `B` or `C` generally cannot pinpoint an equivalent contiguous region as when a predicate on `A` is present. Some DBMSs offer skip scan or other mechanisms that can exploit the index in certain cases, but you should not assume that capability is always available or cheap.

The leftmost prefix rule is a useful mental model for B-trees; other index types such as hash, bitmap, full-text, spatial, or specialized indexes follow different rules.

## 2. Equality Predicates and Range Predicates

Equality predicates specify an exact value for a column, for example:

~~~sql
WHERE customer_id = ?
  AND status = ?
~~~

Range predicates select an interval of values, for example:

~~~sql
WHERE created_at >= ?
  AND created_at < ?
~~~

Equality predicates typically establish an exact key prefix. Once leading columns are fixed by equality, the DBMS can seek a contiguous slice on the next column. Consequently, a common B-tree design pattern places equality columns first, followed by a range column, and then columns that can serve sorting or query covering.

This is a starting point, not a rigid formula for every query. Evaluate the different access patterns in the workload, leftmost prefix reusability, and how the optimizer actually uses the index.

### Example: Equality Combined with Range

Consider a query fetching paid orders for a customer within a time window:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
  AND status = 'PAID'
  AND created_at >= ?
  AND created_at < ?;
~~~

A suitable candidate index to test is:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at);
~~~

The first two columns are matched by equality; `created_at` defines the time range to read. The DBMS can seek the key region corresponding to the customer and status, then scan the time interval within bounds. This typically reduces rows read compared to an index on `customer_id` alone or a full table scan.

The predicate `created_at < ?` expresses a half-open interval `[from, to)`. This form is generally convenient for contiguous time ranges because you avoid manually computing end-of-day timestamps down to millisecond or microsecond precision. Data types and time zones must still be handled consistently.

### Columns After a Range Predicate

In a B-tree, once a column is used for a range predicate, subsequent columns generally do not narrow a contiguous key region in the simple way leading equality columns do. However, depending on the DBMS and index structure, they can still be used to evaluate predicates directly within the index, reduce table accesses, or support covering.

Example index:

~~~sql
CREATE INDEX idx_orders_customer_created_status
ON orders (customer_id, created_at, status);
~~~

This index can fit `customer_id = ?` with a `created_at` range, while entries within that region are ordered by `created_at` and then `status`. The predicate `status = 'PAID'` can be checked while reading index entries, though placing `status` after the range column does not necessarily bound the time range being scanned.

Do not conclude that every column placed after a range column is useless. Distinguish three possibilities: whether the column helps define the start/end bounds of the scan range; whether it can be checked inside the index; and whether it helps return results in the required order.

## 3. Coordinating Equality Predicates with Column Order

When a query has multiple equality predicates, the order among equality columns can be more flexible than the placement of the range column. Consider these two indexes:

~~~sql
CREATE INDEX idx_a
ON orders (customer_id, status, created_at);

CREATE INDEX idx_b
ON orders (status, customer_id, created_at);
~~~

For a query with both `customer_id = ?` and `status = ?`, both column orders can fix a two-column equality prefix and continue with `created_at`. However, they are not equivalent across all queries:

| Query Pattern | Index Starting with customer_id | Index Starting with status |
| --- | --- | --- |
| Filter by customer_id | Has matching prefix | Typically lacks matching leftmost prefix |
| Filter by status | Typically lacks matching leftmost prefix | Has matching prefix |
| Filter both with equality | Can use first two columns | Can use first two columns |
| Filter both and sort by created_at | Can support ordering after both equality predicates | Can support ordering after both equality predicates |

Therefore, do not mechanically apply the rule "the highest-selectivity column always goes first." Consider the queries that need support, which columns appear independently, join predicates, data partitioning, prefix reusability, and index maintenance costs. Selectivity remains important to the cost model, but it does not dictate column order in every situation.

### When an Equality Column Is Not Always Present

Suppose a workload has two patterns:

~~~sql
-- Pattern A: customer views all their orders
SELECT order_id, created_at
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC;

-- Pattern B: staff looks up orders by status
SELECT order_id, created_at
FROM orders
WHERE status = ?
ORDER BY created_at DESC;
~~~

An index `(customer_id, status, created_at)` does not automatically serve Pattern B well because it lacks a predicate on the leading column. An index `(status, customer_id, created_at)` does not automatically serve Pattern A well either. If both patterns are critical, you may need two separate indexes, or you may need to revise the query or data design after measuring the workload and evaluating write overhead.

Do not create indexes for every conceivable column combination. Every index increases storage footprint, write cost, maintenance work, and statistics update time. Target the highest-impact patterns based on frequency, total execution time, latency, and business criticality.

## 4. Combining Range with ORDER BY

Range predicates and sort order frequently appear together in history screens, transaction lists, or time-based reports. Index column order determines whether the DBMS can both bound the range and return results in the required order.

Consider the query:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
  AND created_at >= ?
  AND created_at < ?
ORDER BY created_at DESC;
~~~

Index:

~~~sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);
~~~

After finding the right `customer_id`, the DBMS can scan the `created_at` slice in the appropriate direction and emit rows in chronological order. Some DBMSs can scan a B-tree backward to satisfy `DESC` even if the index was created with the default `ASC`; confirm capability and cost on your specific platform.

### When the Sort Column Follows an Unconstrained Column

Suppose the index is `(customer_id, status, created_at)` and the query is:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC;
~~~

Because `status` is not constrained, entries within the customer's region are ordered by `status` first and only then by `created_at`. The result is not globally sorted by `created_at`. The DBMS may need to sort or pick another index.

If queries always constrain both `customer_id` and `status` with equality, the trailing `created_at` column can support `ORDER BY`. Once the `status` predicate is omitted, the sort order may no longer be satisfied.

### Range on a Preceding Column and Ordering on a Trailing Column

Consider index `(customer_id, status, created_at)` with the query:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = ?
  AND status >= ?
ORDER BY created_at DESC;
~~~

After fixing `customer_id`, the DBMS must read a range of `status` values. Within that range, rows are grouped by `status` first and then by `created_at`. Because `status` varies, `created_at` order is not a global order across the entire result set. A sort step may still be necessary.

If the business requirement calls for global time ordering within a customer, an index `(customer_id, created_at)` may be a better fit for both access path and `ORDER BY`, with the `status` predicate evaluated as a residual filter. Which option does less total work depends on the fraction of rows matching `status`, pages read, and sort cost.

Key principle to remember: a column following a range column can assist with filtering or covering, but it does not automatically provide a global sort order on that column.

## 5. ASC, DESC Ordering and Multi-Column Sorts

Indexes can declare a sort direction per column. Direction matters when a query requires mixed sort directions, for example:

~~~sql
ORDER BY created_at DESC, order_id ASC
~~~

A B-tree can be scanned forward or backward. Scanning backward generally reverses the direction of the entire key order; it cannot always substitute for an arbitrary mixed direction. When `created_at DESC, order_id ASC` is required, an index with matching directions per column can avoid sorting, subject to DBMS support.

Illustrative example:

~~~sql
CREATE INDEX idx_orders_customer_time_id
ON orders (customer_id, created_at DESC, order_id ASC);
~~~

With an equality predicate on `customer_id`, this index has a trailing order matching `created_at DESC, order_id ASC`. Verify syntax and per-column sort direction support in the DBMS you use.

### Stable Sorting When Values Tie

With only `ORDER BY created_at DESC`, multiple orders can share the exact same timestamp. Without a secondary tie-breaker, the ordering among rows with identical timestamps is not guaranteed. In pagination, this can cause rows to appear twice or be skipped between requests as data changes.

You can add a unique key as a secondary sort criterion:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

And design a matching index:

~~~sql
CREATE INDEX idx_orders_customer_time_order
ON orders (customer_id, created_at DESC, order_id DESC);
~~~

`order_id` establishes a deterministic order within groups sharing the same `created_at`, provided it is genuinely unique within the dataset scope. The tie-breaker rule must align with pagination logic and business semantics.

### NULLs and Collations

NULL ordering (`NULLS FIRST`/`LAST`) and string comparison rules by collation can differ across DBMSs or configurations. If a query requires specific NULL or string ordering, verify that the index shares the exact same ordering rules. An index with an incompatible key order may fail to eliminate a sort.

## 6. Pagination and Top-N Queries

A common workload fetches the latest 20, 50, or 100 records:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

An index `(customer_id, created_at DESC, order_id DESC)` lets the DBMS locate the customer's key region and read initial rows in the required order. When the index matches and the optimizer chooses it, the DBMS can stop after retrieving 50 rows, reducing data read and avoiding sorting the entire result set.

### Deep OFFSET

With `OFFSET`-based pagination:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 50 OFFSET 50000;
~~~

Even when the index provides the sort order, the DBMS may still have to traverse and discard tens of thousands of rows before returning the next 50. Cost grows with page depth.

Keyset pagination uses the last values of the previous page as a cursor anchor:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = ?
  AND (
    created_at < ?
    OR (created_at = ? AND order_id < ?)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

With a matching index on `(customer_id, created_at DESC, order_id DESC)`, the query can resume near the previous page's key position instead of skipping over all prior rows. The continuation condition syntax must match sort directions, data types, and NULL handling. For multiple columns, the lexicographic comparison can be written as a row-value comparison if supported by the DBMS, or expanded into equivalent `OR` branches.

Keyset pagination does not fit every UI. It typically requires passing a cursor/last-item anchor, makes jumping directly to arbitrary page numbers difficult, and requires deciding how to handle newly inserted records while a user browses. Indexes and queries must be designed together with pagination semantics.

## 7. IN, OR, and Multiple Key Regions

A single equality predicate typically pinpoints one key region. An `IN` predicate can correspond to multiple equality values:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = ?
  AND status IN ('PAID', 'SHIPPED')
ORDER BY created_at DESC;
~~~

With an index `(customer_id, status, created_at)`, the DBMS can read the region for each `status`. However, each region is sorted independently by `created_at`; concatenating those regions does not automatically produce a global `created_at` ordering. The DBMS may use a merge, a sort, or another access path.

If the query requires global `created_at` ordering and `status` has multiple values, `(customer_id, created_at)` may be better aligned for ordering while `status` is filtered afterward. Which option reduces total work depends on the selectivity of `status` and rows read.

`OR` predicates across different columns can also lead to multiple access branches, bitmap/index merges, or table scans. Execution strategy depends on the optimizer and DBMS. Do not assume that an index containing all columns in an `OR` clause will always produce a single efficient seek.

## 8. Query Covering and INCLUDE Columns

Beyond columns used for seeking and sorting, a query may require extra columns for output. If the index already contains all required data, some DBMSs can perform an index-only scan or covering index access, reducing table lookups.

Example:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
  AND status = ?
ORDER BY created_at DESC
LIMIT 50;
~~~

`customer_id`, `status`, and `created_at` can serve as index key columns. `order_id` and `total_amount` may be needed for output. Some DBMSs support `INCLUDE` columns or non-key payload columns to cover queries; syntax and index-only conditions vary by platform.

Do not move every `SELECT` column into the key portion. Wider keys inflate index size, fit fewer entries per cache page, and raise write costs. When `INCLUDE` is available, evaluate payload columns separately from key columns. An index-only scan may also still require visibility checks or table reads in certain DBMSs, so it never unconditionally guarantees zero table access.

## 9. How to Choose Column Order for a Workload

Rather than designing an index from a single isolated SQL query, group common query patterns and identify shared structure. A practical process:

1. **Collect the workload:** gather fingerprints, call counts, total time, p95/p99, rows read, filter predicates, and `ORDER BY` clauses.
2. **Group query patterns:** classify queries by equality columns, range columns, sort columns, `JOIN`s, and `LIMIT`.
3. **Identify shared prefixes:** find columns commonly fixed by equality and queries that rely on partial prefixes independently.
4. **Place range columns:** identify the primary range predicate and check whether it matches the first sort column.
5. **Check result ordering:** verify whether `ORDER BY` is preserved after constrained columns or broken by an unconstrained intermediate column.
6. **Evaluate selectivity:** use statistics and actual distributions to estimate rows to read across parameter groups.
7. **Evaluate covering:** add output columns only when table-lookup savings outweigh the extra index size.
8. **Measure and compare:** inspect execution plans, logical/physical reads, sorts, actual row counts, latency, and write impact.
9. **Monitor post-deployment:** watch overall workload, storage footprint, maintenance duration, and related queries.

### Do Not Choose Columns by Selectivity Alone

Selectivity indicates whether a predicate retains a small or large fraction of data. Highly selective predicates eliminate many rows and can make index access effective. Yet in a composite index, column order also depends on:

- Which queries need to filter on individual columns independently.
- Which columns are most often fixed by equality.
- Which range column bounds the primary scan interval.
- How `ORDER BY` and `LIMIT` need to be satisfied.
- Whether `JOIN`s use the column as a lookup key.
- Leftmost prefix reusability across queries.
- Index update cost on `INSERT`, `UPDATE`, and `DELETE`.

For instance, `status` may have only a few values and low selectivity, whereas `customer_id` has many values. If every critical query filters both by equality, either column order may work for that pattern. However, if many queries filter only by `customer_id`, placing `customer_id` first is generally more useful. Decisions must reflect the full query set, not just each column's distinct value count.

## 10. Reading Execution Plans to Confirm Correct Index Usage

After creating or modifying an index, inspect execution plans with representative parameters. An existing index does not guarantee the query will use it; the optimizer may choose a scan or another index if estimated cost is lower.

Things to inspect:

- Whether the index appears in the access path and at which operator.
- Which predicates act as seek/range scan bounds.
- Which predicates apply only as residual filters after reading.
- Whether a Sort or Top-N Sort operator remains.
- Whether table lookups are needed to retrieve extra columns.
- Whether estimated rows are close to actual rows.
- Whether page reads or logical reads decrease.
- Whether lookups, loops, key lookups, or bookmark lookups increase.
- How CPU time, elapsed time, and waits change.

For example, if a plan uses `(customer_id, status, created_at)` yet still performs a sort, verify whether the query fixes both `customer_id` and `status`, whether `ORDER BY` matches `created_at`, whether `ASC`/`DESC` directions are compatible, and whether an unconstrained key column precedes the sort column.

If a query uses the index yet still reads too many rows, check range bounds, residual predicates, selectivity, statistics, and data distribution. If the optimizer avoids the index, compare scan cost versus index access cost; a small table or a predicate returning most of the table can make a scan genuinely cheaper.

## 11. Costs and Risks of Adding Composite Indexes

Composite indexes can accelerate reads, but they carry costs:

- **Storage:** extra key columns widen each index entry and enlarge storage footprint.
- **Data writes:** `INSERT` must add entries; `UPDATE` on key columns may relocate or rewrite entries; `DELETE` must remove entries.
- **Cache:** large indexes occupy buffer pool memory, potentially evicting other hot data.
- **Maintenance:** creating, rebuilding, vacuuming, or reorganizing indexes consumes I/O, CPU, and time depending on the DBMS.
- **Contention:** index updates can increase locks, latches, or page contention depending on structure and concurrency.
- **Redundancy:** multiple indexes sharing similar prefixes can multiply write and administrative overhead for little extra gain.

Do not keep an index merely because it was used in a test query. Consider actual frequency, total time saved, other queries benefiting, write cost, and storage. An index serving a once-a-day report may not be worth keeping if it slows down millions of writes, unless the report has critical business requirements.

## 12. Consolidated Example: Customer Order Listing

An application has three query patterns:

**Pattern A – Latest orders for a customer**

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

**Pattern B – Paid orders for a customer within a time range**

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
  AND status = 'PAID'
  AND created_at >= ?
  AND created_at < ?
ORDER BY created_at DESC, order_id DESC;
~~~

**Pattern C – Staff lookup of orders by status**

~~~sql
SELECT order_id, created_at
FROM orders
WHERE status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 100;
~~~

An index `(customer_id, status, created_at, order_id)` can support Pattern B when the first two columns are fixed by equality, but it does not automatically support `ORDER BY` for Pattern A because `status` is unconstrained. Nor does it provide a matching leftmost prefix for Pattern C, which filters only on `status`.

One candidate layout to investigate is:

~~~sql
CREATE INDEX idx_orders_customer_time
ON orders (customer_id, created_at DESC, order_id DESC);

CREATE INDEX idx_orders_status_time
ON orders (status, created_at DESC, order_id DESC);
~~~

The first index can support Pattern A and Pattern B in chronological order; Pattern B's `status` predicate can be checked as a filter. The second index can support Pattern C. A third index starting with `(customer_id, status, created_at, order_id)` might reduce rows read for Pattern B if `status` is highly selective and workload measurements show a substantial benefit, though it would increase write cost and storage.

You cannot decide the right number of indexes from three SQL queries alone. Collect frequency, total time, p95/p99, rows read, read/write ratio, and current execution plans. Then test each option on representative data, measure all three patterns alongside write operations, and pick the configuration with the best overall trade-off.

## 13. Common Mistakes

- **Putting every column in the index:** widens the index, wastes storage, and inflates write cost.
- **Assuming the highest-selectivity column must always lead:** overlooks leftmost prefixes and queries filtering on subsets of columns.
- **Placing a range column ahead of everything else:** can prevent trailing equality columns from narrowing the key range.
- **Placing the ORDER BY column after an unconstrained column:** the index sorts by the intermediate column first, failing to provide the desired global order.
- **Assuming columns after a range column are useless:** trailing columns can still help with residual filtering, covering, or secondary ordering in some patterns.
- **Treating IN identically to a single equality:** multiple key ranges may require merging or sorting to achieve global order.
- **Ignoring ASC/DESC directions, NULLs, and collations:** the plan may still require a sort step.
- **Omitting a tie-breaker for pagination:** results in unstable ordering when rows share identical sort keys.
- **Testing only read queries:** fails to measure `INSERT`, `UPDATE`, `DELETE`, and index maintenance overhead.
- **Assuming an index will always be used simply because it exists:** the final choice still depends on the cost model and statistics.

## 14. Key Takeaways to Remember

- Composite B-trees are sorted by column order; leftmost prefixes determine which key regions can be sought efficiently.
- Equality predicates typically establish a fixed prefix; the next range column typically defines the scan interval.
- Columns after a range column can still aid predicate evaluation or covering, but they do not automatically narrow the scan range or provide global ordering.
- `ORDER BY` is supported effectively when preceding columns are fixed and column order/sort directions are compatible.
- Order among equality columns should be chosen based on the full workload and prefix reusability, not a simplistic selectivity rule.
- `IN`, `OR`, `NULL`, collations, and `ASC`/`DESC` directions can all affect whether sorting can be avoided.
- Deep pagination should be evaluated carefully; keyset pagination can cut cost when a stable continuation key exists.
- Covering indexes can reduce table lookups at the expense of larger size and higher write overhead.
- Always verify execution plans, estimated/actual rows, reads, latency, and write workload impact after making changes.

Coordinating equality predicates, range predicates, and sort order is foundational to designing composite indexes aligned with how applications access data. By understanding B-tree lexicographic ordering and clearly identifying constrained prefix columns, range-defining columns, and required result ordering, engineering teams can build targeted indexes and prove their effectiveness with concrete metrics.
