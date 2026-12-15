# Situations Where G1 Must Resort to Full GC (Java 10+)

## 1. Concept and Goals

**Garbage-First Garbage Collector (G1 GC)** is a region-based garbage collector in the HotSpot JVM. G1 tries to reclaim memory incrementally, combining short pauses with work running concurrently with the application. Under normal conditions, G1 uses **young GC**, **concurrent marking**, and **mixed GC**, without frequently needing to collect and compact the whole heap.

However, when reclamation progress cannot keep up with allocation demand, G1 may have to use **Full GC** as a *fallback* option. This is a **stop-the-world (STW)** pass that processes and compacts the entire heap, typically causing higher latency than young/mixed collections.

**Java 10 — JEP 307: Parallel Full GC for G1** improves this fallback case by **executing Full GC work in parallel using multiple GC worker threads**. Parallel **does not mean concurrent**: application threads still stop during Full GC, and short pauses are not guaranteed.

This lesson belongs to the **Parallel G1 Full GC** group, focusing on the question: **In what situations must G1 resort to Full GC, how do you recognize them, and how do you handle them?**

After the lesson, you will be able to:
1. Distinguish **Full GC** from normal G1 pauses/cycles.
2. Explain **evacuation failure**, especially lack of destination space (*to-space*).
3. Understand why rapid **old generation** growth or **concurrent marking** not finishing in time can lead to fallback.
4. Explain **humongous object allocation**, contiguous region requirements, and fragmentation.
5. Distinguish Full GC caused by **allocation pressure** from Full GC caused by **`System.gc()`**/external tools.
6. Recognize `Pause Full` in modern JDK GC logs without confusing it with `Pause Young`.
7. Understand the parallel Full GC improvement from Java 10 and its limitations.
8. Build an investigation workflow based on heap occupancy, GC cause, region counts, allocation rate, and retained data.

**Version note:** G1 knowledge is presented for modern HotSpot/JDKs; standalone Java examples use **JDK 17+**. Log formats in JDK 17 and newer JDKs may differ; do not assume a single log string exists in every release.

## 2. Reviewing How G1 Collects Normally

The Java heap under G1 is divided into uniformly sized **regions**. Those regions can be used for:
- **Eden:** most new objects are allocated here.
- **Survivor:** young objects surviving a GC.
- **Old:** long-lived or promoted objects.
- **Humongous:** very large objects, usually allocated directly in old regions.
- **Free:** empty regions available for allocation or moving objects.

For young/mixed GC, G1 selects a **collection set**. Live objects in the selected regions are normally **copied to destination regions**, and the source regions can then be reused. This operation is called **evacuation**.

Simplified cycle:

~~~text
Application allocates objects
      │
      ▼
Young GC: cleans Eden/Survivor
      │
      ├─ Live objects → Survivor/Old
      └─ Source regions → Free
      │
      ▼
Old occupancy grows to marking start condition
      │
      ▼
Concurrent marking: identifies live objects in Old
      │
      ▼
Mixed GCs: reclaim selected old regions
      │
      ▼
Application continues allocating
~~~

G1 aims to reclaim memory incrementally, with a soft **pause-time goal**. If allocation or object evacuation can no longer be satisfied, the system may switch to the fallback path:

~~~text
Free regions shrink
      │
      ├─ Concurrent marking cannot create reclamation opportunities in time
      │
      ├─ Moving live objects lacks destination space
      │
      └─ Large objects need contiguous regions
      │
      ▼
G1 attempts to continue suitable GCs
      │
      ├─ Reclaims enough space → application continues
      │
      └─ Does not reclaim enough → Full GC (STW, compact)
                                      │
                                      ├─ Enough space → continues
                                      └─ Still short → possible OutOfMemoryError
~~~

The diagram only represents a **possible sequence of situations**; it is not a fixed state machine across all G1 versions.

## 3. Full GC Differs from Young GC, Mixed GC, and Remark

| Event | Main Work | Stops Application? | Is It Full GC? |
| --- | --- | --- | --- |
| `Pause Young (Normal)` | Collects a collection set of young regions | Yes, STW pause | **No** |
| `Pause Young (Concurrent Start)` | Young collection and starts a marking cycle | Yes during young pause | **No** |
| `Concurrent Mark Cycle` | Identifies live objects, mostly concurrent work | May have component pauses | **No** |
| `Pause Remark` | Completes marking and related work | Yes | **No** |
| `Pause Cleanup` | Completes cleanup/preparation work | Yes during its pause | **No** |
| `Pause Young (Mixed)` | Young + some old regions | Yes, STW pause | **No** |
| `Pause Full` | Whole-heap collection and compaction | **Yes, STW** | **Yes** |

**Do not confuse "STW" with "Full GC."** Young GC also has a stop-the-world pause. Conversely, **G1 Full GC, even when parallel internally, is still stop-the-world**.

The `-XX:MaxGCPauseMillis` option expresses a **soft goal**; it does not guarantee every GC, especially Full GC, finishes within the configured time.

## 4. Situation One: Evacuation Failure Due to Missing Destination Regions

This is the most important cause to investigate when seeing Full GC due to allocation pressure.

### Evacuation Needs Destination Space

During a young/mixed collection, G1 must move live objects from source regions to destination survivor or old regions. Suppose:
- The heap already has many old regions holding live objects.
- A Young GC has very many surviving objects that must be promoted.
- Few free regions remain.
- G1 cannot find enough space to copy some objects.

This is an **evacuation failure**. On different JDKs, the signal may be logged as:

~~~text
To-space exhausted
~~~

or on versions supporting detailed reasons:

~~~text
Evacuation Failure: Allocation
~~~

`Allocation` here reflects **insufficient destination space to move objects**.

### Failure Does Not Mean Immediate Full GC

You should not reason:

~~~text
To-space exhausted ⇒ mandatory Full GC on the very next pause
~~~

G1 can leave unmoved objects behind and schedule the affected regions in subsequent GC passes. **Only when collection cannot provide enough needed capacity** may G1 have to use Full GC as a last resort.

Proper reading:
1. **Warning:** see `To-space exhausted` or `Evacuation Failure`.
2. **Risk:** reclamation/evacuation did not achieve its goal.
3. **Full GC evidence:** a separate **`Pause Full` line** appears.
4. **Assess result:** check heap occupied after Full GC and subsequent GCs.

Evacuation failure can accompany high allocation rate, rising promotion, large old live set, or too small a heap. **Do not conclude a memory leak from a single failure.**

### Why Run Out of Destination Regions Even When Heap Is Not at 100%?

Because evacuation does not just need "a total count of free bytes." It needs enough usable destination regions **at the exact moment GC must copy objects**. Theoretical remaining free capacity does not necessarily translate into usable destination regions at the current GC pace.

Additionally, the application's allocation rate can rise faster than G1 can reclaim free regions.

## 5. Situation Two: Concurrent Marking and Mixed GC Cannot Keep Up

G1 uses **concurrent marking** to determine the live/dead status of objects in the old generation. Once sufficiently accurate information is available, **mixed collections** can pick old regions with lots of garbage to reclaim.

If **old occupancy grows too quickly**, the marking cycle may **start too late or finish too late**. Then mixed collections do not get the chance to reclaim enough memory while the application keeps allocating and promoting objects.

Common chain:

~~~text
Allocation/promotion rate increases
      │
      ▼
Old occupancy rises rapidly
      │
      ▼
Concurrent marking cannot finish in time
      │
      ▼
Mixed GC has not reclaimed enough Old
      │
      ▼
Free regions decrease
      │
      ▼
Evacuation/allocation pressure → Full GC may occur
~~~

Examples:
- A batch task creates very many live objects in a short period.
- A cache retains large entries and accelerates old-generation usage.
- A service receives many concurrent requests, creating long queues.
- The application has too many live objects to promote relative to the heap budget.

**IHOP** (*Initiating Heap Occupancy Percent*) relates to when G1 starts concurrent marking. Modern HotSpot usually uses adaptive heuristics based on prior activity. When workload changes abruptly, predictions may fall short.

### Investigate Before Changing Tuning Flags

Check:
- **Old occupancy** over time, not just a single sample.
- Allocation rate, promotion rate, and peak load.
- When concurrent mark started, how long it ran, and whether it finished before allocation pressure.
- Whether Mixed GCs occurred and how much they reclaimed.
- Whether `Evacuation Failure` and `Pause Full` appeared in the same period.

Remediation usually needs to look at the **application** first:
1. Reduce the number of long-lived objects or reference retention duration.
2. Check caches, queues, batch sizes, and stream data instead of holding everything on the heap.
3. Increase heap when the legitimate live set truly needs more memory and the system has RAM.
4. Once logs are available, consider appropriate flags like `-XX:G1ReservePercent`, `-XX:ConcGCThreads`, or IHOP parameters for your exact **JDK version**, rather than changing batches of flags by rigid recipe.

Oracle recommends **starting from G1 defaults**, tuning only a few parameters based on measured data.

## 6. Situation Three: Humongous Allocation and Heap Fragmentation

In G1, objects **equal to or larger than roughly half a heap region** are considered **humongous**.

Characteristics:
- Usually allocated directly in old-generation regions.
- Can occupy **multiple contiguous regions**.
- Not moved like small objects during normal GCs.
- The tail end of the last region of a humongous object may have leftover space that cannot be used like normal free regions.
- G1 can reclaim dead humongous objects during appropriate GC operations.

### Total Free Space Differs from Contiguous Free Space

Simple region layout example:

~~~text
[Free][Old][Free][Old][Free][Free][Old][Free]
~~~

There are **five Free regions** but **no three contiguous Free regions**. An object needing three contiguous regions may struggle to allocate even though total free regions appear larger than the request.

That is **fragmentation**. When contiguous regions are lacking:
- G1 may initiate marking or collection via its mechanisms.
- Ongoing humongous allocations add greater pressure.
- Full GC may be used to compact and find more contiguous space.
- If Full GC cannot create enough space, the application may encounter `OutOfMemoryError`.

### `G1 Humongous Allocation` Does Not Mean Full GC

A log line like:

~~~text
Pause Young (Concurrent Start) (G1 Humongous Allocation)
~~~

only indicates a **young pause associated with starting concurrent marking due to humongous allocation**. It is **not** a `Pause Full`.

When investigating, also look for:

~~~text
Humongous regions: 14->11
~~~

This is a log-format example: humongous region count before/after a GC, not the reader's real measurement. Check **heap region size** and large object types like `byte[]`, `char[]`, buffers, cache blobs, and serialized data.

**Remediation:** avoid creating unnecessarily huge objects, bound batches/caches, consider chunking/streaming data. `-XX:G1HeapRegionSize` can change the proportion of objects classified as humongous, but has trade-offs and requires measurement; it is not a universal "Full GC fix" flag.

## 7. Situation Four: Live Set Too Large or Memory Leak

Full GC cannot remove objects **still reachable** from GC roots.

When most of the heap contains live data:
- Young GC reclaims little.
- Mixed GC reclaims little if Old is mostly live objects.
- Full GC can compact yet creates little free space.
- The application quickly fills up again and may experience **consecutive Full GCs**.
- If allocation still fails, `OutOfMemoryError: Java heap space` or another resource error may occur depending on the situation.

Simulated example **of how to read occupancy**, not a log captured from a real JVM:

~~~text
GC(71) Pause Full (G1 Compaction Pause) 980M->945M(1024M)
GC(72) Pause Full (G1 Compaction Pause) 1001M->987M(1024M)
~~~

In the first event, heap drops **35 MiB**, in the next **14 MiB**, while after Full GC it remains nearly full. This signals **high live set/retention**, not automatic proof of a memory leak.

It could be:
- A legitimate application needing lots of RAM with an insufficient heap budget.
- An unbounded cache or backed-up queue.
- Batch data held entirely in memory.
- GC root reference paths holding objects unintentionally.

To distinguish, examine **heap dumps**, retained-size analysis, object histograms, object counts over time, and reference paths to GC roots.

**Do not just raise `-Xmx` to hide a real leak**. More heap can help a legitimately large live set, but only delays an unboundedly growing cache.

## 8. Situation Five: Full GC Due to Explicit Requests

Not every Full GC is caused by allocation failure.

### `System.gc()`

~~~java
System.gc();
~~~

This is a **request**, not a guarantee that the JVM will produce a Full GC in every runtime.

On HotSpot/G1, explicit GC may lead to a Full GC depending on configuration. Related JVM options:

~~~text
-XX:+ExplicitGCInvokesConcurrent
-XX:+DisableExplicitGC
~~~

- `ExplicitGCInvokesConcurrent`: makes `System.gc()` requests on G1 use an appropriate concurrent collection path instead of the usual full-heap STW default.
- `DisableExplicitGC`: ignores `System.gc()` requests from code; **does not stop the JVM from collecting when out of memory**.

These are **options to evaluate per runtime and application**, not two flags to enable by default. Some applications/libraries have specific reasons to request collection; identify the call site before changing them.

### Administrative Tools

An agent or external tool can request GC via VM-supported mechanisms. When logs show Full GC without signs of heap shortage, check the **GC cause** and administrative activity in that timeframe.

Do not run a forced GC command in production **just to test**: it can cause a STW pause and impact users.

### Periodic GC Under Special Configuration

Some HotSpot G1 builds support periodic GC with options like `-XX:G1PeriodicGCInterval`, with concurrent/full behavior depending on related flags. This does not mean every JDK always runs Full GC when idle. Check the **actual configuration** and docs for the JDK version in use.

### Cause Differentiation Table

| Group | Key Signals | Do Not Jump to Conclusion |
| --- | --- | --- |
| Allocation pressure | High Old occupancy, evacuation failure, heap nearly full | Definitely has a leak |
| Marking falling behind | Old spikes sharply, concurrent cycle cannot reclaim in time | Every concurrent marking is a problem |
| Humongous fragmentation | Many humongous regions, contiguous regions needed | Every humongous allocation triggers Full GC |
| Explicit request | GC cause `System.gc()` or external request | Heap is out of space |
| Config/periodic | Full GC aligns with configured periodic schedule | This is default on all JVMs |

## 9. Evacuation Failure on Newer JDKs: `Allocation` vs. `Pinned`

HotSpot/G1 has evolved its eviction/evacuation mechanisms and prints more detailed logs in newer JDKs. Some releases may display:

~~~text
Evacuation Failure: Allocation
Evacuation Failure: Pinned
Evacuation Failure: Allocation/Pinned
~~~

- **Allocation:** lack of destination regions to copy objects.
- **Pinned:** an object/region is held at its current location due to native/JNI interaction; GC cannot move it as usual.
- **Allocation/Pinned:** more than one factor may exist in the same pause.

**Pinning does not mean heap leak or memory exhaustion.** G1 improved region pinning capabilities in newer JDKs, related to **JEP 423**. If pinning prevented a region from being cleaned as expected, check subsequent GC results to see if it causes serious pressure.

Take a version-aware approach:
- JDK 17 typically emits `To-space exhausted`.
- Many newer JDKs use `Evacuation Failure` and may print detailed reasons.
- **Failure signs** do not replace confirming **`Pause Full`**.
- Do not write a parser looking for a single phrase and use it across all JDKs.

## 10. Java 10: G1 Full GC Was Parallelized, Yet Remains STW

**JEP 307 — Parallel Full GC for G1** was created to reduce G1's worst-case latency when forced to perform Full GC. Before this improvement, G1's Full GC path had limitations in using multiple threads. Since Java 10, phases related to Full GC are parallelized using GC worker threads.

Distinguish two commonly confused terms:

| Concept | Meaning |
| --- | --- |
| **Parallel GC work** | Multiple GC worker threads perform GC work together |
| **Concurrent GC work** | Part of GC work happens simultaneously with application threads |
| **Stop-the-world** | Application threads pause during a GC stage |

G1 Full GC can be **parallel** internally while remaining **stop-the-world**. Nor does it **automatically switch to the separate `ParallelGC` collector**.

### Threads and Pause Time

`-XX:ParallelGCThreads` can influence worker counts in parallel GC phases. Yet increasing thread count **does not guarantee faster Full GC**, because:
- Memory and cache bandwidth are limited.
- CPU quota/container limits may be low.
- Live set and fragmentation affect the amount of work.
- Too many threads can create overhead and CPU contention.
- This flag also affects other phases, not just Full GC.

**Lesson from Java 10:** Full GC can handle worst cases better, yet **you must prevent the causes pushing G1 into Full GC**, rather than treating parallelization as a complete solution.

## 11. How to Identify Full GC Using Unified Logging

On modern HotSpot JDKs, you can enable logging:

~~~bash
java -XX:+UseG1GC -Xlog:gc*=info:file=g1.log:time,uptime,level,tags -jar app.jar
~~~

This is an **illustrative** command: it requires an existing `app.jar`, log file write permission, and sufficient disk space. It is not a command that triggers Full GC by itself. In production, manage log rotation and pick appropriate logging levels to avoid I/O overhead.

To view distribution of region types:

~~~bash
java -XX:+UseG1GC -Xlog:gc*,gc+heap=info:file=g1.log:time,uptime,level,tags -jar app.jar
~~~

**Do not use legacy GC logging flags that were replaced by Unified Logging** on modern JDKs.

### Patterns to Look For

| String in Log | Interpretation |
| --- | --- |
| `Pause Full` | A **Full GC** event occurred |
| `G1 Compaction Pause` | Label for the Full GC compaction process in some JDKs |
| `To-space exhausted` | Lack of destination space during evacuation, common format in older JDKs |
| `Evacuation Failure: Allocation` | Evacuation lacked destination regions in newer JDKs |
| `Evacuation Failure: Pinned` | Evacuation affected by pinning |
| `G1 Humongous Allocation` | Event related to large-object allocation; **not synonymous with Full GC** |
| `Humongous regions: X->Y` | Humongous regions before/after GC |
| `System.gc()` | A GC cause/request that may appear |
| `Pause Young (Mixed)` | Mixed GC, **not Full GC** |
| `Pause Remark` | Pause belonging to marking, **not Full GC** |

### Full GC Syntax Varies Across Versions

Some JDKs report cause `Allocation Failure` in the Full GC line; others use the label `G1 Compaction Pause`. **Do not only search for `Allocation Failure` to count Full GCs.** The primary cue is `Pause Full` along with the GC ID and surrounding info.

A **structurally simulated** line, not an actual measurement:

~~~text
[12.345s][info][gc] GC(45) Pause Full (G1 Compaction Pause) 950M->700M(1024M) 450.0ms
~~~

Meaning:
- `GC(45)`: ID of the event, used to link related lines.
- `Pause Full`: proof of a Full GC.
- `950M->700M(1024M)`: heap occupied before, after, and capacity at the reported time.
- `450.0ms`: pause duration reported for the event.
- `12.345s`: uptime in the log decorator if configured.

From the sample numbers, the heap dropped by `250 MiB`. From a single line alone, you cannot state which object types were cleaned or the root origin of the Full GC. You must inspect **old/humongous regions, preceding events, concurrent cycles, and application data**.

### Worrying Signs

- `Pause Full` appears multiple times within a short period.
- Heap occupied after each Full GC stays close to `-Xmx`.
- Pause times climb high or cause request timeouts.
- Many `Evacuation Failure` events precede Full GC.
- Humongous region count rises with many large objects.
- Concurrent marking cannot finish in time before allocation pressure.

**A single Full GC with an explicit cause does not carry the same meaning as a chain of Full GCs due to memory shortage.**

## 12. Standalone Java 17+ Program: Reading Full GC Signals

You do not need to force an `OutOfMemoryError` just to learn. The following program classifies a set of **simulated log lines** that can run standalone and produce deterministic stdout. It illustrates why you must distinguish `Pause Full`, `To-space exhausted`, `G1 Humongous Allocation`, and `System.gc()`.

Create file **G1FullGcSignalsDemo.java**:

~~~java
import java.util.List;

public class G1FullGcSignalsDemo {

    static void analyze(List<String> lines) {
        int fullEvents = 0;
        int explicitFullEvents = 0;
        int evacuationWarnings = 0;
        int humongousSignals = 0;

        for (String line : lines) {
            boolean full = line.contains("Pause Full");

            if (full) {
                fullEvents++;
                if (line.contains("System.gc()")) {
                    explicitFullEvents++;
                }
            }

            if (line.contains("To-space exhausted")
                    || line.contains("Evacuation Failure: Allocation")) {
                evacuationWarnings++;
            }

            if (line.contains("G1 Humongous Allocation")) {
                humongousSignals++;
            }
        }

        System.out.println("full events = " + fullEvents);
        System.out.println("explicit full events = " + explicitFullEvents);
        System.out.println("other full events = "
                + (fullEvents - explicitFullEvents));
        System.out.println("evacuation warnings = "
                + evacuationWarnings);
        System.out.println("humongous signals = " + humongousSignals);
        System.out.println("warning forces immediate Full GC = false");
        System.out.println("humongous event itself is Full GC = false");
    }

    public static void main(String[] args) {
        List<String> trainingLog = List.of(
            "GC(11) Pause Young (Normal) (G1 Evacuation Pause)",
            "GC(12) Pause Young (Concurrent Start)"
                    + " (G1 Humongous Allocation)",
            "GC(13) To-space exhausted",
            "GC(13) Pause Young (Normal) (G1 Evacuation Pause)",
            "GC(14) Pause Full (G1 Compaction Pause)",
            "GC(15) Pause Full (System.gc())"
        );

        analyze(trainingLog);
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac --release 17 G1FullGcSignalsDemo.java
java G1FullGcSignalsDemo
~~~

**Exact stdout:**

~~~text
full events = 2
explicit full events = 1
other full events = 1
evacuation warnings = 1
humongous signals = 1
warning forces immediate Full GC = false
humongous event itself is Full GC = false
~~~

Explanation:
1. There are two `Pause Full` lines, so the Full counter equals 2.
2. One Full GC contains `System.gc()`, classified as explicit.
3. There is one `To-space exhausted` line, indicating only a warning.
4. There is one `G1 Humongous Allocation` line, which is a **young pause**, not a Full GC.
5. The two `false` result lines accurately express that **a warning does not prove an immediate Full GC**.

**Limitations:** The training lines are **simulated**, not GC logs measured on a machine. Reading via `String.contains` is for learning only; production tools must handle event IDs, timestamps, multiline logs, different JDK formats, heap/region stats, and actual causes. **Do not arbitrarily sum log lines and treat them as a reliable event count if a single event is printed across multiple lines.**

## 13. Should You Force the JVM to Trigger Full GC for Testing?

Usually **no**. Running a workload that retains large arrays in a tiny heap can increase GC activity, yet results depend on:
- `-Xmx`, actual heap, container quota, and JDK version;
- Object creation rate and surviving-object ratio;
- Region size and humongous threshold;
- CPU and G1 policies;
- Optimization changes across versions.

The experiment can even end in `OutOfMemoryError`, a killed container, or excessively long pauses.

If you have a standalone test application, you can enable logging under a test heap budget:

~~~bash
java -XX:+UseG1GC -Xmx256m -Xlog:gc* -jar test-app.jar
~~~

This command **does not generate Full GC on its own**; it selects G1, sets the test heap limit, and enables logging. Do not use `256m` as a production recommendation.

Specifically, **`System.gc()` is only a request** and JVM flags can control how it is handled; do not use calling it to claim you properly benchmarked the allocation-failure Full GC fallback path.

## 14. Investigation Workflow When Seeing `Pause Full`

### Step 1 — Confirm the Event and JVM

Confirm the process is using G1, JDK build/vendor info, heap settings, and Unified GC Logging. Do not infer from another process's logs.

### Step 2 — Read the GC Cause

Determine if there is:
- `Allocation Failure` or Full compaction description;
- Preceding `Evacuation Failure`;
- `G1 Humongous Allocation`;
- `System.gc()` or explicit request;
- Periodic GC configuration.

Do not use the label **`G1 Compaction Pause`** alone as root-cause analysis: it tells the **pause type**, not necessarily why fallback had to be used.

### Step 3 — Read Heap Occupied Before/After

A Full GC estimated to reclaim little memory while the post-Full heap remains nearly full signals a **high live set**. Inspect multiple cycles rather than concluding a leak from a single event.

### Step 4 — Inspect Old/Humongous

Inspect old regions, humongous regions, and large object types; check for **fragmentation** or high retention rates.

### Step 5 — Check Concurrent Marking Progress

Compare when marking started/finished against allocation rate. If it started late or load spiked suddenly, G1 may not have reclaimed in time.

### Step 6 — Find the Root Cause in the Application

Check unbounded caches, queue backlogs, batch sizes, object lifetimes, heap dumps, retained references, and profilers. GC tuning cannot reclaim objects still validly held by the application.

### Step 7 — Choose the Fix Matching the Cause

| Finding | Remediation Direction |
| --- | --- |
| Legitimately large live set, insufficient heap budget | Balance RAM/container and raise heap if feasible |
| Object retention/leak | Fix caches/queues/references, shorten lifetimes |
| Marking falling behind | Reduce promotion/allocations; evaluate reserve/IHOP via logs |
| Many humongous objects | Reduce large-block allocations, review region size and workload |
| Explicit `System.gc()` | Find caller, evaluate explicit GC policy |
| Native pinning | Investigate JNI pinning and related GC events |
| No `Pause Full` | Do not misdiagnose as Full GC |

### Step 8 — Re-measure

Use the same workload, same runtime, and same heap budget when comparing; report **Full GC count, p95/p99 pauses, throughput, and memory**. Change **one group of variables at a time** to know what brought the improvement.

## 15. Common Mistakes

**Mistake 1 — "G1 always does Full GC if heap exceeds 80%."**  
There is no such universal rule. Full GC depends on reclamation progress, allocation pressure, free regions, explicit requests, and many conditions.

**Mistake 2 — "Young GC has STW so it must be Full GC."**  
False: Young/mixed GCs have pauses but do not collect the whole heap.

**Mistake 3 — "Seeing `To-space exhausted` means immediate Full GC."**  
False: it is an evacuation failure warning; G1 can recover.

**Mistake 4 — "`G1 Humongous Allocation` proves Full GC."**  
False: it can be the cause of a `Pause Young (Concurrent Start)`.

**Mistake 5 — "Parallel Full GC from Java 10 means the application keeps running."**  
False: multiple GC workers work together, but the application is **STW**.

**Mistake 6 — "`MaxGCPauseMillis=200` guarantees Full GC under 200 ms."**  
False: G1's pause target is a soft goal; Full GC can take much longer.

**Mistake 7 — "Whenever you see Full GC, raise `ParallelGCThreads`."**  
False: thread count does not solve heap pressure/retention, and can add overhead.

**Mistake 8 — "Lots of heap occupied after Full GC definitely means a leak."**  
Insufficient: a legitimately large live set can cause the same symptom.

**Mistake 9 — "`System.gc()` always triggers a Full GC."**  
False: explicit requests depend on JVM/flags and do not guarantee a single GC type.

**Mistake 10 — "`Evacuation Failure: Pinned` means lacking destination memory."**  
False: native/JNI pinning is a separate cause.

**Mistake 11 — "A single log line is enough to conclude root cause."**  
False: inspect the event sequence, GC ID, heap/region states, and workload.

**Mistake 12 — "Increasing `-Xmx` is a sustainable solution for every Full GC."**  
False: a larger heap does not fix an unbounded cache or object-retention bug.

**Mistake 13 — "Full GC is always caused by allocation pressure."**  
False: explicit requests or periodic configuration can cause Full GC.

**Mistake 14 — "Changing several GC flags at once and comparing performance is enough."**  
False: you cannot isolate the cause; controlled measurement is needed.

## 16. Knowledge Self-Check

**Q1. Why is G1 Full GC called a fallback?**  
Because normal incremental/concurrent mechanisms sometimes cannot reclaim enough space to continue allocating.

**Q2. When does evacuation failure happen?**  
When G1 cannot move some objects that need moving, commonly due to **lack of destination space**, and on newer JDKs it can also involve **pinning**.

**Q3. Does evacuation failure necessarily trigger Full GC immediately?**  
No. G1 can handle it in subsequent collections; it must be confirmed via a `Pause Full` line.

**Q4. Why can slow concurrent marking lead to Full GC?**  
Old occupancy grows faster than analysis/reclamation speed, exhausting free regions before mixed collections clean enough.

**Q5. How do humongous objects relate to fragmentation?**  
They may need multiple contiguous regions, while scattered free regions prevent having a single contiguous span.

**Q6. Is the line `Pause Young (Concurrent Start) (G1 Humongous Allocation)` a Full GC?**  
No. It is a young pause tied to humongous allocation.

**Q7. Starting in which version was G1 Full GC parallelized?**  
Java 10, **JEP 307**.

**Q8. Is parallel Full GC still STW?**  
Yes. "Parallel" refers to GC workers; it does not mean application threads run concurrently.

**Q9. Does `-XX:MaxGCPauseMillis` put a hard limit on Full GC?**  
No. It is G1's soft goal.

**Q10. Does a Full GC caused by `System.gc()` prove the heap is short on memory?**  
No. Identify the explicit cause; do not infer allocation pressure.

**Q11. If the heap stays nearly full after each Full GC, what should you do?**  
Inspect the live set, retained references, caches, queues, heap dumps, and heap limits.

**Q12. Why shouldn't you use a single log string to count Full GCs across all JDKs?**  
GC log formatting and wording for evacuation failure/full compaction can change. Look accurately for `Pause Full`, GC ID, and context.

**Q13. Should you use `System.gc()` to reproduce out-of-memory Full GC issues?**  
No. Explicit GC may take a different path; use a representative workload and logging to investigate.

**Q14. If raising heap reduces Full GC, can you conclude the issue is permanently fixed?**  
Not necessarily. Evaluate leaks, caches, live set, and memory usage trends over time.

**Q15. Why is a Full GC in G1 worth investigating even after JEP 307 parallelized it?**  
Because Full GC is still STW, can cause long pauses, and usually reflects allocation pressure or out-of-band collection requests.

## 17. Summary

- **Normal G1** tries to clean the heap using young/mixed collections and concurrent marking, without needing frequent Full GCs.
- **Full GC may be needed** when evacuation lacks destination regions, old occupancy climbs rapidly, concurrent marking fails to reclaim in time, humongous fragmentation occurs, or the live set is too large.
- **Do not confuse signals with conclusions:** `To-space exhausted` and `Evacuation Failure` are warnings; `G1 Humongous Allocation` usually accompanies young GC. Only `Pause Full` confirms Full GC in logs.
- **Not all Full GCs stem from heap shortage:** `System.gc()`, administrative tools, or special configurations can be the cause.
- **Java 10 / JEP 307** lets G1 Full GC execute in parallel, yet it remains **stop-the-world** and is not guaranteed to stay under the pause target.
- When Full GC repeats and reclaims little memory, investigate **live set, caches, queues, heap dumps, and object retention**.
- Use **Unified Logging `-Xlog`**, tracking GC IDs, occupancy, old/humongous regions, concurrent cycles, and workload before adjusting JVM flags.
- **Tune only with evidence**, and re-measure under the same conditions after every change.

**Current official documentation:**
- [Oracle Java SE 25 — G1 Garbage Collector Tuning: Full GC and Humongous Object Fragmentation](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html).
- [Oracle Java SE 24 — G1 Garbage Collector: marking, evacuation failure, humongous objects](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-g1-garbage-collector1.html).
- [Oracle Java SE 17 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/17/gctuning/garbage-first-garbage-collector-tuning.html).
- [Oracle Java SE 25 — `java` launcher and G1 JVM options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
- [OpenJDK — JEP 307: Parallel Full GC for G1](https://openjdk.org/jeps/307).
- [OpenJDK — JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423).
