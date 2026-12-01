# Memory spills in hash joins and the impact of key distribution

Hash Join is an algorithm that combines two datasets by building a hash table from one side and probing for matching keys from the other. It is typically efficient when joining large datasets without suitable indexes for a Nested Loop. However, performance can degrade sharply if the hash table exceeds its memory budget or if the join key has skewed distribution. In those cases, the DBMS may have to split data into multiple batches, write temporary data to disk, or leave one partition or worker handling far more work than the rest.

In database performance tuning, it is critical to distinguish **memory spills** from **key skew**. A spill can happen purely because the build side is larger than predicted or rows are too wide, even when keys are uniformly distributed. Skew can overload specific buckets, partitions, or workers; when keys repeat heavily on both sides, it can also multiply output row counts by the product of occurrences. Both phenomena can occur simultaneously and amplify each other.

This lesson guides you through reading Hash Join plans, understanding memory budgets, identifying batches and temporary I/O, measuring key skew, tracing root causes in statistics and query design, and verifying adjustments on a representative workload.

## 1. How Hash Join works

Hash Join typically has two inputs:

- **Build side:** the DBMS reads one dataset and builds an in-memory hash table keyed on the join key.
- **Probe side:** the DBMS reads the other dataset, hashes each row's key, and probes the hash table for matching rows.

For an equi-join, the general flow is:

1. Read rows from the build side.
2. Compute a hash value from the join key.
3. Insert the row or required columns into the corresponding bucket in the hash table.
4. Read each row on the probe side and hash its key.
5. Probe the matching bucket and compare actual key values to confirm a match.
6. Emit result rows and apply any remaining operators per the plan.

Hashing only narrows down candidate buckets. The DBMS must still compare actual key values to handle hash collisions and ensure accurate results.

For example, joining customers with orders:

~~~sql
SELECT c.customer_id, c.customer_name, o.order_id, o.total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region_id = 7;
~~~

If the optimizer chooses filtered customers as the build side, it builds a hash table by customer_id. Then orders becomes the probe side; each order probes for its matching customer. In text plans, a Hash operator typically represents building the hash table, while Hash Join represents probing and combining.

Never infer the build side solely from table order in the FROM clause. The optimizer can change join order or pick a different input depending on cardinality, constraints, join type, and cost. With outer joins, semi-joins, or anti-joins, semantic rules also restrict reordering.

## 2. Why does Hash Join need memory?

The hash table must hold information about build-side rows so the probe side can look them up. Required space is not just raw data bytes. It also includes bucket structures, pointers, hash metadata, memory alignment, key values, and payload columns needed downstream or for output.

You can approximate it as:

\[
M_{hash}\approx N_{build}\times(W_{row}+H_{entry})\times F
\]

Where:

- \(N_{build}\) is the number of rows on the build side.
- \(W_{row}\) is the data width stored per row.
- \(H_{entry}\) is per-entry overhead in the hash table.
- \(F\) is a factor depending on implementation, buckets, alignment, and data structures.

This is an explanatory model, not an exact formula for predicting memory usage across every DBMS. A DBMS may store whole rows, only needed columns, or another representation depending on its algorithm.

Two factors commonly raise memory demand:

1. **Larger-than-expected build-side cardinality:** the optimizer estimates few rows, yet in reality many rows must be loaded into the hash table.
2. **Wide rows:** the query carries large columns—such as TEXT, JSON, or payloads unneeded for the join condition—increasing memory and I/O.

Furthermore, multiple Hash Joins or other sort/hash operators may run concurrently within a single query. Many concurrent queries may also request memory at the same time. Thus, raising the budget for one operator can affect overall system capacity.

## 3. Spills and batching mechanisms

If the hash table cannot fit within the allocated memory budget, many DBMSs switch to partitioning data into multiple partitions or batches. The general idea:

1. Use a hash function to partition the build side into groups.
2. Write groups that cannot fit in memory to temporary storage.
3. Partition the probe side using the same rule so potentially matching rows land in the same group.
4. Load each group to process into memory, build a hash table, and probe the corresponding group.
5. Repeat for remaining batches.

Writing and reading temporary data causes Hash Join to incur extra I/O, serialization overhead, memory allocations, and processing time. If the DBMS has to split into many batches or run multiple passes, latency can rise sharply compared to keeping the entire hash table in RAM.

### Distinguishing spills from using many buckets

Bucket count is the lookup subdivision structure inside the hash table. Batch count is the number of data groups processed in passes due to memory limits. Having many buckets does not mean a spill occurred. In PostgreSQL plans, the Hash node displays Buckets, Batches, and Memory Usage. When Batches exceeds 1, the hash join is using a multi-batch mechanism; also inspect temp read/write statistics to confirm temporary I/O incurred.

An illustrative output example:

~~~text
Hash Join
  Hash Cond: (orders.customer_id = customers.customer_id)
  -> Seq Scan on orders
       actual rows=12000000
  -> Hash
       Buckets: 262144
       Batches: 16
       Memory Usage: 8192kB
       -> Seq Scan on customers
            actual rows=1800000
~~~

These numbers are illustrative only. Batches equal to 16 indicates the hash join was split into multiple batches. Check BUFFERS, temp reads/writes, runtime, and actual row counts to understand spill cost in that run.

### Spills are not always bugs

An analytical query may need to join more data than fits a reasonable memory budget. Splitting into batches and using temporary files is a mechanism that lets the query complete without holding everything in RAM. What matters is whether temporary I/O cost is acceptable, whether the query meets latency targets, and whether it puts pressure on other workloads.

## 4. What is key skew?

Join-key distribution is skewed when certain values appear far more often than the rest. For example, an events table has millions of records, yet a single tenant or customer generates a massive share of rows. NDV may be high, yet a few values still dominate a substantial portion of the table.

When the system hashes on the key, rows sharing the same key value land in the same bucket or hash partition. A very common key can make one bucket or batch hold far more rows than other groups. In parallel execution, one worker may receive far more data, becoming the slowest bottleneck and dragging out the entire query's completion time.

Skew can manifest in several ways:

- **Build-side skew:** a few keys account for many rows in the hash table. The hash table can grow larger than expected or specific partitions can hold disproportionate data.
- **Probe-side skew:** a few keys appear densely on the probe side, causing many rows to repeatedly probe the same hash region and potentially emit huge results.
- **Partition skew:** when batching by hash, popular keys or distribution collisions can make one batch much larger than others.
- **Parallel skew:** workers receive uneven row counts or output volumes, leaving some workers finished early while another runs much longer.
- **Join multiplicity:** if a key appears many times on both sides, output rows for that key can grow by the product of occurrences.

### Output row-count formula by key

For a standard equi-join, let \(L(k)\) be the number of left-side rows with key \(k\), and \(R(k)\) be the number of right-side rows with key \(k\). The output row count for that key alone is:

\[
J(k)=L(k)\times R(k)
\]

Total joined rows can be expressed as:

\[
J=\sum_{k}L(k)\times R(k)
\]

For instance, key customer_id = 42 has 80,000 rows in events and 6,000 rows in sessions. Joining on customer_id produces:

\[
80,000\times6,000=480,000,000\text{ rows}
\]

This can be the exact SQL-semantic result even though output volume is enormous. If business logic only needs to determine whether the customer was active, EXISTS or a semi-join may express the requirement better and avoid generating every row pair. Never replace a join with EXISTS if the application needs every paired row.

Under standard equality, NULL does not match NULL. If using a NULL-safe comparison operator or another condition, re-evaluate semantics and the formula.

## 5. Distinguishing memory pressure from key skew

The two phenomena can co-occur, yet their root causes and remedies differ.

| Signal | Memory budget exceeded | Key distribution skew |
|---|---|---|
| Primary cause | Large build side, wide rows, low memory grant, or competing operators | A few keys occur far more frequently or worker/batch distribution is uneven |
| Plan signals | Multiple batches, temp reads/writes, spill warnings, hash memory hitting cap | Some partitions/workers run longer or process more rows; hot keys with high frequencies |
| Can happen with uniform keys? | Yes | Not without imbalance; skew requires uneven distribution |
| Can happen with a small hash table? | Usually unlikely to spill due to memory | Skew can still occur on the probe side or in output row counts |
| Investigation path | Cardinality, row width, memory grant, memory limits, and concurrency | Key frequencies, MCV, NDV, per-partition distribution, and output rows per key |

Increasing memory without addressing skew leaves a hot partition or massive output volume slowing the query down. Redistributing keys while leaving an oversized build side can still leave the hash table spilling.

## 6. Reading spill evidence in execution plans

Do not conclude a spill occurred merely from seeing a Hash Join. Inspect the actual properties and runtime metrics reported by the DBMS.

### PostgreSQL

For read queries in a suitable environment, you can run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT ...
FROM ...
JOIN ... ON ...;
~~~

Items to inspect:

- **Hash:** Buckets, Batches, and Memory Usage.
- **Hash Join:** actual rows, timings, and Hash Cond predicate.
- **BUFFERS:** shared hits/reads and temp read/written blocks if any.
- **Estimated rows vs. actual rows:** cardinality errors can cause the DBMS to size the hash table too small.
- **Loops:** the operator may be invoked multiple times inside a nested plan.

When Batches > 1, hash join uses multiple batches. Temp blocks read/written indicate temporary storage activity; read the whole plan carefully because temp I/O can also come from Sort, Materialize, or other operators.

PostgreSQL uses work_mem as the memory limit for certain sort/hash operations; hash limits may also be scaled by hash_mem_multiplier depending on version. work_mem is not a single cap for the entire server or query. One query can run multiple memory-consuming operators, and many queries can execute concurrently. Uncontrolled global increases to work_mem can drive total RAM usage up sharply.

### SQL Server

In the Actual Execution Plan, inspect:

- Hash Match operator and join type.
- MemoryGrantInfo: requested, granted, used, or max used depending on the tool.
- Spill warnings on Hash Match, spill level info, and data written to tempdb when shown.
- Estimated Number of Rows, Actual Number of Rows, and Actual Number of Executions.
- Properties related to parallelism and row distribution across workers.

Memory grants are computed from cardinality and row-width estimates plus requirements of memory-consuming operators. If estimates are low, grants can be insufficient; if estimates are high, queries may reserve excessive memory and force other queries to wait for grants.

SQL Server includes mechanisms such as memory grant feedback in supported versions and scenarios to adjust grants across executions. That mechanism does not replace fixing stale statistics, checking parameter sensitivity, or handling key skew.

### MySQL

MySQL can use hash join in certain plans and versions. When reading EXPLAIN ANALYZE, inspect the Hash Join iterator, per-iterator row counts and timings, and version-specific temporary resource logs/metrics. Memory management and spilling in hash joins differ across DBMSs; do not apply PostgreSQL's Buckets/Batches interpretation directly.

### Oracle

Oracle can execute hash joins using workareas in PGA. When the workarea is insufficient, the operation can fall back to one-pass or multi-pass execution using temporary tablespace. Performance views such as V$SQL_WORKAREA, V$SQL_WORKAREA_ACTIVE, and runtime execution statistics aid investigation depending on privileges and version.

Field names, tools, and algorithmic details vary by DBMS. Always verify against documentation for your running version and inspect the full plan rather than a single operator.

## 7. Measuring key distribution and finding hot keys

NDV indicates how many distinct values exist, yet does not fully describe per-value frequencies. Two tables with identical NDV can have drastically different distributions: one nearly uniform, the other with a single key holding 40% of rows.

To detect skew, check:

- Frequencies of the top keys on the build side.
- Frequencies of the top keys on the probe side.
- Share of rows held by the top key relative to total rows.
- Gap between the largest key, median, and frequency percentiles.
- Projected joined output rows for top keys across both sides.
- Row distribution across workers or partitions if provided by tools.

Example checking top keys in PostgreSQL/MySQL:

~~~sql
SELECT customer_id, COUNT(*) AS row_count
FROM events
GROUP BY customer_id
ORDER BY row_count DESC
LIMIT 20;
~~~

Run a similar query on the opposite table to compare. In SQL Server, use TOP instead of LIMIT. On large tables, a GROUP BY query itself can consume heavy CPU, memory, and I/O; use an analytics replica, data sampling, bounded time windows, or existing statistical metadata when needed.

A simple screening metric:

\[
SkewRatio=\frac{\text{Highest key frequency}}{\text{Average frequency}}
\]

If this ratio is very large, the distribution may be heavily skewed. However, this ratio depends on how the key set is defined and can be affected by NULL values or keys absent from one side. Inspect top-N lists and fuller distributions as needed.

### Skewed data example

Suppose events has 20 million rows and 10,000 customer_ids. One customer has 7 million rows, while the remaining 9,999 customers split 13 million rows. High NDV does not erase the fact that a single key accounts for 35% of the table.

If sessions also has many rows for that customer_id, joining on customer_id can generate massive output. If both sides hold millions of rows for the same key, generating the output rows can far exceed the cost of building the hash table.

## 8. Why can statistics hide skew?

Optimizers usually rely on row counts, NDV, histograms, most common values (MCV), and other statistics to predict cardinality. If statistics are stale or lack sufficient detail on frequent values, the optimizer may assume uniform distribution or underestimate hot keys.

Common causes:

- Statistics were collected before major data changes.
- Sampling missed values that are rare overall yet concentrated in a partition.
- Too few histogram buckets or too low a statistics target to capture skew.
- Composite join keys where single-column stats miss cross-column correlation.
- Newly inserted data lies outside histogram bounds.
- Distributions vary markedly across tenants, regions, or time periods.
- The optimizer assumes predicate independence or near-uniform key distribution.

Compare estimated rows vs. actual rows on both Hash Join inputs. If the build side is underestimated, the hash table can exceed memory. If per-side row counts are roughly accurate yet one key produces massive output, the root cause may lie in key distribution and join multiplicity.

MCV statistics help identify frequent values. Multi-column statistics can describe combined NDV or certain column dependencies where supported by the DBMS. However, statistics do not eliminate hot keys or reduce the valid output row count of a join.

## 9. Measures to reduce memory spills

The right remedy depends on why the hash table exceeded its limit.

### 9.1. Reduce rows on the build side

Push filter predicates down before the Hash Join when semantics permit. Read only rows needed for the result:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region_id = 7
  AND c.is_active = TRUE;
~~~

If filters on customers can be applied before building the hash table, build row counts shrink. The optimizer usually pushes predicates down automatically when allowed, yet functions, subqueries, outer joins, or cross-table predicates can restrict transformations. Confirm in the plan.

### 9.2. Reduce row width

Avoid selecting unneeded columns on the build side. For instance, replace SELECT * with explicit column lists. If the hash join only needs customer_id for matching and a few columns for output, carrying large unneeded payloads swells the memory footprint.

~~~sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
~~~

Some optimizers automatically prune unused columns; listing columns explicitly still prevents passing large unneeded payloads across operators.

### 9.3. Re-examine join order and build side

The build side should normally be the smaller dataset after filtering, though actual decisions are governed by the optimizer and join semantics. Inspect the subtree under Hash in the plan, its row count, and its width. If the optimizer picked a large build side due to bad statistics, updating statistics or improving estimates can lead to a better choice.

Do not force swapping build side or join order with hints before gathering evidence. Hints can help in verified scenarios yet turn harmful as data evolves.

### 9.4. Evaluate memory budget

If the plan is sound, the build side genuinely needs more memory, and the server has spare RAM, consider increasing memory grants or operation memory limits appropriately. Check concurrent query counts, memory-consuming operators, and system-wide RAM usage.

In PostgreSQL, tuning work_mem or hash_mem_multiplier requires considering config scope, operator counts, and parallel workers. In SQL Server, inspect memory grants, Resource Governor if used, and memory grant feedback. In Oracle, inspect PGA workarea policy and temporary tablespace pressure. In MySQL, check version-specific mechanisms and limits.

Never raise global memory solely because one query spills. A change that helps a single query can exhaust RAM under high concurrency.

### 9.5. Revisit data access strategies

If one input can be narrowed sharply via an index, the optimizer may select a different plan. Still, an index does not automatically eliminate the need for Hash Join; joining two large sets may still favor hashing. Compare Nested Loop, Merge Join, and Hash Join based on cardinality, data order, indexes, and actual cost.

## 10. Measures to handle key skew

Skew must be addressed according to its root cause and business semantics. Raising memory alone may reduce spills without fixing worker imbalance or excessive output rows.

### 10.1. Use full join keys

If customer_id is unique only within a tenant, joining solely on customer_id can match data across different tenants and produce excess rows:

~~~sql
-- May be missing a key component if customer_id is only unique per tenant
ON events.customer_id = profiles.customer_id

-- If business relationship defines the key as both columns
ON events.tenant_id = profiles.tenant_id
AND events.customer_id = profiles.customer_id
~~~

Add tenant_id only when it is genuinely part of the business key. Never add predicates solely to shrink rows if they change relationship semantics.

### 10.2. Reduce data before joining

If you only need aggregates per customer_id, pre-aggregate before joining rather than combining all detail rows:

~~~sql
WITH event_counts AS (
    SELECT customer_id, COUNT(*) AS event_count
    FROM events
    WHERE event_time >= TIMESTAMP '2026-01-01 00:00:00'
    GROUP BY customer_id
)
SELECT p.customer_id, p.customer_name, e.event_count
FROM profiles AS p
JOIN event_counts AS e
  ON e.customer_id = p.customer_id;
~~~

Pre-aggregation is equivalent only when business requirements ask for those aggregates. If individual event-profile pairs are needed, you cannot replace them with counts while preserving results.

### 10.3. Use EXISTS when only checking existence

If the goal is finding profiles with at least one event, JOIN can generate many duplicate rows:

~~~sql
SELECT p.customer_id, p.customer_name
FROM profiles AS p
WHERE EXISTS (
    SELECT 1
    FROM events AS e
    WHERE e.customer_id = p.customer_id
);
~~~

EXISTS expresses an existence requirement and allows the optimizer to use a semi-join. It avoids emitting every matching row pair. Use it only when business logic requires each profile once.

### 10.4. Handle hot keys separately when semantics can be preserved

Some workloads have a few extreme hot keys. You can split popular keys into a separate processing branch and handle remaining keys in another, though this adds complexity and must avoid duplicates or dropped rows.

Conceptual example:

1. Identify the hot-key set from statistics or measurements.
2. Write a branch handling hot keys with an appropriate strategy, such as pre-aggregation or partitioning by an additional attribute if business logic permits.
3. Write a branch handling remaining keys.
4. Combine results with UNION ALL once the two sets are proven disjoint.
5. Verify outputs on data containing both hot keys and normal keys.

Do not arbitrarily split a hot key into synthetic salted keys unless the opposite side is replicated or distributed accordingly. Salting is a distributed technique requiring careful two-sided design and deduplication logic; misapplying it drops or duplicates results.

### 10.5. Partitioning and parallel distribution

If data is partitioned on an attribute correlated with the workload, partition pruning or partition-wise joins can cut data processed. However, if one partition holds most hot keys, unbalanced partitioning merely shifts skew to the storage layer.

In distributed systems, you can distribute by composite keys, salting, or dedicated hot-key handling. Weigh shuffle costs, data replication, consistency, and output volume. On a single-node relational server, do not assume distributed techniques automatically help.

## 11. Parallel Hash Join and worker imbalance

Parallelism can boost throughput when each worker processes a fairly balanced share of data. When key distribution is skewed, one worker may receive far more rows or emit far more output. Other workers finish early while the query waits on the slowest worker.

Signals:

- Wide gaps in row counts or processing times across workers.
- One partition has noticeably higher row counts or byte size.
- Wait time at gather/exchange operators increases.
- Hot hash partitions or batches incur more I/O than the rest.
- One worker's CPU stays high while others sit idle.

Inspect per-worker statistics if provided by the DBMS. In PostgreSQL, EXPLAIN ANALYZE can display worker info and per-worker metrics for parallel plans. In SQL Server, actual plans can show row distribution and parallelism warnings. Property names vary by version.

Not every worker imbalance is caused by key skew. Uneven data partitioning, row widths, differing predicates, slow I/O, or scheduling can also cause imbalance. Cross-check row counts, timings, resources, and partition keys.

## 12. Walkthrough: investigating Hash Join spills and skew

Suppose a user-activity analytics system has two tables:

- events: many rows per customer_id.
- sessions: many rows per customer_id.

Query:

~~~sql
SELECT e.customer_id, e.event_id, s.session_id
FROM events AS e
JOIN sessions AS s
  ON s.customer_id = e.customer_id
WHERE e.event_time >= TIMESTAMP '2026-10-01 00:00:00';
~~~

The actual plan shows Hash Join using multiple batches and elevated temp I/O. At the same time, some workers run much longer than others.

Investigation steps:

1. **Inspect the build side.** Identify the branch fed into Hash, its estimated/actual row counts, and row width.
2. **Inspect spills.** Check Batches, Memory Usage, temp reads/writes, or spill warnings per DBMS.
3. **Check cardinality.** If actual build-side rows far exceed estimates, check statistics and event_time filtering.
4. **Measure key frequencies.** Query top customer_ids in both events and sessions within the same time window.
5. **Calculate join multiplicity.** For top keys, estimate L(k) × R(k) to see if output row counts themselves are inherently huge.
6. **Check worker distribution.** Determine whether the slow worker is processing a hot key/partition or hitting different I/O behavior.
7. **Formulate specific hypotheses.** For instance: "Spill caused by wide build side and underestimation"; "one customer_id dominates both tables"; or "time predicate fails to narrow data before hashing."
8. **Test a controlled change.** Trim carried columns, filter early, update statistics, use complete join keys, pre-aggregate if semantically valid, or adjust memory grants within safe bounds.
9. **Re-measure.** Compare batch counts, temp I/O, memory, runtime, CPU, worker imbalance, and result row counts. Confirm the result set is unchanged.

If spills shrink after increasing memory yet worker imbalance remains severe, skew is still present. If batch counts drop yet output row counts remain huge due to L(k) × R(k), revisit the join requirement or pre-join data reduction. If estimated rows remain wrong, continue fixing statistics or estimation models.

## 13. Common mistakes

- **Seeing Hash Join and assuming a missing index.** Hash Join can be the optimal algorithm for two large datasets.
- **Seeing multiple batches and assuming key skew.** Multiple batches normally reflect memory limits; skew is a separate factor that can unbalance batch distribution.
- **Raising memory without checking concurrency.** Concurrent queries can multiply total RAM consumption.
- **Looking only at NDV.** High NDV does not prove uniform distribution; check MCVs or top-key frequencies.
- **Measuring keys on only one side.** Skew and join multiplicity depend on frequencies on both sides.
- **Ignoring output row counts.** A hash table can be small while the join still generates massive output.
- **Adding columns to join keys without checking business logic.** New predicates can drop valid results.
- **Replacing JOIN with EXISTS when paired rows are needed.** The two forms have different semantics.
- **Salting a hot key on only one side.** Without handling the opposite side and preserving results, salting drops or duplicates rows.
- **Treating memory grant feedback as a complete fix.** Auto-adjusting grants does not cure bad statistics, parameter sensitivity, or skew.
- **Summing operator timings.** Parent node timings can include child node timings; use total query time and per-operator metrics according to tool conventions.

## 14. Diagnostic and verification checklist

- [ ] Correctly identified the Hash node/build side and probe side.
- [ ] Compared estimated rows against actual rows on both inputs.
- [ ] Checked row width and columns actually needed for the join.
- [ ] Inspected bucket count, batch count, memory usage, and temp I/O or spill warnings.
- [ ] Distinguished memory-budget spills from key-distribution skew.
- [ ] Measured top keys and frequencies on both sides of the join.
- [ ] Checked NDV, MCV, histograms, multi-column statistics, and statistics freshness.
- [ ] Estimated join multiplicity for popular keys.
- [ ] Checked worker/partition imbalance when parallelism is used.
- [ ] Considered early filtering, narrowing row width, pre-aggregation, or EXISTS only when semantics permit.
- [ ] Evaluated memory grants alongside concurrent query counts and RAM limits.
- [ ] Re-measured runtime, CPU, temp I/O, batch counts, latency, and related workloads.
- [ ] Confirmed query results and data correctness are unchanged.

Hash Join spills indicate that the hash table or processing exceeded the memory budget and resorted to temporary storage; key skew indicates that certain keys produce an uneven distribution of work. Accurate diagnosis requires examining the build side, cardinality, row width, batches, temp I/O, per-side key frequencies, and output row counts per key. When tuning filters, statistics, join structure, or memory budgets, re-measure under equivalent load and verify result semantics. That way, performance gains are proven with data rather than inferred merely from Hash Join disappearing or batch counts dropping.
