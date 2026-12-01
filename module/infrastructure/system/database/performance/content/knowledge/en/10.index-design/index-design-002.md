# Composite Indexes: Column Order, Prefixes, and Search Ranges

A composite index (also called a multicolumn index) stores keys constructed from multiple columns in a defined order. It can help the DBMS locate the right subset of rows, support joins, return results in order, and reduce the amount of data read. However, a composite index is effective only when its key order aligns with the filter predicates, search ranges, and how queries consume the data.

In the **Index Design** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains how to choose column order, the leftmost prefix rule, the effect of equality and range predicates, and how to leverage indexes for ORDER BY and row limits. The module instills a performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanics. Therefore, index design must originate from actual workloads, be verified through execution plans, and be evaluated alongside write, memory, and storage costs.

## 1. How Does a Composite Index Store Data?

In a composite B-tree index, keys are typically sorted from the first column to the last. You can think of an index on `(tenant_id, status, created_at)` as sorted by `tenant_id` first; within the same tenant, keys are sorted by `status`; and within the same `(tenant_id, status)` pair, keys are sorted by `created_at`.

For example, consider an `orders` table with data:

| tenant_id | status | created_at | order_id |
|---:|---|---|---:|
| 10 | PAID | 2026-01-02 | 501 |
| 10 | PAID | 2026-01-05 | 509 |
| 10 | PENDING | 2026-01-01 | 490 |
| 20 | PAID | 2026-01-03 | 610 |
| 20 | PENDING | 2026-01-04 | 615 |

With an index ordered as `(tenant_id, status, created_at)`, keys are grouped by `tenant_id`, then by `status`, and finally by timestamp. This is lexicographic order, not three independently sorted lists.

This has major implications for searching. When a query specifies `tenant_id` and `status`, the DBMS can pinpoint a contiguous key range corresponding to that pair of values. If a query specifies only `status` without `tenant_id`, rows sharing the same `status` can be scattered across many tenant groups, so this index does not necessarily produce a contiguous search range for `status`.

The rule above describes typical B-tree behavior. Other index types such as hash, bitmap, inverted, or columnstore have different structures and capabilities. Even among B-tree-based DBMSs, optimization details such as skip scan, NULL handling, NULL ordering, and predicate combination rules can vary.

## 2. The Leftmost Prefix Rule

For a B-tree index on `(a, b, c)`, contiguous prefixes starting from the left are typically the predicate sets easiest to leverage:

- `a`
- `a` and `b`
- `a`, `b`, and `c`

Example:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at);
~~~

Some query patterns:

| Query Predicate | Ability to Leverage Index Prefix |
|---|---|
| tenant_id = ? | Can seek using the first column |
| tenant_id = ? AND status = ? | Can seek using the first two columns |
| tenant_id = ? AND status = ? AND created_at >= ? | Can seek using all three columns, with a range on the last column |
| tenant_id = ? AND created_at >= ? | Can use the `tenant_id` prefix; `created_at` may require additional filtering or specific optimizer capabilities |
| status = ? | Lacks the leftmost prefix; generally not an efficient lookup path with this index |
| created_at >= ? | Lacks the leftmost prefix; generally cannot seek directly to a contiguous range by `created_at` |

If a query filters only on `status`, an index starting with `tenant_id` may force the DBMS to scan across many tenant groups or pick another access path. Depending on the DBMS and data, the optimizer might use skip scan or a similar strategy to exploit trailing columns when the leading column has no predicate. Do not assume this feature exists or is always cheap; inspect the execution plan and platform documentation.

The leftmost prefix rule is a guideline for forming hypotheses, not an absolute law applying identically to every index type and optimizer. An index may still assist a query that omits leading columns if the DBMS supports index scanning, skip scan, index-level filtering, or exploiting existing order. However, the number of keys read can be substantially higher than with a full-prefix seek.

## 3. Column Order Should Be Driven by Query Patterns

There is no simple rule that the column with the highest selectivity must always come first. A good column order depends on the actual queries to be supported, filter predicates, sort order, value ranges, execution frequency, and prefix reusability.

Start with these questions:

1. Which columns frequently appear in equality predicates?
2. Which columns use range predicates such as greater than, less than, or BETWEEN?
3. Do queries typically filter on individual columns or on combinations of columns?
4. Do any queries require ORDER BY or pagination?
5. Do critical queries share a common predicate prefix or differ?
6. Is data skewed across tenants, statuses, or time?
7. Which write operations will the index affect, and at what frequency?

For example, suppose a workload has the following queries:

~~~sql
-- Query A
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant
  AND status = :status;

-- Query B
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant
  AND status = :status
  AND created_at >= :from_time
ORDER BY created_at DESC;
~~~

An index starting with `(tenant_id, status)` can support both queries and use `created_at` to bound the range or provide ordering for Query B. If another critical query filters solely by `tenant_id`, this prefix can support that query as well.

Conversely, if the workload mainly filters by `status` across all tenants, an index starting with `tenant_id` may not fit. Another index may be warranted, but only when the measured benefit is large enough to offset maintenance costs.

## 4. Equality Predicates and Range Predicates

A generally useful B-tree design principle is to place equality-constrained columns before the first range-constrained column, and then evaluate sort columns and additional columns.

Example query:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant
  AND status = :status
  AND created_at >= :from_time
  AND created_at < :to_time;
~~~

Candidate index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at);
~~~

The first two columns have equality predicates; `created_at` has a range predicate. In the B-tree, the DBMS can locate the key region for `tenant_id` and `status`, then scan the time slice falling within the requested bounds.

If the index order were `(tenant_id, created_at, status)`, after locating `tenant_id`, the DBMS could seek the `created_at` range. The `status` predicate could still be checked using index entries or in a subsequent filter step, depending on the DBMS, but it usually cannot narrow the contiguous scan region in the same way as when `status` precedes the range column.

This is why equality predicates are typically ordered ahead of range predicates in a B-tree index. However, if the workload has different queries, an important sort column, or an unusual data distribution, the optimal order can change. Inspect the execution plan and rows read.

### 4.1. Multiple Equality Predicates

If queries always apply equality predicates on both `a` and `b`, both `(a, b)` and `(b, a)` can support lookups for the exact value pair. The order between them affects queries that use only one column or queries that include additional trailing columns.

For example:

- `(tenant_id, status)` supports a `tenant_id` prefix.
- `(status, tenant_id)` supports a `status` prefix.

If the workload has many queries filtering only by `tenant_id`, placing `tenant_id` first improves prefix reuse. If the workload often filters by `status` independently, placing `status` first may help that group of queries. Consider frequency, selectivity, and actual data volume—not just distinct value counts.

### 4.2. Multiple Range Predicates

If multiple columns use range predicates, a B-tree can typically use only one range for a contiguous seek after the constrained prefix columns. Remaining range predicates may be evaluated as additional filters or exploited depending on DBMS capabilities.

Example:

~~~sql
WHERE tenant_id = :tenant
  AND created_at >= :from_time
  AND amount BETWEEN :min_amount AND :max_amount
~~~

With index `(tenant_id, created_at, amount)`, `tenant_id` fixes the prefix and `created_at` defines the range. `amount` can still be checked inside the index if present, though it does not necessarily shrink the contiguous scan span substantially.

If other queries commonly filter by `amount` before `created_at`, another index may be more suitable. Do not create every column permutation; select the highest-impact query patterns and evaluate total cost.

## 5. Using Composite Indexes for ORDER BY

A B-tree index stores keys in sorted order, so it can assist queries requiring sorting, reducing or eliminating a sort step when predicates and column order align.

Example:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant
  AND status = :status
ORDER BY created_at DESC
FETCH FIRST 50 ROWS ONLY;
~~~

Candidate index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_desc
ON orders (tenant_id, status, created_at DESC);
~~~

When `tenant_id` and `status` are fixed by equality predicates, keys within that region are ordered by `created_at` descending. The DBMS can read from the start of the key range and stop after 50 matching rows, if the plan and other conditions allow.

If the index stores `created_at` ascending, some DBMSs can scan backward to satisfy `ORDER BY DESC`. Thus, declaring `DESC` in the index is not always required. However, with multi-column sorts using mixed directions, per-column sort direction can matter.

Example:

~~~sql
ORDER BY created_at DESC, order_id ASC
~~~

An index ordered `(created_at DESC, order_id ASC)` can match directly. Scanning the entire index backward reverses both directions to `created_at ASC, order_id DESC`, which is not equivalent. Check your DBMS's sort-direction support and inspect the actual plan.

### 5.1. ORDER BY with Prefix Columns

If the index is `(tenant_id, status, created_at)`, a query with only `ORDER BY created_at` that does not fix `tenant_id` and `status` may not obtain a global ordering by `created_at`. The index groups by `tenant_id` first, then `status`, so `created_at` is only ordered within each prefix group.

Similarly, equality predicates on prefix columns enable exploiting the sort order of trailing columns. A range predicate on a prefix column can prevent the trailing column from providing a global order matching `ORDER BY`.

Verify the output ordering required by the query, not just whether the columns exist in the index.

### 5.2. ORDER BY Combined with Row Limits

Queries fetching the top N rows can often benefit greatly from a properly ordered index. Once the right key region is located and read in the required order, the DBMS can stop early instead of reading the entire result set and sorting it.

However, if filter predicates do not match the prefix, the DBMS may have to read many keys before finding 50 matching rows. The execution plan should reveal rows read, rows filtered out, and rows returned. Looking only at the final row count is insufficient to evaluate the amount of work performed.

## 6. Key Columns and Covering Columns

An index can hold columns in two distinct roles:

- **Key column:** participates in the sort order and can be used for seeking, bounding ranges, or providing order.
- **Included/covering column:** stored additionally so queries can retrieve values directly from the index without revisiting the table row, without participating in key ordering.

Example using PostgreSQL syntax:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC)
INCLUDE (order_id, total);
~~~

Query:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant
  AND status = :status
ORDER BY created_at DESC
LIMIT 50;
~~~

`tenant_id`, `status`, and `created_at` define the key order. `order_id` and `total` are stored alongside them so the query can potentially retrieve those values from the index. Whether this actually becomes an index-only scan depends on the DBMS, visibility state, storage structure, and execution plan.

Do not add every `SELECT` column into an index. Covering columns widen the index, consume extra storage, reduce keys per page, and raise update overhead when values change. For large columns such as JSON, long text, or blobs, including them in an index can be very expensive or restricted by the DBMS.

An `INCLUDE` column does not play the same role as a key column. It does not support prefix seeking and provides no sort order. Syntax and capabilities vary across platforms; SQL Server supports `INCLUDE`, PostgreSQL supports `INCLUDE` on B-tree indexes, and other DBMSs have similar or different mechanisms.

## 7. Choosing Column Order by Selectivity and Reusability

Selectivity describes how strongly a predicate narrows a dataset. A predicate returning 10 rows out of 10 million has high selectivity; a predicate returning 8 million rows has low selectivity.

Selectivity is an important factor, but it cannot determine column order in isolation.

When multiple columns have equality predicates, either order can locate the exact value combination. The choice should consider:

- Which queries frequently use only a partial prefix?
- Which column appears across many critical workloads?
- Is `ORDER BY` needed on a column after the equality predicates?
- Are tenants or statuses skewed in distribution?
- Do the columns differ in data type, width, and storage cost?
- Do any queries need range scans or pagination?

For example, `tenant_id` has moderate selectivity yet appears in almost every query; `status` has lower selectivity but usually accompanies `tenant_id`. The index `(tenant_id, status, created_at)` can fit well because `tenant_id` serves as a shared prefix and `status` is the next equality predicate. If there is a system-wide reporting workload filtering solely on `status`, evaluate it separately rather than assuming the existing index is always enough.

Some DBMSs can use skip scan or bitmap index combination to handle predicates that do not match the leading prefix. These features can make a composite index more flexible, but they do not replace designing prefixes around the primary workload.

## 8. Filter Predicates, Expressions, and Data Types

An index can assist effectively only when query expressions are compatible with how keys are stored and how the DBMS compares values.

For example, a standard index on `created_at` can be difficult to use if the query applies a function to the column:

~~~sql
WHERE DATE(created_at) = :target_date
~~~

Rewriting as a time range can typically utilize an index on `created_at` far better:

~~~sql
WHERE created_at >= :day_start
  AND created_at < :next_day_start
~~~

Time boundaries must be computed accurately according to the application's time zone and data type. If the workload regularly searches by an expression, some DBMSs support expression indexes or computed-column indexes.

Also watch out for:

- Implicit type casts that alter comparison semantics or block an access path.
- Collations and string comparison rules affecting key order.
- `LIKE` predicates, which may use an index depending on the search pattern, collation, and operator class.
- `IS NULL` or `IS NOT NULL` predicates, which are supported differently across index types and DBMSs.
- `OR` predicates, which may be executed via multiple branches, bitmaps, or other access paths.
- Non-deterministic functions or expressions with side effects that restrict optimizer transformations.

Do not add a column to an index merely because it appears in `WHERE`. Inspect the actual expression, data type, execution plan, and number of rows to be read.

## 9. Composite Indexes and Joins

Composite indexes can support join queries when the join key is combined with additional filter predicates.

Example:

~~~sql
SELECT o.order_id, o.created_at, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.tenant_id = :tenant
  AND o.status = :status;
~~~

If the DBMS starts from a small subset of `orders` filtered by `tenant_id` and `status`, an index on `orders` can help locate those rows. The `customers` table usually needs an efficient access path on `customer_id`, typically its primary key or a unique index.

If the query instead starts from `customers` via a filter predicate and then looks up `orders` by `customer_id`, an index with `customer_id` in the leading prefix position may be more helpful for that join direction. Do not inspect only the `JOIN` condition while ignoring which table is filtered first and the input row counts.

The execution plan reveals the join algorithm and actual access path. With a nested loop join, an index on the inner lookup column is often critical. With a hash join, a sequential scan may be more suitable when many rows are needed. A good index must support the access paths the optimizer selects under the actual workload.

## 10. Maintenance Cost of Composite Indexes

Every additional index adds work for the DBMS:

- `INSERT` must add a key entry to every relevant index.
- `DELETE` must remove or mark corresponding entries.
- `UPDATE` on a key column may have to relocate the key entry within the index.
- Wide indexes consume more storage and cache.
- More indexes can lengthen maintenance, backup, replication, and recovery times.
- Nearly identical indexes can duplicate much of this overhead.

A composite index can replace several single-column indexes in some workloads, though not always. An index `(tenant_id, status)` supports the `tenant_id` prefix, but is not automatically equivalent to a single-column index on `status`. If a query filtering independently by `status` is critical, another index might still be needed.

Consider the total read/write workload, not just the speed of a single `SELECT`. An index that speeds up a reporting query while significantly slowing down the primary write path may be the wrong trade-off.

## 11. Process for Designing Composite Indexes

A practical process to follow:

1. **Collect the workload:** gather query fingerprints, frequencies, p95/p99, total time, and read/write ratio.
2. **Select critical queries:** prioritize operations with major user impact or high resource consumption.
3. **Inspect actual SQL:** identify equality predicates, range predicates, joins, ORDER BY, GROUP BY, and LIMIT.
4. **Review existing indexes:** check prefixes, key columns, covering columns, overlaps, and usage statistics.
5. **Propose column order:** weigh shared prefixes, equality predicates, ranges, sort order, and related queries.
6. **Check statistics:** inspect row counts, distinct counts, histograms, skew, and cardinality estimates.
7. **Formulate a hypothesis:** state explicitly where the index will reduce rows/pages read, eliminate a sort, or enable early termination.
8. **Test in a suitable environment:** create a candidate index and save before/after plans.
9. **Re-measure the workload:** compare p50/p95/p99, rows read, CPU, I/O, write throughput, and index size.
10. **Test multiple parameter sets:** try large/small tenants, common/rare statuses, and different time windows.
11. **Monitor post-deployment:** watch related queries, write amplification, cache behavior, and maintenance duration.
12. **Remove unnecessary indexes:** only after verifying dependencies and system-wide workload impact.

Do not create an index for every permutation of columns. Increasing the number of indexes rapidly drives up write and administrative overhead. Choose a small set of indexes that address the highest-value query patterns.

## 12. Practical Example: Choosing Key Order for an Order List

Suppose an application has three common queries:

~~~sql
-- A: List orders by tenant and status
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant
  AND status = :status;

-- B: Fetch the 50 most recent orders by tenant and status
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant
  AND status = :status
ORDER BY created_at DESC
LIMIT 50;

-- C: Report order counts per tenant within a time window
SELECT status, COUNT(*)
FROM orders
WHERE tenant_id = :tenant
  AND created_at >= :from_time
  AND created_at < :to_time
GROUP BY status;
~~~

A candidate index for A and B:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

This index provides a `tenant_id` prefix for tenant-filtered queries. When both `tenant_id` and `status` are provided, it can pinpoint a narrower key range. `created_at` is ordered descending within each `(tenant_id, status)` pair, so it can assist Query B in fetching the latest rows and stopping early once 50 rows are found.

Query C filters by `tenant_id` and a `created_at` range without constraining `status`. With the index above, `tenant_id` matches the prefix while `created_at` sits after `status`. The DBMS may have to read a large region for that tenant and filter by timestamp, or pick another plan. An index `(tenant_id, created_at)` could serve Query C better.

Should you create both indexes? Measure:

- Frequency and total execution time of A, B, and C.
- Rows read and returned by each query.
- Selectivity of `tenant_id`, `status`, and the time window.
- Cost of `INSERT`/`UPDATE`/`DELETE` on `orders`.
- Additional storage size and cache utilization.
- Whether an existing index already covers part of the workload.

If A and B dominate the load and C runs rarely, the first index may be the sensible choice. If C is a critical, frequent report, the second index may be worth considering. The decision must be based on the entire workload rather than optimizing a single sample query in isolation.

## 13. Verifying with Execution Plans and Actual Metrics

After creating an index, run `EXPLAIN` or an equivalent tool to see whether the DBMS uses the index and actually reduces work.

Example:

~~~sql
EXPLAIN
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

When reading the plan, check:

- Is the index used, and at which step?
- What are the estimated and actual row counts?
- Is there any remaining sort step?
- How many rows or pages must be read before returning 50 rows?
- Are there extra heap/table lookups for each key?
- Does the plan change for a large tenant or a common status?
- Do CPU, I/O, buffer reads, and wait times decrease?

`EXPLAIN` usually shows an estimated plan. `EXPLAIN ANALYZE` or an equivalent mode can execute the statement to capture actual metrics. For write statements, evaluate the impact and use a safe environment or transaction wrapper. Never run measurements that mutate production data without proper assessment.

An index may be used and the query can still be slow if it reads too many rows, performs random table lookups, executes many loops, or is bottlenecked by locks/I/O. Conversely, the DBMS may choose a sequential scan because the query needs most of the table. Do not judge success solely by whether the plan mentions an index scan.

## 14. Common Mistakes

- **Always putting the highest-selectivity column first.** This ignores shared prefixes, query predicates, and `ORDER BY`.
- **Assuming a composite index supports every individual column equally.** Trailing columns generally do not form a contiguous search range when leading columns lack predicates.
- **Assuming predicates after a range column always narrow the search span.** They may act only as additional filters, depending on structure and DBMS.
- **Creating indexes in the exact order columns appear in WHERE.** The order in which predicates are written does not dictate optimal key order.
- **Ignoring ORDER BY and LIMIT.** A well-ordered index can avoid sorting and enable early termination.
- **Putting all SELECT columns into the index key.** Covering columns may be more appropriate, though they still widen the index and incur overhead.
- **Creating an index for every column combination.** This drives up write amplification, storage footprint, and maintenance work.
- **Assuming an index scan is always faster than a sequential scan.** The number of rows to read and I/O characteristics determine the better choice.
- **Testing with only a single tenant or single status value.** Skewed distributions can shift the plan dramatically.
- **Failing to measure write impact.** Read gains must be weighed against index maintenance cost.

## 15. Composite Index Design Checklist

- [ ] Identified critical query fingerprints and workloads.
- [ ] Distinguished equality predicates, range predicates, and residual filter predicates.
- [ ] Examined the leftmost prefixes actually used by queries.
- [ ] Identified columns needed for `ORDER BY`, pagination, or row limits.
- [ ] Checked `ASC`/`DESC` sort directions and multi-column ordering.
- [ ] Evaluated selectivity, skew, and representative parameters.
- [ ] Checked expressions, data types, collations, and NULL handling.
- [ ] Weighed key columns versus covering columns.
- [ ] Checked existing indexes and duplication risk.
- [ ] Evaluated `INSERT`, `UPDATE`, `DELETE`, storage, and cache costs.
- [ ] Recorded before and after execution plans.
- [ ] Measured p50/p95/p99, rows read, CPU, I/O, and write throughput.
- [ ] Tested multiple parameter groups and related queries.
- [ ] Established clear evidence to keep, adjust, or drop the index.

## 16. Key Takeaways to Remember

A composite index is an ordered key structure. In a B-tree, column order dictates which prefixes can be sought efficiently, which ranges can be scanned contiguously, and which output sort order can be exploited. Equality predicates are typically placed before range columns; trailing columns can support filtering or covering, though they do not always shrink the search range.

Design from real workloads: examine frequently used prefixes, filter predicates, sort orders, data distribution, and write overhead. Then verify with execution plans, rows/pages read, and latency across diverse parameter values. A good index improves critical operations across the entire system while keeping storage and maintenance costs acceptable.
