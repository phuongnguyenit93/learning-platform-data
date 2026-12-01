# Data Distribution, Distribution Keys, and Oversized Data Groups

In distributed analytical DBMSs, data is typically divided across multiple nodes, workers, shards, or slices so parts of a query can execute in parallel. How data is partitioned determines which worker stores a row, which workers must read data during JOIN or GROUP BY operations, and whether a portion of the workload piles up on a single node.

When distribution is even, workers handle comparable data volumes and work. When a few keys occur overwhelmingly often, a handful of workers may have to process far more rows than the rest. This phenomenon is called data skew. A parallel query can then run just as slowly as serial execution, because completion time is usually dictated by the slowest worker. Groups with huge row counts or a single key accessed continuously can also create hot partitions, increasing spills, I/O, network shuffles, and resource contention.

This lesson belongs to the **Analytical Workloads** chapter of the DATABASE_PERFORMANCE module. The module trains a database performance tuning methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms; its content guides index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory issues, and verifying results after tuning. Therefore, when designing data distribution for analytical workloads, evaluate balance, co-location capability, query patterns, group sizes, data movement, and distribution maintenance costs together.

## 1. Data Distribution in Distributed Systems

A distributed table does not necessarily reside on a single machine. The DBMS can split rows into multiple segments and place them across nodes or workers. A distribution key (distribution key, shard key, or partitioning key depending on the platform) is the attribute or expression used to decide where a row is stored.

For example, an orders table can be distributed by customer_id. Orders belonging to the same customer are placed on the same shard or worker group. When a query searches for orders by customer_id, the system can route directly to the location holding that data. If a query aggregates across all customers, multiple workers can process their portions in parallel and merge the results.

~~~text
                    orders table
                         |
                   Distribution key
                     customer_id
                         |
             +-----------+-----------+
             |           |           |
          Worker 0    Worker 1    Worker 2
          IDs A,D     IDs B,E     IDs C,F
             |           |           |
          Scan/Join   Scan/Join   Scan/Join
             +-----------+-----------+
                         |
                  Merge/aggregate
                         |
                      Result
~~~

This diagram illustrates only the principle. Hash functions, bucket counts, bucket-to-node mappings, and data movement mechanisms are platform-specific details.

### 1.1. Distinguishing distribution, partitioning, and sharding

Terminology varies across products:

| Concept | Common purpose | Scope |
| --- | --- | --- |
| Distribution | Splits rows across workers/nodes for parallel processing | Cluster or MPP database |
| Sharding | Splits data into shards that may reside on different nodes | Distributed system or application |
| Partitioning | Splits one table into logical/physical parts, typically by range/list/hash | Table or database |
| Bucketing | Splits data into buckets via a hash function or routing rule | Table or dataset |

A table can be partitioned by date and distributed by customer_id at the same time. Partition pruning then selects the date range to read, while distribution determines which worker owns rows inside each partition. Do not treat these two decisions as the same.

## 2. Common Distribution Strategies

### 2.1. Hash distribution

The system applies a hash function to the distribution key to pick a bucket or worker. If the key has many distinct values and a relatively uniform distribution, hash distribution usually splits data fairly evenly.

Advantages:

- Spreads key values across multiple workers.
- Fits equality queries on the distribution key.
- Can enable co-located JOINs between two tables using the same distribution rule on the same key.

Limitations:

- Hard to exploit range-based data ordering.
- Keys with few distinct values or dominant values cause skew.
- Changing bucket or node counts may require redistributing data.
- Range predicates on a hash key typically must inspect multiple workers.

### 2.2. Range distribution

Data is divided by value intervals, such as creation dates by month or IDs by numeric bands.

Advantages:

- Can route to and prune irrelevant ranges.
- Useful for time-based queries or continuous value domains.
- Can aid range-based data lifecycle management.

Limitations:

- Ranges with unequal data volumes cause skew.
- New data continuously landing in the latest range can create a hotspot.
- Changing distributions over time can unbalance old boundaries.

### 2.3. List distribution

Some platforms allow mapping specific values or value sets to partitions. This fits when the domain is small, known in advance, and each group has a fairly stable size. If one value dominates in volume, a list partition can still become a hotspot.

### 2.4. Round-robin or key-agnostic distribution

Rows are rotated or assigned by a balancing mechanism without grouping rows sharing the same key onto one worker.

Advantages:

- Can produce very even row distribution during ingestion.
- Useful for staging tables or full-table scan workloads.

Limitations:

- Rows needing to JOIN on a key may be scattered across all workers.
- Queries filtering by a single value cannot necessarily locate the worker holding the row.
- May require shuffling data during JOIN or GROUP BY.

### 2.5. Replicated or broadcast

For small tables, the system can replicate a copy to every worker. When a large fact table is distributed, each worker can JOIN locally with the dimension copy without moving dimension data on every query.

Replication reduces network shuffles for certain JOINs while increasing storage footprint and update/synchronization overhead. Use it only when the table is small enough, changes infrequently, and platform consistency mechanisms meet requirements.

## 3. What Does a Distribution Key Control?

The distribution key affects:

- **Data balance:** whether row counts and storage sizes per worker are close.
- **Work balance:** whether each worker processes comparable rows, groups, and I/O.
- **Data locality:** whether rows needed for JOIN or GROUP BY reside together.
- **Network shuffle:** whether rows must travel across the network to co-locate on one worker.
- **Routing capability:** whether query predicates can target a subset of data.
- **Scalability:** how easily data redistributes when adding nodes or buckets.
- **Operations:** whether the key is stable, how distribution evolves over time, and how observable it is.

A key can balance row counts yet make JOINs shuffle heavily. A key enabling co-located JOINs can still skew if one value occurs too often. Choose based on the overall workload rather than a single SQL statement.

## 4. Criteria for Choosing a Distribution Key

### 4.1. Sufficient cardinality

Cardinality is the number of distinct values in a key. A key with only a few values is rarely enough to spread evenly across many workers. For instance, distributing a transactions table by status with three values—PAID, PENDING, and CANCELLED—may produce only three giant data groups even in a multi-billion-row table.

High cardinality provides many values to hash across, yet does not guarantee balance. A key with millions of distinct values can still skew if a handful of values account for most rows.

### 4.2. Relatively uniform frequency distribution

Inspect row counts per value, not just distinct value count. Percentiles such as p50, p95, p99, and the maximum reveal the degree of skew.

A key with one million customer_ids where a single customer accounts for 30% of orders still suffers severe skew.

### 4.3. Alignment with frequent JOINs

If two large tables frequently JOIN on customer_id, distributing both by customer_id can place matching customer data on the same worker. This holds only when both tables use the same hash rule, compatible data type representation, and platform-compatible mapping.

If orders is distributed by customer_id while payments is distributed by payment_id, joining on order_id or customer_id may require shuffling one or both sides.

### 4.4. Alignment with filter conditions

Queries frequently filtering on the distribution key can reduce the number of participating workers. However, if most analytical queries scan the whole table and GROUP BY another dimension, routing savings may be minor.

### 4.5. Stability and good data quality

The key should rarely change after a row is written. If modifying the distribution key forces rows to move across nodes, update and sync costs can be high. Check NULLs, default values, bad data, and key normalization.

Never assume NULLs are distributed evenly. Many systems hash NULL identically or map NULLs deterministically, concentrating NULL rows into a single bucket. Verify your platform's exact rules and data quality.

## 5. Data Skew and Common Skew Patterns

Data skew occurs when data or work is unevenly distributed across workers. We can distinguish:

### 5.1. Row skew

One worker stores substantially more rows than peers, increasing storage, scans, and I/O on that worker.

### 5.2. Byte skew

Row counts may be nearly equal while row sizes differ. A worker holding large JSON, text, or payload values reads and transfers far more bytes.

### 5.3. Compute skew

Workers hold similar row counts yet perform unequal work. For example, a few large groups make hash aggregation, sorting, or windowing consume heavy CPU and memory.

### 5.4. Join skew

A JOIN key appears many times on one or both sides. During a hash join, rows for a heavy key concentrate on one worker and produce a massive join fan-out.

### 5.5. Hot-key or access skew

One key is read or updated continuously. In systems with writes or shared state, a hot key can cause contention and hotspots even when stored row counts are fairly balanced.

### 5.6. Temporal skew

New data piles into the most recent time window. Range partitioning by day or month can make the current partition much hotter than older ones. This is common for events, logs, and recent transactions.

## 6. Measuring Skew

Do not evaluate distribution solely by total row count. Collect row counts, storage size, group counts, and processing duration per worker or partition.

### 6.1. Max/average ratio

A simple metric:

\[
\text{Skew ratio} = \frac{\text{Maximum worker rows}}{\text{Average worker rows}}
\]

For example, a cluster with 8 workers and 120 million rows:

- Average: 15 million rows per worker.
- Largest worker: 36 million rows.
- Skew ratio: \(36/15 = 2.4\).

The largest worker holds 2.4 times the average. This warrants investigation, though no single threshold fits every engine. Storage size, row width, CPU, and scheduling also influence outcomes.

### 6.2. Standard deviation and coefficient of variation

Given row count \(x_i\) per worker, compute mean \(\mu\), standard deviation \(\sigma\), and coefficient of variation:

\[
CV = \frac{\sigma}{\mu}
\]

A high CV indicates wide dispersion around the mean. It complements max/average because max/average focuses on the single heaviest worker whereas CV reflects the entire distribution.

### 6.3. Key-value distribution

For a fact table, use a conceptual query like this to inspect heavy keys:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS row_count,
    SUM(amount) AS total_amount
FROM orders
GROUP BY customer_id
ORDER BY row_count DESC
FETCH FIRST 100 ROWS ONLY;
~~~

Row-limiting syntax varies by DBMS. This query finds heavy hitters by row count. You can also check estimated total bytes, record counts over time, and JOIN keys.

Do not inspect only the top 10. Examine histograms or percentiles to understand the long tail. A few ultra-heavy keys can determine the completion time of an entire query.

### 6.4. Measuring work skew

Capture per worker:

- Actual rows and bytes read.
- CPU time.
- I/O reads/writes and temp spills.
- Network bytes sent/received.
- Groups created and post-JOIN row counts.
- Operator start/finish timestamps.

If one worker runs much longer while row counts are nearly equal, suspect compute skew, row width skew, or join fan-out.

## 7. Oversized Data Groups (Heavy Groups)

A heavy group is a key group whose row count far exceeds typical groups. Examples:

- One enterprise customer generating 25% of all transactions.
- One large tenant emitting hundreds of times more events than others.
- One popular product appearing in most orders.
- One dominant status or category.
- One day with an extreme log spike caused by an incident or campaign.

When grouping by the distribution key, all rows sharing a key may converge onto one worker to produce the group output. If one key has hundreds of millions of rows, the worker owning that key must process most of that group's work even after other workers finish.

This is a critical limit: hash distribution that balances distinct keys cannot automatically split a single logical group into independent output groups while preserving GROUP BY semantics. Splitting a giant group requires multi-stage computation or special heavy-hitter handling.

## 8. Hot Partitions and Workload Impact

A hot partition occurs when one partition or worker receives disproportionate traffic, I/O, or updates. Symptoms:

- One worker shows much higher CPU, disk I/O, or network usage.
- One partition grows faster than the rest.
- A parallel query plan runs, yet completion time is stretched by one worker.
- Temp spills concentrate on the worker handling a large group.
- Overall throughput stops scaling when adding workers.
- Queues or lock waits concentrate on one key/partition.

Hot partitions can stem from distribution key choice, real data skew, ingestion schedules, queries, or access patterns. Adding nodes does not necessarily help if the same key still maps to one worker.

## 9. Example: Choosing a Distribution Key for the orders Table

Suppose a data warehouse has an orders table with columns:

- order_id: unique order ID.
- customer_id: customer identifier.
- created_at: creation timestamp.
- status: order status.
- amount: order value.

Common queries:

1. Revenue reports by customer.
2. JOIN orders with payments on order_id.
3. Monthly order status analysis.
4. Order history lookup for a single customer_id.

### Evaluating candidate keys

| Candidate key | Strengths | Risks |
| --- | --- | --- |
| status | Easy filtering by status | Low cardinality, typically causes skew |
| created_at by range | Supports time-range queries | Current day may run hot; uneven daily volume |
| order_id | High cardinality, usually spreads evenly | May not co-locate customer JOINs or customer-level reports |
| customer_id | Fits customer history and GROUP BY customer | Giant customers create heavy groups; order_id JOINs may need shuffles |
| Composite hash of customer_id and order_id | Can split a single customer's orders | Customer-level JOINs are no longer automatically co-located; join strategy must be weighed |

There is no best key without knowing query weights and actual distributions. If the workload mostly joins orders with payments on order_id, distributing both tables by order_id can cut shuffles. If the workload mostly analyzes individual customers, customer_id may be better, provided heavy customers are evaluated.

### Controlled testing

Create test copies with candidate keys, load the identical dataset, and run the identical workload. Compare:

- Skew ratio and CV of rows/bytes.
- JOIN duration and shuffled bytes.
- GROUP BY duration and slowest worker.
- Partition pruning or distribution pruning.
- Storage footprint and ingestion/update cost.
- p95/p99 latency of critical workloads.

Select the option optimizing the weighted overall workload, not just the fastest individual query.

## 10. Handling Heavy Groups with Two-Stage Aggregation

A common way to reduce hotspots during GROUP BY is computing partial totals first and then aggregating the partials.

Suppose we need total revenue by customer_id. If one customer has too many rows, add a salt to split that customer's data into multiple sub-buckets:

~~~sql
WITH partial_totals AS
(
    SELECT
        customer_id,
        MOD(HASH(order_id), 16) AS salt,
        SUM(amount) AS partial_amount,
        COUNT(*) AS partial_count
    FROM orders
    GROUP BY
        customer_id,
        MOD(HASH(order_id), 16)
)
SELECT
    customer_id,
    SUM(partial_amount) AS total_amount,
    SUM(partial_count) AS order_count
FROM partial_totals
GROUP BY customer_id;
~~~

This is illustrative SQL. Exact HASH function names, return numeric types, and MOD behavior depend on the DBMS; use a stable hash expression and avoid negative-modulo pitfalls per engine rules.

In the first stage, a single customer_id splits into up to 16 salted sub-groups. Sub-groups can spread across multiple workers if the distribution or plan distributes by customer_id and salt. The second stage sums partial results to restore one output row per customer_id.

### Applicability requirements

- The aggregate can be combined from partial results, such as SUM and COUNT.
- The salt is computed deterministically for each row.
- The distribution or plan genuinely spreads sub-groups across multiple workers.
- Second-stage aggregation cost is smaller than the hotspot savings.

### Aggregates needing special care

- SUM and COUNT combine by summing partial results.
- AVG must retain both SUM and COUNT and divide at the final step; never average partial averages when sub-group sizes differ.
- MIN and MAX combine via MIN-of-MIN or MAX-of-MAX over partial results.
- COUNT(DISTINCT) usually needs specialized algorithms or structures; summing per-bucket distinct counts double-counts duplicates.
- Medians, percentiles, and complex statistics may require mergeable states or approximate algorithms.

Salting increases intermediate group counts and merge overhead. Picking too many buckets increases network, metadata, and overhead; too few leaves the heavy group hot. Size buckets based on heavy-hitter distribution.

## 11. Salting for JOINs with Heavy Keys

Joining two large tables on a high-frequency key can create skew. One strategy salts the large side and replicates matching dimension rows across the salt values so the JOIN still matches.

Conceptual example:

~~~text
Fact rows:
  customer_id = C100, salt = 0..15
  customer_id = C100 rows distributed across salt values

Dimension rows:
  customer_id = C100, salt = 0
  customer_id = C100, salt = 1
  ...
  customer_id = C100, salt = 15

JOIN on customer_id and salt
~~~

This technique expands dimension row counts and requires consistent salt generation. It fits only when replicating the smaller side costs less than join skew. Never replicate an entire large dimension table or salt blindly without verifying output row counts.

Another option is isolating heavy hitters into separate branches: process high-frequency keys in one branch and remaining keys in another, then combine with UNION ALL. This requires maintaining a heavy-hitter list or identifying them from fresh statistics.

## 12. Replicating Small Tables to Reduce Data Movement

When a small dimension table participates in many JOINs, replicating/broadcasting it gives each worker a local copy. The distributed fact table then avoids shuffling just to look up dimension records.

For instance, a country or product_category table with a few thousand rows can be replicated while sales holds billions of rows.

Before replicating, check:

- Actual size and growth rate of the dimension.
- Update frequency and synchronization lag for copies.
- Memory and storage overhead on every worker.
- Whether the optimizer selects broadcast joins appropriately.
- Risk of replicating a large table due to stale statistics.

Replicating small tables does not fix skew in the fact table when a single fact key still dominates the data.

## 13. Combining Distribution Keys with Partitioning

An analytical table can be partitioned by time and distributed by a business key. For example:

- Partition by month to prune irrelevant months.
- Hash distribute by customer_id to co-locate customer data.

Query:

~~~sql
SELECT
    customer_id,
    SUM(amount) AS revenue
FROM orders
WHERE created_at >= DATE '2026-01-01'
  AND created_at <  DATE '2026-02-01'
GROUP BY customer_id;
~~~

Partition pruning reads only the January partition. Workers then process their distributed slices of January data. Still, if one customer_id accounts for most revenue and rows, the worker holding that customer can remain overloaded.

When choosing a partition key, examine:

- Do filter predicates frequently target this key?
- Is the partition count reasonable and balanced in size?
- Does the current partition become a hotspot?
- How are late-arriving data or updates to historical records handled?
- Do too many tiny partitions inflate metadata and planning overhead?

When choosing a distribution key, examine:

- Key distribution and heavy hitters.
- JOIN co-location.
- GROUP BY and aggregation patterns.
- Query routing potential.
- Cost of redistribution and changing keys.

## 14. Indicators in Execution Plans

Distributed execution plans display data movement and per-worker aggregation steps. Operator names vary by engine, but common indicators include:

- Redistribute, repartition, or shuffle: rows sent over the network to re-distribute by key.
- Broadcast: a dataset copied to multiple workers.
- Gather or gather merge: results from multiple workers collected to one point.
- Partial/final aggregate: local partial aggregation followed by merging.
- Skew warnings or per-worker row counts: uneven work distribution.
- Spill to disk: hash/sort exhausting memory.
- One worker showing vastly higher actual rows, bytes, or elapsed time.

When reading a plan:

1. Identify the first operator that inflates network bytes.
2. Check distribution keys on both sides of JOINs.
3. Compare actual rows per worker, not only total rows.
4. Check whether GROUP BY concentrates on one heavy key.
5. Check spills and memory usage on the heaviest worker.
6. Compare estimated rows with actual rows and heavy-hitter statistics.

A plan containing shuffles is not automatically wrong. Shuffles may be required for semantic correctness. The question is whether moved data volume is excessive and whether costs can be lowered without altering results.

## 15. Distribution Key Selection and Verification Workflow

Follow this sequence:

1. **Collect the workload:** JOINs, GROUP BYs, filters, sorts, windows, and execution frequencies.
2. **Analyze candidate keys:** cardinality, histograms, top values, NULLs, default values, and stability.
3. **Measure current data:** rows, bytes, heavy groups, and distribution across workers/partitions.
4. **Assess locality:** which tables frequently JOIN on the same key and which small tables can be replicated.
5. **Inspect execution plans:** shuffles, broadcasts, gathers, partial aggregates, and spills.
6. **Design options:** hash, range, list, round-robin, or combined partitioning and distribution.
7. **Test on representative data:** include heavy hitters, large tenants, peak days, and skewed distributions.
8. **Measure parallelism:** max/average rows, CV, bytes, CPU, I/O, network, and worker elapsed times.
9. **Measure the full workload:** JOIN/GROUP BY latency, p95/p99, throughput, and ingestion/update costs.
10. **Assess operations:** redistribution, node scaling, fresh data, late-arriving data, and recoverability.
11. **Roll out with control:** migrate data per plan, monitor skew, and keep a rollback path.

Never pick a key from cardinality or a single benchmark query alone. A good key balances data and compute while minimizing data movement for high-priority queries.

## 16. Investigation Example: Revenue Report Slow Due to One Giant Customer

A sales warehouse has 500 million orders across 64 workers. The orders table is hash-distributed by customer_id. Most customers have hundreds to thousands of orders, yet one enterprise customer has over 90 million orders.

Report query:

~~~sql
SELECT
    customer_id,
    SUM(amount) AS revenue
FROM orders
WHERE created_at >= DATE '2026-01-01'
GROUP BY customer_id;
~~~

Symptoms:

- 63 workers finish scanning and partial aggregation quickly.
- One worker processes vastly more rows and finishes late.
- CPU, I/O, and temp spills spike on that worker.
- Total query time nearly equals the slowest worker's duration.

Investigation steps:

1. Inspect order count distribution by customer_id and confirm the heavy hitter.
2. Compare row and byte counts across all 64 workers.
3. Check the actual plan to see whether time is spent in scan or aggregate.
4. Test two-stage aggregation salted by order_id.
5. Verify partial results actually spread across multiple workers.
6. Measure final aggregation cost and intermediate row count.
7. Compare SUM results against the original query to ensure no missing or double-counted rows.
8. Re-run the workload alongside concurrent reports and measure p95/p99.

If scanning rows by date is the primary cost, salting only relieves the aggregate hotspot without fixing the scan. In that case, examine partition pruning, filtering, and storage layout. Identify the bottleneck operator before choosing a fix.

## 17. Common Pitfalls

### Picking a high-cardinality key with a skewed distribution

Many distinct values do not guarantee uniform frequency. Always check top values and row-count percentiles.

### Picking a key for a single query

A key optimal for one JOIN may perform poorly for GROUP BY or filters. Evaluate the weighted workload.

### Using timestamps as a hash key without checking skew

If new data clusters around the present timestamp, some partitioning/distribution setups can create hotspots. Distinguish hashing by timestamp from range partitioning by timestamp.

### Picking a low-cardinality key

Status, region, or category have small domains that can pile data onto just a few workers.

### Assuming NULLs spread evenly

Many NULL rows can land in a single bucket depending on the engine. Check data quality and hash rules.

### Salting every query

Salting inflates intermediate groups, complicates JOINs, and requires a merge step. Apply it only to confirmed heavy keys.

### Replicating overly large dimension tables

Broadcasts can turn network shuffles into replicating and storing many copies. Measure size and update frequency.

### Looking only at row counts

Wide rows, JSON/LOB fields, or differing operator costs can skew bytes and CPU even when row counts look similar.

### Failing to validate correctness after group splitting

AVG, DISTINCT, percentiles, and complex aggregates require proper state merging. Never combine intermediate numbers mechanically.

## 18. Key Principles to Remember

- The distribution key determines row placement and directly impacts locality, shuffles, balance, and routing.
- Hash, range, list, round-robin, and replication carry distinct pros/cons; choose according to workload.
- High cardinality does not imply even distribution; inspect key frequencies, top values, and percentiles.
- Data skew can manifest as row skew, byte skew, compute skew, join skew, hot-key skew, or temporal skew.
- A single heavy group can cause one worker to dictate overall query completion time.
- Co-location minimizes data movement when large tables JOIN on the same distribution key with compatible rules.
- Salting and two-stage aggregation can split large groups and merge them, provided exact aggregate semantics are preserved.
- Replicating small tables cuts shuffles at the cost of extra storage and synchronization overhead.
- Partition pruning and distribution pruning address separate concerns; they can be combined but do not replace each other.
- Inspect actual plans per worker, network bytes, spills, and elapsed times to pinpoint skew.
- Verify with representative workloads including heavy hitters and peak concurrency, and reconcile business results before and after.

Good data distribution lets an analytical system exploit parallelism without letting a single worker become a bottleneck. By choosing distribution keys based on both key distribution and query patterns, measuring heavy groups, and reading shuffle/skew indicators in execution plans, teams can reduce data movement and balance execution. Techniques like salting, partial aggregation, replication, and partition pruning must be validated on genuinely skewed data to confirm speedups without sacrificing accuracy.
