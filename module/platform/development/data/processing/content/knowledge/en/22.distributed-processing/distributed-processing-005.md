# Data Transfer Between Nodes (Shuffle) and Network Cost

A sales analytics system reads millions of transactions across multiple machines. Each machine can normalize data, filter out invalid records, and compute some local statistics. Yet to compute total revenue by `categoryCode`, all contributions belonging to the same category must be combined properly, even though they originated on different machines. The step of moving data to the nodes responsible for aggregating it is commonly called a **shuffle**.

Shuffling lets `groupBy`, `join`, `dedup`, and sorting scale across machines. In return, it can generate heavy **network traffic**, serialization, disk spill, transfer wait times, memory allocation, and load imbalance. A pipeline with 100 extra workers is not necessarily faster if every worker ships data over the network to a few overloaded reducers.

In the **Distributed Processing** chapter of the **DATA_PROCESSING** module, this lesson teaches how to recognize shuffles, calculate their cost, choose partitioning, cut data movement, and verify results. Examples tie back to normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections/Stream API, while addressing batch, streaming, state, time windows, backpressure, failures, and recovery.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what a shuffle is and why it typically arises in **wide-dependency** transformations such as repartition, `groupByKey`, distributed joins, and global sorts.
2. Distinguish **logical partitioning**, **inter-process data transfer**, and **actual bytes crossing the network**.
3. Estimate record counts, bytes, messages, and shuffle latency from data size, key count, and partition count.
4. Choose hash/range partitioning and identify **hot keys**, skewed partitions, and skew.
5. Use **map-side combine** or partial aggregation to shrink shuffles for operations that merge validly.
6. Compare **repartition join**, **broadcast hash join**, **sort-merge join**, and co-partitioned join by network and memory cost.
7. Write Java 17 code simulating hash shuffles and counting inter-node bytes transferred, comparing results with and without local combine.
8. Design backpressure, spill, checkpoints, retries, and performance monitoring for large shuffles in batch/streaming/distributed systems.
9. Verify that a shuffle optimization **never alters business results**, even with duplicate records, multiple currencies, late events, and non-trivial aggregations.

## 2. What Is a Shuffle?

Suppose three source nodes hold events:

```text
Node A: PHONE=1200, PHONE=300, BOOK=500, LAPTOP=2000
Node B: PHONE=700, BOOK=400, PHONE=-100, LAPTOP=300
Node C: PHONE=1500, BOOK=100, LAPTOP=800, PHONE=200
```

The contract sums `amountCents` by **currency and category** after input normalization. The final result must be:

| Group | Record Count | Total (cents) |
|---|---:|---:|
| `(USD, PHONE)` | 6 | 3,800 |
| `(USD, BOOK)` | 3 | 1,000 |
| `(USD, LAPTOP)` | 3 | 3,100 |
| **Total** | **12** | **7,900** |

You cannot keep three separate per-node reports if users need one unified summary per group. There must be a mechanism to move records—or **mergeable local results**—to wherever each key is finalized.

### 2.1. Logical Flow of a Shuffle

```mermaid
flowchart LR
    subgraph INPUT["Source nodes"]
      A[Node A: multi-group events]
      B[Node B: multi-group events]
      C[Node C: multi-group events]
    end
    subgraph PART["Map / normalize / partition"]
      PA[Partition by group key]
      PB[Partition by group key]
      PC[Partition by group key]
    end
    subgraph REDUCE["Reducers owning keys"]
      R0[Reducer 0]
      R1[Reducer 1]
      R2[Reducer 2]
    end
    A --> PA
    B --> PB
    C --> PC
    PA --> R0
    PA --> R1
    PA --> R2
    PB --> R0
    PB --> R1
    PB --> R2
    PC --> R0
    PC --> R1
    PC --> R2
```

The arrows show **key-based routing possibilities**, not that every node sends every record to every reducer. Under **hash partitioning**, each record has one target reducer per the chosen partitioning function; records with the same key must reach the **same reducer** to aggregate properly.

### 2.2. Shuffle Does Not Mean Every Byte Crosses the Network

If the mapper and target reducer run on the same machine, or data is already appropriately partitioned, part of the data can stay **local**. Separate two metrics:

- **Shuffle logical bytes:** total bytes of records/partials crossing the repartition boundary, whether near or remote.
- **Cross-node network bytes:** bytes that actually traverse the network between nodes.

In real systems, network bytes also include framing, protocol headers, checksums, metadata, retries, compression, TLS, packet retransmissions, and copies made by storage/shuffle services. Never equate Java object size with Ethernet bytes.

## 3. Narrow vs. Wide Dependencies

Some transformations run per partition **without transferring data across partitions**:

| Operation | Typical Dependency | Can Shuffle Be Avoided? |
|---|---|---|
| `map` (code normalization, type conversion) | Narrow: each record transforms independently | Usually yes |
| `filter` valid records | Narrow | Usually yes |
| `flatMap` splitting records | Usually narrow at emission | Yes, if partition need not change |
| Local aggregation within one partition | Narrow | Yes |
| Cluster-wide `groupBy(key)` | Wide if same key spans partitions | Only if already co-partitioned suitably |
| Cluster-wide `distinct` | Usually wide | Can shrink via local dedup, yet cross-partition duplicates still require checks |
| `join` two differently keyed tables | Wide | Possible via broadcast or co-partitioning |
| Global sort | Wide/range partition + merge | Usually requires data exchange |
| Keyed window aggregate | Must bring keyed state to owner | Can skip a new shuffle if key partitioning already matches |

An API name alone does not reveal how many shuffles happen. An engine can fuse operators, reuse known partitioning, or insert exchanges for semantic correctness. **Inspect the execution/physical plan and metrics**, never guess from method names alone.

### Why Java `Stream.groupingBy` Is Not a Distributed Shuffle

`sales.stream().collect(Collectors.groupingBy(...))` builds groups **inside one JVM**. Even `parallelStream()` does not create a multi-machine system: it splits work inside one process and combines results in memory.

In distributed systems, grouping requires **routing partial results from multiple processes to the right reducers**, with serialization, communication, retries, and commits. Java Collections express local/grouping algorithms, not distributed transport and coordination.

## 4. What Comprises Shuffle Cost?

Viewed from one stage:

```text
T_shuffle ≈ T_serialize
          + T_buffer_or_spill
          + T_network_transfer
          + T_shuffle_fetch
          + T_deserialize
          + T_sort_or_merge
          + T_queue_and_backpressure
```

Components can **overlap** when an engine pipelines steps, making this a **cost map** rather than an exact sum of wall-clock latency. Stage completion time is usually governed by the slowest reducer/chunk, not the cluster mean.

| Cost Type | Symptom | What to Measure |
|---|---|---|
| Network bandwidth | Transferring too many bytes | Network rx/tx bytes/s, cross-node shuffle bytes |
| Network latency | Many tiny messages | Request/fetch counts, RTT, connection reuse |
| Serialization | Packing each record, encoding strings | CPU/record, encoded bytes, GC allocation |
| Deserialization | Decoding at reducer | CPU, allocation, schema mismatches |
| Sort / merge | Preparing reduce or sort-merge join | Sort time, run counts, reducer CPU |
| RAM / buffers | Holding mapper output and reducer input | Buffer bytes, queue depth, heap, RSS |
| Disk spill | Insufficient RAM for sort/hash | Spill bytes, disk I/O, compaction |
| Skew | One reducer receives most records | Max/median partition bytes, p99 task duration |
| Retry/failure | Task loses shuffle output and resends | Retry count, duplicate fetches, failed blocks |
| Checkpoint/state | Moving state and snapshots | State bytes, checkpoint duration, restore time |

An optimization that **cuts network bytes** while spiking compression CPU or reducer contention may fail to reduce wall time. Always evaluate **end-to-end cost**.

## 5. Estimating Traffic Before Shuffling

Notation:

- `N`: records to transfer after filtering/projection.
- `b_raw`: average wire-format bytes per raw record.
- `P`: number of mapper nodes or source partitions.
- `U_p`: distinct keys on mapper `p`.
- `b_partial`: bytes per transmitted partial aggregate.
- `r_remote`: fraction of data sent **over the network** rather than to a local reducer.

Without combine:

```text
B_raw_shuffle ≈ N × b_raw
B_raw_network ≈ B_raw_shuffle × r_remote
```

With mergeable **map-side combine**:

```text
B_combined_shuffle ≈ (SUM over p of U_p) × b_partial
```

Both formulas assume stable encoding sizes and ignore network framing, retries, and compression. If every record has a distinct key, `SUM(U_p) ≈ N`; since a partial record is often larger than a raw record, combining **can increase** byte volume. If each mapper sees millions of records across only dozens of keys, combining can slash shuffle traffic dramatically.

### 5.1. Large-Scale Example

Suppose:

```text
100,000,000 raw records
Each transmitted record ~100 bytes
100 mappers, each mapper sees 1,000 group keys
Partial SUM/COUNT per key ~32 bytes
```

Very rough estimates:

```text
Without combine:
  100,000,000 × 100 B ≈ 10 GB logical shuffle

With combine:
  100 × 1,000 × 32 B ≈ 3.2 MB logical shuffle
```

The theoretical gap is huge because each mapper collapses many same-key records into one `(sum,count)` entry. Yet if each mapper sees nearly 1 million distinct keys, the gain shrinks fast. Furthermore, the combiner consumes its own **local state**, CPU, and RAM/spill.

### 5.2. Remember Data Locality

A repartition stream routes by key to three reducers on three machines. Under balanced placement, some messages are already on the right machine; **cross-node bytes are smaller than logical shuffle bytes**. When implementing simulations, track separately:

```text
logicalShuffleBytes = sum(bytes of all repartition messages)
networkShuffleBytes = sum(bytes where sourceNode != destinationNode)
```

Real deployments may use external shuffle services, network copies for spill, or tiered storage. Measure data locality against your actual engine and deployment topology.

## 6. Hash Partitioning and Range Partitioning

### 6.1. Hash Partitioning

Common pattern:

```text
destinationPartition = floorMod(stableHash(groupKey), partitionCount)
```

With identical `groupKey`, hash function, seed, and partition count, matching records land in the same partition. This enables per-key `SUM/COUNT`, yet does not prove balanced reducers: if one key holds 70% of records, all 70% hit one reducer.

**Normalize keys before partitioning:** `"Phone"`, `"PHONE"`, and `" PHONE "` must map to one group if business rules treat them identically. If node A hashes raw strings while node B hashes trimmed strings, matching categories route to different reducers.

### 6.2. Range Partitioning

For sorting by `eventTime` or `amount`, partitions can split by value interval:

```text
P0: timestamp < 10:00
P1: 10:00 <= timestamp < 11:00
P2: timestamp >= 11:00
```

Range partitioning aids sorting, range queries, and pruning, though distribution can skew heavily if most events cluster into one hour. Sampling/histograms or empirically chosen boundaries are often needed for balance.

### 6.3. Changing Partition Counts Is Not Free

Changing `partitionCount = 8` to `16` remaps most keys' owners. In batch, that simply means repartitioning again. In stateful streaming, changing worker/partition counts requires **state migration/checkpoints/restores** while preserving ordering and offsets. Never flip the modulus live while dropping old owners' state.

Java's `String.hashCode()` is deterministic per Java's spec, yet is not a cross-language/cross-system partitioner standard. Production requires defining **byte encoding, hash algorithm, seed, null handling, key normalization, and versioning**, plus verifying compatibility during restores or historical reads.

## 7. Map-Side Combine and Partial Aggregation

Suppose a mapper sees:

```text
PHONE +1200
PHONE +300
PHONE -100
BOOK  +500
```

Shuffling raw records sends four messages. Combining locally by `(currency,category)` sends:

```text
PHONE -> (count=3, sum=1400)
BOOK  -> (count=1, sum=500)
```

The reducer receives partials from multiple mappers and merges them into the final result.

### 7.1. When Is Merging Valid?

| Aggregation | Sufficient Local State to Merge | Caveat |
|---|---|---|
| `COUNT` | Count | Deduplicate per contract before counting |
| `SUM` | Sum per unit/currency | Watch overflow; never add different currencies |
| `AVG` | Pair `(sum,count)` | Never average each mapper's AVG |
| `MIN/MAX` | Min/max under same comparator | Clarify null/tie rules |
| Exact `COUNT(DISTINCT)` | ID set or key-partitioned dedup | Summing local distinct counts double-counts |
| Approximate `COUNT(DISTINCT)` | Mergeable sketch, e.g., HLL | Only when business accepts error bounds |
| Median/p99 | Mergeable quantile sketch or external sort | Never average medians |
| Top-k | Provably sufficient local top-k candidates | Preserve tie-breakers and top-k validity |
| Event sequences / CEP | Partial match + proper order/timeouts | Cannot collapse into a simple SUM |

**Foundational condition:** merging requires **semantically sufficient state and a valid combine operator**, usually *associative*. Non-overflowing `long` addition is associative; with `double`, changing addition order alters floating-point rounding. With `BigDecimal` rounded per partial, ensure equivalence to final rounding.

### 7.2. Filter and Project Early

Stages before a shuffle should strip unneeded information:

- `filter` invalid or out-of-scope records **before** transmission.
- `map` large payloads down to needed fields: `currency`, `category`, `amount`.
- Deduplicate by ID within safe scopes; cross-partition duplicates still require global resolution.
- Partial combine for `SUM/COUNT` when key repetition is high.

Drop columns only when downstream no longer needs them: if uniqueness by `eventId` must be proven, never discard IDs before dedup finishes. If a record later undergoes a correction/group change, keeping only a sum can make retracting its old contribution impossible in streaming.

### 7.3. `groupByKey` vs. `reduceByKey` Traffic

In engines supporting them, `groupByKey` tends to send **all values for a key** to reducers, while `reduceByKey` or combiner-backed aggregations collapse records before the network. Still, engines may optimize automatically or genuinely require all values.

**Never assume every `groupingBy` can safely local-combine.** If you need all values to emit a list, run a non-mergeable algorithm, or preserve ordering, collapsing to `sum` breaks the contract.

## 8. Java 17: Simulating Raw Shuffle vs. Local Combine

The following code models **three mappers on three logical nodes**, each holding a sales list. Records are pre-normalized in cents with `currency=USD`. `GroupKey` pairs currency and category; `Math.floorMod(key.hashCode(), reducerCount)` picks the target reducer.

The simulation measures two options:

1. **Raw shuffle:** send each `Sale` as a keyed message.
2. **Local combine:** before sending, each mapper aggregates `SUM` and `COUNT` in a `HashMap<GroupKey, Stats>`, then sends one partial per local key.

For straightforward comparison, transmitted size uses an **illustrative wire format**: 4-byte framing + UTF-8 key + 8-byte amount; partials add an 8-byte count. Byte counts here are **simulated sizes**, not real measured network bytes. The code also tracks `sourceNode != destinationNode` to distinguish logical shuffles from cross-node traffic.

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class ShuffleAndCombineDemo {
    record Sale(String currency, String category, long amountCents) {}
    record GroupKey(String currency, String category) {}

    record Stats(long count, long amountCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(amountCents, other.amountCents())
            );
        }
    }

    record Traffic(
            long messages, long logicalBytes, long remoteBytes
    ) {}

    record RunResult(
            Map<GroupKey, Stats> totals, Traffic traffic
    ) {
        RunResult {
            totals = Map.copyOf(totals);
        }
    }

    static final class Counters {
        long messages;
        long bytes;
        long remoteBytes;
    }

    static GroupKey keyOf(Sale sale) {
        Objects.requireNonNull(sale);
        if (sale.currency() == null || sale.currency().isBlank()
                || sale.category() == null
                || sale.category().isBlank()) {
            throw new IllegalArgumentException(
                    "Unnormalized currency/category");
        }
        return new GroupKey(sale.currency(), sale.category());
    }

    static int reducerFor(GroupKey key, int reducerCount) {
        if (reducerCount <= 0) {
            throw new IllegalArgumentException("Reducer count must be positive");
        }
        return Math.floorMod(key.hashCode(), reducerCount);
    }

    static int encodedBytes(GroupKey key, boolean partial) {
        // Custom wire-format model for comparison.
        String serializedKey = key.currency() + "|" + key.category();
        int keyBytes = serializedKey.getBytes(
                StandardCharsets.UTF_8).length;
        int framing = 4;
        int sumBytes = Long.BYTES;
        int countBytes = partial ? Long.BYTES : 0;
        return Math.addExact(
                Math.addExact(framing, keyBytes),
                Math.addExact(sumBytes, countBytes));
    }

    static void send(
            int sourceNode,
            GroupKey key,
            Stats stats,
            boolean partial,
            Map<Integer, Map<GroupKey, Stats>> destinations,
            Counters counters,
            int reducerCount
    ) {
        int dest = reducerFor(key, reducerCount);
        int bytes = encodedBytes(key, partial);
        counters.messages = Math.addExact(counters.messages, 1L);
        counters.bytes = Math.addExact(counters.bytes, bytes);
        if (sourceNode != dest) {
            counters.remoteBytes =
                    Math.addExact(counters.remoteBytes, bytes);
        }

        // Represents sending a message to the reducer.
        destinations.computeIfAbsent(dest, ignored -> new HashMap<>())
                .merge(key, stats, Stats::plus);
    }

    static RunResult run(
            List<List<Sale>> nodes, boolean localCombine
    ) {
        int reducerCount = nodes.size(); // One reducer/node in demo.
        if (reducerCount == 0) {
            throw new IllegalArgumentException("Missing source nodes");
        }

        Map<Integer, Map<GroupKey, Stats>> reducers =
                new TreeMap<>();
        Counters counters = new Counters();

        for (int nodeId = 0; nodeId < nodes.size(); nodeId++) {
            List<Sale> sales = nodes.get(nodeId);
            if (localCombine) {
                Map<GroupKey, Stats> partial = new HashMap<>();
                for (Sale sale : sales) {
                    partial.merge(
                            keyOf(sale),
                            new Stats(1L, sale.amountCents()),
                            Stats::plus
                    );
                }
                for (var entry : partial.entrySet()) {
                    send(nodeId, entry.getKey(), entry.getValue(),
                            true, reducers, counters, reducerCount);
                }
            } else {
                for (Sale sale : sales) {
                    send(nodeId, keyOf(sale),
                            new Stats(1L, sale.amountCents()),
                            false, reducers, counters, reducerCount);
                }
            }
        }

        // Each key belongs to one reducer. Merging reducer maps
        // here is solely for display inside a single-process demo.
        Map<GroupKey, Stats> result = new HashMap<>();
        for (Map<GroupKey, Stats> reducer : reducers.values()) {
            reducer.forEach((key, stats) ->
                    result.merge(key, stats, Stats::plus));
        }

        return new RunResult(result, new Traffic(
                counters.messages, counters.bytes, counters.remoteBytes));
    }

    static List<List<Sale>> exampleNodes() {
        return List.of(
                List.of(
                        new Sale("USD", "PHONE", 1200),
                        new Sale("USD", "PHONE", 300),
                        new Sale("USD", "BOOK", 500),
                        new Sale("USD", "LAPTOP", 2000)
                ),
                List.of(
                        new Sale("USD", "PHONE", 700),
                        new Sale("USD", "BOOK", 400),
                        new Sale("USD", "PHONE", -100),
                        new Sale("USD", "LAPTOP", 300)
                ),
                List.of(
                        new Sale("USD", "PHONE", 1500),
                        new Sale("USD", "BOOK", 100),
                        new Sale("USD", "LAPTOP", 800),
                        new Sale("USD", "PHONE", 200)
                )
        );
    }

    static List<List<Sale>> repeatEachNode(
            List<List<Sale>> nodes, int times
    ) {
        if (times <= 0) {
            throw new IllegalArgumentException("times must be positive");
        }
        List<List<Sale>> copies = new ArrayList<>();
        for (List<Sale> node : nodes) {
            List<Sale> repeated = new ArrayList<>();
            for (int n = 0; n < times; n++) {
                repeated.addAll(node);
            }
            copies.add(List.copyOf(repeated));
        }
        return List.copyOf(copies);
    }

    static void assertEquivalent(
            RunResult raw, RunResult combined
    ) {
        if (!raw.totals().equals(combined.totals())) {
            throw new AssertionError(
                    "Raw shuffle and combine produced different totals");
        }
    }

    public static void main(String[] args) {
        List<List<Sale>> nodes = exampleNodes();
        RunResult raw = run(nodes, false);
        RunResult combined = run(nodes, true);
        assertEquivalent(raw, combined);

        GroupKey phone = new GroupKey("USD", "PHONE");
        GroupKey book = new GroupKey("USD", "BOOK");
        GroupKey laptop = new GroupKey("USD", "LAPTOP");
        if (!raw.totals().get(phone).equals(new Stats(6, 3800))
                || !raw.totals().get(book).equals(new Stats(3, 1000))
                || !raw.totals().get(laptop).equals(new Stats(3, 3100))) {
            throw new AssertionError("Expected statistics mismatch");
        }

        System.out.println("rawMessages="
                + raw.traffic().messages());
        System.out.println("combinedMessages="
                + combined.traffic().messages());
        System.out.println("rawBytes="
                + raw.traffic().logicalBytes());
        System.out.println("combinedBytes="
                + combined.traffic().logicalBytes());

        List<List<Sale>> large = repeatEachNode(nodes, 1000);
        RunResult bigRaw = run(large, false);
        RunResult bigCombined = run(large, true);
        assertEquivalent(bigRaw, bigCombined);

        System.out.println("bigRawMessages="
                + bigRaw.traffic().messages());
        System.out.println("bigCombinedMessages="
                + bigCombined.traffic().messages());
        System.out.println("bigRawBytes="
                + bigRaw.traffic().logicalBytes());
        System.out.println("bigCombinedBytes="
                + bigCombined.traffic().logicalBytes());

        Comparator<GroupKey> order =
                Comparator.comparing(GroupKey::currency)
                        .thenComparing(GroupKey::category);
        Map<GroupKey, Stats> sorted = new TreeMap<>(order);
        sorted.putAll(raw.totals());
        sorted.forEach((key, stats) ->
                System.out.println(key + " -> " + stats));
    }
}
```

Summary output with the defined encoding sizes:

```text
rawMessages=12
combinedMessages=9
rawBytes=252
combinedBytes=261

bigRawMessages=12000
bigCombinedMessages=9
bigRawBytes=252000
bigCombinedBytes=261
```

On the small set, **combine sends fewer messages yet more bytes**: each partial must carry `count`, so 9 partial messages exceed 12 raw messages. When repeating the dataset 1,000 times with the same groups, 12,000 records collapse into nine partials across three mappers, dropping from 252,000 to 261 bytes **under the illustrative wire model**.

Group totals and counts remain **identical** after combining. The code also computes `remoteBytes` when source and destination differ, though it does not print it directly because that depends on the chosen hash and topology. For exploration, print `raw.traffic().remoteBytes()` and `combined.traffic().remoteBytes()`.

### 8.1. Important Demo Limitations

- This is a **single-JVM** simulation without sockets or MapReduce/Spark/Flink. Byte counts are **illustrative wire-format sizes**, not real throughput/CPU/network measurements.
- Each record is treated as a valid contribution; there is no `eventId`, no duplicates, and normalization is complete. Repeating records 1,000 times means **1,000 distinct valid occurrences**, not duplicate ID replays. Production must deduplicate separately if required.
- Java's `record GroupKey` derives `equals/hashCode` from its fields, yet cross-machine partitioners need a stable specification. The demo uses `hashCode()` only for reproducibility **within the same Java code**.
- `Map.merge` with `Stats::plus` suits `COUNT` and integer `SUM` with `Math.addExact`. Do not apply verbatim to `AVG`, median, top-k, distinct, or ordered corrections.
- Map-side combine in the demo holds all local keys in `HashMap`; with huge key counts, account for memory/spill and partial size caps.
- Sample data shares `USD` and cents. Never add `USD` and `VND` without a conversion rule; keep `currency` in the group key when needed.
- `repeatEachNode` merely illustrates how key-repetition density affects data volume; it does not measure performance or reflect every real distribution.
- The `reducers` structure gathers all state in one simulating process; real distributed systems span machines, concurrent attempts, and network faults.
- Real systems use distinct compression/chunking/framing, so **measure real network bytes** and reconcile against modeled traffic.

## 9. Repartition Join: When Must Both Sides Shuffle?

Suppose `Orders(orderId, productId, amount)` sits on workers by day, while `Products(productId, category)` sits on workers by storage region.

To join on `productId`, if neither side is partitioned by `productId`, one option is:

```text
Orders   -- hash(productId) --> Join partition 0..P-1
Products -- hash(productId) --> Join partition 0..P-1
```

Here, both sides may need to transfer data. Preliminary transfer cost scales with **the size of data remaining after filtering/projection**, not necessarily the full raw files.

### 9.1. Co-Partitioned Join

If both inputs are already partitioned by the same key, same hash function, same partition count, and compatible state/sort guarantees, the engine **can** join locally without a fresh full shuffle.

Co-partitioning only eliminates **data transfer**: reading, building hash tables, sorting, handling skew, and fan-out costs remain. Also verify partition metadata, schemas, null/collation rules, and partitioner versions.

### 9.2. Broadcast Hash Join

If `Products` is very small and normalized, **broadcast copies** to every worker processing Orders:

```mermaid
flowchart LR
    D[Small Products] --> B1[Broadcast to Worker 1]
    D --> B2[Broadcast to Worker 2]
    D --> B3[Broadcast to Worker 3]
    A1[Orders shard 1] --> B1
    A2[Orders shard 2] --> B2
    A3[Orders shard 3] --> B3
    B1 --> R1[Join output 1]
    B2 --> R2[Join output 2]
    B3 --> R3[Join output 3]
```

Benefit: avoids moving the large Orders table. Cost: sending the **small table to multiple workers**, holding copies in memory, and refreshing when the table updates.

If the reference table is `D` bytes across `W` workers, total payload memory across workers is roughly `W × D` bytes when each holds a full copy, excluding object/cache/serialization overhead. Network broadcast can use tree distribution, caching, or locality; do not assume every byte streams point-to-point from one machine.

Broadcast suits only **truly small tables** relative to RAM with consistent versioning. A "small 1 GB" table is not small across hundreds of workers with tight RAM or large existing keyed state.

### 9.3. Sort-Merge Join vs. Hash Join

| Strategy | Notable Conditions / Costs | Typical Use Case |
|---|---|---|
| Repartition hash join | May shuffle both sides, build/probe hash table | Large data, reasonably balanced keys |
| Broadcast hash join | Ships small table, RAM scales by worker count | One side small enough; large side stays put |
| Sort-merge join | Range/hash repartition, sort then merge | Large inputs where sort/spill helps or inputs are pre-sorted |
| Co-partitioned join | Avoids new shuffle, needs matching partition metadata | Both sides already share key/partitioning |

**Pick join strategies after checking cardinality.** If `Products` unexpectedly holds two rows for the same `productId`, every matching order duplicates even without a broken shuffle. Cutting network bytes does not fix unintended many-to-many data.

## 10. Data Skew and Hot Keys: Why One Reducer Lags

Hash partitioning routes **all records of the same key** to the same reducer. If one category accounts for 60% of events, the reducer owning that key processes most of the data. Other reducers finish early while the stage waits on the slowest one.

```text
Reducer 0: 70,000,000 records   <-- hot partition
Reducer 1:  8,000,000 records
Reducer 2: 12,000,000 records
Reducer 3: 10,000,000 records
```

**Scaling from 4 to 40 reducers does not split a hot key** if the partitioner still maps the whole key to one reducer. It may only create many nearly empty partitions.

### 10.1. Detecting Skew

Measure per partition/task:

- Record counts and bytes sent/received.
- Shuffle fetch wait time, CPU time, and wall time.
- Distinct key count and largest state size per key.
- Disk spill bytes, GC, and peak memory.
- `maxPartitionBytes / medianPartitionBytes` ratio.
- Top hot keys via sampling/sketches or cardinality-safe metrics.

Never rely solely on **cluster-wide averages**: one 70-million-record reducer is masked by 39 idle ones.

### 10.2. Hot-Key Salting for `SUM/COUNT`

For mergeable aggregations, append a **salt/shard** to hot keys at the local stage:

```text
PHONE, shard=0 -> partial 1
PHONE, shard=1 -> partial 2
PHONE, shard=2 -> partial 3
PHONE, shard=3 -> partial 4

Final reduce by PHONE:
  SUM(partial sums), SUM(partial counts)
```

A hot key spreads across multiple partial workers, and the final reducer merges just a few partials instead of reading tens of millions of raw records. However:

- **Two-stage aggregation** is mandatory; never omit the final combine.
- Ensure every record contributes to exactly one shard in stage one.
- Salting increases intermediate keys and state; salt values need a stable contract.
- For `distinct`, median, or non-mergeable ops, pick another state/algorithm.
- If sharding by ID while source replays contain duplicates, dedup per contract still applies.

### 10.3. Join Salting Differs from Aggregate Salting

If both sides of a join are salted **independently**, matching pairs can receive different salts and **miss each other**. For a hot key in a one-to-many join, you can shard the large side and **controlled-replicate the small side** to those shards, then deduplicate outputs properly. Replication balances load yet **increases network and RAM**; if a true many-to-many join has `m × n` fan-out, no repartitioning trick removes the required output volume under full semantics.

## 11. Choosing Reducer Count and Partition Size

Too few reducers:

- Each reducer receives many bytes, increasing RAM/spill and straggler delays.
- Hot keys stand out more severely.
- Harder to utilize multi-node CPU/network.

Too many reducers:

- Many empty or tiny tasks; scheduler/metadata overhead climbs.
- Many small shuffle blocks and fetch requests.
- More small files, checkpoint metadata, and coordination cost.
- Partial results merge across more steps, potentially adding state/CPU.

### Starting Heuristic

One way to pick a candidate reducer count from **target bytes per partition**:

```text
P_candidate ≈ ceil(totalShuffleBytes / targetBytesPerPartition)
```

For example, if `40 GiB` of logical shuffle remains after filtering/projection, targeting `256 MiB`/partition:

```text
40 GiB / 256 MiB = 160 partitions
```

**160 is only a benchmark candidate**, not an optimal config. Factor in real slots, memory/reducer, key distribution, spill levels, shuffle fetch overhead, and sink capacity. If one key alone occupies 20 GiB, even `160` hash partitions still leave one reducer holding nearly 20 GiB for that key.

### Choose by Skew, Not Just Count

Inspect **p50/p95/p99/max partition bytes**. A uniform 40 GiB dataset behaves completely differently from 40 GiB where one key takes 60%. Use adaptive partition coalescing, skew splitting, or salting **when supported by the framework and computation semantics**.

## 12. Compression, Batching, Serialization, and Spill

### 12.1. Compression Trades CPU for Network/Disk

Compressing shuffle blocks shrinks network bytes yet spends CPU compressing/decompressing and sometimes extra RAM buffers. When the network bottlenecks, gains can be large; when CPU is saturated, adding compression can slow the stage.

Measure:

```text
compressionRatio = uncompressedBytes / compressedBytes
CPU cost per compressed MB
Network transfer time saved
Decompression throughput
```

Never generalize from a small sample's compression ratio if real data contains pre-compressed payloads, short strings, shifting entropy, or changing batch sizes.

### 12.2. Many Tiny Messages

Sending 10 million records in 10 million individual requests incurs far more framing/connection/latency overhead than sending reasonably batched blocks. Overly large blocks, however, require RAM buffers, raise tail latency for the last records, and make retries expensive.

Configure:

- Block/batch sizes by both **bytes and record count**.
- **Max wait** bounds so low-traffic streams do not stall waiting to fill blocks.
- Caps on **in-flight** blocks/requests.
- Outstanding byte quotas across mappers, shuffle service, and reducers.

### 12.3. Spill When RAM Is Insufficient

A reducer sorting or merging more data than its RAM budget can write runs/buckets to disk and merge them later. Spill prevents OOM at the cost of extra I/O, temp files, and recovery complexity.

**Never forbid spill by raising heap indefinitely.** Measure spill bytes, spill counts, disk bandwidth, and sort time; bound heap/state to protect co-located workloads. With object storage or remote shuffle, spill can also add network traffic.

## 13. Differences Across Batch, Streaming, and Distributed Execution

### 13.1. Bounded Batch

In batch, inputs divide into immutable files/partitions. A typical flow:

```text
Read -> filter/project -> local combine
     -> shuffle by groupKey
     -> final reduce
     -> commit output partitions
```

Design considerations:

- Read files in one pass, build per-partition partials, then shuffle.
- On failure, retrying a task may re-emit shuffle blocks; reducers/outputs must uphold semantics.
- Final results publish only from a consistent committed partition/unit set.
- Sort/shuffle may spill to disk; manage temp files and source replayability.
- Verify no records are dropped in filters or double-counted on retries.

### 13.2. Stateful Streaming

In streaming, keyed repartitioning routes events to keyed state owners. Streams being joined typically must **`keyBy` the same key**, yet:

- Source partitions can deliver events out of event-time order.
- Watermarks and allowed lateness decide when window/join state is evicted.
- Hot keys can overload one task and hold back the stage's watermark.
- Backpressure at shuffle receivers slows upstream and builds broker backlog.
- Checkpoints must persist keyed state alongside source positions/timers; rescaling requires migrating state.

**Shuffling does not fix late data or replays.** Events arriving past final watermarks follow late-data policies; duplicate IDs need dedup/idempotency. Fewer network bytes never prove processing correctness.

### 13.3. Distributed Execution and Remote Shuffle

In multi-node clusters, evaluate:

- Aggregate network speed and inter-rack/inter-zone bandwidth.
- Connection counts and reducer fetch requests.
- Whether shuffle services use local disk, shared storage, or remote object stores.
- Data placement and topology: cross-node/cross-rack/cross-zone transfers have different costs.
- Network retries after task failures; speculative tasks can produce duplicate work.
- Autoscaling effects: adding workers increases broadcast copies and state transfers.

**Do not plug all shuffle traffic into a naive "`N × record bytes`" formula and call it your network bill.** Inspect actual transport/cloud bytes, replication, compression, storage tiers, and retries per deployment.

## 14. Backpressure and Resource Budgets for Shuffles

Suppose each mapper produces `10,000 records/s` while total receivers handle `6,000 records/s`. Intermediate queues grow if sources keep pushing at full speed.

```text
backlogGrowth ≈ inputRate - outputRate
              = 4,000 records/s
```

With `20,000 records` of buffer space, it fills ideally in `5 seconds` without upstream throttling. Increasing the buffer to 200,000 merely delays filling to 50 seconds; it adds zero reducer capacity.

A safe shuffle system needs:

1. Limits on **outstanding blocks/records** and **outstanding bytes** at mappers.
2. Limits on concurrent fetches/requests at reducers.
3. Backpressure when reducers saturate, never unbounded JVM queues.
4. Spill or durable queues to absorb long bursts, with quotas and cleanup plans.
5. Monitoring for queue wait, network lag, spill, GC, and watermark lag (in streaming).
6. Retry-storm protection with backoff and attempt caps on network/shuffle errors.

In multi-stage pipelines, ensure **backpressure propagates end-to-end**. Bounding one queue is futile if an earlier stage still holds hundreds of thousands of `Future` tasks or unbudgeted payload copies.

### Output Cost Can Also Be the Bottleneck

Even with a fast shuffle, if reducers emit 100 million output rows into a database capped at 10,000 rows/s, the pipeline stays slow. Measure **actual sink commit speed** and use idempotent/transactional writes. Never ack the source before data is durably stored per your chosen guarantee.

## 15. Correctness Before and After Optimization

A good optimization preserves **semantics**, not just traffic.

### 15.1. Invariants for `SUM/COUNT`

When every valid event counts once:

```text
finalSum(group)
  = SUM(amountCents of events with that groupKey)

finalCount(group)
  = COUNT(valid events with that groupKey)

SUM across groups of finalCount = valid event count
SUM across groups of finalSum   = valid total amount
```

Compare:

```text
Sequential exact baseline
       ==
Raw shuffle
       ==
Local combine + shuffle + final combine
```

With multiple currencies, **reconcile per currency** instead of summing meaningless mixes of USD and VND. With `double` or rounding, define equivalence tolerances upfront before testing.

### 15.2. Operations Without Simple Invariants

| Case | Why It Is Tricky |
|---|---|
| `COUNT(DISTINCT)` | One ID spans mappers; summing local counts double-counts |
| Updates/deletes | Must retract old contributions or rebuild groups properly |
| One-to-many join | Fan-out may be valid or a cardinality bug |
| `FIRST/LAST` | Needs business ordering and tie-breakers, not network arrival order |
| Sliding window | One event can contribute to multiple windows per contract |
| Session window | Late events can merge already-emitted sessions |
| CEP | Requires pattern state and event-time ordering, not just shared keys |
| Approximate sketches | Needs compatible merge operators and accepted error bounds |

### 15.3. Dedup Must Have the Right Scope

Suppose event E-7 appears on two nodes due to retry. If each mapper deduplicates locally on its own node, both still forward E-7 to the reducer. You must **deduplicate by ID across the entire job** or rely on suitable source/sink idempotency guarantees before claiming each event contributes once.

Conversely, if two distinct events share an `orderId` as two valid revisions, never drop one just because the join/aggregate key matches. Distinguish group keys, business keys, event IDs, and source revisions.

## 16. Retries, Checkpoints, and Rescaling: Shuffles Under Failure

### 16.1. Mapper Dies After Sending Partial Output

A mapper may ship shuffle blocks and then crash before the coordinator records completion. On retry, blocks can be re-sent. Depending on the engine, shuffle frameworks use attempt IDs and commit protocols to accept only valid blocks; custom applications need equivalent mechanisms.

**Never assume the network delivers each message once.** If a reducer adds partials before detecting duplicates, events can be counted multiple times.

### 16.2. Reducer Dies After Writing to Sink

A reducer may write group totals yet lose connectivity before committing its checkpoint/marker. On retry, if the sink applies `total = total + partial` non-idempotently, totals inflate.

Solutions depend on the sink:

- Conditional upserts keyed by **output key + version/attempt**.
- Atomic commits of output and marker in one transaction.
- Per-attempt staging, verification, then atomic publication.
- Keyed idempotency and consistent source snapshots.

A state checkpoint alone does not create a transaction between a source and an external database.

### 16.3. Rescaling Keyed State

Changing worker counts can change key owners, requiring **state migration**:

```text
checkpoint keyed state + source positions
    -> redistribute state per new mapping
    -> restore on new workers
    -> resume events at matching key/offset
```

Never just update `hash(key) mod newWorkerCount` and start with empty state; that loses dedup history, pending join events, or window accumulators. State transfer itself is a major traffic burst even during light event rates.

### 16.4. Watermarks and Backpressure

A slow hot-key reducer can hold back event-time watermarks, keeping window/join state alive longer. If a "RAM-saving" fix forces watermarks ahead artificially, valid events from the slow partition get dropped as too late. Fix the bottleneck, distribute load provably, or throttle the source—**never break the time contract**.

## 17. Benchmarking Plan and Operational Observability

### 17.1. Controlled Comparisons

Test strategies against the same source snapshot:

1. **Baseline:** repartition raw records by key.
2. **Early filter/project:** drop unneeded records and narrow rows before shuffle.
3. **Local combine:** compute partial `SUM/COUNT` on mappers.
4. **Tune reducer count:** adjust partition counts methodically.
5. **Handle skew:** apply salting/two-stage reduce on hot keys.
6. **Switch join strategy:** broadcast small tables or co-partition where valid.

At every step, keep **the same valid inputs and logic version**, comparing final per-key outputs. If live sources mutate between benchmarks, costs and outputs are no longer fairly comparable.

### 17.2. Metrics to Measure

| Metric | Meaning |
|---|---|
| `shuffle_records_written/read` | Records routed/fetched |
| `shuffle_logical_bytes` | Data crossing the shuffle boundary |
| `shuffle_remote_bytes` | Bytes truly crossing hosts/zones |
| `shuffle_compressed_bytes` | Compression effectiveness |
| `shuffle_fetch_wait_p95/p99` | How long reducers wait for blocks |
| `shuffle_spill_bytes` | Memory/sort pressure |
| `shuffle_blocks` / `fetch_requests` | Tiny-chunk overhead |
| `partition_bytes_max/median` | Skew across reducers |
| `hot_key_frequency` | Whether a key dominates data |
| `mapper_combine_ratio` | Raw records / emitted partial records |
| `task_wall_time_p95/p99` | Stragglers delaying stages |
| `cpu_usage` / `gc_pause` | Serialization/merge/combiner CPU cost |
| `network_utilization` | Whether links saturate |
| `state_bytes` / `checkpoint_duration` | Streaming/state overhead |
| `backpressure_time` / `queue_depth` | Load exceeding downstream capacity |
| `retry_count` / `failed_shuffle_blocks` | Failures causing rework |
| `sink_commit_latency` | Whether the sink actually commits quickly |
| `reconciliation_diff` | Result drift after optimization |

Never attach raw `customerId` or `orderId` as metric labels due to extreme cardinality. Sample top hot keys safely and use audit logs to inspect specific records.

### 17.3. Read Metrics Both Cluster-Wide and Per Partition

A stage might move 10 GB total quite fast while one reducer stalls for 30 minutes. When diagnosing, inspect:

- Total network bytes for overall cluster transfer cost.
- Max/median reducer bytes to spot skew.
- Per-task fetch, sort, spill, merge, and sink durations.
- Idle worker count while the stage waits on one straggler.
- Local/remote byte ratio to evaluate data locality.

Never conclude "network is the bottleneck" just from large shuffle bytes; deserialization CPU or disk spill may be the real constraint.

## 18. Common Mistakes

1. **Thinking shuffle copies all data to every reducer.** Hash repartitioning picks one destination per record; broadcast is what replicates broadly.
2. **Equating logical shuffle bytes with network bytes.** Some transfers stay local, while framing, retries, and compression change actual wire volume.
3. **Shuffling before filtering/projecting.** Ships large unused payloads.
4. **Using `groupByKey` retaining all raw values when only `SUM/COUNT` is needed.** Misses local combine opportunities.
5. **Enabling combiners for every aggregation.** AVG, distinct, median, top-k, and updates/deletes require specialized merge state.
6. **Believing local combine always cuts bytes.** With near-unique keys, partial metadata can raise traffic.
7. **Skipping key canonicalization before hashing.** Equivalent aliases land on different groups/reducers.
8. **Raising reducer count to fix a single hot key.** The key still routes to one owner under raw key hashing.
9. **Salting both sides of a join independently.** Valid matching pairs miss each other.
10. **Broadcasting a "small" reference table without multiplying by worker count.** Memory copies and refresh costs can explode.
11. **Checking only average throughput and ignoring the slowest task.** One straggler governs stage completion.
12. **Leaving in-flight bytes and shuffle fetch queues unbounded.** RAM, disk spill, and GC grow uncontrolled.
13. **Treating network retries as non-duplicating.** Partial outputs can be added multiple times.
14. **Changing partition count without migrating keyed state.** Dedup/joins/windows lose state.
15. **Summing money in `double` and expecting bit-identical order independence.** Floating-point rounding depends on reduction order.
16. **Summing mixed currencies or local distinct counts.** Business results are wrong despite clean technical shuffles.
17. **Using `parallelStream()` in one JVM to estimate cluster network cost.** That API has no distributed transport.
18. **Dropping events when receivers fill to save bytes.** Turns load throttling into silent data loss.
19. **Changing join partitioning while forgetting source/sink versions.** Replays and rescales become non-reproducible.
20. **Optimizing speed without reconciliation.** Results break via duplicates, join fan-out, or late events despite lower network usage.

## 19. Practice Exercises

**Exercise 1 — Classifying operations.** In `parse → normalize → filter → groupBy → join → sort`, which steps are usually narrow dependencies and which usually need wide dependencies/shuffles? Give a case where pre-existing partitioning avoids shuffling.

**Exercise 2 — Computing raw traffic.** A job has 50 million records at 120 bytes each after projection. Estimate logical shuffle bytes for raw transfer; distinguish that from real cross-node bytes.

**Exercise 3 — Map-side combine.** There are 80 mappers, each seeing 500 keys; a partial `SUM/COUNT` transmits 40 bytes, a raw record is 100 bytes, and total records are 100 million. Estimate traffic under both plans and state your assumptions.

**Exercise 4 — When combine hurts.** Each mapper sees 100,000 records across 99,000 distinct keys. If partials add an 8-byte count while raw records only need amount, why can combine cost more network? What extra costs should you measure?

**Exercise 5 — Java.** In `ShuffleAndCombineDemo`, print `remoteBytes` for both plans. Verify result invariants when repeating the dataset and varying reducer counts and group keys methodically.

**Exercise 6 — Hash partitioning.** Why can `hash("Phone")` and `hash("PHONE")` hit different reducers? Design a canonicalization rule applied uniformly across nodes.

**Exercise 7 — Reducer count.** You have 40 GiB of logical shuffle and want to try 256 MiB/partition. Compute the initial partition count. If one key occupies 20 GiB, why does doubling reducers still fail to remove the straggler?

**Exercise 8 — Hot keys.** PHONE accounts for 60% of events under `SUM/COUNT`. Design salted two-stage aggregation and verify final partial merging; which cases cannot merge so simply?

**Exercise 9 — Joins.** Orders is 1 TiB, Products is 20 MiB, and there are 200 workers. Compare repartitioning both tables vs. broadcasting Products, estimate raw copy RAM (excluding overhead), and note each approach's limits.

**Exercise 10 — Many-to-many join.** One key has 50,000 left rows and 30,000 right rows, all matching. Compute output pairs under full inner join and explain why higher network bandwidth alone cannot erase output cost.

**Exercise 11 — Average.** Mapper A has `(sum=100,count=2)`, mapper B has `(sum=900,count=9)`. Compute the true AVG and explain why averaging the two local AVGs fails.

**Exercise 12 — Distinct.** A customer appears on two mappers. Why does summing local `COUNT(DISTINCT customerId)` overcount? Propose exact set union or an acceptable mergeable sketch.

**Exercise 13 — Shuffle and backpressure.** Mappers produce 10,000 records/s, reducers handle 6,000 records/s, and buffer capacity is 20,000 slots. Compute ideal fill time without throttling; design backpressure signals and spill.

**Exercise 14 — Checkpoints.** A keyed stream scales from 8 to 16 workers. Which state/offset/timer components must be snapshotted, migrated, and restored so joins/dedup/windows remain accurate?

**Exercise 15 — Retries.** A reducer writes its result yet the client times out before receiving ACK. The mapper/task resends the partial. Contrast idempotent upsert against unkeyed delta addition; design duplicate prevention.

**Exercise 16 — Compression.** Uncompressed shuffle is 100 GiB; compressed is 25 GiB while compression/decompression CPU rises. Propose measurements to decide whether to enable compression at 95% CPU.

**Exercise 17 — Results by currency.** Two nodes send USD and VND events in the same category. What goes wrong if the reducer `groupBy` uses category alone? Design `GroupKey(currency, category)` and reconcile against the source.

**Exercise 18 — Distributed/CEP.** A per-user login stream repartitions across workers. Why can arbitrarily salting a hot user break a `FAILED → SUCCESS` pattern? Explain how to preserve ordering and state.

**Exercise 19 — Benchmarking.** Prepare a comparison matrix for raw shuffle, early filter/project, combine, broadcast, and salting on the same snapshot; pick performance metrics and business invariants to compare.

**Exercise 20 — Failure testing.** Intentionally kill one mapper before shuffle finishes and one reducer after sink write. Explain how to confirm zero lost or duplicated records despite block retransmissions.

### Hints for Exercises 3 and 7

For Exercise 3, under the theoretical model:

```text
Raw:     100,000,000 × 100 B = 10,000,000,000 B
Combine: 80 × 500 × 40 B     =      1,600,000 B
```

The gain assumes 500 keys/mapper and mergeable `SUM/COUNT`, excluding overhead, compression, and cross-node transfer ratio.

For Exercise 7:

```text
40 GiB = 40 × 1024 MiB
P ≈ ceil(40 × 1024 / 256) = 160
```

If one key takes 20 GiB, key-based hashing still sends all 20 GiB to one reducer; analyze skew and adapt the aggregation/join method instead of only raising `P`.

## 20. Key Takeaways

**Shuffling is the price of bringing related data together for accurate computation**, yet that price varies dramatically by partitioning, key cardinality, operation semantics, and topology. Look beyond node or record counts: measure logical shuffle bytes, cross-node bytes, block counts, serialization, network, spill, skew, stragglers, and sink costs.

In **DATA_PROCESSING**, **filter and project early**, use **map-side combine** for operations with valid merge state, consider broadcasting small tables and co-partitioned joins when prerequisites hold, and handle hot keys with semantics-preserving techniques. When tuning batch or streaming, manage in-flight bytes, backpressure, retries, checkpoints, and keyed-state migration. **Every network optimization must reconcile against accurate results by key, currency, time, and data version**, because a faster shuffle that double-counts or drops events is not a better pipeline.
