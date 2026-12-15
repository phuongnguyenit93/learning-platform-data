# Java 10 — Parallel G1 Full GC: Distinguishing Internal Parallelism from Concurrency with the Application

## 1. Focus of This Lesson

A common question when learning about Java 10 is: **"G1 Full GC was parallelized; so do application threads run during Full GC?"**

**Short answer:** **No.** In G1, **compaction-based Full GC is stop-the-world (STW)**: application threads (*mutator threads*) pause during the Full GC window. **Parallel** here means **multiple GC workers perform collection/compaction tasks together while the application world is stopped**, not that GC and the application run at the same time.

Java 10 introduced **JEP 307 — Parallel Full GC for G1**, moving G1's fallback Full GC from a single-threaded algorithm to a **parallel mark–sweep–compact** mechanism. The goal is to shorten **a required Full GC pause**, especially on large heaps. This mechanism still applies on modern HotSpot JDKs.

Confusion arises because **G1 itself also has concurrent phases** — such as **concurrent marking** while the application continues operating. Therefore, you must distinguish **three axes**:

1. **Parallel**: multiple GC workers operate together.
2. **Concurrent with application**: GC performs tasks while mutator threads continue running.
3. **Stop-the-world**: mutator threads wait at a safepoint; GC can use **one or multiple workers** during that pause.

A phase can be both **parallel** and **concurrent with the application** (like part of concurrent marking). A **parallel** phase can also be completely **STW** (G1 Full GC, young/mixed evacuation). These three terms are **not synonyms**.

This lesson teaches you to:

- Grasp Java 10's JEP 307 accurately and the conditions triggering G1 Full GC;
- Compare G1 Full GC against concurrent marking, young collections, and mixed collections;
- Identify GC workers, mutators, and safepoints via logs;
- Understand the roles of `-XX:ParallelGCThreads`, `-XX:ConcGCThreads`, and `-XX:MaxGCPauseMillis`;
- Run three standalone Java 17+ examples with verifiable outputs;
- Read `Pause Full`, `Concurrent Mark Cycle`, `Pause Remark`, and `Pause Cleanup` signals;
- Diagnose unintended Full GCs without simply increasing GC worker counts;
- Understand the limits: speedup is not linear, and concurrent does not mean never pausing.

**Version note:** JEP 307 appeared in **Java 10**; examples choose **Java 17+** because it is a suitable JDK baseline for modern practice. Code and commands were verified on **OpenJDK 24.0.2** using `javac --release 17`. Do not use obsolete logging flags from older JDKs as primary guidance.

## 2. Terminology: Parallel, Concurrent, STW

### 2.1. Parallel — Parallelism Among Workers

A GC task can be split across multiple **GC worker threads**. Picture cleaning 10 heap regions:

```text
Time -->
GC Worker 1:  [ mark region A ][ compact region D ]
GC Worker 2:  [ mark region B ][ compact region E ]
GC Worker 3:  [ mark region C ][ compact region F ]
```

Multiple workers **can progress simultaneously** on different pieces of work thanks to multiple CPUs. Thus, the phase's *wall-clock* time can be shorter than a single-worker approach, given sufficient parallelism and well-divisible work.

Yet that does not answer whether the application is running. That depends on the GC phase.

### 2.2. Concurrent — GC Works Overlapping with the Application

A **concurrent GC phase** runs while application threads can keep executing work. Example:

```text
Time ----------------------------------------------------->

Mutator A:    [request][allocate][process][request]...
Mutator B:    [compute][allocate][wait][compute]...
GC marking:            [--- concurrent mark ---]
```

This is the concept of **overlapping execution between GC and the application**, **not** a guarantee of dedicated physical CPUs for every thread simultaneously. When cores are limited, GC threads and mutators can compete for CPU and memory/cache, impacting throughput.

G1 is described as **mostly concurrent**: some GC work executes alongside the application, **yet many STW pauses remain**. Therefore "G1 supports concurrency" **does not** imply "G1 never pauses the application."

### 2.3. Stop-the-World — Mutators Wait

During an STW pause, the JVM brings mutators to a safe state (typically via a **safepoint**) and performs GC work requiring a heap stabilized per the phase's rules.

```text
Time ----------------------------------------------------->

Mutator A:  [RUN] |           PAUSED           | [RUN]
Mutator B:  [RUN] |           PAUSED           | [RUN]
GC Worker 1:      | [mark][adjust][compact]    |
GC Worker 2:      | [mark][adjust][compact]    |
                    <---- STW Full GC ----->
```

Within the same STW window, GC workers 1 and 2 **work in parallel with each other**. That **does not** mean GC workers run **concurrently with mutators**.

**Rule to remember:**

> **Parallel GC workers ≠ concurrent GC with the application.** To tell them apart, always ask **who is running**, **who is paused**, and **which GC phase is active**.

## 3. Why Did Java 10 Add G1 Parallel Full GC?

**OpenJDK JEP 307 — Parallel Full GC for G1** addressed a pre-Java-10 weakness in G1: **G1's fallback Full GC used to be single-threaded**, so when the JVM had to compact the entire heap, latency could become huge.

JEP 307 switched Full GC execution to **parallel mark–sweep–compact**, marshaling multiple GC workers to shorten the pause. Worker count relates to `-XX:ParallelGCThreads`, which also affects other STW phases such as young/mixed evacuation.

### 3.1. G1 Already Had Distinct Activities

G1 (Garbage-First) divides the heap into **regions**. In normal operation, G1 tries to collect the most rewarding parts using **smaller collection pauses**, rather than repeatedly performing full-heap compaction.

A typical operating cycle:

1. Young collections reclaim young regions via **STW parallel evacuation**.
2. When old generation needs analysis, G1 starts a **concurrent marking cycle**.
3. During the marking cycle, mutators can keep running in concurrent phases, though **STW pauses** still occur at appropriate points.
4. After marking, G1 uses multiple **mixed collections** to reclaim additional old regions, still via **STW evacuation**.
5. When these mechanisms cannot reclaim fast enough or free regions run short for allocation, **Full GC can occur as a fallback**.

JEP 307's Full GC sits at **step 5**, not as another name for concurrent marking at step 2.

### 3.2. Parallel Full GC Does Not Make G1 a "Fully Concurrent Collector"

JEP 307 **does not**:
- Allow mutators to continue running throughout Full GC;
- Eliminate STW pauses in G1;
- Guarantee every Full GC always meets the pause-time goal;
- Turn a whole-heap collection algorithm into concurrent compaction;
- Eliminate out-of-memory causes or fragmentation;
- Replace the role of normal concurrent marking.

The real improvement is **lowering the cost of a worst-case situation** by increasing parallelism **inside** Full GC. G1 operational design still prioritizes **avoiding entering Full GC**.

## 4. Comparing G1 Activities

| G1 Activity | Does the Application Keep Running During Main Work? | Can GC Workers Be Parallel? | Signal |
|---|---|---|---|
| Young evacuation pause | **No** — STW | Yes | `Pause Young` |
| Mixed evacuation pause | **No** — STW | Yes | `Pause Young (Mixed)` or equivalent pause name per JDK |
| Concurrent marking | **Yes in concurrent segments** | May have multiple marking workers | `Concurrent Mark Cycle`, `Concurrent Mark From Roots` |
| Remark | **No** — STW | JVM can parallelize work parts | `Pause Remark` |
| Cleanup pause | **No** during the pause | May use parallel work depending on stage | `Pause Cleanup` |
| **Full GC / G1 Compaction Pause** | **No** — STW | **Yes, since JDK 10 via JEP 307** | `Pause Full`, `G1 Compaction Pause`, or `System.gc()` |
| Concurrent refinement / remembered sets | **Can run concurrently with app** | GC threads per configuration | `gc+remset`/`gc+phases` logs or version docs |

**Important note:** the log line "Concurrent Mark Cycle" is **the name of a cycle**, not a promise that **every nanosecond and sub-phase of the cycle is concurrent**. For instance, `Pause Remark` and `Pause Cleanup` are still STW even though they are part of finishing marking.

Also, exact log names can differ across HotSpot versions. When diagnosing, inspect **type**, **cause**, **duration**, **phase**, and **GC ID**, rather than demanding every JDK print the exact same string.

### 4.1. G1 Young/Mixed Were Already Parallel — What Did Java 10 Change?

G1 already used parallel workers for **evacuation in young/mixed collections** before Java 10. JEP 307 fixed the **Full GC path**, which suffered latency issues from using one worker.

Thus the statement "Java 10 brought parallel processing to G1 for the first time" is **false**. Accurately, "Java 10 made **G1 Full GC** parallel, complementing G1's existing parallel and concurrent capabilities."

## 5. Inside G1 Full GC: Mark–Sweep–Compact

A Full GC runs to reclaim memory across the **entire heap** when routine incremental operations cannot keep up. Full GC can resolve issues like out-of-space or fragmentation, at the trade-off of a potentially lengthy **STW pause**.

With G1's parallel Full GC algorithm, conceptual steps include:

1. **Mark live objects**: identify objects still reachable from roots; work can be split across multiple GC workers.
2. **Prepare for compaction**: calculate new layout/destination points for live objects.
3. **Adjust pointers**: update references according to new object locations.
4. **Compact heap**: move/compact live data, freeing empty space.

These phase names reflect HotSpot implementation and may appear in `-Xlog:gc+phases=info`. Detailed sequencing and serial/auxiliary tasks can change across JDKs. **Do not claim every Full GC instruction is parallel**; mandatory sequential or synchronization steps still exist.

### 5.1. Parallel Only Reduces Work Duration, Not How Often the App Stops

Suppose a Full GC requires 800 units of work. One worker takes 800 ideal time units; four workers can split the work, yet are **not** guaranteed to take only 200, because:

- Some portions are inherently sequential;
- Splitting work and synchronizing GC workers incurs overhead;
- Workers contend for memory bandwidth/caches;
- Heap configurations, CPU quotas, NUMA, and OSes vary;
- Regions with live objects may be unevenly distributed;
- The JVM may select fewer active workers than the configured maximum.

**Do not apply the rule "2× GC threads → 2× shorter pause."** Measure real end-to-end latency on your workload.

### 5.2. Why Is Full GC Still Dangerous for Latency?

Even with many workers during the pause, **all mutators still wait** until STW Full GC finishes. If Full GC lasts 500 ms, requests needing to run Java code are stalled accordingly, regardless of how many cores the collector uses.

In systems demanding low p99 latency, even a rare Full GC can break SLAs. Therefore **the primary goal of G1 tuning is usually preventing Full GC entry**, rather than treating parallel Full GC as having completely solved the problem.

## 6. Concurrent Marking: GC and App Run Together, Yet Not Without Pauses

G1 uses **concurrent marking** to identify live data in the old generation and pick suitable regions for mixed collections. A cycle may include:

- **Concurrent Start / Initial Mark pause**: marks the starting point, piggybacked on an STW young collection.
- **Concurrent Mark**: part of reachability analysis executed while mutators keep proceeding.
- **Remark pause**: finishes marking/reference processing and tasks needing STW.
- **Cleanup pause**: determines information for the next reclamation stage; performs other activities depending on version.
- **Mixed collections** once marking results are ready: STW evacuation of young regions and selected old regions.

During concurrent intervals, GC can consume CPU alongside the application. That is the cost of shrinking STW pauses, not "free CPU."

### 6.1. Snapshot-at-the-Beginning (SATB)

G1 uses a concurrent marking approach called **Snapshot-At-The-Beginning** (SATB). It logically snapshots the heap when marking begins and uses a reference-change tracking mechanism to preserve liveness info per collector design.

Application-level explanation:

- Mutators can keep modifying the object graph while GC marks;
- The collector needs a mechanism so reference updates do not miss objects alive per the snapshot;
- Because the snapshot model may retain some objects that became garbage during marking, freeing them may wait until a later cycle;
- STW `Remark` finishes tasks needing a consistent state.

This explains why concurrent marking **differs** from freezing the entire heap for a Full GC.

### 6.2. The Duration of a Concurrent Cycle Is Not a Single STW Pause

Suppose logs report:

```text
GC(12) Concurrent Mark Cycle 50.0ms
GC(12) Pause Remark 2.0ms
GC(12) Pause Cleanup 0.2ms
```

This is **hypothetical data for explanation**, not output from the programs below. The 50 ms cycle total **does not mean** the application stopped for 50 ms. STW pauses must be inspected separately, and GC IDs/log tags show which sub-phases belong to the cycle.

By contrast, the log:

```text
GC(13) Pause Full (G1 Compaction Pause) 500.0ms
```

is a **hypothetical illustration** of an STW Full GC lasting roughly 500 ms. During that time mutators do not execute normal Java work.

## 7. What Forces G1 to Perform a Full GC?

According to modern Oracle G1 tuning documentation, a Full GC commonly appears when:
- The application allocates or promotes into the old generation too fast;
- Concurrent marking fails to finish in time to enable space reclamation;
- Evacuation fails due to insufficient space to move live objects;
- Many **humongous objects** make it hard for the heap to find required contiguous regions;
- There is an explicit request from `System.gc()` or external tools, depending on flags;
- Memory pressure or fragmentation occurs that normal young/mixed cycles cannot handle in time.

**Do not assume every Full GC is definitive proof of a memory leak.** It can arise from allocation pressure, a large live set, heap sizing, humongous allocations, a tool triggering GC manually, or misconfiguration. Inspect **GC cause** and the history of prior collections.

### 7.1. Practical Signals in Logs

Under heap pressure, G1 may log:

```text
Pause Young ... (G1 Evacuation Pause)
Evacuation Failure: Allocation
Pause Full (G1 Compaction Pause)
```

This is a **conceptual pattern**, not guaranteed to appear as three consecutive lines or identical wording in every JDK. When reading real logs, look for `Evacuation Failure`, `Pause Full`, and before/after heap stats.

If the cause is `System.gc()`, check application code, libraries, or administrative tools that invoked GC, rather than blaming a sudden workload spike.

### 7.2. Full GC Does Not Guarantee Rescue from OutOfMemoryError

Full GC attempts to reclaim/compact the heap, yet if the **live set still exceeds heap capacity** or enough free regions cannot be formed for an allocation request, the JVM may still throw `OutOfMemoryError`.

More GC workers **do not create extra RAM**. Parallelism cuts processing time; it does not turn live data into dead data and does not change configured heap size.

## 8. Observation Tools on Modern JDKs

Since JDK 9, **Unified Logging** is the modern way to inspect GC. Useful options:

| Option | Purpose |
|---|---|
| `-Xlog:gc=info` | Summary lines of GC events: young/mixed/concurrent cycle/full |
| `-Xlog:gc*=info` | Multiple GC-related log categories, including task/phases when enabled |
| `-Xlog:gc+phases=info` | Breaks down timings of GC phases |
| `-Xlog:gc+task=info` | Checks GC worker counts used in collections |
| `-Xlog:safepoint=info` | Safepoint details, VM pause times |
| `-Xlog:gc+cpu=info` | User/Sys/Real time to assist pause analysis |
| `-Xlog:gc*=debug` | High detail for diagnostics when needed; logs can get huge |

**Do not use** `-XX:+PrintGCDetails` or `-XX:+PrintGCTimeStamps` as standard examples for Java 17+, as those are legacy logging options and not the preferred current guidance.

### 8.1. How to Read `Pause Full`

Structural example:

```text
[...][info][gc,start] GC(0) Pause Full (System.gc())
[...][info][gc,task ] GC(0) Using 2 workers of 2 for full compaction
[...][info][gc     ] GC(0) Pause Full (System.gc()) ... 1.981ms
[...][info][safepoint] Safepoint "G1CollectFull", ...
```

This is an **excerpt verified on OpenJDK 24.0.2**; timestamps, byte counts, and durations must be treated as environment-dependent numbers.

How to analyze:
- `Pause Full`: this is an **STW Full GC**;
- `System.gc()`: explicit reason from the demo, not allocation failure;
- `Using 2 workers of 2`: inside the collector, **two GC workers ran for Full compaction**;
- `Safepoint "G1CollectFull"`: the JVM entered a safepoint to perform Full GC;
- About `1.981ms` is **a single measurement**, not an upper ceiling or repeatable result.

**Two workers in the log do not prove the application ran concurrently with GC**. On the contrary, `Pause Full` and the safepoint confirm this was an application pause.

### 8.2. How to Read a Concurrent Cycle

Observed log format example:

```text
GC(4) Pause Young (Concurrent Start) (G1 Evacuation Pause)
GC(5) Concurrent Mark Cycle
GC(5) Pause Remark ...
GC(5) Pause Cleanup ...
GC(5) Concurrent Mark Cycle ...
```

In the test environment, the cycle had concurrent segments and **Remark/Cleanup pauses**. The closing `Concurrent Mark Cycle` line typically summarizes cycle duration, not an STW Full GC.

**Do not equate** cycle length with the length of a single pause: read `Pause` events separately.

## 9. Complete Runnable Example 1 — Parallel Yet STW Full GC

Create file **`G1FullPauseDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class G1FullPauseDemo {
    public static void main(String[] args) {
        List<byte[]> live = new ArrayList<>();

        // Retain 16 genuinely referenced blocks.
        for (int i = 0; i < 16; i++) {
            live.add(new byte[512 * 1024]);
        }

        System.out.println(
                "beforeFull retainedBlocks=" + live.size());

        // Used to demonstrate Full GC on a properly configured JVM.
        // DO NOT use this trick to "optimize" production business flows.
        System.gc();

        System.out.println(
                "afterFull retainedBlocks=" + live.size());

        // Drop references to the 16 blocks.
        live.clear();

        System.gc();

        System.out.println(
                "afterRelease retainedBlocks=" + live.size());
    }
}
```

Compile:

```bash
javac --release 17 -encoding UTF-8 G1FullPauseDemo.java
```

Run with G1, a small heap, and explicit worker counts:

```bash
java -XX:+UseG1GC -Xms64m -Xmx64m -XX:ParallelGCThreads=2 -XX:ConcGCThreads=1 -Xlog:gc*,safepoint=info G1FullPauseDemo
```

**Stdout from the program** (excluding Unified GC Logging lines):

```text
beforeFull retainedBlocks=16
afterFull retainedBlocks=16
afterRelease retainedBlocks=0
```

**Some GC log lines observed on OpenJDK 24.0.2:**

```text
Using G1
GC(0) Pause Full (System.gc())
GC(0) Using 2 workers of 2 for full compaction
GC(0) Phase 1: Mark live objects
GC(0) Phase 3: Adjust pointers
GC(0) Phase 4: Compact heap
GC(0) Pause Full (System.gc()) 17M->17M(64M) 1.981ms
Safepoint "G1CollectFull", ...
GC(1) Pause Full (System.gc())
GC(1) Using 2 workers of 2 for full compaction
GC(1) Pause Full (System.gc()) 17M->1M(64M) 1.446ms
```

This is a **filtered excerpt**, omitting log prefixes and minor phases; timings/sizes are specific observations, not mandatory stdout on every machine.

### 9.1. Why Didn't the First Full GC Reduce Live Data?

During the first `System.gc()`, `List<byte[]> live` still holds 16 arrays. Because the arrays are reachable, GC **cannot arbitrarily discard them**. The line `17M->17M` reflects the test run's outcome, not an exact heap-size contract.

After `live.clear()`, the arrays are no longer held by the list. The second Full GC can reclaim that memory; the sample log drops to `1M`. The `1M` figure depends on the JVM.

### 9.2. What Proves "Parallel" and "STW"?

- **Parallel**: `Using 2 workers of 2 for full compaction`.
- **STW**: `Pause Full` and `Safepoint "G1CollectFull"`.

Both signals appear in **the same Full GC** — that is the core message of this lesson.

### 9.3. Note on `System.gc()`

This is **an isolated experiment**, not a recommendation to call `System.gc()` in real applications.

In typical HotSpot G1 setups, `System.gc()` can trigger `Pause Full (System.gc())`. However:
- `-XX:+DisableExplicitGC` can cause explicit GC requests to be ignored;
- `-XX:+ExplicitGCInvokesConcurrent` can change the response to an appropriate concurrent mechanism;
- Other libraries/frameworks/VMs may apply different choices;
- Only actual logs tell which collection the JVM performed.

**Therefore do not write tests asserting "every `System.gc()` call causes Full GC."** In the demo, flags were intentionally set to observe specific behavior on the verified JDK.

## 10. Complete Runnable Example 2 — G1 Concurrent Marking Still Has Pauses

Create file **`G1ConcurrentCycleDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class G1ConcurrentCycleDemo {
    public static void main(String[] args)
            throws InterruptedException {

        List<byte[]> survivors = new ArrayList<>();
        long checksum = 0;

        for (int i = 0; i < 6000; i++) {
            byte[] chunk = new byte[96 * 1024];
            chunk[0] = (byte) i;

            // Some objects live longer,
            // other blocks soon become garbage.
            if (i % 10 == 0) {
                survivors.add(chunk);
                if (survivors.size() > 140) {
                    survivors.remove(0);
                }
            }

            checksum += chunk[0];
        }

        // Brief wait so concurrent activities have a chance to finish.
        Thread.sleep(150);

        System.out.println("iterations=6000");
        System.out.println("survivors=" + survivors.size());
        System.out.println("checksum=" + checksum);
    }
}
```

Compile:

```bash
javac --release 17 -encoding UTF-8 G1ConcurrentCycleDemo.java
```

Run with G1. The `IHOP` flags below are **only to increase the likelihood of a marking cycle appearing in the demo environment**:

```bash
java -XX:+UseG1GC -Xms64m -Xmx64m -XX:MaxGCPauseMillis=20 -XX:InitiatingHeapOccupancyPercent=10 -XX:-G1UseAdaptiveIHOP -Xlog:gc=info G1ConcurrentCycleDemo
```

**Exact verified program stdout:**

```text
iterations=6000
survivors=140
checksum=3272
```

**Log excerpt observed on OpenJDK 24.0.2:**

```text
GC(4) Pause Young (Concurrent Start) (G1 Evacuation Pause)
GC(5) Concurrent Mark Cycle
GC(5) Pause Remark ...
GC(5) Pause Cleanup ...
GC(5) Concurrent Mark Cycle ...
```

In this test run:
- Marking cycles occurred;
- STW `Remark` and `Cleanup` pauses occurred;
- **No** Full GC occurred in that run's log.

### 10.1. Meaning

The program generates continuous allocations and retains a subset of blocks so G1 has data to analyze. `-XX:InitiatingHeapOccupancyPercent=10` and `-XX:-G1UseAdaptiveIHOP` alter heuristics to illustrate early marking.

There is **no guarantee** every environment will produce identical GC IDs, cycle counts, events, or durations. JDK/CPU/heap/JIT strategy can change GC results. The `iterations`, `survivors`, and `checksum` lines belong to deterministic Java logic; **GC logs are not fixed golden-file test outputs**.

### 10.2. Why Not Take the Demo's IHOP Flags into Production?

Oracle recommends using **G1 defaults** first, configuring heap and pause target as needed. Disabling adaptive IHOP and forcing a 10% threshold can trigger too many marking cycles, adding CPU overhead or throughput cost. It is suitable only in demos or diagnostics backed by measurements and data understanding.

If the production goal is avoiding Full GC, analyze allocation rate, live set, humongous regions, and concurrent mark completion time rather than copying an IHOP number from an example.

## 11. Two GC Thread Groups: `ParallelGCThreads` and `ConcGCThreads`

Two commonly confused JVM options:

| Flag | Controls | In G1 |
|---|---|---|
| `-XX:ParallelGCThreads=N` | Cap/count of workers for **parallel GC work during STW pauses** | Young/mixed evacuation; Full GC compaction |
| `-XX:ConcGCThreads=M` | Workers for **concurrent marking** phases | Work overlapping with application activity |
| `-XX:MaxGCPauseMillis=T` | **Soft goal** for pause length G1 tries to meet in routine strategy | Does not guarantee Full GC is shorter than T |
| `-XX:+UseG1GC` | Selects G1 | Avoids depending on JVM default GC selection in demos |

**Note:** the **actual** workers used can differ from the configured maximum because the JVM also considers heap size, available CPUs, cgroups/container quotas, and heuristics. The `Using X workers` line in GC logs reflects the actual decision for a collection.

### 11.1. Parallel Workers Are Not Application Threads

Setting `-XX:ParallelGCThreads=8` **does not** create 8 threads running business logic and does not make Full GC concurrent with the application. Those workers serve GC.

Setting `-XX:ConcGCThreads=2` **does not** force Full GC to use 2 workers. That is a separate setting for concurrent work.

### 11.2. Increasing GC Workers Can Slow the System

Poor choices can cause:
- CPU oversubscription on a container with only a 2-core quota;
- High work-splitting/synchronization overhead;
- Memory bandwidth contention;
- Less CPU for mutators during concurrent phases;
- Worse throughput or p99 latency.

Likewise, setting `ConcGCThreads` too low can prevent concurrent marking from finishing before the heap faces pressure, raising Full GC risk. There is no single optimal thread count for every application.

## 12. Complete Runnable Example 3 — Inspecting HotSpot GC Worker Config

The following program uses `HotSpotDiagnosticMXBean` to read the active VM options in effect. This is a **HotSpot-specific management API**, not a portable method across every JVM implementation.

Create **`G1WorkerConfigDemo.java`**:

```java
import com.sun.management.HotSpotDiagnosticMXBean;
import java.lang.management.ManagementFactory;

public class G1WorkerConfigDemo {
    public static void main(String[] args) {
        HotSpotDiagnosticMXBean vm =
                ManagementFactory.getPlatformMXBean(
                    HotSpotDiagnosticMXBean.class);

        System.out.println("g1=" +
                vm.getVMOption("UseG1GC").getValue());

        System.out.println("parallelGcThreads=" +
                vm.getVMOption("ParallelGCThreads").getValue());

        System.out.println("concurrentGcThreads=" +
                vm.getVMOption("ConcGCThreads").getValue());
    }
}
```

```bash
javac --release 17 -encoding UTF-8 G1WorkerConfigDemo.java
java -XX:+UseG1GC -XX:ParallelGCThreads=2 -XX:ConcGCThreads=1 G1WorkerConfigDemo
```

**Verified stdout on OpenJDK 24.0.2:**

```text
g1=true
parallelGcThreads=2
concurrentGcThreads=1
```

Meaning:
- `g1=true` confirms the JVM is using G1.
- `parallelGcThreads=2` is the flag value for parallel GC workers;
- `concurrentGcThreads=1` is the flag value for concurrent GC workers.

**Distinguish clearly:** the program inspects **configuration**; it does not measure which workers actually ran in each collection. To verify how many workers Full GC used, check `-Xlog:gc+task=info` when Full GC happens. To observe concurrent marking, inspect `-Xlog:gc=info` and mark-phase logs.

If a VM lacks the corresponding bean or flag, the program may not apply; that is a limitation of the HotSpot management tool, **not** a Java syntax error in `Runtime` or `Thread`.

## 13. `-XX:MaxGCPauseMillis` Is Not a Guarantee That Full GC Stays Under a Threshold

G1 tries to meet pause goals with high probability for **routine operations** using a collection-set cost-prediction model.

Example:

```bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -Xmx2g MyApp
```

This is an **illustrative command**, with `MyApp` as an existing class. `200` means a **soft goal**, not a hard real-time bound. In particular, a **fallback Full GC** can still take much longer.

JEP 307 helps reduce duration in Full GC situations, yet does not turn Full GC into a pause governed by `MaxGCPauseMillis` as if the VM could stop compaction at exactly 200 ms.

### 13.1. Application p99 Latency

Suppose an HTTP request has 20 ms of processing logic but lands right when an STW JVM Full GC lasts 400 ms. Request latency can be much higher than 20 ms. Even if Full GC uses 4 workers, **mutators still have to wait**.

When investigating latency spikes:
1. Compare request latency timestamps with `Pause Full` logs;
2. Check actual safepoint/Full GC lengths;
3. Identify the Full GC cause — heap pressure or explicit GC;
4. Inspect prior heap occupancy and allocation patterns;
5. Check non-GC factors like container CPU throttling and I/O.

Do not blame every spike on GC, yet do not rule out GC just because logs show multiple workers.

### 13.2. User / Sys / Real Time

`-Xlog:gc+cpu=info` can output:

```text
User=0.20s Sys=0.00s Real=0.05s
```

This is a **hypothetical example**:
- **User** is CPU time consumed in user mode across the involved threads;
- **Sys** is CPU time used by the OS;
- **Real** is wall-clock elapsed time.

`User > Real` can suggest the work used **multiple cores/threads**, yet is **not sole proof** that GC ran concurrently with the application. During an STW Full GC with multiple workers, User can exceed Real while mutators **remain paused**.

## 14. Distinguishing "Parallel GC" (Collector Name) from "G1 with Parallel Full GC"

Java HotSpot has another collector called **Parallel GC** (commonly selected via `-XX:+UseParallelGC`). It is **not** G1.

| Statement | Meaning |
|---|---|
| "The application uses Parallel GC" | Selects the **Parallel GC collector** |
| "G1 Full GC uses multiple workers" | The **G1 collector** is doing **parallel Full GC** |
| "G1 concurrent marking" | G1 is performing marking **alongside mutators** in concurrent phases |
| "G1 young collection is parallel" | GC workers parallelize **an STW young pause** |

**Do not confuse a collector's name with a phase's property.** Parallel GC generally prioritizes throughput with STW collections; G1 balances pauses/throughput using concurrent marking and incremental STW collections. This is only a high-level difference; picking a collector for production requires benchmarking real workloads.

Low-latency collectors like **ZGC** have different concurrent mechanisms. Do not assume they and JEP 307 G1 Full GC share the same GC schedule or pause semantics.

## 15. Summary Diagrams: Two Very Different Situations

### 15.1. G1 Full GC — Parallel Inside STW

```text
                        STW FULL GC
                  <-------------------->
Application T1:   RUN |      PAUSE      | RUN
Application T2:   RUN |      PAUSE      | RUN
GC worker #1:         |  MARK / COMPACT |
GC worker #2:         |  MARK / COMPACT |
GC worker #3:         |  MARK / COMPACT |
                       => parallel workers
                      => NOT concurrent with app
```

### 15.2. G1 Concurrent Marking — Overlapping in Time with the Application

```text
                   initial       remark      cleanup
                   STW           STW          STW
Application:   RUN |PAUSE| RUN RUN |PAUSE| RUN |PAUSE| RUN
Marking:           [start]====== concurrent ======[done]
                                   ^
                       GC can work alongside app
```

**Both diagrams are conceptual** and do not simulate exact durations or how the JVM schedules sub-phases. Real G1 also has young collections occurring inside the marking cycle and other concurrent activities.

## 16. How to Diagnose Unexpected Full GCs

### 16.1. Step One: Identify Cause, Not Just Thread Count

Run with appropriate Unified Logging:

```bash
java -XX:+UseG1GC -Xlog:gc*=info -Xmx2g MyApp
```

This is an illustrative command, not a complete program. Look for:
- `Pause Full (System.gc())` or `Pause Full (G1 Compaction Pause)`;
- `Evacuation Failure: Allocation` and collections preceding Full GC;
- Old/humongous occupancy levels;
- Duration of marking cycles;
- When the application starts seeing allocation/promotion spikes.

**Do not try to fix it by merely raising `ParallelGCThreads`** before understanding why Full GC happened.

### 16.2. Step Two: Look at Heap and Live-Object Distribution

Common causes:
- Live set approaching `-Xmx`;
- Too many caches/objects retaining references long-term;
- High allocation rate or promotion rate;
- Humongous objects occupying multiple regions and causing fragmentation;
- Concurrent marking starting too late or failing to finish in time;
- Heap sized too small for application requirements.

Note: **Memory leak** is a hypothesis to investigate with heap dumps/profilers, not a direct conclusion from a single `Pause Full` line.

### 16.3. Step Three: Prioritize Solutions at Workload and Heap Level

Evidence-based options:
1. Reduce unnecessary allocations or long-lived object counts;
2. Adjust `-Xmx` when real RAM headroom exists;
3. Review humongous allocations and buffer/array sizes;
4. Check whether concurrent marking completes in time;
5. Evaluate `-XX:ConcGCThreads` or IHOP timing **after gathering data**;
6. Compare throughput, latency, and memory footprint before/after.

Oracle's G1 tuning guide recommends starting from defaults and tuning heap and pause targets as needed. Do not force a fixed young generation size with `-Xmn` or `-XX:NewRatio`, which prevents G1 from adjusting pauses as designed.

### 16.4. Explicit Full GC Called by the Application

If logs show cause `System.gc()`:
- Find the code/library/tool calling explicit GC;
- Consider removing unnecessary requests;
- Options `-XX:+DisableExplicitGC` or `-XX:+ExplicitGCInvokesConcurrent` exist on HotSpot G1, yet carry **application consequences**; do not enable blindly without understanding library/native memory needs;
- Use staging and benchmarks before changing production policy.

**Explicitly invoked** Full GC differs from Full GC triggered by evacuation failure; the two cases need different handling.

## 17. Observe Accurately Instead of Concluding from One Line

An inspection suite should include:

| QA Question | Evidence |
|---|---|
| Is the JVM using G1? | `Using G1` / VM flags |
| Were there Full GCs? | `Pause Full` in GC logs |
| Was Full GC STW? | `Pause Full` line and corresponding safepoint |
| How many Full compaction workers? | `Using N workers ... for full compaction` or task logs |
| Was there concurrent marking? | `Concurrent Mark Cycle` and marking logs |
| Are there STWs in a concurrent cycle? | `Pause Remark`, `Pause Cleanup`, Concurrent Start pause |
| Who triggered Full GC? | GC cause: `System.gc()`, allocation failure... |
| How much heap left after GC? | Before/after figures and regions |
| Did latency improve after tuning? | p50/p95/p99 benchmarks and GC pauses |
| Were settings applied? | `-XX:+PrintFlagsFinal` or HotSpot MXBean; runtime logs |

Do not take **GC worker count** to infer application concurrency. Do not take **elapsed time of Concurrent Mark Cycle** as STW pause duration. Do not take **low post-GC heap** to prove every object was freed or there is no leak.

### 17.1. Watch Out for Log Sampling and JFR

**Java Flight Recorder (JFR)** remains an appropriate tool on modern JDKs to analyze GC events, safepoints, and application performance. When using JFR:
- Inspect pause event durations rather than only whole GC cycles;
- Place alongside application latency in the same time window;
- Distinguish young pauses, old/full GC, and marking work;
- Verify recording profile overhead/settings.

JFR is helpful when logs are too verbose or need correlation with request/application events, though it does not turn Full GC into a concurrent activity either.

## 18. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "G1 Full GC is parallel so the app doesn't stop." | **False**. Parallel Full GC is **STW**; multiple GC workers collaborate. |
| "Parallel = concurrent." | False. Parallel describes multiple workers; concurrent describes GC overlapping with mutators. |
| "G1 is a concurrent GC so it has no safepoint pauses." | G1 is **mostly concurrent**, still having young/mixed/remark/cleanup/full STW pauses. |
| "8 GC workers means the app runs alongside 8 GC threads." | No: workers in a Full GC can run while the app is stopped. |
| "JDK 10 introduced all parallelism to G1." | JEP 307 only **parallelized Full GC**, not young/mixed parallelism for the first time. |
| "Concurrent marking is Full GC." | No. Marking prepares mixed collections; Full GC is the fallback compaction path. |
| "Concurrent Mark Cycle 100 ms means the app stopped for 100 ms." | No. You must count the STW pauses inside. |
| "G1 Full GC under JEP 307 guarantees pauses under 200 ms." | No. `MaxGCPauseMillis` is a **soft goal**; Full GC can be long. |
| "Raising `ParallelGCThreads` always shortens pauses linearly." | Overhead, CPU quotas, memory bandwidth, and sequential work limit gains. |
| "`ConcGCThreads` is the Full GC thread count." | No. It is used for concurrent work like marking. |
| "Every `System.gc()` always causes Full GC." | Flags can make the JVM ignore it or use concurrent GC. |
| "Not seeing Full GC in one test means the system never has one." | No. Different workloads/heaps/traffic can trigger it. |
| "No Full GC means the app never hits STW." | Young/mixed/remark/cleanup pauses still exist. |
| "A line `User > Real` proves mutators ran with GC." | No. Parallel STW Full GC can also consume more total CPU time than wall time. |
| "G1 Parallel Full GC and `-XX:+UseParallelGC` are the same." | No. One is a capability of **G1**, the other is a **different collector**. |
| "Just raising heap guarantees eliminating GC." | Larger heaps can help, yet live set/fragmentation/behavior and RAM still need checking. |
| "Full GC is always a memory leak." | No. There are many causes, including explicit GC and rapid allocation. |

## 19. Code Review and JVM Tuning Checklist

- [ ] Does the doc clearly state **parallel G1 Full GC is STW**?
- [ ] Does it distinguish G1 Full GC from G1 concurrent marking?
- [ ] Does it note JEP 307 **came from Java 10**, while G1 already had other phases earlier?
- [ ] Does it distinguish GC workers from application mutator threads?
- [ ] Does it distinguish `ParallelGCThreads` from `ConcGCThreads`?
- [ ] Is the actual active GC verified rather than guessed from JDK version?
- [ ] Are `Pause Full` and `Using N workers` observed via logs?
- [ ] Are `Pause Remark` and `Pause Cleanup` identified within concurrent marking cycles?
- [ ] Is `MaxGCPauseMillis` understood as a soft target, not a hard SLA?
- [ ] Is calling `System.gc()` as a production optimization trick avoided?
- [ ] Are deprecated logging flags avoided when running JDK 17+?
- [ ] Is GC cause `System.gc()` distinguished from pressure/evacuation failure?
- [ ] Are allocation/promotion/live set/humongous objects checked?
- [ ] Are CPU quota/container/cgroups evaluated when setting workers?
- [ ] Are throughput and p99 latency measured instead of looking at one GC pause?
- [ ] Are the same workload, heap, JDK, and runtime compared before/after changes?
- [ ] Is copying a demo's IHOP/concurrent-threads number into production avoided?
- [ ] Is the JDK version recorded since logs and heuristics can change?

Helpful review comment:

> "The article writes 'G1 parallel Full GC runs alongside the application.' That is wrong: JEP 307 parallelizes **GC workers inside an STW Full GC**. Concurrent with the application refers to other phases like concurrent marking. Fix the description and cite illustrative GC logs."

Another comment:

> "Increasing `ParallelGCThreads` may shorten Full GC, yet does not fix why Full GCs occur. Check `Pause Full` cause and old-generation pressure before tuning."

## 20. Self-Check Questions with Answers

**1.** Which JEP introduced G1 Parallel Full GC in JDK 10?

**Answer:** **JEP 307 — Parallel Full GC for G1**.

**2.** Does G1 Full GC run concurrently with mutators?

**Answer:** **No**; it is an **STW Full GC**. Multiple GC workers can run in parallel **with each other**.

**3.** Do two GC workers compacting the heap together prove the application keeps running?

**Answer:** No. You need to know whether the phase is STW or concurrent. G1 Full GC is STW.

**4.** Which G1 activities can run alongside mutators?

**Answer:** Tasks such as concurrent marking/refinement during phases designed to be concurrent. Yet marking cycles still have STW pauses.

**5.** Is `Pause Remark` STW or concurrent?

**Answer:** **STW pause**, even though it belongs to a concurrent marking cycle.

**6.** Why does `Concurrent Mark Cycle 50ms` not mean the application stopped for 50ms?

**Answer:** Because it is the total of a cycle containing segments where GC runs concurrently with mutators; count `Pause` events separately.

**7.** What are `-XX:ParallelGCThreads` and `-XX:ConcGCThreads` used for?

**Answer:** The former is for GC workers in STW parallel work; the latter is for concurrent work such as marking.

**8.** Does `-XX:MaxGCPauseMillis=200` guarantee a G1 Full GC will not exceed 200ms?

**Answer:** No. It is a soft pause target; Full GC can be very long.

**9.** Why is `System.gc()` not an unconditionally reliable way to measure Full GC?

**Answer:** Flags or JVM implementations may ignore it or route the request to concurrent handling. Inspect logs.

**10.** Which log signal directly tells you Full GC used multiple workers?

**Answer:** For example `Using 2 workers of 2 for full compaction`.

**11.** Which lines reflect STW in the demo?

**Answer:** `Pause Full (System.gc())` and safepoint `G1CollectFull`.

**12.** Can `Pause Young` happen when G1 does not do Full GC?

**Answer:** Yes. Young/mixed evacuations are normally STW collections independent of Full GC.

**13.** Why doesn't increasing workers guarantee linear time reduction?

**Answer:** Sequential tasks, coordination, memory bandwidth, CPU limits, and imbalance incur overhead.

**14.** Is Full GC always caused by a memory leak?

**Answer:** No. It can be caused by allocation pressure, live set, humongous fragmentation, concurrent marking falling behind, or explicit GC.

**15.** When an application hits repeated `Pause Full (G1 Compaction Pause)`, what should you do first?

**Answer:** Find the GC cause and heap/allocation patterns, check if concurrent mark finishes in time, and evaluate heap headroom; do not merely raise `ParallelGCThreads`.

**16.** Is `-XX:+UseParallelGC` the flag to enable G1 Parallel Full GC?

**Answer:** No. It selects the **Parallel GC collector**. To select G1, use `-XX:+UseG1GC`; parallel Full GC is built in since Java 10.

**17.** Does `User=0.2s Real=0.05s` confirm Full GC was concurrent with the application?

**Answer:** No. Multiple workers inside an STW pause can also consume more total CPU time than wall-clock time.

**18.** Why must you still monitor p99 latency once G1 parallelizes Full GC?

**Answer:** Because mutators still wait during the STW pause; a rare yet long Full GC can still breach SLAs.

## 21. Official Sources

- [OpenJDK JEP 307 — Parallel Full GC for G1](https://openjdk.org/jeps/307): goals and **Java 10** improvement; parallel Full GC in G1.
- [Oracle JDK 25 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): G1 is a **generational, incremental, parallel, mostly concurrent, stop-the-world** collector; young/mixed phases, concurrent mark, remark/cleanup, Full GC fallback.
- [Oracle JDK 25 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): Full GC causes, evacuation failure, humongous objects, `MaxGCPauseMillis`, `ParallelGCThreads`, and `ConcGCThreads`.
- [Oracle JDK 27 — Garbage-First G1 Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): G1 model and recent recommendations on modern JDKs.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): JVM options, Unified Logging, flag meanings.
- [Dev.java — The G1 Garbage Collector](https://dev.java/learn/jvm/tool/garbage-collection/g1gc-overview/): introduction to G1 behavior, soft pause goal, and performance notes.
- [Oracle Java SE 25 — `HotSpotDiagnosticMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html): querying VM options to check HotSpot configuration.
- [Oracle Java SE 25 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/): observing GC and safepoints over time.

**Final takeaway:** **G1 Full GC has been parallel since Java 10 (JEP 307), yet it remains an STW pause.** Parallel describes **GC workers working together**; concurrent describes **GC and application overlapping in time**. G1 has concurrent marking and various STW pauses; do not treat them as Full GC. In production, prioritize **avoiding Full GC** and measure real causes/latency rather than believing more workers will stop the application from pausing.
