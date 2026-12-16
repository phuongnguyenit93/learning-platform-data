# Data Statistics, Cardinality Estimation, and Cost-Based Selection

A declarative query describes the data to retrieve and the conditions to satisfy. The query author rarely specifies which table to read first, which index to use, or which join algorithm to apply. A query optimizer takes the logical specification, uses metadata and data statistics to estimate intermediate row counts, compares execution alternatives, and selects an execution plan with a favorable estimated cost.

Three concepts connect this process:

- **Statistics:** summary information about data size and distribution.
- **Cardinality estimation:** predicting the number of rows passing through an operator or appearing in intermediate results.
- **Cost-based optimization:** combining cardinality with a cost model to compare execution plans.

Estimates need not be exact in every case, yet must be accurate enough to rank alternatives properly. A small error early in the plan can propagate across multiple joins, causing the optimizer to pick a poor join order, wrong algorithm, or inadequate memory grant. Understanding statistics and cardinality is therefore foundational for reading execution plans and diagnosing query performance.

## 1. Why does the optimizer need statistics?

Consider the query:

~~~sql
SELECT c.customer_name, o.total
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID'
  AND c.region = 'VN';
~~~

There are multiple ways to execute it:

1. Scan orders, filter status, then join with customers.
2. Scan customers, filter region, then look up orders by customer_id.
3. Use indexes on status, customer_id, or region.
4. Hash join, nested-loop join, or merge join depending on data and input ordering.

Looking at SQL alone cannot tell which option is cheaper. The optimizer must know or estimate:

- How many rows each table has and how many pages it occupies.
- What percentage of rows typically satisfy `status = 'PAID'`.
- How many customers match `region = 'VN'`.
- How many orders a customer has on average.
- Whether key values are uniformly distributed or concentrated on a few values.
- How many distinct values exist in the join column.
- Whether an index is selective enough to avoid reading most of the table.
- Whether intermediate rows fit in memory or spill to disk.

Statistics supply those signals. They are summaries, not a full copy of the data, and cannot capture every correlation.

## 2. What is cardinality?

The cardinality of a relation or intermediate result is its row count. During query optimization, the optimizer estimates cardinality at every node of the execution plan.

Example:

~~~text
Table Scan orders                 10,000,000 rows
Filter status = 'PAID'                500,000 rows
Join customers                         500,000 rows
Project customer_name, total           500,000 rows
~~~

These numbers are illustrative. The filter shrinks 10 million down to 500 thousand rows; the optimizer calls this reduction ratio the predicate's selectivity.

If relation R has N rows and predicate P has selectivity s:

\[
\widehat{| \sigma_P(R) |} = N \times s
\]

where the hat denotes an estimate. If s is estimated at 0.05 on a 10-million-row table, the expected result is:

\[
10{,}000{,}000 \times 0.05 = 500{,}000
\]

Cardinality directly shapes plan selection. A join estimated at a few dozen rows might use nested loop; if it actually produces millions of rows, that same plan becomes extremely expensive.

## 3. How do selectivity and cardinality differ?

**Selectivity** is the fraction of rows matching a condition. **Cardinality** is the estimated number of remaining rows.

| Quantity | Example | Unit |
|---|---|---|
| Table cardinality | Table orders has 10 million rows | Rows |
| Predicate selectivity | 5% of orders have status PAID | Ratio 0 to 1 |
| Filter cardinality | 500 thousand PAID orders | Rows |

In some texts and DBMSs, the term selectivity follows a different convention, such as distinctness ratio or index selectivity. Always verify definitions in specific documentation. In this lesson, predicate selectivity refers to the fraction of rows satisfying the condition.

A predicate with small selectivity filters aggressively. For example, `status = 'CANCELLED'` selecting 0.2% of rows might have selectivity 0.002. A predicate `created_at >= ...` matching 70% of rows has selectivity 0.7 and is much less selective.

Low selectivity does not automatically make an index better. An index scan can incur heavy random I/O if many rows match or matching rows scatter across many pages. The optimizer must compare total cost.

## 4. Common types of statistics

Database management systems can maintain several kinds of statistics:

| Statistic | Description | Used to estimate |
|---|---|---|
| Row count | Number of rows in a table or partition | Base cardinality |
| Page/block count | Number of data or index pages | Read cost |
| Average row width | Average row size in bytes | Byte volume, memory, I/O |
| NDV / distinct count | Number of distinct values | Equality and join selectivity |
| Null fraction | Fraction of NULL values | IS NULL / IS NOT NULL filters |
| Histogram | Value distribution across buckets | Range predicates, skew |
| MCV / frequent values | Most frequently occurring values | Equality on common values |
| Physical correlation | Correlation between key value order and physical row order | Index scan locality/I/O in some engines |
| Index statistics | Depth, leaf pages, key distribution | Index access cost |

Not every DBMS tracks all of these or uses the same algorithms. Names, scope, and refresh mechanisms depend on the DBMS, version, and storage engine.

## 5. Row count, page count, and average row width

Row count reflects logical table size. Page count reflects how many storage I/O units the table occupies. Two tables with identical row counts but different row widths can have very different scan costs.

Example:

| Table | Row count | Average width | Estimated raw data |
|---|---:|---:|---:|
| event_ids | 20 million | 24 bytes | about 480 MB |
| event_payloads | 20 million | 900 bytes | about 18 GB |

This is simple multiplication, excluding tuple/page overhead, alignment, indexes, compression, and storage formats. Still, it shows row count alone cannot estimate I/O and memory.

Page count is often more informative than raw byte count when cost models count page reads. Optimizers can estimate sequential scans via pages read, then add CPU cost for predicate checks and tuple construction.

## 6. NDV and equality predicate estimation

NDV (Number of Distinct Values) is the count of unique values in a column. If `status` has 5 distinct values uniformly distributed, an equality predicate for one value can be estimated as:

\[
s \approx \frac{1}{NDV} = \frac{1}{5} = 0.2
\]

Across 10 million rows, expected cardinality is 2 million rows.

This assumes uniform distribution. If 80% of orders are PAID and the remaining 20% split across four statuses, estimating 20% is far off for PAID.

NDV must also distinguish unique values from non-NULL row counts. When columns allow NULL, some systems exclude NULL from NDV and track null fraction separately. Equality formulas must account for comparable non-NULL rows and DBMS-specific conventions.

## 7. Null fraction

Null fraction is the share of rows with NULL in a column. If a table has 1 million rows and 10% of `shipped_at` values are NULL:

\[
\widehat{|\text{shipped\_at IS NULL}|}
= 1{,}000{,}000 \times 0.10 = 100{,}000
\]

For `IS NOT NULL`, the simple estimate is 900,000 rows.

NULL is not an ordinary value. In SQL, `column = NULL` yields UNKNOWN rather than TRUE; `IS NULL` is required. When estimating compound predicates, the optimizer also factors in null fraction to avoid treating NULL like a regular equality value.

## 8. Histograms describe data distribution

Histograms divide a value domain into buckets summarizing row counts or frequencies. They help estimate range predicates such as:

~~~sql
WHERE created_at >= DATE '2026-01-01'
  AND created_at < DATE '2026-02-01'
~~~

Knowing only min, max, and NDV leaves the optimizer blind to whether January has high or low volume. Histograms supply distribution detail.

Two common designs:

- **Equi-width:** divides the value domain into intervals of roughly equal width.
- **Equi-depth/equi-height:** divides buckets so each bucket contains roughly the same number of rows.

Engines may use value histograms, frequency histograms, bucket boundaries, or custom variants. Never assume all histograms share identical semantics.

Example range histogram:

| Bucket | Date range | Row share |
|---|---|---:|
| 1 | Jan to Mar | 10% |
| 2 | Apr to Jun | 15% |
| 3 | Jul to Sep | 25% |
| 4 | Oct to Dec | 50% |

If a predicate selects December, the histogram helps the optimizer see that data volume is far higher than in February. Uniform assumptions over time would miss this seasonality.

## 9. Most Common Values (MCV) and skew

MCV lists the most frequent values along with their frequencies. MCV is especially valuable when distributions are skewed.

Example `status` column:

| Value | Share |
|---|---:|
| PAID | 72% |
| PENDING | 18% |
| CANCELLED | 8% |
| REFUNDED | 2% |

If the optimizer used only NDV = 4 and assumed uniformity, each status would be estimated at 25%. For `status = 'PAID'`, a 25% estimate is nearly three times too low.

MCV lets the optimizer use the empirical frequency of PAID instead of 1/NDV. For values absent from MCV, the optimizer uses remaining frequency and remaining NDV.

Skew appears constantly in real data:

- One tenant is far larger than others.
- One product outsells everything else.
- One status covers most orders.
- One day spikes from a campaign.
- A default or sentinel key appears in many rows.

If a value is very common, an index on that column may offer no advantage for that equality predicate. A rare value on the same column can benefit hugely from the index.

## 10. Correlation between columns

Optimizers frequently estimate combined predicates. A simple assumption treats predicates as independent:

\[
sel(P \land Q) \approx sel(P) \times sel(Q)
\]

Example:

- 20% of customers live in Vietnam.
- 10% of customers are VIPs.

If both attributes are independent, the share who are both in Vietnam and VIP is estimated at 2%.

However, if the VIP program applies only to Vietnamese customers, the intersection may exceed 2%. If VIPs live mostly elsewhere, it may be far lower.

This is inter-column correlation (multivariate correlation). It differs from physical correlation in some catalogs: physical correlation describes how closely a column's value order matches physical row order on storage, affecting heap lookup locality during index scans. Per-column statistics alone cannot express every joint relationship. Some DBMSs support extended statistics, multivariate MCVs, distinct counts, or dependency statistics to capture multi-column relationships partially.

Example:

~~~sql
WHERE country = 'VN'
  AND currency = 'VND'
~~~

These two conditions are nearly functionally dependent: currency is usually determined by country in this domain. Multiplying independent selectivities can severely underestimate matching rows.

## 11. Filter estimation formulas

For a table R with N rows:

### Equality

If values are non-NULL, uniformly distributed, and unskewed:

\[
sel(A = v) \approx \frac{1-nullFrac(A)}{NDV(A)}
\]

This is a baseline approximation. If v appears in MCV, using v's empirical frequency is better.

### Range

For `A < x` or an interval `[a,b)`, the optimizer needs domain distribution. With only min/max, it may assume uniformity across the interval; histograms replace this naive assumption with per-bucket estimates.

### IS NULL

\[
sel(A\ IS\ NULL) \approx nullFrac(A)
\]

### AND

If independent:

\[
sel(P \land Q) \approx sel(P)sel(Q)
\]

### OR

If independent:

\[
sel(P \lor Q)
\approx sel(P)+sel(Q)-sel(P)sel(Q)
\]

These formulas are approximate models. Real optimizers may incorporate MCVs, histograms, constraints, extended statistics, special expressions, and custom adjustments. Never rely on independence formulas when strong correlation between columns is known.

## 12. Estimating cardinality of equality joins

Consider:

~~~sql
SELECT *
FROM orders o
JOIN customers c ON o.customer_id = c.id;
~~~

A common equality-join estimation formula is:

\[
\widehat{|R \bowtie S|}
\approx
\frac{|R| \times |S|}
{\max(NDV_R(A), NDV_S(B))}
\]

where A and B are the respective join columns. This formula assumes roughly uniform distributions, appropriate domain overlap, and ignores corrections for NULLs, skew, uniqueness, or constraints.

Example:

- orders has 10 million rows.
- customers has 1 million rows.
- NDV of orders.customer_id is 800 thousand.
- NDV of customers.id is 1 million.

Simple estimate:

\[
\frac{10{,}000{,}000 \times 1{,}000{,}000}{1{,}000{,}000}
= 10{,}000{,}000
\]

The result approximates the order count because each order usually references one customer. If `customers.id` is a primary key and every customer_id references a valid customer, join rows equal the count of orders with non-NULL customer_id. When foreign keys, uniqueness, and null constraints exist, the optimizer can use them to refine estimates.

If key domains overlap only partially, or keys are skewed, this formula can be substantially off. Some optimizers use join MCV statistics, histograms, and constraints to adjust.

## 13. Join cardinality errors propagate through the plan

Cardinality estimates at one node become inputs to the next. Errors therefore compound:

~~~text
orders: 10,000,000 rows
    |
Filter status = 'PAID'
    | estimated: 500,000
    v
Join customers
    | estimated: 500,000
    v
Join products
    | estimated: 700,000
    v
Aggregate by category
    | estimated: 40 rows
~~~

If the initial filter actually selects 4 million rows instead of 500 thousand, subsequent joins process far more data. Plans chosen for small estimates may perform poorly.

Cardinality errors affect more than runtime:

- Nested loops may perform vastly more lookups than anticipated.
- Hash tables may exceed memory grants and spill.
- Sorts may write temporary runs to disk.
- Parallelism may be misallocated.
- Join orders may balloon intermediate data early.

When reading plans, locate the first node where estimated rows diverge sharply from actual rows. Misestimation there is typically the root cause of upstream errors.

## 14. What is a cost model?

Cardinality estimates row counts; the cost model estimates resources required to produce them. Cost is not necessarily actual millisecond duration. Many optimizers use internal cost units to compare plans relatively.

A conceptual model:

\[
Cost(plan) =
w_{io} \cdot I/O
+ w_{cpu} \cdot CPU
+ w_{mem} \cdot Memory
+ w_{net} \cdot Network
+ Penalties
\]

where:

- I/O: pages read/written and sequential vs. random access patterns.
- CPU: comparisons, hashing, sorting, expression evaluation, and tuple processing.
- Memory: RAM for hash tables, sorts, aggregations, and buffers.
- Network: data shipped between nodes in distributed systems.
- Penalties: disk spills, skew, materialization, or specialized overhead.

Different DBMSs implement different cost models. This formula illustrates the conceptual components, not any specific engine's exact equation.

Some optimizers distinguish **startup cost** (cost before returning the first rows) from **total cost** (cost to produce the entire result). This matters for LIMIT queries or cursors fetching rows incrementally: a low-startup plan returns early rows sooner even if total cost is higher. For queries reading all rows, total cost carries greater weight.

Memory is not always modeled simply as an additive cost term. Many engines treat memory grants as resource bounds; if a hash/sort exceeds its limit, the plan spills and additional I/O cost spikes sharply. Thus memory affects both plan feasibility and execution cost.

## 15. Sequential scan vs. index scan

Optimizers frequently weigh at least two read methods:

### Sequential/table scan

- Reads many or all table pages in storage order.
- Good when most rows are needed or the table is small.
- Benefits from read-ahead and sequential I/O.
- CPU still evaluates predicates and constructs output tuples.

### Index scan

- Traverses an index to find keys matching conditions.
- Reads matching entries and optionally looks up table rows.
- Good when selected row counts are small and an index fits.
- Can incur heavy random I/O if matching rows scatter across pages.

Example on a 10-million-row table:

| Predicate selectivity | Estimated rows | Likely trade-off |
|---:|---:|---|
| 0.01% | 1,000 | Index scan usually worth considering |
| 1% | 100,000 | Depends on clustering, row width, and cache |
| 40% | 4,000,000 | Sequential scan can be cheaper |
| 95% | 9,500,000 | Sequential scan usually wins |

These are not fixed thresholds. A covering index can avoid heap lookups; cached tables make random reads cheaper; clustered indexes or columnar storage change the math. The optimizer uses cost rather than a universal selectivity cutoff.

## 16. Comparing join algorithms by cost

Three common join algorithms:

### Nested loop join

For each row in the outer input, find matching rows in the inner input. With an indexed inner input and a small outer side, nested loop can be highly effective.

Conceptual cost:

\[
Cost_{NL} \approx Cost(outer)
+ |outer| \times Cost(inner\ lookup)
\]

If the outer side is underestimated as tiny yet turns out huge, lookup counts explode.

### Hash join

Builds a hash table from one input (typically the smaller one), then scans the other input to probe:

\[
Cost_{Hash} \approx Cost(build) + Cost(probe)
\]

Hash join fits equality joins when the build hash table fits in memory. Exceeding the memory grant triggers partitioning and disk spills.

### Merge join

Reads both inputs in join-key order. If already ordered by an index or upstream operator, merge join avoids sorting. If unsorted, sort cost can be substantial.

\[
Cost_{Merge} \approx Cost(sort_R) + Cost(sort_S)
+ Cost(merge)
\]

This is a simplified view; engines also account for duplicate keys, buffering, and streaming capability.

## 17. Join order and intermediate results

With three tables A, B, and C, execution can proceed as:

~~~text
(A JOIN B) JOIN C

or

A JOIN (B JOIN C)
~~~

In relational algebra, inner joins are associative under valid conditions. Yet the two orders can yield vastly different intermediate cardinalities and costs.

Example:

- A has 10 million rows.
- B has 100 thousand rows.
- C has 1 thousand rows.
- Joining A and B produces 5 million rows.
- Joining B and C produces 200 rows.

Joining B and C first can yield a much smaller intermediate result before combining with A. Still, this holds only when actual cardinalities and access costs match; the right order depends on predicates, keys, indexes, partitioning, and join semantics.

Outer joins, semi-joins, anti-joins, and side-effecting/volatile expressions restrict reordering. Optimizers may reorder only while preserving semantics.

## 18. Cost-based choice example

Suppose `orders` has 10 million rows and an index on `status`. Query:

~~~sql
SELECT order_id, total
FROM orders
WHERE status = 'CANCELLED';
~~~

Estimated statistics:

- Table: 10 million rows.
- PAID: 70%.
- PENDING: 20%.
- CANCELLED: 1%.
- REFUNDED and others: 9%.

For CANCELLED, expected cardinality is 100 thousand rows. An index scan can save I/O if the index is selective enough and lookups are not overly scattered.

If the query changes to:

~~~sql
SELECT order_id, total
FROM orders
WHERE status = 'PAID';
~~~

Expected cardinality is 7 million rows. Scanning the index and looking up 7 million rows can cost far more than scanning the table sequentially. The optimizer may choose a sequential scan despite the index existing.

An index is not a mandatory command. It is a physical option weighed by the optimizer based on data and cost.

These cardinality figures show why two values on the same column can yield two different plans. The optimizer does not pick an index merely because it exists; it compares estimated costs across index paths, heap lookups, sequential scans, and downstream operators.

## 19. Covering indexes and lookup cost

An index can store all columns needed by a query:

~~~sql
CREATE INDEX ix_orders_status_cover
ON orders(status)
INCLUDE (order_id, total);
~~~

On DBMSs supporting INCLUDE, queries needing only status, order_id, and total can be satisfied from the index without additional table row lookups (depending on engine and visibility rules).

This shifts cost:

- Index scans avoid random heap lookups per row.
- Wider indexes consume more storage and raise write/update costs.
- Cache footprint grows.
- Inserts/updates must maintain extra index entries.

Cost-based optimizers may prefer covering indexes at higher selectivities than non-covering indexes. Index design must still balance read and write workloads, not just one query.

## 20. Stale statistics and why plans degrade

Statistics are snapshots or estimates at a point in time. As data evolves, they lose accuracy:

- Bulk loads introduce a new batch of values.
- Large deletes remove older data.
- One tenant grows rapidly.
- Status distributions shift cyclically.
- New partitions are created.
- Data skew spikes after a campaign.

When statistics go stale, the optimizer chooses plans based on wrong cardinalities. For instance, PAID used to be 10%; after a campaign, PAID reaches 90%. If MCV/histograms are unrefreshed, the optimizer may keep thinking an index scan is cheap.

DBMSs differ in auto-statistics, thresholds, sampling, and manual analyze/update commands. Never apply one generic stats command across engines; use engine-appropriate tools and check when statistics were last gathered.

## 21. Sampling and the trade-off between collection cost and accuracy

Gathering stats across entire tables can require reading huge data volumes. Sampling inspects a representative subset to cut cost:

- Larger samples give steadier estimates yet take longer.
- Small samples can miss rare values or skew.
- Random samples may underrepresent small partitions or recent regions.
- Histograms and MCVs built from samples carry sampling error.

Statistics collection consumes I/O and CPU. For huge tables or busy OLTP systems, choose collection schedules, sample rates, and incremental statistics fitting DBMS capabilities.

Increasing sample size alone does not always solve correlation. A large sample still needs appropriate statistical models to capture inter-column dependencies.

## 22. Estimated rows vs. actual rows in EXPLAIN

Execution plans typically show estimated rows; some tools collect actual rows, loops, timings, and buffer reads during real runs.

PostgreSQL example:

~~~sql
EXPLAIN
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

EXPLAIN displays the plan and estimates without normally running the query.

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

EXPLAIN ANALYZE executes the query and reports actual numbers; BUFFERS reports buffer hits/reads. Exercise care with queries having side effects: ANALYZE genuinely executes the statement. For DML, wrap in a transaction and roll back when appropriate, or test in a safe environment; note that rollback does not undo external side effects outside the database.

In PostgreSQL, `rows` in the plan indicates estimated or average per-execution rows depending on plan output; actual rows pair with loops. Multiply or interpret loops correctly when summing total processed tuples.

Other DBMSs have different EXPLAIN syntax and semantics. Always consult version-specific documentation.

## 23. How to diagnose cardinality discrepancies

A diagnostic workflow:

1. Find the first node where estimated rows diverge significantly from actual rows.
2. Identify the predicate or join at that node.
3. Inspect statistics for involved columns: row count, NDV, MCV, histogram, null fraction.
4. Check for multi-column correlations.
5. Check whether expressions/functions/casts hinder statistics usage.
6. Check partition pruning and parameter values.
7. Check whether statistics are stale or sampling was unrepresentative.
8. Refresh statistics or add multivariate stats if supported by the DBMS.
9. Re-run EXPLAIN ANALYZE under comparable conditions and compare plans.

Estimation errors are not always caused by stale stats. Sometimes the optimizer lacks correlation info, makes independence assumptions, cannot see runtime parameter distributions, or faces search-space limits.

## 24. Parameter sensitivity and parameter sniffing

A prepared statement may be called with vastly different parameters:

~~~sql
SELECT *
FROM orders
WHERE customer_id = :customer_id;
~~~

Customer A has 5 orders; customer B has 2 million orders. A plan optimal for A may fail miserably for B.

Some DBMSs use parameter sniffing or parameter-sensitive planning to inspect parameter values at compile time. Exact behavior depends on engine, version, plan cache, and prepare mode.

Possible strategies:

- Recompile for specific queries or parameters.
- Use a generic plan when compile cost is high and distributions are fairly uniform.
- Maintain multiple plans for distinct parameter buckets where supported.
- Split query paths for cases with radically different cardinalities.

Avoid blindly disabling parameter sniffing or forcing recompiles everywhere. Plan compilation costs CPU; measure workloads and understand DBMS semantics.

## 25. Partition statistics and partitioned data

On partitioned tables, statistics may exist per partition and globally. Predicates on partition keys allow skipping irrelevant partitions (partition pruning).

Example:

~~~sql
SELECT *
FROM events
WHERE event_date >= DATE '2026-10-01'
  AND event_date < DATE '2026-11-01';
~~~

If partitioned monthly, the optimizer can read only October's partition. That partition's cardinality differs from the whole table's cardinality.

Global stats estimate whole-table behavior; per-partition stats capture local distributions. Some engines support incremental statistics to refresh only modified partitions without rescanning everything.

Partition pruning and statistics complement each other: pruning picks which partitions to read; statistics estimate row counts and costs inside selected partitions.

## 26. Costs in distributed systems

In distributed query engines, cost goes beyond single-node page reads and CPU. Plans may require:

- Shuffling data across workers.
- Broadcasting a small table to many workers.
- Repartitioning by join key.
- Serializing/deserializing records.
- Reading from object storage or remote sources.
- Spilling to local disk when hashes/sorts exceed memory.

Network bytes can dominate runtime at scale. Broadcasting a small table can beat shuffling both sides; however, if statistics estimate the small table at 10 MB when it is actually 8 GB, broadcasting can exhaust worker memory.

Distributed cost models must consider:

- Cardinality and row width of each input.
- Worker count and parallelism degree.
- Network bandwidth and latency.
- Data locality.
- Partition skew.
- Memory per worker.
- Spill and remote read costs.

Join-key skew can flood one worker with most rows even if total byte volume appears modest. NDV and MCV statistics help somewhat, but runtime metrics remain vital.

## 27. Adaptive query execution

Some engines adapt plans mid-flight upon observing real cardinalities:

- Switching sort-merge join to broadcast hash join when an input proves smaller than expected.
- Coalescing or adjusting partition counts.
- Mitigating skew by splitting oversized partitions.
- Switching join strategies from runtime statistics.

This is commonly called adaptive query execution (AQE) or runtime adaptive optimization. Capabilities and triggers depend on the engine.

Adaptive execution does not replace upfront statistics. Plans still need an initial decision; runtime adaptation adjusts only supported parts and may have already spent work prior to switching.

## 28. Cardinality feedback and model updates

Some systems use execution outcomes or feedback to refine future estimates. The loop:

1. Optimizer predicts a node yields 100 thousand rows.
2. Runtime observes the node producing 5 million rows.
3. System records the discrepancy.
4. Statistics or plan models update.
5. Future compilations may select a different plan.

Feedback may take the form of actual statistics, cached plan corrections, query store insights, or runtime learning. Mechanisms vary across DBMSs.

Use feedback carefully: shifting workloads, differing parameters, or data drift can render past observations non-representative. A single execution does not necessarily represent all parameter values.

## 29. Why does the lowest estimated cost not always run fastest?

A cost model is a model, not an exact stopwatch. Discrepancies stem from:

- Cache state and buffer pool contents.
- Concurrent workloads and lock contention.
- Fluctuating storage latency.
- CPU throttling and network congestion.
- Runtime skew poorly modeled statically.
- Runtime parameters differing from compile-time values.
- Imbalanced parallel workers.
- Statistics failing to reflect new data.

Consequently, the optimizer picks the lowest estimated-cost plan in its search space, without guaranteeing the fastest execution on every run. Operators must combine EXPLAIN, runtime metrics, wait events, buffer statistics, and workload context.

## 30. When is manual intervention needed?

Fix root causes before forcing plans:

- Refresh statistics appropriately.
- Add extended statistics for correlated columns.
- Create or tune indexes with clear justification.
- Rewrite predicates to avoid unnecessary casts/functions on indexed columns.
- Declare enforced constraints so the optimizer has richer invariants.
- Adjust partitioning or clustering when workloads demand it.
- Separate queries for parameter classes with vastly different distributions.

Plan hints, forced join orders, or index hints can help when evidence shows the optimizer misbehaves and stats/model fixes are unavailable. However, hints grow stale as data or engine versions evolve. Document rationale, scope limits, and review periodically.

Never add an index merely because a column appears in SQL WHERE. Indexes raise write cost, storage usage, and maintenance overhead; evaluate the full workload.

## 31. Example of reading a plan via estimated vs. actual rows

Suppose a plan looks conceptually like:

~~~text
Hash Join
  estimated rows: 500,000
  actual rows:    4,200,000
  |
  +-- Seq Scan orders
  |     Filter: status = 'PAID'
  |     estimated rows: 500,000
  |     actual rows:    4,000,000
  |
  +-- Hash customers
        estimated rows: 1,000,000
        actual rows:    1,000,000
~~~

The large gap appears immediately at the orders filter. Join output is off too, likely as a downstream consequence of the filter misestimate. Start by checking:

- Frequency of PAID in MCVs.
- Whether statistics refreshed after a bulk update.
- Whether casts or collations alter predicate matching.
- Whether partition statistics are representative.

After refreshing statistics, re-run the query and see if the optimizer selects a better plan. Do not inspect total cost alone; inspect which node causes the error and whether the new plan improves real runtime.

## 32. Practicing a diagnostic workflow

For a slow query:

1. Capture the execution plan and runtime metrics under comparable conditions.
2. Record estimated rows and actual rows at each node.
3. Locate the first point of divergence.
4. Identify involved predicates/joins and statistics.
5. Check skew, correlation, null fraction, histograms, and NDV.
6. Check stale statistics, sampling rates, and partition coverage.
7. Inspect physical operators, join order, memory grants, and spills.
8. Test refreshed statistics or schema/index adjustments in a test environment.
9. Compare plans and real runtimes across multiple runs.
10. Monitor post-deployment to catch data drift.

Never compare a cold-cache run against a warm-cache run and declare an optimizer win. Control or record measurement conditions such as cache state, concurrency, parameters, and data volume.

## Key takeaways

Statistics describe data size and distribution; cardinality estimation predicts row counts across filters, joins, and operators; cost-based optimizers use those estimates to select physical plans. Row counts, page counts, widths, NDV, null fraction, histograms, MCVs, and correlations provide complementary views. Uniformity and independence assumptions fail when data is skewed or columns correlate; early node errors propagate into join order and memory choices. Compare estimated vs. actual rows, pinpoint the first diverging node, inspect statistics and runtime context, and consider indexes or hints only afterward. Cost is a relative model, not a time guarantee; sound execution plans must be verified on realistic workloads.
