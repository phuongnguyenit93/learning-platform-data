# Partial Combining Before Data Exchange

In a distributed dataflow graph, data often must traverse the network to reach the worker owning the same key or group. If every record is sent individually, transmission, serialization, deserialization, and reducer processing costs can far exceed the actual computation. An important optimization is **combining records sharing the same key right where they are processed**, then sending only partial results over the network.

This technique is commonly called local aggregation, map-side aggregation, or a combiner. Instead of sending thousands of individual transactions for the same store, a worker can compute the local sum and count of transactions, then send a single **(sum, count)** pair for that store. The destination worker merges those partial results to produce the final output.

Local combining can sharply reduce exchanged data, but it is safe only when the aggregation can be decomposed and merged according to proper algebraic rules. This lesson belongs to the **Graph Optimization** chapter of the DATAFLOW_PROGRAMMING module, focusing on combiner placement in the graph, associativity/commutativity conditions, mergeable aggregation state, memory bounds, skew handling, and a Java 17 example.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why data should be combined on workers before a network shuffle.
2. Distinguish batching, compression, deduplication, and partial aggregation.
3. Design a graph with a local combiner before an exchange and final aggregation after the exchange.
4. Determine whether an aggregation has suitable associativity, commutativity, and identity properties.
5. Represent averages with `(sum, count)` pairs and other aggregates with partial states.
6. Identify computations that cannot be merged arbitrarily, such as ordered string concatenation, exact medians, or order-dependent state transitions.
7. Estimate benefits from input record count, local key count, and partial state size.
8. Bound local aggregation memory via flushing, spilling, and bounded state.
9. Handle hot keys, high cardinality, windows, retries, and duplicates.
10. Write a Java 17 example performing local aggregation followed by merging partial results.

## 2. Why Combine Before Data Exchange?

Suppose three workers read sales records and must compute total revenue per store. The same store can appear thousands of times on each worker.

If individual records are sent over the network, the reducer receives every transaction before summing. With local combining, each worker sends only one partial aggregate per store appearing on that worker.

~~~mermaid
flowchart LR
    subgraph W1["Worker 1"]
        A1["Order records"] --> C1["Local combine"]
        C1 --> P1["Partial by store"]
    end
    subgraph W2["Worker 2"]
        A2["Order records"] --> C2["Local combine"]
        C2 --> P2["Partial by store"]
    end
    subgraph W3["Worker 3"]
        A3["Order records"] --> C3["Local combine"]
        C3 --> P3["Partial by store"]
    end
    P1 --> X["Network exchange<br/>partition by store"]
    P2 --> X
    P3 --> X
    X --> R["Final aggregate"]
    R --> O["Result"]
~~~

For example, store S-01 has 10,000 transactions:
- Worker 1 holds 4,000 transactions.
- Worker 2 holds 3,500 transactions.
- Worker 3 holds 2,500 transactions.

There is no need to send 10,000 transactions when the goal is only sum and count. Each worker can send one partial state; the reducer merges the three partial states to obtain the final total.

### 2.1. Costs Reduced

Local combining can reduce:

- Records transmitted across the network exchange.
- Bytes serialized and deserialized.
- Update operations performed by the reducer.
- Messages, requests, or batches sent.
- Pressure on networks, queues, and downstream operators.

Local combining consumes CPU and memory at the source worker. The optimization pays off only when combining costs less than transmitting and processing individual records.

### 2.2. Batching Is Not Aggregation

| Technique | What changes? | Example |
| --- | --- | --- |
| **Batching** | Packs multiple records into one send | Sending 500 records in one request |
| **Compression** | Shrinks byte representation of data | Compressing payload with gzip |
| **Deduplication** | Drops duplicate records by identity | Discarding events with an already-seen `eventId` |
| **Partial aggregation** | Replaces multiple records in a group with aggregate state | 500 transactions become one `(sum, count)` pair |

Batching still transmits every logical record. Compression only alters byte encoding. Deduplication removes duplicate data per rules. Partial aggregation summarizes multiple records into a mergeable state.

## 3. Combiner Placement in a Dataflow Graph

A typical graph for distributed aggregation includes these steps:

1. Read records from sources.
2. Map records into key/value pairs to aggregate.
3. Filter or project required fields.
4. Combine locally by key.
5. Partition and shuffle partial states by key.
6. Merge partial states at the target worker.
7. Emit final results to the sink.

~~~mermaid
flowchart TD
    S["Source partitions"] --> M["Map / extract key and value"]
    M --> F["Filter and projection"]
    F --> L["Local combiner"]
    L --> P["Partition by key"]
    P --> N["Network shuffle"]
    N --> G["Global merge / reduce"]
    G --> O["Sink"]
~~~

The combiner is typically placed after determining the aggregation key and values, yet before expensive data exchange. A source worker combines only the records it holds. Partial states for the same key from different workers must still route to the same reducer or state owner for the final merge.

### 3.1. Aggregation Keys Must Be Fully Specified

If computing revenue by **(storeId, day)**, the combiner must include both components in the key. Grouping solely by `storeId` across multiple days loses the business boundary.

In windowed streaming, keys typically include:

**(groupKey, windowStart, windowEnd)**

Do not merge partial states from two different windows if the sink requires separate per-window results. For session windows, when sessions merge or extend, the runtime must update state identity and lifecycle according to session semantics.

### 3.2. Do Not Push Combiners Past Boundaries That Change Meaning

A combiner may precede an exchange only if upstream operators have already produced the exact set of records and keys to aggregate.

Examples:
- A per-transaction filter must run before summing if invalid transactions must be excluded.
- Projection can drop unneeded fields before combining to shrink payload.
- A filter on total revenue must run after aggregation, since no total exists yet beforehand.
- Side effects required per record cannot be replaced by one execution on a partial aggregate.

Graph optimization must preserve semantics, not just shrink node or record counts.

## 4. Algebraic Conditions for Safe Combining

A distributed aggregate typically represents partial states with a merge operation. To split data into groups, compute separately, and merge, the merge operation needs suitable properties.

### 4.1. Associativity

Merge is associative if:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

This lets the system group data differently and parenthesize merges in any tree structure while yielding the same result under the operation's semantics.

Non-overflowing integer addition is associative. Floating-point addition can vary slightly due to rounding, so it is not strictly associative on hardware.

### 4.2. Commutativity

Merge is commutative if:

\[
a \oplus b = b \oplus a
\]

When partial states can arrive in any order, commutativity ensures the result does not depend on arrival order. For non-commutative merges, the system must preserve required metadata and input order.

### 4.3. Identity Element

An element `e` is an identity if:

\[
a \oplus e = e \oplus a = a
\]

Examples:
- Sum: identity is 0.
- Count: identity is 0.
- Min over a properly bounded domain: identity is the maximum allowed value.
- Max: identity is the minimum allowed value.

Together, these three properties form a monoid—a useful algebraic structure for building aggregates that split, combine, and handle empty groups cleanly.

### 4.4. Idempotency Is a Separate Property

A merge operation is idempotent if:

\[
a \oplus a = a
\]

Set union has this property; addition does not. Partial aggregation does not automatically protect against duplicates. If the same partial sum is delivered twice, the reducer will add it twice.

Therefore:
- Associativity allows regrouping.
- Commutativity allows reordering.
- Identity handles empty groups.
- Idempotency makes repeated merging of the same state leave results unchanged.

Do not confuse these four properties.

## 5. Aggregates Supporting Partial Combining

| Aggregate | Partial state | Merge | Notes |
| --- | --- | --- | --- |
| Sum | sum | Add two sums | Watch overflow and floating-point rounding |
| Count | count | Add two counts | Use sufficiently wide integers |
| Min | minimum | Take min | Needs a proper identity |
| Max | maximum | Take max | Needs a proper identity |
| Average | `(sum, count)` | Add sums and counts | Never average partial averages directly |
| Variance | `(count, mean, M2)` | Merge partial statistics | Use numerically stable formulas |
| Exact distinct | Set of values | Union two sets | Can become memory-heavy |
| Approximate distinct | Mergeable sketch | Merge sketches | Accepts defined error bounds |
| Top-K | K local candidates | Merge candidates and take K | Needs consistent ordering and tie-breakers |
| Histogram | Array of buckets/counts | Sum corresponding buckets | Workers must share bucket boundaries |

### 5.1. Average Must Retain Sum and Count

Suppose worker A sees values 10 and 20; worker B sees 100.

- Average A = 15.
- Average B = 100.
- Mean of the two averages is 57.5.
- Actual average of all three values is 43.33.

You cannot take an unweighted mean of partial averages when group sizes differ.

The correct partial state is **(sum, count)**:

\[
average = \frac{\sum partialSum}{\sum partialCount}
\]

### 5.2. Variance Can Merge Without Keeping Every Record

To compute variance, a partial state can store:
- `n`: sample count.
- `mean`: sample mean.
- `M2`: sum of squared deviations from the mean.

When merging two groups A and B:

\[
n = n_A + n_B
\]

\[
\delta = mean_B - mean_A
\]

\[
mean = mean_A + \delta \frac{n_B}{n}
\]

\[
M2 = M2_A + M2_B + \delta^2 \frac{n_A n_B}{n}
\]

Sample variance is then `M2 / (n - 1)` when `n > 1`. This enables distributed statistics without shipping every sample to a single reducer.

### 5.3. Exact Distinct and Approximate Distinct

Exact distinct can maintain a local set and union sets. This is exact, yet when unique value counts are large, partial state can approach the size of the raw dataset.

Sketches such as HyperLogLog store a compact structure to estimate unique counts and support merging. In exchange, results are approximate; error bounds and precision must be understood.

## 6. Computations That Cannot Be Merged Arbitrarily

Not every computation can replace multiple records with a single summary value.

| Computation | Issue | Handling approach |
| --- | --- | --- |
| Exact median | Median of partial medians is not the global median | Retain needed data or use a quantile sketch |
| Ordered string concatenation | Merge is non-commutative if order is lost | Keep sequence/range and concatenate in order |
| First/last event | Authoritative ordering must be known | Retain timestamp/sequence alongside payload |
| Top-K without stable tie-breaker | Results vary with arrival order | Define a total order and tie-breaker |
| Conditional state transitions | Output depends on prior state | Keep per-key order or model transitions explicitly |
| Per-record side effects | Combining skips per-record effects | Execute side effects separately; aggregate only suitable parts |

For example, you cannot replace 100 payment requests with one summed payment request when each transaction requires independent validation, auditing, and possible rejection.

### 6.1. Top-K Can Use Local Candidates

If the goal is global top-K under a deterministic ordering, each worker only needs to send its local top-K. An item in the global top-K cannot fall outside the local top-K of its partition, because otherwise at least K items in that partition already outrank it.

The reducer merges all local candidates and extracts the final top-K. Define a stable tie-breaker, such as **(score DESC, itemId ASC)**, so results are reproducible on ties.

## 7. Two-Stage Example: Aggregating Revenue by Store

Suppose data is split into two partitions:

| Partition | Store | Amount |
| --- | --- | ---: |
| P1 | S-01 | 10 |
| P1 | S-01 | 20 |
| P1 | S-02 | 8 |
| P2 | S-01 | 30 |
| P2 | S-02 | 12 |
| P2 | S-02 | 10 |

If records are sent individually over the network, the reducer receives six records. With local combining by store:
- P1 sends S-01 → (30, 2) and S-02 → (8, 1).
- P2 sends S-01 → (30, 1) and S-02 → (22, 2).

The reducer only merges four partial states:

| Store | Partial sum | Partial count | Final sum | Final count | Average |
| --- | ---: | ---: | ---: | ---: | ---: |
| S-01 | 30 + 30 | 2 + 1 | 60 | 3 | 20 |
| S-02 | 8 + 22 | 1 + 2 | 30 | 3 | 10 |

Logical records shuffled drop from 6 to 4 in this tiny example. With millions of transactions and dozens of keys per worker, the reduction can be dramatic.

~~~mermaid
flowchart TD
    P1["P1: S-01 10,20; S-02 8"] --> C1["Combine: S-01 (30,2)<br/>S-02 (8,1)"]
    P2["P2: S-01 30; S-02 12,10"] --> C2["Combine: S-01 (30,1)<br/>S-02 (22,2)"]
    C1 --> R["Merge partial states by store"]
    C2 --> R
    R --> O["S-01: (60,3)<br/>S-02: (30,3)"]
~~~

## 8. Java 17: Local Combine and Final Merge

The following example computes sum, count, and average per store. Each partition builds local partial states. The final stage merges partial states sharing the same key.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class PartialAggregation {
    record Order(String storeId, BigDecimal amount) {}

    record Partial(BigDecimal sum, long count) {
        Partial merge(Partial other) {
            return new Partial(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }

        BigDecimal average() {
            if (count == 0) {
                throw new IllegalStateException("Empty aggregate");
            }
            return sum.divide(
                BigDecimal.valueOf(count),
                2,
                RoundingMode.HALF_UP
            );
        }
    }

    static Map<String, Partial> aggregateLocally(List<Order> partition) {
        Map<String, Partial> partials = new TreeMap<>();

        for (Order order : partition) {
            Partial one = new Partial(order.amount(), 1);
            partials.merge(order.storeId(), one, Partial::merge);
        }

        return new TreeMap<>(partials);
    }

    static Map<String, Partial> mergePartials(
            List<Map<String, Partial>> workerResults) {
        Map<String, Partial> totals = new TreeMap<>();

        for (Map<String, Partial> worker : workerResults) {
            worker.forEach((storeId, partial) ->
                totals.merge(storeId, partial, Partial::merge)
            );
        }

        return new TreeMap<>(totals);
    }

    public static void main(String[] args) {
        List<Order> partition1 = List.of(
            new Order("S-01", new BigDecimal("10.00")),
            new Order("S-01", new BigDecimal("20.00")),
            new Order("S-02", new BigDecimal("8.00"))
        );

        List<Order> partition2 = List.of(
            new Order("S-01", new BigDecimal("30.00")),
            new Order("S-02", new BigDecimal("12.00")),
            new Order("S-02", new BigDecimal("10.00"))
        );

        List<Map<String, Partial>> localResults = new ArrayList<>();
        localResults.add(aggregateLocally(partition1));
        localResults.add(aggregateLocally(partition2));

        Map<String, Partial> finalResults =
            mergePartials(localResults);

        finalResults.forEach((storeId, result) ->
            System.out.println(
                storeId
                    + " sum=" + result.sum()
                    + " count=" + result.count()
                    + " average=" + result.average()
            )
        );
    }
}
~~~

Result:

~~~text
S-01 sum=60.00 count=3 average=20.00
S-02 sum=30.00 count=3 average=10.00
~~~

This example illustrates the two stages in memory. In a real distributed system, `localResults` are serialized and sent across an exchange to the reducer owning each key; the reducer merges partial states under the same rules.

### 8.1. Why Can `Partial` Be Merged?

- `sum` merges via addition.
- `count` merges via addition.
- `average` is computed only after all sums and counts are combined.
- `Math.addExact` detects count overflow rather than silently wrapping.
- `BigDecimal` avoids binary floating-point error for monetary amounts, with explicit scale/rounding.

`BigDecimal` addition with an appropriate scale is associative over exact decimal values. With floating-point numbers, results may drift slightly depending on merge order; choose an error policy or deterministic arithmetic if exact reproducibility is a business requirement.

## 9. Estimating the Benefit of Local Aggregation

Let:
- `N`: total input records across all workers.
- `K_i`: distinct keys appearing at worker `i`.
- `P`: total partial records sent after local combining.
- `P = Σ K_i` if each worker emits one partial per key.

Record reduction ratio:

\[
reduction = 1 - \frac{P}{N}
\]

For example, `N = 1,000,000` and `P = 20,000`:

\[
reduction = 1 - \frac{20.000}{1.000.000} = 98\%
\]

This is logical record reduction, not necessarily proportional byte reduction. A partial state can be larger than a single input record; keys and metadata also carry serialization overhead.

### 9.1. When Is Efficiency High?

- Each worker sees many repeated records for the same key.
- Local key count is much smaller than record count.
- Partial state is smaller than the combined payload of raw records.
- Merge cost is low.
- Network exchange is the bottleneck.

### 9.2. When Is Benefit Low?

- Key cardinality approaches record count.
- Each key appears only once per worker.
- Partial state is very large, such as an exact distinct set.
- Worker CPU is already saturated by hash maps or merging.
- Transmitted payload is smaller than accumulator maintenance overhead.

Do not measure record count alone. Measure bytes before/after combining, CPU, peak state memory, spills, network throughput, and completion time.

## 10. High Cardinality and Memory Bounds

A local combiner usually needs a `key → accumulator` map. With tens of millions of distinct keys, the map can exceed worker memory.

Control mechanisms:

- Cap active key count.
- Cap total accumulator bytes.
- Flush partial states when thresholds are reached.
- Spill partial states to disk.
- Split by batch or window.
- Use sketches/approximations if business rules allow.
- Keep only fields needed for aggregation, dropping unneeded payloads.

### 10.1. Threshold-Based Flushing

A worker can flush when:
- Key count reaches a threshold.
- Total state bytes reach a threshold.
- Buffer age exceeds a limit.
- A checkpoint starts.
- A window closes or state retention expires.

After flushing, the worker can clear emitted accumulators and start a fresh batch. The reducer keeps merging partial states across multiple flushes.

### 10.2. Never Mix Deltas and Snapshots

If a worker sends partial **deltas**, each message represents the increment since the previous flush. The reducer adds each delta once by event identity/epoch.

If a worker sends **cumulative snapshots**, a new message carries the running total since partition start. The reducer must replace the old snapshot by version, not add the new snapshot to the old one.

For example, a worker sends snapshot `sum=100` then snapshot `sum=150`:
- Adding both yields 250, which is wrong.
- Upserting the newer snapshot version keeps 150, which is right.
- With deltas, the worker sends `100` then delta `50`; the reducer sums them to 150.

Define explicitly whether messages are deltas or snapshots before designing retries and sinks.

## 11. Hot Keys and Data Skew

Local aggregation reduces records per key, yet does not split a hot key on its own. After shuffling, all partial states for that key still arrive at the same reducer.

For instance, one major store accounts for 70% of transactions. The reducer owning that store still processes far more partials than other reducers.

### 11.1. Salting and Two-Tier Aggregation

One way to mitigate hot keys is adding a temporary salt to the key in the first tier:

- Tier 1: `(storeId, salt)` splits one hot key across multiple groups.
- Tier 2: drops the salt and merges partials by `storeId`.

~~~mermaid
flowchart LR
    I["Events for hot key"] --> S["Add salt"]
    S --> A["First-stage aggregate<br/>store + salt"]
    A --> X["Shuffle by salted key"]
    X --> B["Second-stage aggregate<br/>store"]
    B --> O["Final result"]
~~~

Salting works for mergeable aggregates like sum, count, min/max, and mergeable sketches. It adds an extra exchange and merge pass, so use it only when skew is large enough to justify the cost.

For non-commutative state transitions or strict per-key ordering, you cannot salt and parallelize arbitrarily without breaking business order.

## 12. Local Aggregation in Streaming and Windows

In stream processing, a local combiner can retain accumulators briefly and emit partial states periodically. Because streams are unbounded, state must have explicit lifecycles and bounds.

### 12.1. Aggregating by Key and Window

When counting transactions per minute per store, the state key is:

**(storeId, windowStart, windowEnd)**

Each worker combines only events belonging to the same key and window. Partial states go to the key/window owner to merge.

Do not merge events from two windows into one accumulator if outputs must be separated by time. For event-time windows, late events can produce corrections to partial or final aggregates; maintain versions and allowed lateness.

### 12.2. Periodic Flushes Do Not Equal Final Results

A worker may flush partials every 5 seconds to reduce memory and latency. Those partials are intermediate results. Windows finalize only when runtime watermarks/triggers and cleanup policies allow.

If a sink receives multiple updates for the same window, use upsert by `(key, window)` or idempotent deltas. If each flush inserts a new row without downstream awareness of update semantics, results will be double-counted.

### 12.3. Backpressure When the Reducer Is Slow

If the reducer cannot consume partials fast enough:
- Bound pending partials.
- Throttle flush rate.
- Spill partials to durable storage.
- Throttle sources if possible.
- Scale reducers or increase partitions if semantics allow.

Do not hold unbounded flushed accumulators in queues merely to avoid data loss. Combine backpressure, checkpoints, and durable buffering.

## 13. Failures, Retries, and Exactly-Once Semantics

Partial aggregation shrinks data volume, yet does not solve duplicates or recovery by itself.

Failure scenarios:
- A worker sends a partial, misses the ACK, and resends.
- The reducer merges a partial, yet the checkpoint has not committed.
- A worker restarts and replays input from an old offset.
- A newer snapshot arrives before an older snapshot.
- Two workers emit partials for the same partition after a rebalance.

Mechanisms to consider:
- Stable event IDs or partial IDs.
- Partition IDs, epochs, and sequences.
- Checkpointing local accumulator state.
- Transactions or idempotent upserts at the sink.
- Version guards to discard stale snapshots.
- Fencing to stop an old worker from writing after losing ownership.

### 13.1. Deltas Need Deduplication

With delta sums, receiving the same delta twice adds it twice. Deduplicate by `partialId` or transaction ID, keeping dedup state retention at least as long as the replay window.

### 13.2. Snapshots Need Version Guards

With cumulative snapshots, the reducer applies only snapshots with newer versions. Late older snapshots must never overwrite newer snapshots. If each partition maintains its own sequence, versions must be compared within the corresponding partition/aggregate scope.

## 14. Optimizing the Graph While Preserving Semantics

A graph optimizer can push combining closer to the source to reduce exchanged data. However, the rewrite is valid only if results match the original graph.

Checks to verify:

1. Are grouping keys identical before and after the rewrite?
2. Did all required records pass filters in the right order?
3. Does partial state retain enough information for the final operator to compute the result?
4. Is the merge associative and appropriately ordered?
5. Were per-record side effects or audits skipped?
6. Are windows, event time, and late-data policies preserved?
7. Can retries or replays apply partials multiple times?

### 14.1. Pushing Down Past Filters and Projections

Per-record attribute filters must usually run before aggregation. Summing first and filtering individual transactions afterward leaves insufficient information to exclude invalid transactions.

Filters on aggregate outputs—such as keeping stores with total revenue over 1 million—must run after the final aggregate is computed or after a step proven to carry sufficient information.

Projections can be pushed before the combiner as long as keys and accumulator fields are kept. Dropping unneeded fields saves both memory and network bandwidth.

### 14.2. Aggregate State Must Retain Enough Information

If downstream needs an average, sending only a partial average is insufficient; `(sum, count)` must be kept. If downstream needs variance, partial state needs `n`, `mean`, `M2`, or an equivalent structure.

An optimizer must never replace aggregate state with a final display value if that value cannot be merged accurately.

## 15. Testing Combiner Correctness

A strong testing approach compares:
- Direct aggregation over the entire input.
- Splitting input across multiple partitions, combining locally, then merging at the end.

Both results must match under the chosen semantics.

### 15.1. Properties to Test

| Property | How to test |
| --- | --- |
| Associativity | Merge `(a ⊕ b)` with `c` vs. `a` with `(b ⊕ c)` |
| Commutativity | Merge `a` with `b` vs. `b` with `a`, if required |
| Identity | Merging with empty state leaves result unchanged |
| Partition invariance | Splitting input in arbitrary ways produces the same result |
| Retry behavior | Replaying partials per contract does not corrupt results |
| Bounded memory | Increasing key counts keeps state within thresholds or spills |
| Window isolation | Partial states from two windows never mix |
| Overflow/precision | Count overflow and floating-point drift follow policy |

Not every aggregate needs commutativity if the runtime preserves order. When exchanges can reorder messages, merges must be commutative or carry enough metadata to restore order.

### 15.2. Property-Based Testing

Generate random record lists, split them into random numbers of partitions, compute local aggregates, and merge them in random orders. Compare against direct computation.

For floating-point numbers, compare within a tolerance or use compensated/deterministic summation. For currency, use decimal types and consistent rounding policies.

## 16. Common Design Mistakes

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Final totals too low or too high | Partials lost or duplicated | Checkpoints, partial IDs, dedup, and transactions |
| Wrong average | Averaging local averages | Merge `(sum, count)` before dividing |
| Results change with merge order | Non-commutative merge or float rounding | Preserve order or choose deterministic aggregates |
| Worker memory grows continuously | Local map retains too many keys | Bounded state, flushing, and spilling |
| Shuffle remains huge | Cardinality nearly equals record count | Measure reduction ratio; consider skipping combine |
| One reducer stays overloaded | Hot key concentrates on one partition | Salting and two-tier aggregation if allowed |
| Windows mix | Missing window boundaries in key | Include `windowStart`/`windowEnd` in aggregate key |
| Retries double totals | Deltas applied repeatedly | Deduplicate partial IDs or use transactions |
| Stale snapshot overwrites newer result | Missing version guard | Upsert by epoch/sequence |
| Lost side effects | Combining records before per-record effect | Execute side effects before combiner |
| Wrong median | Merging local medians as global median | Keep required data or use appropriate sketches |
| Non-reproducible Top-K | Missing stable tie-breaker | Define a total ordering |

## 17. Practice Exercise

An e-commerce platform needs order counts and revenue by `(category, hour)` from 4 data partitions. Each partition has 1 million orders; only about 200 categories appear in each partition.

Requirements:

1. Draw the graph from sources through local combiners, network exchange, to final reducer.
2. Estimate the maximum number of partial records if every partition contains all 200 categories for each hour processed.
3. Design partial state to compute count, sum, and average.
4. Explain why local averages cannot be merged by simple averaging.
5. If exact distinct customers must be computed per category/hour, pick a partial state representation and assess memory.
6. If one category accounts for 80% of orders, propose how to mitigate hot-key skew.
7. If the local buffer reaches its threshold before a window ends, describe delta flushing and merging.
8. If a worker resends the same partial after a timeout, what mechanism prevents revenue from being added twice?
9. State the conditions for an optimizer to push a filter before the combiner.
10. Write Java 17 code performing local aggregation and final merging by category.

### Reference Solutions

- Graph: `source → map key/value → filter/project → local aggregate → partition/shuffle → final merge → sink`.
- With 4 partitions and 200 categories in an hour, at most 800 partial records per hour if each partition emits one partial per key.
- Minimum partial state for count/sum/average is `(sum, count)`; compute average only after the final merge.
- Exact distinct can keep a local set and union sets, though state may grow large; sketches cut memory with bounded error.
- Hot keys can use first-tier salting and second-tier merging by `(category, hour)` if the aggregate has a safe merge.
- Deltas require partial IDs/epochs and dedup; snapshots require version guards/upserts.
- Per-order filters must run before aggregation; filters on total revenue must run after aggregation.
- Test by comparing direct calculation against partitioned combining and merging.

## 18. Key Takeaways

- Local aggregation replaces many records sharing a key with one partial state prior to network exchange.
- Combiners reduce transmitted records and bytes when local key count is much smaller than record count.
- Batching packs records; compression shrinks bytes; dedup removes duplicates; aggregation summarizes multiple records.
- Merging requires associativity; requires commutativity if order can vary; identity handles empty groups.
- Idempotency is a distinct property; sum is not idempotent, so duplicates still require dedup or transactions.
- Average must keep `(sum, count)`; variance needs mergeable statistical state; distinct and percentiles may warrant sketches.
- Local aggregation requires bounded memory, flush/spill, and explicit policies for deltas vs. snapshots.
- Hot keys can still bottleneck reducers; salting works only when aggregates merge safely.
- Windows, versions, event identities, and checkpoints must be preserved across combining, retries, and recovery.
- Optimizers may push combiners past operators only when key, filter, ordering, and side-effect semantics stay intact.

When optimizing a distributed graph, determine **what state can summarize data at source workers, whether merges preserve results across all groupings, how buffers are bounded, and how partial states are retried and committed**. Proper combiner placement reduces data exchange while preserving computation meaning.
