# Java 11+ Heap Profiling: GC Interaction and Limits of Memory Leak Inference

## 1. Questions to Answer Before Concluding "Memory Leak"

You enable Java Flight Recorder (JFR) and observe the application creating many objects, heap-used climbing, and GC running frequently. **Those phenomena do not automatically mean the application has a memory leak.**

To diagnose accurately, distinguish at least four questions:

1. **Allocation:** How many objects/bytes is the application creating per unit time, and in which classes/methods/threads?
2. **Reachability and retention:** Which objects **remain referenced** after a period of time and appropriate GC phases?
3. **GC:** What kind of garbage did the JVM collect, in which phase, how much heap did it free, and how long did it take? Are before/after GC measurements comparable?
4. **Leak:** Are there objects that **should no longer be needed per the business lifecycle** yet remain held by an unintended reference chain, causing retained memory to trend upward over time?

**An allocation hotspot is not necessarily a leak. An object surviving a GC is not necessarily a leak. Heap rising at a single point does not prove a leak.** The goal of heap profiling is to gather testable evidence, not turn a single chart into a verdict.

This lesson uses **Java 11+**, JFR (`jdk.jfr`), `jdk.jfr.consumer`, and `java.lang.management`. Examples compile with `javac --release 11` and use event types/APIs present in Java 11. Events added in newer JDKs are explicitly labeled by version to uphold the rule of using only still-applicable knowledge.

---

## 2. Model: Allocation → Reachability → GC → Retained Set

```text
             Application Code / JVM
                    |
                    v
            Object allocations
                    |
            +-------+-------+
            |               |
            v               v
       Temporary       Still referenced
   (no longer needed) (intended or unintended)
            |               |
            +-------+-------+
                    |
                    v
             GC cycle/phases
                    |
           +--------+--------+
           |                 |
           v                 v
    May reclaim         Object remains live
    unreachable         and continues to be held
    objects                      |
                                 v
                       Matches expected lifecycle?
                         /            \
                       Yes             No
                        |               |
                Valid retention   Leak candidate
```

### Allocation Does Not Equal Retention

An API might create 100 MB of objects/second and drop all references after 200 ms. The allocation rate is high, yet the **live set stays stable** if the collector keeps up and objects are not held too long.

Conversely, a cache adding just 200 KB/minute that never evicts entries can cause retained memory to grow over days. **Slow leaks often barely stand out in allocation samples.**

### GC Does Not "Sweep Clean Every Object"

Modern GC collectors have multiple algorithms and phases: young collections, concurrent marking, mixed/full collections, compaction, or work distributed across multiple threads. A GC event might examine only part of the heap or run concurrently with the application.

Therefore, **heap used after an arbitrary GC event is not automatically the exact live objects across the entire heap**. Only compare measurements when you know the GC type, phase, workload, JVM version, and measurement conditions.

### Working Definition of a Memory Leak in Java

A **Java heap memory leak** is unwanted retention: objects remain reachable from one or more GC roots (or a valid JVM liveness mechanism) even though the application no longer needs them in its business lifecycle.

Examples:

- Caches without eviction/TTL.
- Static collections accumulating per-request entries without bounds.
- Listeners/callbacks registered without being removed when closing a session.
- `ThreadLocal` retaining request data when threads are reused.
- Queue backlogs growing indefinitely because producers outpace consumers.
- Class loaders or task references held after redeploy.
- Session/user state retained after logout/expiration.

There is also **valid retention**, such as cache warm-up, data serving active sessions, or temporary processing queues. You must verify with the state owner and business SLAs before concluding accurately.

## 3. Commonly Confused Quantities: Used, Committed, Max, Allocation, and Live Set

| Quantity | Meaning | Does It Prove a Leak? |
| --- | --- | --- |
| **Allocated bytes / allocation rate** | Amount of new memory issued to objects over a time period | No; many objects are very short-lived |
| **Heap used** | Amount of Java heap the JVM reports as in use at a point in time | No, because GC may not have reclaimed yet or runs concurrently |
| **Heap committed** | Amount of memory the JVM has committed for the Java heap | No; the JVM can retain committed pages even after objects die |
| **Heap max** | Maximum Java heap limit provided by the VM, usually tied to `-Xmx` | Not retained size |
| **Post-GC used / live-set approximation** | Heap occupancy after an appropriate collection | A trend indicator, not proof by itself |
| **Retained size of an object** | Memory that would be freed if removing the object and descendants held solely by it | Depends on graph and dominators; requires heap analysis |
| **Native/RSS memory** | Process memory outside/including Java heap: direct buffers, metaspace, code cache, stacks, malloc, mappings... | Cannot be deduced from JFR heap events alone |

**Specifically:** `-Xmx256m` is the heap limit, **not** a cap forcing JVM RSS to stay at 256 MiB. If RSS rises while post-GC heap remains relatively flat, examine native memory, off-heap buffers, thread stacks, or metaspace rather than assuming a heap leak.

### `MemoryMXBean`

In Java:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage usage = ManagementFactory
        .getMemoryMXBean()
        .getHeapMemoryUsage();

System.out.println("used=" + usage.getUsed());
System.out.println("committed=" + usage.getCommitted());
System.out.println("max=" + usage.getMax());
```

This is a **code snippet inside a method**, not a standalone program. Values **vary by runtime and instant**, so there is no fixed stdout.

- `getUsed()` is a statistical snapshot; it does not distinguish "still needed" from "no longer needed but not yet collected."
- `getCommitted()` is memory committed to the heap, not bytes of live objects.
- `getMax()` can be `-1` if the JVM does not specify a limit.
- These numbers are not captured atomically with all JFR GC events at a single instant; pay attention to timestamps when correlating.

## 4. GC Events Related to Heap Profiling in Java 11 JFR

### 4.1. Common Events

| JFR Event Type | Relevant Attributes | Purpose |
| --- | --- | --- |
| `jdk.GarbageCollection` | GC ID, name/cause, duration/start time per schema | When GC happened and how long it ran |
| `jdk.GCHeapSummary` | `gcId`, `when`, `heapUsed`, `heapSpace` | Heap occupancy **Before GC / After GC** |
| `jdk.ObjectAllocationInNewTLAB` | `objectClass`, `allocationSize`, `tlabSize`, thread/stack | Allocations tied to TLAB refresh |
| `jdk.ObjectAllocationOutsideTLAB` | `objectClass`, `allocationSize`, thread/stack | Direct allocations outside TLAB |
| `jdk.ThreadAllocationStatistics` | Thread and allocated bytes stats | Analyzing per-thread allocation pressure |
| `jdk.OldObjectSample` | Long-lived object samples, age, retention/reference path when captured | Finding abnormal retention **candidates** |

Field names can vary by event/JDK and provider. When building a general analyzer, **inspect `RecordedEvent.getEventType()` and `getFields()`** before calling `getLong(...)` or `getClass(...)`.

`jdk.ObjectAllocationSample` is a useful event in modern JDKs using `weight` for weighted sampling. However, **this event was introduced in JDK 16**, not as a Java 11 baseline event. Do not write Java 11 guides that enable `jdk.ObjectAllocationSample` by default and expect data for certain.

### 4.2. `jdk.GarbageCollection` Only Records "A GC Occurred"

This event is useful for checking cadence and duration of GC runs. However, it does not prove:

- that every GC sweeps the entire heap clean;
- that all allocations before GC are dead;
- that each GC reclaims the same number of bytes;
- that longer GC pauses equal a leak (could be pressure, heap size, CPU, I/O, or GC configuration).

**Do not infer a leak from rising GC counts.** A high-throughput system with many short-lived objects can have frequent GCs while its live set stays steady.

### 4.3. `jdk.GCHeapSummary`: Before/After Must Match by GC ID

In the tested HotSpot runtime, the event has fields:

```text
startTime
gcId
when
heapSpace
heapUsed
```

Where:

- `gcId`: ID of the reported GC cycle/collection.
- `when`: phase label such as `Before GC` and `After GC`.
- `heapUsed`: Java heap bytes used as collected by the JVM event metadata.
- `heapSpace`: structure containing heap space info; not a `long` you can subtract directly.

A pair can be modeled as:

```text
jdk.GCHeapSummary(gcId=7, when="Before GC", heapUsed=80 MiB)
jdk.GCHeapSummary(gcId=7, when="After GC",  heapUsed=45 MiB)
                           |
                           v
          observed delta for GC ID 7 = -35 MiB
```

**The 80/45 MiB example is illustrative only, not output from a specific JVM.** Before/after data is comparable when matching `gcId` and schema; readings from different times or different GC cycles must not be subtracted as a pair.

- `heapUsedAfter < heapUsedBefore`: after the collection phase, reported occupancy dropped; does not tell you which request owned the freed objects.
- `heapUsedAfter >= heapUsedBefore`: insufficient to conclude a leak; concurrent collectors/events or mutator activity can yield unexpected before/after readings.
- An `After GC` from a **young collection** is not a normalized live-set measurement of the **old generation**.
- Different GC algorithms/versions have different footprint semantics; read GC configuration and event type metadata alongside the file.

## 5. TLAB: Why JFR Allocation Events Are Not a "Log of Every Allocation"

### 5.1. What Is a TLAB?

**Thread-Local Allocation Buffer (TLAB)** is a region in the heap used by a single thread to allocate many small objects efficiently, reducing allocation contention on shared memory.

```text
Thread A                    Thread B
  |                           |
  +-- TLAB A                  +-- TLAB B
       | alloc Object 1          | alloc Object X
       | alloc Object 2          | alloc Object Y
       | alloc Object 3          | ...
       |
       +-- when a new TLAB is needed
              v
      JFR ObjectAllocationInNewTLAB event (if enabled)
```

In Java 11, `jdk.ObjectAllocationInNewTLAB` inherently records **events tied to acquiring a new TLAB**, not an event for **every** object created inside that TLAB. Likewise, `ObjectAllocationOutsideTLAB` reflects allocations outside a TLAB per runtime-supported event mechanics; do not assume summing the two event types yields a **complete census** of object counts.

### 5.2. Reading Fields Properly

A typical TLAB event may contain:

- `objectClass`: class of the object triggering the allocation event.
- `allocationSize`: size of the reported allocation.
- `tlabSize`: size of the TLAB allocated in the event's context.
- `eventThread` and optional stack trace: associated thread/call site.

**`tlabSize` is not the size of a single object.** Summing `tlabSize` to estimate allocation pressure from TLAB refills is a statistical/heuristic technique requiring knowledge of the collector and event semantics; do not sum `allocationSize` from sparse events and claim you counted every allocation.

Furthermore, the JIT compiler can eliminate non-escaping allocations or alter object layout/inlining behavior. Heap profiling results must be interpreted under the actual JIT, JVM, and workload conditions—not as immutable constants across builds.

### 5.3. Do Not Confuse Allocated Type with Creation Site

An `ObjectAllocation...` event has `objectClass=byte[]`, yet its stack trace may traverse:

```text
com.example.ReportService.render()
java.util.ArrayList.add()
...
```

Object type answers **"what was created?"**. Allocation site answers **"which code path caused the allocation?"**. To reduce pressure, focus on **sufficiently detailed call sites** and frequency/weight, not just the top class.

### 5.4. `ThreadAllocationStatistics` Is Useful but Scoped

Per-thread allocation statistics help find **allocation sources**, not which objects remain held long-term. With worker pools, one thread can serve hundreds of requests, so a thread's allocations **do not map 1:1** to a user request or tenant. Correlation IDs/custom events are needed to tie data to business functions.

## 6. `jdk.ObjectAllocationSample` on JDK 16+ — Understanding the Version Difference

Oracle JDK 16 release notes introduced `jdk.ObjectAllocationSample` as a **low-overhead allocation sampling** event, enabled in the `default`/`profile` configurations of those JDK releases. It includes `weight` for analyzing **statistical allocation pressure**.

**This is current knowledge, yet does not exist in the Java 11 baseline.** If an analyzer must run on Java 11, use event types actually provided by JDK 11. If the runtime producing the JFR is a newer JDK, you can add a conditional branch:

```text
JFR produced by Java 11:
  ObjectAllocationInNewTLAB / ObjectAllocationOutsideTLAB
  ThreadAllocationStatistics / GCHeapSummary

JFR produced by JDK 16+ and suitably configured:
  ObjectAllocationSample (weight-aware)
  and GC/old-object events remain meaningful
```

**Sample `weight` is not `byte[]` retained size.** An object sampled at allocation may die in the very next GC cycle. Moreover, sample frequency/weight must be interpreted per the runtime's algorithm rather than treating `samples.count()` as total objects on the heap.

## 7. Old Object Sampling: A Stronger Retention Signal, Yet Still Not Final Proof

### 7.1. `jdk.OldObjectSample` Targets Long-Lived Objects

A `jdk.OldObjectSample` event typically contains related metadata:

- the object/class being sampled;
- `allocationTime`: when that object was recorded as allocated;
- `objectAge`: how long the object had lived at sample time;
- `lastKnownHeapUsage`: heap occupancy statistic associated with the observation;
- allocation stack trace when suitably configured;
- reference chain to a **GC root** when requested and capturable;
- associated event thread information per the event schema.

Example of a long-lived `HashMap$Node` and its reference chain:

```text
GC Root
   |
   v
static Application.ACTIVE_SESSIONS
   |
   v
HashMap
   |
   v
HashMap$Node
   |
   v
SessionContext
   |
   v
byte[] / payload
```

If business rules require removing sessions upon expiration yet the map never removes them, this is an **explainable leak candidate**. However, if the map holds still-valid sessions, that retention is expected.

**Path to root answers "why does the JVM keep the object reachable?"**, not directly "does the business still need that object?". The second answer lies in the business lifecycle, TTL/eviction policies, and runtime observation.

### 7.2. Absence of Samples Does Not Disprove a Leak

Old object sampling does not guarantee catching every object; a slow leak or small objects are less likely to appear in a sample window. Nor does a single sample prove the overall retained size of all objects of that class.

Possible outcomes include:

- Object is created rarely → no sample.
- Sampled object lives long due to a legitimate cache.
- Root path was not captured because the option was disabled or runtime lacked support.
- Recording was dumped before the relevant point in time.
- The class appeared in samples, yet a different allocation site is the actual leak.

A careful standard is to **seek multiple independent lines of evidence**: retained set after comparable collections growing continuously, incorrect entry counts/lifetimes, a root path leading to an unintended owner, and a test verifying a logic fix flattens the trend.

### 7.3. Capturing `path-to-gc-roots` Has Cost

On supported HotSpot/JDKs, you can use the diagnostic command:

```bash
jcmd <PID> JFR.dump filename=possible-leak.jfr path-to-gc-roots=true
```

**Replace `<PID>` with a process ID you are authorized to inspect.** This is a process administration example, not a command to execute inside an offline Java demo.

Per JFR documentation, collecting **paths to GC roots** can be expensive, incurring significant pauses/overhead, and is **typically disabled by default**. Activate it selectively when a leak is suspected, on an authorized process, at an appropriate time; do not leave it enabled continuously across all services.

Depending on the JDK and configuration, you must enable `jdk.OldObjectSample` or use `profile` settings to obtain samples and allocation stacks. Do not confuse `jdk.OldObjectSample` with a full heap dump analysis.

**API difference:** `Recording.dump(Path)` in Java 11 **has no `path-to-gc-roots` parameter**. To dump GC-root paths, use official runtime-supported tools/settings such as `jcmd JFR.dump`; do not invent a `recording.dump(path, true)` method.

## 8. GC Roots and Retained Graph: Techniques to Identify Root Causes

GC roots can include references from thread stacks, static fields, JNI references, and other runtime roots. An object still reachable from GC roots will typically be retained according to the rules of the collector and reference type.

### 8.1. One Root Path Is Not the Entire Object Graph

`jdk.OldObjectSample` provides only one or a few sampled paths/chains depending on sampling and the runtime. It does not exhaustively list **every** object referencing a candidate. Therefore, when you need more exact **retained size, dominator trees, and incoming references**, consider a heap dump plus a graph-capable analyzer (such as Eclipse Memory Analyzer) in a suitably secured environment.

### 8.2. Shallow Size vs Retained Size

Suppose a `HashMap` takes only a few bytes in shallow footprint yet holds hundreds of thousands of entries and arrays. Total memory kept alive indirectly can vastly exceed the `HashMap` object itself.

- **Shallow size:** size of the object itself, excluding transitively reachable descendants.
- **Retained size:** estimated memory that would be freed if removing the object from the graph (per dominator/reference model).
- **Allocation size:** size at an allocation event.
- **Object count:** instance count in a set/snapshot; does not tell you total bytes or whether business logic still needs them.

To uncover root causes, viewing only **top shallow sizes** is usually far less informative than meaningful retained paths.

### 8.3. Reference Semantics Must Be Understood

Not every reference is a strong reference:

- `WeakReference`: does not keep the referent alive by itself.
- `SoftReference`: the collector has a pressure-based reclamation policy and does not guarantee immediate release.
- `PhantomReference`: a notification/cleanup mechanism, not used to keep objects alive like a strong reference.
- Cleaner/finalization/reachability subtleties can delay cleanup; do not use a single GC point to declare a leak.
- Direct/off-heap buffers have a Java wrapper object on the heap and native memory outside the heap; evaluate the true source of memory growth.

**Do not use `System.gc()` as proof that all unreachable objects have been freed.** It is a request/hint to the JVM; its effect depends on options, collector, and runtime state.

## 9. Post-GC Heap Trends: When Is It Suspicious, When Is It Not?

### 9.1. Common Shapes

```text
A. High allocation, stable live set

heap used:
          /|   /|   /|   /|
         / |  / |  / |  / |
        /  |_/  |_/  |_/  |_
           ^    ^    ^
          GC   GC   GC
post-GC baseline is fairly stable

B. Growing retention, needs investigation

heap used:
             /|        /|
           /  |      /  |
         /    |    /    |
       /      |  /      |
     _/       |_/       |_
post-GC baseline climbs across comparable collections

C. Cache warm-up then plateau

heap used:
        /|\ /|\ /|\ /|
       / | / | / | / |
      /  |/  |/  |/  |
baseline rises during warm-up, then plateaus
```

These ASCII charts are **conceptual illustrations**, not measured data from a specific JVM.

### 9.2. Check Multiple Cycles Under Equivalent Conditions

To establish strong evidence of abnormal retention:

1. Run long enough for the workload to repeat.
2. Record request rate, concurrent sessions, cache entries, active jobs, queue depth, or relevant business metrics.
3. Sample **comparable** post-GC points: same collector/version, appropriate matching collection types, and similar load/session counts where possible.
4. Compute trends across many points, not just before/after a single GC.
5. Check warm-up and cache max/TTL settings.
6. Identify object classes/roots whose retention grows concurrently.
7. Modify a single reference-holding mechanism and rerun the same workload to verify the trend disappears.

**Even a multi-cycle upward trend is an investigation signal, not standalone proof.** Some systems intentionally populate indexes/caches up to a configured cap. You must know the expected lifecycle.

### 9.3. Do Not Treat Rising GC Count as Having Only One Cause

GC count/CPU time can increase due to:

- higher allocation rate;
- small heap size relative to high throughput;
- many temporary objects;
- promotion pressure/fragmentation;
- container memory limits;
- collector/concurrency/safepoint behavior;
- unwanted retention.

A leak can make GC run more frequently because less free heap remains for new allocations, yet that is only **one of several explanations**.

## 10. Recommended Investigation Sequence: From Symptom to Root Cause

### Step 1 — Identify Where the Problem Is Measured

- Is process RSS rising or Java heap-used rising?
- Heap memory pools, metaspace, or native/off-heap?
- Is there `OutOfMemoryError: Java heap space`, `Direct buffer memory`, or simply RSS nearing the container limit?
- When do latency, CPU, GC pauses, allocation rate, or request backlogs fluctuate?

If post-GC heap is stable while RSS grows, pivot to native memory and thread stack/direct buffer profiling. Do not use `jdk.GCHeapSummary` alone to conclude a native memory leak.

### Step 2 — Start JFR with Appropriate Overhead

Use the `default` JFR profile for routine monitoring or `profile` during evaluated windows. Enable only necessary allocation/stack event types and bound recording duration/size.

JFR provides event snapshots to aid investigation, but it is **not an exactly-once audit log**. Sampling, buffering, retention, and JIT can leave some allocations unobserved.

### Step 3 — Compare Heap and GC Events

Group `jdk.GCHeapSummary` by `gcId` and `when`, reading before/after GC phases. Also inspect `jdk.GarbageCollection` for GC duration/type/cause, and align the timeline with throughput, heap size, and warm-up.

Do not compare an `After GC` from a young collection with one after a full collection and call the difference a leak rate.

### Step 4 — Locate Allocation Hotspots

Depending on the JDK:

- Java 11: use `jdk.ObjectAllocationInNewTLAB`/`OutsideTLAB` and `ThreadAllocationStatistics`.
- JDK 16+: you may use `jdk.ObjectAllocationSample` if supported by runtime/config.
- Inspect class, method, and thread; explicitly note event semantics, sampling, and weights.

### Step 5 — Find Retention Candidates

If the post-GC baseline rises, prioritize `OldObjectSample`/root paths when feasible and inspect object age and graph ownership. When full analysis is needed, take a controlled heap dump. An object living long because it belongs to a TTL cache may be valid, whereas an unremoved listener after session close is a prime candidate for investigation.

### Step 6 — Verify via Repeated Experiments

Formulate a concrete hypothesis:

```text
"The pendingTasks queue holds references to completed futures
 after workers finish processing."

Evidence to verify:
- queue depth over time
- number of finished futures actually retained
- path from GC root to the collection and futures
- growth across comparable GC cycles
- A/B workload or cleanup/eviction fix
```

After the fix, the same workload must show **a more stable retained set/counters** without regressing correctness or latency. Only then do you have a defensible engineering conclusion.

## 11. Complete Java 11 Example: Capturing JFR + GC + Allocation + Heap Checkpoints

The following program creates an offline recording and **explicitly emits four custom JFR events** representing workload checkpoints. It also enables `jdk.GarbageCollection`, `jdk.GCHeapSummary`, and both Java 11 TLAB events.

**Practice goals:**

- Recognize that `MemoryMXBean.getHeapMemoryUsage().getUsed()` is a snapshot, not live-set proof.
- See JFR record `baseline`, `temporary`, `retained`, and `afterGcRequest` phases.
- Distinguish temporary allocations from **64 byte arrays** retained via a strong list.
- Understand `System.gc()` is only a **hint**, not an absolute GC command.
- Read the `.jfr` file, count the custom events accurately, and observe JVM event counts.
- Do not conclude a leak from this test alone: the `held` list intentionally retains arrays until the end to illustrate intentional retention for the demo.

**Save file:** `HeapGcEvidenceDemo.java`.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class HeapGcEvidenceDemo {
    @Name("demo.HeapCheckpoint")
    @Label("Heap Checkpoint")
    public static class HeapCheckpoint extends Event {
        public String phase;
        public long heapUsedBytes;
        public long collectorCount;
        public int retainedArrays;
    }

    private static long collectionCount() {
        long total = 0;
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = gc.getCollectionCount();
            if (count >= 0) {
                total += count;
            }
        }
        return total;
    }

    private static void checkpoint(String phase, int retained) {
        HeapCheckpoint e = new HeapCheckpoint();
        e.phase = phase;
        e.heapUsedBytes =
                ManagementFactory.getMemoryMXBean()
                        .getHeapMemoryUsage()
                        .getUsed();
        e.collectorCount = collectionCount();
        e.retainedArrays = retained;

        if (e.isEnabled()) {
            e.commit();
        }
    }

    public static void main(String[] args) throws Exception {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("jfrAvailable=false");
            return;
        }

        Path file =
                Files.createTempFile("jfr-heap-gc-", ".jfr");

        List<byte[]> held = new ArrayList<>();
        long checksum = 0;

        try {
            try (Recording r = new Recording(
                    Configuration.getConfiguration("default"))) {

                r.setToDisk(true);
                r.setMaxAge(Duration.ofMinutes(3));
                r.setMaxSize(32L * 1024 * 1024);

                r.enable(HeapCheckpoint.class)
                        .withoutThreshold()
                        .withoutStackTrace();

                r.enable("jdk.GarbageCollection");
                r.enable("jdk.GCHeapSummary");
                r.enable("jdk.ObjectAllocationInNewTLAB");
                r.enable("jdk.ObjectAllocationOutsideTLAB");

                r.start();

                checkpoint("baseline", held.size());

                // Temporary allocations: no references kept after the loop.
                for (int i = 0; i < 8000; i++) {
                    byte[] temporary = new byte[4096];
                    temporary[0] = (byte) i;
                    checksum += temporary[0];
                }

                checkpoint("temporary", held.size());

                // Actively hold references to observe retention.
                for (int i = 0; i < 64; i++) {
                    byte[] bytes = new byte[64 * 1024];
                    bytes[0] = (byte) i;
                    held.add(bytes);
                }

                checkpoint("retained", held.size());

                System.gc(); // Only a GC request/hint.
                Thread.sleep(250L);

                checkpoint("afterGcRequest", held.size());

                r.stop();
                r.dump(file);
            }

            List<RecordedEvent> events =
                    RecordingFile.readAllEvents(file);

            List<RecordedEvent> own = events.stream()
                    .filter(e -> "demo.HeapCheckpoint".equals(
                            e.getEventType().getName()))
                    .collect(Collectors.toList());

            System.out.println(
                    "checkpointCount=" + own.size());

            System.out.println("phases=" +
                    own.stream()
                            .map(e -> e.getString("phase"))
                            .collect(Collectors.joining(",")));

            System.out.println(
                    "retainedCount=" + held.size());

            System.out.println("retainedArrayBytes=" +
                    (long) held.size() * 64 * 1024);

            System.out.println("hasHeapMeasurements=" +
                    own.stream().allMatch(e ->
                            e.getLong("heapUsedBytes") >= 0));

            System.out.println("gcCountNonDecreasing=" +
                    (own.get(3).getLong("collectorCount") >=
                     own.get(0).getLong("collectorCount")));

            long gcEvents = events.stream()
                    .filter(e -> "jdk.GarbageCollection".equals(
                            e.getEventType().getName()))
                    .count();

            long heapSummaries = events.stream()
                    .filter(e -> "jdk.GCHeapSummary".equals(
                            e.getEventType().getName()))
                    .count();

            long inTlab = events.stream()
                    .filter(e -> "jdk.ObjectAllocationInNewTLAB".equals(
                            e.getEventType().getName()))
                    .count();

            long outsideTlab = events.stream()
                    .filter(e -> "jdk.ObjectAllocationOutsideTLAB".equals(
                            e.getEventType().getName()))
                    .count();

            System.out.println("gcEvents=" + gcEvents);
            System.out.println(
                    "heapSummaryEvents=" + heapSummaries);
            System.out.println("inNewTlabEvents=" + inTlab);
            System.out.println("outsideTlabEvents=" + outsideTlab);
            System.out.println("jfrFileNonempty=" +
                    (Files.size(file) > 0));
            System.out.println("checksum=" + checksum);

        } finally {
            held.clear();
            Files.deleteIfExists(file);
        }
    }
}
```

### Run Command

```bash
javac --release 11 --add-modules jdk.jfr HeapGcEvidenceDemo.java
java --add-modules jdk.jfr -Xms64m -Xmx128m HeapGcEvidenceDemo
```

`-Xms/-Xmx` are simply heap limits suited to the fixture, not configuration advice for every application. Run in dev/test; **do not enable detailed allocation profiling in production without evaluating overhead**.

### Verified Stdout from One Test Run

```text
checkpointCount=4
phases=baseline,temporary,retained,afterGcRequest
retainedCount=64
retainedArrayBytes=4194304
hasHeapMeasurements=true
gcCountNonDecreasing=true
gcEvents=2
heapSummaryEvents=4
inNewTlabEvents=95
outsideTlabEvents=61
jfrFileNonempty=true
checksum=-1952
```

**Important: GC/TLAB output is not fixed.** The lines `gcEvents`, `heapSummaryEvents`, `inNewTlabEvents`, and `outsideTlabEvents` are **one specific observed outcome**, and can vary by collector, OS, JDK vendor, JIT, timing, TLAB sizes, concurrent GC, or flags. `System.gc()` may even be ignored. Do not write test assertions forcing them to equal `2,4,95,61`.

More deterministic lines in the fixture are phase names, `retainedCount=64`, `retainedArrayBytes=4194304`, and `checksum=-1952`; however, **JFR capturing enough events** still depends on availability, settings, and buffers. If an event type is unavailable, some counters may be 0.

### Interpreting the Number 4,194,304 Bytes

`64 × 64 × 1024 = 4,194,304` bytes is the **sum of payload lengths** of the 64 `byte[]` arrays held by the list. This is **not the exact total retained heap size** because object headers, alignment, the `ArrayList` backing array, metadata, and auxiliary objects are not counted.

- `temporary`: the loop creates arrays without holding references; the JVM can reclaim them and the JIT may optimize allocations.
- `retained`: the `held` list retains 64 arrays. They are intentionally reachable per the program.
- `afterGcRequest`: after `System.gc()` and sleeping 250 ms, arrays in `held` remain reachable. GC cannot be expected to reclaim them while strong references exist.
- `held.clear()` in `finally` drops the list's references, yet **does not promise `heapUsed` drops immediately**; it only makes them eligible for collection when no other references remain.

**This program demonstrates intentional retention, not a memory leak bug.** If a business rule required clearing the list at the end of a request and production forgot to do so, that same reference-holding pattern would become a leak.

## 12. Java 11 Example: Pairing `GCHeapSummary` by `gcId` and `when`

To avoid mismatching before/after readings across different GCs, use a small analyzer that records a JFR file and pairs matching GC IDs. **Save:** `GcBeforeAfterDemo.java`.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class GcBeforeAfterDemo {
    public static void main(String[] args) throws Exception {
        Path file =
                Files.createTempFile("gc-pairs-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.enable("jdk.GCHeapSummary");
                recording.enable("jdk.GarbageCollection");

                recording.start();

                byte[][] keep = new byte[8][];
                for (int i = 0; i < keep.length; i++) {
                    keep[i] = new byte[128 * 1024];
                }

                System.gc(); // Hint; GC might not occur.
                Thread.sleep(300);

                recording.stop();
                recording.dump(file);
            }

            Map<Long, Long> before = new LinkedHashMap<>();
            Map<Long, Long> after = new LinkedHashMap<>();

            List<RecordedEvent> events =
                    RecordingFile.readAllEvents(file);

            for (RecordedEvent event : events) {
                if (!"jdk.GCHeapSummary".equals(
                        event.getEventType().getName())) {
                    continue;
                }

                long gcId = event.getLong("gcId");
                long heapUsed = event.getLong("heapUsed");
                String when = event.getString("when");

                if ("Before GC".equals(when)) {
                    before.put(gcId, heapUsed);
                }
                if ("After GC".equals(when)) {
                    after.put(gcId, heapUsed);
                }
            }

            for (Map.Entry<Long, Long> row : before.entrySet()) {
                Long post = after.get(row.getKey());
                if (post != null) {
                    System.out.println(
                            "gcId=" + row.getKey()
                            + " beforeUsed=" + row.getValue()
                            + " afterUsed=" + post
                            + " delta=" +
                            (post - row.getValue()));
                }
            }

            System.out.println("pairedGcCount=" +
                    before.keySet().stream()
                            .filter(after::containsKey)
                            .count());

        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Run:

```bash
javac --release 11 --add-modules jdk.jfr GcBeforeAfterDemo.java
java --add-modules jdk.jfr GcBeforeAfterDemo
```

**One observed test result:**

```text
gcId=0 beforeUsed=17941272 afterUsed=4280088 delta=-13661184
pairedGcCount=1
```

This is only **one sample**; numbers **are not fixed**, GC might not occur, and `pairedGcCount` can be 0. Explanation:

1. `gcId=0`: ID of a GC recorded by the test JVM.
2. `beforeUsed` and `afterUsed`: heap occupancy on both sides of the same GC ID.
3. `delta=-13661184`: reported occupancy after the event was 13,661,184 bytes lower than before in this run.
4. **You cannot conclude** that GC reclaimed "all temporary arrays" or "the application has no leak" from that subtraction.
5. With concurrent collectors, different metadata/GC phases make the same calculation merely an **observed delta**, not a theorem about object liveness.

For long-term use, **check field schemas** and understand GC type/cycle semantics. The example above illustrates proper key pairing, not an auditing tool for all collectors.

## 13. Java 11 Example: Distinguishing Unbounded Retention from a Bounded Cache

This is a standalone example without JFR, demonstrating **the reference-retention mechanism itself**. It intentionally creates two different data structures:

- `unbounded` retains 8 more arrays after each round.
- `bounded` evicts once exceeding 16 entries.

**Save file:** `RetentionVsAllocationDemo.java`.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class RetentionVsAllocationDemo {
    private static final List<byte[]> unbounded =
            new ArrayList<>();

    private static final Map<Integer, byte[]> bounded =
            new LinkedHashMap<Integer, byte[]>(16, 0.75f, true) {
        @Override
        protected boolean removeEldestEntry(
                Map.Entry<Integer, byte[]> eldest) {
            return size() > 16;
        }
    };

    private static void executeRound(int round) {
        long transientChecksum = 0;

        for (int i = 0; i < 100; i++) {
            byte[] temporary = new byte[1024];
            temporary[0] = (byte) i;
            transientChecksum += temporary[0];
        }

        for (int i = 0; i < 8; i++) {
            byte[] payload = new byte[4096];
            unbounded.add(payload);

            bounded.put(round * 8 + i,
                    new byte[4096]);
        }

        System.out.println(
                "round=" + round
                + " unbounded=" + unbounded.size()
                + " bounded=" + bounded.size()
                + " transientChecksum=" + transientChecksum);
    }

    public static void main(String[] args) {
        for (int round = 1; round <= 3; round++) {
            executeRound(round);
        }

        unbounded.clear();
        bounded.clear();

        System.out.println(
                "afterClear=" + unbounded.size()
                + "," + bounded.size());
    }
}
```

Compile/run:

```bash
javac --release 11 RetentionVsAllocationDemo.java
java RetentionVsAllocationDemo
```

**Verified stdout:**

```text
round=1 unbounded=8 bounded=8 transientChecksum=4950
round=2 unbounded=16 bounded=16 transientChecksum=4950
round=3 unbounded=24 bounded=16 transientChecksum=4950
afterClear=0,0
```

**Correct conclusions:**

- `unbounded` grows in count each round because the program intentionally keeps adding references.
- `bounded` grows to 16 and then plateaus because `removeEldestEntry` caps entries.
- `afterClear=0,0` means both collections dropped their references per the API; it does not prove the heap was immediately GC'd.
- Both allocate objects, yet their retention patterns differ.
- Only if **business rules** state `unbounded` should have discarded data after a round and failed to do so is it called leak behavior. If it is a required data history, it may be valid retention — though still risking heap exhaustion if left unbounded.

In production, a real cache needs TTLs, capacity by **byte size** (not just entry count), eviction semantics, concurrency handling, and reload policies; the simple `LinkedHashMap` above is only a fixture.

## 14. Combining GC Events and Custom Events to Form Hypotheses

A stronger way to observe is to attach business counters to the same JFR timeline:

| Custom Metric | GC/JFR Metric | Testable Interpretation |
| --- | --- | --- |
| `activeSessions` rises | Post-GC used rises | Potentially valid growth matching user load |
| `cacheEntries` hits max and stops | Post-GC used plateaus | Expected behavior of a bounded cache |
| `pendingTasks` grows while throughput does not | Post-GC used rises | Suspect backlog/queue retention |
| `listenerCount` increases after each reconnect | Live set rises | Suspect listeners not unregistered |
| `retainedArrays` unchanged | High allocation rate | Suspect temporary allocation pressure rather than a leak |
| `classLoaderCount` rises after redeploys | Metaspace/RSS rises | Suspect classloader leak, not necessarily main Java heap |
| `directBufferCount` rises | RSS rises, heap stable | Suspect off-heap/direct memory pressure |

**Correlation is not causation.** Compare timing, workload, and lifecycle design before blaming a single cause.

### GC Can Alter Observed Behavior

Some collectors expand/shrink the heap or temporarily retain memory to meet throughput/latency targets. Consequently:

- after-GC `heapUsed` means something different from `heapCommitted`;
- high RSS does not mean every page holds live Java objects;
- concurrent marking can observe object liveness at its own point in time, not necessarily at the exact timestamp of a custom checkpoint;
- objects with weak/soft/phantom references have distinct semantics;
- after a GC, object references can still linger on the stack due to JIT/debug behavior even when source code appears done with them.

Specifically, when hunting a slow leak, do not repeatedly invoke `System.gc()` in production to "get clean numbers." It can distort latency/throughput and under some configurations does not trigger the expected collection anyway.

## 15. Signals That Cause False Conclusions: Anti-False-Positive Checklist

### 15.1. Observations **Insufficient** to Confirm a Leak

| Observation | Plausible Alternative Explanation |
| --- | --- |
| Heap used rises for 5 minutes | Cache warm-up, new load, GC hasn't run yet |
| One Young GC frees little | New objects still live, promotion, phase semantics |
| `ObjectAllocationInNewTLAB` appears frequently | Allocation pressure, says nothing about longevity |
| `byte[]` tops allocations | Short-lived buffers or large payloads |
| Many GCs per minute | Higher workload, small heap, temporary allocations |
| RSS rises while heap-used is fairly stable | Direct/native memory, class metadata, thread stacks |
| `jdk.OldObjectSample` points to a long-lived cache entry | Valid cache with TTL/capacity |
| `System.gc()` runs and heap does not drop immediately | GC request ignored, objects still reachable, JVM retains pages |
| Heap committed does not drop after GC | JVM may keep committed memory for reuse |
| An `OldObjectSample` lacks a root path | Root-path collection disabled/unsupported or sample limited |
| One snapshot shows no candidates | Sampling does not guarantee capturing all objects |
| Heap is close to `-Xmx` | Could be steady-state needing that much memory, or a leak; investigate further |

### 15.2. When Is Evidence Stronger?

A more reliable chain of evidence looks like:

```text
1. After warm-up, repeat workload with roughly equivalent load/session counts
2. Post-GC live-set estimate rises across multiple comparable GC cycles
3. Related cache/session/queue/object counts grow without intended bounds
4. OldObjectSample / heap dump reveals root paths retaining unneeded objects
5. Fix eviction/unregister/close logic
6. Rerun same workload -> retained-set trend stabilizes, issue stops reproducing
```

This is a **hypothesis-verification workflow**, not a single numeric threshold for every application.

## 16. Distinguishing Java Heap Leaks from Off-Heap Leaks

JFR heap profiling answers questions about **Java objects** well, yet the JVM has many other memory areas.

| Region | Examples | Additional Tools/Perspectives Needed |
| --- | --- | --- |
| Java heap | `byte[]`, collections, entities, session objects | JFR GC/heap/old objects, heap dump, MAT |
| Direct/off-heap buffers | `ByteBuffer.allocateDirect`, native buffer pools | `BufferPoolMXBean`, Native Memory Tracking when applicable |
| Metaspace/class metadata | Many generated classes/class loaders | JFR class loading/metaspace events, NMT, class-loader graph |
| Thread stacks | Many threads, deep stacks | Thread count/stack analysis, OS process metrics |
| Code cache/JIT | Generated compiled code | JIT/code cache diagnostics |
| JNI/native malloc | Library allocations, image/video compression | Native profilers, platform-specific NMT/allocator instrumentation |
| Mapped files | `FileChannel.map` | OS mappings, file cache/RSS; do not combine with Java heap used |

**Do not infer from a generic `OutOfMemoryError`** that a Java heap leak has been proven. The exception message and context matter. Even `OutOfMemoryError: Java heap space` can stem from a workload legitimately exceeding heap capacity, an allocation burst, or undersized heap settings—not solely a leak.

## 17. Profiling Cost, Data Safety, and Reproducibility

### 17.1. Do Not Enable Every Event in Production

Allocation, old-object, and root-path events carry varying costs. JFR generally supports low-overhead recording when configured appropriately, yet **there is no guarantee of "always under 1%" for every workload**.

Operational recommendations:

- Use `default` or a vetted configuration for baselines.
- Enable TLAB/allocation stack traces/old object sampling selectively during diagnostic windows.
- Evaluate CPU overhead, allocation throughput, safepoints, and JFR repository I/O.
- Configure `maxAge`/`maxSize` and disk quotas.
- Restrict `path-to-gc-roots` because it can cause significant pauses.
- Record JDK/vendor/version/collector/heap flags, sampling configuration, and workload when comparing data.
- Never benchmark a single short run and conclude production performance will match.

### 17.2. Heap and JFR Data Can Be Highly Sensitive

Heap dumps can contain strings, tokens, sessions, and object contents. JFR files can contain class/method names, threads, paths, allocation stacks, and custom event fields. Therefore:

- Only authorized operators may generate and read artifacts.
- Never upload `.hprof`/`.jfr` files to external websites or public chats without approval.
- Protect files with filesystem permissions, encryption, retention policies, and download auditing.
- Consider scrubbing/redacting or analyzing internally.
- Do not enable `heap dump on OOM` without controlling output location and disk quota; files can be huge and sensitive.
- After investigation, delete data per policy rather than leaving dumps indefinitely on container/service disks.

### 17.3. Sampling and GC Can Alter Results

Profiling can add overhead, shift GC/JIT timing, or cause a transient leak to appear only under real load. Design a **reproducible experiment** rather than arbitrarily tuning/reconfiguring the JVM and comparing metrics across mismatched baselines.

## 18. Diagnosing Case by Case

### Scenario A — High CPU, Frequent GC, Stable Post-GC Heap

**Hypothesis:** allocation pressure from temporary objects. Find allocation sites via TLAB/JDK16+ allocation samples; consider controlled object reuse, reducing intermediate arrays/boxing, or streaming algorithms. Do not label it a leak when the post-GC baseline is flat.

### Scenario B — Post-GC Heap Rises, Active Sessions Also Rise

**Hypothesis:** load-proportional retention. Compare memory per active session, TTLs, max sessions, and tenant profiles; observe whether the heap baseline drops or plateaus after appropriate collections once sessions expire.

### Scenario C — Post-GC Heap Rises Despite Stable Active Sessions

**Hypothesis:** caches, queues, listeners, or static references not being released. Use old-object samples and the heap graph, inspect active queues/listeners/maps, and verify with the lifecycle owner.

### Scenario D — RSS Rises, Post-GC Heap Used Does Not Rise

**Hypothesis:** direct, native, metaspace, or thread memory. Collect Native Memory Tracking, thread counts, buffer pool, and OS metrics; do not diagnose via `GCHeapSummary`.

### Scenario E — After `System.gc()`, `heapUsed` Remains High

**Possibilities:** GC was ignored; objects remain strongly reachable; the collector did not reclaim as expected; snapshot was not synchronized with GC; committed pages remained retained; or some pools are not measured by `heapUsed`. Read `jdk.GarbageCollection`/`GCHeapSummary` to verify **whether a GC was actually recorded**, then check roots/snapshots.

### Scenario F — `OldObjectSample` Is Absent

**Possibilities:** sampling was disabled or window was too short, runtime/config did not emit the event, no candidate was sampled, or the file was dumped at an unsuitable moment. Do not infer the absence of a leak; inspect JDK configuration and extend observation reasonably.

## 19. 21 Self-Check Questions with Answers

**1.** Does a high heap allocation rate prove a Java heap leak?

**Answer:** No. Most allocations may be temporary objects reclaimed by GC; a leak involves unneeded retention.

**2.** Why is `heapUsedAfter` following a young GC not treated as the exact entire live set?

**Answer:** A young collection has a limited scope/phase and collector-specific semantics; old regions/objects may still be live or uncollected in a full-heap sense.

**3.** Which fields pair before/after in `jdk.GCHeapSummary`?

**Answer:** `gcId` and `when`, e.g., `Before GC`/`After GC`, while also checking collector/type/timestamp.

**4.** Does `jdk.ObjectAllocationInNewTLAB` record every object allocated inside a TLAB?

**Answer:** No. The event relates to TLAB refills/new TLABs, not every individual object.

**5.** Can you treat a TLAB event's `tlabSize` as object size?

**Answer:** No. `tlabSize` is the TLAB buffer size, distinct from `allocationSize` of the triggering object.

**6.** Does Java 11 include `jdk.ObjectAllocationSample` as a baseline event?

**Answer:** No. That event was introduced in **JDK 16**; Java 11 uses TLAB/outside-TLAB and thread allocation statistics as appropriate.

**7.** What does `jdk.ObjectAllocationSample.weight` represent on newer JDKs?

**Answer:** A statistical weight for the allocation sample, not retained bytes of an object.

**8.** Why can a long-lived object in `jdk.OldObjectSample` still be valid?

**Answer:** Caches, sessions, global indexes, or application-lifecycle objects may legitimately need to live long; a leak requires retention contrary to business needs.

**9.** What does a path to GC roots prove?

**Answer:** It shows a reference chain keeping the object reachable (within recorded data). It does not itself prove that retaining path is a business bug.

**10.** To find exact full retained sizes of objects, should you rely only on TLAB events?

**Answer:** No. Allocation events lack the full object graph; consider heap dumps/dominator analysis.

**11.** Does `System.gc()` force the JVM to perform an immediate full GC?

**Answer:** No. It is a request/hint affected by collector/flags with no guarantee of execution or latency.

**12.** `HeapGcEvidenceDemo` retains 64 arrays, so does it definitely have a leak?

**Answer:** No. They are retained intentionally to illustrate reachability; whether something is a leak depends on its lifecycle contract.

**13.** Why is 4,194,304 bytes in the demo not the exact retained heap size?

**Answer:** It only sums array payload lengths, excluding headers, alignment, `ArrayList` capacity/refs, and other objects.

**14.** Does `-Xmx128m` cap the process RSS at 128 MiB?

**Answer:** No. The JVM also uses metaspace, code cache, native buffers, thread stacks, and off-heap memory.

**15.** Why is a single high `afterGcUsed` reading insufficient to conclude a leak?

**Answer:** The workload may be warming up, caches may be valid, GC may not have processed everything per collector semantics, or snapshots may not be comparable.

**16.** Should `path-to-gc-roots=true` be enabled by default on all production JFR dumps?

**Answer:** No. Collecting root paths incurs significant overhead/pauses and should be used selectively when investigating suspected leaks.

**17.** Does Java 11's `Recording.dump(Path)` have an overload accepting `path-to-gc-roots`?

**Answer:** No. Use official tool options such as `jcmd JFR.dump ... path-to-gc-roots=true` when supported by the runtime.

**18.** Does rising `getHeapMemoryUsage().getCommitted()` prove objects have not been GC'd?

**Answer:** No. The JVM can retain committed heap pages for reuse even after objects are no longer live.

**19.** In `RetentionVsAllocationDemo`, at how many entries does the bounded cache plateau?

**Answer:** 16; the unbounded list grows 8 → 16 → 24 over three rounds. That proves collection growth, not automatically a leak.

**20.** With high RSS and a flat heap live set, what should you investigate?

**Answer:** Native memory, direct buffers, metaspace, thread stacks, OS memory metrics, or NMT, depending on context.

**21.** What constitutes stronger evidence of a leak?

**Answer:** A rising post-GC trend under comparable workloads, object counts/retained graphs violating lifecycle expectations, root paths pointing to the wrong retainer, and a test fix stabilizing the trend.

## 20. Reliable, Still-Applicable References

- [Oracle Java SE 11 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshooting-memory-leaks.html): live-set trend, JMC Old Object Sample, allocation sites, and path-to-GC-roots.
- [Oracle Java SE 24 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html): distinguishing temporary allocations, TLAB, heap growth, and GC pressure.
- [Oracle JDK 16 Release Notes — New jdk.ObjectAllocationSample Event](https://www.oracle.com/java/technologies/javase/16all-relnotes.html): introduction of `jdk.ObjectAllocationSample`, distinguishing Java 11 from newer JDKs.
- [OpenJDK — Troubleshooting Memory Leaks](https://ops.java/troubleshooting/articles/memory-leaks/): guide combining live-set trends, JFR Old Object Samples, and GC roots.
- [Dev.java — Configuring the JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): JFR configurations, `path-to-gc-roots`, and usage principles.
- [Red Hat OpenJDK 11 — JFR Configuration Options](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/11/html/using_jdk_flight_recorder_with_red_hat_build_of_openjdk/configure-jfr-options): Java 11 `OldObjectSample`, profile settings, and root-path cost.
- [Oracle Java SE 11 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html): `getHeapMemoryUsage` and measurement limitations.
- [Oracle Java SE 11 — `MemoryUsage`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryUsage.html): `used`, `committed`, `max`.
- [Oracle Java SE 11 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): GC collection counts/time and unsupported values.
- [Oracle Java SE 11 — `Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): configuring events, `start`, `stop`, `dump`, and retention.
- [Oracle Java SE 11 — `Event`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): custom event lifecycle.
- [Oracle Java SE 11 — `RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading `.jfr` files; use streaming iterator for large files instead of `readAllEvents`.
- [Oracle Java SE 11 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): event type, fields, timestamp, thread, and stack.
- [Oracle Java SE 11 — `RecordedObject`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `getLong`, `getString`, `getValue`, and field schema.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): Flight Recorder in OpenJDK 11 and diagnostic architecture still used in current JDKs.

**Summary:** Heap profiling answers distinct questions: **where allocation happens**, **when GC runs**, **how much memory remains after comparable GC cycles**, and **who retains live objects**. Java 11 JFR helps gather evidence with TLAB/`GCHeapSummary`/`OldObjectSample`, yet **no single event proves a leak by itself**. Strong evidence combines multi-cycle trends, root-path metadata, business metrics, retained reference graphs, and post-fix verification experiments.
