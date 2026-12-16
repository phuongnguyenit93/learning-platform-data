# Comparing an Array of Objects with Columnar Primitive Arrays

In **DATA_ORIENTED_PROGRAMMING**, choosing a data shape must start from **the operations most frequently executed**, not from a slogan that "arrays are always faster than objects." An object-record list is readable, expresses contracts clearly, and fits domain logic well; a set of columnar primitive arrays can scan only the needed fields with fewer pointer dereferences. However, columnar layouts require maintaining alignment across arrays, paying conversion costs, and controlling memory ownership.

This **hands-on lab** guides you to build **two representations of the same learning-event dataset** in Java 17:

- **Array of objects:** `StudyEvent[]`, where each element is a reference to a record holding `courseCode`, `durationMs`, and `accepted`.
- **Columnar primitive arrays:** `int[] courseCodes`, `long[] durationsMs`, and `byte[] acceptedFlags`, where **every column at the same row index** represents **the exact same event**.

We perform a single aggregation: **count and sum the durations of accepted events, grouped by course code**. Both paths must yield identical per-course results without mutating inputs before any performance comparison. Measurements separate **column build cost**, **single-scan cost**, and **total cost across K scans of the same data**. Any difference must be explained in terms of workload and measurement boundaries.

This ties into the **DATA_ORIENTED_PROGRAMMING** module goals: making contracts explicit, reducing unintended mutable state, separating representation from computation, and balancing clarity with locality, ECS, batching, and SIMD. Do not assume one layout wins in all situations.

## 1. Deliverables and Completion Criteria

Upon completing the lab, learners should have:

1. `ObjectVsColumnsLab.java` running on JDK 17 with zero external libraries to verify outputs and inspect exploratory timings.
2. Two aggregation functions over **identical logical data**: one scanning `StudyEvent[]`, one scanning primitive columns.
3. A small dataset with **hand-calculated expected values**, including rejected records, zero-duration events, and multiple records sharing a key.
4. Verification checking **every count/sum bucket for every course**, not merely a single final checksum.
5. An experimental table distinguishing **projection/build**, **kernel**, and **end-to-end across K scans**.
6. Memory explanation covering reference arrays, record objects, primitive arrays, GC, and snapshot lifetimes.
7. A scoped conclusion: **on the tested machine and data**, which option fits, why, and when **there is not yet enough evidence** to decide.
8. One follow-up improvement proposal—such as dictionaries, batching, more groups, optional columns, or SIMD—**without mixing it into the initial comparison**.

**Mandatory criterion:** correctness before speed; never mutate source data; keep identical time units, keys, filter predicates, and overflow policies. The lab is complete even if measurements show **no meaningful speedup**.

## 2. Knowledge and Tools to Prepare

You need basic Java loops, arrays, classes/records, `long`, basic `Map` usage, and execution timing concepts. Environment:

| Tool | Role | Mandatory? |
| --- | --- | --- |
| JDK 17 or compatible | Compile and run records, primitive arrays | Yes |
| Terminal / Java IDE | Run commands and inspect output | Yes |
| JMH (Java Microbenchmark Harness) | Rigorous microbenchmarking beyond manual `nanoTime` | Optional, extension |
| JFR / JDK Mission Control | Inspect allocation, CPU, GC | Optional, diagnostics |
| Git or measurement log | Track code, configs, results, and conclusions | Recommended |

Verify JDK:

```text
java -version
javac -version
```

Instructions below provide **code and steps for learners to run independently**; this lesson does not claim to have executed the program or collected specific hardware timings.

## 3. Problem Statement: Aggregating Totals by Course

Each event has three fields:

| Field | Type | Meaning and Valid Range |
| --- | --- | --- |
| `courseCode` | `int` | Course code in `[0, 64)` |
| `durationMs` | `long` | Non-negative duration in milliseconds |
| `accepted` | `boolean` in object model | Whether the event counts toward the report |

Computation:

```text
for each event e:
    if e.accepted:
        count[e.courseCode] += 1
        sumMs[e.courseCode] += e.durationMs
```

Both accumulators are `long[64]` and increments use `Math.addExact`. On `long` overflow, the program must throw; **never silently wrap around**. Unaccepted events are skipped completely.

A small dataset:

| Event | `courseCode` | `durationMs` | `accepted` |
| --- | ---: | ---: | --- |
| E1 | 1 | 5 | true |
| E2 | 1 | 0 | true |
| E3 | 3 | 17 | false |
| E4 | 2 | 7 | true |
| E5 | 1 | 11 | true |

Expected results:

| Course | `count` | `sumMs` |
| --- | ---: | ---: |
| 1 | 3 | 16 |
| 2 | 1 | 7 |
| 3 | 0 | 0 |
| All | **4** | **23** |

Result ordering does not need to follow event arrival order; results are accessed by `courseCode`. Data is assumed to be **a validated snapshot**: this lab does not handle `eventId` dedup, JSON parsing, late arrivals, transactional duration edits, or database writes. If a real system needs those rules, **both paths must receive the same normalized data**.

## 4. Two Representations of the Same Dataset

### 4.1. Array of Objects

```text
StudyEvent[] rows:
  [0] ──> StudyEvent(course=1, duration=5,  accepted=true)
  [1] ──> StudyEvent(course=1, duration=0,  accepted=true)
  [2] ──> StudyEvent(course=3, duration=17, accepted=false)
  [3] ──> StudyEvent(course=2, duration=7,  accepted=true)
  [4] ──> StudyEvent(course=1, duration=11, accepted=true)
```

In Java/JVM, `StudyEvent[]` is an **array of references** to record objects. The Java language does not guarantee record objects sit contiguously on the heap. The CPU may follow a reference and then access fields; actual physical placement depends on JVM, JIT, GC, and allocation patterns.

### 4.2. Columnar Primitive Arrays (SoA)

```text
row                  0     1     2     3     4
courseCodes : int[]  1     1     3     2     1
durationsMs : long[] 5     0     17    7     11
flags       : byte[] 1     1     0     1     1
```

Each column stores **primitive values**, not an object wrapper per element. Here `flags[i] = 1` means `accepted=true`; `0` means false. Key invariant:

```text
courseCodes.length == durationsMs.length == flags.length
courseCodes[i], durationsMs[i], flags[i]
  jointly represent the i-th event of the source snapshot
```

**Equal lengths are not enough** if you sort one column or delete a row at mismatched indices. Here the projection is built once from the same `StudyEvent[]` and treated as read-only during aggregation, avoiding row-drift bugs from structural mutations.

### 4.3. Hypothesis to Test

> "Given identical logical records and identical aggregation, scanning columnar primitive arrays may alter kernel time and allocation relative to scanning `StudyEvent[]`. Yet end-to-end benefit depends on projection build cost, size, accepted ratio, and how many times the data is reused."

This is a **hypothesis**, not a conclusion.

## 5. Invariants to Uphold Before Comparing Timings

| Invariant | How to Verify |
| --- | --- |
| Identical logical data | Projection derives from **the exact object array already built**, not regenerated randomly |
| Identical row count | `columns.size() == rows.length` |
| Identical keys | For every `i`, key column equals `rows[i].courseCode()` |
| Identical durations | For every `i`, duration column equals `rows[i].durationMs()` |
| Identical filter predicate | Flag is `1` if and only if `rows[i].accepted()` |
| Identical arithmetic | `count++` and `sumMs += durationMs` when accepted |
| Identical numeric domain | `long` accumulators checked for overflow via `Math.addExact` |
| Non-mutating inputs | Both aggregate functions only read the source |
| Identical outputs | Compare every count/sum bucket, including groups with zero events |
| No mutable raw column leaks | `Columns` never exposes internal arrays to callers |

In production, `sourceRevision` or a snapshot ID should also be attached to projections. A projection built from a stale revision **must never be treated as** current data once the source changes.

## 6. Lab Step 1 — Complete Java 17 Program

Save the code below into `ObjectVsColumnsLab.java`. It uses package `lab` for convenient JMH extension later. Record, column, and result types live in **one program**; exploratory timings print output yet **must not be cited as standardized benchmarks**.

```java
package lab;

import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class ObjectVsColumnsLab {
    private static final int GROUPS = 64;
    private static volatile long sink;

    public record StudyEvent(
        int courseCode, long durationMs, boolean accepted
    ) {
        public StudyEvent {
            if (courseCode < 0 || courseCode >= GROUPS ||
                durationMs < 0L) {
                throw new IllegalArgumentException("Event out of range");
            }
        }
    }

    public static final class Columns {
        private final int[] courseCodes;
        private final long[] durationsMs;
        private final byte[] acceptedFlags;

        private Columns(
            int[] courseCodes, long[] durationsMs, byte[] acceptedFlags
        ) {
            if (courseCodes.length != durationsMs.length ||
                courseCodes.length != acceptedFlags.length) {
                throw new IllegalArgumentException("Row count mismatch");
            }
            this.courseCodes = courseCodes;
            this.durationsMs = durationsMs;
            this.acceptedFlags = acceptedFlags;
        }

        public int size() {
            return courseCodes.length;
        }
    }

    public static final class Totals {
        private final long[] counts = new long[GROUPS];
        private final long[] sumsMs = new long[GROUPS];

        private void add(int courseCode, long durationMs) {
            counts[courseCode] =
                Math.addExact(counts[courseCode], 1L);
            sumsMs[courseCode] =
                Math.addExact(sumsMs[courseCode], durationMs);
        }

        public long countAt(int courseCode) {
            return counts[courseCode];
        }

        public long sumAt(int courseCode) {
            return sumsMs[courseCode];
        }

        public boolean sameValues(Totals other) {
            return other != null &&
                Arrays.equals(counts, other.counts) &&
                Arrays.equals(sumsMs, other.sumsMs);
        }

        public long totalCount() {
            long result = 0L;
            for (long value : counts) {
                result = Math.addExact(result, value);
            }
            return result;
        }

        public long totalMs() {
            long result = 0L;
            for (long value : sumsMs) {
                result = Math.addExact(result, value);
            }
            return result;
        }
    }

    // One source dataset, one seed; SoA copies from this exact source.
    public static StudyEvent[] generate(int n, long seed) {
        if (n < 0 || n > 1_000_000) {
            throw new IllegalArgumentException("n outside 0..1000000");
        }
        Random random = new Random(seed);
        StudyEvent[] rows = new StudyEvent[n];
        for (int i = 0; i < n; i++) {
            int course = random.nextInt(GROUPS);
            long duration = random.nextInt(10_001);
            boolean accepted = random.nextInt(100) < 75;
            rows[i] = new StudyEvent(course, duration, accepted);
        }
        return rows;
    }

    // Projection: this cost must be measured SEPARATELY from the column kernel.
    public static Columns project(StudyEvent[] rows) {
        Objects.requireNonNull(rows, "rows");
        int n = rows.length;
        int[] codes = new int[n];
        long[] durations = new long[n];
        byte[] flags = new byte[n];

        for (int i = 0; i < n; i++) {
            StudyEvent row = Objects.requireNonNull(
                rows[i], "rows[" + i + "]"
            );
            codes[i] = row.courseCode();
            durations[i] = row.durationMs();
            flags[i] = (byte) (row.accepted() ? 1 : 0);
        }
        return new Columns(codes, durations, flags);
    }

    // Baseline: scan array of references to records.
    public static Totals aggregateObjects(StudyEvent[] rows) {
        Objects.requireNonNull(rows, "rows");
        Totals result = new Totals();
        for (int i = 0; i < rows.length; i++) {
            StudyEvent row = rows[i];
            if (row.accepted()) {
                result.add(row.courseCode(), row.durationMs());
            }
        }
        return result;
    }

    // Candidate: scan 3 primitive columns with the EXACT SAME row index.
    public static Totals aggregateColumns(Columns columns) {
        Objects.requireNonNull(columns, "columns");
        Totals result = new Totals();
        for (int i = 0; i < columns.size(); i++) {
            if (columns.acceptedFlags[i] == 1) {
                result.add(
                    columns.courseCodes[i],
                    columns.durationsMs[i]
                );
            }
        }
        return result;
    }

    public static void verifyEquivalence(
        StudyEvent[] rows, Columns columns
    ) {
        if (rows.length != columns.size()) {
            throw new AssertionError("Different row counts");
        }
        for (int i = 0; i < rows.length; i++) {
            StudyEvent event = rows[i];
            if (columns.courseCodes[i] != event.courseCode() ||
                columns.durationsMs[i] != event.durationMs() ||
                columns.acceptedFlags[i] !=
                    (byte) (event.accepted() ? 1 : 0)) {
                throw new AssertionError("Field mismatch at row " + i);
            }
        }
        Totals a = aggregateObjects(rows);
        Totals b = aggregateColumns(columns);
        if (!a.sameValues(b)) {
            throw new AssertionError(
                "Count/sum mismatch by courseCode"
            );
        }
        long accepted = 0L;
        for (StudyEvent event : rows) {
            if (event.accepted()) accepted++;
        }
        if (a.totalCount() != accepted) {
            throw new AssertionError("Missing or extra event count");
        }
    }

    private static void verifySmallFixtures() {
        StudyEvent[] small = {
            new StudyEvent(1, 5L, true),
            new StudyEvent(1, 0L, true),
            new StudyEvent(3, 17L, false),
            new StudyEvent(2, 7L, true),
            new StudyEvent(1, 11L, true)
        };
        Columns columns = project(small);
        verifyEquivalence(small, columns);
        Totals got = aggregateObjects(small);
        if (got.countAt(1) != 3L || got.sumAt(1) != 16L ||
            got.countAt(2) != 1L || got.sumAt(2) != 7L ||
            got.countAt(3) != 0L || got.sumAt(3) != 0L ||
            got.totalCount() != 4L || got.totalMs() != 23L) {
            throw new AssertionError("Hand-calculated fixture failed");
        }
        StudyEvent[] empty = new StudyEvent[0];
        verifyEquivalence(empty, project(empty));
        if (aggregateObjects(empty).totalCount() != 0L) {
            throw new AssertionError("Empty dataset failed");
        }
    }

    // Exploratory only; does NOT replace JMH.
    private static long measureObjects(
        StudyEvent[] rows, int repeats
    ) {
        long checksum = 0L;
        long start = System.nanoTime();
        for (int i = 0; i < repeats; i++) {
            Totals result = aggregateObjects(rows);
            checksum += result.totalCount();
            checksum += result.totalMs();
        }
        sink = checksum;
        return System.nanoTime() - start;
    }

    private static long measureColumns(
        Columns columns, int repeats
    ) {
        long checksum = 0L;
        long start = System.nanoTime();
        for (int i = 0; i < repeats; i++) {
            Totals result = aggregateColumns(columns);
            checksum += result.totalCount();
            checksum += result.totalMs();
        }
        sink = checksum;
        return System.nanoTime() - start;
    }

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: lab.ObjectVsColumnsLab n repeats"
            );
        }
        int n = Integer.parseInt(args[0]);
        int repeats = Integer.parseInt(args[1]);
        if (repeats < 1 || repeats > 100) {
            throw new IllegalArgumentException(
                "repeats must be in 1..100"
            );
        }

        verifySmallFixtures();
        StudyEvent[] rows = generate(n, 2026L);
        long startBuild = System.nanoTime();
        Columns columns = project(rows);
        long buildNanos = System.nanoTime() - startBuild;
        verifyEquivalence(rows, columns);

        for (int i = 0; i < 5; i++) {
            aggregateObjects(rows);
            aggregateColumns(columns);
        }

        // Swap order once to illustrate order bias.
        long objects1 = measureObjects(rows, repeats);
        long columns1 = measureColumns(columns, repeats);
        long columns2 = measureColumns(columns, repeats);
        long objects2 = measureObjects(rows, repeats);
        Totals result = aggregateObjects(rows);

        System.out.printf(
            "rows=%d accepted=%d totalMs=%d equivalent=true%n",
            n, result.totalCount(), result.totalMs()
        );
        System.out.printf(
            "projection build: %.3f ms%n", millis(buildNanos)
        );
        System.out.printf(
            "exploratory A->B: objects=%.3f, columns=%.3f ms%n",
            millis(objects1), millis(columns1)
        );
        System.out.printf(
            "exploratory B->A: columns=%.3f, objects=%.3f ms%n",
            millis(columns2), millis(objects2)
        );
        System.out.println(
            "Do not publish these exploratory timings as JMH results."
        );
    }
}
```

### Why Use `long[]` and `byte[]`?

`long` preserves millisecond sums under exact integer semantics; switching to `float` to fit more SIMD lanes would **alter the contract**. `byte[]` encodes two explicit values `0` and `1` for the flag instead of allocating an object wrapper per row. Real systems might use a bitset to save space, yet that changes flag decoding inside the hot loop; that is a **separate experiment**.

### Variables Held Constant Across Both Paths

Both call `Totals.add`, use the same bucket count, same `Math.addExact`, same acceptance filter, and traverse exactly `n` rows. Allocating `Totals` and two `long[64]` accumulators occurs in **both branches**. We have not altered the algorithm to hash aggregation, sorting, SIMD, parallel streams, or anything else.

## 7. Lab Step 2 — Compile and Verify Correctness

From the directory containing `ObjectVsColumnsLab.java`, run:

```text
javac -d out ObjectVsColumnsLab.java
java -cp out lab.ObjectVsColumnsLab 5 3
java -cp out lab.ObjectVsColumnsLab 100000 10
```

For `n=5`, results **will not match** the hand-calculated table in section 3, because `generate` builds five events from a seeded PRNG; the hand-calculated table is tested **inside `verifySmallFixtures`**. What to verify is that `equivalent=true` prints **only after** all equivalence checks pass. If a check fails, the program throws `AssertionError` and timings from that run must be discarded.

Output format template without fabricated numbers:

```text
rows=... accepted=... totalMs=... equivalent=true
projection build: [measured on your machine] ms
exploratory A->B: objects=..., columns=... ms
exploratory B->A: columns=..., objects=... ms
Do not publish these exploratory timings as JMH results.
```

For `n=0`, both must return empty totals without indexing elements. Also run:

```text
java -cp out lab.ObjectVsColumnsLab 0 3
java -cp out lab.ObjectVsColumnsLab 1 3
java -cp out lab.ObjectVsColumnsLab 64 5
java -cp out lab.ObjectVsColumnsLab 65537 10
```

**Checkpoint:** all valid runs print `equivalent=true`; no timing conclusions yet. `65537` also verifies loop handling when element counts do not fall on power-of-two boundaries.

## 8. Lab Step 3 — Predict What Will Happen

Before looking at timings, record predictions in words:

| Scenario | Plausible Prediction | What Must Be Measured to Confirm |
| --- | --- | --- |
| `n=0` or very small | Function call / result allocation overhead may dominate | `ns/op`, avoid timings near clock-noise floor |
| Medium `n`, multiple scans | Columns may reduce dereferencing and improve locality | Kernel-only time and cache behavior |
| `n` larger than cache | Memory read and bandwidth costs may dominate | Throughput vs. size, hardware counters if available |
| Single scan only | Projection cost may not pay for itself | Build + 1 kernel vs. baseline |
| `K` scans on same snapshot | Build cost may amortize | Total time vs. K |
| Few group keys | Accumulators likely stay hot in cache | CPU/cache and remaining steps |
| Many group keys | Accumulator accesses may become the bottleneck | Cardinality, skew, cache misses |

Never write a claim like "SoA is always 3× faster" before testing. Differences also depend on whether the JVM inlines accessors, allocation quality, compressed references, caches, CPU, GC, and measurement methodology.

## 9. Lab Step 4 — Separating Three Kinds of Time

Comparing scans over **already-prepared** arrays is a different question from receiving network events and converting them to columns.

```mermaid
flowchart LR
    A["Existing StudyEvent[]"] --> B["Aggregate on objects (A)"]
    A --> C["Project to int[]/long[]/byte[]"]
    C --> D["Aggregate on columns (B)"]
    B --> E["Compare per-key outputs"]
    D --> E
```

**Scope 1 — Build/projection:** measures `project(rows)`, including allocating three arrays and copying fields. This is a cost only the columnar approach pays when raw input consists of objects.

**Scope 2 — Kernel-only:** given both representations already built, measure `aggregateObjects(rows)` vs. `aggregateColumns(columns)`. Here source creation, `generate`, and `project` sit outside the clock.

**Scope 3 — End-to-end across K reuses:** the object path performs `K` scans; the column path **builds the projection once and scans K times**. If production includes parsing, validation, batching, database writes, serialization, and I/O, include those steps in **both** end-to-end versions under the same contract.

| Measurement | Object | Column | What Can Be Concluded |
| --- | --- | --- | --- |
| Build cost | No extra step if source is objects | `project(rows)` | How much preparation columns cost |
| Kernel-only | `aggregateObjects(rows)` | `aggregateColumns(columns)` | Cost of processing an existing snapshot |
| K-pass | `K × aggregateObjects` | `project + K × aggregateColumns` | Whether K passes break even |
| Full pipeline | Parse→object→aggregate→commit | Parse→object→project→aggregate→commit | System-wide gain on the current path |

**Never** compare `aggregateColumns(columns)` (excluding conversion cost) against `parse + aggregateObjects` and call it a fair comparison.

## 10. Lab Step 5 — Why `nanoTime` Timings Are Only Exploratory

In section 6's code, several measures improve clarity:

- Includes a **short warm-up** for both paths.
- Swaps order `A→B` then `B→A` to expose order bias.
- Consumes count/sum into `sink` so results have an observable effect.
- Prints build time **separately**.

Yet this is **not a rigorous benchmark**:

1. Five warm-up iterations may not stabilize JIT and GC.
2. Runs share **one JVM**, carrying shared optimization/cache history.
3. No multiple independent forks to observe cross-process variance.
4. CPU scheduling, frequency scaling, thermals, and OS noise can invert timings.
5. Only two timing samples per path; insufficient for statistical confidence.
6. The compiler may inline or hoist parts of operations; `sink` does not guarantee all instructions were measured as intended.
7. Repeatedly timing the same data creates **hot-cache conditions** unlike a single-touch request.
8. `Totals` allocates on every pass; allocation and GC affect both results.

**Proper usage:** run the program to understand the workflow, verify correctness, and observe how noisy manual measurements are. Whenever claiming an optimization is faster, use **JMH** and representative pipeline measurements.

## 11. Lab Step 6 — JMH Template for Kernel Comparison

This section is **optional** and requires a project configured with JMH and its annotation processor. Below is a separate benchmark class `LayoutBenchmark.java` in the same `lab` package. Lab methods were marked `public` so the benchmark can invoke them.

```java
package lab;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class LayoutBenchmark {
    @Param({"1024", "65536", "1000000"})
    public int n;

    private ObjectVsColumnsLab.StudyEvent[] rows;
    private ObjectVsColumnsLab.Columns columns;

    @Setup(Level.Trial)
    public void prepare() {
        // Generate once per trial and reuse identical data
        // for both benchmark methods.
        rows = ObjectVsColumnsLab.generate(n, 2026L);
        columns = ObjectVsColumnsLab.project(rows);
        ObjectVsColumnsLab.verifyEquivalence(rows, columns);
    }

    @Benchmark
    public ObjectVsColumnsLab.Totals objectKernel() {
        return ObjectVsColumnsLab.aggregateObjects(rows);
    }

    @Benchmark
    public ObjectVsColumnsLab.Totals columnKernel() {
        return ObjectVsColumnsLab.aggregateColumns(columns);
    }

    // SEPARATE experiment: time to build columns from object input.
    @Benchmark
    public ObjectVsColumnsLab.Columns projectionCost() {
        return ObjectVsColumnsLab.project(rows);
    }
}
```

JMH consumes returned values to reduce dead-code elimination. Still, **never use JMH numbers when code wasn't compiled/run properly through the harness**, and do not assume JVM sampling/optimization behaves identically across platforms.

Configuration guidance:

- Use a **JMH version explicitly declared in the project**; do not pin an arbitrary version without verifying JDK compatibility.
- Run multiple forks and record JDK build, CPU, heap, collector, `n`, and JVM flags.
- Optionally measure allocations with JMH's GC profiler if supported by the environment and runner.
- Keep **`projectionCost`** separate from kernels; do not treat it as doing the same business work as `objectKernel`.
- Compare `objectKernel` and `columnKernel` **only at matching parameters**. `projectionCost` is one component of an end-to-end model.

With a configured and packaged benchmark jar in your project, an example command is:

```text
java -jar benchmarks.jar LayoutBenchmark -prof gc
```

`benchmarks.jar` is a **hypothetical jar filename packaged by your project**, not something the JDK produces automatically. Build steps and supported profilers depend on versions/configuration; this lesson does not assume JMH is preinstalled or already run.

## 12. Lab Step 7 — Reproducible Measurement Table

Record every row alongside its context; **never copy just one fastest number**:

| Config | `N` | Measurement Type | Mean time/op | Variance | Allocation/op | Notes |
| --- | ---: | --- | --- | --- | --- | --- |
| A | 1,024 | Object kernel | [not measured] | [not measured] | [not measured] | Fixed source |
| B | 1,024 | Column kernel | [not measured] | [not measured] | [not measured] | Same source |
| C | 1,024 | Build projection | [not measured] | [not measured] | [not measured] | Excluded from B |
| A | 65,536 | Object kernel | [not measured] | [not measured] | [not measured] | Fixed source |
| B | 65,536 | Column kernel | [not measured] | [not measured] | [not measured] | Same source |
| C | 65,536 | Build projection | [not measured] | [not measured] | [not measured] | Allocates new arrays |
| A | 1,000,000 | Object kernel | [not measured] | [not measured] | [not measured] | Large working set |
| B | 1,000,000 | Column kernel | [not measured] | [not measured] | [not measured] | Large working set |
| C | 1,000,000 | Build projection | [not measured] | [not measured] | [not measured] | Copies and allocates |

Record per run:

```text
JDK vendor/build: _________________________________
CPU / cores / OS / container limit: _______________
GC / heap flags: __________________________________
Dataset source: generate(N, seed=2026), accepted=~75%
N: ______  GROUPS: 64  repetitions/forks: __________
Harness: JMH version, warm-up, mode, time: _________
Correctness: fixture PASS / output equality PASS
Input unchanged: PASS / FAIL
Allocation profiler / recording settings: __________
Result + units + variance: [not measured]
Scope of conclusion: _______________________________
```

**Test small sizes too** instead of testing only one million events. An approach with high setup overhead can lose on small requests even if effective on large batches. Never average across different `N` values into a meaningless aggregate score.

## 13. Memory Layout: Explaining Without Guessing Exact Byte Sizes

In the object version:

```text
StudyEvent[]:
  array header
  N references → N record objects
                      object header + primitive fields + alignment
```

With columns:

```text
int[]  courseCodes    ~ N × 4 bytes payload
long[] durationsMs    ~ N × 8 bytes payload
byte[] acceptedFlags  ~ N × 1 byte payload
                        ---------------------
                        ~ N × 13 bytes payload
```

This is only the **sum of primitive element payloads**, excluding headers and alignment of the three arrays, the `Columns` wrapper object, runtime/GC metadata, or still-retained source objects. For `N = 1,000,000`, the three-column payload is approximately **13,000,000 bytes** (~**12.4 MiB**), **not** total pipeline memory.

`StudyEvent[]` holds references; reference size and object overhead depend on JVM, compressed oops, alignment, and JIT optimizations. Never quote a guessed "fixed Java record byte size" as a universal rule across all JVMs.

### Why Can Memory Usage Increase After Conversion?

In the lab code, **`rows` and `columns` coexist** so both paths can be compared. Consequently process peak memory can **increase**, even though **the columns' raw payload** is relatively compact. If production can discard the source after conversion and no other consumer needs it, the live set profile differs.

Yet never discard the source merely to make a chart look better if audits, replays, details, or other queries **require full records**. A hot-path-optimized projection is typically a **specialized derived copy**, not automatically the authoritative source of truth.

## 14. Why Can SoA Help Cache Locality?

A scan needs only `durationMs` and the flag. In an object array, each row must dereference to an object to fetch fields. In SoA, elements in `durationsMs[]` have contiguous payloads and `acceptedFlags[]` is scanned sequentially. CPUs typically fetch cache lines, bringing adjacent elements near the CPU core in a single access.

However, **keyed aggregation** also performs random accesses into accumulators `counts[course]` and `sumsMs[course]`. With `GROUPS = 64`, accumulators are fairly small; if group count grows into millions, accumulator lookups can bottleneck more than reading the source.

### Difference Between Layout and Algorithm

| Comparison Variable | Fixed in Lab? | What Happens If Changed? |
| --- | --- | --- |
| Filter and addition operations | Yes | No longer a layout-only comparison |
| Group key count | Yes, 64 | Alters cache/branch behavior |
| Numeric range and overflow policy | Yes | Can alter correctness |
| Logical row order | Yes | Can alter locality/branches |
| Random source | Yes, single generation pass | Different inputs add noise |
| Thread count | Yes, single-threaded | Requires a separate concurrency experiment |
| Columnar data | **Variable of interest** | Must measure projection and kernel separately |

If you also group `StudyEvent[]` into `Map<courseCode,List<Event>>` or sort by key before aggregating, you are studying **layout + algorithm + ordering**; that experiment may be useful, yet asks a different question against a different baseline.

## 15. Initialization, Allocation, and GC Costs

In the program, `generate` allocates `N` record objects and a reference array, while `project` allocates three primitive arrays. Counting `new` keywords in source code **does not guarantee** how many objects actually allocate in machine code: HotSpot may inline and apply escape analysis on some execution paths.

What to measure:

- **Allocation bytes/op** when building source and projecting.
- **Allocation bytes/op** of both kernels; both allocate `Totals` and two accumulator arrays.
- **GC pauses, GC CPU, live heap** over workload runtime.
- **Peak RSS/heap**, especially when keeping both objects and column projections.
- **Retention** if projections/caches outlive dataset demand.

JFR and JDK Mission Control help inspect allocation stacks, execution samples, and GC; yet **allocation samples are not exact object counts**, and high allocation does not automatically prove a memory leak. When suspecting retention, inspect snapshot/cache lifecycles and appropriate heap analysis tools.

### The Crucial Question

If JMH shows `aggregateColumns` uses less CPU yet every request slows down because `project` runs on every call, the kernel optimization **did not improve product performance**. Never present a favorable microbenchmark while ignoring GC, peak memory, and data-synchronization effort.

## 16. Break-Even Point When Reusing a Projection K Times

Let:

- `P` = cost to build the projection from source objects.
- `C_A` = time for one aggregation directly over objects.
- `C_B` = time for one aggregation over prebuilt columns.
- `K` = number of times **the same snapshot** is used before the source changes or is discarded.

Simple model:

```text
T_object(K) = K × C_A
T_column(K) = P + K × C_B
```

If `C_B < C_A` and `P > 0`, columns win on time when:

```text
P + K × C_B < K × C_A
K > P / (C_A - C_B)
```

**Illustrative mathematical example, not real measurements:** if `P=24 ms`, `C_A=7 ms`, and `C_B=3 ms`, then `K > 24 / 4 = 6`. Thus **at least seven scans** are needed for columns to beat objects under this idealized model.

### K-Experiment Table

| `K` | Measurement to Run | Question |
| ---: | --- | --- |
| 1 | Build once + 1 kernel vs. 1 object kernel | Worth converting for single use? |
| 2 | Build + 2 kernels vs. 2 object passes | Does setup cost still dominate? |
| 5 | Build + 5 kernels vs. 5 object passes | Approaching break-even? |
| 10 | Build + 10 kernels vs. 10 object passes | Consistent improvement? |
| 50 | Build + 50 kernels vs. 50 object passes | Do GC/cache/retention change the conclusion? |

The model ignores heap pressure, GC, cache effects, JIT, and edits between passes. In real workloads, data updates may force projection rebuilds, lowering effective `K`. **Never use this formula as proof of speedup**; use it to structure experiments.

## 17. Tricky Test Cases to Add

Timing before boundary verification is dangerous. Extend `verifySmallFixtures` or add unit tests:

| Case | Input | Expectation |
| --- | --- | --- |
| Empty | `StudyEvent[0]` | All counts/sums equal 0 |
| One accepted event | Key 0, duration 10 | Count 1, sum 10 |
| One rejected event | Key 63, duration 99 | Count/sum 0 |
| Duration 0 | accepted true | Count 1 yet sum 0 |
| Multiple events same key | 3 values: 2, 4, 6 | Count 3, sum 12 |
| Interleaved keys | 1,2,1,2 | Never mixes buckets |
| `long` overflow | Same key with `Long.MAX_VALUE` then `1` | Both throw `ArithmeticException` |
| Negative/out-of-range course | -1 or 64 | Rejected at record creation |
| Negative duration | -1 | Rejected at record creation |
| Null row | `rows[i] = null` | Projection rejects; baseline needs matching validation if API allows this input |
| Single-column misalignment | Swap two durations | Per-row check catches it |
| Source mutated after projection | Replace `rows[i]` reference | Old projection keeps old snapshot per contract |

**Note on nulls:** `StudyEvent` constructor rejects out-of-range field values, yet `StudyEvent[]` is still an array that could contain `null`. The lab assumes **the source array is normalized with no null elements**. `project` checks for null; `aggregateObjects` currently throws `NullPointerException` on null. If extending the API to untrusted inputs, define and align **the exact same error policy** on both branches rather than treating differing exceptions as full equivalence.

### Exact Overflow Test

Test directly:

```java
ObjectVsColumnsLab.StudyEvent[] overflow = {
    new ObjectVsColumnsLab.StudyEvent(1, Long.MAX_VALUE, true),
    new ObjectVsColumnsLab.StudyEvent(1, 1L, true)
};
// Both aggregations are expected to throw ArithmeticException:
// aggregateObjects(overflow)
// aggregateColumns(project(overflow))
```

Never replace `Math.addExact` with `+` on just one branch because it is "faster." Outputs and overflow contracts would diverge.

## 18. Extension Exercise: Detecting Row-Misalignment Bugs

SoA carries an invariant not enforced by Java's type system: **the same index must represent the same record**. Intentionally create a broken projection:

```text
rows:
  (course=1, ms=5,  accepted=true)
  (course=2, ms=7,  accepted=true)

broken projection:
  courseCodes:  [1, 2]
  durationsMs:  [7, 5]   ← swapped yet matching length
  flags:        [1, 1]
```

Both columns have length two; comparing only **total duration across all courses** still sums to 12. Yet per-course totals are **wrong**: course 1 gets 7 instead of 5. `verifyEquivalence` checks **each field per row**, and `Totals.sameValues` checks every bucket to catch this bug.

This is why `Columns` keeps raw arrays private. If a system supports insert/remove or sorting after building a projection, it must mutate **all columns in lockstep**, update `ID→row` mappings, and manage snapshots/generations. Columnar arrays can be fast, yet introduce a **new testing obligation**.

## 19. Immutability and Ownership

The lab uses `StudyEvent` records holding only primitives; fields cannot be reassigned after creation. However, **`StudyEvent[]` is still mutable**: callers can swap `rows[i]` for another record. `Columns` is a copy of primitives taken from the source at `project` time.

Therefore:

1. After `project(rows)`, mutating `rows[i]` **does not mutate the columns**. It is copy-in.
2. `Columns` provides no getters returning raw arrays, preventing external mutation by consumers.
3. Retaining both `rows` and `columns` for testing increases the lifetime of both.
4. When the source updates in production, update/invalidate projections by `sourceRevision`; never silently treat a stale projection as current.
5. When transferring ownership of a `ByteBuffer`/`ArrayBuffer` or using pooled buffers, ensure old snapshots are never overwritten while pooled buffers are reused.

**Single-owner internal mutability** often fits high-performance compute loops. There is no need to freeze an accumulator on every increment, provided outputs are published cleanly at boundaries and callers cannot mutate internal columns via unintended aliases.

## 20. Connection to ECS: Multiple Columns, Multiple Systems

In an Entity Component System, instead of study events, we might store:

```text
entityId[]  : E1,  E2,  E3 ...
posX[]      : 1,   2,   3  ...
posY[]      : 4,   5,   6  ...
velX[]      : 0.1, 0.2, 0.3...
velY[]      : 0,   0,   0  ...
```

A Movement system scanning Position + Velocity frequently can benefit from primitive columns, but only if **every column in an archetype/chunk is aligned by entity**.

If Position and Velocity live in **two independent sparse sets**, index `i` in the two stores is **not guaranteed to be the same entity**. Then a join by entity ID or a pre-aligned batch is needed before scanning. Include join/copy costs in end-to-end metrics rather than comparing only the pre-aligned kernel.

When deleting via swap-remove, move **all** columns of the last row, update `rowById`, and invalidate stale row caches. Every layout and performance trade-off depends on **component add/remove churn** relative to system scan frequency.

## 21. Batch Processing and SIMD Do Not Automatically Make Data Correct

### Batch Processing

When processing `N` events in batches of size `B`, handle **the short final batch** without skipping elements or double-counting committed rows. Building a columnar projection per batch has a different build cost than building one large projection and reusing it.

Measurement units must be explicit:

```text
time/batch = time to process one full batch
ns/row     = elapsed time / actual completed rows
rows/s     = total completed rows / elapsed time
```

Never compare an operation of **one record** against an operation of **a 1,000-record batch** and claim the batch is faster purely from `ns/op`.

### SIMD

Primitive arrays can aid vectorization, yet **this lab does not prove HotSpot emitted SIMD instructions**. Keyed accumulator updates are indirect scatter/indexed accesses, unlike simply adding two contiguous arrays. To test SIMD, isolate an experiment:

```text
for i = 0 .. N-1:
    newX[i] = x[i] + vx[i] * dt
```

Keep identical data and formulas, test tails at `N=0,1,W-1,W,W+1`; with floats, check rounding/FMA differences. Never convert `long durationMs` to `float` when exact integer results are required.

**SIMD cannot fix misaligned rows**: if `x[i]` belongs to entity A while `vx[i]` belongs to B, vector instructions merely apply the wrong velocity faster.

## 22. Parallelization Is a Separate Experimental Variable

Both lab versions run on **a single thread**. Only after understanding single-threaded behavior should you explore splitting `N` rows across workers.

A parallel aggregation design might:

1. Have each worker read only its slice or an immutable snapshot.
2. Give each worker its **own** `count[64]` and `sum[64]`.
3. After a barrier, reduce partials using `Math.addExact`.
4. Publish final outputs only once all partials are valid and no worker is mutating shared data.

Never let multiple workers increment the same ordinary `long[]` without synchronization. Even if two workers write distinct elements sharing a cache line, **false sharing** can degrade throughput despite having no logical data race. Multithreaded measurements must report worker count, cores, partitioning, merge overhead, and memory bandwidth—never attributing every gain to SoA.

## 23. Interpreting Results: Scenarios and Valid Conclusions

| If You Observe | Valid Conclusion | Unsupported Conclusion |
| --- | --- | --- |
| Column kernel lower than Object kernel on a dataset | On that setup, the column kernel measured lower | SoA always beats every workload |
| Column kernel fast yet build very expensive | Conversion cost can worsen end-to-end | Kernel speed alone justifies architectural rewrite |
| Both kernels close, fluctuating across forks | Insufficient evidence of difference | Both implementations are identical on all machines |
| Columns use less memory for raw payload | Primitive arrays have smaller per-element footprint | Total RSS drops even while retaining source |
| Both kernels show similar allocation/op | Accumulators may dominate measured allocations | Source objects have zero allocation cost |
| Total column cost improves as `K` grows | Projection amortizes over repeated snapshot scans | Production snapshots are always reused K times |
| Performance shifts when `GROUPS` increases | Accumulator/cardinality shapes workload | Difference stems solely from source layout |

**If no improvement exceeds measurement noise**, report "insufficient evidence to switch" and keep the simpler design, unless driven by other requirements like memory budgets or operational contracts.

## 24. Common Pitfalls in This Lab

1. **Generating two separate random datasets** and comparing timings.
2. Comparing `StudyEvent[]` vs. `long[]` where one filters `accepted` and the other does not.
3. Using `int` duration sums on one side and `long` on the other.
4. Switching `durationMs` to `float` and dismissing rounding errors as harmless.
5. Validating inputs/errors fully in one branch while skipping validation in the other.
6. Timing `project + aggregateColumns` vs. `aggregateObjects` alone and calling it a "kernel comparison."
7. Conversely, omitting `project` from end-to-end timing and reporting only the column kernel.
8. Using different output types, or computing a global sum instead of grouped totals on one side.
9. Comparing only total count/sum across all courses, hiding swapped-course bugs.
10. Checking only column lengths without checking per-row values.
11. Sorting or deleting one column independently, breaking row alignment.
12. Reusing mutable `rows[]` during measurements so A and B read different revisions.
13. Benchmarking the first cold run with no warm-up and no forks.
14. Cherry-picking the single fastest run and discarding all others.
15. Comparing `ns/op` of a batch against `ns/op` of a single record.
16. Forgetting memory of **both source and projection** while both remain live.
17. Confusing high allocation rate with a memory leak; ignoring live set and retention.
18. Assuming the JIT vectorized a loop simply because data lives in arrays.
19. Adding worker threads at the same time as changing layout, confounding causes.
20. Ignoring parsing, I/O, queuing, commit, and GC costs when real apps are dominated by them.
21. Forcing SoA onto business paths that mostly look up single objects by ID.
22. Using one tiny benchmark to justify deleting a source model needed for audit/replay.
23. Having no rollback path when a projection goes stale or breaks schema.
24. Concluding "columns are faster" solely from source code length or theoretical payload size.

## 25. Advanced Exercises

### Group A — Verifying Correctness

1. Replace generated data with the five events E1–E5 from section 3. Compare every bucket against the hand-calculated table.
2. Test empty input, a single event, and bursts on a single key. Verify `accepted=false` contributes nothing to count/sum.
3. Add an overflow test `Long.MAX_VALUE + 1` on one key; both paths must throw `ArithmeticException`.
4. Deliberately swap `durationsMs[0]` and `durationsMs[1]` without swapping `courseCodes`. Explain why global totals miss the bug while per-course results catch it.
5. Add an `eventId` field for deduplication. Explain why deduplication must run in **the same normalization step** before comparing layouts, or use identical dedup logic on both paths.

### Group B — Measurement and Statistics

6. Run `N=0, 1, 65536, 1000000`, recording outputs, JDK/CPU, and noting when clock resolution/noise dominates.
7. Integrate JMH, run both kernels and projection on the same seed; record mean, error/variance, and allocation/op. Do not treat `projectionCost` as an output-equivalent alternative to the two kernels.
8. Compare the same data with `accepted` always true, always false, and alternating 50%. Explain branch, accumulator, and locality effects.
9. Increase `GROUPS` to 4096 and 65536 in **a new version of the lab**, updating everywhere consistently. Measure accumulator/cardinality impact without mixing in layout switches.
10. Measure end-to-end for `K=1, 2, 5, 10, 50`. Estimate break-even and check whether real numbers fit `P + K×C`.
11. Test multiple fixed seeds on both paths; report cross-dataset variance instead of picking a seed favoring one variant.
12. Inspect JFR allocation/GC and explain why both kernels allocate `Totals` while differing in source preparation.

### Group C — Data Design

13. Keep a copy of source data for testing while measuring peak memory when `rows` and `columns` coexist. Describe when source can be dropped and when it cannot.
14. Try `boolean[]` or a bitset instead of `byte[] acceptedFlags`. Recognize that changing flag representation is a **new experimental variable**, requiring re-checking filter logic and decoding cost.
15. Add an optional `deviceCode` column with a membership mask. Distinguish `0` as a valid value from an absent field.
16. Use a `courseCode ↔ courseId` dictionary in one batch; explain why code `7` across two batches with separate dictionaries need not mean the same course.
17. Write single-owner `append`/`remove` APIs for columns. Keep **all columns aligned**, update `ID→row` on swap-remove, and prevent consumers from reading half-updated snapshots.
18. Compare a task reading all three fields against one reading only `durationMs`; explain why the optimal layout can differ.

### Group D — Integration and Decision-Making

19. Design a `JSON → validate → StudyEvent[] → projection → aggregate → commit` pipeline and a projection-free baseline. Mark timer start/stop points for **end-to-end equal-contract comparisons**.
20. Given a snapshot shared by a dashboard, audit logger, and reporting engine, decide which projections to cache, their lifetimes, and `sourceRevision` invalidation.
21. Design an ECS system updating Position from Velocity over primitive columns, checking per-row entity identity and preventing structural edits while the system loop runs.
22. Design a standalone scalar/SIMD benchmark adding two uniform numeric columns, testing tails/masks and float error; never use this lab's group-by to claim SIMD gains.
23. Define optimization stop conditions: SLO thresholds, minimum meaningful difference, memory budgets, correctness, and rollback capability.
24. Write an architecture decision record choosing **keep objects**, **use columnar projection on hot path**, or **convert the whole system**. Cite concrete evidence and write "not measured" where data is missing.

## 26. Self-Assessment Rubric and Conclusion

| Question | Passing Criterion |
| --- | --- |
| Identical data? | SoA derives from one `StudyEvent[]` and identical snapshot |
| Identical contract? | Same keys, `accepted`, `durationMs`, overflow, and outputs |
| Accurate per key? | Counts and sums match across all 64 buckets |
| No row misalignment? | Every column field matches its source `rows[i]` |
| Small-data verification? | 5-event fixture produces count 4, total 23 |
| Build vs. kernel separated? | Measurement table lists separate times in matching units |
| Repeated/forked runs? | Does not conclude from two exploratory `nanoTime` runs |
| K-pass cost considered? | Compares `K×C_A` against `P+K×C_B` |
| Memory and GC considered? | Does not confuse 13N payload bytes with total RSS |
| Sound decision? | Does not switch models solely for a pretty microbenchmark |

**Self-check:** if `aggregateColumns` is faster yet `project` must run on every request and dominates runtime, is the real application faster? If two columns have equal lengths yet were sorted out of sync, are per-course sums still valid? If source objects remain live for auditing, does total system memory actually drop when adding three extra columns? Until answered with contracts and measurements, never proclaim one representation universally best.

**Remember:** comparing **an array of objects with columnar primitive arrays** is an experiment in **data representation and access patterns**, not a race between two arbitrary code snippets. Use **the same logical dataset and algorithm**, verify per-key outputs, measure **conversion, kernel, and end-to-end across reuse counts** separately, and inspect memory/GC and variance. SoA can support locality, batching, ECS, and certain SIMD kernels, yet does not automatically solve correctness, aliasing, or construction costs. **Adopt new complexity only when proven beneficial on the workload you actually serve.**
