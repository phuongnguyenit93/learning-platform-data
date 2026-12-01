# Large-Scale Aggregation and Data Shuffling Costs

## Why Does Aggregation Become Expensive as Data Grows?

Analytical queries typically summarize many rows into a smaller result set: monthly total revenue, orders by status, users by region, or events by day. In SQL, GROUP BY together with COUNT, SUM, AVG, MIN, MAX, and conditional aggregates are core building blocks of this workload.

The output may have only a few hundred groups, yet to produce it the DBMS may have to read millions or billions of rows. It must determine which rows belong to the same group, maintain aggregate state per group, combine results across workers, and possibly sort or exchange data across processing regions. Cost depends on input row count, distinct group count, group key width, aggregate state size, data distribution, and available memory.

A slow GROUP BY query can be dominated by several kinds of work:
- Reading data from tables or indexes.
- Filtering rows before aggregation.
- Grouping via hashing or sorting by group keys.
- Exchanging data between workers to bring rows of the same group to the same processing location.
- Maintaining state for SUM, COUNT, AVG, or complex aggregate functions.
- Writing intermediate data to temporary storage when memory is insufficient.
- Sorting the final result per ORDER BY.
- Transmitting results over the network to an application or BI tool.

In database performance tuning, separate the costs of input reads, grouping, shuffling, memory, and returning results. Adding RAM or indexes only helps when it addresses the actual bottleneck. One query may read data quickly yet still be slow due to hash aggregate spills; another may use Stream Aggregate efficiently yet spend most of its time sorting millions of records beforehand.

This lesson explains large-scale aggregation, distinguishes Hash Aggregate from Sort/Stream Aggregate, examines shuffle costs in parallel or distributed systems, identifies memory spills and data skew, and verifies changes using execution plans and workload metrics.

## Cost Model of an Aggregation Query

### Input rows vs. output groups

Suppose the sales table has 500 million rows:

~~~sql
SELECT
    region_id,
    DATE_TRUNC('month', sold_at) AS sales_month,
    SUM(net_amount) AS revenue,
    COUNT(*) AS order_count
FROM sales
WHERE sold_at >= TIMESTAMP '2026-01-01'
  AND sold_at <  TIMESTAMP '2027-01-01'
GROUP BY
    region_id,
    DATE_TRUNC('month', sold_at);
~~~

If the time filter retains 80 million rows and there are 20 regions across 12 months, the output has at most about 240 groups. The DBMS still has to read and process 80 million rows to compute the totals. Small output size does not mean small work.

Two quantities to track:
- **N (input rows):** number of rows entering the aggregation.
- **G (number of groups):** number of distinct groups produced.

The ratio N/G indicates on average how many rows contribute to one group, though it does not show skew. If one group holds 70% of rows and the rest are tiny, the average can hide a hot group.

When G is small relative to N, partial aggregation often has strong potential to shrink data passed downstream. When G approaches N, almost every row forms its own group; hash state can grow large and data reduction from aggregation is low.

### Group key width and aggregate state

Group count is not the only factor determining memory. Each group may need to retain:
- Group key values, such as region_id, customer_id, or multiple expressions.
- Counters and sums for each aggregate function.
- State for DISTINCT or ordered-set aggregates.
- Pointers, metadata, and hash table structural overhead.
- Intermediate data for multi-phase processing or combining partial states.

GROUP BY on a narrow integer can consume far less memory than GROUP BY on multiple long string columns or complex expressions. COUNT(DISTINCT user_id) can require much larger state than COUNT(*) because the engine must track distinct values within each group.

When estimating memory, consider group count, key width, number of aggregates, aggregate types, and internal engine overhead. You cannot multiply output row bytes by group count to derive exact memory needs.

### Filtering before aggregation

An important principle is reducing rows entering aggregation whenever business logic allows:

~~~sql
SELECT
    customer_id,
    SUM(amount) AS total_amount
FROM payments
WHERE payment_status = 'SETTLED'
  AND paid_at >= :from_time
  AND paid_at < :to_time
GROUP BY customer_id;
~~~

If only settled payments within a time window are needed, apply those conditions before GROUP BY. Avoid aggregating the entire history and filtering afterward when filtering can equivalently be pushed down to the scan.

The optimizer can often push predicates across eligible operators, though expressions, functions, joins, or subqueries can restrict this. Check the actual plan to verify the actual row count entering aggregation rather than relying solely on SQL text.

Never push a condition down if it changes semantics. For instance, filtering child rows before a LEFT JOIN can differ from filtering after the JOIN; filtering with HAVING after aggregation is not always equivalent to WHERE on source rows.

## Aggregation Operators in Execution Plans

### Hash Aggregate

Hash Aggregate builds a hash table, using the group key to look up or initialize state for each group. As each input row arrives, the engine hashes the group key, finds the matching bucket, and updates the aggregate state.

~~~text
for each input row:
    key = group_key(row)
    state = hash_table.find_or_create(key)
    state.update(row)
emit all group states
~~~

Advantages:
- Does not require sorting the entire input by group key beforehand.
- Can process data in a streaming pass while the hash table fits in memory.
- Fits well when group count and aggregate state fit within the memory budget.
- Can run in parallel using per-worker hash tables or internal partitioning.

Costs and risks:
- Memory grows with group count and state size.
- Hash collisions and poor hash distribution can increase work.
- If the hash table exceeds memory, the engine may partition/spill intermediate data to disk.
- DISTINCT or complex states increase memory footprint.
- When multiple workers maintain independent hash tables simultaneously, total memory can grow substantially.

Hash Aggregate is often favorable when output order is not required and groups fit in memory. However, hash aggregation over hundreds of millions of groups can be more expensive than sorting or other strategies depending on the engine.

### Sort Aggregate and Stream Aggregate

Sort Aggregate typically requires input sorted by the group key. Because rows with the same key arrive contiguously, the engine maintains state only for the current group, emits the result when the key changes, and moves to the next group.

Stream Aggregate in SQL Server and similar operators rely on input ordering. That order can come from:
- An index already ordered by the grouping columns.
- A Sort operator before the aggregate.
- A preceding operator that preserves the required order.

Advantages:
- Can use very little memory if input is already ordered.
- When group keys arrive contiguously, only the current group's state is needed.
- Can exploit natural ordering from an index or partition.
- Can stream output groups early in some pipelines.

Costs:
- If input is unsorted, Sort may have to process and buffer a huge number of rows.
- Large sorts can consume large memory grants and spill to temporary storage.
- Index order may not align with all filters, joins, and group keys.
- Indexes created solely to support aggregation increase write cost and storage usage.

Do not assume Stream Aggregate is always better than Hash Aggregate. If hundreds of millions of rows must be sorted before aggregating, sort cost can dominate. If an index provides the exact order and the query reads most data in that order, Stream Aggregate can be efficient.

### Comparing the two strategies

| Characteristic | Hash Aggregate | Sort/Stream Aggregate |
|---|---|---|
| Input requirement | No ordering by group key required | Requires ordered input |
| Primary structure | Hash table and group states | Current group state over a sorted stream |
| Memory | Usually grows with group count | Can be low if already ordered |
| Sort cost | Not required | Can be very high if Sort is needed |
| Spill risk | Hash partition/state spill | Sort spill |
| Parallelism | Hash partitioning or partial aggregation | Range/partition splitting and merge |
| Good fit | Many rows, moderate group count, no ordering needed | Pre-ordered input or strong index support |

Operator names, internal algorithms, and plan selection criteria vary by DBMS. Read engine documentation and actual plans rather than assuming every product implements them identically.

## Sort and Data Shuffling Costs

### Sort is local ordering work

Sort orders rows by one or more keys. It can appear before Stream Aggregate, ORDER BY, window functions, merge joins, or other processing steps.

For small datasets, in-memory sorting can be cheap. For datasets exceeding the memory grant, the engine may use external sort: producing sorted runs in memory, spilling runs to temporary storage, and merging runs to produce the final order.

External sort increases:
- CPU for key comparisons and merging.
- Memory for sort buffers and runs.
- Temporary I/O for writing and reading intermediate runs.
- Wait time and pressure on temp tablespaces/tempdb.
- I/O contention with other workloads.

If data must be sorted across multiple stages or multiple concurrent queries spill together, temporary storage can become a shared bottleneck.

### Shuffle in parallel or distributed processing

In MPP systems or distributed query engines, data may be read across multiple workers or nodes. To aggregate by a key, rows sharing the same key generally must be routed to the same worker or processing partition.

For example, data is distributed by event_id while a query runs GROUP BY customer_id. One customer may appear on many nodes. To compute accurate totals, the system must exchange data so all rows with the same customer_id are co-located.

A common strategy is hash shuffle:

~~~text
destination_worker = HASH(group_key) MOD worker_count
~~~

Each worker sends rows or partial states to the destination worker determined by hashing the group key. Receiving workers then continue aggregating.

Shuffling can consume:
- CPU for key hashing and data serialization.
- Network bandwidth between nodes.
- Buffers and memory on senders/receivers.
- Temporary I/O if intermediate data spills.
- Wait time for the slowest worker or heaviest partition.
- Coordination and exchange management overhead.

Shuffle differs from sort. Sort orders data within a processing scope; shuffle moves or redistributes data across workers/partitions. A distributed query may both shuffle and sort.

### Local aggregation and global aggregation

To reduce transferred data, the engine can perform partial/local aggregation where data is read before shuffling. Instead of sending individual rows, workers send locally aggregated state per group.

For instance, a dataset has 10 million rows but only 100 groups. If each node aggregates 1 million rows into 100 partial states, network transfer drops dramatically.

~~~text
Phase 1 - Local/Partial Aggregate:
  Worker A: rows -> partial states
  Worker B: rows -> partial states
  Worker C: rows -> partial states

Exchange:
  Shuffle partial states by group key

Phase 2 - Final Aggregate:
  Receiver workers merge partial states
  Emit final result
~~~

This strategy is standard in MPP and distributed engines. Some single-node DBMSs also use partial/final aggregation during parallel queries. Inspect plans for partial/final operators, repartition exchanges, or gather/merge nodes.

Partial aggregation is effective when:
- Local group count is much smaller than input row count.
- The aggregate states can be merged accurately.
- Local hashing costs less than the network transfer saved.
- Group distribution across workers is reasonably balanced.

If nearly every row has a unique group key, local aggregation shrinks data very little. For certain DISTINCT or ordered aggregates, partial combining can be complex or restricted.

### Hash shuffle vs. range shuffle

Hash shuffle routes identical group keys to the same destination via a hash function. It usually distributes many distinct keys evenly, though a single hot key still lands on one destination unless special handling is used.

Range partitioning splits data by key intervals. It can preserve order or aid range queries, though if values cluster in one interval, one partition can become far larger than others. Poorly chosen boundaries cause skew.

Engines may use broadcast, repartition, coalesce, or other exchanges depending on joins/aggregates. For aggregation, verify that rows of the same group are properly combined and check whether exchanges inflate network bytes or create skewed partitions.

## Data Skew and Hot Groups

### Why doesn't hashing automatically solve all skew?

Hash partitioning usually spreads many distinct keys across workers. However, if a single value accounts for 40% of rows, all rows for that key hash to the same worker. That worker processes more data, consumes more memory, and finishes later.

For example, GROUP BY customer_id in a retail system: one large enterprise customer has tens of millions of transactions while most customers have a few hundred. Hashing by customer_id cannot split that single large customer across workers because all rows for the same customer_id must be aggregated accurately.

Consequences:
- One worker receives far more bytes or rows.
- The hot worker's hash table or aggregate state grows larger.
- The hot worker spills while other workers have already finished.
- Query latency is dictated by the slowest straggler worker.
- Network exchange and memory pressure become imbalanced.

### Identifying skew

Do not look only at total query duration. Inspect:
- Rows/bytes sent and received per worker.
- Partition counts and partition sizes.
- Processing duration per worker.
- Memory used, spill bytes, and temp I/O per worker.
- Group count and rows per group.
- Top group keys by row count.
- Rows filtered before/after exchanges.

A simple diagnostic ratio for distribution comparison:

~~~text
skew_ratio = max(worker_input_rows) / median(worker_input_rows)
~~~

Bytes or duration can be used instead of rows. This is a diagnostic indicator with no universal threshold across all engines. A high ratio should be interpreted alongside total data volume and completion time disparity.

### Handling hot groups

Several strategies can help:
1. **Key salting:** append a secondary bucket to the key in the first phase to split a hot group into multiple partial groups; then strip the salt and run a final aggregation by the original key.
2. **Two-stage aggregation:** compute local totals by group key plus shard/bucket first, then merge partial results.
3. **Isolating outlier keys:** handle a few oversized keys separately if business rules and architecture allow.
4. **Pre-aggregation:** maintain summary tables or materialized views to avoid scanning detailed data for repeated queries.
5. **Changing data distribution:** pick partition/shard keys aligned with the overall workload, not just one query.
6. **Splitting or windowing queries:** break queries by time ranges or key cohorts and combine results when operations allow.

Salting is not always suitable. If a query requires DISTINCT or depends on the full value set within a group, splitting groups requires exact merge algorithms. For AVG, preserve SUM and COUNT and compute AVG in the final phase; never average partial averages when partial groups have different row counts.

## Memory, Memory Grants, and Spills

### Hash aggregate requires memory per group

Hash aggregate must store keys and state for every active group. When actual group count exceeds estimates or keys are wider than expected, the hash table can exceed its budget.

Optimizers typically estimate group counts from statistics. If statistics are stale or miss skew, the engine may grant too little or too much memory. Too small a grant causes spills; too large a grant reduces query concurrency.

### Sort also requires memory

Sort needs buffers for rows and sorting structures. If the memory grant is insufficient, the engine writes temporary runs to disk and merges them. A query may spill in a Sort before entering Stream Aggregate; inspecting only the Aggregate operator would miss the root cause.

### What is a spill?

A spill occurs when an operator needs more intermediate data than its allocated memory and must write part of it to temporary storage. For Hash Aggregate, the engine may partition the hash table onto disk and process partitions sequentially. For Sort, the engine may create sorted runs and merge them.

Symptoms:
- Actual plan reports spill, temp reads/writes, or pass counts.
- Tempdb/temp tablespace I/O spikes.
- Query elapsed time is much higher than CPU time.
- Temp I/O grows with group count or data size.
- Multiple concurrent queries contend for temporary storage.
- Skewed workers spill far more heavily than peers.

A spill is not always a bug. A massive analytical query may need controlled spilling to finish within bounded memory. The goal is to assess whether spilling violates latency/throughput targets or degrades other workloads.

### Distinguishing memory shortage from misestimation

If actual groups greatly exceed estimated groups, examine statistics and cardinality estimation. If estimates are close yet memory is still insufficient, concurrency may be too high or the memory grant capped.

Compare:
- Estimated rows vs. actual rows entering the aggregate.
- Estimated groups vs. actual groups.
- Memory grant requested/granted/used if reported by the engine.
- Hash/sort spill bytes and pass counts.
- Concurrent queries and total memory pressure.
- Memory limits configured on the engine, workload group, or container.

Do not raise global memory grants simply because one query spills. Check whether doing so starves other queries or reduces concurrency.

### Ways to reduce memory pressure

- Reduce input rows using semantically equivalent predicate pushdown.
- Reduce columns read and intermediate row width.
- Eliminate unnecessary joins before aggregation.
- Add appropriate indexes or columnstore structures to reduce I/O when beneficial.
- Use partial aggregation to shrink forwarded data.
- Split queries by range or partition if results can be combined accurately.
- Refresh statistics so the optimizer estimates group counts accurately.
- Cap analytical concurrency when memory is shared.
- Use summary tables/materialized views for repeated aggregates with acceptable freshness.

## Optimizing SQL for Large-Scale Aggregation

### Read only required columns

Avoid SELECT * in analytical queries. Every extra column increases bytes read, buffer pressure, network transfer, and intermediate row width. With columnstore formats, projection pushdown reads fewer columns when supported by the engine.

### Filter early and use half-open intervals

Example filtering by month:

~~~sql
WHERE sold_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND sold_at <  TIMESTAMP '2026-12-01 00:00:00'
~~~

Half-open intervals typically avoid wrapping time columns in functions and work better with indexes/range partitions than:

~~~sql
WHERE DATE(sold_at) = DATE '2026-11-01'
~~~

Literal syntax and date functions differ across engines. If timezone conversion is needed, determine the business timezone explicitly and convert boundary timestamps before binding parameters.

### Avoid multiplying rows before aggregation

Joining a parent table with a one-to-many child table can multiply rows before aggregation. For example:

~~~sql
SELECT
    c.customer_id,
    SUM(o.total_amount) AS revenue
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
JOIN order_items i
  ON i.order_id = o.order_id
GROUP BY c.customer_id;
~~~

If an order has multiple order_items, the order's total_amount is summed repeatedly once per line item. This is a correctness bug and forces the aggregate to process more rows than necessary.

If you only need to check whether an order has items, use EXISTS. If child data is needed, pre-aggregate the child table or sum at the right grain:

~~~sql
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM orders
WHERE created_at >= :from_time
  AND created_at < :to_time
GROUP BY customer_id;
~~~

If item counts must also be included, aggregate order_items by order_id first and then JOIN with orders, ensuring each order contributes only one row to the revenue sum.

### WHERE and HAVING

WHERE filters source rows before aggregation. HAVING filters groups after aggregation:

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM payments
WHERE paid_at >= :from_time
  AND paid_at < :to_time
GROUP BY customer_id
HAVING SUM(amount) >= :minimum_total;
~~~

Do not move HAVING into WHERE if the condition depends on an aggregated value. Conversely, conditions on source row columns belong in WHERE when semantically equivalent to shrink input early.

### DISTINCT aggregates

COUNT(DISTINCT user_id) must deduplicate within each group. Cost depends on distinct value count, key width, distribution, and engine strategy. If a query contains multiple COUNT(DISTINCT ...) expressions on different columns, intermediate state can grow very large.

Do not replace COUNT(DISTINCT) with COUNT(*) or approximate aggregates if exact counts are required. For analytical workloads tolerating approximation, some engines offer approximate distinct functions such as HyperLogLog or similar; verify error bounds and semantics before use.

### AVG and partial aggregation

AVG can be combined from SUM and COUNT:

~~~text
partial_state = (sum_value, count_value)
final_avg = SUM(partial_sum) / SUM(partial_count)
~~~

Never take AVG(partial_avg) when partitions have different row counts. For example, one worker processes 10 rows averaging 100 and another processes 1,000 rows averaging 10; the average of the two averages is 55, not the true average across all 1,010 rows.

Other aggregates also have their own merge state. SUM and COUNT combine easily; MIN/MAX merge via min/max; percentiles, medians, and DISTINCT require more complex structures or algorithms.

## Indexes, Partitioning, and Columnstore for Aggregation Workloads

### B-tree indexes

B-trees can help filter and provide order. If a query filters by tenant_id and a time range and then runs GROUP BY category_id, a suitable index can reduce rows read or supply order depending on design.

However, indexes do not make aggregation free. If a query reads most of the table, sequential or columnstore scans can be much cheaper than many random lookups. Covering indexes reduce table lookups at the expense of wider indexes and higher write overhead.

Design indexes around common workloads, then inspect actual reads and plans. Do not create an index merely because a column appears in GROUP BY.

### Partition pruning

If a large table is partitioned by time and queries consistently filter by time range, partition pruning can skip irrelevant partitions before aggregation.

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS event_count
FROM events
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY tenant_id;
~~~

If conditions align with the partition key, the engine can read only partitions within the interval. If a query omits the partition key filter, it may have to scan many partitions. Verify the partitions actually accessed in the plan.

### Partition-wise aggregation

When grouping keys and partitioning align, some engines can aggregate independently within each partition and combine results. This reduces data movement or final bottleneck concentration.

For instance, a table partitioned by tenant_id running GROUP BY tenant_id may allow local per-partition aggregation. However, if running GROUP BY product_id and each product spans multiple partitions, results must be merged across partitions.

Partition-wise aggregation support depends on the engine, partition key, joins, and plan. Do not assume partitioned tables automatically aggregate partition-wise.

### Columnstore and columnar storage

Analytical workloads often read a few columns across very many rows. Columnstore storage lays out or encodes data by column, which can cut I/O for narrow projections and leverage batch/vectorized processing.

Potential benefits:
- Fewer bytes read for narrow projections.
- Strong compression for columns with favorable distributions.
- Vectorized aggregates processing many values per batch.
- Aggregate pushdown or segment elimination in some engines.

Trade-offs:
- Higher write/update overhead or delta store/row group maintenance.
- Poor fit for small point lookups.
- Segment/rowgroup elimination depends on ordering and min/max metadata.
- Capabilities and terminology vary across DBMSs.

Compare rowstore and columnstore on realistic read/write workloads, not scan benchmarks alone.

## Parallelism and Scalability

### Parallel aggregation

Engines can split scans across multiple workers, with each worker computing partial aggregates before merging states. When data is large and fairly balanced, parallelism can boost throughput.

However, adding workers does not guarantee linear latency reduction. Overhead can include:
- Worker startup and coordination.
- Data exchange and state merging.
- Multiple concurrent hash tables or sort buffers.
- Contention on CPU, memory bandwidth, and I/O.
- Skew causing one worker to become a bottleneck.
- Multiple concurrent analytical queries causing oversubscription.

A single query using 16 workers can consume heavy CPU and memory, slowing OLTP or sibling analytical queries. Consider workload concurrency, resource governance, and maximum parallelism caps.

### Gather and merge

After partial aggregation, results may be gathered to one worker for final aggregation. If partial group counts are high, the gather step itself can bottleneck. If final ordering is required, the system may need an extra merge or sort.

Check:
- Rows before and after exchanges.
- Bytes transferred between workers.
- Duration per worker.
- Partial group count.
- CPU and memory of the final aggregate.
- Final sort and any spills.

### Bounded scalability

If increasing workers from 4 to 8 barely reduces duration, the query may be bounded by I/O, network, skew, final aggregation, or memory. Amdahl's law reminds us that serial portions and overhead cap overall speedup.

Do not increase parallelism before understanding costs. Shrinking input data or reducing shuffles is often more effective than adding workers once the network or final aggregation is saturated.

## Materialized Views and Pre-Aggregation

### When to pre-aggregate?

If the same aggregation runs repeatedly over massive detail data, precomputed results or summary tables can help. For example, instead of every dashboard scanning billions of events to sum by day and tenant, the system can maintain a daily_tenant_metrics table.

Queries read a much smaller summary, though you must design for:
- Refresh cadence or incremental updates.
- Acceptable data staleness.
- Handling late-arriving events.
- Updating summaries when source rows change or are deleted.
- Rebuild and reconciliation capability.
- Consistency between summaries and base tables.

A materialized view is a stored query result managed by the DBMS according to its native capabilities. An application-maintained summary table requires custom update and recovery logic. Do not conflate the two mechanisms.

### Incremental aggregation

Instead of recomputing an entire summary, the system can apply deltas as new data arrives. For SUM and COUNT, an insert adds to amount and increments count. For updates/deletes, old values are needed for accurate adjustments.

Some aggregates are harder to maintain incrementally:
- MIN/MAX require knowing the next extreme value when the current extreme is deleted.
- COUNT(DISTINCT) requires tracking occurrence counts per distinct value.
- Medians/percentiles require specialized structures or algorithms.
- Multi-table joins may require handling changes on multiple sides.

Reconciliation mechanisms comparing summaries against raw base queries are essential to catch drift. If summaries are wrong, dashboards may be fast yet untrustworthy.

## Reading Execution Plans and Measuring Aggregation Cost

### Questions when reading a plan

When a GROUP BY query is slow, trace the data flow:
1. How many rows are read by the scan?
2. Where are predicates applied and how many rows remain?
3. Does any join multiply rows before aggregation?
4. Does the engine use Hash Aggregate or Sort/Stream Aggregate?
5. Is there a Sort before aggregation? Does Sort spill?
6. What are estimated vs. actual group counts?
7. Is there partial/local aggregation before exchange?
8. How many rows and bytes cross the exchange/shuffle?
9. Are workers skewed in rows, bytes, memory, or duration?
10. Does final aggregation or ORDER BY become a bottleneck?

### Metrics to capture

| Group | Metric | Purpose |
|---|---|---|
| Input | Rows read, rows filtered, bytes read | Assess input data volume |
| Aggregate | Estimated/actual groups, aggregate rows | Spot cardinality misestimates |
| CPU | CPU time, operator time | Measure hashing, sorting, and computation cost |
| Memory | Memory grant, peak memory, hash/sort memory | Check memory budget |
| Spill | Temp bytes, spill count, passes | Measure temporary storage spill cost |
| Exchange | Rows/bytes sent, network wait | Measure shuffling and data transfer |
| Parallelism | Worker count, worker duration | Detect skew and oversubscription |
| I/O | Logical/physical reads, temp I/O latency | Identify storage bottlenecks |
| End-to-end | Elapsed, p95/p99, throughput | Measure workload impact |

Counter names and formatting vary across PostgreSQL, SQL Server, MySQL, and distributed engines. Use actual execution plans, query statistics, wait events, and tools for your specific engine/version.

### Distinguishing CPU time and elapsed time

CPU time can be lower than elapsed time when a query waits on I/O, network, locks, peer workers, or temporary storage. For parallel queries, summed CPU time across all workers can exceed elapsed time because multiple CPUs work concurrently.

Do not mechanically add operator elapsed times when execution overlaps in pipelines or parallel workers. Follow your tool's metric definitions and compare like with like.

## Diagnostic Example of a Slow GROUP BY Query

A report computes revenue by tenant and month over a 300-million-row orders table. The query runs for 45 seconds, uses 18 seconds of CPU time, and temp I/O spikes.

The execution plan shows:
- Scan outputs 120 million rows after filtering.
- Estimated groups: 2 million; actual groups: 18 million.
- Hash Aggregate receives high volume and exceeds its memory grant.
- Hash aggregate spills multiple temporary partitions.
- One worker receives nearly 35% of data due to a large tenant.
- Final aggregate waits for the hot worker to finish.

The investigation finds:
1. Stale statistics caused group count to be underestimated.
2. The group key includes tenant_id, month, and product_id, creating a large group count.
3. One tenant accounts for a disproportionate share of transactions.
4. The query reads an unneeded payload column due to a wide SELECT.
5. No time-based partition pruning occurred because a function wrapped the date column.

Potential tuning steps:
- Rewrite the time filter as a direct half-open range on the timestamp column to enable pruning.
- Select only columns needed for aggregation.
- Update statistics and re-verify estimated vs. actual groups.
- Split or salt the hot tenant in the partial phase if supported by the engine/architecture and aggregates merge accurately.
- Consider a daily/tenant summary table if the report runs repeatedly and staleness tolerance fits.
- Review memory grants and analytical concurrency after fixing cardinality.

After each change, re-measure rows read, groups, spill bytes, exchange bytes, CPU, elapsed time, and impact on other queries. Do not increase memory grants before checking statistics and group misestimates; do not add indexes if scanning all data remains cheapest.

## Optimization Workflow for Large Aggregation Workloads

1. **Characterize the workload:** query fingerprints, frequency, time windows, parameters, data volume, and concurrency.
2. **Capture baseline:** elapsed, CPU, p95/p99, throughput, reads, temp I/O, memory, and exchange metrics.
3. **Trace the plan from input to output:** scans, filters, joins, partial aggregates, exchanges, final aggregates, and sorts.
4. **Compare cardinality:** estimated vs. actual rows and groups at every step.
5. **Verify correctness:** data grain, join fan-out, NULLs, DISTINCT, and AVG calculation.
6. **Shrink input:** predicate pushdown, partition pruning, narrow projections, and removing unneeded joins.
7. **Evaluate aggregate algorithm:** Hash vs. Stream/Sort, and whether index order can be leveraged.
8. **Evaluate shuffle and skew:** per-worker rows/bytes, hot groups, and final merges.
9. **Evaluate memory:** memory grants, hash/sort spills, temporary storage, and concurrency.
10. **Test alternative strategies:** partial aggregation, salting, pre-aggregation, columnstore, or summary tables where appropriate.
11. **Change one factor at a time:** keep dataset, parameters, and load consistent to isolate impact.
12. **Measure across the whole workload:** verify target reports, shared OLTP load, storage, memory, and network.
13. **Monitor post-deployment:** revisit statistics, skew patterns, and data growth over time.

## Common Pitfalls

- **Judging query weight by output row count:** an aggregate may read hundreds of millions of rows to emit a few dozen groups.
- **Assuming Hash Aggregate is always faster than Sort Aggregate:** hashing can spill or demand huge state.
- **Assuming Stream Aggregate is always cheap:** a preceding Sort can dominate total cost.
- **Confusing Sort with Shuffle:** one orders data locally, while the other redistributes data across workers.
- **Expecting hash partitioning to split a hot key:** a single hot value still concentrates on one worker.
- **Checking only total shuffled bytes:** misses per-worker byte distribution and duration skew.
- **Raising memory grants immediately on seeing a spill:** can trigger memory pressure and hurt concurrency.
- **Ignoring estimated vs. actual groups:** cardinality errors frequently cause poor plans and bad memory grants.
- **Taking AVG of partial AVGs:** yields wrong results when partial groups have unequal row counts.
- **Joining and multiplying rows before aggregating:** inflates sums or counts.
- **Using COUNT(DISTINCT) without considering large state:** memory and shuffle costs can surge.
- **Increasing parallelism without measuring:** can worsen network, memory, and CPU contention.
- **Creating indexes for every GROUP BY:** raises write and storage costs without guaranteeing lower total cost.
- **Maintaining summary tables without reconciliation:** reports may run fast yet display stale or wrong numbers.
- **Measuring once and concluding:** caches, checkpoints, concurrency, and statistics cause variance.

## Large-Scale Aggregation Checklist

- [ ] Identified input row count and actual group count.
- [ ] Checked group key width and aggregate state size.
- [ ] Confirmed filters apply before aggregation when semantically valid.
- [ ] Checked whether JOINs multiply rows before aggregation.
- [ ] Distinguished Hash Aggregate from Sort/Stream Aggregate.
- [ ] Verified whether Sort is needed and whether it spills.
- [ ] Checked for partial/local aggregation before exchanges.
- [ ] Measured shuffled rows/bytes and per-worker distribution.
- [ ] Looked for hot groups, skew, and straggler workers.
- [ ] Compared estimated vs. actual rows and groups.
- [ ] Measured memory grants, peak memory, spill bytes, and temp I/O.
- [ ] Reviewed partition pruning, index ordering, and columnstore where appropriate.
- [ ] Verified correctness of DISTINCT, AVG, and multi-phase aggregates.
- [ ] Evaluated pre-aggregation/materialized views alongside freshness and reconciliation.
- [ ] Measured p95/p99, throughput, and impact on sibling workloads after changes.

## Conclusion

Large-scale aggregation reads and transforms vast numbers of rows into per-group state. Cost depends on input rows, group counts, key width, aggregate algorithm, memory, sorting, shuffling, and balance across workers. Hash Aggregate avoids pre-sorting but can demand substantial memory; Sort/Stream Aggregate can keep state small on pre-ordered inputs yet pay heavily if sorting is required. In parallel or distributed systems, partial aggregation shrinks transferred data while shuffling and data skew can become bottlenecks.

Trace execution plans along the data flow, measure actual rows and groups, spills, temp I/O, exchange bytes, and per-worker durations. Reducing input volume, preserving the proper grain across JOINs, refreshing statistics, and choosing suitable partial/pre-aggregation strategies usually yield clearer wins than simply adding memory or workers. Every change must be verified for computational correctness, latency, throughput, and impact on shared workloads.
