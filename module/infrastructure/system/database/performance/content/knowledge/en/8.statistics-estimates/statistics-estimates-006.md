# Stale Statistics, Large Data Changes, and When to Update

The query optimizer must estimate how many rows will flow through each step of an execution plan. These estimates influence whether to scan a table or use an index, table join order, join algorithms, sorting strategies, and the amount of memory reserved for intermediate operations. If statistics describe data that differs substantially from current data, the optimizer may choose a plan that looks reasonable on stale information yet performs poorly at execution time.

In the **Statistics and Estimates** chapter of the **DATABASE_PERFORMANCE** module, this lesson focuses on identifying stale statistics, understanding the impact of large data changes, and choosing the right time to update statistics. The module builds a performance-tuning methodology grounded in workload measurements, execution plans, statistics, and data access mechanisms. Therefore, updating statistics should be driven by evidence about data distribution and workload, and then verified with actual plans and runtime metrics.

## 1. What Do Statistics Help the Optimizer Predict?

Statistics are summarized information about data that the DBMS uses to estimate the cost of query plans. Depending on the DBMS, statistics may be stored at the table, partition, column, column-group, index, or expression level.

Commonly recorded information includes:

- Table row count and data page count.
- Number of distinct values in a column (distinct count).
- NULL fraction.
- Most common values and their occurrence frequencies.
- Histograms describing value distribution across intervals or groups.
- Correlations between columns or extended statistics.
- Page count, tree height, distinctness, and structural characteristics of indexes.
- Per-partition statistics and aggregated parent-table statistics.

For example, an `orders` table has 20 million rows. Statistics indicate that the `status` column has four distinct values, where `PAID` accounts for 90%, `PENDING` accounts for 7%, `CANCELLED` accounts for 2%, and `FAILED` accounts for 1%. The optimizer can use this distribution to predict row counts for filter predicates.

If a query filters `status = 'FAILED'`, the expected row count can be small. If the query filters `status = 'PAID'`, the expected row count can be very large. Merely knowing there are four distinct values is not enough to distinguish these two cases; frequency information and histograms carry critical weight.

Statistics are not an exact copy of the table. Many DBMSs use sampling or summary structures to reduce collection and storage overhead. Consequently, estimates can always have error. The goal is to supply information good enough for the optimizer, not to describe every individual row exactly.

## 2. How Do Stale Statistics Form?

Statistics become stale when actual data changes significantly compared to the time or scope of the last collection. Common changes include:

- Inserting large volumes of rows after an import or bulk load.
- Deleting or updating a large fraction of the table's rows.
- New data concentrating in a specific time range or value group.
- A business status growing or shrinking sharply over time.
- Data distribution shifting by tenant, region, or customer type.
- A column developing a different correlation with another column than before.
- A new partition being created and loaded while aggregate statistics do not yet reflect it.
- A table growing rapidly while automatic statistics collection schedules do not run frequently enough.

Time elapsed since the last update is only one signal. Statistics updated yesterday can still fail to represent current data if hundreds of millions of records were loaded this morning. Conversely, statistics several months old may still be adequate for a table that rarely changes and has a stable distribution.

Distinguish two concepts:

- **Statistics age:** how long it has been since the last collection or update.
- **Staleness:** whether statistics still represent the data that the current workload queries.

Do not use statistics age as the sole criterion for deciding to update. Combine data change history, the gap between estimates and actuals, query plans, and workload impact.

## 3. How Can Large Data Changes Skew Estimates?

### 3.1. Bulk Load or Data Import

Suppose an `events` table initially has 2 million rows, mostly created over the prior two years. An import loads 30 million additional events in a single day. If statistics have not been updated, the optimizer may continue predicting table scale and time distribution based on old data.

A query fetching events from the most recent day may be estimated as having very few rows or vice versa, depending on prior statistics. The plan may pick an unsuitable access path, allocate insufficient memory for sort/hash, or pick a bad join order.

After a bulk load, identify critical queries that need to run immediately and collect appropriate statistics before that workload starts if operational procedures allow. Do not assume automatic background jobs will update immediately after data loading.

### 3.2. Bulk Deletes or Updates

A large delete can substantially alter row counts and value distributions. A bulk update can shift masses of records from an old status to a new status, causing prior histograms to no longer reflect current frequencies.

For example, an order-processing campaign transitions 8 million records from `PENDING` to `PAID`. Old statistics still assume `PENDING` dominates the table, causing queries filtering `PENDING` to be overestimated. If that query sits on a critical business path, the selected plan may no longer be appropriate.

Evaluate statistics after completing data changes, especially when modifications concentrate on specific values or columns used in filter predicates.

### 3.3. New Data Having a Different Distribution from Old Data

A table may grow while its overall distribution shifts little. Sometimes, however, new data has very different characteristics. For example, an e-commerce platform opens a new region where most orders fall into a particular status group or involve a tenant far larger than previous tenants.

Aggregate statistics can mask this difference. A value rare across the entire table might be very common within a specific tenant. If the workload often filters simultaneously by `tenant_id` and `status`, individual statistics on each column may be insufficient to estimate the combination.

This is when you should consider multi-column statistics, extended statistics, or appropriate histograms if supported by the DBMS. Before creating additional statistics, demonstrate that the estimation error stems from a specific correlation or distribution.

### 3.4. Time-Growing Data

Transaction, log, and event tables are typically time-oriented: most queries target recent data, while older data is accessed infrequently. Value distributions at the start and end of the time range can differ.

If statistics reflect only the overall distribution, the optimizer may estimate poorly for very recent time-range predicates. Some DBMSs support histograms or per-column statistics to model distributions, though the ability to capture emerging trends also depends on sampling and update cadence.

When investigating, compare queries across multiple time windows: the last few minutes, the last few days, and a historical window. If only one data region is slow or misestimated, check whether statistics represent that region.

## 4. Signs That Statistics May No Longer Be Suitable

No single alert proves statistics are stale. Look for multiple signals together:

| Sign | Possible Cause | Evidence to Check |
|---|---|---|
| Estimated rows diverge widely from actual rows | Optimizer mispredicts cardinality | `EXPLAIN` and actual execution metrics |
| Plan changes after a data load or purge | Data distribution or metadata changed | Data change history, statistics update timestamps |
| Previously fast query becomes slow despite unchanged SQL | Data and workload shifted | Current plan, rows read, I/O, and parameters |
| One parameter value is fast, another is very slow | Skewed distribution or parameter sensitivity | Plans per value group, histograms |
| Sort or hash spills to temporary storage | Unsuitable row or memory estimates | Estimated rows, actual rows, spills, and memory |
| Statistics not updated after bulk load | Auto task has not run or threshold not reached | Statistics metadata, job history, and rows modified |
| Two-column filter query has large error | Correlation between columns unmodeled | Multi-column statistics and actual distribution |

A small error at an early step can amplify across multiple joins. If the optimizer underestimates a join input by thousands of times, downstream operators may also be chosen based on wrong assumptions.

When using `EXPLAIN ANALYZE` or an equivalent mode, remember that some actual-plan commands execute the statement. For write operations, read DBMS documentation and use a safe environment or transaction mechanism. Never run an analysis command that can mutate data in production just to gather metrics without assessing impact.

## 5. How Are Statistics Updated?

Most DBMSs provide a command or job to re-collect statistics. Command names, scopes, sampling levels, required privileges, and operational impacts vary.

Example in PostgreSQL:

~~~sql
ANALYZE orders;
~~~

`ANALYZE` collects statistics for the specified table. You can collect statistics for specific columns when needed:

~~~sql
ANALYZE orders (tenant_id, status, created_at);
~~~

In PostgreSQL, `VACUUM` and `ANALYZE` are two separate operations. `VACUUM` processes dead row versions and handles table maintenance; `ANALYZE` gathers statistics for the optimizer. `VACUUM ANALYZE` combines both tasks, though you do not always need to run both just to refresh statistics.

This example applies only to PostgreSQL. For other DBMSs, use that platform's official statistics command or API and consult its documentation on scope, sampling level, privileges, locking, and metadata updates.

### 5.1. Collect for the Whole Table or Specific Columns?

If the issue involves multiple columns and multiple queries, table-level statistics collection may be appropriate. If a few columns changed heavily or are queried frequently, collecting only those columns can reduce work in some DBMSs.

However, updating only a single column may not resolve errors caused by correlation between columns. If a query filters simultaneously by `tenant_id` and `status`, separate statistics on the two columns may still leave the optimizer assuming independent distributions. Check the DBMS's extended or multi-column statistics capabilities.

### 5.2. Sampling Level and Statistics Quality

Statistics collection may read all data or sample depending on the DBMS and configuration. A larger sample can improve histogram and frequency accuracy, but increases I/O and collection duration.

If data has a heavily skewed distribution or rare yet important values, a small random sample may not be representative. Before increasing the sampling level, identify affected columns and queries, then weigh estimation quality against collection cost.

Increasing the sample is not always better. Large tables, many columns, and many partitions can make collection cost high. Choose a sampling level based on measurable benefit and operational capacity.

## 6. Choosing When to Update Statistics

Update timing matters because fresh statistics can yield better plans, yet the collection process also consumes resources. A large update can read many pages, consume CPU, generate I/O load, and affect running workloads.

Times typically worth considering:

- After a bulk load or large data import.
- After deleting or updating a substantial percentage of rows.
- After creating or modifying index structures if the DBMS requires associated statistics.
- After creating new partitions or loading data into partitions.
- When an important query shows clear estimation discrepancies.
- During a maintenance window or low-load period, if collection could affect the system.

There is no need to update statistics after every `INSERT` or `UPDATE`. For continuous transactional workloads, DBMSs typically provide automatic mechanisms that track changes and trigger collection when thresholds are met. Understand your platform's thresholds and behavior before creating redundant manual schedules.

### 6.1. Auto-Update and Change Thresholds

Automatic mechanisms may use changed row counts, percentages, table size, time since last update, or other criteria to decide when to collect statistics. Some systems run background workers; some may trigger collection during query optimization or object access.

Thresholds are not identical across DBMSs, versions, or configurations. A fixed threshold may suit small tables but fail to trigger promptly on huge tables. Some DBMSs scale thresholds by table size or allow per-table overrides.

Verify:

- Is automatic statistics collection enabled?
- How are modified row counts tracked?
- Is the applied threshold fixed or scaled with table size?
- Does the automatic task run synchronously or asynchronously?
- When the system is under heavy load, is the task deferred?
- Are there logs or metadata showing the last update time and trigger reason?

Automatic jobs reduce manual effort, but do not replace observation. After an unusual wave of data changes, verify that statistics have been updated before critical queries run with fresh plans.

### 6.2. Avoiding Overly Frequent Updates

Updating statistics after every minor change can create unnecessary I/O and CPU overhead. Moreover, continuously shifting statistics can cause plans to re-optimize, alter query behavior, or introduce hard-to-explain performance fluctuations.

Choose a schedule matched to data churn rate and query criticality. Transactional tables may need more frequent automatic updates than near-read-only historical tables. Fast-growing log tables may need updates after each large load batch or on periodic windows.

Do not schedule `ANALYZE` overly aggressively just because one query is occasionally slow. First determine whether statistics are actually misestimated and whether updating them can improve estimates.

## 7. Statistics on Partitioned Tables

With partitioned tables, data is split into multiple parts by a partition key—commonly time, region, or tenant. The DBMS may maintain statistics at each partition level as well as aggregate statistics at the parent table level.

Situations requiring attention:

- A new partition is created without statistics yet.
- Only one recent partition changed heavily.
- Per-partition statistics are updated, yet global statistics remain stale.
- Queries access only a few partitions thanks to partition pruning.
- Distributions differ significantly across partitions.

For example, an `events` table is partitioned by month. The current month's partition has many times more data than the previous month due to a new campaign. If a query reads only the current month's data, overall statistics may not accurately capture that partition's specific distribution.

Some DBMSs support incremental statistics or mechanisms to aggregate statistics from modified partitions. Implementations and limits differ. Identify which statistics the optimizer uses for partitioned queries and update the right scope as needed.

Do not assume running a statistics collection command on the parent table always updates all local statistics, or that updating one partition automatically refreshes aggregate statistics. Check the documentation and metadata of the DBMS in use.

## 8. Multi-Column Statistics and Skewed Distributions

Single-column statistics may be insufficient when columns are correlated. For example, `tenant_id` and `status` may be linked: a prepaid-focused tenant has a very high `PAID` ratio, while another tenant has a high `PENDING` ratio.

If the optimizer assumes the two predicates are independent, it may multiply each predicate's selectivity to estimate row counts. When two columns are correlated, the estimated result can be significantly wrong.

Some DBMSs support extended statistics, multicolumn statistics, column groups, or expression statistics. They help describe:

- Correlations between columns.
- Number of distinct value combinations.
- Distributions of expressions or column groups.
- Statistical dependencies the optimizer can leverage.

For example, in PostgreSQL, you can declare extended statistics for a column group:

~~~sql
CREATE STATISTICS orders_tenant_status_stats
    (dependencies, ndistinct, mcv)
ON tenant_id, status
FROM orders;

ANALYZE orders;
~~~

Available statistic types and usage depend on PostgreSQL version. This example illustrates declaration syntax and does not guarantee every query will automatically receive better estimates. Identify which queries are misestimated, what kind of correlation exists, and inspect the plan after collecting statistics.

## 9. Index Statistics and Impact on Access Path Selection

The optimizer must estimate the cost of accessing via an index versus scanning the table. Beyond column statistics, the DBMS may store index size, page count, tree height, distribution metrics, and selectivity indicators.

If a new index is created or data changes heavily, index-related statistics may need updating according to the DBMS's mechanisms. Some platforms automatically populate metadata upon index creation; others use separate tasks to gather index statistics.

Distinguish between:

- **Column statistics:** describe value distributions, distinct value counts, and histograms.
- **Index statistics:** describe structure, size, or access characteristics of an index.
- **Table statistics:** describe row counts, page counts, and overall table metrics.

An index may exist yet not be chosen because the query needs most of the rows, estimated selectivity is low, or random access cost is high. If estimates are wrong, updating statistics can change the optimizer's decision. However, do not create a new index merely to compensate for stale statistics without investigating the root cause.

## 10. Updating Statistics Can Change Execution Plans

After statistics are updated, the optimizer may select a different plan. This is usually the desired outcome if the old plan relied on wrong estimates. However, the new plan is not guaranteed to be faster in every case.

Reasons for plan shifts include:

- New statistics reflect a different data distribution than before.
- Join order or join algorithm changes.
- Index scan switches to sequential scan or vice versa.
- Query parameters are optimized differently.
- Plans are recompiled or cached plans are evicted.
- Different sampled statistics introduce different estimation variances.

Therefore, record plans before and after updating, along with representative parameters and load conditions. Do not draw conclusions solely because operator names changed or estimated cost dropped. Measure elapsed time, CPU, I/O, rows read, rows returned, and wait events.

Some DBMSs offer plan cache, plan baseline, query store, or plan-forcing mechanisms. If a new plan causes a regression, review options to restore the prior plan or scope changes using official tooling. Do not flush the entire plan cache indiscriminately or force a fixed plan without understanding the impact on other parameter values.

## 11. Workflow for Updating Statistics After Large Data Changes

A controlled operational workflow can include:

1. **Record the changes:** which tables were loaded, deleted, or updated; how many rows changed; and which columns were affected.
2. **Identify critical workloads:** which queries use those tables/columns and when they need to run.
3. **Inspect statistics state:** last update time, rows modified since the last collection, table/column/partition scope, and automatic jobs.
4. **Measure before updating if possible:** save plans, estimates, actual row counts, and performance of representative queries.
5. **Choose collection scope:** tables, columns, column groups, indexes, or partitions requiring updates.
6. **Choose timing:** weigh I/O/CPU load, ETL schedules, batch jobs, and when critical queries start.
7. **Collect statistics:** use the DBMS-supported mechanism while monitoring duration and resource consumption.
8. **Verify post-update status:** confirm metadata was refreshed without errors or deferred tasks.
9. **Compare plans:** use the same parameter group, same data, and same measurement conditions.
10. **Re-measure workload:** track p50/p95/p99, throughput, CPU, I/O, lock waits, spills, and errors.
11. **Monitor for regressions:** check other queries using the same tables or indexes.
12. **Document results:** record timing, scope, configuration, plans, and conclusions as a baseline for future comparison.

If the system supports asynchronous statistics updates, understand when new statistics take effect and which queries may still use old plans. Do not treat completion of the collection command as sole proof that every session is using the new plan.

## 12. Example: The `orders` Table After a Large Import

Suppose the `orders` table has 10 million rows and is tuned for the query:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE status = 'PENDING'
  AND created_at >= :from_time
ORDER BY created_at DESC
FETCH FIRST 100 ROWS ONLY;
~~~

Initially, `PENDING` accounted for 40% of rows. After a historical import, the table grows to 60 million rows, yet only 2% of new rows have `status = 'PENDING'`. Most new rows have `PAID` status.

If statistics do not yet reflect the imported data, the optimizer may misestimate the `PENDING` ratio. Depending on the plan and distribution, it may choose to scan too much data or select an unsuitable index access path.

Investigation approach:

**First**, record actual row counts by `status` and time, checking the import timestamp and the last statistics collection timestamp. Do not look only at total row count; inspect distributions on the columns used by the query.

**Next**, capture the pre-update plan if possible, comparing estimated rows against actual rows. If actual row counts diverge sharply at the filter step, check histograms and statistics quality for `status` and `created_at`.

**Then**, update statistics during an appropriate window or using the collection mechanism recommended by the DBMS. If the table is large and full collection causes noticeable load, evaluate sampling levels and required column scope.

**Finally**, re-run the query across multiple timestamps and representative parameter values. Compare plans, rows read, I/O, p95, and impact on other queries. If the plan improves for recent data yet degrades for historical queries, examine data distribution, partitioning, extended statistics, or parameter sensitivity.

This example illustrates that an import can alter both data scale and data distribution. Updating only the total row count may be insufficient if histograms or column correlations remain unrepresentative.

## 13. Operational Considerations When Collecting Statistics

**Resource impact.** Collecting statistics requires reading data and consumes CPU/I/O. On large tables, many columns, or many partitions, runtime can be substantial. Monitor impact and pick an appropriate window.

**Concurrency with DML.** DBMSs have specific rules regarding snapshots, locking, and concurrency with `INSERT`/`UPDATE`/`DELETE`. Do not assume collection operations are always non-blocking or unaffected by ongoing data modifications.

**Privileges and scope.** Some commands require administrative privileges or object-level permissions. Specify the exact schema, table, and partition; avoid accidentally collecting an overly broad scope that creates unnecessary load.

**Locked or non-auto-updating statistics.** Some platforms allow locking statistics or disabling automatic collection. If such mechanisms are in place, understand the rationale and the unlock/update procedure. Do not force updates if the system intentionally freezes statistics without evaluating the reason.

**Preserving and restoring plans.** If updating statistics introduces a regression, you need the ability to review prior plans, configuration versions, and related metadata. Not every DBMS retains full statistics history, so observability workflows should capture critical artifacts before making changes.

**Do not confuse `ANALYZE` with data validation.** `ANALYZE` typically collects statistical metadata; it does not prove data is free of business errors or constraint violations. Verifying data correctness is a separate task.

## 14. Common Mistakes

- **Updating on a fixed schedule without checking whether data changed:** fixed schedules can run too often on stable tables or too late after bulk loads.
- **Relying solely on the last update timestamp:** fresh statistics can still fail to represent the current distribution.
- **Running `ANALYZE` after every transaction:** this creates massive and unnecessary overhead.
- **Assuming auto statistics always update immediately:** background tasks may be deferred or wait until thresholds are crossed.
- **Updating only table-level metrics while ignoring key columns:** errors may lie in histograms or column correlations.
- **Increasing sample size without measuring:** larger samples consume resources and do not always improve optimizer decisions.
- **Treating lower estimated cost as better performance:** measure actual duration, I/O, CPU, and percentiles on representative workloads.
- **Updating statistics and testing only one parameter:** a plan may work well for one value yet perform poorly for another.
- **Ignoring partition statistics:** new data may concentrate in one partition and not be described by aggregate statistics.
- **Using hints to mask statistics errors:** hints can hide root causes and cause regressions as data continues changing.

## 15. Update Timing Decision Checklist

- [ ] Identified affected tables, columns, indexes, or partitions.
- [ ] Recorded rows inserted, deleted, or updated since the last collection.
- [ ] Checked whether changes altered data distributions or correlations.
- [ ] Identified critical queries using those columns.
- [ ] Compared estimated rows against actual rows where runtime metrics exist.
- [ ] Checked auto-statistics configuration, trigger thresholds, and job status.
- [ ] Selected collection scope and sampling level based on evidence.
- [ ] Chosen timing aligned with CPU/I/O load and workload schedules.
- [ ] Understood concurrency impact, privileges, and scope of the collection command.
- [ ] Saved pre-update plans and metrics.
- [ ] Verified post-update plans across multiple representative parameters.
- [ ] Re-measured latency, throughput, CPU, I/O, waits, and spills.
- [ ] Checked related queries for regressions.
- [ ] Logged update time, scope, and outcome.

## 16. Principles to Remember

Statistics are a critical input for the optimizer, yet their value depends on accurately reflecting current data scale and distribution. Bulk loads, massive deletes/updates, and distribution shifts over time, tenants, or partitions can cause stale statistics to produce wrong estimates and inefficient plans.

Do not update statistics solely because a calendar schedule says they are old, nor wait until every query slows down before acting. Monitor data changes, check for estimation discrepancies, understand automatic thresholds, and choose the right collection scope and timing. After updating, always compare execution plans and actual metrics on representative workloads to confirm benefits and catch regressions.
