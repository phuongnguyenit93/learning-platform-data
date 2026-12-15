# Java 11+ — Epsilon and Measurement: Sizing the Heap by Cumulative Allocation

## 1. The Problem: A Heap That Looks Empty by Live Set Can Still Fill Up Under Epsilon

**Epsilon GC** is HotSpot's *no-op* garbage collector, introduced in Java 11 via **JEP 318 — Epsilon: A No-Op Garbage Collector (Experimental)**. Epsilon can **allocate on the Java heap, yet performs no reclamation of unreferenced objects**. In this model, every heap byte spent creating an object **is never reused via garbage collection** during the same process lifetime.

Consequently, the condition for a task to finish under Epsilon **differs** from what suffices for a reclaiming collector:

- For **G1, ZGC, Parallel GC**: you need enough room for **live objects, headroom, and allocation pressure**, while GC reclaims dead objects.
- For **Epsilon**: you need enough room for **all Java-heap allocations that actually occur from JVM startup until exit**, regardless of whether most objects quickly become garbage.

Imagine a service processing 12,000 messages. Each message creates a 4 KiB array, while the application retains only the 64 most recent arrays in a ring buffer. At the end, the payload of retained arrays is just **262,144 bytes**; however, **cumulative allocated payload is 49,152,000 bytes**, excluding headers, alignment, and runtime allocations. Epsilon **does not reclaim** arrays that once sat in the ring and were later overwritten.

**Learning objective:** budget `-Xmx` by cumulative allocation, understand the differences between **allocated**, **retained**, and **used/committed**, verify via a real runnable Java 11 program, and apply Epsilon within its proper scope—**benchmarks, short-lived bounded jobs, memory-budget tests**—rather than as a default GC for unbounded-lifetime servers.

## 2. Current Status and How to Enable Epsilon

Epsilon was added in **JDK 11** and remains available in modern HotSpot builds that include the feature, though still marked **experimental**. It is neither a collector removed from newer JDKs nor a general choice for long-running production applications.

Enabling Epsilon (on supporting JVMs):

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms96m -Xmx96m -Xlog:gc=info \
  EpsilonBudgetDemo 12000
```

**The experimental unlock flag must precede the Epsilon flag.** On Windows PowerShell, the same command can be written on one line:

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms96m -Xmx96m -Xlog:gc=info EpsilonBudgetDemo 12000
```

To run `EpsilonBudgetDemo`, create and compile it as shown in Section 8. It is not a built-in JDK class name.

Distinguish clearly:

| Option | Reclaims Java Heap? | Meaning |
| --- | --- | --- |
| **Epsilon GC** | **No** | Measure cumulative allocations / benchmark bounded workloads. |
| **G1** | Yes | General-purpose collector for many server workloads. |
| **Generational ZGC** | Yes | Collector focused on short GC pauses and concurrent work. |
| **Heap dump** | Not a GC | Snapshot of retained objects at a point in time. |
| **JFR allocation profiling** | Not a GC | Records events to analyze allocation hot spots. |
| **GraalVM Native Image `--gc=epsilon`** | No-op collector of the native-image runtime | A **native image build-time** flag, not a substitute for HotSpot `-XX:+UseEpsilonGC`. |

**`-Xmx` is the Java heap limit**, not the total RAM/JVM process limit. Epsilon can push the Java heap to `-Xmx` and throw `OutOfMemoryError` even when a reclaiming GC runs smoothly at that exact heap size.

## 3. Four Quantities to Keep Strictly Separate

| Quantity | Symbol | Definition |
| --- | --- | --- |
| **Live set** | `L(t)` | Objects still reachable from GC roots at time `t`. |
| **Cumulative allocation** | `A(t)` | Total footprint of objects **actually allocated on the Java heap** over the chosen interval, including early-dying objects. |
| **Heap used/occupancy** | `U(t)` | Heap memory consumed according to JVM/collector metrics; may not update byte-by-byte. |
| **Heap max** | `H_max` | JVM heap ceiling, primarily governed by `-Xmx`. |

With a normal GC, `U(t)` **can drop** after collection as dead object regions are reused. With Epsilon, **there is no reclamation**, so `U(t)` approaches **total footprint consumed**; once too little room remains to allocate new objects, the program stops due to out-of-memory.

Example with 12,000 4 KiB arrays:

```text
Iterations                      12,000
Bytes of payload per array       4,096
Cumulative array payload    49,152,000 bytes
References still kept               64
Retained array payload         262,144 bytes
```

**Cumulative payload** is not **total actual heap bytes**: there are also array headers, object alignment, TLAB waste, the ring buffer, runtime allocations, classloading, JIT, and other objects. Never treat `String.length()`, `byte[].length`, or `request payload size` as the final measurement of heap footprint.

### Illustration of the Difference Between the Two Collectors

```text
Time ------------------------------------>

G1 / reclaiming collector:
Allocate → objects die → GC reclaims → keep allocating

Epsilon:
Allocate → objects die → NO RECLAIM → keep allocating
                                         |
                                         v
                              used nears -Xmx limit
                                         |
                                         v
                              OutOfMemoryError / exit
```

Even though `objects die` may be true in both cases (no Java references remain), **Epsilon has no mechanism to return heap space to availability**. Assigning `obj = null` does not lower `U(t)` under Epsilon.

## 4. What Formula Should Be Used to Budget the Heap?

A budgeting model you can use:

```text
H_required ≈ H_baseline
           + A_total_after_baseline
           + H_extra_for_variance

H_target = (H_baseline + A_total_after_baseline)
           × (1 + margin_ratio)
```

Where:

- `H_baseline`: heap already used at the start of measurement, e.g., after JVM and framework initialization. If budgeting **from JVM startup**, fold startup allocations into `A_total` and do not double-count them.
- `A_total_after_baseline`: all **Java-heap allocations** from the checkpoint until **process exit**, including background threads, libraries, retries, schedulers, logging, serialization, and shutdown.
- `margin_ratio`: safety buffer for uncertainty, bursts, variance across runs/JDKs, TLAB/alignment, estimation error, and peak load.
- `H_target` is an estimate that must be **verified by real testing**, not a bound the JVM guarantees automatically.

When the allocation rate over time is known:

```text
A_total(T) ≈ ∫ from 0 to T [allocation_rate(t)] dt

If the rate is steady:
A_total ≈ rate_bytes_per_second × duration_seconds
```

**Never use "live heap after GC" as `A_total`.** Live heap and allocation rate measure two different things.

### 4.1. Example Budget Estimate for a Finite Job

Suppose a job runs for at most 180 seconds:

- Average Java-heap allocation rate during key phases: **40 MiB/s**.
- Baseline heap prior to those phases: **320 MiB**.
- Assumed safety margin: **25%**.

```text
A_work = 40 MiB/s × 180 s        = 7,200 MiB
H_base + A_work                  = 7,520 MiB
H_target = 7,520 MiB × 1.25      = 9,400 MiB
                                 ≈ 9.18 GiB
```

The result **9,400 MiB** holds only under **the illustrative assumptions**. In practice, burst allocation rates, retries, startup/termination work, multiple threads excluded from the 40 MiB/s figure, or CI instrumentation increasing allocations will demand a larger heap.

There is no mandatory **25% safety margin** rule. Each project must pick a margin based on workload distributions, OOME risk, and memory capacity. If total allocation **has no finite upper bound**, Epsilon cannot be guaranteed to run indefinitely with any finite `-Xmx`.

### 4.2. Estimating by Object Type

```text
A_object_groups ≈ Σ_i (count_allocated_i × actual_footprint_i)
                + runtime/framework allocations
```

`count_allocated_i` is the number of **allocations performed**, not the number of instances remaining in a collection or cache. `actual_footprint_i` is the heap object size including headers, alignment, and fields; for arrays, it is more than the raw data size.

**Do not hard-code every Java object header as always 12 or 16 bytes**: layouts and compressed references/class pointers can differ by JDK/architecture, and modern JDKs also introduce changes related to **compact object headers**. Use an object-layout measurement tool suited to the target VM when detailed estimates are needed.

### 4.3. Estimating by Request or Batch

```text
A_requests = N_requests × bytes_allocated_per_request

H_required ≈ startup + A_requests + A_background
           + A_retry + A_shutdown + margin
```

Illustrative example: each request allocates 500 KiB, and a job processes 10,000 requests before exiting. The requests portion alone generates about **4,882.8125 MiB ≈ 4.77 GiB** of allocations, even if every request drops all Java references immediately upon completion.

If two workers share the same JVM, allocations from both must be summed, even if each worker retains only a few objects at the end. When tasks retry, each attempt can also create new Java objects; allocation cost does not vanish just because an attempt failed.

## 5. From When Should "Cumulative" Be Measured?

There are two valid starting points, which **must not be mixed**:

**From JVM start:** counts startup/warmup, classloading, framework init, all requests, background work, and shutdown. This model fits predicting total process runtime before OOME.

**From a post-warmup checkpoint:** measures `H_baseline` at the checkpoint, then adds all allocations **after the checkpoint**. Be sure not to forget that the JVM already consumed part of the heap before the checkpoint and Epsilon never reclaimed it.

A very common omission: a profiler measures allocation rate only inside the **business loop** while missing:

- JVM bootstrap, application framework, dependency injection;
- Thread pools, executors, class loaders, JIT, and management APIs;
- JSON encoding/decoding, object mapping, logging/metrics;
- Retries, exception paths, error reporting;
- Background timers, scheduled tasks, health checks;
- Input data with varying cardinality and lengths;
- Allocations during cleanup, flushing, and shutdown hooks.

Epsilon makes no distinction between "your objects" and "framework objects" when allocating Java heap. `-Xmx` must cover **every actor inside the process**.

## 6. TLB, TLAB, Alignment, and JIT Cause Estimates to Diverge from Theory

Accuracy from a single `N × size` multiplication is limited:

- **Object/array headers:** Java arrays have headers/lengths; footprint exceeds `array.length`.
- **Object alignment:** sizes are rounded to VM alignment boundaries.
- **TLAB (Thread Local Allocation Buffer):** multiple threads hold private allocation buffers; slack/waste occurs when allocating blocks without reusing leftover gaps.
- **Allocator/VM overhead:** class initialization, references, management APIs, string formatting, runtime allocations, and thread metadata.
- **JIT optimization:** escape analysis/scalar replacement can eliminate non-escaping allocations; you cannot simply count `new` keywords in source code as physical objects.
- **Concurrency:** threads also create objects for synchronization, collections, stack-trace metadata, or libraries, affecting total allocations.
- **Heap usage counter resolution:** `getUsed()` and logging may update in coarse increments rather than byte-by-byte instantaneously in Epsilon.

A serious test requires **independent measurement sources**: work counters, `MemoryMXBean`, Epsilon heap occupancy logs, and a suitable allocation profiler. **Do not** invent a fixed header number and call it actual heap used across all VMs.

## 7. Java 11 APIs for Measuring Heap at Checkpoints

Java provides `MemoryMXBean`:

```java
MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
long used = memory.getHeapMemoryUsage().getUsed();
long committed = memory.getHeapMemoryUsage().getCommitted();
long max = memory.getHeapMemoryUsage().getMax();
```

This is a **snippet** (requires importing `java.lang.management.MemoryMXBean` and `ManagementFactory` inside a method). Three quantities:

| API | Interpretation |
| --- | --- |
| `getUsed()` | Heap bytes the JVM reports in use according to collector semantics. |
| `getCommitted()` | Committed heap bytes; may exceed used. |
| `getMax()` | Heap limit if provided by the JVM, typically related to `-Xmx`. |

**Before/after measurement does not automatically yield total object allocation bytes:**

- Other allocations may run concurrently between checkpoints.
- Calling management APIs itself may allocate objects.
- A reclaiming collector may run GC between the two checkpoints, making the delta negative or smaller than actual cumulative allocation.
- Epsilon **does not reclaim**, so the used delta correlates more closely with allocations, yet still reflects TLAB/implementation details and counter granularity.
- For individual requests on a multi-threaded server, a **process-wide** delta cannot automatically be attributed per request.

`Runtime.getRuntime().totalMemory() - freeMemory()` also gives an approximation of used heap, though semantics/updates may differ from `MemoryMXBean` by VM. Do not mix the two counter sources as if strictly synchronized. Record the JVM/version/flags and apply a consistent measurement method.

## 8. Complete Java 11 Example: EpsilonBudgetDemo.java

We build a program with clear testing intent:

1. Accept a valid iteration count via command line.
2. On each iteration, create a `byte[4096]`, write the first byte, and store it into a `byte[64][]` ring.
3. Overwritten arrays in the ring become unreachable from the ring.
4. Store the final ring into a `volatile` field so the result remains used.
5. Report iteration count, cumulative payload bytes, retained array count, and retained payload.
6. Read `heap-used-before`/`after` from `MemoryMXBean` and report a boolean indicating whether it increased.

No network access, no secrets written, no dependencies outside the JDK.

### 8.1. Complete Source Code

Save as **`EpsilonBudgetDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

public final class EpsilonBudgetDemo {
    private static final int ARRAY_BYTES = 4096;
    private static final int RETAIN = 64;
    private static volatile byte[][] retained;

    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: EpsilonBudgetDemo <iterations>");
        }
        int iterations = Integer.parseInt(args[0]);
        if (iterations <= 0 || iterations > 100000) {
            throw new IllegalArgumentException(
                    "iterations out of supported range");
        }

        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        long usedBefore = memory.getHeapMemoryUsage().getUsed();

        byte[][] ring = new byte[RETAIN][];
        for (int i = 0; i < iterations; i++) {
            byte[] data = new byte[ARRAY_BYTES];
            data[0] = (byte) i;
            ring[i % RETAIN] = data;
        }
        retained = ring;

        long usedAfter = memory.getHeapMemoryUsage().getUsed();
        int held = Math.min(RETAIN, iterations);
        long payload = Math.multiplyExact(
                (long) iterations, ARRAY_BYTES);
        long heldPayload = Math.multiplyExact(
                (long) held, ARRAY_BYTES);

        System.out.println("iterations=" + iterations);
        System.out.println("payload-bytes-cumulative=" + payload);
        System.out.println("retained-arrays=" + held);
        System.out.println("retained-payload-bytes=" + heldPayload);
        System.out.println("heap-used-before-bytes=" + usedBefore);
        System.out.println("heap-used-after-bytes=" + usedAfter);
        System.out.println("heap-used-increased=" +
                (usedAfter > usedBefore));
    }
}
```

**Design notes:**

- `Math.multiplyExact` performs overflow-checked arithmetic rather than silently wrapping negative.
- `byte[4096]` generates sufficient allocation pressure without needing files or real requests.
- `ring[i % RETAIN]` retains only 64 references; replaced elements are no longer reachable from the ring.
- `retained` is marked `volatile` so the ring escapes to a field, reducing the risk of the test being optimized into a no-op.
- The four allocation/payload lines are deterministic for a given input; **do not** hard-code `heap.used` numbers across all JDKs.
- The JVM creates other objects and can change object layout/JIT, so the `iterations` counter is not a process-wide allocation profiler.

### 8.2. Compile and Run with Epsilon

Requires JDK 11 or later with HotSpot Epsilon:

```bash
javac -encoding UTF-8 --release 11 EpsilonBudgetDemo.java
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms96m -Xmx96m -Xlog:gc=info \
  EpsilonBudgetDemo 12000
```

**Deterministic application output lines:**

```text
iterations=12000
payload-bytes-cumulative=49152000
retained-arrays=64
retained-payload-bytes=262144
```

The `heap-used-before-bytes`/`heap-used-after-bytes` lines are runtime measurements; they can change across versions/OSes/runs. Simply verify these values are reasonable and **do not multiply `N*4096` and claim it must equal `heap.used` exactly**.

### 8.3. Actual Measurements from One Run

Compiled with `javac -encoding UTF-8 --release 11` and run on **Azul OpenJDK 24.0.2**. With Epsilon `-Xms96m -Xmx96m`, one run produced **exact stdout**:

```text
iterations=12000
payload-bytes-cumulative=49152000
retained-arrays=64
retained-payload-bytes=262144
heap-used-before-bytes=1887992
heap-used-after-bytes=53339568
heap-used-increased=true
```

**This is observed output from that specific run, not expected exact output for every machine.** `1887992` and `53339568` change when JVM/provider/JIT/runtime allocations vary. `iterations`, `payload-bytes-cumulative`, and `retained-...` derive directly from source code and are stable when the run completes.

**Interpreting heap growth:**

```text
Heap used before               1,887,992 bytes
Heap used after               53,339,568 bytes
Heap used increase            51,451,576 bytes
Total array payload           49,152,000 bytes
Retained array payload           262,144 bytes
```

The increase exceeds the payload due to object headers, alignment, TLAB/VM overhead, and auxiliary allocations. Do not interpret the difference as strictly "the header of each `byte[]`" because it also includes other allocations.

## 9. Comparing with G1: Same Workload, Heap Can Be Reused

Using the same Java source and 96 MiB heap limit, but selecting a reclaiming collector:

```bash
java -XX:+UseG1GC -Xms96m -Xmx96m -Xlog:gc=info \
  EpsilonBudgetDemo 12000
```

One run on the same Azul OpenJDK 24.0.2 produced this log and output:

```text
[0.006s][info][gc] Using G1
[0.046s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 48M->1M(96M) 0.684ms
iterations=12000
payload-bytes-cumulative=49152000
retained-arrays=64
retained-payload-bytes=262144
heap-used-before-bytes=2212632
heap-used-after-bytes=2867992
heap-used-increased=true
```

**This is a log from a single run**, not a promise that G1 will always end at `2,867,992 bytes`. The key part is `GC(0) Pause Young ... 48M->1M`, showing the collector reclaimed many unreachable Java-heap objects. With the same source and payload, Epsilon lacks that reclamation phase.

**Do not infer from final `heap.used` that G1 is faster or has higher throughput than Epsilon.** For a reclaiming collector, CPU/pause/throughput require separate benchmarking; Epsilon may reduce GC interference in a short job at the expense of memory consumption and OOME risk.

## 10. Under-Budgeting: Controlled OutOfMemoryError Testing

Lower the heap from 96 MiB down to **16 MiB** while keeping **12,000 arrays × 4096 bytes**:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms16m -Xmx16m -Xlog:gc=info \
  EpsilonBudgetDemo 12000
```

This is an **expected-failure test** in a separate JVM—never run this in a production process. Array payload alone totals **49,152,000 bytes**, exceeding 16 MiB before runtime overhead; because Epsilon does not reclaim, it cannot finish the loop.

Excerpt of observed output:

```text
[0.006s][info][gc] Using Epsilon
...
[0.037s][info][gc] Heap: 16384K reserved, 16384K (100.00%) committed, 16375K (99.95%) used
Terminating due to java.lang.OutOfMemoryError: Java heap space
```

In that test, the JVM **exited with exit code 3**. The number **3 must not be treated as an Epsilon API contract** across all JDKs/OSes. What CI should verify is a **non-zero exit code** along with appropriate evidence of heap exhaustion/expected OOME.

### 10.1. `ExitOnOutOfMemoryError`

On tested HotSpot Epsilon builds, Epsilon **defaults to terminating the JVM upon OOME** unless configured otherwise; the related HotSpot flag is **`-XX:+ExitOnOutOfMemoryError`**. Check exact default/exit-code behavior on the target VM/vendor. **Do not** write `catch (OutOfMemoryError)` and assume you can recover and keep allocating—once Epsilon exhausts the heap, dead objects never produce new free space.

If you need to test OOME, run the program in a **child process** and let the parent test runner check the exit status and logs. An `OutOfMemoryError` treated as a "test pass" in an explicit expected-failure case **is not** an error permissible to ignore in a business application.

### 10.2. Why Can `System.gc()` Not Rescue Epsilon?

`System.gc()` is a GC hint at the Java API level, not a command forcing HotSpot to reclaim a specific number of bytes. Epsilon is a **no-op collector** with no mechanism to reclaim heap even after references disappear. **Do not** try to fix Epsilon OOME with `System.gc()`, forced full GCs, setting variables to `null`, or waiting a few seconds.

If a workload must run long-term and continue allocating, use a **reclaiming collector** (such as G1/ZGC), reduce allocations, or split the job into bounded, controlled processes instead of trying to turn Epsilon into a normal GC.

## 11. Reading Epsilon GC Logs Without Misinterpreting Them

Executed example:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC \
  -Xms96m -Xmx96m -Xlog:gc=info \
  EpsilonBudgetDemo 12000
```

Excerpt of actual observed lines:

```text
[0.006s][info][gc] Using Epsilon
[0.041s][info][gc] Heap: 98304K reserved, 98304K (100.00%) committed, 5234K (5.32%) used
[0.048s][info][gc] Heap: 98304K reserved, 98304K (100.00%) committed, 52089K (52.99%) used
```

These are **heap occupancy progress logs**, **not** a list of GC collections reclaiming memory. Epsilon can log heap usage progress at certain percentage steps; do not count `Heap:` lines as `System.gc()`/GC cycles or number of created objects.

Markers to watch:

- **`Using Epsilon`:** confirms the intended GC was selected.
- **`reserved`, `committed`, `used`:** separates virtual reservation, committed memory, and heap occupancy.
- **`used` percentage:** shows proximity to the heap limit, not live object percentage.
- **OOME log:** sign that the cumulative allocation model exceeded the budget.
- **Exit code:** confirms whether the test/process genuinely succeeded or terminated abnormally.

**Some Epsilon-specific flags** like `EpsilonPrintHeapSteps` and `EpsilonUpdateCountersStep` exist in many HotSpot versions, yet they are **implementation-specific experimental settings** that must be checked on the actual runtime via `-XX:+PrintFlagsFinal`/documentation. Basic measurement does not need these flags; avoid copying tuning options from old builds across every JDK.

## 12. Variables `-Xms`, `-Xmx`, and `AlwaysPreTouch` in Benchmarks

| Flag | Function | Relevance to Epsilon |
| --- | --- | --- |
| `-Xmx<size>` | Maximum heap limit. | Must cover **cumulative heap allocations**; falling short causes OOME. |
| `-Xms<size>` | Initial/minimum heap size. | Can match `-Xmx` to reduce heap expansion variance during benchmarks. |
| `-XX:+AlwaysPreTouch` | Pre-touches committed heap pages at startup. | Can stabilize runtime page-fault costs but **increases startup time and memory pressure**. |
| `-Xlog:gc=info` | Prints GC/occupancy logs when supported by HotSpot. | Confirms collector and tracks used heap; output varies by JDK. |
| `-XX:+UnlockExperimentalVMOptions` | Enables experimental VM flags. | Must precede `-XX:+UseEpsilonGC` on builds treating Epsilon as experimental. |
| `-XX:+UseEpsilonGC` | Selects Epsilon. | Cannot be enabled simultaneously with another collector. |
| `-XX:+UseG1GC` | Selects G1 as a control. | Reuses memory of dead objects after GC. |

**`-Xms = -Xmx` does not allow Epsilon to reclaim**, nor is it a good choice for every container. It raises **committed memory** right from startup, especially when combined with `AlwaysPreTouch`. Never set `-Xmx` equal to the full container RAM limit, since the JVM also needs native/metaspace/direct memory outside the heap.

## 13. Java Heap Differs from Native, Off-Heap, and Container Memory

The Epsilon formulas in earlier sections cover **only the Java heap**. Total JVM memory footprint also includes:

- Metaspace and loaded-class metadata;
- JIT code cache, compiler threads;
- Thread stacks, JNI/native libraries;
- `DirectByteBuffer`, mapped memory, native allocations;
- GC/JVM bookkeeping, allocator internals;
- OS page tables and other mappings.

| Metric | Must Not Be Confused With |
| --- | --- |
| `heap.used` | Total JVM memory or RSS. |
| `heap.committed` | Exact resident physical RAM. |
| `heap.max`/`-Xmx` | Total cgroup/container limit. |
| `RSS` | Live Java object bytes. |
| `container.memory.limit` | A value you can assign entirely to the heap limit. |

If a container has only 128 MiB, `-Xmx128m` can cause the process to be OOM-killed by off-heap/native memory even before the Java heap fills. **Leave headroom outside `-Xmx`**, sized according to OS, thread count, direct buffers, and runtime.

Conversely, virtual memory **reserved** can be huge without matching actual RSS. `Heap: 98304K reserved, ... committed` appeared in the demo because `-Xms96m -Xmx96m` was explicitly set.

## 14. When Is Measuring Allocation Rate Meaningful?

With only retained heap figures, Epsilon runtime is hard to predict. You need **allocation rate**:

```text
r(t) = Java-heap bytes allocated per second

A(T) = ∫ r(t) dt
```

For instance, in a process handling 10,000 requests, measure allocation rate across the **entire duration** or allocated bytes per request. If the rate varies in bursts, use **worst-case cumulative** for the full job rather than only the average over 30 quiet seconds.

Supporting data sources:

| Tool | Value | Limitation |
| --- | --- | --- |
| App instrumentation | Counts batches/requests and created domain objects. | Misses framework/JDK allocations. |
| `MemoryMXBean` under Epsilon | Indicates total heap usage before/after a workload. | Not an exact per-request profiler; counters update at coarse granularity. |
| Epsilon GC logs | Shows rising heap occupancy and pressure toward `-Xmx`. | Does not measure retained set or allocation count. |
| JFR allocation-related events | Analyzes allocation sites and size distributions per JDK/settings. | May sample; event schemas vary across JDK versions. |
| JVMTI sampled allocation | Samples object allocations by class/thread/stack. | Samples are not every allocation; needs proper estimators. |
| Heap dump | Object graph reachable at snapshot time. | **Does not** measure cumulative allocations. |
| OS/cgroup metrics | RSS, native memory pressure, OOMKill. | Does not isolate Java-heap object allocation specifically. |

When using Java 11, **do not** take a newer JFR event name from JDK 25 and assume it exists on a Java 11 runtime; check `jfr metadata`, recording settings, and the actual JDK build. JFR and JVMTI also add overhead that must be measured. Do not demand exact byte-per-object accuracy from tools that only provide statistical samples.

## 15. Heap Leak or Allocation Pressure?

Under Epsilon, **rising heap occupancy is normal**, not direct proof of a leak.

**Allocation pressure:** massive object/byte creation, even if extremely short-lived. A batch using `ArrayList`/DTO/JSON objects can allocate hundreds of MB just to process a few MB of input.

**Retained heap leak:** objects remain reachable longer than intended, so even a reclaiming collector **cannot free** them.

**Epsilon no-reclaim behavior:** even dead objects are never reclaimed. Therefore, a large `heap.used` at the end of a job **does not distinguish** live objects from dead ones.

Proper leak-investigation workflow:

1. Run with G1/ZGC (a reclaiming collector) under a representative workload.
2. Observe post-GC cycles and live-set trends to decide if a heap dump is needed.
3. Analyze the retained object graph/dominator tree and GC roots with reliable tools.
4. Separate throughput/allocations from retention paths.
5. Use Epsilon only as a **total allocation** test, never as the sole leak-diagnosis tool.

In the demo, Epsilon heap used of ~53.3 MB with only 256 KiB of retained array payload is an **example of allocation churn**, not proof of a reference-retention bug.

## 16. Establishing Budgets in CI Environments

### 16.1. Tests That Must Stay Within Budget

```text
javac --release 11
       |
       v
Start a separate JVM
with Epsilon + fixed -Xmx
       |
       v
Run bounded workload (all inputs/threads)
       |
    +--+------------------+
    |                     |
exit=0                  nonzero/OOME
    |                     |
 PASS within budget        FAIL budget/runner
    |
    v
Record JDK/flags/input/used/log and repeat
```

To make tests reliable:

- Each test case runs in a **separate process**, never swapping collectors in the same JVM.
- Pin inputs, time limit, `-Xmx`, JDK vendor/version, and tracing/instrumentation options.
- Run **worst-case scenarios**, not only happy paths.
- Separate **expected-OOME** CI tests from "must succeed" tests.
- Ensure a dying test process cannot harm the parent test suite/runner.
- Capture stdout, stderr, exit code, `Using Epsilon`, and OS/container memory.
- Leave margin for variance and repeat runs when checking sensitive regressions.

### 16.2. Regression Tests Comparing Against a Baseline

Suppose version A with 96 MiB Epsilon completes 12,000 items, while version B fails or shows sharply higher `used` after changing a JSON parser. You should:

1. Run both A and B on the exact same JDK/flags/inputs/warmup conditions.
2. Compare **cumulative heap usage** or achieved memory thresholds.
3. Inspect allocation sites via JFR/JVMTI if new churn appears.
4. Review source changes affecting object layouts, instrumentation, and libraries.
5. For production services, re-run on a reclaiming collector to check real throughput/GC/latency impact.

Do not set the CI budget so loose that every regression passes, nor so tight around a single random measurement that the test turns flaky.

### 16.3. Time-Bounded Jobs That Still Should Not Use Epsilon

If a job processes untrusted inputs, permits unbounded retries, or depends on downstream calls that may hang, **total allocation** can exceed estimates. In such cases, safer designs typically use:

- Explicit **time/size/batch limits**;
- Bounded concurrency, attempt counts, and queue buffers;
- A reclaiming collector;
- Controlled process lifecycle/restarts where appropriate;
- Infrastructure-level memory/CPU limits;
- Monitoring OOMKill and exit codes, ensuring no data loss upon worker restart.

A job that "should run in 2 seconds" is no proof it will not run for 5 minutes during a network outage.

## 17. Pitfalls When Budgeting Epsilon

| Misconception | Correct Understanding |
| --- | --- |
| "Epsilon is a fast-reclaiming GC, so a small heap suffices." | No, **it does not reclaim**. |
| "Epsilon was removed and no longer applies after Java 11." | No: it still exists in modern HotSpot builds, yet remains **experimental** and fits only specialized use cases. |
| "`-XX:+UseEpsilonGC` always works without unlocking." | For experimental Epsilon, `-XX:+UnlockExperimentalVMOptions` must appear **first**. |
| "Heap only needs to fit the live set." | Epsilon needs enough for the **cumulative allocation footprint** of the entire session. |
| "Once references are set to null, heap space is returned." | Not with Epsilon. |
| "`System.gc()` helps Epsilon reclaim." | Produces no useful reclamation. |
| "Catch `OutOfMemoryError` and retry." | Unsafe; memory remains full and Epsilon may exit the process. |
| "`-XX:+ExitOnOutOfMemoryError`/exit codes are identical across all vendors." | Check target VM; on tested HotSpot Epsilon builds, exit-on-OOME may be enabled by default. |
| "12,000 × 4,096 equals the exact `heap.used` increase." | That is **payload** only; headers, alignment, TLAB, and other allocations are excluded. |
| "Every `new` in source definitely allocates an object on the heap." | JIT may eliminate some non-escaping allocations. |
| "Counting retained arrays measures total allocations." | No: retained references differ from total arrays ever created. |
| "Rising Epsilon `used` proves an application leak." | That is expected non-reclaiming behavior; leaks must be checked via retained graphs with a reclaiming GC. |
| "`heap.max` equals the container memory limit." | No: `-Xmx` covers only the Java heap, excluding native/metaspace/direct/stacks. |
| "Setting `-Xmx` equal to container RAM is safe." | Can trigger OOMKill due to off-heap memory. |
| "No GC pauses means no JVM pauses." | JVM/OS still have JIT/safepoints/page faults/thread scheduling. |
| "Epsilon is always faster than G1/ZGC in real products." | Must benchmark; costs and OOME risk alter the trade-off. |
| "JFR/heap dumps automatically report exact total lifetime allocation." | Sampling/snapshots have specific semantics; understand what is measured. |
| "`-Xms=-Xmx` always saves RAM." | Can raise committed footprint/startup cost; suits some benchmarks, not universal. |
| "A 25% safety margin is a universal standard." | Only an **example assumption**; size margins by workload, risk, and real measurements. |
| "Object footprints stay identical when upgrading JDKs." | Layout, JIT, and allocation behavior can change. |
| "One passing run proves all inputs will pass." | No: bound workloads and test the worst case. |

## 18. Implementation Checklist

1. Confirm the **use case**: Epsilon is strictly for benchmarks, memory-pressure tests, or risk-analyzed bounded jobs.
2. Verify the JVM supports Epsilon, enabling `-XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC` in the right order.
3. Record **runtime JDK**: `javac --release 11` only ensures Java 11 source/API compatibility, not the active runtime collector.
4. Pick clear measurement checkpoints without double-counting startup allocations.
5. Account for cumulative Java heap allocations across the whole process, not only retained objects.
6. Measure allocations across all threads/phases, including frameworks, background tasks, retries, and shutdown.
7. Do not treat `array.length`/input size as full object footprint: include headers, alignment, TLAB, and runtime overhead.
8. Use `MemoryMXBean` and Epsilon occupancy logs to validate estimates, accepting VM-level counter granularity.
9. Add a safety margin and test worst-case inputs, concurrency, and job duration.
10. Set `-Xmx` from the heap budget, **leaving off-heap RAM headroom** for container/JVM native memory.
11. Run benchmarks/tests in isolated processes; for OOME cases, let the parent capture non-zero exits and logs.
12. Do not use `System.gc()` or catching `OutOfMemoryError` as an Epsilon recovery strategy.
13. If the app runs long-term and keeps allocating, use a reclaiming GC like G1/ZGC instead of Epsilon.
14. For leak investigations, use retained heap analysis on a reclaiming GC; Epsilon growth does not prove a leak.
15. Compare A/B versions on identical runtime/flags/inputs, using a profiler to pinpoint allocation hot spots when needed.
16. Protect logs/profiler data; heap dumps/stack traces can expose personal data or secrets.
17. Record in reports: **JDK vendor/version, flags, `-Xms`/`-Xmx`, peak used, allocation volume, time window, exit status, and measurement limitations**.

## 19. Conclusion

**Epsilon does not reclaim the Java heap**, so size by **cumulative allocation footprint** rather than final live set. The verified run demonstrated:

- Total allocation of **49,152,000 payload bytes** across **12,000 arrays**.
- Only **262,144 payload bytes** retained across 64 arrays.
- With 96 MiB Epsilon on a JDK 24 run, `heap.used` rose from ~**1.89 MB** to ~**53.34 MB**.
- With 16 MiB Epsilon and the same workload, the JVM halted with **`OutOfMemoryError: Java heap space`**.
- With G1, GC reclaimed dead arrays, keeping final `heap.used` far lower in the test.

The key design principle is **total allocation rate × full process lifetime**, plus startup/runtime costs, TLAB/object layout, and safety margin. When total allocation cannot be bounded, **never choose Epsilon as the collector for a service meant to run continuously**.

### Official Documentation and Verification Sources

- [OpenJDK JEP 318 — Epsilon: A No-Op Garbage Collector (Java 11, Experimental)](https://openjdk.org/jeps/318)
- [Oracle Java 11 Release Notes — Epsilon, no-op semantics and use cases](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html)
- [Oracle Java 11 `java` command, `-Xmx`, experimental flags, and Unified Logging](https://docs.oracle.com/en/java/javase/11/tools/java.html)
- [Oracle Java 11 — `java.lang.management.MemoryMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Oracle Java 11 — HotSpot GC Tuning Guide, heap footprint and GC costs](https://docs.oracle.com/en/java/javase/11/gctuning/)
- [Oracle Java 25 — GC Tuning Guide, current reclaiming collector behavior](https://docs.oracle.com/en/java/javase/25/gctuning/)
- [OpenJDK HotSpot gc_globals.hpp — `UseEpsilonGC` still experimental](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shared/gc_globals.hpp)
- [Quarkus official Native Image reference — Native Image Epsilon semantics, distinct JVM flags](https://quarkus.io/guides/native-reference/)