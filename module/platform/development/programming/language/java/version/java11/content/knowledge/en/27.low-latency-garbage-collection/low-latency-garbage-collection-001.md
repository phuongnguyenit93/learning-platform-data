# Java 11+ — Low-Latency GC: ZGC and Short-Pause Collection Goals

## 1. What Problem Does ZGC Solve?

**ZGC** (*Z Garbage Collector*) is a HotSpot garbage collector designed to reduce **application thread pause times caused by Garbage Collection (GC)**, especially when the heap is large or a service is highly sensitive to **tail latency**. ZGC was introduced in JDK 11 under **JEP 333** as an **experimental** feature and has since evolved into an officially supported production collector; modern JDKs only include **Generational ZGC**.

Consider the problem using a Java service:

- When a request needs 10 ms for business processing but the JVM encounters a 100 ms **Stop-The-World (STW) GC pause**, the request can slow down significantly even though the application code itself has not changed.
- If optimization only looks at **average throughput** and ignores p99/p99.9, a small number of slow requests can still violate the SLA.
- If the heap grows to tens or hundreds of GB, a GC that must pause all application threads to traverse/move the entire live object set can produce unacceptable pauses.

ZGC solves this by shifting **most of the heavy work** — marking, liveness/availability processing, relocation preparation, and object relocation — into **concurrent phases**, meaning they **run concurrently with application threads**. The GC still has a few **very short STW synchronization points**, but the amount of work performed at those points is designed to be bounded and does not scale directly with the entire heap or live set like the large STW phases of many other designs.

**Original design goals of ZGC in JDK 11:**

1. **GC pauses not exceeding roughly 10 ms** (the goal in JEP 333, **not a hard real-time guarantee**).
2. Pause times do not increase with heap size or the live object set (*live set*) under intended design conditions.
3. Support heaps ranging from relatively small sizes up to multiple TB on appropriate systems.

In Oracle's modern ZGC documentation, GC pauses are typically described as being on the order of **a few milliseconds or less**. This **does not mean** that request latency, the entire GC cycle, allocation stalls, or total application runtime must all be under 10 ms.

### Key Point

> **“Low-pause GC” does not mean “no pause”, “no overhead”, “no OutOfMemoryError”, or “every request responds in under 10 ms”.** ZGC prioritizes reducing GC STW intervals, while throughput, CPU, memory headroom, and the impact on application tail latency must still be measured under real workloads.

## 2. Java 11 and Modern ZGC: Distinguishing by Version

This is the most important section for avoiding outdated guidance.

| JDK Version | ZGC Status | Selection / Key Points to Remember |
| --- | --- | --- |
| **JDK 11** | **Experimental** under **JEP 333**; initial implementation is **non-generational**. Initial release supported Linux/x64. | Requires `-XX:+UnlockExperimentalVMOptions` **before** `-XX:+UseZGC`; must verify the actual platform and JDK build. |
| **JDK 15** | **Production feature** under **JEP 377**. | Selected via `-XX:+UseZGC`; **no need** for the experimental unlock flag just to enable ZGC. |
| **JDK 21** | **Generational ZGC** added under **JEP 439** as an opt-in mode; non-generational still exists. | `-XX:+ZGenerational` is a **historical transition-era flag**, not a command to copy into the latest JDK. |
| **JDK 23** | **Generational ZGC becomes the default** when ZGC is selected, under **JEP 474**; non-generational is deprecated. | No need to explicitly request generational mode to get the default behavior. |
| **JDK 24 and later** | **Non-generational ZGC is removed** under **JEP 490**; ZGC is generational-only. | Use `-XX:+UseZGC`. **Do not instruct enabling/disabling `-XX:ZGenerational` as a valid current configuration.** |

**The focus of this lesson is ZGC as still used today**, while experimental JDK 11 details are noted for reading, understanding, and properly operating Java 11 systems. Applying old limitations from the experimental release (for example, “ZGC only ever runs on Linux” or “ZGC has no generations”) to modern JDKs is not recommended.

Note that **`-XX:+UseZGC` is not the default collector on every JVM**. When unspecified, HotSpot may choose another collector such as G1 depending on version, environment, and configuration. Do not look at a JDK version and assume ZGC is already enabled; verify via logs, MXBeans, or JVM flags.

### 2.1. Command for JDK 11 — Only on Actually Supported Builds/Platforms

```bash
# Initial JDK 11 ZGC: Linux/x64, experimental.
java -XX:+UnlockExperimentalVMOptions -XX:+UseZGC \
  -Xms128m -Xmx256m \
  -Xlog:gc*:file=zgc11.log:uptime,level,tags \
  ZgcGcProbe ZGC
```

This is the command for the `ZgcGcProbe` class in section 8 after compilation, **if** the installed JDK 11/Linux/x64 build supports ZGC and the heap limits are appropriate. Do **not** run it on JDK 11/Windows and treat failure to enable ZGC as a bug in the Java application. For Java 11, `-XX:+UnlockExperimentalVMOptions` must appear **before** `-XX:+UseZGC`.

Initial JDK 11 also had experimental limitations such as lack of support for class unloading and compressed oops/class pointers in that configuration. Those are **historical version-specific limitations**, not characteristics of ZGC across all current JDKs. If you still must operate JDK 11, check the **exact vendor/build/update release** and documentation for that distribution instead of extrapolating from new JDK docs.

### 2.2. Modern Command — Selecting Generational ZGC with One Flag

```bash
# Example for JDK 24+ / modern HotSpot.
java -XX:+UseZGC -Xms128m -Xmx256m \
  -Xlog:gc*:file=zgc.log:uptime,level,tags \
  ZgcGcProbe ZGC
```

Do not add `-XX:+ZGenerational` because non-generational mode was removed in JDK 24. There is also no need to add `-XX:+UnlockExperimentalVMOptions` just to run modern ZGC.

**Do not copy the entire configuration from a JDK 11 setup to JDK 24+**: the collector has changed significantly, especially regarding **young/old generations, barriers, ergonomics, log events, and tuning flags**.

## 3. STW Pause, Concurrent Cycle, and Request Latency Are Three Different Measurements

An application might look like this on a timeline:

```text
Time --------------------------------------------------------->

Application threads:
RUN -------- |STW| -------- RUN ---------------- |STW| ----- RUN

ZGC worker threads:
              [ Concurrent Mark / Relocate / Reclaim ........ ]

Request A:
    start ------- work / waiting / lock / I/O ----------- end

GC pause duration:  only the |STW| part reported by GC
GC cycle duration:  entire GC processing span, including concurrent phases
Request latency:    from request arrival to response, comprising many components
```

| Metric | What Is It Measuring? | What Should Not Be Concluded |
| --- | --- | --- |
| **GC STW pause** | Time the JVM halts application threads for a GC pause phase. | Not the total GC cycle duration. |
| **Concurrent GC cycle** | GC performs most of its work while application threads keep running. | Not that the application is frozen for that entire duration. |
| **Allocation stall** | An allocating thread must wait when GC/allocator cannot yet provide suitable memory. | Not identical to a “GC STW pause”, even though it also slows requests. |
| **Request end-to-end latency** | Time to process an HTTP/RPC/task from start to finish. | Not determined by GC alone. |
| **p99/p99.9 latency** | The 99th/99.9th percentile of observed requests. | Cannot be inferred solely from the largest pause in a GC log. |
| **Throughput** | Requests/s, jobs/s, MB/s, or work completed per unit time. | That the GC with the lowest pause always achieves the highest throughput. |
| **GC CPU** | CPU core-time spent by GC threads, especially concurrent workers. | You cannot look only at STW pauses to know CPU cost. |
| **Heap occupancy / RSS** | Used heap and resident memory of the process/container. | Not the same metric; native memory resides outside the Java heap. |

For example, ZGC logging `Pause Mark Start 0.02ms` does not prove that requests were only delayed by `0.02ms`: during the same period, a request might wait 200 ms for a database, stall on a thread pool, experience CPU throttling, or hit an allocation stall. Conversely, a p99 spike should not be blamed on ZGC by default without **correlating timestamps, GC logs, and tracing**.

**Short-pause goals are design targets, not hard real-time guarantees.** OS scheduling, safepoint synchronization, native code, contention, page faults, and other factors can still affect latency. You need to define a dedicated SLO for the application and test under real load.

## 4. Core Mechanism: Most Work Is Done Concurrently

A ZGC cycle can be understood conceptually:

```text
       GC needs to start a cycle
                     |
             +-------v--------+
             | STW sync point |
             | Pause Mark ... |
             +-------+--------+
                     |
               Concurrent Mark
        traverse/mark live objects
        while Java threads keep running
                     |
            +--------v--------+
            | STW sync point  |
            | end mark        |
            +--------+--------+
                     |
         Concurrent Prepare Relocation
         identify regions/objects to move
                     |
             +-------v--------+
             | STW sync point |
             | relocation     |
             +-------+--------+
                     |
             Concurrent Relocation
          move/update references
          while Java threads keep running
```

This is a **conceptual diagram of ZGC**, particularly helpful when reading **non-generational ZGC** logs. On modern **Generational ZGC**, the system further divides into young/old generations, GC activities follow minor/major structures, and phase/log names may differ. Do not use this diagram to claim that every JVM version has the exact same number of phases, log order, or reference-management mechanism.

### 4.1. Concurrent Marking

While the app is running, Java threads can **allocate new objects** and **mutate references**; meanwhile, GC needs to find objects that are still reachable. Preserving the correctness and consistency of the object graph is the core challenge of concurrent marking.

ZGC combines concurrent marking/relocation algorithms with **barriers** at appropriate reference accesses. The barriers coordinate with GC state to ensure references remain valid as objects move and reference relationships change.

### 4.2. Colored Pointers and Load/Store Barriers

One of ZGC's key architectural ideas is **colored pointers / metadata bits in references** and **barriers** that detect or process references according to GC state. You can picture it as:

- A reference carries GC state metadata, not just a raw object address.
- A **load barrier** can inspect/heal a reference as required by the algorithm.
- With **Generational ZGC**, reference writes across generations are also tracked via **store barriers** and related mechanisms.
- When GC moves an object concurrently with Java threads, barriers ensure the application continues accessing the correct object.

**Do not misunderstand:** using colored pointers is a **HotSpot implementation detail**, not a Java syntax or API allowing programmers to manipulate pointer bits directly. Specific bit layouts, barrier counts, and reference-tracking mechanics vary by JDK and CPU architecture.

### 4.3. Why Does a “Large Heap” Not Force “Large Pauses”?

In a collector where most marking/compacting happens **during STW**, the amount of work pausing the application can grow sharply with the live set/heap. ZGC strives **not to do most of that work in STW**, so increasing the heap does not directly lengthen STW phases proportionally.

Even so, **concurrent work must still complete**. A large heap or high allocation rate can require more CPU/memory/time for GC, and insufficient headroom can cause **allocation stalls** or out-of-memory errors. “Pause does not depend directly on heap size” does **not** mean “no need to size the heap” or “ZGC always fits every machine”.

## 5. Modern Generational ZGC: Young and Old

Many Java workloads share a common property: **most objects are allocated and die young**. A **generational** collector can exploit this by handling newly allocated and long-lived objects with different strategies.

With modern Generational ZGC:

- **Young generation** holds many newly allocated objects and is typically collected frequently.
- **Old generation** holds longer-lived objects, managed at an appropriate frequency and with appropriate handling.
- The JVM can adapt generation sizes/collections and allocate GC threads dynamically according to load.
- The GC still aims for **concurrent work + short pauses**, without turning a young collection into a mandatory “full-heap stop”.
- Barriers and bookkeeping help track references, especially when references cross between generations.

This mechanism appeared as an option in JDK 21, became the default when ZGC is selected in JDK 23, and became the **only** mode starting in JDK 24.

### Do Not Treat Non-Generational Thinking as Current Knowledge

An article from the Java 11 era may state “ZGC is non-generational” — that was **true for the initial experimental release**, but **false as a description of current ZGC**. When analyzing a log containing young/old or minor/major markers on a newer JDK, do not call it a bug or a different GC.

At the same time, **do not invent meanings for log phrases** solely from the words “Major/Minor”; consult the documentation for the exact JDK, JFR events, and GC log labels. G1 and ZGC use phase names and accounting semantics that can differ.

## 6. Choosing Between ZGC and G1: Based on Real Goals

| Criterion | **ZGC** | **G1** |
| --- | --- | --- |
| Design priority | **Very short pauses**, scalability to large heaps. | Balance between throughput and pause predictability for many server applications. |
| Workload characteristics | Most GC work is concurrent; requires CPU and headroom. | Concurrent marking combined with STW evacuation/collection phases. |
| Tail latency | Can help if **GC STW pauses** are genuinely a major source of latency. | May already suffice for the SLA if current pauses are short and stable. |
| Throughput | Concurrent barriers/GC workers add overhead; not faster by default. | Can achieve strong throughput in many workloads; must be benchmarked. |
| Heap | Operates across a wide heap range, often valuable when the live set is large and latency is strict. | Effective across many heap sizes, depending on configuration and pressure. |
| Tuning | Prioritize **`-Xmx`, headroom, CPU**; avoid tuning internal flags prematurely. | Has its own heuristics/flags; do not copy flags between the two collectors. |
| Signals to switch | GC pauses are a major contributor to p99/p99.9, with sufficient resources for concurrent GC to run. | When throughput/resource cost matters more than tiny pauses, or the SLA is already met. |

Do not enable ZGC for every application just because of the label “low latency”. For a throughput-oriented batch job or a tightly CPU/memory-constrained container, another collector may fit better. Before deciding, measure **actual SLOs** and compare p99, QPS, GC logs, CPU, heap, and RSS — not just a single `Pause Mark ...` line.

## 7. Heap Headroom: The Condition for Concurrent GC to Keep Up with Allocation

The most important knob when tuning ZGC is usually choosing the **maximum heap `-Xmx`**.

ZGC simultaneously needs to:

1. Hold the **live set** (application objects that remain reachable).
2. Satisfy new allocations from application threads while GC is processing concurrently.
3. Have memory/time to relocate, reclaim, and manage objects without making threads wait long.

If the live set is already close to `-Xmx` or the allocation rate is too high relative to concurrent GC speed, you can encounter **allocation stalls** or even `OutOfMemoryError`. ZGC cannot “turn scarce RAM into zero-pause GC”.

### 7.1. Key Knobs

| Flag / Setting | Meaning | Caveat |
| --- | --- | --- |
| `-XX:+UseZGC` | Selects ZGC on supported HotSpot builds. | Not the default on every JVM. |
| `-Xmx<size>` | **Hard heap limit** used by the JVM. | Needs headroom for allocation rate + live set; do not set too close to the process/container RAM limit. |
| `-Xms<size>` | Initial/minimum heap size. | Setting equal to `-Xmx` can reduce commit/uncommit churn, at the cost of footprint/startup. |
| `-Xlog:gc*` | Unified Logging for GC and related tags. | Additional logs add overhead/disk usage; use file rotation and protect data. |
| `-XX:SoftMaxHeapSize=<size>` | Soft target ZGC tries not to exceed if possible. | **Not a hard cap**; allowed to grow up to `-Xmx` to avoid stalls. **Available since JDK 13**, not a mandatory JDK 11 flag. |
| `-XX:-ZUncommit` | Disables returning unused heap pages to the OS. | **Uncommit feature added in JDK 13**; may increase footprint. |
| `-XX:ZUncommitDelay=<seconds>` | Delay before unused pages become eligible for uncommit. | Use only if the runtime supports it; do not copy onto initial Java 11. |
| `-XX:ConcGCThreads=<n>` | Limits/adjusts the number of concurrent GC workers when truly needed. | The JVM usually has good heuristics; setting too low can make GC fall behind, too high can contend for CPU. |
| `-XX:+AlwaysPreTouch` | Proactively touches heap pages at startup. | Can strongly impact startup and RAM/commit; test carefully, not enabled by default. |

**Special Notes:**

- On **JDK 11**, the supported flag set differs from modern JDKs. Do not present `SoftMaxHeapSize`, `ZUncommitDelay`, or `ZGenerational` as options guaranteed to exist in Java 11.
- On **JDK 24+**, `ZGenerational` is no longer a meaningful flag to select a mode; do not keep obsolete configurations.
- Do not use old CMS advice or deprecated/removed GC flags as setup guidance for modern ZGC.

### 7.2. Native Memory and Container Memory Limits

`-Xmx` limits the **Java heap**, not the total resident memory of the JVM process. Outside the heap, there are metaspace, thread stacks, code cache, direct buffers, native allocations, page tables, GC bookkeeping, and native libraries.

If running in a container with a memory limit, you must leave room for **non-heap/native memory**. Setting `-Xmx` equal to the container memory limit easily causes the OS to kill the process even when the Java heap has not exceeded its limit.

**Virtual memory reserved ≠ committed memory ≠ RSS**. Some ZGC techniques use virtual address mapping and metadata, so do not read a reserved address space figure and conclude it is all actual RAM in use. Use OS/container metrics, `jcmd VM.native_memory` when Native Memory Tracking is enabled, and appropriate tools.

### 7.3. Should You Set `-Xms = -Xmx`?

When the goal is extremely latency-sensitive and the machine has enough RAM, using a fixed heap and optionally pre-touching pages helps avoid some commit/uncommit costs during peak hours. However:

- Increases resident/committed footprint and affects startup.
- Not the best default configuration for every container.
- On modern JDKs, setting `-Xms = -Xmx` prevents ZGC from uncommitting below the configured minimum heap.
- You should run A/B tests and observe p99/p99.9, RSS, startup, OS memory pressure, and infrastructure cost.

When the goal is saving RAM during idle periods, uncommit is valuable, though recommitting pages can also affect latency. Choose according to workload/SLO; there is no single “universally optimal” flag set.

## 8. Complete Java 11 Program: Verifying and Comparing ZGC and G1

To avoid “guessing” which collector is running, this example uses **`ManagementFactory.getGarbageCollectorMXBeans()`**. The program generates the same allocation workload under **ZGC** and **G1**, verifying that the JVM collector name contains the requested string. GC times and allocation stalls come from **GC logs**, rather than printing a fake hardcoded number.

Characteristics of the lab exercise:

- Has **2 independent allocating threads**.
- Each thread runs **60,000 iterations** and allocates a `byte[4096]` array.
- Total loops `120,000`, total **requested payload** size `491,520,000` bytes.
- Each thread retains the last **128 arrays** in a ring; total `256` arrays and `1,048,576` retained payload bytes.
- Each array has one byte written, is stored into the ring, and the loop continues; many earlier arrays become collectible.
- The payload value is the **array size requested by the code**, **excluding** headers, alignment, thread allocations, and runtime objects.
- The code does not call `System.gc()`; GC is triggered by allocation pressure and JVM ergonomics.
- Each run executes in a separate JVM/process, ensuring flags take effect at startup rather than switching collectors at runtime.

This example is not designed as a **conclusive benchmark of which collector is faster**. It is a **collector configuration check + load generation + log reading exercise**; real performance comparisons require JMH/proper benchmarks and repeated measurements under realistic workloads.

### 8.1. Source Code `ZgcGcProbe.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

public final class ZgcGcProbe {
    private static final int WORKERS = 2;
    private static final int ARRAYS_PER_WORKER = 60000;
    private static final int PAYLOAD_BYTES = 4096;
    private static final int RETAIN_PER_WORKER = 128;
    private static volatile byte[][][] retained;

    private static void allocate(byte[][][] result, int index) {
        byte[][] ring = new byte[RETAIN_PER_WORKER][];
        for (int i = 0; i < ARRAYS_PER_WORKER; i++) {
            byte[] data = new byte[PAYLOAD_BYTES];
            data[0] = (byte) (index + i);
            ring[i % RETAIN_PER_WORKER] = data;
        }
        result[index] = ring;
    }

    public static void main(String[] args) throws InterruptedException {
        if (args.length != 1
                || (!"ZGC".equals(args[0]) && !"G1".equals(args[0]))) {
            throw new IllegalArgumentException("Use: ZGC or G1");
        }

        List<GarbageCollectorMXBean> beans =
                ManagementFactory.getGarbageCollectorMXBeans();
        boolean matched = beans.stream()
                .anyMatch(b -> b.getName().contains(args[0]));
        if (!matched) {
            throw new IllegalStateException(
                    "Requested collector not active: " + args[0]);
        }

        byte[][][] local = new byte[WORKERS][][];
        Thread[] threads = new Thread[WORKERS];
        for (int i = 0; i < WORKERS; i++) {
            final int index = i;
            threads[i] = new Thread(() -> allocate(local, index),
                    "allocator-" + i);
            threads[i].start();
        }
        for (Thread thread : threads) {
            thread.join();
        }
        retained = local;

        int keptArrays = 0;
        long keptPayload = 0;
        for (byte[][] ring : retained) {
            for (byte[] array : ring) {
                if (array != null) {
                    keptArrays++;
                    keptPayload += array.length;
                }
            }
        }

        System.out.println("collector-verified=true");
        System.out.println("workers=" + WORKERS);
        System.out.println("allocation-loops=" + (WORKERS * ARRAYS_PER_WORKER));
        System.out.println("requested-payload-bytes=" +
                ((long) WORKERS * ARRAYS_PER_WORKER * PAYLOAD_BYTES));
        System.out.println("retained-arrays=" + keptArrays);
        System.out.println("retained-payload-bytes=" + keptPayload);
    }
}
```

**Regarding MXBean names:** they vary by collector and JDK; the program only checks whether the substring `"ZGC"` or `"G1"` appears in a HotSpot bean name. It does not hardcode `ZGC Cycles`, `ZGC Young Generation`, or event names from a specific JDK. If another provider does not expose a matching name, the program fails fast rather than faking a result.

### 8.2. Compiling and Running with Modern Generational ZGC

On a HotSpot **JDK 24 or later that supports ZGC**:

```bash
javac -encoding UTF-8 --release 11 ZgcGcProbe.java

java -XX:+UseZGC -Xms128m -Xmx256m \
  -Xlog:gc*:file=zgc.log:uptime,level,tags \
  ZgcGcProbe ZGC
```

The `--release 11` flag verifies **source and public Java API compatibility with Java 11**. It does **not** turn the running JVM into JDK 11 and does **not** verify GC characteristics of JDK 11 ZGC. The actual test run here used **Azul/OpenJDK 24** with **Generational ZGC**, not JDK 11 experimental ZGC.

**Exact verified stdout for the ZGC run:**

```text
collector-verified=true
workers=2
allocation-loops=120000
requested-payload-bytes=491520000
retained-arrays=256
retained-payload-bytes=1048576
```

If running on **JDK 11/Linux/x64 with ZGC**, the corresponding command needs the experimental flag from section 2.1. **Do not apply the JDK 24+ command verbatim as proof of ZGC support across all operating systems on JDK 11.**

### 8.3. Running the Same Workload with G1 as a Reference

On the same JDK with G1:

```bash
java -XX:+UseG1GC -Xms128m -Xmx256m \
  -Xlog:gc*:file=g1.log:uptime,level,tags \
  ZgcGcProbe G1
```

**Exact verified stdout for the G1 run** is also:

```text
collector-verified=true
workers=2
allocation-loops=120000
requested-payload-bytes=491520000
retained-arrays=256
retained-payload-bytes=1048576
```

The two stdouts are identical because they report the **workload and collector verification check**, not performance measurements. GC cycles, pause times, and throughput are recorded in **`zgc.log`/`g1.log`** and will vary across runs.

### 8.4. An Observed ZGC Log Excerpt on JDK 24

The following lines are an **excerpt from one actual run**; they are **not** invariant expected output:

```text
[0.012s][info][gc     ] Using The Z Garbage Collector
[0.098s][info][gc,phases   ] GC(0) Y: Pause Mark Start (Major) 0.013ms
[0.099s][info][gc,phases   ] GC(0) Y: Concurrent Mark 1.335ms
[0.099s][info][gc,phases   ] GC(0) Y: Pause Mark End 0.008ms
[0.103s][info][gc,phases   ] GC(0) Y: Pause Relocate Start 0.012ms
[0.103s][info][gc,alloc    ] GC(0) Y: Allocation Stalls:          0                0                0                0
[0.104s][info][gc,phases   ] GC(0) O: Concurrent Mark 0.344ms
[0.104s][info][gc,phases   ] GC(0) O: Pause Mark End 0.009ms
[0.147s][info][gc,phases   ] GC(0) O: Pause Relocate Start 0.173ms
```

In that run, phases labeled `Pause ...` are **GC synchronization pauses**, whereas `Concurrent Mark` is **concurrent work**, **not** time when Java threads are completely halted. The `Y` and `O` prefixes are log markers of **JDK 24 Generational ZGC**.

From seeing pauses of 0.008–0.173 ms in a single run, you cannot conclude “ZGC guarantees 0.173 ms in production”, “request p99 is under 1 ms”, or “there is no performance cost”. To test a design under large heaps/CPU pressure, you must run realistic traffic for a sufficiently long duration.

### 8.5. A G1 GC Log Excerpt in the Same Environment

```text
[0.009s][info][gc     ] Using G1
[0.057s][info][gc,start    ] GC(0) Pause Young (Normal) (G1 Evacuation Pause)
[0.058s][info][gc          ] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 48M->2M(130M) 1.336ms
[0.062s][info][gc,start    ] GC(1) Pause Young (Normal) (G1 Evacuation Pause)
[0.062s][info][gc          ] GC(1) Pause Young (Normal) (G1 Evacuation Pause) 60M->2M(130M) 0.730ms
```

Here, `Pause Young (G1 Evacuation Pause)` is a **G1 STW pause**, while ZGC uses different phases and loggers. Do not sum every line containing `GC(...)` into a single “total pause”; a line might be a start marker, heap stats, a concurrent step, or another event.

**This is not a fair comparison for selecting a GC**: the workload is short, startup/JIT are not stabilized, the heap is small, CPU/memory are uncontrolled, and the algorithms are observed in different stages. A real comparison requires multiple runs, warmup, p99/p99.9 distributions, and equal workload/throughput.

## 9. Reading GC Logs Without Confusing Phases and Times

The `-Xlog:gc*` setting is **Unified Logging** in HotSpot, available since before Java 11. Log messages typically follow:

```text
[uptime][level][tags] GC(id) [generation/phase] message duration
```

Labels to watch:

- **`Using The Z Garbage Collector` or `Using ZGC`**: helps verify the selected GC, depending on the JVM version.
- **`Pause ...`**: a phase with an STW point; extract the duration only after properly understanding the message structure.
- **`Concurrent ...`**: GC work concurrent with application threads; do not add it as a pause.
- **`Allocation Stall(s)`**: a signal that threads could not allocate immediately due to memory/collector pressure; investigate separately because it can affect tail latency.
- **Heap before/after**: used size within each event/phase, not total physical RSS.
- **`GC(id)`**: an identifier to group phases belonging to the same cycle, though do not assume one id always equals one “full STW GC”.

### 9.1. Using Log File Rotation in Long-Running Services

On HotSpot supporting Unified Logging, one way to bound file sizes:

```bash
java -XX:+UseZGC -Xmx2g \
  -Xlog:gc*:file=gc-%p.log:time,uptime,level,tags:filecount=5,filesize=20M \
  MyService
```

**`MyService` is an illustrative class name**; replace it with the actual entrypoint and classpath/module path. `%p` in the filename is replaced by the PID by HotSpot. Verify path, write permissions, and retention. Adjust tags/levels according to purpose: enabling broad `trace` logging long-term in production can generate large files and overhead and is not a good default.

If you need to investigate JVM stops due to safepoints **not only from GC**, add `-Xlog:safepoint` or tags/levels supported by the target JVM. **Do not blame every safepoint pause on ZGC**.

### 9.2. Reading a Multi-Cycle File

Procedure:

1. Confirm **JDK/vendor/version** and which GC is running.
2. Note the **time window**, time zone, and correlation with request traces.
3. Filter lines containing `Pause` and check **phase type**, **duration**, and **GC id**.
4. Separate **concurrent durations**, **allocation stalls**, **memory usage**, and **GC CPU usage**.
5. Compute percentiles of **GC STW pauses** separately; do not conflate them with request latency p99.
6. Plot over time to check correlation with **QPS, error rate, timeouts, and queue depth**.
7. Check whether heap/CPU pressure or container throttling occurred at the same time.
8. Do not draw conclusions from a few log lines or an overly short benchmark.

You can use **JDK Flight Recorder (JFR)** / JDK Mission Control to compare GC events with application events and thread states. Specific ZGC event names may differ between JDK 11 and JDK 24+, so inspect the **event metadata inside the recording being analyzed** rather than hardcoding a single “all-versions” schema.

## 10. Distinguishing Low GC Pauses from Allocation Stalls and OOM

This is a common reason why switching from G1 to ZGC **fails** to achieve the expected latency.

### Scenario A — Sufficient Headroom

```text
Java threads allocate
       |
       |       ZGC concurrent GC keeps up
       |                 |
       v                 v
  [alloc] [alloc] [alloc] [alloc] ...
       |
       v
No need to wait for GC to reclaim the whole heap in a long STW pause
```

GC cycles can complete while the application continues running; brief STW points cause minimal disruption. However, GC threads still consume CPU and require RAM to finish.

### Scenario B — Insufficient Headroom or CPU

```text
Allocation rate rises sharply
            |
            v
Live set + new allocations approach Xmx
            |
            v
Concurrent GC cannot reclaim/relocate fast enough
            |
            +--> application threads wait for allocation
            |
            +--> request latency rises
            |
            +--> possible OutOfMemoryError if memory is insufficient
```

**Very clean GC pause logs alongside bad request p99** can indicate allocation stalls, CPU contention, or other I/O issues. Check ZGC allocation stall messages, heap/free headroom, OS memory pressure, and application metrics.

### Scenario C — CPU Exhaustion

Concurrent GC is not “free”. If a container has a tight CPU limit, application threads and GC threads compete for scarce CPU. You may observe lower throughput, prolonged GC cycles, allocation rate outpacing reclamation, or queue/request timeouts.

Solutions may include **increasing CPU headroom**, reducing allocation rate, increasing heap, reducing object churn, adjusting workload scheduling, or choosing another collector after benchmarking. Do not blindly set a large `ConcGCThreads` assuming more GC threads always yields shorter pauses.

## 11. Designing a Proper Latency Benchmark

To decide whether to use ZGC in production, measure all **four groups**:

| Group | Suggested Metrics | Why It Matters |
| --- | --- | --- |
| **End-to-end latency** | p50/p95/p99/p99.9, max, timeouts by request type. | This is the SLO users actually experience. |
| **Throughput** | QPS, requests/s, jobs/s, CPU/core-time. | ZGC may trade throughput for latency; you cannot choose solely on low pauses. |
| **GC and memory** | STW pause distribution, concurrent cycles, allocation stalls, live set, allocation rate, RSS. | Proves whether differences come from the collector or memory pressure. |
| **Resources** | CPU throttling, free RAM, container limits, OS page faults, native/direct memory. | GC cannot fix CPU/RAM constraints outside the heap. |

### Fair A/B Procedure

1. Choose **one production-supported JDK/vendor/build**, fixing OS, CPU limits, and container settings.
2. Use the **same application and data**. Keep request mix, arrival rate, concurrency, cache warmup, and backpressure equivalent.
3. Launch **two separate processes**, one G1 and one ZGC, with the same initial `-Xms/-Xmx` (or clearly documented separate heap-sizing trials).
4. Warm up JIT/caches and run long enough across many GC cycles; do not draw conclusions from a single short benchmark.
5. Record **latency distribution and error rate**, not just average or “max GC pause”.
6. Collect GC logs/JFR and application logs with timestamp correlation, examining allocation stalls and GC CPU too.
7. Repeat across multiple trials, inspect variance, confidence intervals, or distributions; avoid overclaiming precision.
8. Check **headroom and container memory budget**; if ZGC uses more CPU/RAM, factor that into the decision.
9. Test normal load, burst traffic, peak data size, GC pressure, cold/warm cache, and graceful shutdown.
10. Decide based on actual SLA/SLO, resource cost, operability, and platform constraints.

For example, “JDK 24 ZGC had a Pause Mark Start of 0.013ms; JDK 24 G1 had a Pause Young of 1.336ms” is **not sufficient evidence** to conclude ZGC improves end-to-end p99 by 100x. The comparison in section 8 only tests **correct flags + triggering GC + reading logs**.

## 12. Monitoring the Collector via the Java Management API

Besides GC logging, Java provides `java.lang.management.GarbageCollectorMXBean` and `ManagementFactory`:

```java
for (GarbageCollectorMXBean bean :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println(bean.getName());
}
```

This snippet requires importing `java.lang.management.*` and placing it inside a Java method. Specific bean names vary by collector/JDK—for example, G1 and ZGC expose different beans; **do not hardcode generational bean names from JDK 24** and apply them to JDK 11.

Methods like `getCollectionCount()` and `getCollectionTime()` have semantics and support levels that depend on the collector/provider; they can return **-1** if unsupported. Do not infer **max STW pause**, “all request latencies”, or exact total concurrent GC CPU from an MXBean count alone.

In section 8, the program **only** uses bean names to **verify the collector**; performance figures must be read from GC logs, JFR, OS, and application metrics.

### Using `jcmd` When Authorized

If you need to inspect a running JVM, you can use:

```bash
jcmd -l
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

`<PID>` is a **placeholder to replace with a valid PID**, not a literal argument with angle brackets. Only inspect JVMs you are authorized to administer, because diagnostic commands can expose metadata or affect operations. Commands/outputs depend on the HotSpot build and attach state; this is **operational guidance**, not a guarantee of a Java API running across all JVMs/vendors.

## 13. When Should ZGC Configuration Be Changed?

| Symptom | Check First | Possible Action to Try |
| --- | --- | --- |
| Unusually long GC pauses | Is it really ZGC? Which JDK/version? Is it STW or another safepoint? | Read tags/duration, JFR/safepoints; update runtime if needed and supported. |
| Increasing allocation stalls | Live set, free headroom, `-Xmx`, allocation rate. | Increase headroom or reduce allocation pressure; re-measure. |
| Concurrent GC consuming high CPU | Total CPU, CPU quota, GC threads, and workload. | Control workload/CPU, review heuristics, do not force `ConcGCThreads` blindly. |
| Container OOMKilled | RSS and non-heap/direct/native memory, cgroup limit. | Reserve memory budget outside `-Xmx`, investigate native leaks. |
| Large footprint when idle | Committed heap, uncommit settings, `-Xms`. | On supported JDKs, consider ZUncommit/SoftMax; evaluate latency cost. |
| Startup too slow | `AlwaysPreTouch`, initial heap, disk/container startup. | Try reducing pre-touch/`-Xms` per goals; re-measure. |
| High p99 despite very low GC pauses | Queues, locks, DB/network, CPU scheduling, allocation stalls. | Trace requests rather than only tuning GC. |
| Throughput drop after switching from G1 | CPU overhead/concurrent work, barrier cost. | Run A/B benchmark with identical data; G1 may be better if SLA is already met. |
| Old docs require `-XX:+ZGenerational` | What is the current JDK? | On JDK 24+, drop the removed flag; use only `-XX:+UseZGC`. |
| Docs require `UnlockExperimentalVMOptions` | Is it JDK 11–14? | Only needed for experimental ZGC releases, not generally applicable on JDK 15+. |
| ZGC fails to start on Java 11/Windows | Platform limitation of the initial experimental release. | Do not treat as a code bug; use a supported JDK/platform or another GC. |

**Tuning rule:** change **one variable at a time**, and record the JDK version, flags, memory/CPU limits, QPS, p99/p99.9, and GC logs before and after. Avoid “borrowing” dozens of `-XX` flags from a blog written for JDK 11 and applying them to JDK 25 ZGC.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “ZGC never stops the application.” | ZGC still has **STW synchronization pauses**, designed to be very short. |
| “ZGC guarantees every pause is under 10 ms.” | That was the **design goal** of JEP 333, not a hard real-time SLA. |
| “Request p99 = GC pause p99.” | End-to-end latency also includes code, CPU, locks, network, DB, queues, and allocation stalls. |
| “A 20 ms GC cycle means the app is paused for 20 ms.” | A concurrent GC cycle can run while the app continues executing. |
| “Increasing the heap makes ZGC pauses grow linearly.” | ZGC is designed so most pauses do not depend directly on heap/live-set size; it is still subject to resource pressure. |
| “ZGC does not need heap headroom.” | Concurrent GC must keep up with allocation; insufficient headroom causes stalls/OOM. |
| “ZGC always uses less RAM.” | No: it needs headroom and native/GC memory; uncommit/committed/RSS also depend on configuration. |
| “ZGC always has higher throughput than G1.” | Cannot be assumed; concurrent/barrier work consumes CPU and must be benchmarked. |
| “On Java 11, `-XX:+UseZGC` alone is enough.” | Experimental JDK 11 requires `-XX:+UnlockExperimentalVMOptions` **before** the ZGC flag and platform support. |
| “Java 11 ZGC runs on every OS.” | The initial experimental release was limited to **Linux/x64**; modern support is broader. |
| “Modern ZGC is non-generational.” | False since JDK 24: **only Generational ZGC remains**. |
| “Using `-XX:+ZGenerational` is standard across all modern JDKs.” | That was a JDK 21–23 transition option; **removed in JDK 24**. |
| “`SoftMaxHeapSize` is a hard heap limit.” | No: it is a soft target that can be exceeded up to `-Xmx`. |
| “`SoftMaxHeapSize` is available in Java 11.” | No: added in **JDK 13**. |
| “`-Xmx` is the total RAM consumed by the JVM.” | No: metaspace, native memory, stacks, direct buffers, and GC data structures are separate. |
| “If GC logs look fast, tracing isn't needed.” | Request latency, stalls, and other resources are needed to pinpoint root causes. |
| “A single sample log proves the SLA.” | No: you must measure across many cycles, realistic workloads, and latency distributions. |
| “G1 and ZGC logs share the same event names/semantics.” | No: you must interpret logs for the exact version and collector. |
| “A `Concurrent Mark` line is an STW pause.” | No: concurrent work runs while application threads continue. |
| “Low GC pauses prove the app has no memory leak.” | No: a retained heap leak can still occur and eventually cause OOM. |
| “Enabling pre-touch and a fixed heap always saves RAM.” | It can increase footprint/startup; choose based on SLA and budget. |

## 15. Checklist for Applying ZGC with Short-Pause Goals

1. Define **end-to-end SLOs**: p99/p99.9, timeout/error rate, QPS; do not use GC pause as the sole SLO.
2. Know the exact **JDK/vendor/build and OS**; JDK 11 experimental Linux/x64 ZGC differs from modern ZGC.
3. If using JDK 11, verify the exact support matrix and enable `-XX:+UnlockExperimentalVMOptions -XX:+UseZGC`; this is version-specific knowledge, not a default for newer JDKs.
4. If using JDK 24+, specify `-XX:+UseZGC`; ZGC is **generational-only**, so do not use `-XX:+ZGenerational` as an optional toggle.
5. Verify the collector via GC startup logs and/or `GarbageCollectorMXBeans`, rather than guessing from the Java version.
6. Size `-Xmx` with enough room for **live set + allocation headroom + concurrent GC**; include off-heap memory and container limits.
7. Keep CPU headroom for concurrent GC workers; monitor CPU throttling.
8. Record GC logs using `-Xlog:gc*` or specific tags with appropriate rotation/retention.
9. **Separate metrics**: STW pauses, concurrent cycles, allocation stalls, request latency, throughput, heap/RSS, and GC CPU.
10. Use JFR/tracing/application metrics for time correlation; do not blame every spike on ZGC.
11. Compare against G1 on the **same app/workload/JDK/heap/resource limits** across multiple runs; do not extrapolate benchmarks from a short demo.
12. Only use `SoftMaxHeapSize`/`ZUncommit` on supported versions and when you understand the footprint–latency trade-off.
13. Evaluate `-Xms = -Xmx`/pre-touch based on RAM and startup budgets rather than enabling blindly.
14. If allocation stalls/OOM appear, investigate headroom and allocation pressure; low GC pauses do not rule out stalls.
15. Keep applications on supported JDK releases, and do not copy old/obsolete flags onto current collectors.
16. When reporting, state **collector, version, flags, heap, CPU/memory limits, workload, time window, latency percentiles, and log evidence**.

### Official and Current References

- [OpenJDK JEP 333 — ZGC: A Scalable Low-Latency Garbage Collector (Experimental, JDK 11)](https://openjdk.org/jeps/333)
- [Oracle JDK 11 Release Notes — JEP 333, sub-10 ms goal and Linux/x64 limits of the experimental release](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html)
- [Oracle Java SE 11 — Garbage Collection Tuning: The Z Garbage Collector](https://docs.oracle.com/en/java/javase/11/gctuning/z-garbage-collector4.html)
- [Oracle Java SE 11 — `java` command, `-XX:+UseZGC` and Unified Logging `-Xlog`](https://docs.oracle.com/en/java/javase/11/tools/java.html)
- [OpenJDK JEP 377 — ZGC: A Scalable Low-Latency Garbage Collector (Production, JDK 15)](https://openjdk.org/jeps/377)
- [OpenJDK JEP 439 — Generational ZGC (JDK 21)](https://openjdk.org/jeps/439)
- [OpenJDK JEP 474 — ZGC: Generational Mode by Default (JDK 23)](https://openjdk.org/jeps/474)
- [OpenJDK JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)
- [Oracle Java SE 24 — The Z Garbage Collector (Generational ZGC, heap sizing and uncommit)](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html)
- [Oracle JDK 13 Release Notes — ZGC uncommit and `SoftMaxHeapSize` since JDK 13](https://www.oracle.com/java/technologies/javase/13all-relnotes.html)
- [Dev.java — Deep-dive of ZGC architecture, pauses and concurrent phases](https://dev.java/learn/jvm/tool/garbage-collection/zgc-deepdive/)