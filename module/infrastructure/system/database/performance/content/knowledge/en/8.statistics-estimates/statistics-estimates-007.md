# Collecting Statistics by Sampling: Cost and Accuracy

The query optimizer needs to estimate the number of rows matching filter predicates, intermediate rows after joins, and the amount of data to read. These estimates directly affect choices between index seek and scan, join order, join algorithms, memory allocation, and parallel execution strategies. To make estimates, the DBMS relies on statistics about tables, columns, indexes, and data distributions.

For large tables, reading all data solely to build statistics can be costly in I/O, CPU, and time. Therefore, many DBMSs use **sampling** to infer characteristics of the entire dataset from an observed subset. Sampling reduces collection overhead, yet a small or unrepresentative sample can miss rare values, misjudge skew, and make cardinality estimates inaccurate.

In the **DATABASE_PERFORMANCE** module, it is essential to understand how to choose sample sizes, detect bias, evaluate cost, and verify how statistics affect execution plans. The goal is to gather enough information for the optimizer to make sound decisions at an appropriate operational cost.

## 1. What Are Database Statistics Used For?

Statistics are summarized descriptions of data characteristics used by the optimizer to estimate costs of execution plan alternatives. Depending on the DBMS, statistics may contain row counts, page counts, distinct counts, null fractions, common values, histograms, density, or column correlation information.

For example, consider the query:

```sql
SELECT order_id, customer_id, total_amount
FROM orders
WHERE status = 'PENDING';
```

The optimizer needs to estimate how many orders have status `PENDING`. If the estimate is too low, the DBMS may pick a nested loop with repeated index or table lookups. If the estimate is too high, it may pick a scan or hash join that consumes more resources than necessary. A reasonable estimate helps select the right access path and data-combining strategy.

Common types of statistical information:

| Information | Meaning for the Optimizer |
|---|---|
| Row count and page count | Scale of the table or index, scan and storage cost |
| Number of distinct values (NDV) | Estimating selectivity, group counts, or distinct results |
| Null fraction | Estimating null-check predicates and data distribution |
| Most common values (MCV) | Identifying frequently occurring values |
| Histogram | Describing distribution by range or value bucket |
| Density and selectivity | Estimating fraction of rows matching predicates |
| Multi-column statistics | Describing certain forms of correlation across predicates |

Not every DBMS stores the same types of statistics or uses the same estimation formulas. Names, histogram structures, bucket counts, sampling methods, and update timing differ by product and version.

## 2. Why Sample?

Suppose the `orders` table has hundreds of millions of rows. To compute the exact frequency of every value in a column, the DBMS might have to read a massive portion or all of the data, process the results, and construct statistical structures. If there are many tables and columns needing statistics, this cost can be substantial.

Sampling reduces the volume of data that must be observed. The DBMS selects a subset, computes characteristics of that subset, and applies statistical methods to estimate the whole table. A larger sample generally provides more information, though read and processing costs also increase.

The basic trade-off can be viewed as follows:

| Sample Size | Typical Cost | Accuracy Risks |
|---|---|---|
| Very small | Low, fast collection | Likely to miss rare values; unrepresentative histograms |
| Moderate | Better balance between reads and processing | Still carries error on rare groups or complex distributions |
| Large | Higher I/O, CPU, and duration | Often lowers sampling variance, though does not fix all modeling errors |
| Full data | Can be very expensive on large tables | Eliminates error from observing only a sample, yet still depends on histogram construction and estimation models |

Sampling does not mean results are always inaccurate. A properly chosen sample can describe a large dataset well at far lower cost than a full scan. Conversely, a large sample that is biased or unrepresentative can still lead to wrong conclusions.

## 3. Sampling Approaches and Bias Risks

### Random Row Sampling

Every row has an equal chance of selection according to a random rule. If the selection process is sound, the sample can reflect the overall distribution. However, enough observations are needed to have a chance of encountering rare values.

Suppose a status appears in only 0.1% of rows. If 1,000 rows are sampled independently at random, the probability of missing that value is roughly:

\[
P(\text{not encountered}) = (1 - 0.001)^{1000} \approx 36.8\%
\]

Hence, the probability of seeing at least one row from the rare group is only about 63.2%. A 1,000-row sample may suffice to estimate general trends while still missing a value important to the optimizer. This is an illustrative probability example; a DBMS's actual sampling mechanism may not sample rows independently.

### Page or Block Sampling

Some mechanisms select storage pages or blocks rather than independent individual rows. This approach can reduce access cost because the DBMS reads natural I/O units. However, if values are stored clustered together by time, tenant, or key, the sampled pages may fail to represent the overall distribution.

For example, orders from a large tenant are written sequentially into one region of pages. If sampling picks pages mostly from other regions, that large tenant's status ratio may be underestimated. Page sampling can therefore exhibit different error than random row sampling, even for the same number of observed rows.

### Stratified Sampling

When data has clear groups such as monthly partitions, tenants, or geographic regions, one can conceptually sample from each group and combine results weighted by group size. This helps prevent small groups or structurally different groups from being missed.

Not every DBMS statistics command allows operators to explicitly choose stratified sampling. This is a statistical and testing design principle; direct applicability depends on tooling and platform.

### Random vs. Biased Samples

A sample can be biased when selection favors one region, time interval, or data group. For example, reading only the newest records omits historical data; sampling only active tenants may fail to represent small tenants. Understand whether the DBMS samples by row, page, partition, or another internal method before interpreting results.

## 4. Sample Size and Accuracy

With simple random sampling, random error typically decreases as sample size increases. A useful rule of thumb is that standard error tends to drop roughly inversely with the square root of the number of observations. Halving the standard error may require increasing the number of observations roughly fourfold, holding other conditions constant.

This relationship does not mean quadrupling the sample always doubles the accuracy of every cardinality estimate. Error also depends on:

- Degree of skew in the data distribution.
- Number of distinct values and frequency of each value.
- How values are physically ordered on pages or partitions.
- Correlations between columns.
- How the DBMS builds histograms and selects most common values.
- Quality of existing statistics and the optimizer's cardinality model.

### Rare Values and Histograms

Histograms have a finite number of buckets and cannot precisely describe every value in a column with millions of distinct values. Frequently occurring values may be stored in an MCV list, while remaining values are represented by ranges or a general model.

If a rare value does not appear in the sample, statistics may fail to recognize it as a special case. If that value affects an important query, the selected plan may rely on an unsuitable average estimate. Increasing sample size or statistics granularity can help, but verify whether the issue is sample omission, an overly coarse histogram, or estimator assumptions.

### Correlation Between Columns

Suppose `tenant_id` and `status` are correlated: one tenant has mostly pending orders, while another has mostly completed orders. Separate single-column statistics may be insufficient to estimate combined predicates:

```sql
SELECT order_id
FROM orders
WHERE tenant_id = 42
  AND status = 'PENDING';
```

Even when each column's sample is large enough, assuming the two predicates are independent can still cause huge estimation error. Some DBMSs support extended statistics, multi-column statistics, or grouped histograms to partially capture correlation. Check the corresponding features of your platform.

## 5. Evaluating Estimation Accuracy

Do not judge statistics quality solely by the number of sampled rows. Compare the optimizer's estimates against actual row counts on representative queries.

### Relative Error

When actual cardinality is greater than 0, relative error can be computed as:

\[
\text{Relative error} = \frac{|\text{Estimated} - \text{Actual}|}{\text{Actual}}
\]

For example, the optimizer estimates 80,000 rows while the query actually returns 100,000 rows. Relative error is 20%. If it estimates 10,000 rows for the same actual result, relative error is 90%.

### Q-error

Q-error is commonly used to compare cardinality estimation error symmetrically in both directions:

\[
Q = \max\left(\frac{\text{Estimated}}{\text{Actual}},
\frac{\text{Actual}}{\text{Estimated}}\right)
\]

With an estimate of 80,000 and actual of 100,000, Q-error is 1.25. With an estimate of 10,000 and actual of 100,000, Q-error is 10. This metric is more symmetric than relative error when the optimizer overestimates or underestimates. Cases where estimated or actual equals 0 require explicit handling conventions when aggregating.

A high Q-error is a signal to investigate, though it does not automatically prove a query is slow. A large error at an intermediate step can heavily influence join order and memory grants; a large error at a low-impact step may make little difference. Compare errors against duration, I/O, CPU, and the execution plan.

### Testing Across Multiple Queries

Select queries representative of the workload: filters on common values, filters on rare values, multi-column combined predicates, large joins, pagination queries, and aggregate queries. For each query, record estimated rows and actual rows at key plan nodes. Compare before/after statistics updates and track both latency and resource usage.

Do not test only a single query using the newly updated column. Changing statistics can cause the optimizer to pick different plans for many statements referencing that table or column.

## 6. Cost of Collecting Statistics

Statistics cost is not just the number of rows read. A collection run can involve reading data pages, decoding rows, building histograms, counting values, computing distinctness metrics, processing index statistics, and writing new metadata.

Key cost components include:

| Component | What Drives Cost Up? | How to Monitor |
|---|---|---|
| Read I/O | Large tables, large samples, data on slow storage | Read bytes, pages read, I/O latency |
| CPU | Sample processing, sorting, counting, and building histograms | CPU time, CPU utilization during collection |
| Memory | Column counts, bucket counts, intermediate data processing | Memory grant or process memory depending on DBMS |
| Duration | Data volume and concurrent load | Start/end timestamps, wait times |
| Operational impact | Resource contention with business queries or maintenance tasks | Workload throughput, latency, and waits during collection |
| Metadata size | Number of tables, columns, indexes, and statistics granularity | Number of statistics objects, metadata footprint if exposed |

A small sample reduces data read, yet if statistics are not good enough, queries may pick expensive plans for hours or days. Therefore, weigh collection cost against subsequent operational gains.

### Impact on Production Load

Collecting statistics can compete for I/O and CPU with business queries. Depending on the DBMS and operation type, updating statistics may require locks or metadata synchronization at certain phases. Consult platform documentation on online modes, parallelism levels, and locking behavior.

Schedule collection off-peak if possible, while still accounting for business batch jobs, backups, index rebuilds, and other maintenance tasks. A statistics job running concurrently with backups or large ETL loads can spike I/O latency even if each task seems reasonable on its own.

## 7. Choosing Sample Size and Update Frequency

Do not pick a single fixed sample percentage for every table. Decisions should be based on table scale, data skew, rate of change, query criticality, and collection cost.

You can apply the following workflow:

1. **Measure the baseline:** record statistics collection duration, pages read, CPU, and workload impact.
2. **Identify critical data regions:** find filter, join, and group-by columns and values with widely varying frequencies.
3. **Verify accuracy:** compare estimated rows against actual rows on representative queries.
4. **Locate error sources:** sample too small, coarse histogram, stale statistics, multi-column correlation, or mismatched data types.
5. **Test higher sampling or granularity:** test changes in a staging environment or narrow scope, then re-measure both collection cost and plan quality.
6. **Set an appropriate schedule:** update based on data churn rate and operational windows, not solely on a fixed calendar.
7. **Monitor for regressions:** after updating, verify critical queries and related workloads.

### When Is a Larger Sample Needed?

Consider increasing sample size or granularity when:

- The table has a heavily skewed distribution and rare values affect critical queries.
- Estimated rows consistently diverge widely from actual rows.
- Histograms fail to distinguish important value groups.
- The table grows rapidly or receives new data regions that alter the distribution.
- Multi-column join queries exhibit substantial estimation errors.

### When Might a Small Sample Be Enough?

A small sample may suffice when the distribution is relatively uniform, queries are insensitive to small errors, the table changes little, or full collection cost is prohibitive. Still, verify with representative queries. Do not assume large tables always need small samples or small tables always need full scans.

### Update Frequency

Statistics can become stale after inserting, deleting, or updating substantial data. A constantly changing transactional table needs different monitoring than a slow-changing lookup table. Use modified row counts, data update rate, estimation error history, and the DBMS's auto-statistics mechanisms to decide.

Do not update too frequently if every collection is costly and the distribution barely changes. Nor should stale statistics persist once data has shifted significantly. The goal is maintaining sufficient freshness for critical queries at a reasonable cost.

## 8. Configuration and Inspection by DBMS

DBMSs provide different controls for sampling. Examples below must be adapted to your version, privileges, and operational policies.

### SQL Server

SQL Server supports collecting statistics with a specified sample rate, full scan, or letting the DBMS choose automatically in certain situations. For example:

```sql
-- Sample a subset to reduce read overhead.
UPDATE STATISTICS dbo.Orders IX_Orders_Status
WITH SAMPLE 20 PERCENT;

-- Scan all data for verification in an appropriate environment.
UPDATE STATISTICS dbo.Orders IX_Orders_Status
WITH FULLSCAN;
```

These are syntax examples for SQL Server; table and index names must exist. `SAMPLE` can reduce cost, though accuracy depends on distribution and sample selection. `FULLSCAN` consumes more resources and is not always necessary. SQL Server also has automatic statistics updates and sampling options, so inspect statistics status before running manual commands.

When checking, use statistics information in catalog views and `DBCC SHOW_STATISTICS` to view histograms, density, and update timestamps. Do not run bulk `UPDATE STATISTICS ... WITH FULLSCAN` across all large tables without assessing impact.

### PostgreSQL

PostgreSQL uses `ANALYZE` to gather statistics. Operators typically adjust the per-column statistics target with `ALTER TABLE ... SET STATISTICS`. Higher target values allow storing more detail in histograms and most-common-values lists, and generally enlarge the collected sample. This is not a syntax for specifying a direct sample percentage.

```sql
-- Increase statistics granularity for a frequently filtered column.
ALTER TABLE orders
ALTER COLUMN status SET STATISTICS 500;

-- Re-collect statistics for the table.
ANALYZE orders;
```

The value `500` is merely an illustrative example. Default levels are usually adequate for many columns; raise them only when estimation errors are measured and clear benefit exists. You can inspect statistics in `pg_stats`, including histogram bounds, most common values, and estimated distinct value counts.

If combined filter predicates involve correlation between columns, evaluate extended statistics rather than merely raising the target for individual columns. Creating extended statistics does not replace inspecting plans and actual row counts.

### Oracle Database

Oracle provides `DBMS_STATS` to gather table, column, and index statistics. `DBMS_STATS.AUTO_SAMPLE_SIZE` allows Oracle to automatically select an appropriate sample size according to the version's mechanisms. Example:

```sql
BEGIN
  DBMS_STATS.GATHER_TABLE_STATS(
    ownname          => 'SALES',
    tabname          => 'ORDERS',
    estimate_percent => DBMS_STATS.AUTO_SAMPLE_SIZE,
    method_opt       => 'FOR ALL COLUMNS SIZE AUTO'
  );
END;
/
```

Schema and table names in the example must be replaced with real objects. `AUTO_SAMPLE_SIZE` is usually the option to evaluate before hardcoding a fixed percentage. `method_opt` governs histogram collection; histograms should be created only when beneficial to estimation and the workload. Monitor collection duration, statistics state, and the impact of histogram changes on plans.

### MySQL and InnoDB

MySQL maintains InnoDB index statistics and, in supported versions, column histograms. InnoDB statistics collection can sample data pages; the number of sampled pages is controlled by settings such as `innodb_stats_persistent_sample_pages` or the table-level `STATS_SAMPLE_PAGES` option, depending on version and configuration.

```sql
-- Re-collect table statistics.
ANALYZE TABLE orders;

-- On versions supporting histograms, update column histogram.
ANALYZE TABLE orders
UPDATE HISTOGRAM ON status WITH 64 BUCKETS;
```

The bucket count `64` is only an example. Histograms help describe column distributions for the optimizer, but do not replace all index statistics. Consult documentation for your exact version on page sampling, statistics persistence, histograms, and applicability scope before changing system variables.

## 9. Example of Investigating Insufficiently Accurate Statistics

Suppose a query filtering orders by `status` usually runs well, yet degrades sharply after data growth. The actual execution plan shows:

| Metric | Before Statistics Update | After Statistics Update |
|---|---:|---:|
| Estimated rows | 8,000 | 95,000 |
| Actual rows | 100,000 | 100,000 |
| Q-error | 12.5 | ~1.05 |
| Logical reads | 18,000 | 6,500 |
| Elapsed time | 1,200 ms | 420 ms |

These numbers are illustrative examples, not a guarantee that updating statistics will yield that degree of improvement. In this scenario, fresh statistics helped the optimizer estimate closer to actual row counts and choose a more suitable plan.

The investigation workflow should further verify:

1. When were the old statistics collected and how much has the table changed since then?
2. Did the old sample miss common values or new data regions?
3. Does the post-update histogram capture the distribution of interest?
4. Did the execution plan change, and does that change explain the drop in logical reads?
5. Did other queries using the same statistics become slower?
6. Is the new collection cost acceptable within the intended operational window?

If estimates remain wrong after increasing the sample, inspect multi-column correlations, filter expressions, data types, partitions, and cardinality model limitations. Continuously increasing the sample without identifying root causes may only increase maintenance overhead.

## 10. Common Mistakes

1. **Assuming larger samples are always better:** accuracy gains may not justify I/O and CPU costs.
2. **Using the same sample percentage for every table:** tables differ in distribution, size, and churn rate.
3. **Looking only at sampled row counts:** evaluate estimated rows, actual rows, and plan quality.
4. **Ignoring skewed data:** small random samples may miss rare values or critical data regions.
5. **Overlooking page-based sampling:** pages may cluster by time, tenant, or key.
6. **Updating only single-column statistics:** correlated multi-column predicates can still be misestimated.
7. **Collecting too frequently:** statistics may barely change while still consuming resources.
8. **Using FULLSCAN on every table:** full scans can spike I/O, CPU, and disrupt workloads.
9. **Skipping post-update plan verification:** fresh statistics can shift plans in undesirable directions.
10. **Applying identical syntax across all DBMSs:** SQL Server, PostgreSQL, Oracle, and MySQL have different sampling mechanisms and parameters.

## 11. Checklist for Designing Statistics Collection

- [ ] Identified critical tables, columns, indexes, and queries needing statistics.
- [ ] Considered data skew, rare values, regional distribution, and multi-column correlations.
- [ ] Understood whether the DBMS samples by row, page, or internal mechanisms.
- [ ] Measured I/O, CPU, memory, and duration cost of current collection runs.
- [ ] Compared estimated rows against actual rows on representative queries.
- [ ] Selected sample size or granularity aligned with acceptable error tolerance.
- [ ] Reviewed DBMS auto-statistics mechanisms and update schedules.
- [ ] Evaluated multi-column statistics when workloads contain correlated filter predicates.
- [ ] Tested statistics updates under controlled load conditions.
- [ ] Verified plans, latency, throughput, and resource usage after updating.

Collecting statistics via sampling is a balancing act between observation cost and estimation quality. Small samples reduce I/O, CPU, and maintenance time, yet risk missing rare values or misrepresenting skewed data. Larger samples and finer statistics can improve cardinality estimates, though you still need to check column correlations and optimizer model limits. Choose a strategy tailored to workload characteristics, verify with actual execution plans and operational metrics, and apply each DBMS's proper sampling mechanisms.
