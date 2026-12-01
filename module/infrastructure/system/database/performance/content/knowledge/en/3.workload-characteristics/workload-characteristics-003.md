# Parameter Distribution, Selectivity, Data Skew, and Hot Keys

The performance of an SQL statement depends on the data it actually encounters and how the application distributes requests across that data. The same query can run very fast with one parameter value yet far more slowly with another. A table with millions of rows is not necessarily hard to query if data is evenly distributed and filter predicates are selective; conversely, a smaller table can still become a bottleneck if most transactions concurrently update a handful of records.

Within **DATABASE_PERFORMANCE**, database optimization must rely on load measurement, statistics, execution plans, and data access mechanisms. This lesson focuses on four workload characteristics: parameter distribution, selectivity, data skew, and hot keys. Understanding these characteristics clearly explains why the optimizer picks an unsuitable plan, why an index performs differently across parameter values, and why some transactions suffer contention even when total load is modest.

## 1. Distinguishing the Four Concepts

### Parameter Distribution

Parameter distribution describes the actual values an application passes into an SQL statement and the frequency with which each value group appears. For example, an API looking up orders by tenant may receive small tenants with a few hundred orders, large tenants with millions of orders, and largely inactive tenants with almost no data.

Consider the SQL statement:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status;
~~~

Here, the values of `tenant_id` and `status` do not necessarily occur uniformly. Some tenants hold massive volumes of data, and some order statuses are far more common than others. The optimizer must estimate the matching row count for each parameter combination to choose a data access path.

Parameter distribution is a property of workload inputs. It answers the question: which values does the application query most often, and in what proportions?

### Selectivity

Selectivity expresses the ratio of rows matching a filter predicate to the total number of rows in the evaluated dataset. For a table with $N$ rows, if a condition returns $R$ rows, the observed selectivity can be expressed as:

\[
S = \frac{R}{N}
\]

For example, if `status = 'CANCELLED'` returns 2,000 rows out of 1,000,000 rows, the selectivity is 0.2%. If `status = 'COMPLETED'` returns 700,000 rows, the selectivity is 70%.

A low fraction (commonly referred to as high selectivity in filtering terms, or low selectivity value) means the predicate selects only a small slice of the data. In many situations, an index can help avoid reading most of the table. A high matching ratio means the predicate matches many rows; when most of the table must be read, a sequential scan can be cheaper than traversing an index and fetching individual rows.

Be careful about terminology differences across documentation and DBMSs: some sources call the fraction of matching rows selectivity, while others use the term for column distinctness or filter probability. When analyzing, state the formula or percentage being used explicitly to avoid misunderstanding.

Selectivity can be evaluated for a single predicate, a combination of predicates, or a partition range. Two individual predicates that each select few rows but are strongly correlated can produce a combined row count very different from an estimate assuming independence.

### Data Skew

Data skew is the condition in which values or groups of values are not evenly distributed. A few values may appear very frequently, while most other values appear rarely. For example:

- One tenant accounts for 45% of orders, while thousands of other tenants share the remaining 55%.
- The `ACTIVE` status accounts for most records, whereas `ARCHIVED` is very rare.
- A few product SKUs sell heavily, while most SKUs have minimal transactions.
- Daily data concentrates heavily on a few promotional days or bulk ingestion runs.

Data skew is a property of the stored table contents. It affects parameter selectivity and the optimizer's ability to estimate row counts.

### Hot Keys

A hot key is a key value or data region receiving a disproportionately large share of workload accesses. A hot key may be a tenant, account, product SKU, queue, configuration record, or summary row. Multiple sessions reading or writing that key simultaneously can create lock contention, queuing, CPU hotspots, or a bottleneck on a single partition.

Hot keys differ from data skew. Data skew refers to value frequency in stored data; hot keys refer to how frequently the workload accesses that value. A value can appear very frequently in storage yet rarely be accessed, or exist as a single row that every transaction updates.

| Concept | Question to Answer | Example |
|---|---|---|
| Parameter distribution | Which values does the application pass and how frequently? | 60% of queries belong to a large tenant |
| Selectivity | What fraction of data does a filter predicate return? | One status matches only 0.2% of rows |
| Data skew | Are column values evenly spread or concentrated in a few values? | One tenant owns nearly half of all records |
| Hot key | Do requests concentrate on accessing the same key? | Many concurrent transactions decrement stock for one product |

These four concepts are related but not interchangeable. You must measure both data distribution and access distribution to diagnose accurately.

## 2. Why Can the Same SQL Statement Exhibit Different Performance?

Suppose the `orders` table has 20 million rows. Tenant A has 8 million rows, and Tenant B has 200 rows. A query finding orders by tenant might receive either value:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC
LIMIT 50;
~~~

For Tenant B, the query reads a very small dataset. For Tenant A, it searches within a far larger dataset. If the optimizer misestimates the scale, it may choose a plan ill-suited for one of the two groups.

Different access strategies carry different costs:

- **Index seek / index range scan:** suitable when the filter predicate selects a small portion of data and the index order supports the query.
- **Sequential scan / table scan:** can be suitable when a large percentage of the table must be read or the table is small.
- **Bitmap or multi-index combination:** some DBMSs can combine row sets from multiple predicates.
- **Nested loop:** typically efficient when the outer input is small and the inner lookup has a suitable index; can become very expensive when loop counts are large.
- **Hash join or merge join:** can suit large datasets, depending on size, ordering, and resources.

No single plan type is always best. A good plan depends on estimated rows, actual rows, loop counts, data volume to read, memory, and concurrency level.

### Example of Selectivity Varying by Value

Suppose the `status` column has the following distribution:

| `status` Value | Row Count | Percentage |
|---|---:|---:|
| `PAID` | 7,200,000 | 72% |
| `PENDING` | 1,800,000 | 18% |
| `CANCELLED` | 700,000 | 7% |
| `REFUNDED` | 300,000 | 3% |
| Total | 10,000,000 | 100% |

A query fetching `CANCELLED` orders may benefit from an index if it needs a small subset and subsequent accesses are selective. A query fetching `PAID` orders may have to read most of the table. If the index is non-covering and each row requires an extra table lookup, using the index for `PAID` can generate many random accesses and cost more than a sequential scan.

If the workload mainly queries recent `PAID` orders, an index matching tenant, status, and `created_at` may help. However, the final design must rest on actual queries, table size, sort order, update rate, and measured plans.

## 3. Correlation Between Filter Predicates

The optimizer often must estimate the number of rows satisfying multiple predicates simultaneously. Without statistics on relationships between columns, some DBMSs fall back to an independence assumption when combining filter probabilities.

For example, suppose `orders` has two columns: `tenant_id` and `region`. If data were independently distributed, the probability of a row belonging to tenant `T` and region `NORTH` could be estimated as the product of the two individual probabilities. Yet if tenant `T` operates exclusively in `NORTH`, the two columns are strongly correlated. Estimates assuming independence will be wrong.

Similar situations occur with:

- `country` and `postal_code`;
- `tenant_id` and `status`;
- `product_category` and `product_id`;
- `created_at` and `event_type`;
- `account_id` and `currency`;
- `region` and `warehouse_id`.

When cardinality estimates are wrong, the optimizer can choose the wrong join order, wrong join algorithm, wrong access strategy, or inappropriate memory allocations.

### Signs of Cardinality Misestimation

In an execution plan, compare `estimated rows` against `actual rows` at each node. A large discrepancy at an early input node can propagate through downstream nodes.

For example:

- Estimated rows = 100, actual rows = 500,000: the DBMS underestimates the dataset.
- Estimated rows = 1,000,000, actual rows = 200: the DBMS overestimates the dataset.
- Small discrepancy at an initial node that grows sharply after a join: there may be column correlations or data relationships not captured in statistics.

Do not look only at the final node. Find the first node where a major discrepancy appears, as that is usually where estimates begin diverging from actual data. Account for `loops`: `actual rows` may be reported per iteration or aggregated depending on the tool format; read the exact meaning of each column in your DBMS.

## 4. How Data Statistics Help the Optimizer Understand Distribution

The query optimizer cannot scan the entire table every time it compiles a plan. The DBMS relies on statistics to estimate row counts and plan costs.

Common types of statistics include:

- **Row count / table cardinality:** estimated row count of a table or partition.
- **Distinct count:** number of distinct values in a column.
- **Histogram:** describes value distribution across buckets or intervals.
- **Most common values (MCV) / top values:** records a set of frequently occurring values.
- **Null fraction:** proportion of NULL values.
- **Correlation:** in some DBMSs, a statistic describing the correlation between physical row order and column value order.
- **Extended / multicolumn statistics:** supplementary statistics capturing dependencies or correlations across multiple columns.

Histograms help estimate range predicates like `created_at BETWEEN ... AND ...`; MCVs identify common values; distinct counts assist equality predicate estimates. Multicolumn statistics can improve estimates when filter predicates are correlated.

Statistics can become stale when data changes rapidly, after a large bulk load, mass deletion, or when a common value spikes abruptly. Updating statistics is a reasonable investigation step when an execution plan shows cardinality misestimation, though it should not be treated as a blanket fix for every slow query.

### Example: Viewing Statistics in PostgreSQL

PostgreSQL stores column statistics accessible via the `pg_stats` view. For example:

~~~sql
SELECT
    attname,
    null_frac,
    n_distinct,
    most_common_vals,
    most_common_freqs,
    histogram_bounds
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'orders'
  AND attname IN ('tenant_id', 'status');
~~~

`most_common_vals` and `most_common_freqs` show common values and their estimated frequencies. `histogram_bounds` describes the histogram boundaries. This information comes from collected statistics, not an exact count at query time.

Statistics can be updated using `ANALYZE` in PostgreSQL:

~~~sql
ANALYZE orders;
~~~

In production environments, weigh the load of statistics collection and the DBMS's auto-analyze policies. Syntax, sampling methods, and statistic types vary across platforms.

## 5. Parameter Sensitivity in Execution Plans

An SQL statement can be prepared once and executed many times with different parameters. If the DBMS reuses the same plan for all values, that plan may fit common parameter groups well while performing poorly for others.

This phenomenon is commonly called a parameter-sensitive plan, parameter sniffing, or shared-plan issues, depending on the platform.

For example, a per-tenant query has two groups:

- Small tenants with only a few hundred orders.
- Large tenants with millions of orders.

The optimal plan for a small tenant might choose an index seek followed by a nested loop. Applied to a large tenant, the same plan can trigger massive numbers of index and table lookups. Conversely, the optimal plan for a large tenant might scan substantial data; applied to a small tenant, startup overhead and redundant reads become wasteful.

### How to Identify It

- Compare execution plans for the same SQL statement across different parameter groups.
- Record `actual rows`, `estimated rows`, logical reads, physical reads, CPU, and execution duration.
- Inspect plan cache history or query store if supported by the DBMS.
- Check whether a single plan is reused across values with vastly different selectivity.
- Group parameters by data scale rather than sampling just one representative value.

Never re-run a query with just one parameter and draw conclusions for the whole workload. Test common, rare, boundary, and differently sized parameter groups.

### Remediation Approaches

Depending on the DBMS and evidence, consider:

1. Updating statistics or increasing histogram/statistics detail for skewed columns.
2. Splitting query groups with differing selectivity profiles into separate SQL statements or code branches.
3. Using parameter-aware planning or specialized plans for specific value groups if supported by the DBMS and planning overhead is acceptable.
4. Designing indexes tailored to actual query patterns.
5. Rewriting predicates or query structure so the optimizer can estimate and access data better.
6. Using plan hints only after measuring, understanding consequences, and establishing monitoring.

Never force a fixed plan for all values simply because it ran fast in a single test. Plans can shift with data growth, statistics, DBMS versions, memory, and concurrent load.

## 6. How Data Skew Affects Index Design

Indexes speed up row retrieval when filter predicates are sufficiently selective and the index structure matches the query. Under data skew, an index can be helpful for some values yet provide little benefit for others.

### Composite Indexes and Column Order

Suppose a workload frequently runs:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC
LIMIT 50;
~~~

A composite index might be evaluated in the form:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

This is just one candidate for analysis. Column order must reflect filter predicates, selectivity, sort order, and other queries sharing the index. Verify leftmost-prefix usage under your DBMS's rules, and measure write overhead and storage size.

If `status` has few distinct values while `tenant_id` is heavily skewed, the composite index's effectiveness may vary by tenant. Even when a few tenants hold most of the data, the index may still narrow the search range substantially—or still prove inefficient—depending on the query, column order, and volume of data returned.

### Filtered or Partial Indexes

If an application frequently queries a small, stable subset, a partial/filtered index can reduce storage footprint and maintenance cost compared to a full-table index.

PostgreSQL example:

~~~sql
CREATE INDEX idx_orders_pending_by_tenant
ON orders (tenant_id, created_at DESC)
WHERE status = 'PENDING';
~~~

This index stores only rows matching the predicate. It can be useful when `PENDING` is a small group and the workload frequently queries it. If `PENDING` grows to dominate the table or queries cannot prove the predicate applies, the benefit diminishes or the planner will not choose the index.

### Covering Indexes

If a query needs only a few columns, a covering index can reduce table lookups in DBMSs that support it. However, adding extra columns makes the index larger, increases write cost, and consumes buffer cache memory. Prioritize filter and sort columns; add payload/return columns only when measurements demonstrate meaningful gains.

### Do Not Use Indexes to Cure Every Form of Skew

A column with very few distinct values, such as a boolean, is generally not automatically a good candidate for a standalone index. An index on a low-cardinality column may not help when a query must read most of the table. Still, a composite index, partial index, or query with additional predicates can remain useful.

Base decisions on execution plans, actual percentage of rows selected, data read volume, and write workload. A sequential scan is not an error; it can be the cheapest option for predicates returning many rows.

## 7. Hot Keys and Contention Under Concurrent Access

Hot keys arise when many requests converge on the same key or data region. Examples:

- Many users simultaneously viewing view counts on a viral article.
- Many transactions concurrently updating inventory for a best-selling product.
- One omnibus account receiving every write from a large user base.
- Many workers polling or updating a single queue record.
- A shared balance or status row updated continuously.

If operations are read-only, a hot key can pressure cache, CPU, network, or a single data partition. If multiple transactions write simultaneously, they may wait on locks or serialize at a single hotspot.

### Signs of Contention

- Lock wait time rising while overall CPU is not saturated.
- Multiple sessions waiting on the same row, page, logical lock, or partition.
- A few key values accounting for a large share of access logs or application telemetry.
- Throughput failing to rise as worker count increases because all workers contend for one resource.
- p95/p99 latency far higher than p50.
- One shard or partition carrying far heavier load than other shards or partitions.

Distinguish hot rows from hot pages or hot partitions. Distinct logical keys can still reside on the same physical page or partition and cause lower-level contention. Wait event names and measurement methods depend on the DBMS.

### Example: Inventory Updates

During a promotion, a single product can receive thousands of purchase requests in a short window. Every transaction executes:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
~~~

The atomic update predicate prevents lost updates from separate read-then-write steps, yet transactions targeting the same `product_id` may still queue sequentially behind each other. If the lock on the inventory row becomes a hotspot, adding more workers can lengthen the queue.

Design approaches to consider:

- Keep transactions short and avoid calling external services while holding locks.
- Batch or throttle update requests if business logic permits.
- Use a queue to pace update rates for a hot key.
- Split counters across multiple buckets and aggregate on read, if the business model permits and accepts appropriate consistency latency.
- Use reservations or hold patterns to manage contention during sales.
- Redesign data representation to prevent every transaction from writing the exact same row.
- Enforce concurrency limits per key or resource group.

Every technique involves trade-offs. Sharding a counter across multiple buckets reduces write contention but makes total-read queries sum multiple buckets. Queues smooth spikes but can increase latency. Caches offload reads but do not directly resolve write contention and require clear consistency policies.

### Do Partitioning and Sharding Solve Hot Keys?

Partitioning divides a table into segments by key or range for manageability and data access. Sharding distributes data across multiple nodes. Both techniques can improve scalability when workloads are distributed appropriately.

However, if all requests hit the same key, partitioning by that exact key will still route every request to a single partition or shard. Partitioning only reduces hotspots when an appropriate distribution key is chosen or hot data is intentionally split. Measure per-partition load, waits, and key distribution before deciding.

Read replicas can offload read queries if replication lag and consistency rules allow, but they do not offload writes from the primary in the same manner. A write hot key still requires changing the write model, throttling, or distributing updates.

## 8. Measuring Workloads by Parameter Group and Key

An aggregated report by query fingerprint alone is rarely sufficient to expose issues caused by parameter distribution. Two executions of the same fingerprint can have drastically different row counts and selectivity.

Supplement your analysis with these views:

### Parameter Groups

Divide parameters into groups with similar data characteristics, such as:

- Small, medium, and large tenants.
- Rare statuses and common statuses.
- Short and long time ranges.
- Low-volume product SKUs and high-volume product SKUs.
- Parameters with NULL, empty, boundary, or non-existent values.

You do not need to log every raw parameter value. Group by scale, popularity tier, or bucket to shrink telemetry volume and avoid storing sensitive data.

### Metrics to Track

| Category | Metrics | Meaning |
|---|---|---|
| Latency | p50, p95, p99 by query and parameter group | Identifying value groups with slow user experience |
| Volume | calls, rows returned, rows read or logical reads | Measuring frequency and volume of data processed |
| Resources | CPU time, buffer reads, physical I/O, temp I/O | Quantifying processing and data-access cost |
| Plan | estimated rows, actual rows, loops, plan identifier | Detecting estimation errors or differing plans |
| Concurrency | active sessions, lock waits, transaction age | Detecting contention and long-running transactions |
| Distribution | frequency by tenant/key/value bucket | Finding data skew and hot keys |
| Partitioning | throughput, I/O, queues, and waits per partition/shard | Locating hotspots in distributed architectures |

To find common values, use DBMS statistics, query logs, or application-layer telemetry. For hot keys, table row counts are not enough; count access frequency per key over a time window. Sampling, histograms, or top-K counters can reduce recording overhead.

Standardize measurement windows and avoid comparing parameter groups across different load levels. If the large-tenant group is measured only during peak hours while small tenants are measured at off-peak times, conclusions about parameter impact will be skewed.

## 9. Investigation Workflow for a Distribution-Sensitive Query

Apply the following workflow when an SQL statement runs fast for some parameters but slowly for others.

### Step 1: Identify the Actual Workload

Collect query fingerprints, call frequencies, parameter groups, and time intervals. Identify common, rare, boundary, and high-volume groups.

### Step 2: Measure Actual Selectivity

For each representative parameter group, measure matching row counts and data read volume. Compare the returned row ratio against total rows in the queried scope. For multiple predicates, check inter-column correlations as well.

### Step 3: Inspect Statistics

Check column statistics, histograms, most common values, distinct counts, and extended/multicolumn statistics if supported by the DBMS. Determine whether statistics are stale or lack sufficient granularity for skewed groups.

### Step 4: Compare Plans

Execute or collect plans across different parameter groups. Compare `estimated rows` against `actual rows`, access nodes, join strategies, `loops`, buffer reads, sorts/hashes, and temporary I/O.

### Step 5: Pinpoint the Bottleneck

Distinguish costs stemming from reading too much data, suboptimal plans, CPU, I/O, memory, or lock contention. If many requests converge on one key, analyze per-key waits and lock-holding duration.

### Step 6: Choose a Small Measurable Change

Consider updating statistics, adjusting indexes, tuning query structure, splitting parameter groups, throttling concurrency, or redesigning the hotspot. Pick a single change backed by a clear hypothesis so outcomes remain explainable.

### Step 7: Re-Measure and Check Side Effects

Compare across the same parameter groups, same load level, and same data. Evaluate latency, throughput, resources, lock waits, index footprint, and performance of related queries.

## 10. Comprehensive Analysis Examples

### Scenario A: Large Tenant Slows Down List Queries

An application uses one SQL query for all tenants. For small tenants, p95 is 25 ms; for large tenants, p95 jumps to 1.8 seconds. The small-tenant plan uses an index range scan, and the plan reused for large tenants generates huge numbers of row lookups.

Investigation reveals that large tenants hold a very high share of data and have a different `created_at` distribution than other tenants. Compare separate plans per group, check statistics on `tenant_id` and `created_at`, and evaluate a suitable composite index. If the DBMS reuses a single shared plan, evaluate parameter-aware planning mechanisms or split the query by scale tier. After tuning, measure small and large tenants separately to ensure one group did not improve at the expense of slowing down the other.

### Scenario B: Common Status Makes an Index Inefficient

A report filters by `status`. When `status = 'CANCELLED'`, only a fraction of a percent of rows match and the index makes the query fast. When `status = 'PAID'`, most of the table matches, yet the plan still traverses the index and performs repeated table lookups.

Histogram and MCV analysis confirm `PAID` is a dominant value. Evaluate whether a sequential scan is cheaper, or whether the query can also filter by tenant and time range to improve selectivity. If the workload mainly queries rare statuses, a filtered/partial index for those subsets can cut costs. Avoid forcing all status values onto the same access strategy.

### Scenario C: One Product Creates a Hot Row

During a sale, many sessions update the same `inventory` row for one `product_id`. Average CPU remains low, yet lock waits climb and update throughput barely rises as workers increase.

Investigation reveals that transaction duration includes external service calls. Shortening the transaction cuts lock-holding time. If load remains too concentrated, queue updates per product or adopt a reservation model aligned with business rules. After the change, measure lock waits, completed transactions per second, p99, and inventory correctness under concurrent load.

## 11. Common Mistakes

- **Using only a single representative parameter:** ignoring differences between large and small tenants, or common and rare values.
- **Equating a large table with data skew:** table size and distribution skew are two distinct properties.
- **Confusing data skew with hot keys:** stored value distribution does not fully reveal concurrent access frequency.
- **Looking only at averages:** a small parameter group with terrible p99 can hide inside aggregate numbers.
- **Assuming filter predicates are independent:** inter-column correlation can severely distort cardinality estimates.
- **Indexing every column in a WHERE clause:** indexes carry storage and write costs and may not help when predicates match most of the table.
- **Adding workers to fix a hot key:** more workers can intensify contention on the same row.
- **Sharding by a hot key without re-measuring:** all requests for the same key will still route to one shard.
- **Inspecting plans without checking actual data:** `estimated rows` can diverge widely from `actual rows` when statistics are stale or data is skewed.
- **Changing multiple factors at once:** makes it hard to identify which change caused an improvement or regression.

## 12. Practical Checklist

When optimizing queries or workloads showing sensitivity to data distribution, answer:

1. Which parameter groups does the application pass and in what proportions?
2. Does any tenant, status, account, or product SKU hold an unusually large share of data?
3. How does actual selectivity vary across each parameter group?
4. Are filter predicates correlated such that the independence assumption no longer holds?
5. Do statistics reflect most common values, histograms, distinct counts, and recent data?
6. At which plan node do `estimated rows` and `actual rows` diverge?
7. Does the execution plan vary by parameter; if not, does the shared plan fit all groups?
8. Do one or a few keys receive most reads/writes or cause lock waits?
9. Do indexes, partitions, or query structures align with actual read and write workloads?
10. After tuning, did p95/p99, throughput, resources, and data correctness improve under the same load?

## Conclusion

Parameter distribution tells you which values the application queries most often; selectivity shows what fraction of rows a filter keeps; data skew describes value concentration in the table; hot keys describe workload access concentration on a key or data region. These characteristics directly influence cardinality estimation, plan choice, index effectiveness, and contention when concurrent transactions run.

A reliable optimization methodology measures parameter groups and keys separately, compares estimated rows against actual rows, inspects statistics and execution plans, and only then selects targeted changes. Results must be verified under identical load conditions across all related workload groups. This is how you build databases that stay stable as data volume, access concentration, and concurrency continue to grow.
