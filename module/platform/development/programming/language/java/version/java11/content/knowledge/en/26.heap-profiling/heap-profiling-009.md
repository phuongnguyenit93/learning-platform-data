# Java 11 — Designing Measurable Allocation-Reduction Experiments

**Topic:** Java 11 → **Heap profiling**. This lesson guides building a reproducible optimization experiment where **heap allocation** is measured in bytes per business unit rather than relying on the impression that "the code creates fewer objects." From forming a hypothesis, choosing baseline/candidate, verifying correctness, JIT warm-up, repeated runs, and reading JFR, to evaluating throughput/GC/p95/p99, you will learn when an optimization is genuinely valuable.

**Java 11 scope and Special Note:** Use only knowledge and tools **still applicable today**, avoiding legacy/deprecated guides. Examples run via `javac --release 11`; per-thread measurements use `com.sun.management.ThreadMXBean` in `jdk.management`, while allocation profiling uses `jdk.jfr`. The byte/time figures in the examples are **actual measurements from the test JDK**, not universal laws for all JVMs.

**Objectives:**
1. Distinguish **allocated bytes**, allocation rate, retained/live heap, GC pressure, and CPU time.
2. State a hypothesis and acceptance criteria before modifying code.
3. Compute `B/item`, `B/batch`, percentage reduction, and error margins.
4. Run an experiment comparing `List<Long>` against `long[]` with identical business results.
5. Analyze JFR allocation events without mistaking them for total created objects.
6. Understand warm-up, escape analysis, JIT, GC, JMH, thread boundaries, and production guardrails.
7. Report both benefits and trade-offs, and propose canary/rollback plans after experimentation.

## 1. Allocation Is Not Retained RAM

When Java creates objects, the JVM may allocate on the heap; however, HotSpot JIT can eliminate some allocations via **escape analysis/scalar replacement**. Two distinct views exist:

- **Allocation:** bytes allocated by the JVM during an interval, including objects that die very quickly.
- **Retention:** objects still alive because references remain; this determines long-term heap occupancy.
- **Heap used/committed:** heap snapshots at an observation instant.
- **GC count/pause:** collector reclamation activity and cost; not a count of all objects.
- **RSS/native memory:** process memory outside/including heap, class metadata, JIT, thread stacks, and direct buffers.

| Metric | Unit | Question Answered |
| --- | --- | --- |
| Allocated bytes | Bytes in window | How much new heap data did this batch/request create? |
| B/item | Bytes per element | What is the allocation cost of one business unit? |
| B/request | Bytes per request | How many bytes does each request create? |
| Allocation rate | MB/s or B/s | How fast is the program creating heap objects? |
| Live/retained heap | MB at point in time | Which objects are held and could cause a leak? |
| GC pause | ms, count, % time | How does collection impact latency/throughput? |
| Throughput | item/s, request/s | Did processing speed improve? |
| p95/p99 latency | ms | Did business tail latency worsen? |

**Common mistake:** measuring `Runtime.totalMemory() - Runtime.freeMemory()` before/after and calling the difference allocated bytes. Those two snapshots are heavily distorted by GC and object retention; many short-lived objects may vanish before the snapshot even though massive amounts were created.

An API can allocate 200 MB/s while maintaining only 100 MB of live heap because objects are short-lived. Reducing allocation usually eases GC pressure; it does not mean live heap shrinks by the same ratio.

## 2. Case Study: Boxed `Long` vs `long[]`

Suppose a service processes numeric values for a batch, buffers them temporarily, and sums them into a checksum. Baseline:

~~~java
static long boxedBatch(int count) {
    List<Long> values = new ArrayList<>(count);
    for (int i = 0; i < count; i++) {
        values.add((1024L + i) * 31L + i % 13);
    }
    long sum = 0;
    for (Long value : values) {
        sum += value;
    }
    return sum;
}
~~~

Candidate:

~~~java
static long primitiveBatch(int count) {
    long[] values = new long[count];
    for (int i = 0; i < count; i++) {
        values[i] = (1024L + i) * 31L + i % 13;
    }
    long sum = 0;
    for (long value : values) {
        sum += value;
    }
    return sum;
}
~~~

**The two code snippets above are method excerpts**; the standalone compilable program is in Section 6.

**Why test this?** `List<Long>` holds references to boxed `Long` wrappers; `long[]` stores contiguous primitives without a separate wrapper per value. Computed values exceed `Long.valueOf`'s small-integer cache range, preventing the test from accidentally benefiting from the default `Long` cache.

**Why might you not change this in production?** `List<Long>` accepts `null`, supports collection APIs, interface abstractions, and other behaviors. `long[]` has fixed size, cannot hold nulls, and cannot be passed directly to APIs expecting `List<Long>`. Change only if the business contract permits and all consumers/serializers/concurrency behavior have been verified. Optimizing code while altering data semantics is a failure.

## 3. Hypothesis and Acceptance Criteria (Pre-Registered)

**Primary question:** given identical batch input, identical JDK/JVM settings, and identical checksums, does switching `List<Long>` to `long[]` reduce allocated bytes per item?

**Hypothesis H0:** there is no practically meaningful improvement in B/item on the chosen workload, or trade-offs render the new approach unsuitable.

**Hypothesis H1:** the primitive approach significantly reduces B/item, preserves outputs, and does not degrade throughput/p99/GC/heap retention beyond acceptable limits.

Record before looking at measurements:

| Item | Plan |
| --- | --- |
| Independent variable | Representation `List<Long>` vs `long[]`, without changing the formula. |
| Primary metric | `allocated heap bytes / item`. |
| Correctness guardrail | Checksum A equals B; add edge-case tests in production. |
| Secondary metric | Throughput, latency, GC count/pause, heap RSS/retention. |
| Input | E.g. 100,000 items/sample, later testing 0/1/small/large cases. |
| Warm-up | Both variants warmed up prior to measurement. |
| Trials | 9 samples per variant for pilot, alternating A/B order. |
| Decision gate (example) | B/item drops ≥ 20%; throughput drops ≤ 5%; p99 and error rate do not degrade significantly. |
| Environment | Same JDK/flags/CPU limits/heap/GC/dataset and invocation pattern. |

Thresholds like **20% and 5% are solely examples of decision rules**; real projects must define them from costs, SLOs, and risk budgets. Never set thresholds *after* seeing the results.

## 4. Eliminating Confounding Variables Before Measuring

The JVM/JIT and OS introduce multiple sources of noise:

1. **JIT compilation/warm-up:** the same code behaves differently in timing and allocation across interpreted bytecode, C1, and C2.
2. **Escape analysis:** HotSpot can scalar-replace objects, eliminating allocations even when `new` appears in source.
3. **Class loading/caches:** the first run performs initialization and classloader allocations not repeated later.
4. **Thread scheduling/CPU throttling:** container CPU limits or background load cause ns/op fluctuations.
5. **GC:** heap sizing, generation state, collector choice, and allocation pressure affect pauses/throughput.
6. **Order bias:** always running baseline before candidate can let candidate benefit from warmer caches/JIT.
7. **Input distribution:** values hitting wrapper caches, trivial payloads, or happy-path-only inputs may not represent production.
8. **Dead-code elimination:** if a result goes unused, JIT can delete entire computations.
9. **Instrumentation overhead:** JFR, logging, and allocation counters add their own overhead.
10. **Multi-threading:** when work executes on a thread pool, measuring the HTTP thread misses bytes allocated on worker threads.

**Plan:** use identical inputs, warm up, repeat samples, alternate order, measure large batches, keep results observable, then verify with JMH and integration testing under real load. Local experiments do not replace production-like load tests.

## 5. Measurement Tool: `com.sun.management.ThreadMXBean`

Java 11 provides the `com.sun.management.ThreadMXBean` extension in module `jdk.management`. Measuring cumulative heap bytes allocated for the current platform thread:

~~~java
long threadId = Thread.currentThread().getId();
long before = meter.getThreadAllocatedBytes(threadId);
long checksum = workload();
long after = meter.getThreadAllocatedBytes(threadId);
long allocatedBytes = after - before;
~~~

This is an **illustrative snippet**, assuming `meter` has already been verified as supported and enabled. `getThreadAllocatedBytes` is an **estimate of total bytes allocated per thread**; update lag may occur depending on how the JVM manages allocations. A delta does not equal live object volume.

### 5.1. Check Capability; Never Default to 0

~~~java
java.lang.management.ThreadMXBean platform =
    ManagementFactory.getThreadMXBean();
if (!(platform instanceof com.sun.management.ThreadMXBean)) {
    // Report UNSUPPORTED; do not treat allocated bytes as 0.
}
com.sun.management.ThreadMXBean meter =
    (com.sun.management.ThreadMXBean) platform;
if (!meter.isThreadAllocatedMemorySupported()) {
    // Report UNSUPPORTED.
}
if (!meter.isThreadAllocatedMemoryEnabled()) {
    meter.setThreadAllocatedMemoryEnabled(true);
}
~~~

**Illustrative excerpt:** requires imports and complete control branches in real code. This API is not pure Java SE on every JVM; a custom runtime image might omit `jdk.management`. Enabling the capability may also be denied by security policy. If `getThreadAllocatedBytes(id)` returns `-1` (unsupported/disabled/dead thread), report **NA/UNSUPPORTED** rather than feeding a negative number into B/item.

To guarantee source runs on Java 11, use `Thread.currentThread().getId()` instead of `Thread.threadId()`, which appeared later. `getCurrentThreadAllocatedBytes()` is a convenience API added only in certain Java 11 updates, so the code uses `getThreadAllocatedBytes(id)` for broader compatibility.

### 5.2. Scope of the Counter

- **Measured thread only**; does not automatically aggregate across thread pool workers.
- **Heap bytes allocated**, not memory used, RSS, or live heap.
- Counter invocation cost can skew tiny benchmarks; measure sufficiently large batches.
- The counter may be approximate and differ across JVMs/providers.
- Do not rely on per-thread counters for virtual-thread semantics on newer JDKs without checking the target runtime's Javadoc.
- If background system threads allocate, per-thread readings on `main` exclude them; measure process-wide or profile when needed.

## 6. Complete Java 11 Program: Two Variants, Warm-Up, and Median

**File `AllocationExperiment.java`.** This program requires no Maven/JMH; it requires a JDK with `jdk.management`. It verifies checksums, runs six warm-up iterations, 9 samples per variant in alternating order, and measures bytes/elapsed time per 100,000-item batch.

~~~java
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public final class AllocationExperiment {
    private static final int OPERATIONS = 100_000;
    private static final int WARMUPS = 6;
    private static final int SAMPLES = 9;
    private static volatile long observed;

    private AllocationExperiment() {}

    static long boxedBatch(int count) {
        List<Long> values = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            values.add((1024L + i) * 31L + i % 13);
        }
        long sum = 0;
        for (Long value : values) {
            sum += value;
        }
        return sum;
    }

    static long primitiveBatch(int count) {
        long[] values = new long[count];
        for (int i = 0; i < count; i++) {
            values[i] = (1024L + i) * 31L + i % 13;
        }
        long sum = 0;
        for (long value : values) {
            sum += value;
        }
        return sum;
    }

    static long median(long[] values) {
        long[] sorted = values.clone();
        Arrays.sort(sorted);
        return sorted[sorted.length / 2];
    }

    static long[] sample(ThreadMXBean bean, long threadId,
                         boolean primitive, int operations) {
        long before = bean.getThreadAllocatedBytes(threadId);
        long start = System.nanoTime();
        long checksum = primitive
            ? primitiveBatch(operations) : boxedBatch(operations);
        long elapsed = System.nanoTime() - start;
        long after = bean.getThreadAllocatedBytes(threadId);
        if (before < 0 || after < before) {
            throw new IllegalStateException("Allocation meter unavailable");
        }
        observed = checksum;
        return new long[] { after - before, elapsed, checksum };
    }

    public static void main(String[] args) {
        java.lang.management.ThreadMXBean platform =
            ManagementFactory.getThreadMXBean();
        if (!(platform instanceof ThreadMXBean)) {
            System.out.println("status=UNSUPPORTED_THREAD_ALLOCATION_METER");
            return;
        }
        ThreadMXBean meter = (ThreadMXBean) platform;
        if (!meter.isThreadAllocatedMemorySupported()) {
            System.out.println("status=UNSUPPORTED_THREAD_ALLOCATION_METER");
            return;
        }
        if (!meter.isThreadAllocatedMemoryEnabled()) {
            meter.setThreadAllocatedMemoryEnabled(true);
        }
        long threadId = Thread.currentThread().getId();
        long expected = boxedBatch(OPERATIONS);
        if (expected != primitiveBatch(OPERATIONS)) {
            throw new AssertionError("Non-equivalent business result");
        }
        for (int i = 0; i < WARMUPS; i++) {
            observed = boxedBatch(OPERATIONS);
            observed = primitiveBatch(OPERATIONS);
        }

        long[] baseBytes = new long[SAMPLES];
        long[] baseNanos = new long[SAMPLES];
        long[] optBytes = new long[SAMPLES];
        long[] optNanos = new long[SAMPLES];
        for (int i = 0; i < SAMPLES; i++) {
            // Alternate order to reduce drift/order bias.
            boolean optFirst = (i & 1) == 1;
            long[] first = sample(meter, threadId, optFirst, OPERATIONS);
            long[] second = sample(meter, threadId, !optFirst, OPERATIONS);
            if (first[2] != expected || second[2] != expected) {
                throw new AssertionError("Checksum changed between variants");
            }
            long[] base = optFirst ? second : first;
            long[] opt = optFirst ? first : second;
            baseBytes[i] = base[0];
            baseNanos[i] = base[1];
            optBytes[i] = opt[0];
            optNanos[i] = opt[1];
        }
        double baseAlloc = (double) median(baseBytes) / OPERATIONS;
        double optAlloc = (double) median(optBytes) / OPERATIONS;
        double baseTime = (double) median(baseNanos) / OPERATIONS;
        double optTime = (double) median(optNanos) / OPERATIONS;
        double reduction = 100.0 * (baseAlloc - optAlloc) / baseAlloc;

        System.out.println("business.checksum.equal=true");
        System.out.println("operations.per.sample=" + OPERATIONS);
        System.out.println("samples.per.variant=" + SAMPLES);
        System.out.printf(Locale.ROOT,
            "boxed.bytes.per.item.median=%.1f%n", baseAlloc);
        System.out.printf(Locale.ROOT,
            "primitive.bytes.per.item.median=%.1f%n", optAlloc);
        System.out.printf(Locale.ROOT,
            "allocation.change.percent=%.1f%n", reduction);
        System.out.printf(Locale.ROOT,
            "boxed.ns.per.item.median=%.1f%n", baseTime);
        System.out.printf(Locale.ROOT,
            "primitive.ns.per.item.median=%.1f%n", optTime);
        System.out.println("metric=per-thread-allocated-heap-bytes");
    }
}
~~~

Commands:

~~~bash
javac --release 11 -encoding UTF-8 AllocationExperiment.java
java AllocationExperiment
~~~

**Actual stdout from one run on JDK 24:**

~~~text
business.checksum.equal=true
operations.per.sample=100000
samples.per.variant=9
boxed.bytes.per.item.median=28.0
primitive.bytes.per.item.median=8.0
allocation.change.percent=71.4
boxed.ns.per.item.median=6.3
primitive.ns.per.item.median=3.1
metric=per-thread-allocated-heap-bytes
~~~

**These are dynamic measurements, NOT fixed output on every run.** In two additional runs on the same test JDK, `B/item` remained 28.0 and 8.0 while `ns/item` varied (e.g., baseline 6.0 then 6.8; candidate 3.1 then 2.0). If a JVM lacks capability support, output prints only `status=UNSUPPORTED_THREAD_ALLOCATION_METER`, which must not be interpreted as zero allocation.

**QA performed:** This file was actually compiled with `javac --release 11` and run on JDK 24. It has not been run directly on an actual JVM 11; add Java 11 runtime CI if the product deploys on that JVM.

### 6.1. Interpreting Results Properly

| Metric | Baseline | Candidate | Interpretation on Test JVM |
| --- | ---: | ---: | --- |
| Allocated bytes/item (median) | **28.0** | **8.0** | Reduced by 20 bytes per item in the tested code path. |
| Reduction | — | **71.4%** | `(28−8)/28×100`. |
| Time ns/item (single-run median) | 6.3 | 3.1 | Preliminary reference; does not prove production latency. |
| Checksum | Equal | Equal | Both variants compute the exact same result. |
| Samples | 9 | 9 | Same JVM process, not independent forks. |

Do not assume "a `Long` always costs exactly 20 bytes" on every JVM; object headers, alignment, compressed OOPs, escape analysis, JIT, and TLABs can change outcomes. The candidate still allocates `long[]` (8 bytes per element plus JVM-dependent array header/padding). This demonstrates an improvement in **the right measurement unit**, not a guarantee of a fixed reduction ratio.

### 6.2. Why Median and Multiple Samples?

The median reduces the impact of a few noisy samples compared to the mean, yet 9 samples **inside one JVM are not 9 independent forks**. For production decisions:
- Run multiple independent JVM processes/forks, each warmed up similarly.
- Alternate A-B/B-A schedules, or use seeded randomization.
- Save raw bytes and nanos for every sample/fork, not just medians.
- Report medians, distributions, and confidence intervals when data suffices, accounting for within-fork dependence.
- Repeat across multiple batch sizes, JVM vendors/flags, and production-like workloads.
- Maintain correctness and guardrails across all trials.

## 7. Avoiding False "Zero Allocation" Caused by JIT

Code containing `new` whose result is unused:

~~~java
static void misleading(int count) {
    for (int i = 0; i < count; i++) {
        new Object();
    }
}
~~~

This is an **intentionally flawed example**: HotSpot JIT can remove the entire object-creation loop because it has no observable effect, making a benchmark report nearly 0 B/op. You cannot infer that real production code creating objects also incurs zero allocation.

In the demo, the checksum is returned and stored in `volatile observed`, reducing dead-code elimination risk. Still, use a solid harness and remember the JIT can scalar-replace temporary objects. **Do not disable all JVM optimizations in benchmarks just to force "source-matching" byte counts** if production runs with those optimizations enabled.

### 7.1. Overly Trivial Inputs Mask Boxing

`Long.valueOf` caches commonly used small integers, so if the baseline only adds values within that cache, fewer new `Long` wrappers may be allocated than expected. The example deliberately produces `(1024 + i)*31 + i%13` above the cache range. Nevertheless, production data distributions may differ; test common value ranges as well to decide whether changing representations pays off.

## 8. JFR Allocation Events: Finding Hotspots, Not Counting Every Object

Typical Java 11 JFR events:

- `jdk.ObjectAllocationInNewTLAB` — records allocations tied to acquiring a new Thread Local Allocation Buffer. May include class/stack for analysis.
- `jdk.ObjectAllocationOutsideTLAB` — records allocation paths outside TLAB.
- `jdk.GarbageCollection` and JFR GC events — reveal collection activity, though not allocation sources directly.

**Very important:** These two JFR allocation events **are not emitted for every single object**; they correspond to specific allocation paths and sampling/slow paths. **Observed event count ≠ objects created.** Nor should you sum `allocationSize` or `tlabSize` as an exact count of all allocated bytes.

`tlabSize` is the size of the TLAB buffer region, not the object's size. Some newer JDKs support `jdk.ObjectAllocationSample`; **do not assume that event exists on Java 11**.

| Tool | Use For |
| --- | --- |
| `ThreadMXBean.getThreadAllocatedBytes` | Reasonably accurate per-thread B/item when supported. |
| JFR allocation events | Class/stack allocation hotspots, locating where to optimize. |
| JFR GC events | GC counts/pauses/collector context. |
| Heap dump / dominator tree | Retained heap/GC roots/leaks, not total ephemeral allocations. |
| JMH `-prof gc` | `gc.alloc.rate.norm` under JMH harness conditions. |
| Load test with telemetry | Throughput, p95/p99, errors, CPU/RSS/GC in the real system. |

## 9. Second Java 11 Program: JFR Allocation Probe

**File `AllocationJfrProbe.java`.** Example enabling two Java 11 event types, running an allocation-heavy workload, dumping a temporary `.jfr` file, and reading it back to count **observed events** without asserting that is the object count. Requires no dependencies outside the JDK.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class AllocationJfrProbe {
    private static volatile long sink;
    private AllocationJfrProbe() {}

    static long workload(int n) {
        List<Long> values = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            values.add((1024L + i) * 31L + i % 13);
        }
        long sum = 0;
        for (Long v : values) {
            sum += v;
        }
        return sum;
    }

    public static void main(String[] args) throws Exception {
        final String inTlab = "jdk.ObjectAllocationInNewTLAB";
        final String outsideTlab = "jdk.ObjectAllocationOutsideTLAB";
        boolean in = FlightRecorder.getFlightRecorder().getEventTypes()
            .stream().anyMatch(t -> inTlab.equals(t.getName()));
        boolean out = FlightRecorder.getFlightRecorder().getEventTypes()
            .stream().anyMatch(t -> outsideTlab.equals(t.getName()));
        if (!in || !out) {
            System.out.println("allocation.event.types.available=false");
            return;
        }

        Path file = Files.createTempFile("jfr-alloc-probe-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(inTlab).withStackTrace();
                recording.enable(outsideTlab).withStackTrace();
                recording.start();
                long check = 0;
                for (int k = 0; k < 12; k++) {
                    check ^= workload(100_000);
                }
                sink = check;
                recording.stop();
                recording.dump(file);
            }
            int events = 0;
            int inCount = 0;
            int outsideCount = 0;
            for (RecordedEvent e : RecordingFile.readAllEvents(file)) {
                String name = e.getEventType().getName();
                if (inTlab.equals(name)) {
                    inCount++;
                    events++;
                } else if (outsideTlab.equals(name)) {
                    outsideCount++;
                    events++;
                }
            }
            System.out.println("allocation.event.types.available=true");
            System.out.println("jfr.recording.readable=true");
            System.out.println("jdk.allocation.events.observed=" + events);
            System.out.println("jdk.in.new.tlab.events=" + inCount);
            System.out.println("jdk.outside.tlab.events=" + outsideCount);
            System.out.println("jfr.event.count.is.exact.allocations=false");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Commands:

~~~bash
javac --release 11 -encoding UTF-8 AllocationJfrProbe.java
java AllocationJfrProbe
~~~

**Actual stdout observed during a test run on JDK 24:**

~~~text
allocation.event.types.available=true
jfr.recording.readable=true
jdk.allocation.events.observed=21
jdk.in.new.tlab.events=17
jdk.outside.tlab.events=4
jfr.event.count.is.exact.allocations=false
~~~

**21, 17, and 4 are dynamic numbers depending on JVM, heap, TLAB, JIT, and recording settings**, not fixed expected values. The program only verifies the file is readable and counts sample events. If the runtime lacks both event types, it prints `allocation.event.types.available=false`. The program actually compiled with `--release 11` and ran successfully on JDK 24 during testing.

### 9.1. Inspecting a JFR File

If keeping a file (instead of deleting immediately as in the demo), you can run:

~~~bash
jfr summary alloc-before.jfr
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB alloc-before.jfr
~~~

These are **illustrative commands** requiring an existing file. Use JDK Mission Control to group events by class and stack trace. Be mindful of recording duration, filters/sampling, overhead, and never expose production files containing stack/class names or internal data.

## 10. JMH: Microbenchmark Experiments with Forks and Warm-Up

The `ThreadMXBean` pilot is great for learning how to measure B/item, yet production-impacting performance decisions require **JMH** (Java Microbenchmark Harness) or an equivalent harness. JMH handles JVM forks, warm-up, benchmark modes, result consumption, report formats, and profilers such as `-prof gc`.

**Illustrative benchmark class example** for a JMH project with `jmh-core` and the annotation processor configured; does not compile with JDK 11 alone because it requires external JMH libraries:

~~~java
package bench;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 7)
@Fork(3)
public class BatchAllocationJmh {
    @Param({"1000", "10000"})
    public int items;

    @Benchmark
    public long boxedBatch() {
        List<Long> list = new ArrayList<>(items);
        for (int i = 0; i < items; i++) {
            list.add((1024L + i) * 31L + i % 13);
        }
        long sum = 0;
        for (Long x : list) {
            sum += x;
        }
        return sum;
    }

    @Benchmark
    public long primitiveBatch() {
        long[] values = new long[items];
        for (int i = 0; i < items; i++) {
            values[i] = (1024L + i) * 31L + i % 13;
        }
        long sum = 0;
        for (long x : values) {
            sum += x;
        }
        return sum;
    }
}
~~~

Use an official JMH archetype/build template (e.g., coordinates `org.openjdk.jmh:jmh-core`, JMH 1.37 if choosing a version verified compatible), configure dependencies/annotation processor, and package `benchmarks.jar`. Once packaged:

~~~bash
java -jar target/benchmarks.jar BatchAllocationJmh \
  -f 3 -wi 5 -i 7 -prof gc -rf json -rff results.json
~~~

**The JMH command is illustrative** and runs only in a properly configured project. `BatchAllocationJmh` was not executed separately during this QA pass; **the two standalone Java 11 programs in Sections 6 and 9 were actually executed**.

### 10.1. B/batch Differs from B/item in JMH

In the code above, each `@Benchmark` invocation processes `items` elements. JMH can report:
- Throughput in **batch/s** when benchmark mode is Throughput.
- `gc.alloc.rate.norm` is typically **B/invocation**, i.e., **B/batch**, not automatically B/item.

Therefore:

~~~text
B/item  = gc.alloc.rate.norm / items
items/s = batches/s × items
~~~

State the denominator explicitly; never report `gc.alloc.rate.norm=280000 B/op` as if it were `280000 B/item`. When multiple `@Param` sizes exist, normalize each size separately.

### 10.2. Why Not Use Pilot ns/item as the Final KPI?

`AllocationExperiment` runs in a single JVM and uses `System.nanoTime` inside a batch-measuring method. It lacks multiple process forks and can suffer from clock drift, JIT variance, and noisy neighbors. `boxed.ns.per.item.median=6.3` and `primitive.ns.per.item.median=3.1` in a single run are not proof that a production service is "twice as fast."

Use **JMH for microbenchmarks**, then **integrated load tests** on real endpoints with appropriate concurrency, database, network, and GC; balance throughput, p99, and error rates. Never turn JMH numbers into performance claims without verifying under real workloads.

## 11. Allocation Formulas and Interpretation

\[
\mathrm{B/item} = \frac{\mathrm{allocatedBytes}_{after}-\mathrm{allocatedBytes}_{before}}{N}
\]

\[
\mathrm{reduction}(\%) = 100\times \frac{\mathrm{B/item}_{base}-\mathrm{B/item}_{candidate}}{\mathrm{B/item}_{base}}
\]

\[
\mathrm{allocationRate}(\mathrm{B/s}) = \mathrm{B/item}\times\mathrm{items/s}
\]

In one demo run:

~~~text
Baseline:          28.0 B/item
Candidate:          8.0 B/item
Absolute saving:   20.0 B/item
Reduction:          (28 - 8) / 28 × 100 = 71.4%
~~~

This represents a **71.4% reduction in allocated heap bytes per item in the measured environment**, not "71.4% less RAM," "71.4% shorter GC pauses," or "71.4% faster." If using percentage change instead of reduction, `(candidate - baseline) / baseline` is **-71.4%**; state both sign and metric clearly.

**Strictly conditional extrapolation example:** if the system genuinely processes 200,000 items/s along the same code path, saving 20 B/item is ~4,000,000 B/s (~4 MB/s decimal, 3.81 MiB/s binary). Production may differ from the pilot due to concurrency, JIT, load, caching, and consumers.

## 12. Designing a Reproducible A/B Test

**Before modifying code:**
1. Pick the unit of measurement (request, item, transaction) and define business scope.
2. Record the baseline commit SHA, JDK vendor/version, build flags, JVM flags, OS/container/CPU/heap.
3. Capture the workload distribution (input sizes, success/error mix, concurrency, request rate) with PII anonymized.
4. Use JFR/allocation profiling to locate costly classes/stacks rather than guessing by intuition.
5. Pre-register the hypothesis, primary metric, and guardrails before measuring.

**When modifying code:**
1. Change only one primary factor to isolate its impact.
2. Preserve business logic, input/output contracts, and error handling.
3. Add unit/property/integration tests for edge cases.
4. Avoid changing JDK, GC, logging, serializer, and concurrency simultaneously unless required.

**When measuring:**
1. Warm up both variants.
2. Run multiple independent JVM forks; alternate A/B order or use seeded randomization.
3. Save raw measurements per fork/sample; calculate medians, dispersion, and appropriate confidence intervals.
4. Test across multiple batch sizes and workloads under identical resource quotas.
5. Cross-check JFR hotspots, GC, RSS/retention, throughput, and latency guardrails.

**When concluding:**
1. Accept the optimization only if correctness holds and guardrails pass.
2. If results are unclear or contradict the hypothesis, report "inconclusive" or "regressed"—never massage data to look better.
3. Roll out via monitored canary and roll back if p99, errors, or heap degrade.

### 12.1. On Sample Size and Confidence Intervals

9 samples within a single JVM describe only **within-process variation**. To estimate true uncertainty, you need independent forks/trials and must avoid assuming items in the same batch are independent observations. You can bootstrap across **forks** or use a hierarchical model; sufficient fork count depends on variance, target effect size, and your team's power analysis. Report effect size (e.g., -20 B/item) alongside a confidence interval when data supports it, rather than just a p-value or "improved" from a single run.

## 13. Guardrails: Fewer Allocations Are Not Always Better

| Strategy | Potential Benefit | Risks to Check |
| --- | --- | --- |
| Primitive array instead of wrappers | Reduces boxing/refs. | API/null semantics, fixed size, copy cost. |
| Reusing local `StringBuilder` | Reduces builder allocations in loops. | Do not share across threads; `toString` still allocates a `String`. |
| `ThreadLocal` buffer | Avoids repeated buffer allocations. | Long-lived retained heap per thread pool, cleanup needed. |
| Shared object pool | Limits new allocations. | Lock contention, stale state, data leaks/races. |
| Caching parsed values | Reduces parsing CPU/allocations. | Memory retention, eviction, stale cache. |
| Larger batches | Reduces per-item fixed overhead. | Peak memory, waiting latency, backpressure. |
| Off-heap/direct buffer | Can reduce heap pressure. | Native memory/RSS grows, complex lifecycle. |

**Do not choose object pooling by default**: modern HotSpot allocates short-lived objects very cheaply; caches/pools can make systems slower or consume more RAM. Each strategy is a new hypothesis requiring its own experiment.

A change that allocates fewer bytes yet worsens p99, leaks data across tenants, introduces races, or alters business output **cannot be considered a success**.

## 14. Checking GC/Heap with Current Java 11 Tools

Use Java 11 **Unified JVM Logging** (instead of legacy GC logging flags), for example:

~~~bash
java -Xms512m -Xmx512m -Xlog:gc*:file=gc.log:time,uptime,level,tags AllocationExperiment
~~~

This command is illustrative; `512m` is not a universal standard for every workload. Keep flags/collector/heap identical between A and B; GC logging incurs overhead so enable it identically in both branches.

Combine these observations:
- GC count, pause time, and frequency via JFR/GC logs.
- Heap used after/between GC cycles.
- RSS and native memory, especially when switching to direct buffers or pooling.
- CPU load/throttling, throughput, and tail latency.
- Allocation per item via MXBean/JMH (with the right denominator).
- Correctness and error rate.

**Do not call `System.gc()` to "clean" the heap between measured operations** unless the experiment specifically studies GC behavior. Forcing GC in the hot path creates artificial workload and skews latency.

## 15. Multi-Threading: One Counter Does Not Cover the Whole Request

If a request submits tasks to an `ExecutorService` and worker threads perform the allocations, reading a counter on the HTTP thread measures only that thread's work. For multi-threaded requests, total allocation can span multiple threads sharing worker pools with other requests. Never blindly sum all thread counters and attribute the total to one request.

Appropriate approaches depending on need:
- Single-thread method-level benchmarks to compare variants cleanly within a clear scope.
- JVM-wide/JFR profiling to pinpoint hotspots under multi-threaded workloads.
- Designed request-level instrumentation or tracing/attribution, not picking a random thread ID.
- Measuring system-level allocation rate at matched QPS and input mix, comparing GC/heap/CPU/latency.
- When unrelated workloads exist, isolate the benchmark environment or use paired trials.

**Java 11 has no virtual threads.** Do not introduce virtual-thread/JDK 21+ APIs into Java 11 examples. On modern JVMs with virtual threads, verify counter semantics against the target runtime's documentation; thread ID attribution cannot be assumed identical to platform threads.

## 16. Heap Profiling and Memory Leaks Are Different Problems

If the bug is "heap grows without dropping across many GC cycles," investigate **retention/GC roots**, not only per-request allocated bytes. Conversely, if the service experiences frequent GC while the live set stays flat, reducing temporary objects can help.

| Symptom | Investigation Hint |
| --- | --- |
| Very high B/item, stable live heap | Allocation hotspot/object churn. |
| Stable B/item, old generation climbs steadily | Retention/leak/caches. |
| High GC pauses despite low allocation | GC configuration, heap fragmentation, live set, collector. |
| RSS grows while Java heap stays flat | Native/direct memory, threads, metaspace, JIT. |
| Allocation drops yet GC does not change | Reduced cost without crossing GC threshold, or another workload dominates. |
| Allocation drops yet p99 rises | CPU/cache misses/locks or batch/pooling trade-offs. |

Do not treat every memory symptom as "we need fewer `new`s." Determine whether the problem is throughput, latency, memory footprint, or a leak before acting.

## 17. Sample Experiment Report Table

| Metric | Baseline | Candidate | Notes |
| --- | ---: | ---: | --- |
| Business checksum | PASS | PASS | Identical calculation logic for test input. |
| Allocated B/item, median | **28.0** | **8.0** | Reduced by 20.0 B/item, **71.4%** on test JDK. |
| B/item range across forks | Not measured | Not measured | Independent CI cannot be estimated yet. |
| Pilot ns/item | 6.3 | 3.1 | Short, noisy measurement; not a throughput conclusion. |
| JMH GC profiler | Not run | Not run | Needs multi-fork execution. |
| p95/p99 endpoint latency | Not measured | Not measured | Mandatory guardrail before production rollout. |
| GC pause/count | Not compared | Not compared | Needs under-load evidence. |
| Retained heap / RSS | Not compared | Not compared | Must ensure allocation was not traded for retention. |
| JFR allocation events | 21 events observed in separate probe | Not measured | Event count is not object count. |
| Deployment JVM 11 | Not run directly | Not run directly | Source target 11 does not replace runtime testing. |

**Assessment at this stage:** The local experiment provides **evidence of reduced B/item** and functional equivalence on a single-threaded workload. **There is not yet enough evidence** to claim production latency/throughput/GC improved or to approve rollout. This illustrates how to write conclusions that clearly separate **observed** from **unverified** claims.

## 18. Common Pitfalls and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting `new` statements | Ignores JIT/size/escape analysis. | Measure heap allocated bytes. |
| Using `freeMemory` snapshots as total allocation | Distorted by GC and retention. | `ThreadMXBean`/JMH profiler. |
| Seeing 21 JFR events and claiming 21 objects created | JFR events do not log every allocation. | Understand TLAB/slow-path semantics. |
| Measuring baseline without running candidate under identical conditions | No valid control. | Fix workload/JVM/flags. |
| Single sample with no warm-up | JIT not stabilized. | Warm up and run multiple samples/forks. |
| Always running A before B | Order bias. | Alternate order and randomize. |
| Discarding output | JIT eliminates the work. | Checksum/`Blackhole` and correctness checks. |
| Skipping validation to go faster | Broken business behavior. | Unit/integration equivalence tests. |
| Confusing B/batch with B/item | Wrong denominator. | State units clearly and divide by item count. |
| Reading only current thread for async code | Misses worker allocations. | Attribute within the proper scope. |
| Ignoring `-1`/unsupported | Reports 0 or corrupt values. | Fail/NA and check support conditions. |
| Asserting exact ns/op | Flaky tests. | Use distributions, JMH, and CI tolerances. |
| B/op drops yet p99 increases | Worse user experience. | System-level guardrails. |
| Cache/pool without eviction | Retention/memory leak. | Track live heap/RSS and enforce policies. |
| Forgetting JVM 11 vs JDK 24 differences | Non-portable measurements. | Record version and run on target JVM. |
| Using deprecated JFR/GC flags | Legacy/outdated guidance. | JDK 11 JFR + `-Xlog:gc*`. |
| Not saving raw data/commits | Unreproducible results. | Archive artifacts + commands + environment. |

## 19. Exercises with Suggested Answers

1. **Distinction:** Heap used dropped by 10 MB after GC; does that prove allocated bytes decreased by 10 MB? **No**, that is a post-collection snapshot.
2. **Formula:** Baseline 5,600,000 bytes, candidate 1,600,000 bytes for 200,000 items. **Answer:** 28 vs 8 B/item, reduction of 20 B/item = 71.4%.
3. **Allocation rate:** Saving 20 B/item at 300,000 items/s saves 6,000,000 B/s (~6 MB/s), given an equivalent workload.
4. **Correctness:** Add assertions `boxedBatch(0)==primitiveBatch(0)`, `boxedBatch(1)==primitiveBatch(1)`, `boxedBatch(1000)==primitiveBatch(1000)`.
5. **JIT:** Why might a benchmark running `new Object()` and discarding the result report nearly 0 B/op? Because the optimizer can eliminate unobservable allocations.
6. **Boxing cache:** If `List<Long>` only stores values 0..100, will allocation results change compared to the demo? Likely, due to caching and JIT optimizations.
7. **JFR:** Run `AllocationJfrProbe.java`; why do 12×100,000 values not produce 1,200,000 JFR events? Because TLAB events do not represent every individual object.
8. **GC:** Use `-Xlog:gc*` to compare GC before/after. Why did B/item drop 71% without GC pauses necessarily dropping by the same ratio?
9. **JMH:** Run `BatchAllocationJmh` with `-prof gc`; convert `gc.alloc.rate.norm` into B/item when `items=1000` and `10000`.
10. **Threads:** A request dispatches work to an executor. Why is `getThreadAllocatedBytes` on the main thread insufficient for request-level allocation?
11. **Pooling:** An object pool lowers allocations while retained heap/RSS climbs. Propose a trade-off analysis and eviction policy.
12. **Decision:** B/item drops 35% yet p99 rises 20% against a +5% gate. **Answer:** Reject rollout under the pre-registered gate.
13. **Report:** Design a table recording JDK/commit/flags/raw runs/CI/GC/p99/correctness rather than just percentage reduction.
14. **Reproduction:** Run the code with `WARMUPS=0` and `WARMUPS=6`, compare raw samples, and explain cold JIT effects.
15. **Scope:** If a batch includes network serialization, should you measure only the array transform and label it B/request? **No**, label it only as B/item for the transform stage.

## 20. Checklist Before Declaring an Optimization Successful

- [ ] Clearly defined **business unit** and primary metric B/item or B/request.
- [ ] Baseline and candidate isolate one primary independent change.
- [ ] Identical data distribution, heap/GC flags, JVM version, and environment.
- [ ] New code preserves correctness, error handling, null/API/concurrency semantics.
- [ ] Counter supported and enabled; unsupported never converted to 0.
- [ ] Warm-up, multiple samples, alternating order, and multiple independent forks for production decisions.
- [ ] Not measuring dead code eliminated by JIT; outputs are consumed.
- [ ] Record exact byte deltas/denominators and effect size, distinguishing reduction vs percentage change.
- [ ] Never confuse allocation with live heap, GC count, or JFR event count.
- [ ] Use JFR for hotspots and GC context without forcing event counts into exact object counts.
- [ ] Use JMH and load tests when arguing throughput/p95/p99 gains.
- [ ] Verified CPU, RSS, retained heap, GC, error rate, and concurrency.
- [ ] No deprecated Java APIs/flags or non-Java 11 features used in Java 11 examples.
- [ ] Raw data, commit SHA, JDK vendor/version, and run commands saved for reproducibility.
- [ ] If production runs JVM 11, run CI tests on an **actual JDK 11 runtime**.
- [ ] Acceptance gate, canary/rollback plan, and conclusions separating observed from unverified claims are in place.

## 21. References

- [Java SE 11 — com.sun.management.ThreadMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): measuring per-thread allocated bytes, checking capability, estimation, and `-1` return value.
- [Java SE 11 — ManagementFactory](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/ManagementFactory.html): accessing platform MXBeans.
- [Java SE 11 — MemoryMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html): live heap/usage snapshots vs allocated bytes.
- [Java SE 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): GC collection counts/times.
- [Java SE 11 — JFR API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/module-summary.html): `FlightRecorder`, `Recording`, events, and consumer APIs.
- [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading `.jfr` files.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR as a standard JDK component.
- [OpenJDK JMH](https://github.com/openjdk/jmh): benchmark harness, warm-up, forks, result consumption, and profilers.
- [JMH Maven artifact](https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-core): corresponding dependency; verify version before upgrading.
- [Java SE 11 — JVM options and Unified Logging](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-Xlog:gc*` and runtime options.

**Conclusion:** In the Java 11-targeted sample experiment run on the test JDK, switching `List<Long>` to `long[]` reduced observed heap allocation from **28.0 to 8.0 B/item**, a **71.4% reduction** for the same checksum. That is only **micro-allocation** evidence in a controlled environment, not a guarantee of production throughput/p99 gains. To confirm real improvement, preserve baseline/candidate controls, warm-up/forks, proper denominators, and correctness, while cross-checking JFR hotspots, GC, retained heap, latency, and guardrails.
