# Java 10 – Parallel G1 Full GC: Role of GC Thread Count and Allocated CPU Resources

> **Scope:** Java 10 → **Parallel G1 Full GC** → **Role of GC thread count and allocated CPU resources**. **JEP 307** (Java 10) parallelizes G1's **fallback Full GC** path, yet effectiveness depends on actual CPU allocated, GC worker count, live data volume, and heap allocation state. This lesson presents rules that remain valid on **JDK 17+ and modern JDKs**, avoiding obsolete logging flags/tricks; the final program was compiled and run on an available HotSpot JDK.

## 1. Learning Objectives

By the end of this lesson, you will be able to:

1. Explain why G1 tries to avoid Full GC and what **JEP 307** changed from Java 10 onward.
2. Understand **Full GC is still stop-the-world** even with multiple workers operating in parallel inside it.
3. Distinguish three work sets: **STW parallel GC**, **concurrent marking**, and **concurrent refinement**.
4. Know the roles of `-XX:ParallelGCThreads=N` and `-XX:ConcGCThreads=N`, without confusing them with `-XX:ActiveProcessorCount=N`.
5. Distinguish **host CPU**, **CPUs visible to the process**, **container quota/cpuset**, **CPU actually granted by the scheduler**, and **logical processors**.
6. Understand why maximum GC worker count **does not equal** dedicated cores, active running workers, or speedup factor.
7. Recognize **oversubscription**, CPU throttling, and diminishing returns when setting too many workers.
8. Understand the impact of raising/lowering workers on **pause time, throughput, CPU consumption, marking progress, and tail latency**.
9. Know the JVM chooses defaults automatically based on resources/heap and why you should **measure before tuning**.
10. Enable `-Xlog:gc*=info` and analyze `Pause Full` and `Using N workers of M for full compaction` on HotSpot.
11. Write and run a Java 17+ example with 2 CPUs recognized by the JVM, 2 STW workers, and 1 concurrent marking worker.
12. Understand why `System.gc()` should only be used as a **controlled test scenario**, not a production method for handling heap shortages.
13. Read logs to find real Full GC causes: allocation failure, evacuation failure, humongous objects, exhausted heap, or explicit requests.
14. Design fair A/B experiments in Kubernetes, VMs, or physical machines with identical CPU/memory limits.
15. Establish a cautious tuning policy, avoiding changing GC flags based on a tiny benchmark.

**One-sentence conclusion:** `ParallelGCThreads` determines the **worker limit for application-stopping GC work**, while **actual CPU granted by the scheduler** determines how much work can progress simultaneously. Increasing workers can shorten G1 Full GC, yet **does not create new CPU, does not make Full GC concurrent, and does not solve out-of-memory causes**.

## 2. What Did Java 10's JEP 307 Change?

G1 (Garbage-First) divides the Java heap into **regions** and tries to reclaim memory in shorter increments, with several stages running concurrently with the application. However, if it cannot reclaim fast enough or complete evacuation under current memory conditions, the JVM may have to run a **fallback Full GC**, an expensive operation.

Before Java 10, the fallback Full GC in G1 used a **single-threaded mark-sweep-compact** algorithm. **JEP 307 – Parallel Full GC for G1**, introduced in **JDK 10**, parallelized this algorithm to improve **worst-case latency**.

Conceptual comparison:

~~~text
G1 before JEP 307:
  Mutators pause
  [ 1 GC worker marks / sweeps / compacts entire heap ]
  Mutators resume

G1 since JDK 10:
  Mutators pause
  [Worker 1] [Worker 2] ... [Worker N]
       execute parallelizable Full GC phases together
  Synchronize, finish remaining work, end pause
  Mutators resume
~~~

This diagram only conveys **level of parallelism**; it does not claim every sub-phase runs concurrently or splits workload evenly. Some work remains sequential or must wait at barriers. That explains why **N workers do not yield N× speedup**.

### 2.1. Three Takeaways from the JEP Goals Themselves

- **Goal:** reduce worst-case pause times if G1 is forced to run Full GC.
- **Non-goals:** eliminate all Full GCs; nor guarantee G1 Full GC is always as fast as the Parallel GC collector across all workloads.
- **Thread-control scope:** `-XX:ParallelGCThreads` controls the pool of parallel workers G1 uses for Full GC and **Young/Mixed pauses**, not a setting exclusive to Full GC.

Both Oracle JDK 10 Release Notes and JEP 307 record this change. On modern JDKs, G1 continues using workers for GC pauses and parallelizing Full GC; no legacy special flag is needed to "enable JEP 307."

## 3. Distinguishing Full GC, Young/Mixed GC, and Concurrent Marking

Many tuning mistakes stem from lumping all GCs into one category.

| Work Type | Does the App Stop? | Primary Purpose | Thread Type Involved |
| --- | --- | --- | --- |
| **Young GC pause** | Yes, STW | Evacuate objects in the young collection set | Parallel GC workers |
| **Mixed GC pause** | Yes, STW | Collect young + a subset of old regions after marking | Parallel GC workers |
| **Concurrent marking** | Mostly runs alongside app | Assess object liveness so G1 picks old regions | Concurrent marking workers |
| **Concurrent refinement** | Can run alongside app | Process remembered-set/card refinement | Refinement threads, separate mechanism |
| **Full GC fallback** | **Yes, whole-app STW** | Broad reclamation/compaction when routine path falls short | G1 Full GC parallel workers |

This table is a general model: G1 also has brief pauses like Remark/Cleanup or auxiliary tasks, so "concurrent marking" does not mean nothing in the marking cycle stops the application.

### 3.1. "Parallel" Does Not Mean "Concurrent"

- **Parallel:** multiple GC workers advance GC work together; in Full GC, **application threads are stopped**.
- **Concurrent:** GC work proceeds **at the same time as application threads**, competing for CPU.
- **Stop-the-world (STW):** Java mutator threads pause at an appropriate safepoint, even though the JVM may use multiple native GC workers.

A Full GC with 8 workers is still an **STW Full GC**. When it lasts 2 seconds, the application suffers a pause of roughly that duration; 8 workers do not turn into 8 background threads letting the app keep serving requests.

### 3.2. Parallel Full GC Does Not Turn G1 into the Parallel GC Collector

`-XX:+UseG1GC` selects **G1**. `-XX:+UseParallelGC` selects the **Parallel collector**, a different collector with different algorithms/goals. The phrase "parallel G1 Full GC" only describes **G1's** Full GC path.

Similarly, `ZGC`/`Shenandoah` have different collection models. Do not extrapolate G1 flag/parameter results to other collectors; each collector has its own ergonomics and settings.

## 4. Three Thread Groups to Distinguish

### 4.1. `-XX:ParallelGCThreads=N`

Per the Java launcher and current G1 docs, this is the **configured/maximum parallel GC worker threads** for work during GC pauses. G1 can **use fewer workers than the maximum** depending on work volume, heap size, and ergonomics.

Example:

~~~bash
java -XX:+UseG1GC -XX:ParallelGCThreads=2 -jar service.jar
~~~

With JEP 307, the Full GC path uses parallel workers configured by this mechanism. Yet the same `ParallelGCThreads` flag can also affect Young/Mixed pauses, reference processing, and related GC tasks depending on implementation.

**There is no standard flag to "set threads exclusively for G1 Full GC" completely separate from Young/Mixed GC.** If you lower `ParallelGCThreads` to avoid Full GC CPU throttling, re-measure routine pauses because Young/Mixed may also slow down.

### 4.2. `-XX:ConcGCThreads=N`

Example:

~~~bash
java -XX:+UseG1GC -XX:ConcGCThreads=1 -jar service.jar
~~~

This flag caps threads for **concurrent GC work**, especially concurrent marking; these tasks run while the app is active, so they can **compete for CPU with request threads**. The default normally relates to `ParallelGCThreads`, described in current documentation as roughly **one-quarter** of parallel GC threads; exact numbers depend on ergonomics, JVM, and configuration.

**Common mistake:** setting `ConcGCThreads=8` and concluding Full GC definitely uses 8 workers. Full GC uses the **parallel STW GC workers** group; you cannot infer "Full GC threads" from `ConcGCThreads`.

### 4.3. Concurrent Refinement Can Have Separate Tuning

G1 also processes remembered sets/cards while the application runs. These operations can use **concurrent refinement threads**, governed by separate mechanisms/options (such as `-XX:G1ConcRefinementThreads` on supporting JDKs).

Thus you cannot claim "every concurrent G1 thread equals `ConcGCThreads`." Read exact logs/tags and target JDK documentation before changing advanced flags.

### 4.4. `-XX:ActiveProcessorCount=N` Is Not GC Thread Count

Example:

~~~bash
java -XX:ActiveProcessorCount=2 -XX:+UseG1GC -jar service.jar
~~~

This flag **overrides the processor count the JVM uses to compute some ergonomic defaults**, including GC and certain thread pools. It also affects `Runtime.getRuntime().availableProcessors()` in HotSpot examples.

It **does not**:

- Grant extra physical CPUs;
- Ensure the container exclusively owns N cores;
- Alter CPU quotas/cpusets enforced by the OS or Kubernetes;
- Turn an explicitly set `ParallelGCThreads` into N;
- Block other application/JIT/native threads;
- Guarantee Full GC uses N workers in every pause.

**Dependency chain:**

~~~text
Actual CPU resources / quota / cpuset
        |
        v
JVM detects processor count
        |  (can be overridden via -XX:ActiveProcessorCount)
        v
Ergonomics picks default GC workers
        |  (or user overrides ParallelGCThreads/ConcGCThreads)
        v
Configured max GC workers
        |
        v
GC task picks actual workers per pause
        |
        v
OS scheduler grants CPU amid contention/throttling
        |
        v
Pause wall-clock + total CPU time + application latency
~~~

Do not reverse the final arrow: **configured thread counts do not manufacture real CPU entitlement**.

## 5. How Does the JVM Compute Default `ParallelGCThreads`?

Modern JDKs usually pick worker counts based on **CPUs available to the process**, bounded by collector heuristics and heap size.

In the current Oracle G1 GC Tuning Guide:

- If the CPU thread count visible to the JVM is **at most 8**, the initial heuristic value for `ParallelGCThreads` typically tracks that count directly.
- If CPU threads exceed **8**, the value grows by a fraction of the threads above the threshold (docs describe a factor of roughly **5/8 for the portion over 8**).
- Before each pause, actual workers used can still be **capped by heap capacity**: not exceeding what aligns with `HeapSizePerGCThread` and other ergonomic factors.
- Default `ConcGCThreads` is typically roughly `ParallelGCThreads / 4`, as described in current docs.

This is a **heuristic description from the documentation**, not an immutable API you should copy to predict exact numbers across every JVM/JDK/GC phase. When you need actual values, **inspect the flags/logs of the running JVM**.

### 5.1. Configured Value ≠ Actual Workers in a Pause

In an illustrative log:

~~~text
[info][gc,init] Parallel Workers: 2
[info][gc,task] GC(0) Using 2 workers of 2 for full compaction
~~~

The first line reports the configured/initialized worker level; the second confirms **how many workers were used in a specific Full GC**. On smaller heaps or other phases, the JVM may select fewer workers than configured.

**Do not infer** from `-XX:ParallelGCThreads=8` that every Full GC always has 8 cores working simultaneously or that all eight GC workers stay equally busy.

### 5.2. G1 Usually Needs No Manual Tuning Up Front

Oracle's GC tuning guide stresses G1 is designed to balance latency/throughput via heuristics. Without evidence of CPU allocation/GC bottlenecks, keeping defaults is usually a **sensible baseline**. Tune only if metrics show misdetected CPUs, CPU throttling, pauses prolonged by worker shortage, or overhead from too many workers.

Hardcoding too many flags reduces the JVM's ability to self-adjust when heap/CPU or runtime versions change.

## 6. Host CPU Differs from CPU the JVM Can Actually Use

Different deployment environments can cause physical CPUs and "visible" CPUs to differ.

| Layer | Example | Meaning |
| --- | --- | --- |
| Host CPU | Machine has 32 logical CPUs | Total machine capacity; does not say how much the app can use |
| Affinity / cpuset | Process only allowed on 4 logical CPUs | Limits which CPUs the scheduler may use |
| Container CPU quota | Pod granted an average of 2 CPUs | Limits total CPU time per quota period; subject to throttling |
| Kubernetes CPU request | Pod requests 2 CPUs | Scheduling/relative guarantee signal, not a hard limit |
| Kubernetes CPU limit | Pod CPU capped at configured level | Cgroup quota/throttling depending on node/OS |
| JVM processor count | `availableProcessors()` returns 2 | CPU count JVM uses in ergonomics; not a license for "2 exclusive cores" |
| Configured GC workers | `ParallelGCThreads=2` | Upper/configured bound for STW GC tasks |
| Actual GC workers | `Using 2 workers of 2` | Actual count in a GC phase |
| Granted CPU time | Cgroup usage/throttling, process CPU | How much CPU the scheduler actually allowed to run |

### 6.1. HotSpot Container Awareness

Modern HotSpot supports **reading container/cgroup info** when computing memory/CPU ergonomics. However, exact behavior depends on JDK build, OS, cgroup version, cpuset/quota, and deployment setup.

Do not assume "a container with CPU limit=2 definitely yields `availableProcessors() == 2` on every Java version and cgroup." Verify with:

~~~bash
java -XX:+UseG1GC -XshowSettings:system -version
java -XX:+UseG1GC -Xlog:os+container=info -version
~~~

These commands are **runtime-dependent checks**: some details/tags may vary or be unsupported on a given OS/JDK. On Linux, check cgroup CPU quota/cpuset and CPU throttling metrics from the runtime environment. In Java code, use `Runtime.getRuntime().availableProcessors()` to see what the JVM reports.

### 6.2. `ActiveProcessorCount` Changes Detection, Not Quota

If a host has 32 CPUs while the workload is capped at 2 CPUs:

~~~bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 -jar service.jar
~~~

This setting helps the JVM size certain default thread pools as if 2 CPUs exist. Yet if the real cgroup only allows 1 CPU, the program can still **be throttled even though the JVM believes it has 2**. Conversely, if the process has 8 real cores and you set count=1, some heuristics will assume fewer resources, potentially reducing parallelism.

Therefore `ActiveProcessorCount` should **accurately reflect the CPU budget intended for the application**, not serve as a trick to speed up Full GC.

### 6.3. CPU Request Does Not Replace CPU Limit

In Kubernetes, requests influence how the scheduler places pods and shares resources per configuration, while limits are usually enforced via quotas. A pod with a high request yet low limit can still experience throttling. Without a limit, it can use idle node CPU yet also suffer contention with other workloads.

Always record **requests, limits, cpuset, CPU usage, throttling, and node contention** when benchmarking G1. Do not use `kubectl top` at a single point in time alone to conclude "there is enough CPU."

## 7. Why Don't More Workers Automatically Make Full GC Faster?

Total Full GC time can be broken down into cost components:

~~~text
T_full_pause ≈ T_setup
             + T_parallel_work_effective(N, CPU)
             + T_sync_and_sequential
             + T_scheduling_and_memory_stalls
             + T_finalize
~~~

This is an **illustrative model**, not an exact HotSpot formula. Here:

- `T_parallel_work_effective` can shrink with more workers and available CPU.
- `T_sync_and_sequential` does not disappear as N rises.
- `T_scheduling_and_memory_stalls` can **increase** when too many workers contend for CPU/cache/memory bandwidth.
- `T_setup`/`T_finalize` also carry fixed overhead.

### 7.1. Amdahl's Law as an Intuitive Model

Suppose **80% of the work is perfectly parallelizable**, the **remaining 20% is sequential**, ignoring synchronization cost. With N=4:

~~~text
Ideal maximum speedup = 1 / (0.20 + 0.80/4)
                      = 1 / 0.40
                      = 2.5x
~~~

This is a **hypothetical mathematical example**, not a G1 measurement. In practice, speedup is even lower if memory bandwidth, work imbalance, cgroup quota, or pause synchronization becomes the bottleneck.

### 7.2. When Increasing Workers Can Help

- Full GC must process lots of live data with ample parallelizable work.
- The JVM is genuinely allowed to use additional CPU cores.
- CPU is not severely throttled or contended.
- Logs confirm Full GC uses the new worker level and wall time drops.
- Latency of other pauses does not noticeably degrade.
- Memory bandwidth/cache/NUMA still have headroom.

### 7.3. When Increasing Workers Can Backfire

- Container only has a 1-CPU quota yet `ParallelGCThreads=16` is configured.
- Multiple JVMs contend for the same few physical cores.
- Heap is small and G1 already caps workers by heap scale.
- Many tiny tasks raise scheduling/synchronization overhead.
- CPU throttling lengthens **wall-clock** pause even though total GC CPU time does not shrink.
- The GC path is bound by memory bandwidth or sequential work volume.

**There is no law saying "double workers → double Full GC speed."**

## 8. CPU Throttling in Containers Can Prolong STW Pauses

Suppose a pod has a CPU quota equivalent to **2 cores**, yet a configuration forces up to **8 parallel GC threads**. When Full GC happens, the JVM can make multiple GC workers runnable simultaneously; the OS grants total CPU time only up to the quota. If workers exhaust the quota early, the cgroup can be **throttled until the next period**.

Consequences:

- GC pause measured by **real wall-clock time** can rise.
- The application is already STW, so request latency stays stretched.
- Cumulative CPU time across multiple GC threads can be high without translating into correspondingly fast real time.
- The exact same config running on an unlimited host can behave very differently than in a quota-capped pod.
- Changing worker count without recording throttling/CPU quota leads to wrong conclusions.

### 8.1. CPU Time and Wall-Clock Time Are Different Quantities

~~~text
GC workers CPU time (summed across threads) = total CPU time executed.
Wall-clock pause                             = time users actually wait.
~~~

Two threads running 100 ms each can consume about 200 ms total CPU while wall-clock time is only ~100 ms if 2 real cores are available. If only 1 core is available, real time approaches total CPU time, before scheduling overhead. This is an idealized example; real JVMs also have sequential and synchronization phases.

### 8.2. Sizing Workers to Fit the CPU Budget

When oversubscription is detected, a reasonable path is:

1. Check how many CPUs the JVM sees.
2. Check container CPU quota/request/cpuset.
3. Check parallel/concurrent GC worker flags and actual worker logs.
4. Keep heap/GC config stable and run A/B tests with workers matching the CPU budget.
5. Track Full GC **p95/p99**, Young/Mixed pauses, throughput, CPU throttling, and heap occupancy.
6. If the issue is mainly **frequent Full GCs**, find the out-of-memory/allocation cause rather than just cutting workers.

**Do not state an absolute "N = CPU quota" formula:** GC can choose fewer workers than N, and effectiveness depends on the workload.

## 9. `ConcGCThreads` and CPU Cost While the App Still Runs

STW Full GC is a different story from G1's **concurrent marking**.

Concurrent marking uses CPU while the application keeps allocating objects and serving requests. If `ConcGCThreads` is too small:

- Marking can progress slowly, especially under high allocation rates.
- G1 may fail to identify and reclaim old regions soon enough.
- Heap/free-region pressure can mount, contributing to evacuation/Full GC in bad cases.

If `ConcGCThreads` is too large:

- Marking can go faster **if real CPU is available**.
- Yet it can take CPU away from application threads, lowering throughput or raising request latency.
- If container CPU quota is low, marking and application together may hit throttling.

### 9.1. Concurrent Thread Count Does Not Directly Fix Full GC Algorithm

~~~bash
java -XX:+UseG1GC -XX:ConcGCThreads=1 -jar service.jar
~~~

This flag **is not** a way to "use only 1 Full GC worker." To control parallel STW workers, look at `ParallelGCThreads`. Even so, the two thread types have **coupled effects**: if concurrent marking falls behind, Full GC may appear more often; if STW tasks lack workers, pauses may run longer.

### 9.2. Do Not Fix CPU Starvation by Raising One Flag in Isolation

With a 1–2 core CPU quota, simultaneously raising application thread pools, ForkJoinPool, JIT compiler threads, and concurrent GC threads can push total runnable threads far past real resources. Look at the **entire process**, not just GC. `ActiveProcessorCount` affects ergonomics for several of those thread pools, so any override needs application-level performance testing.

## 10. Standalone Java 17+ Example: Reading CPU and GC Worker Settings

The program below:

- Allocates **4 blocks**, 1 MiB each, small enough for a demo.
- Reads `Runtime.availableProcessors()`.
- Uses `HotSpotDiagnosticMXBean` to read **`ParallelGCThreads`** and **`ConcGCThreads`**.
- Prints deterministic data/checksum before and after requesting GC.
- Calls `System.gc()` **once** to generate a GC event analyzable via GC logs in the test configuration.
- Does not assume post-GC heap contents are replaced or application objects vanish; `blocks` remain referenced.

**Portability scope:** `com.sun.management.HotSpotDiagnosticMXBean` is a diagnostic API in module `jdk.management` on supported JDKs, suitable for HotSpot demos, **not a portable contract across every Java VM implementation**. Reading JVM flags here is for observation, not business logic.

Save exact file **`G1FullGcCpuDemo.java`**:

~~~java
import com.sun.management.HotSpotDiagnosticMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;

public final class G1FullGcCpuDemo {
    static String vmOption(String name) {
        var bean = ManagementFactory.getPlatformMXBean(
                HotSpotDiagnosticMXBean.class);
        return bean.getVMOption(name).getValue();
    }

    static long checksum(List<byte[]> payload) {
        long sum = 0;
        for (byte[] block : payload) {
            sum += block.length;
        }
        return sum;
    }

    public static void main(String[] args) {
        var blocks = new ArrayList<byte[]>();
        for (int i = 0; i < 4; i++) {
            blocks.add(new byte[1024 * 1024]);
        }
        System.out.println("processors=" +
                Runtime.getRuntime().availableProcessors());
        System.out.println("parallel-threads=" +
                vmOption("ParallelGCThreads"));
        System.out.println("concurrent-threads=" +
                vmOption("ConcGCThreads"));
        System.out.println("bytes-held=" + checksum(blocks));
        System.gc();
        System.out.println("after-gc-bytes-held=" + checksum(blocks));
        System.out.println("explicit-gc-requested=true");
    }
}
~~~

### 10.1. Compile

~~~bash
javac --release 17 -encoding UTF-8 G1FullGcCpuDemo.java
~~~

### 10.2. Run with Fixed CPU/GC Workers for the Demo

~~~bash
java -XX:+UseG1GC \
     -XX:ActiveProcessorCount=2 \
     -XX:ParallelGCThreads=2 \
     -XX:ConcGCThreads=1 \
     -XX:-DisableExplicitGC \
     -XX:-ExplicitGCInvokesConcurrent \
     -Xms64m -Xmx64m \
     -Xlog:gc*=info:file=gc.log \
     G1FullGcCpuDemo
~~~

This command is for **POSIX shells**, using `\` for line continuation. On Windows PowerShell, put all flags on **one line** to avoid syntax differences:

~~~powershell
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 -XX:ParallelGCThreads=2 -XX:ConcGCThreads=1 -XX:-DisableExplicitGC -XX:-ExplicitGCInvokesConcurrent -Xms64m -Xmx64m "-Xlog:gc*=info:file=gc.log" G1FullGcCpuDemo
~~~

Notes:

- `-XX:+UseG1GC` explicitly chooses G1, avoiding collector-selection ergonomics.
- `-XX:ActiveProcessorCount=2` creates a stable observation setup for **how many CPUs the JVM believes are available**, without changing OS limits.
- `-XX:ParallelGCThreads=2` and `-XX:ConcGCThreads=1` pin the two distinct thread groups.
- `-Xms64m -Xmx64m` provides a bounded heap for reproducible demos; not a production heap size suggestion.
- `-XX:-DisableExplicitGC` and `-XX:-ExplicitGCInvokesConcurrent` help `System.gc()` in the **tested HotSpot environment** trigger STW Full GC rather than being ignored/converted to concurrent under some configs.
- `-Xlog:gc*=info:file=gc.log` writes logs to a **separate** file because unified logging can interleave/timestamp and alter stdout.
- These explicit-GC flags are **for testing only**; do not copy them verbatim to production to periodically force Full GCs.

### 10.3. Exact Verified Stdout

~~~text
processors=2
parallel-threads=2
concurrent-threads=1
bytes-held=4194304
after-gc-bytes-held=4194304
explicit-gc-requested=true
~~~

Explanation:

1. `processors=2`: the JVM sees 2 processors per the test override.
2. `parallel-threads=2`: the flag controlling the upper/configured bound for STW parallel GC workers is 2.
3. `concurrent-threads=1`: the concurrent marking worker setting is 1.
4. `bytes-held=4194304`: four 1 MiB arrays have total byte content 4 × 1,048,576; **not total heap usage** because object headers/ArrayList/JVM metadata add overhead.
5. `after-gc-bytes-held=4194304`: the program still holds references to the arrays, so GC is not expected to reclaim them.
6. `explicit-gc-requested=true`: code **called** `System.gc()`; this line **does not prove** Full GC ran. The actual proof is the GC log in the next step.

### 10.4. Checking Full GC and Workers in Logs

On POSIX:

~~~bash
grep -E 'CPUs:|Parallel Workers:|Pause Full|Using [0-9]+ workers' gc.log
~~~

On Windows PowerShell:

~~~powershell
Select-String -Path .\gc.log -Pattern "CPUs:|Parallel Workers:|Pause Full|Using [0-9]+ workers"
~~~

In the tested HotSpot build, the relevant lines read:

~~~text
[info][gc,init] CPUs: 28 total, 2 available
[info][gc,init] Parallel Workers: 2
[info][gc,start] GC(0) Pause Full (System.gc())
[info][gc,task] GC(0) Using 2 workers of 2 for full compaction
[info][gc] GC(0) Pause Full (System.gc()) 10M->9M(64M) 2.496ms
~~~

**This is a log excerpt with timestamps/tag padding trimmed**, not stdout and **not an exact expectation across all machines**. Specifically:

- `28 total` is the host CPU count of the test environment, **not** a universal value.
- `2 available` comes from the test JVM configuration.
- `Using 2 workers of 2` proves **two workers were used** for full compaction in that specific pause.
- `2.496ms` is only **one sample measurement** on a tiny workload, not a benchmark or SLA.
- `10M->9M(64M)` is the test run's heap summary; it can vary by JDK, heap layout, allocation, and GC ergonomics.

### 10.5. What Does This Result Prove and Not Prove?

**Can conclude:** Java code ran on the available JDK; HotSpot recognized `ActiveProcessorCount=2` and used two parallel workers for a `Pause Full (System.gc())`; pre/post-GC program output had identical logic.

**Cannot conclude:** two workers are always 2× faster than one worker; a production service will frequently hit Full GC; `System.gc()` always triggers Full GC on all JVMs; or 2 processors means the OS grants 2 dedicated physical cores. The demo only checks **mechanics** under controlled conditions.

## 11. How to Inspect Actual JVM Flags and GC Threads

### 11.1. Viewing Option Values at Startup

~~~bash
java -XX:+UseG1GC -XX:+PrintFlagsFinal -version
~~~

You can filter option names like `ParallelGCThreads`, `ConcGCThreads`, `ActiveProcessorCount`. With POSIX:

~~~bash
java -XX:+UseG1GC -XX:+PrintFlagsFinal -version 2>&1 |
    grep -E 'ParallelGCThreads|ConcGCThreads|ActiveProcessorCount'
~~~

If container CPU quotas apply, repeat with the JVM running **inside the container**, not just the host. `PrintFlagsFinal` shows JVM option states at startup; logs are still needed to see **how many workers actually activated** during GC pauses.

### 11.2. Viewing GC Logs by Phase

~~~bash
java -XX:+UseG1GC \
     -Xlog:gc*=info:file=gc.log:uptimemillis,level,tags \
     -jar service.jar
~~~

When deeper analysis is needed in a test environment:

~~~bash
java -XX:+UseG1GC \
     -Xlog:gc+phases=debug,gc+task=debug:file=gc-detail.log \
     -jar service.jar
~~~

Consult `-Xlog:help` on the target JDK if a tag/level combination fails. Detailed logging adds overhead and produces large files; enable under controlled conditions with log rotation/data protection as needed.

Notable signals:

- `Pause Young (Normal)`: routine young GC.
- `Pause Young (Mixed)` or equivalent phase name: mixed collection.
- `Concurrent Mark Cycle`: G1 performing concurrent work.
- `Pause Full (...)`: **STW Full GC**.
- `Using N workers of M`: specific parallel task using N workers out of M.
- `To-space exhausted`/`Evacuation Failure`/`Allocation Failure`/`G1 Humongous Allocation`: signals possibly indicating GC pressure; cross-check phase/context.

Exact strings can change by JDK and log level. Do not hard-parse **exact text** as a stable API across all Java releases. For real observability systems, use parsers/metrics compatible with your JDK version and cross-check raw events.

### 11.3. `jcmd` While the Process Is Alive

~~~bash
jcmd <PID> VM.flags
jcmd <PID> VM.info
jcmd <PID> GC.heap_info
~~~

This is illustrative syntax — replace `<PID>` with the actual process ID. Command availability depends on JDK version and attach permissions. `jcmd` helps check runtime flags, environment, and heap, yet still does not prove 8 workers were used in **every** Full GC; for that, use GC logs.

## 12. Comparing Several Configurations in a 2-CPU Environment

Assume the **actual CPU budget is roughly 2 cores** with identical workload/heap/JDK.

| Configuration | Expectation to Measure | Must Not Pre-Conclude |
| --- | --- | --- |
| **A. JVM auto-selected** | Baseline for pauses, CPU, workers; measure first | Default is always wrong on a multi-CPU host |
| **B. `ActiveProcessorCount=2`, threads auto** | JVM derives heuristics for 2 CPUs, may reduce oversubscription | JVM gets extra CPU beyond quota |
| **C. `ParallelGCThreads=2, ConcGCThreads=1`** | Explicit baseline for both GC worker groups | Every pause definitely uses 2 workers |
| **D. `ParallelGCThreads=4, ConcGCThreads=1`** | May improve large workloads or hit throttling | Four threads are definitely twice as fast |
| **E. `ParallelGCThreads=1, ConcGCThreads=1`** | Reduces parallel overhead/CPU contention, may raise STW duration | Lowering CPU always improves latency |
| **F. Only raise `ConcGCThreads`** | May cut marking duration yet compete for CPU with app | Directly increases Full GC workers |
| **G. Raise CPU limit to 4 real cores** | May let parallel work run faster | Every Full GC improves exactly 2× |

Signals to measure in every option: **Full GC duration, Full GC count, young/mixed pauses, concurrent marking duration, total GC CPU, request p95/p99, throttling, memory footprint, and application throughput**.

### 12.1. CPU Scaling Has an Optimum, Not More-Is-Always-Better

Suppose the CPU budget increases from 2 to 4 cores and the JVM is allowed to recognize all 4. Full GC can use more workers; yet if the bottleneck is 1 GB of live data to copy/scan over saturated memory bandwidth, speed will not scale linearly. If the app lacks heap and hits repeated Full GCs, more CPU may shorten individual pauses without **reducing pause count**.

### 12.2. Adding Workers Alters Multiple Phases

An experiment changing `ParallelGCThreads` affects not only Full GC but also parallel work in other pauses. Therefore, if Full GC duration drops while Young/Mixed pauses or throughput worsen, **do not cherry-pick a single Full GC metric** to claim tuning succeeded.

## 13. Proper A/B Experimentation Methodology

To draw sound conclusions on GC thread counts, compare under controlled conditions.

### 13.1. Hold Key Variables Constant

1. **Same JDK build/vendor**, because G1 heuristics change across versions.
2. **Same workload**: request count, allocation rate, live data, user count, same code paths.
3. **Same `-Xms`/`-Xmx` and heap layout** (unless heap itself is the independent variable studied).
4. **Same GC collector** and other flag set.
5. **Same container requests/limits/cpuset**, node type, and CPU contention level.
6. **Same warm-up/JIT conditions**, comparing after steady state or clearly marking startup.
7. **Multiple runs**, not a single forced Full GC via `System.gc()`.
8. **p50/p95/p99 statistics** of pauses with enough samples, alongside application latency/throughput.
9. **Inspect Full GC causes** rather than lumping all GC events together.
10. **Keep logging consistent** and watch side effects of logging/JFR.

### 13.2. Metrics to Record

| Metric | Purpose |
| --- | --- |
| Full GC count and cause | See whether Full GC is rare or frequent |
| Full GC wall time p50/p95/p99 | Assess STW duration driving tail latency |
| Full compaction workers used | Verify tuning actually took effect in each pause |
| Young/Mixed GC pauses | Measure side effects when changing `ParallelGCThreads` |
| Concurrent marking duration | Measure progress when changing `ConcGCThreads` |
| Application throughput, request p95/p99 | Product goal, not just GC |
| CPU user/system and thread utilization | Know whether workers stayed genuinely busy |
| Cgroup `throttled_usec`/throttling metrics | Detect CPU quota blocking execution |
| Heap occupancy, live-set size, promotion | Explain memory pressure leading to Full GC |
| Evacuation failures/humongous allocations | Find unresolved causes |
| Total allocated bytes / allocation rate | Assess churn keeping GC busy |
| Node/pod CPU contention | Separate application issues from host issues |

### 13.3. Evaluate by GC Time Ratio and Pause Budget

If a service has 2-second Full GCs only a few times per week, impact may mainly be **tail latency on concurrent requests**. If Full GCs happen multiple times per minute, **frequency** and **out-of-memory causes** must be addressed first. Do not choose GC worker counts solely to optimize a single pause metric while total GC overhead stays high.

## 14. First Question When Seeing Full GC: Why Did It Happen?

G1 is designed to collect routinely via young/mixed collections and concurrent marking, not treating Full GC as a "normal path to tune to be super fast." JEP 307 only mitigates the worst case when fallback occurs.

Cause groups worth investigating:

1. **Heap insufficient for live set:** too many objects remain reachable.
2. **High allocation rate:** app creates garbage faster than GC can free it.
3. **Evacuation failure/to-space exhaustion:** not enough destination regions left when objects must move.
4. **High old-generation occupancy:** concurrent marking/mixed collection cannot keep up.
5. **Humongous objects:** large objects span multiple regions, restricting collection and risking pressure/fragmentation.
6. **Sudden workload shifts:** batch tasks, load spikes, cache warm-up, concurrent request surges.
7. **Explicit GC requests:** `System.gc()` or library calls; check log causes.
8. **Memory leaks or cache growth:** holding references longer than intended.

### 14.1. Reducing Full GC Can Yield More Benefit Than Adding Full GC Workers

Suppose a service suffers 50 Full GCs per hour. Trimming a pause from 1 second to 700 ms with more CPU does not eliminate frequent disruption. If the cause is insufficient heap/too many live objects, fixing data management, lowering allocation rate, or raising heap appropriately can **cut Full GC frequency** and improve overall performance.

Before tuning `ParallelGCThreads`, check:

- Is there real memory to raise `-Xmx` within container limits?
- Are live objects/caches sized normally?
- Does G1 have enough time for concurrent marking/mixed reclamation?
- Are there evacuation failures or humongous allocation patterns?
- Are there explicit requests to remove?

Do not raise `-Xmx` past the container memory limit, because the JVM also needs native memory, metaspace, thread stacks, code cache, and OS memory overhead. A larger heap can ease pressure, yet can also increase live data that Full GC must process.

## 15. Humongous Objects and Full GC: Not Just Thread Count

In G1, objects larger than **half the region size** are treated as **humongous** under the standard rule. These objects use one or more humongous regions and are allocated/reclaimed differently from normal objects.

Consequences:

- Some humongous allocations can trigger concurrent marking early.
- Enough contiguous regions are needed to satisfy allocation requests.
- Without enough suitable space, severe GCs, including Full GC, can occur.
- Oracle describes **moving humongous objects** as a last resort that can be very slow in special situations.
- Adding `ParallelGCThreads` **does not fix** humongous allocation patterns or fragmentation on its own.

Remediation ideas only after gathering data: analyze object sizes, design buffering/chunking, lower peak memory, inspect region size (`G1HeapRegionSize`), and check heap headroom. **Do not** blindly raise region size: it affects the humongous threshold and G1 layout, potentially worsening other behaviors.

## 16. Pause Target, GC Workers, and Limits That Cannot Be Crossed

### 16.1. `-XX:MaxGCPauseMillis` Is a Soft Goal

G1 uses a pause-time goal like `-XX:MaxGCPauseMillis` to regulate work in routine collection pauses. Yet this is **not a hard real-time deadline**.

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -jar service.jar
~~~

Do not interpret that command as "every pause, especially Full GC, will be at most 200 ms." A fallback Full GC can last substantially longer if heap/live set is large or CPU is constrained. Raising `ParallelGCThreads` alone also does not guarantee meeting the pause goal.

### 16.2. CPU Budget Can Matter More Than a Flag

If an application has tight tail-latency SLOs, CPU limits can slow down both **concurrent marking** and **STW work**. Under heavy heap pressure, a feedback loop can occur:

~~~text
Low CPU budget / throttling
           ↓
Concurrent marking progresses slowly
           ↓
G1 lacks time to reclaim old regions
           ↓
Heap pressure / evacuation failures grow
           ↓
Full GC fallback (STW)
           ↓
Longer pause because CPU is still scarce
           ↓
Request tail latency climbs
~~~

This is **one possible causal chain**, not every Full GC being caused by CPU shortage. If the true live set exceeds heap capacity, adding CPU does not create more usable memory either.

### 16.3. Do GC Workers Use Extra Native Memory?

Each GC worker is a native thread with thread/stack overhead, yet configured thread count neither means each worker hogs a full CPU nor that memory cost is strictly a fixed stack. In very small memory containers, all native memory/heap components must be tracked; do not assume adding GC threads is free in memory footprint.

## 17. `System.gc()`: Only a Test Tool, Not a Tuning Tip

`System.gc()` is a collection **request** that the VM may honor or ignore depending on configuration. With G1/HotSpot:

- `-XX:+DisableExplicitGC` can cause explicit requests to be ignored.
- `-XX:+ExplicitGCInvokesConcurrent` can route explicit GC through a concurrent path rather than STW Full GC.
- On other JDKs/collectors, behavior may vary.
- An explicit request may not mirror a Full GC caused by actual heap exhaustion.
- The demo in Section 10 set explicit flags to **observe a Full GC** and log two workers.

**Do not put `System.gc()` in a production scheduled job to "clean garbage before running out of RAM."** It can induce large STW pauses, disrupt G1 ergonomics, and introduce unexpected latency. For out-of-memory errors, analyze allocation/leaks/GC logs and heap sizing.

### 17.1. If You Do Not See Full GC After `System.gc()`

Do not rush to think JEP 307 is broken. Check:

1. Are you running G1?
2. Is `DisableExplicitGC` enabled?
3. Is `ExplicitGCInvokesConcurrent` enabled?
4. Is it a non-HotSpot JVM or a different JDK version?
5. Do GC logs record cause `System.gc()` and some pause name?
6. Did a launcher/container entrypoint modify or override GC flags later?

When you need to simulate Full GC, run on a **test workload** with verified flags and inspect logs; do not try to push production heaps to OOM just to prove parallelism.

## 18. Case Study: 2-CPU Container Where the JVM Sees More

Suppose a service has this environment setup:

~~~text
Host:                    32 logical CPUs
Pod CPU limit:           2 CPU (quota)
Heap:                    Xmx 2 GiB
JVM availableProcessors: 16 (hypothetical observation to verify)
ParallelGCThreads:       13 (example from heuristics/config)
ConcGCThreads:            3
Observed:                frequent CPU throttling during G1 activity
~~~

**This is a hypothetical scenario to practice analysis, not measurements from a real cluster.** In particular, 13 only illustrates oversubscription risk, **not a mandatory default formula** for 16 CPUs on every JDK.

Workflow:

1. Confirm JDK build, G1 selected, and actual CPU quota/cpuset.
2. Inspect `Runtime.availableProcessors()`, flags, and GC init logs.
3. If CPU detection does not reflect the resource budget, check container support and consider `-XX:ActiveProcessorCount=2`.
4. Compare baseline against explicit `ParallelGCThreads=2`/`ConcGCThreads=1` if justified; do not treat this as a universal default optimization.
5. Measure actual GC task workers, throttling, Full GC count/duration, and request latency.
6. If marking is slow due to scarce CPU, also check request concurrency/parallelism and total pod CPU budget.
7. If Full GC still happens often, find the live-set/heap-pressure cause; do not stop at tuning GC threads.

### 18.1. Note on CPU Quota and Bursting

Container quotas usually account CPU time over a period. A workload may burst briefly and then get throttled; `availableProcessors()` is merely a **heuristic number**, not conveying the full shape of quota/burst/scheduler contention. Tuning GC in containers requires observing actual cgroup metrics.

### 18.2. Multiple JVMs on the Same Node

If several JVMs are all configured with `ParallelGCThreads=8` on an 8-CPU node, their Full GCs can coincide (for instance after a traffic spike). The OS scheduler must distribute CPU, and pause wall-clock times rise compared to running a single JVM alone. Hence an isolated single-process A/B test may **not represent** a multi-pod environment.

## 19. Case Study: Very Rare Full GCs That Are Each Long

Suppose a service has a large heap, Full GC happens very rarely, yet each lasts many seconds:

- First identify the **cause** of Full GC (explicit, evacuation failure, allocation/humongous pressure).
- Check heap **live occupancy**, headroom, region count, and memory-limit status.
- Check workers used in logs: e.g., max 8 configured yet only 4 used due to heap-size ergonomics.
- Check CPU scheduler/NUMA/memory bandwidth.
- If CPU resources have slack and parallel work is sizable, test increasing workers in a controlled experiment.
- If Full GC comes from a memory leak/too-small heap, adding workers may only **mask the symptom** without preventing further Full GCs.
- If the service meets latency SLOs despite rare Full GCs, prioritize avoiding fallback; parallelization is only a damage-mitigation layer.

**Why not use a short `System.gc()` benchmark to set production flags?** Conditions around live set, fragmentation, roots, dirty cards, and heap pressure differ completely from a 4 MiB demo, so scaling results may not correlate.

## 20. Common Reasoning Errors

| Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| "G1 Full GC after Java 10 is concurrent" | Full GC is still STW | "Parallel" only means GC workers run together |
| "`ParallelGCThreads` only affects Full GC" | Also affects Young/Mixed STW tasks | Re-measure the entire pause distribution |
| "`ConcGCThreads` is Full GC workers" | It is for concurrent work | Use `ParallelGCThreads` for STW parallel work |
| "`ActiveProcessorCount=8` grants 8 more cores" | Only overrides CPU info JVM uses for heuristics | Check actual CPU quota/cpuset |
| "JVM sees 16 CPUs so the container gets 16 CPUs" | Quota/cpuset/affinity can be lower | Monitor cgroups and CPU throttling |
| "Configuring 8 workers means pauses always use 8" | G1 may use fewer | Read `Using N workers of M` |
| "8 workers are 8× faster" | Synchronization, sequential parts, bandwidth | Benchmark wall-time and CPU |
| "Adding workers always reduces Full GC pause" | CPU throttling/overhead can lengthen it | Test one change at a time under resource budget |
| "`MaxGCPauseMillis=200` guarantees Full GC <200 ms" | Only a soft goal for GC ergonomics | Track logs/SLOs and avoid fallback |
| "Frequent G1 Full GCs mean too few workers" | Could be lack of heap/leak/evacuation failures | Analyze cause/live set |
| "`System.gc()` always creates a Full GC" | May be disabled or concurrent behavior | Use test flags and check GC logs |
| "Seeing `Pause Full` means JEP 307 is off" | Parallelization does not eliminate Full GC | Check worker count in logs |
| "`ParallelGCThreads=2` limits the JVM to 2 threads" | App/JIT/other GC still have many threads | Monitor total CPU/thread usage |
| "Adding concurrent threads never hurts requests" | Concurrent work competes for CPU with the app | Measure latency/throughput |
| "Fewer threads = shorter GC pause" | Too few workers make work take longer | Find optimum via benchmarks |
| "Increasing Xmx always fixes it" | Native memory limits, live set/leaks exist | Size by data and container limits |
| "Running on host is identical to in a pod" | Quotas, cgroups, contention differ | Test in real deployment environment |
| "A `processors=2` line proves 2 exclusive cores" | Runtime API is a heuristic signal | Check scheduler/cgroup |
| "High CPU usage proves GC is optimal" | Could be all GC overhead while app stalls | Measure application throughput/pauses |
| "Should hardcode workers across all JDKs" | Ergonomics/JDK/heap change | Keep defaults unless tuning evidence exists |

## 21. Self-Check Questions with Answers

**Q1.** Which Java 10 JEP parallelized G1 Full GC?

**Answer:** **JEP 307 – Parallel Full GC for G1**. It improves fallback Full GC worst-case latency by using multiple workers instead of the prior single-threaded algorithm.

**Q2.** Is parallel G1 Full GC still STW?

**Answer:** **Yes**. Parallel workers execute GC while application mutator threads are paused.

**Q3.** Does `ParallelGCThreads=4` guarantee 4 CPU cores are granted?

**Answer:** No. It configures the GC parallel worker count, not physical CPU or quota allocation.

**Q4.** Which flag relates to concurrent marking?

**Answer:** `-XX:ConcGCThreads=N`. It does not directly set Full GC workers.

**Q5.** What does `ActiveProcessorCount=2` do?

**Answer:** Overrides the processor count the JVM uses for heuristics like GC/thread pools; it does not raise or alter OS/Kubernetes CPU limits.

**Q6.** Why can `ParallelGCThreads` differ from the actual workers in logs?

**Answer:** G1 selects workers per GC task/pause based on workload, heap capacity, and ergonomics, which can be below the limit.

**Q7.** With a 2-CPU quota, is forcing 16 GC workers guaranteed to beat 2 workers?

**Answer:** No. Too many runnable workers can hit throttling, contend for CPU, and incur overhead.

**Q8.** Does frequent Full GC mean you only need to raise `ParallelGCThreads`?

**Answer:** No. You must find the cause, such as heap pressure, evacuation failure, live set, humongous objects, or explicit GC.

**Q9.** Does `-XX:MaxGCPauseMillis=200` hard-cap Full GC at 200 ms?

**Answer:** No. It is a soft pause target; fallback Full GC can take significantly longer.

**Q10.** Why can too high a `ConcGCThreads` slow down the app?

**Answer:** Concurrent GC workers run while the app is active, competing for CPU with business threads.

**Q11.** Why is too low a `ConcGCThreads` also risky?

**Answer:** Marking/reclamation progress may fall behind allocation pressure, raising fallback risk.

**Q12.** Which collection types does `ParallelGCThreads` affect?

**Answer:** Parallel STW tasks in G1, including Full GC fallback and tasks in Young/Mixed pauses; not just Full GC.

**Q13.** Are the collector name "Parallel GC" and "parallel G1 Full GC" the same?

**Answer:** No. `UseParallelGC` selects a different collector; `UseG1GC` selects G1 with a parallel Full GC path since Java 10.

**Q14.** In the log `Using 2 workers of 2 for full compaction`, what is verified?

**Answer:** The specific full-compaction task used 2 workers out of 2 configured for the task; it does not prove a 2× speedup.

**Q15.** Why can the summed CPU time of 2 GC workers exceed pause wall-time?

**Answer:** Because two workers can run simultaneously on separate real CPUs; total CPU time sums execution time per worker.

**Q16.** When does `System.gc()` not trigger Full GC as in the example?

**Answer:** When explicit GC is disabled, routed to concurrent, or the collector/runtime behaves differently; inspect flags and GC logs.

**Q17.** The demo keeps references to 4 arrays. Why does `after-gc-bytes-held` stay `4194304`?

**Answer:** Because the four arrays are still reachable, and the program sums `length` rather than measuring free heap; GC never discards objects still in use.

**Q18.** If a pod has CPU request 4 yet CPU limit 2, which number guides execution capacity under throttling?

**Answer:** You must consider both request/limit, cgroup quota/cpuset, throttling, and runtime measurements; CPU limit 2 can cap actual total CPU even when request is higher.

**Q19.** What could cause lowering `ParallelGCThreads` to improve latency?

**Answer:** When the environment lacks CPU and the current setting creates too many workers/overhead/throttling. Yet it can slow Young/Mixed/Full work if real CPU is plentiful.

**Q20.** If business needs low p99, is faster Full GC or fewer Full GCs more important to optimize?

**Answer:** Usually **avoiding frequent Full GCs** comes first, while also improving fallback latency when it cannot be completely eliminated. Evaluate against real SLOs.

**Q21.** Why benchmark inside the exact Kubernetes container rather than only on a host?

**Answer:** Because quota/cpuset, CPU contention, cgroups, heap/native memory limits, and JDK container awareness affect workers, scheduling, and pauses.

**Q22.** In the demo, does output `processors=2` prove the host machine only has 2 CPUs?

**Answer:** No. The test log showed `28 total, 2 available` due to `ActiveProcessorCount=2`; total depends on the host.

## 22. Operational and Tuning Checklist

Before changing a G1/CPU flag in production, verify:

1. **Is it actually G1?** Check `UseG1GC`/GC startup logs.
2. **Is Full GC really occurring?** Check cause/time/frequency rather than just total CPU.
3. **Which JDK version/build is running?** Ergonomics docs must match.
4. **Have heap occupancy/live set, allocation rate, evacuation failures, and humongous allocations been inspected?**
5. **What does JVM `availableProcessors()` report?**
6. **What are host CPUs, cgroup quota/cpuset, requests/limits, and throttling?**
7. **What are `ParallelGCThreads`/`ConcGCThreads`?** Are there overrides from startup scripts?
8. **Do Full GC logs report actual workers?** Is it below the configured max?
9. **Has the impact on Young/Mixed pauses and concurrent marking been measured?**
10. **Are application throughput, p95/p99 request latency, and GC wall-time tracked?**
11. **Was a defaults baseline compared before trying manual overrides?**
12. **Was the case of multiple JVMs/pods contending for CPU on the same node checked?**
13. **Were `-Xms/-Xmx`, workload, CPU limit, and version held steady during benchmarking?**
14. **Were results repeated multiple times with sufficient confidence to decide?**
15. **Is `MaxGCPauseMillis` understood as a soft goal, not a hard deadline?**
16. **Is using `System.gc()` as a production tuning mechanism avoided?**
17. **Is there a rollback plan if adjusting threads worsens latency or throughput?**
18. **Are alerts set for Full GC count/duration, CPU throttling, and memory pressure?**
19. **Is the rationale for every manual GC flag documented for review after JDK upgrades?**
20. **If no clear benefit remains, can overrides be removed so the JVM self-tunes again?**

## 23. Official Documentation and Further Valid Resources

1. [OpenJDK JEP 307 – Parallel Full GC for G1](https://openjdk.org/jeps/307): Java 10 parallelization of fallback Full GC, goal of reducing worst-case latency, using parallel workers shared with Young/Mixed.
2. [Oracle JDK 10 Release Notes – JEP 307](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): confirms the change landed in JDK 10 and describes pre/post Full GC algorithms.
3. [Oracle Java SE 25 – Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): STW/concurrent phases, `ParallelGCThreads` and `ConcGCThreads` heuristics, worker constraints, Full GC, and G1 heap behavior.
4. [Oracle Java SE 25 – G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): diagnostics, heap sizing, avoidance of Full GC, pauses, and advanced tuning.
5. [Oracle Java SE 17 – java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-XX:ParallelGCThreads`, `-XX:ConcGCThreads`, `-XX:ActiveProcessorCount`, `UseContainerSupport`, `UseG1GC`, `-Xlog`, `DisableExplicitGC`, `ExplicitGCInvokesConcurrent`.
6. [Oracle Java SE 25 – java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): flags still present on modern runtimes, unified logging, and container-aware options.
7. [OpenJDK – G1 GC Overview / ops.java](https://ops.java/performance/jvm/articles/g1-intro/): G1 architecture, CPU overhead of concurrent phases, latency/throughput trade-offs.
8. [Java SE 17 – HotSpotDiagnosticMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html): observing VM options via public diagnostic API on supported JVMs.
9. [Java SE 17 – Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): number of processors the JVM reports as available to the process.
10. [Oracle Java SE 17 – jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `VM.flags`, `VM.info`, `GC.heap_info`, and version-dependent commands.
11. [OpenJDK Java HotSpot Container Support](https://openjdk.org/jeps/8182070): origin and motivation for container CPU/memory resource detection.
12. [OpenJDK JEP 307 issue JDK-8172890](https://bugs.openjdk.org/browse/JDK-8172890): tracker for the parallel G1 Full GC enhancement.

**Summary:** Java 10 made G1 Full GC **parallel** via JEP 307, cutting worst-case pause risk without **eliminating STW**. `ParallelGCThreads` governs parallel workers for GC pauses; `ConcGCThreads` serves concurrent work; `ActiveProcessorCount` affects CPU heuristics without granting extra CPUs. Therefore, inspect **CPU budget/quota/cpuset/throttling**, actual workers in GC logs, heap pressure, and real SLOs before tuning. When Full GC recurs, **seek to reduce fallback causes** before merely trying to add GC threads.
