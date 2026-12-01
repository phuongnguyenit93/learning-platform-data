# Top-N Sorting, LIMIT, and Deterministic Result Ordering

Top-N queries frequently appear in list views, leaderboards, admin dashboards, and reports: fetching the 10 most recent orders, the 20 highest-revenue products, or the 50 latest events. `LIMIT`, `TOP`, or `FETCH FIRST` caps the number of rows returned, while `ORDER BY` defines the order used to select those exact rows. If the ordering is incomplete or non-unique, rows at the top-N boundary can shift between runs. If the DBMS has to sort a large dataset before limiting the result, the sort operation can also become a CPU, memory, and I/O bottleneck.

This lesson belongs to the **Sorting and Aggregation** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module teaches database performance tuning grounded in workload measurement, execution plans, statistics, and data access mechanisms. It guides index design, SQL improvements, transaction contention diagnosis, I/O and memory bottleneck analysis, and post-change verification. Accordingly, top-N optimization must simultaneously preserve ordering semantics, pagination stability, and measurable performance on real workloads.

## 1. ORDER BY Determines Order, LIMIT Determines Row Count

`ORDER BY` specifies the result order using one or more expressions. `LIMIT`, `TOP`, or `FETCH FIRST` restricts the number of returned rows according to the DBMS syntax. When combined, the DBMS must find the exact first N rows in the requested order.

Example fetching the 10 newest orders:

```sql
SELECT order_id, customer_id, created_at, total_amount
FROM orders
ORDER BY created_at DESC
LIMIT 10;
```

The example above illustrates PostgreSQL/MySQL syntax. SQL Server typically uses `TOP (10)` or `OFFSET ... FETCH`; Oracle and other DBMSs have their own row-limiting syntax. The key point is that the order must be explicitly declared via `ORDER BY`.

If `ORDER BY` is omitted:

```sql
SELECT order_id, customer_id, created_at
FROM orders
LIMIT 10;
```

the DBMS may return any 10 rows produced first by the execution plan. That order can change when indexes, data, statistics, parallelism, or engine versions change. Physical table order or the order from an earlier run is not a guarantee of result order.

Nor does `LIMIT` automatically make a query fast. If the DBMS has to read millions of rows, compute sort expressions, and only then determine the top 10 rows, total work can still be massive even though only 10 rows are returned.

## 2. Deterministic Ordering and Unique Tie-Breaker Keys

Deterministic ordering means every row in the result set has an unambiguous position. If `ORDER BY` uses a column with duplicate values, rows that tie across all sort expressions have no guaranteed relative order.

Example:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 10;
```

If multiple orders share the same `created_at`, the DBMS may return tied rows at the 10th-row boundary in different orders across runs. To fully determine the order, add a unique tie-breaker key:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
```

Assume `order_id` is a unique primary key. Two distinct rows are then always distinguished by the `(created_at, order_id)` pair. This ordering keeps top-N results stable and provides an unambiguous continuation point for keyset pagination.

### 2.1. The Tie-Breaker Key Must Match Business Semantics

The tie-breaker does not have to be the primary key, but it must establish a unique total order within the result set. You can use a stable identifier or a column combination covered by a unique constraint. Avoid using a random value generated per query or an unstable expression as the tie-breaker.

If business logic treats rows with the same score as tied, do not add the tie-breaker into the criteria that define the tie group. Instead, separate the two concerns clearly:

- Ordering used to uniquely identify each row during pagination.
- Criteria used to determine tied rows when ranking.

These two goals may require two different queries or two distinct expression layers.

### 2.2. NULL Ordering and Collation

If the sort column can be `NULL`, define where missing values belong. Some DBMSs support `NULLS FIRST` and `NULLS LAST`; syntax and defaults vary across products. Example using PostgreSQL/Oracle syntax:

```sql
SELECT product_id, published_at
FROM products
ORDER BY published_at DESC NULLS LAST, product_id DESC
FETCH FIRST 20 ROWS ONLY;
```

For DBMSs without that syntax, a `CASE` expression can enforce the order, though an expression may affect the ability to reuse existing index order:

```sql
ORDER BY
    CASE WHEN published_at IS NULL THEN 1 ELSE 0 END,
    published_at DESC,
    product_id DESC
```

String ordering also depends on collation: case sensitivity, diacritics, locale rules, and character comparison rules. If results must be consistent across environments, specify collation and data types explicitly. Never assume two servers with different collation settings will sort strings identically.

## 3. Top-N Sort and Full Sort

When no access path natively supplies a compatible order, the DBMS may have to sort qualifying rows before taking the top N. There are two common strategies:

- **Full sort:** sort the entire candidate set by the `ORDER BY` keys, then return the first N rows.
- **Top-N sort:** maintain a bounded set of the N best candidates while reading data, discarding rows that cannot make the top N.

If there are M candidate rows and N rows are needed where N is much smaller than M, a top-N algorithm using a heap or similar structure can reduce memory from proportional to M down to proportional to N, and can reduce sorting work from roughly (O(M \log M)) down to (O(M \log N)). This is a general algorithmic model; actual implementation, comparison cost, parallel processing, and plan selection depend on the DBMS.

Key takeaway: a top-N sort may still have to read and evaluate all M candidate rows to determine which belong in the top N. It reduces sorting/buffering cost for candidates, not necessarily the number of rows scanned. If an index can provide both the right order and the filter condition, the DBMS can sometimes scan from the start of the index and stop once N matching rows are found.

### 3.1. Comparing the Approaches

| Approach | Primary Work | When Usually Beneficial |
|---|---|---|
| Full sort then take N | Read candidate set, sort all rows, take N rows | Small candidate set or most of the result is needed |
| Top-N sort | Read candidate set, maintain N best candidates | N is small relative to candidate rows, no matching pre-sorted order |
| Index-order scan | Seek starting point, scan index in order and stop at N rows | Index matches predicates and full required sort order |

Do not conclude that top-N sort is always faster than full sort. When N approaches M, the benefit can be negligible. When a sort spills to disk or the input dataset is huge, inspect memory grants, I/O, and rows read. When an index provides order but filter predicates discard most rows, scanning the index can still be expensive.

### 3.2. Why a Small LIMIT Can Still Be Slow

Consider the query:

```sql
SELECT event_id, score
FROM events
WHERE event_type = 'ALERT'
ORDER BY score DESC
LIMIT 5;
```

Without a helpful index, the DBMS may have to scan much or all of the table to find `ALERT` rows, then identify the 5 highest scores. Even though the result has only 5 rows, the query still evaluates a broad candidate set.

With an index aligned to both the filter and order, the DBMS can cut down reads. However, an index solely on `score` might have to skip past many non-`ALERT` rows; a composite index or partial/filtered index may fit better depending on data distribution and DBMS capabilities.

## 4. Designing Indexes for Top-N

An index can eliminate a sort if its key order is compatible with both the filter predicates and `ORDER BY`. Consider column order, sort direction, predicates, `NULL` values, and returned columns.

Example query:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

A composite index worth testing:

```sql
CREATE INDEX idx_orders_customer_recent
ON orders (customer_id, created_at DESC, order_id DESC);
```

Because `customer_id` is filtered by equality, the DBMS can seek directly to the customer's group and read by timestamp and order ID. If the index covers all returned columns, extra table lookups can be avoided, though adding `total_amount` increases index size and write overhead. Index syntax and scan direction handling depend on the DBMS.

### 4.1. Equality First, Order Second

For the pattern that filters by equality on one column and sorts by other columns, composite indexes often take the form:

```text
(equality_column, sort_column, tie_breaker_key)
```

For example, `(customer_id, created_at, order_id)`. Leading equality columns narrow down the key range; subsequent columns provide ordering within that range. This is a starting design guideline, not an absolute rule. When multiple conditions, range predicates, multiple query shapes, or varying selectivity exist, inspect the execution plan and measure on real workloads.

### 4.2. Index Sort Direction

Some DBMSs can scan an index backward to satisfy `ASC` or `DESC`. With multiple columns having mixed directions—such as `ORDER BY priority DESC, created_at ASC`—explicit key direction definitions in the index can matter. Verify the DBMS's capabilities and actual execution plan rather than assuming an ascending index satisfies every multi-column order.

### 4.3. Partial/Filtered Indexes for Top-N with Fixed Conditions

If queries always target a small subset, a partial or filtered index can reduce index size and let the engine read only the relevant slice. PostgreSQL example:

```sql
CREATE INDEX idx_open_orders_recent
ON orders (created_at DESC, order_id DESC)
WHERE status = 'OPEN';
```

Corresponding query:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'OPEN'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

The optimizer can only use the index if it can prove the query predicate implies the index predicate. Filtered/partial index capabilities and predicate-matching power differ across DBMSs. A smaller index can reduce reads, but you still need to measure update cost as rows transition into or out of the indexed subset.

## 5. LIMIT, TOP, and FETCH FIRST Across DBMSs

DBMSs use different row-limiting syntax. Conceptually equivalent examples:

**PostgreSQL/MySQL:**

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
```

**SQL Server:**

```sql
SELECT TOP (10) order_id, created_at
FROM dbo.Orders
ORDER BY created_at DESC, order_id DESC;
```

Or pagination syntax:

```sql
SELECT order_id, created_at
FROM dbo.Orders
ORDER BY created_at DESC, order_id DESC
OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY;
```

**Oracle and DBMSs supporting standard FETCH FIRST:**

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 10 ROWS ONLY;
```

Always include `ORDER BY` in deterministic top-N queries. Some dialects allow `TOP` or `FETCH` without `ORDER BY`, but doing so provides no guarantee about which rows are selected.

### 5.1. WITH TIES When Retaining All Tied Rows

Some DBMSs support `WITH TIES` to return additional rows whose sort values match the last row in the top N. SQL Server example:

```sql
SELECT TOP (10) WITH TIES
       product_id, rating
FROM products
ORDER BY rating DESC;
```

If multiple products tie with the score at position 10, all of those tied rows may be returned, so the actual row count can exceed 10.

If you add a unique key to `ORDER BY`:

```sql
ORDER BY rating DESC, product_id DESC
```

each row gets a distinct order and ties by rating effectively disappear. Therefore, keep tie-group criteria separate from tie-breaker keys used for stable pagination. `WITH TIES` and equivalent syntax vary across DBMSs; confirm support on your target version.

## 6. OFFSET Pagination and Cost at Deeper Pages

Pagination with `OFFSET` and `LIMIT` is easy to write:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 10000;
```

The query asks to skip the first 10,000 ordered rows and return the next 20. To locate the starting offset, the DBMS generally still has to traverse or process the skipped rows. Consequently, cost tends to scale with page depth. Without a supporting index, the DBMS may also have to scan and sort a large candidate set before discarding rows.

OFFSET also tends to produce inconsistent results when data changes between page requests. If a new row is inserted at the top of the list after page 1 is read, row positions shift; users may see duplicate rows or miss rows across pages.

OFFSET is appropriate when:

- The dataset is small or page depth is shallow.
- Users need to jump directly to arbitrary page numbers.
- Data mutation rates between reads are low, or the application tolerates slight drift.
- Cost at expected page depth has been measured and verified.

## 7. Keyset Pagination (Seek Method)

Keyset pagination uses the key values of the last row on the previous page as the starting point for the next page. Instead of skipping N rows, the query seeks rows following the cursor key in the defined order.

Assume the order is `created_at DESC, order_id DESC`, both columns are non-`NULL`, and `order_id` is unique. First page:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Assume the last row on the page has `created_at = :last_created_at` and `order_id = :last_order_id`. Next page:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

The comparison follows the lexicographic order of the key pair. For descending order, the next page has keys smaller than the cursor; for ascending order, greater-than conditions are used. If the DBMS supports row-value comparisons, shorter syntax may be available, though support and optimization behavior vary.

### 7.1. Indexes for Keyset Pagination

For the query above, the index `(customer_id, created_at DESC, order_id DESC)` can support locating the customer's slice, seeking from the cursor, and reading the next 20 rows. Latency generally depends far less on page number than OFFSET does, provided the plan uses the index and predicates do not force processing too many rows.

Keyset pagination suits large lists, infinite scrolling, and append-heavy datasets. It does not support jumping directly to page 5000 without a cursor or a dedicated positioning mechanism. The cursor should carry all required sort keys and be encoded/validated at the application layer if exposed via API.

### 7.2. NULLs in Cursors

If a sort column allows `NULL`, `<`, `>`, or `=` comparisons against a cursor can evaluate to `UNKNOWN`. A simple keyset condition then fails to cover the full ordering. You must explicitly match `NULLS FIRST/LAST` rules in the predicate, or use a normalized/non-nullable sort key.

Avoid arbitrarily wrapping columns in `COALESCE` with a sentinel value if that sentinel could occur in real data or alter the order. Ensure the sort expression and cursor predicate describe the exact same ordering.

### 7.3. Consistency Under Concurrent Data Changes

Keyset pagination reduces position shifting caused by rows inserted ahead of the cursor, but it does not automatically create a consistent snapshot across the entire browsing session. If an existing row's sort key is updated and moves from behind the cursor to ahead of it (or vice versa), users can still observe discrepancies across pages.

If business logic requires traversing an immutable dataset, consider an appropriate snapshot transaction, an upper timestamp/sequence bound, or a cursor tied to a logical snapshot. Implementation depends on isolation levels, transaction duration limits, and operational constraints; holding snapshots open too long creates resource pressure.

## 8. Per-Group Top-N

A common requirement is retrieving the top 3 highest-revenue products in each category. A trailing `LIMIT 3` limits the entire result set rather than 3 rows per group.

You can use the `ROW_NUMBER()` window function:

```sql
WITH ranked AS (
    SELECT
        category_id,
        product_id,
        revenue,
        ROW_NUMBER() OVER (
            PARTITION BY category_id
            ORDER BY revenue DESC, product_id DESC
        ) AS rn
    FROM product_sales
)
SELECT category_id, product_id, revenue
FROM ranked
WHERE rn <= 3
ORDER BY category_id, revenue DESC, product_id DESC;
```

`ROW_NUMBER()` assigns a unique sequential number to each row within a partition. The `product_id` tie-breaker ensures a deterministic selection of 3 rows when revenues tie.

If you want to keep all products tied on revenue at the cutoff boundary, use `RANK()` or `DENSE_RANK()` depending on the desired numbering semantics:

```sql
WITH ranked AS (
    SELECT
        category_id,
        product_id,
        revenue,
        RANK() OVER (
            PARTITION BY category_id
            ORDER BY revenue DESC
        ) AS rnk
    FROM product_sales
)
SELECT category_id, product_id, revenue
FROM ranked
WHERE rnk <= 3
ORDER BY category_id, revenue DESC, product_id DESC;
```

Do not add `product_id` inside `RANK()`'s `ORDER BY` if products with equal revenue should share the same rank; adding a tie-breaker to the ranking expression breaks ties. You can still include the tie-breaker in the outer `ORDER BY` for deterministic display while preserving tied ranks.

### 8.1. Differences Between ROW_NUMBER, RANK, and DENSE_RANK

| Function | Numbering | Behavior on Ties |
|---|---|---|
| `ROW_NUMBER()` | 1, 2, 3, 4... | Each row gets a distinct number; requires a tie-breaker for deterministic order |
| `RANK()` | 1, 1, 3, 4... | Tied rows share the same rank; leaves gaps after tied groups |
| `DENSE_RANK()` | 1, 1, 2, 3... | Tied rows share the same rank; no gaps in numbering |

A filter like `rank <= 3` can return more than 3 rows if ties exist. Choose the function matching business semantics: strictly N rows, N ranking positions with ties, or N distinct score tiers.

## 9. Sorts in Execution Plans and Signals to Watch

When analyzing top-N queries, check the execution plan to see whether the DBMS reuses an existing order or performs a sort. Operator names differ across products, but common indicators include:

- **Sort:** sorts the row set by the `ORDER BY` expressions.
- **Top-N Sort / Top:** optimized sort maintaining only the leading N rows or limiting output.
- **Ordered Index Scan/Seek:** reads an index already ordered by compatible keys.
- **Incremental/partial sort:** exploits a partially sorted prefix and sorts only within remaining groups, if supported by the DBMS.
- **Window/Rank:** computes row numbers or ranks within groups, typically requiring ordering by partition and order keys.

Metrics to monitor:

| Category | Metric or Detail | Diagnostic Question |
|---|---|---|
| Cardinality | Estimated rows, actual rows | Did the DBMS estimate candidate row counts accurately? |
| Sort | Input rows and bytes, sort keys | Is the query sorting more data than necessary? |
| Memory | Memory grant, memory used, sort memory | Is allocated memory sufficient for the sort? |
| Spill | Spill level, temp write count/bytes | Did the sort spill to temporary storage? |
| I/O | Logical/physical reads, temp reads/writes | What is the read and temporary I/O cost? |
| Timing | CPU time, elapsed time, p95/p99 | How much of total latency is spent in sorting? |
| Throughput | Rows/sec, requests/sec | Does top-N tuning improve overall workload throughput? |
| Stability | Plan sensitivity to parameters and load | Does one plan work well across parameter ranges? |

Not every DBMS exposes the same metrics or reports operator timing identically. Read tool documentation carefully, especially for parallel queries where per-operator times can overlap and do not simply sum to elapsed wall time.

### 9.1. Sort Spills to Disk

If the dataset to sort exceeds granted memory, the DBMS may write temporary runs to disk and merge them. This increases I/O and latency. A top-N sort reduces memory requirements, but if input volume or N is large, it can still demand substantial resources.

Investigation steps include:

1. Inspect actual rows entering the sort and average row width.
2. Check whether filters can be pushed down earlier to shrink the candidate set.
3. Check whether an index can supply order and enable early termination.
4. Examine memory grants, spills, and temp I/O.
5. Check statistics/cardinality, as misestimates can cause under- or over-allocated memory.
6. Measure the impact of changes across concurrent queries sharing memory.

Avoid increasing system-wide memory or forcing larger memory grants just because a single sort spill appears. Understand the workload, concurrency, and overall memory pressure before tuning configuration parameters.

## 10. Top-N Query Optimization Workflow

A practical workflow to follow:

1. **Define top-N semantics.** Strictly N rows or include all ties? What order is meaningful to the business? Are `NULL`s allowed?
2. **Add deterministic ordering.** Include a unique tie-breaker key when stable row selection and pagination are needed.
3. **Define filter scope.** Document predicates, parameter distributions, selectivity, and candidate row counts.
4. **Capture a baseline.** Measure p50/p95/p99 latency, throughput, CPU, I/O, sort row counts, memory grants, and spills.
5. **Read the execution plan.** Identify full sorts, top-N sorts, index ordering, filters, lookups, and cardinality estimates.
6. **Evaluate indexes.** Design keys around equality predicates, sort keys, and tie-breakers; consider partial/filtered or covering indexes where beneficial.
7. **Select a pagination strategy.** Use OFFSET for shallow pages or arbitrary page jumps; consider keyset pagination for large lists and sequential browsing.
8. **Test ties and edge cases.** Cover duplicate values, `NULL`s, empty groups, groups with fewer than N rows, and concurrent updates.
9. **Re-measure under identical conditions.** Keep data, parameters, cache state, load rate, and test duration comparable.
10. **Assess side effects.** Measure write overhead, index size, cache pressure, locks, memory, and impact on other workloads.

A change only counts as an improvement when results remain correct and target performance improves under a representative workload. Reducing isolated sort duration is insufficient if overall application latency, throughput, or write cost degrades.

## 11. End-to-End Example: Customer Recent Orders List

An application needs to display a customer's 25 most recent orders with continuous scrolling while new orders may be inserted as the user browses.

Initial query:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 25 OFFSET :offset;
```

Issues to examine:

- `created_at` can contain duplicates, leaving the order non-deterministic.
- Large OFFSET values must skip many rows.
- Without a matching index, the DBMS may have to sort many orders for that customer.
- Newly inserted rows can shift positions between pages.

Add a unique tie-breaker key:

```sql
ORDER BY created_at DESC, order_id DESC
```

Candidate index to test:

```sql
CREATE INDEX idx_orders_customer_created_order
ON orders (customer_id, created_at DESC, order_id DESC);
```

With keyset pagination, the next page uses the cursor from the previous page's last row:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 25;
```

The expected plan seeks the customer's range in the index, positions at the cursor, and reads the next 25 rows in order. Verify in the actual plan that the index is used and any large sort is gone. Then measure p95/p99 latency on both page 1 and deep scrolls, logical reads, CPU, throughput, write duration, and index size.

If data allows `created_at IS NULL`, decide where those rows belong and adjust both the `ORDER BY` and cursor predicates accordingly. If the application requires a consistent snapshot throughout the browsing session, simple keyset pagination is insufficient; add an appropriate snapshot mechanism or upper bound.

## 12. Common Mistakes

- **Using LIMIT without ORDER BY:** returned rows have no guaranteed order.
- **Non-unique ORDER BY:** tied rows at the top-N boundary can swap positions.
- **Assuming a small LIMIT is always fast:** the DBMS may still scan the entire candidate set or execute a heavy sort.
- **Confusing top-N sort with early termination:** top-N sort may still examine every candidate row.
- **Indexing only the sort column:** ignoring filter predicates and tie-breaker keys still forces reading too many rows.
- **Ignoring OFFSET cost:** deep pages may traverse thousands or millions of skipped rows.
- **Adding a tie-breaker inside RANK when ties should be preserved:** breaks tied score groups.
- **Ignoring NULLs and collation:** mismatched ordering can break cursors and result consistency.
- **Benchmarking only isolated queries:** overlooking memory contention, I/O, and index maintenance overhead under concurrent load.
- **Failing to test mutating data:** pagination can duplicate or skip rows when sort keys change.

## 13. Self-Check Exercises

### Exercise 1: Creating Deterministic Ordering

A query fetches the 10 latest transactions via `ORDER BY created_at DESC LIMIT 10`. Multiple transactions share identical timestamps.

**Task:** fix the ordering so results are deterministic.

**Suggested answer:** add a unique key, e.g. `ORDER BY created_at DESC, transaction_id DESC`, where `transaction_id` is guaranteed unique. If `created_at` is nullable, specify `NULL` placement explicitly.

### Exercise 2: Deep Pages with OFFSET

An API uses `LIMIT 50 OFFSET 500000` and response time grows linearly with page number.

**Question:** why does this happen, and what alternative can be used?

**Suggested answer:** the DBMS typically must traverse or process the skipped rows before returning the requested page. If users browse sequentially, switch to keyset pagination using a cursor with all sort keys and a matching index. If arbitrary page jumping is required, evaluate that product requirement and measure OFFSET cost explicitly.

### Exercise 3: Top-N with Ties

The result table has 8 products tied for the highest score. The requirement is to fetch the top 5 positions while keeping all tied products at the boundary.

**Question:** should you use `ROW_NUMBER()` or `RANK()`? Should `product_id` be added inside the ranking expression?

**Suggested answer:** use `RANK()` to keep all rows tied by score. Do not add `product_id` to the `ORDER BY` inside `RANK()`, as it breaks tie groups; `product_id` can be added to the final display `ORDER BY`.

### Exercise 4: Small LIMIT with Heavy Sort

A query returns 10 rows, yet the execution plan shows a top-N sort receiving 4 million input rows.

**Question:** what should you check before increasing memory?

**Suggested answer:** check whether predicates can filter earlier, whether an index can provide order, whether row count estimates are accurate, whether a partial/filtered index fits the condition, and whether the sort spills. Only afterward evaluate memory grants alongside concurrent load.

### Top-N and Pagination Design Checklist

- [ ] `ORDER BY` accurately expresses business ordering requirements.
- [ ] Ordering includes a unique tie-breaker key when stable row selection is needed.
- [ ] Handling for ties, NULLs, and collation is explicitly defined.
- [ ] Top-N sort is distinguished from index-based early termination.
- [ ] Index aligns with predicates, sort keys, and tie-breaker keys.
- [ ] Sort input rows, memory grants, spills, and I/O have been measured.
- [ ] OFFSET cost has been evaluated at realistic page depths.
- [ ] Keyset pagination has been considered for continuous scrolling flows.
- [ ] Concurrent data changes between pages and snapshot needs have been checked.
- [ ] Per-group top-N has been tested using the appropriate ROW_NUMBER/RANK/DENSE_RANK function.
- [ ] Before/after latency, throughput, write cost, and correctness have been compared.

Effective top-N queries require two things: accurately defined result ordering and an efficient access path for the DBMS to locate the top N rows. `ORDER BY` paired with a unique tie-breaker ensures stable results; properly ordered indexes, top-N sorts, keyset pagination, and ranking functions address distinct query patterns. Validate changes with execution plans and load metrics while accounting for ties, NULLs, concurrent updates, and index maintenance overhead.
