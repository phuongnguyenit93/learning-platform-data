# Epsilon and Measurement: Distinguishing Allocation Cost from Collection Cost (Java 11)

## 1. Objectives and Core Question

When a Java application slows down due to memory pressure, there are at least two categories of work to distinguish:

1. **Allocation**: creating new objects/arrays, placing them in the heap, managing fast/slow allocation paths, zero-initializing data, and related overhead.
2. **Garbage collection (GC)**: identifying unused objects, reclaiming or relocating memory regions, updating internal structures, and performing collector work.

A common analysis mistake is seeing many objects created and concluding that all that time is **"GC time"**. Object creation still costs work **even when no collection occurs at all**. Conversely, GC cost does not lie solely in pause log lines: a modern collector can work concurrently with the application and apply barriers/metadata bookkeeping while the application runs.

**Epsilon GC (JEP 318)** was added to OpenJDK 11 as a **no-op garbage collector**: the JVM still allocates objects, but **does not reclaim dead objects**. Therefore, Epsilon is a useful **control tool** for investigating the allocation path and collector-associated overhead; it is **not** a simple way to compute an exact `"GC cost = G1 time − Epsilon time"`.

After this lesson, you will:

- Explain how **allocation cost** differs from **collection cost** and **memory retention/live set**.
- Know what Epsilon **does** and **does not** do; understand the risk of `OutOfMemoryError` when the heap fills up.
- Compile a Java 11 program, run it separately with **G1** and **Epsilon** at the same heap size, and observe timings and GC logs.
- Accurately classify **deterministic output values** versus **variable measured values**.
- Use `GarbageCollectorMXBean`, `-Xlog:gc`, JFR, and allocation metrics within the exact limits of each source.
- Design tests with warm-up, repetition, and controls for JIT, TLAB, escape analysis, heap pressure, CPU, and environment.
- Avoid false conclusions that Epsilon is a suitable production choice for long-running services or that GC count equals total overhead.

**Special Note on currency:** JEP 318 and the Epsilon mechanism remain valid for research/testing in compatible HotSpot/JDK builds. `-XX` options are **implementation-specific** and can vary by JVM/vendor/version. This lesson does not use CMS or deprecated legacy logging options to explain modern Java 11.

## 2. From Java Source to Two Categories of Cost

Consider the statements:

```java
byte[] data = new byte[4096];
data[0] = 7;
```

At the language level, the program requests a `byte[]` array of 4,096 elements and assigns a value at index 0. However, execution cost has multiple layers:

| Category | Possible Components | Necessarily Creates a GC Pause? |
| --- | --- | --- |
| **Allocation path** | Computing object size, allocating in TLAB or slow path, updating allocation pointer | **No** |
| **Object initialization** | Zero-initializing memory per Java semantics, writing elements, cache/memory bandwidth | **No** |
| **Runtime/JIT effects** | Interpreter/JIT execution, inlining, escape analysis, safepoint polling | **No** |
| **GC-related mutator work** | Write barriers, remembered set/card marking depending on collector | **Not necessarily**, though part of collector-related cost |
| **STW collection** | Pausing application threads to collect a phase | **Yes**, pauses when triggered |
| **Concurrent collection** | GC workers executing alongside the application | **Not necessarily paused**, but consumes CPU/bandwidth |
| **Memory pressure** | Cache misses, page faults, heap commit, swap, or cgroup limits | **Not identical** to GC |
| **JVM startup** | Class loading, JIT, heap setup, runtime initialization | **Not identical** to per-allocation cost |

**TLAB** stands for *Thread-Local Allocation Buffer*, a memory region allowing a thread to perform multiple allocations on a fast path while space remains. When a TLAB fills up, the JVM may need to obtain/allocate a new region or take a slow path. **A TLAB refill is not necessarily a GC**, and not every allocation goes through the same fast path.

**Escape analysis/scalar replacement:** JIT may avoid allocating an object on the heap if it proves the object does not escape its scope and can be replaced by scalar values. In that case, **the number of `new` expressions in source code does not equal the number of heap objects actually allocated**. Therefore, benchmarks must verify that the operations they intend to measure actually occur.

## 3. Heap Allocation, Live Set, and GC: Three Distinct Quantities

### 3.1. Allocation Volume and Allocation Rate

- **Allocation volume**: total amount of memory allocated over an interval, usually measured in bytes.
- **Allocation rate**: rate of allocation per second, e.g., MiB/s.
- They reflect **churn**, not total live heap.
- A service may allocate gigabytes per minute while keeping a live set of only a few hundred MiB if objects die quickly and are reclaimed by GC.

Example:

```text
In 60 seconds:
  Java code requests many short-lived arrays
  Total allocation: 800 MiB (measured/estimated)
  Live data after GC: 80 MiB

=> High allocation rate.
=> Insufficient evidence to call this a memory leak.
```

### 3.2. Live Set and Retained Memory

- **Live set**: objects still reachable at the point of observation according to GC criteria.
- **Retained size**: volume of objects that would become unreachable if a given object or reference group were removed, depending on the object graph.
- **Heap used** at a single instant is not the cumulative bytes allocated across the entire program.
- A large object can be created and immediately discarded, raising allocation volume without **increasing** long-term retained heap.

### 3.3. Collection Cost

GC may include:

- **Pause time** of stop-the-world (STW) phases.
- **Concurrent CPU work** on GC threads.
- **Barrier/remembered-set maintenance** while the mutator runs, depending on the collector.
- **Object copying, marking, reference processing, class metadata interactions** depending on the algorithm.
- **Safepoint/coordination overhead** and its impact on latency.
- **Cache/memory bandwidth competition** with application threads.

**There is no simple arithmetic subtraction** between two collectors that cleanly isolates these components. Live data volume, heap layout, and JIT/GC decisions can all change when switching collectors.

## 4. What Is Epsilon GC? (JEP 318)

**Epsilon — A No-Op Garbage Collector** is a collector in HotSpot that provides an **allocator** without any mechanism to reclaim heap regions allocated to objects. It was introduced in **JDK 11** as an experimental feature to serve as:

- A **control** when studying overheads of other collectors.
- A way to test **memory footprint/pressure** by letting allocations accumulate, thereby probing the heap limit of a finite workload.
- A runner for **short-lived jobs** whose total allocation fits within the heap limit, where it is established that no collection is needed during the process lifetime.
- A testbed for application and JVM infrastructure behavior without GC reclamation.

Epsilon **does not** replace G1, Parallel, ZGC, or production collectors chosen for a workload. If a program runs for a long time and keeps allocating, unreachable objects still **are not reclaimed**, so the heap will eventually fill up and the JVM may exit with `OutOfMemoryError`. Raising `-Xmx` only delays the point of heap exhaustion; it does not make Epsilon a reclaiming collector.

### 4.1. What Does Epsilon Still Do?

| Behavior | Under Epsilon |
| --- | --- |
| Allocate objects/arrays | **Yes** |
| Manage heap regions | **Yes** |
| Zero-initialize arrays, write fields, compute checksums | **Yes** |
| Consume CPU, caches, memory bandwidth | **Yes** |
| TLAB/allocator fast path and slow path | **Yes**, implementation may differ from G1 |
| Expand/commit memory per heap policy | Possible, depending on flags and JVM |
| Reclaim unreachable objects | **No** |
| Run GC cycles to reclaim heap | **No** |
| Never run out of memory | **False** |
| Guarantee zero application pauses | **False**: JIT/safepoint/OS/I/O can still cause interruptions |

**Epsilon is "no-op" only in reclamation**, not "zero-cost memory allocation" or "zero-latency JVM".

### 4.2. Why Is Epsilon Useful in Measurement?

It removes the **GC reclamation** mechanism from a controlled test scenario. If a workload fits within the heap without needing reclamation, Epsilon shows what happens when the program still executes allocations, business work, and other JVM activities without running normal GC collection cycles.

That helps answer **"Are the allocation path and business work significant even with zero collections?"** rather than **"Exactly how much time does G1 spend exclusively on GC?"**.

### 4.3. How to Enable Epsilon on HotSpot

Use the standard Java 11 options:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -version
```

This is a **runtime verification command**, not a benchmark. On HotSpot builds supporting Epsilon, `-XX:+UnlockExperimentalVMOptions` unlocks experimental flags and `-XX:+UseEpsilonGC` selects Epsilon. If the JVM does not support it, the command may reject the flag; do not silently strip the error and claim the measurement ran with Epsilon.

In actual measurements, add heap limits and GC logging; a complete example appears in Section 8. Do not enable Epsilon on a production JVM handling real requests without proving total allocation, failure behavior, and an appropriate OOME policy. Avoid "testing" on services holding important data.

## 5. Timing Model: Why You Cannot Subtract Epsilon from G1 to Get GC Cost

A conceptual model:

```text
T_wall(G1)
 = T_business
 + T_allocator(G1)
 + T_JIT_runtime
 + T_GC_STW
 + T_GC_concurrent_interference
 + T_barriers(G1)
 + T_OS_scheduler_memory
 + other overlapping/dependent components

T_wall(Epsilon)
 = T_business'
 + T_allocator(Epsilon)
 + T_JIT_runtime'
 + T_OS_scheduler_memory'
 + Epsilon-specific overhead
```

Primes indicate quantities that **may not be identical** across the two runs:

- Allocators and layout/placement may differ.
- One collector has write barriers and card tables/remembered sets; the other does not share the same mechanisms.
- Heap commit/page faults, locality, TLAB behavior, and object lifetimes differ.
- JIT warm-up, code generation, CPU frequency, caching, and OS scheduling introduce noise.
- G1 might not always trigger a collection during a short measurement window; meanwhile Epsilon keeps accumulating memory and may cause higher pressure.
- GC concurrency can **overlap** with mutator time, so "total GC CPU time" does not equal a clean amount of wall time that can be directly subtracted.

**Right conclusion:** the comparison is a *controlled experiment* to separate system effects under a hypothesis. **Wrong conclusion:** if G1 takes 10 ms and Epsilon takes 8 ms, then "GC cost = 2 ms". Two runs differ across many mechanisms, and 2 ms may fall entirely within noise.

### 5.1. Three Separate Measurement Questions

1. **Is allocation heavy?** Measure *allocation rate* with appropriate tools, rather than inferring solely from heap-used delta.
2. **Is GC active?** Check GC count, GC logs/JFR GC events, and corresponding durations.
3. **How much does GC affect users?** Measure p95/p99 latency, throughput, mutator utilization, STW pauses, and concurrent CPU under production-like conditions.

## 6. Preparing the Test Environment

Before running:

```bash
java -version
javac -version
```

Record **vendor, Java version, OS/architecture, CPU limits, selected GC, and heap options**. Use the same JVM executable for both G1 and Epsilon runs; do not compare Java 11 Epsilon on one machine with Java 25 G1 on another and attribute every difference to GC.

With Java 11, the `javac --release 11` option ensures the example uses Java 11-compatible APIs and classfiles. When running on a newer JDK that supports this target, still state the actual runtime JDK: compiling with target 11 **does not turn a newer runtime into JDK 11**.

### 6.1. Controlling Heap and JVM Options

Example values for a **short demo**:

```text
-Xms128m
-Xmx128m
-Xlog:gc
```

- `-Xms128m`: initial heap size.
- `-Xmx128m`: max Java heap size.
- `-Xlog:gc`: Unified JVM Logging from Java 9+, logging GC activity.
- G1: `-XX:+UseG1GC`.
- Epsilon: `-XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC`.

Keep `-Xms` and `-Xmx` identical across the comparison pair, while recognizing that **identical heap limits do not make everything else identical**. When running inside containers, also account for cgroup limits and native memory outside the Java heap.

**Do not** use legacy Java 8 GC logging flags as a default for Java 11; `-Xlog` is the applicable approach on modern JDKs.

## 7. Java 11 Sample: Real Allocations Without Assuming GC Outcomes

Create **`EpsilonCostDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public final class EpsilonCostDemo {
    private static volatile byte[] last;

    static long gcCount() {
        long total = 0;
        for (GarbageCollectorMXBean gc
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = gc.getCollectionCount();
            if (count < 0) {
                return -1;
            }
            total += count;
        }
        return total;
    }

    public static void main(String[] args) {
        int arrays = args.length > 0
                ? Integer.parseInt(args[0]) : 12000;
        int bytes = args.length > 1
                ? Integer.parseInt(args[1]) : 4096;
        if (arrays <= 0 || bytes <= 0) {
            throw new IllegalArgumentException(
                    "positive values required");
        }

        long beforeGC = gcCount();
        long t0 = System.nanoTime();
        long checksum = 0;

        for (int i = 0; i < arrays; i++) {
            byte[] a = new byte[bytes];
            a[0] = (byte) i;
            last = a;
            checksum += a[0] & 0xff;
        }

        long elapsed = System.nanoTime() - t0;
        long afterGC = gcCount();

        System.out.println("arrays=" + arrays);
        System.out.println("array_payload_bytes=" + bytes);
        System.out.println("requested_payload_bytes="
                + ((long) arrays * bytes));
        System.out.println("checksum=" + checksum);
        System.out.println("last_array_length=" + last.length);
        System.out.println("elapsed_ms="
                + (elapsed / 1000000.0));
        System.out.println("gc_count_delta="
                + (beforeGC >= 0 && afterGC >= 0
                   ? Long.toString(afterGC - beforeGC)
                   : "unavailable"));
    }
}
```

This is a **standalone** program using only APIs available in Java 11. It creates parameterized `byte[]` arrays, writes them to a `volatile` static field so the objects **escape**, and computes a checksum so the work is observable. The loop does not retain all arrays: after the next assignment, the previous array can become unreachable.

### 7.1. Detailed Explanation

1. `arrays`: number of arrays created in the loop; defaults to **12,000**.
2. `bytes`: payload length of each `byte[]`; defaults to **4,096**.
3. `new byte[bytes]`: each iteration requests an array creation and zero-initialization per Java semantics.
4. `a[0] = (byte) i`: varies data to produce a deterministic checksum.
5. `last = a`: the volatile write forces the array reference to have an observable effect, making it harder for JIT to eliminate all allocations as a meaningless benchmark.
6. `checksum += a[0] & 0xff`: treats the byte as unsigned for deterministic arithmetic.
7. `System.nanoTime()`: measures elapsed duration of **the loop section**, not thread CPU time or GC-only time.
8. `gcCount()`: sums collection counts reported by `GarbageCollectorMXBean` instances; returns `-1` if any counter is undefined.
9. The program prints **inputs and checksum** (deterministic) separately from **elapsed_ms/gc_count_delta** (variable).
10. Does not call `System.gc()` to "equalize conditions"; explicit GC introduces another confounding factor and Epsilon does not reclaim memory when it is called anyway.

**Demo correctness:** `last` holds a reference only to **the final array** once the loop finishes. Previous arrays are not kept reachable. Under G1, they can be reclaimed if the collector needs space; under Epsilon, they **are not reclaimed** during the process lifetime, even though they are no longer reachable.

### 7.2. Payload Bytes Differ from Actual Allocated Bytes

With defaults:

```text
12000 * 4096 = 49,152,000 payload bytes
```

This is the **payload byte count requested by the loop**, not exact total Java heap allocation:

- Each array has an **object header**, length metadata, and alignment.
- The JVM/JDK itself may allocate additional objects outside the loop.
- JIT/allocator may have specific behaviors; the `volatile` field keeps allocations observable without turning payload bytes into a whole-process heap measurement.
- `System.nanoTime()` and `ManagementFactory` have overhead; the first query may trigger class loading/JMX initialization.

Therefore, `requested_payload_bytes` **is not** an allocation profiler counter; it is an arithmetic calculation from the parameters and source code.

## 8. Running the Two Comparison Sessions Properly

### 8.1. Compilation

```bash
javac --release 11 -encoding UTF-8 EpsilonCostDemo.java
```

The filename must match the public class. Run in the directory containing `EpsilonCostDemo.class`, or pass `-cp` pointing to the right directory.

### 8.2. G1: Real Reclamation Mechanism

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc EpsilonCostDemo
```

G1 can emit `GC(n) Pause Young ...` lines when it needs to collect. A positive GC count is **not guaranteed** in every environment; it depends on JVM/heap, workload, and measurement timing.

### 8.3. Epsilon: Allocation Without Reclamation

```bash
java -Xms128m -Xmx128m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xlog:gc EpsilonCostDemo
```

On a HotSpot build supporting Epsilon, logs may contain `Using Epsilon` and heap usage messages. **A `[gc] Heap: ... used` line does not prove reclamation occurred**; it may simply be an Epsilon heap statistics notice.

### 8.4. Output: Which Values Are Fixed, Which Values Vary?

The **deterministic portion from Java source**, when running with defaults successfully:

```text
arrays=12000
array_payload_bytes=4096
requested_payload_bytes=49152000
checksum=1526416
last_array_length=4096
```

The program also prints two lines of **non-fixed measured values**:

```text
elapsed_ms=<actual measured duration of the run>
gc_count_delta=<integer or unavailable>
```

Those two lines are **format descriptions**, not fixed stdout. When running with `-Xlog:gc`, JVM log lines may appear before/after application lines, so **do not** compare raw terminal output byte-for-byte.

A **verified sample run** on OpenJDK 24, compiled with `--release 11` and a 128 MiB heap:

| Condition | `requested_payload_bytes` | `checksum` | Example GC Result | Example Elapsed |
| --- | ---: | ---: | --- | --- |
| G1 | 49,152,000 | 1,526,416 | `gc_count_delta=1`, one young GC pause in logs | about 8 ms |
| Epsilon | 49,152,000 | 1,526,416 | `gc_count_delta=0`, logs `Using Epsilon` and heap usage | about 8 ms |

**This is an illustrative run, not a reliable performance benchmark.** Different results on Java 11/other runtimes are normal. Do not infer that G1 and Epsilon are always equal or that Epsilon is always faster. In the sample run, elapsed times were nearly identical even though G1 had a small GC pause; this shows why drawing simple conclusions from a single run is error-prone.

### 8.5. Why `GarbageCollectorMXBean` Is Insufficient for Measuring GC Cost

`GarbageCollectorMXBean.getCollectionCount()` returns the collection count per bean; it can return **-1** if undefined. `getCollectionTime()` returns **approximate accumulated collection elapsed time** (milliseconds) or -1. These are **coarse-grained counters**, not an exact record of every pause or concurrent phase across all collectors.

In addition, the program sums counts across multiple beans; for different collectors, counters may have distinct semantics or cross-related operations. Do not assume total count equals "number of distinct pauses" on every JVM.

To find **pause durations and types**, cross-reference `-Xlog:gc`/JFR GC events. To know **concurrent GC CPU**, you need tools with appropriate thread CPU/runtime analysis. Looking only at `getCollectionTime()` does not yield a complete breakdown.

## 9. Epsilon Will Exhaust the Heap If Allocation Continues

When G1 runs the same workload with enough heap, old arrays become unreachable and are reclaimed. With Epsilon, heap regions used for old arrays **are never returned to the collector for reuse**.

### 9.1. Testing in a Bounded Secondary Process

Only inside a test directory and prepared for process failure:

```bash
java -Xms64m -Xmx64m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xlog:gc EpsilonCostDemo 20000 4096
```

The loop requests roughly **81,920,000 payload bytes**, exceeding the **64 MiB** heap limit even before object headers and runtime allocations. On HotSpot supporting Epsilon where allocations are actually performed, the JVM will exhaust allocation capacity and exit with an error; **no single exception message or exit code is guaranteed** across all JVMs.

This is an **intentional OOME scenario**, not a successful run. Do not run with real data/business logic, and do not configure it like a production service. A memory-limited container or OS OOM killer can kill the process due to memory pressure differently, so distinguish **Java heap OOME** from **OS/cgroup OOM kill**.

### 9.2. Why Is Epsilon Very Different from a Memory Leak?

- Under **G1**, dead objects are collected when GC runs; heap usage rises and falls across cycles.
- Under **Epsilon**, even **unreachable** objects continue occupying their allocated space because **there is no reclamation**.
- Therefore, **continuously rising Epsilon heap usage does not prove an application leak**.
- Conversely, a service with a retained-memory leak under G1 must be investigated via live heap, heap dump/retained graph, object lifetimes, and appropriate GC logs.

Epsilon intentionally creates a **non-reclaiming** condition, so its behavior cannot be used as the definition of a memory leak.

## 10. Distinguishing Allocation Cost from Collection Cost Across Data Sources

| Measurement Source | Answers Well | Does Not Prove by Itself |
| --- | --- | --- |
| `System.nanoTime()` around loop | Wall elapsed time of the code segment | GC-only time, thread-specific CPU |
| `GarbageCollectorMXBean` | Approximate collection count/time per bean | Every pause, concurrent interference, allocation bytes |
| `-Xlog:gc` | Timing, type, duration of logged GC phases/events | Exact total allocation volume |
| `MemoryMXBean.getHeapMemoryUsage().getUsed()` | Heap used at a point in time | Cumulative allocated bytes |
| `com.sun.management.ThreadMXBean` | **Approximate per-thread** allocated bytes when supported by JVM | Whole-system totals or retained bytes |
| **JFR** | GC timeline, allocation events per settings, CPU/threads | Every absolute allocation or zero overhead |
| JMH | Microbenchmarking with harness, warm-up, multiple iterations/forks | Inferring GC overhead from a single score |
| Heap dumps/histograms | Live objects at snapshot, retained references | Allocations that died before the snapshot |
| OS metrics | RSS, page faults, CPU, memory pressure | Automatic breakdown of Java heap vs native vs GC |

### 10.1. `MemoryMXBean`: Heap Used Is Not Total Allocation

```java
long used = ManagementFactory
        .getMemoryMXBean()
        .getHeapMemoryUsage()
        .getUsed();
```

This is a **Java 11 snippet**, requiring `import java.lang.management.ManagementFactory`. It returns heap bytes used **at the moment of measurement**, not how many bytes were allocated across the entire interval. Under G1, GC may reclaim objects before `used` is read. Under Epsilon, `used` usually rises rapidly due to no reclamation; yet even then it is not the exact allocated byte count of a single loop.

### 10.2. `com.sun.management.ThreadMXBean`: Allocated Bytes

On HotSpot builds supporting `jdk.management`, per-thread allocation data can be read. Example **snippet**, not a standalone program:

```java
java.lang.management.ThreadMXBean base =
        ManagementFactory.getThreadMXBean();
if (base instanceof com.sun.management.ThreadMXBean) {
    com.sun.management.ThreadMXBean bean =
            (com.sun.management.ThreadMXBean) base;

    if (bean.isThreadAllocatedMemorySupported() &&
            bean.isThreadAllocatedMemoryEnabled()) {
        long threadId = Thread.currentThread().getId();
        long allocated = bean.getThreadAllocatedBytes(threadId);
        // allocated >= 0 if measurement is valid.
    }
}
```

This is a **JVM-dependent extension API**, not a universal contract across all Java SE implementations; it also requires the `jdk.management` module in the runtime image. `getThreadAllocatedBytes` returns a **per-thread cumulative estimate**, and measurement may be disabled or unsupported. On newer JDKs with virtual threads, verify API semantics per version rather than blindly applying Java 11 guidance to all modern thread models.

To measure **delta allocation** for a loop, take snapshots before and after on the same thread and verify the result is >= 0; do not equate it with array payload length or `heapUsedAfter - heapUsedBefore`.

**Do not use `getCurrentThreadAllocatedBytes()` in code requiring compatibility across all Java 11 builds**, because that convenience method was added across different update releases; use `getThreadAllocatedBytes(Thread.currentThread().getId())` when the extension is supported.

### 10.3. JFR and GC Logs

Java 11 includes built-in JDK Flight Recorder. Start a short recording to analyze GC/CPU, e.g., **command snippet**:

```bash
java -XX:StartFlightRecording=filename=run.jfr,duration=30s,settings=profile -Xms128m -Xmx128m -XX:+UseG1GC EpsilonCostDemo
```

Use this command only when JFR is available and permissions/file paths are valid; the file may be written when the recording ends per policy. For very short programs, `duration=30s` may not produce the desired data before the app exits. For small startup-to-exit tests, use `-XX:StartFlightRecording=filename=run.jfr,dumponexit=true,settings=default` or `jcmd JFR.dump` on a longer-running app.

JFR provides GC and allocation events such as `jdk.GarbageCollection`, `jdk.ObjectAllocationInNewTLAB`/`jdk.ObjectAllocationOutsideTLAB` depending on settings. Do not assume these events record **every single allocation**; profiles/thresholds/sampling vary across JDKs and settings. For specific fields/units, check the actual file schema and JDK.

### 10.4. Java 11-Compatible GC Logging

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc*:file=g1-gc.log:uptime,level,tags EpsilonCostDemo
```

These parameters enable Unified Logging, which can include multiple GC tags/phases. For production, add file rotation and quotas so logs do not fill the disk:

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc*:file=g1-gc.log:uptime,level,tags:filecount=5,filesize=10m EpsilonCostDemo
```

This is a **sample command**: write permissions in the current directory must be valid, and the `filecount/filesize` pattern can be adjusted for volume. Do not interpret Epsilon GC logs as having stop-the-world collections just because output lines carry the `gc` tag; Epsilon can print heap usage statistics.

## 11. Designing Proper Benchmarks: Separating Microbenchmarks and System Benchmarks

`EpsilonCostDemo` shows **how to observe**, yet by itself it is **not** a sufficiently reliable benchmark. To measure performance:

### 11.1. Avoiding Mistakes That Invalidate Benchmarks

- **No warm-up:** JIT has not optimized the code yet; early measurements include class loading and compilation.
- **Measuring only once:** noise from OS scheduler, CPU frequency, page faults, antivirus, and VM background work.
- **Concluding from `System.currentTimeMillis()`:** resolution/semantics are unsuitable for short microbenchmarks; use `System.nanoTime()` for elapsed time.
- **Non-escaping objects:** JIT may eliminate allocations, defeating the measurement goal.
- **Logging inside the hot loop:** I/O cost overshadows allocation.
- **Measuring near Epsilon OOME:** Epsilon memory pressure grows over time, making later iterations non-equivalent.
- **Mixing JVM versions/vendors:** changes JIT/allocator/GC differently; cannot attribute all changes to the collector.
- **Changing `-Xmx` uncontrolled:** different heap sizes alter GC policy, making comparisons unfair.
- **Timing `System.gc()` and claiming real GC cost:** explicit GC does not reflect normal collection policies under load.
- **Running hundreds of iterations in one Epsilon process:** heap only grows with no reset; restart the JVM per fork appropriately.
- **Using heap-used delta as allocation rate:** with a real collector, GC reclamation can make the delta small or negative.

### 11.2. JMH for More Reliable Microbenchmarks

**Java Microbenchmark Harness (JMH)** supports warm-up, measurement iterations, forks, blackholes, and profiler hooks. It helps reduce JIT skew and measure small operations, yet **still does not automatically separate allocation cost from GC cost** if the measurement design is flawed.

A JMH plan needs:

1. Identify the exact method being benchmarked.
2. Use `Blackhole` or valid escape mechanisms so work is not eliminated.
3. Measure allocation using profilers/ThreadMXBean/bounded JFR alongside the score.
4. Sufficient warm-up and multiple forks, **each fork being a fresh JVM**.
5. Ensure each Epsilon fork has **a heap budget large enough for total allocations of both warm-up + measurement**; if it OOMEs, reduce work/fork or raise heap in a controlled way rather than deleting the warm-up phase to fit the heap.
6. Keep JVM/flags/workload identical when swapping collectors, and examine variance/confidence intervals.
7. Observe GC counts and pause logs alongside scores.

**Note:** JMH is a **library/harness requiring an external dependency**, not part of the Java standard library. This lesson prioritizes dependency-free samples; when using JMH in practice, configure build/Maven/Gradle and plugins for your current JDK/JMH version.

### 11.3. System Benchmarks for Real Applications

After microbenchmarking, measure **end-to-end** at representative throughput and load:

- p50/p95/p99 request latency, error rate, throughput.
- CPU usage and GC worker CPU time (if supported by tooling).
- GC pause time distribution, collection count, memory reclaimed, old-gen pressure.
- Allocation rate and live set after GC.
- Heap/committed/native memory, RSS, page faults, and container limits.
- JIT warm-up, class loading, background threads, storage/network.
- Number of runs and standard deviation/confidence intervals rather than a single score.

Epsilon is suitable only if the workload completes before the heap runs out. It is **not** a good test configuration for a server load test lasting hours without bounded allocation.

## 12. Common Observation Cases and Interpretation

### Case A: G1 Has Many Young GCs, Epsilon Does Not Collect

**Observation:** same array-allocation loop; G1 logs show `Pause Young`, Epsilon logs show only `Using Epsilon`/heap usage, and Epsilon's elapsed time is still non-zero.

**Interpretation:** the loop still performs allocation and initialization; G1 young pauses are **part** of G1's cost. You cannot attribute the entire elapsed difference solely to pauses, because allocators, barriers, JIT, and memory layout also differ.

### Case B: Epsilon Runs Slower in a Trial

**This can happen.** If Epsilon has to commit many new pages, experiences high heap pressure, poor cache locality, or OS scheduler noise, elapsed time can exceed G1. This **does not** prove "GC makes programs faster" under all conditions; it indicates the measurement needs re-analysis for uncontrolled variables.

### Case C: G1 `gc_count_delta=0` During the Loop

**Does not** mean allocation is free; the heap may simply be large enough or GC occurred outside the MXBean reading window. If no GC occurred during the measured window, you still measured allocation + application work. Use GC logs/timestamps to verify events and view the full process lifecycle.

### Case D: Epsilon OOMEs Before Producing Results

The program lacked enough heap to finish allocation. **Never** compare the elapsed time of a failed OOME run against a successful G1 run. Comparisons are meaningful only when both complete **the exact same business work**; the OOME run illustrates heap exhaustion, not performance.

### Case E: High Allocation Rate but Low Heap After GC

Objects may be very short-lived and reclaimed by the collector. This may represent **allocation churn**, consuming GC work or memory bandwidth, though not yet a retained-memory leak. Inspect GC pressure and p99 latency to decide whether to optimize.

### Case F: Live Heap Grows Long-Term Under G1

When the live set keeps rising after full/major GCs or steady intervals, investigate retained references, caches, queues, and resource lifecycles. Epsilon cannot help diagnose leaks because it **deliberately does not reclaim**, making the heap rise even for leak-free apps.

## 13. TLB, TLAB, Memory Bandwidth, and Barriers: Overlapping Cost Groups

### 13.1. TLAB and Fast Allocation

In HotSpot, many small objects are allocated inside a **TLAB**. While a thread has space remaining, allocation can be nearly as fast as bumping a pointer and zero-initializing per runtime mechanisms. However:

- TLAB refills require interacting with the allocator/heap policy.
- Object headers/alignment and initialization still incur cost.
- Writing data after allocation can trigger cache writes.
- Special, very large, or TLAB-unsuitable allocations take different paths.

**Epsilon also has allocator/TLAB behavior.** Do not assume Epsilon eliminates TLABs or makes every allocation as slow as calling `malloc` every time; that is an inaccurate model.

### 13.2. Write Barriers Belong to Collector Overhead Yet Appear on the Mutator Path

For example, when an object field is updated, a collector may need to update metadata (such as card tables/remembered sets) to track references across regions/generations. Part of that cost occurs **directly on application threads**, without creating a separate GC pause. It sits between the concepts of **allocation path** and **collection bookkeeping**.

Thus, any measurement attempting to separate "pure allocation cost" from "GC-related mutator overhead" must define specifically **which components** belong to each group; Epsilon does not provide a single standard decomposition.

### 13.3. Epsilon and Non-Equivalent Heap State

In G1, dead objects are reclaimed and heap regions are reused, affecting cache/memory locality. In Epsilon, the allocation pointer advances continuously toward the end of the heap. The same loop may touch different physical pages, causing different page faults and cache behavior. **Same `-Xmx` does not mean same heap state millisecond by millisecond.**

## 14. Using Measurement Data to Guide Code Optimization

The end goal is not finding out "how bad GC is", but reducing user-visible latency and infrastructure cost.

### 14.1. When Allocation Cost Is the Primary Problem

Signs:

- Very high allocation rate and poor throughput **even without significant GC pauses**.
- CPU profile points to object construction, array zeroing, and serialization/formatting.
- Heavy memory bandwidth/cache misses in array/buffer-processing workloads.
- Low GC count yet an allocation-heavy hot loop still dominates CPU.

Remediation:

- Remove unnecessary allocations on hot paths.
- Use controlled stream/buffer reuse when semantically valid and free of data races.
- Avoid creating unnecessary temporary Strings/collections inside loops.
- Pick suitable data structures and re-measure after optimizing.
- Do not indiscriminately pool every small object: object pooling can increase contention/retention and make GC harder.

### 14.2. When Collection Cost Dominates

Signs:

- GC logs/JFR show many long pauses coinciding with p99 latency spikes.
- Mutator time/throughput drops when the collector works under heap pressure.
- Heap utilization, old-gen occupancy, and live set force frequent collector runs.
- GC workers consume substantial CPU during peak load.

Remediation:

- Reduce allocation rate and unnecessary **retention** where applicable.
- Review heap sizing and pick a GC algorithm matching SLAs and the current JDK.
- Check object lifetimes, unbounded caches/queues, and genuine memory leaks.
- Check CPU contention; a concurrent collector can improve pauses while adding other CPU overhead.
- Re-measure throughput, p95/p99, and memory footprint before accepting tuning changes.

### 14.3. Never Change Business Semantics Just to Reduce Allocations

A "zero-allocation" optimization can alter thread safety, result ordering, buffer lifetimes, or cause data overwrites. Every optimization must preserve program correctness and regression tests, not just yield a prettier microbenchmark score.

## 15. Repeatable A/B Experiment Playbook

| Step | Action | Evidence to Keep |
| --- | --- | --- |
| 1. Freeze code | Identical `EpsilonCostDemo.class` build or application artifact | Build hash, source/commit |
| 2. Freeze runtime | Identical JDK/vendor, CPU/memory limits, OS | `java -version`, flags |
| 3. Pick workload | N loops, array size, short enough for Epsilon | Inputs, checksum, success |
| 4. Pick heap | Identical `-Xms/-Xmx`; enough for Epsilon to finish | Heap size, logs |
| 5. G1 baseline | Multiple runs/forks, controlled warm-up | elapsed, GC logs, p95/p99 |
| 6. Epsilon control | Multiple **fresh JVMs**, no accumulated heap reuse | elapsed, used heap, no GC reclaim |
| 7. Analyze GC | Correlate pause/concurrent activity with app timing | GC logs/JFR, CPU |
| 8. Analyze allocation | Thread allocation counters/JFR or suitable tool | Allocated bytes/rate |
| 9. Check noise | JIT, TLAB, CPU throttling, page faults, OS scheduling | Profiling/host metrics |
| 10. Conclude | State hypothesis, confidence, limitations | Reproducible report |

**Warning on run ordering:** running G1 10 times followed by Epsilon 10 times can be skewed by CPU thermals or changing machine load over time. Randomize or interleave independent runs, while ensuring each run does not reuse uncontrolled state.

**Warning on JIT warm-up:** Because Epsilon does not reclaim, you cannot warm up infinitely inside one JVM. Account for total allocations across the whole fork including warm-up; if it does not fit in the heap, shorten the workload or use an appropriate harness/forks and state the limits rather than comparing a warmed-up side against an unwarmed side.

## 16. Common Misconceptions

| Misconception | Why Wrong? | Right Practice |
| --- | --- | --- |
| "Without GC, allocation is free" | Allocator/zeroing/cache/heap still have costs | Measure allocation path separately |
| "Epsilon doesn't create objects" | Epsilon **still allocates** | Epsilon only skips reclamation |
| "Epsilon faster = exact GC cost" | Different allocator/barriers/JIT/heap state | Treat as a control experiment, do not subtract directly |
| "No GC means it never pauses" | JVM still has JIT, safepoints, OS pauses | Measure actual latency |
| "Epsilon heap growth is a memory leak" | No reclamation even when objects die | Use retained/live heap analysis |
| "GC count=0 means allocation rate=0" | Two different counters | Measure allocation bytes/rate |
| "Total array payload = total allocated heap" | Missing headers/alignment/JVM allocations | Use appropriate profilers/counters |
| "Heap used delta = allocated bytes" | GC may reclaim before snapshot | Measure cumulative allocation |
| "Every `new` in source allocates on heap" | JIT may scalar-replace or eliminate | Ensure escape/observability, benchmark properly |
| "Changing heap size doesn't affect fairness" | GC policy/page faults change | Control `-Xms/-Xmx` |
| "Run Epsilon longer to be sure" | Heap accumulates until OOME | Short, bounded runs and fresh JVMs |
| "JMH automatically isolates exact GC overhead" | Score combines many components | Design workload + profiler + analysis |
| "Use `System.gc()` as a baseline" | Explicit GC is another intervention | Observe GC under realistic load |
| "One measurement is enough" | Noise/JIT/OS make single runs random | Warm-up, forks, statistics |
| "All GC time is STW" | Concurrent GC and barriers also spend CPU | Analyze pauses + concurrent + mutator |
| "`gc` line in Epsilon logs = collection ran" | Epsilon logs heap usage reports | Distinguish logging vs reclamation |
| "Epsilon is always good in production" | No reclaim, OOME inevitable with cumulative allocation | Use only if lifecycle/heap budget are proven |
| "HotSpot options work on every JVM vendor" | `-XX` is not portable | Check exact runtime/options |

## 17. Practice Exercises and Answers

**Exercise 1.** Java creates 12,000 arrays, each with a 4,096-byte payload. What is `requested_payload_bytes`?

**Answer:** `12000 * 4096 = 49,152,000` payload bytes. That figure **does not** include object headers, alignment, or JVM/JDK allocations.

**Exercise 2.** Epsilon runs the array-creation loop with `gc_count_delta=0` yet takes 8 ms. Is that a contradiction?

**Answer:** No. Epsilon still allocates, zero-initializes arrays, runs the loop, and interacts with caches/memory/OS. Zero GC collections does not mean zero work.

**Exercise 3.** G1 takes 10 ms and Epsilon takes 8 ms across two processes. Can you conclude G1's GC took exactly 2 ms?

**Answer:** No. The two collectors differ in allocators/barriers/heap state; JIT/OS add noise. Use GC logs/JFR and repeated benchmarks to determine impact rather than taking the difference as exact.

**Exercise 4.** Why can G1 end up using less heap than Epsilon after the loop even though both run the exact same source?

**Answer:** G1 can reclaim old unreachable arrays; Epsilon cannot. The difference in heap used does not by itself prove an application leak.

**Exercise 5.** Does `GarbageCollectorMXBean.getCollectionTime()` always equal total pause time seen by users?

**Answer:** No. It is an approximate cumulative collection elapsed time per bean, may be incomplete/differ in semantics, and does not automatically distinguish concurrent from STW work. Logs/JFR/latency measurements are needed.

**Exercise 6.** You enable Epsilon in a continuously allocating service and double `-Xmx`. Does that permanently solve OOME?

**Answer:** No. It only increases the budget before exhaustion; memory is never reused. For long-lived services, use a real reclaiming collector.

**Exercise 7.** A benchmark executes millions of `new Object()` calls, but JIT eliminates all allocations. Does the score measure the allocation path accurately?

**Answer:** No. You need a way to ensure allocations are observed, such as reference escape or a harness `Blackhole`, paired with verification of allocated bytes.

**Exercise 8.** Should you use heap-used delta instead of allocation rate when G1 collects continuously?

**Answer:** No. The delta is just the difference in heap used at two snapshots and can be near zero when many objects have been reclaimed. Use thread allocation counters/JFR/profilers appropriately.

**Exercise 9.** Why should each Epsilon trial run on a fresh JVM when running multi-trial benchmarks?

**Answer:** Epsilon does not reclaim, so heap used accumulates; later trials do not start in an equivalent state. A fresh JVM bounds heap state variance and prevents unexpected OOME, though warm-up must still be managed.

**Exercise 10.** Under Epsilon you observe zero GC pauses, yet application p99 remains high. What should you inspect next?

**Answer:** CPU contention, JIT compilation, blocking I/O, locks, page faults, heap commit, kernel scheduling, logging, business work, and allocation/zeroing outside GC.

## 18. Checklist for Writing Result Reports

- [ ] Distinguished **allocation**, **collection**, and **live heap/retention**?
- [ ] Stated that Epsilon does not reclaim and will exhaust the heap if allocation continues?
- [ ] Fixed JVM vendor/version, OS, CPU limits, heap flags, and inputs?
- [ ] Verified both runs completed the same workload without OOME?
- [ ] Verified application/logic output matched, not just timing differences?
- [ ] Included `-Xlog:gc` evidence of GC/heap usage and the actual collector used?
- [ ] Recorded measured duration as wall elapsed time, not mislabeled as GC-only time?
- [ ] Analyzed STW pauses and concurrent GC where applicable?
- [ ] Measured cumulative allocated bytes/rate instead of substituting heap-used delta?
- [ ] Explained JIT/escape analysis/TLAB/zeroing and verified actual allocation?
- [ ] Included warm-up, forks/fresh JVMs, multiple trials, and noise control?
- [ ] Ensured Epsilon had enough heap budget for all warm-up + measurement?
- [ ] Avoided misinterpreting JFR events/logs as an exact allocation census?
- [ ] Kept legacy GC flags or unsupported JVM features out of Java 11 configurations?
- [ ] Stated limitations in the conclusion, avoiding claiming an "exact GC overhead" from just two timings?

## 19. Quick Summary and References

**Three-layer model:**

```text
Object creation: allocation path + initialization + application logic
        |
        v
Objects live / die by references
        |
        +--> G1: can reclaim unreachable objects upon collection
        |
        +--> Epsilon: no reclamation, heap used accumulates until OOME
```

**Key takeaway:** Epsilon provides a **non-reclaiming negative/control case** to show that applications still pay allocation and memory costs. Real GC involves pauses, concurrent work, barriers, and indirect effects. **The timing difference between Epsilon and G1 is not an exact GC cost measurement**; it must be combined with allocated bytes, GC logs/JFR, repeated benchmarks, and user-visible latency.

**Official sources still applicable to modern JDKs:**

- [OpenJDK JEP 318 — Epsilon: A No-Op Garbage Collector](https://openjdk.org/jeps/318): goals, no-op reclamation, performance testing, memory pressure.
- [Oracle JDK 11 Release Notes — JEP 318](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html): Epsilon as an experimental no-op collector and use cases.
- [Oracle Java SE 11 — Java launcher/GC options](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-XX:+UseG1GC`, `-Xms`/`-Xmx`, JVM options.
- [Oracle Java SE 11 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collection count and approximate collection time.
- [Oracle Java SE 11 — `MemoryUsage`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryUsage.html): used/committed/max.
- [Oracle Java SE 11 — `com.sun.management.ThreadMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): per-thread allocated bytes, JVM-dependent.
- [OpenJDK JEP 158 — Unified JVM Logging](https://openjdk.org/jeps/158): `-Xlog` used from Java 9+.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR integrated into OpenJDK 11 for JVM event analysis.
- [OpenJDK JMH](https://github.com/openjdk/jmh): microbenchmark harness, warm-up, and forks.
- [Oracle Java SE 25 — Java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): currently documented JVM options, for checking differences when upgrading.