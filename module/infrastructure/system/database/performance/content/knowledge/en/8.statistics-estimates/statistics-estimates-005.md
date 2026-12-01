# Multi-Column Statistics and Extended Statistics by DBMS

The query optimizer must estimate how many rows will flow through each step of an execution plan before choosing data scan methods, join order, join types, sorting strategies, and memory allocation. This estimate is called a cardinality estimate. If the estimate is significantly wrong, a plan may look reasonable on small data yet become slow when run on real data.

Single-column statistics typically describe the distribution of each column individually. However, business data often exhibits relationships between columns: a region code partially determines a province/city, an order status relates to a transaction type, or a product code ties to a category group. When the optimizer assumes columns are independent while they are correlated, the combined estimate can be wrong.

Multi-column statistics and extended statistics supply additional information about relationships between columns, distinct combination counts, common value groups, or expressions. Each DBMS has its own implementation and limitations. Therefore, you need to understand what types of statistics are available, when the optimizer uses them, and how to verify them with an actual execution plan.

## 1. Cardinality and the Role of Statistics

Cardinality in a query plan usually refers to the number of rows an operator or a set of predicates is estimated to produce. For example, given an `orders` table with 10 million rows, the predicate `status = 'OPEN'` might return 2 million rows. Another predicate `region_id = 12` might return 500 thousand rows.

If the optimizer knows the distribution of each column, it can estimate the selectivity of each predicate. Selectivity is the proportion of rows satisfying the condition relative to the total number of rows.

When two predicates apply to the same table, a common simple model is the independence assumption:

```text
P(A AND B) ≈ P(A) × P(B)
Estimated rows ≈ Table rows × P(A) × P(B)
```

This assumption can be useful if the two attributes are truly independent. However, if `region_id` and `province_code` are tightly related, multiplying two separate probabilities can underestimate or overestimate the actual row count.

For example, suppose a customers table has 1,000,000 rows. The condition `region_id = 4` matches 100,000 rows (10%), while `province_code = 'P04'` matches 80,000 rows (8%). If the optimizer assumes independence, the combined row count is estimated as:

```text
1,000,000 × 0.10 × 0.08 = 8,000 rows
```

Yet if all customers in province `P04` belong to region `4`, the actual result may be 80,000 rows. The estimate was 10x too low. For negatively correlated predicates, the independent estimate can likewise be many times higher than actuals.

Cardinality misestimation affects plan selection:

- The optimizer may choose a nested loop when the actual row count is large, causing table or index lookups to spike.
- The optimizer may choose a hash join or sort with an inappropriate memory footprint.
- Join order may change; an intermediate table underestimated as too small may be placed early in the join chain.
- Memory allocated for sorting, hashing, or aggregation may be insufficient, leading to disk spills.
- Estimated costs of plan branches can be wrong, causing unsuitable index or access-method choices.

Statistics do not directly dictate a single plan. The optimizer also evaluates CPU cost, I/O, configuration, indexes, parameters, and other constraints. However, cardinality is usually a critical input to that process.

## 2. Single-Column Statistics and Their Limits on Correlated Data

Single-column statistics may contain row counts, distinct counts, NULL counts, min/max values, histograms, or most common value groups. Storage format and field names vary across DBMSs.

Common types of statistical information:

| Information Type | Description | Supports Estimating |
|---|---|---|
| Row count | Total rows or rows in a partition | Scale of the dataset |
| Distinct count | Number of distinct values | Equality predicates and group counts in `GROUP BY` |
| NULL fraction | Ratio of NULL values | `IS NULL`/`IS NOT NULL` predicates |
| Minimum/maximum | Observed value boundaries | Range predicates and out-of-range predicates |
| Histogram | Value distribution by bucket or interval | Equality, range predicates, and data skew |
| Most common values (MCV) | Frequently occurring values | More accurate estimation for skewed values |
| Density/frequency | Density or frequency as defined by the DBMS | Predicate and combination estimation |

Single-column statistics can still fall short in the following situations:

1. **Functional/statistical dependencies:** one value of column A almost determines the value of column B.
2. **Common value combinations:** certain pairs or triples of values appear far more often than the remaining combinations.
3. **Distinct combination counts:** the number of distinct `(A, B)` pairs differs widely from the product or derivation from individual distinct counts.
4. **Expression predicates:** queries filter by `lower(email)`, `date(created_at)`, or computed expressions that base-column statistics do not directly describe.
5. **Data skewed by partition or time:** global statistics may not represent the slice of data a query actually reads.

### Distinguishing Forms of Extended Statistics

- **Column group / multicolumn statistics:** describes relationships or distributions of a group of columns.
- **Functional dependencies:** describes the degree to which one column depends on one or more other columns.
- **Multivariate MCV:** records common value combinations across multiple columns.
- **Multivariate distinct / ndistinct:** estimates the number of distinct combinations across multiple columns, useful for `GROUP BY` or `DISTINCT`.
- **Expression statistics:** describes the distribution of an expression used in a query predicate.
- **Filtered statistics:** describes a subset of rows satisfying a predicate, helping estimate narrow-scope workloads.

Terminology and capabilities differ across DBMSs. Not every DBMS supports all of the above statistics types, and a given statistics type may apply only to specific forms of predicates.

## 3. When Should You Create Multi-Column Statistics?

Do not create extended statistics for every column combination in a table. Every statistics object must be collected, stored, and updated; too many objects increase maintenance overhead and become hard to manage.

Consider creating multi-column statistics when there is evidence that:

- A query frequently filters simultaneously on multiple columns of the same table.
- Columns have a clear business relationship.
- The plan shows estimated rows differing from actual rows by many times at a node applying multiple predicates.
- Join order or join type does not match actual row counts.
- `GROUP BY` or `DISTINCT` on multiple columns has misestimated group counts.
- A specific value group appears very frequently and creates heavy skew.
- Filter predicates use repeated expressions where base-column statistics do not adequately describe the distribution.

Before creating them, check:

1. Which query fingerprint is affected and its cumulative execution time.
2. Whether the filter predicates reside on the same table.
3. Which node in the execution plan starts the discrepancy.
4. Whether current statistics are stale, under-sampled, or fail to reflect a new distribution.
5. Whether the issue can be resolved by updating existing statistics, rewriting predicates, or adding a suitable index.

Extended statistics do not replace indexes. Statistics help the optimizer estimate better; indexes provide a data access structure. You may need both, but they solve two different problems.

## 4. PostgreSQL: CREATE STATISTICS and ANALYZE

PostgreSQL supports extended statistics on columns of the same table. You can select statistic kinds such as `dependencies`, `ndistinct`, and `mcv`.

- `dependencies`: describes functional/statistical dependency relationships between columns, useful when values have a deterministic or near-deterministic relationship.
- `ndistinct`: estimates the number of distinct combinations of a column group, useful for `GROUP BY` and `DISTINCT`.
- `mcv`: stores most common value combinations so the optimizer estimates skewed value groups better.

### Example of Creating Extended Statistics

Suppose the `orders` table has `region_id`, `status`, and `channel`. Certain statuses appear only in certain channels or regions. You can create a statistics object:

```sql
CREATE STATISTICS st_orders_region_status
    (dependencies, ndistinct, mcv)
ON region_id, status
FROM orders;

ANALYZE orders;
```

`CREATE STATISTICS` declares the column group and statistic kinds. `ANALYZE` collects sample data to update table statistics and extended statistics objects. If you only create the object without collecting statistics, the optimizer does not yet have new data to use.

For workloads filtering by `region_id` and `status`, compare estimated rows against actual rows in `EXPLAIN ANALYZE`. You can use:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE region_id = 4
  AND status = 'OPEN';
```

Check extended statistics details in the catalog view:

```sql
SELECT
    statistics_name,
    attnames,
    kinds,
    n_distinct,
    dependencies,
    most_common_vals,
    most_common_freqs
FROM pg_stats_ext
WHERE schemaname = 'public'
  AND tablename = 'orders';
```

Schema and table names must be adjusted to match your environment. Catalog view privileges and exposed columns may depend on PostgreSQL version.

### Adjusting the Statistics Target

If a column group has a complex distribution, you can increase the statistics target for the object:

```sql
ALTER STATISTICS st_orders_region_status
    SET STATISTICS 500;

ANALYZE orders;
```

A higher target can retain more distribution detail, but increases collection time and statistics size. Only raise it when measurements show current statistics do not describe the data sufficiently.

Modern versions of PostgreSQL also support statistics on expressions. For example, when queries frequently filter by `lower(email)`, you can create expression statistics using syntax matching your running version:

```sql
CREATE STATISTICS st_customer_email_lower
ON (lower(email))
FROM customers;

ANALYZE customers;
```

Expression statistics help estimate predicates on expressions. If fast access by the expression is needed, a separate expression index may still be necessary:

```sql
CREATE INDEX idx_customer_email_lower
ON customers (lower(email));
```

Expression statistics and expression indexes serve different roles: one aids estimation, the other aids access.

### Limitations to Know

- Extended statistics are declared on columns of the same table; they are not a general mechanism for describing cross-table correlations in joins.
- Functional dependencies help only with predicate forms supported by the optimizer; do not assume they model arbitrary range predicates, expressions, or column-to-column comparisons.
- `ndistinct` mainly aids estimating distinct group counts and does not by itself make queries faster.
- `MCV` can help with skewed value combinations, but does not store every possible combination.
- You must run `ANALYZE` after creating or modifying a statistics object to collect the data.

## 5. SQL Server: Multicolumn Statistics, Density, and Filtered Statistics

SQL Server stores statistics in statistics objects. Statistics can be created automatically or manually; index statistics also contain distribution information. You can create a statistics object across multiple columns to provide additional information about combinations.

Example:

```sql
CREATE STATISTICS st_Orders_Region_Status
ON dbo.Orders (RegionId, Status)
WITH FULLSCAN;
```

`FULLSCAN` reads all data to gather statistics, which is typically more resource-intensive than sampling. For large tables, choose a method suited to your maintenance window and required accuracy.

Update a specific statistics object:

```sql
UPDATE STATISTICS dbo.Orders
    st_Orders_Region_Status
WITH FULLSCAN;
```

You can inspect the contents with:

```sql
DBCC SHOW_STATISTICS
    (N'dbo.Orders', N'st_Orders_Region_Status')
WITH STAT_HEADER, DENSITY_VECTOR, HISTOGRAM;
```

### Histogram and Density Vector

In SQL Server, the histogram of a statistics object is built on the first column in the statistics column list. The density vector provides density information for column prefixes of the statistics object. Therefore, column order in a statistics object matters.

For example, with statistics on `(RegionId, Status)`, the histogram describes the distribution of `RegionId`; the density vector holds information for the `RegionId` prefix and the `(RegionId, Status)` combination. This gives the optimizer additional data on the density of the column group, but does not constitute a full multi-dimensional histogram for every value pair.

If the workload predominantly filters by `Status` first, consider another statistics object with `Status` as the leading column after measuring and evaluating costs. Creating redundant overlapping objects without clear purpose increases update overhead.

### Filtered Statistics

Filtered statistics describe a subset of rows. They are useful when a query frequently accesses a small data slice with a distribution different from the rest:

```sql
CREATE STATISTICS st_Orders_Open_Customer
ON dbo.Orders (CustomerId)
WHERE Status = 'OPEN';
```

This statistic focuses on open orders. The optimizer can use it when a query's predicate matches the filter condition. Ensure the query expression is compatible with the filtered statistics predicate; if the predicate does not match or parameterization prevents the optimizer from proving a match, the statistic may not be used.

### Inspection and Management

- Use `sys.stats`, `sys.stats_columns`, and `sys.dm_db_stats_properties` to inspect statistics objects, columns, and update metadata.
- View histograms and density with `DBCC SHOW_STATISTICS`.
- Use actual execution plans and actual row counts to verify impact.
- Monitor auto-update statistics, update timestamps, and row modification counts since the last collection.
- For large partitioned tables, evaluate incremental statistics if supported by your version and configuration.

Multi-column statistics are not the same as a composite index. They can improve combination estimates, but do not provide an access path to locate rows. If a query needs to read a small number of rows by `(RegionId, Status)`, an appropriate index may still be required.

## 6. MySQL: Single-Column Histograms and Index Prefix Statistics

MySQL provides index statistics and column histograms. InnoDB stores persistent statistics for tables and indexes; `ANALYZE TABLE` updates the distribution information the optimizer uses for estimation.

Example updating index statistics:

```sql
ANALYZE TABLE orders;
```

MySQL 8.0 supports column histograms:

```sql
ANALYZE TABLE orders
UPDATE HISTOGRAM ON status, region_id
WITH 64 BUCKETS;
```

Each histogram describes the distribution of a single column. Listing multiple columns in the statement does not create a multi-dimensional histogram describing correlation between columns.

You can inspect histograms in `INFORMATION_SCHEMA.COLUMN_STATISTICS`:

```sql
SELECT
    SCHEMA_NAME,
    TABLE_NAME,
    COLUMN_NAME,
    HISTOGRAM
FROM INFORMATION_SCHEMA.COLUMN_STATISTICS
WHERE SCHEMA_NAME = DATABASE()
  AND TABLE_NAME = 'orders';
```

Histograms are stored as JSON; you can inspect bucket counts, histogram types, and frequencies according to the structure used by your MySQL version. Check the version because representation details and optimizer usage can change.

### Composite Index Prefix Statistics

In MySQL, a composite index such as:

```sql
CREATE INDEX idx_orders_region_status
ON orders (region_id, status);
```

provides cardinality statistics for prefixes of the index. The prefixes `(region_id)` and `(region_id, status)` carry distinct information. These statistics assist the optimizer when query predicates align with column order.

You can inspect indexes and cardinality with:

```sql
SHOW INDEX FROM orders;
```

Cardinality is typically an estimated value, not an exact count at every moment. When testing, run `ANALYZE TABLE` and compare `EXPLAIN` plans before and after.

MySQL does not provide a general multi-column group extended statistics mechanism directly equivalent to PostgreSQL extended statistics or Oracle column-group statistics in mainstream releases. Built-in histograms are single-column statistics; composite index statistics provide prefix information. When data exhibits complex correlations, evaluate plans, composite indexes, predicate formulation, and data modeling options.

Certain InnoDB settings let you adjust the number of sampled pages for persistent statistics collection. Increasing the sample can improve estimates on complex distributions, but makes `ANALYZE TABLE` take longer. Do not change global parameters just to fix one query before confirming the problem lies in statistics quality.

## 7. Oracle: Column-Group and Expression Statistics

Oracle supports extended statistics for column groups and expressions via `DBMS_STATS`. Column-group statistics help the optimizer describe correlations between multiple columns in the same table.

Example creating statistics for the `(REGION_ID, STATUS)` group:

```sql
SELECT DBMS_STATS.CREATE_EXTENDED_STATS(
    ownname   => USER,
    tabname   => 'ORDERS',
    extension => '(REGION_ID, STATUS)'
)
FROM DUAL;
```

After creating the extension, gather table statistics:

```sql
BEGIN
  DBMS_STATS.GATHER_TABLE_STATS(
    ownname => USER,
    tabname => 'ORDERS',
    method_opt => 'FOR ALL COLUMNS SIZE AUTO',
    cascade => TRUE
  );
END;
/
```

Column groups are managed as part of extended statistics. When the optimizer encounters matching predicates on the column group, it can use this information to improve cardinality estimates.

Oracle also supports expression statistics, such as statistics for `UPPER(CUSTOMER_NAME)` if queries frequently filter on that expression. You can create extended statistics for expressions using `DBMS_STATS.CREATE_EXTENDED_STATS` syntax corresponding to your running version.

### Identifying Column Groups Worth Creating

Oracle provides mechanisms to report column usage in predicates, such as `DBMS_STATS.SEED_COL_USAGE` and `DBMS_STATS.REPORT_COL_USAGE`. You can use usage information to find columns that frequently appear together in filter conditions, then evaluate appropriate column groups.

Do not create every possible column group. A 20-column table has a huge number of combinations; only groups actually used by queries and showing significant correlation warrant consideration.

Package details, privileges, and extension management depend on the Oracle version. Review documentation for your deployed version before running procedures in production.

## 8. Capability Comparison Across DBMSs

| DBMS | Primary Mechanism | What Can Be Described | Notes |
|---|---|---|---|
| PostgreSQL | `CREATE STATISTICS` with `dependencies`, `ndistinct`, `MCV`; expression statistics | Column dependencies, common combinations, distinct combination counts, expressions | Requires `ANALYZE`; supported predicate forms and scopes have limits |
| SQL Server | Multicolumn statistics, index statistics, filtered statistics | Leading-column histogram, density vector for column prefixes, subset distributions | Histogram is not multi-dimensional; column order matters |
| MySQL | InnoDB index statistics, single-column histograms | Per-column distribution and composite index prefix cardinality | Built-in histograms are single-column; no equivalent general column-group extended stats |
| Oracle | `DBMS_STATS` extended column-group and expression statistics | Column correlation and expression distributions | Requires creating extensions and gathering statistics; capabilities depend on version |

Do not port syntax or assumptions verbatim across DBMSs. For example, a SQL Server create-multicolumn-statistics statement does not mean it stores a multi-dimensional histogram like a PostgreSQL MCV statistic. When switching DBMSs, map by the estimation goal to achieve, not merely by feature name.

## 9. Comprehensive Example: Correlation Statistics for Status and Sales Channel

Suppose the `orders` table has 20 million rows with the following columns:

- `region_id`: order processing region.
- `channel`: sales channel.
- `status`: order status.
- `created_at`: creation timestamp.

In the data, orders from the `PARTNER` channel appear mostly in certain regions and have a higher `PENDING` rate. A report filters simultaneously:

```sql
SELECT COUNT(*)
FROM orders
WHERE region_id = 3
  AND channel = 'PARTNER'
  AND status = 'PENDING';
```

If the optimizer only has single-column statistics, it may multiply the selectivities of the three predicates as if they were independent. Suppose each individual predicate has selectivity 10%, 5%, and 20%; the independent estimate is:

```text
20,000,000 × 0.10 × 0.05 × 0.20 = 20,000 rows
```

Yet if the predicates are positively correlated, the actual row count might be 180,000. If the estimate is only 20,000, the plan may choose joins or allocate memory based on a dataset far smaller than reality.

Troubleshooting workflow:

1. Capture the actual execution plan and locate the first node where estimated rows diverge sharply.
2. Check the query fingerprint and execution frequency to verify the query is important enough.
3. Inspect individual column distributions and business relationships among the columns.
4. Choose the statistics mechanism suited to the DBMS: PostgreSQL MCV/dependencies, SQL Server multicolumn or filtered statistics, Oracle column groups, or MySQL index-prefix statistics and single-column histograms.
5. Re-collect statistics and run the same query with comparable data, parameters, and cache state.
6. Compare estimated rows, actual rows, join order, memory grant/spill, logical reads, and duration.
7. Check other queries using the same table to ensure the improvement does not significantly degrade other plans.

Extended statistics can improve estimation, but do not guarantee faster queries if the true bottleneck is a missing index, I/O, lock contention, or network latency. Once cardinality is more accurate, evaluate the new plan and the entire workload.

## 10. Statistics and Indexes: Complementary but Not Confused

Statistics and indexes are often reviewed together, yet serve different roles:

| Component | Role | Example |
|---|---|---|
| Single-column statistics | Describes individual distribution | Histogram of `status` |
| Multi-column statistics | Describes correlation or distinct combination count | Group `(region_id, status)` |
| Expression statistics | Describes distribution of a filter expression | `lower(email)` |
| Single-column index | Provides an access path by one key | Index on `customer_id` |
| Composite index | Provides an ordered access path across multiple keys | Index `(region_id, status, created_at)` |
| Filtered/partial index | Holds a subset of rows satisfying a predicate | Index only for open orders |

A query may need extended statistics so the optimizer estimates accurately, yet still require a table scan if no suitable access path exists. Conversely, a composite index can provide prefix statistics, yet may not capture all correlations or skewed distributions.

Before creating an additional index, check:

- Filter predicates and column order of existing indexes.
- Actual number of rows the query needs to read.
- Index maintenance overhead on inserts, updates, and deletes.
- Storage footprint, I/O, and maintenance duration.
- Whether the main flaw lies in cardinality estimation or in the data access path.

## 11. Collection Timing and Statistics Quality

Statistics can become stale as data changes. A table growing by millions of records, a new status dominating the data, or old data being archived can shift the distribution far away from the last collection.

Causes of unrepresentative statistics:

- Collecting from too small a sample on highly skewed data.
- Rapid data changes after the last `ANALYZE` or statistics update.
- Partitioned tables having differing distributions across partitions.
- Important rare values missing from the sample.
- Histograms having too few buckets to describe critical distribution regions.
- Global statistics masking the distribution of a subset or a specific tenant.
- Query parameters having widely varying selectivities across invocations.

Increasing sample size or statistics target can improve distribution modeling, but increases collection overhead and may enlarge metadata size. Measure collection duration, system load impact, and cardinality improvement.

For partitioned tables, understand how the DBMS uses local, global, or combined statistics. A query reading only a new partition may need statistics representative of that partition; global statistics do not always describe a local dataset accurately. Partition statistics management capabilities and syntax vary across DBMSs.

### Prepared Statements and Parameters

A query can receive many parameter values with differing selectivities. For example, `status = 'ARCHIVED'` might return millions of rows, whereas `status = 'PENDING'` returns only a few thousand. A shared plan or a plan optimized for one parameter may perform poorly for another parameter, depending on the DBMS's parameter sniffing or generic/custom plan behavior.

When testing, try representative parameter groups and inspect actual plans. Do not conclude statistics are wrong simply because one parameter value produces a different plan; that may be a legitimate difference in selectivity.

## 12. Workflow for Diagnosing Cardinality Misestimation

Follow a repeatable workflow:

1. **Select a high-impact query.** Base selection on cumulative elapsed time, p95/p99, execution frequency, and business impact.
2. **Collect the actual plan.** Record estimated rows, actual rows, loops, duration, buffer/logical reads, and spills if provided by the tool.
3. **Locate the first misestimated node.** Errors at an early node can propagate through subsequent join steps.
4. **Inspect predicates.** Identify single-column predicates, multi-column predicates, expressions, ranges, join predicates, and parameters.
5. **Check current statistics.** Inspect update timestamps, sampling, histograms, distinct counts, MCVs, or density.
6. **Evaluate correlation.** Use domain knowledge and aggregate queries to confirm whether columns have dependencies or skewed combinations.
7. **Choose the right DBMS mechanism.** Create or update multi-column statistics, filtered statistics, expression statistics, or appropriate histograms.
8. **Re-collect statistics.** Use commands and maintenance windows suited to the DBMS.
9. **Compare under identical conditions.** Keep data, parameters, cache state, and load level as identical as possible.
10. **Evaluate the broader workload.** Check other queries, write overhead, statistics update cost, and storage footprint.

When misestimation appears at a join node between two tables, multi-column statistics on a single table may not fully solve the issue. Inspect statistics for both tables, join key distributions, uniqueness, foreign keys, actual row counts, and potential cross-table correlations. Do not assume every join error can be fixed with a column group.

## 13. Before-and-After Comparison Example

Suppose a query filtering orders by region and status has an actual result of 150,000 rows. Before creating multi-column statistics, the plan estimated 12,000 rows.

After creating appropriate statistics and re-collecting:

| Metric | Before | After |
|---|---:|---:|
| Estimated rows at filter node | 12,000 | 142,000 |
| Actual rows | 150,000 | 150,000 |
| Error ratio (actual/estimated) | 12.5x | ~1.06x |
| Logical reads | 420,000 | 415,000 |
| Disk spill | Yes | No |
| Query duration | 1,800 ms | 1,050 ms |

These figures are illustrative assumptions. In this case, statistics improved estimation and helped the optimizer pick a more suitable processing strategy, eliminating spills. Nearly unchanged logical reads show the amount of data needed did not drop substantially; the improvement came primarily from a better plan and resource allocation.

If duration does not drop despite more accurate estimated rows, continue checking I/O, CPU, lock waits, indexes, and result size. The goal of statistics is to give the optimizer better information; creating statistics alone does not guarantee shorter duration.

## 14. Common Mistakes

- **Creating statistics for every column combination:** increases management overhead with no evidence that the workload needs them.
- **Confusing statistics with indexes:** statistics aid estimation; they do not themselves provide a data access path.
- **Forgetting to collect after creation:** the statistics object exists, yet distribution data has not been populated.
- **Assuming multi-column histograms are identical across all DBMSs:** PostgreSQL MCVs, SQL Server density vectors, MySQL histograms, and Oracle column groups use different models.
- **Ignoring column order:** especially important for SQL Server histograms/densities and composite index prefix statistics.
- **Setting sample size or target too high:** makes `ANALYZE`/update statistics expensive for negligible gain.
- **Testing only a single parameter value:** overlooks parameter sensitivity and skewed distributions.
- **Looking only at estimated cost:** fails to compare estimated rows against actual rows and actual resource consumption.
- **Blaming multi-column statistics for every join error:** the root cause may lie in statistics of the two tables, partitioned data, predicates, or undeclared constraints.
- **Skipping checks on other queries:** a statistics change can shift plans for other workloads.

## 15. Extended Statistics Implementation Checklist

| Question | Required Verification |
|---|---|
| Does the query filter or group by multiple columns on the same table? | Clear query pattern and execution frequency documented |
| At which node do estimated rows diverge from actual rows? | First node with significant discrepancy identified |
| Do the columns have correlations or common value combinations? | Evidence from data or business rules confirmed |
| Which statistics type does the DBMS support for that case? | Appropriate selection of dependencies, MCV, density, column group, histogram, or filtered stats |
| Are current statistics fresh and adequately sampled? | Update timestamp and sample quality verified |
| Were statistics re-collected after creation/modification? | `ANALYZE`/update stats command completed |
| Does the new plan estimate closer to reality? | Estimated rows and actual rows reconciled |
| Did duration and resource usage improve? | Before/after measurements under identical conditions recorded |
| Were other queries impacted? | Related workloads verified |

## 16. Decision-Making Principles

Multi-column statistics and extended statistics are valuable when cardinality misestimation stems from correlations, skew, or combination counts that single-column statistics cannot adequately describe. PostgreSQL, SQL Server, MySQL, and Oracle provide different mechanisms; choose according to the capabilities of the running DBMS rather than applying a generic formula.

Start from the real query and the first misestimated node. Inspect data distributions, identify the relationship type between columns, create targeted statistics, and re-collect them. Then compare plans, actual row counts, I/O, memory, duration, and impact on other queries.

Good statistics help the optimizer make decisions grounded in a data description closer to reality. Performance improves only when the new decision aligns with the workload and data access paths; therefore, every change must be verified with before-and-after measurements.
