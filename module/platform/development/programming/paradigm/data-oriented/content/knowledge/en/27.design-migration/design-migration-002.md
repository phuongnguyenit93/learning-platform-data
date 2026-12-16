# Choosing One Measurable Processing Path to Migrate First

When an application has evolved over many years in an object-oriented style, a proposal to "migrate to Data-Oriented Programming (DOP)" is easily misinterpreted as rewriting the entire domain model, turning every object into arrays, or moving every system to ECS. That approach carries severe risk: the scope is too broad, legacy behavior is hard to verify, migration cost climbs, and it becomes unclear which part actually improved performance.

A better starting point is **choosing a single concrete processing path with clear data boundaries, before-and-after measurements, and a way back to the legacy path if goals are not met**. That could be a metrics aggregation batch, a state-update loop, an event-filtering step, a data transformation, or a well-structured query. Rather than committing to "re-architect into DOP," we commit to a small change with **a hypothesis, a contract, a baseline, verification checks, and stopping criteria**.

This lesson belongs to the **Design Migration** chapter of the `DATA_ORIENTED_PROGRAMMING` module. The module's scope is data-centric design thinking: expressing contracts explicitly, minimizing mutable state, separating processing from data representation; while examining memory layout, locality, ECS, batching, and SIMD to balance understandability with performance. During design migration, that principle leads to a practical question: **which processing path is important enough, isolated enough, and measurable enough for the first experiment?**

After this lesson, you will be able to:

1. Distinguish a **processing path** from a class, a data table, or the entire system.
2. List and score candidates by impact, measurability, isolation, risk, and rollback capability.
3. Define input/output contracts, immutability, missing states, ordering, and side effects before writing a DOP version.
4. Measure a baseline on a representative workload, including skewed distributions and layout-conversion costs.
5. Try two Java 17 implementations: row-wise `List<Reading>` processing and columnar primitive batch processing, then compare outputs.
6. Design a rollout following **shadow → canary → expansion → legacy removal**, with clear Go/No-Go criteria.
7. Evaluate **end-to-end** performance rather than just hot-loop speed.

## 1. What Is a Processing Path and Why Pick One First?

In this lesson, a **processing path** is a sequence of steps transforming a defined set of inputs into a defined output or side effect:

```text
Input → Validate/Decode → Transform/Filter/Aggregate → Output/Publish
```

For example, a telemetry system may have multiple processing paths:

| Processing Path | Input | Output | Frequency | Characteristics |
| --- | --- | --- | --- | --- |
| Compute per-minute sensor stats | Measurements within one minute | Sum, missing count, alert count | Batched | Can be extracted as a pure function, easy to test. |
| Send alerts to customers | Alerts to emit | Email/push event | Real-time events | Side effects, ordering, retries, and idempotency are complex. |
| Fetch device configuration | Device ID | Configuration | Per request | Likely bound by DB/network rather than JVM layout. |
| Rebuild history index | Millions of events | New lookup index | Scheduled job | High throughput, but stateful with checkpoints. |
| Update ECS per frame | Position/velocity components | New state | 30–120 times/sec depending on app | Hot loop, but requires ownership and entity mapping. |

**Choosing one processing path** does not mean editing only a single method. It means identifying a **business unit with explicit inputs, outputs, dependencies, and measurements**. You may need boundary adapters and edits to a few classes, without pulling the entire domain model into a new design unnecessarily.

### 1.1. Vertical Slice, Not "Change Every Class in the Package"

A sufficiently small *vertical slice* can look like:

```mermaid
flowchart LR
    A["Validated inputs"] --> B["Adapter: rows → columns"]
    B --> C["DOP kernel: batch processing"]
    C --> D["Immutable domain result"]
    D --> E["Existing output adapter"]
    A --> F["Legacy processing path"]
    F --> D
```

Initially, **the legacy path remains in place** for comparison and rollback. Both paths can share the validator and output writer, replacing only the transformation expected to deliver gains. This isolates whether any difference comes from the **kernel**, **data packing**, or **external system communication**.

### 1.2. Signs of a Good Candidate

A strong pilot processing path typically has:

- **Clear business or operational value:** consumes significant CPU/GC, inflates p95/p99, increases batch cost, or limits throughput.
- **Substantial, repetitive volume:** the same transformation runs often enough for improvements to matter.
- **Capturable inputs and outputs:** does not require reconstructing ambiguous mutable state scattered across many places.
- **Clear single owner/team:** easy to review the contract and monitor.
- **Mostly deterministic transformation:** minimal direct I/O, minimal reliance on wall-clock time or global randomness.
- **Semantic verification available:** checkable per record or summary, not just by runtime duration.
- **Toggleable switch:** feature flag, routing, or revert can restore the legacy path.

A large computation that cannot be measured, mixes many side effects, or lacks reliable test data may **not be the best first candidate**, even if it looks "hot" in a profiler.

## 2. Start from Bottleneck Evidence, Not Architectural Preference

**DOP is not automatically faster than OOP on every workload.** If the system is slow because it makes 100 DB calls per request, changing object layout may make no noticeable difference. If the system spends most of its time waiting on the network, SIMD will not fix wait time.

Before picking a processing path, build an observation map:

| Metric Group | What to Measure | Decisions Supported |
| --- | --- | --- |
| Latency | Request p50/p95/p99 and per-stage durations | Which stage hurts user experience. |
| CPU | CPU samples, cycles, instructions, branch behavior if available | Whether the kernel genuinely consumes significant CPU. |
| Allocation/GC | Bytes/op, objects/op, GC pause/CPU | Whether changing representation can reduce heap pressure. |
| Memory | Peak heap, resident memory, working set | Whether SoA and auxiliary buffers raise peak usage too much. |
| Cache/I/O | Cache/TLB misses, disk reads, network calls | Whether access patterns or I/O is the true bottleneck. |
| Throughput | Records/s, batches/s, requests/s | Efficiency on identical amounts of work. |
| Correctness | Mismatch count, error rate, output order and values | Whether the new version still satisfies the contract. |

On the JVM, JFR, async-profiler, and application metrics help narrow down hotspots; JMH can then verify the isolated kernel. Avoid running every profiler at once since profilers themselves add overhead. Use the measurements that answer the specific question.

### 2.1. Example of a Specific Hypothesis

**Weak hypothesis:** "Rewriting to SoA will run faster."

**Testable hypothesis:**

> In the job aggregating 500,000 measurements per minute, allocating many `Reading` objects and boxing `Integer` increases GC. If data is packed into a primitive batch with a validity mask and reused across three aggregation steps, end-to-end throughput can increase by at least 15% without changing alert counts, value sums, or p95 latency. Peak memory does not rise by more than 10%, and zero mismatches occur.

Here, 15%/10% are **example criteria chosen by the team**, not guaranteed DOP gains. Real numbers and thresholds must be driven by the workload, SLOs, and implementation cost.

### 2.2. Use Amdahl's Law to Avoid Over-Optimistic Expectations

If the kernel targeted for replacement takes fraction `p` of end-to-end time, and the new version speeds up the kernel by `s` times, the ideal speedup (ignoring added overhead) is:

\[
S_{\mathrm{total}}=\frac{1}{(1-p)+p/s}.
\]

For example, if the kernel takes **20%** of total time, even making it **2x** faster yields a total speedup of only:

\[
\frac{1}{0.8+0.2/2}=\frac{1}{0.9}\approx1.11.
\]

That is roughly an **11%** speedup, corresponding to a **10% reduction in total time** in the ideal model. Once packing or output creation costs are added, the net effect may be smaller or negative. Therefore, **measuring work share before rewriting** prevents heavy investment in a non-bottleneck.

## 3. Select Candidates Using an Impact and Risk Matrix

You can score each processing path with a simple rubric. Scores from 1 to 5 reflect **team discussion judgments**, not replacements for profiler or correctness evidence.

| Criterion | Score 1 | Score 5 | Suggested Weight |
| --- | --- | --- | ---: |
| Potential impact | Low frequency, off the critical path | High load, clear CPU/GC or latency share | 30% |
| Measurability & reproducibility | No traces, unknown expected output | Samples, oracle, and stable baseline exist | 25% |
| Processing isolation | Entangled with many side effects | Clear input/output boundary | 20% |
| Safety/rollback | Hard to run in parallel, hard to revert | Flag, snapshot, shadow, and canary possible | 15% |
| Small-scope feasibility | Requires system-wide schema changes | Independent batch/job/system | 10% |

With `score_i` in `[1,5]` and weights `w_i` summing to 1:

\[
\operatorname{priority}(path)=\sum_i w_i\,score_i.
\]

If a mandatory safety criterion **fails**, a candidate can still be disqualified despite a high total score. This is a discussion prioritization matrix, **not a formula that proves architectural correctness**.

### 3.1. Example Scoring of Three Processing Paths

**Note:** Scores below are hypothetical examples, not measurements of a real system.

| Candidate | Impact (30%) | Measurable (25%) | Isolation (20%) | Rollback (15%) | Small Scope (10%) | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Per-minute telemetry aggregation | 4 | 5 | 5 | 5 | 4 | **4.60** |
| Send push notifications | 3 | 3 | 1 | 1 | 2 | **2.20** |
| Generate end-of-month report | 3 | 4 | 4 | 4 | 3 | **3.60** |

In this example, **per-minute telemetry aggregation** is the first trial candidate: it operates on batches, has verifiable outputs, and is independent enough to run two implementations. Sending push notifications involves side effects and retries, making it unsuitable as a starting point before separating computation from delivery.

### 3.2. Candidates to Defer

- A path whose input data variants are not yet known.
- A task mostly waiting on remote I/O when the proposal only changes a CPU loop.
- Global mutations with complex business ordering and no replay mechanism.
- An API that cannot fall back to legacy outputs on rollback.
- A system lacking an owner and mismatch logging.
- A transformation whose "correct" output is undefined (e.g., unclear ordering or rounding).

**Deferring** does not mean permanently rejecting migration. First clarify the contract, assemble reference datasets, or separate side effects so the path becomes measurable and testable.

## 4. Write the Processing Contract Before Optimizing Representation

Before migrating a processing path, write a **contract card** covering:

| Section | Decisions Required |
| --- | --- |
| Input | Types, counts, units, batch boundaries, missing state. |
| Semantics | What each field represents; behavior for `null`, 0, negatives, and extremes. |
| Output | Values, ordering, multiplicity, rounding, and serialization. |
| Errors | Are invalid inputs rejected, skipped, or sent to dead-letter? |
| Time | Which clock, which timestamp; does event ordering matter? |
| State | What is read/written, who owns it, whether snapshots are immutable. |
| Side effects | DB writes, published events, emails; retry and idempotency rules. |
| Equivalence | Exact match, tolerance, by ID, or by multiset? |
| Measurement | Records/s, CPU, memory, GC, latency, errors/mismatches, setup cost. |
| Rollback | At what point can traffic route back to legacy without losing events? |

### 4.1. Distinguish Equal Values from Equal Identity

If both implementations return a sum of 100 yet assign alerts to different sensors, they are **not equivalent**. For row-level outputs, compare by stable ID and timestamp, not just counts or sums.

When converting input from AoS to SoA, every column must preserve **the same row alignment**. Reordering `values[]` while forgetting `sensorId[]` can make the loop fast while computing the wrong answer.

### 4.2. Intentional Differences Must Be Recorded as Contract Changes

Suppose the old version treats `null` as a missing measurement, while the new version treats `null` as 0. Even if simpler and faster, that is a **business behavior change**, not a behavior-preserving refactor.

Similarly, if the old version triggers an alert when `value >= threshold`, while the new version alerts only when `> threshold`, behavior differs at the boundary. Version the contract, update tests, and roll out as a **feature change** rather than mixing it into a DOP experiment.

### 4.3. Purify the Kernel Before Migrating

For a path containing I/O:

```text
Read data → Validate → Compute → Write DB → Publish
```

Extract `Compute` into a function that does not write to the DB, emit events, read system time, or touch global randomness. Both old and new versions receive the same input snapshot; **only one result is allowed to trigger side effects**.

If "current time" is needed, pass `Instant now` as a captured input instead of calling `Instant.now()` inside each implementation. If randomness is needed, pass a seed/random sequence or the generated input itself. This makes equivalence comparisons fair and reproducible.

## 5. Establish a Baseline: Do Not Optimize Without Reference Numbers

A minimal baseline requires **two sets of information**:

1. **Current correctness:** which inputs produce which outputs, behavior with `null`, duplicate IDs, overflow, invalid data, and ordering.
2. **Current performance:** throughput, latency, CPU/GC, memory, volume, and input distributions under representative conditions.

### 5.1. Measure at Multiple Layers

| Layer | Purpose | Do Not Conclude |
| --- | --- | --- |
| Kernel microbenchmark (JMH) | Inspect loop/compute cost with warmup/forking. | That end-to-end requests will speed up proportionally. |
| Batch/function benchmark | Includes packing, allocation, validation, output. | That DB/network is no longer a bottleneck. |
| Shadow on live data | Verify correctness, observe extra CPU/memory. | That both paths run identically under isolated load; shadow adds overhead. |
| Canary/integration | Measure p95/p99, throughput, GC, error rate under real routing. | That 100% traffic behaves like the first 1%. |

### 5.2. Do Not Rely on a Single "Clean" Dataset

A telemetry path should at least include:

- Small, medium, and large batches; empty and single-row batches.
- `missing` at 0%, 10%, 50%, or realistic ratios.
- Negative values, 0, exact threshold, and above-threshold values.
- Data grouped by sensor, shuffled, and with hot sensors/long tails.
- Working sets fitting inside cache and exceeding cache.
- Peak-hour traffic data, not just daily averages.

If production sees 95% of queries hitting 1% of sensors, a uniform benchmark misrepresents cache locality. **Record seeds, generators, histograms, and distinct key counts** to avoid confusing distribution differences with design differences.

### 5.3. Collect Enough to Reproduce Safely

Prefer synthetic records matching real distributions or traces scrubbed of sensitive data per policy. Never freely copy customer data into benchmarks. When production data is required, work only inside authorized environments with strict access control and retention limits.

Avoid datasets made of repeating identical numbers: JIT, caches, and branch predictors can optimize unrealistically well, leading to false conclusions about varied workloads.

## 6. Case Study: Migrating Only the Telemetry Aggregation Path

Suppose an application uses Java 17 with a list of objects:

```java
record Reading(long sensorId, long timestampMillis, Integer value) {}
```

Each minute, a batch arrives containing measurements already decoded and validated at the ingestion boundary. The job computes four values:

1. `validCount`: number of measurements with `value != null`.
2. `missingCount`: number of measurements with `value == null`.
3. `alertCount`: number of valid measurements with `value >= threshold`.
4. `sum`: sum of valid values, using `long` and **rejecting overflow**.

We do **not** modify the batch ingestion API, database, serializer, or alerting system. We replace only `List<Reading> → Summary` with a path computing over primitive arrays and a validity mask. Because this path has **no side effects**, comparing both paths does not double-emit alerts.

### 6.1. Contract Card

| Property | Example Rule |
| --- | --- |
| Input | `List<Reading>` already validated at boundary, containing no `null` `Reading` elements. |
| Identity | `sensorId` and `timestampMillis` are preserved when packed; unique IDs are not required since one sensor may report multiple times. |
| Missing | `Reading.value() == null` is missing; excluded from `sum` and `alertCount`. |
| Zero | A value of 0 is valid data and counted in `validCount`. |
| Alert | Values **greater than or equal to** `threshold` count as alerts. |
| Sum | Accumulated into `long` with `Math.addExact`; throws on overflow, never wraps. |
| Output | An immutable `Summary` with identical type and meaning for both implementations. |
| Ordering | Aggregation is commutative under integer addition **when not overflowing**; input order does not alter the summary. Packing preserves row order. |
| Side effects | No DB writes and no event publishing inside either summarize function. |
| Rollback | A router can select the old implementation for an entire batch without changing output format. |

**Key point:** DOP does not force changing domain value types or turning the entire application into columns. `Summary` remains a simple record, and adapters may still handle objects; only **the measured processing zone** uses `int[]` and `boolean[]`.

### 6.2. Before/After Layout

```mermaid
flowchart TD
    I["Input: List<Reading>"] --> OLD["Old kernel: for Reading row"]
    I --> P["Adapter: pack rows"]
    P --> B["Batch: ids[], times[], values[], present[]"]
    B --> NEW["New kernel: for i = 0..size-1"]
    OLD --> S["Summary(valid, missing, alerts, sum)"]
    NEW --> S
```

With the new approach, the computation loop only reads `values[]` and `present[]`; `sensorId[]` and `timestampMillis[]` remain available to preserve identity for debugging or subsequent batch steps. Potential gains come from contiguous primitive access, fewer dereferences/unboxing, and reusing the layout across multiple passes.

In return, `pack` must iterate source objects, allocate arrays, and copy data. If only a single summary is computed, this overhead may exceed kernel savings; if the same batch serves multiple downstream passes, the cost can be amortized.

## 7. Standalone Java 17 Example: Baseline and SoA Under the Same Contract

Place the demo file under package `edu.dop.migration`:

```text
src/main/java/edu/dop/migration/MigrationSliceDemo.java
```

The code below runs on Java 17 with no external libraries. It is a **correctness demonstration**; it does not by itself prove the new path is faster.

```java
package edu.dop.migration;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class MigrationSliceDemo {
    private MigrationSliceDemo() {}

    public record Reading(
        long sensorId,
        long timestampMillis,
        Integer value
    ) {}

    public record Summary(
        long validCount,
        long missingCount,
        long alertCount,
        long sum
    ) {}

    // Old path: row-wise traversal (object-level Array of Structures).
    public static Summary summarizeRows(
            List<Reading> rows, int threshold) {
        Objects.requireNonNull(rows, "rows");
        long valid = 0L;
        long missing = 0L;
        long alerts = 0L;
        long sum = 0L;

        for (Reading row : rows) {
            Objects.requireNonNull(row, "row");
            Integer reading = row.value();
            if (reading == null) {
                missing++;
                continue;
            }
            valid++;
            sum = Math.addExact(sum, reading.longValue());
            if (reading >= threshold) {
                alerts++;
            }
        }
        return new Summary(valid, missing, alerts, sum);
    }

    // Batch owned exclusively by the new processing path.
    public static final class Batch {
        private final long[] sensorIds;
        private final long[] timestamps;
        private final int[] values;
        private final boolean[] present;

        private Batch(int count) {
            sensorIds = new long[count];
            timestamps = new long[count];
            values = new int[count];
            present = new boolean[count];
        }

        public static Batch fromRows(List<Reading> rows) {
            Objects.requireNonNull(rows, "rows");
            Batch result = new Batch(rows.size());
            for (int i = 0; i < rows.size(); i++) {
                Reading row = Objects.requireNonNull(
                    rows.get(i), "row");
                result.sensorIds[i] = row.sensorId();
                result.timestamps[i] = row.timestampMillis();
                Integer reading = row.value();
                result.present[i] = reading != null;
                result.values[i] = reading == null ? 0 : reading;
            }
            return result;
        }

        public int size() {
            return values.length;
        }

        // For correctness tests; never expose mutable arrays.
        public List<Reading> snapshotRows() {
            List<Reading> result = new ArrayList<>(size());
            for (int i = 0; i < size(); i++) {
                result.add(new Reading(
                    sensorIds[i],
                    timestamps[i],
                    present[i] ? values[i] : null));
            }
            return List.copyOf(result);
        }
    }

    // New path: kernel operating over primitive columns.
    public static Summary summarizeColumns(
            Batch batch, int threshold) {
        Objects.requireNonNull(batch, "batch");
        long valid = 0L;
        long missing = 0L;
        long alerts = 0L;
        long sum = 0L;

        for (int i = 0; i < batch.size(); i++) {
            if (!batch.present[i]) {
                missing++;
                continue;
            }
            int reading = batch.values[i];
            valid++;
            sum = Math.addExact(sum, (long) reading);
            if (reading >= threshold) {
                alerts++;
            }
        }
        return new Summary(valid, missing, alerts, sum);
    }

    public static Summary summarizeWithPacking(
            List<Reading> rows, int threshold) {
        Batch batch = Batch.fromRows(rows);
        return summarizeColumns(batch, threshold);
    }

    public static void main(String[] args) {
        List<Reading> rows = List.of(
            new Reading(1, 100, 65),
            new Reading(2, 101, null),
            new Reading(3, 102, 0),
            new Reading(4, 103, 70),
            new Reading(5, 104, -10),
            new Reading(6, 105, 71)
        );
        final int threshold = 70;

        Summary expected = new Summary(5, 1, 2, 196);
        Batch packed = Batch.fromRows(rows);
        Summary oldResult = summarizeRows(rows, threshold);
        Summary newResult = summarizeColumns(packed, threshold);
        Summary endToEnd = summarizeWithPacking(rows, threshold);

        // Verify both raw data preservation and summary equivalence.
        if (!rows.equals(packed.snapshotRows())) {
            throw new AssertionError("Packing skewed id/time/value");
        }
        if (!expected.equals(oldResult) ||
            !expected.equals(newResult) ||
            !expected.equals(endToEnd)) {
            throw new AssertionError("Processing paths are not equivalent");
        }

        System.out.println(oldResult);
        // Summary[validCount=5, missingCount=1,
        //         alertCount=2, sum=196]
    }
}
```

### 7.1. Three Important Takeaways from the Example

**One contract, two algorithms.** Both use the same condition `reading >= threshold`, the same `null` exclusion, and the same `Math.addExact`. Do not change alert rules or overflow handling just to make the new version faster.

**Packing is a separate step with real cost.** `Batch.fromRows` allocates four arrays and converts `Integer?` into `int` + validity. Measuring only `summarizeColumns(packed)` measures the kernel once columnar data already exists; never label that as the end-to-end time from object input to output.

**Do not expose arrays to callers.** The arrays are private; only `snapshotRows()` creates new records for identity verification. When later adding sorting, filtering, or compaction, apply the same permutation across `sensorIds[]`, `timestamps[]`, `values[]`, and `present[]`.

### 7.2. What the Example Leaves Unsolved

- Inputs are assumed **validated at the boundary**. The class does not check timestamp or `sensorId` validity; if both paths must reject negative IDs, place shared validation before routing.
- `List<Reading>` is assumed to be a snapshot not mutated during execution. If inputs change concurrently, equivalence is not guaranteed.
- The batch performs only one aggregation pass; packing benefits appear only when measured and reused across multiple passes.
- No alerts are emitted or persisted inside these functions; if real logic emits per-sensor events, verify the full `(sensorId, timestamp, event)` tuples and idempotency.
- `Integer` incurs boxing/object footprint, yet the JIT optimizes each path differently. Never assume columnar code is always faster.
- Using `long` lowers overflow risk compared to `int`, but `Math.addExact` is still required to enforce the overflow-rejection contract.

### 7.3. Minimum Correctness Test Cases

| Input | Expected Output / Behavior |
| --- | --- |
| Empty batch | `Summary(0,0,0,0)`. |
| Single element `value = null` | `valid=0, missing=1, alerts=0, sum=0`. |
| Single element `value = 0` | `valid=1, missing=0, sum=0`; alert depends on threshold. |
| `value == threshold` | Triggers alert because of `>=`. |
| Negative values | Added to sum, not treated as missing. |
| Records with out-of-order timestamps | Summary is order-independent under this contract. |
| Two records with the same `sensorId` | Treated as two measurements; not silently deduplicated. |
| Multiple extreme values | If sum exceeds `long`, must throw `ArithmeticException` instead of wrapping. |
| A `null` row inside the list | Both legacy and pack reject with `NullPointerException`. |

**Note on overflow:** with `int` values and a Java list bounded by `int` size, summing a single illustrative batch practically cannot overflow `long` with just a few elements. If a future aggregator accumulates across many batches in one `long` state, overflow checking becomes especially critical. Do not write a test expecting impossible overflow in this fixture; test multi-batch accumulators or widen value domains when needed.

## 8. JMH: Measuring the Isolated Kernel and End-to-End Cost

A common measurement mistake when migrating to DOP:

```text
Old:  List<Reading> → summarizeRows()              [includes everything]
New:  pre-existing int[] → summarizeColumns()      [omits packing cost]
```

This is **not** a comparison at the same input boundary. It is useful for inspecting the new kernel's capacity, yet it does not prove processing `List<Reading>` once will be faster. When choosing the first path, measure at least three cases:

| Measurement | Unit of Work | Interpretation |
| --- | --- | --- |
| **Baseline rows** | One batch from `List<Reading>` | Legacy path time. |
| **Columns prepacked** | One prebuilt `Batch` | Kernel potential on columnar data; setup amortized or excluded. |
| **Columns including pack** | One batch from `List<Reading>` | Pack + compute time; closer comparison against baseline. |

Only when the real application already receives columnar inputs or **reuses the batch multiple times** is the prepacked measurement a fair proxy for runtime cost.

### 8.1. Illustrative JMH Code

Create `MigrationSliceBenchmark.java` in the same `edu.dop.migration` package within a benchmark source set configured with **JMH core and annotation processor**:

```java
package edu.dop.migration;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
public class MigrationSliceBenchmark {
    private static final int THRESHOLD = 70;

    @State(Scope.Thread)
    public static class Data {
        @Param({"1024", "65536"})
        public int size;

        @Param({"0", "10", "40"})
        public int missingPercent;

        List<MigrationSliceDemo.Reading> rows;
        MigrationSliceDemo.Batch packed;

        @Setup(Level.Trial)
        public void setup() {
            long seed = 0x5EED_2026L +
                ((long) size * 31) + missingPercent;
            Random random = new Random(seed);
            List<MigrationSliceDemo.Reading> buffer =
                new ArrayList<>(size);

            for (int i = 0; i < size; i++) {
                // Intentional sensor ID reuse: one sensor has multiple readings.
                long sensorId = 1L + random.nextInt(1024);
                long time = 1_700_000_000_000L + i;
                Integer value = random.nextInt(100) < missingPercent
                    ? null
                    : random.nextInt(201) - 100;
                buffer.add(new MigrationSliceDemo.Reading(
                    sensorId, time, value));
            }
            rows = List.copyOf(buffer);
            packed = MigrationSliceDemo.Batch.fromRows(rows);

            // Run setup only after verifying parity.
            if (!rows.equals(packed.snapshotRows())) {
                throw new AssertionError("Packing skewed columns");
            }
            var expected = MigrationSliceDemo.summarizeRows(
                rows, THRESHOLD);
            var actual = MigrationSliceDemo.summarizeColumns(
                packed, THRESHOLD);
            if (!expected.equals(actual)) {
                throw new AssertionError("Semantic mismatch during migration");
            }
        }
    }

    @Benchmark
    public MigrationSliceDemo.Summary baselineRows(Data data) {
        return MigrationSliceDemo.summarizeRows(
            data.rows, THRESHOLD);
    }

    @Benchmark
    public MigrationSliceDemo.Summary columnsPrepacked(Data data) {
        return MigrationSliceDemo.summarizeColumns(
            data.packed, THRESHOLD);
    }

    @Benchmark
    public MigrationSliceDemo.Summary columnsIncludingPack(Data data) {
        return MigrationSliceDemo.summarizeWithPacking(
            data.rows, THRESHOLD);
    }
}
```

### 8.2. How to Run and Record Results

JMH is not part of Java SE. The project must configure JMH dependencies, generator, and an executable jar; the commands below apply **only after the JMH jar builds successfully**:

```bash
java -jar target/benchmarks.jar MigrationSliceBenchmark \
  -f 2 -wi 5 -i 8 -t 1 \
  -rf json -rff migration-results.json
```

For Windows PowerShell, run on a single line:

```powershell
java -jar target/benchmarks.jar MigrationSliceBenchmark -f 2 -wi 5 -i 8 -t 1 -rf json -rff migration-results.json
```

Explanation:

- `@State(Scope.Thread)`: each benchmark thread gets its own input, avoiding shared-state contention.
- `@Setup(Level.Trial)`: builds deterministic seeded input before measurement.
- `@Param`: generates configurations of sizes and missing ratios.
- `@Benchmark`: each invocation processes **one batch**, so `us/op` here is **microseconds/batch**, not microseconds/row.
- `@Fork(2)`: measures across multiple JVM forks with separate warmup and measurement phases.
- `-rf json`: saves results for analysis instead of looking at a single terminal number.

**Never use `columnsPrepacked` results to claim the new pipeline is faster end-to-end.** If real inputs arrive as objects every time, compare `baselineRows` against `columnsIncludingPack`, then use `columnsPrepacked` to calculate the reuse break-even point.

### 8.3. Reading Measurements Without Equating Kernel Speed with Success

Suppose on the same workload and machine (the numbers below are **purely illustrative**, not real JMH runs):

| Measured Path | Time (µs/batch, hypothetical) |
| --- | ---: |
| Baseline rows | 800 |
| Columns prepacked | 300 |
| Columns including pack | 1,500 |

The new kernel is faster in isolation, yet packing + computing takes 1,500 µs instead of 800 µs. If we must pack **every batch and use it once**, the new version is **slower**. That is a completely valid experimental outcome, not a failure of DOP; it simply means **this slice is not yet worth migrating as proposed**.

### 8.4. Also Measure Allocations, Memory, and Other Work

To explain why:

- Use the JMH GC profiler where appropriate to inspect allocations/op; both paths allocate `Summary`, while packing also allocates arrays.
- Measure peak heap and GC time in batch/integration tests.
- Check the actual number of passes over the same batch; can the application genuinely retain and reuse the arrays?
- If inputs come from a columnar database, you might avoid constructing upstream objects; that is an **end-to-end representation change** requiring separate measurement and schema/ownership verification.
- If final outputs are per-sensor events, include event creation and ordering costs in real-path measurements.

JMH measures steady-state JVM performance under simulated conditions; request p95/p99 latency must be observed via load tests or canaries on **the real application path**.

## 9. Break-Even Point When Packing Is Reusable

If the same batch goes through `k` equivalent passes, we have the model:

\[
T_{\mathrm{old}}(k) = kT_{\mathrm{row}},
\qquad
T_{\mathrm{new}}(k) = T_{\mathrm{pack}} + kT_{\mathrm{column}}.
\]

With `T_row > T_column`, the columnar path is faster when:

\[
k > \frac{T_{\mathrm{pack}}}
             {T_{\mathrm{row}}-T_{\mathrm{column}}}.
\]

Hypothetical example:

- `T_pack = 1.2 ms`.
- `T_row = 0.8 ms/pass`.
- `T_column = 0.3 ms/pass`.

Break-even point:

\[
k > \frac{1.2}{0.8-0.3} = 2.4,
\]

meaning if there are **at least 3 suitable passes** over the same batch, the new design can win under this model.

### 9.1. Assumptions That Must Be Stated Explicitly

The model assumes:

1. Each pass performs semantically equivalent work over the same number of rows.
2. `T_pack` is paid once per batch, not once per pass.
3. No column-to-row unpacking occurs between passes.
4. Per-pass cost stays stable across multiple passes; in practice cache/JIT effects can vary.
5. Differences in peak memory, synchronization, output serialization, and I/O are excluded.

If passes run different algorithms, replace `kT_row` with the sum of per-pass costs:

\[
T_{\mathrm{old}}=\sum_{j=1}^{k}T_{\mathrm{row},j},
\quad
T_{\mathrm{new}}=
T_{\mathrm{pack}}+\sum_{j=1}^{k}T_{\mathrm{column},j}
 +T_{\mathrm{unpack}}.
\]

**Speed is one condition, not the only condition.** If retaining both representations pushes peak heap past container limits, the CPU optimization may still not be viable.

### 9.2. Gains from Moving the Storage Boundary

If the pipeline reads from an already-columnar source, `T_pack` may shrink or disappear. However, changing the ingestion boundary is a **larger-scope step**: codecs, schemas, transactions, missing-value masks, ownership, and consumer compatibility may change.

Do not bundle all of that into the first trial if you only want to validate a kernel hypothesis. Define two proposal tiers:

1. **Small trial:** keep existing input/output, measure pack + kernel.
2. **Expanded trial:** only after gathering evidence, consider accepting columnar batches at the boundary or keeping batches across multiple steps.

Tiering prevents a small performance experiment from turning into a full-system rewrite.

## 10. Migration Roadmap: From Experiment to Production

A safe rollout needs **checkpoints and stop capability** at every phase. Do not switch a processing path just because a columnar microbenchmark was faster.

### Phase A — Observe and Lock the Contract

- Select the processing path via profiler data and risk matrix.
- Define input/output, missing values, ordering, thresholds, overflow, exceptions, and state ownership.
- Record production baselines over a representative window.
- Capture/anonymize authorized test inputs and golden outputs.
- Set success thresholds for correctness, latency, throughput, CPU, GC, and memory.

**Exit criteria for Phase B:** legacy outputs can be reproduced on an input snapshot or a trustworthy oracle exists.

### Phase B — Isolated Prototype

- Implement the adapter and new kernel as in the Java example.
- Run unit tests, property-based tests, adversarial cases, and differential tests against the legacy path.
- Benchmark three paths in JMH: baseline, prepacked, and end-to-end packing.
- Update the hypothesis if gains appear only after omitting packing cost.

**Exit criteria for Phase C:** equivalent outputs across the supported input domain; no invalid data silently reinterpreted; meaningful gains in at least one workload scenario.

### Phase C — Shadow Execution (Read-Only, Zero Side Effects)

```mermaid
flowchart TD
    I["Same input snapshot"] --> OLD["Old path: authoritative"]
    I --> NEW["New path: shadow compute"]
    OLD --> COM["Compare results per contract"]
    NEW --> COM
    OLD --> P["Only old output is published/committed"]
    COM --> M["Mismatch/latency/allocation metrics"]
```

- Both paths receive **the exact same snapshot**, with no mutation from one affecting the other.
- **Only one path** writes to the DB or sends alerts, unless dual-write deduplication/transactions are explicitly built.
- Compare results by domain equivalence, not just JSON text or record counts.
- Bound shadow sampling/budget because running both paths increases CPU, allocation, and memory.
- On mismatch, log storable input IDs/traces and reasons for reproduction without leaking sensitive data.

**Exit criteria for Phase D:** acceptable mismatch rate per contract (exact refactors may require 0); shadow overhead within experiment budget; zero duplicate side effects.

### Phase D — Feature-Flagged Canary

- Route a small traffic percentage, or a stable cohort by customer/device ID, to the new implementation.
- Track the same SLOs: p95/p99 latency, error rate, CPU/GC, peak memory, throughput.
- Keep the baseline/counterfactual close in time and workload so you do not compare cohorts of unequal difficulty and misattribute results to code.
- Provide a kill switch to route back to legacy at a **safe boundary**, never mid-transaction.
- Do not ramp traffic based on a single favorable window; verify peak hours, hot keys, missing data, and large batches.

**Expansion criteria:** correctness and performance targets met over the predefined observation window, capacity exists for increased load, and rollback has been rehearsed.

### Phase E — Controlled Ramp and Legacy Removal

- Ramp percentages through observable, rollback-safe milestones rather than assuming "1% good means 100% good."
- Watch for degradation from memory bandwidth, GC, thread contention, or data skew at scale.
- Retain the feature flag/legacy path for a stabilization period aligned with SLOs and operational needs.
- Remove legacy code only when compatibility/rollback scope is clear and owning teams approve.

When schema evolution or persistent storage changes are involved, "reverting to old code" does not automatically restore data written in a new format. A dedicated migration/reverse adapter/backup plan is required before cutover.

## 11. Equivalence: What to Verify Before Optimizing?

During design migration, the test suite often matters more than new production code. A check is a **differential test** when identical inputs pass through two implementations and outputs are compared against a defined contract.

### 11.1. Equivalence Matrix for a Processing Path

| Scenario | Old and New Must Agree On |
| --- | --- |
| Empty / single-row batch | Defaults, counts, and no out-of-bounds access. |
| `null`, 0, negative values | Do not convert missing to zero or alter value domains. |
| Exact threshold values | Consistent `>=` vs `>` rule. |
| Multiple records with same ID | Deduplication or retention behavior; frequencies/pairs preserved. |
| Out-of-order timestamps | Whether output must preserve order/stability or only aggregate. |
| Overflow or invalid data | Same reject, repair, or skip policy; never fail silently. |
| Large input, low memory | Returns right answer or controlled error; never partial results. |
| Concurrent updates | Both receive the same snapshot or isolation contract. |
| Retry/timeout | No extra side effects beyond the idempotency contract. |

### 11.2. Comparing Outputs: Pick the Right Precision

**Integers and enums:** if exactness is required, compare field-by-field. For the `Summary` example, `record.equals` is appropriate.

**Floating-point data:** sums can differ bit-for-bit when addition order changes via vectorization or parallel reduction. Do not casually allow a tolerance just to pass tests; define an error contract, `NaN`/`Infinity` handling, alert thresholds, and float-dependent decisions. Monetary values often require exact decimal arithmetic instead of `double`.

**Row-level outputs:** compare by stable ID and ordering if order is required. Comparing as a `Set` drops duplicates; verify **multisets** or unique per-record keys.

**Side effects:** compare normalized intended `Command/Event` lists before dispatch, including event ID, order, target, payload, and idempotency keys. Never "actually send twice" to prove equivalence.

### 11.3. Metamorphic Tests

When every output cannot be precomputed, use structural properties:

- For non-overflowing integer summaries, splitting input into batches `A` and `B` and combining counts/sums must equal processing `A∪B` under the same threshold.
- Permuting row order leaves the summary unchanged if computation and contract are order-independent.
- Packing and reconstructing `snapshotRows()` must preserve **every ID, timestamp, value, and missing state**.
- An empty batch produces zero alerts and zero valid readings.
- Re-running on the same immutable input produces the exact same output.

Verify these properties **after every layout change**, especially when adding sorting/compaction, validity bitmaps, indexing, or SIMD.

### 11.4. Use Adversarial Data to Catch "Fast and Wrong" Bugs

Valuable cases to add:

- 100% `null` values, 100% zeros, 100% exact-threshold values.
- One sensor with many readings, non-contiguous IDs, or extreme ID values.
- Reversed batch order; duplicate timestamps.
- Rows with extreme `Integer.MIN_VALUE`/`MAX_VALUE`.
- Empty batches, batches near/over heap budget, back-to-back batches.
- Legacy sources where omitted fields behave differently from explicit `null`.

Do not compare totals alone: two offsetting errors can produce the same total. Verify identities and per-group counts whenever outputs distinguish individual rows.

## 12. Measurability and Rollback Capability Are Design Criteria

A slice is "measurable" when the team knows **the unit of work, where timers sit, which metrics can move, and what success looks like**.

### 12.1. End-to-End Observability with a Shared Trace

Example instrumentation for a batch:

```text
batchId:         correlation ID for logs/metrics, containing no secrets
schemaVersion:   input version
rowCount:        number of measurements
missingRatio:    ratio of missing values
threshold:       alert threshold for the computation
implementation:  OLD / NEW / SHADOW
readMs:          time to load data
packMs:          time to build columns (if applicable)
computeMs:       kernel time
publishMs:       output side-effect time
totalMs:         end-to-end; do not naively sum stages if pipelined
allocBytes:      when reliably measurable
mismatch:        boolean and difference category
```

Keep metric cardinality operationally bounded: avoid using raw `sensorId` or `batchId` as time-series labels when cardinality is high. Use sampled, access-controlled trace/log IDs; aggregate metrics by workload type, version, and batch size.

### 12.2. Example Go/No-Go Criteria

Before writing the new version, agree on an experimental contract:

| Criterion | Example Threshold | If Not Met |
| --- | --- | --- |
| Semantic parity | **0 mismatches** on fields requiring exact equivalence | Block rollout, investigate inputs and contract. |
| Slice p95 latency | No worse than baseline by >5%, aiming for clear gain | Stop canary if SLO is violated. |
| Throughput or CPU | At least 10% lower CPU/record on representative workload | Reconsider migrating if maintenance cost is high. |
| Peak memory | No more than +10% on agreed datasets and limits | Optimize/shrink buffers or roll back. |
| GC | No significant regression in pause/CPU | Investigate lifetimes/allocations. |
| Operational risk | Rollback rehearsed; owner/on-call assigned | Do not expand traffic. |

These are **hypothetical thresholds for illustration**, not universal standards. Safety-critical or financial paths may enforce stricter correctness checks; offline jobs may value throughput and cost over API p99.

### 12.3. A No-Go Decision Is Also a Valuable Outcome

Experiment outcomes can be:

- **Go:** parity met, end-to-end gains verified, rollback clear.
- **Revise:** kernel is fast but packing is costly; test batch reuse or upstream ingest optimization in a separate experiment.
- **No-Go:** no real-path improvement, excessive memory, or hard-to-preserve semantics.
- **Defer:** insufficient telemetry, unreliable baseline, or unresolved schema dependencies.

**Do not push a rewrite forward out of sunk-cost bias.** A well-chosen pilot path lets you know when to stop.

## 13. Choose Layouts and DOP Techniques by Measurement, Not Hype

Design migration may legitimately stop at extracting pure functions and normalizing inputs. Not every slice needs SoA, ECS, SIMD, or complex batch machinery.

| Measured Symptom | Suitable Experiment | Risks to Verify |
| --- | --- | --- |
| High temporary object and boxing churn | Cut allocations, use primitive batches in hot loops | Pack/unpack cost and loss of `null` state. |
| Repeated scans over few fields of many rows | SoA or narrow field projection | Moving columns out of alignment; peak memory. |
| Independent loops over primitive arrays | Simple loops, batching, JIT/SIMD where beneficial | Branching, aliasing, FP order, bounds checks. |
| Entities/components with distinct lifecycles | ECS/archetype with explicit identity/generation | Slot reuse, structural changes, command ordering. |
| Same batch scanned across multiple passes | Pack once and reuse immutable or owned buffers | Mutable aliasing, buffer lifetime, thread safety. |
| Random lookups by ID | Dense index, primitive map, or suitable hash index | Skew, hash collisions, memory/cache misses. |
| Majority of time waiting on DB/network | Cut round trips, batch I/O, tune queries | JVM layout rewrites may have little effect. |

### 13.1. Do Not Force DOP into "No Objects Allowed"

A balanced design may combine:

- **Immutable objects/records** at boundaries for clear contract expression and validation.
- **Primitive arrays** inside heavily iterated kernels to exploit locality.
- **Strongly typed domain values** on outputs to avoid unit confusion.
- **Small adapters** converting representations at measured points.

Separating **data representation** from **processing rules** often improves testability even when runtime speed is unchanged. A system does not need to turn every object into raw structs/arrays to apply DOP principles.

### 13.2. Avoid Confusing SIMD with Benchmark Results

A simple SoA loop may enable JIT auto-vectorization, yet does not guarantee HotSpot will emit SIMD instructions. With `Math.addExact`, missing-value branches, or cross-iteration accumulator dependencies, the JIT may not vectorize as expected.

To investigate SIMD, run a **dedicated experiment** on a fully contracted kernel and verify with JMH, profiling, or disassembly. Never claim new code is "fast because of SIMD" solely because it uses `int[]`.

### 13.3. Ownership Matters as Much as Layout

If multiple threads read/write columns:

- Enforce single-writer ownership, locks, or immutable snapshots.
- Never update `ids[]` before `values[]` while readers can observe intermediate state.
- Never recycle buffers still held by another reader.
- With multiple batches, define memory lifetimes and synchronization barriers.

Single-threaded correctness tests do not prove thread safety. Reducing allocations with a buffer pool can introduce races or leak stale data into new batches if ownership is unclear.

## 14. Anti-Patterns When Picking the First Migration Path

| Mistake | Why It Is Risky | Fix |
| --- | --- | --- |
| "Rewrite the whole module because DOP is modern" | Cannot isolate causes, rollback is hard | Pick one vertical slice with clear inputs/outputs. |
| Picking the longest code instead of the hot path | Edited code may take negligible runtime | Profile and check end-to-end time share. |
| Picking the single best benchmark number | May diverge from real workload or be noise | Measure multiple inputs, forks, and distributions. |
| Comparing object path against prepacked kernel | Omits conversion cost | Include packing and end-to-end benchmarks. |
| Turning `null` into 0 | Loses missingness information | Use a validity mask and test boundary inputs. |
| Changing `>=` to `>` to reduce branches | Breaks threshold semantics | Golden tests and domain contracts. |
| Forgetting IDs when sorting SoA arrays | Attributes alerts to the wrong entity | Test full records and shared permutations. |
| Writing DB or sending emails in both old and shadow | Duplicate side effects | Only one path publishes; shadow is compute-only. |
| Comparing shadow on two different snapshots | False mismatches, hides logic bugs | Capture input once as an immutable snapshot. |
| No rollback threshold before canary | Hard to decide when to stop during regressions | Define guardrails and kill switch upfront. |
| Measuring 1% traffic and assuming 100% behaves alike | GC, bandwidth, contention, and skew shift | Controlled ramp with metrics. |
| Lowering CPU while pushing peak heap past limit | OOM or GC storms | Measure CPU + memory + GC + latency. |
| Treating JMH p99 as application p99 | Microbenchmarks omit I/O and real load | Measure p99 on end-to-end requests. |
| Grouping/reordering an order-dependent path | Reorders events, breaks side effects | Reorder only when the contract permits. |
| Deleting old code right after prototype | No fallback for long-tail bugs | Keep legacy path through the rollback window. |
| Treating No-Go as team failure | Encourages sunk-cost investment in useless changes | Treat evidence-based stops as good engineering. |

## 15. Deliverable Checklist for a Measurable Migration Proposal

```text
Processing path name and single accountable owner:
Inputs/outputs/side effects and boundary locations:
Target metrics: CPU, throughput, p95/p99, GC, memory:
Profiler evidence showing this path is worth optimizing:
End-to-end time share and Amdahl estimate:
Other candidates and rationale for picking this path first:
Values, units, null/missing, rounding, ordering:
Validation/errors and behavior on bad inputs:
State ownership, concurrency, and snapshot boundaries:
Golden inputs/outputs, oracle, and debug traces:
Datasets: size, skew, variants, hot/cold, missing ratios:
Baseline metrics and JDK/JVM/hardware versions:
Benchmarks for kernel, including pack, end-to-end:
Costs of allocation, copy, sort, index, serialization:
Is the batch reused and what is the break-even pass count:
Do SoA validity/ID/metadata preserve row alignment:
Feature flags, routing, shadow mode, deduplication:
Canary guardrails, mismatch metrics, exit conditions:
Is rollback safe with respect to data formats/side effects:
Go/Revise/No-Go/Defer decision and supporting evidence:
Date/conditions requiring re-measurement on workload shifts:
```

## 16. Practice Exercise: Picking the First Slice in an Order System

A Java application serving 120,000 orders per hour has three candidates:

**A.** Batch discount processing: each run reads 50,000 `OrderLine`s, computes discount amounts, and builds a summary table. Profilers show this loop accounts for 35% of job CPU and can be replayed from snapshots; 5% of lines lack a discount code.

**B.** Sending payment notification emails: runs less frequently but involves retries, idempotency, and an external provider; currently lacks a safe shadow mechanism.

**C.** Fetching customer profiles: p95 latency is high, yet 80% of time is spent in network/database queries while JVM compute is tiny.

### 16.1. Requirements

1. Build a scoring matrix for all three candidates across impact, measurability, isolation, rollback, and scope. Do not blindly pick the highest-CPU candidate if risk is excessive.
2. Select the first candidate and draft its contract card: inputs, outputs, currency/rounding, missing codes, ordering, errors, side effects.
3. Propose a prototype preserving the current API while migrating only the discount computation core to an explicit data representation and batching. Specify which columns are primitive and which need validity/ID mapping.
4. Design golden tests with zero unit price, zero discount, missing discount, duplicate `orderId` lines, boundary values, and rounding; avoid `double` where exact money math is required.
5. Use profiling and JMH to compare baseline, prepacked kernel, and including-pack; explicitly state when layout conversion is counted and when it is not.
6. With `p=0.35` and a 2x faster new kernel, compute the ideal Amdahl speedup **before adding packing**. Explain why actual end-to-end gains may be lower.
7. If packing takes 1.2 ms/batch, each legacy pass takes 0.8 ms, and each new pass takes 0.3 ms, compute the minimum number of reused passes needed for the new path to break even under the model.
8. Design shadow execution that never double-sends invoices or emails, with mismatch metrics and reproducibility.
9. Propose canary guardrails for correctness, CPU/record, p95/p99, GC, and peak heap; specify rollback triggers.
10. Suppose measurements show the kernel is 2x faster while including-pack is 20% slower. What is your Go/Revise/No-Go decision and what evidence do you need before proceeding?

### 16.2. Analysis Hints

**Candidate A** is likely the best fit because the loop takes substantial CPU, runs in batches, and supports snapshot replay. Candidate B needs side-effect isolation first; Candidate C should start by measuring/tuning DB and network calls rather than changing object layout.

With `p=0.35` and `s=2`:

\[
S_{\mathrm{total}}=
\frac{1}{0.65+0.35/2}
=\frac{1}{0.825}\approx1.212.
\]

This yields an ideal speedup of about **21.2%**, or an end-to-end time reduction of about **17.5%**, assuming everything else is unchanged and packing is not yet included. Real results may be smaller.

With the hypothetical numbers in question 7, `k > 1.2/(0.8-0.3)=2.4`, requiring **at least three passes** to break even. If the application runs only a single pass, that is sound evidence to **Revise** (test batch reuse or upstream representation changes in a separate proposal) or **No-Go** for the current migration.

**Conclusion:** the first design migration step should be **one processing path with measurable impact, a clear contract, small scope, and a safe rollback path**—not a full-system rewrite. Pick the candidate via profilers and a risk matrix, preserve input/output equivalence, measure both conversion and end-to-end costs, validate with an oracle before canarying, and accept Go, Revise, or No-Go outcomes based on evidence. Done this way, Data-Oriented Programming becomes a controlled system-evolution discipline where layout, locality, ECS, batching, and SIMD are applied only when the data fits and real gains materialize.
