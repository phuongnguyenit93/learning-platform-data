# Distinguishing Single-Pass Processing from Re-Reading Data

In **DATA_PROCESSING** pipelines, two solutions can produce **the exact same result** while consuming vastly different amounts of memory, I/O, CPU, and time. For instance, to compute total revenue, a program can add amounts as it reads each transaction. Conversely, to normalize **every** transaction against the mean of the **entire** dataset, the program must know the final mean before emitting accurate outputs: it must either buffer the transactions, re-read the source, or adopt an output protocol that allows provisional updates.

That distinction is the focus of **"Distinguishing Single-Pass Processing from Re-Reading Data"** in the **Algorithms and Resources** chapter. It directly shapes how you use Java Collections and the Stream API, design batch/streaming/distributed pipelines, and manage memory limits, checkpoints, time windows, backpressure, errors, and result verification.

This lesson separates **source scans** (*passes*), **pipeline stages**, **retained state**, and **source replayability**. These are related dimensions, but they are not interchangeable.

## 1. Single-Pass vs Multi-Pass: Precise Definitions

A **pass** is a traversal over the elements of a dataset or source within a defined scope. In a **one-pass** algorithm, each element typically needs to be observed only once to build the desired state or output.

~~~text
One-pass:

Source:      e1 ─ e2 ─ e3 ─ e4 ─ e5 ─ ... ─ eN
              │    │    │    │    │          │
              v    v    v    v    v          v
           update accumulator / state
                          │
                          v
                     Final result
~~~

A **two-pass** algorithm may read the data once to compute summary statistics or metadata, and then read it a second time to apply those statistics:

~~~text
Two-pass:

Pass 1:   e1 → e2 → ... → eN  →  Compute global mean = μ
                                           │
Pass 2:   e1 → e2 → ... → eN  ─────────────┘
             │    │         │
             v    v         v
          Emit (x - μ) for each value x
~~~

A **multi-pass** algorithm may require more than two passes—for instance, iterative convergence methods, multiple scans over large datasets, or external sorting on disk-resident data.

However, pass count **does not** automatically determine memory usage:

- A **one-pass** algorithm can buffer **all N elements** in a List/Map: still one source pass, yet memory is O(N).
- A **two-pass** algorithm might retain only a few statistics: O(1) working memory, yet double the source I/O.
- A **one-pass** algorithm can combine with keyed state, causing memory to grow with **unique key count**, active windows, or unmatched join data.
- A pipeline with five chained `map/filter` operations does not necessarily scan the source five times; the Java Stream API can fuse multiple steps into **a single traversal**.

### Quick Comparison Table

| Criterion | Single-Pass Processing | Re-Reading or Multi-Pass |
|---|---|---|
| Source reads | Typically one pass over a defined scope | Two or more passes, or retained data re-traversed |
| State | Can be O(1), O(K), O(keys), or even O(N) | Depends on algorithm; can be very small |
| Timing | Usually suited to continuous incoming data | Extra I/O/CPU and may delay final output |
| Non-replayable sources | More advantageous if state fits | Requires intermediate storage or algorithm change |
| Consistent snapshot | Does not necessarily require a second scan | Critical so pass 2 sees the **exact same dataset** |
| Examples | Count, sum, min/max, running average, bounded top-K | Emitting each record centered by global stats without buffering records; iterative algorithms; external sort |

**Core insight:** choosing "single-pass or re-read" must come from **output requirements** and **resource budgets**, not from whether you use a `Stream`.

## 2. Do Not Confuse "Multiple Pipeline Steps" with "Multiple Source Passes"

In the Java Stream API:

~~~java
long answer = orders.stream()
        .filter(order -> order.isPaid())
        .flatMap(order -> order.lines().stream())
        .filter(line -> line.quantity() > 0)
        .mapToLong(line -> line.quantity())
        .sum();
~~~

This snippet is **structural illustration**: `orders`, `Order`, and `Line` are assumed to be defined. The pipeline has filtering, flattening, further filtering, mapping, and summation. With a sequential stream over a bounded source, each source element can pass through this chain in a single traversal; `flatMap` produces child elements without forcing a re-read of each Order.

Conversely:

~~~java
long count = orders.stream().count();
long total = orders.stream()
        .mapToLong(Order::amountCents)
        .sum();
~~~

This snippet **creates two fresh streams from the same Collection**, potentially traversing the Collection twice. The example assumes `Order` exposes `amountCents()`; this is also an API illustration. Note specifically: on some sources with the `SIZED` characteristic, `count()` can be optimized to read the size directly without traversing every element; thus, **do not deduce physical read counts solely from the number of terminal operations** without knowing the source and library optimizations.

A distributed pipeline with three stages (parse → groupByKey → aggregate) likewise **does not mean** the source was read three times. Stages can execute pipelined, shuffle across workers, or read intermediate artifacts. Only when an algorithm or engine must **rescan stored data** does it constitute a physical re-read pass.

### Four Independent Evaluation Axes

1. **Source passes:** how many times is the origin source read?
2. **Data traversals:** how many times is data already in memory/disk traversed?
3. **State size:** how many elements/keys/windows are retained?
4. **Output semantics:** can provisional outputs be revised, or must every emitted output be final immediately?

Separating these four axes leads to cleaner architectural decisions than vaguely saying "using streams means one pass."

## 3. Computations Suited to Single-Pass Processing

Aggregations that can be updated solely from **current state and the incoming element** are typically well suited to single-pass processing.

| Requirement | Typical Retained State | Single-Pass Feasible? | Notes |
|---|---|---|---|
| `count` | Counter | Yes | Watch for counter overflow at massive scale |
| `sum` | Running total | Yes | Choose numeric type and overflow policy |
| `min/max` | Extremum and non-empty flag | Yes | Do not emit sentinel values on empty input |
| Mean of valid values | Sum and count, or running mean | Yes | Undefined on empty dataset |
| Variance of numeric values | `count,mean,M2` via Welford | Yes | Watch floating-point precision |
| Fixed-bucket histogram | One counter per bucket | Yes | Memory O(buckets) |
| Top-K largest/smallest | Heap of at most K elements | Yes | Memory O(K), avoids full sort |
| Exact distinct count | Set of seen keys | Yes | Memory O(distinct keys) |
| Approximate distinct count | Suitable sketch structure | Yes | Published error bounds apply |
| Per-element filter/map | No other elements needed | Yes | Unless predicate depends on global statistics |
| Keyed aggregation | Map key → accumulator | Yes | Memory scales with group/window count |
| Streaming join by key & interval | Partner state on one or both sides | Possibly | Memory, arrival order, and watermarks dominate |

The defining trait is **updating state as records arrive**, not necessarily emitting final output immediately. For instance, a single-pass revenue sum may still wait until the end of a batch before emitting the total, even though it never re-reads the input.

### Single-Pass Does Not Mean O(1) Memory

If there are 10 million group keys and each key holds a small accumulator, total state can still occupy massive RAM. If you must deduplicate 100 million IDs across a wide horizon, a `HashSet` grows with seen IDs. Thus, "touching each record once" is no proof that a pipeline fits its memory budget.

## 4. Java 17: Single-Pass Mean and Variance

A useful technique is **Welford's algorithm**, which updates mean and variance incrementally as values stream past, without storing the full list or re-reading the source.

Let:

- `n` be the number of valid values processed so far.
- `mean` be the running mean.
- `M2` be the running sum of squared deviations updated per Welford.
- When adding `x`: compute `delta = x - mean_old`, `mean_new = mean_old + delta/n_new`, then `M2_new = M2_old + delta × (x - mean_new)`.
- Population variance `variance = M2/n` when `n > 0`; sample variance `M2/(n-1)` when `n > 1`.

Standalone Java 17 example in `OnePassStatistics.java`:

~~~java
import java.util.List;
import java.util.OptionalDouble;

public final class OnePassStatistics {

    static final class Accumulator {
        private long count;
        private double mean;
        private double m2;

        void accept(double value) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException(
                        "Value must be a finite number");
            }

            long nextCount = Math.addExact(count, 1L);
            double delta = value - mean;
            double nextMean = mean + delta / nextCount;
            double delta2 = value - nextMean;

            m2 += delta * delta2;
            mean = nextMean;
            count = nextCount;
        }

        long count() {
            return count;
        }

        OptionalDouble mean() {
            return count == 0
                    ? OptionalDouble.empty()
                    : OptionalDouble.of(mean);
        }

        OptionalDouble populationVariance() {
            return count == 0
                    ? OptionalDouble.empty()
                    : OptionalDouble.of(m2 / count);
        }

        OptionalDouble sampleVariance() {
            return count < 2
                    ? OptionalDouble.empty()
                    : OptionalDouble.of(m2 / (count - 1));
        }
    }

    public static void main(String[] args) {
        Accumulator acc = new Accumulator();

        for (double measurement : List.of(10.0, 20.0, 30.0)) {
            acc.accept(measurement);
        }

        System.out.println("count=" + acc.count());
        System.out.println("mean=" + acc.mean().orElseThrow());
        System.out.println("population variance="
                + acc.populationVariance().orElseThrow());
        System.out.println("sample variance="
                + acc.sampleVariance().orElseThrow());
    }
}
~~~

Approximate output (display precision depends on `double` representation):

~~~text
count=3
mean=20.0
population variance=66.66666666666667
sample variance=100.0
~~~

**Resource characteristics:**

- Per-value update time is O(1), total time O(N).
- State consists of only three numeric fields, so working memory is O(1) for fixed-size `double` and `long`.
- The algorithm requires no List; the List in `main` is just tiny sample input.
- On empty input, `mean/variance` return `OptionalDouble.empty()` instead of a meaningless zero.
- The example rejects `NaN` and infinities; production data also needs policies for missing values, outliers, and parse errors.
- `m2` can still suffer floating-point rounding or overflow on extreme values; "single-pass" does not mean "infinite precision."

If running in **parallel**, do not let multiple threads call `accept` on the same mutable `Accumulator` unsynchronized. Use local accumulators and the proper Welford merge formula; simply averaging two `mean` values directly is **wrong**.

## 5. Merging Single-Pass Results Across Partitions

Suppose a distributed pipeline reads three partitions:

~~~text
Partition A: [10, 20]       → count=2, sum=30
Partition B: [30]           → count=1, sum=30
Partition C: []             → count=0, sum=0
                                        |
                                        v
Merge: count=3, sum=60, average=20
~~~

Each worker reads its partition **once**, then accumulators are merged. To compute an average, merge **sum and count**—never take an unweighted mean of local averages.

~~~text
globalSum   = sum(partialSum)
globalCount = sum(partialCount)
globalAvg   = globalSum / globalCount
~~~

provided `globalCount > 0`. For Welford, two states can be combined using the parallel merge formula over count, mean, and M2; never naively add two M2 values while ignoring the difference between their means.

### Why Associative Merge Matters

An aggregation whose accumulators can be merged helps:

- reduce shuffled data volume;
- parallelize across workers;
- avoid shipping all raw records to one machine;
- let workers compute local state in a single pass;
- reduce reprocessing cost under proper checkpointing.

However, with `double`, addition is not strictly associative due to rounding; changing merge order can shift trailing digits. For monetary values, use appropriate numeric types and precision rules, such as `BigDecimal` or integer minor units with overflow checks.

## 6. Java Stream Is a Single-Use Object

A common misconception in Java is that **`Stream<T>` is not a Collection that can be traversed repeatedly**.

~~~java
import java.util.stream.Stream;

Stream<Integer> stream = Stream.of(10, 20, 30);

long count = stream.count();  // Terminal operation consumes the stream.

// Invalid: attempting to reuse a consumed stream.
// int total = stream.mapToInt(Integer::intValue).sum();
// Will throw IllegalStateException.
~~~

After a terminal operation, you must obtain **a new stream from a re-traversable source**, or compute multiple statistics in a single traversal.

~~~java
import java.util.List;

List<Integer> values = List.of(10, 20, 30);

long count = values.stream().count();
int total = values.stream().mapToInt(Integer::intValue).sum();
~~~

The two `values.stream()` calls create two distinct stream instances. Here the source is a re-traversable `List`; the example illustrates the difference between a **single-use Stream object** and a **re-traversable Collection source**.

### Using One Terminal Collector for Multiple Statistics

~~~java
import java.util.IntSummaryStatistics;
import java.util.List;

List<Integer> values = List.of(10, 20, 30);

IntSummaryStatistics stats = values.stream()
        .mapToInt(Integer::intValue)
        .summaryStatistics();

System.out.println(stats.getCount());   // 3
System.out.println(stats.getSum());     // 60
System.out.println(stats.getAverage()); // 20.0
System.out.println(stats.getMin());     // 10
System.out.println(stats.getMax());     // 30
~~~

This is **one logical pass** to gather `count/sum/avg/min/max`. Note that `IntSummaryStatistics` returns technical sentinels for min/max and `0.0` for average on an empty set; check `count>0` before publishing business averages/min/max.

**Do not invoke multiple terminal operations merely because the API has separate convenience methods**, if all metrics can be collected in one accumulator with identical semantics.

## 7. When Output Requirements Force Retaining or Re-Reading Data

Some problems require **final information from the entire dataset** to determine the output for **every single record**. For example:

> Given N measurements, output `centeredValue = value - globalMean` for **each** point using the true global mean of the entire dataset.

Until later points are read, the final mean is unknown. Therefore, you cannot read the first element and immediately emit **its value minus the final global mean** accurately without extra assumptions.

Options:

1. **Two source passes:** pass 1 computes the mean; pass 2 re-reads the points to emit `x-mean`.
2. **One source pass + buffer all points:** pass 1 reads into a List or temp file while computing the mean; then re-traverse the stored data.
3. **Emit provisional results with corrections:** a stream emits provisional values and updates/retracts them as the mean shifts; this changes the output contract away from "emit each record once and immediately."
4. **Accept an approximation:** use a historical mean or running mean; the result will not match the exact final mean of the current set.

**No magic algorithm can immediately emit a final output that depends on unseen future data without buffering, re-reading, or allowing revisions/approximations.** Still, you can read the origin source **only once** if you are willing to spend O(N) memory or disk to stage the data.

### Illustration

~~~text
Data: [10, 20, 30]
Global mean = 20

Desired output:
10 → -10
20 →   0
30 → +10
~~~

When seeing `10` first, you cannot know from that value alone that the final mean will be 20. This differs from a **running mean**, which is 10 after the first element, 15 after the second, and 20 after the third.

## 8. Java 17: Two-Pass File Reading to Center by Global Mean

The following example can be saved as `TwoPassCentering.java` and run on a UTF-8 file containing one finite number per line (blank lines permitted). It **does not load the whole file into RAM**: pass 1 computes statistics, and pass 2 prints mean-centered values.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.DoubleSummaryStatistics;
import java.util.stream.Stream;

public final class TwoPassCentering {

    private static double parseValue(String line) {
        double value = Double.parseDouble(line.strip());
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException(
                    "Non-finite measurement: " + line);
        }
        return value;
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java TwoPassCentering <input-file>");
        }

        Path input = Path.of(args[0]);
        final double mean;

        // Pass 1: compute statistics over the entire file.
        try (Stream<String> lines =
                     Files.lines(input, StandardCharsets.UTF_8)) {

            DoubleSummaryStatistics stats = lines
                    .filter(line -> !line.isBlank())
                    .mapToDouble(TwoPassCentering::parseValue)
                    .summaryStatistics();

            if (stats.getCount() == 0) {
                throw new IllegalStateException(
                        "Cannot center an empty data set");
            }
            mean = stats.getAverage();
        }

        // Pass 2: open a fresh Stream by reopening the file.
        try (Stream<String> lines =
                     Files.lines(input, StandardCharsets.UTF_8)) {

            lines.filter(line -> !line.isBlank())
                    .mapToDouble(TwoPassCentering::parseValue)
                    .forEachOrdered(value ->
                            System.out.println(value - mean));
        }
    }
}
~~~

If the file contains:

~~~text
10
20
30
~~~

pass 2 outputs:

~~~text
-10.0
0.0
10.0
~~~

Technical notes:

- `Files.lines(...)` backs onto an open file resource, so the example wraps each pass in **`try-with-resources`**.
- `Files.lines(...)` must be called **twice**; you cannot reuse pass 1's stream.
- `DoubleSummaryStatistics.getAverage()` returns `0.0` on empty input, so check `getCount()==0` before using it.
- `forEachOrdered` preserves encounter order for ordered streams; it does not make printing atomic if the program is interrupted mid-run.
- Blank lines are filtered in **both passes** using identical rules; if parsing policies diverge between passes, counts and statistics will not align.
- This demonstrates finite-data processing with `double`, not exact financial arithmetic.

**Essential assumption:** the file contents **do not change between the two passes**. In production systems, read from an immutable snapshot, a locked version/ETag object, or a finalized staging file. Checking `lastModifiedTime` or file size alone is insufficient to prove both passes observed identical contents. If the source mutates mid-way, pass 2 may center a **different dataset** using pass 1's mean, yielding results invalid for either dataset.

### What If the Source Is an HTTP API or Database Cursor?

An HTTP response stream, a forward-only database cursor, or a queue consumer typically **does not support automatic rewinding**. Reading a second pass requires:

- re-calling the API with an appropriate snapshot/version token;
- opening a new cursor/query with consistent snapshot isolation;
- or **staging the data to durable temporary storage** on pass 1 and re-reading that staged copy.

Never assume every `InputStream` supports `mark/reset` or that `reset` can rewind an arbitrarily large dataset. Byte-stream `markSupported()`/`reset()` only operates within implementation-specific buffer bounds and cannot substitute for snapshot/replay design.

## 9. Classifying Algorithms by Pass Count and Memory

Many problems cannot be evaluated from operator names alone. You must examine **output conditions and execution strategy**.

| Problem | Viable Implementation | Source Passes | Typical State/Memory |
|---|---|---:|---|
| Count/sum/min/max | Accumulator | 1 | O(1) |
| Mean/variance | Running mean/Welford | 1 | O(1) |
| Top-K over finite data | Heap of size K | 1 | O(K) |
| Exact distinct | Set of seen keys | 1 | O(U) for U unique keys |
| Approximate distinct | Sketch such as HyperLogLog | 1 | Bounded by configuration and error tolerance |
| Emit all records in ascending order | In-memory sort | 1 from source, then traverse memory | O(N) in RAM |
| Emit all sorted when RAM is insufficient | External merge sort | Possibly 1 source pass; multiple intermediate disk passes | Bounded memory, heavy disk I/O |
| Emit each record centered by global mean | Read same snapshot twice | 2 | O(1) plus buffers |
| Same requirement, non-replayable source | Write staging file then read staging | 1 source pass + staging pass | Disk space proportional to N |
| Exact median of arbitrary finite data | Retain data then select/sort, or external algorithm | Possibly 1 source pass | Typically requires memory/storage proportional to N |
| Approximate median | Appropriate quantile sketch | 1 | Memory bounded by error tolerance |
| Key join with small dimension table | Load dimension into Map, scan fact | 1 pass per side in this design | O(dimension size) |
| Join two unbounded streams | Keyed/windowed state with TTL | 1 continuous pass per source | Scales with records within join window |
| Iterative convergence algorithm | Loop over state/data multiple rounds | Architecture-dependent | Depends on algorithm and intermediate data |

U is the number of unique keys, N is input record count, and K is the number of retained results.

**Never claim that computing an exact median "requires two source passes."** You can read the source in one pass, **retain the data**, and then select the median. The issue is simply that an exact median over arbitrary values cannot be computed in fixed scalar variables like a mean without extra assumptions about the value domain or input structure.

## 10. Top-K: Classic Single-Pass Without Full Sorting

Suppose you need the **5 largest values** from a finite stream of 100 million numbers. A naive way:

~~~java
List<Integer> topFive = values.stream()
        .sorted(Comparator.reverseOrder())
        .limit(5)
        .toList();
~~~

This snippet assumes `values` and `Comparator` are declared/imported. `sorted()` is a **stateful** operator: on a stream lacking an existing suitable order, it generally buffers elements as needed to sort, making it memory-heavy when N is huge. Never assume appending `limit(5)` after `sorted()` causes the program to read only 5 records.

Instead, a **min-heap of size K** tracks the 5 largest numbers seen so far as each record arrives:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public final class OnePassTopK {

    public static List<Integer> largestK(
            Iterable<Integer> input, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k < 0");
        }
        if (k == 0) {
            return List.of();
        }

        PriorityQueue<Integer> minHeap =
                new PriorityQueue<>(k);

        for (Integer value : input) {
            if (value == null) {
                throw new IllegalArgumentException("null value");
            }

            if (minHeap.size() < k) {
                minHeap.add(value);
            } else if (value > minHeap.peek()) {
                minHeap.poll();
                minHeap.add(value);
            }
        }

        List<Integer> result = new ArrayList<>(minHeap);
        result.sort(Comparator.reverseOrder());
        return result;
    }

    public static void main(String[] args) {
        System.out.println(largestK(
                List.of(5, 12, 7, 20, 9, 20), 3));
        // [20, 20, 12]
    }
}
~~~

**Characteristics:** single-pass over input, typical O(N log K) time and O(K) memory. `PriorityQueue` does not iterate in sorted order, so the final list is explicitly sorted.

Notes:

- There are **two 20s** and both are kept because this computes top-K **values by occurrence**, not distinct top-K.
- If you want the K largest elements **distinct by ID**, maintain identity keys and an appropriate Comparator.
- If you want **all elements tied at the K-th rank**, output size can exceed K and requires a different policy.
- If selected values can be updated or deleted in streaming, a plain heap cannot automatically retract an element inside the heap; you need richer state, retractions, or recomputation.
- When K is very large, O(K) can still exceed RAM.

## 11. One Source Pass Requiring Large Retained State: Sort, Join, and Dedup

### Full Sorting

To **emit results in global ascending order**, you cannot emit the first element immediately without knowing whether a smaller element will arrive later. You can read the source in **one pass**, store elements in memory or staging, sort, and emit. Thus, "needing to know future data" **does not automatically mean "must re-read the origin source."**

When data exceeds RAM, external merge sort writes sorted runs to disk and merges them across multiple I/O passes. That entails multiple passes **over intermediate disk files**, even though the original source was read only once.

### Joins and Enrichment

A keyed join can:

- Load a small dimension table into a `HashMap` and scan the fact table in one pass.
- Use a sort-merge join, requiring both sides to be sorted if not already ordered.
- Use a streaming keyed join holding partner state until matching records arrive.
- Use indexed DB/API lookups per fact row, trading RAM for network I/O and latency.

Requiring substantial state or two inputs **does not turn a join into a two-pass algorithm over the same source**. Describe the number of passes **per side**, lookup counts, retained join state, and join correctness.

### Deduplication

`HashSet.add(key)` detects previously seen keys in **one pass**, yet keeping every key of an unbounded stream makes state grow without limit. TTL or windowed deduplication bounds state while narrowing the guarantee horizon. If exact deduplication is required across many months, use a durable key store or unique constraints instead of an in-memory-only Set.

## 12. Resource Costs: A Quantitative Example

Suppose N = **100 million records**, with an average payload size of **200 bytes** (excluding object headers, indexes, or serialization overhead). Total raw data volume is:

~~~text
100,000,000 × 200 bytes = 20,000,000,000 bytes ≈ 20 GB
~~~

Options for emitting every record centered by the global mean:

| Option | Source Reads | Intermediate Memory | Other I/O |
|---|---:|---|---|
| Hold everything in RAM | 1 pass ≈ 20 GB | At least raw size, typically **much larger** due to object overhead | Re-traverse RAM |
| Read same snapshot twice | 2 passes ≈ 40 GB from source | Small if streamed | No full storage needed |
| Write staging file then read | 1 source pass ≈ 20 GB | Can use small RAM | Write ≈ 20 GB + read staging ≈ 20 GB |
| Emit running mean & provisional outputs | 1 pass | Small (accumulator) | May emit **many updates/retractions**, altering semantics |

These figures are **raw capacity estimates**, not actual measured RAM or cloud billing costs. Re-reading a remote source can incur request fees, network bandwidth, and DB load; local disk staging may save network costs yet consume disk space and cleanup effort; holding everything in RAM risks `OutOfMemoryError` or prolonged GC.

### CPU, Latency, and Throughput

- Simple one-pass processing can achieve low latency and transform records as they arrive.
- Multi-pass adds the wait time for pass 1 to finish before final outputs begin emitting.
- However, **one-pass that buffers all data to sort** still waits for all N elements before emitting sorted output, so it does not automatically yield low latency.
- Source I/O can be the bottleneck: scanning the same DB table twice may impose heavier load than all computation combined.
- Caching avoids repeated network I/O, yet **does not eliminate memory/disk costs** and introduces version management.

## 13. Replayability: Collections, Files, Databases, Brokers, and APIs

| Source Type | Re-Readable? | Conditions to Verify |
|---|---|---|
| Immutable in-memory `List` | Traversable multiple times | Not mutated underneath; fits in RAM |
| Consumed `Stream<T>` | **Cannot** reuse the same stream | Open a new stream from a reusable source |
| Single-use `Iterator`/`Spliterator` | Usually cannot rewind | Must create a new iterator or cache |
| Immutable file | Can reopen | Same version/checksum/snapshot; manage resources |
| Network `InputStream` | Usually single-use | Do not assume `reset()` works; must buffer or re-request |
| DB cursor / result set | Driver-dependent, usually forward-only | Snapshot isolation, transaction age, fetch size |
| Re-executed DB query | Can re-run | **Not guaranteed same dataset** if table mutates |
| Paginated API | Can re-request | Snapshot token, ETag/version, cursor validity, update lag |
| Broker / commit log | Replayable within retention | Offsets/partitions, retention, compaction, ACLs, checkpoints |
| Live sensor / device | May not replay | Persist events before running multi-pass logic |

**A source that supports calling again does not necessarily support accurate re-reading.** If a database mutates between passes, pass 1 may compute the mean on snapshot A while pass 2 emits rows from snapshot B. The output is then wrong even if the code contains no bugs.

### Designing Stable Snapshots

For two passes to observe the exact same set, use a mechanism such as:

- immutable files/objects with verified versions or checksums;
- consistent read transactions/snapshots supported by the database over the job duration;
- snapshot IDs or as-of versions on APIs;
- staged datasets with a manifest, record count, and completion status;
- log positions and a formal handoff protocol when transitioning from snapshot to stream.

Never assume `COUNT(*)`, `updated_at`, or query execution time proves both passes saw identical data.

## 14. Bounded Batch vs Unbounded Stream Differ on Completion Boundaries

### Bounded Batch

With a finalized file or snapshot, two-pass algorithms have a clear endpoint. Pass 1 can compute statistics, verify total record counts, and record metadata; pass 2 transforms and writes output once statistics are fixed.

A reliable workflow:

~~~text
[Lock source snapshot + version]
               |
               v
[Pass 1: parse/validate, statistics]
               |
               v
[Commit metadata: count, mean, snapshotId]
               |
               v
[Pass 2: read exact same snapshotId]
               |
               v
[Transform + write idempotent sink]
               |
               v
[Reconcile and commit COMPLETED status]
~~~

If pass 1 detects invalid values and excludes them from the mean, pass 2 **must apply the exact same validation and filtering policy**, avoiding elements being emitted that never entered the statistics or vice versa.

### Unbounded Streaming

A continuous event stream **has no final global mean** unless bounded in scope or defined relative to a point in time. Options:

1. **Running statistics:** compute and publish cumulative averages at each point, which are exact for the observed **prefix**, not the unknown future stream.
2. **Windowed statistics:** compute the mean for finite windows such as `[10:00,10:05)`, emitting when watermarks/closing policies permit.
3. **Result updates:** emit provisional results and upsert/retract as new data arrives.
4. **Buffer state or staging to re-read a window:** suitable when final window statistics must be applied back to every event in that window.
5. **Approximation:** use sketches or online models within contractual error bounds.

Do not say "streaming cannot re-read": a broker can replay from offsets within retention, and window state can be re-traversed. Rather, **a global result over an endless stream** differs semantically from a bounded batch, and replaying does not create a nonexistent final endpoint.

## 15. Event Time, Watermarks, and Late Data

A window `[10:00,10:05)` must normalize its values by that window's own mean. Suppose 100 events arrive yielding mean=20, and later an event with **event time 10:04:59** and value 100 arrives at processing time 10:10.

If the window allows late events, the mean can shift. Then:

- Values already normalized using mean=20 **no longer match** the updated mean.
- If final records were emitted once to an append-only sink that cannot update, past outputs cannot be corrected simply.
- You can **retain raw records in window state** to recompute and upsert.
- You can **replay the log** over the window range, given sufficient retention/snapshots and idempotent replay.
- Or define a cutoff where the window seals and route late events beyond it to side outputs/backfills.

Watermarks do not provide replayability; they track event-time progress per engine rules. **Allowed lateness**, state TTL, and replayable sources must be designed together if outputs depend on final window statistics.

### Single-Pass Ingestion Yet Multi-Record Output Corrections

As each event arrives, a running mean updates in one pass. However, if the system publishes a list of "normalized values" for all prior events, changing the mean requires **updating previously emitted outputs**. Updating the mean is single-pass; synchronizing all downstream outputs is a separate cost. Specify clearly what is single-pass: source reads, state updates, or output writes/revisions.

## 16. Iterative Algorithms and Problems That Truly Need Multiple Rounds

Not every hard calculation requires multiple passes, yet some problems are inherently **state-iterative**:

| Problem | Why Iterative? | Resource Considerations |
|---|---|---|
| Classic K-means | Assign points to centroids, update centroids, repeat until stopping condition | Each round typically scans all points or cached points |
| Iterative PageRank | Ranks update based on previous-round ranks | Multiple graph/edge passes and inter-worker communication |
| Optimization training over epochs | Repeated parameter updates from data | Batch/mini-batch/online streaming carry different semantics |
| Fixpoint algorithms | Loop until no state changes | Require convergence criteria or iteration caps |
| External merge sort | Merge runs over multiple I/O passes | Does not necessarily re-read the origin source |

These are **multi-pass by algorithmic design**. They cannot be replaced with a single `Stream.map(...)` without changing the method or convergence semantics. At the same time, do not claim "K-means must query the DB every round": you can cache or stage data, or use an online/streaming variant with different guarantees.

### Can It Stop Early?

Some searches need only **part of the source**:

~~~java
boolean anyInvalid = events.stream()
        .anyMatch(e -> !e.valid());
~~~

`anyMatch` can short-circuit as soon as a matching element is found. It is a terminal operation, yet **does not imply the entire dataset was traversed**. If you also need to write an audit log for **every record**, do not rely on a short-circuiting check.

Similarly, `findFirst`, `limit`, and `takeWhile` may stop early depending on source and pipeline traits. Measure how many records were **actually observed**, rather than assuming a terminal operation implies full traversal.

## 17. Distributed Processing: Distinguishing Scan, Shuffle, Spill, and Replay

In distributed environments, the cost of "one pass" is typically more complex than a Java loop.

~~~mermaid
flowchart TD
    A["Source: file, DB, log"] --> B["Parse / filter / map"]
    B --> C["Local accumulator"]
    C --> D["Shuffle by key"]
    D --> E["Merge partials / aggregate"]
    E --> F["Sink"]
    D -. "When RAM is insufficient" .-> G["Intermediate spill to disk"]
    G -. "Merge / re-read" .-> E
    F -. "On retry" .-> H["Restore checkpoint"]
    H -. "May re-read" .-> A
~~~

This diagram illustrates **distinct I/O types**, not a claim that every framework executes in this exact sequence.

Distinguish among:

- **Source scan:** reading origin data from DB/files/logs.
- **Local scan:** traversing an in-memory collection/cache on a worker.
- **Shuffle:** transferring data across workers by key; may persist intermediates.
- **Spill/merge:** writing/reading disk when memory is insufficient.
- **Replay:** re-reading due to retries, failures, or checkpoint recovery.
- **Iterative pass:** subsequent rounds required by an algorithm's state updates.

A job with one source scan that shuffles terabytes or spills across multiple passes can still be slower than a job with two source scans running locally, depending on infrastructure. **Minimizing source scan count is only one piece of total cost optimization.**

### Partial Merging and Hot Keys

If each worker sends only `(sum,count)` per key, network traffic is lower than shipping raw records. Yet a hot key with millions of elements can still bottleneck final aggregation or state stores.

Optimizations include local pre-aggregation, secondary sub-partitioning when operations are associative, incremental combining, and bounded buffers. Never partition keys arbitrarily while failing to combine them into the same final key output.

## 18. Checkpoints, Retries, and Guarantees After a Single Read

Reading a source in one pass **does not** guarantee each event is processed and committed once. A failure after writing to the sink but before checkpointing can cause the source to be re-read:

~~~text
Read E1 → add to aggregate → write sink
                                 |
                                 v
                        Crash before checkpoint
                                 |
                                 v
                     Replay E1 from old offset
~~~

If the sink executes `total += amount` without idempotency or retraction, replay can **double** the total. Conversely, advancing the checkpoint past an event before the sink commits durably can **lose** results on failure.

Thus, physical source reads under retries can exceed **intended algorithmic passes**. Separate:

- **Algorithmic passes:** logical passes on the failure-free path.
- **Physical read attempts:** actual reads including retries, cache misses, or recovery.
- **Processing semantics:** at-most-once, at-least-once, or exactly-once within defined boundaries.
- **Commit semantics:** when outputs are durably written and checkpoints become valid.

### What Must Multi-Pass Jobs Checkpoint?

For two-pass centering:

1. Pass 1 must record the **snapshot ID** and final summary statistics, such as count and mean.
2. Pass 2 must use that exact snapshot ID and identical parse/filter rules.
3. If pass 2 is interrupted, it can resume partially or fully using an idempotent sink keyed by `(snapshotId,recordId,policyVersion)`.
4. If staging data was deleted before retries finish, recovery cannot be guaranteed.
5. **COMPLETED** status must only be published after the sink commits, not merely because the mean was computed.

For iterative jobs, also record **iteration number** and per-round state; never recover mid-way by mixing state from two different rounds.

## 19. Practical Architectural Decision for Non-Replayable Sources

Suppose the source is a device streaming over a live connection with no history retention. The end-of-day report must return **each measurement centered by that day's final mean**.

Three viable designs:

| Design | Source Replayable? | How It Meets the Contract |
|---|---|---|
| Persist all events to durable storage first | Does not require source replay | Build daily snapshot in storage, compute mean, then read staging to center |
| Streaming with running mean | No full buffering needed | Meets **prefix mean** only, not end-of-day final mean |
| Emit provisional + corrections | Avoids re-reading source if enough data/metadata is kept | Sink must support updating prior outputs; revision cost can be high |

If **the exact final mean** and **single-emission per event** are required from a non-replayable source, the pipeline must **persist the events or sufficient data to re-emit** itself. If a device only pushes over the network with no durable ingestion buffer, a crash before persisting events can lose data **before the algorithm even starts**.

Data processing design must account for ingestion durability, not just loop optimization.

## 20. Choosing Among RAM, Disk, I/O, and Approximation

Quick selection table:

| Priority Constraint | Option to Consider | What to Verify |
|---|---|---|
| Low RAM, reliable replayable source | Two source passes, small accumulators | Bandwidth/I/O, consistent snapshots |
| Single-read source, disk available | Durable staging then multi-pass | Disk capacity, checksums, cleanup, retention |
| Approximate output acceptable | Sketch, sampling, online algorithm | Error bounds, confidence, data limits |
| Low real-time latency required | Running/windowed state, updates/retractions | Event time, late data, output revisions |
| Large source, small dimension | Hash join with cached dimension | Dimension versioning, memory, updates |
| Exact top-K with small K | Single-pass O(K) heap | Tie-breaker and update/delete handling |
| Full sort exceeding RAM | External sort, sort-merge | Intermediate I/O, spill, shuffle |
| Every change event needed | Change log/CDC rather than snapshot polling | Retention, checkpoints, idempotent sinks |
| Iterative convergence | Cached data, iterative framework | Round counts, checkpoints, stopping criteria |

No option wins universally. Two passes over local NVMe can be faster and safer than one pass over a network source combined with tens of gigabytes of RAM. Conversely, a single-pass accumulator near the source can save immense resources when only sums/counts are needed.

## 21. Verifying with Invariants and Resource Benchmarks

An algorithm that runs fast yet produces different outputs upon re-partitioning, retries, or input reordering fails correctness. Verify **correctness** before benchmarking performance.

### Result Invariants

Given the same valid snapshot and policy:

~~~text
one_pass_sum(input) = reference_sum(input)

mean(input) = sum(input) / count(input)   when count > 0

two_pass_centering[i] = input[i] - globalMean(input)

sum(partialCount) = totalCount

topK_heap(input,K) = topK_sort_reference(input,K)
  (under identical tie and duplicate rules)
~~~

Floating-point invariants should be verified with domain- and algorithm-appropriate tolerances; avoid bit-for-bit equality checks when merges reorder additions or introduce valid floating-point drift. For currency, use contractual decimal or integer representations.

### Test Matrix

| Test Case | Data / Scenario | What to Confirm |
|---|---|---|
| Empty dataset | Zero elements | Count=0; mean/variance undefined |
| Single element | `[7]` | Mean=7; population variance=0; sample variance undefined |
| Identical values | `[5,5,5]` | Variance=0; Top-K keeps proper occurrence counts |
| Extreme values | Doubles near limits, huge long sums | Overflow and precision controlled |
| `NaN`/infinity | Anomalous sensor data | Validated or routed away, never poisons accumulators |
| K=0 or K>N | Top-K | Accurate output, no empty-heap access |
| Tied values at K boundary | Multiple tied elements | Retains exact count / deterministic tie-breaker |
| Consumed stream | 2 terminal operations on same stream | Rejected; fresh stream opened properly |
| Single-pass Iterator | Non-rewindable iterator | Never assumed re-readable |
| Source mutates mid-way | File edited, API updated between passes | Snapshot locked or mismatch detected; no inconsistent output published |
| Inconsistent filtering | Pass 1 drops nulls, pass 2 keeps them | Caught via count/schema/checksum |
| Truncated source | Connection drops mid-pass | Does not publish COMPLETED status |
| Massive input | N far exceeds RAM | Bounded-memory algorithm does not materialize all elements |
| High key cardinality | `groupBy` over many IDs | State scales with groups and triggers alerts |
| Distributed | Same input split into partitions | Partial aggregates merge to equivalent totals |
| Hot key | One key receives most traffic | Backpressure/state preserves correctness |
| Checkpoint replay | Event read twice | Sink does not double-count beyond contract |
| Crash between pass 1 & 2 | Metadata saved, staging intact | Recovery reuses matching snapshot/mean |
| Crash during pass 2 | Partial output committed | Idempotent retry without duplication or loss |
| Late event | Window mean shifts | Upsert/retraction/backfill per policy |
| Log retention expired | Old window unreplayable | Clear failure and recovery procedure |
| Idle stream, not EOF | Streaming pause | Does not confuse temporary emptiness with finality |
| Parallel Stream | Shared mutable accumulator | No races; uses proper collector/merge or sequential run |

Tests must observe more than outputs: verify **elements actually read, physical passes executed, peak memory, spill bytes, throughput, latency, and commit status**.

## 22. Instrumenting to Know How Many Passes Actually Occurred

Useful metrics:

| Metric | What It Tracks |
|---|---|
| `source_records_read_total` | Actual records read, including retries |
| `source_bytes_read_total` | Bytes read from source |
| `source_scan_passes_total` | Number of source scan passes opened |
| `intermediate_bytes_written_total` | Staging/spill bytes written |
| `intermediate_bytes_read_total` | Staging/spill bytes re-read |
| `records_emitted_total` | Outputs emitted |
| `working_set_bytes` / `heap_used_bytes` | RAM usage |
| `group_state_entries` | Accumulators per key/window |
| `state_checkpoint_bytes` | State size persisted in checkpoints |
| `pipeline_latency_seconds` | End-to-end latency |
| `source_read_latency_seconds` | Source read latency |
| `shuffle_bytes_total` | Data transferred between workers |
| `backpressure_time_seconds` | Time spent throttled |
| `retry_records_total` | Records re-read due to failures |
| `snapshot_mismatch_total` | Detected mismatches between passes |
| `sink_commit_failure_total` | Outputs failing durable commit |

Avoid high-cardinality labels like `eventId` or customer names in metrics. For investigating specific records, use controlled logging/tracing with source ID, snapshot ID, cursor, and stage.

### Fair Benchmarking Conditions

To compare one-pass vs two-pass meaningfully:

1. Use **the same snapshot**, identical validation rules, and identical outputs.
2. Measure **full end-to-end time** from source read to sink commit, not just one isolated method.
3. Measure peak RAM, GC, bytes read/written, network, CPU, shuffle, and spill.
4. Run against datasets with realistic key distributions and payload sizes.
5. Ensure **business equivalence**; do not compare an approximate one-pass against an exact two-pass and merely declare one faster.
6. Benchmark failure/retry and recovery costs, not just the happy path.

A tiny in-memory microbenchmark can yield the exact opposite conclusion of a 20 GB IOPS-bound database job.

## 23. Common Design Mistakes

1. **Assuming a pipeline with multiple `map/filter` steps is multi-pass.** Multiple steps often execute in one traversal.
2. **Reusing a `Stream` after a terminal operation.** Consumed streams cannot be reused.
3. **Thinking one-pass always means O(1) RAM.** Sets, Maps, sorts, buffers, and join state can still hold O(N) data.
4. **Thinking sorting requires re-reading the source.** You can read once, store, and sort—shifting the cost to RAM/disk.
5. **Thinking exact top-K requires sorting the entire set.** An O(K) heap works in one pass without complex retraction updates.
6. **Thinking exact median only needs scalar variables like sum/count.** Over arbitrary inputs, it usually requires retaining more data or using external algorithms.
7. **Computing mean from unweighted local means.** Always track counts or use proper merge formulas.
8. **Reading a file twice while the source mutates.** Outputs will no longer correspond to pass 1 statistics.
9. **Re-calling an HTTP/API endpoint assuming identical snapshots.** Require proper version/ETag/snapshot tokens.
10. **Confusing retries with planned algorithmic passes.** Failures increase physical reads.
11. **Omitting `try-with-resources` on file streams.** Causes resource leaks.
12. **Calling `sorted().limit(K)` on huge streams without considering state.** Can buffer data past RAM limits.
13. **Using unsynchronized mutable accumulators with `parallelStream()`.** Produces race conditions and wrong results.
14. **Treating an unbounded stream as having a final global mean.** Use windows, prefixes, or approximations.
15. **Treating watermarks as a data replay mechanism.** Watermarks do not regenerate lost events.
16. **Setting TTL too short just to save RAM.** Can evict state needed for joins or late updates.
17. **Optimizing source pass count while ignoring shuffle/spill/checkpoint costs.** Total I/O can stay high.
18. **Marking a batch COMPLETED after pass 1 before pass 2/sink writes finish.** Reports false success.
19. **Ignoring null/NaN when computing statistics.** Corrupts means or poisons accumulators.
20. **Changing parse/filter rules between passes.** Means and outputs reflect mismatched datasets.

## 24. Checklist for Deciding One-Pass vs Multi-Pass

- [ ] Defined the **final output**: aggregation, top-K, full sort, per-record normalization, iterative model, or join.
- [ ] Separated **source passes**, intermediate data traversals, pipeline stages, and retry attempts.
- [ ] Determined whether the algorithm can update an accumulator incrementally as each event arrives.
- [ ] Estimated state by record count, key count, K, active windows, and retention.
- [ ] Determined whether outputs depend on **unseen future data** for exact per-record calculations.
- [ ] If re-reading is needed, verified whether the source supports consistent snapshot replay or requires staging.
- [ ] If staging intermediate data, accounted for RAM/disk capacity, cleanup, TTL, checksums, and read/write I/O.
- [ ] In Java, managed `Stream`, Iterator, file/DB cursor, and resource lifecycles properly.
- [ ] In batch, enforced snapshots/versions, identical parse policies across passes, reconciliation, and checkpoints.
- [ ] In streaming, selected prefix/window/final/provisional semantics, watermarks, late data, and correction mechanisms.
- [ ] In distributed execution, verified associative partial merges and measured shuffle/spill/hot-key costs.
- [ ] Designed idempotent sinks or transactions so replays never duplicate results.
- [ ] Tested empty sets, invalid values, K=0, ties, mid-run source mutations, crash/restart, and late data.
- [ ] Benchmarked source I/O, CPU, peak RAM, network/shuffle, spill, backpressure, and checkpoints.
- [ ] If using approximation over exactness, documented error bounds and usage conditions.

**Takeaway:** **Single-pass processing** means an algorithm can consume elements sequentially and update state/results without forcing another scan of the source; it does **not** imply zero memory or immediate output emission. **Multi-pass** can save RAM at the expense of I/O and requires consistent snapshots. In **DATA_PROCESSING**, the right choice depends on output requirements, source traits, key and window counts, replayability, intermediate storage costs, checkpointing, and correctness verification—from Java Collections and the Stream API through batch, streaming, and distributed processing systems.
