# Reading Cause, Duration, and Heap Usage in GC Logs — Parallel G1 Full GC

## 1. Why Must Garbage Collection Logs Be Read Accurately?

**Garbage Collection (GC)** is the JVM mechanism that locates and reclaims memory occupied by Java objects that are no longer reachable. In long-running applications, GC events can impact **latency**, throughput, allocation pressure, and Java heap utilization. With **G1 (Garbage-First Garbage Collector)**, you must distinguish **Young GC**, **Mixed GC**, concurrent marking phases, and **Full GC**.

A scenario to analyze: the application suddenly stops responding for hundreds of milliseconds or several seconds. The log might read:

~~~text
[0.106s][info][gc] GC(0) Pause Full (System.gc()) 9M->3M(64M) 4.042ms
~~~

This line carries substantial information, yet there is also much you **cannot** infer from a single line:

- `Pause Full`: this is **a Full GC**, distinct from Young/Mixed GC.
- `System.gc()`: the **cause reported by the JVM** is an explicit GC request, not proof of heap exhaustion from excessive application allocation.
- `9M->3M`: **heap used before/after** the event, displayed with units and rounding per the log.
- `(64M)`: **heap capacity at the time of the event**, neither meaning all 64 MiB were ever used nor always equaling `-Xmx` in every configuration.
- `4.042ms`: **pause duration reported for the GC event** in the example, not single-thread CPU time.
- `GC(0)`: event identifier linking `gc,start`, `gc,task`, `gc,phases`, `gc,heap`, and `gc,cpu` lines.

In the context of **"Parallel G1 Full GC,"** starting in **Java 10**, **JEP 307** improved G1 by using multiple GC workers for the Full GC path. However, **Full GC remains stop-the-world (STW)**: Java application threads do not run in parallel with those Full GC tasks during that pause window. "Parallel" means **GC threads work together**, not "the application keeps running normally during Full GC."

### Learning Objectives

After this lesson, you will be able to:

1. Accurately read **cause, GC type, duration, and heap before/after/capacity** in G1 log lines.
2. Use **`GC(n)`** to group lines belonging to the same GC, instead of mixing unrelated events.
3. Enable `-Xlog:gc`, `-Xlog:gc*`, and specialized tags `gc+heap`, `gc+phases`, `gc+task`, `gc+cpu` on modern JDKs.
4. Distinguish **parallel Full GC** from the **Parallel GC collector** and from G1's **concurrent marking**.
5. Read worker count, Mark/Prepare/Adjust/Compact phases, and pause time without mistakenly summing phase durations.
6. Recognize common causes: `System.gc()`, allocation pressure, evacuation failure, humongous objects, and Full GC as a last resort.
7. Avoid confusing Java heap with committed/reserved memory, metaspace, direct memory, or process/container RSS.
8. Run a Java 17+ example, generate real logs, compare against illustrations, and propose an incident-investigation workflow.
9. Avoid assuming sample log numbers stay fixed across JDKs, OSes, CPUs, or workloads.
10. Write scoped, evidence-based GC analysis reports without over-concluding from one line.

**Special Note — current knowledge only:** This lesson uses **Unified Logging `-Xlog`** and current G1/JDK documentation. Do not use obsolete logging flags for modern operational guidance.

## 2. Java 10 Context: JEP 307 Improves G1 Full GC

G1 is a collector designed primarily to limit **large pauses** by cleaning heap regions through young/mixed cycles and concurrent marking. Yet when heap pressure grows too high, no suitable regions remain for moving objects, or an explicit GC request occurs under a matching configuration, the JVM may need **Full GC**.

Before the **Java 10** improvement, G1's Full GC path ran largely single-threaded, causing Full GCs on large heaps to drag on. **JEP 307 — Parallel Full GC for G1** changed the Full GC path to leverage **parallel GC threads**, with worker count chosen by HotSpot based on resources and configuration.

Concepts to distinguish:

| Term | Meaning |
| --- | --- |
| **G1** | Garbage-First garbage collector, picking heap regions to optimize pause goals and throughput. |
| **Young GC** | Primarily collects the young generation; does not mean scanning the entire heap. |
| **Mixed GC** | A G1 collection containing young regions plus eligible old regions. |
| **Concurrent marking** | Marking tasks executed concurrently with the application. |
| **Full GC (G1 Compaction Pause)** | Whole-heap collection/compaction path when G1 needs it; usually expensive, **STW**. |
| **Parallel Full GC (G1)** | GC workers execute Full GC phases in parallel — improvement since Java 10. |
| **Parallel GC / `-XX:+UseParallelGC`** | **A different collector**, not a term for "G1 Full GC using multiple workers." |

**Key QA question:** When you see "Using 2 workers of 2 for full compaction," that is **G1's Full GC path using two workers**, not the JVM switching to the `UseParallelGC` collector.

### 2.1. Full GC Remains Stop-the-World

For G1 Full GC:

- Threads running the Java application must pause for the STW event's collection work.
- Multiple GC workers can collaborate to complete Full GC steps faster.
- Pause duration still directly affects request-processing latency.
- Raising worker count does not guarantee shorter pauses: overhead, CPU quotas, live-set size, heap layout, and actual parallelism still matter.

**Do not** conclude "Parallel Full GC = concurrent with the application." **Parallel** refers to multiple GC workers, whereas **concurrent** refers to GC work performed while application threads continue running.

## 3. Enabling G1 GC Logs the Modern Way

HotSpot supports **Java Unified Logging**:

~~~text
-Xlog:<tag-selector>=<level>:<output>:<decorators>:<output-options>
~~~

For GC, commonly used levels:

| Flag | Typical Information | When to Use |
| --- | --- | --- |
| `-Xlog:gc` | Overview GC events, cause, before/after/capacity, and duration. | Starting an investigation; relatively compact logs. |
| `-Xlog:gc*` | All tag sets containing `gc` at default level, often adding heap/phases/task/cpu. | Viewing G1 details. |
| `-Xlog:gc*=debug` | Extensive GC activity at debug level. | Deep diagnostics, time-bounded. |
| `-Xlog:gc+heap=info` | Some G1 heap-region changes. | Inspecting Eden/Survivor/Old/Humongous. |
| `-Xlog:gc+heap=debug` | Additional before/after heap snapshots where HotSpot supports them. | When finer byte/KB/capacity details are needed. |
| `-Xlog:gc+phases=info` | Internal phases inside pauses. | Pinpointing time-consuming phases. |
| `-Xlog:gc+task=info` | GC worker details. | Checking actual parallelism. |
| `-Xlog:gc+cpu=info` | User/Sys/Real times in certain events. | Comparing CPU time against elapsed time. |

**Syntax note:** `-Xlog:gc` is not equivalent to `-Xlog:gc*`. The `*` wildcard matches tag combinations containing `gc`; groups like `gc,heap` or `gc,task` may not be selected by the bare `gc` selector alone.

### 3.1. Concise Command to Log to a File

~~~bash
java -XX:+UseG1GC -Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

This is a **template for real applications**, requiring an executable `app.jar` via `-jar`. Components:

- `-XX:+UseG1GC`: explicitly selects G1.
- `gc*`: includes GC-related tag sets.
- `file=gc.log`: writes to a file, keeping GC logs separate from application stdout.
- `time,uptime,level,tags`: provides timestamp, uptime, level, and tags.
- `filecount=5,filesize=20M`: configures rotation to prevent unbounded log growth.

Do not leave verbose debug/trace logging on indefinitely in production; it can raise I/O, consume disk, and clutter logs.

### 3.2. When Detailed Metrics Are Needed for Reproduction

In this lesson's lab, the command **ran successfully**:

~~~bash
java -Xms64m -Xmx64m -XX:+UseG1GC -XX:ParallelGCThreads=2 -Xlog:gc*,gc+heap=debug,gc+task=debug:file=gc.log:uptime,level,tags -cp . G1GcLogDemo
~~~

This command runs **a HotSpot JVM** with a heap fixed at 64 MiB for the lab, requests a maximum of two GC workers, and logs heap/task details to `gc.log`.

**Do not** copy `-Xms64m -Xmx64m` verbatim into production for a large application: an undersized heap can trigger constant GC or `OutOfMemoryError`. These values serve only a short experiment, not universal configuration advice.

### 3.3. Avoiding Legacy Logging Flags

Current launcher docs instruct using **`-Xlog`** instead of older GC log flags. For new setups, do not base configurations on JDK 8-era flags; choose tags/levels/outputs for the **JDK in use**.

Query HotSpot directly:

~~~bash
java -Xlog:help
~~~

This command displays the tags, levels, decorators, and output options actually present in your runtime. It is the proper approach when moving across JDKs/VMs.

## 4. Complete Java 17+ Program Creating a Full GC Event for Study

**Lab objective:** create temporary objects, retain one reachable object, request GC explicitly, and read logs to practice reading **cause, duration, heap usage, and worker count**.

**Warning:** `System.gc()` here is only to **make the lab easy to reproduce**; it is not a recommendation to insert into production apps to "optimize memory." `System.gc()` is only a **request**; JDK flags can ignore it or switch to a concurrent cycle. Programs must never rely on GC as a logic prerequisite for correctness.

Create file **`G1GcLogDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class G1GcLogDemo {
    private static final List<byte[]> retained = new ArrayList<>();

    private static int allocateTemporary() {
        List<byte[]> temporary = new ArrayList<>();
        for (int i = 0; i < 16; i++) {
            temporary.add(new byte[256 * 1024]);
        }
        return temporary.size();
    }

    public static void main(String[] args) {
        retained.add(new byte[1024 * 1024]);
        System.out.println(
                "temporary-arrays=" + allocateTemporary());

        System.gc();

        System.out.println(
                "retained-arrays=" + retained.size());
    }
}
~~~

**Code explanation:**

- `retained` is a `static final List<byte[]>`: the reference to the list keeps one `byte[]` alive across GC. `final` here **does not** mean list elements are immutable.
- `allocateTemporary()` creates 16 arrays of `256 * 1024` bytes each; once the method returns, the temporary list is no longer retained by program logic.
- The program also loads classes and runtime objects, so **heap used does not equal the exact byte sum of the arrays**.
- `System.gc()` asks the JVM to perform GC; it does not return a `GcResult` or report reclaimed bytes.
- The two stdout lines reflect code values, **not heap measurements**. To inspect heap, read JVM logs.
- Compiler/JIT extending or shortening object lifetimes, object layouts, and region sizing can cause heap figures to differ across runs.

### 4.1. Compile and Run on JDK 17+

~~~bash
javac -encoding UTF-8 G1GcLogDemo.java
java -Xms64m -Xmx64m -XX:+UseG1GC -XX:ParallelGCThreads=2 -Xlog:gc*,gc+heap=debug,gc+task=debug:file=gc.log:uptime,level,tags G1GcLogDemo
~~~

**Verified stdout on HotSpot JDK 24.0.2:**

~~~text
temporary-arrays=16
retained-arrays=1
~~~

You may pass `-cp .` before the class name if needed to run from the current directory:

~~~bash
java -Xms64m -Xmx64m -XX:+UseG1GC -XX:ParallelGCThreads=2 -Xlog:gc*,gc+heap=debug,gc+task=debug:file=gc.log:uptime,level,tags -cp . G1GcLogDemo
~~~

Note that a machine may forbid creating `gc.log` in the working directory if write permissions are missing. In containers or CI, pick a writable path or direct logs to managed stdout.

### 4.2. An Experimental Log Verified on JDK 24

The lines below are **log excerpts for the same `GC(0)` event** from the lab run, not values "guaranteed to appear" on every machine:

~~~text
[0.033s][info ][gc     ] Using G1
[0.034s][info ][gc,init] Heap Region Size: 1M
[0.035s][info ][gc,init] Heap Initial Capacity: 64M
[0.035s][info ][gc,init] Heap Max Capacity: 64M
[0.102s][info ][gc,start] GC(0) Pause Full (System.gc())
[0.103s][debug][gc,heap] GC(0) Heap before GC invocations=0 (full 0):
[0.103s][debug][gc,heap] GC(0)  garbage-first heap total reserved 65536K, committed 65536K, used 8304K
[0.103s][info ][gc,task] GC(0) Using 2 workers of 2 for full compaction
[0.103s][info ][gc,phases,start] GC(0) Phase 1: Mark live objects
[0.105s][info ][gc,phases] GC(0) Phase 1: Mark live objects 1.898ms
[0.105s][info ][gc,phases] GC(0) Phase 2: Prepare compaction 0.135ms
[0.105s][info ][gc,phases] GC(0) Phase 3: Adjust pointers 0.427ms
[0.106s][info ][gc,phases] GC(0) Phase 4: Compact heap 0.149ms
[0.106s][info ][gc,phases] GC(0) Phase 5: Reset Metadata 0.226ms
[0.106s][info ][gc,heap] GC(0) Eden regions: 7->0(14)
[0.106s][info ][gc,heap] GC(0) Survivor regions: 0->0(0)
[0.106s][info ][gc,heap] GC(0) Old regions: 2->3
[0.106s][info ][gc,heap] GC(0) Humongous regions: 2->2
[0.106s][debug][gc,heap] GC(0)  garbage-first heap total reserved 65536K, committed 65536K, used 3317K
[0.106s][info ][gc] GC(0) Pause Full (System.gc()) 9M->3M(64M) 4.042ms
[0.106s][info ][gc,cpu] GC(0) User=0.00s Sys=0.00s Real=0.00s
~~~

**Note on log excerpt:** For readability, long lines about heap addresses, log-tag padding widths, metaspace statistics, and other debug sections were trimmed; core values like `8304K`, `3317K`, worker count, phases, and pause summary come from the experiment. Do not use this excerpt to replace raw logs in production incident analysis.

### 4.3. What Must **Not** Be Inferred from the Lab Output

- `4.042ms` is **not** a fixed Full GC duration for G1.
- `9M->3M` does **not** mean every `System.gc()` call reclaims ~6 MiB.
- `2 workers` is **not** the default on every machine. It was influenced by the lab flag, heap size, CPU/quota, and heuristics.
- `GC(0)` is just an ID in the test process, not a universal Full GC count across application runs.
- `Using G1` identifies the active collector in this log; it does **not** mean every Java runtime defaults to G1 in all situations.

## 5. Dissecting the GC Summary Line: Type, Cause, Heap, Duration

Examine:

~~~text
[0.106s][info][gc] GC(0) Pause Full (System.gc()) 9M->3M(64M) 4.042ms
~~~

| Log Part | Correct Reading | Do Not Interpret As |
| --- | --- | --- |
| `0.106s` | JVM uptime when the log was emitted. | GC duration. |
| `info` | Logging level. | Pause severity. |
| `gc` | Log tag. | Specific algorithm name. |
| `GC(0)` | ID linking lines of the same GC event. | Standalone Full GC sequence number. |
| `Pause Full` | This is a stop-the-world Full GC. | Young GC or concurrent mark. |
| `System.gc()` | Cause reported by JVM for this GC. | Proof the heap is definitely short on memory. |
| `9M` | Heap used before the event (rounded per log). | Maximum heap capacity. |
| `3M` | Heap used after the event. | Total RAM of the process. |
| `(64M)` | Heap capacity/size reported by summary at the event. | Bytes allocated as live objects. |
| `4.042ms` | Reported GC pause duration, in milliseconds. | Total CPU seconds of all GC workers. |

### 5.1. General Form

~~~text
GC(<id>) <GC-type> (<cause>) <used-before>-><used-after>(<heap-capacity>) <duration-ms>ms
~~~

This is a **typical pattern**, not an immutable grammar across all JDKs/collectors. Some events have multiple parenthesized descriptors like `Pause Young (Normal) (G1 Evacuation Pause)`, so parsers must not assume just one pair of parentheses.

### 5.2. ID `GC(0)` Is the Key to Linking Logs

In `gc.log`, searching for `GC(0)` gathers:

- `gc,start` line describing event start.
- `gc,task` line about GC workers.
- `gc,phases` lines about processing phases.
- `gc,heap` lines about heap-region usage.
- `gc` summary line for before/after and duration.
- `gc,cpu` line for CPU time stats if logged.

**Do not** merge `GC(1)` into `GC(0)` merely because their timestamps are close. With multiple GC events, group by ID **within the same JVM/log stream**; IDs from different JVMs will overlap.

## 6. How to Read the Full GC **Cause**: Cause Is Not the Final Diagnosis

In the log:

~~~text
GC(0) Pause Full (System.gc())
~~~

The reported cause is `System.gc()`. This is an **explicit collection request** from code, a library, or an equivalent invocation mechanism. It can appear even when the heap is nowhere near full.

In production incidents, distinguish these groups:

| Signal | Reasonable Explanation | What Else to Inspect |
| --- | --- | --- |
| `Pause Full (System.gc())` | Explicit GC request occurred and JVM handled it as Full GC under this config. | Code, library, tool that called it; flags `DisableExplicitGC`, `ExplicitGCInvokesConcurrent`. |
| `Pause Full (G1 Compaction Pause)` | G1 had to take the Full GC compaction path, usually under allocation/reclamation pressure. | Immediately preceding GCs, evacuation failures, old/humongous occupancy. |
| `Evacuation Failure: Allocation` before Full | G1 lacked space for some evacuation operations. | Allocation rate, live set, old/humongous regions, marking progress. |
| `G1 Humongous Allocation` in log | Large-object allocation, may trigger certain G1 activities. | Do not conclude this line **by itself** is Full GC. |
| `Metadata GC Threshold` or metadata signals | Metadata memory pressure or matching request, depending on collector/JDK. | Metaspace/classloading, specific event cause, adjacent lines. |
| `Pause Young (Normal) (G1 Evacuation Pause)` | Routine Young GC. | **Do not** count as Full GC. |
| `Pause Young (Mixed)` | Mixed collection also selecting old regions. | **Do not** equate with Full GC. |

**Read accurately from real logs:** Not every cause is expressed with the same label on every JDK. For example, `Pause Full (G1 Compaction Pause)` describes the Full GC type; the underlying memory-pressure reason must usually be deduced from the **preceding sequence of events**, never fabricated if logs lack evidence.

### 6.1. `System.gc()` Does Not Mean Heap Shortage

In the demo, with a 64 MiB heap, the program deliberately called `System.gc()`. A Full GC appearing after that call does not prove the heap hit `-Xmx` or is about to OOM.

In real applications, the call can originate from:

- Explicit application code.
- A library or framework.
- An external tool authorized to request collection.
- A monitoring/diagnostic operation.

Find the **source of the request** before raising heap or altering GC tuning.

### 6.2. Flags That Can Alter Explicit GC Request Behavior

On modern HotSpot/G1:

- `-XX:+DisableExplicitGC`: can tell the JVM to ignore `System.gc()` calls.
- `-XX:+ExplicitGCInvokesConcurrent`: can tell G1 to start a concurrent cycle instead of going straight to Full GC for explicit requests per config.

Thus, code calling `System.gc()` **does not guarantee** every JVM logs `Pause Full (System.gc())`. The demo was verified on JDK 24 with the stated flags; do not turn this behavior into a Java language contract.

### 6.3. Out-of-Memory Causes Require Inspecting Event Sequences

A Full GC under allocation pressure typically has this context:

1. High heap occupancy in old or humongous regions.
2. Young/mixed GCs fail to free enough regions.
3. Evacuation failure or sustained allocation pressure occurs.
4. G1 must use Full GC compaction as a last resort.
5. If post-Full-GC live set remains too large, the app may hit allocation errors or OOME.

**Do not reverse this into an absolute rule:** seeing a Full GC does not guarantee an `OutOfMemoryError` occurred, and an `OutOfMemoryError` does not guarantee a Full GC always preceded it under every configuration.

## 7. Reading **GC Timings**: Timestamp, Pause Duration, and CPU Time

Suppose:

~~~text
[0.102s][info][gc,start] GC(0) Pause Full (System.gc())
...
[0.106s][info][gc] GC(0) Pause Full (System.gc()) 9M->3M(64M) 4.042ms
~~~

In this log:

- `0.102s` and `0.106s` are uptime timestamps when the lines were written.
- `4.042ms` is the official pause duration reported by the JVM.
- Do not take `0.106s - 0.102s = 4ms` and claim it is more accurate than `4.042ms` — the two uptime values are **rounded** to the decorator's precision.
- When an application experiences multiple Full GCs, inspect **frequency**, **max**, **p95/p99 pause**, and **total STW time** rather than one event's duration.

### 7.1. `gc,cpu` Differs from `gc` Summary

The line:

~~~text
[info][gc,cpu] GC(0) User=0.00s Sys=0.00s Real=0.00s
~~~

on the tested JDK 24 has three fields:

| Field | Meaning |
| --- | --- |
| `User` | User-mode CPU time recorded within the event scope. |
| `Sys` | Kernel/system-mode CPU time. |
| `Real` | Elapsed (wall-clock) time summarized for CPU stats, typically printed in seconds with limited precision. |

In the example, the GC pause was ~**4 ms**, so `Real` printed `0.00s` due to rounding/formatting rules. **Do not interpret `0.00s` as GC taking literally 0 ms.**

With multiple parallel workers, total **User CPU time** can exceed **Real elapsed time**. That is no contradiction: multiple workers running simultaneously consume CPU across multiple cores. Still, **do not use the User/Real ratio as an exact worker-count meter** because of OS, scheduler, and log-precision factors.

### 7.2. Distinguishing Phases and Total Pause

Lines from the demo:

~~~text
GC(0) Phase 1: Mark live objects 1.898ms
GC(0) Phase 2: Prepare compaction 0.135ms
GC(0) Phase 3: Adjust pointers 0.427ms
GC(0) Phase 4: Compact heap 0.149ms
GC(0) Phase 5: Reset Metadata 0.226ms
~~~

Phases help pinpoint **which step is costly** inside Full GC. In the example, **Mark live objects** accounts for a significant share of reported phases.

However, **do not add up the ms of every phase line and expect it to equal the final duration exactly**:

- There is worker setup/synchronization overhead and work outside the printed phases.
- Parent/child summary lines may exist; summing both **double-counts**.
- Some internal phases can run in parallel; per-worker time does not equal elapsed time.
- Time decorators and precision vary by log level/JDK.

For pause analysis, take **summary duration** as the total source, and **phase durations** to locate bottlenecks in your exact JVM/collector version.

### 7.3. `MaxGCPauseMillis` Does Not Guarantee Full GC Stays Under Threshold

G1 has a pause goal `-XX:MaxGCPauseMillis` for normal operation. It is a **soft goal**, not a hard real-time guarantee. Full GC is a heavy STW fallback path that can significantly exceed the goal, especially with a large live set.

Do not conclude the JVM has a bug just because Full GC pause exceeded the target. Inspect why it fell into Full GC and how to reduce the chance of triggering it.

## 8. Reading **Heap Levels**: `usedBefore->usedAfter(capacity)`

In the summary:

~~~text
9M->3M(64M)
~~~

means:

- **Before:** heap usage right before the GC, shown as ~9 MiB.
- **After:** heap usage after the GC, shown as ~3 MiB.
- **Capacity:** heap size reported by the JVM in the event, ~64 MiB.

Table separating the quantities:

| Quantity | In Log | Meaning |
| --- | --- | --- |
| `usedBefore` | `9M` | Heap bytes used before GC. |
| `usedAfter` | `3M` | Heap bytes remaining used after GC. |
| `capacity` | `64M` | Heap size in the summary at that point. |
| `reclaimedApprox` | `9M - 3M ≈ 6M` | **Estimate** of reduced used level from rounded numbers, not a byte-exact counter. |
| `freeAfterApprox` | `64M - 3M ≈ 61M` | Estimated free within logged heap capacity, not total free OS RAM. |

**Watch the units:** In HotSpot GC logs, `K/M/G` suffixes follow binary capacity conventions, usually 1024 units per step. Do not treat `9M` as a byte-exact measurement: summary logs are rounded.

### 8.1. Using `gc+heap=debug` for Finer Detail

The demo includes:

~~~text
GC(0) ... reserved 65536K, committed 65536K, used 8304K
...
GC(0) ... reserved 65536K, committed 65536K, used 3317K
~~~

These are **heap snapshots** at debug level, carrying finer granularity than the `9M->3M(64M)` summary. Do not mix up the quantities:

- `reserved`: virtual address space reserved for the heap.
- `committed`: heap capacity the JVM has committed for potential use; committed does not mean all physical pages are resident.
- `used`: heap portion marked as in use per runtime accounting in that snapshot.
- `-Xmx`: configured maximum, not always equal to current capacity.

Because the lab set `-Xms64m -Xmx64m`, reserved/committed/capacity all matched 64 MiB in the test. On JVMs with `-Xms` smaller than `-Xmx`, **capacity can grow/shrink**, so do not take the number in parentheses from one event as "the heap is permanently fixed."

### 8.2. Lower Heap Used Does Not Mean the Live Set Shrank by Exactly That Many Objects

From `9M->3M`, you only know **heap used dropped**. There is no proof that:

- Exactly 6 MiB of Java objects were reclaimed, down to the byte.
- Every object in the young area died.
- No objects were promoted to old regions.
- The remaining 3 MiB is the process's entire memory footprint.
- The application has no memory leak.
- GC permanently solved heap pressure.

With a memory leak, post-Full-GC `usedAfter` can keep rising across cycles. To conclude, inspect **post-GC trends** alongside workload, heap dump/JFR, retention paths, and allocation metrics, not a single GC line.

### 8.3. Heap Is Not Metaspace, Native Memory, or RSS

G1 logs may include:

~~~text
GC(0) Metaspace: 122K(320K)->122K(320K)
~~~

Metaspace is **class metadata** memory and is not the same quantity as the Java heap's `9M->3M(64M)`. Outside the heap, the JVM uses stacks, code cache, direct buffers, native allocations, and other areas.

In containers, process/cgroup memory usage is also not simply heap used. **Do not** use a GC summary line to claim "the container only uses 3 MiB of RAM."

## 9. Reading G1 Regions: Eden, Survivor, Old, Humongous

G1 divides the heap into **regions**, with roles such as Eden, Survivor, Old, and Humongous. With `-Xlog:gc+heap=info`, you may see:

~~~text
GC(0) Eden regions: 7->0(14)
GC(0) Survivor regions: 0->0(0)
GC(0) Old regions: 2->3
GC(0) Humongous regions: 2->2
~~~

How to read:

- `Eden regions: 7->0(14)`: Eden region count changed from 7 to 0; the parenthesized number is **target/size info** per log-line semantics and JDK, not heap bytes.
- `Survivor regions: 0->0(0)`: Survivor region count in those stats stayed unchanged.
- `Old regions: 2->3`: Old region count after GC can rise as **live objects are arranged/relocated**; there is no contradiction when **total heap used drops**.
- `Humongous regions: 2->2`: regions dedicated by G1 to large objects under humongous handling did not change during the event.

**Do not** read "Old regions 2->3" as "old heap grew by exactly 1 MiB of live data" without supporting data. Region count, bytes used, and residency are distinct metrics.

### 9.1. Humongous Allocation Can Raise Pressure

Very large objects in G1 can be placed directly in regions reserved for **humongous objects**. This can put pressure on contiguous large areas, especially in workloads allocating large arrays.

If logs show Full GC tied to allocation pressure, check:

- `Humongous regions: X->Y`.
- `Old regions: X->Y`.
- `Evacuation Failure: Allocation` lines if present.
- Preceding GC lines and concurrent marking status.
- Actual heap region size, e.g., `Heap Region Size: 1M` in the lab.

**Do not recommend changing `-XX:G1HeapRegionSize` immediately** just from seeing humongous regions. Verify allocation profiles, heap sizing, and tuning docs for your active JDK.

### 9.2. Region Size Does Not Mean "Every Object Uses a Full Region"

A region is G1's management unit; not every Java object takes an entire region. Regular regions hold many objects, while humongous objects follow different rules. Do not multiply "live objects × region size" to compute heap size.

## 10. Verifying **Parallel Full GC** from Worker Logs

An especially important line from the lab:

~~~text
GC(0) Using 2 workers of 2 for full compaction
~~~

Meaning:

- Event `GC(0)` is using **two workers** for full compaction work.
- This is a **G1 Full GC** per the `Pause Full (System.gc())` line with the same ID.
- Flag `-XX:ParallelGCThreads=2` in the lab helped cap/shape the worker count.
- Using multiple workers is a **capability developed by JEP 307 since Java 10** and remains relevant in modern JDKs.

**Do not** infer that "worker count always equals `ParallelGCThreads`." The JVM can use fewer workers than the max depending on heap size, visible CPUs, quotas, and work volume. The **`Using N workers of M`** log line reflects the actual choice for **that event**.

### 10.1. Three Very Easily Confused Flags/Parameters

| Option | Role | Should Not Be Understood As |
| --- | --- | --- |
| `-XX:+UseG1GC` | Selects the **G1** collector. | Enabling a specific Full GC. |
| `-XX:ParallelGCThreads=N` | Tunes GC workers used for parallel pauses, per heuristics. | Forcing every pause to use N threads or switching collector to Parallel GC. |
| `-XX:ConcGCThreads=N` | Tunes workers for **concurrent** GC work (where supported/applicable). | Replacing `ParallelGCThreads` to control full compaction. |
| `-XX:+UseParallelGC` | Selects the different **Parallel GC collector**. | Enabling "G1 Parallel Full GC" on G1. |

When diagnosing G1 Full GC, confirm the **active collector** and read `gc,task` for the **exact GC ID**. Do not compare Young GC worker counts with Full GC without separating events.

### 10.2. More Workers Do Not Guarantee Better Throughput or Latency

- Increasing worker count can introduce synchronization overhead.
- Container CPU quotas may be smaller than host core counts.
- With a small live set, many workers may be underutilized.
- Full GC still stops application threads.
- Performance also depends on heap layout, memory bandwidth, caches, and JVM processing speed.

Only change worker flags when backed by **benchmarks and clear rationale**; do not treat raising `ParallelGCThreads` as a "cure" for every long Full GC.

## 11. Distinguishing Young/Mixed/Full/Concurrent in a Timeline

A production G1 log can include multiple event types. Common identification strings:

~~~text
Pause Young (Normal) (G1 Evacuation Pause)
Pause Young (Concurrent Start) ...
Concurrent Mark Cycle
Pause Young (Mixed) ...
Pause Full (G1 Compaction Pause)
Pause Full (System.gc())
~~~

**Do not count every line containing `Pause` as Full GC.** Some G1 pauses relate to Young/Mixed or stages of the marking cycle, each with its own structure.

| Type | General Nature | What to Focus On During Analysis |
| --- | --- | --- |
| Young collection | STW pause for young regions. | Frequency, young size, allocation rate, pause ms. |
| Mixed collection | STW pause collecting young plus some old regions. | Old occupancy, space-reclamation progress. |
| Concurrent Mark Cycle | Has work concurrent with the app alongside short pauses. | Does marking complete in time before heap pressure? |
| Full GC | STW whole-heap processing/compaction on fallback or explicit request. | Cause, before/after heap, duration, workers, prior events. |

**Important:** Do not plot "Full GC rate" by matching every string `GC(`. A single GC ID can emit many lines; pick **summary events** and **event types**.

## 12. Reading **Heap Pressure** from a GC Sequence, Not a Static Snapshot

A long Full GC can stem from old-generation pressure or failed evacuation. Proper investigation:

1. Find the `Pause Full` summary and record **GC ID, cause, duration, usedBefore/After/capacity**.
2. Check the **preceding 5–10 GC events** (or an appropriate time window) to see if heap usage climbed steadily and collections reclaimed poorly.
3. Track `usedAfter` across consecutive GCs: is the live set escalating?
4. Look for `Evacuation Failure: Allocation` warnings, lines about humongous regions, and concurrent marking.
5. Check `-Xmx`, container limits, allocation rate, and workload at the incident time.
6. Correlate with application logs/APM: did timeouts, request backlogs, retry storms, or large batches align in timestamp?
7. If needed, capture JFR/heap dump under controlled conditions and check retention paths.

**Do not** conclude a memory leak from one Full GC. Memory leaks require evidence of objects retained unnecessarily over time; GC logs help spot pressure and trends, yet do not pinpoint reference chains holding objects.

### 12.1. Reading `usedAfter` Across Multiple GCs

Suppose the last three GCs were all Full GCs reporting:

~~~text
GC(101) Pause Full (...) 850M->700M(1024M) 310ms
GC(205) Pause Full (...) 910M->790M(1024M) 480ms
GC(308) Pause Full (...) 990M->920M(1024M) 720ms
~~~

**This is hypothetical data for practicing analysis, not an experimental log from the demo.**

You can observe:

- `usedAfter` rose 700→790→920 MiB across the observed sequence.
- Pause durations also climbed across the three events.
- Investigate why more heap stayed alive after Full GC: legitimate workload growth, cache retention, or a memory leak.

**Do not auto-conclude** only a leak or only Full GC. Gather more timeline, inputs, and object-retention data.

### 12.2. Heap Nearly Full While GC Frees Very Little

If `usedBefore≈usedAfter≈capacity` across Full GCs, most capacity may be occupied by still-reachable objects or GC cannot reclaim enough. The system may keep suffering allocation pressure/OOME.

Still confirm **whether capacity is resizing**, the collector, Full GC cause, and container limits. Do not rely on a single ratio to decide between raising heap or changing code.

## 13. Finding the Right Events in Logs Using Shell Commands

Once you have `gc.log`:

Linux/macOS:

~~~bash
grep 'Pause Full' gc.log
grep 'full compaction' gc.log
grep 'GC(0)' gc.log
~~~

Windows PowerShell:

~~~powershell
Select-String -Path gc.log -Pattern 'Pause Full'
Select-String -Path gc.log -Pattern 'full compaction'
Select-String -Path gc.log -Pattern 'GC\(0\)'
~~~

**Note:** PowerShell `-Pattern` uses regex. To match literal parentheses in `GC(0)`, escape them as `GC\(0\)`; meanwhile `grep` without `-E` on simple patterns may follow different escaping rules depending on the grep flavor.

### 13.1. Isolating Summary and Workers/Phases by Exact GC ID

A workflow:

1. Search `Pause Full` to get **GC(n)**.
2. Filter **GC(n)** to view lines for the same event.
3. Look for `Using N workers ... full compaction` in that group.
4. Read `Mark live objects`, `Prepare compaction`, `Adjust pointers`, `Compact heap`, `Reset Metadata` phases.
5. Read `gc+heap` before and after.
6. Record **cause, before/after/capacity, pause ms**.
7. Cross-reference with other events along the timeline.

**Do not** write a parser grabbing the first arbitrary string containing `M->` without knowing which GC it belongs to or whether it is a summary or a region metric.

### 13.2. When Writing an Automated Parser

GC log formats can change across JDK versions, collectors, and log levels; Oracle documentation also notes detailed formats **are not guaranteed immutable**. Therefore:

- Store full JDK vendor/version, collector, and process command line.
- Separate by **GC ID** and tag/message type.
- Handle events with multiple parenthesized reason groups.
- Clarify `K/M/G` units and rounding.
- Do not force every collector through the same regex.
- Use GC log analysis libraries supporting your target JVM version for production analytics.

For manual verification, `grep` or `Select-String` usually suffices; complex parsers are outside this lesson's scope.

## 14. Compiling Metrics for an Incident Report

A useful event table:

| Field | Meaning | Unit |
| --- | --- | --- |
| `jvm_id`/PID | Java process being analyzed. | text/ID |
| `event_id` | `GC(n)` within the JVM. | number |
| `time` | Uptime or timestamp attached to the event. | s/ISO time |
| `collector` | G1 or another collector. | text |
| `event_type` | Full / Young / Mixed / concurrent. | text |
| `cause` | Actual cause label in the log. | text |
| `used_before` | Heap used before the event. | byte/MiB |
| `used_after` | Heap used after the event. | byte/MiB |
| `heap_capacity` | Heap capacity at the event. | byte/MiB |
| `pause_ms` | Wall-clock pause duration. | ms |
| `workers` | GC workers reported for Full GC if present. | number |
| `notable_phases` | Time-consuming phases per log. | ms |
| `context` | Evacuation failure, humongous, marking, workload. | text |

**Do not merge GC IDs from two different processes into one timeline** without PID/timestamps; `GC(0)` appears in thousands of separate JVMs.

### 14.1. Computing Heap Reduction Ratio

In the demo:

~~~text
before≈9 MiB
after≈3 MiB
reclaimed≈6 MiB
reclaimed_ratio≈(9-3)/9 ≈ 66.7%
~~~

This is an **illustrative calculation from rounded display figures**, not byte-exact truth or actual GC efficiency. For automated analysis, prefer higher-precision data if logs provide it and clearly document unit conversions.

Do not judge GC as "good" just because the reclaimed ratio is high: reclaiming many bytes can still take too long, while rising `usedAfter` may match the active workload.

### 14.2. Combining Pause Duration and Heap Level

For incident reviews:

- **Long duration + low usedAfter:** may have cleaned a lot yet pause hurt latency; inspect GC type, cause, and phases.
- **Long duration + usedAfter near capacity:** concerning for live set/pressure and continued allocation viability.
- **Repeated Full GCs due to `System.gc()`:** prioritize locating the explicit caller; do not automatically conclude heap shortage.
- **Evacuation failures + Full GC under load:** inspect allocation pressure, humongous objects, slow marking, and heap size.
- **Duration rising alongside live set:** can make Full GC heavier, yet more data is needed to separate CPU/quota effects from heap layout.

## 15. Tuning G1: Prioritize Evidence, Do Not Chase a Flag

Oracle's Garbage-First tuning guide recommends **starting from default G1 settings**, typically configuring only maximum heap `-Xmx` and a pause goal if truly needed. When facing frequent Full GCs, do not crank dozens of flags from an online list.

Investigation sequence:

1. **Confirm cause:** `System.gc()` or allocation pressure?
2. **Check old/humongous occupancy** before Full GCs.
3. **Check marking and mixed collections** to see if they reclaim enough.
4. **Check allocation rate** and volume of long-lived objects.
5. **Check heap/container limits** — does the heap have enough time and space to finish concurrent marking?
6. **Re-measure** after code/workload or config changes.

### 15.1. For Allocation-Pressure Full GCs

Directions worth considering **once evidence exists**:

- Reduce objects retained longer than needed.
- Lower allocation rate, batch size, or oversized temporary-object lifetimes.
- Review large arrays/humongous allocations.
- Increase heap if live data and RAM limits allow, giving G1 more marking time.
- Inspect concurrent marking speed and early marking initiation policies.
- Adjust the pause target within a reasonable range and benchmark under real load.

No single configuration fits every application. Changing `-XX:ParallelGCThreads`, `-XX:ConcGCThreads`, or `-XX:G1HeapRegionSize` requires rationale and data, not a knee-jerk reaction to every Full GC.

### 15.2. For Repeated `System.gc()`

- Locate the class/code or tool issuing requests.
- Remove the call if there is no sound business reason.
- If source cannot be modified, evaluate `DisableExplicitGC` or `ExplicitGCInvokesConcurrent` on HotSpot/G1 and test impact.
- Do not claim any flag is "best" without knowing about libraries with special semantics or resource management.

### 15.3. When `OutOfMemoryError` Occurs

A `Pause Full` line is not complete proof of the OOME cause. Identify the exact error type: `Java heap space`, `Metaspace`, `Direct buffer memory`, `unable to create native thread`, or container OOM kill have distinct natures.

GC logs reveal heap events; native-memory or cgroup issues require additional diagnostics. Do not raise `-Xmx` arbitrarily if the container is being OOM-killed for exceeding total RAM limits.

## 16. Mistakes When Reading GC Logs

| Misconception | Why It Is Wrong | Correct Reading |
| --- | --- | --- |
| `Pause Full` means the JVM ran out of heap. | Full GC can come from explicit `System.gc()`. | Read **cause** and prior events. |
| `System.gc()` always forces Full GC on every JVM. | JVM/flags can ignore it or switch to concurrent. | Check actual GC logs of the environment. |
| Parallel G1 Full GC means application threads keep running. | **Parallel workers** differ from **concurrent with app**. | Full GC is STW. |
| `-XX:+UseParallelGC` enables parallel Full GC for G1. | That flag picks a different collector. | Use G1 and read `gc,task`; JEP 307 has existed since Java 10. |
| `Using 2 workers` means every GC uses exactly 2 threads. | Worker count depends on each event and heuristics. | Read worker count alongside `GC(n)`. |
| `9M->3M(64M)` means "saved exactly 6 MiB of system RAM." | This is rounded heap used, not RSS. | Separate heap accounting from process/container memory. |
| `(64M)` is always `-Xmx`. | Heap capacity can grow/shrink. | Read initial/max/committed/reserved separately. |
| `4.042ms` is one worker's CPU time. | It is elapsed pause duration. | Check `gc,cpu` when CPU time is needed. |
| `Real=0.00s` means a 0 ms pause. | Seconds log is rounded; pauses of a few ms still print 0.00s. | Trust summary ms duration for pauses. |
| Summing all phase times always equals Full GC pause. | Overhead/parent-child phases/parallel work exist. | Use total summary, and phases to spot bottlenecks. |
| Multiple `GC(0)` lines mean multiple GCs. | One GC ID can appear on many lines. | Group by ID within **one JVM**. |
| `Eden regions 7->0` means 7 objects were deleted. | Regions are memory-area units, not objects. | Read region counts accurately. |
| `Old regions 2->3` definitely means a memory leak. | Can come from rearranging live objects. | Watch `usedAfter` and multi-cycle trends. |
| G1 Mixed GC and Full GC are equivalent. | Mixed only picks some old regions + young. | Classify `event_type` properly. |
| Looking at one Full GC line proves a heap leak. | Lacks retention trends and inputs. | Combine multiple GCs, JFR/heap dump if needed. |
| Leaving `-Xlog:gc*=debug` on forever has zero cost. | Logging adds overhead and huge data. | Enable when needed, with rotation and security. |
| GC pause logs alone prove request latency. | Requests involve multiple layers and scheduling. | Correlate APM, timestamps, PID, and workload. |
| Full GC longer than `MaxGCPauseMillis` is a JVM bug. | Pause goal is a soft goal; Full GC is fallback. | Investigate triggers and reduce Full GCs. |

## 17. Practice Exercises and Answers

### Q1 — Decoding a Summary

Given:

~~~text
GC(7) Pause Full (System.gc()) 800M->500M(1024M) 120.5ms
~~~

**Answer:** GC ID 7; STW Full GC; JVM-reported cause `System.gc()`; heap used ~800 MiB before and ~500 MiB after; heap capacity ~1024 MiB; pause duration 120.5ms. You cannot conclude OOME or that exactly 300 MiB of physical RAM was freed.

### Q2 — Why Aren't 2 Workers the Parallel GC Collector?

~~~text
GC(7) Using 2 workers of 2 for full compaction
~~~

**Answer:** This is the worker count performing full compaction for one GC event. If the collector is **G1**, it reflects G1's parallel Full GC mechanism (Java 10+); `UseParallelGC` is the name of **a different collector**.

### Q3 — STW and Parallel

G1 runs Full GC with 8 workers. Do application threads continue running concurrently?

**Answer:** Not during a stop-the-world Full GC. Eight GC workers can do Full GC tasks in parallel with one another; that does not mean Java application threads keep running as in G1 concurrent marking.

### Q4 — Uptime Is Not Duration

An event has start log `[2.100s]` and summary `[2.109s] ... 8.713ms`. Which pause duration should you report?

**Answer:** **8.713ms** from the summary. Uptime is printed with limited precision; subtracting two printed timestamps does not necessarily match internal duration accurately.

### Q5 — `Real=0.00s`

Summary reports pause `4.042ms` yet `gc,cpu` prints `Real=0.00s`. Is there a contradiction?

**Answer:** No. CPU logs print seconds rounded; a few ms can show `0.00s`. Use the ms pause duration to evaluate STW.

### Q6 — Used Before/After

Log `900M->300M(1200M)` indicates roughly how much heap is used after GC?

**Answer:** Roughly **300 MiB** per log precision. `1200M` is capacity, not used. Do not infer container total RAM has 900 MiB remaining.

### Q7 — Old Regions Increasing

After Full GC, `Old regions: 2->3` yet `9M->3M`. Is that contradictory?

**Answer:** No. Region counts and total heap bytes measure two different aspects; Full GC can reorganize live objects across old regions.

### Q8 — When to Check `gc+task`?

To verify how many workers Full GC used, which log is needed?

**Answer:** Enable `-Xlog:gc*` or `-Xlog:gc+task=info` in a suitable configuration and find the `Using N workers ... full compaction` line for that exact `GC(n)`.

### Q9 — When to Check `gc+phases`?

Pause jumped from 100ms to 500ms. You need to identify which phase took more time.

**Answer:** Inspect `gc+phases` for the same GC ID, paying attention to Mark/Prepare/Adjust/Compact phases; compare with summary duration. Avoid double-counting parent-child phases.

### Q10 — Evacuation Failure

Logs show `Evacuation Failure: Allocation` followed by `Pause Full (G1 Compaction Pause)`. What might you suspect?

**Answer:** G1 struggled to move objects due to lacking suitable space, then had to Full GC. Check old/humongous occupancy, marking, allocation rate, and heap size; you cannot yet conclude a memory leak from two lines.

### Q11 — System.gc and Heap Shortage

A lab shows `Pause Full (System.gc())` in a 64 MiB heap. Can you claim the heap ran out of space?

**Answer:** No. This is an explicit request in the demo, not proof of memory pressure. Check heap used/capacity and the request source.

### Q12 — Young GC Differs from Full GC

~~~text
GC(10) Pause Young (Normal) (G1 Evacuation Pause) ...
~~~

Should this count toward Full GC count?

**Answer:** No. Event type is Young; although also an STW pause, it is distinct from the whole-heap Full GC path.

### Q13 — Comparing GC IDs

In a GC log there are 10 lines with `GC(17)`; does that mean 10 GCs occurred?

**Answer:** No. Usually that is multiple messages for **one** GC ID; group events properly and count only summary GC events.

### Q14 — Memory Leak or Workload Growth?

`usedAfter` of Full GCs climbs 200→350→600 MiB over a few minutes. What can you conclude?

**Answer:** This indicates a growing live set/retained heap needing investigation. You do not yet know whether the cause is a valid cache, workload growth, unwanted reference retention, or a leak. Gather application context and heap analysis.

### Q15 — Logs and Containers

GC logs report `3M` after GC, yet the container reports 200 MiB used. Is the JVM wrong?

**Answer:** No. Container memory includes many components beyond Java heap used, such as metaspace, native buffers, stacks, code cache, JVM runtime, and OS-accounted page cache.

### Q16 — `-XX:ParallelGCThreads`

Should you raise workers from 2 to 32 immediately when one Full GC takes 100ms?

**Answer:** No. Effective worker count depends on CPU quota, live set, overhead, and heap. Inspect actual worker count, phases, and workload, then benchmark before/after changes.

## 18. Checklist When Reading Incident GC Logs

- [ ] I know the exact **JVM process**, JDK vendor/build, OS/container, and active collector.
- [ ] I verified the actual collector is **G1**, rather than guessing from class names or doc flags.
- [ ] I classify **Pause Full**, Young, Mixed, and concurrent events accurately.
- [ ] I use **GC ID** to group summary, workers, phases, heap, and CPU lines of the same event.
- [ ] I read **cause** as reported by the JVM, without inventing heap shortage when only `System.gc()` occurred.
- [ ] I read **duration ms** from the summary rather than subtracting rounded uptimes.
- [ ] I do not confuse **User/Sys/Real CPU** with summary pause duration.
- [ ] I understand `before->after(capacity)` measures **Java heap**, not RSS/native memory.
- [ ] I inspect `reserved`, `committed`, and `used` when distinguishing heap sizing.
- [ ] I do not assume the parenthesized number always equals `-Xmx` if the heap can resize.
- [ ] I inspect **Old/Humongous regions** and evacuation failures when investigating Full GC pressure.
- [ ] I identify actual worker counts from `gc+task` when evaluating Parallel G1 Full GC.
- [ ] I remember **parallel GC workers do not make Full GC concurrent with the application**.
- [ ] I do not blindly sum all phase durations to derive total pause.
- [ ] I look at **multi-GC trends** and application workload, not just one Full GC.
- [ ] I know `MaxGCPauseMillis` is a soft goal, and Full GC can exceed the threshold.
- [ ] I do not use `System.gc()` in production as a routine solution for memory pressure.
- [ ] I use modern `-Xlog` and enforce sensible debug bounds/rotation.
- [ ] I do not rely on a single GC log to conclude a memory leak, OOME, or exact container RAM.
- [ ] I evaluate tuning results via multi-run benchmarks and change flags only with rationale.
- [ ] I clearly mark which figures are **experimental on JDK 24** and which examples are **hypothetical**.

## 19. Official Documentation Still Applicable

1. [OpenJDK JEP 307 — Parallel Full GC for G1](https://openjdk.org/jeps/307): enhancing G1's Full GC path with parallel processing since Java 10.
2. [Oracle Java SE 25 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html): example `Pause Full (System.gc())` log, meaning of `usedBefore->usedAfter(capacity)`, duration, GC phases, and Unified Logging.
3. [Oracle Java SE 25 — Garbage-First Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): G1 operation, Young/Mixed/Full, concurrent marking, humongous regions, and workers.
4. [Oracle Java SE 25 — Garbage-First GC Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): Full GC, evacuation failure, memory pressure, humongous allocations, `System.gc()`, `DisableExplicitGC`, `ExplicitGCInvokesConcurrent`, and diagnostic guidance.
5. [Oracle Java SE 25 — java launcher: Unified Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework): `-Xlog`, selectors, wildcards, levels, decorators, and file rotation.
6. [Oracle Java SE 25 — java launcher: GC logging flags](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#convert-gc-logging-flags-to-xlog): converting from legacy flags to `-Xlog` in modern HotSpot.
7. [Oracle Java SE 25 — java launcher: -XX:ParallelGCThreads](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): configuring worker counts for parallel GC work, distinguished from the `UseParallelGC` collector name.
8. [OpenJDK JEP 271 — Unified GC Logging](https://openjdk.org/jeps/271): foundation for the Unified-Logging-based GC logging system.

**Conclusion:** When analyzing **G1 Parallel Full GC** (Java 10+), start with a `Pause Full` line to record **cause, pause ms, and heap before→after(capacity)**. Then use **GC ID** to link `gc+task` to verify workers, `gc+phases` to locate costly phases, `gc+heap` to inspect regions and heap snapshots, and `gc+cpu` to understand CPU vs. elapsed time. Full GC remains **STW** despite multiple GC workers. A `Pause Full (System.gc())` log does not prove heap shortage, and `9M->3M(64M)` is neither an exact container RAM measurement nor proof of a memory leak. Conclusions should only be drawn after correlating the **GC event sequence**, workload, and real application metrics.
