# Heap Dumps, Allocation Profiling, and Finding Memory Leaks in Java 27

A Java process may grow in memory after hours of operation, trigger GC more frequently, suffer higher latency, or terminate with `OutOfMemoryError`. However, **rising memory does not automatically mean a memory leak**: the JVM may simply be expanding the heap, the application may be handling higher load, caches may be filling as designed, or memory growth may sit outside the Java heap.

To diagnose accurately, answer three **separate** questions:

1. **Which memory is growing?** Java heap, metaspace, direct/native memory, or overall process resident memory?
2. **Which objects are still retained?** Heap dumps, GC roots, and retained heap identify objects or structures keeping long-lived data alive.
3. **Which objects are being allocated heavily?** Allocation profiling—especially via Java Flight Recorder (JFR)—pinpoints code sites creating objects and allocation cost.

This lesson belongs to the **Diagnostics and Performance** chapter of **Java 27 and Related Knowledge** (`JAVA_VERSION_JAVA27`). It uses current Java tools and APIs, such as `jcmd`, `jfr`, Java Flight Recorder, `java.lang.management`, Eclipse Memory Analyzer (MAT), and Java Mission Control (JMC). Historically popular tools that are no longer preferred choices are not used as primary workflows.

> **Data safety:** Heap dumps and JFR files can contain user data, auth tokens, business data, and internal paths. Write/read these files only in authorized environments with proper permissions, retention limits, and deletion procedures.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **heap usage**, **committed heap**, **RSS**, **native memory**, **metaspace**, and **direct buffers**.
- Explain memory leaks in a garbage-collected application.
- Distinguish **allocation rate** from **object retention**; avoid concluding "high allocation equals a leak."
- Use `jcmd` to inspect the heap and capture HPROF heap dumps.
- Configure heap dumps on `OutOfMemoryError` and understand the limits of that mechanism.
- Record JFR and analyze allocation samples by object type, stack trace, and time.
- Use histograms, dominator trees, retained heap, and paths to GC roots in MAT.
- Recognize common leaks in static collections, caches, listeners, `ThreadLocal`, task queues, and class loaders.
- Write safe Java examples comparing unintended retention against bounded retention.
- Design a verification workflow using reproducible metrics rather than guessing from a single snapshot.

## 2. JVM Memory Map: What Can Grow?

```text
                       JVM process
┌───────────────────────────────────────────────────────┐
│ Java Heap                                             │
│   Objects, arrays, Strings, collections, user data    │
├───────────────────────────────────────────────────────┤
│ Non-heap / native / other process memory              │
│   Metaspace / class metadata                          │
│   Thread stacks / runtime structures                  │
│   Direct buffers / mapped memory                      │
│   JIT code cache / GC bookkeeping                     │
│   JNI/FFM/native allocations (depending on owner)     │
│   Native libraries and other OS mappings              │
└───────────────────────────────────────────────────────┘
                         │
                         ▼
          Process RSS / memory observed by OS
```

Comparison table:

| Concept | Meaning | Suitable observation tool |
|---|---|---|
| **Heap used** | Portion of Java heap currently in use per JVM metrics | JMX/`MemoryMXBean`, GC logs, `jcmd` |
| **Heap committed** | Portion of heap the JVM has committed with the OS | JVM metrics, JMX |
| **Heap max** | Maximum heap limit per config/ergonomics | `MemoryMXBean`, JVM flags |
| **RSS** | Resident memory pages of the process measured by the OS | OS/container metrics |
| **Metaspace** | Native memory managing class metadata | JVM pool metrics, Native Memory Tracking |
| **Direct buffer memory** | Off-heap memory tied to certain NIO buffers | `BufferPoolMXBean`, native metrics |
| **Other native memory** | Thread stacks, JNI/FFM, C libraries, runtime | NMT where applicable, OS/native profilers |

**RSS does not equal heap used.** A JVM can have relatively stable heap used while RSS climbs due to native memory, metadata, thread stacks, memory mappings, or OS allocator release behavior.

### 2.1. Do not confuse `used` with `committed`

The JVM may commit a chunk of heap for future use. After GC reclaims many objects, **used** bytes can drop while **committed** stays high. This is not necessarily a leak.

For instance, a service started with `-Xms512m -Xmx2g` may keep a large committed heap depending on GC policy; looking only at RSS or committed without checking live objects can mislead you.

### 2.2. OOM has multiple causes too

| Situation | Suspect direction |
|---|---|
| `OutOfMemoryError: Java heap space` | Heap too small for live/retained objects |
| `OutOfMemoryError: Metaspace` | Class/class-loader metadata or metaspace limit |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer usage or related limit |
| Unable to create new native thread | Thread stacks/OS resources or process limits |
| Process killed by container/OOM killer | Total memory exceeded limit; Java heap dump may not be written in time |
| RSS rises while post-GC heap used is steady | Investigate native/mapped memory before blaming a heap leak |

Error messages are **clues**, not substitutes for inspecting metrics and actual events. An OOM from load exceeding capacity differs from a leak retaining unneeded objects.

## 3. What Is a Memory Leak in a Garbage-Collected Application?

A Java garbage collector (GC) can reclaim objects that are **no longer reachable** from GC roots. A Java heap memory leak typically occurs when objects **remain reachable even though business logic no longer needs them**.

Example:

```java
final class RequestArchive {
    private static final java.util.List<byte[]> SAVED =
            new java.util.ArrayList<>();

    static void handleRequest(byte[] payload) {
        SAVED.add(payload); // Retains payload forever without an eviction policy.
    }
}
```

The GC cannot guess that request history in `SAVED` is no longer needed. Because the `static` field still references the list, its elements remain reachable and are treated as live.

### 3.1. A leak is not necessarily "un-freed memory" as in C

In Java, leaks are usually **unintended reference retention**, not forgetting to call `free()` on the Java heap. Consequently, typical fixes involve **fixing ownership, bounds, lifecycle, and cleanup**, not calling `System.gc()`.

### 3.2. Three kinds of memory growth to distinguish

1. **Expected growth:** legitimate data growing with traffic or input size, e.g., a cache filling up to 1,000 entries and plateauing.
2. **High allocation churn:** short-lived objects created rapidly and dying quickly, creating GC pressure.
3. **Unintended retention:** live objects keep increasing or exceed design bounds even after the workload returns to steady state.

An application can suffer from both allocation churn and a retention leak simultaneously. Gather separate evidence for each hypothesis.

## 4. GC Roots and Reachability

GC roots are the starting points the collector uses to trace reachable objects—such as references on Java stacks, `static` fields, JNI references, or other runtime structures.

```text
GC Root
   │
   ▼
Static registry
   │
   ▼
ConcurrentHashMap
   │
   ├───── key-1 → Session A → Large byte[]
   ├───── key-2 → Session B → Large byte[]
   └───── key-3 → Session C → Large byte[]
```

If the registry lives for the lifetime of the application and never removes expired sessions, the entire reference chain keeps those byte arrays alive.

### 4.1. Java GC handles reference cycles

```text
Object A → Object B
   ▲          │
   └──────────┘
```

An A↔B cycle **is not a leak just because it is cyclic**. If the cycle is unreachable from GC roots, GC can still collect it. A leak happens when a valid reference path from a root still reaches objects that are no longer needed.

### 4.2. A path to a root does not prove a bug

A class loader, executor, or singleton may hold objects **intentionally**. Compare the reference path against the **intended business lifecycle** before declaring it a leak.

## 5. Shallow Heap, Retained Heap, and Dominator Tree

These are core concepts when inspecting a heap dump in Memory Analyzer:

| Concept | Interpretation |
|---|---|
| **Shallow heap** | Memory occupied by the object itself, excluding objects it references |
| **Retained heap** | Estimate of memory that would be freed if an object or group no longer held its dominated objects |
| **Dominator** | Object A dominates B if every path from GC roots to B passes through A (in the analysis graph) |
| **Dominator tree** | Structure that highlights points retaining large amounts of objects indirectly |
| **Path to GC roots** | One or more reference chains explaining why an object stays reachable |

Example:

```text
GC root → static List → Object[] backing array
                         ├→ byte[65536]
                         ├→ byte[65536]
                         └→ byte[65536]
```

The `List` has tiny shallow heap yet **indirectly retains many megabytes**. Checking only a histogram by object count without checking retained heap easily misses this.

### 5.1. Do not sum retained heaps arbitrarily

Retained heap relies on dominance relationships in the **reference graph** and how the tool models objects. Two objects may share references to a data region; you cannot simply add every retained size together and claim that sum is the total unintended retention.

### 5.2. Business meaning matters more than class names

If the top dominator is a `HashMap` or `ArrayList`, the next question is not "is `HashMap` buggy?" but rather:

- Who created this collection?
- Why is it long-lived?
- Who adds entries to it?
- When should entries be removed?
- Where is its size bound defined?

## 6. Allocation Profiling Answers a Different Question

**Allocation profiling** finds which code locations **create objects**:

```text
RequestHandler.handle()
  → JsonParser.parse()
    → StringBuilder.toString()
      → new String(...)
```

If this path allocates 100 MB/second whose objects die right after each request, that is **allocation pressure**, not a memory leak.

Conversely, a serious leak might allocate relatively slowly—retaining 1 MB per minute over weeks. An allocation profiler may not rank that site at the top of the list.

### 6.1. Combining both perspectives

- **JFR allocations:** *where* are objects created, how many samples, what call stacks?
- **Heap dump:** *why* are objects still alive, who holds them?
- **Metrics over time:** does usage grow across equivalent workload cycles?

Strong conclusions are usually backed by **all three**, not a single measurement.

## 7. General Investigation Workflow

```mermaid
flowchart TD
    A["Memory growth / slow GC / OOM"] --> B{"Post-GC Java heap used growing?"}
    B -->|Yes| C["Measure live heap, capture heap dump"]
    B -->|Unclear| D["Check heap, RSS, native metrics"]
    B -->|No| E["Investigate direct/native/metaspace"]
    C --> F["Histogram + dominator + GC roots"]
    D --> F
    F --> G["Identify owner and object lifecycle"]
    G --> H["Use JFR to find related allocation sites"]
    H --> I["Bound retention / cleanup / fix logic"]
    I --> J["Re-run same workload and verify"]
```

The sequence can shift depending on symptoms. For example, if RSS climbs while Java heap used stays flat, do not take dozens of heap dumps before checking native memory.

## 8. Initial Evidence: Do Not Dump Reflexively

Before capturing a heavy heap dump, record:

1. **Symptom:** OOM, rising RSS, rising post-GC heap used, GC pauses, dropping throughput?
2. **Time and load:** does growth scale with requests, sessions, jobs, or uptime?
3. **Limits:** `-Xmx`, container limit, native/direct memory constraints.
4. **GC:** pre/post-GC heap used, GC time, committed heap.
5. **Threads/class loading:** thread count, class loader count, pool/queue/cache sizes.
6. **Recent changes:** deployments, feature flags, traffic shifts, or new libraries.

Example tracking table:

| Timestamp | Equivalent load? | Post-GC heap used | RSS | Notes |
|---|---|---|---|---|
| T0 | Yes | 380 MiB | 820 MiB | After warm-up |
| T1 | Yes | 520 MiB | 960 MiB | After 1 workload cycle |
| T2 | Yes | 690 MiB | 1.13 GiB | After 2 workload cycles |
| T3 | Yes | 840 MiB | 1.28 GiB | After 3 workload cycles |

These are **illustrative numbers**, not real measurements. An upward live-heap trend across similar cycles merits investigation, while also checking cache warm-up, in-flight requests, GC timing, and heap settings.

## 9. Current Tools and Their Roles

| Tool | Primary role | Notes |
|---|---|---|
| **`jcmd`** | Send diagnostic commands to a running JVM | Commands like heap dump are high impact |
| **JFR** | Collect time-series events including allocation samples, GC, threads, CPU | Pick appropriate recording settings |
| **`jfr` CLI** | Summarize or print events from `.jfr` files | Does not replace heap graph analysis |
| **Java Mission Control (JMC)** | Visually analyze JFR recordings | Inspect hot allocation sites/stacks and GC |
| **Eclipse Memory Analyzer (MAT)** | Analyze HPROF: histograms, dominators, GC roots | Suitable tool for finding retained objects |
| **JMX / `MemoryMXBean`** | Track heap and non-heap usage | Useful for before/after comparisons |
| **Native Memory Tracking (NMT)** | Summarize HotSpot-managed native regions | Does not cover all `malloc` calls from external libraries |
| **OS/container metrics** | RSS, memory limits, and OOM-kill events | Must be correlated with JVM data |

### 9.1. Do not look for "one tool to do everything"

An HPROF shows why a cache retains objects, yet **does not necessarily record the stack trace where every object was allocated**. JFR allocation profiling finds allocation stacks, but does not prove those objects remain alive.

## 10. Production Collection Precautions

### 10.1. Heap dumps can pause the application

Creating a heap dump is typically a **high-impact** operation; it can trigger long pauses and consume substantial CPU, I/O, and disk space. Depending on command/options, the JVM may run a full GC before writing the dump.

Before taking a dump:

- Pick a time/instance able to tolerate the pause.
- Verify free disk space and write permissions.
- Never write dumps onto a filesystem where filling it threatens critical volumes.
- Plan for security because HPROF files can contain PII, tokens, passwords, and business data.
- Record PID, timestamp, JDK version, JVM flags, and current load.
- Limit how many dumps you capture; never schedule frequent dumps without impact assessment.

### 10.2. JFR is less intrusive in many scenarios, but not free

JFR is designed for relatively low cost under suitable settings. Even so, enabling detailed events or frequent stack traces still carries overhead. Choose events, recording duration, and storage locations carefully.

### 10.3. Never upload heap dumps to untrusted public analyzers

In organizational environments, heap dumps often have sensitivity close to a copy of live processed data. Use approved tools and analysis hosts only; enforce encryption, least privilege, and deletion after investigation.

## 11. Identifying the Target JVM

`jcmd` belongs to the JDK and should run from an environment with compatible permissions to attach to the target JVM.

List attachable Java processes:

```bash
jcmd -l
```

Illustrative output example:

```text
12345 com.example.Main
23456 jdk.jcmd/sun.tools.jcmd.JCmd -l
```

In the following examples, **12345 is only a placeholder PID**. Replace it with a real authorized PID; do not type angle brackets `<pid>` literally in shells, as shells interpret them as redirection operators.

### 11.1. Limitations of attach

Attach may fail if:

- The PID belongs to a different user or container namespace.
- The JVM disables attach in its current configuration.
- The application runs with restricted permissions/security constraints.
- The JDK tool and target JVM have incompatible versions or architectures.
- The JVM is hung or severely starved of resources.

Do not automatically assume "PID not found" means the Java process died; verify via process/container metrics and permissions.

## 12. Inspecting the Heap with `jcmd` Before Dumping

Illustrative commands for JVM PID 12345:

```bash
jcmd 12345 GC.heap_info
jcmd 12345 GC.class_histogram
```

**`GC.heap_info`** reports heap region details depending on the GC. **`GC.class_histogram`** tabulates instance counts and total shallow bytes by class in the heap at observation time.

Abbreviated illustrative histogram:

```text
#instances       #bytes     Class
  120000         786432000  [B
  240000          11520000  java.lang.String
   40000           1920000  java.util.HashMap$Node
```

These numbers are **illustrative**, not a fixed format across all JDKs. `[B` is the internal descriptor for a `byte[]` array.

### 12.1. A histogram does not reveal who retains the objects

A histogram can report "many `byte[]` exist," but cannot determine by itself:

- Which arrays belong to a cache?
- Who holds references to them?
- How many arrays are alive solely for in-flight requests?
- Whether those arrays are already obsolete?

To identify owners, you need a **heap dump + reference graph**.

### 12.2. Histograms also have a cost

`GC.class_histogram` may scan the heap and related options can impact GC/pauses. Do not treat it as a "free" command safe to poll continuously in production.

## 13. Creating an HPROF Heap Dump with `jcmd`

For JVM PID 12345:

```bash
jcmd 12345 GC.heap_dump /secure/dumps/heap-t1.hprof
```

Ensure **the destination directory exists, has enough space, and is readable only by authorized users** before running. The path must be writable by the **target JVM process**; in containers, host paths do not necessarily match container paths.

### 13.1. Full GC and the `-all` option

By default, `GC.heap_dump` generally requests a full GC before dumping, focusing the dump on live data remaining after the collector can reclaim unreachable objects. The `-all` option includes unreachable objects in the dump and avoids requesting a full GC beforehand per the tool's current contract:

```bash
jcmd 12345 GC.heap_dump -all /secure/dumps/heap-all.hprof
```

**These two modes answer different questions**:

| Default dump | Dump with `-all` |
|---|---|
| May trigger a full GC before dumping | Includes unreachable objects as well |
| Often better suited for live-retention analysis | Useful for certain pre-GC object analyses |
| Incurs GC pause/cost and I/O | Still incurs heavy cost; dead objects can add noise |
| Not a "never-collected" snapshot | Not every object in the dump represents a leak |

When investigating **long-retained objects**, a post-GC dump is usually easier to interpret, though the full GC pause must be weighed.

### 13.2. HPROF is not a text format

A heap dump is a binary file that can be huge. Do not open it in a text editor and guess at the object graph. Use MAT or a heap viewer compatible with the dump format and JDK.

### 13.3. Dump size does not necessarily equal `-Xmx`

HPROF file size depends on object volume, dump metadata, and tool compression/formatting. Do not assume `-Xmx2g` guarantees a 2 GiB dump file. Check disk space with headroom for worst-case scenarios.

## 14. Automatically Writing a Heap Dump on Java Heap OOM

Add to **JVM startup options** when deploying the application:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/dumps
```

Illustrative launch command:

```bash
java -Xmx256m -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/secure/dumps -jar my-app.jar
```

`my-app.jar` is just an example name. `/secure/dumps` must exist and be writable.

### 14.1. Why enabling this flag alone is not enough

- The OS/container OOM killer may terminate the JVM before the dump finishes writing.
- Disk space may be exhausted.
- Native/resource exhaustion errors may prevent writing a useful Java heap dump.
- A dump captured at OOM may contain abnormal transient objects and needs comparison against normal operation.
- Dumps can expose sensitive data and must be managed securely.

For issues reproducible in test environments, it is often better to capture one dump **before OOM** and another after several workload cycles to confirm the growth trend.

## 15. Two- or Three-Snapshot Workflow for Finding Retained Growth

A snapshot at T1 reveals the object graph at that instant, yet **cannot by itself prove growth over time**.

Solid workflow:

1. **T0 — post-warm-up:** the application is initialized and at steady state. Collect metrics and, if permitted, a baseline dump.
2. **T1 — after one standard workload cycle:** run the same request/batch mix, wait for in-flight work to drain, collect metrics and dump.
3. **T2 — after multiple equivalent cycles:** repeat the workload and capture metrics/dump again.
4. Compare instance counts, shallow/retained sizes of suspect classes, and **retaining paths from GC roots**.
5. Cross-check changes against the count of legitimate active sessions or jobs.

### 15.1. Ensuring comparable conditions

Comparisons go wrong when:

- T0 was still warming up, while T2 had populated full caches.
- T0 ran 10 requests/s, while T2 ran 1,000 requests/s.
- T1 had many in-flight requests, while T2 was idle.
- One dump ran after full GC while the other used `-all`.
- A different version was deployed or `-Xmx`/GC settings changed between snapshots.
- Legitimate business data actually grew.

Recordings should carry **matching load, state, and configuration metadata**. If identical conditions are impossible, state the limitations of your conclusion explicitly.

### 15.2. Do not call `System.gc()` as a leak fix

`System.gc()` is a hint requesting GC, not a guarantee, and cannot reclaim reachable objects. Calling it periodically hurts latency and masks real issues.

In test environments, deliberate GC sometimes helps compare live heap, provided you understand JVM policies and never ship it indiscriminately to production.

## 16. Analyzing HPROF in Eclipse Memory Analyzer

After obtaining an HPROF file, the typical workflow in **Eclipse MAT** is:

1. Open the dump in an authorized analysis environment.
2. Review the heap overview.
3. Open the **Histogram** to spot classes with high instance counts or shallow heap.
4. Open the **Dominator Tree** to find owners retaining large retained heaps.
5. Select suspect objects/collections and inspect **Path to GC Roots**.
6. Where helpful, exclude non-strong references in an appropriate query to focus on true strong retention.
7. Compare against a baseline dump or another point under identical workload.
8. Trace the owner back to source code responsible for storing/removing data.

Exact menu labels vary across MAT versions; the core pattern is **Histogram → Dominator → GC roots → ownership**.

### 16.1. Example investigation outcome

Suppose MAT reports:

```text
Class                                  Shallow Heap   Retained Heap
com.example.RequestArchive                  16 B           85 MiB
java.util.ArrayList                          24 B           85 MiB
byte[65536] x 1300                         ~85 MiB          ...
```

Those figures are illustrative. If the path to GC roots shows:

```text
System ClassLoader
   -> RequestArchive.class
   -> static SAVED
   -> ArrayList.elementData
   -> byte[] payload
```

then a reasonable hypothesis is a **static collection retaining payloads longer than the request lifecycle**. Next, verify business requirements and eviction policy—do not try to "fix `ArrayList`."

### 16.2. Leak Suspects are clues, not verdicts

MAT can generate automated Leak Suspects reports. Verify:

- Is this cache/structure supposed to retain objects intentionally?
- Is there a size bound or TTL?
- How long were the objects expected to live?
- Does retained size grow across repeated workload cycles?
- Does the root path correspond to unintended retention logic?

A completely legitimate cache can still sit at the top of the dominator tree.

## 17. Common Leak Patterns: Static Collections and Unbounded Caches

Anti-pattern:

```java
final class Cache {
    private static final java.util.Map<String, byte[]> DATA =
            new java.util.concurrent.ConcurrentHashMap<>();

    static void put(String key, byte[] payload) {
        DATA.put(key, payload);
    }
}
```

`ConcurrentHashMap` is thread-safe for its supported operations, yet **has no automatic capacity limit**. If new keys keep arriving without eviction, entry count and retained memory can grow indefinitely.

Fixes depend on business needs:

- Bound entry count and/or total byte weight.
- Configure TTL, idle expiry, or an eviction policy.
- Define invalidation rules on data-change events.
- Scope the cache to an appropriate component lifecycle.
- Track cache hit rate, entry count, and weight metrics.
- Use a proven bounded caching library if complex policies are needed.

**Simply switching to `WeakReference` does not fix every cache leak.** Weak/soft references carry specific GC semantics and do not replace size bounds, consistency guarantees, and business lifecycles.

## 18. Runnable Demo: Unintended Retention vs. Bounded Variant

Create `HeapRetentionDemo.java`. The program **intentionally retains a small bounded amount of memory** to illustrate the difference between accumulating state and replacing state per round. It **does not attempt to trigger `OutOfMemoryError`**.

```java
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;

public final class HeapRetentionDemo {

    private static final List<byte[]> RETAINED = new ArrayList<>();

    private static final int ROUNDS = 12;
    private static final int BLOCKS_PER_ROUND = 48;
    private static final int BLOCK_SIZE = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        if (args.length != 1
                || (!"retained".equals(args[0])
                        && !"bounded".equals(args[0]))) {

            System.err.println(
                    "Usage: java HeapRetentionDemo retained|bounded"
            );
            return;
        }

        boolean bounded = "bounded".equals(args[0]);

        System.out.println("PID: " + ProcessHandle.current().pid());
        System.out.println("Mode: " + args[0]);

        for (int round = 1; round <= ROUNDS; round++) {
            if (bounded) {
                // Do not retain payloads from previous workload rounds.
                RETAINED.clear();
            }

            for (int i = 0; i < BLOCKS_PER_ROUND; i++) {
                byte[] block = new byte[BLOCK_SIZE];

                // Touch data so the simulated workload uses real memory.
                block[0] = (byte) round;
                RETAINED.add(block);
            }

            long used = ManagementFactory.getMemoryMXBean()
                    .getHeapMemoryUsage()
                    .getUsed();

            System.out.printf(
                    "round=%02d entries=%d usedHeap=%d KiB%n",
                    round,
                    RETAINED.size(),
                    used / 1024
            );

            // Pause so the learner can observe or capture snapshots.
            Thread.sleep(2_000L);
        }

        System.out.println("Demo complete");
    }
}
```

Compile:

```bash
javac HeapRetentionDemo.java
```

Run the mode that retains all payloads:

```bash
java -Xms128m -Xmx128m HeapRetentionDemo retained
```

Run the bounded per-round mode:

```bash
java -Xms128m -Xmx128m HeapRetentionDemo bounded
```

**The two commands are two separate runs.** The program prints its PID so you can run `jcmd` from another terminal in the same authorized environment.

### 18.1. Expectations for `retained` mode

After 12 rounds, the list holds `12 × 48 = 576` arrays, each with 64 KiB of payload—roughly **36 MiB** of payload excluding object/array headers.

`RETAINED` is a static root holding the list, so these arrays cannot be collected while the program is running.

### 18.2. Expectations for `bounded` mode

Each round calls `RETAINED.clear()` before adding 48 new arrays. The list retains only about **3 MiB** of payload at the end of each round; arrays from earlier rounds become eligible for GC if no other reference paths exist.

### 18.3. Why doesn't `usedHeap` always drop immediately?

`getHeapMemoryUsage().getUsed()` reads heap used at call time and **does not force GC to run immediately**. In `bounded` mode, unreachable objects may still occupy heap space until GC reclaims them. Thus `usedHeap` may climb temporarily and drop after GC runs.

That is why you must examine **live retention**, GC timing, and heap dumps rather than concluding from raw instantaneous `usedHeap` numbers alone.

### 18.4. Simulation limits

This is a bounded workload, not a production memory leak. Real applications may legitimately hold data longer or use different cache strategies. The example isolates **retention via a static root** and how releasing references makes data eligible for GC reclamation.

## 19. Capturing a Heap Dump and Analyzing the Demo

While the demo runs, note the real PID. Suppose it prints `PID: 12345`.

In a second terminal:

```bash
jcmd 12345 GC.heap_info
jcmd 12345 GC.class_histogram
```

If authorized and a suitable writable path is available:

```bash
jcmd 12345 GC.heap_dump /secure/dumps/demo-retained.hprof
```

Replace `/secure/dumps` with an existing writable directory; the path is illustrative.

### 19.1. What to look for in MAT

- How many `byte[]` instances exist?
- What is the total shallow heap of `byte[]`?
- Does `HeapRetentionDemo.RETAINED` or the `ArrayList` backing array retain those arrays?
- Is the reference path from the static field to the large arrays expected?
- How do `retained` and `bounded` differ across equivalent workload rounds?

### 19.2. You do not need to crash the JVM to learn

Do not raise the loop count infinitely or shrink `-Xmx` solely to provoke OOM. The goal is observing **ownership and retention** with controlled data.

## 20. Illustrative Fix: An Entry-Bounded Cache

A simple strategy for small datasets is an LRU cache built with a bounded `LinkedHashMap`. Create `BoundedCacheDemo.java`:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

public final class BoundedCacheDemo {

    private static final int MAX_ENTRIES = 100;

    private final Map<String, byte[]> cache =
            Collections.synchronizedMap(
                    new LinkedHashMap<String, byte[]>(
                            128,
                            0.75f,
                            true
                    ) {
                        @Override
                        protected boolean removeEldestEntry(
                                Map.Entry<String, byte[]> eldest
                        ) {
                            return size() > MAX_ENTRIES;
                        }
                    }
            );

    public void store(String key, byte[] payload) {
        cache.put(key, payload);
    }

    public int size() {
        return cache.size();
    }

    public static void main(String[] args) {
        BoundedCacheDemo demo = new BoundedCacheDemo();

        for (int i = 0; i < 500; i++) {
            demo.store("request-" + i, new byte[1024]);
        }

        System.out.println("Cache entries: " + demo.size());
    }
}
```

Run:

```bash
javac BoundedCacheDemo.java
java BoundedCacheDemo
```

Output:

```text
Cache entries: 100
```

### 20.1. Bounding by count is not bounding by bytes

If entries vary in size, `MAX_ENTRIES=100` could still retain gigabytes of data. Production caches often need **byte-weight bounds**, TTLs, eviction metrics, and large-value handling. The `LinkedHashMap` example is illustrative, not a full replacement for dedicated caching libraries.

### 20.2. Concurrency note

`LinkedHashMap` is not inherently thread-safe. The example wraps it in `Collections.synchronizedMap` so simple operations like `put` and `size` synchronize on the wrapper. When iterating collection views or performing compound operations, follow the wrapper's synchronization contract.

## 21. Leaks from Unregistered Listeners/Callbacks

A registry can retain all listeners and everything captured by those listeners:

```java
final class EventBus {
    private final java.util.List<Runnable> listeners =
            new java.util.ArrayList<>();

    void subscribe(Runnable listener) {
        listeners.add(listener);
    }

    void unsubscribe(Runnable listener) {
        listeners.remove(listener);
    }
}
```

If a short-lived component registers a listener on an application-wide event bus without unsubscribing, the listener can keep alive:

- The component, view, or request context.
- Data captured inside lambdas.
- Connections to other objects in the graph.

A cleaner design returns a closeable subscription:

```java
interface Subscription extends AutoCloseable {
    @Override
    void close();
}
```

Keep the subscription and close it when the component is disposed. If multiple threads register, emit events, or unsubscribe concurrently, the registry needs proper thread-safety and synchronization semantics.

## 22. Leaks from `ThreadLocal` and Long-Lived Workers

`ThreadLocal` binds data to a thread, not to a request. In a platform-thread pool, workers can live for a very long time.

Dangerous example:

```java
private static final ThreadLocal<byte[]> SCRATCH =
        new ThreadLocal<>();

static void process() {
    SCRATCH.set(new byte[1024 * 1024]);

    // Without remove(), data can stay attached to the worker
    // after the request finishes.
}
```

If data is only needed within the processing scope:

```java
static void processSafely() {
    SCRATCH.set(new byte[1024 * 1024]);

    try {
        // Process request using the scratch buffer.
    } finally {
        SCRATCH.remove();
    }
}
```

**Note:** `ThreadLocal.remove()` clears the current thread's binding; GC still depends on other references. Do not assume every `ThreadLocal` object is a leak; the issue is **mismatched lifecycle**.

Modern virtual threads also support `ThreadLocal`, though the thread-per-task model typically shortens thread lifetimes. Even so, avoid storing large data or secrets in `ThreadLocal` unnecessarily.

## 23. Leaks from Task Queues and `CompletableFuture` Graphs

A bounded executor can be overwhelmed when producers submit faster than workers process:

```java
java.util.concurrent.ExecutorService executor =
        java.util.concurrent.Executors.newFixedThreadPool(4);

// Submitting rapidly without backpressure can cause a fixed thread pool's
// unbounded queue to grow enormously.
```

Each queued task can capture:

- Large payloads.
- Request contexts.
- References to domain objects.
- Uncompleted `CompletableFuture` chains.
- Exceptions or intermediate stage results.

In a heap dump, the dominator may be a **work queue** or future chain rather than a cache.

Mitigations:

- Bound admission/task queues.
- Use bounded executors/queues or semaphores where appropriate.
- Do not capture an entire request object when the task only needs an ID.
- Complete or cancel tasks cleanly within lifecycle bounds; avoid leaving futures pending forever.
- Handle timeouts and clean up external resources.

Not every `CompletableFuture` chain is a leak. Identify who holds unused futures and why completion never occurred.

## 24. Class Loader Leaks and Metaspace

A server supporting redeploys or plugins can create multiple class loaders. If an old class loader remains retained by:

- A static registry in a long-lived area.
- A still-running thread.
- A `ThreadLocal` on a worker belonging to another loader.
- An unregistered listener or callback.
- An uncleaned JMX MBean or resource.

...then its classes and associated objects may fail to unload as expected.

Symptoms can include:

- Multiple similar class loaders remaining alive across redeploys.
- Growing Metaspace usage.
- Heap dump paths from GC roots to old class loaders.

Do not diagnose a class loader leak solely from rising `Metaspace committed`; inspect live class loader/class counts, GC/unloading activity, and root paths.

For class loader leaks, the fix is usually **stopping workers, clearing registries/`ThreadLocal`s, closing resources, or fixing plugin ownership**—not blindly raising `-XX:MaxMetaspaceSize`.

## 25. JFR: Recording Allocation Profiling Over Time

**Java Flight Recorder (JFR)** collects events from the JVM and application. For memory investigations, JFR can provide:

- Allocation samples and associated stack traces.
- GC activity, heap statistics, and pause timelines.
- Thread events, CPU, and workload signals.
- In certain configurations, old-object/retention sampling data.

JFR **is not the same as HPROF**: a recording is a time series of events, not a complete snapshot of the entire heap graph.

### 25.1. Starting a recording on a running JVM

Example with JVM PID 12345 and an authorized recording directory:

```bash
jcmd 12345 JFR.start name=memory-check settings=profile
jcmd 12345 JFR.check
```

After a representative operating interval, capture the recording:

```bash
jcmd 12345 JFR.dump name=memory-check filename=/secure/recordings/memory-check.jfr
jcmd 12345 JFR.stop name=memory-check
```

Where:

- `JFR.start` starts a named recording.
- `settings=profile` selects the profile configuration, generally capturing more detail than `default`.
- `JFR.check` verifies active recordings.
- `JFR.dump` writes collected data to a file at call time.
- `JFR.stop` ends the specified recording.

**Do not assume every needed allocation event is enabled in `profile` on every JDK/configuration.** Verify file contents, sampling rate, and recording settings before interpreting.

### 25.2. Starting the JVM with a recording

You can also configure a recording from launch:

```bash
java -XX:StartFlightRecording=name=memory-check,settings=profile,filename=/secure/recordings/startup.jfr,duration=5m -jar my-app.jar
```

The path and JAR name are examples. Choose recording size, retention limits, and storage based on your environment. Never write continuous profiling data onto a constrained volume without cleanup management.

## 26. Analyzing JFR with `jfr` CLI and JMC

The JDK includes the `jfr` CLI to inspect a recording:

```bash
jfr summary /secure/recordings/memory-check.jfr
```

If the recording contains `jdk.ObjectAllocationSample` events, you can print them:

```bash
jfr print --events jdk.ObjectAllocationSample /secure/recordings/memory-check.jfr
```

Printing raw events can produce huge output. In practice, **JMC** is much handier for aggregating stacks and comparing allocation sites.

### 26.1. Key fields to inspect

| Field | Investigative meaning |
|---|---|
| Object class | Type of sampled object |
| Allocation stack trace | Call path creating the object |
| Allocation weight/size | Estimated allocation volume associated with the sample |
| Event timestamp | When the allocation occurred |
| Thread | Allocating execution context |
| GC/heap timeline | Whether the application is reclaiming objects effectively |

**Allocation sampling is sampling, not an exact counter of every `new`.** Never infer exact total allocation counts solely from event counts.

### 26.2. Events vary by configuration

Relevant events can include:

- `jdk.ObjectAllocationSample`: sampled allocations with stacks.
- `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB`: TLAB-based allocation events when enabled/configured.
- `jdk.GarbageCollection` and related GC/heap events.
- `jdk.OldObjectSample` when configured with appropriate sampling conditions.

Do not enable all detailed events at maximum rate in production without measuring overhead. For custom `.jfc` configs, verify exact event names and settings with your target JDK/JMC.

## 27. Allocation Hot Spots Differ from Retained Leaks

Suppose JMC displays:

```text
Allocation site                           Estimated allocation
JsonDecoder.parseArray()                  2.3 GiB
StringBuilder.toString()                   1.1 GiB
RequestArchive.handle()                    90 MiB
```

This is a hypothetical example. `JsonDecoder` may rank first because it creates vast short-lived objects that die before the next GC. `RequestArchive` allocates far less, yet keeps every `byte[]` in a static registry.

How to investigate:

1. Use JFR to see which stacks allocate heavily.
2. Pick suspect classes from a heap dump and check retained sizes.
3. Trace owners from GC roots.
4. Compare against expected object lifetimes and trends across snapshots.

Do not optimize `StringBuilder` just because it tops an allocation profile if the real issue is a registry leaking sessions.

## 28. Old Object Sampling: Helpful, Not a Heap Dump Replacement

JFR has a mechanism for sampling long-lived objects, commonly called **old object sampling**. When enabled appropriately, it can connect a long-lived object to allocation info and root paths in certain scenarios.

Points to remember:

- It is **sampling**, not an exhaustive list of every live object.
- Capturing paths to GC roots can incur substantial pause/time cost; choose timing and settings carefully.
- A sampled object is not automatically a memory leak.
- Do not treat the absence of JFR events as proof that no leak exists.
- When full object-graph and retained-heap analysis is needed, still prefer HPROF + MAT.

Consult the `jcmd JFR.dump`, `jfr`, and JMC documentation for your exact JDK version before enabling root-path options, as settings and behavior vary across releases.

## 29. Not a Heap Leak: Direct Buffers and Native Memory

If **RSS rises** while post-GC heap used remains fairly stable, inspect direct buffers, metaspace, thread stacks, or native allocations.

### 29.1. `BufferPoolMXBean`

Java exposes an API to measure certain buffer pools:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public class BufferPoolStatsDemo {

    public static void main(String[] args) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {

            System.out.printf(
                    "%s: count=%d memoryUsed=%d bytes totalCapacity=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getMemoryUsed(),
                    pool.getTotalCapacity()
            );
        }
    }
}
```

Compile and run:

```bash
javac BufferPoolStatsDemo.java
java BufferPoolStatsDemo
```

Pools such as `direct` or `mapped` may appear depending on the runtime. This API **does not measure every kind of native memory**, especially memory allocated by C/JNI libraries outside JDK buffer pools.

### 29.2. HPROF reflects only part of off-heap issues

A heap dump can show Java `DirectByteBuffer` objects or references holding direct buffers, but **does not dump all bytes inside native allocated regions**. When native memory is suspected, use additional tools.

## 30. Native Memory Tracking (NMT)

HotSpot Native Memory Tracking reports native allocation categories **tracked by HotSpot**.

NMT generally must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar my-app.jar
```

Once you have the PID:

```bash
jcmd 12345 VM.native_memory summary
```

To track deltas after a baseline:

```bash
jcmd 12345 VM.native_memory baseline
jcmd 12345 VM.native_memory summary.diff
```

Read `summary.diff` after a representative workload interval. Higher detail levels can be used if enabled at startup and overhead is acceptable.

### 30.1. Limitations to keep in mind

- NMT must be enabled at startup to capture complete data.
- NMT has overhead; `detail` costs more than `summary`.
- NMT **does not track all `malloc` calls made by third-party native libraries**.
- Certain OS mappings/resident behaviors require OS-level tools.
- Growth in one NMT category does not automatically prove a bug; correlate with valid activity.

### 30.2. Quick triage guide

| Symptom | Investigation direction |
|---|---|
| Live heap rises, histogram shows many `byte[]` | HPROF/MAT to find the owner |
| High allocation rate, stable live heap | JFR allocations + GC tuning/code allocations |
| Direct pool memory rises | `BufferPoolMXBean`, lifecycle of direct/mapped resources |
| Metaspace grows across redeploys | ClassLoader roots, class unloading, NMT |
| RSS surges while the metrics above barely change | NMT + OS/container/native profilers |
| OOM killer terminates JVM with no HPROF | Monitor container RSS/cgroup/events beforehand |

## 31. Reading Results Without GC Confusion

### 31.1. Sawtooth pattern is normal

Heap used typically rises and falls:

```text
Heap used
    │      /\      /\      /\
    │     /  \    /  \    /  \
    │____/    \__/    \__/    \___ Time
               GC       GC
```

This is normal behavior: objects are allocated, then reclaimed by GC.

### 31.2. A leak can raise the floor of the sawtooth

```text
Heap used
    │               /\        /\
    │        /\    /  \      /  \
    │   /\  /  \__/    \____/    \_
    │__/  \/________________________ Time
         after-GC baseline ↑
```

If **post-GC** live data climbs steadily under identical workload without corresponding legitimate data growth, that is a strong sign of a retention leak.

### 31.3. Never rely on a single metric

GC frequency, pause times, post-GC live bytes, allocation rate, object counts, cache sizes, and RSS must be evaluated together. Moreover, JVM heap resizing and GC ergonomics can make graphs look different from idealized textbook curves.

## 32. Remediation Loop: From Evidence to Code Changes

An engineering workflow:

1. **Reproduce** the issue with a repeatable workload.
2. **Locate** object retention via MAT or allocation pressure via JFR.
3. **Identify the owner** in source code and its intended lifecycle.
4. **Make a focused fix:** bound caches, unregister listeners, clear `ThreadLocal`, reduce lambda captures, or bound queues.
5. **Write invariant tests** verifying, e.g., cache stays within weight/entry limits, subscriptions close, queues stay bounded.
6. **Re-run the same workload** and compare post-GC live heap, histograms, or retained graphs.
7. **Monitor latency and throughput:** a memory fix must not degrade performance unacceptably.
8. **Keep monitoring** to catch regressions in production.

Do not treat "no OOM in 5 minutes" as proof you fixed a leak that only manifests after hours or at large session counts.

### 32.1. Verifying steady state

A bounded cache grows until reaching its configured capacity and then **plateaus**. Live heap does not have to drop all the way back to startup baseline. The criterion is bounded growth aligned with workload and retention policy.

## 33. Common Mistakes and Misconceptions

| Misconception | Problem | Better approach |
|---|---|---|
| Rising RSS means a Java heap leak | RSS includes native/mapped memory | Compare heap used, NMT, OS metrics |
| High committed heap means a leak | Committed does not equal live object bytes | Track used and post-GC values |
| A histogram proves a leak | Doesn't show owners or lifetimes | Inspect dominators and GC roots |
| Largest shallow-size class is the culprit | A tiny owner may retain huge graphs | Inspect retained heap |
| Top allocation site is the leak | May be short-lived allocations | Compare JFR with live retention |
| Any path to root is a bug | Many references are intentional | Check against business lifecycle |
| Reference cycles always leak | GC collects unreachable cycles | Check reachability from roots |
| Calling `System.gc()` fixes leaks | Reachable objects still stay alive | Remove references / fix lifecycle |
| `WeakReference` solves every cache leak | Does not replace eviction policies | Bound size/weight/TTL |
| `ConcurrentHashMap` cannot leak | Thread-safety does not bound entries | Use bounded caches/invalidation |
| Heap dumps are free | Can cause large pauses and I/O | Choose timing and permissions carefully |
| HPROF has no sensitive data | Dumps can hold secrets and PII | Restrict access and retention |
| `-all` dumps only live objects | Includes unreachable objects too | Pick dump mode per goal |
| JFR records every single allocation | Allocation events are typically sampled | Inspect event settings/weights |
| No JFR sample means no leak | Sampling can miss rare leaks | Combine heap dumps and timelines |
| Every OOM produces an HPROF | OS kill/disk/native errors can prevent it | Combine with external monitoring |
| NMT tracks all native memory | Misses non-JVM C library allocations | Use OS/native tools |
| Any `ThreadLocal` is a leak | Depends on scope and lifetime | Call `remove()` at scope end |
| Virtual threads never cause memory issues | Tasks/contexts still hold data | Apply admission control and cleanup |
| After fixing, heap used must drop to 0 | Runtime and valid caches use heap | Verify steady state and SLOs |

## 34. Practical Investigation Checklist

### 34.1. Symptom classification

- Is the growth in Java heap used, committed, RSS, or direct/metaspace?
- Do you have post-GC graphs across multiple cycles?
- Did load and legitimate business data grow proportionally?
- Was there a recent deployment or configuration change?
- Are container limits, `-Xmx`, and disk space properly sized?

### 34.2. Safe data collection

- Do you have authorization to attach to the JVM and capture dumps?
- Can the instance tolerate pauses from `GC.heap_dump` or `class_histogram`?
- Does the dump directory have enough space and restricted permissions?
- Did you record timestamp/PID/workload/GC mode for each artifact?
- Is there a deletion/retention policy for HPROF/JFR files?
- Did JFR capture the needed allocation events?

### 34.3. Analysis and verification

- Which histogram classes grew markedly across snapshots?
- Which dominators hold large retained heap?
- Which owners appear on the GC root paths?
- Are those long-lived objects justified by the business lifecycle?
- Where are the corresponding allocation sites?
- Does the fix properly bound ownership, cleanup, or admission?
- Did re-running under equivalent workload demonstrate stable memory trends?

## 35. Hands-On Exercises

### Exercise 1. Classifying memory

A JVM shows steady post-GC heap used at 600 MiB and committed heap at 1.5 GiB, while RSS climbs from 1.8 GiB to 3 GiB. List investigation directions and explain why you should not immediately conclude a Java heap leak.

### Exercise 2. Creating a heap dump

On an authorized test application, run `jcmd -l` to find the PID, then run `GC.heap_info` and `GC.heap_dump` into a secure directory. Describe the performance impact and sensitive-data risks.

### Exercise 3. Comparing `-all`

Explain the difference between `jcmd PID GC.heap_dump file.hprof` and `GC.heap_dump -all file.hprof`. Which dump is better suited for inspecting **retained objects** after the collector has had a chance to reclaim dead objects? Note the pause trade-off.

### Exercise 4. Analyzing static retention

Run `HeapRetentionDemo retained` and `bounded` in two separate sessions. Observe entry counts, heap used, and two dumps taken at comparable points. Use MAT to trace from the static field `RETAINED` to the `byte[]` arrays.

### Exercise 5. Dominators and shallow heap

An `ArrayList` occupies only tens of bytes of shallow heap yet has 400 MiB of retained heap. Explain the difference and name at least three steps to decide whether this is a leak or a valid cache.

### Exercise 6. Allocation pressure or leak?

A JFR recording shows `StringBuilder.toString` allocated 2 GiB over 10 minutes, while post-GC heap remains steady. What would you conclude, and what extra metrics would you gather if GC latency is still high?

### Exercise 7. JFR allocation profiling

Record JFR during a representative workload window. Use `jfr summary` and JMC to locate at least two allocation sites. Compare allocation samples against an HPROF object histogram; explain why the two top lists can differ.

### Exercise 8. `ThreadLocal` leak

A server uses a 40-worker platform thread pool where every request puts a 2 MiB byte array into a `ThreadLocal` without removing it. Analyze the retained heap and show how to fix it with `try/finally`. Extend the discussion to storing sensitive data on long-lived threads.

### Exercise 9. Listener leak

A component registers 10,000 listeners on an application-wide registry lacking unsubscribe support. Design `Subscription implements AutoCloseable` for cleanup; describe how to verify old component instances are no longer reachable via the registry.

### Exercise 10. Task queue retention

An executor processes only 100 tasks/s while a producer submits 500 tasks/s, each capturing a 100 KiB payload. Analyze memory growth risks and propose queue limits, backpressure, and removing unnecessary captures.

### Exercise 11. Native memory

RSS increases while HPROF shows no live heap growth. Write an investigation plan using `BufferPoolMXBean`, `VM.native_memory summary`, and OS metrics. Explicitly state NMT's limitation regarding third-party native libraries.

### Exercise 12. Verifying a fix

You added a 1,000-entry bound and TTL to a cache. Design a stress test comparing T0/T1/T2, covering load, post-GC heap, MAT dominators, cache size, GC pauses, and throughput. Define the criteria sufficient to trust memory stability and list remaining risks.

## 36. Summary

In Java 27, effective memory investigation starts by **classifying the problem**:

- **Heap dumps** answer "which objects remain retained and **who is retaining them**?"
- **Allocation profiling with JFR** answers "**where** are objects allocated and at what rate?"
- **Heap/GC/RSS/NMT metrics** determine whether growth comes from the Java heap, native memory, or normal JVM operation.

With **HPROF**, use histograms to find notable classes, the dominator tree to locate dominant owners, and paths to GC roots to explain reference lifetimes. With **JFR**, inspect allocation stack traces without confusing allocation hot spots with leaks.

A Java heap leak typically stems from **references outliving business need**: unbounded static caches, unregistered listeners, `ThreadLocal`s on long-lived workers, growing task queues, uncollected class loaders, or uncleaned futures. GC cannot reclaim reachable objects even when the application no longer uses them.

Finally, **a single snapshot rarely proves a leak**. Capture at comparable points, control overhead and security, fix ownership/bounds, and repeat the workload to verify a flat live-heap trend. The goal is understanding the root cause and proving the fix—not merely bumping `-Xmx` or forcing GC to mask symptoms.

## References

- [JDK 27 — `jcmd` command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [JDK 27 — `jfr` command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [JDK 27 — `java` launcher options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Java SE 27 — `MemoryMXBean` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Java SE 27 — `BufferPoolMXBean` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/BufferPoolMXBean.html)
- [Java SE 27 — `ManagementFactory` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [Java SE 27 — `ThreadLocal` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java SE 27 — `FlightRecorder` API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/FlightRecorder.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [Java Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html)
- [OpenJDK JEP 331 — Low-Overhead Heap Profiling](https://openjdk.org/jeps/331)
