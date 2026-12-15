# Live Set, Allocation Rate, and Headroom for Low-Latency GC in Java

> **Context:** Topic **Low-latency GC**, Java 15 module. This lesson focuses on three quantities that must be considered **together** when sizing heaps for current concurrent collectors: **live set** (live retained data), **allocation rate** (rate of object allocation), and **headroom** (reserve heap space for application and GC activity). These principles still apply to JDK 17, 21, 25, and newer Java releases. Hands-on examples use **Java 17+** and currently supported APIs/flags. In particular, **from JDK 24 onward, ZGC is generational-only**; do not use instructions that enable/disable the removed non-generational mode.

## 1. The Goal of Low-Latency GC Is Not Just "Short GC"

An application requiring low response latency typically tracks metrics such as **p95/p99/p99.9** latency, *stop-the-world pause* duration, throughput, RAM usage, and CPU usage.

Collectors like **ZGC** perform most collection work **concurrently** with application threads. This reduces long pauses, but **does not make memory infinite**.

While GC runs, the Java program can continue creating new objects:

```text
Time
   |
   +---- Mutator (application threads): allocate, handle requests, allocate...
   |
   +---- Concurrent GC: trace, reclaim, relocate data...
   |
   +---- Heap limit (-Xmx): still a finite boundary
```

If the memory the application needs to allocate **grows too fast** relative to GC's reclamation rate and available heap space, the application can hit **allocation stalls** (waiting for memory to allocate), higher tail latency, CPU pressure, or ultimately out-of-memory errors.

Therefore, you cannot simply ask, "The live set is 3 GiB, so is `-Xmx3g` enough?" The better question is:

> Is the heap large enough to hold **live data**, absorb **new allocations during the time GC needs to catch up**, and provide a **safety margin for real-world variance**?

## 2. Three Core Concepts

| Quantity | Meaning | Common Units | Common Mistake |
| --- | --- | --- | --- |
| **Live set** | The set of objects on the Java heap that remain **reachable** and must be retained at an observation point/phase | MiB, GiB | Confusing every byte of `heap used` with truly live objects |
| **Allocation rate** | Rate at which the application creates/allocates objects on the Java heap over time | MiB/s, GiB/s | Measuring `heap used` net change and assuming that equals total bytes allocated |
| **Headroom** | Usable heap space beyond the essential occupied level; serves as a buffer for allocation/GC | MiB, GiB, or % | Setting `-Xmx` equal to live set, ignoring allocations while GC is running |

These are **related but non-identical variables**. A large live set does not necessarily imply a high allocation rate; a high allocation rate does not automatically indicate a memory leak; a large heap with small effective headroom can still suffer allocation stalls.

### 2.1. What Is the Live Set?

An object belongs to the live set when it remains **reachable** from GC roots, such as stack references, static fields, object graphs retained by the application, or other JVM-recognized roots.

```text
GC roots
   |
   +--> cache -------------------> Object A ---> Object B
   |
   +--> in-flight request -------> Object C
   |
   +--> service state -----------> Object D

Object E (no longer reachable) ---> reclamation candidate
```

Example:

```java
List<byte[]> cache = new ArrayList<>();
cache.add(new byte[1024 * 1024]);
```

As long as `cache` and its element remain reachable, this 1 MiB byte array contributes to live data (plus object metadata/overhead). Conversely:

```java
byte[] temp = new byte[1024 * 1024];
use(temp);
temp = null;
```

These are **snippets**, not standalone programs; `use` is an application-defined method. Assigning `temp=null` does not force GC to run, nor does it prove the entire object graph has no remaining references. What matters is whether the object **remains reachable** at the points where the JVM determines liveness.

**Live set does not equal "current heap used".** `heap used` can include objects that are no longer reachable but **have not yet been reclaimed**, data across different GC phases, objects in different generations, and collector-specific overhead. With concurrent GC, not every measurement is an exact global snapshot of the entire live set.

### 2.2. What Is the Allocation Rate?

Allocation rate represents the amount of memory **requested to allocate new objects within a time interval**, divided by the interval duration:

```text
allocation_rate = allocated_bytes_during_interval / interval_seconds
```

For example, if an application allocates a total of **1.5 GiB of heap objects in 2 seconds**, its average allocation rate is **0.75 GiB/s** over that observation window.

An application can exhibit:

- **3 GiB live set, 0.05 GiB/s allocation rate:** mostly long-lived data, few temporary objects.
- **0.5 GiB live set, 2 GiB/s allocation rate:** many objects created and dying quickly.
- **3 GiB live set, allocation rate bursting from 0.5 to 2 GiB/s:** must size for peak load, not just an hourly average.

**Distinction:** `heapUsed(t2) - heapUsed(t1)` is not the total bytes allocated between `t1` and `t2`. During that interval, GC may have reclaimed many objects. A slow increase in `heap used` **does not prove** a low allocation rate.

### 2.3. What Is Headroom?

At a basic budget level:

```text
maxHeap = -Xmx
occupiedHeap = heap space currently occupied at measurement time

headroom_now ≈ maxHeap - occupiedHeap
```

However, for **concurrent GC**, the "free" space at a given moment is not always entirely **usable** headroom. Some memory may be in use by GC for relocation, uncollected dead objects, collector-specific structural metadata, or subject to other constraints.

Thus, distinguish between:

- **Limit-based headroom:** `-Xmx - heapUsed`, a rough calculation from metrics.
- **Load-required headroom:** memory the application needs while GC is reclaiming and during load spikes.
- **Available physical memory:** RAM or container memory limit minus **all** process/OS memory components; not synonymous with `-Xmx - heapUsed`.

**Do not treat every "free memory" number as the same quantity.** `Runtime.freeMemory()` refers to free space within the heap **already committed** by the JVM according to its implementation, not the gap up to `-Xmx` or total free physical RAM.

## 3. Lifecycle of Application Allocation and GC

Picture a heap at the moment GC begins:

```text
Maximum limit (-Xmx)
+------------------------------------------------------------------+
| Retained live set | Unreclaimed dead objects | Free/headroom     |
+------------------------------------------------------------------+
     ^                          ^                     ^
     |                          |                     |
     | cannot reclaim yet       | reclaimed by GC     | serves allocation
     v                          v                     v

Concurrent GC starts
       |
       +--> Java threads continue allocating new objects
       +--> Some old objects stay live; some die
       +--> Collector traces/reclaims/relocates per its algorithm
       |
       v
Concurrent GC completes or catches up
```

This creates two kinds of pressure:

**Live-data retention pressure:** if many objects in a cache, queue, session, or graph remain reachable, GC **is not allowed** to reclaim them merely because space is needed. A large live set shrinks the budget available for new allocations.

**Allocation pressure:** when bursts of new object creation arrive before GC finishes returning enough memory, headroom is consumed. For concurrent collectors, maintaining low latency depends on having **enough time and resources for GC to catch up**.

These metrics must be examined **within the same load window**: live set at high load, allocation rate at peak requests, and the time GC needs under those exact CPU/memory conditions.

## 4. Heap Budget Model: Live Set + Allocation During GC + Safety Margin

A rough, useful model to start thinking:

```text
H_required ≳ L_peak + A_peak × T_concurrent + S

Where:
H_required   = heap size to test (GiB)
L_peak       = meaningful peak live set in the workload (GiB)
A_peak       = allocation rate during high load (GiB/s)
T_concurrent = time GC needs to keep up with pressure (s)
S            = safety margin for bursts, fragmentation, relocation,
               unreclaimed objects, measurement uncertainty, etc. (GiB)
```

**This is an estimation model, NOT an exact JVM sizing formula.** In practice, GC can reclaim while the application keeps allocating, generational collection behaves differently, and collector throughput varies with CPU, object types, live data, write barriers, heap occupancy, and many other factors.

The formula above helps ensure you **do not overlook** the three sources of pressure, rather than proving any particular `-Xmx` will definitely avoid allocation stalls. Do not plug **STW pause** time into `T_concurrent`: those are two completely different durations.

### Numerical Example: Same Live Set, Steady vs Burst Load

Suppose a service has:

- Estimated peak live set: **3.00 GiB**.
- Normal allocation rate during the period of interest: **0.75 GiB/s**.
- Burst allocation rate: **1.50 GiB/s**.
- Assumed time window GC needs to keep up: **2.00 seconds**.
- Provisional safety margin for testing: **0.75 GiB**.
- Heap under consideration: **`-Xmx6g`**.

Calculation:

```text
Steady:
  allocation during 2s ≈ 0.75 × 2 = 1.50 GiB
  rough budget ≈ 3.00 + 1.50 + 0.75 = 5.25 GiB
  -Xmx6g: within model budget (0.75 GiB remaining against budget)

Burst:
  allocation during 2s ≈ 1.50 × 2 = 3.00 GiB
  rough budget ≈ 3.00 + 3.00 + 0.75 = 6.75 GiB
  -Xmx6g: short by 0.75 GiB according to the model
```

This example **does not claim** a real application will OOM at `-Xmx6g`; GC may reclaim concurrently before space runs out. Nor does it guarantee `-Xmx8g` is enough. It illustrates why looking only at a **3 GiB live set** and picking a 3–4 GiB heap fails to reflect the impact of bursts and GC pace.

### Modeling Exercise in Java, Deterministic Stdout

Create **`HeadroomBudgetDemo.java`**:

```java
import java.util.Locale;

public class HeadroomBudgetDemo {
    private static double estimatedBudget(
            double liveGiB, double rateGiBPerSec,
            double gcSeconds, double safetyGiB) {
        return liveGiB + rateGiBPerSec * gcSeconds + safetyGiB;
    }

    private static void report(
            String scenario, double rate,
            double live, double gcSeconds,
            double safety, double heapLimit) {
        double pending = rate * gcSeconds;
        double budget =
                estimatedBudget(live, rate, gcSeconds, safety);

        System.out.printf(Locale.ROOT,
                "%s.allocatedDuringCycle=%.2f GiB%n",
                scenario, pending);
        System.out.printf(Locale.ROOT,
                "%s.estimatedBudget=%.2f GiB%n",
                scenario, budget);
        System.out.println(scenario + ".fits6GiB="
                + (budget <= heapLimit));
    }

    public static void main(String[] args) {
        double liveGiB = 3.0;
        double gcSeconds = 2.0;
        double safetyGiB = 0.75;
        double maxHeapGiB = 6.0;

        System.out.printf(Locale.ROOT,
                "live=%.2f GiB%n", liveGiB);
        System.out.printf(Locale.ROOT,
                "maxHeap=%.2f GiB%n", maxHeapGiB);

        report("steady", 0.75,
                liveGiB, gcSeconds, safetyGiB, maxHeapGiB);
        report("burst", 1.50,
                liveGiB, gcSeconds, safetyGiB, maxHeapGiB);
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 HeadroomBudgetDemo.java
java HeadroomBudgetDemo
```

**Exact stdout:**

```text
live=3.00 GiB
maxHeap=6.00 GiB
steady.allocatedDuringCycle=1.50 GiB
steady.estimatedBudget=5.25 GiB
steady.fits6GiB=true
burst.allocatedDuringCycle=3.00 GiB
burst.estimatedBudget=6.75 GiB
burst.fits6GiB=false
```

This is a **standalone mathematical model**; it does not drive a real JVM or measure GC. Read `fits6GiB` as a **comparison result within the model**, not proof that a real application will definitely meet or fail its SLO.

## 5. Live Set Differs from Heap Used, Committed, Reserved, and RSS

Metrics that share byte units actually refer to **different layers**:

| Name | Nature | How to Interpret |
| --- | --- | --- |
| **Live set** | Objects GC must retain because they are still reachable | No simple standard property always measures it accurately at every moment |
| **Heap used** | Portion of heap the JVM reports in use at snapshot time | Includes live data and possibly unreclaimed data/overhead |
| **Heap committed/capacity** | Heap memory currently available to the JVM under its memory manager | Can change dynamically; not necessarily equal to max heap |
| **Heap max (`-Xmx`)** | Maximum limit for the Java heap | Not the amount of physical RAM allocated at that moment |
| **Reserved virtual address space** | Virtual address range reserved by the JVM for the heap/collector mechanisms | Not identical to actual physical RAM used |
| **RSS/process memory** | Resident memory of the **entire process** as reported by the OS | Includes the heap plus many non-heap components |
| **Container memory usage** | Total usage per cgroup/container | Includes additional items governed by OS/container accounting |

A Java service with `-Xmx8g` may have an `RSS` different from 8 GiB, either because the heap is not fully committed or because of direct buffers, metaspace, stacks, JIT/code cache, native libraries, and other components.

### Why Can `-Xmx` Not Equal the Container RAM Limit?

For example, a container with an **8 GiB** memory limit and `-Xmx8g` leaves no room for:

- Metaspace and compressed class space.
- Thread stacks.
- Direct/native buffers, JNI, NIO, and native library memory.
- Code cache/JIT, GC metadata, JVM runtime.
- Memory-mapped files, page cache, and other items charged per OS/cgroup accounting.

The result can be a **container/OS OOM kill**, even if the Java heap never reaches `-Xmx`. You need a **process-level memory budget** distinct from **headroom inside the Java heap**.

### Practical Rules for Measuring Live Set

In production systems, you can **estimate** the live set through:

- The **heap occupancy curve after appropriate collection cycles** once the application has stabilized (*steady state*), not just a single snapshot.
- JFR/GC logs showing heap size, collection cycles, heap used before/after, and collector-emitted metrics.
- Object retention/cache/heap dump analysis when a memory leak is suspected and operational cost has been weighed.

**Caution with generational GC:** looking only at occupancy **after a young collection** does not necessarily represent the live set of the entire heap. A young collection may not have reclaimed dead objects in the old generation. With generational ZGC and concurrent collectors, examine the trend across **multiple appropriate cycles** rather than claiming a single post-GC observation is an exact liveness figure.

## 6. Allocation Rate: Averages Are Not Enough; Check Percentiles and Bursts

Suppose a system is measured over 60 seconds:

```text
Seconds 0-50:   150 MiB/s
Seconds 50-55:  900 MiB/s
Seconds 55-60:  150 MiB/s
```

Average allocation over the entire interval:

```text
(50 × 150 + 5 × 900 + 5 × 150) / 60
= (7500 + 4500 + 750) / 60
= 212.5 MiB/s
```

If you size based only on **212.5 MiB/s**, you miss the **900 MiB/s** burst lasting 5 seconds—the exact kind of burst that drains headroom quickly when GC has not caught up.

Inspect:

1. **Allocation rate over appropriate short windows** (e.g., 1s, 5s, 30s), not just long-term averages.
2. **Sustained peak rate** and burst frequency.
3. **Concurrency**: does adding concurrent requests scale object allocations per second linearly?
4. **Live set curve** over the same period, as caches/queues may also expand during bursts.
5. **Reclamation speed / GC cycle duration** and CPU resources available to the collector.
6. **Measured tail latency**: p99/p99.9 reflects the impact of allocation stalls or CPU contention.

### Does a High Allocation Rate Mean a Leak?

**No.** A program may allocate gigabytes of objects per second, yet most objects die quickly; the live set remains stable. This creates GC pressure, not proof of a memory leak.

Conversely, an application with a moderate allocation rate whose cache/queue **fails to release references** can see its live set grow steadily, even without a high allocation rate.

Distinguish them using metrics:

| Phenomenon | Allocation Rate | Live Set Over Time | Typical Diagnosis |
| --- | --- | --- | --- |
| Many temporary objects | High | Nearly stable | Allocation/GC throughput pressure |
| Large bounded cache | Moderate/high | Stable at a high level | Heap must hold retained data |
| Backed-up queue | Possibly high | Grows with backlog | Backpressure, queue bounds, slow consumer |
| Memory leak / unintended retention | Any | Grows persistently after collections | Reference retention path, missing cache eviction |
| Short burst | Temporarily spikes | May rise then fall | Headroom reserve, burst protection |

Do not "fix" a memory leak merely by increasing the heap without addressing retained objects. A larger heap may simply delay running out of memory.

## 7. Current ZGC: Sizing Headroom from Live Set and Allocation Rate

ZGC is HotSpot's concurrent, low-latency collector. Current Oracle guidance for ZGC recommends **tuning starting from `-Xmx`**, because the heap must hold the **live set** plus **allocation headroom while the collector is working**.

On modern Java releases:

```bash
java -XX:+UseZGC -Xms1g -Xmx8g MyApp
```

This is a **command pattern**: `MyApp` is an application-provided main class, not a built-in class. Use it only when the host/container has sufficient memory budget and the workload fits.

### Important Updates in Recent JDKs

- Java 15 is the historical milestone for production ZGC; however, do not blindly apply tuning guides written for older JDK generations.
- **From JDK 24 onward, ZGC runs in generational mode only**; legacy flags selecting non-generational mode or `ZGenerational` have been removed. **Do not include `-XX:+ZGenerational` or `-XX:-ZGenerational` in JDK 24/25+ configurations**.
- ZGC adapts several internal decisions to the workload. Avoid starting with a long list of complex GC flags without supporting data.
- `-XX:+UseZGC` remains supported for selecting ZGC. `-Xmx` is the first sizing parameter to verify.

### What Is `-XX:SoftMaxHeapSize`?

ZGC provides the option:

```bash
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g MyApp
```

Meaning:

- `-Xmx8g` is the **hard limit** of the heap.
- `SoftMaxHeapSize=6g` is a **soft target** that ZGC heuristics try to stay under when conditions allow.
- ZGC **is allowed to exceed the soft target up to `-Xmx`** when needed to avoid stalls from memory shortage.
- The **2 GiB** difference is not necessarily already **committed** physical memory or guaranteed for instant allocation; it is **room to grow up to the limit**, not a locked reserve of RAM guaranteed to be available.
- Once above the soft threshold, ZGC still depends on allocation headroom, committed memory, CPU/GC activity, and the process memory limit.

**Do not use `SoftMaxHeapSize` as a way to "guarantee at least 2 GiB free".** All real limits must still be evaluated using live-set, allocation rate, GC stalls, RSS, and container state.

### When to Consider Increasing `-Xmx`?

When evidence shows:

- Live set/retention is stable yet sits close to the limit.
- Allocation rate bursts prevent GC from keeping up and trigger allocation stalls.
- CPU/collector capacity can handle the workload if given extra space/cycles to reclaim.
- The process/container has enough RAM for **heap + non-heap** without causing swapping or OOM kills.

Increasing `-Xmx` often adds headroom, but **does not automatically fix** memory leaks, severe CPU contention, I/O latency, or network issues.

### Should `-XX:ConcGCThreads` Be Tuned Immediately?

ZGC has heuristics that choose the number of concurrent GC threads. Increasing GC threads can help the collector finish faster, **taking CPU away from the application**; reducing them too much can prevent GC from keeping up with the allocation rate.

Good workflow: leave defaults first, measure **GC throughput, CPU saturation, latency, and allocation stalls**, and only then test incremental adjustments under a representative workload. Do not assume one value fits every machine, and do not optimize a single GC metric at the expense of request tail latency.

## 8. Shenandoah and Other Collectors: General Principles, Runtime-Specific Details

**Shenandoah** is also a concurrent low-pause collector on OpenJDK/JDK builds that include and enable it. It has policies for reserving free heap and responding to allocation pressure; however, flag names, modes, and Shenandoah's presence **depend on the build/JDK**.

Principles that still hold:

- The heap must hold **live data**, leave room for **allocations while GC runs**, and cover associated overhead.
- Rapidly rising allocation rates can cause the collector to fall behind.
- CPU is a shared resource between mutators and concurrent GC.
- No fixed headroom percentage can be safely applied to all workloads.
- Memory limits, container limits, and native memory policies must be evaluated separately.

For **G1** (another current collector), the mechanism and latency goals differ from ZGC, yet inspecting **live set, allocation rate, heap occupancy, and pauses** remains crucial. Do not treat the phrase "low latency GC" as a single collector type sharing identical tuning flags.

**Do not copy tuning flags from collector A to collector B** expecting identical behavior. Always document the JDK version, chosen collector, CPU count, RAM/cgroup configuration, and measurement workload.

## 9. Measuring Heap and Allocation Pressure with JFR, GC Logs, and JMX

Measurement should combine **multiple sources**, because no single metric fully explains all three core concepts.

### 9.1. GC Logs

Unified logging remains the supported mechanism in current JDKs. For a program with main class `MyApp`:

```bash
java -XX:+UseZGC -Xms512m -Xmx4g \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  MyApp
```

This is a **Bash-style shell illustration**; `MyApp` must be supplied by you. In PowerShell/CMD, put everything on one line instead of using the `\` line-continuation character.

Logs can show:

- Start/end times of GC cycles.
- Heap capacity/occupancy before, during, or after GC phases (depending on collector/tag/level).
- GC pauses and reported phases.
- Signs that GC is running too frequently or hitting **allocation stalls** due to insufficient headroom.
- Timestamps of incidents, for correlation with request load and allocation rate.

**Do not assume a fixed log format across versions/collectors.** Read actual JVM events and tags rather than writing parsers tied to a single English sentence in the log.

### 9.2. Java Flight Recorder (JFR)

JFR is the JDK's current profiling tool. Example of enabling a recording at startup:

```bash
java -XX:+UseZGC -Xms512m -Xmx4g \
  -XX:StartFlightRecording=filename=run.jfr,settings=profile,dumponexit=true \
  MyApp
```

Or on a running JVM:

```bash
jcmd <PID> JFR.start name=gc-study settings=profile duration=60s filename=gc-study.jfr
```

In both snippets, replace `MyApp` with your application class and `<PID>` with the real process ID. **Do not execute literal `<PID>`** in the shell; it is a diagnostic command placeholder, not Java program code. Once JFR dumps to a file, inspect it with:

```bash
jfr summary run.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ObjectAllocationSample run.jfr
```

Available events and their frequency depend on JDK, collector, and recording settings. `jdk.ObjectAllocationSample` is a **sampled event**; **do not** sum the sizes of a few samples and treat that as exact total bytes allocated by the application. Use weighted analysis/methodology or dedicated tools if you need JVM-wide allocation rates.

With a short workload, events may be sparse or missing; **do not** conclude the allocation rate is 0 just because the JFR file lacks the expected sampling events.

**Tip:** use `settings=default` for low-overhead continuous recording, and `settings=profile` for short analysis windows as runtime capacity allows. Recordings and logs can contain stack traces, class/method names, or sensitive metadata; store them appropriately.

### 9.3. JMX/MemoryMXBean: Measures a Snapshot, Not the Live Set

Snippet inside a Java class:

```java
java.lang.management.MemoryUsage usage =
        java.lang.management.ManagementFactory
                .getMemoryMXBean()
                .getHeapMemoryUsage();

long used = usage.getUsed();
long committed = usage.getCommitted();
long max = usage.getMax();
```

This snippet is **not a standalone program**; it merely illustrates the current API.

- `used`: JVM-reported used heap at the moment of sampling.
- `committed`: heap memory committed by the JVM according to its memory manager.
- `max`: maximum limit if defined; may return `-1` when undefined.
- There is no `getExactLiveSetBytes()` method in `MemoryMXBean`.

To track a time series, sample at an appropriate cadence and view alongside GC logs/JFR. Do not divide every `delta(used)` by elapsed time and call it allocation rate: GC can cause `used` to drop between two samples.

### 9.4. Measuring Allocation Rate Reliably

You can estimate it using one or more approaches:

- Profilers/JFR providing **allocation sampling**, analyzed using tool-supported weighting methods.
- Thread/JVM allocated-bytes counters/metrics provided by the JDK or monitoring tools, when supported, summed and normalized over an interval.
- Instrumented benchmarks counting **actual object allocations** in code regions of interest, combined with JVM/OS metrics.
- Comparing across multiple load windows (steady and burst), not a single snapshot.

Distinguish **Java heap object allocation rate** from native/off-heap memory allocation. `ByteBuffer.allocateDirect(...)` and native libraries can consume RAM outside the Java heap without necessarily appearing in object allocation metrics the way you might expect.

## 10. Java 17+ Allocation Load Example: Many Temporary Objects and a Retained Live Set

The following example creates a group of **retained arrays** (approximating a live payload), then allocates many **temporary** arrays. The goal is to observe a workload with two components: retained data and allocation churn.

### 10.1. File `AllocationPressureDemo.java`

```java
import java.lang.ref.Reference;
import java.util.ArrayList;
import java.util.List;

public class AllocationPressureDemo {
    private static volatile long sink;

    public static void main(String[] args) {
        final int mib = 1024 * 1024;
        List<byte[]> retained = new ArrayList<>();

        // 32 arrays, each 1 MiB payload, kept reachable.
        for (int i = 0; i < 32; i++) {
            byte[] keep = new byte[mib];
            keep[0] = 1;
            retained.add(keep);
        }

        // 16 x 128 x 256 KiB = 512 MiB payload requested for allocation.
        int rounds = 16;
        int arraysPerRound = 128;
        int bytesPerArray = 256 * 1024;

        for (int round = 0; round < rounds; round++) {
            for (int i = 0; i < arraysPerRound; i++) {
                byte[] temporary = new byte[bytesPerArray];
                temporary[0] = (byte) round;
                temporary[temporary.length - 1] = (byte) i;

                // Observable use prevents the test from simply creating objects
                // and immediately discarding all results.
                sink += temporary[0]
                        + temporary[temporary.length - 1];
            }
        }

        int transientMiB =
                rounds * arraysPerRound * bytesPerArray / mib;

        System.out.println("retained.arrays=" + retained.size());
        System.out.println("retained.payloadMiB=32");
        System.out.println("transient.requestedMiB=" + transientMiB);
        System.out.println("sink.positive=" + (sink > 0));

        // Preserve reachability of the retained list up to this point.
        Reference.reachabilityFence(retained);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 AllocationPressureDemo.java
java -Xms128m -Xmx512m AllocationPressureDemo
```

**Stdout when the program completes normally:**

```text
retained.arrays=32
retained.payloadMiB=32
transient.requestedMiB=512
sink.positive=true
```

**Correct interpretation:**

- `retained.payloadMiB=32` is the **logical payload size** of the 32 retained arrays, **not the exact JVM-measured live set**; there are also object headers, the list, and other objects.
- `transient.requestedMiB=512` is the total **payload bytes requested by allocation statements** in the loop, **not the allocation rate (MiB/s)**. To obtain a rate, measure elapsed time and actual allocations in a window.
- `sink.positive=true` indicates the computation used the generated data; however, the compiler/JIT is permitted to optimize while preserving semantics. **Do not use self-counted numbers as a substitute for a profiler's allocation metrics.**
- Latency, GC cycle count, and heap used after the program runs **do not have a fixed stdout**. That is why the program prints only deterministic logical figures.
- To observe actual GC data, run with `-XX:+UseZGC`, JFR, and `-Xlog:gc*` in an allowed environment. With short workloads or plenty of heap space, there may be **very few GC events**; extend the experimental workload duration/volume instead of concluding GC is inactive.

### 10.2. Running Under ZGC and Logging to File

Example in a terminal after compilation:

```bash
java -XX:+UseZGC -Xms128m -Xmx512m \
  -Xlog:gc*:file=gc-demo.log:time,uptime,level,tags \
  -XX:StartFlightRecording=filename=gc-demo.jfr,settings=profile,dumponexit=true \
  AllocationPressureDemo
```

The multi-line command uses Bash syntax. On Windows PowerShell or CMD, place all options on **one line**.

**Important:** This is a hands-on example, not a production configuration. Do not pick an overly small heap just to force GC stalls in a production application. The goal is to understand the relationship between retained objects, allocation churn, and headroom through JFR/log metrics.

## 11. GC Pause, Allocation Stall, Throughput, and Tail Latency: Read Them Together

### Short GC Pauses Do Not Prove Low System Latency

Suppose a collector has very short STW pauses, yet the application frequently **waits to allocate** due to exhausted headroom. Request latency can still climb even though pause charts look clean.

Conversely, a system with a large heap and infrequent GC can still suffer high p99 due to I/O, database, lock contention, or OS scheduling. Do not blame every tail latency issue on GC without corresponding evidence.

Cross-checks to perform:

| Observation | Preliminary Interpretation | Next Action |
| --- | --- | --- |
| High `heap used`, still rising after appropriate GCs | Live set may be growing or reclamation is falling behind | Inspect retention/caches/queues; analyze multiple cycles |
| Allocation rate bursts spike right when p99 spikes | Heap headroom may be draining rapidly | Inspect allocation stalls and GC progress/CPU |
| Low GC pauses, yet allocation stalls are present | Concurrent collector cannot keep up at that moment | Inspect `-Xmx`, CPU, churn, headroom |
| High GC CPU, starved application CPU | Concurrent collection contending for CPU | Inspect collector config, workload allocations, CPU sizing |
| RSS/container near limit while heap is not full | Off-heap pressure or total memory budget issue | Inspect direct/native/stacks/metaspace, cgroups |
| Stable live set, very high object churn | Not necessarily a leak; possibly excessive short-lived allocations | Optimize object creation, batching, data structures |

### How Does an "Allocation Stall" Differ from a "Stop-the-World Pause"?

- **STW pause:** JVM pauses Java threads during a specific GC phase/safepoint.
- **Allocation stall:** an application thread must **wait for GC to free memory** before continuing allocation.
- **GC concurrent CPU overhead:** GC runs concurrently, using CPU and potentially altering throughput/tail latency even without long STWs.

All three can impact p99, yet **they differ in mechanism and remediation**. When analyzing, inspect timestamped GC logs/JFR alongside service tracing or request latency.

## 12. Headroom Must Vary by Workload—Do Not Hardcode a Fixed Percentage

There is no universal rule like "every ZGC needs exactly 20% free heap" or "heap must be twice the live set". Fixed ratios can serve as **initial hypotheses**, but must not be treated as JVM guarantees.

Variables that shift headroom requirements:

1. **Peak live set** during peak hours, cache warmup, and long-lived sessions.
2. **Allocation spikes** from request fan-out, parsing, serialization, and batch jobs.
3. **Thread count and concurrency**: many threads allocating simultaneously consume headroom together.
4. **GC progress/CPU**: the collector needs wall time and CPU resources to finish.
5. **Generation mix**: short-lived objects vs long-retained data in generational collectors.
6. **Fragmentation/relocation/metadata** managed by the collector.
7. **Native/process memory** and cgroup limits, especially when running the JVM in containers.
8. **Startup/warmup, traffic bursts, and daily baseline load**.
9. **Backpressure effectiveness** when upstream sends more requests than the service can handle.
10. **SLO targets**: demanding low p99.9 differs from only needing high average throughput.

### Estimating Remaining Headroom

When measurements are available:

```text
observed_headroom ≈ Xmx - observed_heap_occupancy

ratio_headroom ≈ observed_headroom / Xmx
```

This is a **monitoring indicator**, not proof of a safe workload. Compare it against **bytes that can be allocated within one GC window**, live-set growth, and overhead.

In particular, with concurrent collectors, `observed_heap_occupancy` rises and falls while GC works; a single isolated snapshot easily misleads.

### When Headroom Is Low: Sensible Decision Order

1. **Identify the symptom:** allocation stalls, OOME, p99, RSS/cgroup, or lengthening GC cycles?
2. **Check live set:** are objects retained too long, or are queues/caches unbounded?
3. **Check allocation rate:** are bursts caused by traffic or excessive code allocations?
4. **Check CPU for GC:** does the collector have enough time/CPU to reclaim?
5. **Check host/container memory budget:** can you actually increase `-Xmx` safely?
6. **Test increasing heap in a controlled way** or reducing churn/bursts, and re-measure under equivalent load.
7. **Evaluate p99/p99.9 and throughput**, not just a single `GC.pause` number.

Do not change `-Xmx`, concurrency, serialization code, and multiple GC flags at once and claim certainty about which change improved the result.

## 13. Two Real-World Cases: Choosing the Right Fix

### Case A — Live Set Too Large Due to Cache/Queue Retention

A service has an unbounded cache. Over several hours:

```text
Live set:       1.0 -> 1.8 -> 2.7 -> 3.8 GiB
Allocation:     roughly steady with traffic
GC after-cycle: upward trend in heap used
```

Because objects remain reachable from the cache, GC cannot reclaim them. Increasing `-Xmx` only buys more time before hitting the ceiling if there is no eviction or bound.

**Remediation:** set size/TTL bounds on the cache, inspect key/value lifecycles, use bounded queues/backpressure, analyze retention paths, and consider lower-overhead data structures. Only after stabilizing the live set should you size headroom for the allocation rate.

### Case B — Stable Live Set, Spiking Allocation Rate

An API service has a ~2 GiB live set, but during a promotional event, JSON parsing and request fan-out create massive amounts of temporary objects per second:

```text
Live set:       ~2 GiB
Steady alloc:   0.3 GiB/s
Burst alloc:    1.8 GiB/s
GC progress:    scales with load but sometimes falls behind
Observed:       allocation stalls + rising p99
```

This is not necessarily a leak. Remediation options include:

- Providing extra **headroom** if the memory budget allows.
- Reducing allocation per request by avoiding unnecessary intermediate data, optimizing parsing/serialization, and batching.
- Limiting concurrency/fan-out and applying backpressure.
- Ensuring concurrent GC has sufficient CPU/headroom to complete cycles.
- Re-testing under the same burst load and real request latency.

### Case C — Heap Still Has Room, Yet Container Is OOMKilled

A container sets `-Xmx` too close to its memory limit. Direct buffers, thread stacks, metaspace, and JIT code cache continue growing, creating RAM pressure even before Java heap used nears max.

**Remediation:** measure RSS/cgroup, native memory, thread counts, and direct buffer usage; balance `-Xmx` against the memory limit; reduce native pressure or raise the container limit per policy. Do not try to solve this by increasing `-Xmx` further.

## 14. Production Runbook for Analyzing Live Set, Allocation Rate, and Headroom

Recommended step-by-step workflow:

### Step 1: Lock Down Context

Record:

- JDK vendor/version and active collector.
- `-Xms`, `-Xmx`, and `SoftMaxHeapSize` if used.
- CPU limit/cores, container memory limit, and RSS level.
- Workload type, request mix, concurrency, and warmup duration.
- p95/p99/p99.9 latency and throughput SLOs.

### Step 2: Enable Sufficient Observability

Use GC logs with appropriate operational settings and JFR over a window with representative load. For real applications, favor tools safe for production use and keep metadata within acceptable bounds.

### Step 3: Estimate Live Set Over Time

Inspect occupancy after appropriate cycles and the trend of retained data. Avoid calling a single `getHeapMemoryUsage().getUsed()` reading the "exact live set". Check caches, queues, sessions, and long-lived object graphs.

### Step 4: Measure Allocation Rate Across Time Windows

Collect allocation metrics from appropriate profilers/metrics; plot over time and correlate bursts with traffic. Record **units** (MiB/s vs MB/s) and do not confuse MiB (2^20) with MB (10^6).

### Step 5: Place Alongside GC Duration and Stall Indicators

Observe cycle durations, GC thread count/CPU, stalls, heap capacity, and request tail latency. When needed, analyze JFR stack traces for high-allocation hot spots.

### Step 6: Form an Initial Sizing Hypothesis

Use `L_peak + A_peak × T_concurrent + S` to reason through sizing, **without treating it as a guaranteed prediction**. Verify the **process-level** memory budget before raising `-Xmx`.

### Step 7: Change One Variable at a Time and Re-Test

For instance, raise `-Xmx` from 4 GiB to 6 GiB (if RAM permits), keeping traffic and other parameters constant in the experiment. Compare p99, allocation stalls, RSS, GC CPU, and throughput. If improvement is unstable, investigate allocation churn or retention further.

### Step 8: Validate Under Both Steady State and Bursts

Test steady load, warmup, bursts, cooldown, deploy/rollout, and cache refresh periods. Headroom adequate for steady state may not survive bursts.

### Step 9: Monitor After Deployment

Set up dashboards/alerts for key conditions: allocation stalls, sustained high heap occupancy, rising live set, process RSS near limit, GC throughput falling behind, and latency SLOs. Do not alert solely on a fixed heap-used percentage.

## 15. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| Setting `-Xmx` equal to the live set | Leaves no space for allocations during GC or overhead | Add headroom based on allocation rate, cycle duration, and safety |
| Treating `heap used` as exact live set | Includes unreclaimed dead objects, generations, and phase differences | Estimate across multiple GC cycles and retention analysis |
| Using `ΔheapUsed/Δt` as allocation rate | GC may reclaim bytes during the interval | Use allocation metrics/profiling and defined intervals |
| Sizing from an hourly average allocation rate | Misses short bursts that trigger stalls | Monitor short windows and sustained peak rates |
| Using STW pause duration as `T_concurrent` | GC pause and concurrent collection differ | Use appropriate cycle/progress durations or time-to-reclaim |
| Equating headroom with OS free RAM | Java heap, RSS, direct memory, and cgroups are separate layers | Track heap and process-level memory budgets separately |
| Assuming `-Xmx8g` immediately consumes 8 GiB of RAM | Max does not mean immediately committed/RSS | Check capacity/committed and OS limits |
| Setting `-Xmx` right against the container memory limit | Leaves no room for metaspace, stacks, direct/native memory | Budget both heap and non-heap |
| Treating `SoftMaxHeapSize` as a hard limit | ZGC can exceed the soft limit up to `-Xmx` | Use as a soft target and verify hard max |
| Using the `ZGenerational` flag on JDK 24+ | Non-generational ZGC was removed | Use current generational ZGC; omit legacy flags |
| Assuming ZGC's short pauses mean it cannot cause latency | Allocation stalls and CPU contention can still happen | Inspect stalls + p99 + CPU |
| Concluding a high allocation rate means a leak | Many objects may die immediately | Inspect live set across GC cycles |
| Repeatedly raising heap when live set grows unbounded | GC cannot reclaim reachable objects | Fix retention and cache/queue bounds |
| Blindly increasing GC threads | GC steals CPU from mutators, potentially worsening p99 | Measure/compare collector throughput vs CPU balance |
| Assuming every JDK has Shenandoah with identical modes/flags | Builds/versions differ | Verify collector and options on the actual runtime |
| Summing JFR allocation samples as exact total bytes | Sampling is not an exact counter of all allocations | Use proper tooling/weighting |
| Calling `System.gc()` repeatedly to "measure live set" | Forcing GC distorts workloads and latency | Use appropriate profiling/observation, weighing impact |
| Measuring only at idle, never during bursts | Fails to capture peak allocation pressure | Run representative workloads and capture peaks |
| Claiming SLO compliance after tweaking one GC flag | Latency is also affected by I/O, locks, CPU, and network | Measure actual end-to-end request latency |

## 16. Self-Check Exercises with Answers

**Exercise 1.** Live set 2 GiB, allocation rate 0.5 GiB/s over 3 seconds, safety margin 1 GiB. What budget does `L + A×T + S` give?

**Answer:** `2 + 0.5×3 + 1 = 4.5 GiB`. This is only an **initial estimate**, not a guarantee that the JVM will run cleanly at `-Xmx4.5g`.

**Exercise 2.** Java heap used drops from 4 GiB to 2 GiB between two measurements. Is the allocation rate during that interval necessarily negative?

**Answer:** No. GC may have reclaimed more bytes than the application newly allocated; allocation rate is inherently the rate of **new allocations**, which is non-negative under standard definitions.

**Exercise 3.** On JDK 25, should you add `-XX:-ZGenerational` to run ZGC in the old mode?

**Answer:** No. Non-generational mode was removed in JDK 24. Use current ZGC with `-XX:+UseZGC`; size the heap based on your workload.

**Exercise 4.** Does `-Xmx8g -XX:SoftMaxHeapSize=6g` mean the JVM is guaranteed to always keep 2 GiB of RAM free?

**Answer:** No. Soft max is a **soft goal**; ZGC may exceed 6 GiB up to 8 GiB, and the difference is not a guarantee of permanently available physical memory.

**Exercise 5.** A service has a nearly stable live set, yet allocations jump 10× during bursts. Is this necessarily a memory leak?

**Answer:** No. It may be an increase in temporary objects. Check allocation stalls, GC capacity, and traffic/concurrency.

**Exercise 6.** GC pause is only 1 ms, yet request p99 hits 200 ms. Can you immediately rule out GC as a suspect?

**Answer:** No. Concurrent GC can cause allocation stalls or CPU contention; meanwhile, high p99 could stem from I/O/locks/network. Correlate the timeline and actual traces.

**Exercise 7.** A container has a 4 GiB limit, the application sets `-Xmx4g`, and it gets OOMKilled even though heap used never reached 4 GiB. What could be the cause?

**Answer:** The JVM also uses non-heap/native memory; a process/container is more than just the Java heap. Account for RSS/cgroup and off-heap memory.

**Exercise 8.** Why shouldn't you multiply a 0.5 ms `STW` pause by the allocation rate to size ZGC's entire headroom?

**Answer:** ZGC performs most work **concurrently** over a cycle longer than the pause. Headroom must sustain allocations while the collector has not yet freed enough space, plus related overhead.

**Exercise 9.** If `MemoryMXBean.getHeapMemoryUsage().getUsed()` reports 2 GiB, is the live set guaranteed to be 2 GiB?

**Answer:** No. That is a heap-used snapshot, not an exact liveness measurement of all objects.

**Exercise 10.** A JFR recording has many `ObjectAllocationSample` events; is the sum of those sample bytes the JVM's total allocations?

**Answer:** No. Those are sampled data. Use proper profiler/weighting methodology or metrics that explicitly define total allocated bytes.

**Exercise 11.** Why can increasing `-XX:ConcGCThreads` be both helpful and harmful?

**Answer:** GC can keep up with allocations faster, but competes more aggressively with application threads for CPU. Measure latency/throughput and CPU to decide.

**Exercise 12.** The live set grows continuously due to an unbounded queue. Will increasing `-Xmx` solve the issue permanently?

**Answer:** No. You need retention control and backpressure; increasing heap only delays hitting the limit.

**Exercise 13.** Given `-Xmx6g` and a 3 GiB live set, can you say exact headroom is always 3 GiB?

**Answer:** No. At any moment, the heap also holds unreclaimed dead objects, new allocations, GC overhead, etc. `-Xmx - live set` is not the exact usable free space.

**Exercise 14.** The 1-minute average allocation rate is 200 MiB/s, yet a 5-second window spikes to 900 MiB/s. Should you size for 200 or 900?

**Answer:** Evaluate the **sustained peak rate** over a GC-relevant window alongside live set and CPU; do not use the 200 average and ignore 900. You may need headroom, burst reduction, or backpressure.

**Exercise 15.** `AllocationPressureDemo` prints `transient.requestedMiB=512`. Can you conclude the allocation rate is 512 MiB/s?

**Answer:** No. The program only prints the total logical payload allocated by the loop. To get MiB/s, you must measure **time** and actual allocations.

**Exercise 16.** Why test both steady state and bursts after adjusting heap size?

**Answer:** Steady state may have plenty of free space so GC keeps up easily, whereas bursts drain headroom rapidly and trigger stalls/high p99. You must validate on a representative workload.

### Self-Assessment Checklist

- [ ] I distinguish live set, heap used, allocation rate, heap committed/max, and RSS.
- [ ] I understand **headroom for concurrent GC** is not just `max - live set`.
- [ ] I know `L + A×T + S` is a **heuristic**, not a guaranteed formula.
- [ ] I do not confuse GC pause time with concurrent GC cycle duration.
- [ ] I track allocation rate during both steady state and bursts, not just long-term averages.
- [ ] I distinguish temporary object pressure from memory leaks/retention.
- [ ] I know current ZGC from JDK 24 onward is **generational-only**.
- [ ] I understand `-Xmx` is a hard heap limit and `SoftMaxHeapSize` is a soft target.
- [ ] I read GC logs/JFR and interpret JMX snapshots with clear awareness of their limits.
- [ ] I do not treat JFR sample counts/sizes as exact total allocation bytes.
- [ ] I budget RAM separately for direct/native memory, stacks, metaspace, and container overhead.
- [ ] I evaluate stalls, p99, CPU, RSS, throughput, and GC progress after changes.
- [ ] I can run `HeadroomBudgetDemo.java` and understand `AllocationPressureDemo.java` is not a profiler.

## 17. Official, Current Documentation

1. [Oracle Java SE 25 — HotSpot GC Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html): selecting and tuning current HotSpot collectors.
2. [Oracle Java SE 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): heap requirement for live set + headroom, `-Xmx`, `SoftMaxHeapSize`, and note on generational-only ZGC.
3. [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:+UseZGC`, `-Xms`, `-Xmx`, `-XX:ConcGCThreads`, unified logging `-Xlog`, and JFR startup.
4. [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.dump`, `JFR.stop`, and process diagnostics.
5. [Oracle Java SE 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): JFR, performance/GC events, and latency analysis.
6. [Oracle Java SE 25 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): reading heap usage via JMX.
7. [Oracle Java SE 25 — `MemoryUsage`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html): `used`, `committed`, `max`, and metric semantics.
8. [OpenJDK JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): change implemented in JDK 24, avoiding obsolete options.
9. [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): design basis of generational ZGC.
10. [dev.java — ZGC Overview](https://dev.java/learn/jvm/tool/garbage-collection/zgc-overview/): clear explanation of why headroom beyond the live set is needed and why tuning should start with `-Xmx`.

**Summary:** For low-latency GC, **live set** determines non-reclaimable data, **allocation rate** determines how fast allocation space is consumed, and **headroom** keeps the application running while concurrent GC has not yet reclaimed enough space. A starting model is `heap ≳ peak live set + peak allocation rate × time for GC to catch up + safety`, but this must be verified using JFR, GC logs, CPU, RSS, and application latency under real load. With current generational ZGC, prioritize verifying `-Xmx` and workload behavior before tuning many flags.