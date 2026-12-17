# Selectivity, Statistics, and Why Queries May Still Scan Tables Despite Having an Index

An `orders` table has one million orders and already has an index on `status`. When running:

```sql
SELECT order_id, customer_id, ordered_at
FROM orders
WHERE status = 'confirmed';
```

You might expect the DBMS to always use the index because `status` is indexed. Yet the optimizer sometimes still chooses a **full-table scan (sequential/table scan)**. Is that a bug? Not necessarily. If most orders are in status `confirmed`, reading table pages sequentially can be cheaper than traversing the index and jumping to many scattered data pages.

To understand that decision, three concepts connect together:

- **Selectivity:** what fraction of data a query condition retains.
- **Statistics:** information the DBMS uses to estimate row counts and pages to read.
- **Cost model:** how the optimizer compares candidate execution plans.

This lesson belongs to the **Indexes** chapter of the **DATABASE_FUNDAMENTALS** module. Its content helps learners understand table and index structures, SQL queries, statistics, query optimization, and data operations. After this lesson, learners can explain why an existing index goes unused, read basic estimates in `EXPLAIN`, spot stale statistics, and propose evidence-based measurements/investigations.

In-depth examples use **PostgreSQL**. The comparison section highlights differences in MySQL/InnoDB, SQL Server, and SQLite; never assume every DBMS shares identical algorithms, counter names, or syntax.

## 1. What Is Selectivity?

Selectivity describes how narrowly a filter condition shrinks a row set. For a table with \(N\) rows, if a `WHERE` condition returns \(R\) rows, we can define:

\[
\text{selectivity} = \frac{R}{N}
\]

Example table with 100,000 orders:

| Condition | Matching rows \(R\) | Selectivity \(R/N\) | Meaning |
| --- | ---: | ---: | --- |
| `order_id = 50001` (PK) | 1 | 0.001% | Very few rows retained. |
| `customer_id = 42` | 80 | 0.08% | Highly selective in retaining only a tiny slice. |
| `status = 'cancelled'` | 5,000 | 5% | Retains a smaller portion. |
| `status = 'confirmed'` | 88,000 | 88% | Retains most of the table. |
| No filter condition | 100,000 | 100% | All rows. |

**Convention in this lesson:** selectivity is the *fraction of matching rows*, so smaller values mean stronger filtering. Some literature uses *highly selective* to mean a condition retains very few rows; that can cause confusion if "high selectivity" is misread as a high percentage. Always inspect the formula and context rather than the label alone.

### 1.1. Cardinality differs from selectivity

Two concepts often appear together:

- **Result cardinality:** the number of rows returned by a query or condition.
- **Number of distinct values (NDV):** the count of distinct values in a column or column group.

For instance, `status` has only four distinct values even in a one-million-row table. `order_id` can have nearly one million distinct values. High-NDV columns often have strong filtering potential for equality predicates on one value, though this still depends on data distribution.

### 1.2. High NDV does not guarantee every condition is selective

Suppose `customer_id` has 50,000 distinct values. If one major customer accounts for 30% of all orders, `customer_id = 42` can still return a huge number of rows. Conversely, `status` has only three values, yet a rare status such as `cancelled` can filter down to a tiny slice.

Thus, **the number of distinct values alone cannot predict matching row counts**. Frequency distribution, skew, `NULL` values, and correlation with other columns must be considered.

## 2. Practice Dataset

We use an orders table to illustrate cases where an indexed column's filter matches one row, a small group, or most of the table.

**The DDL and data-generation functions below are for PostgreSQL**, run in a test database:

```sql
CREATE TABLE orders_demo (
    order_id BIGINT PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    region VARCHAR(20) NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO orders_demo (
    order_id, customer_id, status, region, ordered_at, total_amount
)
SELECT
    g,
    CASE
        WHEN g <= 30000 THEN 42
        ELSE 100 + (g % 49900)
    END::INTEGER,
    CASE
        WHEN g % 100 < 88 THEN 'confirmed'
        WHEN g % 100 < 95 THEN 'shipped'
        WHEN g % 100 < 99 THEN 'cancelled'
        ELSE 'draft'
    END,
    CASE
        WHEN g % 10 < 6 THEN 'south'
        WHEN g % 10 < 9 THEN 'north'
        ELSE 'central'
    END,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
        + (g % 365) * INTERVAL '1 day',
    (100 + (g % 50000))::NUMERIC(12, 2)
FROM generate_series(1, 100000) AS g;
```

The dataset has 100,000 rows. `status` is generated with approximate distribution:

| status | Designed ratio | Approximate rows |
| --- | ---: | ---: |
| `confirmed` | 88% | 88,000 |
| `shipped` | 7% | 7,000 |
| `cancelled` | 4% | 4,000 |
| `draft` | 1% | 1,000 |

Additionally, `customer_id = 42` is assigned to the first 30,000 rows, creating a heavily skewed customer. Remaining customers share the rest of the data. This setup demonstrates why assuming "every value in a column appears uniformly" can fail.

### 2.1. Inspect actual data

```sql
SELECT status, COUNT(*) AS order_count
FROM orders_demo
GROUP BY status
ORDER BY order_count DESC;

SELECT customer_id, COUNT(*) AS order_count
FROM orders_demo
GROUP BY customer_id
ORDER BY order_count DESC
LIMIT 10;
```

`GROUP BY` queries measure actual distribution at runtime. This is observed data, distinct from estimated statistics the optimizer might currently be using.

### 2.2. Create indexes

```sql
CREATE INDEX idx_orders_demo_status
ON orders_demo(status);

CREATE INDEX idx_orders_demo_customer
ON orders_demo(customer_id);

CREATE INDEX idx_orders_demo_region_date
ON orders_demo(region, ordered_at);

ANALYZE orders_demo;
```

`ANALYZE` instructs PostgreSQL to gather/update statistics for the optimizer. After loading bulk data or drastically changing distributions, updated statistics improve cardinality estimation.

**Note:** queries in this lesson are analyzed independently. Do not run `CREATE INDEX` repeatedly with the same name in one database if the index already exists; use a fresh practice database or inspect objects first.

## 3. Why Does the Optimizer Still Scan the Table Despite an Index?

An index is usually beneficial when a filter retains few rows and index access is cheaper. However, indexes are not free: the DBMS must read index pages, look up record locations, and then potentially read corresponding data pages.

In a heap table, matching rows may sit on many different pages. If a query needs most rows, reading table pages sequentially is often less I/O than jumping across scattered pages.

### 3.1. Comparing two read paths

```mermaid
flowchart TD
    A["SELECT ... WHERE status = ..."] --> B{"Optimizer estimates matching rows"}
    B -->|"Few rows"| C["Index scan"]
    B -->|"Many rows"| D["Sequential scan"]
    C --> E["Read index pages"]
    E --> F["Follow TID to data pages"]
    F --> G["Return matching rows"]
    D --> H["Read table pages sequentially"]
    H --> G
```

This is a simplified model. A DBMS can also select bitmap scans, index-only scans, parallel scans, or combinations of strategies.

### 3.2. Index scans can require many heap accesses

Example:

```sql
SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE status = 'confirmed';
```

When roughly 88% of rows match, the index on `status` locates a huge number of TIDs (tuple identifiers). To return columns not inside the index, the DBMS must access corresponding data pages. Rows may be scattered across almost every page in the table.

An index scan plan might have to:

1. Read many index pages.
2. Collect the list of row locations.
3. Read very many heap pages, potentially out of sequential order.
4. Assemble the columns to return.

Meanwhile, a sequential scan reads table pages in storage order, skips index lookup overhead, and reduces random jumping. When almost every page must be inspected, this is typically the rational choice.

### 3.3. Conditions matching few rows favor indexes

```sql
SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE order_id = 50001;

SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE status = 'draft';
```

The first condition uses the primary key and matches at most one row. The second selects only about 1% of the data by design. Both queries stand a much higher chance of benefiting from an index than the query retrieving 88% `confirmed` orders, though the optimizer still decides using actual costs and statistics.

### 3.4. Small tables can be scanned faster

If a table spans only a few pages, a sequential scan has very low cost. Even when an index exists, reading the index and returning to the table can cost more work than reading those few pages in one pass.

This is why **you should never judge a plan solely by whether it uses an index**. The goal is minimizing total cost and execution time, not forcing every query through an index.

## 4. Cost Model: What Is the Optimizer Comparing?

The optimizer does not simply count rows. It estimates costs across alternatives, factoring in:

- Number of data pages and index pages to read.
- Likelihood that pages are already cached.
- Cost of sequential reads vs. random reads.
- Expected number of rows to filter, sort, join, or aggregate.
- CPU needed to evaluate predicates, decode tuples, and process results.
- Parallelism and worker synchronization overhead.
- Constraints from `LIMIT`, `ORDER BY`, join strategy, and data distribution.

### 4.1. Page read cost matters more than row count alone

Suppose a condition matches 1,000 rows. If all 1,000 rows sit on 10 pages, an index can be very efficient. If they are scattered across 900 pages in a 1,000-page table, a sequential scan can be competitive or better.

Thus, the same matching row count can yield different plan choices depending on **physical scatter**, row size, data ordering, and caching.

### 4.2. Random vs. sequential reads

Index lookups lead to fetching data pages by row location. When locations are scattered, random access costs rise. Sequential scans exploit contiguous page reads and read-ahead.

On SSDs, random I/O is often cheaper relative to HDDs, yet not zero. In RAM cache, reads avoid storage hits, though CPU, memory bandwidth, and memory access still carry costs.

### 4.3. Cost in EXPLAIN is not milliseconds

In PostgreSQL, `cost` is a relative unit estimated by the optimizer, not execution time in milliseconds. It is used to compare plans within the same configuration model.

Never say "cost 100 means 100 ms." To know actual runtime, measure the query and understand measurement conditions.

Several PostgreSQL parameters influence the cost model:

- `seq_page_cost`: relative cost of a sequential page read.
- `random_page_cost`: relative cost of a random page read.
- `effective_cache_size`: estimate of cache available to a query, helping the planner judge page-caching likelihood; this is **not** an allocated RAM buffer.

Do not tune these parameters just to coerce one query into picking an index. Changing cost constants alters many plans globally; measure representative workloads and understand system-wide impact.

## 5. Statistics Help the Optimizer Estimate Cardinality

The optimizer must predict how many rows satisfy conditions before choosing a plan. Rather than running the full query to count exactly each time, it relies on pre-collected **statistics**.

Common types of statistics:

| Statistic | Meaning | Useful for |
| --- | --- | --- |
| `n_distinct` / NDV | Number of distinct values or estimate thereof. | Estimating equality, `GROUP BY`, joins. |
| `null_frac` | Fraction of `NULL` values. | Estimating `IS NULL`/`IS NOT NULL`. |
| Most common values (MCV) | Most frequent values and their frequencies. | Handling skewed distributions. |
| Histogram | Splits value domain into buckets with estimated frequencies. | Estimating range conditions like `>`, `<`, `BETWEEN`. |
| Correlation | Alignment between logical value order and physical storage order (DBMS-defined). | Estimating heap access cost via indexes in PostgreSQL. |
| Extended statistics | Joint statistics across multiple columns or expressions in PostgreSQL. | Predicates with correlation across multiple attributes. |

### 5.1. MCV: most common values

In the practice table, `customer_id = 42` appears 30,000 times, while many other customers appear far less often. If the optimizer assumed uniform frequency across all customers, it would badly misestimate customer 42.

MCVs store high-frequency values alongside their observed frequencies, allowing the optimizer to recognize `42` as unusually common.

### 5.2. Histogram: range conditions

For the query:

```sql
SELECT order_id
FROM orders_demo
WHERE total_amount BETWEEN 1000 AND 5000;
```

the optimizer must estimate how many `total_amount` values fall inside that interval. Histograms describe distribution across the range rather than assuming uniform density everywhere.

Histograms are sampled summaries; they do not store every single value. Estimates can still err when distributions are complex or data shifts rapidly.

### 5.3. Correlation: physical ordering affects cost

In PostgreSQL, the `correlation` statistic describes alignment between logical column value order and physical row order in the table. When rows with adjacent values sit near each other on storage, an index scan can read the heap with less scatter.

When correlation is near 0, index values point to scattered heap locations. When retrieving many rows, an index scan can incur heavy random I/O.

**Correlation here is not a statistical correlation between two business columns.** It is a statistic relating value order to storage placement in PostgreSQL.

## 6. ANALYZE and Stale Statistics

Statistics are only useful while they represent current data. After bulk loading, massive deletes, or sharp distribution shifts, stale statistics can mislead optimizer estimates.

In PostgreSQL:

```sql
ANALYZE orders_demo;
```

`ANALYZE` collects sample statistics for specified tables/columns. Columns can be targeted explicitly:

```sql
ANALYZE orders_demo(status, customer_id, total_amount);
```

### 6.1. Autovacuum and autoanalyze

PostgreSQL runs an autovacuum daemon to automatically execute vacuum/analyze per configured thresholds. Autoanalyze updates statistics after sufficient changes, though it does not guarantee immediate stats updates after every burst change.

For batch-loaded tables or fast-shifting distributions, running `ANALYZE` explicitly after loading or tuning thresholds may be warranted.

### 6.2. Stale statistics lead to poor plans

Example:

1. Initially 90% of orders are `draft`.
2. After a campaign, 95% of orders transition to `confirmed`.
3. Statistics still describe the old distribution.
4. The optimizer misestimates the row count for `status = 'confirmed'`.
5. It may pick an unsuitable index scan or join strategy.

This is why when a query suddenly slows down after a large update batch, inspect **statistics and execution plans** before rushing to create extra indexes.

### 6.3. Statistics target

In PostgreSQL, `default_statistics_target` and per-column targets control how detailed collected statistics are. Higher targets retain more MCV entries and histogram buckets, aiding skewed or complex distributions at the cost of extra stats collection time and storage.

Example:

```sql
ALTER TABLE orders_demo
ALTER COLUMN customer_id SET STATISTICS 500;

ANALYZE orders_demo(customer_id);
```

Do not raise targets on every column indiscriminately. Identify columns with bad estimates, test adjustments cleanly, and re-measure.

### 6.4. Inspecting PostgreSQL statistics via pg_stats

```sql
SELECT
    attname,
    null_frac,
    n_distinct,
    most_common_vals,
    most_common_freqs,
    histogram_bounds,
    correlation
FROM pg_stats
WHERE schemaname = current_schema()
  AND tablename = 'orders_demo'
  AND attname IN ('status', 'customer_id', 'total_amount')
ORDER BY attname;
```

`pg_stats` is a convenient view exposing column statistics gathered by PostgreSQL. `most_common_vals` and `most_common_freqs` list frequent values and their frequencies; `histogram_bounds` describe bucket boundaries; `null_frac` and `n_distinct` summarize nulls and distinctness; `correlation` relates value order to physical order. Access permissions may restrict visibility of certain stats, especially on sensitive data.

## 7. Multi-Column Correlation and Extended Statistics

Optimizers often assume predicates are independent unless told otherwise. That assumption fails when columns are correlated by business logic.

For instance, `region = 'south'` and `status = 'confirmed'` might co-occur far more often than independence implies. Multiplying individual probabilities without knowing correlation can yield severely wrong combined cardinality estimates.

### 7.1. Multi-predicate queries

```sql
SELECT order_id, customer_id
FROM orders_demo
WHERE region = 'south'
  AND status = 'confirmed';
```

PostgreSQL supports **extended statistics** for certain multi-column correlations:

```sql
CREATE STATISTICS st_orders_region_status
    (dependencies, mcv)
ON region, status
FROM orders_demo;

ANALYZE orders_demo;
```

- `dependencies` captures functional statistical dependencies among columns.
- `mcv` stores most common multi-column value combinations.
- PostgreSQL also supports `ndistinct` statistics for distinct tuple counts.

Extended statistics have limitations and do not solve every correlation, expression, or join. Consult version-specific docs and compare before/after estimates via `EXPLAIN`.

### 7.2. Composite indexes do not replace statistics

A composite index can support multi-column filters:

```sql
CREATE INDEX idx_orders_region_status
ON orders_demo(region, status);
```

Yet an index does not automatically supply all multi-column correlation statistics the optimizer needs. **Indexes and statistics solve two related yet distinct problems**:

- Indexes provide access structures.
- Statistics help estimate distributions and cardinalities.

## 8. Reading EXPLAIN: Estimates and Plans

In PostgreSQL, start with:

```sql
EXPLAIN
SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE status = 'draft';
```

`EXPLAIN` shows the plan and estimates used by the optimizer. For instance, a plan might include:

```text
Index Scan using idx_orders_demo_status on orders_demo
  (cost=0.29..125.00 rows=1000 width=...)
  Index Cond: ((status)::text = 'draft'::text)
```

Or:

```text
Seq Scan on orders_demo
  (cost=0.00..2100.00 rows=88000 width=...)
  Filter: ((status)::text = 'confirmed'::text)
```

These are **illustrative output shapes**, with no promise that PostgreSQL on every machine produces those exact costs, row counts, or plans.

### 8.1. Key fields to read

| Field | Meaning |
| --- | --- |
| Node type | Access/processing method, e.g., `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`. |
| `cost=startup..total` | Relative estimated cost from node startup to completion. |
| `rows` | Estimated number of rows emitted by the node. |
| `width` | Estimated average row width (bytes) in the plan. |
| `Filter` | Condition applied after fetching rows at the node. |
| `Index Cond` | Condition used to locate entries in the index. |
| `Buffers` | With `EXPLAIN ... BUFFERS`, buffer statistics from execution. |

`rows` is an estimate, not actual rows. To compare, inspect `actual rows` from `EXPLAIN ANALYZE`.

### 8.2. Comparing estimated rows vs. actual rows

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE customer_id = 12345;
```

Abbreviated example output:

```text
Index Scan using idx_orders_demo_customer on orders_demo
  (cost=... rows=... width=...)
  (actual time=... rows=2 loops=1)
  Index Cond: (customer_id = 12345)
  Buffers: shared hit=... read=...
```

This is an **illustrative template**, not real run output. If estimated rows deviate wildly from actual rows, investigate statistics, skew, column correlations, predicate expressions, and data representativeness.

**Warning:** `EXPLAIN ANALYZE` executes the query. With `SELECT`, it still consumes resources and can trigger functions with side effects. With `INSERT`, `UPDATE`, `DELETE`, or data-modifying statements, run only on test data or wrap inside a transaction and roll back when appropriate; triggers and external side effects must still be evaluated.

### 8.3. BUFFERS and I/O

In PostgreSQL:

- `shared hit`: page found in shared buffers.
- `shared read`: page loaded into shared buffers during execution; not necessarily a physical device read because the OS page cache can serve it.
- `dirtied`/`written`: pages dirtied or written per `EXPLAIN BUFFERS` semantics.

Do not equate `shared read` with direct physical SSD reads. Combine with OS metrics, storage latency, and proper monitoring tools.

## 9. Index Scan, Index Only Scan, Bitmap Scan, and Seq Scan

PostgreSQL offers multiple data-access nodes. Node selection depends on row counts, pages, needed columns, visibility, cache, and the cost model.

### 9.1. Sequential Scan

`Seq Scan` reads table pages in scan order. It is usually reasonable when:

- The table is small.
- The query needs most rows.
- No matching index exists.
- Sequential reads are cheaper than many random heap page reads.
- Parallel plans can utilize multiple workers.

`Seq Scan` does not mean a bad query. It can be the optimal plan.

### 9.2. Index Scan

`Index Scan` uses an index to find row locations and accesses data pages when columns absent from the index are required. It is usually effective when matching row counts are small and heap accesses are relatively cheap.

When many rows match and sit scattered, heap access cost can become high.

### 9.3. Bitmap Index Scan + Bitmap Heap Scan

PostgreSQL can use a bitmap scan when many rows match and grouping page locations before reading the heap is advantageous:

1. Read index to identify matching tuples/pages.
2. Build a bitmap of page/tuple locations.
3. Read heap in page batches, generally reducing back-and-forth jumping.
4. Recheck conditions if necessary.

Bitmap scan sits between row-by-row index scan and full-table scan. It may still be skipped if most of the table must be read.

### 9.4. Index Only Scan

If an index contains every column needed by the query, PostgreSQL may consider `Index Only Scan`:

```sql
CREATE INDEX idx_orders_customer_cover
ON orders_demo(customer_id)
INCLUDE (order_id, ordered_at);

EXPLAIN
SELECT order_id, ordered_at
FROM orders_demo
WHERE customer_id = 42;
```

`INCLUDE` adds payload columns to support covering queries. However, in PostgreSQL, `Index Only Scan` still depends on the **visibility map**: the DBMS must determine whether heap pages can skip visibility checks. If a page is not marked all-visible, heap fetches may still be necessary.

Thus, having all columns in an index **does not strictly guarantee** zero heap reads or that index-only scan is always faster.

## 10. Why the Optimizer Skips an Index: Common Reasons

| Cause | Example | How to check |
| --- | --- | --- |
| Condition returns most of table | `status = 'confirmed'` is 88%. | Count rows, check estimated/actual rows and pages. |
| Small table | Table spans only a few pages. | `Seq Scan` can beat index + heap. |
| Scattered heap access | Matching rows spread across many pages. | Check correlation, buffers, and bitmap plans. |
| Stale/inaccurate stats | Status distribution shifted after bulk load. | Run `ANALYZE`, compare estimated vs. actual rows. |
| Skew poorly represented | One customer holds 30% of orders. | Inspect MCVs and statistics target. |
| Predicate mismatches index | Index on `email`, query uses `LOWER(email)`. | Check expressions and expression indexes. |
| Cast/function on column | `CAST(customer_id AS text) = '42'`. | Inspect `Index Cond` and parameter types. |
| Leading composite column unfiltered | Index `(region, status)`, filter only `status`. | Check leftmost prefix and column order. |
| Query needs many non-indexed columns | Index has only `status`, query needs wide heap columns. | Consider covering index while weighing write cost. |
| Cache/cost settings | Pages are cached or random I/O is modeled costly. | Read cost model rather than forcing plans blindly. |
| Complex predicates or OR | Multiple `OR` branches. | Optimizer may choose bitmap, union, or seq scan. |
| Parameterized plan | Parameter values vary drastically in selectivity. | Check custom/generic plans and DBMS behavior. |

### 10.1. Functions on columns can prevent regular index use

With a B-tree index on `email`:

```sql
CREATE INDEX idx_users_email ON users(email);

SELECT *
FROM users
WHERE LOWER(email) = 'lan@example.test';
```

An index on raw `email` values does not necessarily support `LOWER(email)` efficiently. In PostgreSQL, you can create an expression index:

```sql
CREATE INDEX idx_users_lower_email
ON users (LOWER(email));
```

Table `users` is a standalone example; create corresponding table/columns before running. Furthermore, collations, functions, and comparison types affect index usability.

### 10.2. Implicit casts and parameter types

Query:

```sql
SELECT *
FROM orders_demo
WHERE customer_id = '42';
```

may have the literal cast to numeric by the DBMS. Yet if the application casts the **column** to text or applies an incompatible function, the access path can change. Use parameter types matching column types and read execution plans instead of guessing from SQL text.

### 10.3. OR and multiple indexes

PostgreSQL can combine multiple indexes via bitmap operations:

```sql
SELECT order_id
FROM orders_demo
WHERE customer_id = 42
   OR status = 'draft';
```

Yet if the union of both sets is huge, or bitmap construction and heap reads are costly, a sequential scan can still be cheaper. Having indexes on both columns does not guarantee the optimizer uses both.

## 11. Composite Indexes and Column Order

Composite index `(region, ordered_at)` was created in section 2.2; the definition below is repeated for convenience—**do not re-run** if it already exists:

```sql
CREATE INDEX idx_orders_demo_region_date
ON orders_demo(region, ordered_at);
```

It typically supports queries filtering `region`, or `region` plus range/ordering on `ordered_at`:

```sql
SELECT order_id, ordered_at
FROM orders_demo
WHERE region = 'south'
  AND ordered_at >= TIMESTAMPTZ '2026-06-01 00:00:00+00';
```

However, a query filtering only `ordered_at` does not necessarily exploit this composite index comparably:

```sql
SELECT order_id, ordered_at
FROM orders_demo
WHERE ordered_at >= TIMESTAMPTZ '2026-06-01 00:00:00+00';
```

### 11.1. Leftmost prefix

With composite B-tree `(a, b, c)`, the index typically supports conditions starting from the leftmost column such as:

- `a = ...`
- `a = ... AND b = ...`
- `a = ... AND b = ... AND c = ...`
- `a = ...` combined with certain range conditions on the next column.

Filtering only `b` or `c` without constraining leading columns may fail to leverage an efficient search path as expected. Exact optimization depends on DBMS, version, and index type.

### 11.2. Column order must be workload-driven

There is no simplistic rule that "the highest-selectivity column always comes first." Consider:

- Frequently occurring predicate combinations.
- Equality vs. range predicates.
- `ORDER BY`/`GROUP BY` support needs.
- Row counts and data distributions.
- Index-only/covering opportunities.
- Write overhead and index size.

Composite indexes are designed for specific query sets, not simply ordering columns by a single NDV metric.

## 12. Partial Indexes and Selective Predicates

If an application regularly queries a small subset, consider a **partial index** in PostgreSQL:

```sql
CREATE INDEX idx_orders_demo_open
ON orders_demo(ordered_at)
WHERE status = 'draft';
```

This index holds only rows satisfying `status = 'draft'`, making it smaller than a full-table index when `draft` is rare. Matching query:

```sql
SELECT order_id, ordered_at
FROM orders_demo
WHERE status = 'draft'
  AND ordered_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00';
```

The optimizer uses a partial index only when it can prove query predicates imply the index predicate. If the application uses generic parameters or differently structured expressions, proving equivalence can be constrained.

**Partial indexes are not a universal cure.** If most rows match the predicate, the index remains large; if query predicates are incompatible, the index may go unused.

## 13. Reading Plans Scientifically

An investigation workflow can follow these steps:

1. Identify the actual query and common parameters.
2. Check row counts, distributions, and `NULL`s via aggregate queries.
3. Review existing indexes and their columns/order/predicates.
4. Run `EXPLAIN` to read the estimated plan.
5. In a safe environment, run `EXPLAIN (ANALYZE, BUFFERS)` to compare estimates against actuals.
6. Locate nodes with huge estimation discrepancies, high buffer reads, or long runtimes.
7. Check statistics, filter expressions, join order, and matching indexes.
8. Change only one factor, re-run the same workload, and compare.

### 13.1. Estimated rows vs. actual rows mismatch

Example:

```text
Index Scan ... (rows=10)
             (actual rows=30000 loops=1)
```

If estimated rows are 10 while actual rows are 30,000, the optimizer underestimated by 3,000x in this illustration. This can cause it to pick an index scan even when another strategy would be better.

Check:

- Are statistics up to date?
- Is the column skewed or does it have MCVs?
- Is there correlation across predicates?
- Does the condition use functions, casts, or special collations?
- Is it a parameterized query whose parameter values vary wildly?

### 13.2. Comparing plans before/after ANALYZE

```sql
EXPLAIN
SELECT *
FROM orders_demo
WHERE customer_id = 42;

ANALYZE orders_demo;

EXPLAIN
SELECT *
FROM orders_demo
WHERE customer_id = 42;
```

If estimates change substantially, statistics influenced the decision. Yet a plan change alone does not prove better real performance; measure execution time and buffer/I/O under fair comparisons.

### 13.3. Do not force index scans to "prove" an index helps

PostgreSQL provides planner toggles such as `enable_seqscan`, yet disabling sequential scans is not a permanent optimization solution. It is useful only in controlled diagnostic experiments to observe alternative plans.

Forcing the optimizer to use an index can make queries slower on real data. Fixing statistics, predicates, indexes, or data models is usually the sustainable path.

## 14. Quick Comparison Across DBMSs

| DBMS | Statistics / estimation | Plan inspection tools | Notes |
| --- | --- | --- | --- |
| PostgreSQL | `pg_statistic`, `pg_stats`, `ANALYZE`, extended statistics | `EXPLAIN`, `EXPLAIN ANALYZE`, `BUFFERS` | Provides MCVs, histograms, correlation, and extended statistics per version. |
| MySQL/InnoDB | Persistent optimizer statistics, histograms, `ANALYZE TABLE` | `EXPLAIN`, `EXPLAIN ANALYZE` in supported versions | InnoDB persistent stats and histograms have distinct rules. |
| SQL Server | Statistics objects, histograms, density info, auto stats | Actual/estimated execution plans, `SET STATISTICS IO/TIME` | Histograms primarily describe the leading column of a stats object; includes auto-update and sampling. |
| SQLite | Planner statistics in `sqlite_stat1`, and `sqlite_stat4` if built/configured | `EXPLAIN QUERY PLAN` | `ANALYZE` gathers planner info; plan choices vary by version and compile options. |

### 14.1. MySQL/InnoDB

MySQL can use:

```sql
ANALYZE TABLE orders;
EXPLAIN SELECT * FROM orders WHERE status = 'draft';
```

The table name here is a standalone example for a MySQL schema with an `orders` table. MySQL supports histograms for certain stats/column types, with version-dependent syntax. InnoDB has its own persistent statistics and estimation mechanisms; do not infer every decision from PostgreSQL's `pg_stats`.

### 14.2. SQL Server

SQL Server manages statistics objects; inspect details via views/commands like `sys.stats`, `sys.stats_columns`, and `DBCC SHOW_STATISTICS` (with appropriate privileges). Histograms typically describe the distribution of the first column in a statistics object, so column order and supplemental stats matter.

Actual execution plans compare estimated vs. actual rows. `SET STATISTICS IO, TIME ON` reports logical reads and CPU/elapsed timing in SQL Server's format.

### 14.3. SQLite

SQLite can use:

```sql
ANALYZE;
EXPLAIN QUERY PLAN
SELECT order_id
FROM orders
WHERE status = 'draft';
```

SQLite lacks PostgreSQL-style optimizer statistics and rich execution plans. `EXPLAIN QUERY PLAN` typically shows `SCAN`/`SEARCH` and chosen indexes, rather than a full runtime actual rows/cost report equivalent to PostgreSQL `EXPLAIN ANALYZE`.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "If an index exists, the DBMS must always use it." | The optimizer chooses the plan with lower estimated cost; `Seq Scan` may be better. |
| "Higher selectivity is always better for indexes." | In this lesson, selectivity is matching row fraction; smaller ratios filter more strongly. |
| "High NDV guarantees equality queries return few rows." | Distributions can be skewed; a single value can still be hugely frequent. |
| "Index scan always does less I/O than sequential scan." | Index scans can read very many scattered heap pages. |
| "Large tables must always use indexes." | When queries fetch most of a large table, sequential scan can be more efficient. |
| "Estimated rows equals actual rows." | It is an estimate from statistics; actual rows are observed only upon execution/measurement. |
| "ANALYZE creates indexes." | `ANALYZE` collects statistics; `CREATE INDEX` builds index structures. |
| "Statistics are 100% exact." | They are typically samples/summaries; skew and complex correlations can still introduce error. |
| "Composite index `(a,b)` optimizes every query using `b`." | Leftmost prefix matters; filtering only `b` may not use the index as hoped. |
| "Covering indexes always eliminate heap access." | PostgreSQL `Index Only Scan` still depends on the visibility map. |
| "Raising statistics target is always better." | It adds collection/storage overhead; raise selectively for columns needing it. |
| "High cache hit ratio means every query is fast." | A key query might still suffer misses or CPU/lock/network bottlenecks. |
| "Forcing the planner to use an index is optimal." | Forcing plans can degrade performance; fix estimation or design root causes. |
| "EXPLAIN ANALYZE is read-only and never affects data." | It executes the query; DML and side-effect functions must be handled safely. |

## 16. Practice Exercises with Solutions

Exercises use the `orders_demo` model from section 2 and PostgreSQL syntax unless stated otherwise.

### Exercise 1 — Computing selectivity

A table has 200,000 rows. `status = 'draft'` returns 2,000 rows. Compute selectivity using the lesson's convention.

**Answer:**

\[
\frac{2,000}{200,000}=0.01=1\%
\]

The condition retains 1% of rows, so it filters relatively strongly.

### Exercise 2 — NDV and skewed distribution

`customer_id` has 50,000 distinct values, yet customer 42 has 30,000 orders out of 100,000. Why can't every `customer_id = x` be estimated identically?

**Answer:** The distribution is skewed. One value holds 30% of the data; average NDV does not capture the frequency of that hot value. MCVs help the optimizer estimate better.

### Exercise 3 — Index exists yet Seq Scan chosen

An index exists on `status`; a query filters `status = 'confirmed'` and 88% of rows match. Why might `Seq Scan` be reasonable?

**Answer:** An index scan must read the index and then access many heap pages, potentially scattered. A sequential scan reads table pages sequentially, which can cost less when most of the table must be returned.

### Exercise 4 — Strong filter condition

In a 100,000-order table, why does primary-key lookup `order_id = 50001` generally have a much better chance of using an index than `status = 'confirmed'`?

**Answer:** The primary key identifies at most one row; cardinality is tiny, allowing the index to locate the row without reading most of the table.

### Exercise 5 — Stale statistics

After an update batch, 95% of orders move to `confirmed`, yet statistics still describe the old distribution. What should be checked/done before adding a new index?

**Answer:** Inspect actual distribution and plans; run `ANALYZE` appropriately and compare estimated vs. actual rows. Consider a new index only after confirming the query truly needs another access path.

### Exercise 6 — Histogram

The optimizer needs to estimate `total_amount BETWEEN 1000 AND 5000`. Which statistic helps describe distribution across a numeric range?

**Answer:** Histogram. It summarizes frequencies across intervals, assisting range condition estimation.

### Exercise 7 — MCV

Why are MCVs useful for `customer_id = 42` in the practice dataset?

**Answer:** Customer 42 appears far more frequently than other customers. MCVs store frequent values and their frequencies, avoiding a uniform-distribution assumption.

### Exercise 8 — Reading estimated vs. actuals

`EXPLAIN ANALYZE` reports `rows=10` yet `actual rows=30000`. What does this indicate?

**Answer:** The optimizer severely underestimated cardinality. Check statistics, skew, correlations, predicates, and parameters; misestimation can lead to poor plan choices.

### Exercise 9 — Composite index

Does index `(region, ordered_at)` support a query filtering `region = 'south'` and `ordered_at >= ...`?

**Answer:** It can support it because the query uses the leading column and a range condition on the next column. Final choice still depends on cost and statistics.

### Exercise 10 — Leftmost prefix

Is index `(region, ordered_at)` guaranteed to optimize a query filtering only `ordered_at`?

**Answer:** No. Composite B-trees generally gain their advantage when conditions start from the leftmost column. Filtering only the second column does not exploit an equivalent search path.

### Exercise 11 — Index-only scan

An index holds all `SELECT` columns in PostgreSQL. Is zero heap reading guaranteed?

**Answer:** No. `Index Only Scan` also depends on the visibility map and pages' all-visible state; heap fetches may still occur.

### Exercise 12 — Functions on columns

A regular index exists on `email`, yet the query uses `LOWER(email) = ...`. What can help?

**Answer:** In PostgreSQL, consider an expression index `CREATE INDEX ... ON users (LOWER(email))`, after verifying collation, expression, and workload.

### Exercise 13 — Partial index

Only 1% of rows have `status = 'draft'` and the application frequently looks up drafts by date. Which partial index might fit?

**Answer:**

```sql
CREATE INDEX idx_orders_draft_date
ON orders_demo(ordered_at)
WHERE status = 'draft';
```

Queries must include compatible predicates so the optimizer can prove the partial index applies.

### Exercise 14 — EXPLAIN ANALYZE with DML

Can you run `EXPLAIN ANALYZE UPDATE ...` in production just to inspect runtime and discard results?

**Answer:** You should not. `EXPLAIN ANALYZE` executes the statement; `UPDATE` modifies data and fires triggers/side effects. Test only in a safe environment or a properly rolled-back transaction after assessing impact.

### Exercise 15 — Diagnosing a slow indexed query

A query filtering `customer_id = 42` has an index yet is slow. List at least five things to check.

**Suggested answer:** (1) Actual row count and selectivity of customer 42; (2) estimated rows vs. actual rows; (3) statistics/MCVs and last `ANALYZE` time; (4) `Index`/`Bitmap`/`Seq Scan` plan and buffers; (5) scattered heap pages / correlation; (6) whether output columns cause heavy heap fetches; (7) cache/I/O latency; (8) casts/functions in predicates; (9) concurrency/locks/CPU/network; (10) whether a composite/covering index suits the workload and write overhead.

## 17. Checklist When Reviewing Indexes and Execution Plans

Before concluding "missing index":

1. **Identify real queries and workloads:** common parameters, frequency, latency, and returned rows.
2. **Measure distribution:** selectivity, cardinality, NDV, `NULL`s, MCVs, and skew.
3. **Check statistics:** last `ANALYZE`, autoanalyze, statistics targets, and extended statistics.
4. **Read the plan:** node type, estimated rows, actual rows, buffers, `Filter`/`Index Cond`.
5. **Inspect index structure:** index type, column order, predicate, expression, `INCLUDE`, and predicate compatibility.
6. **Estimate pages to read:** heap/index pages, scatter, and cache likelihood.
7. **Examine total cost:** CPU, sorts, joins, locks, I/O, network, and memory.
8. **Run controlled experiments:** change one variable, run representative workload, and compare latency/buffers.
9. **Evaluate write costs:** index size, write amplification, and maintenance work.
10. **Do not force plans solely by node name:** `Seq Scan` can be the right choice.

## Key Takeaways

**An index is an access option, not an order the optimizer must obey.** If a filter returns only a few rows, an index is usually advantageous. If a filter retains most of the table, the table is small, or matching rows scatter across many pages, a sequential scan can be cheaper.

The optimizer relies on **statistics and a cost model** to estimate cardinality, pages to read, and CPU/I/O costs. MCVs, histograms, NDV, `NULL` fraction, correlation, and extended statistics describe the data; `ANALYZE` keeps statistics aligned with reality. When estimates are off, plans can be suboptimal even when indexes exist.

To investigate properly, compare **estimated rows against actual rows**, inspect buffers/I/O, and verify which columns the query requires. Only create or modify indexes when metrics demonstrate the current access path mismatches the workload; sometimes a table scan really is the best plan.
