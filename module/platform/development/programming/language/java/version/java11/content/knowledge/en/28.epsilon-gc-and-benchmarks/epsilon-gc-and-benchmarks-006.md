# Epsilon and Measurement — Limits When Extrapolating Epsilon Measurements to Production Collectors (Java 11+)

## Objective

**Epsilon GC** (OpenJDK **JEP 318**, introduced in **Java 11**) is a *no-op garbage collector*. It allows allocating objects on the Java heap, yet **performs no reclamation of unreachable objects**. When available heap space is consumed, the JVM cannot rely on Epsilon to reclaim memory; the program may terminate with `OutOfMemoryError`.

Epsilon remains useful in **controlled tests**: serving as a control without GC reclamation work, testing allocation limits, detecting allocation regressions, and observing non-GC-cycle sources of jitter. However, **measurements obtained with Epsilon cannot be extrapolated directly** into throughput, P99 latency, CPU, or memory characteristics of **G1, ZGC, Shenandoah, or Parallel GC** in production.

This lesson focuses on that distinction rather than merely showing how to enable Epsilon. After this lesson, you will:

1. Distinguish **allocation**, **reclamation**, **retained live set**, **cumulative allocated bytes**, **heap used**, RSS, and max heap.
2. Understand that Epsilon **eliminates GC reclamation**, not all allocation costs, JVM safepoints, JIT, or OS overhead.
3. Know **which questions Epsilon measurements validly answer**, and which inferences about production collectors are unfounded.
4. Avoid calling `Time(G1) - Time(Epsilon)` "GC time" without a fully controlled model.
5. Have a **complete Java 11 program** testing two workloads: `bounded` and `churn`, on Epsilon and G1 in independent JVMs.
6. Explain why both Epsilon and G1 can run a small workload with **0 collections**, while Epsilon OOMs on the churn workload and G1 reclaims to finish.
7. Design rigorous benchmarks with correctness checks, identical workloads, JIT warmup, forks, samples, confidence intervals, JFR/GC logs, and end-to-end metrics.
8. Evaluate production trade-offs across throughput, P95/P99/P99.9, pauses, concurrent work, CPU quotas, memory headroom, and long-term stability.
9. Avoid deprecated flags/collectors, properly applying the **Special Note** to use only knowledge that remains valid today.

**Scope of application:** Epsilon is an **experimental collector** on supporting HotSpot/OpenJDK builds, not a default choice for long-running services. The code targets **Java 11** APIs and class files; this lesson also references modern collectors to prevent faulty extrapolations during production deployment.

---

## 1. The Epsilon Model: Allocation Without Reclamation

Suppose a program creates three objects A/B/C:

```text
Initially:
[ A ][ B ][ C ][                        free heap                      ]

After the application drops references to A/B:

Production collector:
  A/B can be reclaimed in an appropriate GC cycle.
  That region can continue serving subsequent allocations.

Epsilon:
  A/B may already be unreachable to the application,
  yet Epsilon does not reclaim them.
  [ A ][ B ][ C ][ D ][ E ][ ... ] --> heap exhausted --> OutOfMemoryError
```

It is essential to distinguish **objects dead by reachability** from **memory actually reused by GC**. Under Epsilon, an object that loses all references still causes total consumed memory of the process to keep rising as new objects are allocated.

### Epsilon Does Not Mean "The JVM Does Nothing"

Epsilon still runs Java bytecode, JIT compilation, class initialization, allocation fast paths/TLABs when used by the runtime, JVM safepoints, synchronization, and OS scheduling. Internal JVM activities still consume resources even without GC collection cycles.

**Do not claim:**

- Epsilon has "zero latency" or "zero safepoints".
- Every `new` under Epsilon has zero overhead.
- Epsilon's heap used accurately represents live objects.
- The JVM will run forever as long as only a few objects need to stay alive.
- Epsilon results form a mathematical lower bound for every collector on every workload.
- Epsilon is safe by default for HTTP servers, queue consumers, or 24/7 services.

### Valid Way to Enable

On HotSpot builds supporting this feature:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -version
```

`-XX:+UnlockExperimentalVMOptions` unlocks experimental options; `-XX:+UseEpsilonGC` selects Epsilon. These are **not** deprecated flags. If a runtime does not support them, inspect `java -version`, build/vendor, and the actual flag message rather than assuming every JVM or Native Image uses identical flags.

On **GraalVM Native Image**, `--gc=epsilon` is a **build-time Native Image** option, not the way to enable HotSpot Epsilon covered here. Do not combine the two toolchains into one measurement.

## 2. Which Questions Can Epsilon Answer?

| Research Question | How Epsilon Helps | Limit When Inferring Production Collectors |
| --- | --- | --- |
| Does a **short, bounded** workload exceed its allocation budget? | Run with a bounded heap and see if it completes | G1/ZGC have different footprint/metadata/headroom |
| Is there jitter even **without GC reclamation**? | Provides a control run containing no GC reclamation cycles | Jitter also arises from JIT, safepoints, thread scheduling, OS |
| Did a refactor noticeably raise total allocation? | Budget regression tests can catch threshold breaches | Not an exact byte profiler or live-set measurement |
| Can a bounded workload run without reclaiming memory? | Verifies feasibility under Epsilon | Does not prove a long-lived service will be stable |
| What other overhead does a production collector add on the same workload? | Provides a **control** for forming hypotheses | Total time difference is not solely GC pauses |
| Is GC pressure tied to actual performance? | Suggests what to measure next | Must measure G1/ZGC/Shenandoah directly against SLAs |
| What happens in an OOM scenario without reclamation? | Tests failure mode in a separate test process | Do not infer the code leaks or that G1 would also OOM |

**Interpretation:** Epsilon is a **negative control** for *reclamation*. It is not an exact replica of G1 with "GC stop milliseconds subtracted".

## 3. A Common but Invalid Extrapolation

An appealing calculation:

```text
elapsed_G1 = 110 ms
elapsed_Epsilon = 100 ms

Invalid conclusion:
    G1 GC overhead = 10 ms = 9.09%
```

Why does this conclusion lack sufficient evidence?

**A. Allocation paths differ.** Collectors have different heap policies, TLABs, barriers, and new-object paths; the cost of a reference store can differ even before G1 runs a single GC collection.

**B. Memory and CPU caches differ.** Because Epsilon does not reclaim, it may touch more pages; G1 reuses reclaimed/compacted regions, changing locality, page faults, and memory bandwidth.

**C. Concurrent work can slow the app indirectly.** ZGC/Shenandoah and G1 concurrent marking workers compete for CPU, affecting request latency even with tiny pauses. This is not an isolated STW chunk you can simply add or subtract.

**D. JIT profiles differ.** JIT compilation, deoptimization, and inlining occur at different times; on short runs, startup/JIT noise can exceed the timing difference.

**E. Success vs. failure differs.** If Epsilon OOMs before completion, elapsed time of the aborted portion must not be divided by G1's completed operations to infer throughput.

**F. Measurement costs differ.** Logging, JFR, agents, and OS perf sampling affect runs differently, especially when event/thread counts vary across collectors.

A sounder qualitative model:

```text
Total response time ≈ business logic
                    + allocation/barrier work
                    + stop-the-world GC
                    + concurrent GC contention
                    + memory-pressure effects
                    + JIT / safepoints / OS / queueing
                    + interactions
```

The plus signs merely **list factors**, not an independently measurable linear decomposition. Because factors interact, there is no universal constant such as "Epsilon time + 3ms = ZGC time" for every application.

## 4. Metrics That Must Not Be Equated

| Metric | Meaning and Source | What **Cannot** Be Concluded from It |
| --- | --- | --- |
| **Requested payload bytes** | Array sizes from code multiplied by creation count | Exact heap allocated bytes including headers/metadata |
| **Allocated bytes** | Profiler/JFR sampling/appropriate `ThreadMXBean` | Objects still live at the end |
| **Live set** | Reachable objects at a point / GC model | Epsilon's heap used |
| **Heap used** | `MemoryMXBean.getHeapMemoryUsage().getUsed()` | Exact retained size or memory leaks |
| **Heap committed** | Memory the JVM committed for the heap | Total process RSS |
| **RSS/container memory** | OS/cgroup metrics | Java heap `-Xmx` alone |
| **GC collection count** | `GarbageCollectorMXBean.getCollectionCount()` | Pause time, CPU consumed, or P99 latency |
| **GC pause duration** | GC logs/JFR | Concurrent GC worker time |
| **Concurrent GC duration** | Logs/JFR | Stop-the-world time |
| **Allocation rate** | Bytes/s from workload/profiling | Memory required to stay alive throughout app lifetime |
| **Throughput** | Tasks/s or requests/s completed | Elapsed time of a single loop alone |
| **Application P99 latency** | Request distribution at real boundaries | A single microbenchmark invocation |

### Cumulative Allocations Differ from Live Set

Suppose a program loops:

```java
for (int i = 0; i < 100_000; i++) {
    byte[] data = new byte[8192];
    sink = data;
}
```

This is an **illustrative snippet** requiring `sink` defined in a class. Total requested payload is about **781 MiB**, yet since `sink` is overwritten by a new array each iteration, most older arrays are no longer reachable via `sink`. G1 can reclaim them; Epsilon cannot. You cannot say live set = 781 MiB.

### Heap Used Under Epsilon Does Not Prove a Leak

Because Epsilon does not reclaim, heap used can keep rising **even when the code retains no abnormal references**. A memory leak requires proof of **retained references/liveness**, such as heap dumps/object retention analysis or appropriate tooling.

### GC Count Is Not Comparable Across Collectors

Epsilon has no reclamation cycles, so in testing its GC count reads **0**. G1 might report 22 cycles while performing hundreds of thousands of allocations. That **does not** mean G1 is 22x slower, nor does it indicate which collector yields lower P99 pauses in production.

## 5. Compiler Optimizations That Make Flawed Measurements Look Valid

### Escape Analysis and Scalar Replacement

If code creates an object without letting any result escape its scope, JIT can eliminate allocations:

```java
for (int i = 0; i < 100_000; i++) {
    byte[] ignored = new byte[8];
    ignored[0] = 1;
}
```

This **is not a valid benchmark**: `ignored` is unobserved and can be optimized away. Someone might think "Epsilon handled 100,000 arrays" when none were actually allocated as expected.

In the runnable program below, each array is **published via a static volatile field**. This creates an observable escape path and prevents allocations from being easily dropped from the measurement loop. **However**, volatile publication adds memory-ordering cost; results still do not isolate raw `new byte[]` cost cleanly.

### JIT Warmup

A single `System.nanoTime()` run is easily distorted by:

- Interpreter → JIT compilation (C1/C2).
- Class loading and class initialization.
- CPU frequency scaling and cold caches.
- OS thread scheduling/context switching.
- GC start/stop or allocation buffer refills in a real collector.

Therefore, use **JMH** or an equivalent harness for microbenchmarks, with adequate warmup, multiple measurement iterations, and multiple JVM forks. JMH is an **external library outside Java SE**; the program in this lesson is strictly a memory-management demonstration test.

## 6. An Experiment with Two Distinct Modes

We intentionally **do not mix** the two measurement types:

**Bounded (succeeds under both collectors):**
- 1,000 arrays × 8 KiB.
- Cumulative requested array payload ≈ **7 MiB**, excluding overhead.
- Plus 16 retained arrays × 256 KiB = **4 MiB**.
- With a 64 MiB heap on the tested runtime, both Epsilon and G1 complete.

**Churn (used to observe reclamation):**
- 100,000 arrays × 8 KiB.
- Cumulative requested payload ≈ **781 MiB**, many times larger than the 64 MiB heap.
- Keeps very few arrays from the loop (each new reference replaces the previous one).
- Under G1, old allocations are reclaimed so the program completes.
- Under Epsilon, no reclamation occurs and the run terminates with OOME in testing.

```text
Heap limit: 64 MiB in separate JVM processes

               bounded          churn
Epsilon:       PASS             OOME (expected in the tested setup)
G1:            PASS             PASS (GC reclamation observed)

Valid conclusions only:
- Bounded workload can complete on both.
- G1 reclaims temporary objects during churn.
- Epsilon cannot reclaim, so it exhausts the heap.
- No production P99 or throughput ratio is inferred.
```

**Do not** compare the timing of one mode against the other. 1,000 iterations and 100,000 iterations are different workloads, and one case **did not even complete**.

## 7. Runnable Java 11 Program: EpsilonInferenceDemo.java

The program uses **standard Java 11** APIs with no database, network, or external dependencies:

- `GarbageCollectorMXBean` reads reported collection counts.
- `MemoryMXBean` captures a snapshot of heap used.
- `System.nanoTime()` measures elapsed time of the allocation loop alone.
- `volatile published` forces array references to escape.
- `bounded` or `churn` is selected via command-line argument.

### 7.1. Full Source Code

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.util.ArrayList;
import java.util.List;

public final class EpsilonInferenceDemo {
    private static volatile byte[] published;

    private static long reportedCollections() {
        long total = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionCount();
            if (value > 0) {
                total += value;
            }
        }
        return total;
    }

    public static void main(String[] args) {
        if (args.length != 1
                || (!"bounded".equals(args[0])
                && !"churn".equals(args[0]))) {
            throw new IllegalArgumentException(
                    "Use: EpsilonInferenceDemo bounded|churn");
        }
        String mode = args[0];
        int iterations = "bounded".equals(mode) ? 1000 : 100000;
        int arrayBytes = 8192;

        List<byte[]> retained = new ArrayList<>();
        for (int i = 0; i < 16; i++) {
            retained.add(new byte[256 * 1024]);
        }

        long before = reportedCollections();
        long startNs = System.nanoTime();
        long checksum = 0;
        for (int i = 0; i < iterations; i++) {
            byte[] payload = new byte[arrayBytes];
            payload[0] = (byte) i;
            payload[arrayBytes - 1] = (byte) (i >>> 8);
            checksum += (payload[0] & 0xFF);
            published = payload; // Escape through a volatile field.
        }
        long elapsedNs = System.nanoTime() - startNs;
        long after = reportedCollections();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        long heapUsedBytes = memory.getHeapMemoryUsage().getUsed();

        System.out.println("mode=" + mode);
        System.out.println("allocationsCompleted=" + iterations);
        System.out.println("requestedPayloadMiB="
                + ((long) iterations * arrayBytes / 1024 / 1024));
        System.out.println("retainedPayloadMiB="
                + (retained.size() * 256L * 1024 / 1024 / 1024));
        System.out.println("checksumPositive=" + (checksum > 0));
        System.out.println("reportedGCCountDelta=" + (after - before));
        System.out.println("heapUsedMiB=" + (heapUsedBytes / 1024 / 1024));
        System.out.println("elapsedMs=" + (elapsedNs / 1_000_000));
    }
}
```

**Key points to distinguish:**

1. `requestedPayloadMiB` uses **integer division**; it excludes array headers, alignment, metadata, and JIT/runtime allocations.
2. `retainedPayloadMiB=4` is the source-calculated payload bytes of arrays kept in the List; **it is not actual measured live set or RSS**.
3. `getCollectionCount()` may return `-1` when undefined; the code skips negative values rather than treating `-1` as "zero GC".
4. `elapsedMs` does not measure end-to-end requests, excluding startup and management API queries before/after the loop.
5. Heap used after the workload may be higher or lower depending on how recently the collector ran GC.
6. In `churn` under Epsilon, the JVM may terminate **before** printing any summary lines.
7. The code does not call `System.gc()`, as manual GC requests distort tests and Epsilon does not reclaim anyway.
8. Heap sizes in the commands are for short experiments only, not production sizing guidance.

### 7.2. Compilation

Save with the exact filename `EpsilonInferenceDemo.java` and run:

```bash
java -version
javac --release 11 -encoding UTF-8 EpsilonInferenceDemo.java
```

**The code compiled cleanly with `javac --release 11` and ran on a modern JDK.** To certify Java 11 runtime behavior, CI must include a run **on an actual JDK 11**; compiling for target 11 on a newer JDK does not prove that by itself.

## 8. Running Four Isolated Test Cases

**Safety:** spawn four separate JVM processes, each capped at `-Xms64m -Xmx64m`. Never run Epsilon churn inside a production transaction-processing JVM. Requires HotSpot with Epsilon support; run `java -version` first and verify flags as shown in Section 1.

### 8.1. Epsilon Bounded

```bash
java -Xms64m -Xmx64m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xlog:gc=info EpsilonInferenceDemo bounded
```

**Actual result of one test run** (timestamps/counts/heap/elapsed can vary):

```text
[0.006s][info][gc] Using Epsilon
mode=bounded
allocationsCompleted=1000
requestedPayloadMiB=7
retainedPayloadMiB=4
checksumPositive=true
reportedGCCountDelta=0
heapUsedMiB=14
elapsedMs=1
```

Meaning: the bounded run completed with a reported collection count of 0. It **does not** prove Epsilon will always complete arbitrary workloads on a 64 MiB heap.

### 8.2. G1 Bounded

```bash
java -Xms64m -Xmx64m -XX:+UseG1GC -Xlog:gc=info EpsilonInferenceDemo bounded
```

**One actual test run:**

```text
[0.007s][info][gc] Using G1
mode=bounded
allocationsCompleted=1000
requestedPayloadMiB=7
retainedPayloadMiB=4
checksumPositive=true
reportedGCCountDelta=0
heapUsedMiB=14
elapsedMs=1
```

**Key takeaway:** both Epsilon **and G1** reported zero collections in the bounded run. Hence, "zero GC cycles" is not a measurable difference in this trial. Two similar `elapsedMs=1` values are **statistically insufficient** to draw throughput/P99 conclusions.

### 8.3. G1 Churn

```bash
java -Xms64m -Xmx64m -XX:+UseG1GC -Xlog:gc=info EpsilonInferenceDemo churn
```

In that run, **lines printed by the application** (the JVM also printed separate GC logs):

```text
mode=churn
allocationsCompleted=100000
requestedPayloadMiB=781
retainedPayloadMiB=4
checksumPositive=true
reportedGCCountDelta=22
heapUsedMiB=15
elapsedMs=65
```

This is **one empirical sample**, not invariant stdout. The 22 collections, 15 MiB heap used, and 65 ms elapsed will differ on other machines/JDKs. What can be stated: **G1 completed** a workload requesting a cumulative payload many times larger than the heap because it reclaimed unreachable arrays.

### 8.4. Epsilon Churn — Intentional Failure Test

```bash
java -Xms64m -Xmx64m -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xlog:gc=info EpsilonInferenceDemo churn
```

In the tested session:

```text
[0.006s][info][gc] Using Epsilon
Terminating due to java.lang.OutOfMemoryError: Java heap space
```

The process exited with a **non-zero exit code** (3 in that specific run). Do not treat exit code 3 or exact error wording as a universal contract across all JVMs: failure reporting and exit codes can vary. **Never compare the elapsed time of a failed run against successful G1 churn**.

### 8.5. Reading the Result Matrix

| Experiment | Workload | Epsilon | G1 | Valid Conclusion |
| --- | --- | --- | --- | --- |
| Bounded | 1,000 arrays, ~7 MiB payload | PASS, 0 collections | PASS, 0 collections | No reclamation needed to finish the fixture |
| Churn | 100,000 arrays, ~781 MiB payload | OOME in test | PASS, collections ran | G1 reclaims temporary arrays; Epsilon does not |

**Do not infer:** "G1 is 22x slower", "Epsilon has P99 equal to 0", "G1 live set is only 15 MiB", or "Epsilon is production-safe if a 1-second test passed".

## 9. Why Does `heapUsedMiB` Under Epsilon Not Measure the Live Set?

Suppose after the churn loop you retain only:
- One final array in `published`.
- 16 arrays in `retained`.
- Necessary JVM/application objects.

Under Epsilon, thousands of **earlier** arrays are no longer reachable through `published`, yet **were not reclaimed**. Thus, the memory-used snapshot can climb sharply even though business logic holds no references to all those arrays.

Conversely, G1 reclaimed most temporary arrays, so `heapUsedMiB` at read time can be much lower. **The difference does not measure a memory leak.** To determine live set/retained references, you need proper heap analysis tools and confirmation of genuinely reachable objects.

Do not confuse:
- **Allocation churn:** many objects created and dying rapidly.
- **Retained live set:** objects still reachable at measurement time.
- **Memory leak:** unintended reference retention causing the live set to grow.
- **GC backlog/headroom:** collector has not yet reclaimed or cannot keep up at an instant.
- **Native memory:** direct buffers, thread stacks, metaspace, code cache, JNI — sitting outside `-Xmx`.

A program with high allocation churn may OOM on Epsilon while running smoothly on G1. Conversely, a genuine memory leak can pass a 1-second test and only OOM after hours.

## 10. Why Production Collector Throughput/P99 Cannot Be Extrapolated from Epsilon

### Collectors Change Multiple Variables at Once

- **G1:** generational regions, concurrent marking, evacuation pauses, write barriers/remembered sets.
- **Modern ZGC:** concurrent marking/relocation, barriers, and heap headroom; still has brief coordination points/pauses. Since **JDK 24**, non-generational ZGC mode was removed; do not treat the transitional `ZGenerational` flag as current guidance.
- **Shenandoah:** concurrent evacuation/forwarding on supporting JDK builds, with its own resource costs/fallbacks.
- **Parallel/Serial GC:** targets different throughput/simplicity trade-offs with STW collections.
- **Epsilon:** no reclamation; can OOM despite a small live set.

Switching collectors alters allocation paths, heap layout, JIT/CPU contention, and memory footprint. To choose between G1 and ZGC, **measure G1 and ZGC directly**, rather than taking Epsilon and adding an adjustment constant.

### Latency Phenomena Not Caused by GC Reclamation

Even under Epsilon, a JVM can experience:
- JIT compilation/deoptimization/class loading.
- Non-GC safepoints.
- OS scheduler jitter, CPU frequency/thermal throttling.
- Lock contention, thread pool queueing, network/file I/O.
- Page faults, memory bandwidth/cache misses.
- Agents/profilers/tracing/logging overhead.
- External dependencies: DBs, APIs, and message brokers.

Thus, a latency spike under Epsilon can reveal **jitter sources independent of GC cycles**, yet it does not prove every spike under G1 shares the same root cause.

### Concurrent GC Duration Differs from Pauses

G1/ZGC/Shenandoah run phases **concurrently with mutators**. A 100 ms concurrent GC phase does not mean the application paused for 100 ms. CPU competition can slow the application without appearing as an equivalent STW pause. Therefore, evaluating tail latency requires GC logs/JFR, CPU quotas, and request-level measurements together.

## 11. Designing Benchmarks Properly

A serious benchmark must ensure **identical work completes successfully**:

1. **State a hypothesis:** e.g., "lowering allocation rate from A to B reduces service CPU/GC pauses", not merely "Epsilon runs faster".
2. **Hold the workload invariant:** payloads, concurrency, request mix, data volume, business outcomes, retries, and errors.
3. **Fix the environment:** JDK vendor/build/version, OS, CPU quota, RAM/cgroup limits, network/storage conditions.
4. **Fix heap policy for meaningful comparisons:** `-Xms/-Xmx`, document collector-specific options, and do not assume equal heap sizes mean equal memory footprints.
5. **JIT warmup and multiple forks:** use JMH for microbenchmarks, or a controlled service measurement harness.
6. **Multiple measurement iterations:** enough samples to estimate distributions and confidence intervals.
7. **Record process success/error rates:** never exclude failed requests or OOMEs from results.
8. **Measure the right metrics:** requests/s, P50/P95/P99/P99.9, GC pauses, concurrent CPU, RSS, allocation rate.
9. **Inspect GC logs/JFR:** do not rely solely on `GarbageCollectorMXBean.getCollectionCount()`.
10. **Check trade-offs:** low pauses may cost extra CPU or memory headroom, and throughput does not automatically rise.
11. **Test sustained load and spikes:** not just 1 ms benchmarks or the first few startup minutes.
12. **State the scope:** conclusions are strictly tied to the measured workload, JDK, and hardware.

### Comparing Collectors Across Three Groups

| Group | Collector | Purpose |
| --- | --- | --- |
| **Epsilon control** | Epsilon, bounded workloads only | Observe behavior without reclamation and verify allocation budget |
| **Production baseline** | Current collector such as G1 | Measure realistically on simulated production load |
| **Production candidate** | ZGC/Shenandoah or another supported collector | Test whether SLOs or resource efficiency improve |

**Epsilon does not replace the production baseline.** If Epsilon OOMs under sustained load, that only means it is unsuitable for that workload. Do not "fix" it by raising `-Xmx` indefinitely: the JVM still faces native memory and process/container limits.

## 12. Measuring with GC Logs, JFR, and Metrics

### GC Logs

On HotSpot Java 11+:

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC -Xlog:gc=info -jar your-service.jar
```

`your-service.jar` is an **illustrative name**, not bundled with this lesson. Production systems should write logs to files with rotation/retention and manage logging overhead.

`-Xlog:gc=info` distinguishes:
- `Pause Young`/`Pause Remark`: STW pauses.
- `Concurrent Mark` or corresponding phases: GC work occurring while the application can continue running.
- `Full GC`, allocation stalls, or fallbacks: long-tail risks to monitor.

**Do not** sum concurrent phase durations as if they were stop-the-world pause times.

### JDK Flight Recorder

On a running service, `jcmd` can be used:

```bash
jcmd -l
jcmd 12345 JFR.start name=GcStudy settings=profile disk=true maxage=10m maxsize=64m
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=GcStudy filename=gc-study.jfr
jcmd 12345 JFR.stop name=GcStudy
```

The PID is an **illustrative number**; use your actual JVM PID. `JFR.dump` exports a snapshot **without stopping**; `JFR.stop` stops the recording. JFR files can contain sensitive class/method/thread/path info and custom events; enforce proper access controls, storage, and retention deletion.

Analysis commands:

```bash
jfr summary gc-study.jfr
jfr print --events jdk.GarbageCollection gc-study.jfr
```

Check actual event types/thresholds, as a recording does not necessarily capture every event kind. Correlate JFR with **request metrics** to see whether JVM pauses/resource spikes align with actual tail latency.

### Resource Metrics

Monitor:
- Overall CPU usage and **cgroup CPU throttling**.
- Heap used/committed/max and native RSS.
- Allocation rate and live set/reclamation.
- GC STW pause p99/max and count.
- Concurrent GC CPU, memory headroom, and stalls.
- Request throughput, latency distribution, errors/timeouts.
- DB/network/queue health and thread contention.

**Do not treat `-Xmx` as the total RSS limit**, since the JVM also uses metaspace, stacks, code cache, and direct/native memory.

## 13. What Happens When Epsilon OOMEs?

In the `churn` experiment with a 64 MiB heap, the line:

```text
Terminating due to java.lang.OutOfMemoryError: Java heap space
```

is an **intentional failure**, not a "passing" application output. Epsilon ran in a separate memory-limited process so other services were unaffected.

**Correct interpretation:**
- 781 MiB is **total requested payload allocation**, not reachable bytes.
- Because Epsilon does not reclaim, the finite heap ran out before finishing.
- G1 reclaimed temporary arrays and therefore succeeded in the corresponding test.
- Results do not prove the code leaks, nor do they guarantee the code is leak-free in long production runs.
- There is no successful elapsed time for Epsilon churn to compare against G1 churn.
- Exit codes, OOME formatting, and exact stopping points can depend on JVM/vendor.

An Epsilon allocation-budget test can be configured in CI as an **expected failure** when exceeding limits. Explicitly specify test data, JDK build, heap, timeouts, and subprocess exit handling; never put an OOME test inside a worker thread of a live service and try to keep processing transactions.

## 14. Common Misconceptions

| Misconception | Why Wrong | Right Approach |
| --- | --- | --- |
| "Epsilon is 10% faster → GC costs 10%" | Allocators/barriers/JIT/CPU/cache differ | Use A/B controls and measure real collectors |
| "Epsilon doesn't reclaim so it's the best production GC" | OOMEs on cumulative allocation | Use Epsilon mainly for testing |
| "Epsilon OOM means a leak" | Unreachable objects still occupy heap | Analyze live/retained references |
| "Epsilon heap used equals live set" | No reclamation occurs | Use heap profilers/retention analysis |
| "G1 reported 0 GCs so G1 overhead is 0" | Barriers/allocator work still run | Measure multiple cost sources |
| "GC count 22 vs 0 means 22x slower" | Count is not duration | Measure pauses, CPU, throughput |
| "Xmx 64 MiB equals RSS 64 MiB" | Native memory sits outside heap | Measure RSS/cgroup |
| "Epsilon latency is 0" | Safepoints/OS/JIT/I/O remain | Analyze non-GC jitter sources |
| "One 1ms run is a reliable benchmark" | JIT/scheduler noise | Warmup, forks, repetitions |
| "No GC in small tests means production needs no GC" | Steady-state allocation differs | Compare sustained load |
| "No GC log pauses means zero latency" | Many non-GC causes exist | End-to-end traces/metrics |
| "Compare bounded vs churn to rank collectors" | Different workloads | Compare only identical completed work |
| "Epsilon OOM means throughput 0 and G1 infinite" | Non-comparable measurement criteria | Report feasibility/failure separately |
| "Native Image `--gc=epsilon` is a JVM flag" | Different toolchains | Check runtime/baseline |
| "Raising heap indefinitely makes Epsilon sustainable" | Heap/resources are finite | Bounded workloads or real GC |
| "Use legacy CMS flags on modern JDKs" | CMS is legacy/removed | Use JDK-supported collectors |
| "Choose ZGC from its delta over Epsilon" | ZGC has its own concurrent/heap semantics | Test ZGC directly |

## 15. Roadmap for Applying Research Findings

### If You Want to Reduce Allocation

1. Use profilers/JFR to find classes/sites generating allocations.
2. Measure before/after refactoring on **the same production collector**.
3. Use bounded Epsilon as **a secondary control** when catching allocation budget regressions.
4. Never claim Epsilon heap reflects memory leaks.
5. Weigh CPU, code complexity, and business correctness alongside allocation rate.

### If You Want to Reduce P99 Pauses

1. Collect GC logs/JFR from the production collector.
2. Identify which pauses actually coincide with request latency spikes.
3. Inspect GC triggers, heap occupancy, live set, and CPU quotas.
4. Compare G1 against ZGC/Shenandoah **if supported by the JVM**, under realistic workloads.
5. Check throughput, CPU, RSS, and stalls/fallbacks/OOMs together.
6. Epsilon serves only as a control to explore non-reclamation jitter, not as a direct P99 predictor.

### If You Want to Check a Memory Budget

1. Determine expected total allocations over the lifetime of a **bounded job**.
2. Run Epsilon in a subprocess with a tightly capped `-Xmx`.
3. Verify whether the job completes and validate output data.
4. Run the job with the production collector to confirm actual footprint/behavior.
5. Monitor native RSS/cgroup limits so off-heap memory is not overlooked.

### If Writing a Decision Report

A report can include fields such as:

```text
JDK: vendor + build + major version
Collectors: production baseline, candidate, Epsilon control
Workload: request mix, concurrency, allocations/live-set model
Resources: heap sizes, CPU/RAM quotas, native RSS
Warmup/runs: JVM forks, iterations, duration
Correctness: output match, successful operations, errors
Performance: throughput, P50/P95/P99/P99.9, confidence intervals
GC: pause distribution, concurrent CPU, allocation stalls/fallbacks
Epsilon: bounded success/failure ONLY, no production extrapolation
Conclusion: scope, uncertainty, next validation step
```

Never announce "collector A is always better than B" without documenting workload/resources/versions. In production, the best collector is the one that **meets SLOs within CPU/RAM/throughput budgets and stability requirements**, not the one winning a single allocation demo loop.

## 16. Exercises and Answers

**Exercise 1.** Does Epsilon reclaim unreachable objects? **No**; it does not implement GC reclamation.

**Exercise 2.** Why is Epsilon unsuitable by default for long-lived services? **Cumulative allocation will gradually exhaust the finite heap**.

**Exercise 3.** Does an Epsilon OOM prove a memory leak? **No**; unreclaimed temporary objects also exhaust the heap.

**Exercise 4.** In a bounded test, both Epsilon and G1 have `GCCountDelta=0`. Does that prove G1 overhead is 0? **No**; the test did not trigger a GC cycle, and other overheads may still exist.

**Exercise 5.** Does `heapUsed_Epsilon=60MiB` equal a 60 MiB retained live set? **No**; it also includes unreclaimed unreachable objects.

**Exercise 6.** G1 ran 22 collections in a test while Epsilon ran 0. Which collector has better P99 latency in production? **Cannot be determined from count alone**.

**Exercise 7.** Is the difference `T_G1 - T_Epsilon` strictly equal to GC pause time? **No**; allocation/barriers/CPU/JIT/cache interactions are also involved.

**Exercise 8.** Why is volatile publication needed in the fixture? So arrays escape and avoid having the compiler optimize away allocations; however, `volatile` itself adds overhead.

**Exercise 9.** Does a requested payload of 781 MiB mean a live set of 781 MiB? **No**; it may retain only the latest array plus 4 MiB of intentionally kept arrays.

**Exercise 10.** G1 churn succeeds while Epsilon churn OOMs. Can throughput be ranked using `elapsedMs` from the two processes? **No**, one side failed to complete.

**Exercise 11.** Is a 1 ms test enough to infer production throughput? **No**; you need benchmarks with warmup/forks/repetitions.

**Exercise 12.** Does Epsilon eliminate all safepoint/JIT/OS jitter? **No**.

**Exercise 13.** On Java 11 HotSpot with Epsilon support, which flags are needed? `-XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC`.

**Exercise 14.** Is `--gc=epsilon` how you enable HotSpot Epsilon? **No**, that is a GraalVM Native Image toolchain option.

**Exercise 15.** When targeting API P99 latency, what must be measured? **Request latency distribution and error rate**, alongside GC logs/JFR/CPU/RSS/throughput.

**Exercise 16.** If G1 count is 0 on a short test, will long requests trigger GC? **Likely**, given different workload and heap pressure.

**Exercise 17.** Does modern ZGC still retain non-generational mode in JDK 25? **No**, it was removed in JDK 24.

**Exercise 18.** Should you run an intentionally OOMing Epsilon churn test in a production JVM handling live data? **No**, only in an isolated test process.

**Exercise 19.** For what form of overhead can Epsilon serve as a negative control? **GC reclamation cycles**; not an exact isolation of every other collector's overhead.

**Exercise 20.** What is the best way to choose between G1 and ZGC/Shenandoah for a real service? **Test supported collectors directly on production-like workloads**, with identical resource constraints and SLOs across multiple runs.

### End-of-Lesson Checklist

1. Understand that Epsilon is an experimental no-op collector still useful in testing?
2. Avoid treating Epsilon as a default production recommendation?
3. Distinguish total allocations, live set, heap used, and RSS?
4. Avoid concluding an Epsilon OOM equals a leak?
5. Avoid treating GC count as pause/CPU/throughput?
6. Check for JIT escape analysis and benchmark elimination?
7. Ensure identical workloads, correctness, and resource limits before comparing speed?
8. Separate bounded success from churn expected failure?
9. Include warmup/forks/repetitions/confidence intervals?
10. Collect GC logs/JFR alongside application P99/throughput/CPU/RSS?
11. Distinguish concurrent GC time from STW pause time?
12. Account for container memory/native memory and heap headroom?
13. Verify flags on the actual current JDK/vendor?
14. Test on a real JDK 11 runtime if the project requires a Java 11 baseline?
15. Clearly state **scope**, avoiding turning Epsilon results into universal collector rankings?

## References

- [OpenJDK JEP 318 — Epsilon: A No-Op Garbage Collector](https://openjdk.org/jeps/318): motivation and limits of the no-op GC.
- [Oracle JDK 11 Release Notes — Epsilon](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html): Epsilon experimental since Java 11, allocates without reclaiming.
- [Oracle Java SE 25 — java command / advanced JVM options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): experimental VM options and flags.
- [Oracle Java SE 25 — GC Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html): production collectors, latency/throughput/footprint.
- [Oracle Java SE 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collection count semantics.
- [Oracle Java SE 11 — MemoryMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap memory usage.
- [Oracle Java SE 11 — java tool](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-Xlog:gc` and Java 11 runtime flags.
- [Oracle Java SE 11 — jcmd](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html): JVM diagnostics/JFR.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR on OpenJDK 11+.
- [OpenJDK JEP 490 — Remove Non-Generational ZGC](https://openjdk.org/jeps/490): confirms older ZGC flags/modes are no longer used.
- [OpenJDK JEP 379 — Shenandoah Production](https://openjdk.org/jeps/379): production collector with concurrent operations.
- [JMH — OpenJDK Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/): testing with warmup, forks, and measurement iterations.
- [BellSoft Liberica — JVM Memory Configuration Guide (2025)](https://download.bell-sw.com/documentation/liberica-jdk/jvm-memory-configuration-liberica-jdk.pdf): confirms Epsilon remains experimental with production caveats, vendor-specific documentation.

**Conclusion:** Epsilon is a **useful yet bounded control**, not a mathematical model of G1/ZGC/Shenandoah minus GC pauses. It reveals whether a workload exceeds an allocation budget or exhibits jitter even without reclamation. However, **you cannot convert Epsilon's elapsed time, heap used, or GC count directly into production throughput, live set, pauses, or P99**. When selecting a collector, measure **the real collector directly** on identical completed workloads with controlled JDK/resources, backed by statistical evidence and GC logs/JFR.