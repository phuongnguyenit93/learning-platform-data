# Controlling Data Generation and Resetting State Between Runs

## 1. Problem: a fast benchmark answering the wrong question

In **Data Oriented Programming (DOP)**, we care about data representation, memory locality, state ownership, batch processing, and SIMD suitability. These choices are often evaluated through benchmarks. Yet benchmark results can be skewed if **test data** or **initial state** shifts between runs without the experimenter noticing.

Consider a system processing learner progress events. Each valid event increments a counter. Suppose we want to compare ordinary sequential processing against a different grouping/layout designed for better locality. If version A always starts from a zeroed array while version B receives an array already mutated by the prior run, measured timings and outputs no longer compare **the same problem**.

~~~text
             FAIR EXPERIMENT

        Workload specification
     (size, seed, distribution, rules)
                    |
                    v
           Immutable input fixture
                    |
          +---------+---------+
          |                   |
          v                   v
    Reset working A      Reset working B
    from same snapshot   from same snapshot
          |                   |
          v                   v
      Algorithm A         Algorithm B
          |                   |
          v                   v
      Verify result       Verify result
          |                   |
          +---------+---------+
                    |
               Compare metrics
~~~

State reset is not always required: a pure computation reading only immutable data can run repeatedly without altering its input. However, when measured code **updates a buffer, cache, counter, queue, index table, or simulation state**, failing to reset properly makes each run solve a different workload.

### Learning objectives

After this lesson, you will be able to:

1. Identify inputs, mutable state, and outputs of a benchmark.
2. Build **deterministic fixtures** with explicit seeds, sizes, distributions, and data invariants.
3. Separate costs of **data generation, index building, state reset, kernel execution, and output emission**.
4. Design two measurements with identical starting states and identical work volumes.
5. Choose when to reset per invocation, per iteration/trial, or not at all.
6. Recognize cache warming, JIT warm-up, GC, branch prediction, NUMA, and effects that bias results.
7. Write a Java 17 example with verifiable correctness, and port it to JMH when appropriate.
8. Report reproducible measurements while stating practical limitations and trade-offs.

The focus of this lesson is **controlling data and state**, not forcing the lowest possible timing number by any means.

## 2. Defining “one benchmark run” before writing code

Terms used throughout this lesson:

| Concept | Meaning | Example |
|---|---|---|
| **Fixture** | Defined input dataset | Array of 100,000 events with a fixed seed |
| **Baseline state** | Starting state of processing | Per-key counters before applying events |
| **Working state** | Copy mutable during one run | Worker-owned `int[] counters` |
| **Invocation** | One call to the measured method | Running the kernel over one batch |
| **Iteration** | A phase comprising multiple invocations | One measurement round of fixed duration |
| **Trial/fork** | Independent experiment run per harness | A separate JMH JVM process |
| **Warm-up** | Phase bringing the runtime to operating state | JIT compilation, loading code and data |
| **Reset** | Returning working state to specified conditions | Copying baseline before running |
| **Oracle** | Independent check of correct results | Reference implementation or golden output |
| **Metric** | Quantity to measure | ns/op, rows/s, bytes/op, p95 latency |

An experiment might define **invocation = update 50,000 events**, or **invocation = process all 100 batches**. Never place `ns/op` numbers side by side if “op” in two variants performs different amounts of work.

### 2.1. Four layers of questions often conflated

1. **Correctness:** Do A and B produce the same result for the same data?
2. **Kernel:** How much does the hot computation over prepared data cost?
3. **End-to-end:** How much from input receipt to writing output, including parsing, building, resetting, serializing, and I/O?
4. **Operational:** What are quantile latencies, throughput, GC, peak memory, contention, and practical limits?

A kernel-only benchmark **does not** prove the whole system speeds up proportionally. Conversely, a coarse end-to-end benchmark can hide optimization opportunities inside a short kernel.

### 2.2. Cost model for forming hypotheses

For a sequential non-overlapping pipeline:

\[
T_{\mathrm{end\ to\ end}}
\approx T_{\mathrm{generate/load}}
+T_{\mathrm{validate/build}}
+T_{\mathrm{reset}}
+T_{\mathrm{kernel}}
+T_{\mathrm{output/write}}.
\]

This is a rough model: in concurrent pipelines, I/O and compute can overlap, so actual wall time is not the arithmetic sum of every stage.

When measuring only the kernel, try to place `T_generate` and `T_reset` **outside the timed region**. When measuring end-to-end, put those steps back in according to production workload. **Never advertise “kernel-only” numbers as full-pipeline speed.**

## 3. First, describe representative data

A benchmark can run stably while being completely unrepresentative of production. For example: every event hits key 0, all `active` flags are true, and inputs are pre-sorted by key. The CPU may measure a **much easier** problem than real mixed-distribution data.

### 3.1. Minimal workload specification

For a job updating counters from events, specify:

~~~text
WorkloadSpec:
  keyCount            : number of target counters
  eventCount          : number of events in a batch
  activePercent       : percentage of events to process
  hotKeyPercent       : percentage of events hitting hot keys
  hotKeyCount         : count of hot keys
  deltaMin / deltaMax : counter increment range
  keyOrder            : random, clustered, sorted, or partitioned
  seed                : PRNG seed
  initialState        : distribution of initial counter values
  batchSize           : events per invocation
  concurrency         : worker count and key ownership
~~~

In DOP applications, an algorithm may run fast on contiguous data yet slow down when forced to **gather/scatter** by random IDs. Similarly, 1%, 50%, and 99% active ratios produce different branch prediction, write counts, and memory traffic.

### 3.2. Dimensions of variation worth testing

| Data dimension | Example levels | Why it matters |
|---|---|---|
| Working-set size | Fits in L1, fits in L3/LLC, exceeds LLC | Changes locality and memory bandwidth |
| Event count | 1,000, 100,000, several million | Loop overhead and batch efficiency |
| Key distribution | Uniform, hot keys, sorted, random | Cache misses and contention |
| Active ratio | 0%, 1%, 50%, 99%, 100% | Branches and actual work |
| String ID length | Short, long, Unicode | Parsing, hashing, allocation |
| Duplicate rate | None, high duplication | Sets/hashes and deduplication/coalescing |
| Invalid rate | 0% or separately measured rate | Validation and error handling |
| Source layout | Object rows, primitive arrays, SoA | Footprint, indirection, SIMD |
| Concurrency | 1, 2, 4, 8 workers | Scheduling, false sharing, NUMA |

These numbers are **scenarios to measure**, not claims about exact cache thresholds for every CPU. Working sets must be calculated from actual byte sizes and data layouts, not element counts alone.

### 3.3. Watch out for special cases that are not rare

- **All-zero data:** certain calculations/branches simplify abnormally.
- **All `active=true` flags:** eliminates hard-to-predict branches.
- **Single key:** always stays cached, unlike scattered accesses.
- **Pre-sorted data:** removes sorting cost if real production must sort.
- **Many duplicates:** compression, dedup, or hash caches benefit disproportionately.
- **Short ASCII-only strings:** do not represent long Unicode inputs.
- **A size just fitting in cache:** can flip conclusions compared to sizes exceeding cache.

Conversely, do not assume every rare edge case deserves equal weight. Define a set of **representative workloads** based on production reality, alongside separate stress cases.

## 4. Generating deterministic data with seeds

In benchmarks, pseudo-random data helps avoid overly trivial inputs. However, calling a random generator **inside the timed kernel** can turn the measurement into a PRNG benchmark instead of data processing.

~~~text
DO:
  fixed seed -> generate events once
             -> validate fixture
             -> run A/B on the same fixture

DO NOT:
  each A run -> generate random events -> run A
  each B run -> generate other random events -> run B
~~~

### 4.1. Reproducibility and variability are two distinct goals

- **Same seed, same generator algorithm, same parameters** allows re-running a case for investigation.
- **Multiple recorded seeds** verify conclusions do not hinge on one lucky dataset.
- **Fixed golden fixtures** verify correctness across implementation/runtime changes.

A fixed seed does not guarantee bit-for-bit identical output **across every PRNG library, language, or version**. For long-term reproducibility across systems, document the generator specification in detail or save canonical fixtures with checksums/versions; never rely silently on an implementation that might change.

### 4.2. Key rule: never generate input from prior output

If round 1 generates `events` from `state` after A's update, while round B generates `events` from another state, A and B are solving different problems. The event source must be **fixed and separated from working state**.

A sound design separates:

~~~text
Fixture (read-only, shared):
  eventKeyIds[]
  increments[]
  enabledFlags[]
  baselineCounters[]

Working data (per invocation/worker):
  counters[]  <- reset from baselineCounters[]
~~~

**Never mix source arrays with output arrays.** A mutable `int[]` is valid data to optimize as long as ownership and lifetime are defined. Mutating a shared fixture directly corrupts initial inputs for subsequent runs.

## 5. Reset is part of the experimental contract

Suppose the kernel updates:

\[
c_{k_i} \leftarrow c_{k_i} + \delta_i
\quad \text{if event } i \text{ is enabled}.
\]

If `c` is a mutable array reused across invocations:

~~~text
Initial: counters = [10, 20, 30]
Batch:   add(0, 2), add(2, 1)

Run 1:   [12, 20, 31]
Run 2:   [14, 20, 32]  <-- no longer the same starting state
Run 3:   [16, 20, 33]
~~~

Occasionally results remain valid for a **different problem** (accumulating three batches). Yet if the goal is measuring **time to update one batch from a fixed baseline**, omitting reset invalidates the measurement.

### 5.1. Three ways to reset state

| Reset method | Appropriate when | Trade-off |
|---|---|---|
| `Arrays.fill(state, 0)` | Baseline is genuinely all zeros | Does not preserve non-zero initial values |
| `System.arraycopy(baseline, ..., working, ...)` | Need to restore a known snapshot | O(number of counters) copy; warms caches |
| Allocate fresh state each run | Need a fresh object graph | Adds allocation/GC if measuring kernel-only |
| Undo log to revert changes | Only few elements change and undo is safe | Adds bookkeeping; can break on duplicates |
| Copy-on-write / persistent structure | Immutable records, multiple snapshots | Different allocations/accesses from mutable array |
| Fresh process / fixture | Need completely clean environment state | Very expensive; unusable per small invocation |

Within the same workload, `fill(0)` matches copying the baseline only when the baseline is zero. Resetting via `new int[N]` both resets state and allocates buffers, risking measurements dominated by GC rather than the kernel.

### 5.2. Do not reset what does not change

A kernel that only reads `int[] scores` to compute a sum does not need to copy `scores` before each run if no writer mutates it. Copying only adds overhead and warms caches without improving fairness.

**Principle:** identify the exact set of **mutated state**; reset or reallocate those parts when the contract requires. Never copy every input mechanically.

### 5.3. Reset outside or inside the timed region?

If the question is “how fast is the event-summing kernel on prepared state”, setup/reset should sit **outside the timed section**.

If real production must allocate/initialize fresh state for **every request**, that cost belongs to the end-to-end operation and must be measured in a **full-pipeline** benchmark.

Keep both numbers separate:

~~~text
Kernel-only:   reset -> [start timer, update, stop timer]

End-to-end:    [start timer, load/reset, update, output, stop timer]
~~~

An optimization cutting kernel time by 20% while raising reset cost by 50% can lose in practice. Therefore never present kernel-only numbers as real request latency.

## 6. Reset locality is also an experimental variable

`System.arraycopy` and `Arrays.fill` typically access memory sequentially. They can:

- Warm cache lines of `workingCounters` right before the kernel runs.
- Write large byte volumes into the memory subsystem.
- Evict other data from caches.
- Alter cache/TLB/NUMA state relative to production workloads.

Putting reset outside the timer **does not erase its cache effects**. It merely excludes the direct reset duration from the reported time.

### 6.1. Warm-cache and cold-ish cache measurements are two different experiments

If production processes many consecutive batches on the same state, hot cache data may reflect reality. If each request touches a huge, rarely repeated dataset, a benchmark that always resets and reads immediately can be overly optimistic.

Do not call `System.gc()` or sleep a few milliseconds and claim caches are cold. GC is not a reliable CPU cache flush mechanism, and sleeping also alters CPU frequency and scheduling.

To study locality:

- Test working sets larger than the caches of interest.
- Measure both random and sequential accesses across multiple sizes.
- If a controlled cold-cache test is needed, use appropriate cache-thrashing/hardware methods and state how it was done.
- Separate reset/copy effects from kernel effects.
- Use profilers or hardware counters when concluding about cache misses or memory bandwidth.

### 6.2. NUMA and first-touch

For large working sets on multi-node NUMA machines, **which thread touches a memory page first** can influence physical page placement under OS/NUMA policy. If the benchmark resets on one thread while the kernel executes on a worker on another node, latency may differ from same-node reset and compute.

For fair comparisons, record thread count/affinity, buffer initialization, and NUMA policy; avoid running A on a different node from B and blaming the algorithm.

## 7. Complete Java 17 example: build fixture once, reset before each run

We simulate a batch of events incrementing keyed counters. Event data lives in three separate primitive arrays:

- `keyIds[i]` is the index of the counter to increment.
- `deltas[i]` is the positive integer increment.
- `enabled[i]` is 0 or 1 to enable/disable the event.

`baselineCounters` is the snapshot used for resets; `workingCounters` is the array updated by the kernel. Events have no side effects beyond incrementing the chosen counter.

### 7.1. Two implementations to compare

Version A uses a simple branchy loop:

~~~java
for (int i = 0; i < events; i++) {
    if (enabled[i] != 0) {
        counters[keyIds[i]] += deltas[i];
    }
}
~~~

Version B **unrolls the loop in groups of four events**. Both must apply events **in the exact same order** and yield identical result arrays.

We do not assert B is faster than A: the JVM may auto-unroll A, helper call overhead may or may not inline, and branch/memory bandwidth may be the true bottleneck. The purpose is illustrating **a fair comparison**.

### 7.2. Full source code `StableWorkloadDemo.java`

~~~java
import java.util.Arrays;
import java.util.SplittableRandom;

public final class StableWorkloadDemo {
    private StableWorkloadDemo() {}

    // Sink used only after timing so results are not eliminated.
    private static volatile long observedChecksum;

    static final class Fixture {
        final int[] keyIds;
        final int[] deltas;
        final byte[] enabled;
        final int[] baselineCounters;

        Fixture(int[] keyIds, int[] deltas, byte[] enabled,
                int[] baselineCounters) {
            this.keyIds = keyIds;
            this.deltas = deltas;
            this.enabled = enabled;
            this.baselineCounters = baselineCounters;
        }
    }

    static Fixture makeFixture(
            int keyCount,
            int eventCount,
            int activePercent,
            int hotPercent,
            long seed) {
        if (keyCount <= 0 || eventCount < 0 ||
            activePercent < 0 || activePercent > 100 ||
            hotPercent < 0 || hotPercent > 100) {
            throw new IllegalArgumentException("Invalid spec");
        }

        SplittableRandom random = new SplittableRandom(seed);
        int[] baseline = new int[keyCount];
        for (int k = 0; k < keyCount; k++) {
            baseline[k] = random.nextInt(10, 101);
        }

        int[] ids = new int[eventCount];
        int[] deltas = new int[eventCount];
        byte[] enabled = new byte[eventCount];
        int hotKeys = Math.min(16, keyCount);

        for (int i = 0; i < eventCount; i++) {
            // hotPercent% of events target the first hotKeys counters.
            boolean hot = random.nextInt(100) < hotPercent;
            ids[i] = hot
                ? random.nextInt(hotKeys)
                : random.nextInt(keyCount);
            deltas[i] = random.nextInt(1, 4);
            enabled[i] = (byte) (
                random.nextInt(100) < activePercent ? 1 : 0
            );
        }
        return new Fixture(ids, deltas, enabled, baseline);
    }

    static void applyBranchy(Fixture f, int[] counters) {
        for (int i = 0; i < f.keyIds.length; i++) {
            if (f.enabled[i] == 1) {
                counters[f.keyIds[i]] += f.deltas[i];
            }
        }
    }

    private static void applyOne(
            Fixture f, int[] counters, int i) {
        if (f.enabled[i] == 1) {
            counters[f.keyIds[i]] += f.deltas[i];
        }
    }

    static void applyUnrolled4(Fixture f, int[] counters) {
        int n = f.keyIds.length;
        int i = 0;
        for (; i + 3 < n; i += 4) {
            applyOne(f, counters, i);
            applyOne(f, counters, i + 1);
            applyOne(f, counters, i + 2);
            applyOne(f, counters, i + 3);
        }
        for (; i < n; i++) {
            applyOne(f, counters, i);
        }
    }

    static long checksum(int[] counters) {
        // Observation hash only, NOT a cryptographic checksum.
        long acc = 0x9E3779B97F4A7C15L;
        for (int i = 0; i < counters.length; i++) {
            acc = 31L * acc + counters[i];
        }
        return acc;
    }

    // Timer wraps only the kernel; reset and result observation stay outside.
    private static long timeOne(
            Fixture f, int[] working, boolean unrolled) {
        System.arraycopy(
            f.baselineCounters, 0,
            working, 0, f.baselineCounters.length
        );

        long started = System.nanoTime();
        if (unrolled) {
            applyUnrolled4(f, working);
        } else {
            applyBranchy(f, working);
        }
        long elapsed = System.nanoTime() - started;

        observedChecksum = checksum(working);
        return elapsed;
    }

    private static double medianMicros(long[] samples) {
        long[] sorted = samples.clone();
        Arrays.sort(sorted);
        int n = sorted.length;
        double medianNs = n % 2 == 1
            ? sorted[n / 2]
            : (sorted[n / 2 - 1] + (double) sorted[n / 2]) / 2.0;
        return medianNs / 1_000.0;
    }

    private static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    public static void main(String[] args) {
        final int keys = 4096;
        final int events = 200_000;
        final int warmupRounds = 100;
        final int measurementPairs = 40;

        Fixture f = makeFixture(keys, events, 65, 75, 20261213L);
        int[] a = new int[keys];
        int[] b = new int[keys];

        // Correctness must PASS before comparing times.
        System.arraycopy(f.baselineCounters, 0, a, 0, keys);
        System.arraycopy(f.baselineCounters, 0, b, 0, keys);
        applyBranchy(f, a);
        applyUnrolled4(f, b);
        check(Arrays.equals(a, b), "Different final state");

        // Demonstrate why omitting reset produces the wrong workload.
        int[] stale = a.clone();
        applyBranchy(f, stale); // Add one more pass.
        check(!Arrays.equals(a, stale),
              "Expected repeated updates to change state");

        // Both warm-up and measurement reset before each kernel call.
        for (int i = 0; i < warmupRounds; i++) {
            timeOne(f, a, false);
            timeOne(f, b, true);
        }

        long[] timesA = new long[measurementPairs];
        long[] timesB = new long[measurementPairs];
        for (int i = 0; i < measurementPairs; i++) {
            // Alternate order to reduce drift bias.
            if ((i & 1) == 0) {
                timesA[i] = timeOne(f, a, false);
                timesB[i] = timeOne(f, b, true);
            } else {
                timesB[i] = timeOne(f, b, true);
                timesA[i] = timeOne(f, a, false);
            }
            check(Arrays.equals(a, b),
                  "Result mismatch after a paired run");
        }

        System.out.println("PASS; resultChecksum=" +
                           checksum(a));
        System.out.println("A median us=" + medianMicros(timesA));
        System.out.println("B median us=" + medianMicros(timesB));
        System.out.println("sink=" + observedChecksum);
    }
}
~~~

Run with JDK 17 or newer:

~~~bash
javac --release 17 StableWorkloadDemo.java
java StableWorkloadDemo
~~~

Output should start with `PASS`. **There is no fixed median number**: different machines, CPUs, JVM/JIT versions, thermal states, and background loads give different timings. This program merely illustrates how to control data and resets—**it does not replace JMH or publish an official benchmark result**.

### 7.3. Reading the example by data responsibility

| Code | Responsibility | Inside timer? |
|---|---|---|
| `makeFixture` | Generate data once from seed and parameters | No |
| `baselineCounters` | Snapshot of initial state | Never mutated |
| `System.arraycopy` | Reset working state from baseline | No |
| `applyBranchy` / `applyUnrolled4` | Execute exactly one batch | Yes |
| `checksum` | Make results observable | No |
| `Arrays.equals` | Verify A/B equivalence | No |
| `medianMicros` | Summarize timing samples | No |

Do not reuse the same `a` and `b` array for both variants; each variant gets its own working state. Never mutate `keyIds`, `deltas`, or `enabled` during the benchmark.

### 7.4. What is held fixed and what can still vary?

Held fixed:

- Seed `20261213`, event count, key count, enabled ratio, and hot-key group.
- Actual values in the three event arrays.
- Baseline counters and result verification logic.
- Warm-up rounds and measurement pair counts.

Can still vary:

- JIT compilation/GC timing and OS scheduling.
- CPU frequency and cache state.
- Cache effects of the reset touching the working array.
- How aggressively the JVM optimizes helper `applyOne`.
- Runtime noise and CPU contention.

Hence this example's output is suitable for **learning how to organize experiments**, not sufficient to declare one implementation universally faster.

### 7.5. Exact limitations of this illustrative measurement

`System.nanoTime()` measures elapsed time between two points without stabilizing every runtime variable. Limitations:

- Warm-up runs in the same process without independent **forks** to separate JIT profiles.
- Does not collect allocated bytes/op, GC pauses, or profiling data.
- Does not control CPU affinity, NUMA, or background load.
- Iteration counts/windows are fixed manually rather than tuned per workload size.
- `checksum` runs **after the timer** to observe state; real benchmarks need harnesses with stricter anti-DCE guarantees.
- Resetting before the timer can warm caches and omit actual copy cost.
- The median of 40 invocations is not the production request p95 latency distribution.

If a kernel is very short, timer overhead and framework overhead can rival the work itself; increase operations per invocation or use a dedicated harness.

## 8. Three distinct experiment variants from the same code

Change **one variable or documented group of variables**, record the adjustment, and rerun:

| Experiment | Configuration | Question |
|---|---|---|
| **A. Kernel-only** | Fixed fixture, reset outside timer | How much does event-processing code cost? |
| **B. Kernel + reset** | Move baseline copy inside timer | How much when each real batch must restore state? |
| **C. End-to-end** | Generate/parse, validate, reset, process, output inside timer | What is the total cost of a request/job? |

Compare options **only when they complete the same scope of work**:

~~~text
Invalid:
  A: sum events only
  B: sum events + compute checksum + serialize JSON

Valid:
  A: sum events from same baseline
  B: sum events from same baseline
  Both verify results after the timer
~~~

If production receives AoS objects while option B converts to SoA, report **two numbers**: SoA kernel time and full pipeline including AoS → SoA conversion. That reveals whether conversion pays for itself.

### 8.1. Identical outputs do not always imply identical semantics

Both A/B kernels in the example produce identical arrays sequentially. Yet a variant that **writes even at disabled event slots** (e.g., turning a skip branch into adding zero) generates extra memory writes. In multithreaded code or with observers, differing write counts can change data races or cache coherence.

Therefore, when optimizing for concurrency, comparing only final array values **is insufficient**; prove side-effect ordering, ownership, and concurrency constraints remain equivalent.

### 8.2. “Validated” data and raw data need separate benchmarks

In the example code, `Fixture` comes from a trusted generator so keys stay in bounds, deltas are positive, and `enabled` is 0/1. The kernel skips repeating validation.

If the real system receives JSON/bytes over the network, run a dedicated **parse + validate** benchmark and an **end-to-end** benchmark including validation. Never take kernel timings on clean arrays to predict performance on untrusted input ingestion.

## 9. Choosing reset scope: trial, iteration, or invocation?

This is the core question of the lesson. A harness like **JMH** structures measurements into multiple levels, and where you reset depends on operation semantics.

| State / preparation | Setup per trial | Setup per iteration | Setup per invocation |
|---|---|---|---|
| Create fixed fixture | Usually appropriate | Only if changing fixture per iteration | Usually wrong for kernel-only |
| Warm up JIT on fixture | Can reuse existing fixture | Can refresh data | Can reset working state |
| Reset mutable counters before each call | **Insufficient** if calls mutate | **Insufficient** if iteration runs multiple calls | Semantically appropriate |
| Change seed to test other distributions | Parameterize per trial/fork | Can follow an explicit plan | Never randomize arbitrarily |
| Allocate fresh buffer per real request | Misses per-request cost | May miss per-request cost | Put inside end-to-end body |
| Cache initialized only once | Can be accurate | May mis-measure warm/cold behavior | Can defeat measurement goal |

**Common mistake:** using iteration-level setup to initialize state once, then letting the benchmark method mutate that same state across thousands of calls within the iteration. Each invocation then sees a different baseline, even though the next iteration resets it.

### 9.1. When is no reset needed?

If the benchmark calls a pure function:

~~~java
static long sum(int[] values) {
    long total = 0;
    for (int v : values) total += v;
    return total;
}
~~~

then `values` is never modified and can be reused across invocations. However, if `values` is a view over a buffer mutated by another thread, it is **no longer an immutable input**, even though `sum` itself only reads.

### 9.2. When is resetting once per iteration intentional?

Suppose the real product is a **continuous simulator**: invocation 1 simulates tick 1, invocation 2 continues tick 2. Then **not resetting** between ticks *is* the workload.

You can reset per iteration to measure a long simulation run, provided you define:

~~~text
One iteration = 1 run of 10,000 consecutive ticks.
Each tick depends on the previous tick's state.
~~~

When reporting timings, specify that this benchmarks **a stateful tick sequence**, not 10,000 runs from the same initial snapshot.

### 9.3. Label parameters alongside results

A helpful benchmark label:

~~~text
name: counter-update-invocation-reset
input: immutable SoA fixture
working: one owned int[] per worker
reset: copy baseline before every call, outside timed body
operation: apply 200,000 events
output: final counters, checked against reference
cache: likely warmed by reset; not a cold-cache benchmark
~~~

With this label, nobody will confuse it with an un-reset test or a test processing 1 event per call.

## 10. JMH: organizing fixtures, resets, and observed results

**Java Microbenchmark Harness (JMH)** is usually better suited than manual `System.nanoTime()` measurements for small JVM kernels. JMH supports JVM forks, warm-up, measurement iterations, parameterization, and mechanisms keeping results from compiler elimination.

This is a **JMH skeleton** illustrating the same logic from section 7, not standalone code compiling with plain `javac --release 17`: the project must configure appropriate JMH dependencies and plugins.

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Fork(3)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Threads(1)
public class CounterBench {

    @State(Scope.Thread)
    public static class Data {
        @Param({"4096", "131072"})
        public int keyCount;

        @Param({"10000", "200000"})
        public int eventCount;

        @Param({"20", "80"})
        public int activePercent;

        @Param({"17", "42"})
        public long seed;

        StableWorkloadDemo.Fixture fixture;
        int[] working;

        @Setup(Level.Trial)
        public void createFixture() {
            fixture = StableWorkloadDemo.makeFixture(
                keyCount, eventCount, activePercent, 75, seed
            );
            working = new int[keyCount];
        }

        @Setup(Level.Invocation)
        public void resetWorking() {
            System.arraycopy(
                fixture.baselineCounters, 0,
                working, 0, keyCount
            );
        }
    }

    @Benchmark
    public long branchy(Data d) {
        StableWorkloadDemo.applyBranchy(d.fixture, d.working);
        // Array scan is O(keyCount) and sits INSIDE the body.
        return StableWorkloadDemo.checksum(d.working);
    }

    @Benchmark
    public long unrolled(Data d) {
        StableWorkloadDemo.applyUnrolled4(
            d.fixture, d.working
        );
        return StableWorkloadDemo.checksum(d.working);
    }
}
~~~

Design notes:

- `@State(Scope.Thread)` gives each worker thread its own fixture and working state per JMH state rules.
- `@Param` runs **the exact same parameter combinations** for both variants; data never varies by benchmark name.
- `@Setup(Level.Trial)` creates events once per trial, outside the measured method.
- `@Setup(Level.Invocation)` resets counters before **each invocation**, so both methods start from identical initial state.
- `return checksum(...)` makes results consumed by the harness, yet also **adds O(keyCount) cost to measured time**. This is fair when both compute the same checksum, though it can mask kernel differences when `keyCount` is large.

**Warning on `Level.Invocation` setup:** very frequent setup adds overhead and can affect short benchmarks; copying the baseline also warms caches right before the method runs. Never read `ns/op` without considering setup cost and side effects. JMH helps structure lifecycles; **it does not turn every experimental design into a perfect measurement**.

### 10.1. Ways to prevent checksum from masking the kernel

Depending on the goal, choose among several designs:

1. **Benchmark kernel + checksum together** as shown, documenting the scope explicitly. Easy result observation, though verification adds overhead.
2. **Use `Blackhole`** as recommended by the harness so output state stays observed; verify the compiler does not optimize away stores when only consuming a reference.
3. Have the kernel return a scalar depending on the whole result, semantically identical across A/B. Never add extra work unrelated to the workload on only one variant.
4. Measure **kernel-only time** and **verification time** separately, keeping full correctness tests outside the benchmark.

Never run `Arrays.equals`, assertions, or log I/O inside every invocation just for correctness checks. **Check beforehand**, and verify periodically or via consumed outputs without turning the benchmark into an assertion suite.

### 10.2. JMH still needs multiple independent runs

Separate forks reduce dependence on a single JVM process's JIT profile, yet do not eliminate thermal drift, background load, or OS CPU allocation. Report JDK version, collector, heap flags, CPU, core/thread counts, and parameters. If conclusions hinge on a few percent difference, run additional repetitions and appropriate statistical intervals.

### 10.3. Measuring end-to-end separately

If the true goal is measuring **reset + kernel + result**, write a separate benchmark whose measured method performs everything:

~~~java
// Illustrative method for a separate benchmark:
@Benchmark
public long branchyEndToEnd(Data d) {
    int[] fresh = d.fixture.baselineCounters.clone();
    StableWorkloadDemo.applyBranchy(d.fixture, fresh);
    return StableWorkloadDemo.checksum(fresh);
}
~~~

**Do not place this method in the same benchmark class that uses `@Setup(Level.Invocation)` to reset `working` and claim it shows total cost**: invocation setup still runs before the method and affects caches. To measure end-to-end separately, use a class/state without unnecessary invocation resets, and define what counts inside the timed operation.

### 10.4. Why not reset with `@Setup(Level.Iteration)` in this example?

`@Setup(Level.Iteration)` runs once at the start of a measurement window, while JMH typically executes the benchmark method many times inside one iteration. If the method increments `working` each call, call k depends on call k−1; the workload is no longer identical. Reset granularity must match the **defined unit of work**, not whichever lifecycle has the lowest overhead.

## 11. Warm-up: preparing the runtime without “dirtying” the measurement

The JVM uses JIT compilation, inlining, profile-guided optimization, and garbage collection. Early calls to a method can incur interpretation, class loading, or compilation; benchmarks generally need warm-up.

Yet **warm-up consists of real invocations**. If a method writes to state:

~~~text
Fixture v0: counters=[1,2,3]
warm-up #1 -> [3,2,3]
warm-up #2 -> [5,2,3]
measurement #1 -> [7,2,3]
~~~

all subsequent measurements receive a state different from the defined baseline. Hence, when choosing per-invocation reset, **you must reset during warm-up as well**, not only during measurement.

### 11.1. How much warm-up is enough?

There is no fixed round count right for every workload. Inspect:

- Is there a clear slope between early and late warm-up rounds?
- Have allocation and GC profiles stabilized?
- Is JIT compilation still firing after measurements begin?
- Are rarely executed variants leaving code paths un-warmed?
- For large benchmarks, one invocation already takes long; for tiny kernels, many invocations are needed.

If scores continue trending across iterations, widen observation windows and report variance instead of cherry-picking the best point.

### 11.2. Wrong warm-up distribution produces a wrong profile

If warm-up has 100% enabled events and measurement has 1% enabled, branch frequencies and profiles differ. If warm-up hits only hot keys while measurement accesses randomly, cache/JIT profiles become unrepresentative.

You can intentionally study a **profile shift** (workload distribution changing mid-run), provided it is documented as a separate experiment. For steady-state goals, warm up with **the same data shape** and parameters as measurement.

### 11.3. GC from earlier rounds

A measurement round can coincide with a GC triggered by **allocations from earlier warm-up or setup**. That is genuine JVM behavior, yet can muddy kernel-only questions. Inspect JFR/GC logs and allocated bytes/op rather than deleting every slow sample without a pre-established policy.

Never default to calling `System.gc()` before every invocation: it does not guarantee immediate collection, may be ignored or cause severe pauses, and definitely alters the measurement environment.

## 12. Measuring pure computations differs from stateful processing

A pure function:

~~~java
static long countEnabled(byte[] enabled) {
    long count = 0;
    for (byte e : enabled) count += (e == 1 ? 1 : 0);
    return count;
}
~~~

only reads `enabled` and returns a scalar. It can run repeatedly on the same fixture when nothing mutates the array; **no reset is required**.

A mutating function:

~~~java
static void updateCounters(
    int[] counters, int[] ids, int[] delta
) {
    for (int i = 0; i < ids.length; i++) {
        counters[ids[i]] += delta[i];
    }
}
~~~

needs independent working state and contract-defined resets if measuring the same batch from the same baseline.

### 12.1. Functions that appear read-only yet write a cache

A `getScore()` object might **lazily initialize a cache** on the first call. The first pass is slower; subsequent passes are faster:

~~~text
first access: parse/compute/cache result
next access:  read cached result
~~~

Both scenarios matter:

- **Cold-cache:** each new request builds a cache once.
- **Warm-cache:** many requests reuse an existing cache.

Do not present a warm-cache benchmark as initial parse cost, nor a cold-cache benchmark as steady-state throughput of a long-lived cache. If resetting the cache, account for how reset affects the object graph and GC.

### 12.2. Auxiliary state also needs resetting

A kernel may mutate more than its output array:

- Hash tables storing indexes.
- Free lists or object pools.
- PRNG state.
- “Visited” bitmaps.
- Thread-local scratch buffers.
- Caches or lookup tables.
- Statistics counters or global singletons.

If you reset `counters` yet `visited[]` still retains 1-bits from the previous run, algorithm B may do less work than on the first run. Create an **inventory of all mutated state** and decide the reset rule for each piece.

## 13. Alternating measurement order to reduce time bias

Running A then B in every round means B always executes:

- Right after A warmed caches.
- After the JVM compiled more code.
- When the CPU is hotter and throttled down.
- During a different GC or background-load phase.

Hence **measurement order** is itself an experimental variable.

### 13.1. Paired measurements

A simple strategy:

~~~text
Pair 1: reset A -> A; reset B -> B
Pair 2: reset B -> B; reset A -> A
Pair 3: reset A -> A; reset B -> B
Pair 4: reset B -> B; reset A -> A
~~~

Another strategy is **ABBA** per block to balance roughly linear drift:

~~~text
Block 1: A, B, B, A
Block 2: B, A, A, B
~~~

Every call must still start from the exact baseline; never carry state over from the prior call to save a reset. With benchmark harnesses/forks, pick a balancing scheme and report the method. Never claim order alternation completely removes cache interaction or thermal drift.

### 13.2. Paired runs enable conditional difference analysis

Given the same fixture/seed where each pair differs only by algorithm, you can compute:

\[
R_i = \frac{T_{A,i}}{T_{B,i}}.
\]

`R_i > 1` means B was faster than A in pair i within timer scope, with larger values indicating larger gaps. Yet if `T` is near clock resolution or noisy, ratios turn unstable. Report medians/dispersion, sample counts, and pairing design, never just **the ratio of the two best samples**.

### 13.3. Avoiding selection bias

Never run 100 times and report **B's fastest run** alongside **A's median**. Never drop “slow” samples without a pre-announced outlier policy and sound technical cause. Measurements hit by GC or scheduling may genuinely reflect operational workloads.

When predicting user latency, `p50`, `p95`, and `p99` quantiles over representative request workloads mean something different from the median of microbenchmark invocations. Do not conflate them.

## 14. Ensuring correctness before comparing performance

A variant that runs faster by **skipping work** is a bug, not an optimization. When benchmarking transformed data, check:

1. Both algorithms receive the **exact same fixture** and baseline.
2. Event counts processed, filter conditions, and evaluation order match the contract.
3. Final outputs match under **business value criteria**, not merely a hash that can collide.
4. No hidden side effects such as DB writes, emitted events, global cache changes, or input mutations.
5. Input buffers are not accidentally overwritten by one variant and fed broken into the next.
6. Edge cases (0 events, all disabled, hot keys, huge batches) also pass.

### 14.1. Independent oracles matter more than merely comparing A against B

If A and B both call a shared helper that mis-handles the `enabled` check, `Arrays.equals(A, B)` still passes. To catch common-mode bugs, build a simpler **independent reference implementation**:

~~~java
static int[] expectedByReference(
    StableWorkloadDemo.Fixture f
) {
    int[] expected = f.baselineCounters.clone();
    for (int i = 0; i < f.keyIds.length; i++) {
        int eventIsEnabled = f.enabled[i];
        if (eventIsEnabled != 0) {
            int id = f.keyIds[i];
            int increment = f.deltas[i];
            expected[id] = Math.addExact(
                expected[id], increment
            );
        }
    }
    return expected;
}
~~~

In the example, the generator bounds event counts/deltas so `int` never overflows. The reference uses `Math.addExact` to catch overflow; the two benchmarked algorithms use normal addition. If real workloads allow sums exceeding `int`, specify a **wrap, saturate, or reject** policy instead of assuming implementations remain equivalent.

### 14.2. Hashes/checksums are signals, not substitutes for equality

`checksum` forces result observation and catches many common regressions, yet two distinct arrays **can share the same hash**. In correctness suites, use full `Arrays.equals` and an independent oracle. During timed runs, checksums can reduce per-invocation verification overhead, provided limitations are documented.

### 14.3. Input mutation silently breaks fairness

Buggy example:

~~~java
int[] original = fixture.baselineCounters;
int[] working = original; // WRONG: same array, not a copy.
applyBranchy(fixture, working);
// baselineCounters has now been modified.
~~~

Correct way when an independent array is needed:

~~~java
int[] working = fixture.baselineCounters.clone();
// Or allocate working once and System.arraycopy before each call.
~~~

**Final fields do not mean deep immutability:** `final int[] baselineCounters` prevents reassigning the field, not mutating array elements. DOP requires designing **ownership**, not inferring immutability from field modifiers.

## 15. TypeScript example: typed arrays and controlled resets

JavaScript/TypeScript applications face the same issues. `Uint32Array`, `Int32Array`, and `Uint8Array` are handy for columnar storage, yet they are **mutable views** and easily share the same underlying `ArrayBuffer` by accident.

### 15.1. Building a deterministic fixture

The TypeScript snippet below runs on any runtime supporting typed arrays and 32-bit bitwise operations:

~~~typescript
type TypedFixture = Readonly<{
  keyIds: Uint32Array;
  deltas: Uint16Array;
  enabled: Uint8Array;
  baseline: Int32Array;
}>;

function lcg(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state;
  };
}

function makeTypedFixture(
  keyCount: number,
  eventCount: number,
  activePercent: number,
  seed: number
): TypedFixture {
  if (!Number.isSafeInteger(keyCount) || keyCount <= 0 ||
      !Number.isSafeInteger(eventCount) || eventCount < 0 ||
      !Number.isSafeInteger(activePercent) ||
      activePercent < 0 || activePercent > 100) {
    throw new Error("INVALID_SPEC");
  }

  const random = lcg(seed);
  const baseline = new Int32Array(keyCount);
  for (let i = 0; i < keyCount; i++) {
    baseline[i] = 10 + (random() % 91);
  }

  const keyIds = new Uint32Array(eventCount);
  const deltas = new Uint16Array(eventCount);
  const enabled = new Uint8Array(eventCount);
  for (let i = 0; i < eventCount; i++) {
    keyIds[i] = random() % keyCount;
    deltas[i] = 1 + (random() % 3);
    enabled[i] = random() % 100 < activePercent ? 1 : 0;
  }
  return { keyIds, deltas, enabled, baseline };
}

function applyEvents(
  f: TypedFixture, counters: Int32Array
): void {
  for (let i = 0; i < f.keyIds.length; i++) {
    if (f.enabled[i] === 1) {
      counters[f.keyIds[i]] += f.deltas[i];
    }
  }
}

function sameCounters(a: Int32Array, b: Int32Array): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) {
    if (a[i] !== b[i]) return false;
  }
  return true;
}

const fixture = makeTypedFixture(4096, 100_000, 65, 20261213);
const expected = new Int32Array(fixture.baseline);
applyEvents(fixture, expected);

const working = new Int32Array(fixture.baseline.length);
for (let run = 0; run < 10; run++) {
  // TypedArray.set copies values without mutating baseline.
  working.set(fixture.baseline);
  applyEvents(fixture, working);
  if (!sameCounters(expected, working)) {
    throw new Error("RESET_OR_RESULT_BROKEN");
  }
}
console.log("PASS: typed fixture and reset");
~~~

Notes:

- This is a **simple generator for benchmarking**, not a PRNG for security keys or high-quality statistical simulations.
- `random() % keyCount` introduces a **small modulo bias** if the PRNG range is not divisible by `keyCount`; if exact uniformity is under study, use an unbiased sampler and document the algorithm.
- `new Int32Array(fixture.baseline)` **copies values** from the source typed array into a new backing buffer.
- `new Int32Array(fixture.baseline.buffer)` instead **creates a view sharing the buffer**, unsuitable as an independent working snapshot.
- `working.set(fixture.baseline)` restores the entire working array. Simply running `working.fill(0)` loses the 10–100 baseline values.
- `Readonly<TypedFixture>` only protects properties at type-check time; it **does not stop** runtime code from mutating `fixture.keyIds[0]`. Fixture design must enforce ownership and avoid handing mutable views to untrusted writers.

### 15.2. Never run random generation inside the timer

Wrap timings strictly around `applyEvents` when targeting the kernel. Never put `makeTypedFixture(...)` between clock reads unless the experiment is explicitly defined as end-to-end.

If real production generates events dynamically on the fly, run a separate **generator + processing** measurement; when comparing two processing layouts on identical data, prepare events beforehand.

### 15.3. JavaScript runtimes also have JIT and GC

In Node.js or browsers, warm-up and timers are affected by JIT tiering, deoptimization, garbage collection, timer resolution, the event loop, and background tasks. Never draw conclusions from one `Date.now()` wrapping a few thousand additions.

Browser experiments also suffer from tab throttling, extensions, rendering, and scheduling. Document runtime, version, thread/worker count, and measurement conditions; never assume numbers from browser A transfer to Node.js or browser B.

## 16. When comparing AoS, SoA, ECS, or SIMD: build equivalent data

An especially dangerous benchmarking mistake in DOP:

~~~text
AoS benchmark:
  create 1 million Particle objects
  read fields x, y, vx, vy

SoA benchmark:
  prebuilt four primitive arrays
  read only x and vx
~~~

These two measurements differ in both **representation** and **work volume**. You cannot conclude SoA is faster due to layout when it also did less work.

### 16.1. Write the work contract first

Example particle update:

\[
x_i' = x_i + v_{x,i}\Delta t,\qquad
y_i' = y_i + v_{y,i}\Delta t
\]

with the same element count, initial values, and rounding rules. Generate **one logical dataset**, then emit:

- AoS: `Particle[]` or `List<Particle>`.
- SoA: `float[] x, y, vx, vy`.
- ECS: equivalent component arrays and entity mappings.

Every variant must update **both x and y** if that is the contract. Never let SoA update only `x` while AoS updates both `x` and `y`.

### 16.2. Conversion cost and reuse count

If real input arrives as AoS and converts to SoA once:

\[
T_{\mathrm{SoA,total}}
= T_{\mathrm{convert}}
+ R\,T_{\mathrm{SoA,kernel}}
+ T_{\mathrm{output}},
\]

where `R` is the number of compute passes over the same data.

For a single pass, conversion may exceed kernel savings; for a thousand reuses, the break-even point changes completely. Benchmarks must test **realistic reuse counts**, never assuming 1 pass or infinite passes by default.

### 16.3. Resetting per layout

Mutable AoS:

~~~text
clone object fields or rebuild mutable values
~~~

SoA:

~~~text
copy only the primitive columns that are written
~~~

ECS:

~~~text
reset component arrays, entity liveness/index, and scratch mappings
~~~

Never compare copying a single array against deep-cloning an entire object graph and claim “SoA kernel is faster”: that is a **reset-cost difference**. Report both **kernel-only** and **reset+kernel** if two layouts require different preparation.

### 16.4. SIMD requires data not distorted by validation/copy

SIMD can help when data is contiguous, loops are uniform, and no dependencies block vectorization. However:

- Generating uniform repeated patterns creates overly favorable conditions.
- Resetting buffers right before the kernel can warm the entire measured range.
- Small `N` can let branch/tail-path overhead dominate.
- If sources contain `NaN`, infinity, or missing values, validate against schema and arithmetic policies.
- For floating-point, vector reduction order can alter result bits; tests need a **domain-justified tolerance**, not an arbitrary epsilon.

Never claim SIMD speeds things up by the exact lane count. Compute, memory bandwidth, alignment, gather/scatter, ISA, and compiler decide actual gains.

## 17. Multi-worker benchmarks: which state does each worker own?

As concurrency rises, different workers read and write data. A sound benchmark model specifies **ownership** and key partitioning rules.

~~~text
                Immutable fixture
                      |
         +------------+------------+
         |                         |
      Worker A                  Worker B
   workingCountersA         workingCountersB
      scratchA                 scratchB
         |                         |
        A()                       B()
         |                         |
         +----------verify---------+
~~~

This benchmarks two **independent** workers, suited to measuring throughput when each worker handles separate jobs. If real production shares counters with contention, build a **different workload** using synchronization/atomics or key partitioning. Never use an independent-worker benchmark to extrapolate shared-array update speed.

### 17.1. Resetting per-worker state

When each worker has its own working buffer:

1. Prepare a clean snapshot for each worker.
2. Reset before each invocation if required by contract.
3. Never share mutable scratch buffers or in-progress output lists.
4. Verify each worker's output and aggregate deterministically.
5. Track memory budget: if N workers each hold a buffer of `B` bytes, working buffers alone take roughly `N × B`.

If a pool reassigns a buffer to worker B while A still holds a view, data mutates unexpectedly. The benchmark might accidentally measure **corrupted outputs** or inflated throughput from skipping needed synchronization.

### 17.2. Key ownership and false sharing

In ECS or keyed batching, multiple workers can write to separate locations sharing the same cache line, causing **false sharing** and coherence traffic. Partitioning or padding may be tested, though padding increases footprint.

To measure properly:

- Keep element and update counts equivalent across partitioning strategies.
- Record thread counts, key assignment, hotspot skew, and scheduler/affinity.
- Compare layouts under identical synchronization/atomic policies.
- Never present a data race as a valid optimization.

### 17.3. Shared multi-worker inputs should be versioned

When one worker rebuilds an index from data, other workers must never read a mix of old buffer versions and new index versions. For batched snapshots, publish data + index **under the same version** or use a consistent handoff protocol.

Measuring a multithreaded system must verify publication correctness, transactions, or memory visibility—not just aggregate events/s.

## 18. Tabulating parameters and storing measurement evidence

A reproducible benchmark should store a **manifest** alongside results, e.g.:

~~~yaml
benchmark: counter-update
goal: compare branchy vs unrolled4 kernel
operation: one batch of 200000 events
generator:
  name: SplittableRandom-event-v1
  seed: 20261213
  keys: 4096
  events: 200000
  activePercent: 65
  hotPercent: 75
  hotKeyCount: 16
baseline:
  rule: integer counters in [10, 100]
  source: fixed fixture
reset:
  method: arraycopy
  frequency: before each invocation including warmup
  includedInTimedBody: false
validation:
  method: Arrays.equals plus independent reference
runtime:
  jdk: record exact version/build
  gc: record collector and heap configuration
  cpu: record model and logical/physical cores
  threads: 1
measurement:
  harness: JMH or named custom demonstration
  forks: record actual count
  warmup: record actual configuration
  measuredIterations: record actual count
  metric: average time or median; do not mix
~~~

This is a **manifest template**, not recorded experimental output. In real projects, record actual numbers, timestamps, code commits, OS, container limits, cgroup/CPU quotas, JVM flags, CPU load, thermal state where possible, and generator versions.

### 18.1. Items to include in a report

| Information | Why it is needed |
|---|---|
| Source/commit and compile configuration | Reproduce algorithm and JIT target |
| Fixture seed, size, distribution | Reproduce work volume |
| Checksum/fixture version | Detect unintended input drift |
| Timer scope | Avoid confusing kernel-only with end-to-end |
| Reset policy | Know state prior to each invocation |
| Warm-up, forks, iterations, run order | Assess stability |
| JVM/JS runtime, CPU, GC, heap flags | Explain environmental differences |
| Correctness verdict | Disqualify variants doing incomplete work |
| Average/median and dispersion | Avoid concluding from a single run |
| Bytes/op, peak heap, GC if relevant | Distinguish speed from memory pressure |
| Experimental limitations | Warn what was not measured |

### 18.2. Separate measured results from predictions

You may write: “Hypothesis: grouping events by key may reduce cache misses when keys are skewed.” Only after measuring may you write: “In configuration and seed X, variant B was faster than A by Y, with dispersion Z.”

Never credit an arbitrary speedup to Java, SoA, SIMD, or a reset strategy without measured data; an optimization can reverse when increasing size, changing GC, or altering key distributions.

## 19. Common mistakes and how to spot them

| Mistake | Symptom in measurement | Fix |
|---|---|---|
| Generating random numbers inside kernel A but not B | A looks “slow” due to PRNG | Generate shared fixture outside timer |
| Each variant uses a different seed | A/B receive different event distributions | Use same logical dataset and seed |
| Using only one lucky seed | Conclusion flips on another seed | Run multiple recorded seeds |
| Benchmarking all zeros | Compiler/cache exploits trivial pattern | Generate representative distributions and test edge cases separately |
| Using a single key when production accesses randomly | Data stays in cache | Test uniform, hot keys, and multiple working sets |
| B receives pre-sorted input, A must sort | B does less work | Measure conversion/sort separately and end-to-end |
| Warm-up does not reset state | First measurements see accumulated state | Reset warm-up per operation too |
| Resetting per iteration for a per-call mutating method | State drifts across invocations | Reset per call or redefine workload |
| Resetting via `fill(0)` when baseline is non-zero | Input changes completely | Copy exact baseline values |
| Aliasing working state to fixture | Next run gets mutated input | Clone/copy and enforce ownership |
| Resetting per call of a pure function | Unnecessary copy, cache bias | Use immutable inputs without reset |
| Resetting outside timer yet calling it cold-cache | Cache warmed by copy | Document cache state and choose proper sizes |
| Omitting reset in end-to-end | Wrong request latency prediction | Report kernel-only and total separately |
| Allocating fresh buffers for only one variant | Unfair allocation/GC gap | Separate kernel and allocation |
| Computing checksum only for A | A does extra work | Identical output-observation conditions |
| Comparing only hashes, skipping full array check | Can miss bugs or collisions | Full verification outside timer |
| Wrong results yet fast | Missing work | Never benchmark when correctness FAILS |
| Warming up A longer than B | Different JVM profiles | Same harness config and warm-up |
| Always measuring A before B | Thermal/cache/JIT drift | Pair runs, alternate order, or fork |
| Picking only the fastest run | Selection bias | Report multiple samples and dispersion |
| Calling `System.gc()` to “clear cache” | Environment no longer representative | Design genuine locality experiments |
| Output `List<Integer>` in one variant, `int[]` in another under differing contracts | Same name, different layout/semantics | Define standard output and conversion cost |
| Sharing an unsynchronized array across workers | Data races and unstable results | Proper partitioning, ownership, or atomics |
| Forgetting to reset thread-local caches, bitmaps, or free lists | Variant B sees stale state | Inventory all mutable state |
| Failing to check integer overflow | A kernel produces wrong counts at scale | Define numeric bounds and overflow policy |
| Reporting `ns/op` with unequal “op” scopes | Meaningless time ratio | Define work unit and data size |
| Omitting JDK/CPU/flags/seed | Irreproducible | Save experiment manifest |
| Ignoring peak memory or GC | Throughput rises while OOM/p95 worsens | Measure memory and latency alongside throughput |

### 19.1. Four diagnostic questions when results look too good

If variant B is reported 20× faster, ask:

1. **Did B truly do all the work?** Check full outputs across multiple fixtures and edge cases.
2. **Did B receive the same input?** Are seed, size, active ratio, ordering, baseline, and cache state identical to A?
3. **Did B skip mandatory costs?** Index building, conversion, allocation, reset, validation, serialization, or synchronization?
4. **Was it verified across environments/runs?** Same JVM, multiple forks/seeds, ABBA order, and variance?

A huge improvement can be genuine when removing a true bottleneck, yet requires **multi-layered evidence** before crediting layout or SIMD.

## 20. Reproducible experiment workflow

### Phase A — Formulate the question and contract

**Step 1.** Choose a narrow question, e.g., “Across 200,000 events and 4,096 counters, does loop unrolling improve batch update time from the same baseline?”

**Step 2.** Lock down correctness: identical increment counts, event order, overflow policy, and zero fixture mutation.

**Step 3.** Determine whether production creates fresh state per call or reuses state across batches. That dictates reset policy and timer boundaries.

### Phase B — Control the data

**Step 4.** Parameterize seed, generator, key distribution, active ratio, size, initial values, invalid rate, and thread count.

**Step 5.** Generate the fixture **once** at the right stage, name/version it, and verify dataset invariants. Store raw fixture checksums if helpful.

**Step 6.** Build the reference implementation and golden outputs before optimizing.

### Phase C — Design resets and measurements

**Step 7.** List all mutable state: counters, caches, hash maps, bitmaps, scratch buffers, PRNGs, and globals. Choose resets per unit of work.

**Step 8.** Separate kernel-only, reset+kernel, and end-to-end; document exactly what sits inside the timer.

**Step 9.** Warm up with the same workload and **same reset policy**; exclude warm-up outputs from baseline measurements.

**Step 10.** Use a suitable harness, multiple samples/forks, and balanced run order. On JVM, consider JMH; for servers/APIs, use load generators recording concurrency and warm/cold state.

### Phase D — Verify and interpret

**Step 11.** Check correctness on every configuration, not just one seed; measurements matter only when correctness PASSES.

**Step 12.** Record throughput, latency, allocations/GC, peak memory, and environmental conditions. Separate measured data from hypotheses.

**Step 13.** Test multiple sizes and distributions, including working sets exceeding cache and very low/high active ratios.

**Step 14.** Verify end-to-end with conversion/I/O and realistic reuse counts; conclusions should state **applicability bounds**, not just one fastest number.

### 20.1. Criteria to conclude “B is faster than A”

Only adopt an optimization when:

- A and B are functionally correct and preserve invariants.
- Both variants perform the same work per the operation contract.
- Fixture, seed, reset, run order, JVM flags, and environment are controlled and logged.
- Differences are substantial or stable relative to noise.
- Gains hold on representative datasets and end-to-end if required by the product.
- Memory, GC, complexity, or concurrency risk do not exceed product budgets.

If results are ambiguous, report **insufficient evidence** instead of insisting the preferred variant is faster.

## 21. Designing benchmark datasets as versioned artifacts

Within a development team, a useful benchmark is not just an `@Benchmark` method, but an auditable **test artifact**:

~~~text
Benchmark definition
  ├── workload contract
  ├── generator version + seed list
  ├── shape / distributions
  ├── expected output invariants
  ├── state ownership + reset protocol
  ├── run configuration
  ├── raw results / summary statistics
  └── notes / limitations
~~~

### 21.1. When production data is sensitive

Benchmark data should never directly contain learner IDs, tokens, personal profiles, or production secrets. You can:

- Use synthetic data matching realistic distributions without copying real identifiers.
- Preserve size, skew, string length, and null/active traits without storing raw payloads.
- Apply organizational sampling/anonymization policies when testing against real data is required.
- Log distribution metadata rather than dumping full records into benchmark logs.

**Never trade away privacy for realism.** A faithfully documented synthetic workload beats a real dataset that cannot be safely shared, audited, or reproduced.

### 21.2. Guarding against generator drift

If months later the team edits the generator to alter ID distributions, the same benchmark name silently measures a different workload. Version generators explicitly:

~~~text
generator-v1:
  75% of events picked from 16 hot keys

generator-v2:
  75% of events picked from 64 hot keys
~~~

These are **two different scenarios** even with the same seed. Never plot them on one regression line over time and claim code got slower when the input dataset silently changed.

### 21.3. Which sample suites should be kept long-term?

A baseline suite can include:

1. **Tiny correctness:** few events, verifiable by hand; catches broken resets.
2. **Moderate hot-key:** many events hitting few keys, cache-friendly.
3. **Moderate uniform:** relatively uniform event distribution.
4. **Large random:** working set exceeding cache, testing bandwidth/latency.
5. **Sparse active:** most events filtered out.
6. **Dense active:** most events perform updates.
7. **Boundary inputs:** 0 events, all disabled, one key, maximum budgeted key count.
8. **Concurrency:** multiple independent workers or properly synchronized shared state.

Keep this suite for regression testing, adding new workloads whenever production develops significantly different distributions.

## 22. Hands-on exercises

### Exercise A — Spotting an un-reset benchmark

Given `counters=[5,10]` and three events: increment key 0 by 2, key 1 by 3, key 0 by 4. Call the kernel twice on the same array without resetting. Compute results after run 1 and run 2, then fix the code so both runs start from the same snapshot.

**Passing criteria:** show run 1 yields `[11,13]` and un-reset run 2 yields `[17,16]`; when reset properly, both return `[11,13]`. Explain why run 2 “returning valid numbers” does not prove the benchmark is valid.

### Exercise B — Generating identical data from a seed

Use `StableWorkloadDemo.makeFixture` to build two fixtures with identical `seed`, `keyCount`, `eventCount`, `activePercent`, and `hotPercent`. Verify all arrays `keyIds, deltas, enabled, baselineCounters` match. Then change the seed and observe differences.

**Passing criteria:** understand same-seed reproducibility within the same implementation; do not assume every PRNG/language emits identical bytes. Never call random generators inside the timer.

### Exercise C — Active ratio and key skew

Create workloads with `activePercent` of 1, 50, and 99, and `hotPercent` of 0, 75, and 100 at equal event/key counts. Measure `applyBranchy` and `applyUnrolled4` under the same reset protocol. Tabulate timings and dispersion.

**Passing criteria:** avoid concluding from a single configuration; feed both A and B the exact same fixture in each experiment cell; explain branch predictability and locality as **hypotheses to measure**.

### Exercise D — Comparing two operation definitions

Run two measurements:

1. Reset via `arraycopy` outside the timer, timing only the kernel.
2. Move `arraycopy` inside the timer, timing reset + kernel.

Test `keyCount=4096` and increase to `131072` while controlling `eventCount` and key distribution.

**Passing criteria:** report the exact scope of each `ns/op` or `us/op`, and note that reset alters cache state rather than simply adding a constant time offset.

### Exercise E — Warmup must also reset state

Intentionally write a program warming up 100 rounds by repeatedly mutating the same array, resetting only when measurement starts. Then fix it to honor the “every invocation receives the same baseline” contract.

**Passing criteria:** pinpoint where state accumulates; avoid regenerating random fixtures during warm-up just to vary numbers; understand the difference between continuous simulation and replaying one batch.

### Exercise F — Pitfall of iteration-level setup in JMH

Given a JMH state with `@Setup(Level.Iteration)` running `Arrays.fill(counters,0)` and a `@Benchmark` method incrementing a counter, explain why invocations within the same iteration lack the same baseline. Propose:

- Per-invocation reset for a single-batch workload.
- Or redefining the operation as “run a multi-tick sequence” if accumulation is the real semantics.

**Passing criteria:** choose lifecycle based on the **unit of work**, not just reducing setup overhead; describe the cache impact of invocation-level resets.

### Exercise G — TypeScript typed-array ownership

Create two working views:

~~~typescript
const copy = new Int32Array(fixture.baseline);
const alias = new Int32Array(fixture.baseline.buffer);
~~~

Modify `alias[0]`, inspect `fixture.baseline[0]`, and explain why `alias` cannot serve as independent working state. Switch to `copy` or `working.set(...)` and re-verify outputs.

**Passing criteria:** distinguish value copy from buffer-sharing views; do not treat `Readonly` types as runtime deep immutability.

### Exercise H — AoS/SoA layout and conversion

Generate the same 1 million logical particles, emit AoS and SoA, and run the same `x` and `y` update with the same `dt`. Measure kernel-only and end-to-end including conversion; test reuse counts `R=1,10,100`.

**Passing criteria:** identical data and update count, verify floating-point results within defined tolerance; distinguish kernel gains from conversion/reset costs.

### Exercise I — Two workers and false sharing

Split keys into two partitions for workers A/B with separate output arrays. Next, test a shared array where each worker writes disjoint regions. Compare throughput, verify correctness, and explain potential false sharing at the boundary.

**Passing criteria:** zero data races; never benchmark two separate arrays and claim it measures shared-state behavior; record worker count, affinity, and assumed cache line size.

### Exercise J — Designing a manifest and reporting results

Write an experiment manifest containing seed list, generator version, size, distribution, reset policy, timer scope, runtime, threads, and correctness verdict. Run the benchmark with a proper harness, save multiple forks/rounds, and describe variance.

**Passing criteria:** others have enough information to reconstruct the workload; never invent a speedup; bound conclusions strictly to measured configurations.

### Exercise K — Comparing cold and warm cache meaningfully

Build two scenarios:

- Data reused across invocations; intentionally measuring steady-state/warm.
- Each invocation accesses a distinct large working set; intentionally measuring streaming/cold-ish.

Design size control, resets, output consumption, and profiling. Never rely on `System.gc()` as the sole method to “clear cache”.

**Passing criteria:** disclose clearly whether cache state is estimated or measured; never take warm-cache numbers and label them cold-cache.

## 23. Self-assessment checklist

- [ ] Clearly define the operation and work volume of every invocation.
- [ ] Distinguish fixture, baseline state, working state, and output.
- [ ] Know test data must represent real distributions, not just matching element counts.
- [ ] Record generator, version, seed, key distribution, active ratio, and size.
- [ ] Supply the same logical fixture to A/B variants.
- [ ] Avoid random generation or unnecessary parsing inside kernel-only timers.
- [ ] Understand same seed does not guarantee identical byte sequences across PRNGs/runtimes.
- [ ] Test multiple seeds to avoid relying on one lucky fixture.
- [ ] Identify all mutated state, including scratch buffers, caches, bitmaps, and PRNGs.
- [ ] Never share one working buffer across two independent measurements.
- [ ] Know `Arrays.fill(0)` is only valid if the baseline is all zeros.
- [ ] Use clone/`arraycopy` when preserving non-zero baseline snapshots.
- [ ] Skip resetting immutable read-only data if reset is outside the workload.
- [ ] Reset during both warm-up and measurement when every invocation needs the same baseline.
- [ ] Distinguish trial, iteration, and invocation resets; never conflate them.
- [ ] Recognize invocation-level setup still incurs cache effects and overhead.
- [ ] Separate kernel-only, reset+kernel, and end-to-end.
- [ ] Account for cache warming from copy/fill; never assume GC “clears CPU cache”.
- [ ] Recognize locality, working-set size, NUMA, and false sharing roles.
- [ ] Use output oracles/full comparisons to prove A/B correctness.
- [ ] Never treat a matching checksum as proof against bugs.
- [ ] Prevent compiler/JIT from eliminating measured work due to unused outputs.
- [ ] Use warm-up, multiple samples/forks, and record JVM/runtime conditions.
- [ ] Alternate A/B order or pair runs where appropriate to reduce drift.
- [ ] Never cherry-pick the best run and drop other samples.
- [ ] Consider JMH for small JVM kernels and understand setup lifecycle limits.
- [ ] Know `readonly` and `final` fields do not protect mutable backing buffers.
- [ ] When comparing AoS/SoA/ECS/SIMD, ensure identical data, processing, and results.
- [ ] Measure conversion and reuse counts when the application must convert layouts.
- [ ] Compare only concurrency strategies with valid synchronization and ownership.
- [ ] Record allocated bytes/op, GC, peak memory, and latency when they matter.
- [ ] Maintain a manifest sufficient to reproduce experiments and separate hypotheses from measurements.
- [ ] Never expose sensitive user data as carelessly shared fixtures.

## Summary

**Controlling data generation and resetting state between runs** is the prerequisite for meaningful performance numbers. Test data cannot merely be “big enough”: it must carry **explicit distributions, seeds, provenance, invariants, and ownership boundaries**. Measurements must specify **which state each invocation receives**, which state mutates, when it resets, and which spans are timed.

In data-oriented programming, separating immutable fixtures from working buffers, separating kernels from preparation, and verifying outputs against a shared contract allow fair comparisons across memory layouts, batching, ECS, and SIMD. **Prove both variants do the same work**, measure across multiple sizes and distributions, store manifests and dispersion, and only then conclude what actually improves performance on the target workload.
