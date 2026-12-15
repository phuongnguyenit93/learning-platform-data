# Role of Full GC in G1 Operations — Parallel Full GC since Java 10

## 1. Core Idea: Full GC Is the Fallback Path, Not G1's Main Rhythm

The **Garbage-First Garbage Collector (G1 GC)** attempts to reclaim memory in small increments of the Java heap while performing many live-object analysis steps in parallel or concurrently with the application. Most of the time, G1 reclaims memory through **young collections** and **mixed collections** — not through Full GCs that scan the entire heap.

When normal mechanisms **cannot free enough space in time**, or when there is an **explicit full-heap collection request**, G1 may perform a **Full GC**. This is a **stop-the-world (STW)** operation: the application's Java threads pause while the JVM processes live objects across the heap and performs **in-place compaction** to restore allocation space if possible.

Starting in **Java 10, JEP 307 — Parallel Full GC for G1** improves worst-case latency by parallelizing Full GC work across multiple GC workers. However:

- **Parallel**: multiple **GC threads** cooperate to process the same task.
- **Concurrent**: GC does work while **application threads continue running**.
- **G1's Parallel Full GC is still STW**, not a concurrent Full GC.

That is the most important distinction. G1 uses multiple workers to **shorten the time the application must stop when a Full GC is unavoidable**, rather than turning Full GC into a "pauseless" operation.

**Operational takeaway:** a healthy, stable G1 application ideally **rarely needs a Full GC due to allocation pressure**. Seeing Full GCs appear repeatedly is not proof that "GC is working better because it sweeps the whole heap," but a signal to inspect **allocation pressure, live data ratio, old/humongous memory, concurrent marking, and trigger causes**.

### Currency

This lesson belongs to the **Parallel G1 Full GC** topic in the Java 10 module, but uses explanations and tools that **still apply on Java 17/21/26 and modern HotSpot JDKs**:

- JEP 307 was introduced in **Java 10**; G1 parallel Full GC still exists.
- Oracle JDK 26 documentation still describes Full GC as **in-place stop-the-world full heap compaction** when G1 needs a fallback.
- Diagnostics use Unified Logging `-Xlog:gc*`, `-Xlog:gc+heap=info`, and `-Xlog:gc+phases=...`, rather than older deprecated/removed GC logging options.
- Specific JVM flag numbers and logs may vary by JDK/provider build; examples were tested on a HotSpot JDK 24 build and compiled with `--release 17`.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Draw G1's **Young-Only → concurrent marking → mixed collections → Young-Only** cycle and place **Full GC** accurately as the **fallback path**.
2. Explain the difference between **young**, **mixed**, **concurrent marking**, and **full heap compaction**.
3. Distinguish **parallel GC** from **concurrent GC**, especially for G1 Full GC.
4. State the relationship between Java 10's JEP 307 and `-XX:ParallelGCThreads`.
5. Read `Pause Full`, `G1 Compaction Pause`, `System.gc()`, and **evacuation failure** logs according to their actual causes.
6. Understand why lacking space to move objects during evacuation can lead to Full GC, even though a single evacuation failure does not necessarily trigger a Full GC immediately.
7. Understand the impact of **old-generation occupancy**, **incomplete concurrent marking**, **humongous objects**, and **fragmentation**.
8. Know that Full GC can reclaim memory but **does not guarantee** avoiding `OutOfMemoryError`.
9. Run a Java 17+ example to observe a Full GC **intentionally in a lab** using GC logging.
10. Separate application stdout from JVM logs and write tests that do not rely on fixed GC timings.
11. Formulate an evidence-based diagnosis/optimization sequence instead of adding JVM flags at random.
12. Avoid using `System.gc()` as a "speedup technique."
13. Understand the limits of `-XX:MaxGCPauseMillis` and why it is not a hard commitment for Full GC.
14. Determine when to examine heap sizing, allocation patterns, application data retention/leaks, or native/JNI pinning.

## 3. G1 Memory Region Architecture

G1 divides the **Java heap** into multiple **regions** (memory regions of equal size in a given configuration). At any given time, regions may serve roles such as:

- **Eden**: where new Java objects are normally allocated.
- **Survivor**: where objects that survive young collections are stored.
- **Old**: long-lived objects that have been promoted or allocated under special rules.
- **Humongous**: large objects allocated directly in the old generation, often spanning multiple contiguous regions.
- **Free**: unused regions available for allocation or as destinations during evacuation.

Unlike thinking of the heap as one contiguous young band and one contiguous old band, G1 uses a **collection of regions**; regions serving young/old roles can be scattered across the heap.

```text
G1 Java heap (logical illustration)
+-----+-----+-----+-----+-----+-----+-----+-----+
| Eden| Old | Free| Eden|  S  | Old | Free|  H  |
+-----+-----+-----+-----+-----+-----+-----+-----+
                 Equal-sized regions
S = Survivor, H = Humongous
```

This illustration does not describe a specific heap state of your running JVM; region distribution, size, and count are runtime data.

### Why Does the Region Structure Help Avoid Full GC?

G1 can select **a small set of regions** containing mostly garbage to collect in a single pause, instead of being forced to scan and compact every old-generation area. When live objects are found in the collection set, G1 normally **copies** them to suitable destination regions (evacuation), then reuses the source regions.

As long as G1 has enough **free destination regions**, this incremental mechanism handles allocation pressure with much shorter pauses than a scan/compaction of the **entire heap**.

However, requiring destination space for evacuation also creates a risk: **if there is no room left to copy live objects**, G1 may have to leave objects in place, recover in subsequent GCs, and in worst-case situations fall back to Full GC.

## 4. G1's Normal Cycle and the Position of Full GC

According to Oracle JDK 26 documentation, two major phases of the G1 cycle can be described:

**Phase A — Young-Only**

- G1 performs multiple **normal young collections**.
- Surviving objects are kept in survivor regions or promoted to old.
- When old occupancy reaches a modeled threshold (IHOP), G1 schedules a **Concurrent Start young collection** to initiate marking.
- While **concurrent marking** runs alongside the application, other normal young collections can still occur.
- The marking cycle finishes with **Remark** and **Cleanup** steps that involve STW pauses.

**Phase B — Space-Reclamation (mixed collections)**

- Based on marking results, G1 selects suitable old regions to reclaim.
- Each **mixed collection** collects young regions and **a subset of old regions**.
- G1 spreads old-generation work across multiple pauses based on predicted cost and the pause goal.
- When continuing to reclaim old regions is no longer worthwhile or is finished, G1 returns to Young-Only.

```text
                    [Application continues allocating]
                               |
                  +------------v------------+
                  | Young-Only: young GCs   |
                  | STW, incremental,       |
                  | evacuation              |
                  +------------+------------+
                               |
                   Old occupancy / IHOP
                               v
                   [Concurrent Start GC]
                               |
                  Concurrent marking runs
                  with app (interleaved with
                  young collections)
                               |
                         Remark/Cleanup
                               |
                               v
                  +------------------------+
                  | Mixed collections      |
                  | Young + some Old       |
                  | STW, incremental       |
                  +------------+-----------+
                               |
                         Return to Young-Only

      If not enough reclaimed / no progress possible,
      or an explicit full-heap request occurs:
                         |
                         v
               +---------------------+
               | FULL GC (fallback)  |
               | Whole-JVM STW       |
               | full heap compaction|
               | multiple GC workers |
               +---------------------+
```

This diagram is a conceptual model, **not a strict finite-state machine** covering every state and Full GC trigger. For example, `System.gc()` or an external tool can request a Full GC without old occupancy reaching any threshold.

**Key point:** Full GC is **not a mandatory periodic phase after every series of mixed collections**. An ideal G1 run can go through many Young-Only / mixed cycles without a single Full GC.

## 5. Distinguishing Young, Mixed, Concurrent Marking, and Full GC

| Activity | Primary Scope | Must Application Threads Stop? | Role |
| --- | --- | --- | --- |
| **Young GC / Normal Young** | Young regions | **Yes**, during the evacuation pause | Free dead young objects, promote survivors |
| **Concurrent marking** | Analyze live data in old/whole-heap context | **Mostly no**, though there are related STW points | Gather information to select old regions |
| **Remark/Cleanup** | Complete marking, clean up/finalize data | **Yes**, during the STW segments | Finalize live set, select objects/regions for mixed |
| **Mixed GC** | Young + a subset of old regions | **Yes**, incremental STW evacuation | Reclaim old incrementally, avoiding Full GC |
| **G1 Full GC** | **Entire Java heap** | **Yes, full STW** | Fallback in-place compaction or handling explicit requests |

The word **parallel** appears in many places in G1 documentation: young and mixed evacuations can use multiple workers, concurrent marking can also have multiple threads, and since Java 10 Full GC is parallelized.

Therefore, you cannot infer:

- "G1 is a concurrent collector" ⇒ "every phase is concurrent."
- "Full GC is parallel" ⇒ "application threads keep running."
- "Mixed GC includes old regions" ⇒ "mixed is Full GC."
- "A young GC pause is STW" ⇒ "young GC is always as long as Full GC."

G1 is a **mostly concurrent** collector, not **fully concurrent**; most space reclamation via evacuation still involves **STW pauses**.

## 6. Why Is Full GC the Fallback Path?

G1 prefers reclaiming **by sets of regions** because pause durations can be predicted and adjusted relatively well. Full GC handles a much larger scope: it must identify live objects, update references, and compact the heap, so it usually has **high worst-case latency**.

Under normal load and appropriate heap policy:

1. Young GC clears most short-lived objects.
2. Concurrent marking lets G1 see which old regions have high garbage ratios.
3. Mixed GC cleans suitable old regions across multiple pauses.
4. Free regions remain sufficient for application allocation and GC evacuation.

In a bad scenario:

1. The application allocates too fast and promotes many objects to old.
2. Old occupancy rises before concurrent marking/space reclamation can finish.
3. G1 runs out of free regions for copying live objects.
4. Evacuation may fail; if GC cannot free enough space to continue, the JVM falls back to **Full GC**.
5. Full GC tries to compact and free heap across the whole heap, but if the **live set is still too large**, the application can still receive an `OutOfMemoryError`.

There is no simple rule like "if old occupancy exceeds X%, Full GC triggers immediately": G1 uses heuristics based on marking, eviction, allocation, heap rate of change, and actual state.

### Full GC Is Not "Periodic Garbage Cleanup"

You should not run a service with a scheduled `System.gc()` every 5 minutes to "clean the heap." That can create unnecessary STW pauses, reduce throughput, and mask the root cause of holding objects too long.

Instead, treat out-of-space Full GCs as a **signal** to improve allocation, data retention, sizing, or configuration based on evidence.

## 7. JEP 307 and the Meaning of Java 10's "Parallel Full GC"

Before Java 10, G1's Full GC fallback path used a **single-threaded mark-sweep-compact** algorithm in the pre-JEP 307 implementation. When fallback occurred, using a single thread created a risk of prolonged pauses.

**JEP 307 — Parallel Full GC for G1** (delivered in Java 10) changed this by parallelizing Full GC tasks to **reduce worst-case latency** when Full GC cannot be avoided.

Key points to understand accurately:

- **Purpose:** make the worst-case scenario less time-consuming, not turn Full GC into a routine collection choice.
- **Nature:** still **STW**; only multiple GC workers run simultaneously.
- **Worker count:** related to `-XX:ParallelGCThreads`, which also affects G1's other GC pauses.
- **No guarantee of linear speedup:** 4 workers do not guarantee a pause 1/4 as long as 1 worker; there are synchronization costs, memory bandwidth limits, live data volume, and CPU conditions.
- **Does not turn G1 into the Parallel GC collector:** G1 with parallel Full GC **is still G1**, using regions, concurrent marking, and mixed collections as its main operations.
- **Does not create a new ability to reclaim live objects:** if objects are still reachable or true memory requirements exceed the heap, more workers will not turn them into garbage.

Lab configuration example:

```bash
java -XX:+UseG1GC -Xms64m -Xmx64m \
     -XX:ParallelGCThreads=2 \
     G1FullGcRoleDemo
```

The configured worker count may not equal the actual workers used in every pause: the JVM can adjust based on heap size, CPU, task, and heuristics. **Check runtime logs** to see the actual worker count.

## 8. "Parallel" vs. "Concurrent": Thread-Level Illustration

Suppose there are three application threads and two GC workers:

**Concurrent marking:**

```text
Time --->

App A:  [run] [run] [run] [run]
App B:  [run] [run] [run] [run]
App C:  [run] [run] [run] [run]
GC 1:         [mark] [mark]
GC 2:         [mark] [mark]

(With some small STW pauses / other synchronization points interleaved.)
```

**G1 Parallel Full GC:**

```text
Time --->

App A:  [run] |---- paused ----| [run]
App B:  [run] |---- paused ----| [run]
App C:  [run] |---- paused ----| [run]
GC 1:         |mark/compact/...|
GC 2:         |mark/compact/...|

=> GC workers run in parallel; the application is still STW during the pause.
```

Note: this is a simplified illustration and does not depict locks or internal scheduling structures. What to remember is that **multiple GC workers do not mean application concurrency**.

If a system has strict latency SLAs, the goal is usually to **avoid exhaustion-driven Full GCs**, not merely increase the worker count to make a Full GC faster.

## 9. Causes That Can Drive G1 to Full GC

### 9.1. Allocation Pressure Exceeding Reclamation Speed

The application creates objects very fast; many long-lived objects cause the old generation to grow rapidly. G1 may not finish marking and mixed collections in time to reclaim enough free regions.

Common examples:

- Unbounded caches.
- Accumulating request/stream queues.
- Batches creating many objects held in references too long.
- Loading entire datasets into RAM when streaming is possible.
- Sudden load spikes causing allocation/promotion rates higher than predicted.

Do not blame every Full GC on a "leak." A service with a **large but legitimate live set** may also need a larger heap or a different memory organization.

### 9.2. Evacuation Failure Due to Lack of Destination Space

G1 tries to copy live objects from the collection set to destination regions but **cannot find enough space**. Logs may report `Evacuation Failure: Allocation`. This is a very important signal when analyzing Full GCs caused by high old occupancy.

**An evacuation failure does not mean an immediate Full GC.** G1 can keep running, leave some objects in place, and prioritize suitable collection sets to clean in subsequent pauses. However, if not enough space is reclaimed, a **Full GC may be scheduled**.

### 9.3. Humongous Objects and Fragmentation

Objects that are very large relative to region size are allocated by G1 as **humongous regions**. A collection of large objects can exhaust the **contiguous regions** needed, even when other areas still have free space.

This can lead to:

- Increased old-generation pressure.
- Lower-than-expected reclamation from mixed collections.
- Earlier concurrent start/marking cycles.
- Full GC or `OutOfMemoryError` in extreme conditions.

According to Oracle JDK 26, Full GC can sometimes occur **before the total Java heap is truly exhausted** due to the need for contiguous regions and fragmentation related to humongous allocations.

### 9.4. Explicit GC Requests or Administrative Tools

`System.gc()` can trigger a Full GC (under default configurations matching HotSpot G1), even when the application is **not short on memory**. Some administrative tools can also request a full-heap collection.

Thus, a `Pause Full (System.gc())` log indicates an **explicit request source**, not default proof of memory pressure.

### 9.5. Other Provider/Configuration Conditions

Depending on the JDK and configured flags, a full collection may happen due to periodic GC or specific service operations. Do not conclude every `Pause Full` is an evacuation failure. **Read the reason in the log** and cross-check event sources/flags/runtime.

## 10. Evacuation Failure: An Important Intermediate Step

**Evacuation** is the process where G1 copies live objects in the collection set to destination regions and then reuses the source space. It occurs during Young/Mixed GC, which is normal G1 operation.

When some objects cannot be moved, modern runtimes may log:

```text
... Pause Young (Normal) (G1 Evacuation Pause)
    (Evacuation Failure: Allocation) ...
```

Recent Oracle documentation also lists the **`Pinned`** reason: an object is pinned in place for safe interaction with native code, such as JNI `GetPrimitiveArrayCritical`. A log may show `Allocation/Pinned` if both factors occur together.

**Meaning of the distinction:**

| Reason | Interpretation |
| --- | --- |
| `Allocation` | Not enough destination space to copy objects along the active GC path |
| `Pinned` | Some objects cannot move because they are pinned/locked in place for native access |
| `Allocation/Pinned` | Both conditions may occur simultaneously |

An evacuation failure **does not immediately equate** to Full GC: G1 can still continue and reclaim regions in later collections.

If GC cannot make progress toward freeing enough space, **Full GC** is the fallback path to compact the entire Java heap. In newer JDKs, log details and post-evacuation-failure recovery strategies may be more sophisticated; do not build rigid parsers around a historical error message that has changed.

### To-Space Exhausted ≠ "The Application Definitely Has a Leak"

An application can run out of destination regions because of:

- A live set too large for the heap.
- Sudden spikes in promotion and allocation.
- Insufficient reserve/headroom.
- Humongous allocation and fragmentation.
- Marking not completing in time.
- Temporary objects living longer than usual due to backlog.

To conclude a leak, additional evidence is needed: heap dumps, dominator trees, retained sizes, object counts over time, or application data analysis.

## 11. What Does Full GC Actually Do?

Oracle documentation describes G1 Full GC as **in-place stop-the-world full heap compaction**. Depending on the JDK, logs may break it into phases such as:

1. **Mark live objects**: find reachable objects.
2. **Prepare compaction**: prepare the layout for live objects.
3. **Adjust pointers**: update references to post-move locations.
4. **Compact heap**: compact live objects to reorganize space.
5. **Reset Metadata**: finalize metadata and memory management structures.

Example log on **HotSpot JDK 24**:

```text
GC(1) Pause Full (System.gc())
GC(1) Using 2 workers of 2 for full compaction
GC(1) Phase 1: Mark live objects
GC(1) Phase 2: Prepare compaction
GC(1) Phase 3: Adjust pointers
GC(1) Phase 4: Compact heap
GC(1) Phase 5: Reset Metadata
GC(1) Pause Full (System.gc()) 15M->1M(64M) 1.752ms
```

This is an excerpt **from one test run** with timestamps/tags omitted for readability. **Do not hardcode the GC ID, duration, before/after memory, individual phase names, or worker count as mandatory output across all JDKs.**

### Can Full GC Save the Application?

Possibly — if enough **reclaimable garbage** remains and post-compaction heap has room for the application to continue allocating.

Not guaranteed — if live data already occupies nearly the entire heap, or suitable allocation space still cannot be created. In that case, the application can still throw `OutOfMemoryError: Java heap space` or hit other resource errors.

**Do not confuse:** "Full GC scans the whole heap" does not mean it reclaims all objects. Objects **still reachable** under GC rules must be kept.

## 12. GC Logging: Identifying Full GC in Real Systems

Since Java 9, HotSpot uses **Unified Logging**. For Java 17+, you can start with:

```bash
java -XX:+UseG1GC -Xlog:gc* -jar app.jar
```

This command runs a JAR with a valid `Main-Class`; for an application specified by class name, use `-cp app.jar your.pkg.Main` instead of `-jar`.

**To save logs:**

```bash
java -XX:+UseG1GC \
     -Xlog:gc*=info:file=gc.log:uptime,level,tags \
     -jar app.jar
```

Important tags:

- `gc`: basic GC events (young, mixed, full).
- `gc,start`: pause start timestamp.
- `gc,phases`: internal phase timings when the level is appropriate.
- `gc,heap`: before/after occupancy, humongous regions.
- `gc,cpu`: `User`, `Sys`, `Real` — helps compare CPU vs. elapsed pause.
- `gc,task`: can show the number of GC workers used.

When analyzing Full GC, look for patterns:

```text
Pause Full (G1 Compaction Pause)
Pause Full (System.gc())
Using N workers of M for full compaction
```

These strings are **common examples**, not a guaranteed stable standard across all HotSpot/JDK versions. The reason matters greatly:

- `G1 Compaction Pause` → usually related to fallback due to lack of progress/space.
- `System.gc()` → an explicit GC call occurred.
- Other reasons → read surrounding events and JVM configuration.

### Do Not Conclude Full GC Just Because You See "Concurrent Mark"

`Concurrent Mark` is a **normal** part of G1, not a Full GC. Similarly, `Pause Young (Mixed)` is a **mixed collection**, not a whole-heap scan.

Look specifically for the `Pause Full` event name and analyze its **cause**; do not count every GC pause as a Full GC.

## 13. Complete Java 17+ Example: Triggering a Controlled Full GC in the Lab

Create the file **`G1FullGcRoleDemo.java`**:

```java
import java.util.ArrayList;

public final class G1FullGcRoleDemo {
    private static volatile long checksum;

    public static void main(String[] args) {
        var retained = new ArrayList<byte[]>();

        for (int i = 0; i < 400; i++) {
            byte[] block = new byte[64 * 1024];
            block[0] = (byte) i;
            checksum += block[0] & 0xff;

            if (i % 8 == 0) {
                retained.clear();
            }
            retained.add(block);
        }

        System.out.println("retained=" + retained.size());
        System.out.println("checksum=" + checksum);
        System.out.println("explicitGC=before");

        // Only for observing GC behavior in a dedicated lab, DO NOT use
        // as a startup or production latency optimization technique.
        System.gc();

        System.out.println("explicitGC=after");
    }
}
```

The program:

- Creates 400 small arrays (`64 KiB` each) to generate allocation activity.
- Every 8 iterations clears the list holding references, so after the final iteration `8` arrays remain in the list.
- Computes a checksum of the first byte of each array. This is **pure logic**, independent of the collector or GC schedule.
- Prints a marker before and after the `System.gc()` call.
- Uses `System.gc()` **only in the lab**, to deliberately produce an easily observable explicit GC request on the chosen configuration. **Do not add this call to "optimize" real applications.**

Compile with JDK 17+:

```bash
javac --release 17 -encoding UTF-8 G1FullGcRoleDemo.java
```

Run with a small heap (a HotSpot experiment, not a production configuration):

```bash
java -XX:+UseG1GC \
     -Xms64m -Xmx64m -XX:ParallelGCThreads=2 \
     -Xlog:gc*=info:file=g1.log:uptime,level,tags \
     G1FullGcRoleDemo
```

On PowerShell, write it on one line:

```powershell
java -XX:+UseG1GC -Xms64m -Xmx64m -XX:ParallelGCThreads=2 "-Xlog:gc*=info:file=g1.log:uptime,level,tags" G1FullGcRoleDemo
```

**Exact program stdout:**

```text
retained=8
checksum=42936
explicitGC=before
explicitGC=after
```

Because logs are redirected to `g1.log`, application stdout remains just four lines. No `sleep` is needed, and there is no need to push memory pressure near `OutOfMemoryError`.

**Inspect the separate log:**

```bash
grep -E 'Pause Full|full compaction|Phase [0-9]' g1.log
```

PowerShell:

```powershell
Select-String -Path .\g1.log -Pattern 'Pause Full|full compaction|Phase [0-9]'
```

On **HotSpot JDK 24** in the test environment, the above command recorded:

```text
Pause Full (System.gc())
Using 2 workers of 2 for full compaction
Phase 1: Mark live objects
Phase 2: Prepare compaction
Phase 3: Adjust pointers
Phase 4: Compact heap
Phase 5: Reset Metadata
```

**These results only illustrate the mechanism on the tested runtime**; they do not promise that other Java versions or configurations will produce identical lines.

### Why Does `System.gc()` Not Guarantee a Full GC in All Circumstances?

`System.gc()` sends a **request** to the runtime; there is no Java API contract forcing the JVM to execute a Full GC immediately. HotSpot has options and code paths such as:

- `-XX:+DisableExplicitGC`: ignores `System.gc()` requests.
- `-XX:+ExplicitGCInvokesConcurrent`: can route explicit GC requests to concurrent handling instead of a traditional Full GC.
- Runtimes/collectors other than G1 handle it differently.
- JVM configuration or current state can affect behavior.

Therefore, **tests must inspect the actual runtime logs**, rather than looking at `System.gc()` in source code and claiming a Full GC definitely happened.

## 14. Reading the Test Log Accurately

Suppose part of a log contains:

```text
GC(1) Pause Full (System.gc())
GC(1) Using 2 workers of 2 for full compaction
GC(1) Pause Full (System.gc()) 15M->1M(64M) 1.752ms
```

This can be interpreted as:

- `Pause Full`: the runtime performed a Full GC.
- `(System.gc())`: the pause reason is an **explicit request**, not evidence that the system ran out of memory.
- `Using 2 workers of 2 for full compaction`: the JVM used two GC workers for full compaction.
- `15M->1M(64M)`: reported heap before/after out of total heap in the example.
- `1.752ms`: duration of that pause **in one specific run**.

You must not infer:

- "Every Full GC only takes 1.752 ms."
- "G1 ran concurrently because there are two workers."
- "15 MB was all a leak because it was cleared after GC."
- "Optimizing by calling `System.gc()` repeatedly will make the service faster."
- "The `MaxGCPauseMillis` limit is always guaranteed."

### Why Does the Checksum Not Depend on GC?

The line `checksum=42936` is calculated by summing numeric values 0..255 and 0..143. It is an algorithmic result, not the number of live bytes after GC or the number of objects processed by the collector. Thus it is suitable for cross-checking stdout across test runs with different GC configurations.

## 15. Comparing with GC Logs When G1 Experiences Real Memory Pressure

The lab uses `System.gc()` because it is easy to reproduce and does not push the application to `OutOfMemoryError`. In production, to understand **fallback Full GC due to out-of-space**, read the events **preceding the Full GC**, for example:

```text
... Pause Young (...) (Evacuation Failure: Allocation) ...
... Pause Full (G1 Compaction Pause) ...
```

This is an **illustrative event sequence**, not a log obtained from the lab program or a mandatory rule.

Check:

1. Did young/mixed collections reclaim much memory?
2. Are old regions and humongous regions growing continuously?
3. Did concurrent marking start and finish in time before the heap became nearly full?
4. Is there any `Evacuation Failure`? Is the reason `Allocation` or `Pinned`?
5. Was there a corresponding unusual allocation/data-ingestion burst?
6. After Full GC, did heap usage drop **significantly** or only very little?
7. Are there signs of `OutOfMemoryError`, or did the system only temporarily lack headroom?

If the heap after Full GC stays close to `-Xmx`, the cause may be a **large live set, unwanted retention, or a heap too small for the workload**. If the heap drops sharply, the workload may be creating many temporary objects faster than G1 can reclaim them at its normal pace. Observe multiple occurrences rather than concluding from a single snapshot.

## 16. Humongous Allocation and the Risk of Full GC

An object large enough relative to the region size is considered **humongous** and is usually placed directly into old-generation regions. Humongous objects have different allocation requirements than small objects: they need a suitable contiguous sequence of regions and can make **fragmentation** a problem.

Business examples:

- Reading a large file into a single contiguous `byte[]`.
- Assembling a huge JSON payload into a single `String`.
- Accumulating a large batch of data in a single array.
- Creating a large buffer even when streaming is completely feasible.

**Do not assume increasing `-Xmx` will fix the root cause.** If the program creates giant arrays unnecessarily, first evaluate streaming, chunking, or another data architecture.

If you need to diagnose humongous occupancy:

```bash
java -XX:+UseG1GC -Xlog:gc+heap=info -jar app.jar
```

Look for lines about `Humongous regions: X->Y`. Region counts are only part of the evidence; region size, lifespan, total heap, and measurement timing all matter.

`-XX:G1HeapRegionSize` can alter the threshold/cost of humongous allocations, but **should not be tuned just because you see a few humongous regions**. According to Oracle, you must measure count, fragmentation, and application impact; configuring region size involves trade-offs with other collection phases.

## 17. Why Is Increasing GC Workers Not a Cure-All for Every Full GC?

The number of GC workers for parallel Full GC is related to `-XX:ParallelGCThreads`. When increased:

- Some Full GC phases may shorten if the workload and CPU permit.
- CPU and memory bandwidth can become bottlenecks.
- Coordinating workers has its own overhead.
- **Young/Mixed** GCs using this worker count are also affected, easily changing overall application latency and throughput.

Do not do this:

```bash
# Not a universal optimization rule:
java -XX:+UseG1GC -XX:ParallelGCThreads=64 -jar app.jar
```

`64` is unlikely to fit a container with only a few CPU cores. The runtime usually picks ergonomic defaults based on CPU count and heap size; container CPU limits and OS CPU scheduling also apply.

Start with **defaults**, record actual worker counts via `-Xlog:gc+task=info` or `-Xlog:gc*`, and only change when benchmarks show a positive impact.

**Important:** increasing workers may shorten the processing time of a single Full GC, **not fix an oversized live set, a memory leak, or continuous heap exhaustion**.

## 18. `MaxGCPauseMillis` Is a Soft Goal, Not a Hard Commitment

G1 provides `-XX:MaxGCPauseMillis=<N>` as a **goal** when adjusting the amount of work across many collection pauses. Example configuration:

```bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -jar app.jar
```

That does **not** mean every young, mixed, and especially Full GC must stay under 200 ms. G1 is not a real-time collector and can exceed the target in bad scenarios.

On a heap with a very large live set, a stop-the-world Full GC can take much longer; merely lowering `MaxGCPauseMillis` to 50 ms cannot make full heap compaction split itself into 50 ms pauses.

**Better strategy:**

- Optimize so you **do not have to fall back to exhaustion-driven Full GC**.
- Let G1 self-adjust the young generation size and collection set.
- Observe the p95/p99 distributions of latency and GC pauses.
- Consider increasing heap, reducing allocation/retention, or switching collectors per latency requirements once you have evidence.

Oracle's guide recommends **keeping G1 defaults** first, and avoiding locking the young generation size too rigidly (`-Xmn` or `NewSize/MaxNewSize` pairs) because doing so reduces G1's ability to tune itself toward the pause goal.

## 19. Reading `-Xmx`, `-Xms`, and Causes of OOME

`-Xmx` sets the maximum Java heap limit. `-Xms` is the initial heap size (and can equal `-Xmx` if a fixed heap size is desired by design).

Example:

```bash
java -XX:+UseG1GC -Xms2g -Xmx2g -jar app.jar
```

This is **only a syntax example** for a sufficiently resourced application; it does not recommend 2 GiB for every service.

If consecutive Full GCs fail to reclaim enough memory, the JVM may encounter `OutOfMemoryError: Java heap space`. Distinguish between:

- **Heap insufficient for legitimate live set:** may need more heap or reduced concurrent work/backlog.
- **Retention/leak:** must fix reference-holding logic, caches, queues, or resources.
- **Humongous fragmentation:** must evaluate object sizes and region layout.
- **Native memory, metaspace, direct buffers, or thread stacks:** do not automatically blame every RAM issue on the G1 heap; these errors have separate mechanisms.

Full GC **does not reduce all types of memory**; it primarily handles the Java heap and some related GC operations. It is not a universal method for solving OS RAM shortages or container memory limits.

### Why Can Full GC Occur Without Hitting the `-Xmx` Limit?

Because allocation fails under **specific region conditions** or fragmentation related to humongous objects. "Total heap still has a few MB free" does not guarantee finding the right **contiguous sequence of regions** or enough space to move live objects when needed.

## 20. Investigation Workflow When Full GC Occurs in Production

An evidence-based workflow:

1. **Identify runtime and collector:** JDK/HotSpot version, JVM flags, whether `-XX:+UseG1GC` is explicit or G1 is default.
2. **Enable/collect GC logs:** start with `-Xlog:gc*`, do not rely solely on heap charts.
3. **Count Full GCs and durations:** find `Pause Full`, record timestamps, reasons, before/after heap, and pause time.
4. **Distinguish explicit vs. exhaustion:** `System.gc()` / tool or `G1 Compaction Pause` after evacuation failure?
5. **Inspect GCs immediately before Full:** young/mixed, concurrent marking state, how much was recovered.
6. **Inspect old/humongous occupancy:** growing over time or spiking suddenly?
7. **Measure allocation and live data:** heap histogram, JFR allocation events, heap dump under security policies.
8. **Correlate with workload:** deploys, batch jobs, request bursts, cache warmup, queue backlog.
9. **Prioritize fixing application issues if present:** streaming, bounding queues/caches, avoiding unnecessary retention, reducing large objects.
10. **Consider sizing:** adjust `-Xmx`/headroom relative to container RAM and real live set, not too close to the memory limit.
11. **Only then tune G1:** examine adaptive IHOP, concurrent marking threads, heap reserve, region size if logs support the hypothesis.
12. **Run controlled experiments:** same workload, same JDK, enough iterations; measure p95/p99, throughput, GC CPU, and memory.
13. **Monitor post-deployment:** Full GC count, time-in-GC, old/humongous occupancy, and OOME status.

Do not work backwards by treating `ParallelGCThreads` as a "magic knob" and cranking it very high without checking the root cause and CPU impact.

### When to Use JFR, Heap Dump, or External Tools?

- **JFR (Java Flight Recorder):** analyze allocation patterns, GC events, pauses, and object statistics where supported.
- **Heap dump:** investigate retained objects/dominator tree when a leak is suspected; can consume memory/disk and contain sensitive data.
- **GC logs:** observe event sequences and pause durations with overhead usually suitable for operations if configured carefully.
- **Metrics/observability:** GC pause time, JVM memory pools, request latency, request rate, heap occupancy.

Never upload real heap dumps to public places; they can contain business data, tokens, or user data. Follow security policies and system access controls.

## 21. `System.gc()` and Options for Controlling Explicit GC

Some libraries or legacy software may call `System.gc()` to "clean memory." On G1, that request can cause unwanted Full GC pauses.

If the explicit GC caller cannot be removed immediately, Oracle notes options:

```bash
# Can ask G1 to handle explicit GC via a concurrent path:
-XX:+ExplicitGCInvokesConcurrent

# Can ask the JVM to ignore explicit GC calls:
-XX:+DisableExplicitGC
```

These are **JVM options**, not standalone commands; when used they must be placed in the `java` command and their impact on all code in the process must be understood.

**Caution:**

- Do not use these two flags just to hide Full GC logs before knowing who calls `System.gc()`.
- Effect and support depend on collector/JDK; verify on the real runtime.
- Disabling explicit GC may affect expectations of some libraries/native-resource-management; do not assume it is harmless in every application.
- External administrative tools can still request Full GC through other mechanisms; `DisableExplicitGC` is not an absolute block on all Full GC sources.
- A Full GC caused by real heap exhaustion **is not cured** just by disabling `System.gc()`.

The lab above intentionally **did not** enable these flags, so Full GC with reason `System.gc()` could be observed on the tested runtime.

## 22. Comparing G1 Full GC with Parallel GC and Another Concurrent Collector

| Attribute | Normal G1 | G1 During Full GC | Parallel GC | Modern ZGC |
| --- | --- | --- | --- | --- |
| Operational goal | Balance throughput/latency | Fallback when whole-heap processing is needed | Prioritize throughput | Very low latency |
| Reclamation scope | Subset of regions (young/mixed) | Entire Java heap | Generational/phased | Depends on collector mechanism |
| Concurrency with app | Concurrent marking + STW pauses | **STW** | STW collection | Most work concurrent |
| Can use multiple GC workers? | Yes | **Yes, since Java 10** | Yes | Yes |
| Relative pause time | Aims to be short, no hard guarantee | **Can be very long** | Depends on workload/heap | Aims for short pauses |
| Same as "Parallel GC" collector? | No | **No** | Itself | No |

This table describes **technical orientation**, not an absolute ranking among collectors or millisecond promises.

If the requirement is **no multi-second pauses**, compare collectors and real workloads against the SLA, rather than just adjusting G1's Full GC thread count.

## 23. Common Misconceptions and Actions

### Mistake A — "G1 only runs concurrently, so Full GC doesn't stop the application"

False. G1 is **mostly concurrent**, but young/mixed have STW pauses; Full GC is **whole-heap STW**.

**Fix:** always check pause logs and distinguish parallel from concurrent.

### Mistake B — "Java 10 Parallel Full GC is a new collector named ParallelGC"

False. JEP 307 **parallelizes G1's Full GC**, it does not replace the G1 collector with `-XX:+UseParallelGC`.

**Fix:** verify the active collector via JVM flags/runtime logs.

### Mistake C — "Mixed GC is Full GC"

False. Mixed GC collects **young + a subset of old regions**, not full heap compaction.

**Fix:** read the event name and collected regions rather than just reacting to the word "old."

### Mistake D — "After every concurrent mark there must be a Full GC"

False. Marking prepares **mixed collections**, not periodic full heap compaction.

**Fix:** treat Full GC as a fallback/explicit operation, do not put it in the normal cycle.

### Mistake E — "An evacuation failure means immediate Full GC"

Not necessarily. G1 can continue and clean up in subsequent GCs.

**Fix:** read the actual log sequence and see if the collector makes progress.

### Mistake F — "Having Full GC means there is a memory leak"

Insufficient evidence. Explicit GC, sudden allocation, humongous fragmentation, or a legitimate live set can also contribute.

**Fix:** use heap history, JFR, allocation data, and retained-object analysis.

### Mistake G — "Full GC always prevents `OutOfMemoryError`"

No. The live set may still be too large or suitable allocation space may not be found.

**Fix:** measure retained heap and fix the root cause; increase heap when appropriate.

### Mistake H — "Just increasing `ParallelGCThreads` makes Full GC stop being slow"

Not guaranteed. There is overhead, contention, CPU/container limits, and impact on young/mixed pauses.

**Fix:** measure in a production-like environment, keep defaults without evidence.

### Mistake I — "`MaxGCPauseMillis=100` means Full GC is under 100 ms"

False. That is G1's soft target, not a real-time SLA.

**Fix:** track pause distributions and aim to avoid exhaustion-driven Full GCs.

### Mistake J — "Calling `System.gc()` after every request makes the app healthier"

Unfounded. This can cause unnecessary STW Full GCs.

**Fix:** let the collector manage itself; call it only in intentional labs or thoroughly verified special cases.

### Mistake K — "`Pause Full (System.gc())` proves the heap is nearly exhausted"

False. It is an **explicit request reason**, not an indicator of memory pressure.

**Fix:** read the reason and before/after heap.

### Mistake L — "A few `gc+heap` lines prove a leak for sure"

No. A snapshot is point-in-time data; a leak requires evidence of retained objects growing unnecessarily over time.

**Fix:** combine logs, heap dumps, profiling, and workload data.

### Mistake M — "Using old GC flags from a Java 8 article is fine"

Some pre-Unified-Logging flags/logging options are deprecated or removed.

**Fix:** use `-Xlog:gc*` and documentation **for the exact JDK version deployed**.

### Mistake N — "Humongous objects are always copied like small objects during mixed GC"

No. G1 handles humongous objects differently, typically determining liveness and reclaiming them when dead; moving humongous objects only happens in special fallback situations according to current docs.

**Fix:** read the Humongous Objects section in the G1 documentation separately; inspect region size and fragmentation.

## 24. G1 Operational Checklist Without Outdated Assumptions

1. **Have you verified the JVM is actually using G1?**
2. **Is `-Xlog:gc*` enabled with reasonable rotation/retention?**
3. **Are Young/Mixed/Concurrent Mark/Full separated by reason?**
4. **Do you know the Full GC count and total pause time in the observation window?**
5. **Were there preceding `Evacuation Failure: Allocation` or `Pinned` events?**
6. **If Full GC occurred, was it due to `System.gc()` or an external tool?**
7. **Are old regions and humongous regions growing, stable, or shrinking?**
8. **Is concurrent marking completing in time for mixed collections to run?**
9. **Are backlogs, caches, or batches keeping objects alive too long?**
10. **Have you separated heap live set from native memory/OS memory?**
11. **Did you check whether post-Full-GC heap is near `-Xmx`?**
12. **Is it understood that `MaxGCPauseMillis` is a soft target?**
13. **Are you locking the young generation in a way that impairs G1's self-tuning?**
14. **Have you left `ParallelGCThreads` at default unless benchmarks prove a change is needed?**
15. **If changing `G1HeapRegionSize`, do you have humongous allocation data?**
16. **Is there enough CPU headroom for concurrent marking?**
17. **Does anyone think parallel Full GC means concurrent?** If so, correct it.
18. **Is `System.gc()` used only in lab environments instead of production?**
19. **Have you tested on the exact target JDK version/build and real CPU/container limits?**
20. **Are memory leaks and request latency checked alongside GC metrics?**
21. **Have you avoided enabling old removed/deprecated flags?**
22. **Have configuration changes and before/after benchmarks been recorded?**

## 25. Exercises and Answers

**Q1.** In the normal G1 cycle, is old-generation reclamation mainly done by Full GC or mixed collections?

**Q2.** After a series of young collections, when old occupancy increases, which step helps G1 identify old regions that should be reclaimed?

**Q3.** Is `Concurrent Mark` synonymous with `Full GC`?

**Q4.** Does G1 Full GC from Java 10 have both "parallel" and "concurrent" properties at the same time?

**Q5.** Why does `ParallelGCThreads=2` not mean two application threads keep running during Full GC?

**Q6.** If a log shows `Pause Full (System.gc())`, can you immediately conclude the heap is out of space?

**Q7.** What does `Evacuation Failure: Allocation` mean?

**Q8.** Does an evacuation failure definitely lead to Full GC in that same GC?

**Q9.** What does G1 Full GC do to handle heap fragmentation?

**Q10.** Why can a Full GC end with `OutOfMemoryError`?

**Q11.** Why can many humongous objects increase the risk of Full GC?

**Q12.** Why can increasing `-Xmx` help in some cases but not replace fixing a memory leak?

**Q13.** Does `-XX:MaxGCPauseMillis=200` force every Full GC under 200 ms?

**Q14.** How do you verify that Full GC actually used multiple GC workers?

**Q15.** Why should you not benchmark GC with a program calling `System.gc()` and treat it as a production workload?

**Q16.** According to the docs, is G1 Full GC a normal mechanism that must occur after every mixed phase?

**Q17.** If a GC log says `Pause Young (Mixed)`, can you call it a whole-heap scan?

**Q18.** What is the difference between `-Xlog:gc*` and `-Xlog:gc+heap=info`?

**Q19.** When the heap after Full GC stays near `-Xmx`, what should you investigate?

**Q20.** If a service truly needs ultra-short pauses and G1 has long Full GCs, what should you do before concluding "just add workers"?

**Answers:**

1. **Mixed collections** (along with concurrent marking to choose regions), not frequent Full GCs.
2. **Concurrent marking** prepares live-data information so G1 can select old regions.
3. No. Marking is a normal part of the G1 cycle.
4. **Parallel yes, concurrent Full GC no**; it is still STW.
5. Both workers are **GC workers**; application threads pause during the pause.
6. No. The reason shows an explicit GC call.
7. Not enough destination space to move objects during evacuation.
8. No. G1 can continue and clean up in later pauses; only bad scenarios fall back.
9. **In-place full heap compaction**, moving/reorganizing live objects where possible.
10. Because live objects may still occupy nearly the whole heap or there is not enough space to allocate after compaction.
11. They require suitable contiguous sequences of regions, which can increase fragmentation and old-generation cost.
12. A larger heap increases headroom; a leak still holds objects and can fill the heap again.
13. No; it is a soft goal, not a hard latency guarantee.
14. Look for worker logs, e.g., `Using 2 workers of 2 for full compaction`.
15. `System.gc()` is an artificial request and may be handled differently from production; it does not measure real pressure/throughput.
16. No. Full GC is a fallback/explicit operation, not a mandatory phase after mixed.
17. No. Mixed only collects young and **a subset of old regions**.
18. `gc*` gives broader GC events; `gc+heap` focuses on heap/region info at the chosen level.
19. Large live set, retention/leak, insufficient heap, or allocation patterns.
20. Read logs, reasons, workload, heap, JFR, and try sizing/code fixes; only then consider JVM tuning or a different collector per SLA.

## 26. Summary

- G1 is a **generational, incremental, parallel, and mostly concurrent** collector, not "everything is concurrent."
- The main cycle is **young collections → concurrent marking → mixed collections**; **Full GC** is a fallback when not enough space is reclaimed or due to certain explicit requests.
- G1 Full GC performs **stop-the-world full heap compaction**; **since Java 10, JEP 307 parallelizes it** to reduce worst-case latency.
- **Parallel ≠ concurrent**: multiple GC workers do not let Java application threads keep running during Full GC.
- **Evacuation failure** may report Allocation/Pinned; not every failure immediately creates a Full GC.
- High old occupancy, slow marking, lack of free regions, and humongous allocations can build pressure leading to Full GC.
- **`System.gc()`** can trigger Full GC even when the heap is not full; use it intentionally only in labs and do not treat it as a production optimization.
- Use **`-Xlog:gc*`**, analyze **Pause Full reason**, worker count, before/after heap, and prior GCs to identify the cause.
- **`MaxGCPauseMillis` does not guarantee short Full GCs**, and Full GC does not guarantee avoiding OOME. The goal is to reduce the need for fallback through proper memory design and sizing.
- Guidance still applies on modern Java; do not rely on legacy GC flags.

## 27. Official References

1. [Oracle Java SE 26 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html): region model, young/mixed, concurrent marking, evacuation failure, Full GC fallback, and humongous objects.
2. [Oracle Java SE 26 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html): Full GC, G1 Compaction Pause, evacuation failure, log-based tuning, explicit GC.
3. [OpenJDK JEP 307 — Parallel Full GC for G1](https://openjdk.org/jeps/307): Java 10 goal and solution for parallelizing G1 Full GC.
4. [Oracle Java SE 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): syntax for `-XX:+UseG1GC`, `-XX:ParallelGCThreads`, `-XX:MaxGCPauseMillis`, and `-Xlog`.
5. [Oracle Java SE 26 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-collector-implementation.html): Unified Logging examples and interpreting `gc+task`, `gc+cpu`.
6. [Oracle Java SE 26 — Troubleshooting Guide](https://docs.oracle.com/en/java/javase/26/troubleshoot/): incident analysis, GC logs, JFR, and heap diagnostics.
