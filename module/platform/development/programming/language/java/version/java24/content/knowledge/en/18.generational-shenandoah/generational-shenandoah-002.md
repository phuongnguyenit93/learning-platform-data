# Generational Design and the Weak Generational Hypothesis

## 1. Objectives and Current Status of Generational Shenandoah

After this lesson, you will be able to:

1. Explain the **weak generational hypothesis**: in many applications, most newly allocated objects become garbage after a short time.
2. Distinguish between the **young generation** and **old generation**, and understand young collection, *survival*, *promotion*, and old reclamation.
3. Explain why **old-to-young references** must be tracked when the GC scans only young; recognize the roles of the remembered set and card table.
4. Describe how **Generational Shenandoah** combines generational division with concurrent GC work to reduce total collection overhead while still protecting latency.
5. Choose the right JVM options on **JDK 24** versus **JDK 25–27**, distinguishing an **experimental** GC feature from a **product** mode and from the **JVM default**.
6. Design experiments using GC logging/JFR to compare actual behavior; recognize when the short-lifetime hypothesis is insufficient and when another GC should be chosen.

> **Status as of 29/11/2026:** JDK 24 introduced **JEP 404 — Generational Shenandoah (Experimental)**, so on that release you must enable `-XX:+UnlockExperimentalVMOptions` before selecting `-XX:ShenandoahGCMode=generational`. **JDK 25 standardized the HotSpot product mode via JEP 521 — Generational Shenandoah**, no longer requiring experimental unlock just to choose that mode. On **JDK 26 and 27**, the `java` documentation still states that Shenandoah **defaults to single-generation `satb`**; it runs generational mode only when **explicitly** selected with `-XX:ShenandoahGCMode=generational`. **JEP 535** proposes switching the default in **JDK 28 (unreleased as of writing)**: do not treat a future JDK's target as actual JDK 27 behavior.

GC selections are JVM runtime features, **not Java language previews**, so do not use `--enable-preview`. Shenandoah support depends on the JDK build, vendor, and platform. JDK 24 is a non-LTS release past its regular update cycle; new deployments should choose a supported JDK, verify the collector of the **actual runtime**, and measure under real load.

This lesson belongs to the **Generational Shenandoah** chapter of the `JAVA_VERSION_JAVA24` module. APIs such as Stream Gatherers, the Class-File API, virtual threads, AOT, and post-quantum cryptography may change a program's allocation patterns, but **do not automatically enable Generational Shenandoah**. Choose a collector based on measured allocation patterns, heap, throughput, and tail latency, not on whether the application uses a particular Java 24 API.

## 2. What Does the “Most Objects Are Short-Lived” Hypothesis Mean?

An application typically creates temporary objects:

- String builders, byte arrays, intermediate records or DTOs for **a single HTTP request**.
- Temporary objects in data processing pipelines, JSON parsing/serialization, and batch processing.
- Nodes of data structures that exist only for a single business operation.
- Many small buffers used for a single read/write operation.

Conversely, some objects must stay alive for a long time: caches, routing tables, singleton beans, queues, state machines, or metadata retained until the application stops.

The **weak generational hypothesis** observes that, in **many workloads**, a large fraction of objects **die while still young**, while the small group that survives tends to remain alive for some time longer. This is a statistical observation often useful to GCs, **not a law** that applies to every program.

```text
Creating many new objects:
   request A: DTO, StringBuilder, byte[] ---> end of request ---> becomes garbage
   request B: DTO, StringBuilder, byte[] ---> end of request ---> becomes garbage
   request C: DTO, StringBuilder, byte[] ---> end of request ---> becomes garbage

Data that may live long:
   cache, configuration, shared index ------> still accessed for minutes/hours

                         (lifetimes, not memory address order)
time       ----------------------------------------------------------->
many objects:        [short-lived]
some objects:       [------------------------ long-lived ----------------]
```

What determines when the GC can reclaim an object **is not the variable name, `new`, or a method returning**, but **reachability**: whether or not a valid reference path from GC roots still exists. An object can escape a method yet remain held via a static field, lambda, queue, or cache. An unreferenced object may not be reclaimed by the GC immediately; reclamation timing is decided by the collector and memory pressure.

### Intuitive Example

Suppose a processing run allocates one million objects:

- 990,000 objects are used only within one request and then become garbage.
- 10,000 objects are retained in a cache or longer-lived state structure.

This is an **illustrative example**, not a default Java ratio. If the GC tries to scan the entire heap as one block every time it needs to reclaim space, it may waste effort examining vast numbers of unchanged long-lived objects. Generational collection exploits this **survival-rate asymmetry** by collecting where new garbage is produced most heavily.

**Object count and byte count are two different perspectives.** One million small objects may take fewer bytes than a few large arrays. A GC algorithm must manage object counts, sizes, allocation rates, survival rates, and reference-write costs together.

## 3. Young, Old, Survival, and Promotion

With **Generational Shenandoah**, the heap is logically organized into two generations:

| Young generation | Old generation |
|---|---|
| Holds most newly allocated objects | Holds objects that have survived collection/promotion |
| Many objects die quickly, so there is often substantial reclaimable garbage | Survival rate is usually higher; collection may require more involved marking work |
| Collected frequently to free temporary allocations | Collected based on demand and space pressure |
| Surviving objects may stay in young or be **promoted** to old | Once in old, usually managed by old/mixed/global GC activities |

Conceptual diagram:

```text
                 Allocation
                      |
                      v
                +------------------+
                |  YOUNG           |
                |  new, short-lived|
                +------------------+
                       |      |
          no longer     |      | still alive after GC,
          referenced    |      | eligible for promotion
                       v      v
                   RECLAIMED +------------------+
                             |  OLD             |
                             |  longer-lived    |
                             +------------------+
                                     |
                           when no longer reachable
                                     |
                                     v
                           old/mixed/global GC
```

One pitfall to avoid: **do not equate Generational Shenandoah with the fixed `Eden + S0 + S1` layout often used in older books to describe Serial/Parallel/G1**. Generational Shenandoah operates on **heap regions**, has dynamic mechanisms to partition space between young and old generations, uses concurrent marking/evacuation, and uses promotion strategies suited to its own design. The Eden/survivor model is a useful intuition for object age, not an exact implementation diagram for every collector.

### Promotion Does Not Depend Only on Wall-Clock Time

“Old” in GC does not simply mean existing for 10 seconds or 5 minutes. Age is generally based on **survivals across GC cycles**, collector policies, and heap conditions. Objects may be copied/promoted or an entire region handled according to Shenandoah's policy; a program must not rely on a fixed age or promotion threshold for correctness semantics.

For example, if a request holds a buffer for 3 seconds during which no young GC occurs, the GC may not treat that buffer as an object that has survived multiple collections. Conversely, when the allocation rate is very high, an object living a few hundred milliseconds may pass through many GC cycles.

## 4. Why Does Generational Collection Reduce Total Collection Work?

**Traditional Shenandoah (single-generation `satb`)** is designed to perform much of its mark/evacuate/update work concurrently to keep pause times low. However, if it repeatedly processes a wide portion of the heap when most garbage sits among young objects, the collector can spend more CPU and memory bandwidth than necessary.

**Generational Shenandoah** adds a distinction between young and old:

1. **Young collection** focuses on reclaiming newly dead objects instead of repeatedly re-marking the entire old generation.
2. **Old generation** is collected separately in line with the fill rate and survival rate of long-lived objects.
3. **Mixed collection** can process young regions along with **old regions** identified as beneficial to reclaim, after old marking identifies candidates.
4. **Global collection** may still be needed when heap conditions or pressure require a broader evaluation.
5. An **adaptive** controller tunes the balance between both generations based on allocation/survival characteristics and available memory.

This is a way to reduce **GC cost per reclaimed byte** in suitable workloads. It **does not reduce how many bytes the application allocates**, nor does it **make every GC free**. Generational GC also adds overhead for managing generations and tracking cross-generation references.

### Conceptual Comparison

| Characteristic | Single-generation Shenandoah `satb` | Generational Shenandoah |
|---|---|---|
| Young/old split | No | Yes |
| Young collection targeting most new garbage | Not via a separate generation | Yes |
| Separate old marking / reclamation | Not via an old generation | Yes |
| Remembered set between old and young | Not needed to bound young roots like a generational collector | **Needed** to preserve correctness when scanning only young |
| Collection policy | Concurrent GC, mode heuristics | Concurrent GC **with generational balancing**, `adaptive` |
| Expected fit | Workloads needing low pauses, profile needs measurement | Many short-lived allocations, large old live set, need to cut GC work |
| Performance verdict | Cannot generalize good/bad | **Not guaranteed to always be faster**; must measure throughput/latency/RSS/CPU |

In both modes, Shenandoah still prioritizes **low pauses** via concurrent work. However, because GC runs alongside the application, it **competes for CPU and memory bandwidth**; when GC cannot keep up with the allocation rate, degenerated/full GC situations with longer pauses can occur. Being “concurrent” **is not a guarantee that every pause is always 0**.

## 5. The Critical Problem: References from Old to Young

Suppose a `Cache` object is already in the old generation, but its field points to a newly created `RequestState` in young:

```text
GC roots
   |
   v
OLD: Cache  ----------------------->  YOUNG: RequestState
         reference                           ^ still alive because old points to it
```

If a young GC **scans only young objects** without knowing about references from old, it could mistake `RequestState` for garbage, leading to incorrect behavior. Therefore, a generational collector must have a way to remember and process **old-to-young references**.

**Remembered set / card table** is the mechanism for tracking old memory regions that may contain references to young:

- When the application modifies a reference field, the JVM's **write barrier** can record the region where the write occurred.
- Information is organized into **cards/remembered sets**, helping the young collector find critical references without scanning every old object on every young cycle.
- During young collection, the GC combines normal roots with old → young reference information to determine which young objects remain reachable.
- When regions or references change after marking/evacuation, appropriate barrier/update mechanisms keep the heap consistent.

**Remember the tradeoff:** avoiding frequent old scans comes with **write barriers, card table updates, remembered-set scanning, and metadata**. A workload that constantly mutates the reference graph between old and young can pay significant overhead; generational gains are not automatic.

### Cross-Generation Reference Example

```java
final class Holder {
    Object current;
}

Holder holder = new Holder();    // assume it has existed long enough and is in old

// Across many requests:
holder.current = new byte[1024]; // new object may be in young
```

This is a **snippet inside a method for illustration**, and Java source cannot force which generation an object resides in. If `holder` is in fact in old, `current` is an old → young reference and the GC **must know** about that reference. Replacing `holder.current` with a new array allows the previous array to become garbage if no other reference path exists.

## 6. Young, Old, Mixed, and Global Collections

In Generational Shenandoah, distinguish the types of GC work rather than lumping everything into “a Full GC”:

| Term | Meaning | What to look for in logs |
|---|---|---|
| **Young GC** | Prioritizes young regions; reclaims short-lived garbage, handles promotion | Young cycle frequency, bytes reclaimed, promotion volume, duration |
| **Old marking** | Marks live/dead in old to find reclaimable candidates | Concurrent old work duration, CPU, and old pressure |
| **Mixed collection** | Collects young along with some prepared old regions | Old reclaim ratio, CPU/concurrent work level, region count |
| **Global collection** | Covers a broader scope when heap/collector conditions demand it | Whole-heap events, memory pressure, latency |
| **Degenerated/Full GC** | Emergency fallback when concurrent work falls behind or special conditions occur | Unusual pauses, allocation failures, heap pressure, possible need for more headroom |

“Old marking” and “old evacuation” may not proceed as a sequence completely isolated from young GCs; activities can coordinate or interleave. Phase details, log names, and region policies can vary across JDKs, so **read actual logs from your target JDK** rather than relying on a fixed diagram.

### Young and Old Capacities Are Not Fixed Numbers Imposed by the Programmer

In the current generational mode, **`ShenandoahGCHeuristics=adaptive` is the supported option**. The collector dynamically adjusts generational sizing and collection timing to balance:

- *Allocation rate* and *survival rate*.
- Current old usage and space needed to reserve for promotion.
- Reserve space for copy/evacuation steps and mixed collections.
- Time/CPU available to complete GC concurrently with the application.
- `-Xmx` limits and actual memory pressure.

Therefore, do not force a rule like “young must always be exactly 1/3 of the heap” onto Generational Shenandoah. Manually setting generation sizes from G1/Serial guides may not match the implementation or supported options.

## 7. Proper Configuration Across JDK Versions

### 7.1. On JDK 24 — **Experimental**

Under **JEP 404**, when a JDK build **includes** Shenandoah:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc* \
     -jar app.jar
```

In Windows PowerShell/CMD, enter on one line:

```text
java -XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms256m -Xmx256m -Xlog:gc* -jar app.jar
```

**JDK 24 is used here only as the lesson's subject version**, not as a recommendation to keep deploying a non-LTS JDK past its normal update cycle for new systems. `-XX:+UnlockExperimentalVMOptions` is for **JDK 24 experimental VM options**, not `--enable-preview` and not a GC-specific name.

### 7.2. On JDK 25–27 — **Product Mode, Opt-In**

JEP 521 promoted Generational Shenandoah from experimental to a product mode in JDK 25. On a JDK build with Shenandoah:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc* \
     -jar app.jar
```

**`-XX:+UnlockExperimentalVMOptions` is not needed** for generational mode in JDK 25+. At the same time, **do not assume JDK 25+ selects generational by default simply by enabling Shenandoah**.

Specifically on JDK 27:

```bash
# Shenandoah using single-generation SATB default:
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version

# Generational Shenandoah (opt-in):
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info -version
```

The JDK 27 launcher documentation notes `ShenandoahGCMode=satb` as the **default**; therefore `-XX:+UseShenandoahGC` **is not enough to enable generational**. When running generational mode, only `adaptive` is supported for `ShenandoahGCHeuristics`; do not take single-generation Shenandoah heuristics like `static`/`compact` and apply them to generational mode.

**JEP 535** aims to make generational the Shenandoah default in **JDK 28** and deprecate SATB. As of the article date, JDK 28 **is not a stable release yet**, so this lesson does not apply that future behavior to JDK 24–27; when upgrading later, re-verify the default on the actual runtime.

### 7.3. Checking Whether Your JDK/Vendor Supports Shenandoah

Not every JDK build packages Shenandoah. Verify:

```bash
java --version
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
```

If the JVM reports **“Option -XX:+UseShenandoahGC not supported”** or a similar initialization error, that is a **capability issue of the JDK build**, not invalid Java source code. Choose an OpenJDK distribution/OS/architecture that includes the collector or use another GC. On JDK 24, `-XX:+UnlockExperimentalVMOptions` must be added when selecting generational mode to avoid experimental option errors.

Inspect effective flags:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal -version
```

On JDK 25+, use the flags above; filter for `ShenandoahGCMode`, `UseShenandoahGC`, and `ShenandoahGCHeuristics`. On JDK 24, add `-XX:+UnlockExperimentalVMOptions` at the start of the command. Use PowerShell `Select-String` or POSIX `grep` depending on your OS when filtering output. **Do not conclude from the command line alone**: inspect the startup GC log to confirm the JVM enabled the intended mode.

## 8. Hands-On: Short-Lived and Long-Lived Objects

### 8.1. A Runnable Simulation Program

Create `ObjectLifetimeDemo.java`:

```java
import java.util.Arrays;

public class ObjectLifetimeDemo {
    // Objects remaining reachable throughout the test run:
    private static final byte[][] LONG_LIVED = new byte[256][];

    // Holds recently allocated short-lived objects.
    // Slots are overwritten, so most older objects become garbage.
    private static final Object[] RECENT = new Object[64];

    public static void main(String[] args) throws Exception {
        for (int i = 0; i < LONG_LIVED.length; i++) {
            LONG_LIVED[i] = new byte[16 * 1024]; // 4 MiB retained
        }

        long start = System.nanoTime();

        for (int i = 0; i < 250_000; i++) {
            // ~488 MiB payload allocated incrementally; only the 64 newest arrays stay referenced.
            RECENT[i % RECENT.length] = new byte[2048];

            // Periodically retain another new array in the long-lived set.
            // Simulates a cache update and creates refs from long-lived storage.
            if (i > 0 && i % 10_000 == 0) {
                LONG_LIVED[(i / 10_000) % LONG_LIVED.length] =
                        new byte[16 * 1024];
                Thread.sleep(2);
            }
        }

        long elapsedMs = (System.nanoTime() - start) / 1_000_000;
        long checksum = 0;
        for (byte[] a : LONG_LIVED) {
            if (a != null) checksum += a.length;
        }
        System.out.println("retained bytes=" + checksum);
        System.out.println("elapsed ms=" + elapsedMs);
        System.out.println("last recent array=" + RECENT[0].getClass().getName());
    }
}
```

**Why is this example meaningful?**

- `LONG_LIVED` keeps many arrays reachable throughout the test, establishing a clear **long-lived live set**.
- `RECENT` retains only the 64 most recent arrays. Once overwritten, most earlier arrays **have no remaining references from the program**, so they can be reclaimed by the GC.
- Storing new arrays into a static array prevents objects from being treated as purely “dead temporary computations” in a benchmark; still, this remains a **simulation**, and JIT/GC have many version-dependent optimizations.
- Periodic `Thread.sleep(2)` does not make objects “old” by any fixed time threshold; it merely gives the GC additional opportunities to run concurrently.
- The program contains no `System.gc()`, avoiding skewing the experiment with forced GC requests.

**Do not infer actual survival rates from source code without measuring.** An array in `LONG_LIVED` is not automatically in old the moment it is assigned; promotion depends on collection cycles and JVM policies. Never rely on memory addresses or loop counts to assert that a specific object has moved generations.

### 8.2. Comparative Run on JDK 24

Compile with JDK 24:

```bash
java --version
javac --version
javac ObjectLifetimeDemo.java
```

**Single-generation SATB mode:**

```bash
java -XX:+UseShenandoahGC \
     -Xms256m -Xmx256m \
     -Xlog:gc*=info:file=shen-satb.log:time,uptime,level,tags \
     ObjectLifetimeDemo
```

**Experimental generational mode:**

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*=info:file=shen-gen24.log:time,uptime,level,tags \
     ObjectLifetimeDemo
```

The commands above use a **POSIX shell** and a JDK 24 build **with Shenandoah**. In PowerShell, write each command on a single line without `\` line continuations. If your machine does not support Shenandoah, this experiment **is not available on that JDK build**, and you should not swap random GC flags just to make the error disappear.

### 8.3. On JDK 25–27

Compile `ObjectLifetimeDemo.java` with the exact target JDK. The same Java program (using no preview APIs) can be run as:

```bash
# Single-generation SATB:
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms256m -Xmx256m \
     -Xlog:gc*=info:file=shen-satb.log:time,uptime,level,tags \
     ObjectLifetimeDemo

# Generational product mode:
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*=info:file=shen-gen.log:time,uptime,level,tags \
     ObjectLifetimeDemo
```

Here **`-XX:+UnlockExperimentalVMOptions` is not needed** for Generational Shenandoah in JDK 25+. On JDK 27, explicitly setting `ShenandoahGCMode=satb` ensures a clean comparison with generational without relying on default behavior.

Rigorous benchmarking requires multiple runs, warm-up, balanced run order, a representative workload (not just this demo), and multiple heap sizes. **Do not assume GC counts, pause durations, or speedup factors in advance**: they vary by machine, JDK version, CPU, heap, and JIT optimizations.

## 9. Reading GC Logs: Proving the Mechanism Is Running

### 9.1. Inspecting Mode and GC Types

In `shen-gen.log`, check startup lines related to:

- **Collector:** `Using Shenandoah` or equivalent information.
- **Mode:** `Generational` or related startup information.
- **GC cycles:** activities labeled Young/Old/Mixed/Global depending on JDK version and log level.
- **Concurrent phases:** marking, evacuation, update references.
- **Fallback:** Degenerated GC, Full GC, allocation failure, or memory pressure warnings.

`-Xlog:gc*=info` can produce many lines; if you need detailed context and your version supports it, increase verbosity purposefully:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*=debug:file=shen-gen-debug.log:time,uptime,level,tags \
     ObjectLifetimeDemo
```

**This illustrative debug command is for JDK 25+**; JDK 24 requires adding the experimental unlock flag. `-Xlog` is the Unified Logging system, requiring neither a Java library nor preview mode. Log volume can be large and affect performance, so use debug logging in diagnostic environments.

### 9.2. What Must Be Measured

| Metric | Why it matters |
|---|---|
| **Allocation rate** (MB/s) | Shows whether the workload creates garbage rapidly; do not count objects alone |
| **Young survival/promotion** | Whether most allocations die early; whether promotion pressures old |
| **Old live set** | Whether large amounts of long-lived data would force a single generation to rescan repeatedly |
| **GC CPU time / cores used** | The collector runs concurrently but still consumes application CPU/bandwidth |
| **Pause time p50/p95/p99/max** | Verifies target latency, not just the average |
| **Throughput & request p99** | Whether GC optimization actually improves application SLA |
| **Heap occupancy, RSS, memory headroom** | Ensures memory does not grow excessively or approach allocation failure |
| **Degenerated/Full GC** | Detects when the collector fails to keep pace with application allocation rate |
| **Old→Young writes / remembered-set overhead** | Explains overhead when the application updates many cross-generation references |

Do not take the throughput of a tiny loop and extrapolate it to overall system performance. This example only helps **observe the phenomenon**, whereas production decisions should rely on real HTTP/queue/batch loads, along with actual `-Xmx`, CPU, instance type, dependencies, and JDK.

### 9.3. JFR Complements the GC Log View

Java Flight Recorder (JFR) supports recording GC events, pauses, allocations, and CPU while the application runs. Example on a JDK with JFR:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
     ObjectLifetimeDemo
```

For **JDK 24**, add `-XX:+UnlockExperimentalVMOptions`. After completion:

```bash
jfr summary shenandoah.jfr
jfr print --events jdk.GarbageCollection shenandoah.jfr
```

Event names and detail levels depend on the JDK, profile, and recording configuration. If a particular event is missing, check JFR metadata and recording settings before concluding GC did not occur. JFR and GC logs can contain internal application details and should be handled under your organization's observability/security policies.

## 10. When Does the Generational Hypothesis Not Bring Major Gains?

Not every workload is full of short-lived garbage. Some cases require caution:

| Workload | Why generational benefit may diminish |
|---|---|
| **Large, mostly static caches** | Long-lived objects dominate; if allocation rate is low, young collections save little |
| **Streaming retaining many buffers long** | Objects thought temporary are held in queues/backpressure across many GCs, easily promoted |
| **Many very large/humongous objects** | Region management/copy costs differ from typical small-object graphs |
| **Constantly changing old ↔ young references** | Remembered-set/write-barrier overhead can become substantial |
| **Heap too small relative to live set** | Concurrent GC lacks headroom, leading to degenerated/full collections |
| **CPU-bound workload with few allocations** | GC is not the bottleneck; differences between collectors are usually tiny |
| **Application with a real memory leak** | Generational mode **does not fix leaks**; reachable objects remain retained in the heap |

### GC Selection Principles

- **G1** is the default collector on many HotSpot builds, balancing throughput and latency; it has generational collection.
- **Generational ZGC** is another low-latency option on supported JDKs; do not conflate its flags or architecture with Shenandoah.
- **Shenandoah `satb`** retains the single-generation mode as a comparison baseline, though it may do more GC work in apps with many young objects.
- **Generational Shenandoah** is worth testing on workloads with many short-lived allocations, low-pause requirements, throughput/heap-footprint focus, and a JDK vendor supporting the collector.

**There is no single “best collector for every application”**. You must compare on the same workload, heap, CPU, JDK, and SLA targets. If long-term security updates are required, choose a supported JDK rather than sticking to Java 24 solely for its experimental mode.

## 11. Testing and Upgrade Responsibilities

### A Repeatable Testing Process

1. Pick a **specific JDK** (vendor, full version/build, OS/architecture) with Shenandoah; record `java --version`.
2. Run a **baseline** using the current production collector, then Shenandoah `satb` and Generational Shenandoah where available. Keep `-Xms`/`-Xmx`, CPU, and input data fixed.
3. Collect **GC logs** (at least mode, cycles, pauses), JFR (if needed), allocation rate, throughput, request latency, and RSS.
4. Warm up sufficiently for JIT and heap to approach steady state, including startup and load-spike phases important to the business.
5. Analyze long-lived objects, promotion events, remembered-set overhead, GC CPU, and degenerated/full GCs.
6. Tune only GC options documented for the **exact version**; generational mode currently supports only **`adaptive` heuristics**, so do not copy legacy `satb` tuning.
7. Repeat multiple runs, compare percentiles rather than a single run, and roll out via canary only when clear criteria are met.
8. When upgrading the JDK or collector, **re-verify defaults and flags**, and maintain configuration rollback capability in case throughput/latency regresses.

### Why Re-Check Defaults as Well?

Changes across releases illustrate why:

| Version | Generational Shenandoah status | How to enable |
|---|---|---|
| **JDK 24** | **Experimental, JEP 404** | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 25** | **Product mode, JEP 521** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 26** | Product mode, **not Shenandoah's default** | Explicit `generational` |
| **JDK 27** | Product mode, **Shenandoah default still `satb`** | Explicit `generational` |
| **JDK 28 (future)** | **JEP 535 aims to switch default**; not yet treated as stable release behavior | When upgrading later, check release notes and actual startup logs |

This is why the module's `SPECIAL_NOTE` requires still-applicable knowledge: JDK 24 guidance emphasizing experimental flags is **accurate for JDK 24**, but **no longer accurate for JDK 25+**; and JDK 28 information must not be treated as a default already present in JDK 27.

## 12. Common Misconceptions

| Claim / issue | Correct understanding |
|---|---|
| “Every Java object is short-lived.” | It is a statistical hypothesis across many workloads; caches, object graphs, and buffers can live very long. |
| “Young GC doesn't need to look at old, so all old→young refs can be ignored.” | **False**; remembered sets/card tables/barriers preserve correctness for young objects reachable from old. |
| “Young = Eden and two fixed Survivor spaces like old textbooks.” | Shenandoah uses heap regions and its own generational policies; do not impose G1/Serial diagrams onto this collector. |
| “Holding an object for 1 second automatically promotes it.” | Promotion does not depend solely on wall-clock time; it relates to GC cycle counts and policy. |
| “Generational means no Full GC.” | **False**; degenerated/full GC can still occur when headroom is lacking or the collector falls behind. |
| “Shenandoah has always been generational since Java 24.” | **False**; JDK 24 mode is experimental, and JDK 25–27 require selecting `ShenandoahGCMode=generational`. |
| “Since Java 25 it is generational by default.” | **False** within JDK 25–27: default is `satb` for Shenandoah per `java` docs; and the collector must be selected with `UseShenandoahGC`. |
| “JEP 535 already made it default in Java 27.” | **False**; JEP 535 targets future JDK 28, do not apply retroactively. |
| “Enabling generational requires `--enable-preview`.” | **False**; Java 24 uses an experimental **VM flag**, and Java 25+ is a product mode. |
| “If application throughput rises, pauses definitely drop too.” | Not directly implied; measure pause percentiles, request p99, CPU, and memory together. |
| “Memory leaks will be solved by splitting young and old.” | Reachable objects are still not reclaimed; you must fix reference retention logic and sizing. |
| “Concurrent GC means no memory headroom is needed.” | GC needs room for evacuation, promotion, and allocation spikes; insufficient headroom can trigger fallback/long pauses. |

## 13. Exercises and Checklist

### Exercises

1. Given 100,000 DTOs living 50 ms and 2,000 cache entries living several hours, explain why generational collection can reduce GC work. What additional metrics must you measure before concluding?
2. Draw the object graph `root → old Cache → young Payload`. Why does the young collector need a remembered set?
3. In a streaming application, a buffer lives 3 seconds while GC runs every 50 ms: why might the buffer get promoted even though “3 seconds” sounds short?
4. Using `ObjectLifetimeDemo` with a 256 MiB heap, run `satb` and generational modes on **a JDK 25+ build with Shenandoah**. Collect logs and count young/old/mixed cycles; do not guess collection counts before running.
5. Repeat the workload with an increased proportion of long-lived data; predict changes in old occupancy, promotions, and GC pressure.
6. On JDK 24, explain the role of `-XX:+UnlockExperimentalVMOptions`. Why is this flag unnecessary on JDK 25+ for generational mode?
7. On JDK 27, run `-XX:+UseShenandoahGC` alone and with `-XX:ShenandoahGCMode=generational`. Compare the mode logs; why should you **not trust an article claiming generational is already the default in JDK 27**?
8. Design a small production-like test: fix JDK/CPU/heap, measure allocation rate, GC CPU, pause p99, throughput, RSS, Full GC count, and application latency. Define rollout/rollback criteria.

### Completion Checklist

- [ ] Understand the hypothesis that most objects die young, while recognizing it is not a universal rule for all workloads.
- [ ] Distinguish young, old, survival, promotion, remembered sets, and cross-generation references.
- [ ] Explain why collecting young can cost less than processing all old objects every time.
- [ ] Recognize that Generational Shenandoah uses **concurrent GC** and **heap regions**, not a fixed Eden/survivor model.
- [ ] Distinguish young, old/mixed/global, and degenerated/full GC.
- [ ] Know **Java 24 = JEP 404 experimental**, **Java 25+ = JEP 521 product**.
- [ ] Know **Java 27 Shenandoah still defaults to `satb`**, requiring opt-in `generational`.
- [ ] Do not confuse VM experimental flags with language preview flags.
- [ ] Collect GC logs and combine with JFR; evaluate allocation/promotion, pauses, and CPU.
- [ ] Do not draw general performance conclusions without testing on a real workload.
- [ ] Choose a supported JDK and verify the actual collector per vendor/platform.

## Official and Still-Applicable References

1. [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404) — JDK 24 design and experimental status, goals of reducing GC overhead and improving throughput/heap utilization.
2. [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521) — promotes generational mode to product status in JDK 25.
3. [Oracle — Java 24 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — confirms JEP 404 in Java 24.
4. [Inside Java — What's New in Java 25 in 2 Minutes](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/) — confirms JEP 521 and JDK 25 flags.
5. [Red Hat — OpenJDK 25 Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features) — compares Java 24 experimental flags and Java 25 product flags.
6. [Oracle JDK 27 — `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `UseShenandoahGC`, `ShenandoahGCMode=satb|generational`, `ShenandoahGCHeuristics=adaptive`, and defaults.
7. [Oracle JDK 26 — `java` launcher](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — confirms generational mode and `satb` default on JDK 26.
8. [Oracle Java 24 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-collector-implementation.html) — general concepts of young/old, allocation, and the generational hypothesis.
9. [OpenJDK — JEP 535: Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535) — **future** JDK 28 plan, not the default of JDK 27.
10. [Oracle Java 27 — GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/) — basis for collector comparison and tuning on current JDKs.
