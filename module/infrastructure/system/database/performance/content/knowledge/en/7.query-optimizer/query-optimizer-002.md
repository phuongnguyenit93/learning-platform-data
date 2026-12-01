# Cost-Based Optimization and Limits of the Cost Model

The query optimizer must choose how to execute a SQL statement from among many candidate plans that produce the same result. For a query that joins multiple tables, filters data, sorts, and aggregates, the number of possible plans can be huge. The optimizer typically uses a cost model to estimate the resources required for each option, then selects a plan with low estimated cost according to the DBMS's objective.

Cost-based optimization is the foundation of many relational database management systems. However, the cost in an execution plan is a model-based estimate, not a promise of actual runtime in milliseconds. Selection quality depends on data statistics, row count estimates, assumptions about CPU, I/O, memory, concurrency, and how the DBMS constructs plans. Understanding both how the model works and its limitations helps developers read execution plans properly, diagnose slow queries, and choose verifiable adjustments.

This material belongs to the **Query Optimizer** chapter of the DATABASE_PERFORMANCE module. The module trains a performance tuning approach grounded in workload measurement, execution plans, statistics, and data access mechanisms. Therefore, reading cost estimates should be paired with runtime metrics, statistics, and workload characteristics before changing SQL, indexes, or configuration.

## 1. What Is Cost-Based Query Optimization?

A SQL statement describes the desired result, but usually does not prescribe the exact way the database must fetch the data. For example, to find a customer's orders, the DBMS can:

- Scan the entire table and filter by `customer_id`.
- Use an index on `customer_id` to find matching rows.
- Use a composite index if the query also filters by status or sorts by time.
- Read data from one table first, then join with another table.
- Change the join order to reduce intermediate data volume.

Each option differs in read volume, number of comparisons, intermediate memory, sorting cost, and ability to leverage resources. The query optimizer generates or explores a set of valid alternatives, estimates their costs, and selects a plan based on the cost model and DBMS constraints.

Generalized workflow:

1. Parse syntax and check SQL semantics.
2. Rewrite the query using equivalent transformations supported by the DBMS.
3. Generate data access paths and join execution orders.
4. Estimate row counts, intermediate data sizes, and operator costs.
5. Combine operator costs into the overall plan cost.
6. Choose the plan with the best estimated cost within the search space.

The final plan may include table scans, index scans, nested loop joins, hash joins, merge joins, sorts, aggregates, filters, or DBMS-specific operators. Not every possible plan is explored: the optimizer typically uses pruning rules, search time limits, or dedicated search strategies to prevent a combinatorial explosion of plans.

## 2. What Does the Cost Model Estimate?

The cost model is the set of rules and weights that the optimizer uses to estimate the resources of an operator or plan. Depending on the DBMS, the model may consider:

- **I/O:** number of pages or data blocks to read/write, probability of data residing in cache, and storage access cost.
- **CPU:** number of comparisons, expression evaluations, predicate checks, per-row processing, and building data structures.
- **Memory:** memory space for sorts, hash tables, aggregates, and intermediate data.
- **Data transfer:** cost of moving data across nodes, processes, or machines in distributed systems.
- **Operator startup:** cost of opening resources, initializing structures, and starting processing.
- **Parallelism:** cost of dividing work, synchronization, data exchange, and merging results.

A conceptual representation of plan cost can be written as:

\[
C_{\text{plan}} \approx C_{\text{I/O}} + C_{\text{CPU}}
+ C_{\text{memory}} + C_{\text{network}} + C_{\text{startup}}
\]

This is a conceptual description, not a standard formula used by every DBMS. Many systems convert components into internal cost units with their own weights; some components are only approximated or not modeled directly.

### Cost Is Not Execution Time

Cost values are usually relative or internal units of the DBMS. A cost of 100 does not mean the query runs in 100 ms; nor does a cost of 200 necessarily run twice as long as a cost of 100. Cost is most useful for comparing execution alternatives for the same query on the same DBMS, with the same configuration and statistical context.

Do not directly compare costs between two different DBMSs, between two versions with different cost models, or between two machines with vastly different hardware configurations. Even within the same system, changing configuration parameters, statistics, or cache state can change both costs and chosen plans.

### Startup Cost and Total Cost

Some DBMSs distinguish startup cost from total cost for completing an operator. Startup cost is the work required before an operator can return its first row; total cost is the estimate to process all input and produce the complete output.

This distinction matters for queries with `LIMIT`, pagination, or applications that consume only part of the result. A plan with low startup cost can return initial rows faster even if its total cost is higher. If the application needs the entire result, total cost and overall throughput may matter more.

Example:

| Plan | Illustrative startup cost | Illustrative total cost | Characteristics |
| --- | ---: | ---: | --- |
| A | 5 | 900 | Can return first rows early, high total work |
| B | 80 | 500 | Needs more upfront preparation, lower total work |

If the query fetches only the first few rows, plan A may be preferred depending on how the optimizer evaluates the row goal. If the full result must be read, plan B may be more advantageous. The numbers above only illustrate the distinction between the two cost types, not real values from any specific DBMS.

## 3. Row Count Estimation Is the Foundation of the Cost Model

To estimate operator cost, the optimizer needs to predict how many rows flow through each step. This is cardinality estimation. If row counts are misestimated, the cost model can misjudge the entire plan.

Example query:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

The optimizer must estimate how many rows satisfy both conditions. This estimate may rely on:

- Total number of rows in the table.
- Number of distinct values (NDV) for each column.
- Histograms or value distribution statistics.
- NULL fraction.
- Multi-column correlation statistics if supported by the DBMS.
- Index statistics and data distribution characteristics.

Suppose the table has 10 million orders. If `customer_id` has millions of distinct values, querying one customer might match only a handful of rows. Yet if one large customer accounts for a very high share of orders, assuming a uniform distribution leads to an underestimate. Similarly, status `PAID` may make up most of the data while `CANCELLED` accounts for a small fraction.

### Cardinality Errors Propagate Through the Plan

An estimation error at one operator can affect downstream operators. If the optimizer predicts a filter returns 10 rows when it actually returns 500,000 rows, subsequent join or sort plans may be chosen under overly optimistic assumptions. As a result:

1. A nested loop is chosen because the optimizer thinks the outer input is tiny.
2. At runtime, the outer input is much larger than estimated.
3. The query performs huge numbers of lookups against the inner table.
4. Execution time spikes and heavy I/O may occur.

Therefore, when reading an execution plan, compare estimated rows against actual rows at each operator if the tool provides them. A large discrepancy is usually a signal to check statistics, data distribution, column correlations, or parameter values.

## 4. Data Statistics and Model Assumptions

Statistics provide summary information about data so the optimizer can estimate row counts and costs. Statistics are usually collected automatically or updated by DBMS commands, though storage format and level of detail vary.

Common types of information include:

- Estimated row count in a table or partition.
- Number of distinct values in a column.
- Value frequencies or histograms.
- NULL fraction.
- Average row width.
- Index statistics and key distribution.
- Correlation between physical order and logical data values.
- Extended statistics on multi-column correlations, if supported by the DBMS.

### Stale or Missing Statistics

When data changes substantially while statistics have not been updated, the optimizer may rely on an outdated picture. For instance, a table initially had 90% of orders in `PENDING` status, and after a batch job that share dropped to 5%. Stale histograms can cause the optimizer to misestimate returned row counts.

When encountering an unexpected plan, check when statistics were last updated, estimated rows, actual rows, and data churn. Update statistics using the DBMS's appropriate mechanism and re-examine the plan. Do not arbitrarily refresh or drop all statistics on a system serving live production traffic.

### Independence Assumption Between Columns

Some simple estimation models assume filter predicates are independent. If the conditions are `country = 'VN'` and `currency = 'VND'`, those two columns can be strongly correlated. Multiplying individual probabilities as if they were independent can distort the estimated row count.

For example, if each condition individually has a 10% probability, an independence model estimates a combined probability of 1%. Yet if nearly every record in Vietnam uses VND, the actual combined probability may be close to 10%. That error affects index selection, join order, and join algorithm choice.

Some DBMSs offer multi-column statistics or extended statistics to capture correlations. When there is a clear gap between estimated and actual rows, check whether suitable statistics can be used while weighing update frequency and collection cost.

### Data Skew

Data values can be unevenly distributed. A few customers have millions of transactions, while most have only a few. Some statuses or region codes appear very frequently, while others are rare.

Averages or distinct value counts do not always describe the tail of a distribution. Histograms, most-common values, or frequency statistics can help the model recognize popular values. Even so, histograms still have limits on bucket counts, sampling methods, and representing multi-dimensional correlations.

## 5. How the Cost Model Chooses Data Access Paths

For a single table, the optimizer may consider a sequential scan, an index scan, or other access variants. The choice depends on how many rows need to be read, predicate selectivity, I/O cost, and the likelihood of leveraging data already in memory.

### Sequential Scan and Index Scan

A sequential scan reads table pages one after another. If the query needs most of the rows or the table is small, a sequential scan can be cheaper than traversing an index and reading scattered data pages.

An index scan is suitable when a filter selects few rows and the index can quickly locate the data. However, if the query returns a large fraction of the table, repeated data page lookups can drive up random I/O. In that case, a sequential scan may have lower cost.

Example:

~~~sql
SELECT order_id, total_amount
FROM orders
WHERE status = 'CANCELLED';
~~~

If `CANCELLED` represents only 0.1% of the table, an index on `status` can help. If `CANCELLED` represents 80% of the table, a sequential scan may be the sensible choice. You cannot conclude an index is always faster merely because the `WHERE` clause references an indexed column.

### Ordering and Pagination Conditions

A suitable index can supply data in the required order, reducing or eliminating a sort operation. However, if the index column order does not match the filter predicates or `ORDER BY` order, the optimizer may still have to sort.

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC
LIMIT 50;
~~~

An index with `customer_id` as the leading column and `created_at` in a compatible order can help access and return the first rows faster. The benefit must be confirmed with the plan and actual measurements. For deep pagination with a large `OFFSET`, the DBMS may still have to skip many rows; keyset pagination can reduce work in some workloads while preserving pagination semantics.

## 6. How the Cost Model Chooses JOIN Algorithms

Table joins are where cardinality errors can have major impact. Common algorithms include nested loop join, hash join, and merge join. Each algorithm fits different conditions.

| Algorithm | How it works | Typically suitable when |
| --- | --- | --- |
| Nested loop join | For each row from the outer input, looks up matching rows in the inner input | Outer input is small and inner input has an efficient lookup path |
| Hash join | Builds a hash table from one input and probes it with rows from the other input | Joining on equality predicates and one input is small enough to build a hash structure |
| Merge join | Reads two inputs already sorted on the join key and matches corresponding rows | Both inputs have a suitable order or sorting cost is reasonable |

No single `JOIN` algorithm is always best. Nested loop can be very fast with only a few rows and a suitable index; if the outer input is large, repeated lookups can surge. Hash join can be efficient for large datasets but requires memory; if the hash table exceeds its budget, the DBMS may partition or spill intermediate data to storage. Merge join can save work when data is already sorted, but sorting two large inputs can consume CPU, memory, and I/O.

### JOIN Order

With multiple tables, join order affects intermediate data size. The optimizer generally tries to apply filters early and join datasets of manageable sizes, though a good choice depends on accurate row count estimates.

Example:

~~~sql
SELECT c.customer_name, o.order_id, p.payment_status
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
JOIN payments p ON p.order_id = o.order_id
WHERE c.region = 'NORTH'
  AND o.created_at >= DATE '2026-01-01';
~~~

The optimizer may start from customers in the `NORTH` region, from orders in the date range, or pick another order based on statistics and access paths. If the `NORTH` region is very rare, filtering customers first can shrink the intermediate dataset. If the date range contains very few orders, starting from `orders` may be more efficient.

Do not rewrite table order in SQL assuming that syntactic order always dictates execution order. Many DBMSs can freely reorder joins. Read the execution plan to see the actual plan.

## 7. Key Limitations of the Cost Model

The cost model does not perfectly simulate every runtime state. The model must be simple and fast enough to evaluate many plans, so it always carries assumptions and estimation errors.

### Statistics and Cardinality Errors

If statistics are stale, sampling is unrepresentative, or correlation and skew information is missing, cardinality estimation will be wrong. When row counts are misestimated, downstream costs are also wrong. This is a common reason why a plan rated well by the optimizer runs slowly in practice.

### Differences Across Parameters

The same query fingerprint can receive parameter values with vastly different selectivities. A plan suited to a customer with few orders may be unsuitable for a customer with millions of orders. Each DBMS's parameter sniffing, bind peeking, plan cache, or generic plan behavior affects how plans are generated and reused.

When suspecting parameter sensitivity, compare actual row counts, latency, and plans across safe parameter groups. Do not store sensitive values solely for analysis. You can use selectivity buckets, value ranges, or anonymized samples.

### Cache and Actual I/O

Cost models often have to assume a cache hit ratio or use configured I/O cost factors. Actual cache state changes with workload and time of day. A plan with many page reads may run fast when data is in memory yet slowly when reading from storage. Conversely, random I/O estimates may not accurately reflect modern storage device characteristics.

### Concurrent Load and Contention

A cost model usually estimates a query's work under a fixed system state, and cannot always predict lock waits, latch contention, CPU scheduler queues, connection pools, or I/O queues caused by other sessions. A low-cost query can still be slow if it must wait on another transaction holding locks or if the system is saturated.

### Memory and Disk Spills

Sort or hash operations may require more memory than anticipated. When memory grants or work memory are insufficient, the DBMS may spill intermediate data to disk. The cost model may estimate this cost inaccurately if row width, row count, or concurrency differs from assumptions. Check spill warnings, temp I/O, and memory grants in the execution plan or corresponding monitoring tools.

### Functions, Expressions, and Custom Logic

User-defined functions, external functions, complex expressions, or opaque logic can be hard to estimate. The optimizer may fall back on default assumptions for row counts or CPU cost, leading to misjudgments. A predicate applying a function to a column can also inhibit ordinary index usage, depending on the DBMS and index type.

### Parallelism and Distributed Systems

Parallel execution can cut wall-clock time by splitting work, but it also introduces worker startup, data exchange, and synchronization overhead. If the actual worker count differs from expectations or one branch suffers skew, parallel efficiency can be low. In distributed systems, network data transfer and data placement across nodes can dominate runtime, while the estimation model may not fully reflect network latency or inter-node skew.

### Bounded Search Space

The optimizer does not always examine every possible plan. For complex queries, the number of join orders and operator choices grows rapidly. To bound planning time, the DBMS uses heuristics, pruning, search limits, or specialized optimization strategies. A plan is selected because it is the best among those considered, not necessarily the global optimum.

## 8. Reading Execution Plans to Verify Estimates

An execution plan shows how the DBMS intends to execute or has executed a query. Operator names and formatting differ by platform, but common items to inspect include:

- Scan type and access path: sequential/table scan, index scan, index seek, or equivalent variants.
- `JOIN` order and algorithms.
- Estimated rows versus actual rows.
- Startup and total costs if displayed.
- Operator execution count (`loops` or `executions`).
- Pages read, buffer hits, CPU, elapsed time, and waits if provided by the tool.
- Sorts, hashes, aggregates, spools, or temporary data.
- Warnings for spills, memory grants, implicit conversions, or unexpected access paths.

### Hypothetical Plan Example

Suppose a plan shows a filter operator with 100 estimated rows and 80 actual rows. A small difference like this may be harmless. If actual rows are 200,000, the discrepancy is huge and can make downstream `JOIN` choices inappropriate.

| Operator | Estimated rows | Actual rows | Notes |
| --- | ---: | ---: | --- |
| Filter orders | 100 | 200,000 | Large cardinality discrepancy |
| Nested loop | 100 | 200,000 | May trigger many more lookups than expected |
| Lookup payments | 1 per outer row | 1 per outer row | Total lookups scale with outer input |

These numbers are illustrative only. In practice, read both execution counts and rows per execution; an operator may return few rows per loop yet run hundreds of thousands of times.

Some DBMSs provide runtime plan analysis modes such as `EXPLAIN ANALYZE` or equivalent tools. These commands can actually execute the query and generate load; for DML statements, depending on the DBMS and usage, they can modify data. Read the platform documentation, use a test environment or a rollbackable transaction when appropriate, and avoid running heavy analytical queries indiscriminately on production.

## 9. How to Troubleshoot When Cost Estimates Diverge from Reality

When a query has a low cost yet runs slowly, or a plan picks an unusual operator, investigate systematically.

### Step 1: Confirm Scope and Measurements

Make sure you are comparing the same kind of time: elapsed time, CPU time, wait time, or cumulative time across executions. Check workload, parameters, client count, cache state, and time window. A query with high elapsed time but low CPU typically warrants investigating waits or I/O.

### Step 2: Compare Estimated and Actual Row Counts

Find the first operator with a large discrepancy. Early errors in the plan usually propagate into downstream `JOIN`, sort, and aggregate steps. Check table/column statistics, histograms, row counts, and data skew.

### Step 3: Inspect Access Paths and Indexes

Determine whether the query is scanning many pages, using the right index, whether predicates are sargable, and whether implicit conversions or expressions prevent index seeks. Evaluate selectivity, index column order, and impact on write workloads.

### Step 4: Inspect JOIN Algorithms and Intermediate Data

If a nested loop iterates too many times, inspect input size and inner table lookup efficiency. If a hash join spills, inspect memory, hash size, and temp I/O. If a merge join must sort a large input, check whether an index can provide the required order.

### Step 5: Inspect Waits and Resources

Cross-check CPU, memory, I/O, lock waits, latch waits, network, and concurrency levels. Low cost does not rule out waiting on resources outside the modeled work.

### Step 6: Change One Factor and Re-Measure

You may update statistics, adjust an index, rewrite SQL, change pagination strategy, or shorten transaction duration. Record the hypothesis, old/new plans, and before/after metrics. Do not change multiple factors at once if the goal is to isolate root cause.

## 10. Role of Hints and Cost Model Configuration

Some DBMSs provide optimizer hints or parameters to influence plan selection. They can be helpful when you have clearly established that the model is misestimating and have evidence that another plan is more stable. However, hints can lock the system into a strategy that stops fitting when data, parameters, or versions change.

Before using a hint:

- Verify statistics are up to date and representative.
- Compare estimated rows against actual rows.
- Evaluate creating an index or rewriting SQL so the model naturally recognizes the better access path.
- Measure across multiple parameter groups and related workloads.
- Document the rationale, scope, version, and conditions for revisiting the hint.
- Prepare a way to remove the hint or revert the configuration.

Do not tune cost model parameters just to force a specific query onto a desired plan. Global cost weights can affect many queries across the entire system. Change them only with representative workload data, an understanding of broad impact, and a verification/rollback procedure.

## 11. Practical Example: Why Does a Low-Cost Plan Run Slowly?

An API fetching order history runs a query joining `orders` with `payments`. When inspecting the execution plan, the team sees the optimizer chose a nested loop join with a low estimated cost. However, actual latency spikes sharply during peak hours.

### Initial Observations

The team records:

- Query fingerprint and customer parameter groups.
- Execution count, p50/p95/p99, and total time.
- Execution plan, estimated/actual rows, and lookup counts.
- Statistics on `orders.customer_id`, `orders.status`, and `payments.order_id`.
- CPU, logical reads, physical reads, lock waits, and concurrency level.

The plan estimates the outer input of the nested loop at only 20 rows. When measured with a large customer, actual rows reach 150,000. Each row triggers a lookup into `payments`, causing lookup counts to skyrocket. This indicates the cost model relied on a cardinality estimate unrepresentative of that parameter value.

### Root Cause Investigation

The team inspects histograms and statistics and notices `customer_id` distribution is heavily skewed. A few customers have vastly more orders than the rest. A shared plan or a plan reused across different parameter values is poorly suited to the large-customer group.

The team also checks the index on the join key `payments.order_id`, rows read, and lookup cost. If statistics or indexes are missing, those must be addressed before concluding the `JOIN` algorithm is the sole cause.

### Testing Alternatives and Confirming

The team tests updating appropriate statistics and evaluates candidate plans in an environment with representative data. For parameter groups with many orders, a hash join or another plan may reduce repeated lookups; the specific choice must be grounded in cost, memory, spills, and runtime metrics.

After each change, the team compares:

- Estimated and actual row counts.
- `JOIN` algorithm and execution counts per operator.
- p95/p99, total time, and throughput.
- CPU, memory, I/O, temp spills, and lock waits.
- Returned order and payment results.

If a plan is faster for large customers yet significantly slower for small-customer groups, evaluate across the entire workload or separate handling paths when there is a clear business reason. A plan cannot be chosen based on a single parameter sample.

## 12. Optimization Workflow Based on the Cost Model

A repeatable workflow consists of:

1. **Collect workload:** identify fingerprint, frequency, representative parameters, latency, and load level.
2. **Capture baseline:** save the plan, cost estimate, estimated rows, runtime metrics, and statistics state.
3. **Locate discrepancies:** identify the first operator whose cardinality estimate diverges sharply from actual rows or whose cost is disproportionate to actual runtime.
4. **Check assumptions:** inspect histograms, data skew, column correlations, cache, memory, I/O, and concurrency.
5. **Propose an adjustment:** update statistics, tune indexes, rewrite the query, or adjust workload structure if needed.
6. **Re-measure:** run the same scenario with the same parameter groups, cache state, and load level; save the new plan and actual metrics.
7. **Assess broad impact:** check other queries, write cost, storage capacity, errors, and stability.
8. **Monitor and revert:** keep changes only with sustained evidence; prepare a rollback path if plans or workloads degrade.

Every conclusion should cite concrete evidence. For example: "updating statistics brought the filter estimate closer to actual rows, the nested loop no longer iterated excessively, and p95 for the large-parameter group dropped under the same load." This phrasing can be verified directly via execution plans and metrics.

## 13. Common Misconceptions

- **Low cost means a fast query:** cost is a relative estimate, not execution time.
- **Indexes are always better than table scans:** sequential scans can be cheaper when most data is needed or the table is small.
- **The optimizer always picks the absolute best plan:** it picks within its search space and under its current model and assumptions.
- **One fingerprint has only one behavior:** parameter values and data distribution can produce vastly different latencies.
- **Estimation errors only affect the first operator:** bad cardinality can propagate through `JOIN`, sort, aggregate, and later steps.
- **Cost accounts for all wait types:** locks, scheduler delays, network, cache, and runtime contention may not be fully modeled.
- **Hints are the default fix:** hints can mask statistics issues and cause poor plans when workloads shift.
- **Costs across DBMSs can be compared:** each platform has its own units, weights, and estimation formulas.

## 14. Key Principles to Remember

- The cost model helps the optimizer compare execution options by estimating resources, not by predicting exact runtime in all situations.
- Cardinality estimation is a critical input; compare estimated rows against actual rows whenever possible.
- Stale statistics, data skew, column correlations, and parameter sensitivity can cause the optimizer to select an unsuitable plan.
- Scans, index access, and `JOIN` algorithms each have their own effective regimes; no single choice is always best.
- Distinguish startup cost from total cost, especially for queries with `LIMIT` or partial result consumption.
- Read execution plans alongside runtime metrics, waits, CPU, memory, I/O, and cache state.
- Use hints or adjust cost parameters cautiously, based on representative workloads and with a rollback plan.
- Verify every change under identical load conditions and parameter groups while checking result correctness.

Cost-based optimization enables the query optimizer to choose execution strategies on a quantitative basis rather than simple rules. When you understand how the cost model estimates work and recognize which assumptions can fail, you can read plans more accurately, pinpoint sources of discrepancy, and improve performance through measured changes.
