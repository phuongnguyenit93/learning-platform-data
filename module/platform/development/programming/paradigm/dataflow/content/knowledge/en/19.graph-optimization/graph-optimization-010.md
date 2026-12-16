# Optimizing by Statistics, Selectivity, and Key Distribution

## 1. Why Are Statistics Needed Before Optimizing a Graph?

In **Dataflow Programming**, a graph represents operators and dependencies between them. The exact same business result can be produced by many different graph layouts. A pipeline can filter data before joining, join first and filter afterward, or repartition data before aggregating. Such graphs may yield equivalent outputs yet differ dramatically in CPU, memory, network traffic, and latency.

Graph optimization must answer three questions:

- **How much data flows across each edge?** This is cardinality and selectivity.
- **How is the data distributed?** This is key cardinality, skew, and heavy hitters.
- **Where do the costs lie?** This is profiling, operator cost, and exchange cost.

Without statistics, it is easy to optimize by guesswork: scaling workers on a non-bottleneck operator, broadcasting an oversized table, or pushing a filter to a source unable to evaluate the predicate. Statistics turn optimization decisions into testable hypotheses.

```mermaid
flowchart LR
    S["Source"] --> F["Filter"]
    F --> J["Join"]
    J --> A["Aggregate"]
    A --> O["Sink"]
    ST["Statistics<br/>count, size, keys, selectivity"] -.-> F
    ST -.-> J
    ST -.-> A
```

A good optimizer uses statistics to estimate the graph, yet still measures actuals after execution. Bad estimates can pick the wrong join order, partitioning strategy, or parallelism.

## 2. Cardinality, Selectivity, and Key Distribution

These three concepts are related yet cannot substitute for one another.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Cardinality** | Number of records or distinct values, depending on context. | 1 million records; 20,000 distinct customers. |
| **Selectivity** | Fraction of records satisfying a predicate or ratio of output to input. | Filter keeps 5% of records, selectivity = 0.05. |
| **Key distribution** | How records spread across keys. | 90% of records belong to the top 10 keys. |

In this document, distinguish:

- **Row cardinality:** number of records in a stream or table.
- **Distinct count (NDV):** number of distinct key values.
- **Predicate selectivity:** fraction of records passing a filter.
- **Join selectivity:** fraction of input record pairs forming valid join matches.
- **Frequency distribution:** frequency of each key or key group.

A stream of 1 million records with 1 million distinct keys distributes very differently from a stream of 1 million records with only 10 keys. With identical record counts, the second stream can create hot partitions if partitioned by key.

## 3. Filter Selectivity

Given an input of `N` records and a predicate with selectivity `s`:

\[
N_{out}\approx N_{in}\times s
\]

Example:

- Input has 2,000,000 records.
- Filter `status = 'ACTIVE'` retains roughly 8%.
- Estimated output: 160,000 records.

Low-selectivity filters sharply reduce data processed downstream. If a predicate can run early without changing semantics, pushing the filter closer to the source generally saves CPU, memory, and network bandwidth.

### 3.1. Selectivity Is Not Always Constant

Selectivity can vary by:

- Time of day or seasonality.
- Tenant or customer segment.
- Schema version and business logic.
- Query time range.
- Anomalous events or major campaigns.

For example, `country = 'VN'` may retain 60% of records on one day yet only 10% in another historical window. The optimizer must know the scope represented by its statistics.

### 3.2. Single Predicates vs. Combined Predicates

Suppose:

- `status = 'ACTIVE'` has selectivity 0.2.
- `region = 'SOUTH'` has selectivity 0.3.

If both conditions are independent, estimated combined selectivity is:

\[
s_{combined}\approx 0,2\times0,3=0,06
\]

Yet if `status` and `region` are correlated, reality can differ far from 6%. For instance, if all records in the South region are active, combined selectivity does not equal the product of individual selectivities.

Independence is a common simplifying assumption in cost-based optimizers. It helps when data is scarce, yet must be treated as an estimate rather than ground truth.

## 4. Which Statistics Are Useful for a Dataflow?

You do not need to collect everything. Start with statistics that directly inform optimization decisions.

| Statistic | Purpose | Where used |
| --- | --- | --- |
| Record count | Estimate cardinality. | Filter, join, aggregate. |
| Byte size / average row size | Estimate memory and network. | Shuffle, broadcast, buffers. |
| Distinct key count (NDV) | Estimate group count and partition occupancy. | GroupBy, keyed state, join. |
| Min/max | Identify value ranges and pruning eligibility. | Source scan, range filters. |
| Null fraction | Estimate predicate/join behavior. | Filters, join keys. |
| Histogram | Describe frequencies per bucket. | Range predicates, skew. |
| Top-K / heavy hitters | Detect popular keys. | Hot partitions, salting. |
| Per-partition records/bytes | Measure actual skew. | Rebalancing, rescaling. |
| Processing time / CPU time | Measure operator cost. | Scheduling, parallelism. |
| Queue depth / wait time | Detect backpressure. | Exchanges, async boundaries. |

### 4.1. Source Statistics

Sources can supply record counts, byte sizes, partition counts, min/max timestamps, and key metadata. For columnar files, row-group metadata or per-column statistics can skip regions failing predicates.

### 4.2. Runtime Statistics

The runtime can measure actual records passing each operator, processing times, queue depths, output/input ratios, state bytes, and retry counts. These reflect current workloads and help when data shifts over time.

### 4.3. Estimated vs. Observed Statistics

Pre-run estimates help the optimizer select an initial plan. Runtime metrics reveal whether the plan performs as expected. Combine both:

1. Fetch metadata/statistics from sources.
2. Estimate cardinalities and selectivities.
3. Choose a plan.
4. Measure actual records, bytes, and timings.
5. Compare estimates against actuals.
6. Refresh statistics or trigger adaptive optimization for unexecuted graph portions.

## 5. Quality, Freshness, and Scope of Statistics

Wrong or stale statistics can produce plans worse than using no statistics at all.

A statistics set should record:

- Collection timestamp.
- Data scope (full dataset, partition, or time range).
- Observed record and byte counts.
- Sampling method and sample rate.
- Schema/key version.
- Confidence or error bounds.
- Unobserved partitions.

### 5.1. Stale Statistics

Suppose the optimizer previously observed `status = 'ACTIVE'` at selectivity 0.1. After a data import, 80% of records are active. The optimizer still estimates output at 10% and may choose an inappropriate join order or broadcast strategy.

Refresh statistics:

- On a schedule.
- When record changes cross a threshold.
- When key distributions shift sharply.
- After backfills or schema migrations.
- When estimate/actual error remains persistently high.

### 5.2. Global Statistics Can Hide Skew

Global statistics may show uniform key distribution while one partition or tenant suffers severe skew. Retain at least some per-partition, per-tenant-group, or top-key statistics when workloads require it.

### 5.3. Sampling

Sampling avoids scanning entire datasets, yet small samples can miss rare keys or heavy hitters. On skewed data, simple random samples may fail to represent small partitions or low-volume tenants.

Use stratified sampling by partition/tenant or top-K estimation algorithms. Record the sampling method whenever stats drive plan decisions.

### 5.4. Measuring Error Between Estimates and Actuals

After an operator runs, compare predicted cardinality with actual record counts. A simple metric is Q-error:

\[
Q=\max\left(\frac{actual}{estimate},\frac{estimate}{actual}\right)
\]

A Q-error of 1 means the estimate matches actuals; larger Q-errors indicate larger relative error. When estimate or actual is 0, define special handling (such as an epsilon floor or categorizing zero-estimate/zero-actual) instead of dividing by zero.

Track Q-error by operator, predicate, and time window. Repeated high errors on the same key/predicate type signal a need to refresh stats, add histograms/multi-column stats, or fix independence assumptions.

## 6. Pushing Filters Down Early (Predicate Pushdown)

If a filter references only fields available at the source and does not depend on prior operator outputs, push the predicate to the source to reduce data read and transmitted across the graph.

Initial graph:

```mermaid
flowchart LR
    S["Read all records"] --> D["Decode"]
    D --> F["Filter status=ACTIVE"]
    F --> A["Aggregate"]
```

After pushdown:

```mermaid
flowchart LR
    S["Read matching rows only"] --> D["Decode selected rows"]
    D --> A["Aggregate"]
```

Benefits:

- Fewer records to deserialize.
- Fewer bytes over the network.
- Less state and CPU downstream.
- Can leverage indexes, partition pruning, or columnar scans.

### 6.1. Conditions for Correct Pushdown

Not every predicate can be pushed down arbitrarily. Ensure:

- The source can evaluate the predicate with equivalent semantics.
- Data types, timezones, collations, and null semantics match.
- The predicate does not depend on outputs of skipped operators.
- Moving the predicate does not change observable ordering or side effects.
- For stateful/window operators, the filter does not drop events required to maintain semantics.

For instance, pushing `status = 'ACTIVE'` into a SQL source is usually sound. Pushing a filter past a stateful operator without considering state-transition events can corrupt results.

### 6.2. Projection Pushdown

If downstream only needs `customerId`, `amount`, and `eventTime`, the source can read only those three columns instead of the entire payload. This is projection pushdown. It reduces I/O and bytes, especially on columnar files or wide rows.

## 7. Reordering Filters and Transforms

Two independent filters can be swapped if they have no side effects and share equivalent semantics. If filter A keeps 10% and filter B keeps 50%, running A first reduces records inspected by B.

Example:

```text
Input: 1,000,000 records
Filter A selectivity = 0.10
Filter B selectivity = 0.50

A then B:
  A sees 1,000,000 -> 100,000
  B sees   100,000 ->  50,000

B then A:
  B sees 1,000,000 -> 500,000
  A sees   500,000 ->  50,000
```

Final outputs match if both predicates are side-effect-free and order-independent. Yet total predicate evaluations differ markedly.

### 7.1. Expensive Predicates vs. Cheap Predicates

A cheap predicate might inspect an integer field. An expensive predicate might run complex regexes, parse large JSON payloads, or perform lookups. The optimizer must weigh both selectivity and cost:

\[
cost(filter)\approx N_{in}\times cost_{per\_record}
\]

Cheap, highly selective predicates should usually run early. An expensive predicate that eliminates nearly everything may still pay off before a far costlier downstream step. Decisions must compare total cost rather than sorting solely by selectivity.

### 7.2. Do Not Reorder Across Side Effects Arbitrarily

If an operator sends notifications, writes audit logs, increments counters, or modifies external state, reordering can change observable behavior. Optimizers may reorder operators only under explicit purity/determinism and equivalence rules.

## 8. Estimating Post-Join Cardinality

Joins are often where cardinality spikes. For sets A and B, an equi-join on key can be estimated under uniform and independence assumptions:

\[
|A\bowtie B|\approx \frac{|A|\times|B|}{\max(NDV_A,NDV_B)}
\]

This is only an approximation. It breaks down when:

- Keys are skewed.
- Both sides have different key domains.
- Keys correlate with filters.
- Nulls receive special treatment.
- A key has heavy duplication.
- Join predicates involve ranges or complex conditions.

### 8.1. Example

Suppose:

- A has 1,000,000 records and 100,000 distinct customers.
- B has 200,000 records and 100,000 distinct customers.

Simple estimate:

\[
\frac{1.000.000\times200.000}{100.000}=2.000.000
\]

The optimizer may predict around 2 million pairs. Yet if one customer appears 100,000 times in A and 50,000 times in B, that single key alone produces 5 billion pairs. Global NDV statistics miss this risk; histograms or heavy-hitter statistics are needed.

### 8.2. Filtering Before Joining

If a filter on A shrinks A from 1 million to 100,000 records without dropping needed keys, the join input shrinks. This usually reduces shuffling and join work. Still, verify that the predicate can push/reorder safely and that post-filter statistics remain representative.

## 9. Choosing Join Order

With multiple streams/tables, join order can dramatically change intermediate cardinality. Example:

```text
A: 10,000,000 rows
B:    100,000 rows
C:      5,000 rows

Join graph:
  A JOIN B JOIN C
```

If joining A and B produces 50 million intermediate pairs before joining C, the pipeline must process and possibly shuffle a huge intermediate. If `B JOIN C` yields 2,000 records before joining A, the intermediate can be tiny.

You cannot blindly pick the smallest input first. Join order depends on:

- Predicates and shared keys between pairs.
- Estimated cardinality after each join.
- Filter selectivities.
- Byte sizes and schemas.
- Key distributions and skew.
- Shuffle and materialization costs.
- Join types and outer/semi/anti semantics.

### 9.1. Greedy Join Ordering

A simple optimizer picks the join pair with lowest estimated output/cost at each step and continues. This is fast yet can miss the global optimum because early local choices constrain later steps.

### 9.2. Dynamic Programming

For a moderate number of inputs, the optimizer can record the best plan for each relation subset and combine subsets. Combinations grow rapidly with input count; systems typically bound the search space or fall back to heuristics on large graphs.

### 9.3. Preserving Join Semantics

Inner joins allow more reordering transformations than outer joins. For a left outer join, swapping sides or reordering can alter unmatched records. Semi/anti joins and temporal joins also have specific semantics. Optimizers must prove rewrites valid before applying them.

## 10. Key Distribution and Data Skew

After selecting a partition key, data is typically hashed across P partitions. If keys distribute nearly uniformly, load stays fairly balanced. If a few keys account for most records, partitions owning those keys become hot partitions.

Common metrics:

\[
skew_{max/avg}=\frac{\max_i(load_i)}{avg_i(load_i)}
\]

\[
skew_{cv}=\frac{\sigma(load)}{\mu(load)}
\]

where `load` may be record counts, bytes, CPU time, or state size. Pick the load dimension that actually needs balancing. Uniform record counts do not guarantee uniform CPU or bytes.

### 10.1. Skewed Distribution Example

```text
Partition 0: 800,000 records
Partition 1:  70,000 records
Partition 2:  70,000 records
Partition 3:  60,000 records

Total: 1,000,000 records
Average: 250,000 records
max/avg skew = 800,000 / 250,000 = 3.2
```

Partition 0 receives 3.2 times the average record load. If an operator maintains sequential per-key state, adding workers will not necessarily speed up that partition.

### 10.2. Heavy Hitters

A heavy hitter is a key appearing at very high frequency. Detect them via:

- Top-K frequency counts.
- Histograms across hash buckets.
- Count-Min Sketch for bounded-memory frequency estimation.
- Sampling and top tenant/key analysis.
- Per-partition metrics.

You do not need exact frequencies for every key. On large datasets, sketches identify hot keys cheaply, after which targeted sampling can inspect details.

## 11. Handling Hot Keys Without Breaking Semantics

A hot key cannot always be split across multiple workers. Check whether the computation is associative or requires sequential invariants/ordering.

| Technique | When suitable | Trade-offs |
| --- | --- | --- |
| Local pre-aggregation | Sum/count/min/max can merge. | Adds a merge step and partial state. |
| Key salting | Work splits across subkeys then reduces. | Final step must strip salt and fan in. |
| Adaptive skew join | Joins with heavy hitters on some keys. | May replicate the small side and raise network traffic. |
| Isolate hot keys | Few hot keys yet extremely heavy. | Adds routing branches and separate management. |
| Increase partitions | Many keys, hash buckets still coarse. | Cannot split a single key. |
| Shared atomic operations | Simple updates supported by storage. | Storage itself may become a hotspot. |

### 11.1. Salting for Aggregates

For count/sum:

```mermaid
flowchart LR
    E["Hot key events"] --> S["Add salt"]
    S --> P0["Partial aggregate 0"]
    S --> P1["Partial aggregate 1"]
    S --> P2["Partial aggregate 2"]
    P0 --> R["Final reduce"]
    P1 --> R
    P2 --> R
```

For example, `customer-7` splits into `customer-7#0` through `customer-7#7`. Each shard computes a partial sum, and the reducer sums partials into the final result. This is valid only when the aggregate is appropriately associative and commutative.

### 11.2. Salting for Joins

If a hot key appears frequently on both sides, salting independently loses matches. One approach replicates the small side of the hot key across the salt buckets of the large side, then joins on `(key, salt)`. This increases network traffic and requires output deduplication if replication creates duplicate pairs.

Never apply salting when business semantics require one sequential owner processing all events for a key, such as account balances or order state machines.

## 12. Choosing Join Strategies from Sizes and Statistics

Common strategies:

| Strategy | Idea | Suitable conditions | Risks |
| --- | --- | --- | --- |
| Hash join | Build hash table from one side, probe with the other. | One side small enough for memory. | Oversized build side causes spill/OOM. |
| Broadcast hash join | Broadcast small table to all workers, join locally. | Small, replicable dimension. | Network/state scales with parallelism. |
| Sort-merge join | Sort both sides by key and merge. | Large inputs already sorted or cheaply sortable. | Sorting and spilling consume heavy resources. |
| Shuffle hash join | Repartition both sides by key, then local hash join. | Co-partitioning needed and cannot broadcast. | Large shuffles, skew. |
| Nested-loop join | Scan the other side for each record on one side. | Tiny input or non-equi predicates. | Cost scales near product of cardinalities. |

### 12.1. Hash Join Build Side

Hash join typically builds a hash table from the smaller side and probes with the larger side. "Smaller" must evaluate byte size post-projection/filter, not just row count: 100,000 records with 2 KB payloads exceed 1 million 20-byte records.

### 12.2. Broadcast Threshold

Broadcast makes sense only if post-filter/projection byte size is small enough and each worker has memory to hold a replica. Total network volume is roughly:

\[
network_{broadcast}\approx size(build)\times(P-1)
\]

This simplifies topology and protocol overhead, yet highlights that network cost scales with partition count.

### 12.3. Shuffle Cost

Shuffles usually serialize, transmit over the network, and deserialize. Rough estimate:

\[
network_{shuffle}\approx bytes_{left}+bytes_{right}
\]

Actual cost can be higher due to replication, retries, compression, or skew. If data is already co-partitioned with identical key/mapping, the runtime can skip the shuffle.

## 13. Estimating Operator and Exchange Costs

A cost model need not be perfect to be useful, yet it must account for multiple resource dimensions:

\[
Cost(plan)=\alpha CPU+\beta Memory+\gamma Network+\delta DiskIO+\epsilon Latency
\]

Weights depend on workload goals. Batch pipelines may prioritize throughput and disk/network cost; interactive pipelines may prioritize p95/p99 latency.

| Component | Cost examples |
| --- | --- |
| Source scan | Bytes read, row groups, remote I/O. |
| Filter | Record count × predicate cost. |
| Map/transform | Record count × CPU/record. |
| Hash join | Build bytes, probe rows, hash lookup cost. |
| Sort | Record count, memory, and spill bytes. |
| Shuffle | Bytes serialized + network + deserialized. |
| Aggregate | Input rows, group count, state size. |
| Sink | Write rate, batch size, commit latency. |

### 13.1. Memory Pressure

Hash tables, sort buffers, window state, and pending join state compete for the same memory budget. A lower-CPU plan can still perform worse if large intermediates trigger spills or heavy garbage collection.

### 13.2. Latency and Queueing

A slow operator grows upstream queues. As queues near full, backpressure propagates backward through the graph. Distinguish CPU-bound operators from operators waiting on I/O or downstream. Increasing parallelism on a CPU-bound operator may fail to help a sink bottleneck.

## 14. Statistics for Aggregates and Group Cardinality

Output group count typically relates to key NDV:

\[
groups\le \min(N_{rows},NDV_{key})
\]

With 10 million records and only 100 keys, an aggregate keeps at most roughly 100 groups per state scope. With 9 million distinct keys, state and metadata grow far larger.

### 14.1. Composite Keys

Grouping by `(country, product)` does not necessarily have cardinality equal to the product of both columns' NDVs. If the fields correlate, actual pairs are fewer. Use multi-column statistics or samples for better estimates.

### 14.2. Nulls and Key Normalization

Nulls, empty strings, default values, and Unicode normalization affect distinct key counts. Two producers may treat `abc`, `ABC`, and `abc ` as the same entity or three distinct entities. Normalize before partitioning/grouping per business contract.

### 14.3. State Size Depends on More Than Group Count

Each group may retain accumulators, timers, window metadata, dedup IDs, and references. A million tiny groups can cost less than a thousand groups each retaining large event lists.

## 15. Adaptive Optimization at Runtime

Plan-time statistics can be wrong when workloads shift. Adaptive optimization uses runtime metrics to adjust unexecuted or safely modifiable graph portions.

Example:

1. Optimizer predicts a small dimension table and picks broadcast join.
2. After scanning, actual bytes exceed the threshold.
3. Runtime switches to a shuffle join or spill strategy before the join begins.

```mermaid
flowchart TB
    P["Initial plan from statistics"] --> X["Execute early stages"]
    X --> M["Collect actual rows / bytes / skew"]
    M --> D{"Estimate error or threshold exceeded?"}
    D -->|"No"| C["Continue plan"]
    D -->|"Yes"| A["Re-optimize remaining graph"]
    A --> C
```

### 15.1. Re-Optimizing Unexecuted Portions

An operator that already emitted outputs cannot arbitrarily change upstream plans without replay or rollback. Adaptive optimizers typically adjust unstarted stages, tune partition counts for upcoming stages, or revise strategies at materialization boundaries.

### 15.2. Hysteresis and Avoiding Oscillation

If plans flip repeatedly between two strategies as metrics oscillate around a threshold, throughput and latency suffer. Guard against this using:

- Separate thresholds for switching forward and switching back.
- Minimum cooldown intervals between switches.
- Minimum sample sizes.
- Confidence intervals.
- Caps on replanning attempts.

### 15.3. Not Every Change Is Safe

Changing parallelism or partition mappings on stateful operators may require checkpoints/rescaling. Switching join strategies can alter output ordering. Adaptive optimization must preserve semantics or explicitly declare allowed semantic changes.

## 16. Java 17 Example: Estimating Selectivity and Choosing Filter Order

The example below is not an optimizer framework. It illustrates using observed statistics to estimate record counts and compare costs of two filter orderings.

**Java 17+** code, save as `SelectivityPlanningDemo.java`:

```java
import java.util.List;
import java.util.Map;

public final class SelectivityPlanningDemo {
    record FilterStats(String name, double selectivity, double costPerRow) {
        FilterStats {
            if (selectivity < 0.0 || selectivity > 1.0
                    || costPerRow < 0.0) {
                throw new IllegalArgumentException("Invalid filter stats");
            }
        }
    }

    record PlanCost(
            List<String> order,
            double estimatedRowsAfterFirst,
            double estimatedRowsAfterSecond,
            double totalCost) {}

    static PlanCost estimate(
            long inputRows, FilterStats first, FilterStats second) {
        double afterFirst = inputRows * first.selectivity();
        double afterSecond = afterFirst * second.selectivity();

        double cost = inputRows * first.costPerRow()
                + afterFirst * second.costPerRow();

        return new PlanCost(
                List.of(first.name(), second.name()),
                afterFirst,
                afterSecond,
                cost);
    }

    public static void main(String[] args) {
        long inputRows = 1_000_000;
        FilterStats selectiveCheap =
                new FilterStats("status-filter", 0.10, 1.0);
        FilterStats broadExpensive =
                new FilterStats("json-regex-filter", 0.50, 8.0);

        PlanCost planA = estimate(
                inputRows, selectiveCheap, broadExpensive);
        PlanCost planB = estimate(
                inputRows, broadExpensive, selectiveCheap);

        System.out.println("A then B = " + planA);
        System.out.println("B then A = " + planB);

        Map<String, Double> observedPartitionRows = Map.of(
                "P0", 800_000.0,
                "P1", 70_000.0,
                "P2", 70_000.0,
                "P3", 60_000.0);
        double average = observedPartitionRows.values().stream()
                .mapToDouble(Double::doubleValue)
                .average()
                .orElse(0.0);
        double maximum = observedPartitionRows.values().stream()
                .mapToDouble(Double::doubleValue)
                .max()
                .orElse(0.0);

        System.out.println("max/avg skew = " + maximum / average);
    }
}
```

Under the example's assumptions:

```text
A then B:
  A processes 1,000,000 rows
  B processes   100,000 rows
  estimated cost = 1,800,000 units

B then A:
  B processes 1,000,000 rows
  A processes   500,000 rows
  estimated cost = 8,500,000 units

max/avg partition skew = 3.2
```

### 16.1. Model Limitations

- Assumes independent filters and constant selectivity.
- `costPerRow` is a relative unit, not measured milliseconds or CPU cycles.
- Ignores startup costs, vectorization, caching, branch prediction, I/O, and parallelism.
- Ignores predicate correlation; correlated predicates require different combined selectivity estimation.
- Does not mutate a live graph; merely illustrates cost estimation.

## 17. Profiling: Finding Actual Bottlenecks

Statistics estimate data volume; profiling reveals where the runtime actually spends time and resources.

Useful observation metrics:

| Metric | How to interpret |
| --- | --- |
| Input/output rows per operator | Spot weakly selective filters or fan-out explosions. |
| Bytes in/out | Spot heavy payloads and costly network shuffles. |
| CPU time per record | Identify compute-heavy operators. |
| Wall-clock duration | Includes waiting time. |
| Queue depth and age | Spot upstream backpressure. |
| State bytes/groups | Measure memory of keyed/window state. |
| Spill bytes | Spot plans exceeding memory budgets. |
| GC pause/allocation rate | Spot object churn or heap pressure. |
| Per-partition load | Spot skew and hot partitions. |
| Retry/failure count | Separate bottlenecks from dependency failures. |

### 17.1. CPU Time vs. Wall-Clock Time

An operator with high wall-clock duration yet low CPU time is likely waiting on network, disk, or downstream. Adding workers to that operator may increase in-flight requests without increasing throughput.

### 17.2. Throughput and Latency

Throughput is records processed per unit time. Latency is the time a record takes end-to-end or between operators. Large batches can raise throughput yet worsen latency because records wait for full batches.

Measure p50, p95, p99, and throughput together; average latency can hide severe tail latency caused by skew.

## 18. Common Optimization Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using stale statistics | Wrong cardinality/selectivity estimates. | Refresh on schedule and when workloads shift. |
| Multiplying selectivities of correlated predicates | Severely under- or overestimates output. | Multi-column stats or runtime sampling. |
| Measuring record counts alone | Ignores varying byte sizes and compute costs. | Track rows, bytes, CPU, and state. |
| Pushing down semantically inequivalent filters | Lost events or altered results. | Verify null, timezone, side-effect, and state semantics. |
| Choosing broadcast by row count | Wide-payload tables may overflow memory. | Use post-projection/filter byte sizes. |
| Ordering joins by smallest input alone | Intermediate results can explode. | Estimate output at each join step. |
| Ignoring heavy hitters | One partition bottlenecks the job. | Histograms, top-K, and skew-aware strategies. |
| Adding workers to fix a hot key | The key still routes to one owner. | Salting/partial aggregation when computation permits. |
| Optimizing CPU while ignoring network | Shuffles become the new bottleneck. | Multi-resource cost models. |
| Replanning too frequently | Graph oscillates and destabilizes. | Hysteresis, confidence bounds, and replan caps. |
| Reordering operators with side effects | Changes observable behavior. | Rewrite only operators with equivalent semantics. |

## 19. Statistics-Driven Graph Optimization Process

### Step 1 — Capture Baseline

Record throughput, p50/p95/p99 latency, CPU, memory, network, state size, queue depth, and errors. Use identical workloads and measurement intervals.

### Step 2 — Collect Statistics

Measure row counts, byte sizes, NDV, null fractions, histograms/top-K, selectivities, and per-partition distributions. Record timestamps and scopes.

### Step 3 — Map Cardinality Flow

For each edge, annotate expected and actual record/byte counts. Identify operators that filter heavily and operators that amplify fan-out or intermediates.

### Step 4 — Inspect Filters and Projections

Push predicates/projections to sources when semantics allow. Reorder cheap, selective filters ahead of expensive operators when transforms are equivalent.

### Step 5 — Estimate Joins and Aggregates

Estimate post-join cardinalities, group counts, and state sizes. Account for NDV, key correlations, and heavy hitters.

### Step 6 — Choose Exchange and Partitioning Strategies

Use key partitioning for keyed state/joins; round-robin for stateless work; broadcast for small dimensions. Account for bytes, skew, ordering, and rescaling.

### Step 7 — Compute Multi-Resource Costs

Compare CPU, memory, network, disk I/O, and latency. Avoid picking a plan just because one metric looks better.

### Step 8 — Apply Changes Incrementally

Change one major factor at a time to isolate causality. Log plans, configs, stats versions, and workloads.

### Step 9 — Re-Measure and Compare Estimates vs. Actuals

Check output semantics, record counts, duplicates/losses, state, throughput, and tail latency. When estimates diverge from actuals, update stats or cost models.

### Step 10 — Maintain Adaptive Policies

Set refresh thresholds, skew detection, broadcast limits, replan guards, and rollback plans. Optimizations must remain stable as workloads evolve.

## 20. Self-Assessment Exercises

**Exercise A — Selectivity.** Input has 500,000 records; filter retains 12%. Estimate output record count.

**Hint:** `500,000 × 0.12 = 60,000` records.

**Exercise B — Predicate order.** Filter A has selectivity 0.1 and cost 1 unit/record; filter B has selectivity 0.5 and cost 8 units/record. For 1 million records, which order has lower estimated cost if both predicates are independent?

**Hint:** A then B: `1,000,000 × 1 + 100,000 × 8 = 1.8` million units. B then A: `1,000,000 × 8 + 500,000 × 1 = 8.5` million units.

**Exercise C — Join cardinality.** A has 1 million rows, B has 100,000 rows, key NDV on both sides is 50,000. Estimate the equi-join under uniform/independent assumptions.

**Hint:** `(1,000,000 × 100,000) / 50,000 = 2,000,000` pairs. This is only an estimate and can be wildly wrong under key skew.

**Exercise D — Skew.** Four partitions have loads 800,000, 70,000, 70,000, and 60,000 records. Compute `max/avg` skew.

**Hint:** Total 1 million, average 250,000, `max/avg = 3.2`.

**Exercise E — Broadcast.** A post-filter/projection dimension is 20 MB across 12 workers. List factors to examine before broadcasting.

**Hint:** Network fan-out roughly `20 MB × 11` extra transmissions, replica memory per worker, update/version consistency, and slow workers.

**Exercise F — Hot key.** One key accounts for 75% of events in a sum aggregate. Can salting help? Under what condition?

**Hint:** Yes, if partial sums are combinable and the final reducer sums partials. Not applicable to state requiring sequential invariants or ordering.

**Exercise G — Stale statistics.** Selectivity measured last month was 5%, yet actual selectivity today is 70%. What are potential consequences and fixes?

**Hint:** The optimizer underestimates intermediates and picks wrong join/broadcast plans. Refresh stats, compare estimates vs. actuals, and use adaptive optimization.

**Exercise H — Filter pushdown.** Why cannot every filter be pushed past every stateful operator?

**Hint:** It can drop events needed by state/windows or alter side effects, ordering, and semantics; push down only when equivalence is proven.

## 21. Key Takeaways

**Graph optimization relies on three data pillars: cardinality, selectivity, and key distribution.** Cardinality tells how many records/groups exist; selectivity tells how much a filter retains; key distribution tells how load and state spread.

Use statistics to estimate edges and intermediates, push filters/projections early when semantics allow, choose joins/exchanges by byte sizes and skew, and measure actual CPU, memory, network, queues, and latency. Statistics must record scope and timestamps; when estimates diverge from actuals, refresh or apply adaptive optimization. Every rewrite must preserve graph semantics before it counts as a valid optimization.
