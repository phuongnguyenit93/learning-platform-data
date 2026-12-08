# Measuring Performance with Representative Data and Operation Workloads

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we choose data structures based on invariants, required operations, and time and memory costs. Once we have candidates such as an array, linked list, hash table, search tree, or heap, Big-O analysis helps rule out clearly unsuitable options. However, to decide for a specific application, we must also measure performance with **representative data and operation workloads**.

A useful benchmark must answer the question: which structure performs better under the workload the system actually encounters? If test data is too small, keys are too easy to hash, every query repeats a single element, or only an isolated operation is measured, results can differ drastically from production.

## 1. Big-O Does Not Replace Measurement

Big-O describes how step counts grow with input size in an abstract model. It helps compare growth trends, but it does not directly tell us the execution time on a specific machine.

For example:

- A dynamic array has O(1) indexed access, but inserting in the middle requires shifting O(n) elements.
- A doubly linked list has O(1) insertion/deletion given a node, but finding a node by value takes O(n).
- A hash table has expected O(1) lookup, but performance depends on hash function quality, load factor, collisions, and data size.
- A balanced search tree has O(log n) search, but each step may follow a pointer to another memory region, causing cache misses.
- A heap retrieves the highest-priority element in O(1) and inserts/removes the top in O(log n), but does not support efficient arbitrary key lookup without a secondary index.

In practice, memory allocation cost, data contiguity, CPU caches, garbage collection, synchronization locks, and storage systems can strongly affect runtime. Therefore, theoretical analysis must be combined with controlled measurement.

Do not use a single benchmark number to dismiss Big-O. An array may outperform a linked list at many moderate sizes due to locality, yet when insertion/deletion operations and access patterns change, the result can reverse. Measurements are only meaningful within the scope of the tested workload, environment, and implementation.

## 2. Start from the Application Workload

A workload is the set of operations an application performs along with their frequencies, order, and corresponding inputs. Before writing a benchmark, describe the workload with concrete questions:

1. How many elements are stored? Does the size grow over time or stay stable?
2. What is the ratio of reads, inserts, updates, and deletes?
3. Are accesses by key, index, order, range, or priority?
4. Are there repeated accesses to the same group of elements?
5. Is data inserted in ascending, descending, random, or batched order?
6. Are there duplicate keys, hash collisions, large values, or variable-sized elements?
7. Do one or multiple threads access it concurrently? What is the expected contention?
8. Does the application typically run with data fitting in CPU cache, RAM, or read from storage devices?

A simple workload can be described as follows:

| Component | Example Workload |
|---|---|
| Size | 10,000, 100,000, and 1,000,000 elements |
| Operations | 70% lookups, 20% updates, 10% inserts/deletes |
| Key distribution | 80% of accesses hit 20% hot keys; the rest are uniformly distributed |
| Order | Queries in random order |
| Concurrency | 1, 4, and 16 threads |
| Cache conditions | Run after warm-up and run with a working set larger than expected cache |

The ratios above are illustrative examples. Pull figures from application logs, traces, telemetry, or business-flow analysis where available. If real data is not yet available, document assumptions clearly and create multiple scenarios to test sensitivity.

## 3. Generate Representative Test Data

Test data should reflect characteristics that affect the data structure. Simply increasing element count while keeping everything else overly simplistic can yield an unrealistic benchmark.

### Size and Working Set

Test across multiple scales, for example:

- Smaller than the expected CPU cache.
- Larger than the CPU cache but still fitting in RAM.
- Large enough to put pressure on the allocator or garbage collector.
- If the problem involves out-of-memory data, larger than RAM and measure I/O separately.

The working set is the subset of data accessed frequently over a period of time. Two workloads with one million elements can behave very differently if one repeatedly accesses 1,000 hot elements while the other spreads accesses across all one million elements.

### Key Distribution and Ordering

For hash tables, test both well-distributed hashes and heavy-collision scenarios. For search trees, test randomly inserted, ascending, and descending data; a non-self-balancing tree can degenerate on sorted input. For heaps, test ascending, descending, and mixed distributions because they affect insertion and extraction paths.

For string keys, length, common prefixes, and comparison cost also matter. For numeric keys, include small, large, negative values, and different distribution ranges if the application uses them.

### Uniform vs. Skewed Access

A uniform distribution assumes every key has roughly equal access probability. Real workloads are often skewed: a few hot keys are read heavily while most keys are read rarely.

You can use a Zipf distribution or a simple hot/cold model to generate skewed load. The goal is not complexity for its own sake, but testing locality and the ability to keep hot elements in cache.

### Hits, Misses, and Duplicates

If a benchmark only measures successful lookups, it fails to represent systems with many missing queries. Separate these cases:

- **Hit:** the key exists in the structure.
- **Miss:** the key does not exist.
- **Duplicate/update:** the key already exists and the operation updates its value.
- **Insert:** a new key.
- **Delete:** an existing key or a missing key.

For structures permitting duplicate elements, explicitly state whether the benchmark measures finding one element, finding all matching elements, or removing a specific record.

## 4. Model Operation Workloads Instead of Isolated Calls

An isolated lookup benchmark helps understand the base cost of `get`, but applications typically execute sequences of operations. For example, an LRU cache may run `get` and then update list order, or `put` and then evict the oldest entry. Measuring `HashMap` alone does not capture that full cost.

Build at least two benchmark levels:

- **Microbenchmark:** measures a single operation or small operation group, such as hit/miss lookup, heap insertion, or array traversal.
- **Workload benchmark:** replays an operation sequence whose ratios and order resemble the application, such as 70% reads, 20% updates, and 10% inserts/deletes.

For instance, for an LRU cache, a representative workload could use a pre-generated key list where most queries belong to the hot key set. During execution, each query calls `get`; a small fraction calls `put` with a new or existing key. Keep the operation sequence identical across compared structures for a fair result.

Do not generate all random data inside the measured region if the application does not do so. Query sequence generation belongs in setup. If random number generation cost is genuinely part of the application, measure a separate scenario that includes it.

## 5. Choose Appropriate Metrics

No single metric captures all aspects of performance.

| Metric | Meaning | When It Matters |
|---|---|---|
| Throughput | Operations completed per second | High-request-volume systems |
| Latency | Time to complete a single operation | APIs or operations needing fast response |
| p50 | 50th percentile, close to median | Typical experience |
| p95 / p99 | 95th / 99th percentile | Tail latency, slow requests |
| Allocation rate | Memory allocated over time or per operation | Applications on JVM or GC-managed runtimes |
| GC time | Time spent in garbage collection | Allocation-heavy applications |
| Memory footprint | Memory retained by the structure | Long-lived caches, indices, or collections |
| CPU utilization | CPU usage level | Distinguishing CPU-bound work from waiting |
| Lock contention | Lock wait time or contention level | Multi-threaded workloads |
| Cache hit/miss | Ratio of successful cache accesses | Caches and multi-tier structures |
| I/O count/bytes | Number and volume of reads/writes | External-memory structures |

High throughput does not guarantee low latency. A system may process many requests per second while a small fraction still suffers very high p99. For interactive services, report both throughput and latency distributions.

In average-time measurements, outliers can be masked. If tail latency matters, use a tool capable of sampling percentiles and report p50, p95, p99 along with sample counts. Do not average p99 values across multiple runs as if that produced an aggregate p99; keep the raw samples or use a proper aggregation method.

## 6. Control the Measurement Environment

Benchmark results depend on hardware, OS, runtime, and machine state. For fair comparisons:

- Run alternatives on the same machine, same runtime version, and same configuration.
- Avoid running heavy background tasks during measurement.
- Record CPU, RAM, storage type, OS, and JDK or compiler version.
- Record heap configuration, garbage collector, thread count, and important runtime flags.
- Use the same input data, random seed, and operation sequence.
- Run multiple independent trials; alternate or randomize the order of alternatives if possible to reduce thermal or machine-state bias.
- Separate data initialization time from operation time if the application does not count initialization on the hot path.

Do not run one alternative while the machine is idle and another while it is under load. Nor should you change multiple variables at once, because when results change you will not know the cause.

A report can record:

| Field | Values to Save |
|---|---|
| Machine | CPU, core count, RAM, storage type |
| Software | OS, runtime/JDK, compiler, library versions |
| Configuration | Heap, GC, thread count, benchmark parameters |
| Data | Size, distribution, seed, working set |
| Workload | Operation ratios, hit/miss, access order |
| Methodology | Warm-up, measurement iterations, forks, duration |
| Results | Throughput, latency, p95/p99, memory, allocation |
| Notes | Outliers, errors, unusual conditions |

## 7. Warm-Up, JIT, and Benchmarking on the JVM

In Java, bytecode can be optimized by the JIT compiler after running long enough. Measurements taken immediately after startup can include class loading, compilation, structure initialization, and unoptimized code paths.

Therefore, separate:

- **Setup:** create collections, load data, and prepare query sequences.
- **Warm-up:** run operations so the runtime stabilizes and JIT has a chance to optimize.
- **Measurement:** collect metrics after warm-up.
- **Fork:** run in a fresh JVM process to reduce accumulated state effects across trials.

JMH (*Java Microbenchmark Harness*) is the right tool for JVM microbenchmarks. It handles tricky issues like warm-up, forking, result consumption, and loop synchronization. Rolling your own `System.currentTimeMillis()` or a single `System.nanoTime()` loop easily produces misleading numbers due to JIT, dead-code elimination, constant folding, or harness overhead.

JMH provides different modes: `AverageTime` measures average time per operation; `Throughput` measures operations per unit time; `SampleTime` samples operation times to inspect distributions and percentiles. The example below uses `AverageTime`, so it does not automatically provide p95/p99. If latency percentiles are needed, run a separate `SampleTime` benchmark and check sample counts and result stability.

### JMH Example: Comparing HashMap and TreeMap

The following example measures lookup hits and misses in `HashMap` and `TreeMap`. Sizes are powers of two so the query sequence can wrap around with a bitmask. Query arrays are generated and shuffled before measurement; query keys have equal values but are distinct `Long` instances to avoid measuring only identical object references.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Random;
import java.util.TreeMap;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class MapLookupBenchmark {
    @Param({"1024", "65536"})
    public int size;

    private Map<Long, Long> hashMap;
    private NavigableMap<Long, Long> treeMap;
    private Long[] hitKeys;
    private Long[] missKeys;

    private int hitCursor;
    private int missCursor;

    @Setup(Level.Trial)
    public void setup() {
        hashMap = new HashMap<>(size * 2);
        treeMap = new TreeMap<>();

        hitKeys = new Long[size];
        missKeys = new Long[size];

        for (int i = 0; i < size; i++) {
            Long storedKey = Long.valueOf(i);

            hashMap.put(storedKey, storedKey);
            treeMap.put(storedKey, storedKey);

            // Create separate query objects that are equal by value.
            hitKeys[i] = Long.valueOf(i);
            missKeys[i] = Long.valueOf((long) size + i);
        }

        shuffle(hitKeys, new Random(17));
        shuffle(missKeys, new Random(29));
    }

    @Benchmark
    public Long hashMapHit() {
        return hashMap.get(nextHitKey());
    }

    @Benchmark
    public Long treeMapHit() {
        return treeMap.get(nextHitKey());
    }

    @Benchmark
    public Long hashMapMiss() {
        return hashMap.get(nextMissKey());
    }

    @Benchmark
    public Long treeMapMiss() {
        return treeMap.get(nextMissKey());
    }

    // Estimate the cost of fetching the next key from the query sequence.
    @Benchmark
    public Long querySequenceBaseline() {
        return nextHitKey();
    }

    private Long nextHitKey() {
        return hitKeys[hitCursor++ & (size - 1)];
    }

    private Long nextMissKey() {
        return missKeys[missCursor++ & (size - 1)];
    }

    private static void shuffle(Long[] values, Random random) {
        for (int i = values.length - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);

            Long temporary = values[i];
            values[i] = values[j];
            values[j] = temporary;
        }
    }
}
~~~

Each benchmark method returns its result so JMH consumes it, preventing the compiler from eliminating unused computations. `Scope.Thread` creates separate state per benchmark thread; this example measures uncontended read paths, not multi-threaded performance on a shared map.

The sizes in the example are test parameters, not recommendations for every application. For real workloads, adjust key types, data distribution, hit/miss ratios, and query sequences accordingly. `querySequenceBaseline` lets you observe the cost of fetching the next element from the query array; do not mechanically subtract baseline results from other measurements because that cost can interact with JIT optimizations and caching.

To measure multi-threaded load, design a separate benchmark with appropriate shared state, explicit thread counts, and concurrent operations matching the structure's contract. A `Scope.Thread` benchmark cannot represent contention on a shared collection.

## 8. Avoid Common Benchmarking Pitfalls

**Too few runs.** A single run can be skewed by CPU scheduling, GC, or background tasks. Use adequate warm-up, measurement iterations, and forks.

**Data too small.** If all data fits in CPU cache and repeats the same few keys, the benchmark may measure a hot case unlike the application.

**Using a fixed key.** Looking up the exact same key repeatedly keeps data and code paths cached. Use a varying query sequence with a controlled distribution.

**Unintentionally creating data inside the measured region.** If a benchmark aims to measure `get`, generating random keys, allocating strings, or building collections inside the method distorts the question. Move preparation into setup unless it is part of the real workload.

**Not consuming results.** Compilers can eliminate computations that have no observable effect. Return results or use JMH's `Blackhole`.

**Comparing non-equivalent operations.** For example, one structure measures hits while another measures misses; or one option updates LRU order while the other only reads a map. Ensure identical semantics before comparing timings.

**Ignoring allocation cost.** A structure may have fast operation time yet create many temporary objects, triggering GC and increasing tail latency. Measure allocation and GC on managed runtimes.

**Skipping correctness checks.** A fast structure returning wrong data is not a valid option. Before or after benchmarking, verify that alternatives produce identical results on the test dataset.

**Reporting only the best number.** Picking the fastest run hides variance. Report an appropriate median or mean, dispersion, trial counts, and needed latency percentiles.

## 9. Measuring Multi-Threaded Workloads

When multiple threads access a structure concurrently, results no longer depend solely on the data structure. Synchronization locks, false sharing, cache line contention, data partitioning, and work distribution all come into play.

Test load levels such as 1, 2, 4, 8, or thread counts near the machine's physical cores. Document both benchmark thread count and application thread count. Do not assume throughput scales linearly with thread count; saturation often appears when CPU, memory, or locks become the bottleneck.

For each structure, distinguish:

- **Read-only:** multiple threads only read immutable or unchanged data.
- **Read-heavy:** mostly reads with a small fraction of writes.
- **Write-heavy:** many insertions, deletions, or updates.
- **Mixed workload:** interleaved reads and writes matching realistic ratios.

If a logical operation needs multiple steps to maintain invariants, the benchmark must measure the complete operation. For example, an LRU cache must synchronize the `HashMap` and doubly linked list under the same lock region. Measuring `HashMap.get()` alone omits node movement and lock contention.

Also measure latency under heavy load. Aggregate throughput may rise while p99 worsens because threads wait longer on locks.

## 10. Reading and Interpreting Results

Once you have numbers, do not look only at the lowest time column. Place results in context:

- Which structure wins at small, medium, and large sizes?
- At what scale does the crossover point appear?
- Which option has high throughput but high p99?
- Is the difference larger than run-to-run variance?
- Which structure uses more memory or allocates more?
- Do results hold when changing key distribution or read/write ratios?
- Which structure fits the application's update costs and consistency requirements?

For example, if `HashMap` is faster than `TreeMap` for key lookups but the application frequently needs ordered iteration and range queries, single-lookup speed alone is insufficient for a decision. Benchmark the overall workload, including range queries, updates, and order-maintenance costs.

A results table should state units and scenarios clearly:

| Structure | Size | Workload | Throughput | p95 | p99 | Memory / Allocation |
|---|---:|---|---:|---:|---:|---|
| Option A | ... | ... | ... | ... | ... | ... |
| Option B | ... | ... | ... | ... | ... | ... |

Never put fabricated numbers into reports. If using illustrative data, state clearly that it is simulated data, not actual machine measurements.

## 11. A Repeatable Benchmarking Process

A practical workflow follows this sequence:

1. **State the question:** for example, "Is `HashMap` or `TreeMap` better for key lookups and updates under this workload?"
2. **Define semantics:** confirm alternatives return identical results and support the exact operations being measured.
3. **Describe the workload:** element count, operation ratios, hit/miss rates, key distribution, working set, and concurrency level.
4. **Prepare data:** use fixed seeds, generate data outside the measured region, and save the configuration.
5. **Choose tools:** use JMH for JVM microbenchmarks; use integrated benchmarks or trace replay for larger workloads.
6. **Warm-up and measure:** run multiple iterations and forks; keep configurations identical across alternatives.
7. **Collect multiple metrics:** throughput, latency, percentiles, memory, allocation, GC, and contention if relevant.
8. **Repeat across scenarios:** vary size, distribution, operation ratios, and thread count.
9. **Verify correctness:** compare outputs against a reference model or independent test suite.
10. **Save the report:** record environment, data, seed, parameters, raw results, and observations.

When re-running benchmarks after a code change or runtime upgrade, use the same configuration to compare. A reproducible report separates genuine improvements from environmental noise.

## 12. From Measurements to Data Structure Decisions

Choose structures based on all requirements, not a single operation:

- If frequent indexed access and sequential iteration are needed, dynamic arrays usually offer good locality.
- If frequent insertions/removals at both ends are needed, a deque or list fits better depending on access patterns.
- If key-based lookup without ordering is needed, hash tables are strong candidates.
- If key ordering, range queries, and predictable logarithmic lookups are needed, balanced search trees may fit.
- If repeatedly retrieving the highest-priority element is needed, a heap usually fits.
- If a bounded cache evicting by recency is needed, combining a `HashMap` with a doubly linked list builds an LRU.

After selecting a candidate, check non-performance requirements as well: correctness, concurrent update capability, maximum memory, implementation complexity, maintainability, and behavior under traffic spikes.

## Conclusion

Performance measurement is meaningful when data, access distributions, and operation sequences reflect the application being served. Big-O reveals growth trends; benchmarks reveal behavior on a concrete workload and environment. Prepare representative data, isolate setup from the measured region, warm up the runtime, use proper tools such as JMH, measure throughput alongside latency and memory, repeat trials, and verify correctness. The final decision should rest on the overall workload and the invariants the data structure must uphold.
