# Distinguishing Allocation Rate from Retained Data (Heap Profiling — Java 11)

**Heap profiling** in Java addresses two different questions: **(1) how fast are objects being allocated?** and **(2) which objects are still being retained on the heap?** An application can create gigabytes of temporary objects every minute while heap occupancy after GC remains stable; another application may allocate very little per second yet continuously hold references, causing the live heap to grow without bound.

**A high allocation rate does not by itself prove a memory leak. Growing retained heap does not imply a high allocation rate either.** To optimize properly, you need to know whether you are dealing with **object churn/GC pressure** or **retention/a leak**.

This lesson belongs to the **Heap profiling** series, **Java 11** module, and uses only APIs and tools still appropriate on modern JDKs: **Java Flight Recorder (JFR)**, **JDK Mission Control**, `jcmd`, GC unified logging, the public `ThreadMXBean` extension, and **Eclipse Memory Analyzer (MAT)**. Three complete Java programs are compiled with `javac --release 11`; none rely on deprecated profilers or JVM options.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish allocated bytes, allocation rate, live heap, retained size, shallow size, committed heap, and RSS.
2. Compute allocation rate from two counters and a time interval.
3. Read sawtooth heap graphs, especially the **after-GC baseline**.
4. Understand GC roots, dominator trees, and paths to GC roots.
5. Use Java 11 JFR to find allocation sites and old-object samples without mistaking sampling for a full census.
6. Use `ThreadMXBean`, `jcmd GC.class_histogram`, and `GC.heap_dump` within their proper scope.
7. Run programs demonstrating temporary allocations versus static-cache retention.
8. Distinguish metric increases caused by warmup/traffic/valid caching from real leaks.
9. Know the overhead, security, and reliability limitations of heap dumps/JFR.
10. Design multi-point comparison experiments to determine root causes.

## 2. Measurement Concepts to Keep Separate

| Metric | Unit | Question Answered | What It Cannot Tell You |
| --- | --- | --- | --- |
| **Allocated bytes** | B | Total bytes ever allocated during the period | How many bytes are still alive |
| **Allocation rate** | B/s, MB/s | Rate of new object creation | Whether there is a leak |
| **Heap used** | B | Heap in use at a point in time | Includes only objects surviving after GC |
| **Live set** | B | Data still reachable from GC roots at a point in time | Total bytes ever allocated |
| **Shallow size** | B/object | Size of the object itself including header/fields/alignment | Size of the graph it holds |
| **Retained size** | B/object or group | How much memory becomes unreachable if the retaining object/group is removed | Sum of all referenced objects if shared references exist |
| **Heap committed** | B | Heap capacity committed by the JVM from the OS | Live heap |
| **Max heap** | B | Maximum Java heap limit, e.g. `-Xmx256m` | Total process RAM |
| **RSS** | B | Physical memory of the process/container | Java heap alone |
| **GC pause/frequency** | ms, times/s | Collection cost | Who is holding objects |
| **Class histogram** | instances/bytes | Objects present by class at snapshot | Allocation rate or retaining root |

**Do not take a metric named "allocated" from profiler A and directly subtract a heap snapshot from tool B** if their sampling models, timestamps, units, and scopes differ.

### Formulas

```text
Allocation rate (B/s)
    = (allocatedBytes(t2) - allocatedBytes(t1))
      / (t2 - t1)

Example: 500 MB allocated in 10 s -> 50 MB/s.

Live-set growth rate (approximate)
    = (liveBytes(t2) - liveBytes(t1))
      / (t2 - t1)
```

For live-set growth, measure at **two comparable post-GC points**, control the workload, and note that the system may still be warming up or changing user counts. Heap used before a GC is not identical to live objects after GC.

## 3. High Allocation, Low Retention

Consider an application totaling 6 GB of allocations in one minute, while live heap stays stable at 20 MB:

```text
Cumulative allocation: 0 GB ----------------> 6 GB

Heap used:
100 MB  /\     /\     /\     /\     /\
       /  \   /  \   /  \   /  \   /  \
 20 MB    \_/    \_/    \_/    \_/    \_

          After each GC, live baseline is near 20 MB.
```

**There is no evidence of a memory leak**, because most temporary objects became unreachable and were reclaimed by GC. Even so, a high allocation rate can:
- Cause young GCs to occur frequently.
- Increase CPU usage and memory bandwidth.
- Increase latency on hot paths.
- Indicate code creating many temporary arrays, boxing, intermediate JSON/strings, or single-use objects.

**Approach:** use allocation flame graphs/JFR to find call stacks and optimize temporary structures when supported by data. Do not blindly apply object pooling everywhere: pooling can keep objects alive longer and increase retained heap.

## 4. Slow Allocation, Continuous Retention

A cache without eviction might add only 100 KB per second and never drop references. After several hours, live heap grows even though the allocation rate is modest:

```text
GC root
   |
   v
static Map<String, Payload> cache
   +--> entry A --> payload
   +--> entry B --> payload
   +--> entry C --> payload
   ...
No TTL / max size / cleanup
   |
   v
Objects remain reachable, GC cannot reclaim them
```

In Java, a **logical memory leak** is usually **objects no longer needed by business logic that still have strong references**. The GC has no way of knowing a cache entry has lost value; it only checks reachability.

Common causes:
- Unbounded static `Map`/`List`.
- Queues that only enqueue without draining or backpressure.
- Session/connection contexts that never expire.
- Listeners/subscribers/callbacks not unregistered.
- `ThreadLocal` data not cleaned up with lifecycle.
- Executor tasks holding request context.
- Class loaders not released due to external registries/threads/references.

**Not every long-lived object is a leak.** Bounded caches, active sessions, and immutable reference data can be valid retention.

## 5. Reading Post-GC Heap and Avoiding Warmup Confusion

Normal heap used rises and falls in a **sawtooth** pattern. Look at points **after** GC during comparable load phases.

| Trend | Initial Interpretation |
| --- | --- |
| Heap used rises then drops, after-GC stable | Many temporary allocations; may be normal |
| High allocation rate, frequent GC, after-GC stable | Allocation pressure, not a leak |
| After-GC rises over time despite steady workload | More live objects; find retaining owners |
| Heap committed increases, after-GC used stable | JVM keeping capacity; not a leak |
| RSS/container memory rises, Java heap stable | Likely native/off-heap memory |
| Old-gen used high under heavy workload | Possibly valid long-lived data |

Comparing one measurement right at startup against peak traffic **is not enough**. The JVM may lazily load classes, warm caches, increase session counts, JIT compile, and adjust heap capacity. **A rising post-GC baseline** is an investigation signal, not a diagnosis on its own.

### RSS Is Not Java Heap

Process RSS also includes thread stacks, direct buffers, metaspace, JIT code cache, mapped files, and JNI/native allocations. If RSS grows while live heap stays flat, investigate off-heap memory instead of simply increasing `-Xmx`.

## 6. GC Roots, Shallow Size, Retained Size

**GC roots** are starting points that determine object reachability: e.g., active static fields, active thread stacks, JNI handles, and JVM-managed runtime structures.

**Shallow size** is the memory of an object itself. For `byte[8192]`, 8192 is only the **payload length**; the actual heap object also has an array header and alignment. Exact size depends on architecture, JVM, and settings.

**Retained size** is the size of objects that would become unreachable if the retaining object/group were removed from the reference graph. Example:

```text
GC root
   |
   v
Cache manager (small shallow)
   |
   v
HashMap / entries
   +--> byte[10 MB]
   +--> byte[12 MB]
   +--> byte[ 8 MB]

Retained size of the cache can be very large.
```

**Note on shared references:** if an object is also held by another root, removing the cache will not make it unreachable; retained size is not simply the sum of all references inside the cache. The **Dominator Tree** in MAT uses dominator relationships to compute the regions an object/group is responsible for keeping alive.

**Paths to GC Roots** help answer:
- Which static registry, `ThreadLocal`, queue, or callback holds the object?
- Does that path make sense for the business lifecycle?
- Will removing/unregistering/canceling at the right place eliminate the reference?

**Allocation site answers "where was the object created?"; root path answers "why is the object still alive?".**

## 7. JFR Events in Java 11

| Java 11 Event | Purpose | Limitation |
| --- | --- | --- |
| `jdk.ObjectAllocationInNewTLAB` | Allocation when a thread gets a new TLAB; includes class/stack when enabled, `allocationSize`, `tlabSize` | **Not 1 event per new object** |
| `jdk.ObjectAllocationOutsideTLAB` | Allocation outside TLAB, with class, stack, `allocationSize` | Does not imply retention |
| `jdk.ThreadAllocationStatistics` | Per-thread allocated bytes info | Does not give live heap |
| `jdk.GCHeapSummary` | Heap usage around GC phases | No reference graph |
| `jdk.GarbageCollection` | GC activity/pause | Does not list every object |
| `jdk.OldObjectSample` | Samples of long-lived objects, may include allocation stack/root path | Sampling, not a full heap snapshot |

**Version distinction:** `jdk.ObjectAllocationSample` is a sampling mechanism in **JDK 16+**; do not treat it as a Java 11 event.

### TLAB Sampling Is Not All Allocations

**TLAB (Thread-Local Allocation Buffer)** is a small region reserved per thread for fast object creation. When a TLAB fills up, the thread acquires a new one. `ObjectAllocationInNewTLAB` records **allocation points tied to acquiring a new TLAB**, not every `new` inside the TLAB.

- `allocationSize` is the size of the object recorded in the event, not all allocated bytes.
- `tlabSize` describes the associated TLAB region, which can help profilers estimate total allocation pressure.
- The sum of recorded `allocationSize` **is not total allocated bytes**.
- An outside-TLAB event does not mean an object is leaked.
- Absence of samples does not prove zero allocations.

`OldObjectSample` targets long-lived objects and can record allocation site, age, and path-to-GC-roots when properly configured. It is also sampling-based: to analyze **exact retained size for a snapshot**, you need a heap dump/object graph.

## 8. Running JFR and Reading TLAB Allocation Events

Use only when authorized to inspect the process and collect diagnostics:

```sh
jcmd -l
jcmd <PID> JFR.start name=HeapProfile settings=profile duration=60s filename=alloc.jfr
jcmd <PID> JFR.check
```

Replace `<PID>` with the actual PID. `profile` can incur higher overhead than `default`, suitable for time-boxed investigations. To dump before completion:

```sh
jcmd <PID> JFR.dump name=HeapProfile filename=alloc-snapshot.jfr
```

To stop the recording:

```sh
jcmd <PID> JFR.stop name=HeapProfile
```

Read allocation events from the generated file:

```sh
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB alloc.jfr
```

Whether events appear depends on JFC settings, runtime, and workload. Do not assume the file always has data, and do not read `jfr print` as an exact allocation total if it only displays sampled events.

## 9. `jcmd` and Heap Dumps When Suspecting Retention

### Class Histogram

```sh
jcmd <PID> GC.class_histogram
```

This is a **snapshot of instances and bytes by class**, not an allocation rate. Classes like `byte[]` and `java.lang.String` appearing at the top can be completely normal. Find retaining owners via a heap dump if needed.

**Impact:** this can be an expensive operation causing pauses proportional to heap size. Using `-all` includes **unreachable objects**, so it must not be treated as a pure live snapshot.

### HPROF Heap Dump

```sh
jcmd <PID> GC.heap_dump heap-snapshot.hprof
```

Per Java 11 tooling documentation, a heap dump has **high impact** and by default may trigger a **full GC** unless `-all` is used. HPROF files can be very large and contain tokens, credentials, request data, and PII.

Run only when authorized. Restrict file permissions, choose secure paths, ensure sufficient disk space, pick a low-impact time, never upload externally without approval, and enforce secure retention/deletion. Do not use `-all` and conclude every object in the dump is alive.

### MAT Dominator Tree

In Eclipse Memory Analyzer:
1. Open the HPROF from a trusted source.
2. Inspect the class histogram and **Dominator Tree**.
3. Locate objects/groups with large retained size.
4. Inspect **Paths to GC Roots** for suspicious payloads.
5. Check the cache/lifecycle of the retaining owner.
6. Re-capture a snapshot under identical load after fixing to verify.

### JFR Old Object Sample and GC Roots

You can request root paths when dumping JFR during a suspected leak:

```sh
jcmd <PID> JFR.dump name=HeapProfile filename=retention.jfr path-to-gc-roots=true
jfr print --events jdk.OldObjectSample retention.jfr
```

`path-to-gc-roots=true` can cause significant overhead/pauses. Use only when authorized and genuinely necessary; check JVM flags with `jcmd <PID> help JFR.dump`. Absence of `OldObjectSample` in the file **does not rule out a memory leak**.

### Unified GC Logging

Java 11 supports `-Xlog`:

```sh
java -Xmx256m -Xlog:gc*,gc+heap=debug:file=gc.log:time,uptime,level,tags MyApp
```

`MyApp` is a compiled application class name; this is an illustrative command. Use GC logs to inspect after-GC used, frequency/pauses, and correlate with workload. Do not treat flat heap committed or RSS as a GC failure.

## 10. Example 1 — Allocating 16.45 MB Payload While Retaining 0.40%

The program creates **2,000 temporary `byte[8192]` arrays** and **8 `byte[8192]` arrays held by a cache**. It counts **logical payload bytes**, not actual heap overhead or retained size.

Create file **`AllocationRetentionDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class AllocationRetentionDemo {
    private static final int BLOCK_SIZE = 8 * 1024;
    private static final int TEMPORARY_BLOCKS = 2_000;
    private static final int RETAINED_BLOCKS = 8;
    private static final List<byte[]> CACHE = new ArrayList<>();
    private static volatile byte[] escape;

    private static long allocateTemporary() {
        long payloadBytes = 0;
        for (int i = 0; i < TEMPORARY_BLOCKS; i++) {
            byte[] block = new byte[BLOCK_SIZE];
            block[0] = (byte) i;
            escape = block;
            payloadBytes += block.length;
        }
        escape = null;
        return payloadBytes;
    }

    private static long retain() {
        for (int i = 0; i < RETAINED_BLOCKS; i++) {
            byte[] block = new byte[BLOCK_SIZE];
            block[0] = (byte) i;
            CACHE.add(block);
        }
        long bytes = 0;
        for (byte[] block : CACHE) {
            bytes += block.length;
        }
        return bytes;
    }

    public static void main(String[] args) throws InterruptedException {
        if (args.length > 1 ||
                (args.length == 1 && !args[0].equals("--pause"))) {
            throw new IllegalArgumentException(
                    "Usage: java AllocationRetentionDemo [--pause]");
        }
        long temporaryPayloadBytes = allocateTemporary();
        long retainedPayloadBytes = retain();
        long totalPayloadBytes = temporaryPayloadBytes + retainedPayloadBytes;

        System.out.println("Temporary blocks allocated: " + TEMPORARY_BLOCKS);
        System.out.println("Temporary payload bytes: " +
                temporaryPayloadBytes);
        System.out.println("Total payload bytes allocated: " +
                totalPayloadBytes);
        System.out.println("Retained entries before clear: " +
                CACHE.size());
        System.out.println("Retained payload bytes before clear: " +
                retainedPayloadBytes);
        System.out.printf(Locale.ROOT,
                "Retained-to-allocated payload ratio: %.2f%%%n",
                100.0 * retainedPayloadBytes / totalPayloadBytes);

        if (args.length == 1) {
            System.out.println("Inspect live phase, PID: " +
                    ProcessHandle.current().pid());
            Thread.sleep(20_000);
        }

        CACHE.clear();
        System.out.println("Retained entries after clear: " +
                CACHE.size());
        if (args.length == 1) {
            System.out.println("Inspect cleared phase, PID: " +
                    ProcessHandle.current().pid());
            Thread.sleep(20_000);
        }
    }
}
```

Compile/run:

```sh
javac --release 11 -encoding UTF-8 AllocationRetentionDemo.java
java -Xmx128m AllocationRetentionDemo
```

**Exact stdout (without `--pause`):**

```text
Temporary blocks allocated: 2000
Temporary payload bytes: 16384000
Total payload bytes allocated: 16449536
Retained entries before clear: 8
Retained payload bytes before clear: 65536
Retained-to-allocated payload ratio: 0.40%
Retained entries after clear: 0
```

**Explanation:**
- `escape` is a volatile reference so allocations have an observable effect; each new assignment overwrites the old reference and finally assigns `null`.
- `CACHE` is a `static final List`. `final` fixes only the reference to the `List`; its contents remain mutable and hold strong references to 8 arrays.
- Total generated payload is `16,449,536`, while payload in the cache is `65,536`. This is a **logical payload ratio**, not the retained heap computed by a dominator tree.
- `CACHE.clear()` drops the retaining path, but does not force the JVM to immediately GC or return committed heap to the OS.

**Observing live and cleared phases:** run:

```sh
java -Xmx128m AllocationRetentionDemo --pause
```

The program prints its PID and pauses for ~20 seconds while the cache holds data, then calls `CACHE.clear()` and pauses another 20 seconds. Use another terminal to run `jcmd <PID> GC.class_histogram` if desired. Do not expect the histogram to have exactly 8 byte arrays, since the JVM and libraries hold other arrays as well. To find an array's reference path, use a heap dump/MAT.

## 11. Example 2 — `ThreadMXBean` Counts Allocation, Not Retention

Java 11 includes the public management extension `com.sun.management.ThreadMXBean` (`jdk.management` module). When supported and enabled, `getThreadAllocatedBytes(threadId)` returns **an approximation of cumulative heap bytes allocated by the thread**.

Do not use `getTotalThreadAllocatedBytes()` in Java 11 exercises because that API was added later. This is a public extension API, yet not every JVM vendor is guaranteed to support the corresponding statistics feature.

Create file **`ThreadAllocationCounterDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public final class ThreadAllocationCounterDemo {
    private static volatile byte[] sink;

    private static long performAllocations() {
        long payload = 0L;
        for (int i = 0; i < 1_000; i++) {
            byte[] array = new byte[16 * 1024];
            array[0] = (byte) i;
            sink = array;
            payload += array.length;
        }
        sink = null;
        return payload;
    }

    public static void main(String[] args) {
        java.lang.management.ThreadMXBean standard =
                ManagementFactory.getThreadMXBean();
        if (!(standard instanceof ThreadMXBean)) {
            System.out.println("Thread allocation counter: unsupported");
            return;
        }
        ThreadMXBean extended = (ThreadMXBean) standard;
        if (!extended.isThreadAllocatedMemorySupported()) {
            System.out.println("Thread allocation counter: unsupported");
            return;
        }
        if (!extended.isThreadAllocatedMemoryEnabled()) {
            extended.setThreadAllocatedMemoryEnabled(true);
        }
        long id = Thread.currentThread().getId();
        long before = extended.getThreadAllocatedBytes(id);
        long logicalPayload = performAllocations();
        long after = extended.getThreadAllocatedBytes(id);

        if (before < 0 || after < 0) {
            System.out.println("Thread allocation counter: unavailable");
            return;
        }

        System.out.println("Logical payload bytes: " + logicalPayload);
        System.out.println("Measured allocation positive: " +
                (after > before));
        System.out.println("Measured count is cumulative: true");
        System.out.println("Retained byte count known from counter: false");
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 ThreadAllocationCounterDemo.java
java ThreadAllocationCounterDemo
```

**Stdout when the test JVM supports the counter:**

```text
Logical payload bytes: 16384000
Measured allocation positive: true
Measured count is cumulative: true
Retained byte count known from counter: false
```

On runtimes without support, the program may print `Thread allocation counter: unsupported` or `unavailable` and exit.

**Why do raw allocated bytes differ from logical payload?** Because of object headers, alignment, and thread allocations outside the loop. The counter is JVM-approximated and does not decrease after GC. To calculate rate, take `(after - before) / elapsedSeconds` on the same thread over a valid measurement interval; **do not** use counter deltas to infer live heap.

## 12. Example 3 — 15,000 Allocations Yet JFR Records Only a Few Events

This program uses `jdk.jfr.Recording` to enable two Java 11 JFR events, allocates **15,000 `byte[2048]` arrays**, and reads the recording.

Create file **`JfrAllocationProbeDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class JfrAllocationProbeDemo {
    private static volatile byte[] escape;

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("allocation-profile-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable("jdk.ObjectAllocationInNewTLAB")
                        .withStackTrace();
                recording.enable("jdk.ObjectAllocationOutsideTLAB")
                        .withStackTrace();
                recording.start();

                for (int i = 0; i < 15_000; i++) {
                    byte[] block = new byte[2048];
                    block[0] = (byte) i;
                    escape = block;
                }
                escape = null;
                recording.stop();
                recording.dump(file);
            }

            long inTlab = 0;
            long outsideTlab = 0;
            long reportedAllocationSize = 0;
            try (RecordingFile reader = new RecordingFile(file)) {
                while (reader.hasMoreEvents()) {
                    RecordedEvent event = reader.readEvent();
                    String name = event.getEventType().getName();
                    if ("jdk.ObjectAllocationInNewTLAB".equals(name)) {
                        inTlab++;
                        reportedAllocationSize +=
                                event.getLong("allocationSize");
                    } else if ("jdk.ObjectAllocationOutsideTLAB".equals(name)) {
                        outsideTlab++;
                        reportedAllocationSize +=
                                event.getLong("allocationSize");
                    }
                }
            }
            System.out.println("JFR file exists: " +
                    Files.isRegularFile(file));
            System.out.println("New-TLAB allocation records: " + inTlab);
            System.out.println("Outside-TLAB allocation records: " +
                    outsideTlab);
            System.out.println("Sum of recorded allocationSize: " +
                    reportedAllocationSize);
            System.out.println("Count/size represents all allocations: false");
            System.out.println("Retained heap known from these records: false");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 JfrAllocationProbeDemo.java
java JfrAllocationProbeDemo
```

**An observed stdout:**

```text
JFR file exists: true
New-TLAB allocation records: 16
Outside-TLAB allocation records: 0
Sum of recorded allocationSize: 33024
Count/size represents all allocations: false
Retained heap known from these records: false
```

**The numbers 16, 0, and 33,024 are not fixed across JVMs/runs.** They are from a single test run; record counts also depend on TLAB size, GC, runtime, threads, and settings.

The loop creates **15,000 × 2,048 = 30,720,000 payload bytes**, yet JFR records only a few TLAB-related allocation points. The sum of `allocationSize` in **observed events** does not equal total allocations, and these events do not reveal which objects remain alive. Distinguish JFR sampling from the cumulative counter of `ThreadMXBean`, or from a heap dump.

## 13. Comparing Three Views of an Application

| Tool | What Is Visible? | Question to Use It For |
| --- | --- | --- |
| JFR allocation events/flame graph | Sampled/estimated allocation sites and threads | Which code creates too many temporary objects? |
| `ThreadMXBean` | Approximate cumulative allocated bytes per thread | Which thread creates heavy allocations in the measurement interval? |
| GC logs/JFR heap summaries | Heap/GC over time | Is the post-GC live baseline rising? |
| `jcmd GC.class_histogram` | Snapshot object counts and bytes by class | Which classes are numerous/large right now? |
| MAT Dominator Tree | Largest retained-size objects/groups | Who holds the largest share of heap? |
| MAT Paths to GC Roots | Reference chain to root | Why is the object not reclaimed by GC? |
| JFR `OldObjectSample` | Some long-lived objects | Are there suspicious candidates worth deeper investigation? |

If an **allocation flame graph** highlights `StringBuilder` while **post-GC heap is stable**, investigate object churn/CPU/GC. If a `static Map` allocates rarely yet has **2 GB retained size**, investigate the Map's lifecycle/eviction rather than only optimizing where objects are created.

## 14. Workflow for Investigating a Memory Issue

**Step 1 — Identify the problem type.** Is heap used rising after GC, is GC frequency high, or is RSS growing outside the heap? Do not apply one fix to all three.

**Step 2 — Record environment and load.** Capture JDK/vendor, GC mode, `-Xmx`, container limit, request rate, active sessions, queue depth, cache size, and workload phase.

**Step 3 — Measure allocation rate if churn is suspected.** Use JFR, inspect class/thread/call stacks, and correlate with GC pauses and latency. Optimize temporary array creation, repeated serialization, boxing, or debug formatting when backed by evidence.

**Step 4 — Measure live baseline if a leak is suspected.** Observe multiple post-GC points under comparable load. If the baseline rises persistently, take an authorized histogram/heap dump and analyze dominators/paths-to-roots.

**Step 5 — Find the retaining owner and check validity.** Does the cache have bounds/TTL, are listeners unregistered, does the queue have backpressure, do sessions expire, are `ThreadLocal`s cleaned up, and are class loaders cleared on lifecycle end?

**Step 6 — Fix the right place.** Fix cache/queue/lifecycle if leaking, or reduce temporary allocations if facing GC pressure. **Do not increase `-Xmx` by default** — that may only delay OOM.

**Step 7 — Re-measure under identical load.** Compare allocation rate, after-GC heap, GC pauses, retained size, and response latency. Do not use a single `System.gc()` call as a definitive test; it does not guarantee immediate GC or returning physical memory to the OS.

## 15. Risks and Operational Notes

- **JFR `profile`:** has higher overhead than `default` depending on workload; time-box it.
- **Histogram/heap dump:** high impact on large heaps; plan ahead before running in production.
- **Path-to-GC-roots:** can cause pauses similar to heavy GC work; use only when truly necessary.
- **HPROF:** contains raw memory, potentially tokens, passwords, and PII; share only with authorized personnel.
- **`RecordingFile.readAllEvents`:** avoid on very large files; prefer streaming via `hasMoreEvents`/`readEvent`.
- **JFR sampling:** absence of samples does not prove absence of a leak.
- **Native memory:** heap tools do not adequately measure direct buffers, native libraries, or thread stacks; use suitable tools. NMT is meaningful only when properly enabled.
- **Data structures:** object pooling/caches can hold references longer and increase retained heap; enforce bounds.
- **GC and JIT:** actual byte figures are implementation-dependent; distinguish deterministic loop stdout from non-deterministic profiler counters.
- **Production data:** apply access controls, encryption at rest, retention limits, and diagnostic cleanup procedures.

## 16. Common Mistakes

1. **"Allocated 2 GB means the heap is still holding 2 GB."** False: temporary data may have been GC'd.
2. **"High allocation rate = leak."** False: need live heap/GC roots.
3. **"Low allocation rate = no leak."** False: a slowly growing cache can leak.
4. **"Heap used rose once = leak."** False: could be pre-GC or warmup.
5. **"Heap committed/RSS didn't drop so GC failed."** False: committed and RSS are not the live set.
6. **"High old gen means leak."** False: valid long-lived objects exist.
7. **"`byte[].length` equals exact heap size."** False: headers/alignment apply.
8. **"Retained size is the sum of all references in a collection."** False if objects have paths from other roots.
9. **"A TLAB event is recorded for every `new` object."** False: only sampling/TLAB-related points.
10. **"Summing `allocationSize` from JFR gives total app bytes."** False: samples are not a census.
11. **"No `OldObjectSample` means no leak."** False: sampling can miss it.
12. **"`ThreadMXBean` gives retained heap."** False: only an allocated counter.
13. **"`GC.class_histogram` gives root paths."** False: requires heap dump/object graph.
14. **"Memory dumps don't affect performance."** False: can trigger stop-the-world/full GC.
15. **"Heap dumps are safe to share with anyone."** False: often contain sensitive data.
16. **"`jdk.ObjectAllocationSample` is a Java 11 event."** False: that event appeared in newer JDKs.
17. **"Increasing `-Xmx` fixes a memory leak."** Often only delays it.
18. **"Optimize allocation by pooling every object."** Pooling can increase retention and complexity.
19. **"One snapshot is enough to prove a leak."** False: requires time series and comparable workload.
20. **"An Object Allocation sample shows who is retaining the object."** False: requires GC-root paths and retained-size analysis.

## 17. Practice Exercises

### Exercise 1 — Formula
An app allocates 1,200 MB in 20 seconds. Compute the allocation rate. If after-GC live heap only rises by 2 MB, is that enough to conclude a leak?

### Exercise 2 — Temporary vs Retained
Run `AllocationRetentionDemo.java`. Why is total payload 16,449,536 bytes while the cache holds 65,536 bytes? Why might retained heap size reported by MAT differ?

### Exercise 3 — Live and Cleared
Run the demo with `--pause` and take histograms before/after `CACHE.clear()` using `jcmd`. Why might the overall `byte[]` count not drop by exactly 8? If you need to confirm the reference owner, which tool do you use?

### Exercise 4 — Thread Counter
Run `ThreadAllocationCounterDemo.java`. Compare logical payload with the counter and explain headers/alignment. Why does the counter not decrease after GC?

### Exercise 5 — JFR TLAB
Run `JfrAllocationProbeDemo.java`. Compare 15,000 allocations with the observed event count; why must you not take the sum of `allocationSize` as total allocated bytes?

### Exercise 6 — Leak or GC Pressure?
JFR shows string builders creating massive temporary objects while after-GC heap remains stable for an hour. What do you prioritize optimizing, and which CPU/GC metrics should you monitor?

### Exercise 7 — Retained Cache
A `ConcurrentHashMap` has a small shallow size but retains 1.2 GB, with keys growing unboundedly. Propose checking paths to roots, eviction/TTL, and re-measuring after the fix.

### Exercise 8 — Rising RSS
Container RSS rises while heap after GC is stable. List native/off-heap components to investigate and why `-Xmx` should not be increased by default.

### Exercise 9 — Diagnostic Safety
Write a procedure for capturing HPROF in production covering access permissions, pause planning, disk budget, encryption, retention period, and data deletion.

### Completion Checklist

- [ ] Distinguish allocation history, allocation rate, and live/retained heap.
- [ ] Understand shallow size, retained size, dominators, and GC-root paths.
- [ ] Do not treat sampled JFR TLAB events as all allocations.
- [ ] Know `jdk.ObjectAllocationSample` is not a Java 11 event.
- [ ] Use `ThreadMXBean` appropriately for allocated bytes.
- [ ] Read after-GC baselines under comparable loads.
- [ ] Distinguish allocation hotspots from retaining owners.
- [ ] Run the 3 Java 11 examples and distinguish deterministic stdout from non-deterministic counts.
- [ ] Know when to use JFR, `jcmd`, MAT, and GC logs for the right question.
- [ ] Never capture or distribute heap dumps without proper controls.

## 18. Official and Still-Applicable References

1. [Oracle Java 11 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshoot-performance-issues-using-jfr.html): JFR, TLAB allocation pressure, and GC.
2. [Oracle Java 11 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshooting-memory-leaks.html): long-lived objects, JMC, `OldObjectSample`, and paths to GC roots.
3. [Oracle Java 11 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html): `jcmd`, heap dump, class histogram, JFR.
4. [Oracle Java 11 — jcmd](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html): commands and impact.
5. [Java SE 11 — com.sun.management.ThreadMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): measuring allocated bytes per thread.
6. [Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): configuring and dumping JFR from Java.
7. [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): streaming reading of recordings.
8. [OpenJDK 11 JFR Event Catalog](https://sap.github.io/jfrevents/11.html): event names and metadata.
9. [Eclipse MAT — Finding Memory Leak](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/reference/findingmemoryleak.html): Dominator Tree/Leak Suspects/GC roots.
10. [Eclipse MAT — Configuration](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/tasks/configure_mat.html): resources when analyzing large HPROF files.
11. [Java SE 11 — java and -Xlog](https://docs.oracle.com/en/java/javase/11/tools/java.html): GC unified logging.
12. [Java SE 25 — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): tool still supported on modern JDKs.

**Summary:** allocation profiling answers "how many objects does the code create and where?", while retention analysis answers "who is holding objects so GC cannot reclaim them?". Use **JFR/`ThreadMXBean`** for allocation rate and **GC time series/heap dump/MAT** for live heap, retained size, and paths to GC roots. Both require data over time and suitable workloads; never conclude a leak from a single number.
