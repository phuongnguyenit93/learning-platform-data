# Data Distribution, Cardinality, and Key Skew

In a data processing pipeline, knowing how many records exist is not enough to predict processing cost. One million events might spread evenly across thousands of customers, or a single customer might generate more than half of all events. Two datasets of equal size can demand vastly different approaches to partitioning, grouping, joins, and state management.

This lesson belongs to the **Data Models** chapter of the **DATA_PROCESSING** module. These concepts guide designing normalization, filtering, transformation, grouping, join, and aggregation pipelines with Java Collections and the Stream API, while preparing for batch, streaming, distributed execution, state, time windows, backpressure, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data distribution**, **cardinality / distinct count**, and **key skew**.
2. Compute per-key frequencies, top-key share, distinct ratio, and imbalance ratios.
3. Explain why these characteristics govern `groupBy`, `join`, partitioning, state storage, and latency costs.
4. Use Java Collections and the Stream API to build frequency tables and inspect distributions before choosing algorithms.
5. Select appropriate mitigations and verify that business results remain unchanged.

## 2. Three Commonly Confused Concepts

Consider a set of purchase events, each carrying a `customerId`:

| Customer | Event count |
|---|---:|
| A | 6 |
| B | 3 |
| C | 2 |
| D | 1 |
| **Total** | **12** |

Notation:

- `N`: total valid records entering the analysis; here `N = 12`.
- `K`: set of distinct keys present in the data; here `K = {A, B, C, D}`.
- `D = |K|`: **cardinality**, the count of distinct keys; here `D = 4`.
- `n(k)`: number of records carrying key `k`; e.g. `n(A) = 6`.
- `p(k) = n(k) / N`: proportion (share) of key `k`; e.g. `p(A) = 50%`.

**Data distribution** describes how records are spread across key values. It can be represented by a frequency table `n(k)` or share distribution `p(k)`. A uniform distribution means keys appear at similar frequencies; a skewed distribution means a few keys dominate.

**Cardinality** is the number of **distinct** values of a field or composite key. Cardinality is not total record count: the 12 events above have only 4 distinct `customerId`s. For instance, `eventId` may be nearly unique per event, while `countryCode` has only a small set of values.

**Key skew** is severe imbalance in load across keys or partitions. Above, A accounts for half the dataset despite being one of four keys. A key like A is often called a **hot key** (heavy hitter). Skew must be evaluated on the **specific key used by a given operation**: data may be balanced by `eventId` yet heavily skewed by `customerId`.

| Characteristic | Question to answer | Example metric |
|---|---|---|
| Scale | How many records exist? | `N = 12` |
| Cardinality | How many distinct key values exist? | `D = 4` |
| Distribution | How many records belong to each key? | A: 50%; B: 25%; C: 16.7%; D: 8.3% |
| Key skew | Which key/partition receives excessive load? | A occurs at 2× the average frequency |

> **Note:** High cardinality does not imply uniform distribution; low cardinality likewise does not automatically reveal skew across keys. Inspect **both the number of keys and per-key frequencies**. Key distribution and actual worker load distribution can also differ due to per-record processing costs.

## 3. Metrics Worth Measuring

With `N > 0` and `D > 0`:

| Metric | Formula | Meaning |
|---|---|---|
| Cardinality | `D = COUNT(DISTINCT key)` | Number of groups/keys that can form |
| Distinct ratio | `D / N` | How close the key is to unique; does not measure skew directly |
| Mean frequency per present key | `N / D` | Baseline average per key |
| Top-1 key share | `max(n(k)) / N` | Fraction of data concentrated on one key |
| Top-k share | Sum of `n(k)` for top k keys divided by `N` | Concentration across the top keys |
| Key skew ratio | `max(n(k)) / (N / D)` | How many times heavier the largest key is than the mean |
| Partition skew ratio | `max(load(partition)) / avg(load(partition))` | Actual load imbalance across execution units |

For the 12-event example: `D/N = 4/12 ≈ 33.3%`; mean frequency `N/D = 3`; top-1 share is `6/12 = 50%`; key skew ratio is `6/3 = 2`.

Read these metrics together. For example, a dataset of 1,000,000 events has 901 distinct `customerId`s, where A has 550,000 events and the other 900 customers each have 500 events:

- `N = 1,000,000`, `D = 901`, distinct ratio is just `0.0901%`.
- A accounts for **55%** of all events.
- Mean frequency is around `1,110` events/key, while A has **550,000**: skew ratio nearly **496×**.

If partitioning by `customerId`, increasing partitions from 8 to 16 will not split A's 550,000 events: standard hashing still routes **the same key** to **the same partition**.

### Cardinality Depends on Key Definition and Observation Scope

- Counting `customerId` differs from counting `(customerId, productId)`. Adding fields to a key usually raises cardinality, and also changes group semantics and aggregation outputs.
- Counting across **an entire month** differs from counting in **each 5-minute window**. A customer may be frequent over a month without being hot in any individual window.
- `null`, blank strings, case differences, and whitespace can distort distinct counts unless normalized consistently. Decide whether missing values are dropped, grouped together, or routed to an error stream.
- Metrics must specify whether they are measured **before or after filtering, deduplication, and normalization**. Every one of these steps alters `N`, `D`, and skew.

## 4. Measuring Distribution with Java Collections and the Stream API

The Java 17+ snippet below normalizes keys, counts frequencies, and calculates cardinality, top-1 share, and skew ratio. Use `long` counters because real event volumes can exceed `int` limits.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class KeyDistributionDemo {
    static String normalizeKey(String raw) {
        if (raw == null || raw.isBlank()) {
            return "__MISSING__";
        }
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        // 6 A, 3 B, 2 C, 1 D after normalization.
        List<String> rawKeys = Arrays.asList(
                "a", " A ", "A", "a", "A", "A",
                "b", "B", "B", "C", "c", "D"
        );

        Map<String, Long> frequencies = new HashMap<>();
        for (String rawKey : rawKeys) {
            frequencies.merge(normalizeKey(rawKey), 1L, Long::sum);
        }

        long total = frequencies.values().stream()
                .mapToLong(Long::longValue)
                .sum();
        int distinct = frequencies.size();

        if (total == 0L) {
            System.out.println("No valid events.");
            return;
        }

        List<Map.Entry<String, Long>> ranked =
                new ArrayList<>(frequencies.entrySet());
        ranked.sort(
                Map.Entry.<String, Long>comparingByValue()
                        .reversed()
                        .thenComparing(Map.Entry::getKey)
        );

        long maxCount = ranked.get(0).getValue();
        double distinctRatio = 100.0 * distinct / total;
        double top1Share = 100.0 * maxCount / total;
        double skewRatio = (double) maxCount / ((double) total / distinct);

        System.out.printf(Locale.ROOT,
                "N=%d, D=%d, D/N=%.1f%%, top1=%.1f%%, max/mean=%.2f%n",
                total, distinct, distinctRatio, top1Share, skewRatio);

        ranked.forEach(entry -> System.out.printf(
                "%s: %d%n", entry.getKey(), entry.getValue()));
    }
}
```

Expected output:

```text
N=12, D=4, D/N=33.3%, top1=50.0%, max/mean=2.00
A: 6
B: 3
C: 2
D: 1
```

A more concise Stream API version is:

```java
// rawKeys is the List<String> from the previous example.
Map<String, Long> frequencies = rawKeys.stream()
        .map(KeyDistributionDemo::normalizeKey)
        .collect(java.util.stream.Collectors.groupingBy(
                java.util.function.Function.identity(),
                java.util.stream.Collectors.counting()
        ));
```

Both approaches use roughly `O(D)` auxiliary memory for distinct observed keys; the snippet already holds the input list in RAM. For huge streams, reading record-by-record and updating a map avoids materializing all `N` inputs in a `List`. If you only need **counts**, use `counting()`; `groupingBy(key, toList())` retains all elements in each bucket and consumes `O(N)` memory.

After counting, sorting all `D` groups to find top-k takes roughly `O(D log D)` time. With very high cardinality, use a bounded top-k structure rather than sorting every group. Neither `parallelStream()` nor `groupingByConcurrent()` cures a single hot key, and the **Java Stream API** used here is not equivalent to a continuous **stream processing** engine driven by event time.

### Inspect Partition Load, Not Just Key Load

Suppose we simulate 4 partitions using simple hashing:

```java
int partitionCount = 4;
Map<Integer, Long> partitionLoads = new HashMap<>();

frequencies.forEach((key, count) -> {
    int partition = Math.floorMod(key.hashCode(), partitionCount);
    partitionLoads.merge(partition, count, Long::sum);
});
```

A key always routes to one partition under this hash function, yet multiple distinct keys can **collide onto the same partition**. Hence both per-key skew and per-partition skew must be measured. This simulation illustrates the concept; production engines may use different hash functions, serializers, virtual partitions, and worker assignment strategies.

## 5. Why Distribution Shapes Pipeline Design

| Processing step | How cardinality/distribution affects it | Risk if ignored |
|---|---|---|
| Normalization and filtering | Alters key values, merges variants, or creates an "unknown" key | Misgrouped buckets; missing-value bucket turns into a hot key |
| `groupBy` / aggregation | Group count roughly `D`; group size depends on `n(k)` | Oversized maps/state or one group dominating execution time |
| Keyed `join` | Matched record count depends on key frequency on **both sides** | Hot keys cause multiplicative output blow-up, RAM/time spikes |
| Hash partition / shuffle | Same-key records converge onto the same partition | Unbalanced workers; one straggler task delays completion |
| Stateful streaming | Active keys and open windows govern state entry count | Unbounded state growth; large checkpoints; slow recovery |
| Distributed batch | Largest partition can dictate total job runtime | Other workers sit idle while one worker is overloaded |

### 5.1. Grouping and Aggregation

Counting events per customer can be done with `Map<String, Long>`: one counter per key. Under **high cardinality**, most cost comes from map entries and string/object/hash-table overhead. Under **low cardinality with heavy skew**, groups may be few, yet one group processes massive event volume.

For **associative** aggregations like counts or sums, you can compute partial aggregates locally and merge. However, operations such as "take earliest record by time" may require order preservation or explicit ordering rules before splitting groups.

### 5.2. Joins with Hot Keys

Suppose you join two tables on `productId`, and product X appears 1,000 times on the left and 700 times on the right. If both sides have duplicate keys under many-to-many equi-join semantics, X alone generates **1,000 × 700 = 700,000** output pairs.

Therefore, before joining, inspect **per-key frequencies on both inputs**, not merely cardinality or table size. If one side is a lookup table with exactly one row per key, the output and join strategy differ. A `broadcast join` is suitable only when the broadcast side genuinely fits in memory and matches the join semantics.

### 5.3. Data Partitioning and Hot Keys

Systems often compute `partition = hash(key) % num_partitions` to send same-key records to the same processor. This works well for keyed aggregations/joins, yet turns hot keys into bottlenecks. Even datasets with many keys can skew partitions when large keys collide on the same bucket.

Distinguish **record count** from **processing cost**: two partitions each receiving 100,000 records will still suffer load imbalance if one holds larger payloads or triggers costlier CPU work. In operations, also track bytes, CPU time, latency, queue depth, and throughput.

### 5.4. Streaming, Windows, and State

In continuous streams, key distributions shift over time: a suddenly viral product may run hot for 10 minutes and then cool down. Always measure within concrete observation windows, such as 1 minute, 5 minutes, or 1 hour.

If each `(key, window)` requires a counter, total state entries depend on the number of **currently active** key–window pairs, not solely historical distinct count. Define event time, watermarks, late-event policies, TTL, and state eviction points. Concentrating load onto one key can trigger **backpressure** even when total state memory has plenty of headroom.

## 6. Analysis Workflow Before Optimizing

```mermaid
flowchart LR
    A[Read data] --> B[Normalize and filter]
    B --> C[Measure N, D, and top-k]
    C --> D[Measure load per partition and window]
    D --> E{Where is the bottleneck?}
    E -->|Many keys| F[Reduce or bound state]
    E -->|Few hot keys| G[Controlled load splitting]
    E -->|Join blow-up| H[Verify join semantics and plan]
    F --> I[Reconcile results]
    G --> I
    H --> I
```

Follow this order:

1. **Choose the right key and scope:** `customerId`, `productId`, or composite key? Full batch or 5-minute window? Measured before or after filtering?
2. **Normalize keys:** fix types, case, whitespace, time zones, missing codes, and deduplication policies. A single shared placeholder for missing values can unintentionally create a hot key.
3. **Collect statistics:** gather `N`, `D`, top-1/top-10, `max/mean`, and frequency percentiles if available. Compare across time intervals, sources, and partitions.
4. **Inspect real runtime load:** records/bytes per partition, task durations, throughput, queue lag, state size, checkpoint latency, and worker resource usage.
5. **Apply the smallest change compatible with business semantics**, then reconcile correctness on representative data.

No universal `max/mean` threshold fits every system. A ratio of 3 may be harmless for lightweight work, yet dangerous when each hot-key record triggers an expensive lookup. Combine distribution metrics with RAM limits, latency targets, and per-record cost.

## 7. Common Mitigations and Their Limits

| Situation | Approach | Conditions and caveats |
|---|---|---|
| High cardinality, oversized state/maps | Filter early, keep only needed fields, TTL, window eviction, incremental aggregation; consider approximate distinct | Must not lose keys required for exact output |
| One very hot key in count/sum | Local pre-aggregation, split hot key into salted sub-keys, then merge | Aggregation must support associative merging |
| Skewed partition loads | Inspect hash/partitions, rebalance distribution, consider more partitions or changing key | Adding partitions does **not** split a single hot key |
| Skewed and exploding joins | Profile both sides, use skew-join strategies, broadcast small side if valid; controlled salting | Must preserve exact matched pairs and join semantics |
| Streaming with many state entries | TTL, watermarks, window closing, durable state backend, tune checkpoint schedule | Must specify late-event and replay handling |
| Only approximate distinct/top-k needed at huge scale | HyperLogLog for distinct; Count-Min Sketch or heavy-hitter algorithms for frequencies/top-k | Approximate with error bounds; document error budget and purpose |

### 7.1. Two-Stage Aggregation

For **counting**, instead of sending all events for A to one aggregator, each worker counts locally:

```text
Worker 1: A -> 120,000
Worker 2: A -> 140,000
Worker 3: A -> 135,000
Worker 4: A -> 155,000
                     |
                     v
                 A -> 550,000
```

Because addition is associative, `sum(partialCount(A)) = count(A)`. This reduces shuffle traffic and final merge cost. Be careful if events can be redelivered: **exactly-once** semantics or stateful deduplication must be enforced at the right layer.

### 7.2. Hot-Key Salting

If processing needs to spread a single key A further, temporarily assign sub-keys `A#0`, `A#1`, …, `A#7` to distribute A's events across eight buckets. After an associative aggregation, strip the salt and merge back into A.

With 550,000 events split evenly across eight buckets, each gets roughly 68,750 events. This is an **illustrative estimate**, not a guarantee of uniform spread: salted keys can still collide on partitions, and salt selection can itself skew.

Salting requires **semantic care**:

- Counts or sums merge directly; averages must merge **(sum, count)** pairs rather than taking an unweighted average of local averages.
- Many-to-many joins cannot simply salt one side and join unchanged. You must replicate/distribute the opposite side appropriately so all valid pairs still match.
- Operations requiring global per-key ordering or sequential updates to the same entity generally forbid splitting keys this way.

### 7.3. Approximation When Keeping All Keys Is Infeasible

With hundreds of millions of distinct keys, a `HashSet` for exact distinct counting can exhaust RAM. **HyperLogLog** estimates cardinality in tiny memory with statistical error; **Count-Min Sketch** estimates frequencies with potential overcounting from hash collisions; heavy-hitter algorithms like Space-Saving find frequent keys.

In plain Java Collections/Stream API, `HashMap` and `HashSet` give exact results for data fitting in memory. Approximate algorithms require specialized libraries or implementations and must tune parameters to an explicit error budget. Never swap exact counts for approximations in billing, reconciliation, or business domains demanding exactness.

## 8. Design Example: One Million Events by Customer

Suppose a pipeline computes event counts per customer in 5-minute windows. One window receives 1,000,000 events: customer A generates 550,000, while 900 other customers generate 500 events each.

**If hash-partitioned by `customerId`:** all 550,000 events for A concentrate into one partition. Across 16 partitions, the ideal mean load is 62,500 events/partition; A's partition already carries at least 550,000 events, plus any colliding keys. That worker threatens to dictate end-to-end window latency.

**An applicable counting design:**

1. Normalize `customerId`, define valid events and deduplication rules.
2. Track top keys per window; flag A as a hot key from measurements.
3. Perform local pre-aggregation or split A into salted sub-keys if actual distribution demands it.
4. Merge partial counts back to `(customerId, windowStart)`, preserving window boundaries.
5. Verify input totals equal post-merge counter totals; monitor lag, checkpoint duration, and partition distribution.

**Trade-off:** salting and two-stage aggregation add stages and require exact merging. If A requires strict per-key transaction ordering for sequential state updates, splitting the key breaks logic; revisit the state algorithm, key definition, or order-independent decomposition instead.

## 9. Verifying Results and Runtime Observability

For simple counting, basic invariants are:

```text
Total valid records = sum of counts across all keys
count(A) before optimization = sum of partial counts(A) after optimization
```

When `filter` or `deduplication` is present, "total valid records" must be measured **right after those exact steps**. When summing money, assert post-group sums equal pre-group sums under the chosen arithmetic and rounding rules. For joins, check total matched pairs, unmatched keys, `null` handling, and unintended duplicates.

Valuable test datasets:

| Dataset | What it uncovers |
|---|---|
| Zero events | Avoids division by zero; avoids emitting phantom groups |
| All events share one key | Extreme `D = 1`; concentrated load and salting behavior |
| Nearly uniform keys | Baseline against skewed distributions |
| One distinct key per event | `D ≈ N`; map/state explosion risk |
| `null`, blank, mixed-case keys | Normalization and missing-data policy |
| High key repetition on both join sides | Catches multiplicative blow-up |
| Late, redelivered, or time-shifting hot keys | Windows, watermarks, replay, and aggregation correctness |

In production, monitor processing latency percentiles (p95/p99), state size, shuffle bytes, backlog/consumer lag, checkpoint duration, and resource spread across workers. Cluster-wide averages easily mask a single saturated partition.

## 10. Common Mistakes

1. **Using cardinality alone to conclude data is balanced.** Two datasets with identical `D` can have completely different distributions.
2. **Confusing cardinality with record count.** `COUNT(*)` and `COUNT(DISTINCT key)` answer different questions.
3. **Inspecting only all-time frequencies.** Hot spots in streams can spike for minutes; measure within windows and event time.
4. **Grouping records into `List` unnecessarily.** If you only need counts or sums, buffering entire lists wastes memory—especially on hot keys.
5. **Adding partitions and assuming skew disappears.** Keyed hashing still places every record of a hot key onto one partition.
6. **Salting keys blindly for joins or ordered state.** This can drop valid join matches or violate business ordering rules.
7. **Ignoring missing/malformed keys.** A single fallback placeholder easily turns into a hot key; merging bad keys can distort business numbers.
8. **Benchmarking speed without verifying correctness.** Every partitioning, join, grouping, and windowing optimization must preserve data invariants.

## 11. Practice Questions

1. A dataset has 100,000 records, 1,000 distinct keys, and one key appears 30,000 times. Compute `D/N`, top-1 share, and `max/mean`. Can you conclude partitions are balanced? Why or why not?
2. A pipeline computes average revenue per customer. If a hot key is split into four salted sub-keys, what intermediate values must be stored to merge averages accurately?
3. A join on `productId` emits far more rows than expected. Which statistics on both sides should you measure before changing the join plan?
4. Why do the cardinality of `(customerId, windowStart)` and active state size matter more for streaming systems than all-time `customerId` cardinality?
5. When should you insist on exact distinct counting, and when is HyperLogLog acceptable?

**Hint for Q1:** `D/N = 1%`; top-1 = `30%`; mean is 100 records/key so `max/mean = 300`. Partition balance cannot be confirmed without knowing the partition function and how the remaining keys are distributed.

## 12. Key Takeaways

When designing a `DATA_PROCESSING` pipeline, start with three questions: **How many records (`N`)? How many distinct keys (`D`)? How are records concentrated across keys and partitions (`n(k)`, top-k, skew)?** Only after answering all three can you sensibly choose grouping, join, partitioning, state management, and load-limiting strategies. Every optimization must be re-verified against both business invariants and operational metrics.
