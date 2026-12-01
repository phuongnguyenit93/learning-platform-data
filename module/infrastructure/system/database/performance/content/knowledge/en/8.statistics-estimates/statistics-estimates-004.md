# Column Correlation and the Limits of the Independence Assumption

In the **Statistics and Estimates** chapter of the **DATABASE_PERFORMANCE** module, understanding how the optimizer estimates row counts is foundational to reading execution plans and diagnosing slow queries. A common source of misestimation arises when a filter condition involves multiple correlated columns, yet the statistics used by the DBMS describe each column only in isolation.

Without information about relationships between columns, the optimizer may estimate as though predicates were independent. This assumption is sometimes good enough, but can be wildly wrong on real data. Row count misestimation can lead to wrong join order, access path, join type, or memory allocation. This lesson explains the independence assumption, how to recognize correlation, how to read discrepancies between estimated rows and actual rows, and multi-column statistics mechanisms in popular DBMSs.

## 1. The Independence Assumption in Row Estimation

The optimizer needs to predict how many rows satisfy a predicate before execution. Given a table with (N) rows and a filter condition (A), the estimated row count is usually modeled as:

\[
\widehat{N_A} = N \times \widehat{P(A)}
\]

Where \(\widehat{P(A)}\) is the selectivity estimated from statistics. When two conditions `A` and `B` are combined with `AND`, if no information about the relationship between them exists, the optimizer may use the assumption:

\[
P(A \cap B) \approx P(A) \times P(B)
\]

For example, the `orders` table has 10 million rows. Individual statistics indicate:

- 10% of orders belong to `tenant_id = 42`.
- 20% of orders have `status = 'OPEN'`.

If the two conditions are treated as independent, the estimated row count is:

\[
10,000,000 \times 0.10 \times 0.20 = 200,000
\]

However, suppose tenant 42 is a major customer and 80% of this tenant's orders are in `OPEN` status. The actual row count is:

\[
10,000,000 \times 0.10 \times 0.80 = 800,000
\]

The independent estimate is four times lower than actuals. In another scenario, if only 2% of tenant 42's orders have `OPEN` status, the actual row count is only 20,000; in that case, the independence assumption overestimates by ten times.

The key point to remember is that joint probability must come from the joint distribution, which is not always equal to the product of individual probabilities. For any two conditions:

\[
P(A \cap B) = P(A) \times P(B \mid A)
\]

The independence assumption replaces \(P(B \mid A)\) with \(P(B)\). When the probability of `B` varies significantly depending on the value of `A`, this substitution introduces error.

## 2. Recognizing Correlation Between Columns

Correlation occurs when the distribution of one column depends on the value of another column. It can be a near-deterministic relationship, a strong statistical relationship, or a weak relationship appearing only in certain data segments.

### 2.1. Examples in Business Data

| First Column | Second Column | Possible Relationship |
|---|---|---|
| `tenant_id` | `status` | Large tenants have a different open-order ratio than small tenants |
| `city` | `postal_code` | A postal code belongs to only one or a few specific regions |
| `country_code` | `currency_code` | Certain countries predominantly use a single currency |
| `product_category` | `brand_id` | A brand appears only in certain product categories |
| `event_date` | `event_type` | One event type surges during a specific period |
| `account_type` | `risk_level` | Risk-level distribution shifts depending on account type |

For example, the following query filters on two columns:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'OPEN';
```

If tenant 42 has an `OPEN` order rate completely different from the table-wide average, individual statistics on `tenant_id` and `status` are insufficient to accurately describe the row count of this combination. The query can be misestimated even when single-column statistics are both fresh and accurate.

### 2.2. Positive Correlation, Negative Correlation, and Functional Dependencies

- **Positive correlation:** a value in one column frequently appears together with a value or group of values in the other column. For example, a large `tenant_id` has a high rate of `status = 'OPEN'`.
- **Negative correlation:** when one condition holds, the other condition is less likely to hold than average. For example, a product category almost never carries a promotional status.
- **Near-deterministic dependency:** knowing the first column almost determines the second column. For example, `postal_code` usually determines an administrative region within a country.
- **Local correlation:** a relationship exists only in a subset of values or within a specific time window. For example, an event type surges during a short campaign.

Do not confuse correlation with causation. Two columns appearing together frequently does not prove one causes the other. For the optimizer, what matters is whether the joint distribution helps predict row counts better.

### 2.3. How to Check the Actual Distribution

Measure the joint distribution on representative data. For example:

```sql
SELECT tenant_id,
       status,
       COUNT(*) AS row_count
FROM orders
GROUP BY tenant_id, status
ORDER BY row_count DESC;
```

To compare the `OPEN` ratio across tenants:

```sql
SELECT tenant_id,
       COUNT(*) AS total_orders,
       SUM(CASE WHEN status = 'OPEN' THEN 1 ELSE 0 END) AS open_orders,
       1.0 * SUM(CASE WHEN status = 'OPEN' THEN 1 ELSE 0 END)
           / NULLIF(COUNT(*), 0) AS open_ratio
FROM orders
GROUP BY tenant_id
ORDER BY total_orders DESC;
```

The results help identify large tenants, tenants with anomalous status ratios, and segments with skewed distributions. On large tables, aggregate queries can be resource-intensive; run them on a replica, an analytical copy, or during a controlled load window if necessary. Sampling can be used for initial exploration, but you must understand sampling error and avoid drawing conclusions from an unrepresentative sample.

## 3. Why Single-Column Statistics Are Not Enough

A single-column histogram or frequency statistic describes the *marginal distribution* of that column. For example, the histogram of `status` may show that 20% of the entire table is `OPEN`; the histogram of `tenant_id` may show that tenant 42 accounts for 10% of the data. Two separate histograms do not tell you the `OPEN` rate specifically within tenant 42.

Consider two datasets with identical marginal distributions:

| Dataset | Tenant 42 Share | Table-Wide `OPEN` Share | `OPEN` Share Within Tenant 42 |
|---|---:|---:|---:|
| A | 10% | 20% | 80% |
| B | 10% | 20% | 2% |

Two datasets can have identical row counts for each individual value while the row count for `tenant_id = 42 AND status = 'OPEN'` differs dramatically. An optimizer armed only with single-column statistics cannot reliably distinguish these two cases.

### 3.1. Impact on Execution Plans

Cardinality misestimation can trigger cascading effects:

1. **Access path selection:** the optimizer thinks only a few rows match and chooses repeated index lookups, while actually hundreds of thousands of rows must be read.
2. **Join order selection:** the optimizer places a table with a large actual row count on the outer side of a nested loop or chooses a join order that sharply inflates intermediate datasets.
3. **Join type selection:** nested loop, hash join, or merge join may be chosen based on wrong row counts.
4. **Memory allocation:** a hash or sort may receive too small a memory grant, causing disk spills; or receive too much memory, reducing the number of concurrent queries.
5. **Time and resource prediction:** the plan may consume far more I/O, CPU, or temp space than expected.

A key warning sign is a large gap between `estimated rows` and `actual rows` at an operator. Find the first node where the discrepancy appears; upstream nodes may simply be receiving bad input from an earlier node.

### 3.2. When the Independence Assumption Is Still Useful

The independence assumption is a simple and sometimes reasonable model. If two predicates are largely unrelated in the workload, the product of individual selectivities can be a good approximation. Multi-column statistics also carry storage, collection, and management overhead; there is no need to create them for every column combination.

Prioritize investigation when:

- A query filters simultaneously on multiple columns and estimated rows are visibly wrong.
- Certain parameter values run very fast while others are unusually slow.
- Join order or join type does not fit the actual row counts.
- Columns have obvious business relationships or heavily skewed distributions.
- Single-column statistics are fresh, yet the optimizer still misestimates.

## 4. Multi-Column Statistics in PostgreSQL

PostgreSQL supports extended statistics to describe certain characteristics of multiple columns or expressions within the same table. Commonly used statistic kinds include:

- `dependencies`: describes the degree of statistical dependency between columns.
- `mcv`: stores the most common value combinations (*most common values*) along with their frequencies.
- `ndistinct`: estimates the number of distinct value combinations, useful for multi-column `GROUP BY`.

### 4.1. Creating Extended Statistics

Suppose queries frequently filter by `tenant_id` and `status`. You can create a statistics object:

```sql
CREATE STATISTICS orders_tenant_status_stats
    (dependencies, mcv, ndistinct)
ON tenant_id, status
FROM orders;

ANALYZE orders;
```

`CREATE STATISTICS` declares which columns to describe. `ANALYZE` collects data to populate the statistics. Creating the object without running `ANALYZE` leaves the optimizer without new data to use.

You can inspect collected statistics:

```sql
SELECT statistics_name,
       attnames,
       kinds,
       dependencies,
       most_common_vals,
       most_common_freqs
FROM pg_stats_ext
WHERE schemaname = 'public'
  AND tablename = 'orders';
```

`pg_stats_ext` is a convenient view for inspecting extended statistics the user has permission to read. MCV data can help the optimizer estimate specific common combinations instead of multiplying marginal selectivities of individual columns.

### 4.2. Understanding Limitations of Each Type

`dependencies` is not a general-purpose probability model for every expression. PostgreSQL primarily uses dependency statistics for simple equality comparisons between columns and constants, such as `tenant_id = 42` and `status = 'OPEN'`. It does not solve all range predicates, complex expressions, `OR` clauses, or cross-table correlations in joins.

`mcv` is useful when specific combinations appear frequently enough to make the most-common-values list. If combinations are rare or distributions shift continuously, MCV may not capture enough cases. You can adjust the statistics target when needed, though setting it too high increases collection cost and statistics size.

`ndistinct` helps estimate the number of distinct combinations, especially for multi-column `GROUP BY`. It does not replace frequency statistics for individual combinations when estimating a specific filter predicate.

For example, if queries frequently group by both tenant and status:

```sql
SELECT tenant_id, status, COUNT(*)
FROM orders
GROUP BY tenant_id, status;
```

`ndistinct` statistics can help PostgreSQL estimate group counts better. If the primary target is a combined filter predicate, `dependencies` and `mcv` may be more appropriate. Choose statistic kinds according to the type of misestimation you need to address.

### 4.3. Comparing Before and After

Before creating extended statistics, save the plan and runtime metrics for several representative parameter sets. After creating them and running `ANALYZE`, re-measure under identical conditions:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'OPEN';
```

Compare estimated rows with actual rows at the scan node and upstream nodes. If estimates improve yet duration does not decrease, the old plan may already have been reasonable or the bottleneck may lie in I/O, locking, or concurrent load. The primary goal of extended statistics is to help the optimizer understand data better; duration improvement is an outcome to measure, not a guarantee.

## 5. Multi-Column Statistics in SQL Server

SQL Server stores a histogram for the first column of a multi-column statistics object and stores density information for column prefixes. This information can help the cardinality estimator understand the distinctness of column combinations, though it is not equivalent to a full two-dimensional histogram for every value combination.

You can create statistics on column groups frequently filtered together:

```sql
CREATE STATISTICS st_orders_tenant_status
ON dbo.orders (tenant_id, status);
```

View the histogram and density vector:

```sql
DBCC SHOW_STATISTICS
    ('dbo.orders', 'st_orders_tenant_status')
WITH HISTOGRAM, DENSITY_VECTOR;
```

In the output:

- The histogram describes the distribution of the first column in the statistics list.
- The density vector provides distinctness information for column prefixes, which can aid combination estimates.
- Multi-column statistics do not record every possible joint frequency; therefore, certain complex correlations may still be misestimated.

Column order in statistics matters. If `tenant_id` is the first column, the histogram describes `tenant_id`; if reversed, the histogram describes `status`. Choose an order appropriate for the column whose distribution needs modeling, while checking other queries using the same statistics.

For a subset with a sharply different distribution, filtered statistics can be useful:

```sql
CREATE STATISTICS st_orders_open_tenant
ON dbo.orders (tenant_id)
WHERE status = 'OPEN';
```

Filtered statistics describe the distribution within the subset of rows satisfying the filter condition. They fit cases where a data segment behaves differently and the optimizer can match that statistics object to the corresponding query. Update statistics after significant data changes and inspect actual execution plans.

The Cardinality Estimator may change how it handles correlations across versions and compatibility levels. Do not assume a single independence model applies to all SQL Server releases. When estimates change after an upgrade or compatibility-level change, compare actual plans, Query Store, and relevant statistics.

## 6. Multi-Column Statistics in MySQL

MySQL maintains index statistics and column histograms. MySQL histograms describe the distribution of each individual column; they are not multi-dimensional histograms directly expressing frequencies of every column combination. Therefore, two single-column histograms can still miss correlation between `tenant_id` and `status`.

You can update table and index statistics:

```sql
ANALYZE TABLE orders;
```

With MySQL 8.0 versions supporting histograms, you can collect histograms for individual columns:

```sql
ANALYZE TABLE orders
UPDATE HISTOGRAM ON tenant_id, status
WITH 100 BUCKETS;
```

Histograms help describe the individual distributions of `tenant_id` and `status`. They can improve estimates for predicates on a single column, but do not inherently supply the conditional probability of `status` given `tenant_id`.

A composite index can provide cardinality information for index prefixes and create an access path tailored to combined predicates:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON orders (tenant_id, status, created_at);
```

This index can suit queries filtering on `tenant_id`, `status`, and a `created_at` range. Composite index statistics provide information on the number of distinct values of prefixes; that is helpful, though it does not mean the optimizer has a full detailed joint distribution for every value pair. Column order must be based on query patterns, selectivity, range predicates, and sort order. Before adding an index, measure storage size, insert/update/delete overhead, and impact on existing queries.

## 7. Extended Statistics in Oracle Database

Oracle Database supports column group statistics to describe correlations between columns within the same table. When the optimizer needs to estimate a multi-column filter condition, column group statistics can help avoid multiplying individual selectivities when data is correlated.

Example creating a column group for `tenant_id` and `status`:

```sql
SELECT DBMS_STATS.CREATE_EXTENDED_STATS(
         ownname   => 'APP',
         tabname   => 'ORDERS',
         extension => '(TENANT_ID, STATUS)'
       ) AS extension_name
FROM dual;
```

Then gather table statistics:

```sql
BEGIN
  DBMS_STATS.GATHER_TABLE_STATS(
    ownname => 'APP',
    tabname => 'ORDERS',
    method_opt => 'FOR ALL COLUMNS SIZE AUTO'
  );
END;
/
```

Column group statistics help the optimizer model column combinations in suitable cases. They do not replace single-column histograms and do not guarantee modeling every correlation or every form of expression. Creating extended statistics requires appropriate privileges; verify schema names, collection policies, and documentation for the running Oracle version.

## 8. Distinguishing Correlation Statistics from Composite Indexes

Statistics and indexes are related, yet solve two different problems:

| Mechanism | Primary Role | Question Answered |
|---|---|---|
| Single-column histogram | Describes distribution of one column | How common is a value or range of this column? |
| Multi-column / column group statistics | Describes part of the joint distribution or dependency level | Do conditions on this column group frequently occur together? |
| Composite index | Provides an access path and cardinality statistics for index prefixes | Can rows be found by multiple columns without scanning the entire table? |
| Covering index | Stores extra columns needed for reading to reduce table access | Can results be returned from the index without extra lookups? |

Creating extended statistics does not create a new access path; it helps the optimizer estimate better. Creating a composite index can create a new access path and alter read/write costs, yet does not guarantee fully describing the joint distribution. Some workloads need both; other workloads only need updating existing statistics.

## 9. Workflow for Investigating Correlation-Driven Misestimation

When discovering a query with significantly wrong estimated rows, follow this workflow:

1. **Identify the first misestimated operator.** Compare estimated rows against actual rows from the bottom up. Do not look only at the final node of the plan.
2. **Inspect filter predicates.** Identify columns used together in `WHERE`, `JOIN`, `GROUP BY` and check whether they have business relationships or skewed distributions.
3. **Measure the joint distribution.** Use `GROUP BY`, conditional ratios, or representative data samples to test the independence assumption.
4. **Check statistics quality.** Inspect update timestamps, sample sizes, histograms, distinct value counts, and recently changed data.
5. **Choose an appropriate mechanism.** Use extended statistics, column groups, multi-column statistics, filtered statistics, or composite indexes depending on the DBMS and issue.
6. **Re-collect statistics.** After creating a statistics object, execute the collection step required by the DBMS.
7. **Re-measure with the same parameter set.** Use the same data, parameters, and load conditions to compare estimated rows, actual rows, plan, elapsed time, CPU, I/O, and memory.
8. **Check related workloads.** Confirm the change does not slow down other queries or excessively increase write and storage costs.

### Decision Example

Suppose a query filtering `tenant_id = 42 AND status = 'OPEN'` has estimated rows of 20,000 while actual rows are 800,000. Investigation shows tenant 42 has an unusually high `OPEN` ratio.

- If using PostgreSQL, try extended statistics with `dependencies` and `mcv`, then run `ANALYZE`.
- If using SQL Server, inspect histograms and density vectors; consider multi-column statistics or filtered statistics for the `OPEN` group.
- If using MySQL, inspect single-column histograms, composite index statistics, and column ordering suited to the query.
- If using Oracle, inspect column group statistics and statistics collection status.

Then re-run the query with tenant 42, a small tenant, a median tenant, and another large tenant. If estimates for tenant 42 improve while other tenants degrade, re-evaluate statistics configuration and how the optimizer handles parameter groups. Do not force a single model if the workload contains groups with vastly different distributions.

## 10. Common Limitations and Mistakes

- **Assuming columns are always independent:** business data is often correlated, especially across multi-tenant, categorical, geographic, and temporal dimensions.
- **Assuming single-column histograms describe combinations:** marginal histograms do not contain full conditional probabilities across multiple columns.
- **Confusing correlation with absolute functional dependency:** near-deterministic relationships can still have exceptions, `NULL`s, or changes over time.
- **Creating multi-column statistics for every combination:** the number of combinations grows rapidly and increases collection, storage, and maintenance costs.
- **Forgetting to re-collect statistics:** creating a statistics object does not mean the optimizer already has new data.
- **Assuming extended statistics solve every join:** many multi-column statistics mechanisms describe only columns within the same table and have limitations with joins or complex expressions.
- **Equating statistics with indexes:** statistics improve estimation; indexes create access paths and alter write costs.
- **Testing only one parameter value:** one combination may improve while another segment remains misestimated.
- **Looking only at estimated cost:** you must compare actual rows, duration, I/O, CPU, memory, and spills.
- **Ignoring data freshness:** distributions can shift after batch loads, data purges, or business campaigns.

## 11. Correlation and Statistics Evaluation Checklist

- [ ] Identified columns that frequently appear together in filter conditions or grouping clauses.
- [ ] Compared marginal distributions against joint distributions on representative data.
- [ ] Located the first operator where estimated rows diverge significantly from actual rows.
- [ ] Checked freshness, sample size, and current configuration of statistics.
- [ ] Selected the right multi-column statistics type for the DBMS's capabilities.
- [ ] Re-collected statistics after creating or modifying statistics objects.
- [ ] Tested multiple parameter values and data segments with different skews.
- [ ] Re-measured plan, elapsed time, CPU, I/O, memory, and spills.
- [ ] Checked impact on other workloads, write overhead, and storage usage.
- [ ] Saved before/after results under identical conditions for future comparison.

The independence assumption is a useful approximation when columns have no substantial correlation. When data exhibits clear relationships, single-column statistics can cause the optimizer to mispredict row counts and pick a poor plan. By measuring joint distributions, pinpointing the misestimated operator, and applying appropriate multi-column statistics, operations teams can improve estimation quality and make execution plans more stable on real data.
