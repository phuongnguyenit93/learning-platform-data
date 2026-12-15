# Epsilon and Measurement: Comparing Footprint and Management Overhead on Representative Data (Java 11+)

> **Context:** Epsilon GC (JEP 318) is HotSpot's **no-op** garbage collector: it allocates memory yet **does not reclaim heap objects**. It is a useful experimental tool for observing GC-related costs, testing memory budgets, and establishing a baseline with **zero collection activity**, not a replacement for G1 on long-running servers. This lesson uses only mechanisms that still exist in Java 11 and modern OpenJDK; because `UseEpsilonGC` remains an **experimental** option, you must verify it on your exact JDK/vendor. All footprint and CPU measurements below distinguish **actual observations** from **valid inferences**.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain what Epsilon actually does, why it does not reclaim memory, and the consequences when total allocations exceed `-Xmx`.
2. Distinguish **live-set footprint**, **heap used**, **heap committed**, **process RSS/working set**, and **GC overhead**.
3. Recognize Epsilon as an **experimental baseline**, avoiding reading Epsilon's `heap used` as "live objects".
4. Design **representative data and workloads**: varied field types, object reference graphs, short/long lifetimes, size distributions, and retention ratios.
5. Run the same Java program under **G1** and **Epsilon** under controlled conditions.
6. Measure elapsed time, process CPU time, GC collection count, GC-reported time, and heap usage, understanding each metric's limitations.
7. Avoid confusing `getCollectionTime()` with **the collector's entire CPU + barriers + memory management cost**.
8. Distinguish **performing the same amount of work** from **leaving the same memory state afterward**.
9. Explain why Epsilon may appear "fast" in a brief run yet fail under sustained load or tight heaps.
10. Build a measurement process with warm-up, multiple process forks, percentiles, and RSS/GC logs/JFR, avoiding single-run conclusions.
11. Identify when to use Epsilon to **test total allocation bounds** versus using heap dumps/JFR/G1 to inspect live retention.
12. Write fair comparison notes: data sources, JVM flags, JDK build, metrics, variance, OOMs, and stopping conditions.

## 2. What Is Epsilon Today?

### 2.1. The No-Op Mechanism

Epsilon entered OpenJDK via **JEP 318 in Java 11**. Its core mechanism differs sharply from G1:

~~~text
                  new Object / new byte[]
                           |
             +-------------+--------------+
             |                            |
          Epsilon                        G1
             |                            |
     Allocates on heap              Allocates on heap
             |                            |
     Does not reclaim objects       Young/Mixed collections
             |                            |
     Heap used accumulates          Unreachable objects can
     all allocated volume           be reclaimed/reused
             |                            |
     Out of space: OOME             GC continues until space runs
     and possible JVM exit          short or live data is too large
~~~

Under Epsilon, when an object becomes unreachable, **its heap space is not returned for reuse inside the same JVM**. The collector lacks the reclamation cycles of G1/Serial/Parallel. Thus, Epsilon is useful as a **control** for certain collector overheads, yet unsuitable for workloads whose cumulative allocations exceed the heap budget.

### 2.2. Support Status, Avoiding Outdated Guidance

- In Java 11, Epsilon is an **experimental** feature.
- Modern OpenJDK sources still declare `UseEpsilonGC` as an experimental flag, though actual availability depends on the HotSpot build/vendor and OS.
- On HotSpot builds supporting Epsilon, launch with **`-XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC`**.
- Do not assume Epsilon is present on every JVM implementation or minimal build.
- It is **not the JDK default** and must not be used as a collector for long-lived production services.
- Do not confuse **HotSpot JVM** Epsilon with the `--gc=epsilon` option of **GraalVM Native Image**; they belong to different runtimes/build modes.
- Epsilon is not "a next-generation collector with fewer pauses than all other collectors" — it **intentionally skips reclamation** for testing purposes.

**Verify availability on the exact JDK you plan to use**:

~~~bash
java -version
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms192m -Xmx192m -version
~~~

If the JVM rejects the flag, record **unsupported** rather than substituting a flag name from another JVM. Both commands succeeded on HotSpot OpenJDK 24.0.2 in the test environment; this does not prove every Java 11/vendor release shares identical implementation details.

## 3. Asking the Right Questions: Which "Footprint" and Which "Overhead"?

A meaningful comparison needs at least two **separate** goals:

1. **Memory footprint**: how much memory do the application and JVM use to complete the workload?
2. **Memory management overhead**: how much do GC/allocator/VM costs increase CPU, pauses, throughput, or latency?

Never use a single "RAM" number to answer both questions simultaneously.

| Quantity | How Observed | What It Means | Must Not Be Inferred |
| --- | --- | --- | --- |
| Live set/retained data | After-GC occupancy, heap dump/GC roots | Data still needing retention | Epsilon `heap.used` = live set |
| `heap.used` | `MemoryMXBean.getHeapMemoryUsage().getUsed()` | Heap used at snapshot | All used space is reachable |
| `heap.committed` | `MemoryUsage.getCommitted()` | Heap memory committed to JVM | Equals RSS or live objects |
| `heap.max` / `-Xmx` | `MemoryUsage.getMax()` | Maximum Java heap limit | Equals actual resident usage |
| `nonHeap.used` | `getNonHeapMemoryUsage()` | Part of JVM-managed non-heap | Complete native memory |
| Process RSS/working set | OS monitors, cgroup tools | Process resident memory pages | Equals Java heap used |
| Peak RSS | OS process monitor or `/usr/bin/time -v` | Peak resident over the run (per OS) | Equals "GC metadata overhead" |
| GC collection count | `GarbageCollectorMXBean` | GC cycles reported by MXBean | All GC management operations |
| GC collection time | `getCollectionTime()` | **Estimated accumulated elapsed GC time** | Total CPU cost of GC |
| Process CPU time | `OperatingSystemMXBean` HotSpot extension | CPU time across all process threads | GC time alone |
| Elapsed time | `System.nanoTime()` | Wall-clock time of measured section | Per-request p99 latency |
| Allocation rate | Thread allocated bytes, JFR/profiler | Rate of object/byte creation | Objects still alive |
| GC pause p95/p99 | JFR/GC logs/tracing | GC stop-the-world duration | End-to-end request p99 |

**Definitions to state at the top of every report:** "footprint = max RSS during the process run" or "footprint = heap used after the work phase", and "management overhead = GC count/elapsed + process CPU + pause metrics". Without explicit definitions, two parties easily compare different quantities.

## 4. Which Baseline Is Epsilon — and Which Is It Not?

### 4.1. Useful for Observing

- **No GC reclamation cycles**: GC collection count in a normal fixture is 0, providing a clean control.
- **Total allocation bounds**: for a finite session, reveals whether total allocation exceeds the heap; if exceeded, Epsilon OOMs rather than reclaiming.
- **GC pause noise**: with no young/full GCs like G1, certain GC effects are isolated; other safepoints and VM costs can still occur.
- **Allocator/heap layout experiments**: observes allocation behavior without reclaiming short-lived objects.
- **Very short workloads with known total allocation**: rare cases where suitability can be evaluated, though still requiring comparison against the default collector and RAM limits.

### 4.2. Cannot Be Concluded Directly

- Epsilon running faster in one run **does not** prove it is faster in long-term production.
- "0 GC time" **does not** mean memory management/allocator CPU cost is 0.
- Higher `heap.used` in Epsilon than G1 **does not mean** Epsilon holds more live objects; it keeps reachability-dead objects too.
- The `heap.used` difference **is not** total GC metadata overhead or G1's "wasted" memory percentage.
- Epsilon OOM **does not prove a memory leak**: a stream processing short-lived objects long enough will OOM due to lack of reclamation.
- Epsilon does not model G1's fragmentation/reclamation behavior, evacuation, or adaptive sizing, so it cannot replace production capacity tests.
- Epsilon may fail during **warm-up** before formal measurement; allocations across the entire JVM lifecycle must be counted.

## 5. What Is "Representative Data"?

A dataset is **representative** only if it preserves characteristics driving memory and processing costs. Creating a single `int[100000]` array is insufficient to represent a complex JSON-processing API.

### 5.1. Key Elements

1. **Object graph structure**: maps, lists, linked entities, nested records, indices, cache keys.
2. **Size distribution**: short/long strings, small/large arrays, payload percentiles, outliers; do not rely solely on mean size.
3. **Data types**: `String`/UTF-8, byte arrays, primitive fields, nullable fields, collection overhead, boxing if present.
4. **Lifetime**: objects dying within 1 request, surviving a batch, or living in caches/sessions for the process lifetime.
5. **Reference retention ratio**: retained objects, bounded cache sizes, and eviction; drives the live set.
6. **Temporary allocations**: deserialization/transformation/serialization, buffers, temporary lists, and string concatenations.
7. **Concurrency and bursts**: worker counts, in-flight requests, batch sizes, queues; drives peak allocation.
8. **Workload mix**: read-heavy, write-heavy, small/large requests, error paths.
9. **Warm-up/JIT/class loading**: creates many objects before measurement; under Epsilon, those cannot be reclaimed.
10. **Resource envelope**: heap max, CPU quota, cgroup limits, JDK/OS, VM options, and input entropy.

### 5.2. The Test Dataset in This Lesson

We intentionally use a **representative structural model** of an order-processing app, **without pretending it is production data**:

| Component | Scale | Role |
| --- | ---: | --- |
| `Order.id`, `amountCents` | 6,000 records | Primitive fields |
| `Order.sku` | One string per record | String object graph |
| `Order.labels` | 3 labels/record | Collections and short Strings |
| `Order.payload` | 1,024/1,152/1,280/1,408 bytes | Byte array size distribution |
| `LinkedHashMap<Long,Order>` | 6,000 entries kept until the end | **Retained graph** |
| `byte[20KiB]` | 8,192 operations | **Transient allocation** |
| UTF-8 serialized line | 8,192 operations | String/serialization churn |
| Checksum | One final value | Verifies identical computation results |

Total **requested transient payload**: `8,192 × 20,480 bytes = 160 MiB`. This figure **counts only the scratch byte array payloads**, excluding reference arrays, headers/alignment, strings, map entries, UTF-8 encoding, and compiler/runtime allocations.

**This dataset is strictly for teaching methodology**. For real production benchmarks, replace sizes/ratios/lifetimes with distributions derived from anonymized data and reproducible workloads.

## 6. Designing a Fair Experiment

### 6.1. Identical Code and Resource Bounds

~~~text
        EpsilonFootprintLab.java  (same class files)
                        |
                  javac --release 11
                        |
            +-----------+-------------+
            |                         |
      Java HotSpot G1             Java HotSpot Epsilon
      -Xms256m -Xmx256m          -Xms256m -Xmx256m
      -XX:+UseG1GC               -XX:+UnlockExperimentalVMOptions
                                 -XX:+UseEpsilonGC
            |                         |
      6,000 orders               6,000 orders
      8,192 operations           8,192 operations
      160 MiB scratch            160 MiB scratch
            |                         |
      checksum A                 checksum A
      metrics A                  metrics B
            +------------+------------+
                         |
             Compare by metric/unit
~~~

**First PASS criterion**: record counts, operations, requested bytes, and checksums **must match**. If they differ, you measured two different workloads and cannot compare collectors.

### 6.2. Variables to Hold Constant

- JDK build/vendor, JVM flags other than collector, bytecode/artifacts, OS, CPU limits, heap max, initial heap, and unrelated timezone/config settings.
- Data generated with identical input seeds/record counts/array sizes.
- Identical operation counts, thread counts, and synchronization; do not mix batch sizes or feature flags.
- Warm-up strategy and measurement start/stop boundaries clearly defined.
- Do not let concurrent benchmarks contend for CPU/disk or run on a heavily loaded host.
- Run **multiple independent JVM processes** (forks); simply looping inside one Epsilon process accumulates heap used from earlier rounds, making later rounds non-equivalent.
- Prepare two separate workloads when needed: **small short-lived churn** and **large retained graph**; Epsilon reacts differently because it does not reclaim.

### 6.3. Why Choose `-Xms=-Xmx` in the Demo?

Pinning both to 256 MiB avoids heavy interference from the JVM **expanding committed heap** between runs. This is a **variable-control technique**, not a production tuning directive.

Consequence: `heap.committedMiB=256.0` on both sides does not prove their process RSS values are equal. Committed heap, touched memory pages, resident working set, and Java heap used are **distinct concepts**. To measure footprint under dynamic sizing policies, add a **`low -Xms`** scenario on both sides rather than treating results from the two scenarios as interchangeable.

## 7. Complete Java Program: EpsilonFootprintLab

The example below uses APIs available in Java 11; CPU monitoring via `com.sun.management.OperatingSystemMXBean` is a conditional extension guarded by `instanceof`. It:

1. Retains 6,000 `Order` instances in a `LinkedHashMap`.
2. Each `Order` contains primitive fields, a `String`, a label list, and a variably sized payload.
3. Runs 8,192 operations, each allocating a 20 KiB buffer and encoding a UTF-8 line.
4. Uses `volatile escape` so scratch allocations are not trivially optimized out of the measurement.
5. Prints retained record count/operations/checksum, heap used/committed, non-heap used, GC count/time, elapsed time, and process CPU.
6. Avoids `System.gc()`, since Epsilon does not reclaim and forcing GC on G1 would make the scenarios asymmetric.

Create **`EpsilonFootprintLab.java`**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class EpsilonFootprintLab {
    private static final int RECORD_COUNT = 6_000;
    private static final int OPERATIONS = 8_192;
    private static final int SCRATCH_BYTES = 20 * 1_024;
    private static final long MIB = 1_024L * 1_024L;
    private static volatile Object escape;

    static final class Order {
        final long id;
        final long amountCents;
        final String sku;
        final List<String> labels;
        final byte[] payload;

        Order(int index) {
            this.id = index;
            this.amountCents = 10_000L + (index * 17L);
            this.sku = "sku-" + index;
            this.labels = Arrays.asList(
                    "channel-" + (index % 7),
                    "region-" + (index % 11),
                    "tier-" + (index % 5));
            this.payload = new byte[1_024 + (index % 4) * 128];
            this.payload[0] = (byte) (index & 127);
        }
    }

    private static long gcCount() {
        long total = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionCount();
            if (value >= 0) total += value;
        }
        return total;
    }

    private static long gcTimeMs() {
        long total = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionTime();
            if (value >= 0) total += value;
        }
        return total;
    }

    private static long processCpuTime() {
        java.lang.management.OperatingSystemMXBean bean =
                ManagementFactory.getOperatingSystemMXBean();
        if (bean instanceof com.sun.management.OperatingSystemMXBean) {
            return ((com.sun.management.OperatingSystemMXBean)
                    bean).getProcessCpuTime();
        }
        return -1;
    }

    public static void main(String[] args) throws Exception {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        long beforeCollections = gcCount();
        long beforeGcTime = gcTimeMs();
        long beforeCpu = processCpuTime();
        long started = System.nanoTime();

        Map<Long, Order> retained = new LinkedHashMap<>();
        for (int i = 0; i < RECORD_COUNT; i++) {
            Order order = new Order(i);
            retained.put(order.id, order);
        }

        long checksum = 0;
        for (int i = 0; i < OPERATIONS; i++) {
            Order order = retained.get((long) (i % RECORD_COUNT));
            byte[] transientBuffer = new byte[SCRATCH_BYTES];
            transientBuffer[0] = (byte) order.id;
            transientBuffer[SCRATCH_BYTES - 1] = (byte) (i >>> 3);
            byte[] encoded = (order.sku + ":" + order.amountCents
                    + ":" + i).getBytes(StandardCharsets.UTF_8);
            escape = transientBuffer;
            checksum += (transientBuffer[0] & 255)
                    + (transientBuffer[SCRATCH_BYTES - 1] & 255)
                    + (order.payload[0] & 255)
                    + encoded.length;
        }

        long elapsedNanos = System.nanoTime() - started;
        long afterCpu = processCpuTime();
        MemoryUsage heap = memory.getHeapMemoryUsage();
        MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

        System.out.println("retained.records=" + retained.size());
        System.out.println("work.operations=" + OPERATIONS);
        System.out.println("work.scratchPayloadMiB="
                + ((long) OPERATIONS * SCRATCH_BYTES / MIB));
        System.out.println("work.checksum=" + checksum);
        System.out.printf(Locale.ROOT, "heap.usedMiB=%.1f%n",
                heap.getUsed() / (double) MIB);
        System.out.printf(Locale.ROOT, "heap.committedMiB=%.1f%n",
                heap.getCommitted() / (double) MIB);
        System.out.printf(Locale.ROOT, "nonHeap.usedMiB=%.1f%n",
                nonHeap.getUsed() / (double) MIB);
        System.out.println("gc.collections.delta="
                + (gcCount() - beforeCollections));
        System.out.println("gc.reportedTimeMs.delta="
                + (gcTimeMs() - beforeGcTime));
        System.out.printf(Locale.ROOT, "work.elapsedMs=%.1f%n",
                elapsedNanos / 1_000_000.0);
        if (beforeCpu >= 0 && afterCpu >= beforeCpu) {
            System.out.printf(Locale.ROOT, "processCpuMs.delta=%.1f%n",
                    (afterCpu - beforeCpu) / 1_000_000.0);
        } else {
            System.out.println("processCpuMs.delta=unavailable");
        }

        if (retained.size() != RECORD_COUNT || checksum <= 0) {
            throw new AssertionError("Dataset was not preserved");
        }
    }
}
~~~

### 7.1. Compilation

~~~bash
javac --release 11 EpsilonFootprintLab.java
~~~

You can compile directly on JDK 11 using `javac EpsilonFootprintLab.java`. If a runtime lacks the HotSpot `jdk.management` extension, the code still checks `instanceof` when the extension class is present; on runtimes completely missing that package/module, replace the process CPU metric with an external OS tool and compile on a compatible JDK.

### 7.2. Running G1 with the Same Heap

~~~bash
java -Xms256m -Xmx256m -XX:+UseG1GC EpsilonFootprintLab
~~~

### 7.3. Running Epsilon with the Same Heap

~~~bash
java -XX:+UnlockExperimentalVMOptions -Xms256m -Xmx256m -XX:+UseEpsilonGC EpsilonFootprintLab
~~~

**Order matters:** place `-XX:+UnlockExperimentalVMOptions` **before** `-XX:+UseEpsilonGC` so supporting builds accept the experimental flag.

### 7.4. Command Verification with `javac --release 11`

The program is compiled once and then run **on the exact same JDK runtime** in two separate processes. For example, using HotSpot OpenJDK 24.0.2 to execute Java 11 bytecode. This **verifies Java 11 API/source compatibility**, not that every JDK 11 vendor was tested identically.

Do not add extra JDK flags to only Epsilon or only G1. If `-Xlog` is needed, document it as added instrumentation and run both sides symmetrically at the same level.

## 8. Verified Stdout on the Same Machine and JDK

### 8.1. G1, 256 MiB Heap

~~~text
retained.records=6000
work.operations=8192
work.scratchPayloadMiB=160
work.checksum=2744255
heap.usedMiB=33.7
heap.committedMiB=256.0
nonHeap.usedMiB=4.0
gc.collections.delta=2
gc.reportedTimeMs.delta=3
work.elapsedMs=49.4
processCpuMs.delta=109.4
~~~

### 8.2. Epsilon, 256 MiB Heap

~~~text
retained.records=6000
work.operations=8192
work.scratchPayloadMiB=160
work.checksum=2744255
heap.usedMiB=173.6
heap.committedMiB=256.0
nonHeap.usedMiB=3.9
gc.collections.delta=0
gc.reportedTimeMs.delta=0
work.elapsedMs=55.5
processCpuMs.delta=140.6
~~~

### 8.3. An Additional Trial with G1, 96 MiB Heap

~~~text
retained.records=6000
work.operations=8192
work.scratchPayloadMiB=160
work.checksum=2744255
heap.usedMiB=55.3
heap.committedMiB=96.0
nonHeap.usedMiB=4.0
gc.collections.delta=3
gc.reportedTimeMs.delta=7
work.elapsedMs=49.1
processCpuMs.delta=125.0
~~~

**Important note:** These are **three actual stdout runs on one HotSpot JVM**, **not fixed expected values**. `heap.used`, `nonHeap.used`, `gc.*`, `elapsedMs`, and `processCpuMs` vary with JDK, CPU, OS, GC heuristics, and JIT/scheduling. `retained.records=6000`, `work.operations=8192`, `work.scratchPayloadMiB=160`, and `work.checksum=2744255` confirm **the same fixture logic** and remain stable when code/inputs are unchanged.

**Specifically:** Epsilon took `55.5 ms` in this trial while G1 took `49.4 ms`. That **does not prove Epsilon is slower than G1 on all workloads**, just as the reverse in one trial would not prove it is always faster. Single-run CPU time includes code/JIT/runtime overhead, GC activity, and non-independent background effects.

## 9. Analyzing the Numbers Without Conceptual Confusion

From the two 256 MiB heap runs:

| Metric | G1 (Observed) | Epsilon (Observed) | Valid Conclusion |
| --- | ---: | ---: | --- |
| Retained records | 6,000 | 6,000 | Same live data volume kept |
| Operations | 8,192 | 8,192 | Same operation count |
| Requested scratch payload | 160 MiB | 160 MiB | Same total transient payload bytes |
| Checksum | 2,744,255 | 2,744,255 | Equivalent processing result |
| Heap max | 256 MiB | 256 MiB | Same heap ceiling |
| Heap committed | 256.0 MiB | 256.0 MiB | Same committed level because `-Xms=-Xmx` |
| Heap used snapshot | 33.7 MiB | 173.6 MiB | Epsilon retains unreachable allocations too |
| Non-heap used snapshot | 4.0 MiB | 3.9 MiB | Close in this run, not all native memory |
| GC collections delta | 2 | 0 | Epsilon has no reclamation cycles |
| GC reported ms delta | 3 | 0 | MXBean value, not total overhead |
| Elapsed work ms | 49.4 | 55.5 | **Single run**, insufficient to judge faster/slower |
| Process CPU ms delta | 109.4 | 140.6 | Includes all threads/process work, not only GC |

**Comparison warning:** `173.6−33.7≈139.9 MiB` is a **snapshot heap-used** difference; it is **not** "G1 GC metadata uses 140 MiB less than Epsilon", nor "Epsilon holds 140 MiB more live objects". Most of the difference comes from G1 **reusing/reclaiming** memory from dead allocations while Epsilon does not.

### Three Key Lessons

1. **The same 160 MiB transient payload** completes within a 96 MiB heap under G1 because the heap is **reused**. Total bytes allocated during a run do not equal peak retained bytes.
2. Because Epsilon does not reclaim, `heap.used` continues reflecting **cumulative allocation cost** in the JVM, including dead objects.
3. **0 GC collections ≠ 0 total management overhead**, because allocator CPU, object initialization, heap commitment, safepoints, and other VM internals still incur cost.

## 10. What Does "Management Overhead" Include?

A collector like G1 can incur:

- **STW pauses** to perform GC work;
- **Concurrent/background GC work** and CPU competition with application threads;
- **Write/read barriers**, card/remembered-set updates, marking, and reference processing;
- **Copying/evacuation** of live objects, promotion, and region metadata;
- **Heap resizing/commit/uncommit** per GC heuristics;
- **Per-thread/per-heap accounting** tied to allocators and safepoint coordination;
- **GC thread stacks/native memory** and auxiliary data structures.

Epsilon performs none of that reclamation work, yet still runs **allocation** management, heap usage tracking, VM runtime, exception handling, class metadata, and memory commitment. Never advertise Epsilon as a "zero-overhead Java VM".

### 10.1. Why Is MXBean Collection Time Incomplete?

`GarbageCollectorMXBean.getCollectionTime()` returns **approximate cumulative collection elapsed time**, or `-1` if undefined. For concurrent collectors, accumulation and GC CPU coverage differ by implementation. It does not directly measure:

- Write-barrier overhead inside mutators;
- Cache/memory bandwidth effects;
- Independent concurrent GC thread CPU time across all phases;
- Indirect effects on JIT/object layout/allocators;
- Request p99 latency or max pause.

Thus, **never subtract** `gc.reportedTimeMs` from `work.elapsedMs` to claim "pure business logic cost", nor treat `gc.reportedTimeMs=0` as "zero allocator cost".

### 10.2. Why Can Process CPU Time Not Directly Subtract Out "GC CPU"?

`getProcessCpuTime()` is CPU time of the **entire JVM process**: application threads, JIT/compilers, GC, class loading, and other runtime components. In a short run, JIT/OS scheduling can dominate. Estimating overhead more accurately requires multiple forks/warmups, proper JFR/GC logs, and GC-thread CPU metrics where tooling supports them.

### 10.3. Epsilon Has No GC Pauses Yet Still Has Latency

Epsilon avoids collection pauses, yet requests can still stall due to scheduling, locks, I/O, memory page faults, JIT/safepoints, or approaching heap exhaustion. In a short workload, never attribute the entire p99 difference to GC.

## 11. Heap Used, Committed, and Resident Footprint Are Different

~~~text
MemoryMXBean.getHeapMemoryUsage()
    used       -> bytes in the Java heap currently in use
    committed  -> heap bytes committed by the JVM
    max        -> upper limit (may be -1 if undefined)

OS/process memory
    RSS / working set -> resident pages in RAM
    virtual memory    -> address space / commit per OS semantics
    cgroup usage      -> memory accounted inside a container

JVM off-heap
    metaspace, code cache, thread stacks, direct buffers,
    JIT/GC native structures, JNI allocations...
~~~

In the demo, both runs used `-Xms256m -Xmx256m`, so committed heap is `256 MiB`. A difference in heap used does not translate directly to a difference in RSS. A process with 256 MiB committed heap may actually **touch** only a portion of memory pages; meanwhile, the OS also counts non-heap and other resident memory.

### 11.1. Measuring RSS/Peak RSS Outside the JVM

On Linux with GNU `/usr/bin/time`:

~~~bash
/usr/bin/time -v java -Xms256m -Xmx256m -XX:+UseG1GC EpsilonFootprintLab
/usr/bin/time -v java -XX:+UnlockExperimentalVMOptions -Xms256m -Xmx256m -XX:+UseEpsilonGC EpsilonFootprintLab
~~~

Read **Maximum resident set size** and **Elapsed (wall clock) time**, though for accurate CPU/latency benchmarks you should separate startup/JIT/warm-up and use dedicated tools.

**Reference commands**, not executed on Linux during the Windows/PowerShell runs of this lesson. `/usr/bin/time -v` may not exist on all OSes/distros. On Linux containers, also inspect `/proc/<pid>/status` or cgroup files depending on cgroup version to check memory limits/pressure.

On Windows, given the PID of a running Java process:

~~~powershell
Get-Process -Id <PID> |
    Select-Object Id, ProcessName, WorkingSet64, PeakWorkingSet64, PrivateMemorySize64
~~~

**Illustrative command**: use a real PID rather than typing `<PID>` literally; the process must run long enough to observe. These numbers reflect **OS-level process memory**, not Java heap. `PeakWorkingSet64` reflects Windows peak working set and may not map 1:1 to Linux `Maximum resident set size`.

### 11.2. Avoid Pre-Touch Mode Before Defining Footprint

Enabling `-XX:+AlwaysPreTouch` can cause the JVM to touch many heap pages right at startup, raising **RSS** even when `heap.used` is small. It may help when specifically measuring post-startup latency, yet changes the definition of footprint. Either enable it on **both collectors** and document it clearly, or disable it on both.

### 11.3. Container Memory Limits

If a cgroup limit is too low for heap + native memory + OS overhead, a container can be OOM-killed before `MemoryMXBean` ever reports reaching max heap. Never increase `-Xmx` "to stop Epsilon from OOMing" without checking container memory limits/RSS and the goal of the measurement.

## 12. Why Can Epsilon OOM Even When the Program Has No Leak?

A program handling individual requests:

~~~java
for (int request = 0; request < totalRequests; request++) {
    byte[] buffer = new byte[1024 * 1024];
    process(buffer);
    // buffer is no longer needed after the request.
}
~~~

**Illustrative snippet**: `process` is a placeholder method, not a standalone example. With a reclaiming collector, unreachable buffers can be freed and heap reused. With Epsilon, regions allocated to buffers **are never reclaimed** even after references vanish, so cumulative allocations eventually exceed `Xmx`.

### Controlled OOM Example

If you want to verify the limit, **run only in an isolated test process**, never a live service:

~~~bash
java -XX:+UnlockExperimentalVMOptions -Xms96m -Xmx96m -XX:+UseEpsilonGC EpsilonFootprintLab
~~~

Because the program requests **160 MiB of scratch payload** before object graphs and runtime allocations, a 96 MiB heap is **insufficient for Epsilon**. The JVM can report `OutOfMemoryError` and even terminate the process per collector/runtime policy. **Do not assume a fixed stack trace, exit code, or stdout**; check exit status and logs of the test process. The 96 MiB Epsilon command here is offered as a **suggested test**, not claimed as an executed run.

**Caution:** Epsilon may enforce a fail/exit policy upon OOME. Never wrap it in `catch (OutOfMemoryError)` expecting to always recover the JVM and benchmark. Run inside a memory-capped sandbox/subprocess, and never run such workloads in a JVM holding critical data.

## 13. Epsilon Does Not Replace Live-Set Leak Testing

### Contrasting Symptoms

| Symptom | G1 / Reclaiming Collector | Epsilon |
| --- | --- | --- |
| Temporary objects become unreachable | Can reclaim | Never reclaims |
| Heap used rises during execution | Could be churn or retention | **Always** accumulates unreclaimed allocations |
| Heap used drops after GC | Possible | No collection to reduce it |
| OOM after many requests | Possible leak / insufficient heap / burst | Could simply be cumulative allocations exceeding `Xmx` |
| Heap dump to find GC roots | Appropriate when retained graph is needed | Do not use Epsilon heap used as a live-set proxy |
| Verify "within allocation budget" on short job | Requires allocation metrics | Can run a controlled Epsilon budget test |

### Measuring Actual Live Set

1. Use a normal reclaiming collector and establish post-GC occupancy and workload baselines.
2. Track trends across multiple GC cycles under steady load.
3. If invalid retained data is suspected, take a controlled heap dump to inspect dominators/GC roots.
4. Combine allocation profilers/JFR to see where objects are created, which **differs** from what keeps objects alive.
5. Use Epsilon solely to test **total allocated-byte budgets / no-GC behavior**, never as a "memory leak" detector.

## 14. Measuring Across Multiple JVM Forks, Not Loops in One Process

Under G1, multiple workload iterations warm JIT and reuse the heap. Under Epsilon, the same loop count makes **heap used grow continuously** because nothing is reclaimed. Therefore:

- A **single-process** measurement is suitable only for demonstration, not for proving throughput/p99.
- For stable statistics, run **multiple independent JVM processes**; each starts with a fresh heap.
- If warming up before measurement, include memory consumed during Epsilon's warm-up in the fork's total budget.
- Epsilon warm-up may lack headroom for many iterations; shrink the workload **for both collectors**, raise heap **for both**, or design a single-shot benchmark with a fixed operation count.
- Raising `-Xmx` only for Epsilon so it survives longer and claiming "equal footprint" invalidates the comparison.
- In every fork, verify **checksum/operations/retained record count** before comparing metrics.
- Compute medians, p90/p95, ranges, outliers, and appropriate confidence intervals; report and exclude incomplete/OOM runs cleanly.

### Example Proper Execution Plan

~~~text
JDK:        Identical OpenJDK HotSpot build
CPU:        Identical quota / same machine, minimal background load
Dataset:    6,000 orders, 8,192 operations
Heap:       Xms=Xmx=256 MiB
Modes:      G1 / Epsilon
Order:      Interleave G1,Epsilon,Epsilon,G1 across forks
Runs:       e.g., 10 JVM forks per mode
Validation: Checksums match; non-zero exits never ignored
Metrics:    elapsed, processCPU, gc count/time, heap used,
            peak RSS, GC log pauses; add latency hist if request-driven
Report:     median/range and complete environment metadata
~~~

This is an **experimental plan**, not measured results from 10 forks. Fork counts and workload sizes are parameters chosen for your goals, time budget, and desired confidence.

### When to Use JMH

For repeated microbenchmarks, **OpenJDK JMH** avoids many JIT/dead-code-elimination/warm-up traps. However, because Epsilon's allocation budget is **unreclaimed**, repeated iterations must bound total allocations across every fork. JMH also does not automatically turn a microbenchmark into a representative model of a full application's latency and memory footprint.

## 15. Testing Data Distributions Rather Than One Size

If production sees 90% small requests and 10% large requests:

- Build two data buckets with corresponding weights;
- Record p50/p95/p99 payload distributions rather than only the mean;
- Retain realistic ratios of long-lived session/cache objects;
- Match requests/s, deadlines/concurrency, and retries;
- Include error paths whose allocations differ from happy paths;
- Test max payload/burst scenarios separately if needed;
- Keep inputs reproducible (seed, fixture version/checksum).

**A dataset representative for heap footprint must also reflect retention**, not just input records. A program reading a file and discarding objects behaves differently from a server holding a 3-hour cache.

### Size Variation and Object Headers

For instance, two arrays with payloads of `1,024` and `1,408` bytes do not necessarily differ by exactly 384 bytes of heap footprint once object headers, alignment, and collection references are included. All requested payload byte figures in the demo are **lower bounds for those arrays alone**, not total process allocated bytes.

## 16. Analyzing Data After Exporting to CSV

You can aggregate multiple forks into a table:

| fork | collector | xmxMiB | checksum | elapsedMs | cpuMs | gcCount | gcTimeMs | heapUsedMiB | peakRssMiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | G1 | 256 | 2744255 | 49.4 | 109.4 | 2 | 3 | 33.7 | *OS measurement needed* |
| 1 | Epsilon | 256 | 2744255 | 55.5 | 140.6 | 0 | 0 | 173.6 | *OS measurement needed* |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |

**Row `fork=1` contains numbers from the actual test**, yet peak RSS was not measured, so it states **OS measurement needed** rather than inventing a synthetic figure. Subsequent trials must actually be executed before computing statistics. Never interpolate RSS from heap used.

When comparing median latency or CPU:

- Apply the exact same published outlier-filtering criteria;
- Never cherry-pick a single fastest run;
- Report **OOMs/failures** rather than silently dropping bad runs;
- Distinguish process CPU milliseconds from wall elapsed time; aggregate multi-thread CPU can exceed elapsed time;
- Use JFR/GC logs when targeting specific pauses or GC phases;
- State explicitly when a metric is **unavailable** from OS/JMX instead of filling in 0.

## 17. JFR and GC Logs to Supplement CPU, Pauses, and Overhead

On Java 11+, use **Unified JVM Logging**:

~~~bash
java -Xms256m -Xmx256m -XX:+UseG1GC -Xlog:gc*=info EpsilonFootprintLab
java -XX:+UnlockExperimentalVMOptions -Xms256m -Xmx256m -XX:+UseEpsilonGC -Xlog:gc*=info EpsilonFootprintLab
~~~

**Illustrative commands**, not executed separately in `-Xlog:gc*=info` mode in this lesson. Depending on the collector, Epsilon may print allocation/heap notices without collection pauses, while G1 prints Young GC pauses. Do not treat Java 8 `-XX:+PrintGCDetails` logging syntax as primary guidance for Java 11+.

### Using JFR for Timelines

~~~bash
java -Xms256m -Xmx256m -XX:+UseG1GC -XX:StartFlightRecording=filename=g1.jfr,duration=30s,settings=default EpsilonFootprintLab
~~~

**Illustrative snippet:** on modern JDK/HotSpot builds, `-XX:StartFlightRecording=...` is standard; for very short programs, the recording may not cover 30 seconds before the JVM exits. In experiments, configure stop/`dumponexit` appropriately or extend the workload in a **controlled** manner; never claim an output file will always exist if the command finishes in a few milliseconds.

Useful JFR data:

- `jdk.GarbageCollection`, `jdk.GCPhasePause` for cycles/pauses;
- `jdk.CPULoad`, `jdk.ThreadCPULoad`, and execution samples for CPU;
- Allocation-related events per configuration/JDK;
- `jdk.GCHeapSummary` for heap snapshots when present;
- P99 latency via application metrics or custom duration events.

**Never assume every JFR event is enabled by default.** And never use Epsilon as a "zero JVM safepoints" baseline merely because it skips collection.

## 18. Four Scenarios Explaining Counterintuitive Results

### 18.1. Short Lifetimes, Heavy Churn, Small Live Set

A service handles 10,000 requests/s, each allocating 100 KiB of temporary objects. G1 reuses memory very efficiently; Epsilon consumes cumulatively and OOMs if run long enough. High Epsilon `heap.used` **is not a leak**.

**Appropriate use:** use Epsilon for a **short, budgeted run**, and production G1 to measure throughput/p99.

### 18.2. Ultra-Short Job, Almost No Garbage

A batch processes a few hundred records with total allocations far below headroom and exits immediately. Epsilon can serve as a baseline for **zero GC reclamation**. Even then, startup/JIT/I/O may dominate; verify with real data rather than assuming gains exist.

### 18.3. Large Retained Graph, Moderate Churn

An app holds a large cache while each request creates little temporary data. G1 still maintains metadata/cycles with tighter headroom; Epsilon can OOM quickly if cumulative allocations surpass max. Bound lifetimes/caches and measure post-GC occupancy. **Never choose a collector based solely on retained-heap ratio.**

### 18.4. Suspected Memory Leak

G1's post-GC `heap used` climbs from 2 → 3 → 4 GiB under steady load; Epsilon climbs too. Epsilon **cannot distinguish** leaks from churn; use heap dumps/GC roots, allocation profiling, and ownership analysis. Investigate the retained graph rather than labeling every byte kept by Epsilon a leak.

## 19. When NOT to Use Epsilon

- Web backends/services running for hours or indefinitely;
- Workloads with unpredictable total allocated bytes;
- Benchmarks requiring many iterations/forks without sufficient heap;
- Systems with tight memory limits or lacking OOM guardrails;
- Measuring **live set**, retained size, object reachability, or GC effectiveness;
- Selecting a production collector from single-run conclusions;
- Measuring full GC management overhead solely via `getCollectionTime`;
- JVM vendors lacking Epsilon or environments forbidding experimental flags;
- Multi-tenant environments sharing a single JVM across critical apps;
- Avoiding all JVM safepoints or every latency source rather than only GC reclamation;
- Testing long-term throughput under allocation churn.

### Operational Rule

**Enable Epsilon only in an independent test JVM, with standardized data, bounded heap and duration, and clear stopping criteria.** When moving a product to a real collector, load-test with that exact collector.

## 20. Verifying Memory Pressure Safely Without Harming Services

When using Epsilon to verify a job's total allocations remain within budget:

1. Run a copy of the job in an isolated sandbox/subprocess;
2. Supply only anonymized data and bounded test load;
3. Set `-Xmx` fitting OS/container resources, with external memory caps and timeouts;
4. Save stdout/stderr/exit code;
5. Never `catch (OutOfMemoryError)` and keep processing as if the JVM were healthy;
6. Test both success and failure paths; treat OOM as a failed CI exit status;
7. Never read "Epsilon OOM" as proof of a memory leak in business code;
8. Validate findings on G1/the production collector before changing production memory sizing.

**Never force OOM inside a production JVM** to discover footprint. Heap dumps/GC logs/JFR are safer for live-service diagnostics, though their overhead and artifact security must still be managed.

## 21. Common Mistakes

| Mistake | Why Wrong | Correct Practice |
| --- | --- | --- |
| "Epsilon = fastest garbage collector." | No-op does not reclaim; long workloads OOM | Treat as an experimental benchmark baseline |
| "0 GC count means zero runtime overhead." | Allocation/JIT/OS/safepoints still cost | Measure process CPU, elapsed, RSS, and GC phases |
| "Epsilon heap used = live set." | Includes dead garbage too | Use post-GC occupancy/heap dumps with a reclaiming GC |
| "Heap-used delta = GC metadata overhead." | Mostly a difference in reclamation | Define footprint and overhead separately |
| "Heap committed equals RSS." | Commit differs from resident page set | Measure RSS via the OS |
| "`-Xms=-Xmx` proves equal RAM usage." | Only equalizes committed heap size | Measure peak RSS |
| "One run suffices for performance conclusions." | High JIT/CPU/scheduler noise | Forks, warmup, distributions |
| "Process CPU time is GC CPU." | Covers all JVM threads | Combine JFR/GC logs/CPU profiles |
| "GC MXBean time is total GC overhead." | Elapsed approximation, misses mutator CPU/barriers | Document metric limitations |
| "G1 OOMs while Epsilon doesn't at same max heap." | Epsilon does not reclaim | Run bounded memory-budget tests |
| "Epsilon OOM = leak." | Cumulative allocations can just be churn | Distinguish allocation from retention |
| "Allocated bytes = array payload bytes." | Misses headers, alignment, Strings, collections | Measure heap/thread allocations when needed |
| "Enabling Epsilon works identically across all JDKs." | Experimental + vendor differences | Verify exact runtime flags |
| "`--gc=epsilon` works on HotSpot `java`." | It is a Native Image flag, not HotSpot | Use `-XX:+UseEpsilonGC` where appropriate |
| "G1 uses 33.7 MiB heap so only 33.7 MiB is live." | Instantaneous heap used includes garbage | Check post-GC trends |
| "Epsilon warm-up is GC'd after each round." | No reclamation | Budget for the entire fork |
| "Raise Xmx only for Epsilon for prettier results." | Alters experimental variable | Keep identical resource envelopes |
| "No GC means no OOME." | Heap still has a hard max | Bound total allocations |
| "Measure peak RSS with heap MXBean." | Different definitions | OS monitors / cgroups |
| "Benchmark didn't log exit code yet passed." | OOM or failure can be masked | Check checksums, outputs, exit status |

## 22. Measurement QA Checklist

- [ ] Documented Java version/vendor/OS/CPU/cgroup/collector flags.
- [ ] Confirmed Epsilon was genuinely accepted by the JVM in experimental mode?
- [ ] Identical class files, record counts, and operations?
- [ ] Dataset distribution/retention matches the research question?
- [ ] Identical `-Xms/-Xmx` and resource limits?
- [ ] Business output checksums match and OOMs are never ignored?
- [ ] Separated total scratch payload bytes from **total allocated heap bytes**?
- [ ] Separated used, committed, max, non-heap, and RSS/peak RSS?
- [ ] Included GC count/time with documented MXBean semantics?
- [ ] Included process CPU/elapsed with identical measurement boundaries?
- [ ] Accounted for JIT/warm-up and GC work/CPU contention?
- [ ] Used multiple independent JVM forks for performance claims?
- [ ] Ensured Epsilon warm-up does not accumulate heap past budget?
- [ ] Included time series when analyzing heap behavior?
- [ ] Avoided treating single-run stdout as a benchmark conclusion?
- [ ] Ran production-like benchmarks on the real collector before rollout?
- [ ] Recorded OOMs, non-zero exits, timeouts, and run-exclusion reasons?
- [ ] Ensured JFR/heap dump/log files expose no sensitive data publicly?

## 23. Reproducibility Test Matrix

| Test | Design | PASS Criterion |
| --- | --- | --- |
| Source compatibility | `javac --release 11` | Compiles cleanly |
| Same workload G1/Epsilon | 6,000 records, 8,192 operations | Checksums equal |
| Same requested payload | 8,192 × 20 KiB | Both print 160 MiB |
| G1 with 256 MiB | `-Xms256m -Xmx256m` | Process succeeds |
| Epsilon with 256 MiB | Experimental flag in proper order | Process succeeds |
| G1 with 96 MiB | Keep code/input | Process succeeds on test runtime |
| Epsilon bounded OOM | Heap too small for total allocation | Records error/exit status, not run in production |
| GC MXBean | Beans present or missing count/time | Does not crash on `-1` |
| OS MXBean extension | Supported or unsupported instance | Prints CPU value or `unavailable` |
| Deterministic outputs | G1 vs Epsilon | 6,000 / 8,192 / 160 / 2,744,255 |
| Runtime metrics | Multiple forks | Never assert fixed ms/heap numbers |
| RSS monitoring | Linux/Windows tooling | Measured OS peak RSS outside JVM |
| Native memory | Container memory metrics | Never conflated with Java heap |
| Dataset retention | Retains `LinkedHashMap` | Final count exact |
| Temporary churn | `volatile escape` | Buffer allocations not trivially optimized away |
| GC pause impact | GC logs/JFR when enabled | Includes time window and event settings |
| Representative load profile | Vary distributions/threads | Sufficient metadata to reproduce |
| Security | Anonymized data | No PII/credentials leaked |
| CI failure | Non-zero exit/OOM/timeout | Job reports failure, no false pass |

**Do not use this table to claim every JDK will yield GC count=2 or Epsilon elapsed=55.5 ms.** Fixed values belong strictly to fixture logic; performance metrics depend on the environment.

## 24. Self-Check Questions

**Question 1.** Why is Epsilon called a GC if it does not collect?

Because it implements HotSpot's collector interface to handle **allocation** while **deliberately omitting reclamation**. It serves testing/budget-checking rather than general production collection.

**Question 2.** Should the 173.6 − 33.7 MiB difference be called "140 MiB of GC metadata"?

**No.** That is the post-workload heap-used difference, largely because Epsilon **does not reclaim temporary allocations** while G1 can.

**Question 3.** Since both have 256 MiB committed heap, must their RSS be equal?

**Not necessarily.** Committed differs from resident, and the JVM also uses non-heap/native memory.

**Question 4.** Why can Epsilon OOM even when only 6,000 records are retained?

Because Epsilon also keeps heap space occupied by **all allocated temporary buffers and Strings** even after references disappear.

**Question 5.** Does `GarbageCollectorMXBean.getCollectionTime()==0` prove total management overhead is 0?

**No.** It covers only reported elapsed collection time, excluding CPU, allocators/barriers, safepoints, and OS overhead.

**Question 6.** Epsilon took 55.5 ms and G1 took 49.4 ms in one run—can we pick G1 as "12.3% faster"?

**No.** One run is far too little to conclude; use forks and statistics, and measure latency/CPU/footprint aligned with your objective.

**Question 7.** When is Epsilon helpful in CI?

When running a **bounded job** in a separate process to verify total allocation stays within a defined budget, treating OOM/non-zero exit status as failure.

**Question 8.** When should heap dumps be used instead of Epsilon?

When you need to see **which objects retain data and via which references**, i.e., the retained graph and GC roots.

**Question 9.** Why are RSS/cgroups needed for production footprint measurement?

Because heap used excludes native memory, process code/caches/stacks, and true OS resident pages.

**Question 10.** Why must JDK build and experimental flags be recorded?

Epsilon is neither default nor portable across all JVMs; flags, availability, and behavior vary by build/version.

**Question 11.** Can you run the same workload 1,000 times inside one Epsilon JVM like G1?

Only if **total allocations across all 1,000 runs still fit in the heap**, since Epsilon does not reclaim between rounds. Use independent forks to measure many iterations.

**Question 12.** How do you define a representative dataset without using raw production data?

Use anonymized fixtures or synthetic generators matching documented **schema, distributions, lifetimes, workload mix, concurrency, and retention policies**; never copy PII/credentials into benchmark artifacts.

## 25. Official and Still-Applicable References

1. [OpenJDK JEP 318 — Epsilon: A No-Op Garbage Collector](https://openjdk.org/jeps/318): no-op GC model, use cases, limits, and OOME.
2. [Oracle Java 11 Release Notes — Epsilon](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html): confirms JEP 318 introduced in Java 11 as an experimental collector.
3. [OpenJDK current source — UseEpsilonGC flag](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shared/gc_globals.hpp): experimental flag still exists in modern OpenJDK source; does not replace verifying the actual build.
4. [Oracle Java 11 — MemoryMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html): Java heap and non-heap snapshots.
5. [Oracle Java 11 — MemoryUsage](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryUsage.html): `used`, `committed`, `max`.
6. [Oracle Java 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collection count/time, `-1` when unsupported, collection elapsed time excludes some overheads.
7. [Oracle Java 11 — OperatingSystemMXBean HotSpot extension](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): process CPU time and availability limits.
8. [Oracle Java 11 — Monitoring and Management Guide](https://docs.oracle.com/en/java/javase/11/management/using-platform-mbean-server-and-platform-mxbeans.html): using platform MXBeans/JMX.
9. [Oracle JDK 27 — Introduction to Garbage Collection Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/introduction-garbage-collection-tuning.html): throughput/latency/footprint relationships and GC overhead.
10. [Oracle JDK 26 — G1 GC Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html): G1 reclamation/GC CPU and pause/throughput trade-offs.
11. [Oracle JDK 27 — java command / VM flags](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xmx`, `-Xms`, and logging/VM options for modern runtimes.
12. [OpenJDK JMH](https://github.com/openjdk/jmh): Java benchmark harness with warm-up/forks, carrying specific constraints when measuring a no-op collector.
13. [GraalVM Native Image Memory Management](https://docs.oracle.com/en/graalvm/jdk/25/docs/reference-manual/native-image/optimizations-and-performance/MemoryManagement/): illustrates that `--gc=epsilon` belongs to Native Image, **not** HotSpot `java` flags.

**Conclusion:** Epsilon is an **experimental no-op control tool**, not a default GC option for reducing long-term management overhead. Fair comparisons on representative data must hold **code/inputs/heap/boundaries constant**, verify checksums, report **heap used/committed separately from OS RSS** and **GC count/time separately from process CPU/elapsed**, and use **multiple forks with statistics**. The heap-used gap between Epsilon and G1 mainly reflects **Epsilon not reclaiming temporary allocations**, rather than directly quantifying collector metadata overhead. Use Epsilon when tests are finite with clear OOM bounds; use real reclaiming collectors paired with profiling/GC logs/JFR and heap dumps to evaluate production services, memory retention, and tail latency.