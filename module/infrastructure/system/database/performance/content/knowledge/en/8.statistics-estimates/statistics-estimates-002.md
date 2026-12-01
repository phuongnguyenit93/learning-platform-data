# Selectivity, Number of Distinct Values, and Null Fraction

The optimizer needs to predict how many rows a query will read and return before choosing how to execute it. This prediction affects table join order, index access methods, join algorithms, memory allocated for sorting or hashing, and the degree of parallelism. If the row estimate is significantly wrong, a plan that appears cheap can become very expensive when run on real data.

Three fundamental statistical concepts that help explain how the optimizer estimates data are **selectivity**, **number of distinct values (NDV)**, and **null fraction**. They describe how common a filter condition is, how diverse a column is, and the portion of data that has no value in the SQL sense. By understanding these three quantities, operators can read statistics, identify wrong assumptions, and choose appropriate ways to update or extend statistics.

## 1. Why Does the Optimizer Need Statistics?

SQL states the desired result, while the optimizer must choose a sequence of physical operations to produce that result. For a query that filters customers and then joins orders, the optimizer needs to estimate how many customers satisfy the condition and how many orders each customer has. Only then can it compare options such as:

- Scanning the entire table and then filtering.
- Using an index to locate rows that satisfy the condition.
- Reading the table with fewer rows first and looking up the other table via Nested Loop.
- Reading both datasets and combining them via Hash Join or Merge Join.

Statistics provide a summarized description of data without having to scan the entire table on every plan compilation. Depending on the DBMS, statistics may include row and page counts, number of distinct values, NULL fraction, frequently occurring values, histograms, correlation between columns, and index information.

The optimizer uses these statistics along with query expressions, constraints, parameters, and the cost model to estimate cardinality. Cardinality is the expected number of rows at a step in the plan, such as after a filter or after a join. The closer the estimate is to the actual data, the better chance the optimizer has of choosing the right order and algorithms.

Statistics are approximate models. They do not store every single value in the table, and are usually sampled or summarized according to configuration limits. Changing data, skewed distributions, or relationships among multiple columns can make the model no longer representative of current data.

## 2. Selectivity

Selectivity expresses the proportion of rows satisfying a filter condition relative to the total number of rows in the scope under consideration. Given a table with (N) rows and a condition (P), it can be defined as:

\[
S(P)=\frac{\text{Rows satisfying }P}{N}
\]

The value (S(P)) typically lies between 0 and 1. If the condition matches 5% of rows, selectivity is 0.05. The estimated number of rows after filtering is:

\[
\widehat{N}_{P}=N\times S(P)
\]

In many documents and tools, the term *selectivity* is sometimes used for the match ratio, while at other times authors speak of "high selectivity" to mean a condition that filters out most of the data. To avoid confusion, always state clearly whether the ratio being used is the fraction of rows kept or the fraction of rows eliminated. In this article, selectivity is the fraction of rows kept.

For example, the `orders` table has 2,000,000 rows. If the condition `status = 'CANCELLED'` matches about 2% of rows, then:

\[
2,000,000\times0.02=40,000\text{ rows}
\]

The optimizer may predict about 40,000 rows after the filter. If an index allows finding 40,000 rows at lower cost than scanning the table, index access can be beneficial. If the condition matches 80% of the table, a sequential scan can be cheaper than many random accesses through an index. The final decision also depends on row width, data locality, cache, partitioning, index coverage, and the cost model.

### Selectivity of Comparison Predicates

Different predicates require different estimation approaches:

- **Equality comparison:** `region = 'NORTH'` depends on the frequency of the value `NORTH` and the column's NDV.
- **Inequality comparison:** `status <> 'CLOSED'` usually keeps most of the remaining values, but must account for NULLs and common values.
- **Range:** `created_at >= DATE '2026-01-01'` depends on the distribution of values over time; histograms or distribution statistics help estimate the portion within the range.
- **IN:** `status IN ('NEW', 'PAID')` depends on the frequency of each value and possible duplicates in the list.
- **LIKE or expressions:** `email LIKE 'a%'` can be estimated from prefixes or histograms depending on the DBMS; `LOWER(email) = ...` can be difficult to estimate using base-column statistics without appropriate expression statistics.
- **IS NULL:** `deleted_at IS NULL` depends on the column's NULL fraction.

Do not apply a fixed selectivity rule to every kind of predicate. When the optimizer lacks information, it may fall back to default assumptions. These assumptions are useful for planning, but easily err on skewed data or specialized predicates.

## 3. Number of Distinct Values (NDV)

NDV is the number of distinct values observed or estimated in a column or a group of columns. For example, the `customers` table has 1,000,000 rows, yet the `country_code` column only has around 30 distinct values; the `customer_id` column may have nearly 1,000,000 distinct values.

NDV helps the optimizer estimate how common a value is when more detailed frequency information is unavailable. Under the simple assumption that non-NULL values are uniformly distributed, the probability of a row having a specific value can be approximated as:

\[
S(c=v)\approx\frac{1-f_{NULL}}{NDV}
\]

Where (f_{NULL}) is the NULL fraction. If the column has no NULLs, the formula simplifies to (1/NDV). This is only a uniform distribution assumption; real data is usually not uniform.

For example, a table has 500,000 rows, the NULL fraction of `region` is 0.02, and the NDV of non-NULL values is 10. Under a uniform distribution assumption:

\[
S(region='NORTH')\approx\frac{1-0.02}{10}=0.098
\]

The expected row count is approximately `500,000 × 0.098 = 49,000`. If in reality `NORTH` accounts for 45% of the data, the estimate based on uniform distribution is much lower than actuals. Most common values (MCV) statistics or histograms can help the optimizer model this skew.

### Low NDV and High NDV

| Characteristic | Example | Implications for Estimation |
|---|---|---|
| Low NDV | `status`, `gender_code`, `is_active` | One value can appear at a high proportion; distribution across values is critical |
| Medium NDV | `region_id`, `category_id` | NDV and distribution skew help predict row counts for each value |
| High NDV | `customer_id`, `email`, `order_id` | A single value usually appears infrequently; statistics need to capture outliers and uniqueness well |

NDV is not synonymous with absolute uniqueness. A column with NDV close to the row count may be nearly unique, but only a `PRIMARY KEY` or `UNIQUE` constraint represents the corresponding integrity guarantee in the database. The optimizer can use constraints to make stronger deductions than sampled statistics allow.

### Multi-Column NDV

The NDV of each individual column is not enough to describe the NDV of a combination. Suppose the `events` table has 100,000 rows, `tenant_id` has 100 values, and `event_type` has 5 values. One cannot automatically conclude that the combination `(tenant_id, event_type)` has 500 uniformly occurring values. One tenant might generate only one event type, while another generates all five types.

Multi-column NDV is useful for estimating `GROUP BY tenant_id, event_type`, `COUNT(DISTINCT ...)`, or combined predicates. A DBMS may store multi-column statistics, extended statistics, or statistics on composite indexes. Capabilities and usage vary by product.

## 4. Null Fraction

In SQL, `NULL` represents an unknown or missing value according to the column's semantics. `NULL` is not equal to 0, an empty string, or a default value. Standard comparisons with NULL produce UNKNOWN rather than TRUE or FALSE.

The NULL fraction of column (c) is calculated as:

\[
f_{NULL}(c)=\frac{\text{Rows where }c\text{ is NULL}}{N}
\]

The non-NULL fraction is:

\[
f_{nonNULL}(c)=1-f_{NULL}(c)
\]

If a table has 800,000 rows and `deleted_at` has 600,000 NULL values, then `deleted_at IS NULL` matches 75% of the table; `deleted_at IS NOT NULL` matches 25%. If the optimizer does not know the NULL fraction or uses stale statistics, it can significantly misestimate row counts after the predicate.

### NULL and Three-Valued Logic

Some expressions are commonly misunderstood:

```sql
-- Correct: checks for NULL
WHERE deleted_at IS NULL

-- Correct: checks for a non-NULL value
WHERE deleted_at IS NOT NULL

-- Not equivalent to IS NULL
WHERE deleted_at = NULL
```

The condition `deleted_at = NULL` does not return TRUE for NULL rows. Therefore, the last statement is not a substitute for `IS NULL`. Similarly, `COUNT(column)` ignores NULLs, while `COUNT(*)` counts rows; this distinction must be understood when checking statistics and reconciling row counts.

When computing selectivity, you must be clear about whether the denominator includes all rows or only non-NULL rows. For `column = value`, NULL rows do not satisfy the condition. If using a uniform distribution assumption over non-NULL values, you must multiply by the non-NULL fraction as shown in the NDV section's formula.

### NULL and Indexes

Whether an index includes or omits NULLs depends on the DBMS and index type. Some DBMSs store NULLs in standard B-tree indexes; certain index types or design strategies may have specific rules. A partial index or filtered index can be useful when queries frequently target a subset such as `deleted_at IS NULL`, provided the DBMS supports it and the optimizer can prove the query predicate matches the index predicate.

Conceptual example in PostgreSQL:

```sql
CREATE INDEX orders_open_created_idx
ON orders (created_at)
WHERE closed_at IS NULL;
```

This index stores rows satisfying `closed_at IS NULL`. It can fit queries that frequently filter open orders and sort or limit by `created_at`. However, a smaller index does not automatically guarantee fast queries: you must check selectivity, rows read, index usability, update overhead, and the actual plan.

## 5. Combining Selectivity, NDV, and Null Fraction

These three quantities relate to one another when the optimizer estimates a predicate. Suppose the `tickets` table has 1,000,000 rows with the following statistics:

- `priority` has 4 non-NULL values, NDV = 4.
- `priority` has 10% NULLs.
- `priority = 'HIGH'` accounts for 30% of non-NULL rows according to frequency statistics.
- `assignee_id` has 20% NULLs and NDV around 100,000.

For the condition `priority = 'HIGH'`, if the 30% frequency is computed over the non-NULL portion, selectivity across the entire table is:

\[
S(priority='HIGH')=(1-0.10)\times0.30=0.27
\]

The estimated row count is 270,000. For the condition `assignee_id IS NULL`, selectivity is 0.20 and the estimated row count is 200,000.

If a query uses both conditions simultaneously:

```sql
WHERE priority = 'HIGH'
  AND assignee_id IS NULL
```

A simple optimizer might assume the two conditions are independent and multiply probabilities:

\[
S(P\land Q)\approx S(P)\times S(Q)
\]

\[
0.27\times0.20=0.054
\]

That is, it predicts around 54,000 rows. However, if high-priority tickets are often unassigned, the two conditions are positively correlated and the actual ratio can be much higher. If operational workflows always assign an owner to high-priority tickets, the actual ratio can be lower. The independence assumption cannot replace statistics or knowledge of business rules.

## 6. Why Is the Independence Assumption Often Wrong?

The optimizer needs to combine the selectivities of multiple conditions. When statistics describing relationships between columns are unavailable, a common model is to assume the conditions are independent. This assumption may be reasonable for some datasets, but is often wrong for business data.

For example:

- `country_code` and `postal_code` are related: a postal code usually belongs to one country.
- `status` and `closed_at` are related: closed orders usually have a non-NULL close timestamp.
- `tenant_id` and `region_id` are related: each tenant operates in only a few regions.
- `product_category` and `tax_code` are related due to product classification rules.

If the optimizer estimates each condition separately and multiplies probabilities, the combined cardinality can be many times lower or higher than actuals. Errors at input filters propagate to joins, sorts, aggregates, and memory decisions.

When suspecting correlation, check the actual counts of predicate combinations using aggregate queries on representative data. Keep in mind that measuring this can be resource-intensive on large tables; you can use an analytics environment, data samples, or existing statistics. Then evaluate creating multi-column statistics, dependency statistics, appropriate histograms, or composite indexes depending on the DBMS.

## 7. Histograms and Most Common Values

NDV tells how many distinct values exist, but does not fully describe the frequency of each value. If a column has NDV = 100, the distribution could be uniform (each value accounting for roughly 1%) or heavily skewed (one value accounting for 60%, with the remaining 99 values sharing 40%). The optimizer needs distribution information to estimate more accurately.

### Most Common Values (MCV)

A most common values list stores a set of high-frequency values along with their occurrence rates. For an equality condition on a value in the MCV list, the optimizer can use its specific frequency instead of the `1/NDV` assumption.

For example, the `status` column has 5 values, yet `ACTIVE` accounts for 70%, `ARCHIVED` accounts for 20%, and the remaining three values share 10%. If only NDV and a uniform assumption were used, the optimizer might estimate 20% for each value. This would underestimate `ACTIVE` and overestimate rare values.

### Histogram

A histogram divides the value domain into intervals or buckets and summarizes the distribution within each bucket. It is useful for range predicates such as `created_at >= ...`, `price BETWEEN ...`, or greater-than/less-than comparisons. Histograms can describe distribution boundaries and approximate data density, though accuracy depends on bucket count, sampling method, data skew, and how the DBMS builds statistics.

Histograms typically do not store every value. A condition falling inside a wide bucket or having a heavily skewed distribution within a bucket may still be estimated inaccurately. Values outside the histogram bounds may also require separate assumptions.

### Column Statistics vs. Expression Statistics

A predicate like `LOWER(email) = 'a@example.com'` applies a function to a column. Statistics on the raw `email` column do not necessarily describe the distribution of `LOWER(email)`. Depending on the DBMS, you can create expression statistics, computed/persisted columns, or expression indexes so the optimizer has appropriate information and the query gets a useful access path.

Similarly, predicates on type casts, date calculations, or JSON expressions can render base-column statistics insufficient. Inspect expressions in the plan and determine whether the optimizer can use corresponding statistics.

## 8. Multi-Column Statistics and Composite Indexes

Multi-column statistics help model the NDV of combinations or correlations between columns. A composite index, on the other hand, is a data access structure. The two can complement each other, but are not the same thing:

- Multi-column statistics improve cardinality prediction; by themselves, they do not create a new data access path.
- A composite index can support lookups, joins, or sorting in the index's column order; it also incurs write and storage overhead.
- An index may provide statistics on a column combination in some DBMSs, though the scope of statistics and how the optimizer uses them depend on the product.

For example, a frequently run query:

```sql
SELECT COUNT(*)
FROM events
WHERE tenant_id = 17
  AND event_type = 'LOGIN';
```

If `tenant_id` and `event_type` are correlated, single-column statistics may mispredict the intersection row count. Extended statistics on dependencies or combined NDV can improve estimation. A `(tenant_id, event_type)` index can provide a better access path if queries and the workload use these predicates frequently. Both options must be evaluated using execution plans and real load.

### Example in PostgreSQL

PostgreSQL supports extended statistics with types such as `ndistinct`, `dependencies`, and `mcv`. An example defining statistics on two columns:

```sql
CREATE STATISTICS events_tenant_type_stats
    (ndistinct, dependencies, mcv)
ON tenant_id, event_type
FROM events;

ANALYZE events;
```

`ndistinct` describes the number of distinct combinations, `dependencies` describes certain functional dependencies between columns, and `mcv` stores common combinations. Creating them does not mean every query will automatically get perfect estimates; check predicate types, PostgreSQL version, and the plan after collecting statistics.

## 9. Reading Statistics in PostgreSQL

PostgreSQL provides the `pg_stats` view to inspect human-readable statistics for columns the user has permission to access. Useful fields include:

| Field | General Meaning |
|---|---|
| `null_frac` | Estimated NULL fraction of the column |
| `n_distinct` | Estimated number of distinct values; negative values can represent a fraction relative to row count |
| `most_common_vals` | Most common values stored in statistics |
| `most_common_freqs` | Frequencies corresponding to the most common values |
| `histogram_bounds` | Histogram boundaries for the described portion of the distribution |
| `correlation` | Correlation between logical order of column values and physical row order, useful for access cost estimation |

Example of inspecting a column's statistics:

```sql
SELECT
    schemaname,
    tablename,
    attname,
    null_frac,
    n_distinct,
    most_common_vals,
    most_common_freqs,
    histogram_bounds,
    correlation
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'orders'
  AND attname = 'status';
```

This view reflects the most recently collected statistics, not an exact count query of current data. `n_distinct` can be negative to indicate an estimate proportional to row count; do not interpret every value in this field as an absolute positive integer. Information in array fields must also be read in pairs, such as an MCV value corresponding to the frequency at the same index position.

PostgreSQL allows adjusting the statistics target per column to collect a more detailed description:

```sql
ALTER TABLE orders
ALTER COLUMN status SET STATISTICS 500;

ANALYZE orders;
```

A larger statistics target can increase the number of MCV values or histogram buckets stored, helping describe complex distributions better. In return, collecting statistics can take more time and catalog space. Do not raise the target for every column; choose columns with skewed distributions or observed estimation errors.

## 10. Statistics in MySQL and SQL Server

Other DBMSs have their own ways of organizing statistics:

| DBMS | Common Locations or Tools | Information to Look For |
|---|---|---|
| MySQL/InnoDB | `ANALYZE TABLE`, statistics in the data dictionary, and histograms when configured | Estimated index cardinality, histograms for supported columns, impact of sampled statistics and version |
| SQL Server | Statistics objects, `DBCC SHOW_STATISTICS`, execution plans, and statistics metadata | Header, density vector, histogram, update date, sampled row count, and relevance to query predicates |
| PostgreSQL | `ANALYZE`, `pg_stats`, extended statistics | `null_frac`, `n_distinct`, MCV, histogram, correlation, and multi-column statistics |

Names may look similar, yet algorithms, sampling methods, histogram limits, and optimizer usage conditions differ. Do not apply one DBMS's commands or statistics semantics directly to another. Consult documentation for the running version and inspect actual execution plans.

## 11. When Do Statistics Need to Be Updated?

Statistics can become stale when data changes in volume or distribution. A table receiving many new rows does not necessarily share the same distribution as old data. For example, a `status` column previously dominated by `OPEN` might shift after a migration so that most rows become `ARCHIVED`. An optimizer continuing to use old frequencies may misestimate.

Signs that warrant investigation include:

- Large discrepancies between estimated rows and actual rows at one or more nodes.
- Unusual plan changes after data loads, migrations, or batch updates.
- A new value appearing at high frequency that is missing from MCV statistics.
- Increased latency for queries targeting new time ranges or new data regions.
- The optimizer choosing scans or joins unsuitable for the actual data volume.
- Table row count and data distribution having changed significantly since the last `ANALYZE`.

Before updating statistics, record the plan and actual metrics as a baseline. After updating, re-run the same query with representative parameters and compare estimates, plans, latency, and I/O. If the plan does not change or estimates remain wrong, examine column correlations, expressions, histograms, parameters, or query structure.

### Collecting Statistics Does Not Always Mean Scanning All Data

Many DBMSs use sampling or bounded statistics collection mechanisms. Sampling reduces overhead, but can miss rare values or localized skew. Increasing the sampling level or statistics target can improve accuracy in some cases, while increasing collection duration. Balance statistics quality, operational cost, and data churn rate.

## 12. Workflow for Investigating Cardinality Misestimation

When seeing a plan with wrong estimates, follow this workflow:

1. **Identify the misestimated node.** Compare estimated rows and actual rows from leaf nodes up to the root. Find the first node with a significant discrepancy; early-node errors often affect many upstream decisions.
2. **Identify the expression producing the cardinality.** Is it a single-column filter, multi-column predicate, join, group by, distinct, or expression on a column?
3. **Read the relevant statistics.** Check NDV, NULL fraction, MCV, histogram, index statistics, or multi-column statistics if available.
4. **Inspect the actual distribution safely.** Compare proportions of common values, value ranges, and predicate combinations on an appropriate dataset. Avoid running large scan queries on a loaded production system without assessing impact.
5. **Check correlations and skewed values.** Identify columns with business dependencies, new values, or distributions that vary by time/tenant/region.
6. **Choose an appropriate measure.** You might update statistics, raise the target for a column, create multi-column statistics, add expression statistics, or redesign query predicates and indexes.
7. **Re-measure.** Collect the actual plan with the same parameter set and comparable load conditions; compare cardinality, join order, loops, duration, and I/O.
8. **Monitor the broader workload.** A change might help one query while making other queries or write operations more expensive. Track related query patterns and statistics/index maintenance costs.

## 13. Practical Example: Combined Filter Condition Underestimated

A support ticket application has a `tickets` table with 5,000,000 rows. Two conditions frequently appear together:

```sql
SELECT ticket_id, created_at
FROM tickets
WHERE priority = 'URGENT'
  AND assigned_to IS NULL;
```

Suppose single-column statistics show:

- `priority = 'URGENT'` has selectivity 0.08.
- `assigned_to IS NULL` has selectivity 0.25.

If the optimizer assumes independence, it predicts:

\[
5,000,000\times0.08\times0.25=100,000\text{ rows}
\]

However, in operational workflows, urgent tickets are often not assigned immediately after creation. On actual data, 60% of urgent tickets have `assigned_to IS NULL`. In that case, the combined selectivity is:

\[
0.08\times0.60=0.048
\]

The actual row count is approximately 240,000, which is 2.4 times higher than the estimate. If the optimizer picks a Nested Loop based on a 100,000-row prediction when there are actually 240,000 rows, the number of accesses to the inner branch can increase substantially.

Troubleshooting workflow:

1. Confirm whether the discrepancy occurs at the combined filter or at an upstream join.
2. Check `null_frac` of `assigned_to`, and NDV and MCV of `priority`.
3. Measure the distribution of the `(priority, assigned_to IS NULL)` pair on representative data.
4. If supported by the DBMS, create appropriate multi-column statistics or expression statistics to describe the relationship.
5. Re-collect statistics, re-run the actual plan, and check estimated rows.
6. If this query is important and frequent, evaluate an appropriate filtered/partial index, while also measuring write overhead when tickets are assigned or change priority.

This example shows that NDV and NULL fraction provide baseline context, but correlation between predicates can determine the final cardinality. Updating single-column statistics will not always fix multi-column misestimation.

## 14. Considerations When Using Statistics for Index Design

Statistics help predict whether an index might be useful, but they do not make decisions for the designer. When evaluating an index, consider:

- What percentage of rows the filter predicate retains.
- NDV and skew of the searched values.
- NULL fraction and frequency of `IS NULL`/`IS NOT NULL` queries.
- Columns commonly filtered together and predicate order.
- Number of rows to return, columns to read, and feasibility of a covering index.
- Update frequency of indexed columns, storage size, and maintenance cost.
- The optimizer's ability to prove a query matches a partial/filtered index.

For example, a Boolean column with NDV = 2 usually does not have high selectivity for either value if the distribution is near 50/50. A single-column index on it may not help queries retrieving most of the table. However, if `is_active = true` accounts for only 0.5% of the data and queries frequently fetch this group, an index may be worth considering. If queries also filter by `created_at`, a composite index or partial index may be more suitable. Verify using execution plans and benchmarks.

Do not create an index merely because NDV is high. A high-NDV column that is rarely filtered on, or queries that always require many columns absent from the index, may not yield sufficient benefit. Conversely, a low-NDV column can still be the leading column of a useful composite index when paired with other selective conditions.

## 15. Common Misconceptions

- **High NDV means every query is selective.** NDV is the number of distinct values, whereas selectivity depends on the specific value and distribution.
- **Every value has frequency `1/NDV`.** This is only a uniform distribution assumption; MCV and histograms describe skew.
- **NULL is a regular value in all comparisons.** SQL uses three-valued logic; you must use `IS NULL` and `IS NOT NULL`.
- **NULL fraction does not affect estimates.** It directly impacts the number of rows matching predicates and rows eligible to participate in joins.
- **Single-column statistics are always sufficient for multiple predicates.** Correlated columns can invalidate the independence assumption.
- **Updating statistics always improves plans.** Fresh statistics may cause the optimizer to pick a different plan, but quality depends on data, parameters, and statistical models.
- **Indexes replace statistics.** Indexes provide access paths; statistics describe data. Both are needed for the optimizer to evaluate choices.
- **The higher the statistics target, the better.** Higher targets consume more collection and storage resources; only increase them where evidence of misestimation exists.
- **One run represents all parameters.** Common values, rare values, and NULLs may require different plans.

## 16. Statistics Evaluation Checklist

- [ ] Identified total row count and scope of data covered by statistics.
- [ ] Understood selectivity as the fraction of rows kept and clarified the denominator.
- [ ] Checked NDV, NULL fraction, and frequencies of common values.
- [ ] Inspected histograms when queries filter by ranges or value distributions.
- [ ] Identified correlated columns and evaluated the independence assumption.
- [ ] Compared estimated rows with actual rows at the first misestimated node.
- [ ] Checked timing and scope of statistics updates.
- [ ] Considered multi-column or expression statistics when single-column statistics fall short.
- [ ] Distinguished the benefits of statistics from the benefits of index structures.
- [ ] Re-measured plans, latency, I/O, and workload impact after adjustments.

Selectivity indicates how many rows a condition retains; NDV describes value diversity; NULL fraction indicates the portion of data excluded from standard comparisons. These three quantities help the optimizer estimate cardinality, but accurately reflect data only when statistics are sufficiently fresh and the distribution model is appropriate. By combining them with MCVs, histograms, multi-column statistics, and actual metrics from execution plans, operations teams can pinpoint sources of misestimation and make verifiable improvements to data access decisions.
