# Comparing Partitioning Strategies on a Skewed Dataset

In a distributed dataflow, partitioning determines which task receives which records. Partitioning by key usually guarantees that records with the same key land in the same place for joins, aggregations, or state updates. However, if a few keys dominate the distribution, their partition may receive most of the data while other partitions sit nearly idle. This is data skew—a common cause of slow stages even when cluster capacity remains available.

This project builds an order workload with one hot key accounting for most records, then compares hash partitioning, range partitioning, round-robin, and salted hash. We measure record counts per partition, partial aggregate counts, load imbalance, and output correctness. The project also demonstrates why local combining, two-stage aggregation, and salting solve different parts of the problem.

This lesson belongs to the **Hands-on Projects** chapter of the DATAFLOW_PROGRAMMING module. Upon completion, learners can identify skew, choose partitioning strategies matching operator semantics, quantify imbalance, and explain trade-offs among compute load, shuffle, state, and complexity.

## 1. Project Goal

Build a simulation of a revenue-aggregation pipeline grouped by customerId with these requirements:
- Generate a large skewed dataset: one customer accounts for 60% of records.
- Split data across 16 partitions using multiple strategies.
- Measure input records per partition.
- Perform local aggregation to reduce records needing shuffle.
- Partition partial results for the final aggregation step.
- Compare hash-by-key, range-by-key, round-robin, and salted hash.
- Verify every strategy yields identical aggregated results.
- Analyze skew ratio, coefficient of variation, partial record counts, and costs to consider.

This is a deterministic simulation at the partitioning and aggregation level. It does not simulate network latency, executor scheduling, or disk spill; those factors are left for benchmark extensions.

## 2. Problem and Input Data

Each record is an order structured as:

| Field | Type | Meaning |
|---|---|---|
| eventId | long | Unique event identifier |
| customerId | string | Key used for revenue aggregation |
| amountCents | long | Order value in cents |

The default dataset has 1,000,000 records, 10,000 regular customers, and one special customer `customer-00000`.

| Record group | Share | Expected count |
|---|---:|---:|
| Hot customer `customer-00000` | 60% | 600,000 |
| Remaining 10,000 customers | 40% | 400,000 |

Among regular customers, customers are chosen nearly uniformly. A fixed random seed ensures repeatable runs. Each event has a positive amount generated independently of the customer key so we can check both total revenue and record counts.

~~~mermaid
flowchart LR
    G["Deterministic generator"] --> D["1,000,000 OrderEvent"]
    D --> P["Partition strategy"]
    P --> L["Local aggregation"]
    L --> X["Partial results / shuffle"]
    X --> F["Final aggregation by customerId"]
    F --> V["Correctness + skew metrics"]
~~~

## 3. Why Does Data Skew Slow Down Pipelines?

Suppose 16 tasks process a dataset. If data were evenly distributed, each task would receive roughly 62,500 records. Yet when partitioning by `hash(customerId)`, all 600,000 records of the hot customer land in the same partition.

The hot task must process the bulk of the workload; other tasks finish early and wait at the stage barrier or for the last task's output. Stage duration is typically governed by the slowest task.

~~~mermaid
flowchart LR
    S["Order events"] --> H["Hash by customerId"]
    H --> P0["Partition 0: hot key + normal keys"]
    H --> P1["Partition 1: normal keys"]
    H --> P2["Partition 2: normal keys"]
    H --> PN["... other partitions"]
    P0 --> W["Stage waits for slowest task"]
    P1 --> W
    P2 --> W
    PN --> W
~~~

Skew can increase:
- Task duration and tail latency.
- Memory/state size on a few tasks.
- Spill-to-disk and garbage collection.
- Downstream queue wait.
- Network hot spots if one partition receives heavy shuffle traffic.
- Checkpoint or recovery duration for oversized partitions.

Adding workers does not automatically resolve skew if the same key still routes to the same partition. You must change how work is distributed or split the hot key's workload.

## 4. Distinguishing Partitioning from Parallelism

Parallelism specifies how many tasks can run concurrently. Partitioning decides which task receives which record. Increasing parallelism from 16 to 64 while still hashing by customerId does not split a hot key into 4 pieces; all records for that key still land on one partition in a keyed operator.

Partitioning must preserve computation semantics. For keyed state or keyed aggregation, records with the same key normally route to the same logical owner. If you split a key intentionally, you must add a merge step to restore results per original key.

## 5. Strategies to Compare

| Strategy | Partition assignment | Strengths | Weakness with hot keys |
|---|---|---|---|
| Hash by key | `hash(customerId) mod P` | Same key always hits same partition; fits keyed state | One hot key piles onto one partition |
| Range by key | Splits key domain into intervals | Useful for range scans and key ordering | A single key cannot split across ranges; skewed ranges stay hot |
| Round-robin | Alternates records across partitions | Balances input record counts | Breaks key co-location; needs shuffle/merge for keyed results |
| Salted hash | `hash(key, salt) mod P` for hot keys | Spreads hot key load across partitions | Needs final merge by original key; salt must stay stable within a pass |

We also examine local combiners and two-stage aggregation. This technique shrinks intermediate data volume; it pairs with multiple partitioning strategies without replacing partitioner selection.

## 6. Key-Based Hash Partitioning

Hash partitioning hashes the key and maps it onto the partition count:

\[partition = floorMod(hash(key), P)\]

Its strength is that records sharing a key land on the same partition, enabling per-key aggregation or joins without a global merge after every record. Its weakness is that record distribution mirrors key distribution. If one key accounts for 60% of data, the partition holding it receives nearly 60% of inputs.

Hash partitioning works well when keys have high cardinality and relatively uniform distribution. When keys are skewed, inspect heavy hitters before increasing parallelism.

## 7. Key-Based Range Partitioning

Range partitioning divides the key space into contiguous intervals. For example, customer numbers 0–10,000 can be split into 16 consecutive ranges. This helps when downstream needs range scans or key-ordered output.

However, range partitioning cannot split a single key value across multiple parts. If `customer-00000` has 600,000 records, all of them still land in the range containing that key. Quantile-based range boundaries can balance keys or overall records, yet cannot divide a single hot key if semantics require co-locating that key.

Range partitioning also relies on sampling quality and boundaries. Stale boundaries become unbalanced as data distributions shift.

## 8. Round-Robin Partitioning

Round-robin assigns records cyclically:

\[partition = eventId \bmod P\]

If eventId increments evenly and records have uniform cost, partition counts are virtually identical. However, records with the same customerId spread across multiple partitions.

Thus round-robin works well for balancing stateless stages or first-stage distribution. To aggregate by customerId, each partition can compute local partial aggregates, then shuffle partials by customerId for final aggregation. Per-partition local results must never be treated as final per-key results.

## 9. Local Combine and Two-Stage Aggregation

Local combining merges records with the same key inside each partition before shuffling. For example, 100,000 events for one customer in a partition shrink to a single partial row holding sumAmount and count.

Two-stage aggregation consists of:
1. **Local/partial aggregate:** each source partition computes intermediate per-key results.
2. **Final aggregate:** shuffle partial rows by original key and merge.

For sums, partial state is (sum, count) and merges by adding components. For averages, never average partial averages directly if partial counts differ; merge (sum, count) and divide sum / count at the end.

Local combining shrinks network traffic, yet if hash-by-key puts the entire hot key on one source partition, that task still reads and processes all records for that key. It reduces shuffle volume without necessarily reducing first-stage compute skew.

## 10. Salted Hash Partitioning

Salting adds a differentiating component to hot keys. Instead of partitioning directly by customerId, we use `(customerId, salt)`:

\[partition = floorMod(hash(customerId, salt), P)\]

For hot keys, salt can derive from event ID or a stable hash. For instance, 16 salt buckets across 16 partitions divide hot-key records into multiple groups. Regular keys can keep salt = 0 to avoid unnecessary cardinality inflation.

In the final stage, drop the salt and merge by the original customerId. Consequently, salted hashing normally requires two-stage aggregation.

A key precondition: the aggregation must have an associative partial state and merge operation. Sum/count/min/max combine easily; averages need (sum, count); exact distinct counts or non-associative operations may require larger state or specialized algorithms.

## 11. Choosing the Salt Factor

The salt factor S is the number of groups a hot key is split into. If S is too small, skew remains; if too large, partial result counts, state, and merge cost rise.

| Salt factor | Effect |
|---:|---|
| 1 | No splitting of hot key; equivalent to key hashing |
| 4 | Splits hot key into at most 4 groups |
| 8 | Splits hot key into at most 8 groups |
| 16 | Can spread hot key across all 16 partitions in the project model |
| Greater than P | Multiple salts may map to the same partition; extra overhead with no more tasks |

In this project, use P = 16 and S = 16. In real systems, select S based on partition count, hot-key distribution, per-task throughput, and final merge cost. You can salt only top-K hot keys rather than all keys.

## 12. Defining Metrics for Comparison

Measure at least these metrics per stage:

| Metric | Formula/meaning | How to interpret |
|---|---|---|
| Min load | Fewest records on a partition | Shows least-loaded partition |
| Mean load | Total records divided by partition count | Baseline for comparison |
| Max load | Most records on a partition | Usually determines stage tail |
| Max/mean ratio | maxLoad / meanLoad | Closer to 1 means better balance |
| Coefficient of variation (CV) | stddev(load) / mean(load) | Relative dispersion across partitions |
| Partial count | Number of emitted partial aggregates | Proxy for part of shuffle volume |
| Final load | Partial rows received per final partition | Checks skew in the merge stage |
| Correctness | Does final aggregate match reference? | Catches partitioning/merge bugs |

Do not measure only record counts. When records vary in size or processing cost, measure bytes, CPU time, state bytes, and task duration. A partition with few records yet huge payloads can still be a bottleneck.

## 13. Expected Dataset and Load Distribution

With 1,000,000 events, 60% hot key, and 16 partitions:
- Hash by key: one partition gets ~600,000 hot events plus normal keys hashing there; the other 15 get only normal keys.
- Range by key: the range containing key 0 gets all hot events plus a slice of normal keys; other ranges get the rest.
- Round-robin: each partition gets exactly or nearly 62,500 events because event IDs cycle uniformly.
- Salted hash with 16 salts: hot events split nearly evenly, ~37,500 records per salt before adding normal-key records.

These are expectations for the defined generator and partitioners. Hash distribution of normal keys still has slight variance due to finite key counts.

## 14. Pipeline Architecture to Implement

~~~mermaid
flowchart TD
    A["Generate events + reference aggregate"] --> B["Choose partition strategy"]
    B --> C["Assign each event to source partition"]
    C --> D["Local aggregate by key or key+salt"]
    D --> E["Emit partial aggregates"]
    E --> F["Hash partials by original customerId"]
    F --> G["Final aggregate"]
    G --> H["Compare with reference"]
    C --> M["Input load metrics"]
    D --> N["Partial count metrics"]
    F --> O["Final partition metrics"]
~~~

The pipeline uses two key types:
- LocalKey(customerId, salt): key used during partial aggregation; for non-salted strategies, salt is always 0.
- customerId: key used in final aggregation to return business results.

Separating these concepts prevents a common bug: merging by (customerId, salt) at the final stage, which leaves one customer split into multiple separate results instead of one customer aggregate.

## 15. Environment Setup

Requirements:
- JDK 17 or higher.
- A dedicated working directory for the project.
- No broker, database, or cluster needed; the simulation runs in one JVM.

Create SkewPartitioningLab.java. The program uses records, enums, SplittableRandom, HashMap, and standard Java statistics calculations.

Choose the initial configuration:

~~~text
EVENT_COUNT = 1_000_000
PARTITIONS = 16
CUSTOMER_COUNT = 10_000
HOT_RATIO = 0.60
SALT_BUCKETS = 16
RANDOM_SEED = 2026
~~~

Do not change multiple parameters at once on the first run. Keep the dataset and seed fixed for a fair comparison across strategies.

## 16. Data Model and Accumulator

The aggregate must store both total amount and record count to support accurate sums and averages:

~~~java
record Event(long id, String customerId, long amountCents) {}

record LocalKey(String customerId, int salt) {}

record Aggregate(long sumCents, long count) {
    Aggregate merge(Aggregate other) {
        return new Aggregate(
                Math.addExact(sumCents, other.sumCents),
                Math.addExact(count, other.count));
    }
}

~~~

Math.addExact catches overflow rather than silently wrapping around. In real workloads, check total bounds and select suitable numeric types. Never use double for money when decimal accuracy is required.

This snippet describes the data shape. The full file in the next section declares these records inside `SkewPartitioningLab`; use the complete file in Section 17 rather than pasting both snippets into one file.

In the local stage, accumulators are keyed by LocalKey. When emitting partials, keep only original customerId, sum, and count. Salt is no longer needed once load has been distributed and partial aggregates computed.

## 17. Implementing the Simulation Program

Put all of the following code into `SkewPartitioningLab.java`. Each strategy receives the same event list and partition count. Local aggregation emits partials by `(customerId, salt)`; final aggregation always merges by original `customerId`.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.SplittableRandom;

public class SkewPartitioningLab {
    static final int EVENT_COUNT = 1_000_000;
    static final int PARTITIONS = 16;
    static final int CUSTOMER_COUNT = 10_000;
    static final int SALT_BUCKETS = 16;
    static final double HOT_RATIO = 0.60;
    static final String HOT_KEY = "customer-00000";
    static final long RANDOM_SEED = 2026L;

    enum Strategy { HASH_BY_KEY, RANGE_BY_KEY, ROUND_ROBIN, SALTED_HASH }

    record Event(long id, String customerId, long amountCents) {}
    record LocalKey(String customerId, int salt) {}

    record Aggregate(long sumCents, long count) {
        Aggregate merge(Aggregate other) {
            return new Aggregate(
                    Math.addExact(sumCents, other.sumCents),
                    Math.addExact(count, other.count));
        }
    }

    record Result(long[] inputLoads, long[] finalLoads,
                  long partialCount, Map<String, Aggregate> aggregates) {}

    public static void main(String[] args) {
        List<Event> events = new ArrayList<>(EVENT_COUNT);
        Map<String, Aggregate> reference = new HashMap<>();
        generate(events, reference);

        System.out.printf(Locale.ROOT,
                "events=%d customers=%d partitions=%d hotRatio=%.2f seed=%d%n",
                events.size(), CUSTOMER_COUNT, PARTITIONS, HOT_RATIO, RANDOM_SEED);

        for (Strategy strategy : Strategy.values()) {
            long started = System.nanoTime();
            Result result = run(strategy, events);
            double elapsedMs = (System.nanoTime() - started) / 1_000_000.0;
            boolean correct = reference.equals(result.aggregates());
            if (!correct) {
                throw new IllegalStateException("Incorrect result for " + strategy);
            }
            System.out.printf(Locale.ROOT,
                    "%-14s elapsedMs=%.2f input{%s} partials=%d final{%s} correct=%s%n",
                    strategy, elapsedMs, describe(result.inputLoads()),
                    result.partialCount(), describe(result.finalLoads()), correct);
        }
    }

    static void generate(List<Event> events, Map<String, Aggregate> reference) {
        SplittableRandom random = new SplittableRandom(RANDOM_SEED);
        for (int i = 0; i < EVENT_COUNT; i++) {
            String customerId;
            if (random.nextDouble() < HOT_RATIO) {
                customerId = HOT_KEY;
            } else {
                int number = 1 + random.nextInt(CUSTOMER_COUNT);
                customerId = String.format(Locale.ROOT, "customer-%05d", number);
            }

            long amount = 100L + random.nextLong(500_000L);
            Event event = new Event(i, customerId, amount);
            events.add(event);
            reference.merge(customerId, new Aggregate(amount, 1L), Aggregate::merge);
        }
    }

    static Result run(Strategy strategy, List<Event> events) {
        List<Map<LocalKey, Aggregate>> local = new ArrayList<>(PARTITIONS);
        for (int p = 0; p < PARTITIONS; p++) {
            local.add(new HashMap<>());
        }

        long[] inputLoads = new long[PARTITIONS];
        for (Event event : events) {
            int partition = partition(strategy, event);
            int salt = salt(strategy, event);
            inputLoads[partition]++;
            LocalKey key = new LocalKey(event.customerId(), salt);
            local.get(partition).merge(
                    key, new Aggregate(event.amountCents(), 1L), Aggregate::merge);
        }

        long[] finalLoads = new long[PARTITIONS];
        long partialCount = 0L;
        Map<String, Aggregate> finalAggregates = new HashMap<>();
        for (int p = 0; p < PARTITIONS; p++) {
            for (Map.Entry<LocalKey, Aggregate> entry : local.get(p).entrySet()) {
                LocalKey localKey = entry.getKey();
                Aggregate partial = entry.getValue();
                int finalPartition = Math.floorMod(
                        localKey.customerId().hashCode(), PARTITIONS);
                finalLoads[finalPartition]++;
                partialCount++;
                finalAggregates.merge(localKey.customerId(), partial, Aggregate::merge);
            }
        }

        return new Result(inputLoads, finalLoads, partialCount, finalAggregates);
    }

    static int partition(Strategy strategy, Event event) {
        return switch (strategy) {
            case HASH_BY_KEY -> Math.floorMod(
                    event.customerId().hashCode(), PARTITIONS);
            case ROUND_ROBIN -> (int) (event.id() % PARTITIONS);
            case RANGE_BY_KEY -> {
                int keyNumber = customerNumber(event.customerId());
                yield Math.min(PARTITIONS - 1,
                        keyNumber * PARTITIONS / (CUSTOMER_COUNT + 1));
            }
            case SALTED_HASH -> Math.floorMod(
                    31 * event.customerId().hashCode() + salt(strategy, event),
                    PARTITIONS);
        };
    }

    static int salt(Strategy strategy, Event event) {
        if (strategy == Strategy.SALTED_HASH
                && HOT_KEY.equals(event.customerId())) {
            return (int) (event.id() % SALT_BUCKETS);
        }
        return 0;
    }

    static int customerNumber(String customerId) {
        return Integer.parseInt(customerId.substring("customer-".length()));
    }

    static String describe(long[] loads) {
        long min = Arrays.stream(loads).min().orElse(0L);
        long max = Arrays.stream(loads).max().orElse(0L);
        double mean = Arrays.stream(loads).average().orElse(0.0);
        double variance = 0.0;
        for (long load : loads) {
            double difference = load - mean;
            variance += difference * difference;
        }
        variance /= loads.length;
        double cv = mean == 0.0 ? 0.0 : Math.sqrt(variance) / mean;
        double maxMean = mean == 0.0 ? 0.0 : max / mean;
        return String.format(Locale.ROOT,
                "min=%d mean=%.1f max=%d max/mean=%.2f CV=%.3f",
                min, mean, max, maxMean, cv);
    }
}
~~~

The program deliberately runs in a single JVM so learners focus on partitioning logic. `inputLoads` measures source-stage record load; `partialCount` measures emitted aggregate rows after local combining; `finalLoads` measures partial rows arriving at each partition in the final stage. Comparing `reference` against `finalAggregates` checks both sum and count for every customer.

## 18. Compiling and Running

In a terminal in the directory containing the file:

~~~bash
javac --release 17 SkewPartitioningLab.java
java SkewPartitioningLab
~~~

If your machine has a low heap limit, reduce EVENT_COUNT to 200,000 first, then scale back up. The program keeps the dataset in memory to run multiple strategies over the same input; in real cluster benchmarks, use source replay or dataset snapshots instead of holding all records in one process.

Run multiple times with the same seed to verify reproducibility. To test distribution sensitivity, change HOT_RATIO or the generator, ensuring all strategies share the same dataset within one comparison run.

## 19. Reading the Output

The program prints one line per strategy, showing input load, partial count, final load, and correctness flag.

~~~text
HASH_BY_KEY    elapsedMs=... input{min=... mean=... max=... max/mean=... CV=...} partials=... final{...} correct=true
RANGE_BY_KEY   elapsedMs=... input{...} partials=... final{...} correct=true
ROUND_ROBIN    elapsedMs=... input{...} partials=... final{...} correct=true
SALTED_HASH    elapsedMs=... input{...} partials=... final{...} correct=true
~~~

Do not treat illustrative outputs here as absolute benchmarks. Actual numbers depend on JDK, CPU, memory, event count, seed, and implementation. Focus on trends:
- Hash and range place most hot-key traffic onto a single partition.
- Round-robin balances input records nearly uniformly.
- Salted hash spreads the hot key across salt buckets and usually yields a better-balanced input load than hash/range.
- Round-robin typically emits many more partial rows because the same regular key can appear across many source partitions.
- Salted hash splits only the hot key; regular keys still hash directly, keeping partial row counts lower than round-robin.
- Final aggregates must match the reference across all four strategies.

## 20. Why Does Round-Robin Create Many Partial Rows?

Suppose there are 10,000 regular customers. With hash-by-key, each regular customer lands on one partition; the local combiner emits at most one partial row for that key. The hot key also emits only one partial row because it resides on a single partition.

With round-robin, the same customer can appear across all 16 partitions. Each partition produces a partial row for that key if it sees at least one event for that customer. Consequently, partial count can approach customers times partitions, even though input loads are well balanced.

This highlights a trade-off: round-robin balances first-stage compute, yet can increase shuffle volume and local combiner state entries. Under very high cardinality, per-partition local maps can grow large.

## 21. Why Does Salted Hash Reduce Skew While Keeping Shuffle Reasonable?

Salted hash adds salt only to hot keys. With 16 salt buckets, the hot customer splits into at most 16 groups. Regular customers keep salt 0 and remain co-located by customerId.

The local combiner emits at most 16 partial rows for the hot customer—one per salt present on each partition. Regular customers typically emit a single partial row. The final stage merges partials by the original customerId.

Thus the strategy combines two goals:
- Distributing first-stage compute for hot keys.
- Keeping regular keys co-located to limit partial row counts.

That is why salted hash fits when only a small fraction of keys cause skew. If most keys are skewed or distributions shift continuously, adaptive partitioning, heavy-hitter detection, or sampling-based repartitioning may be needed.

## 22. Timing and Fair Comparison

The code times around run, excluding dataset generation. This measures simulated partitioning, local aggregation, and final merge in one JVM.

One timing run is insufficient to declare which strategy is faster. The JVM needs warm-up; execution order affects caches and GC; strategies allocate memory differently. To benchmark rigorously:
1. Run one or more warm-up rounds before recording timings.
2. Run each strategy multiple times on the same dataset.
3. Alternate or shuffle strategy order across rounds.
4. Record median and p95 elapsed times rather than single runs.
5. Record GC time, peak heap, and allocations with a profiler if available.
6. Hold JDK, heap limits, CPU quotas, and hardware constant.
7. Exclude data generation time from partition/aggregate measurements.

For distributed engines, also measure shuffle bytes, network time, task duration distributions, spill bytes, state size, queue wait, and stage critical paths. Single-JVM timing compares algorithmic cost in simulation; it does not fully represent cluster behavior.

## 23. Expected Load Distribution Analysis

With 1,000,000 records and 16 partitions, mean input load is always 62,500 records/partition.

| Strategy | Expected input load | Expected max/mean | Notes |
|---|---|---:|---|
| Hash by key | One partition ~600,000 hot records plus normal records; others ~25,000 each | Near 10 | One heavily overloaded task |
| Range by key | First range holds hot key plus ~1/16 of normal keys | Near 10 | Range boundaries cannot split a single key |
| Round-robin | 62,500 records per partition | 1 | Balanced input counts in this generator |
| Salted hash | Hot key split into 16 buckets, ~37,500 hot records per bucket plus normal records | Near 1 | Well balanced if salts spread evenly |

These numbers are estimates for the generator configuration. Hash and salted hash of normal keys vary randomly; actual measurements will differ slightly. Range partitioning splits by customer ID number, keeping the hot key concentrated in the first range.

## 24. Trade-Offs to Document

Do not pick a strategy based solely on max/mean. Evaluate at least four dimensions:

| Dimension | Questions |
|---|---|
| Compute balance | Does the heaviest task shrink? Do input counts reflect CPU cost? |
| Shuffle cost | How many partial rows/bytes cross the network? Do exchanges increase? |
| State/memory | How many keys do local combiners hold? How much state does final merge hold? Any spilling? |
| Correctness/semantics | Are aggregate, ordering, window, join, and dedup semantics preserved? |

Round-robin can inflate partial rows under high cardinality. Salted hash adds complexity for detecting hot keys, assigning salts, and merging. Hash-by-key is simple with natural semantics for keyed state, yet cannot handle a single hot key. Range partitioning suits workloads needing range locality, provided good boundaries exist.

## 25. When Is Salting Inappropriate?

Salting is not a universal fix for every operator:
- For operations lacking an associative merge, you cannot arbitrarily compute partials and merge them.
- For keyed state requiring strict per-key ordering, splitting keys can break ordering without a sequencing/merge protocol.
- For joins, salting one side without adjusting the other drops matches. You may need broadcast/replication or matching salts on both sides.
- If many keys are heavy, hard-coding one hot key is insufficient; heavy-hitter detection or adaptive repartitioning is needed.
- If the bottleneck is the sink, network, or source, repartitioning aggregation will not clear the bottleneck.

For averages, use partial (sum, count). For variance, use an appropriate mergeable statistical state. For exact distinct counts, partial sets can grow very large; consider algorithms/structures matching accuracy requirements.

## 26. Acceptance Criteria

The project meets requirements when:
- The dataset uses a fixed seed and the configured hot-key ratio.
- All four strategies populate 16 partitions.
- Input loads are summarized via min, mean, max, max/mean, and CV.
- Local combining emits partials and the final stage merges by original customerId.
- reference and final aggregates match for every customer across all strategies.
- Round-robin produces nearly even input counts under the current setup.
- Hash/range show the hot key concentrated on one partition.
- Salted hash spreads the hot key across salt buckets and lowers max/mean.
- Partial counts and final loads are reported to evaluate shuffle impact.
- The report analyzes trade-offs and avoids drawing conclusions from a single elapsed timing run.

## 27. Extension Exercises

1. Vary HOT_RATIO and plot max/mean against hot-key share.
2. Increase partition count while keeping salt factor fixed; observe when skew rises again.
3. Compare salt factors 4, 8, 16, and 32 and measure final merge cost.
4. Create 10 hot keys with varying frequencies and salt only top-K.
5. Use sampling to auto-detect heavy hitters before picking a partitioner.
6. Split the workload into stateless, keyed aggregate, and final merge stages; choose a tailored partitioning strategy per stage.
7. Add byteSize to Event and compare record load against byte load.
8. Replace sum with average, ensuring accurate merging of (sum, count).
9. Simulate a skewed two-table join and design consistent two-sided salting.
10. Propose adaptive partitioning when key distributions shift over time.

## 28. Summary

Hash partitioning guarantees key co-location, yet one hot key can overwhelm a single task. Range partitioning supports key-domain locality, yet cannot split a single key across ranges. Round-robin balances input record counts at the first stage, yet spreads keys across partitions, requiring local combining and a final merge. Salted hash splits hot keys into multiple buckets, keeps regular keys co-located, and merges partials back by original key.

**The key takeaway of this project is choosing partitioning based on semantics and data distribution, then measuring compute load, shuffle, and correctness together.** No single partitioner fits every graph; the best strategy can differ across sources, stateless transforms, keyed state, aggregates, and sinks.
