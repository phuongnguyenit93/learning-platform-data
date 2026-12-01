# Histograms, Most Common Values, and Skewed Data

## 1. Why Does Data Distribution Matter to the Optimizer?

When building a SQL execution plan, the optimizer must predict how many rows a filter predicate will retain, how many rows a join will produce, and how much data each operator needs to process. These predictions affect the choice between a table scan and an index access, join order, nested loop versus hash join, grouping strategies, and the amount of memory to allocate.

If data is uniformly distributed, simple assumptions can yield estimates relatively close to reality. However, business data is often skewed: a few statuses appear very frequently, certain customers have far more transactions than the rest, or a single join key value concentrates most of the records. In such cases, assuming every value has roughly equal frequency produces wrong estimates.

In database performance tuning, distribution statistics help the optimizer recognize the shape of the data. A histogram describes how values are spread across a column; a most common values (MCV) list records frequently occurring values; number of distinct values (NDV), NULL fraction, and multi-column statistics supply the additional information needed to estimate selectivity.

This lesson explains how to read histograms, MCVs, and skewed data, how they affect execution plans, the limitations of single-column statistics, and the verification workflow when estimates go wrong. Field names, sampling algorithms, and histogram types vary by DBMS; consult the documentation for the system you operate before interpreting a specific field.

## 2. Foundational Concepts

### 2.1. Distribution and Skew

Distribution indicates what share of the dataset each value or group of values occupies. If 1,000,000 orders have 10 statuses and each status accounts for roughly 10%, the status distribution is relatively uniform. If `COMPLETED` accounts for 85%, `CANCELLED` accounts for 10%, and the remaining statuses account for only 5%, the data is skewed toward `COMPLETED`.

Skew is the degree to which a few values or groups of values account for a much larger share than the rest. Skew can appear in several ways:

- **Value frequency skew:** a few values have very high row counts, such as one large tenant holding nearly half of all records.
- **Value range skew:** most records cluster in a narrow range, while a few values sit in the distribution tail.
- **Group or partition skew:** one partition, shard, or worker receives far more data than others.
- **Multi-column combined skew:** each individual column looks normal, yet certain value combinations occur very frequently.

Skew is not automatically a design flaw. It usually reflects real business behavior. Problems arise when the optimizer lacks sufficient information to predict frequencies and choose an appropriate plan.

### 2.2. Selectivity

Selectivity of a predicate is the proportion of rows satisfying the predicate out of the total number of rows in the scope under consideration:

\[
\text{Selectivity} = \frac{\text{rows satisfying condition}}{\text{total rows}}
\]

For example, a table has 1,000,000 rows and the condition `status = 'CANCELLED'` returns 50,000 rows. Selectivity is 0.05, or 5%. Conditions with low selectivity ratio retain few rows; conditions with high selectivity ratio retain most of the table. This terminology must be agreed upon within a team because some sources use "selective" to mean a strong filter condition—one with a small result ratio.

Selectivity affects the benefit of an index. If a predicate keeps only a few rows and a suitable index exists, index access can avoid reading most of the table. If the predicate keeps most of the table, a sequential scan can be more efficient due to contiguous reads and reduced random access overhead. The final conclusion also depends on row width, clustering, caching, partitioning, index coverage, and actual access costs.

### 2.3. NDV, NULLs, and Frequency

NDV (number of distinct values) is the number of distinct values recorded or estimated by statistics in a column. If a table has 1,000,000 rows and `country_code` has 20 distinct values, the column's NDV is approximately 20. NDV helps the optimizer estimate the average number of rows per value when specific frequency information is unavailable.

NULL fraction indicates the portion of rows with NULL values. Standard equality predicates such as `column = value` do not match NULLs under SQL three-valued logic. Therefore, NULL statistics have specific significance when estimating `IS NULL`, `IS NOT NULL`, or joins that can be affected by NULLs.

Assuming a uniform distribution, given \(N\) total non-NULL rows and NDV \(D\), the optimizer can estimate that any single value accounts for roughly:

\[
\text{Rows per value} \approx \frac{N}{D}
\]

This is only a baseline estimate when better information is missing. If data is skewed, a common value can have many times more rows than the average, and a rare value far fewer.

## 3. Histograms

### 3.1. What Does a Histogram Describe?

A histogram summarizes the distribution of a column using value ranges or value groups. Instead of storing the frequency of every value in a huge table, the DBMS stores a set of boundary points, row counts, or cumulative frequencies so the optimizer can estimate equality predicates, range predicates, and certain filter expressions.

For example, for an `amount` column, a histogram can show that most orders fall in a low value range, a smaller portion in a medium range, and very few orders have extremely high values. When a query asks for `amount > 100000`, the optimizer can rely on the histogram to predict the proportion of qualifying rows instead of assuming all values are uniformly distributed.

A histogram is a statistical summary taken at collection time, not an exact copy of the data. Intervals and frequencies may come from sampling; displayed values may be bucket boundaries or representative values depending on the algorithm. Therefore, do not interpret a bucket as if every value inside it has the exact same frequency.

### 3.2. Common Histogram Types

| Histogram Type | How Data Is Divided | Strengths | Limitations to Note |
|---|---|---|---|
| Equal-width | Divides the value domain into intervals of roughly equal width | Easy to visualize numeric ranges | If data clusters in one region, row counts across buckets can differ greatly |
| Equal-height/equi-depth | Divides into buckets with roughly equal row counts | Reflects data density via bucket width | Buckets can be very narrow in dense regions and very wide in sparse regions |
| Frequency | Stores the frequency of each value or value group within statistics limits | Suitable when NDV is not too large | Can consume significant space if NDV is very high |
| Top-N/MCV combined with histogram | Separates common values out and describes the rest with buckets | Preserves information about prominent skewed values | The tail may still be estimated approximately |

This is a conceptual classification. Each DBMS may use different names, combine multiple techniques, or build histograms using its own algorithm. Some systems have singleton, height-balanced, hybrid, or other histogram types; do not assume every system implements the exact types in this table.

### 3.3. Reading Buckets and Cumulative Frequencies

A histogram typically includes lower bound, upper bound, row count in the bucket, cumulative frequency, or bucket distinctness. When reading it, clarify:

1. Which value range the bucket represents and whether boundaries are inclusive of start/end values.
2. Whether the number is the row count inside the bucket or the cumulative frequency up to that boundary.
3. Whether the histogram excludes MCV values stored separately.
4. Whether the figures are exact statistics or estimates from sampling.
5. Whether the histogram applies to the whole table, an individual partition, or another data scope.

If the histogram stores cumulative frequencies, the row count inside a bucket can be estimated as the difference between cumulative frequencies at two consecutive boundaries, depending on the DBMS's conventions. When estimating a range predicate falling inside a bucket, the optimizer may interpolate based on an assumed distribution within the bucket. If values cluster at one end of the bucket, uniform interpolation can be wrong.

### 3.4. How Histograms Help Estimate Range Predicates

Suppose the `score` column has 1,000,000 non-NULL values. Statistics indicate that the range from 0 to 100 has 100,000 rows, from 100 to 500 has 700,000 rows, and from 500 to 1,000 has 200,000 rows. The predicate `score >= 500` can be estimated from the relevant buckets, yielding close to 20% if bucket boundaries align as in the example.

If only min, max, and NDV were used, the optimizer might have to assume values are uniformly distributed across the domain. A histogram supplies the shape of the distribution to improve predictions. However, if data changes rapidly after statistics collection, the histogram may no longer reflect the current state.

## 4. Most Common Values (MCV) and Rare Values

### 4.1. Why Store MCVs Separately?

Some values appear unusually often compared to the rest. If NDV alone were used to divide rows evenly, the optimizer would underestimate common values and overestimate rare values. An MCV list records a set of prominent high-frequency values along with their proportions or row counts.

For example, the `orders` table has 1,000,000 rows with the following status distribution:

| `status` Value | Row Count | Share |
|---|---:|---:|
| `COMPLETED` | 850,000 | 85% |
| `CANCELLED` | 100,000 | 10% |
| `PENDING` | 40,000 | 4% |
| `REVIEW` | 10,000 | 1% |

If the optimizer only knew there were four distinct values and assumed uniformity, it might estimate 250,000 rows per value. That prediction is far below the actual count for `COMPLETED` and far above `REVIEW`. MCVs store prominent frequencies separately, making equality predicate estimation much more accurate.

### 4.2. Estimating Common Values and the Remainder

Conceptually, when an equality predicate matches a value present in the MCV list, the optimizer can use the stored frequency for that value. For a value not in the MCV list, the optimizer can estimate from the remaining rows and the remaining number of distinct values.

A simple illustrative model:

\[
\text{Rows for non-MCV value} \approx
\frac{\text{rows not represented by MCV}}{\text{NDV not represented by MCV}}
\]

This is not a mandatory formula across all DBMSs. Real optimizers may adjust for NULLs, MCV frequencies, buckets, sampling, and additional statistics.

The key is recognizing two cases that may call for different plans:

- `WHERE status = 'COMPLETED'` returns most of the table. A sequential scan or batch-oriented plan may be efficient.
- `WHERE status = 'REVIEW'` returns only a small percentage. An index can reduce the amount of data read if query structure and storage layout align.

An index on a low-NDV column is not always useless. If a value is rare and queries frequently look up that specific value, the index can still be valuable. Conversely, a common value can cause index access to read too many rows and data pages.

### 4.3. Common Values Change Over Time

MCVs can change as data scales, business states shift, or data is loaded in batches. For example, during a campaign, `PENDING` might jump from 4% to 40%. Stale statistics keep predicting 4%, making the plan unsuitable.

Because an MCV list typically stores only a limited number of values, a newly emerging value may not be recorded until statistics are updated or statistics granularity is adjusted. Inspect actual frequencies of key values when suspecting stale statistics.

## 5. Skewed Data and Its Impact on Execution Plans

### 5.1. Cardinality Misestimation in Filter Predicates

Suppose the optimizer predicts `tenant_id = 42` returns 1,000 rows, while in reality it returns 300,000 rows. A plan using nested loops and repeated index lookups can become expensive when processing far more rows than expected. If the optimizer overestimates for a rare tenant, it may choose a table scan even though an index seek would be better.

When estimated rows and actual rows diverge widely, identify which filter predicate starts the discrepancy. Check the histogram, MCV list, NDV, NULL fraction, whether statistics are fresh, and whether the actual parameter value is a common value.

### 5.2. Skewed Data in Joins

Skew on a join key can cause the output row count to explode. A simple join estimation model typically relies on the row counts of both inputs and the NDV of the join key, assuming relatively uniform distribution. When one key appears heavily on both sides, that assumption can fail severely.

For example, a key value `customer_id = 7` appears 20,000 times in table A and 5,000 times in table B. If the join pairs every row with the same key, this single value can generate:

\[
20,000 \times 5,000 = 100,000,000\text{ row pairs}
\]

This is a many-to-many effect caused by actual data. The optimizer needs to know the frequencies of skewed keys to predict join scale. MCVs on both join columns, multi-column statistics, or other distribution info can help improve predictions, depending on DBMS capabilities.

Not every join with a large output is a bug. First verify query semantics and data relationships: is the key unique, are all combinations needed, can filtering happen before the join, and can data be aggregated or deduplicated prior to joining while preserving the exact result?

### 5.3. Skew in Parallel Processing and Partitioning

In parallel processing systems, data is often distributed by a partition key or hash key. If a common value concentrates on one partition or one worker, that piece can take much longer to process than the rest. One worker's CPU may saturate while other workers sit idle; total query completion time is dictated by the slowest branch.

Skew also affects hash joins, hash aggregates, and data distribution across nodes. A few hash buckets holding too many rows can cause memory pressure or spills. Therefore, when a plan shows anomalous actual duration, examine distribution by partition, worker, join key, and row counts processed per branch if the DBMS exposes them.

## 6. Limitations of Single-Column Histograms

### 6.1. Correlation Between Columns

Single-column histograms describe marginal distributions, but do not necessarily capture relationships between multiple columns. For example, `country = 'VN'` and `currency = 'VND'` may appear together almost always. If the optimizer assumes the two conditions are independent, it may multiply their individual selectivities and predict fewer rows than actual.

Another example is `status` and `closed_at`: records with `status = 'CLOSED'` usually have a non-NULL `closed_at`, whereas `OPEN` records usually have `closed_at` as NULL. Separate single-column histograms are insufficient to describe this relationship fully.

Some DBMSs support multi-column or extended statistics such as:

- **Multi-column NDV:** estimates the number of distinct value combinations across multiple columns.
- **Dependency statistics:** describes the degree to which one column depends on another.
- **Multi-column MCV:** stores value combinations that frequently occur together.

Support and declaration syntax vary by DBMS. If misestimation appears only when combining multiple predicates, investigate correlation before increasing histogram granularity on each individual column.

### 6.2. Distribution Varying by Partition

A partitioned table can have different distributions across partitions. For example, the current month's data has a high `PENDING` rate, whereas older months are mostly `COMPLETED`. Global statistics can blur per-partition differences; local statistics can fall short if queries commonly span multiple partitions.

Check whether the DBMS uses global statistics, partition-level statistics, or a combination of both. If a query benefits from partition pruning, statistics applying to the selected partitions can directly affect estimates. Statistics updates must account for data ingestion workflows and how the system aggregates partition statistics.

### 6.3. Out-of-Range Values

A histogram is built from data observed at collection time. If a query searches for a value newer than the recorded maximum, or new data is loaded into a range not yet present in the histogram, the optimizer must apply an out-of-range estimation rule. These rules differ across DBMSs and can be inaccurate when new data grows rapidly.

This is a common issue on monotonically increasing timestamp columns such as `created_at` or `event_time`. Updating statistics too infrequently can cause queries fetching the "latest" data to misestimate. Check min/max values, the last statistics update time, and the volume of new data added since the last collection.

## 7. Why Might Statistics Not Reflect Current Data?

### 7.1. Stale Statistics

After a large data load, bulk delete, or business status shift, histograms and MCVs may no longer represent the current distribution. Some DBMSs automatically update statistics when change thresholds are crossed; thresholds, schedules, and update scope depend on configuration.

Do not rely solely on the update timestamp. Recent statistics can still be unsuitable if the sample size was too small, missed key partitions, or failed to describe necessary correlations. Conversely, older statistics are not necessarily wrong if the data barely changes.

### 7.2. Sampling and Sampling Error

To reduce collection overhead, the DBMS may sample instead of scanning the entire table. Sampling saves I/O and time, but can miss rare values or misestimate frequencies of common values, especially when data is highly skewed or the sample is unrepresentative.

Increasing statistics granularity or sample size can improve histograms/MCVs, but also increases statistics update cost and metadata storage. Adjust selectively for critical columns, then measure whether estimation errors actually decrease.

### 7.3. Column Statistics vs. Expression Statistics

If a query filters by an expression, type cast, or function on a column, base-column statistics may be insufficient to estimate results. For example, `WHERE LOWER(email) = ...` will not necessarily be estimated well solely from the histogram on raw `email`. Some DBMSs support expression statistics or computed columns; usage depends on the platform.

Check parameter data types, implicit type conversions, collations, applied functions, and the availability of statistics/indexes on the corresponding expressions.

## 8. Query Parameters and Most Common Values

The same SQL statement can receive parameter values with vastly different frequencies. A query `WHERE tenant_id = @tenant` may run for a tenant occupying 40% of the table and for a tenant occupying only 0.001% of the table. A plan optimized for a common value may be unsuitable for a rare value, and vice versa.

Some DBMSs use parameter sniffing/peeking during plan compilation; some cache plans for reuse; some support adaptive plans or multiple plan variants across parameter ranges. Specific behavior depends on the system.

When performance varies by parameter:

1. Record the parameter values of fast runs and slow runs.
2. Compare those values' frequencies against MCVs/histograms.
3. Compare estimated rows, actual rows, and the selected plan.
4. Check whether the plan is being reused from an earlier compilation.
5. Evaluate an appropriate strategy: specialized plans, multiple plan variants, split queries, or platform-specific tuning measures.

Do not force a single fixed plan just to improve one parameter value if doing so degrades other values. The goal is handling the parameter distribution encountered in actual load.

## 9. Workflow for Investigating Histograms, MCVs, and Skewed Data

When an execution plan shows estimated rows diverging widely from actual rows, follow this sequence:

1. **Locate the first misestimated point.** Read the plan from input branches upward; find the first filter predicate or join whose estimated rows diverge sharply from actuals.
2. **Identify the exact data and parameters.** Record the table, partition, column, expression, data types, and parameter values of the run.
3. **Inspect baseline statistics.** Check row count, NDV, NULL fraction, min/max, update timestamp, and sampling method if exposed by the tool.
4. **Read the histogram and MCV list.** Verify whether common values are recorded, whether their frequencies match current data, and which bucket the query condition falls into.
5. **Check for skew.** Compare frequencies of common values against the average; inspect distribution by partition, tenant, or join key as appropriate.
6. **Check for correlation.** If multiple predicates appear together, inspect multi-column statistics or dependencies between columns. Do not assume predicates are independent if business logic links them.
7. **Check parameter effects.** Compare common vs. rare values, compiled plans, and reused plans.
8. **Choose an appropriate adjustment.** You may update statistics, selectively raise statistics granularity, add multi-column/expression statistics, adjust the query, or evaluate indexes when backed by evidence.
9. **Re-measure.** Re-collect estimated rows and actual rows under identical conditions; check duration, logical/physical reads, CPU, temporary I/O, and query output.

Example before/after tracking table:

| Metric at condition `tenant_id = 42` | Before | After Appropriate Statistics Update |
|---|---:|---:|
| Total table rows | 1,000,000 | 1,000,000 |
| Actual rows for tenant | 300,000 | 300,000 |
| Estimated rows | 1,000 | 280,000 |
| Estimation error | 300x | ~1.07x |
| Actual duration | 1,200 ms | 430 ms |

These figures are illustrative. More accurate estimation does not guarantee duration will always drop; the optimizer must still select an appropriate plan and the execution environment must be comparable. After a change, test multiple parameter values and other queries using the same table or indexes.

## 10. Common Mistakes When Interpreting Statistics

- **Assuming every value has equal frequency:** NDV only gives the number of distinct values; it does not prove uniform distribution.
- **Looking only at histograms while ignoring MCVs:** very common values may be stored separately and not fully described by buckets.
- **Treating buckets as exact distributions:** a histogram is a summary, potentially based on sampling and interpolation assumptions.
- **Confusing single-column statistics with multi-column statistics:** two separate histograms do not fully describe correlation between predicates.
- **Updating only global table statistics:** partitioned or per-tenant data may have distinct distributions that need inspection.
- **Ignoring new out-of-range values:** monotonically increasing timestamp columns can accumulate data newer than existing statistics.
- **Increasing statistics granularity for every column:** this carries collection and storage costs; prioritize columns affecting critical queries.
- **Forcing one plan for all parameters:** common and rare values may need different access methods.
- **Blaming indexes before checking cardinality:** stale or inaccurate statistics can make the optimizer pick the wrong plan even when an existing index is suitable.
- **Evaluating from a single run:** caching, concurrent load, parameters, and changing data can cause results to fluctuate.

## 11. Self-Check Exercises

**Exercise 1.** A table has 1,000,000 rows and the `status` column has four values. One value accounts for 85% of rows, and the remaining three values share 15%. If the optimizer assumes a uniform distribution, how many rows does it estimate per value? By how many times does it underestimate the common value?

*Hint:* The uniform estimate is 250,000 rows per value. The common value has 850,000 rows, which is 3.4 times the estimate.

**Exercise 2.** A histogram shows a bucket has 200,000 rows. A range condition selects only a small portion of the bucket. Why can uniform interpolation be wrong?

*Hint:* Values may cluster at one end of the bucket; row counts are not necessarily distributed evenly across arithmetic width. Check the histogram type, bucket boundaries, and actual data.

**Exercise 3.** Two columns `country` and `currency` are strongly correlated. Each individual histogram looks reasonable, yet a query filtering both columns simultaneously is underestimated. What should you investigate?

*Hint:* Check the independence assumption, joint distribution of value combinations, and the DBMS's support for multi-column statistics, dependencies, or multi-column MCVs.

**Exercise 4.** A query with the same SQL statement runs fast for a small tenant but slow for a large tenant. What information should you collect to pinpoint the cause?

*Hint:* Record parameters, MCV frequencies, estimated/actual rows, compiled and reused plans, read counts, duration, and load level during execution.

## 12. Key Takeaways for Optimization

Histograms describe distribution shape across value intervals; MCVs store frequencies of prominent values; NDV and NULL fraction supplement information for filter estimation. These statistics help the optimizer predict row counts and select more suitable data access methods, especially when data is skewed.

When a query has wrong estimates, find the first point of discrepancy, inspect relevant MCVs and buckets, check whether data is correlated or skewed by partition/join key, and then evaluate statistics freshness and sampling quality. Statistics tuning must be targeted and verified against actual plans, duration, I/O, and query results. This approach separates estimation errors from execution bottlenecks and guides data-driven optimization decisions.
