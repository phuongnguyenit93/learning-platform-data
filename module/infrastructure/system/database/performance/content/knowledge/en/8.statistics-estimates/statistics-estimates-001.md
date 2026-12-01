# Cardinality Estimation and Its Role in Plan Selection

When receiving a SQL query, the database management system's optimizer needs to predict how many rows each operation will read and produce. This prediction is called cardinality estimation. It directly affects how the DBMS accesses tables, join order, join algorithms, aggregation methods, and the amount of memory allocated to intermediate operations.

In database performance tuning, reading an execution plan without examining the quality of row estimates misses a common root cause of poor plans. A Nested Loop may be reasonable when the input has only a few rows, but very expensive if there are actually hundreds of thousands of rows. A Hash Join may run well when memory is sufficient, but will incur temporary I/O if the row count or data size is larger than expected. Therefore, it is necessary to understand how the optimizer estimates, what information statistics provide, and how to compare estimates against actual row counts.

## 1. What Is Cardinality?

In the context of query plans, cardinality usually refers to the number of rows that a relation or operator is expected to produce. For example:

- The `orders` table has 10 million rows.
- A `WHERE` condition filtering by status may retain around 2 million rows.
- Joining `orders` with `customers` may produce 2 million rows if each order belongs to one customer.
- `GROUP BY` by region may produce 12 groups.

These numbers are critical inputs for the optimizer to evaluate the cost of different plans.

Distinguish between two concepts that are often conflated:

- **Result cardinality:** the number of rows of a table, relation, or operator.
- **NDV (number of distinct values):** the number of distinct values of a column or a group of columns. For example, if the `status` column has 5 different values, the NDV of `status` is 5.

NDV is a type of statistic that helps estimate cardinality. It is not the row count of the result. If a table has 10 million rows and the `status` column has 5 values, NDV is 5, while the table's cardinality is still 10 million.

### 1.1. Estimating Row Count After a Filter Predicate

Suppose the `orders` table has N rows and the `status` column has D distinct values. If the values are uniformly distributed, there are no NULLs, and the condition is:

~~~sql
WHERE status = 'SHIPPED'
~~~

The optimizer can estimate the row count approximately as:

\[
EstimatedRows \approx \frac{N}{D}
\]

If N = 10,000,000 and D = 5, the simple estimate is 2,000,000 rows.

In practice, data is rarely distributed completely uniformly. Perhaps 70% of orders are in `COMPLETED` status, 20% are in `SHIPPED` status, and 10% are split among the remaining statuses. In that case, knowing only NDV = 5 is not enough to predict the row count for each value. The optimizer needs frequency statistics or histograms to identify common and rare values.

If the column contains NULLs, standard equality comparisons do not match NULL rows. A simple model can adjust by the non-NULL fraction:

\[
EstimatedRows \approx N \times (1-NullFraction) \times Selectivity
\]

Where Selectivity is the fraction of rows expected to satisfy the condition within the non-NULL data. The exact calculation depends on the DBMS and the predicate type.

### 1.2. Estimating Row Count After Multiple Predicates

For two predicates A and B, a common assumption is that the two predicates are independent:

\[
Selectivity(A \land B) \approx Selectivity(A) \times Selectivity(B)
\]

For example, 60% of orders have `status = 'SHIPPED'` and 70% of orders come from `channel = 'WEB'`. If the two attributes are independent, the optimizer estimates about 42% of rows satisfy both conditions simultaneously.

The independence assumption can be wrong if the columns are correlated. In a real system, orders from WEB may have a much higher SHIPPED rate than in-store orders. In that case, multiplying the two individual selectivities will underestimate or overestimate the row count.

For an OR condition, a simple way to estimate under the independence assumption is:

\[
Selectivity(A \lor B) \approx s_A + s_B - (s_A \times s_B)
\]

These formulas are intuitive models. Optimizers may use histograms, multi-column statistics, constraints, custom rules, and more complex models. Do not try to derive exact numbers solely from a simplified formula.

## 2. How Do Statistics Help the Optimizer Estimate?

Statistics are summarized descriptions of data that the optimizer uses to predict selectivity and row counts. Statistics are usually generated automatically or updated via maintenance operations, depending on the DBMS.

Important components include:

| Statistic | Meaning | Used to Estimate |
|---|---|---|
| Row count | Number of rows in a table or partition | Scale of input data |
| NDV | Number of distinct values | Selectivity of equality predicates and number of groups |
| Null fraction | Ratio of NULL values | Number of rows matching IS NULL or eligible for comparisons |
| Histogram | Value distribution by range or bucket | Equality predicates, range predicates, and common/rare values |
| Most common values (MCV) | Frequently occurring values and their frequencies | More accurate estimation for skewed values |
| Density | Key density or degree of duplication as defined by the DBMS | Predicate and join estimation |
| Multi-column statistics | Relationship between multiple columns | Combined predicates, group counts, or correlation |
| Index statistics | Distribution and cardinality of index keys | Evaluating index access feasibility |

### 2.1. Row Count and NDV

Row count indicates the table size. NDV indicates the number of distinct values of a column or column group. Both need to be updated when data changes significantly.

For example, an `events` table has 50 million rows but only 4 values in the `event_type` column. An index on `event_type` may have low selectivity if a query fetches a type accounting for 80% of the data. Meanwhile, an index on `event_id` with NDV close to the row count can be very selective for an equality predicate.

For `GROUP BY`, the NDV of the grouping columns helps predict the number of groups. With `GROUP BY region, status`, the individual NDVs of `region` and `status` do not necessarily indicate the exact number of combined pairs, especially when the two columns are correlated.

### 2.2. Histograms and Most Common Values

A histogram divides the value domain into buckets or describes the distribution according to the DBMS's specific approach. It helps the optimizer know where the data is concentrated, instead of assuming every value has the same frequency.

For example, if the `created_at` column contains data heavily concentrated in the most recent three months, a filter condition for a recent day may return many more rows than a day three years ago. A histogram helps distinguish between these two ranges.

Histograms have finite granularity. If the distribution changes rapidly, or rare values or small ranges are not well represented, estimates can still be wrong. Increasing the sample size or statistics target can improve accuracy, but increases the cost of collecting and storing statistics.

### 2.3. Single-Column Statistics and Multi-Column Correlation

Single-column statistics describe each attribute individually. When a query combines multiple predicates, the optimizer may need to know the relationship between the columns.

For example, in the `orders` table:

- `channel = 'WEB'` has a ratio of 70%.
- `status = 'SHIPPED'` has a ratio of 60%.
- However, among WEB orders, the SHIPPED rate may be 90%.

If the two columns are treated as independent, the optimizer predicts 42% of rows satisfy both conditions. If the actual figure is 63% of total rows, the actual row count is 50% higher than the estimate. This discrepancy can affect index and join choices.

Some DBMSs support multi-column statistics, dependency statistics, or combined most-common-value statistics. They help describe correlations that single-column statistics cannot represent. Capabilities and syntax differ across PostgreSQL, SQL Server, and MySQL.

## 3. How Does Cardinality Affect Plan Selection?

The optimizer typically generates or evaluates multiple execution plans, then selects the one with the lowest estimated cost according to its cost model. Cardinality affects nearly every major decision in the plan.

### 3.1. Index Seek/Scan vs. Table Scan

If a filter condition is expected to return few rows, index access is usually attractive because the engine can seek a small region of the data. If the condition returns most of the table, scanning the table sequentially can be cheaper than reading an index and performing many random lookups.

When cardinality is underestimated too low, the optimizer may choose an Index Seek accompanied by many Key Lookups or bookmark lookups. If millions of rows are actually returned, the cost of repeated lookups can be higher than a Table Scan.

When cardinality is overestimated too high, the optimizer may choose a Table Scan even though a selective index could serve the query better.

### 3.2. Join Order

For queries joining multiple tables, join order determines the size of intermediate datasets. The optimizer usually tries to apply selective filters early to reduce the number of rows that need to be joined.

If the estimated row count of a table after filtering is wrong, the optimizer may choose a join order that causes large datasets to be joined too early. An error at one step can propagate to upstream steps.

Examine the output row count of each join, not just the final row count. An intermediate join that produces millions of rows only for an upstream operator to discard most of them can be a sign to review predicates, statistics, or join order.

### 3.3. Nested Loop, Hash Join, and Merge Join

Cardinality has a direct impact on algorithm selection:

- **Nested Loop:** usually suitable when the outer input is small and the inner input has an efficient lookup path. If the actual outer input is much larger than predicted, inner lookups can be repeated far too many times.
- **Hash Join:** usually suitable for larger datasets when a hash table can be built. If the build input is larger than expected, the hash table may exceed memory and spill.
- **Merge Join:** suitable when both inputs are already ordered or the cost of sorting them is acceptable. Cardinality affects both sort and merge costs.

No single join algorithm is always best. A plan with a Nested Loop is not automatically wrong; you need to check row counts, loops, inner access method, and actual cost.

### 3.4. Sort, Aggregate, and Memory Grant

Cardinality also determines the amount of data to sort, the number of groups to aggregate, and the memory granted:

- Sorting many rows or wide rows requires more memory.
- Hash Aggregate with many groups requires a larger hash table.
- Hash Join with a large build input requires more memory.
- If underestimated, the granted memory may be insufficient and cause spills to temporary storage.
- If overestimated, too much memory may be granted, reducing concurrency for other queries.

Therefore, cardinality misestimation not only changes algorithms but also affects temporary I/O, concurrency, and system stability.

## 4. Types of Cardinality Misestimation

### 4.1. Underestimation

Estimated rows are significantly lower than actual rows. Common causes:

- Statistics are stale after loading or modifying large amounts of data.
- Common values are not sufficiently described in the histogram or MCV list.
- Predicates combine multiple correlated columns while the optimizer assumes independence.
- Compile-time parameters differ from runtime parameters.
- Post-join row estimation does not accurately model key duplication.
- Data has a skewed distribution or hot keys.

Consequences can include choosing a Nested Loop with too many iterations, choosing an Index Lookup for a large dataset, under-allocating memory grants, and causing spills.

### 4.2. Overestimation

Estimated rows are significantly higher than actual rows. Causes can include stale statistics, inaccurate distribution assumptions, missing constraint information, or overly broad join estimates.

Consequences can include choosing a Table Scan instead of selective index access, using an unnecessarily large Hash Join or Sort, over-allocating memory grants, and reducing concurrency.

### 4.3. Error Propagation Across Multiple Operators

A small error at an early node can amplify across multiple joins or filters. For example, if each step overestimates by 2x and assumptions keep multiplying, the final result can be vastly off.

When reading a plan, find the first node with a large discrepancy between estimated and actual rows. This is usually the place worth investigating first. Upstream nodes may simply be inheriting the error from their inputs.

### 4.4. Misestimation Due to Parameters and Plan Cache

A SQL statement run with different parameter values can have vastly different cardinalities. For example, a typical customer's `customer_id` has a few dozen orders, whereas a major customer has millions of orders.

A plan compiled based on one parameter may not be suitable for another parameter. Some DBMSs have mechanisms such as parameter sniffing, prepared statements, generic/custom plans, or parameter-sensitive plans to manage this situation, though behavior depends on version and configuration.

When investigating, measure multiple representative parameter values, record which values the plan was compiled and executed with, and inspect the plan cache. Do not draw conclusions from just one favorable value.

## 5. Example: Misestimation Due to Two Correlated Columns

Suppose the `orders` table has 10 million rows with the following distribution:

| Condition | Share of Entire Table |
|---|---:|
| `status = 'SHIPPED'` | 60% |
| `channel = 'WEB'` | 70% |
| Both conditions simultaneously (actual) | 54% |

Query:

~~~sql
SELECT id, customer_id, created_at
FROM orders
WHERE status = 'SHIPPED'
  AND channel = 'WEB';
~~~

If the optimizer assumes the two columns are independent, it may estimate:

\[
10,000,000 \times 0.60 \times 0.70
= 4,200,000 \text{ rows}
\]

But in reality, 54% of rows satisfy both conditions:

\[
10,000,000 \times 0.54
= 5,400,000 \text{ rows}
\]

The estimate is 1.2 million rows lower than actual; the actual row count is about 29% higher than estimated. If the query needs many columns and the optimizer chooses a non-covering index with millions of lookups, the plan can be slower than expected.

This is an illustrative example. In a real system, you need to measure actual rows and inspect single-column statistics, joint distribution, access methods, and lookup costs. A composite index on `(status, channel)` can support the predicate, but whether it is effective depends on selectivity, column order, returned columns, and write workload.

Remediation approach:

1. Confirm actual row counts for each predicate and the combined predicate.
2. Check single-column statistics and when they were last updated.
3. Check whether the DBMS supports multi-column statistics or appropriate histograms.
4. Consider multi-column statistics or a composite index based on the actual workload.
5. Re-run with the same data, parameters, and cache state.
6. Compare estimated rows, actual rows, chosen operators, I/O, and duration.

## 6. Cardinality Estimation for Joins

For an equi-join between two tables R and S on a key, a simple model when values are uniformly distributed and value domains are compatible is:

\\[
JoinRows \\approx
\\frac{|R| \\times |S|}
{\\max(NDV_R, NDV_S)}
\\]

Where |R| and |S| are the row counts of the two inputs; NDV_R and NDV_S are the numbers of distinct values of the join key on each side.

This is only an intuitive model. Actual estimation must consider whether value domains overlap, NULLs, unique keys, foreign keys, duplicate values, pre-join filters, and skewed distributions. If one side is a unique key, constraint relationships can help bound the number of matching rows. If a key appears many times on both sides, the join can produce a large number of rows due to the Cartesian product of duplicate records.

For example, `customers` has one row per `customer_id`, while `orders` has many orders per `customer_id`. Joining on `customer_id` typically produces no more than one `customers` row per `orders` row. If statistics or constraints do not reflect uniqueness, the optimizer may misestimate the row count.

When joining multiple tables:

- Check the row count of each input after filtering.
- Check the NDV and distribution of the join key on both sides.
- Verify whether unique constraints, primary keys, and foreign keys actually exist and are used by the DBMS in estimation.
- Check whether the post-join row count grows according to the expected one-to-one, one-to-many, or many-to-many relationship.
- Find the first node with a large discrepancy instead of looking only at the final result.

## 7. Measuring and Diagnosing Misestimation in Execution Plans

### 7.1. Finding Estimated Rows and Actual Rows

When you have an actual execution plan, compare estimated rows with actual rows at each node. You can use the ratio:

\[
ErrorRatio = \frac{\max(EstimatedRows, ActualRows)}
{\max(\min(EstimatedRows, ActualRows), 1)}
\]

The larger the ErrorRatio, the more notable the discrepancy. However, do not use a fixed threshold to automatically draw conclusions. A 10x error at a small node may have little impact, whereas a 2x error at a node processing tens of millions of records can be very expensive.

When reading, examine:

- Estimated rows and actual rows.
- Loops or the number of times the operator is executed.
- Row counts before and after filter/join.
- Buffer reads, logical reads, and physical reads.
- Sort/hash spills, memory grants, and temporary I/O.
- Actual duration of the operator and the entire query.

If a node is iterated multiple times, check whether the tool reports actual rows as an average per loop or as the total row count. Misreading the unit can lead to wrong conclusions.

### 7.2. PostgreSQL

You can inspect the plan with:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id
FROM orders
WHERE status = 'SHIPPED';
~~~

In the output, `rows=` in the cost section is the estimate; `actual rows=` is the actual row count as displayed by PostgreSQL; `loops=` indicates how many times the node ran. When you need to inspect column statistics:

~~~sql
SELECT
    attname,
    n_distinct,
    null_frac,
    most_common_vals,
    most_common_freqs,
    histogram_bounds
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'orders'
  AND attname IN ('status', 'channel');
~~~

`pg_stats` is a view providing the collected statistics for columns. If data changes substantially, you can update statistics in an appropriate environment:

~~~sql
ANALYZE orders;
~~~

For correlations between columns, PostgreSQL supports extended statistics:

~~~sql
CREATE STATISTICS orders_status_channel_stats
    (dependencies, mcv, ndistinct)
ON status, channel
FROM orders;

ANALYZE orders;
~~~

`dependencies` describes certain functional dependencies between columns, `mcv` stores common value combinations, and `ndistinct` helps estimate the number of groups for column combinations. Extended statistics do not solve every form of correlation or every join type; verify with an actual plan after creation.

You can increase the statistics target for an important column when the histogram or MCV list lacks sufficient detail:

~~~sql
ALTER TABLE orders
ALTER COLUMN status SET STATISTICS 500;

ANALYZE orders;
~~~

A larger statistics target can increase granularity, but also makes `ANALYZE` take longer and store more statistics. Only increase it selectively for columns with identified issues.

### 7.3. SQL Server

In the Actual Execution Plan, compare Estimated Number of Rows with Actual Number of Rows at each operator. Pay attention to join, seek/scan, sort, and aggregate nodes. If an operator has more actual rows than estimated, check the statistics used and compile-time parameters.

You can inspect statistics details:

~~~sql
DBCC SHOW_STATISTICS ('dbo.Orders', 'IX_Orders_Status')
WITH STAT_HEADER, DENSITY_VECTOR, HISTOGRAM;
~~~

The histogram of a SQL Server statistics object focuses on the first column in the key list; the density vector provides additional density information for prefixes of the column set. Therefore, column order in an index/statistics object matters when the optimizer estimates.

You can update table statistics:

~~~sql
UPDATE STATISTICS dbo.Orders;
~~~

Or use `FULLSCAN` when you need to check statistics accuracy and the collection cost is acceptable:

~~~sql
UPDATE STATISTICS dbo.Orders WITH FULLSCAN;
~~~

`FULLSCAN` should not become the default operation for every large table. Weigh duration, I/O, maintenance windows, and workload impact. SQL Server also supports filtered statistics and multi-column statistics; choose predicates and column order appropriate for actual queries.

### 7.4. MySQL

In MySQL 8.0.18 and later, `EXPLAIN ANALYZE` provides timing and actual row counts per iterator:

~~~sql
EXPLAIN ANALYZE
SELECT id, customer_id
FROM orders
WHERE status = 'SHIPPED';
~~~

Estimated `rows` in `EXPLAIN` and actual rows of the iterator must be distinguished. You can view index information and estimated cardinality:

~~~sql
SHOW INDEX FROM orders;
~~~

To update table statistics:

~~~sql
ANALYZE TABLE orders;
~~~

MySQL supports column histograms:

~~~sql
ANALYZE TABLE orders
UPDATE HISTOGRAM ON status, channel
WITH 128 BUCKETS;
~~~

Histograms can help the optimizer estimate filter predicates on the collected columns. The ability to describe multi-column correlation and how statistics are used depend on the version; do not assume single-column histograms will fully capture the relationship between `status` and `channel`.

## 8. Workflow for Improving Estimation Quality

When discovering cardinality misestimation, proceed systematically to avoid unfounded changes:

1. **Save the plan and execution conditions.** Record the SQL, parameter types, data, version, configuration, cache state, and concurrency.
2. **Find the first node with significant misestimation.** Start from leaf nodes and move upward; record estimated rows, actual rows, loops, and data size.
3. **Inspect the data.** Confirm row counts, NDV, NULLs, common values, histograms, and skewed distribution.
4. **Check statistics currency.** Check the last update time, sample size, statistics target, and recent data changes.
5. **Check for correlation.** Identify multi-column predicates, join keys, or `GROUP BY` groups with dependencies that single-column statistics cannot describe.
6. **Check parameters and plan cache.** Compare common/rare values, bind types, compiled plans, and reused plans.
7. **Choose an appropriate adjustment.** After evaluation, you may update statistics, increase statistics granularity, create multi-column statistics, adjust parameter handling, or tune indexes.
8. **Re-measure under comparable conditions.** Compare estimated/actual rows, operators, duration, I/O, memory grant, and temp usage.
9. **Verify correctness.** Compare row counts, aggregated values, NULLs, duplicates, and edge cases before/after.
10. **Monitor the overall workload.** Ensure improving one query does not excessively increase write cost, `ANALYZE` duration, or resource contention.

Not every misestimation requires creating new statistics. If statistics are already accurate but parameters vary widely per invocation, you need to address plan sensitivity. If a join produces many rows due to a legitimate business many-to-many relationship, that may be actual workload volume rather than an estimation error.

## 9. Factors That Quickly Make Statistics Stale

Statistics can become unrepresentative when:

- Bulk loading data or deleting many rows.
- Data grows rapidly over time and new values concentrate in one range.
- A business status shifts its proportion abruptly.
- A categorical column starts getting a new hot value.
- New partitions are added or data is moved between partitions.
- A correlated column changes due to business workflow changes.
- A table grows in size, yet auto-update policies have not triggered or do not update promptly enough.

Tie statistics checks to data events such as bulk loads, migrations, archiving, partition changes, and major business update batches. Updating statistics too frequently also has a cost; choose a schedule and scope appropriate for the rate of data churn.

## 10. Common Mistakes When Reading Cardinality

- **Confusing NDV with row count:** NDV is the number of distinct values; result cardinality is the number of rows.
- **Assuming uniform data distribution:** common and rare values can make selectivity far different from N/NDV.
- **Believing single-column statistics suffice for all predicates:** multiple columns may be correlated.
- **Looking only at the final node:** misestimation often starts at a lower node and propagates upward.
- **Ignoring Loops:** row count per invocation may be small while total access volume is huge.
- **Comparing estimated rows across two versions as if they use the same model:** estimation methods and cost models can change.
- **Blindly updating statistics:** fresh statistics do not guarantee fixing parameter sensitivity or correlation modeling issues.
- **Using FULLSCAN for all tables:** collection cost can outweigh benefits.
- **Creating an index solely because estimated rows are wrong:** you need to find the root cause of misestimation and determine whether an index improves the overall workload.
- **Neglecting correctness when rewriting SQL:** changing predicates or joins can alter row counts because the semantics changed.

## 11. Cardinality Evaluation Checklist

- [ ] Distinguished result row count from column NDV.
- [ ] Recorded table row count and statistics of filter/join columns.
- [ ] Reviewed histograms, MCV, NULL fraction, or equivalent statistics.
- [ ] Checked for skewed distributions and correlations between columns.
- [ ] Compared estimated rows with actual rows from leaf nodes upward.
- [ ] Checked loops and total access volume of iterated operators.
- [ ] Checked row counts after each join and group counts after aggregation.
- [ ] Confirmed statistics remain appropriate for current data.
- [ ] Considered parameter types, parameter values, and plan cache.
- [ ] Evaluated impact on join algorithm, index access, sort/hash, and memory grant.
- [ ] Re-measured with representative data and workload.
- [ ] Verified business results and overall workload impact.

Cardinality estimation is the foundation for the optimizer to choose how to access data and organize operators. When statistics accurately reflect scale, distribution, and relationships between columns, the optimizer has a better chance of choosing a suitable plan. When seeing an anomalous plan, find the first point where estimated rows diverge from actuals, inspect the relevant data and statistics, and then re-measure under comparable conditions.
