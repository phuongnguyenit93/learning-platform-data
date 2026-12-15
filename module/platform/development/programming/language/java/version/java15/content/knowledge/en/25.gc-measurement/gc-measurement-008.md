# Distinguishing Memory Leaks from Load-Driven Heap Growth (Java 15+, Java 17+ Practice)

> **Parent topic: GC Measurement.** When a dashboard reports **rising Java heap**, that alone is insufficient evidence to conclude a **memory leak**. Heap can grow completely legitimately as concurrent requests, in-flight data, active sessions, cache sizes, or queues increase. At the same time, the JVM can **retain committed memory** after GC frees objects without immediately returning all of it to the OS. Conversely, a leak in Java usually involves objects that **remain reachable from GC roots while no longer needed by business logic**: GC cannot reclaim them because the program keeps holding references.

What must be separated is the **trajectory of different curves**: heap **used**, heap **committed**, **live/retained objects after comparable GCs**, **allocation rate**, **business load**, and **total process/container** memory. Measuring them **at the same time under the same load conditions** enables accurate diagnosis. This lesson uses HotSpot APIs/docs, JFR, JDK Mission Control, and `jcmd` still used in modern JDKs, without relying on obsolete GC options or diagnostic workflows.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define a *memory leak* in a GC environment and distinguish it from **legitimate working-set growth**, cache warm-up, request queues/backlogs, and rising committed heap.
2. Read `MemoryUsage.getUsed()`, `getCommitted()`, `getMax()`, garbage collection counts, and JVM process RSS accurately.
3. Understand why a **sawtooth** heap graph is normal and why you must inspect points **after comparable GCs** over time.
4. Establish fair comparison conditions—**same load, same traffic mix, same session/cache policies, same heap/JDK/collector**—rather than calling every growth a leak.
5. Distinguish scenarios with similar symptoms: high allocation rate, insufficient heap headroom, unbounded caches, delayed expiry, accumulating backlogs, uncollected garbage, fragmentation, and native/direct memory.
6. Measure JVM heap/GC using `MemoryMXBean`, GC MXBeans, Unified Logging, JFR, and `jcmd`.
7. Read `jdk.GCHeapSummary` properly: "After GC" is a sample from a specific collector/phase, **not always equal to exact live set after full-heap tracing**.
8. Narrow leak candidates using heap histograms, **dominator trees**, **retained size**, **paths to GC roots**, and allocation/old-object events; recognize sensitive data in heap dumps.
9. Practice four Java 17+ examples: rising/falling demand vs. obsolete retention; heap used/committed; direct memory; and JFR `GCHeapSummary`.
10. State conditional conclusions backed by evidence and remediation/monitoring steps, rather than simply saying "RAM up = leak".

## 2. Definitions: Leak, Working Set, Allocation, and Heap Capacity

### 2.1. A Java Memory Leak Is Not Unreferenced Memory

For Java GC, an object is eligible for collection when it is no longer reachable from GC roots per the GC algorithm. If a `static Map`, queue, thread, listener, cache, or classloader keeps referencing an object, GC **cannot know** the application no longer needs it.

Example:

~~~java
// Illustrative snippet, not a standalone program:
static final java.util.List<byte[]> forgotten = new java.util.ArrayList<>();

void handleRequest() {
    byte[] temporary = new byte[1024 * 1024];
    forgotten.add(temporary); // kept forever even after request finishes
}
~~~

The `temporary` array may no longer be useful after the request, yet remains reachable through `forgotten`. **"Retained" differs from "needed".** GC cannot determine business retention policy.

A cache holding frequently accessed data **is not a leak merely because objects remain reachable**. However, a cache without size caps/TTL/eviction that grows unboundedly after load stabilizes can cause **unbounded retention**—an operational leak, or at least a resource-bounding bug.

### 2.2. Load-Driven Working Set Growth Is Normal

Suppose each active client needs an average of 64 KiB of state. If concurrent clients jump from 100 to 1,000, live state can multiply by 10 with no bug whatsoever:

~~~text
Active clients:              100      1,000       100
Required state (64 KiB/cli): ~6.25 MiB ~62.5 MiB ~6.25 MiB
                                   ↑         ↓
                        Legitimate growth  Can drop after load

JVM heap committed may remain high even when used/live drops.
~~~

Beyond client sessions, there are also:
- Data batching.
- In-flight requests/streams.
- Object graphs held by long-running transactions.
- Cache warm-up (caches growing toward a stable size cap/TTL).
- Backlogs drained slower than producers enqueue.
- Class/JIT/metadata warm-up not residing wholly in heap.
- Autoscaling and hourly traffic shifts.

**Decisive test:** when the same load type and business state return to baseline, do **no-longer-needed objects** keep accumulating over time?

### 2.3. Four Quantities That Must Not Be Equated

| Quantity | Meaning | Does it mean a leak? |
| --- | --- | --- |
| **Heap used** | Bytes accounted as used in Java heap at measurement time | **No**; may contain uncollected garbage |
| **Heap committed** | Bytes JVM has committed for heap allocation per `MemoryUsage` | **No**; JVM may retain capacity for future allocations |
| **Heap max** | Max heap limit reported by JVM (may be `-1` if undefined) | **No**; that is capacity, not usage |
| **Process RSS / container memory** | Resident memory of whole JVM/native allocations, stacks, code cache, direct buffers, mmap, other components | **No**; not even strictly Java heap |
| **Live/reachable objects** | Objects still considered reachable at a GC point/scope | May be legitimate state or unnecessary retention |
| **Allocation rate** | New bytes created per second | High rate does not prove a leak; objects may die immediately |
| **Dominator retained size** | Total memory kept alive by a dominating object/root | Investigative evidence, **does not itself determine business validity** |

**Helpful relationships:**

~~~text
Heap used = uncollected objects + in-heap metadata/overhead
            (not all used space can be assumed to be business live set).

Heap committed >= Heap used.
Heap max >= Heap committed (when max is defined).

Process RSS != Heap used
Process RSS != Heap committed
RSS is not the sole direct measure of a Java memory leak.
~~~

Heap committed does not necessarily shrink back to initial levels when load drops; GC and OS policies for retaining/releasing memory differ. **Never trigger a "leak alert" solely from rising committed heap or RSS.**

## 3. Curves to Observe Together

### 3.1. Normal Sawtooth

An application continuously allocates temporary objects: heap used climbs, then drops when GC reclaims them:

~~~text
Heap used
  ^
  |       /\        /\        /\
  |      /  \      /  \      /  \
  | ____/    \____/    \____/    \____
  +------------------------------------> time
     GC↓       GC↓       GC↓

Under steady load, troughs after comparable GCs can remain fairly flat.
Changing GC peaks or periods alone does not prove a leak.
~~~

With G1, ZGC, Shenandoah, and other concurrent collectors, the sawtooth may **not look sharp** or may appear differently under metric sampling. A collector can also have multiple cycle types (young/old, minor/major); do not carelessly connect non-equivalent troughs.

### 3.2. Suspicious Retention Growth Under Constant Load

~~~text
Heap used
  ^
  |          /\       /\       /\
  |     /\  /  \     /  \     /  \
  |    /  \/    \___/    \___/    \
  | __/        ^         ^         ^
  +------------------------------------> time
           After-GC  After-GC  After-GC (comparable)
              60        90        120 MiB
         similar load/request mix/cache policy

Trend worth investigating: post-GC retained footprint climbs steadily
with no corresponding growth in workload or explainable state.
~~~

**Do not jump straight to "confirmed leak".** Live-after-GC can rise from cache warm-up, long-lived sessions, unfinished batches, delayed TTL eviction, non-equivalent GC phases, or memory reserved for valid structures. Identify the **retaining root and business reason**.

### 3.3. Load Rises Then Falls: Used Can Drop While Committed Stays High

~~~text
Concurrent load:    100 ---- 1000 ---- 100
Heap used:           80 ----  420 ----  110 MiB (example)
Heap committed:     256 ----  512 ----  512 MiB (example)

After load drops:
- Unneeded objects can be reclaimed by GC.
- JVM may keep 512 MiB committed for fast subsequent allocation.
- RSS may not immediately return to the OS.
- Do not claim a "402 MiB leak" from the committed difference.
~~~

These are **hypothetical numbers for reading charts**, not measurements from a specific JVM. Commit/uncommit policies vary by GC, JDK, JVM flags, and OS; to verify, inspect **used and live objects**.

### 3.4. Load Does Not Rise, Yet Backlog Grows

If a producer enqueues 5,000 messages/s while the consumer processes only 4,000 messages/s:
- The queue grows by **1,000 messages/s**.
- Live heap grows because the queue holds data **still awaiting processing**.
- Even without a "forgot to remove reference" bug, this is still **unbounded accumulation** and an OOM risk.

This calls for capacity planning, bounded queues/backpressure, rate limits, drain/retry policies, deadlines, load shedding, and consumer scaling. **"Not a Java leak" does not mean the system is safe.**

## 4. Six-Question Workflow to Classify Root Causes

1. **Which metric is rising?** Heap `used`, `committed`, heap `max`, old-gen pool, non-heap, buffer pool, RSS, or cgroup usage? Never lump them all together as "RAM".
2. **Which load factor rose?** QPS, concurrency, session count, batch size, pending tasks, queue depth, cache hits/misses/entries, request payload sizes, or transaction durations?
3. **Set a valid baseline:** same JDK/GC version, heap settings, cache config, warm-up conditions, and comparable load. Compare data from matching phases and time windows.
4. **After comparable GCs, what does the footprint look like?** Do troughs stabilize under steady load, or rise inexplicably? Are there Full GCs or collector pressure? Avoid forcing production GCs just to draw a cleaner graph.
5. **Which objects are growing and who holds them?** Heap histograms, JFR `OldObjectSample`, heap dumps, dominator trees, and paths to GC roots.
6. **Is there a valid owner?** Active clients, bounded caches, real pending work; or `static` collections, unregistered listeners, abandoned `ThreadLocal`s, timed-out tasks, classloaders, or unbounded queues?

A strong conclusion connects **metric trend → object type → dominator/GC root → business lifecycle → reproduction conditions → fix → post-fix metrics**.

## 5. Example 1 — Comparing Load Demand vs. Leak via Retained Reference Counts

This example does not depend on when GC runs. It models **retained references**:

- `DemandCache` retains one 64 KiB array per active client; active client counts move **32 → 128 → 32**. When clients finish, the map removes entries.
- `LeakyHistory` adds 32 arrays of 64 KiB per round under the **exact same load**, never clearing obsolete history the app no longer needs.
- All reference counts and payload sizes below are **exact/deterministic**, though not equal to measured heap used (which adds object headers, GC metadata, and uncollected garbage).

### 5.1. `RetentionPatternsDemo.java` — Standalone Java 17+ Program

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class RetentionPatternsDemo {
    private static final int BLOCK_KIB = 64;

    static final class DemandCache {
        private final Map<Integer, byte[]> active = new HashMap<>();

        void setActiveClients(int count) {
            for (int i = 0; i < count; i++) {
                active.computeIfAbsent(i,
                        ignored -> new byte[BLOCK_KIB * 1024]);
            }
            active.keySet().removeIf(id -> id >= count);
        }

        int retainedBlocks() {
            return active.size();
        }
    }

    static final class LeakyHistory {
        private final List<byte[]> obsolete = new ArrayList<>();

        void processSameLoad(int requests) {
            for (int i = 0; i < requests; i++) {
                obsolete.add(new byte[BLOCK_KIB * 1024]);
            }
        }

        int retainedBlocks() {
            return obsolete.size();
        }
    }

    static void show(String label, int count) {
        long kib = (long) count * BLOCK_KIB;
        System.out.println(label + ".retainedBlocks=" + count);
        System.out.println(label + ".retainedKiB=" + kib);
    }

    public static void main(String[] args) {
        DemandCache legitimateDemand = new DemandCache();
        for (int clients : new int[]{32, 128, 32}) {
            legitimateDemand.setActiveClients(clients);
            show("demand.clients" + clients,
                    legitimateDemand.retainedBlocks());
        }

        LeakyHistory history = new LeakyHistory();
        for (int round = 1; round <= 3; round++) {
            history.processSameLoad(32);
            show("leak.round" + round,
                    history.retainedBlocks());
        }

        System.out.println("demandReturnsToBaseline=" +
                (legitimateDemand.retainedBlocks() == 32));
        System.out.println("leakRetainsObsoleteRecords=" +
                (history.retainedBlocks() == 96));
    }
}
~~~

Compile/run:

~~~bash
javac --release 17 -encoding UTF-8 RetentionPatternsDemo.java
java -Xms32m -Xmx128m RetentionPatternsDemo
~~~

**Exact stdout verified on JDK 24:**

~~~text
demand.clients32.retainedBlocks=32
demand.clients32.retainedKiB=2048
demand.clients128.retainedBlocks=128
demand.clients128.retainedKiB=8192
demand.clients32.retainedBlocks=32
demand.clients32.retainedKiB=2048
leak.round1.retainedBlocks=32
leak.round1.retainedKiB=2048
leak.round2.retainedBlocks=64
leak.round2.retainedKiB=4096
leak.round3.retainedBlocks=96
leak.round3.retainedKiB=6144
demandReturnsToBaseline=true
leakRetainsObsoleteRecords=true
~~~

### 5.2. Analysis

**Demand:** `active=32` requires `2,048 KiB`; at peak `128`, it requires `8,192 KiB`. When dropping back to 32, the map retains 32 arrays. Excess arrays become unreachable from the map and **can** be reclaimed by GC. The JVM is not required to reclaim or release committed bytes immediately.

**Leaky history:** Each round processes only 32 requests, yet entry count grows `32 → 64 → 96`. `obsolete` retains arrays even though they no longer serve active requests. This is an **intentionally created** retained-reference bug; after each equal load round, memory grows not from more active clients.

**Limitation:** The code does not read heap used. It demonstrates reference lifecycles via program state. Adding `MemoryMXBean` would show used figures fluctuating with GC, object headers, heap layout, and sampling timing. A real leak does not necessarily appear as a perfectly straight line every second.

## 6. Measuring Heap Used, Committed, and Max via Management API

Modern JDKs provide `java.lang.management.MemoryMXBean` and `MemoryUsage`.

~~~java
// Illustrative snippet inside a method, not a standalone program:
MemoryUsage heap =
    ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
long used = heap.getUsed();
long committed = heap.getCommitted();
long max = heap.getMax(); // may be -1 if undefined
~~~

| Getter | Accurate meaning | Pitfall |
| --- | --- | --- |
| `getUsed()` | Heap currently used per JVM metrics at snapshot time | May include objects reclaimed at the next GC |
| `getCommitted()` | Committed heap guaranteed available per `MemoryUsage` | **Does not equal** reachable bytes; staying high is not a leak |
| `getMax()` | Upper limit if defined by JVM | `-1` means undefined; not always identical to `-Xmx` in every environment |
| `getInit()` | Initial amount requested at startup | Not live memory |

**Javadoc invariant:** `used ≤ committed`, and if `max` is defined, `committed ≤ max`. However, metrics across pools may be sampled at slightly different instants, and summing metrics from disparate sources does not guarantee an atomic snapshot.

### 6.1. Limitations of GC Counts and Collection Time

`ManagementFactory.getGarbageCollectorMXBeans()` returns runtime GC beans. `getCollectionCount()` and `getCollectionTime()` can help track trends, yet:
- Many collectors expose multiple beans (young/old, pauses/cycles).
- Some values may be `-1` if unsupported.
- Names and semantics differ across G1/ZGC/Shenandoah and JDK versions.
- Do not treat total collection time as **GC worker CPU** or conclude a memory leak.
- Higher GC counts when allocation rises can also be completely normal.

## 7. Example 2 — Observing Rising/Falling Demand with Used and Committed

The demo holds **64 arrays × 256 KiB = 16 MiB payload** via a static volatile field, captures snapshots, and then clears the references. `System.gc()` here is solely an **intentional lab GC hint**; runtimes may handle it differently, GC may be concurrent, or it may be disabled (`-XX:+DisableExplicitGC`). **Never use this call as a "memory leak fix" in production.**

### 7.1. `HeapUsageSnapshotsDemo.java` — Java 17+

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

public class HeapUsageSnapshotsDemo {
    private static volatile byte[][] active;

    static long countGc(
            List<GarbageCollectorMXBean> collectors) {
        long count = 0;
        for (GarbageCollectorMXBean gc : collectors) {
            if (gc.getCollectionCount() >= 0) {
                count += gc.getCollectionCount();
            }
        }
        return count;
    }

    static void snapshot(String phase, MemoryMXBean memory) {
        MemoryUsage heap = memory.getHeapMemoryUsage();
        long mib = 1024L * 1024L;
        System.out.println(phase + ".usedMiB=" +
                heap.getUsed() / mib);
        System.out.println(phase + ".committedMiB=" +
                heap.getCommitted() / mib);
        System.out.println(phase + ".maxMiB=" +
                heap.getMax() / mib);
        System.out.println(phase + ".usedNotAboveCommitted=" +
                (heap.getUsed() <= heap.getCommitted()));
        System.out.println(phase + ".committedNotAboveMax=" +
                (heap.getMax() < 0
                        || heap.getCommitted() <= heap.getMax()));
    }

    static void labGcHint() throws InterruptedException {
        System.gc(); // Demo only: hint, not guaranteed to reclaim.
        Thread.sleep(350);
    }

    public static void main(String[] args) throws Exception {
        MemoryMXBean memory =
                ManagementFactory.getMemoryMXBean();
        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();

        labGcHint();
        snapshot("baseline", memory);
        long before = countGc(collectors);

        byte[][] roots = new byte[64][];
        for (int i = 0; i < roots.length; i++) {
            roots[i] = new byte[256 * 1024];
            roots[i][0] = (byte) i;
        }
        active = roots;
        labGcHint();
        snapshot("demandHigh", memory);
        System.out.println("activeRetainedPayloadMiB=" +
                (long) active.length * 256 / 1024);

        active = null;
        roots = null;
        labGcHint();
        snapshot("demandReleased", memory);
        System.out.println("gcCountDelta=" +
                (countGc(collectors) - before));
        System.out.println("explicitGcIsOnlyHint=true");
    }
}
~~~

Run on HotSpot supporting G1 and ZGC (Java 17+; `-XX:+UseZGC` supported depending on JDK build):

~~~bash
javac --release 17 -encoding UTF-8 HeapUsageSnapshotsDemo.java

java -XX:+UseG1GC -Xms32m -Xmx128m \
     HeapUsageSnapshotsDemo

java -XX:+UseZGC -Xms32m -Xmx128m \
     HeapUsageSnapshotsDemo
~~~

The commands above use `\` for Bash line continuation; on Windows PowerShell, put each `java` invocation **on one line** or use PowerShell's line-continuation syntax.

**Actual observation on Azul Zulu JDK 24/Windows (MiB values are integer-divided):**

~~~text
G1:
baseline.usedMiB=1
baseline.committedMiB=32
baseline.maxMiB=128
baseline.usedNotAboveCommitted=true
baseline.committedNotAboveMax=true
demandHigh.usedMiB=17
demandHigh.committedMiB=39
demandHigh.maxMiB=128
demandHigh.usedNotAboveCommitted=true
demandHigh.committedNotAboveMax=true
activeRetainedPayloadMiB=16
demandReleased.usedMiB=1
demandReleased.committedMiB=32
demandReleased.maxMiB=128
demandReleased.usedNotAboveCommitted=true
demandReleased.committedNotAboveMax=true
gcCountDelta=4
explicitGcIsOnlyHint=true

ZGC:
baseline.usedMiB=4
baseline.committedMiB=32
baseline.maxMiB=128
baseline.usedNotAboveCommitted=true
baseline.committedNotAboveMax=true
demandHigh.usedMiB=24
demandHigh.committedMiB=36
demandHigh.maxMiB=128
demandHigh.usedNotAboveCommitted=true
demandHigh.committedNotAboveMax=true
activeRetainedPayloadMiB=16
demandReleased.usedMiB=4
demandReleased.committedMiB=36
demandReleased.maxMiB=128
demandReleased.usedNotAboveCommitted=true
demandReleased.committedNotAboveMax=true
gcCountDelta=24
explicitGcIsOnlyHint=true
~~~

**All `usedMiB`, `committedMiB`, and `gcCountDelta` numbers are examples from two specific runs—not fixed stdout expected across all JDKs/OS/collectors.** Invariant check lines are normally `true` per Javadoc.

### 7.2. Key Analysis

With **G1**, used rose `1 → 17 MiB` while demand held 16 MiB and fell back to `1 MiB` on release. Committed grew to 39 MiB and returned to 32 MiB. With **ZGC**, used rose `4 → 24 MiB` and fell back to `4 MiB`, while committed at the end **remained 36 MiB**, not returning to 32 MiB.

This illustrates two lessons:
1. **Live/used after reclaim** can return to baseline once references are cleared.
2. **Committed** can remain elevated after workload recedes, depending on GC and policy. Concluding a "4 MiB leak" merely by seeing `committed=36 MiB` vs. `baseline=32 MiB` is unfounded.

**GCs have different rights:** `System.gc()` is a hint with no guarantee of immediate collection; `Thread.sleep(350)` is not an API to "await GC completion". When your results differ, inspect GC logs/events rather than hardcoding expectations that used memory must drop immediately.

## 8. JFR and GC Logging: Using Post-GC Trends Under Equivalent Conditions

### 8.1. HotSpot Unified Logging

A low-intrusion JVM-level approach is enabling GC logging from startup:

~~~bash
java -XX:+UseG1GC -Xms256m -Xmx1g \
     -Xlog:gc*=info:file=gc.log:uptime,level,tags \
     -jar app.jar
~~~

`app.jar` represents **your application**, not a file provided in this lesson. For ZGC or Shenandoah on supporting builds, switch the GC flag appropriately and keep logging consistent when comparing.

From the logs, inspect:
- Time, `GC(id)`, collection cause/type.
- Pre-/post-GC heap occupancy.
- Young/mixed/full or minor/major cycles depending on collector.
- Pause duration, concurrent phases, allocation stalls.
- GC frequency, pressure, and headroom.

**Do not treat every "After" figure as the final live set.** A G1 young collection can leave old-generation objects uncollected in that cycle; concurrent GCs have multiple phases and sample points. Compare matching GC types under identical load/collector conditions, and use a heap dump when locating roots.

### 8.2. JFR — Recording Heap Before/After GC

JFR provides `jdk.GCHeapSummary` (fields `when`, `gcId`, `heapUsed`) and `jdk.GarbageCollection`. These events help build trends, yet do not replace heap dump/dominator analysis. A recording must have the events enabled and actual GCs occurring; otherwise no samples exist.

## 9. Example 3 — Reading `jdk.GCHeapSummary` via Java 17+ JFR API

The program:
1. Creates a temporary `.jfr` file.
2. Enables `jdk.GCHeapSummary` and `jdk.GarbageCollection`.
3. Allocates **512 MiB** total objects through a 256-slot ring, letting GC run inside a 128 MiB heap.
4. Reads events with `when` equal to `Before GC` or `After GC`, summarizing min/max of **the After GC samples in the recording**.
5. Deletes the temporary file, leaving no sensitive data behind.

### 9.1. `GcHeapSummaryJfrDemo.java` — Standalone, Java 17+

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class GcHeapSummaryJfrDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile(
                "heap-trend-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.enable("jdk.GCHeapSummary");
                recording.enable("jdk.GarbageCollection");
                recording.start();

                byte[][] ring = new byte[256][];
                for (int i = 0; i < 8_192; i++) {
                    byte[] block = new byte[64 * 1024];
                    block[0] = (byte) i;
                    ring[i % ring.length] = block;
                }
                Thread.sleep(400);

                recording.stop();
                recording.dump(file);
            }

            long before = 0;
            long after = 0;
            long afterMin = Long.MAX_VALUE;
            long afterMax = Long.MIN_VALUE;

            for (RecordedEvent event :
                    RecordingFile.readAllEvents(file)) {
                if (!"jdk.GCHeapSummary".equals(
                        event.getEventType().getName())) {
                    continue;
                }
                String when = event.getString("when");
                long heapUsed = event.getLong("heapUsed");
                if ("Before GC".equals(when)) {
                    before++;
                } else if ("After GC".equals(when)) {
                    after++;
                    afterMin = Math.min(afterMin, heapUsed);
                    afterMax = Math.max(afterMax, heapUsed);
                }
            }

            System.out.println("beforeGcSamples=" + before);
            System.out.println("afterGcSamples=" + after);
            System.out.println("hasAfterGcSamples=" + (after > 0));
            if (after > 0) {
                System.out.println("afterGcMinMiB=" +
                        afterMin / (1024 * 1024));
                System.out.println("afterGcMaxMiB=" +
                        afterMax / (1024 * 1024));
            }
            System.out.println(
                    "afterGcSamplesNotFullLiveSetProof=true");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Run with JDK 17+ containing `jdk.jfr`:

~~~bash
javac --release 17 -encoding UTF-8 GcHeapSummaryJfrDemo.java

java -XX:+UseG1GC -Xms32m -Xmx128m \
     GcHeapSummaryJfrDemo

java -XX:+UseZGC -Xms32m -Xmx128m \
     GcHeapSummaryJfrDemo
~~~

**Verified run on JDK 24:**

~~~text
G1:
beforeGcSamples=55
afterGcSamples=55
hasAfterGcSamples=true
afterGcMinMiB=5
afterGcMaxMiB=127
afterGcSamplesNotFullLiveSetProof=true

ZGC:
beforeGcSamples=12
afterGcSamples=12
hasAfterGcSamples=true
afterGcMinMiB=22
afterGcMaxMiB=100
afterGcSamplesNotFullLiveSetProof=true
~~~

**Reading the numbers accurately:**
- Event counts depend on GC, workload, recording timing, GC ergonomics, and JDK build.
- `afterGcMinMiB` and `afterGcMaxMiB` are **min/max of After GC events in one recording**, **not** necessarily the live-set min/max of the entire heap.
- Getting 55 events on G1 vs. 12 on ZGC for the same workload is not proof of which collector is better; event taxonomy and collection behavior differ.
- In production, store **timestamp + GC ID + GC type/phase + traffic/load**. Never read just min/max across a recording and conclude a leak.
- A concurrent collector may report `heapUsed` at a different point relative to mark/reclaim; comparing requires understanding collector semantics.
- If no after-GC event appears, `hasAfterGcSamples=false` and the code omits min/max. Do not interpret missing events as "the heap never ran GC".
- JFR incurs profiling overhead, usually low. Choose frequency/duration/retention to fit the environment; do not blindly turn on expensive stack/path-to-root collection during peak traffic.

### 9.2. Inspecting a Service's JFR File with Built-In Tools

When an application has JFR enabled:

~~~bash
# Start recording if service/VM permits attach:
jcmd <pid> JFR.start name=HeapStudy settings=profile duration=2m \
     filename=heap-study.jfr

# Print useful events actually recorded:
jfr print --events jdk.GCHeapSummary,jdk.GarbageCollection \
    heap-study.jfr
~~~

These commands require process and file access permissions; in containers they may need to run inside the matching namespace/user. `<pid>` is a placeholder for the real PID, not literal characters to execute.

To investigate retention, JDK Mission Control/Flight Recorder can help inspect **Old Object Samples**, allocation stack traces, and certain GC root paths if recording settings capture them. **Samples alone do not prove an object is a leak**; verify business lifecycle and root ownership. Event and field availability depend on JDK/settings/version.

## 10. Heap Histograms, Heap Dumps, and Paths to GC Roots

### 10.1. Heap Histogram Is a Scoping Step, Not a Final Verdict

In modern HotSpot:

~~~bash
# List running JVMs visible to jcmd:
jcmd -l

# Use the service's actual PID:
jcmd <pid> GC.class_histogram
~~~

A histogram typically lists `#instances`, `#bytes`, and `class name`. It can point toward:
- `byte[]`, `String`, `HashMap$Node`, `ArrayList`, message envelopes.
- A custom class whose instance count grows over time.
- Unreleased classloaders or cache entries.

**However:** A histogram does not fully show who holds the objects, and rising class counts may reflect legitimate traffic/caches. `GC.class_histogram` has **high impact** depending on heap size/contents; depending on options/VM it may trigger a collection/safepoint. Do not run it continuously during production peak without evaluating overhead.

By default `GC.class_histogram` **does not pass `-all`**; `-all` includes unreachable objects and is unsuitable for concluding "all objects in the histogram are still live". Check your JDK version's command documentation for exact semantics.

### 10.2. Heap Dumps and Dominator Analysis

Once a suspicious window is identified, capture a heap dump when authorized:

~~~bash
# JDK 25 example:
jcmd <pid> GC.heap_dump filename=heap-incident.hprof

# Policy-dependent: enable at startup to dump on Java heap OOME:
java -XX:+HeapDumpOnOutOfMemoryError \
     -XX:HeapDumpPath=/secure/dumps \
     -jar app.jar
~~~

**Notes:**
- `GC.heap_dump` has **high impact** and may require a full GC prior to dumping per JDK defaults unless overridden; consult the JDK man page.
- Heap dumps can contain **passwords, access tokens, PII, customer data, and sensitive payloads**. Store them securely, restrict access, encrypt when needed, and enforce retention policies.
- Files can be multiple GB; plan disk space and I/O budget; dumping a loaded service can cause pauses and impact SLOs.
- `-XX:HeapDumpPath` above uses a Unix example path; on Windows/containers use an appropriate secure path.
- A Java heap dump does not capture native allocations, mmap, metaspace, thread stacks, or non-heap RSS regions.

Open the dump in a compatible tool such as JDK Mission Control or Eclipse Memory Analyzer (MAT); look for:
1. Object types occupying high **shallow size**.
2. **Retained size** and **dominator tree**: which object, if dereferenced, would allow a huge graph of objects to be reclaimed.
3. **Paths to GC roots** (excluding weak refs when appropriate): references from `static Map`, session registries, queues, callback listeners, thread-local values, timer executors, classloaders, singleton caches, retry state...
4. Collection sizes across multiple snapshots under comparable load.
5. Is the data legitimately retained? For example, a cache capped at 10,000 holding 9,500 entries is normal; a 10,000-cap cache holding 200,000 entries inexplicably is suspicious.

A `HashMap`'s **shallow size** can be small while its **retained size** is huge because it anchors an entire graph of values. Never inspect only top allocation sites; find the **retaining root and why it exists**.

### 10.3. Comparing Heap Dumps A/B Over Time

An effective technique:
- Snapshot A after warm-up, at a steady load point.
- Snapshot B after the same duration/load type at a later time.
- Check which classes grew in object count and retained size.
- Inspect GC roots to those objects, especially objects whose lifecycle should have ended.
- For legitimate caches, verify size/TTL/evictions and ownership.
- For queues, compare expected queue depth/backlog against producer-consumer rates.
- For listeners/schedulers, inspect unregister/cancel/remove code paths.

**Comparing dumps does not automatically pinpoint the root cause**: generation age, GC state, concurrent cycles, snapshot pauses, and in-flight requests all play a role. Multiple samples and business instrumentation may be needed.

## 11. Memory Growth Outside the Java Heap

### 11.1. Process RSS Covers More Than `getHeapMemoryUsage()`

If dashboards show rising container memory/RSS while heap used stays nearly flat, consider:
- `ByteBuffer.allocateDirect`, Netty/direct buffer pools.
- Memory-mapped files (`MappedByteBuffer`).
- Metaspace/class metadata, code cache/JIT.
- Native allocations from JNI/JNA/C/C++ libraries.
- Thread stacks and rising thread counts.
- TLS/native compression/decompression, font/image libraries.
- VM native heap and arena/allocator fragmentation.
- Kernel/page-cache/cgroup accounting depending on environment.

**Do not classify all of these as "Java heap memory leaks".** Sometimes there is a native memory leak or a valid off-heap cache; measure the actual source.

### 11.2. `BufferPoolMXBean` for Direct/Mapped Buffer Pools

`ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)` exposes `direct`/`mapped` pool metrics:
- `getCount()`: estimated buffer count.
- `getTotalCapacity()`: estimated total capacity in bytes of buffers in the pool.
- `getMemoryUsed()`: estimated native memory, which may differ from capacity or be `-1` if unsupported.

This **is not total native process memory** and **does not cover mallocs from JNI or third-party libraries**.

## 12. Example 4 — Direct Buffers Grow Without Corresponding Java Heap Growth

The demo retains **4 direct buffers × 8 MiB = 32 MiB** outside the Java heap and measures changes in buffer pool capacity and heap used. The `ByteBuffer` wrapper objects live on the heap; the direct payload lives off-heap.

### 12.1. `HeapVsDirectBufferDemo.java` — Java 17+

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

public class HeapVsDirectBufferDemo {
    private static final List<ByteBuffer> heldDirect =
            new ArrayList<>();

    static BufferPoolMXBean directPool() {
        return ManagementFactory
                .getPlatformMXBeans(BufferPoolMXBean.class)
                .stream()
                .filter(p -> "direct".equals(p.getName()))
                .findFirst()
                .orElseThrow();
    }

    public static void main(String[] args) {
        MemoryMXBean memory =
                ManagementFactory.getMemoryMXBean();
        BufferPoolMXBean direct = directPool();
        long beforeCapacity = direct.getTotalCapacity();
        long beforeHeap = memory.getHeapMemoryUsage().getUsed();

        for (int i = 0; i < 4; i++) {
            ByteBuffer buffer =
                    ByteBuffer.allocateDirect(8 * 1024 * 1024);
            buffer.put(0, (byte) (i + 1));
            heldDirect.add(buffer);
        }

        long afterCapacity = direct.getTotalCapacity();
        long afterHeap = memory.getHeapMemoryUsage().getUsed();
        long mib = 1024L * 1024L;
        System.out.println("directBuffersHeld=" +
                heldDirect.size());
        System.out.println("requestedDirectMiB=32");
        System.out.println("directCapacityDeltaMiB=" +
                (afterCapacity - beforeCapacity) / mib);
        System.out.println("directCapacityIncreased=" +
                (afterCapacity > beforeCapacity));
        System.out.println("heapUsedDeltaMiB=" +
                (afterHeap - beforeHeap) / mib);
        System.out.println("heapObjectIsNotDirectPayload=true");
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 HeapVsDirectBufferDemo.java
java -Xms32m -Xmx128m -XX:MaxDirectMemorySize=64m \
     HeapVsDirectBufferDemo
~~~

**Observed stdout on JDK 24/Windows:**

~~~text
directBuffersHeld=4
requestedDirectMiB=32
directCapacityDeltaMiB=32
directCapacityIncreased=true
heapUsedDeltaMiB=0
heapObjectIsNotDirectPayload=true
~~~

`directCapacityDeltaMiB=32` reflects the 4 retained buffers; `heapUsedDeltaMiB=0` in that run is simply **integer rounding/subtraction** at measurement time—it **does not** mean wrappers do not exist or that it will always equal 0 on every JVM. Heap usage fluctuates with other objects and GC. When direct buffer references are released, native allocations may be freed **asynchronously**; there is no guarantee RSS drops immediately.

### 12.2. Checking NMT When Suspecting a Native Leak

On HotSpot supporting **Native Memory Tracking (NMT)**, start the service with:

~~~bash
java -XX:NativeMemoryTracking=summary \
     -Xms256m -Xmx1g -jar app.jar
~~~

During an investigation window:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
jcmd <pid> VM.native_memory summary
~~~

NMT reveals **reserved/committed memory by JVM subsystem** (Java Heap, Thread, Class, Code, GC...), yet **does not cover all native allocations from code outside the JVM**. NMT must be enabled at startup; baseline/diff commands have overhead and require attach permissions. If a JNI library is suspected, a native heap profiler or OS metrics may be needed.

**Warning:** container memory also includes OS page cache, memory maps, and native buffers. Never apply `RSS − heapUsed = native leak`; that difference spans multiple normal categories, not automatically a leak.

## 13. Rising Load: Classifying Caches, Sessions, Backlogs, and Batches

### 13.1. Legitimate Cache Warm-Up

A cache can grow from 0 to 200,000 entries after service startup. If `maximumSize`, TTL/`expireAfterAccess`/`Write`, and eviction are configured correctly:
- Cache growth to a plateau can be **expected behavior**.
- Even when the cache occupies substantial heap, that may be a deliberate capacity/latency trade-off.
- If the graph climbs again after a service restart, that still does not prove a leak.

Measure:
- `cache.entries` and approximate `cache.weightBytes`.
- Hit/miss/eviction/expiration rates.
- Workload diversity / unique keys.
- Maximum cache size/weight/TTL.
- Entries still alive past their contracted lifetime.

An **unbounded cache** with an ever-growing key space behaves operationally like a leak; size caps and eviction must be explicit requirements.

### 13.2. Per-Concurrency Session/State

When an object graph exists per active session:
- Live heap should correlate with `activeSessions`, open subscriptions/WebSocket connections, and request duration.
- As concurrency rises, live heap legitimately grows.
- If sessions end yet the registry keeps entries, that is an application leak (missing cleanup/cancel/unsubscribe).
- Never compare a server holding 50k open connections against one holding 2k connections and claim the 50k JVM is leaking.

You can compute **bytes retained per active session**, noting fixed overhead and nonlinearity; use it as a post-warm-up gauge rather than an exact law.

### 13.3. Queues/Backlogs

A queue growing when consumers lag holds **real state awaiting processing**, yet still requires policies:
- Queue length/byte limits.
- Backpressure, circuit breakers, and rate limits.
- Deadlines/timeouts, cancellation, message age.
- Durability/retry semantics if items cannot be dropped.
- Worker concurrency and burst-handling capacity.

If a queue cannot drain, heap keeps growing **even with no "forgot to delete" bug**. That is a capacity/throughput issue that must never be ignored merely because "it's not a leak".

### 13.4. Large Batches and Data Locality

Building a 1-million-record list for a report can spike heap used sharply; once the batch finishes, the list becomes unreachable and GC reclaims it in due course. A new API with large payloads also raises average object sizes without request count increasing.

Measure **payload bytes per request**, records per batch, concurrency, and data shapes alongside QPS. Often, reducing peak memory via streaming/bounded batching beats simply raising max heap.

## 14. When a Real Leak Can "Look Like Rising Load"

### 14.1. Memory Leak Proportional to Request Count

Even a tiny leak, such as **2 KiB/request** into a `static` list, will:
- Grow rapidly at peak QPS.
- Grow slowly during quiet hours.
- Appear correlated with load while still being a retention bug.

How to distinguish: at the **same active client count and current load**, accumulated retained state keeps growing with **cumulative requests processed** or uptime. That differs from working set driven by current concurrency.

### 14.2. Leaks Tied to Unique Key Count

An unbounded cache may keep every new `userId` or token forever. As the user base accumulates:
- Dashboards show heap climbing alongside user growth.
- Each object may look reachable and valid in code, yet is no longer needed past its TTL/lifecycle.
- Raising `-Xmx` only delays OOM.

Track **entry count, key cardinality, oldest age, and TTL/eviction**. Evaluate whether the data truly needs process-lifetime retention.

### 14.3. Classloader / Metaspace Leaks

A hot-redeploy/plugin system can create classloaders repeatedly; if threads, caches, static registries, or JNI hold references to them, class metadata cannot be unloaded. **Non-heap/Metaspace** charts climb without necessarily increasing heap used correspondingly.

To diagnose:
- `jcmd <pid> VM.classloader_stats`.
- `jcmd <pid> VM.metaspace` depending on build.
- JFR class loading/unloading events.
- Heap dump paths to classloaders/threads if needed.

Do not confuse normal class-loading warm-up with a classloader leak.

### 14.4. Thread / `ThreadLocal` Leaks

Thread pools keep worker threads long-lived. If `ThreadLocal` stores request state without calling `remove()` per lifecycle, worker threads can retain data across requests. Executor queues can also hold lambdas/closures capturing payloads.

Use:

~~~java
// Illustrative snippet inside a task using ThreadLocal:
try {
    requestContext.set(currentRequest);
    handleCurrentRequest();
} finally {
    requestContext.remove();
}
~~~

Do not treat every `ThreadLocal` as a leak; inspect whether values outlive the request, root paths, and pool policies.

## 15. Building Measurement Tables and Reading Controlled Trends

### 15.1. Metric Matrix to Collect

| Group | Metrics | Purpose |
| --- | --- | --- |
| Workload | QPS/RPS, concurrency, latency, active sessions | Explains true memory demand |
| Data sizes | Payload bytes, batch records, active subscriptions | Explains per-request size |
| Queues | Depth, enqueue/dequeue/s, oldest age, dropped | Distinguishes backlog from leak |
| Caches | Size/weight, cardinality, TTL, evictions | Distinguishes cache plateau from unbounded growth |
| JVM heap | `used`, `committed`, `max`, memory pool usage | Distinguishes footprint from capacity |
| GC | Counts/types, before/after occupancy, pauses, allocation stalls | Spots reclaim/headroom trends |
| Allocations | Allocated bytes/s, top allocation sites | Identifies churn, not retention |
| Retention | Histogram, dump retained size, GC root paths | Pinpoints retained objects |
| Native | Direct/mapped pools, NMT, thread count, metaspace | Finds off-heap growth |
| OS/container | RSS, `memory.current`/working set, OOMKill, quota | Classifies infrastructure limits |
| Environment | JDK version, GC, `-Xms`/`-Xmx`, pod replica, traffic pattern | Ensures valid comparisons |

In the same observation window, pair at least one traffic counter with one heap/GC metric. Two dashboards with misaligned time windows produce false conclusions.

### 15.2. Normalizing by Load

Example table (hypothetical numbers):

| Time | Active clients | Requests/s | Heap used after comparable GC | Cache entries | Initial assessment |
| --- | ---: | ---: | ---: | ---: | --- |
| T0 post-warm-up | 100 | 500 | 180 MiB | 10,000 | Baseline |
| T1 peak | 1,000 | 5,000 | 500 MiB | 40,000 | Potentially legitimate from higher load |
| T2 load drops | 100 | 500 | 190 MiB | 11,000 | Near baseline; no leak apparent |
| T3 same load as T2 after 6h | 100 | 500 | 370 MiB | 11,000 | Worth investigating non-cache retention |
| T4 post-fix | 100 | 500 | 195 MiB | 11,000 | Evidence of improvement under same conditions |

**How to conclude:**
- T0→T1 only shows heap rising with workload—**does not prove a leak**.
- T1→T2 shows working set can shrink when load drops.
- T2→T3 is suspicious because load and cache entries are similar while post-GC footprint grew.
- T3→T4 post-fix is partial evidence; still corroborate with object/root evidence and repeat runs.

**Do not assume every GC produces an equivalent after-GC point**: some collectors run concurrently or collect partial heaps. Record exact event/cycle types and sampling conditions.

### 15.3. Phased Load Testing

A reliable measurement protocol:
1. Warm up application, JIT, caches, and connections.
2. Steady-load phase L with fixed data and concurrency.
3. Load 2L or burst phase, measuring expected live state/cache/queue behavior.
4. Return to load L and wait for in-flight work/TTLs per policy.
5. Observe footprint and GC after comparable cycles.
6. Sustain load L long enough to measure retained-size slope over time.
7. Repeat on the post-fix build under identical CPU/heap/GC/JDK.
8. Capture a secured heap dump if an unexplained upward slope persists.

How long "is enough" depends on **request duration, TTLs, queue backlogs, GC cycle timing, and workload**, never a universal 10-second rule.

## 16. Symptoms, Hypotheses, and Verification Steps

| Observation | Possible hypothesis | Verification step |
| --- | --- | --- |
| Heap used tracks active users and drops when users leave | Legitimate working set | Compare post-GC used vs. user/session count and retention paths |
| Heap used climbs steadily with uptime at constant load | Unnecessary retention | Time-series histograms, heap dump, dominator/roots |
| Heap committed stays high while used is low | JVM retaining capacity | Compare used/committed/heap max and GC logs; do not call it a leak |
| RSS grows while heap used and committed stay flat | Native/direct/metaspace/stacks/mmap | NMT, `BufferPoolMXBean`, OS native profiler |
| Frequent GCs yet post-GC trough is stable | High allocation rate / churn | JFR allocation profile; reduce temporary objects if needed |
| Frequent GCs and post-GC footprint climbs under steady load | Retained live growth or GC falling behind | Inspect GC phases, heap roots, backlogs, live set |
| Frequent Full GCs, high old occupancy | Live set near heap limit or retention/fragmentation | Dump, old-gen details, allocation pressure; do not assume leak from Full GC alone |
| Queue depth grows alongside heap used | Producer outpaces consumer | Add capacity/backpressure, bound queues |
| Cache entries grow to cap then stabilize | Legitimate cache warm-up | Check max size/weight, TTL, evictions |
| Cache entries grow forever as unique keys grow | Unbounded cache | Add cap/TTL/eviction, inspect roots |
| Non-heap/Metaspace climbs after redeploy | Classloader retention | `VM.classloader_stats`, class unload/JFR |
| Process OOMKilled while heap used is below max | Insufficient container/native headroom | Inspect RSS/NMT/cgroup memory, native allocations |
| Java heap OOME | Heap cannot satisfy allocation at that moment | Heap dump, GC logs, load, fragmentation/large objects, live set |
| Heap dump top class is `byte[]` | Bytes occupy heap, owner unclear | Dominator tree and paths to GC roots |
| Full GC "fixes" it temporarily, then RAM climbs again | Churn, cache, or leak depending on lifecycle | Check under constant load + roots; never loop `System.gc()` to mask issues |

**Quantifying evidence:** Ideally gather **(a)** metric trends with traffic context, **(b)** heap dump root paths/retained sizes, **(c)** test reproduction, and **(d)** post-fix verification under identical conditions.

## 17. Mistakes to Avoid

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| "RAM up means Java heap leak" | RAM includes native, stacks, code, direct buffers | Separate RSS/heap/non-heap/native |
| "Committed up means live objects up" | Committed is capacity retained by the JVM | Track `used` and reachable/live trends |
| "Used grew for a few minutes = definite leak" | Uncollected garbage, cache warm-up, rising load | Compare equivalent post-GC + traffic |
| "One after-GC sample equals total live set" | Young/concurrent cycles do not trace everything identically | Compare matching GC types/phases; dump when needed |
| "Many GCs = leak" | Could be high allocation churn | Measure allocation rate and retention separately |
| "Few GCs = no leak" | Large heap hides pressure; slow leak accumulates | Check long-term retained slope |
| "Full GC fixes leaks" | GC cannot reclaim reachable garbage | Fix roots/owners/lifecycles and policies |
| "`System.gc()` always immediately empties the heap" | It is only a hint; may be disabled or concurrent | Do not rely on forced GC in production |
| "Allocation stack shows who retains the object" | Allocation site differs from retention root | Heap dump dominators / paths to roots |
| "A single histogram proves a leak" | Lacks baseline and ownership semantics | Repeat and correlate with traffic |
| "Cache growth = leak" | Bounded cache warm-up may be expected | Check caps, TTL, evictions |
| "Unbounded cache is fine because GC handles it" | GC does not collect strongly referenced entries | Add eviction/size caps |
| "Queue growth under load is normal, ignore it" | Backlogs can grow unboundedly and cause OOM | Backpressure/capacity/limits |
| "Heap dumps are safe to share publicly" | Contain secrets/PII/credentials | Access control, encryption, retention |
| "JFR `OldObjectSample` is 100% proof" | Sampling and root context have limits | Verify paths and business lifecycle |
| "Heap dumps are cheap, run at peak anytime" | High impact/large disk/may trigger Full GC | Assess SLO impact; test in staging/canary |
| "NMT tracks all native memory" | Does not track all third-party native allocations | Combine with OS/native profilers |
| "Reading `RSS - heap used = native leak`" | Difference reflects multiple normal regions | Analyze committed/NMT/pools |
| "Increasing `-Xmx` cures a leak" | Only delays unbounded retention | Fix ownership/capacity; size heap sensibly |
| "G1, ZGC, Shenandoah share identical event counts" | Semantics and beans differ | Analyze each collector per its docs |

## 18. Exercises with Answers

**Question 1.** Heap used grew from 200→500 MiB when concurrency jumped 5×. Can we conclude a leak?

**Answer:** No. It could be a legitimate working set. Compare active session/cache/queue counts and post-GC snapshots at matching load levels.

**Question 2.** When load returned to baseline, heap used after an appropriate GC returned near initial levels, yet committed stayed 150 MiB higher. Is that a 150 MiB leak?

**Answer:** Not supported by evidence. `committed` is capacity retained by the JVM; it does not imply retained business objects.

**Question 3.** Load and cache sizes are constant, yet comparable post-GC footprint grows hour by hour. What should you check first?

**Answer:** GC/traffic trends, multi-point histograms, and a heap dump for dominators/GC roots—especially collections/queues/listeners retaining objects past their lifecycle.

**Question 4.** Why does a high allocation rate not imply a leak?

**Answer:** Objects can die quickly and be reclaimed; `allocated bytes/s` measures creation rate, not retained strong references.

**Question 5.** A `static Map` stores user data and never removes entries on logout. Why doesn't GC free them?

**Answer:** The map remains reachable from a static root, keeping entries and values reachable. Remove them at lifecycle end or use TTL/eviction/weak-reference policies as appropriate.

**Question 6.** A queue grew from 100 to 2 million items due to a slow consumer. Can we say "not a memory leak, so no action needed"?

**Answer:** No. Even though items represent pending work, an unbounded queue is a capacity bug that can trigger OOM; add backpressure/caps/recovery policies.

**Question 7.** Does `MemoryMXBean` include direct buffer payloads in heap used?

**Answer:** Not in Java heap payload accounting. Direct memory lives off-heap; `ByteBuffer` wrapper objects may sit on the heap. Inspect `BufferPoolMXBean`, NMT, and OS counters.

**Question 8.** Why is `GCHeapSummary` "After GC" not always the full live set?

**Answer:** Minor/young/concurrent collections and differing accounting points exist. Some unreachable objects may not yet have been full-heap traced/reclaimed in that cycle.

**Question 9.** Looking only at `byte[]` as the top class in a histogram, do you know which root caused the leak?

**Answer:** Not yet. Use a heap dump, retained size, and paths to GC roots to find the owning collection or closure holding those arrays.

**Question 10.** Should `jcmd <pid> GC.heap_dump` be run every second in production?

**Answer:** No. It has high impact, produces huge dumps, and can expose secrets; use it selectively under clear timing and policy controls.

**Question 11.** After one `System.gc()` call, used did not drop. Does that prove a leak?

**Answer:** No. `System.gc()` is a hint, may be disabled, or the collector may run concurrently; inspect logs/cycles and root evidence.

**Question 12.** RSS grows while heap used stays flat. What should you inspect?

**Answer:** Committed heap, direct/mapped buffer pools, non-heap/Metaspace, thread stacks, NMT, OS-native allocations, and cgroup memory limits.

**Question 13.** A service uses an LRU cache capped at 50,000 entries; after 1 hour of warm-up it reaches 49,800 and stays flat. Is that sufficient evidence of a leak?

**Answer:** No. That looks like normal bounded cache operation. Check eviction/TTL/weight and RAM/SLO impact before changing anything.

**Question 14.** A root object has 100 MiB retained size, representing an active user session. Is it automatically a leak?

**Answer:** No. Retained size only shows ownership; you must prove the session/object is no longer needed yet remains retained.

**Question 15.** After fixing an unsubscribed listener bug, retained subscriptions stay flat under constant load and post-GC heap stabilizes. How do you assess this?

**Answer:** Good evidence for the fix, especially when corroborated by dump/root paths and identical reproduction runs. Continue monitoring long enough to avoid premature conclusions.

## 19. Practical Operations Checklist

- [ ] Identified exactly which metric is growing: heap used, committed, max, non-heap, direct, RSS, or cgroup.
- [ ] Collected timestamp-aligned time series for concurrency, RPS, active sessions, cache entries, queue depth, and batch sizes.
- [ ] Established a post-warm-up baseline with clear workload and GC/JDK/heap settings.
- [ ] Compared samples **after matching GC types/phases** or via heap dump analysis, rather than mixing arbitrarily.
- [ ] Checked for traffic increases, deployments, JVM patches, cache/TTL/size config changes, autoscaling, and data-shape shifts.
- [ ] Identified which objects/collections hold bytes, along with retained size and GC roots.
- [ ] Avoided repeated `System.gc()` calls as a "cure" for memory leaks.
- [ ] Planned for pauses, disk, permissions, and data privacy when using `jcmd`/heap dumps.
- [ ] Checked NMT/direct pools/OS metrics before raising heap when suspecting native growth.
- [ ] Added backpressure/TTL/eviction/capacity plans when valid caches or queues exceed capacity.
- [ ] Verified fixes with load tests under identical conditions + post-fix histograms/dumps/GC trends.
- [ ] Built alerts using live-heap trends and suitable windows/thresholds rather than RSS/committed alone.

## 20. Key Takeaways

- **Java memory leak:** Objects that remain reachable yet are no longer needed by the business lifecycle.
- **Load-driven heap growth:** Active working sets/sessions/caches/queues can legitimately grow.
- **Committed heap growth is not a leak:** The JVM may retain memory for reuse after used/live shrinks.
- **After-GC trends are useful with context:** GC type, phase, traffic, collector, and warm-up all matter.
- **High allocation differs from high retention:** Heavy churn can pressure GC without leaking.
- **Histograms find classes; dumps/dominators/roots find owners:** Prove objects are no longer needed.
- **RSS rising while heap is flat:** Investigate native/direct/Metaspace/threads rather than forcing a Java heap leak diagnosis.
- **Measure by load and over time**, locate the root, and fix the lifecycle rather than treating unbounded retention by endlessly raising heap.

## 21. Current Official Documentation

- [Oracle Java SE 25 — Troubleshoot Memory Leaks: histograms, heap dumps, JFR, and GC roots](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshooting-memory-leaks.html)
- [Oracle Java SE 25 — Diagnostic Tools: jcmd, JMC, native memory tracking](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 25 — `jcmd` command: GC.class_histogram, GC.heap_dump, VM.native_memory](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Oracle Java SE 25 — `MemoryUsage` (used, committed, max)](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html)
- [Oracle Java SE 25 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Oracle Java SE 25 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
- [Oracle Java SE 25 — `BufferPoolMXBean` for direct/mapped](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/BufferPoolMXBean.html)
- [Oracle Java SE 25 — JFR `Recording` and `RecordingFile`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Oracle Java SE 25 — G1 GC Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html)
- [OpenJDK — JDK Flight Recorder](https://openjdk.org/projects/jmc/)
