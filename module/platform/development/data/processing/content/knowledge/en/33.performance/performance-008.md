# Monitoring Object Allocation and Garbage Collection Activity

> **Chapter: Performance — `DATA_PROCESSING` module.** A normalization, filtering, transformation, grouping, joining, and aggregation pipeline can generate millions of temporary objects when running over Java Collections and the Stream API. Monitoring **object allocation** and **garbage collection (GC)** separates real processing cost from memory-management cost. This lesson applies to batch, streaming, and distributed execution while tying into state, time windows, backpressure, errors, and output correctness.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **allocation rate**, **live** object volume, heap utilization, GC pressure, and off-heap memory.
2. Read core signals from **GC logs**, Java Flight Recorder (**JFR**), `jcmd`, `jstat`, and JVM monitoring metrics.
3. Locate heavy object-creation sites across `map`/`filter`/`group`/`join` pipelines without jumping to conclusions from one metric.
4. Design measurements with baselines, representative loads, warm-up, comparison criteria, and correctness re-verification.
5. Choose meaningful optimizations while assessing impacts on throughput, latency, state, and long-lived object retention risk.

## 2. Allocation does not equal a memory leak

When a program creates objects, the JVM normally allocates them on the **Java heap**. In many HotSpot configurations, small objects allocate very quickly via thread-local allocation buffers (*TLABs*). Once objects become unreachable, GC can reclaim their space. Seeing frequent `new` calls is therefore **not enough** to conclude poor performance.

```mermaid
flowchart LR
    IN[Input event / record] --> T[Transform in JVM]
    T --> TMP[Temporary objects: DTO, String, List]
    T --> ST[Retained state: Map, window, join]
    TMP -->|Unreachable| GC[GC reclaims heap]
    ST -->|Expired / evicted| GC
    T --> OUT[Sink / output batch]
```

Distinguish these concepts:

| Concept | Meaning | Notes when reading metrics |
| --- | --- | --- |
| **Allocation rate** | Bytes allocated per unit of time, e.g., MB/s | Rising alongside events/s can be normal; normalize to bytes/event as well |
| **Allocation per operation** | Bytes allocated for a well-defined operation/batch | Useful for comparing identical tasks under identical configurations |
| **Heap used** | Heap capacity occupied at measurement time | Sawtooths across GC cycles; a single sample easily misleads |
| **Live set** | Objects still referenced after an appropriate collection | Inspect trend under steady load; not identical to all objects sitting in heap |
| **GC pause** | Time application threads stop for a GC/safepoint phase | Impacts tail latency; collector type and phase dictate pause length |
| **GC activity/overhead** | Frequency, duration, and CPU resources spent on GC | Concurrent collectors can burn significant CPU while keeping pauses short |
| **RSS/native memory** | Process memory outside the Java heap also billed by the OS | Includes direct buffers, thread stacks, metaspace, native/JIT, and more |

For example, a pipeline processing short-lived records can exhibit a **high allocation rate yet a flat live set**: GC collects short-lived garbage routinely. Conversely, an unbounded cache or `customerId` state map can show a **modest allocation rate while live heap climbs continuously**. These two scenarios demand completely different fixes.

### 2.1. Common allocation sources in DATA_PROCESSING

| Stage | Common allocation sources | What else to check |
| --- | --- | --- |
| Read, decode | `String`, DTOs, parser nodes, byte arrays, wrappers | Per-record vs. batched parsing; whether buffers are retained |
| Normalize | New strings from `strip()`, `toUpperCase()`, split, regex, `BigDecimal` | Whether the same keys are normalized repeatedly |
| `map` / `filter` | Intermediate DTOs, `Optional`, boxing/unboxing, lambda captures | JIT may eliminate some allocations; measure to verify |
| `groupingBy` / `collect` | `HashMap`, entries, accumulators, boxed numbers | Key cardinality, group count, state size |
| Join | Lookup tables, joined records, pending buffers for the other side | Many-to-many fan-out, key skew, and retention |
| Window | Bucket/window state, timers, indexes, late-event buffers | TTL, watermarks, open window count |
| Parallel processing | Tasks, queue nodes, `CompletableFuture`, intermediate results | Backpressure and concurrency caps |
| Sink | Batches, serializers, buffer copies, request payloads | Batch size and queue residency time |

**Note:** the `Stream API` does not automatically run slow or allocate objects at every step. HotSpot can inline and apply *escape analysis/scalar replacement*; effectiveness depends on JDK, data types, hotness, and workload. Rewriting `stream()` into a loop merely out of a hunch that it "allocates less" lacks evidence.

## 3. Metrics to inspect side by side

### 3.1. Measure at both JVM and pipeline levels

Track at minimum:

| Category | Metrics | Question to answer |
| --- | --- | --- |
| **Business load** | records/s, input bytes/s, batch size, key/window counts | Is work volume equivalent between two runs? |
| **Allocation** | allocated bytes/s, B/record or B/batch; top allocation sites | How much temporary data does each record create, and where in code? |
| **Heap** | heap used before/after GC, young/old occupancy, live-set trend | Does memory return to a stable baseline across cycles? |
| **GC** | GC count, pause duration (p50/p95/p99/max), GC CPU/time | Are tail latency and CPU linked to GC? |
| **Application** | throughput, p95/p99 latency, CPU, errors/timeouts | Did changing memory behavior actually improve SLOs? |
| **Streaming** | event lag, queue depth, checkpoint duration, backpressure | Is GC causing the pipeline to fall behind the source? |
| **Machine resources** | RSS, container memory, CPU quota, swap, OOM kills | Is heap only one slice of total process memory? |

Per-record allocation can be estimated as:

\[
\text{B/record}=\frac{\text{bytes allocated during interval}}{\text{records successfully processed during interval}}
\]

If a workload includes rejected or replayed records, specify whether the denominator is **read records**, **valid records**, or **output records**. Comparing B/record across runs with different error rates easily misleads. Also watch **B/s**, because cutting per-record allocation while doubling record throughput can still raise total allocation rate.

### 3.2. Look at the memory waveform, not instantaneous values

In generational GC, heap usage typically climbs during allocation, drops after young collections, and drops further once older objects become unreachable. However, generation names, phases, and chart shapes differ across G1, Parallel GC, ZGC, and Shenandoah as well as JDK releases. Never apply one G1 threshold or pattern to every collector.

Preliminary diagnostic signals:

- **High allocated bytes/s, flat post-GC heap:** heavy temporary allocation; tuning may trim GC CPU, yet verify real application gains.
- **Post-GC heap rising across cycles under steady load:** either legitimate growing state/cache or unintended retention; check against time and input data.
- **High old occupancy with long pauses:** inspect collector choice, heap sizing, promotion rate, live-set size, and state retention; do not blindly enlarge heap.
- **Flat heap yet rising RSS:** investigate direct/off-heap buffers, thread stacks, metaspace, and native allocations; GC logs will not explain this.
- **p99 latency spikes aligned with GC pauses:** temporal correlation; verify with request traces/safepoints to confirm causation.
- **Short GC pauses yet high CPU and falling throughput:** concurrent GC threads may be competing with application workers for CPU.

## 4. Preparing reproducible measurements

Follow this order:

1. **Fix the goal:** e.g., lower B/record and p99 pauses at a target input rate without breaking aggregation, join, or ordering rules.
2. **Fix the conditions:** JDK/vendor/version, GC collector, `-Xms`/`-Xmx`, CPU count, container limits, concurrency, batch size, state and sink configs.
3. **Choose a representative dataset:** record sizes, valid/invalid ratios, key cardinality, skew, short/long strings, late events, join hit rate, update/delete ratio.
4. **Warm up:** let JIT compile hot paths and reach steady state; exclude warm-up metrics from main measurements.
5. **Collect metrics simultaneously:** GC logs, JFR/metrics, event throughput and latency, backpressure levels, and state size; align timestamps.
6. **Repeat runs:** measure variance; avoid concluding from one run or one extreme outlier.
7. **Change one group of factors at a time:** e.g., drop an intermediate DTO; keep workload/config identical, re-measure, and verify outputs.

In batch environments, lock inputs via manifest/checksum and track peak heap alongside end-to-end duration. In streaming, run load long enough to observe window/state growth and eviction, not just the first few seconds after restart. In distributed jobs, gather metrics **per worker/partition** because one *hot key* worker can bottleneck while cluster averages look healthy.

## 5. Enabling and reading GC logs on Java 17+

**Unified Logging** (since JDK 9) records timestamped GC details. Example startup command for a demo app (substitute real JAR name and heap settings):

```bash
java -Xms512m -Xmx512m \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar data-processing.jar
```

This enables GC and safepoint tags at default logging levels, rotating logs to files. `gc.log` must reside in a writable directory. On Windows, put all `java` arguments on **one line** instead of using Unix `\` line continuations. Validate GC logging flags on your exact JDK; bumping levels to `debug/trace` can generate huge logs and noticeable overhead.

Fields to extract from logs:

| Field | How to interpret |
| --- | --- |
| `uptime`/timestamp and GC ID | Correlate GC events with request latency, backlog, or timeouts |
| Cause and GC type | Allocation failure, young, mixed, full, or collector-specific labels |
| Pre-GC → post-GC heap / total capacity | How many bytes were reclaimed; how much live data remains |
| Pause duration | Track tail pauses and application stop windows |
| GC phases / concurrent cycles | Gauge collector work and resource consumption |
| Safepoint time | Separate full app stop time from specific GC phases |

Example **hypothetical numbers** under comparable load:

| Run | Allocation/record | GC pause p99 | Throughput | Initial interpretation |
| --- | ---: | ---: | ---: | --- |
| A — before change | 900 B | 25 ms | 20,000 records/s | Inspect top allocation sites |
| B — after change | 520 B | 14 ms | 21,000 records/s | Positive signal; still verify output and soak stability |

This is a **presentation example**, not an empirical benchmark or fixed target. Never judge by GC count alone: many brief young collections can hurt far less than one long pause. GC counts and types are also non-comparable across different collectors.

## 6. Using Java Flight Recorder to locate allocation sites

**Java Flight Recorder (JFR)** captures JVM performance events and traces stack frames and object types causing allocations. On JDKs supporting JFR, start a timed recording against a running process:

```bash
# List JVMs and grab the target PID.
jcmd -l

# Inspect state before recording (commands typically require same OS user/permissions as JVM).
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info

# Record for 120 seconds with the profile configuration.
jcmd <pid> JFR.start name=dp_alloc settings=profile duration=120s filename=dp_alloc.jfr

# Check active recordings.
jcmd <pid> JFR.check

# Once finished, inspect the file with the JDK's JFR CLI.
jfr print --events jdk.GarbageCollection,jdk.ObjectAllocationSample dp_alloc.jfr
```

Output filenames are illustrative; write to a filesystem with adequate space and permissions. Files may finalize fully only when the recording stops; to grab an earlier snapshot while running, run `jcmd <pid> JFR.dump name=dp_alloc filename=...`. Inspect `.jfr` files visually in **JDK Mission Control (JMC)** if available.

### 6.1. Pinpointing allocation hotspots

In JFR/JMC, focus on:

1. **Top allocated classes**: types dominating samples, such as `String`, `byte[]`, `HashMap$Node`, DTOs, or intermediate arrays.
2. **Allocation stack traces**: which method allocates and which callers drive it; prioritize hot per-record paths.
3. **Thread and timing**: do allocations spike during parsing, joining, serialization, checkpoints, or sink flushes?
4. **GC events**: do pauses, heap usage, and collector pressure align with the same load window?
5. **Business-critical hot paths**: are high allocations on core processing paths or merely startup/logging?

Depending on JDK/config, JFR emits events like `jdk.ObjectAllocationSample`, `jdk.ObjectAllocationInNewTLAB`, and `jdk.ObjectAllocationOutsideTLAB`. **Sampled events are not exact counters of every `new`**; never sum sample counts as an exact total. Enabling finer stack/allocation sampling increases recording overhead. Use JFR to **locate** hotspots, then quantify exact B/op with dedicated measurement tools.

### 6.2. Quick inspection commands and their limits

```bash
# Observe heap region utilization and GC counters every 1 second, 10 times.
jstat -gcutil <pid> 1000 10

# Capture class-level instance histogram on heap (can pause/impact the app).
jcmd <pid> GC.class_histogram
```

`jstat -gcutil` reports region occupancy percentages and collector counters; exact columns vary by JDK version. It **does not show allocation stack traces**. `GC.class_histogram` shows live/reachable instance counts and bytes at a moment in time, without telling you where they were allocated or how long they live. Histograms and heap dumps can noticeably impact running applications; trigger them in controlled windows, especially on large heaps.

To analyze reference chains keeping objects alive, capture a **heap dump** and inspect reference paths/dominator trees. Heap dumps can be huge, contain sensitive customer data, and freeze the process. In stateful pipelines, use appropriate environments and verify whether retained memory is necessary state or accidental retention.

## 7. Reading JVM metrics via monitoring APIs

To feed dashboards, pull metrics via `MemoryMXBean`, `MemoryPoolMXBean`, `GarbageCollectorMXBean`, JMX, or compatible exporters. To measure **bytes allocated by a single thread** on HotSpot VMs supporting the extension, use `com.sun.management.ThreadMXBean`:

```java
import java.lang.management.ManagementFactory;

public final class ThreadAllocationProbe {
    private ThreadAllocationProbe() {}

    public static long allocatedBytesOnCurrentThread(Runnable operation) {
        java.lang.management.ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();
        if (!(bean instanceof com.sun.management.ThreadMXBean hotSpotBean)
                || !hotSpotBean.isThreadAllocatedMemorySupported()) {
            throw new UnsupportedOperationException("Thread allocation metric unavailable");
        }
        if (!hotSpotBean.isThreadAllocatedMemoryEnabled()) {
            hotSpotBean.setThreadAllocatedMemoryEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long before = hotSpotBean.getThreadAllocatedBytes(threadId);
        if (before < 0) throw new IllegalStateException("No allocation counter");
        operation.run();
        long after = hotSpotBean.getThreadAllocatedBytes(threadId);
        if (after < before) throw new IllegalStateException("Invalid counter");
        return after - before;
    }
}
```

This is a **diagnostic helper**, not a rigorous benchmark harness: observing itself can allocate, and enabling tracking has JVM-wide side effects. It counts only bytes allocated on the **current thread**, excluding worker threads and native allocations. Outputs vary with JIT, warm-up, branches, GC, and workload layout; repeat runs and rely on JMH/JFR for optimization decisions.

In production, store metrics as time series alongside `records/s` at matching timestamps. A single `heap used` or `GC count` chart cannot explain throughput drops. Verify that your exporter supports your exact collector/JDK and keeps consistent labels across versions.

## 8. Example: cutting intermediate objects in an aggregation pipeline

Given decoded order data, normalize `customerId`, keep only `paid` orders, and sum `amountCents` per customer. Assume `customerId` is non-null, input amounts do not overflow `long`, and transformations have no external side effects.

### 8.1. Two comparable implementations

```java
package example.processing;

import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

public final class OrderTotals {
    private OrderTotals() {}

    public record Order(String customerId, long amountCents, boolean paid) {}

    static String canonicalId(String raw) {
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    // Approach A: expresses pipeline with Stream API and intermediate DTOs.
    public static Map<String, Long> streamTotals(List<Order> input) {
        return input.stream()
                .map(order -> new Order(canonicalId(order.customerId()),
                        order.amountCents(), order.paid()))
                .filter(Order::paid)
                .collect(Collectors.toMap(
                        Order::customerId,
                        Order::amountCents,
                        Math::addExact));
    }

    private static final class MutableTotal {
        long cents;
    }

    // Approach B: filters first, holds primitive accumulator per key.
    public static Map<String, Long> loopTotals(List<Order> input) {
        Map<String, MutableTotal> working = new HashMap<>();
        for (Order order : input) {
            if (!order.paid()) continue;
            String key = canonicalId(order.customerId());
            MutableTotal total = working.computeIfAbsent(
                    key, ignored -> new MutableTotal());
            total.cents = Math.addExact(total.cents, order.amountCents());
        }

        Map<String, Long> snapshot = new HashMap<>();
        working.forEach((key, value) -> snapshot.put(key, value.cents));
        return Map.copyOf(snapshot);
    }
}
```

Both methods return the same shape (`Map<String,Long>`) under the input contract. Approach B avoids allocating a new `Order` for every `paid` record and keeps one primitive `long` accumulator per key before building the immutable output map. Still, it creates `String` keys, accumulator wrappers, and boxed `Long` values during snapshot creation. Meanwhile, Approach A may have some allocations eliminated by JIT inlining and escape analysis. **Never deduce speed or allocation purely from source code:** benchmark on representative workloads.

Subtleties to verify: map iteration order must not carry business meaning; both variants use `Math.addExact` to catch overflow; normalizing before vs. after filtering is equivalent only if invalid records were already validated upstream and normalization is side-effect-free. `MutableTotal` is not thread-safe: confine it to a single sequential call and never share accumulators across threads. If a real pipeline involves joins/windows/state, preserve exact update semantics before switching implementations.

### 8.2. Testing correctness before benchmarking

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import example.processing.OrderTotals.Order;

class OrderTotalsTest {
    @Test
    void bothMethodsProduceSameTotals() {
        List<Order> input = List.of(
                new Order(" acme ", 100, true),
                new Order("ACME", 250, true),
                new Order("beta", 900, false),
                new Order(" beta ", 500, true));
        Map<String, Long> expected = Map.of("ACME", 350L, "BETA", 500L);

        assertEquals(expected, OrderTotals.streamTotals(input));
        assertEquals(expected, OrderTotals.loopTotals(input));
        assertEquals(OrderTotals.streamTotals(input),
                OrderTotals.loopTotals(input));
        assertEquals(Map.of(), OrderTotals.loopTotals(List.of()));
    }
}
```

Expand tests to skewed keys, Unicode strings, filtered records, empty inputs, duplicate keys, and overflow. With a fixed-seed generated dataset, compare outputs **key by key**, total amounts, and group counts. If the app handles dedup, incremental updates, or time windows, compare outputs after replay/restart too; collection tuning must never break business contracts.

## 9. Measuring both approaches with JMH

Hand-rolled timing with `System.nanoTime()` around one call easily misleads due to warm-up, JIT, dead-code elimination, and unrelated GC. **Java Microbenchmark Harness (JMH)** handles warm-up, forks, and profiling under controlled conditions.

Minimal benchmark (JMH is an external library requiring proper dependencies/build setup):

```java
package example.processing;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class OrderTotalsBenchmark {
    @Param({"1000", "10000"})
    public int size;

    private List<OrderTotals.Order> orders;

    @Setup(Level.Trial)
    public void setup() {
        List<OrderTotals.Order> values = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            values.add(new OrderTotals.Order(" customer-" + (i % 100),
                    100L + (i % 50), i % 4 != 0));
        }
        orders = List.copyOf(values);
    }

    @Benchmark
    public java.util.Map<String, Long> streamTotals() {
        return OrderTotals.streamTotals(orders);
    }

    @Benchmark
    public java.util.Map<String, Long> loopTotals() {
        return OrderTotals.loopTotals(orders);
    }
}
```

Once the project builds the JMH benchmark JAR, run:

```bash
java -jar benchmarks.jar '.*OrderTotalsBenchmark.*' -prof gc
```

Inspect **throughput** alongside profiler metrics, especially `gc.alloc.rate.norm` (bytes allocated per benchmark invocation) and `gc.alloc.rate`. Here, **one operation = aggregating the entire list**, so B/op does **not** equal B/record; divide B/op by `size` to get per-record numbers. Compare under identical JDK, heap, fork, CPU, and dataset settings. Full-scale and soak tests remain vital: a microbenchmark winner may not win when DB, network, partitioning, and sinks bottleneck.

**Never turn "zero allocation" into an absolute dogma.** Cheap short-lived objects can simplify code or prevent caches from holding stale data too long. Worthwhile optimizations cut meaningful cost while preserving accuracy, raising stability, or improving measured throughput/latency.

## 10. Optimize root causes, not symptoms

| Profiling observation | Intervention to try | Accompanying risks / tests |
| --- | --- | --- |
| Same `customerId` normalized repeatedly | Normalize once at ingress and pass canonical form | Changing Unicode/locale rules can alter join/group keys |
| Many DTOs built solely for the next `map` step | Fuse hot transformations or use leaner representations | Preserve contracts, ordering, and error handling |
| Per-record `Long` boxing during aggregation | Use keyed primitive accumulators / specialized collections where justified | Thread safety, overflow, result copying, readability |
| Temporary strings from `split`, regex, or formatting in loops | Parse positionally, use proper parsers, or normalize once | Test edge inputs, invalid encodings, malformed structures |
| Holding entire massive batch `List` in RAM | Chunk batches, process incrementally, or bound stream memory | Preserve grouping/joining accuracy and ordering |
| State/windows not evicted after watermark/TTL | Configure intentional retention, state-size metrics, and cleanup | Late events, replays, dedup may still need older state |
| Slow sink causing queue growth | Bounded queues, backpressure, bounded concurrency and batch size | Timeouts, retries, partial state, checkpoint consistency |
| High GC pauses with large live set | Review state size, heap, collector, and retention policy | Re-measure throughput, memory limits, CPU; avoid blind heap bumps |

### 10.1. GC tuning comes after understanding the workload

Adjusting `-Xmx`, collector choice, or GC flags can help, yet effectiveness depends on **live set**, allocation rate, CPU budget, and target latency. G1, ZGC, Shenandoah, and Parallel GC trade throughput, latency, and memory footprint differently; settings tuned for a multi-core host may falter inside a CPU-throttled container. Before tuning, verify flags on the exact JDK and avoid copying GC flags from unrelated workloads.

Shrinking heap too far increases GC churn or causes `OutOfMemoryError`; enlarging heap reduces collection frequency yet raises RSS and can lengthen pauses on certain collectors. Inside memory-capped containers, budget native/direct/metaspace/thread stacks alongside heap. Cutting code allocations and bounding state retention usually address root causes more cleanly.

## 11. Pitfalls when monitoring batch, streaming, and distributed pipelines

### 11.1. Batch

Batches spike memory when reading whole files, retaining intermediate collections, or grouping huge key counts. Track **peak heap/RSS**, B/record, total batch throughput, and disk spills. When replacing `collect(toList())` with streaming passes, check operations needing full inputs such as sorting, global top-N, distinct, joins, or order-sensitive aggregations.

### 11.2. Streaming and windows

Window state grows when throughput climbs, watermarks stall, or late events extend retention. Post-restart GC profiles can look totally different after hours of accumulated state. Plot GC pauses alongside **source lag**, watermark delay, open windows, checkpoint duration, and replay counts. If GC stalls checkpoints, backpressure can swell input queues; separate cause from effect.

### 11.3. Distributed

Inspect individual workers, not just cluster averages. One hot-key partition inflates state, allocation/record, GC pressure, and tail latency while other partitions look idle. During rescaling, measure state serialization/deserialization and restore duration. Adding workers will not fix cardinality skew if hot keys stay pinned to one worker.

### 11.4. Heap, direct memory, and data lifetimes

Java GC manages heap objects; native/direct/mapped memory is not fully explained by heap used. When **RSS climbs while heap stays flat**, inspect direct buffers, thread counts, metaspace, and native memory. On HotSpot, enable Native Memory Tracking at startup (e.g., `-XX:NativeMemoryTracking=summary`) and run `jcmd <pid> VM.native_memory summary`; note this carries overhead and misses allocations from external native libraries. Distinguish `OutOfMemoryError: Java heap space`, `Direct buffer memory`, metaspace exhaustion, and container OOM kills.

## 12. Real-world incident investigation workflow

Suppose a streaming pipeline suffers p99 latency spikes and backlog whenever source traffic surges:

1. **Measure load and impact:** records/s, input lengths, invalid ratio, latency, backlog, and CPU; pinpoint the failing time window.
2. **Align timelines:** GC pauses and safepoints from logs, allocation rate from JFR/metrics, checkpoint duration, and sink latency.
3. **Check live set:** does post-GC heap return to a steady floor or keep rising? If rising, inspect state/windows/cardinality/retention and capture heap analysis if needed.
4. **Locate allocation sites:** JFR points to `String` churn in `normalizeCustomerId`, `Map` nodes in `groupingBy`, or `byte[]` during serialization; verify call stacks and traffic correlation.
5. **Make one change:** e.g., normalize ID once, drop intermediate DTOs, or cap batch/queue sizes while keeping business logic unchanged.
6. **Verify correctness:** run fixed datasets checking keyed totals, joins, parse errors, updates/deletes, late events, and post-replay outputs.
7. **Re-measure:** JMH to isolate hotspots; load tests to measure B/record, p99 pauses, throughput, p99 latency, RSS, and backlog under identical conditions.
8. **Monitor rollout:** record baseline, set SLO alerts, and verify on the heaviest worker/highest-cardinality partition.

Example before-and-after log table (numbers must come from real runs, never assumptions):

| Field | Baseline | After optimization | Evaluation criteria |
| --- | --- | --- | --- |
| JDK/collector/heap | Documented | Documented | Must be comparable |
| Throughput (records/s) | Measured | Measured | No unacceptable drop |
| Allocation (B/record) | Measured | Measured | Consistent reduction |
| GC pause p99/max | Measured | Measured | Meets SLO with adequate samples |
| GC CPU / total CPU | Measured | Measured | Meaningful CPU savings |
| Post-GC heap / RSS | Measured | Measured | No unbounded state or limit breach |
| Backlog / checkpoint | Measured | Measured | Streaming keeps up with source |
| Business outputs | Oracle | Matched | No missing/duplicate/wrong keys or broken windows |

## 13. Common mistakes

| Mistake | Why it is dangerous | Right practice |
| --- | --- | --- |
| Seeing frequent GC and assuming a leak | Short-lived garbage collects normally | Inspect post-GC live set, retention, and reference holders |
| Checking `heap used` at a single instant | Easily catches the peak right before GC | Watch multiple cycles and post-GC troughs |
| Comparing a single `System.nanoTime()` run | Skewed by JIT, OS, GC, disk/network | Warm up, repeat runs, use JMH and controlled load tests |
| Comparing B/op across different batch sizes | "One operation" covers different work volume | Normalize to B/record or match batch sizes |
| Treating JFR allocation samples as all allocations | Sampling has overhead and is incomplete | Use JFR to find stacks; use counters/JMH to quantify |
| Cutting `new` calls with an unbounded cache | Fewer allocations yet live set and RSS grow | Track retention, TTL, state size, and net impact |
| Toggling GC or calling `System.gc()` in benchmarks | Distorts workloads and injects artificial pauses | Run realistic GC configs over multiple iterations |
| Optimizing with a shared mutable map in `parallelStream` | Race conditions, nondeterministic outputs | Use proper collectors or partitioned state; test concurrency |
| Switching collectors and claiming code is faster | Multiple variables changed at once | Lock config when comparing code; test tuning separately |
| Dismissing GC because pauses are low | Concurrent collectors still burn CPU | Inspect GC CPU, throughput, allocated bytes/s, and latency |
| Simply raising `-Xmx` when RSS nears limits | Native memory still takes substantial space | Track heap and off-heap against container limits |

## 14. Practice exercises

**Exercise 1 — Separating allocation from retention.** Pipeline A's heap fluctuates between 150 and 350 MB then drops to 160 MB after GC, while Pipeline B's post-GC floor steadily climbs from 160 to 480 MB. Propose hypotheses, metrics, and JFR/GC-log collection steps before touching code.

**Exercise 2 — Finding hotspots.** Build a pipeline reading `List<Order>`, running `.map(Order::normalized)` and `.collect(groupingBy(...))`. Use JFR or JMH `-prof gc` to measure B/record and allocation stacks, then try removing the intermediate DTO. Verify keyed results on whitespace IDs, duplicate keys, filtered rows, and multiple customers.

**Exercise 3 — Comparing two loads.** Run A processes 10,000 records/s allocating 700 B/record; Run B processes 20,000 records/s allocating 600 B/record. Compute total bytes allocated per second and explain why lower B/record can still coincide with higher overall GC pressure.

**Exercise 4 — Streaming state.** A window retains 30 minutes of data while watermarks lag by 2 hours. Design a dashboard showing open window count, state bytes, post-GC heap, source lag, checkpoint duration, and p99 latency. List correctness tests when shortening retention.

**Exercise 5 — Distributed skew.** Four workers run, with one handling 70% of events due to a hot key. Propose per-partition metrics, memory/GC skew checks, and a repartitioning plan that preserves aggregation or join correctness.

## 15. Checklist before concluding GC/allocation optimization

- [ ] Baseline recorded with identical JDK/collector/heap, CPU, container limits, concurrency, and representative data.
- [ ] B/operation, B/record, B/s, and their denominators are clearly defined.
- [ ] GC logs or metrics cover pauses, GC activity, and post-GC heap trends.
- [ ] Used JFR/profiler or equivalent evidence to pinpoint specific **allocation sites**.
- [ ] Separated reclaimed temporary objects, valid retained state, and unintended retention.
- [ ] Checked RSS and direct/native memory whenever heap alone fails to explain memory usage.
- [ ] Measured impact on throughput, p95/p99 latency, CPU, backlog, and checkpoints.
- [ ] All changes preserve normalize/filter/group/join/window semantics without drops or duplicates.
- [ ] Re-ran repeatable benchmarks/load tests with warm-up under matching conditions.
- [ ] Documented numbers, optimization decisions, and applicability limits for future workload shifts.

**Key takeaway:** High object allocation is a signal to measure, not automatically a bug. Understanding **where objects are created, how long they live, what GC costs, and how that impacts results and SLOs** is what guides data-pipeline optimization in the right direction.
