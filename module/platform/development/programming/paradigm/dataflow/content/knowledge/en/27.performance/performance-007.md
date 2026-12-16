# Optimizing Partitioning, Reducing Shuffle, and Handling Skewed Keys

In distributed dataflows, data is typically divided into partitions so workers can process it in parallel. Partitioning determines where data resides, which computations can run independently, and when workers must exchange data across the network. Poor partitioning can generate excessive shuffles, leave some workers handling far more load than others, or leave most workers idle waiting on one unfinished partition.

These three concerns are closely linked: **partitioning** governs data distribution; **shuffle** is the cost of redistributing data between stages; **data skew** causes certain partitions or keys to absorb abnormally heavy load. Effective optimization requires considering transformation semantics, data distributions, network/disk costs, and runtime parallelism together.

This lesson belongs to the **Performance** chapter of the DATAFLOW_PROGRAMMING module. Topics cover partitioning strategies, partition counts, narrow/wide dependencies, shuffle reduction, hot-key identification, salting, two-stage aggregation, join skew, limits with stateful processing, and Java/Apache Beam examples.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain partitions, partition keys, partitioners, and parallelism.
2. Distinguish hash, range, round-robin, and custom partitioning.
3. Choose partition counts based on throughput, worker capacity, data size, and overhead.
4. Distinguish narrow dependencies from wide dependencies.
5. Explain the cost components of a shuffle.
6. Reduce shuffles via early filtering/projection, local combines, and co-partitioning.
7. Distinguish Combine/aggregation from gathering all values via GroupByKey.
8. Detect data skew using record counts, bytes, task durations, spills, and key distributions.
9. Mitigate hot keys using salting and two-stage aggregation.
10. Handle join skew by redistributing hot keys and replicating the smaller side.
11. Recognize when salting breaks state, ordering, or window semantics.
12. Measure optimization impact with per-partition metrics and controlled benchmarks.

## 2. What Are Partitions and Partitioning?

A partition is a slice of data processed as a parallel unit. A pipeline can divide inputs into multiple partitions, assign each partition to a task or worker group, and merge results at a downstream stage.

Partitioning is the rule deciding which partition a record belongs to. This rule affects:
- Which records are processed together.
- Degree of parallelism.
- Whether data must cross the network.
- Load balance across workers.
- Whether records sharing a key stay co-located for aggregation or joins.

~~~mermaid
flowchart TD
    I["Input records"] --> P["Partitioning function"]
    P --> A["Partition 0"]
    P --> B["Partition 1"]
    P --> C["Partition 2"]
    P --> D["Partition N"]
    A --> W1["Worker"]
    B --> W2["Worker"]
    C --> W3["Worker"]
    D --> WN["Worker"]
~~~

### 2.1. Logical Partitions vs. Physical Execution

Logical partitions describe how data is divided under framework semantics. Physical execution describes the actual tasks, threads, processes, containers, or workers running those data slices.

These two concepts do not necessarily map one-to-one:
- One worker may process multiple partitions over time.
- One partition may be split further by the runtime or connector.
- One stage may span multiple workers.
- A runner may fuse multiple transforms before creating an execution boundary.

In Apache Beam, PCollection represents logical data; the runner decides how to split bundles and execute physically. Developers should not assume worker count equals PCollection or transform count.

### 2.2. Partition Keys

A partition key is the value used to determine record placement. Examples:
- customerId for per-customer processing.
- storeId for per-store aggregation.
- deviceId for device state.
- accountId for account transaction streams.

If all records sharing a key must be processed together, the partitioner must typically guarantee the same key routes to the same partition within that operation's scope. This preserves aggregation/join semantics, but can create hot keys when one key appears disproportionately often.

## 3. Partitioning Strategies

| Strategy | How It Works | Suitable When | Risks |
| --- | --- | --- | --- |
| Hash partitioning | Hashes key and maps to a partition | Grouping/joining by key | Hot keys still concentrate in one partition |
| Range partitioning | Splits by value ranges | Sorting, range scans, range queries | Range boundaries can skew load |
| Round-robin | Distributes sequentially across partitions | Balancing records when key co-location is unnecessary | Same-key records scatter across places |
| Random partitioning | Picks partitions randomly | Load balancing without ordering/key affinity | Hard to reproduce and breaks locality |
| Custom partitioning | Uses domain rules | Domain knowledge of keys, locality, or hot keys | Complex rules can create new skew |

### 3.1. Hash Partitioning

With K partitions, a simple rule is:

\[
partition = floorMod(hash(key), K)
\]

Hash partitioning generally distributes evenly if the hash is uniform and key cardinality is adequate. It maps the same key consistently under a fixed partitioner configuration.

Hash partitioning cannot spread one hot key across multiple partitions while still keeping all its records in one place. That limitation is addressed by pre-aggregation, salting, or alternative strategies.

Java example mapping a canonicalized key to a partition:

~~~java
import java.util.Objects;

static int partitionFor(String canonicalKey, int partitionCount) {
    if (partitionCount < 1) {
        throw new IllegalArgumentException(
            "partitionCount must be positive"
        );
    }

    Objects.requireNonNull(canonicalKey, "canonicalKey");
    return Math.floorMod(canonicalKey.hashCode(), partitionCount);
}
~~~

String.hashCode() is deterministic per the Java contract, yet every producer must apply identical canonicalization and partition counts. If partition IDs are persisted long-term or computed across multiple languages, specify a shared stable hash algorithm instead of relying on default object hashes.

### 3.2. Range Partitioning

Range partitioning splits keys into intervals. For instance, customer IDs A–F in partition 0, G–M in partition 1, N–S in partition 2, and T–Z in partition 3.

It works well when data is queried or sorted by range. However, if most records fall into one interval, that partition runs hot. Boundaries should reflect actual data distributions, typically via sampling or periodic statistics.

### 3.3. Round-Robin and Random

These spread records fairly evenly but do not keep same-key records in the same partition. If downstream groups or joins by key, it may have to shuffle again. Balancing inputs does not automatically reduce total pipeline cost.

## 4. Choosing Partition Count

Partition count affects both parallelism and overhead.

Too few partitions:
- Workers sit underutilized.
- Each task processes large volumes of data.
- One slow partition delays the entire stage.
- Memory pressure and spilling rise if tasks retain large state.

Too many partitions:
- Overly tiny tasks inflate scheduling overhead.
- Excessive metadata and task transitions.
- Produces many small files at sinks.
- Shuffles may generate many tiny blocks.
- Task startup cost outweighs useful work.

No single partition count fits every workload. Consider input size, transform complexity, worker count, CPU/memory, source/sink speeds, and latency goals.

### 4.1. Sizing by Throughput and Task Size

One approach:
1. Measure total input bytes and record counts.
2. Measure average processing time on a representative sample.
3. Determine available parallelism from workers/slots.
4. Pick enough partitions to keep workers fed and allow the runtime to redistribute tasks.
5. Measure p50/p95/max task duration, spill, and queue wait.
6. Adjust against real workloads.

If task durations are too short, adding partitions inflates overhead disproportionately. If task durations are too long or workers starve, increase parallelism or split data finer, provided it avoids expensive extra shuffles.

### 4.2. Partition Count Is Not Worker Count

One worker typically handles multiple tasks sequentially or concurrently depending on the engine. Having more partitions than workers aids load balancing because fast-finishing tasks pick up more work. Still, overly tiny partitions raise scheduling and metadata overhead.

### 4.3. Adaptive Partitioning

Some runtimes adjust partition counts or split skewed partitions dynamically after observing actual data sizes. This depends on framework and version. Do not assume every runner handles skew automatically or shares identical adaptive behavior.

## 5. Narrow Dependencies vs. Wide Dependencies

Stage dependencies determine whether a shuffle is required.

- Narrow dependency: each downstream partition needs data from only a local subset of upstream partitions. Examples: map, filter, or per-partition transforms.
- Wide dependency: a downstream partition requires data from multiple upstream partitions. Examples: group by key, repartition, distinct, global sort, and many joins.

~~~mermaid
flowchart TD
    subgraph Narrow["Narrow dependency"]
      A0["Input P0"] --> B0["Map P0"]
      A1["Input P1"] --> B1["Map P1"]
      A2["Input P2"] --> B2["Map P2"]
    end
    subgraph Wide["Wide dependency / shuffle"]
      C0["Input P0"] --> X["Redistribute by key"]
      C1["Input P1"] --> X
      C2["Input P2"] --> X
      X --> D0["Output P0"]
      X --> D1["Output P1"]
    end
~~~

Narrow transforms can usually be pipelined per partition without global data exchange. Wide transforms typically require an exchange boundary involving map output writes, network transfers, and downstream reads/merges.

### 5.1. Not Every Transform Named Map Is Cheap

A map transform may call a remote API, query a database, or trigger side effects. It may avoid shuffles yet still be very slow. Shuffling is one cost category; execution time, blocking I/O, and contention are others.

### 5.2. Identifying Shuffle Boundaries

Operations commonly requiring shuffles include:
- GroupByKey.
- Keyed aggregations gathering data across partitions.
- Joining two datasets by key.
- Distinct.
- Repartition.
- Global or range sorts.

Details depend on the engine. Inspect the execution graph/job plan and runner metrics rather than guessing from API names alone.

## 6. How Does a Shuffle Work?

Shuffling is the redistribution of data across partitions or workers to satisfy the next stage's dependency.

A typical shuffle:
1. Workers read input partitions.
2. Transforms produce intermediate records and determine target partitions.
3. Runtime serializes and buffers records by target partition.
4. Data is written to memory or disk.
5. Data transfers over the network to target workers.
6. Target workers read, merge, sort, or aggregate data.

~~~mermaid
sequenceDiagram
    participant M as Map workers
    participant B as Shuffle buffers
    participant N as Network / storage
    participant R as Reduce workers
    M->>B: Partition output by key
    B->>N: Spill and transfer blocks
    N->>R: Fetch blocks
    R->>R: Merge / aggregate
    R-->>M: Stage completion
~~~

### 6.1. Shuffle Cost Components

- Serialization/deserialization.
- Network bytes and network contention.
- Disk spill when buffers or memory run short.
- Sort/merge and hash aggregation.
- Memory pressure and garbage collection.
- Fetch waits and retries when blocks fail.
- Metadata and scheduling overhead.

Heavy shuffles can leave worker CPU moderate while stages stall on network or disk. Measure shuffle read/write bytes, spill bytes, fetch wait, and task duration.

### 6.2. Shuffles Can Be Necessary

Not every shuffle is a bug. Keyed aggregations, joins, and global sorts require bringing related data together or an equivalent mechanism.

The goal is avoiding unnecessary shuffles, cutting bytes moved, and balancing post-shuffle work.

## 7. Reducing Shuffles Before Optimizing Workers

Commonly effective measures:

1. Filter records early when predicates do not depend on downstream-only data.
2. Keep only needed fields before shuffling.
3. Use local/partial aggregation before network transfers.
4. Use Combine instead of collecting all values when only an aggregate result is needed.
5. Reuse compatible partitioning across consecutive joins/groups.
6. Broadcast small datasets if engine and data size allow.
7. Avoid distinct or global sorts when business logic does not require them.
8. Use efficient coders/serializers and omit bloated unused payloads.
9. Cut consecutive repartitions.
10. Re-inspect the graph after changes because runners may fuse or optimize differently than expected.

### 7.1. Early Filtering and Projection

If only customerId and amount are needed, do not send entire objects with large fields through a shuffle. Strip unnecessary fields and filter invalid records before wide-dependency boundaries.

Ensure filtering preserves semantics. Filtering unpaid orders before summing revenue may be valid; filtering on a status known only after a join can drop needed records if placed too early.

### 7.2. Local Combine Before Shuffle

Instead of sending every same-key record over the network, workers can compute local partial aggregates and send compact summaries.

For instance, if one worker holds 10,000 records for store-01 and only a sum is needed, it can send a single partial sum instead of 10,000 values. Runtimes can perform combiner lifting when the combine satisfies the contract.

### 7.3. Combine Instead of GroupByKey When Possible

When computing sum, count, min, max, or any mergeable-accumulator aggregate, use the corresponding Combine/aggregate API instead of fetching all key values and iterating manually.

GroupByKey fits when logic genuinely needs the full collection of values per key. It increases memory and shuffle volume because every value must travel to the key's processor.

## 8. Co-Partitioning and Partition Reuse

If two datasets are partitioned by the same key, same partitioning scheme, and compatible partition counts, some engines can join them without shuffling both sides.

Example:
- Customers hash-partitioned by customerId.
- Orders also hash-partitioned by customerId.
- Joined on customerId.

When the runtime recognizes compatible partitioners and metadata, the join exploits locality.

### 8.1. Same Partition Count Does Not Guarantee Co-Partitioning

They must share the exact partitioning rule, not just the same partition count. Two different hash functions or different key normalizations place the same key in different partitions.

### 8.2. Intentional Single Repartitioning

If consecutive operations share the same key, repartitioning once upfront lets downstream steps reuse the layout. However, changing keys or partition counts after every transform forces repeated shuffles.

Do not cling to a partitioning scheme solely to avoid a shuffle if subsequent workloads require another key. Weigh the cost of the current repartition against downstream operations.

## 9. Broadcast Joins and Small Datasets

If one side of a join is much smaller than the other, some engines broadcast the small dataset to all workers so the large side joins locally without shuffling both sides.

~~~mermaid
flowchart LR
    S["Small lookup table"] --> B["Broadcast to workers"]
    L["Large partitioned dataset"] --> W1["Worker 1"]
    L --> W2["Worker 2"]
    L --> W3["Worker 3"]
    B --> W1
    B --> W2
    B --> W3
    W1 --> O["Joined output"]
    W2 --> O
    W3 --> O
~~~

Broadcast works well when:
- Data is small enough to replicate in worker memory.
- Lookup table remains modest after serialization.
- Avoiding shuffling the large side pays off.
- Copies can be cached/reused effectively.

Risks:
- Copies occupy memory on every worker.
- Growing lookup tables can cause OOMs.
- Repeated broadcasts consume network bandwidth.
- Frequently changing data requires proper refresh mechanisms.

Broadcast is not suitable for every join; measure actual serialized size and memory budgets.

## 10. Data Skew and Hot Keys

Data skew happens when data or processing cost distributes unevenly across partitions. One or a few partitions receive far more records, bytes, or expensive work than the rest.

A hot key is a key appearing at very high frequency or driving disproportionate work. Examples:
- One store generating 60% of orders.
- A default customerId used for missing-data records.
- One tenant dwarfing thousands of other tenants.
- Null or unknown keys aggregating unclassified records.

~~~mermaid
flowchart TD
    I["Records by key"] --> P["Hash partition"]
    P --> A["Partition 0: 8%"]
    P --> B["Partition 1: 9%"]
    P --> C["Partition 2: 11%"]
    P --> H["Partition 3: 72% hot key"]
    H --> S["Straggler task"]
~~~

### 10.1. Signs of Skew

- Max task duration is many times higher than p50.
- One worker keeps running long after most workers finish.
- One partition shows dominant shuffle read bytes or record count.
- Spill bytes and GC concentrate on a few tasks.
- Uneven worker CPU or memory hot spots.
- Whole-stage throughput bottlenecked by the last partition.

### 10.2. Record Counts Alone Are Not Enough

Two partitions with identical record counts can differ vastly in cost:
- One side has much larger payloads.
- One key triggers a join matching millions of rows.
- A transform makes slow API calls for one record type.
- Some records involve complex state or parsing.

Inspect record count, byte size, processing time, spill, output fan-out, and downstream costs.

### 10.3. Distinguishing Skew from Insufficient Capacity

If every partition is similarly slow, worker or downstream capacity may be lacking. If only a few partitions are abnormally slow, suspect skew, hot keys, or outlier data.

Adding workers usually will not fix a key still pinned to a single partition.

## 11. Identifying Hot Keys Before Fixing

Before salting:
1. Count records per key or extract top-K heavy hitters.
2. Measure bytes per key if payload sizes vary.
3. Compare max/median/p95 partition sizes.
4. Inspect null, empty, default keys, and key normalization.
5. Correlate task duration against shuffle reads and spills.
6. Check whether keys vary over time or spike only in certain windows.

You do not need to materialize the entire dataset just to detect skew. Sampling, approximate top-K, or distribution metrics work if accuracy requirements permit.

### 11.1. Hot Keys Can Be Time-Dependent

A key may run hot only during specific hours, windows, or campaigns. Full-day averages can mask severe skew in short windows. Monitor per key/window or partition interval when possible.

## 12. Salting Keys to Split Hot Keys

Salting appends a secondary component to a key so one hot key splits across multiple subkeys.

Instead of customerId alone, use saltedKey = (customerId, shard). The shard is derived from a distributing field, such as eventId, spreading records for the same customer across shards.

~~~mermaid
flowchart TD
    H["Hot key: customer-7"] --> S["Assign salt 0..N-1"]
    S --> A["customer-7, shard 0"]
    S --> B["customer-7, shard 1"]
    S --> C["customer-7, shard 2"]
    A --> P["Partial aggregate"]
    B --> P
    C --> P
    P --> M["Remove salt and merge"]
    M --> O["Final customer-7 total"]
~~~

Salting typically requires two stages:
1. Aggregate by (key, salt).
2. Strip the salt and aggregate partial results by the original key.

### 12.1. Derive Salt from the Record, Not the Key

If salt is computed solely from customerId, every record for that customer gets the same salt and the hot key is never split.

Use eventId or another well-distributed field within the key's scope. For reproducible retries/replays, make the salt deterministic from a logical event ID.

### 12.2. Choosing Fanout

Fanout is the number of shards used to split a hot key. Too low fails to relieve skew; too high inflates partial keys, state, merge work, and metadata.

Choose fanout based on:
- Hot-key frequency.
- Available workers/partitions.
- Data volume.
- Final merge cost.
- Number of simultaneous hot keys.
- Stage memory and parallelism.

You can assign custom fanouts per hot key instead of applying one uniform factor to all keys.

## 13. Java/Beam: Two-Stage Aggregation with Salted Keys

Example using Apache Beam Java SDK to sum amounts by customer. Hot-customer events are spread across salts, aggregated per salt, then stripped of salts and merged.

~~~java
import org.apache.beam.sdk.transforms.Combine;
import org.apache.beam.sdk.transforms.DoFn;
import org.apache.beam.sdk.transforms.ParDo;
import org.apache.beam.sdk.transforms.Sum;
import org.apache.beam.sdk.values.KV;
import org.apache.beam.sdk.values.PCollection;
import java.util.Set;

record Event(String eventId, String customerId, long amountCents) {}

class AddSalt extends DoFn<Event, KV<KV<String, Integer>, Long>> {
    private final int fanout;
    private final Set<String> hotCustomerIds;

    AddSalt(int fanout, Set<String> hotCustomerIds) {
        if (fanout < 1) {
            throw new IllegalArgumentException("fanout must be positive");
        }
        this.fanout = fanout;
        this.hotCustomerIds = Set.copyOf(hotCustomerIds);
    }

    @ProcessElement
    public void process(
            @Element Event event,
            OutputReceiver<KV<KV<String, Integer>, Long>> output) {

        int salt = hotCustomerIds.contains(event.customerId())
            ? Math.floorMod(event.eventId().hashCode(), fanout)
            : 0;
        KV<String, Integer> saltedKey =
            KV.of(event.customerId(), salt);

        output.output(KV.of(saltedKey, event.amountCents()));
    }
}

class RemoveSalt extends DoFn<
        KV<KV<String, Integer>, Long>,
        KV<String, Long>> {

    @ProcessElement
    public void process(
            @Element KV<KV<String, Integer>, Long> partial,
            OutputReceiver<KV<String, Long>> output) {

        output.output(
            KV.of(partial.getKey().getKey(), partial.getValue())
        );
    }
}

// events is a PCollection<Event> created by the source transform.
PCollection<KV<KV<String, Integer>, Long>> salted = events.apply(
    "Salt customer keys",
    ParDo.of(new AddSalt(16, hotCustomerIds))
);

PCollection<KV<KV<String, Integer>, Long>> partialTotals = salted.apply(
    "Aggregate each salted key",
    Combine.perKey(Sum.ofLongs())
);

PCollection<KV<String, Long>> customerTotals = partialTotals
    .apply("Remove salt", ParDo.of(new RemoveSalt()))
    .apply(
        "Merge customer totals",
        Combine.perKey(Sum.ofLongs())
    );
~~~

This is a transform fragment; source events, pipeline options, hotCustomerIds, and sink are wired by the application. The example salts only known hot customers; normal keys use shard 0 to avoid unnecessary fanout. The value 16 is illustrative; select fanout from metrics. Ensure coders for Event and nested KV are inferred or registered properly for your runner. Event IDs must be non-null, stable, and well-distributed within each hot key; verify salt distribution on real data before fixing fanout.

Beam runners may apply partial combining for Combine transforms. Salting relieves keys that stay too hot by creating multiple logical keys before the first combine; the final combine merges partial results.

### 13.1. Why Results Remain Correct

Addition has an identity and associativity over non-overflowing integers. Each event goes to exactly one salted key; summing partials per salt and summing across salts matches summing over the original customer.

If amounts can overflow long, define a policy: Math.addExact, wider numeric types, or error handling. If events can duplicate on retry, salting does not deduplicate automatically; separate event identity and deduplication are needed.

## 14. Salting in Skewed Joins

Join skew is trickier than aggregation because each left-side record may need to match multiple right-side records.

Suppose:
- Transaction table is huge.
- Customer config table is smaller.
- One customer generates massive transaction volume.

A common strategy:
1. Split the hot customer's transactions into N salts by event ID.
2. Replicate that customer's config row across all N salts.
3. Join on (customerId, salt).
4. Strip the salt from the output.

~~~mermaid
flowchart LR
    L["Large side: hot customer events"] --> S["Add salt"]
    S --> L0["customer-7, 0"]
    S --> L1["customer-7, 1"]
    S --> L2["customer-7, 2"]
    R["Small side: customer row"] --> B["Replicate hot row"]
    B --> R0["customer-7, 0"]
    B --> R1["customer-7, 1"]
    B --> R2["customer-7, 2"]
    L0 --> J["Join on customer + salt"]
    L1 --> J
    L2 --> J
    R0 --> J
    R1 --> J
    R2 --> J
~~~

### 14.1. When Both Sides Are Large

Do not arbitrarily assign independent salts to both sides and join on (key, salt); matching records may receive different salts and fail to match.

When both sides are large, use a dedicated skew-join strategy: controlled splitting of hot-key ranges, replicating one side if feasible, skew-aware join algorithms, or a two-way design ensuring every matching pair still lands in the same partition.

If the join is many-to-many, replication can blow up output size. Check cardinality and semantics before applying.

## 15. Adaptive Skew Handling

Some engines inspect post-shuffle partition sizes and split oversized partitions into smaller tasks or apply skew-join optimizations.

Benefits:
- Cuts straggler time.
- Less manual salting logic for common workloads.
- Can adapt to shifting data distributions.

Limits:
- Dependent on engine, version, and configuration.
- Not all stateful operations can be split.
- Keys with strict state/order semantics cannot be split arbitrarily.
- Replication or splitting can increase data read.
- Adaptive optimization does not replace measuring hot keys and verifying correctness.

Inspect the execution graph after enabling adaptive features. Do not assume an optimization took effect merely because a setting was accepted.

## 16. Stateful Processing, Windows, and Ordering

Salting can alter semantics if state is defined on the original key.

Examples:
- An account has balance state where transactions must apply in order.
- A device runs a state machine transitioning by event time.
- A window holds per-key timers and triggers.
- An aggregate depends on order or cannot merge partial state.

Splitting one key across salts splits state into independent copies. Results can be wrong without a proper merge step and ordering rules.

### 16.1. When Salting Is Safe

Usually safe when:
- The aggregate has a mergeable accumulator.
- Partial results combine accurately.
- No global order is needed across all events of the key.
- Each event routes to exactly one salt per logical input.

### 16.2. When Ordering Must Be Preserved

If each key requires sequential state transitions, consider:
- Keeping one owner per key.
- Using sequence numbers and reorder buffers.
- Separating independent computation from state transitions.
- Parallelizing mergeable aggregates, then applying stateful steps in order.
- Partitioning by key and scaling up processing capacity for hot partitions.

Do not sacrifice semantics just to make worker charts look balanced.

### 16.3. Windowed Aggregation

With windows, salted keys should incorporate the window per framework semantics. Partial results merge only within the same key and same window. Preserve triggers, panes, allowed lateness, and update semantics. If sinks receive multiple panes, final merges must handle updates/retractions properly instead of adding repeated snapshots.

## 17. Null Keys, Default Keys, and Cardinality

An often-overlooked source of skew is missing-key data:
- null.
- Empty strings.
- unknown.
- A default value used for all malformed records.

If all these records map to the same key, that partition can become the hottest key of all.

How to handle:
- Validate keys early.
- Route missing-key records to a dead-letter or quarantine stream.
- Use replacement keys with clear semantics.
- Track missing/default key rates.
- Do not synthesize random keys if downstream needs to group malformed records together.

High cardinality also has a cost: too many keys inflate state, metadata, and group counts. Choose keys reflecting the true aggregation scope.

## 18. Measuring Partition and Shuffle Optimization Impact

Track before and after changes:

| Metric | What It Evaluates |
| --- | --- |
| Partition record count | Record distribution |
| Partition bytes | Actual size distribution |
| Max/median partition size | Degree of skew |
| Task duration p50/p95/max | Stragglers |
| Shuffle read/write bytes | Data movement volume |
| Shuffle spill bytes | Memory and disk pressure |
| Fetch wait time | Waiting for data from other workers |
| CPU/memory per task | Execution cost |
| GC time | Object/memory pressure |
| Output rows/bytes | Fan-out after joins/aggregates |
| Retry/failure count | Stage stability |

### 18.1. Comparing Max to Median

A simple indicator:

\[
SkewRatio = \frac{MaxPartitionBytes}{MedianPartitionBytes}
\]

If max far exceeds median, look for hot partitions or keys. This metric is a diagnostic clue, not a universal threshold for every workload.

### 18.2. Measure Both Bytes and Compute

Record counts may look balanced while byte sizes or CPU costs are skewed. A partition with huge payloads or expensive transforms can be a straggler even with average record counts.

### 18.3. Controlled Benchmarking

Hold constant:
- Input snapshot.
- Worker type/count.
- Parallelism.
- Source/sink settings.
- Cache state where possible.
- Retry policies.
- Measurement windows.

Change only one parameter group at a time. Repeat runs and compare throughput, p95/max task duration, shuffle bytes, spills, and resource costs.

## 19. Practical Optimization Workflow

A practical workflow:

1. Establish baseline: throughput, latency, shuffle, spill, worker utilization.
2. Identify slow stages or stragglers.
3. Inspect execution graphs for wide dependencies.
4. Measure key distributions and partition bytes.
5. Distinguish necessary shuffles from avoidable shuffles.
6. Try early filtering/projection and partial combines.
7. Check co-partitioning or broadcast joins.
8. If hot keys still cause skew, try salting or adaptive skew handling.
9. Re-verify correctness, ordering, window/state, and duplicate semantics.
10. Benchmark with identical inputs and resources.
11. Roll out gradually, monitoring metrics after changes.

~~~mermaid
flowchart TD
    A["Measure baseline"] --> B["Find slow stage"]
    B --> C["Inspect shuffle and partitions"]
    C --> D{"Skewed key?"}
    D -->|No| E["Reduce unnecessary shuffle"]
    D -->|Yes| F["Choose salting / split / adaptive"]
    E --> G["Validate semantics"]
    F --> G
    G --> H["Benchmark same workload"]
    H --> I{"Improved without regressions?"}
    I -->|Yes| J["Roll out gradually"]
    I -->|No| C
~~~

## 20. Common Optimization Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only raising partition count | Higher scheduling and shuffle overhead | Measure task size and worker capacity |
| Using round-robin before keyed aggregation | Same-key records scatter, requiring re-shuffle | Partition by key at grouping boundaries |
| Hash partitioning despite hot keys | Hot key still hits one partition | Partial combine, salting, or skew join |
| Using GroupByKey to compute sums | Collects all values, raising memory/shuffle | Combine/aggregate with merging |
| Repartitioning repeatedly | Creates unnecessary shuffles | Reuse compatible partitioning |
| Broadcasting overly large tables | Worker OOMs or high network cost | Measure serialized size |
| Salting by key | All same-key records still share one salt | Salt by event ID or a distributing field |
| Salting both join sides independently | Drops matching pairs | Replicate or use proper skew-join algorithms |
| Salting stateful keys | Splits state and breaks ordering | Preserve ownership or merge with semantics |
| Looking only at record counts | Misses payload/compute skew | Measure bytes, durations, spills, and CPU |
| Optimizing without a baseline | Unknown whether changes helped | Measure before/after on the same workload |
| Assuming adaptive optimization fixes everything | Skew or state semantics bugs remain | Inspect execution plans and metrics |

## 21. Practice Exercise

An e-commerce platform processes 500 million OrderEvents daily. The top 5% of large stores generate 70% of events. Pipeline:
1. Parse and validate events.
2. Join with the store info table.
3. Sum amounts by storeId and 1-minute windows.
4. Write results to the sink.

Currently, tail tasks in the join and aggregate stages run many times slower than p50; shuffle spill is high.

Tasks:

1. Identify which keys can cause skew in the join and aggregate.
2. Propose metrics to locate top-K hot keys and overloaded partitions.
3. Explain why adding workers does not necessarily resolve hot keys.
4. Choose hash/range partitioning for each step and explain.
5. Identify which transforms have wide dependencies and likely shuffle.
6. Propose filters/projections to push ahead of the join.
7. Determine whether a broadcast join works for the store table; what must be measured?
8. Design partial aggregation before shuffling if business logic allows.
9. Apply salting to hot storeIds using eventId as the salt source.
10. Pick fanout from which metrics and evaluate final merge cost.
11. If both sides of the join are large, explain why both sides cannot be salted independently.
12. Check windows, late events, triggers, and ordering after salting.
13. Compare baseline against optimized version via shuffle bytes, spills, and p95/max task duration.
14. Plan rollout and rollback if sink or memory regresses.

### Reference Guidance

- Large stores can be hot keys in both the join and aggregate; small dimension tables can be broadcast if serialized size fits memory.
- Count records, bytes, and durations per partition/key; check max/median and shuffle spills.
- Adding workers cannot split a key still pinned to one partition.
- Early filter/projection trims shuffle bytes while preserving join semantics.
- Combine/partial aggregation suits sums if accumulators merge properly.
- Salt by eventId to shard events of the same store; merge partials by storeId and window.
- For joins, if salting only the large side, replicate small-side rows across salts; two large sides need skew-aware strategies preserving all matches.
- Check allowed lateness and pane/update semantics for windowed aggregates.
- Benchmark with identical input snapshots and worker configurations; track both output correctness and resource cost.

## 22. Key Takeaways

- Partitioning dictates how data spreads; partition count is not synonymous with worker count.
- Hash partitioning suits keyed aggregations/joins but does not automatically split a hot key.
- Range partitioning supports range operations, though boundaries can introduce skew.
- Narrow dependencies typically keep locality; wide dependencies typically require data exchange.
- Shuffling costs serialization, network, disk spills, memory, merging, and scheduling.
- Early filtering/projection, partial combines, co-partitioning, and broadcasts can trim shuffles.
- Use Combine when aggregates merge; use GroupByKey when all values are genuinely needed.
- Data skew must be measured across records, bytes, task durations, spills, and key distributions.
- Salting splits hot keys into shards before merging partial results back to the original key.
- Join salting must preserve every matching pair; never salt both sides independently.
- Stateful processing, ordering, windows, and timers can make salting unsafe.
- Adaptive skew handling depends on the runner; always inspect execution plans and metrics.
- Establish baselines and benchmark identical workloads before declaring an optimization successful.

When optimizing a dataflow pipeline, determine **where data must sit together, which boundaries genuinely require shuffling, and which keys overload a single partition**. Aligning partitioning with semantics, trimming moved bytes, and splitting hot keys only when operations merge safely will boost throughput while keeping pipeline correctness intact.