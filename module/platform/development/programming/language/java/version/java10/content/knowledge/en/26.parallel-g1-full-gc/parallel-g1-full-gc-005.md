# Parallelizing Full GC and the Goal of Reducing Worst-Case Latency — G1 in Java 10+

## 1. The Problem: Full GC Interrupts a Running Application

Suppose a Java service answers most requests in a few tens of milliseconds, yet occasionally a request takes several seconds. Checking CPU and network may not reveal the cause; one possibility to investigate is a **Stop-The-World (STW) Full Garbage Collection**.

The **Garbage-First Garbage Collector (G1 GC)** is designed to reclaim memory across multiple *regions* and perform most work in smaller cycles, with some work running concurrently with the application. G1 aims to balance throughput and pause times. However, when it cannot reclaim memory fast enough or runs into a situation with no suitable space left to allocate, G1 may still have to perform a **Full GC**, typically a whole-heap compaction that stops application threads.

Before Java 10, **G1's Full GC fallback** path used a **single-threaded mark–sweep–compact** algorithm. In worst-case situations, a single thread had to work across a large portion of the heap, making pause times especially long. **JEP 307 — Parallel Full GC for G1**, introduced in **Java 10**, moved the Full GC path to parallel processing with multiple GC workers to **improve worst-case latency** when a Full GC fallback actually occurs.

This is a HotSpot JVM implementation change, not an API developers must call to "enable" each time. Current JDK generations continue to provide **parallel G1 Full GC**; this knowledge remains useful when analyzing logs and optimizing latency.

### Learning Objectives

After this lesson, you should be able to explain:

1. The differences between **parallel** and **concurrent**, and between G1 young/mixed collections and Full GC.
2. Why JEP 307 improves worst-case scenarios yet does not turn Full GC into a non-pausing event.
3. Why `-XX:ParallelGCThreads` relates to G1 Full GC while also affecting young/mixed collections.
4. How to recognize `Pause Full (G1 Compaction Pause)` and worker counts in GC logs on your active JDK.
5. How to build a **small experiment to study GC**, completely separated from production operations.
6. Why **prioritizing preventing repeated Full GCs** is usually better than only trying to make Full GC faster.
7. Methods for analyzing worst-case pauses and tail latency metrics without over-extrapolating from small benchmarks.

## 2. What Collection Mechanisms Does G1 Have?

G1 divides the heap into uniformly sized regions, depending on JVM configuration. Regions are flexibly used for purposes such as Eden, Survivor, Old, and very large objects (*humongous objects*). Instead of always scanning the whole heap on every collection, G1 can reclaim **a selected set of regions**.

| Mechanism | Scope / Characteristics | Does the Application Stop? | Purpose |
| --- | --- | --- | --- |
| **Young GC** | Evacuates selected young regions | **Yes**, in an STW pause; multiple GC workers can work in parallel | Reclaim short-lived objects |
| **Mixed GC** | Young regions and selected old regions | **Yes**, in a parallel STW pause | Incrementally reclaim memory in the old generation |
| **Concurrent marking** | Finds live objects in the heap while the app keeps running in some phases | **Some phases run concurrently**; still has separate remark/cleanup pauses | Prepare information to reclaim old regions |
| **G1 Full GC** | Whole-heap collection/compaction on fallback | **Yes — STW**; since Java 10, full compaction is parallelized | Attempt to recover space when regular mechanisms are insufficient |

**Two easily confused words:**

- **Parallel:** **multiple workers** perform part of the GC work together; during G1 Full GC, application threads remain stopped. "Parallel" does not mean "no pause."
- **Concurrent:** part of the GC work runs **overlapping in time with application threads**. G1 concurrent marking has concurrent phases, but G1 is not a collector that guarantees all GC work occurs without STW.

In Oracle Java SE 27 documentation, G1 is described as a collector that attempts to meet pause targets with **high probability**, **not a real-time collector** guaranteeing every single pause is shorter than an absolute threshold.

### Diagram of Routine Reclamation and Fallback

```text
Application allocations
         |
         v
 G1 young-only collections (STW, parallel evacuation)
         |
         +----> Concurrent marking of old regions
         |                |
         |                v
         |         Mixed collections
         |         (STW, selected old + young regions)
         |                |
         +----------------+
         |
         | If not enough space is freed / evacuation fails /
         | allocation pressure delays cycle completion
         v
 G1 Full GC fallback
   Stop-The-World all application threads
   Parallel mark / compaction with GC workers (Java 10+)
         |
         v
 Application resumes, if still able to run
```

This is a conceptual diagram: HotSpot has additional specific phases and other Full GC triggers. Not every application will enter the Full GC path.

## 3. What Did JEP 307 Change in Java 10?

**JEP 307 — Parallel Full GC for G1** has the primary goal: **improve G1 worst-case latency by making Full GC parallel**.

Before the Java 10 milestone:

- G1's Full GC fallback performed **mark–sweep–compact on a single thread**.
- Other normal G1 collections already used parallelization for many tasks.
- When forced into Full GC, the entire application could suffer a long pause.

Since Java 10:

- The Full GC path is **parallelized**, using GC workers instead of relying solely on one thread.
- Basic parallelism relates to `-XX:ParallelGCThreads`, the same worker pool used in young/mixed collections.
- The goal is to **reduce pause duration** when Full GC is unavoidable, especially when the heap has lots of work to process.

**JEP 307 does not aim** to make G1 Full GC equal to or faster than the *Parallel GC collector's* Full GC on every workload. Do not confuse two concepts:

- **Parallel G1 Full GC**: a fallback path of the **G1 collector**.
- **Parallel GC**: a different garbage collector, prioritizing throughput with a separate architecture.

Do not enable `-XX:+UseParallelGC` and claim you are testing JEP 307. To observe G1, use `-XX:+UseG1GC` to select the right collector.

### Why Does It Improve Latency Without Guaranteeing a Bound?

Even with N workers:

1. Not all compaction phases parallelize perfectly.
2. There is still synchronization overhead, work splitting, root/metadata scanning, and other VM costs.
3. Real CPU may be lacking due to container quotas or host contention.
4. Memory bandwidth and live object volume can become bottlenecks.
5. Large heaps, heavy fragmentation, or high live-object ratios create large workloads.
6. Full GC must still **stop the application**, so a pause can far exceed `MaxGCPauseMillis`.

Improving **worst-case latency** here is a practical implementation goal, **not a hard bound** as required by a real-time system.

## 4. Working Phases During Parallel G1 Full GC

The full compaction path can be pictured as these steps:

```text
Stop all application Java threads
          |
          v
1. Mark live objects
          |
2. Prepare compaction / calculate destination areas
          |
3. Adjust pointers / update references
          |
4. Compact heap / move live objects
          |
5. Reset metadata / finish bookkeeping
          |
Resume application threads
```

On a tested modern HotSpot JDK build, `-Xlog:gc*=info` displays phases named roughly like:

```text
Phase 1: Mark live objects
Phase 2: Prepare compaction
Phase 3: Adjust pointers
Phase 4: Compact heap
Phase 5: Reset Metadata
```

**Implementation-dependence warning:** phase count, phase names, and parallelizability of each sub-phase can change by JDK version/build. Do not write production parsing code hardcoded to "5 phases" as a Java SE contract. What is fundamental is that G1 Full GC remains **STW** and multiple GC workers perform compaction when eligible.

### Parallel Does Not Mean Linear Speedup

Suppose part of the Full GC work cannot run in parallel or is limited by memory bandwidth. Even when increasing from 1 to 4 workers, do not assume a pause drops from 400 ms to exactly 100 ms.

A theoretical model often used to explain this limit is:

```text
S(N) <= 1 / ((1 - P) + P/N)

S(N): relative speedup compared to 1 worker
P: parallelizable fraction of the work
N: number of workers
```

This model excludes real overhead, scheduling, and memory bandwidth. It is not an exact duration predictor for G1 in production; use it to understand why "doubling threads" **does not guarantee** "halving the pause."

## 5. When Is G1 Forced into Full GC?

G1 tries to avoid Full GC via young phases, concurrent marking, and mixed collections, yet Full GC can happen when the system runs out of space or reclamation results do not arrive fast enough.

Situations to inspect:

- **Old-generation pressure**: allocation/promotion rate outpaces concurrent marking and space reclamation.
- **Evacuation failure**: lack of destination space to move live objects in a normal pause.
- **Humongous allocation / fragmentation**: needing a contiguous area large enough for an object exceeding the humongous threshold.
- **Concurrent marking finishes too late**: G1 is not ready to reclaim old regions before allocation pressure mounts.
- **Explicit Full GC request** from the application or administrative tools, e.g., `System.gc()`, if flags/runtime allow it and handle the request via Full GC.
- **VM-specific causes**: depending on version, allocation type, or tooling, different GC requests may arise.

**You cannot blame every Full GC on "heap too small."** It can also involve allocation rate, too many long-lived objects, humongous objects, fragmentation, container limits, and external GC triggers.

Related log examples:

```text
Pause Young (Normal) (G1 Evacuation Pause)
Pause Young (Mixed) (G1 Evacuation Pause)
Pause Full (G1 Compaction Pause)
Pause Full (System.gc())
```

These are **label samples** and do not necessarily appear together or verbatim across all JDKs. Parenthesized content can show different types/causes. To conclude what events happened, read **actual logs**.

## 6. Why Does Full GC Directly Affect "Tail Latency"?

Some applications report response time via averages. For example, most requests take 20 ms, yet random requests take 2 seconds during a JVM Full GC. The average may rise only slightly; users hitting paused requests will clearly experience a latency failure.

Distinguish:

- **Average latency**: mean response time.
- **p95/p99/p99.9**: response time met or beaten by 95%/99%/99.9% of requests.
- **Maximum latency**: longest request in the measurement window.
- **GC pause real time**: duration the JVM paused application threads for GC; not the entire response latency of each request.
- **Worst-case GC latency** in JEP 307: focused on improving particularly bad Full GC pauses, **not** saying every request is guaranteed a bound.

If a Full GC occurs while many requests await execution, it can create a **cluster of simultaneously slow requests**. However, time correlation alone does not prove every slow request was caused by GC. Cross-check GC logs against request-tracing timestamps, CPU steal/throttling, lock contention, disk I/O, and external factors.

### "Reducing Full GC Time" and "Reducing Full GC Frequency" Are Different Goals

- JEP 307 lowers the **fallback cost** whenever Full GC must happen.
- Tuning the app/heap/G1 to **avoid falling back** usually delivers more durable tail-latency benefits.
- An application with a 200 ms Full GC **50 times/minute** can be worse than one hitting a rare 400 ms Full GC, depending on SLOs.

Do not optimize **the length of one pause** while ignoring count, frequency, heap utilization, and system responsiveness.

## 7. `ParallelGCThreads` Flag and the Cost of Increasing Parallelism

In HotSpot, `-XX:ParallelGCThreads=N` sets the maximum worker count used for parallel GC work in supporting collectors. JEP 307 uses worker counts tied to G1's young/mixed collections.

Test run example:

```bash
java -XX:+UseG1GC -XX:ParallelGCThreads=4 -Xms64m -Xmx64m -Xlog:gc*=info -cp . G1FullGcParallelDemo
```

This command only illustrates an environment with the compiled demo class and a small test heap, **not a recommended configuration for production**.

**Trade-offs to remember:**

- Increasing workers can shorten some phases when CPU and work allow.
- Too many workers can increase coordination overhead and contention, reducing benefits.
- The VM may cap actual workers used based on heap size, host resources, or version ergonomics.
- When the JVM runs in a container, CPU may be restricted by quota/cpuset, not matching host core count.
- This flag **does not only affect Full GC**; it affects other parallel G1 pauses too.
- Do not confuse it with `-XX:ConcGCThreads` — the flag for **concurrent marking** threads, not "enable parallel Full GC."

A sound testing strategy compares 1, 2, and 4 workers **under the same workload and environment**, measuring duration, CPU, and tail latency. Do not pick a value merely because logs show more workers.

### Option Comparison Table

| Option | Role | What Not to Misunderstand |
| --- | --- | --- |
| `-XX:+UseG1GC` | Selects G1 in HotSpot | Does not force all pauses to be short |
| `-XX:ParallelGCThreads=N` | Parallelism level for many STW GC operations | Not exclusively for Full GC |
| `-XX:ConcGCThreads=N` | Thread count for G1 concurrent marking work | Does not directly change full compaction workers |
| `-XX:MaxGCPauseMillis=N` | **Soft goal** for G1 to size work in some pauses | **Does not hard-bound Full GC** |
| `-Xmx...` | Maximum heap limit | Does not fix memory leaks or guarantee no Full GCs |
| `-Xms...` | Initial heap | Does not dictate full compaction policy |
| `-XX:G1HeapRegionSize=...` | Region size, affects humongous allocations | No single region size fits every workload |
| `-Xlog:gc*=info` | Logs GC events and related info | Does not make the program faster |

Start with **G1 defaults and a reasonable heap size**, then adjust one configuration at a time with measured evidence. Oracle docs advise against fixing the young size with `-Xmn` or similar flags because it hinders G1's pause-adjustment mechanism.

## 8. `MaxGCPauseMillis` Is Not a Time Limit on Full GC

A dangerous misconception:

```text
-XX:MaxGCPauseMillis=200
=> Every GC pause, including Full GC, will not exceed 200 ms
```

**This reasoning is wrong.** `MaxGCPauseMillis` is a **soft target** G1 tries to meet by adjusting collection set sizes in routine collections. When falling into the Full GC fallback path requiring broader compaction, application pauses can far exceed this target.

Example:

- An application sets a 200 ms target.
- Young/mixed GCs may usually stay near the target.
- A rare Full GC lasts 1.5 seconds.
- No "Java contract violation" occurred because the target was never a hard guarantee.

To address the issue, prioritize **reading the Full GC cause** and assessing live set/allocation pressure. Simply lowering `MaxGCPauseMillis` will not directly cure fallback Full GC, and sometimes creates trade-offs that make reclaiming space harder.

If a product needs much lower pauses under strict SLOs, benchmark suitable collectors/runtime options (e.g., ZGC on supported JDKs), application structure, and throughput/footprint criteria; do not treat G1 as a real-time collector.

## 9. Java 10+ Program Simulating a Full GC Request for Log Reading

**This section is a controlled experiment.** It calls `System.gc()` to create an easily recognizable diagnostic event on HotSpot/G1 with matching flags. **Do not add this call to production applications just to try to improve latency.** Manual Full GC calls usually pause the application longer, rather than optimizing it.

Create file **`G1FullGcParallelDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public final class G1FullGcParallelDemo {
    private static volatile byte[][] keepAlive;

    public static void main(String[] args) {
        byte[][] blocks = new byte[8][];
        for (int i = 0; i < blocks.length; i++) {
            blocks[i] = new byte[256 * 1024];
            blocks[i][0] = (byte) i;
        }
        keepAlive = blocks;

        boolean hasG1 = false;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (bean.getName().contains("G1")) {
                hasG1 = true;
            }
        }
        System.out.println("g1CollectorPresent=" + hasG1);
        System.out.println("requestExplicitGC=true");
        System.gc();
        System.out.println("retainedBlocks=" + keepAlive.length);
        keepAlive = null;
        System.out.println("completed=true");
    }
}
```

Compile with a JDK supporting Java 10 target:

```bash
javac --release 10 G1FullGcParallelDemo.java
```

Run the experiment with a modern HotSpot JDK:

```bash
java -XX:+UseG1GC -Xms64m -Xmx64m -XX:ParallelGCThreads=4 -Xlog:gc*=info G1FullGcParallelDemo
```

**Verified program output lines**:

```text
g1CollectorPresent=true
requestExplicitGC=true
retainedBlocks=8
completed=true
```

These lines do not depend on Full GC taking any exact number of milliseconds. They simply confirm a collector containing G1 was chosen, a GC request was sent, the blocks stayed alive across the request, and the program ran to completion.

### GC Log Excerpt from the Verified Run

Alongside program stdout, HotSpot logged:

```text
[info][gc     ] Using G1
[info][gc,init] Parallel Workers: 4
[info][gc,start] GC(0) Pause Full (System.gc())
[info][gc,task] GC(0) Using 4 workers of 4 for full compaction
[info][gc,phases,start] GC(0) Phase 1: Mark live objects
[info][gc,phases,start] GC(0) Phase 2: Prepare compaction
[info][gc,phases,start] GC(0) Phase 3: Adjust pointers
[info][gc,phases,start] GC(0) Phase 4: Compact heap
[info][gc,phases,start] GC(0) Phase 5: Reset Metadata
[info][gc] GC(0) Pause Full (System.gc()) 5M->3M(64M) 1.768ms
```

This is a **shortened excerpt from one run**: timestamps, column padding, and interleaved log lines were omitted for readability. **The `GC(0)`, `1.768ms`, `5M->3M`, phase names/count, and worker count** are results **of the test environment**, not expected stdout across all JDKs.

Reasoned conclusions from the excerpt:

1. `Using G1`: the JVM selected G1 as requested.
2. `Parallel Workers: 4`: parallel worker pool configured to the test value.
3. `Pause Full (System.gc())`: the test request led to a **Full GC**, not a young collection.
4. `Using 4 workers of 4 for full compaction`: HotSpot in this run actually used **four workers** for full compaction.
5. Mark, prepare, adjust, compact, and metadata cleanup/reset phases occurred.
6. Afterward the program continued: it was an **STW pause**, not the JVM halting permanently.

**Portability of the experiment:** `System.gc()` is a request/hint per the API contract; the JVM has the right to decide how to respond. If an environment uses `-XX:+DisableExplicitGC`, the concurrent flag for explicit GC, or a different implementation, this request does not necessarily produce a Full GC as above. Therefore, to study JEP 307 specifically, run on **HotSpot G1 with the stated flags** and verify logs rather than assuming default behavior across all JDKs.

## 10. Explaining Why Objects Are Kept Alive

In the program:

```java
private static volatile byte[][] keepAlive;
```

The arrays are held via a static field so live references remain when `System.gc()` runs. This illustrates that GC cannot reclaim blocks still reachable merely because Full GC was requested.

```java
System.out.println("retainedBlocks=" + keepAlive.length);
```

Printing `8` after the GC event shows code retained valid references. However, this **is not a complete JVM correctness proof** and not a meaningful Full GC performance benchmark: data is only a few MB, pause duration can be tiny, and JVM/JIT/logging overhead dominates.

### Why Not Allocate Gigabytes Just to Force Full GC?

Unnecessary and risky for test machines. A workload deliberately exhausting memory can throw `OutOfMemoryError`, cause thrashing, or affect other processes. To study parallel behavior, using **explicit GC in a small test environment** and inspecting worker logs is sufficient.

To evaluate Full GC under **real heap pressure**, use a workload simulating production-like allocation rate/live set and resource-bounded tooling; do not turn a learning experiment into an uncontrolled stress test.

## 11. Verifying Worker Counts and Proper Comparison Order

In a separate experiment, you can run the same program with different configurations:

```bash
java -XX:+UseG1GC -Xms64m -Xmx64m -XX:ParallelGCThreads=1 -Xlog:gc*=info G1FullGcParallelDemo

java -XX:+UseG1GC -Xms64m -Xmx64m -XX:ParallelGCThreads=4 -Xlog:gc*=info G1FullGcParallelDemo
```

How to read:

- Check `Using N workers ... for full compaction` logs to see how many workers the VM **actually used**.
- Compare **real time of Full GC**, not just CPU user time.
- Run multiple iterations under similar CPU quotas and conditions.
- Compare live data volume, heap size, allocation type, configuration, and JDK version.
- If 1 worker is faster on a tiny test, **JEP 307 has not failed**; parallelization overhead can dominate when work is too small.

**Ordered results are not promised:** running 4 workers does not guarantee shorter pauses than 1 worker on every run. JEP 307 specifically targets heavy Full GC cases, where splitting work across threads has a chance to trim long stops.

Nor should you compare `-XX:ParallelGCThreads` on a natural workload without checking whether Full GC occurred: if neither run had **any Full GC**, the experiment did not test this improvement.

## 12. From GC Logs to Signs of a "Bad Full GC"

On modern JDKs, Oracle suggests starting with:

```bash
-Xlog:gc*=debug
```

or an appropriately concise level such as:

```bash
-Xlog:gc*=info
```

and increasing verbosity as needed. A typical log can contain:

- GC **cause**: allocation failure, humongous allocation, explicit request, etc.
- **Collection type**: Young, Mixed, Concurrent Mark, or Pause Full.
- **Heap before/after**, heap size, humongous regions.
- Pause **duration**.
- **GC worker count** or per-phase durations.
- OS and GC CPU time stats.

Example pattern Oracle uses for identification:

```text
Pause Full (G1 Compaction Pause)
```

In diagnostics, find this event and analyze **immediately preceding events**, especially evacuation failures, unfinished concurrent marking, or old/humongous occupancy levels.

Do not look only at the final Full GC line and conclude the fix is adding workers.

### Adding Useful Timestamps in Production

Example with unified logging:

```bash
java -XX:+UseG1GC -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar app.jar
```

This is a launcher illustration; replace `app.jar` with the real artifact and ensure log write permissions and log rotation/collection policies. Do not turn off logging to hide Full GCs, yet manage log volume appropriately.

With timestamps, you can correlate with request traces, p99 response latency, CPU load, and container memory/CPU pressure.

### CPU Time Is Not Wall-Clock Pause

GC logs may print:

```text
User=...
Sys=...
Real=...
```

- `User` is total user-mode CPU time, which **can exceed Real** when multiple workers run in parallel.
- `Sys` is kernel CPU time.
- `Real` is close to elapsed wall-clock time during the event.

**Do not take User CPU time as the STW time users experience.** Compare wall-clock pauses and response-time tails. If Real is abnormally large relative to CPU times, inspect scheduling/CPU throttling, swap/I/O, and infrastructure.

## 13. Preventing Repeated Full GCs: The Priority Strategy

Even when JEP 307 makes Full GC faster, **avoiding fallback** remains a critical performance goal. Oracle's G1 tuning docs emphasize that solutions depend on the real cause.

### 13.1. Check Live Set and Allocation Rate

If the application holds too many long-lived objects, Full GC may reclaim little. Determine:

- Do caches have size/TTL bounds?
- Are heap collections growing unboundedly?
- Do requests create too many temporary objects?
- Is data that should be streamed being loaded wholly into RAM?
- Are there reference leaks or un-freed listeners/sessions?

If `usedAfterFullGC` continues climbing across events, that is a sign to **investigate the live set**, not automatic proof of a memory leak. There may be legitimate growth in application data or caches.

### 13.2. Heap Headroom and `-Xmx` Configuration

A heap too small for the live set and allocation pressure can trigger Full GC. Increasing `-Xmx` **when RAM and container limits allow** can give concurrent marking more time to complete.

Do not raise `-Xmx` endlessly: large heaps trade off footprint, collection times, and physical memory limits. If an application genuinely leaks, more heap usually only delays failure.

### 13.3. Starting Concurrent Marking Early Enough

G1 uses mechanisms tied to **Initiating Heap Occupancy Percent (IHOP)** to decide when to begin concurrent marking; modern JDKs feature adaptive IHOP.

If allocation rate spikes so marking cannot finish in time, inspect logs and evaluate:

- Heap capacity/headroom.
- `-XX:ConcGCThreads` if concurrent marking lacks CPU.
- `-XX:G1ReservePercent` and buffer details around adaptive IHOP.
- Direct IHOP flags **only when evidence justifies intervention**.

Do not copy a rigid IHOP number from an old blog post and apply it to every application. HotSpot has modern heuristics; ill-suited settings can trigger GC too early or too late, worsening throughput and pauses.

### 13.4. Humongous Objects and Fragmentation

In G1, large objects (typically thresholded around **half the region size**) are treated as *humongous* and allocated specially, which can cause fragmentation.

Diagnostic cue:

```text
Humongous regions: X->Y
```

If humongous region counts are high and linked to Full GC, re-evaluate array/buffer sizes or `-XX:G1HeapRegionSize`. However, increasing region size alters other trade-offs and is **not a universal cure**.

### 13.5. Avoiding Unjustified Explicit Full GCs

If logs show:

```text
Pause Full (System.gc())
```

locate what called `System.gc()`: application code, a library, a management tool, a test hook, or an agent.

In production, scheduled explicit GC calls usually **do not prevent bad GCs** and can halt the application. If the caller cannot be modified, Oracle notes specific VM options like `-XX:+DisableExplicitGC` or `-XX:+ExplicitGCInvokesConcurrent` under appropriate conditions. These settings must be evaluated against workload and library/tooling interactions; **do not enable blindly as a cure for every Full GC**.

## 14. Evaluating Production Results: Measuring Worst-Case Properly

A meaningful performance experiment should ask:

1. **Did Full GC occur?** If not, you cannot conclude parallel Full GC delivered direct benefits.
2. **How many Full GCs occurred?** Frequency per minute/hour and across load stages.
3. **What were pause durations?** Mean, p95/p99 of Full GC itself if samples suffice, and max in the measurement window.
4. **How many application requests were slowed?** Correlate GC timestamps with p99/p99.9 response latency and tracing.
5. **How many GC workers?** Configured vs. actually used.
6. **How much heap remained after Full GC?** If still nearly full, examine live data volume.
7. **Did concurrent marking keep up?** Timings and events of old-generation reclamation.
8. **Was CPU constrained?** Quotas/container limits, host scheduling, NUMA, or memory bandwidth.
9. **Did test configuration match production?** Live set, allocation rate, dependencies/JDK build, and deployment environment.
10. **Did anything else change simultaneously?** Do not change heap, worker threads, and GC collector at once and attribute everything to JEP 307.

### Example of Responsible Comparative Reporting

Instead of writing:

> "Parallel Full GC reduces all pauses 4×."

Report like this:

```text
JDK/HotSpot build: <specify>
GC collector: G1
Workload: <describe>
CPU quota / Xmx / heap occupancy: <specify>
ParallelGCThreads: <value>
Full GC count: <actual measurement>
Full GC duration distribution: <actual measurement>
Max observed Full GC pause: <actual measurement>
Request p99/p99.9: <actual measurement>
Conclusion: <state correlations and limitations>
```

Fields in the template guide **how to present measurement results**, not output measured from a specific system.

## 15. When Full GC Causes OutOfMemoryError or Still Cannot Free Enough

Parallelizing Full GC **cannot create new memory** when the live set already fills most of the heap. After Full GC, space may still be insufficient for allocation, leading to `OutOfMemoryError` or subsequent allocation failures.

Two example scenarios:

- **GC returns lots of memory yet the app rapidly creates objects:** examine allocation rate, young/mixed cycles, throughput, and headroom.
- **GC returns very little memory because many objects stay reachable:** examine data-retaining caches, legitimate active data, reference chains, or leaks.

Do not expect raising `ParallelGCThreads` to shrink the live set or fix reference-retention bugs.

**Adding workers** can help process a given workload faster; it **cannot replace** capacity planning, memory-leak investigation, or data-lifecycle design.

## 16. Comparing G1 Full GC with Other Collectors Without Ambiguity

Two helpful comparisons:

### G1 vs. Parallel GC

- G1 optimizes throughput/latency balance via incremental collection and concurrent marking.
- Parallel GC emphasizes throughput and uses its own algorithm with parallel stop-the-world phases.
- JEP 307 only makes **G1's fallback Full GC run in parallel**; it does not convert G1 into Parallel GC or copy all of that collector's traits.
- JEP 307 explicitly states **it does not aim** to beat or match Parallel collector Full GC on every workload.

### G1 vs. Lower-Latency Collectors

Modern JDKs support collectors with different concurrent models, such as ZGC, targeting shorter pauses under their own conditions and trade-offs.

- You cannot say "G1 has parallel Full GC so it matches ZGC on latency."
- You cannot say "just turning on ZGC definitely makes production faster"; throughput, footprint, JDK support, and workload must be measured.
- If SLOs are extremely sensitive to tail pauses, GC selection is an architectural decision, not a single flag flip.

Every decision should rest on **a supported JDK** and real benchmarks, avoiding obsolete, unrecommended GC configurations.

## 17. Misleading Statements and Corrections

**Wrong 1 — "G1 Full GC from Java 10 is no longer STW."**

**Correction:** Full GC still stops application threads. JEP 307 **parallelized the phases of Full GC work** to reduce pause duration.

**Wrong 2 — "Parallel means running alongside the application."**

**Correction:** Parallel refers to the number of GC workers; concurrent means part of GC work can overlap with the application.

**Wrong 3 — "Setting `MaxGCPauseMillis=100` caps Full GC at 100ms."**

**Correction:** It is a soft goal, with no hard guarantee for Full GC.

**Wrong 4 — "Raising ParallelGCThreads from 2 to 8 guarantees Full GC is 4× faster."**

**Correction:** Speedup depends on parallelizable fraction, overhead, live data, memory bandwidth, CPU quota, and heap.

**Wrong 5 — "ParallelGCThreads only affects Full GC."**

**Correction:** It also affects parallel pauses of young/mixed collections in G1.

**Wrong 6 — "Whenever Full GC occurs, increase -Xmx."**

**Correction:** Inspect the cause: fragmentation, humongous objects, allocation rate, marking, explicit GC, or live set.

**Wrong 7 — "Calling System.gc() keeps latency stable."**

**Correction:** It can create STW pauses. Use it only as an **intentional test experiment**, not as a production optimization.

**Wrong 8 — "Faster Full GC means OOM is impossible."**

**Correction:** If objects remain live, GC cannot reclaim them just by running faster.

**Wrong 9 — "Measuring average request latency alone is enough."**

**Correction:** Full GC usually causes tail spikes; p99/p99.9 and GC timestamps are needed.

**Wrong 10 — "Seeing `Parallel Workers: 4` proves every Full GC phase uses four threads."**

**Correction:** Inspect *Using N workers for full compaction* lines and/or detailed logs; some phases have serial portions, and worker counts depend on the environment.

**Wrong 11 — "One log shows five phases so every JDK has exactly five phases."**

**Correction:** Phase breakdown and names are implementation details subject to change.

**Wrong 12 — "Mixing `-XX:+UseParallelGC` into a JEP 307 experiment is fine."**

**Correction:** That flag selects a different collector. To observe G1, use `-XX:+UseG1GC`.

**Wrong 13 — "To avoid Full GC, fix the young generation to be tiny."**

**Correction:** Overly rigid `-Xmn` settings take away G1's flexibility to size young; Oracle generally recommends defaults and log-based tuning.

**Wrong 14 — "The GC log shows User CPU time 2s, so requests paused for 2s."**

**Correction:** With parallelism, CPU user time can exceed wall-clock time. Read Real time and cross-check request traces.

**Wrong 15 — "A tiny stress test measuring a 1.7ms Full GC proves worst-case improvement for production."**

**Correction:** No. A demo experiment only proves **Full GC and parallel workers operated**. Proving performance requires representative load, multiple runs, and latency distribution data.

## 18. Pre-Optimization Checklist

- [ ] JVM actually uses G1, confirmed via `java --version` and GC logs.
- [ ] JDK/HotSpot is supported; no copying obsolete GC flags.
- [ ] Distinguish Young/Mixed pauses, Concurrent Marking, and Full GC.
- [ ] Know that Full GC remains **Stop-The-World** despite multiple workers.
- [ ] Inspect `Pause Full` and cause in unified GC logs.
- [ ] Have a timeline correlating request p99/p99.9 with GC pauses.
- [ ] Check configured **ParallelGCThreads** vs. actual workers used.
- [ ] Read heap occupancy before/after Full GC.
- [ ] Check evacuation failures and whether concurrent marking had enough time.
- [ ] Analyze humongous objects/fragmentation if logs show signs.
- [ ] Check `System.gc()` calls / external tools.
- [ ] Do not treat `MaxGCPauseMillis` as a hard Full GC bound.
- [ ] Do not expect more workers to always shrink pauses proportionally.
- [ ] Measure both Full GC **frequency** and **duration**; prioritize avoiding fallback when possible.
- [ ] Confirm heap, CPU quota, and host/container memory have adequate headroom.
- [ ] Do not change multiple GC flags simultaneously and infer causality.
- [ ] If comparing another collector, benchmark throughput, latency, and footprint.
- [ ] Do not call `System.gc()` in production to "enable parallel Full GC."

## 19. Self-Check Questions and Answers

**1. Which JEP added G1 Parallel Full GC to Java 10?**

**Answer:** **JEP 307 — Parallel Full GC for G1**.

**2. Why does a G1 collector often called "mostly concurrent" still need Full GC?**

**Answer:** Young/mixed and concurrent marking may fail to reclaim fast enough or hit allocation/fragmentation scenarios forcing whole-heap compaction fallback.

**3. Does "Parallel Full GC" mean application threads keep running during Full GC?**

**Answer:** No. Full GC is still STW; only collector work is divided among multiple GC workers.

**4. What did Java 10 change compared to the earlier Full GC fallback?**

**Answer:** G1 Full GC's mark–sweep–compact path moved from single-threaded to parallel to improve worst-case pauses.

**5. Does JEP 307 promise Full GC is always faster than the Parallel GC collector?**

**Answer:** No. This JEP does not aim to match Parallel collector Full GC performance in all use cases.

**6. Does `-XX:ParallelGCThreads=4` guarantee Full GC duration divides by 4?**

**Answer:** No. Worker counts and speedup depend on CPU, workload, overhead, bandwidth, non-parallel phases, and VM ergonomics.

**7. How does `-XX:ConcGCThreads` differ from `-XX:ParallelGCThreads`?**

**Answer:** The first mainly caps workers for concurrent marking; the second affects parallel GC tasks during pauses, including Full GC.

**8. Does `-XX:MaxGCPauseMillis=200` hard-cap Full GC at 200ms?**

**Answer:** No. It is a soft target; Full GC can take much longer.

**9. Why shouldn't System.gc() be called periodically in production to optimize latency?**

**Answer:** It can cause STW Full GCs or disrupt collection cycles, increasing latency. The experiment uses it only for log observation.

**10. What log proves G1 Full GC actually used multiple workers?**

**Answer:** For example `Using 4 workers of 4 for full compaction` in `-Xlog:gc*=info` on a supported HotSpot build.

**11. Why doesn't a short Full GC in a demo prove production workloads have eliminated tail latency?**

**Answer:** The demo has a tiny heap, small live set, and different CPU/environment. Multi-run metrics, real wall time, p99/p99.9, and GC state under real load are needed.

**12. If the heap remains nearly full after Full GC, will adding workers solve it?**

**Answer:** It does not solve the root issue: still-reachable objects cannot be reclaimed. Examine live set, caches, retention/leaks, and capacity.

**13. How can a large volume of humongous allocations relate to Full GC?**

**Answer:** They use contiguous regions and can create fragmentation/lack of allocation space. Inspect humongous region logs and allocation/region-size design.

**14. Which measure usually impacts tail latency better: reducing Full GC time or avoiding Full GC?**

**Answer:** Workload-dependent, yet with G1, **preventing Full GC fallback is usually higher priority** because Full GC remains a whole-heap STW pause even when parallelized.

**15. Why can GC logs show User time larger than Real time?**

**Answer:** Multiple GC workers can consume CPU simultaneously; User sums CPU time across threads, while Real is the pause's wall-clock elapsed time.

**16. How do you compare the effectiveness of increasing ParallelGCThreads?**

**Answer:** Hold JDK, heap, workload, and CPU quotas constant, run multiple iterations, read worker logs and real pause durations, and evaluate p99/p99.9, throughput, CPU/memory, rather than relying on one sample.

## 20. Official Documentation and Still-Valid Knowledge

1. [OpenJDK JEP 307 — Parallel Full GC for G1](https://openjdk.org/jeps/307): goal of improving worst-case latency, parallelizing Full GC, scope, and non-goals.
2. [Oracle Java SE 25 — Garbage-First G1 GC](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): young/mixed/concurrent cycles and full heap compaction fallback.
3. [Oracle Java SE 25 — G1 GC Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector-tuning.html): analyzing Full GC, evacuation failure, IHOP, humongous allocations, and GC logging.
4. [Oracle Java SE 27 — G1 GC](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): G1 is not a real-time collector, pause-time limits, and incremental algorithms.
5. [OpenJDK JEP 248 — Make G1 the Default Garbage Collector](https://openjdk.org/jeps/248): milestone where G1 became default on server-class systems in JDK 9.
6. [OpenJDK JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): default update in JDK 27, though explicit flags remain valuable in experiments.
7. [dev.java — The G1 Garbage Collector](https://dev.java/learn/jvm/tool/garbage-collection/g1gc-overview/): modern G1 explanation and trade-offs.
8. [Oracle Java SE 25 — Unified JVM Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xlog:gc*=info`, logging by tags and levels.

**Conclusion:** Since Java 10, JEP 307 allows **G1 Full GC to use multiple workers** to trim the worst pauses of the formerly largely single-threaded fallback path. However, Full GC **is still Stop-The-World**; multiple workers do not create a hard latency bound, and `MaxGCPauseMillis` does not guarantee an absolute maximum either. Proper operations mean **measuring logs, verifying workers and real pauses**, then prioritizing reducing the causes that push G1 into Full GC. The most valuable optimizations are data-driven and preserve application correctness.
