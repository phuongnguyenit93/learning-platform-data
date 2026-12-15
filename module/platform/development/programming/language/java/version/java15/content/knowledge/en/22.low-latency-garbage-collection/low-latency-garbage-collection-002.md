# Concurrent Collection with Application Threads in Low-Latency GC (Java)

**Concurrent garbage collection** is a mechanism that allows **a substantial portion of the garbage collector's (GC) work to execute while Java application threads continue running**. This is one of the primary ways to reduce GC pauses and improve latency, especially **p95/p99/p99.9 response times** for services requiring consistent responsiveness.

In the context of **Java 15**, **ZGC (JEP 377)** and **Shenandoah (JEP 379)** reached production status in builds that support them. These collectors perform heavy operations such as marking live objects and/or relocating objects **concurrently with application threads**. **G1** also has a concurrent marking phase, but still primarily reclaims memory regions using **stop-the-world evacuation pauses**. All three remain relevant choices in modern Java; implementation details have continued to evolve across newer JDK releases.

**Key point:** *concurrent* **does not mean every GC step happens without pausing the application**, and *low-latency* **does not guarantee requests will never be slow**. CPU contention, insufficient memory, allocation stalls, full/degenerate collections, other safepoints, and I/O can cause latency even when normal GC phases are very short.

## 1. Mutator, Collector, and Stop-the-World

In GC terminology, a **mutator** is an application thread reading/writing the object graph: creating objects, changing references, handling requests, computing, and updating data. The **collector** is the runtime component that checks which objects remain reachable and reclaims unused memory.

Example:

```java
class Order {
    Object currentCustomer;
}

Order order = new Order();
order.currentCustomer = new Object();
order.currentCustomer = new Object(); // Modifies an edge in the object graph.
```

This is illustrative code, not a program with `main`. The second assignment changes a reference. If GC is traversing the object graph **at the same time**, it must ensure it does not mistake a still-reachable object for garbage simply because application threads just mutated the graph.

Three concepts to keep separate:

| Term | Exact Meaning |
| --- | --- |
| **Stop-the-world (STW)** | Pausing Java application threads at a synchronization point so the JVM can perform work such as GC |
| **Parallel GC work** | Multiple **GC worker threads** perform work simultaneously; the application **may still be paused** |
| **Concurrent GC work** | GC works **concurrently with running mutator threads**; CPU and memory bandwidth are shared |

A collector can be both **parallel** and **concurrent**, but the two terms are not synonymous. For example, G1 uses multiple GC workers in parallel during STW evacuation pauses and also marks the heap concurrently outside those pauses.

### Visualizing the Timeline

```text
Time ----------------------------------------------------------------->

STW-focused:
Application RUN -------| PAUSE GC |------- RUN ------| PAUSE GC |----
Collector               [ GC workers ]                 [ GC workers ]

Mostly concurrent:
Application RUN --|P|-------------------- RUN -----|P|----- RUN ------
Collector        [concurrent mark ...]              [other GC phases]

Low-pause concurrent:
Application RUN --|p|--- RUN ---|p|---- RUN -----|p|--- RUN ----------
Collector       [mark + relocate + remap mostly concurrent]
```

`|P|` or `|p|` represents **illustrative pause points**, not a promise that a given collector's phases, pause counts, or pause lengths always look like this diagram. An actual GC cycle may contain multiple concurrent phases and multiple brief synchronization points, and low-memory situations can alter behavior significantly.

**Conclusion:** the goal of low-latency GC is to **move expensive work out of STW intervals**, not to eliminate all GC work or every type of JVM pause.

## 2. How Can GC Run Alongside the Application?

A GC must determine which objects are **alive** by tracing reference paths from **GC roots** such as stacks, static references, and other runtime roots. However, while the collector traverses the object graph, mutators can:

1. Allocate new objects.
2. Change a field from reference A to B.
3. Clear a reference so an old object becomes unreachable.
4. Move an object into another data structure.
5. Access an object while GC is relocating it.

If GC ran completely concurrently **without a coordination protocol**, it could miss a live reference, leading to memory safety errors. The JVM therefore uses **barriers, metadata, and synchronization points** to preserve correctness.

### Read/Write Barriers

A **barrier** in the GC context is a small piece of work inserted by the JVM/compiler/runtime around certain reference operations. It does **not** mean a Java synchronization construct like `synchronized` or a method call that developers must write manually.

- **Write barrier:** when code modifies a reference, the JVM may record old/new references or update metadata so the collector does not miss edges it needs to inspect.
- **Load/read barrier:** when code loads a reference for use, the JVM may check object/reference state, supporting relocation or forwarding if the collector requires it.
- **Remembered sets / card tables:** track cross-region or cross-generation references, avoiding a full-heap scan on every collection.
- **Safepoints/handshakes:** runtime mechanisms that can briefly stop or coordinate with some or all threads when roots must be inspected, a phase completed, or consistent state ensured.

Specific details **differ across ZGC, Shenandoah, and G1, and change across JDK versions**. Do not assume from one barrier example that every collector inserts the exact same instructions at the same sites.

### Snapshot-at-the-Beginning (SATB)

A common technique in collectors such as G1 and certain Shenandoah modes is **SATB**: the collector logically processes a snapshot of objects reachable at the start of the marking cycle, even as the application continues modifying references.

For example, if object A is reachable at the start of marking and the application later clears the last reference to it, the collector may **temporarily treat A as live for the current cycle** to guarantee safety. A subsequent GC cycle will reclaim A.

Consequences:

- The collector **does not necessarily reclaim every object that became unreachable during that same cycle**.
- Additional metadata/barriers are needed to handle mutations during concurrent marking.
- **Floating garbage** can appear—objects that are already dead but not yet reclaimed due to the logical snapshot timing.
- This is an intentional design trade-off to avoid stopping the entire application for a long time to take a physical heap snapshot.

**Do not misunderstand SATB as copying the entire heap into a separate snapshot.** It is a way of defining and maintaining a logical live set while the heap keeps changing.

## 3. G1: Concurrent Marking, Yet Evacuation Remains STW

**Garbage-First (G1)** is the default collector on most HotSpot server-class configurations. G1 targets relatively good throughput and high-probability pause-time goals, while using **concurrent marking** to identify live objects in old-generation regions.

A typical workflow:

```text
Young collections (STW)
         |
         v
Concurrent Start (includes a pause)
         |
         v
Concurrent root/heap marking <---- application keeps running
         |
         v
Remark/Cleanup (includes pauses)
         |
         v
Mixed collections: evacuate eligible young + old regions (STW)
```

In G1:

- **Concurrent mark** finds reachable objects while mutators continue running.
- **Young/Mixed evacuation pauses** still pause application threads to move objects out of the collection set.
- **Remark** and parts of **Cleanup** can involve STW synchronization.
- Under severe memory pressure, G1 may fall back to a **Full GC** with a longer pause duration.
- `-XX:MaxGCPauseMillis=...` is a **soft goal**, not an absolute upper bound on pauses.

Therefore, G1 is **mostly concurrent**, and should not be described as a collector where every reclamation step is concurrent. If an application requires p99 <escape><</escape>10 ms, measure both **total latency** and actual pauses before concluding whether G1 meets the target.

When an application needs high throughput and GC deadlines are not ultra-tight, G1 is usually a good baseline for comparison before considering ZGC/Shenandoah.

## 4. ZGC: Moving Heavy Work to Concurrent Phases

**ZGC (Z Garbage Collector)** is designed for **low pause times** and large heaps. Starting in Java 15, **JEP 377** promoted ZGC from experimental status to production-ready in supported HotSpot builds. Most marking, relocation, and memory management tasks can happen **while mutators continue executing**, leaving only brief synchronization pauses.

Conceptual overview:

1. The runtime organizes the heap and object/reference state metadata to support tracing and relocation.
2. **Barriers and metadata** allow Java code to keep using references safely while GC updates object states.
3. The collector runs most marking/relocation phases **concurrently with the application**.
4. Certain root coordination or phase-transition moments still require brief pauses or handshakes.
5. Memory is reclaimed/reused once the collector proves safety, not necessarily at the exact instant an object loses its last reference.

**Not every Java operation has the same barrier**, and details of colored pointers, barriers, or generational organization depend on the JDK version. When learning the mechanism, focus on the invariant: **the application always observes a valid object graph model while the collector works**.

### Milestones That Still Matter

| Version | Change | What to Remember |
| --- | --- | --- |
| Java 15 — JEP 377 | ZGC becomes an official production collector | Select with `-XX:+UseZGC`; no experimental unlock flag needed |
| Java 21 — JEP 439 | Generational ZGC introduced to optimize short-lived objects | An evolution of ZGC; older JDKs do not share the same mechanism |
| Java 23 — JEP 474 | Generational mode becomes the default for ZGC | Marks the default behavior transition |
| **Java 24 — JEP 490** | Removes **non-generational ZGC** | Modern ZGC is generational-only; the `ZGenerational` option is removed |

**Do not put `-XX:+ZGenerational` or `-XX:-ZGenerational` into ZGC instructions for JDK 24+**. Those flags belonged to a transitional period and are no longer valid configurations in modern runtimes. To enable ZGC on current JDKs, start with:

```bash
java -XX:+UseZGC -Xmx2g -jar app.jar
```

`app.jar` is an illustrative placeholder for your application, not a file bundled with this lesson. `-Xmx2g` is just an example, **not a recommended heap size for every workload**.

### Heap Headroom Is Essential

A concurrent collector reclaims garbage **while the application continues allocating**. If the allocation rate exceeds the reclamation rate and the heap runs out of space, application threads can be forced to wait for the collector—an **allocation stall**. This can happen **even when normal GC pause logs show extremely short pauses**.

A ZGC heap must be large enough to hold:

- **Live set**: objects that remain reachable and must be kept.
- **Headroom for new allocations** while a concurrent collection has not yet finished.
- Resources for relocation phases and appropriate metadata/collector overhead.
- Capacity to absorb the workload's allocation bursts.

Good practice is to measure live set, allocation rate, stall events, and RSS/container memory together. Do not simply set `-Xmx` equal to live-set size and expect GC to "reclaim instantaneously".

## 5. Shenandoah: Concurrent Marking and Concurrent Evacuation

**Shenandoah** is a collector targeting **low latency**, notable for performing both marking and object evacuation/reclamation concurrently while the application continues running. **JEP 379** made Shenandoah a production feature in **OpenJDK 15**; however, **its availability depends on the JDK vendor, OS, and JVM build**.

Conceptual phases in a traditional SATB Shenandoah implementation:

```text
Start / Initial Mark (brief coordination)
       |
       v
Concurrent Marking ----------> mutators continue working
       |
       v
Final Mark (short pause)
       |
       v
Concurrent Evacuation -------> mutators keep accessing objects
       |
       v
Concurrent Reference Update and cleanup according to mode
       |
       v
Ready for next cycle
```

This diagram is a **learning model**, not a rigid phase list for every mode and version. Shenandoah variants can differ in barriers and reference updating mechanisms.

**JDK 25 — JEP 521** added **Generational Shenandoah** as an official production feature, well-suited to workloads with many short-lived objects. On **JDK 25+ builds that support Shenandoah**, you can test:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xmx2g -jar app.jar
```

This is a collector-selection example for an existing application; it is **not** a command for JDK 17 or Java 15. A JDK build without Shenandoah compiled in will reject the flag. If running JDK 17 or an older release, use the Shenandoah mode supported by that runtime rather than copying JDK 25 flags verbatim.

To enable basic Shenandoah on a supporting runtime:

```bash
java -XX:+UseShenandoahGC -Xmx2g -jar app.jar
```

**Do not confuse Shenandoah with a "never-STW" collector.** It still has synchronization points; when memory runs low or the collector cannot keep up with mutators, **degenerated/full collections or allocation pressure** can occur, depending on mode and version.

## 6. Comparing Concurrency and Design Priorities

| Criterion | G1 | Modern ZGC | Shenandoah |
| --- | --- | --- | --- |
| Primary goal | Balance throughput and pause goals | Very low GC pauses, heap scalability | Reduce GC pauses via concurrent work |
| Marking | Concurrent marking | Mostly concurrent | Mostly concurrent |
| Object evacuation | **Mostly STW** for young/mixed | Concurrent relocation | Concurrent evacuation |
| Stop-the-world | Yes; evacuation is significant | Brief pauses/synchronization | Brief pauses/synchronization |
| Collector CPU | Contends during concurrent phases; STW uses GC workers | Concurrent threads share CPU with mutators | Concurrent threads share CPU with mutators |
| Heap headroom | Must fit live set/allocation | Crucial while GC runs alongside allocation | Crucial for concurrent evacuation |
| When GC falls behind | Evacuation failure / Full GC may occur | Allocation stalls, pressure, and OOM errors may occur | Degenerated/full collections or fallback mechanisms |
| Availability | Usually default in HotSpot | Depends on build/platform | More dependent on build/platform |
| Java 15 milestone | Already present | JEP 377 production | JEP 379 production in OpenJDK |

This table is **for orientation**, and does not mean "ZGC is always fastest" or "Shenandoah always uses the least memory". Real-world results depend on **live set, allocation rate, heap size, CPU quota, workload, build, and OS**.

### When to Consider Which?

- **Online services sensitive to tail latency:** test ZGC/Shenandoah if p99 is heavily impacted by GC pauses and adequate CPU/RAM headroom is available.
- **Batch throughput without ultra-low latency SLOs:** G1 or Parallel GC can deliver better total throughput/cost; benchmark to confirm.
- **Heavily CPU-constrained containers:** concurrent GC competes for CPU with mutators, potentially worsening actual latency or slowing tasks if quota is tight.
- **Low-allocation applications:** switching collectors may yield little improvement; tuning code or I/O is often the real bottleneck.
- **Workloads creating many short-lived objects:** generational collectors can reduce unnecessary scanning work; verify the actual mode and JDK.

## 7. Runnable Java 17+ Example: Observing Mutator and GC Activity

This program **does not implement a GC algorithm itself**. The Java runtime performs GC; the code merely creates a GC-triggering workload and a concurrently running application thread to **observe**:

1. A mutator thread increments an `AtomicLong` counter.
2. The `main` thread continuously allocates many short-lived `byte[]` arrays.
3. `byte[][] recent` retains a small window of objects; overwritten entries become eligible for GC reclamation.
4. `GarbageCollectorMXBean.getCollectionCount()` reads collection counts published by the JVM.
5. The program prints basic facts; **GC logs are where actual concurrent/STW phases are inspected**.

**Crucial interpretation boundary:** observing the mutator counter increment during the allocation loop and the GC counter increment **is not sufficient to prove which specific GC phase overlapped which application work at each instant**. To identify actual phases, inspect GC logs/JFR and analyze timestamps.

Save **`ConcurrentGcDemo.java`** as UTF-8:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public class ConcurrentGcDemo {
    private static long collectionCount() {
        long total = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long n = bean.getCollectionCount();
            if (n > 0) {
                total += n;
            }
        }
        return total;
    }

    public static void main(String[] args) throws Exception {
        AtomicBoolean running = new AtomicBoolean(true);
        AtomicLong work = new AtomicLong();
        CountDownLatch started = new CountDownLatch(1);

        Thread background = new Thread(() -> {
            started.countDown();
            while (running.get()) {
                long n = work.incrementAndGet();
                if ((n & 4095L) == 0) {
                    Thread.yield();
                }
            }
        }, "application-mutator");

        background.start();
        started.await();

        long beforeWork = work.get();
        long beforeGc = collectionCount();

        byte[][] recent = new byte[128][];
        for (int i = 0; i < 64_000; i++) {
            byte[] block = new byte[8192];
            block[0] = (byte) i;
            recent[i % recent.length] = block;
        }

        long afterWork = work.get();
        long afterGc = collectionCount();
        running.set(false);
        background.join();

        System.out.println("allocatedMiB=500");
        System.out.println("mutatorProgressed=" + (afterWork > beforeWork));
        System.out.println("retainedSlots=" + recent.length);
        System.out.println("gcDetected=" + (afterGc > beforeGc));
        System.out.println("gcBeansPresent=" +
                !ManagementFactory.getGarbageCollectorMXBeans().isEmpty());
    }
}
```

### Compiling and Running Across Collectors

The example uses standard APIs on **Java 17+** and requires no external libraries:

```bash
javac -encoding UTF-8 ConcurrentGcDemo.java

java -Xms128m -Xmx128m -XX:+UseZGC -Xlog:gc ConcurrentGcDemo

java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc ConcurrentGcDemo

java -Xms128m -Xmx128m -XX:+UseShenandoahGC -Xlog:gc ConcurrentGcDemo
```

These commands are **separate runs**, not enabling three collectors simultaneously. The Shenandoah command requires a JDK build that includes Shenandoah. `-Xms128m -Xmx128m` is an **intentionally small heap to trigger GC easily in the demo**, **not** a recommended configuration for a production application with a similar allocation rate.

**Output from verified runs on JDK 24** with ZGC, G1, and Shenandoah:

```text
allocatedMiB=500
mutatorProgressed=true
retainedSlots=128
gcDetected=true
gcBeansPresent=true
```

The values in the demo were verified with the configurations above. However:

- `allocatedMiB=500` is the **total 64,000 × 8 KiB array data allocated**, not 500 MiB remaining live or 500 MiB RSS.
- `retainedSlots=128` is the **slot count of the reference array**, not proof that all old objects stayed live; most overwritten arrays became eligible for collection.
- `mutatorProgressed=true` shows the background thread ran during the work window; it is not a measurement of GC pause duration.
- `gcDetected=true` shows GC MXBeans recorded collections during the run. GC frequency **is not fixed**; on a larger heap, a different JVM, or a very fast run, results may vary.
- `gcBeansPresent=true` shows the runtime exposes GC management beans; bean count and collection accounting are implementation-dependent.
- `GarbageCollectorMXBean.getCollectionCount()` can return `-1` if count is unsupported; the demo ignores negative values. Counters cannot replace detailed GC event logs.

The program is intentionally **for illustration and observation**, not a formal benchmark for comparing throughput or pause p99. Benchmarking requires warmup, multiple runs, steady load, request latency distributions, and CPU/RAM/container metrics.

## 8. Reading GC Logs to Distinguish Pauses from Concurrent Work

Enable HotSpot **Unified Logging**:

```bash
java -Xms128m -Xmx128m -XX:+UseZGC -Xlog:gc*:file=zgc.log:uptime,level,tags ConcurrentGcDemo

java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc*:file=g1.log:uptime,level,tags ConcurrentGcDemo
```

`gc*:file=...` writes GC events and related tagged phases to a file; the syntax is HotSpot JVM-specific, not a Java language API. For Shenandoah (if supported), change `-XX:+UseZGC` to `-XX:+UseShenandoahGC` and pick a distinct log filename.

Example partial log **observed on JDK 24** with ZGC:

```text
[0.009s][info][gc] Using The Z Garbage Collector
[0.061s][info][gc] GC(0) Major Collection (Warmup)
[0.145s][info][gc] GC(1) Minor Collection (High Usage)
[0.148s][info][gc] Allocation Stall (main) 47.105ms
```

These timestamps and durations are **observations from a single run**, not fixed output or a ZGC latency bound. In particular, **`Allocation Stall (main)`** occurs when an application thread runs out of allocation space while the collector is working; it reminds us that **a concurrent collector does not guarantee requests are never blocked**.

Another G1 log snippet:

```text
[0.007s][info][gc] Using G1
[0.061s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 48M->2M(128M) 1.022ms
```

`Pause Young (Normal) (G1 Evacuation Pause)` represents an STW collection. G1 also logs `Concurrent Mark Cycle` on workloads triggering old-generation marking; the demo primarily creates short-lived objects so it **does not necessarily** produce an old-generation marking cycle on every run.

When inspecting full logs, look for patterns such as:

| Indicator | Interpretation |
| --- | --- |
| `Using ...` | Which collector the runtime actually initialized |
| `Pause ...` | An event recording a stop-the-world GC interval or pause phase |
| `Concurrent ...` | A GC phase running concurrently with Java threads per collector mechanics |
| `Allocation Stall` | Mutator blocked waiting because allocation pressure/GC fell behind |
| `Full GC`, `Degenerated GC`, or similar fallback | Condition requiring investigation of pressure and latency; exact name depends on collector |
| `before->after(capacity)` | Heap usage before/after event, not total process RSS |

**Distinguish three kinds of time:** **concurrent phase** duration (GC working alongside the application), **GC pause** duration (application stopped), and **application response latency** (total request time, including CPU, queuing, locks, GC, and I/O). A 100 ms concurrent phase **does not mean** the application stopped for 100 ms.

## 9. Measuring and Optimizing the Right Metrics

A system with an SLO requiring p99 response <escape><</escape>50 ms should not pick a GC solely based on a marketing claim of "sub-1 ms pauses". You must measure:

1. **GC pause duration and percentiles:** p50/p95/p99/max of pauses, for the actual collector and JDK.
2. **Mutator allocation rate:** MiB/s or GiB/s, especially spikes during large batches/requests.
3. **Live set and heap occupancy:** how much memory must stay live; does the collector have enough headroom to keep up?
4. **Allocation stalls and GC fallbacks:** are application threads waiting for GC or hitting Full GCs under pressure?
5. **Throughput and CPU utilization:** concurrent GC uses CPU in competition with request handlers.
6. **Process RSS/container memory:** `-Xmx` excludes native allocations, thread stacks, JIT code cache, and metadata.
7. **End-to-end latency:** includes queuing, scheduling, locks, DB/network, non-GC safepoints, and GC pauses.
8. **Heap resize/commit/uncommit:** can impact latency through OS memory allocation/return operations.
9. **Worst-case scenarios:** traffic spikes, service startup, full heap, JNI/native dependencies, or cgroup CPU quotas.

Use **Java Flight Recorder (JFR)**, GC unified logs, `jcmd`, and metrics systems to observe. In production, store GC logs with rotation and size limits, and avoid leaving heavy `trace`-level logging enabled long-term without evaluating overhead.

### Tuning Order from Lowest Risk to Highest Risk

- **Measure first, then change collectors.** Record baseline workload, CPU/RAM/SLO, JDK version, and JVM flags.
- Reduce **allocation rate** with sensible data structures; avoid creating millions of useless temporary objects on hot paths.
- Reduce **live set** and unintended memory retention: unbounded caches, unremoved listeners, maps holding long-lived keys.
- Ensure **heap headroom** for concurrent collectors. With ZGC, `-Xmx` is typically the primary tuning lever.
- Check **CPU quota**, core count, and CPU contention between mutator and GC worker threads.
- Consider `-Xms`, `-Xmx`, and commit/uncommit strategy suited to your latency-memory trade-off. Do not assume `Xms=Xmx` is always best; it is a trade-off that can avoid some dynamic memory allocation work while raising RAM consumption.
- Avoid calling `System.gc()` on hot paths to "force immediate collection"; explicit calls can alter behavior/latency and do not guarantee immediate memory release.
- If changing collectors, **A/B test** with the same application and workload across multiple post-warmup runs.

**Do not tune GC by manually tweaking `ConcGCThreads`, barriers, or deep internal flags before gathering data.** Modern collectors have ergonomic heuristics; premature intervention can lower throughput and increase latency.

## 10. Scenarios Where Concurrent GC Is Still Slow

### 10.1. Allocation Rate Exceeds Reclamation Rate

If a system allocates 2 GiB/s while the collector cannot reclaim fast enough and the heap lacks headroom, threads can hit **allocation stalls**. ZGC logs may show short GC pauses while individual requests remain slow. Remediation: inspect allocation rate, live set, heap limit, CPU, and burst patterns; **do not look only at** average GC pause.

### 10.2. Contended CPU

A concurrent collector requires CPU. In a container with only a 1–2 CPU quota, the application and GC compete for execution time. Application p99 latency can worsen even though STW time decreased.

### 10.3. Pressure from Long-Lived Objects and Caches

A cache retaining many reachable objects creates a **large live set**, shrinking reclaimable space. Switching collectors cannot fix a cache design that holds references too long. Inspect retention paths, TTL/size bounds, and unneeded data.

### 10.4. Non-GC Pauses

The JVM can hit safepoints for other reasons; application threads can also block on I/O, lock contention, page faults, OS scheduling, DNS, disk, and network. A clean GC pause p99 does not guarantee a clean request p99.

### 10.5. Collector Fallbacks

Under high heap pressure or adverse conditions, collectors may resort to special mechanisms such as allocation stalls, degenerated/full collections, or out-of-memory errors. **Choosing a low-pause collector does not repeal the rule that the heap is finite.** When memory is exhausted, optimize the workload or heap rather than trying to "disable STW with a flag".

## 11. Do Not Confuse Concurrent with Generational

These two design dimensions are **conceptually independent**:

- **Concurrent vs STW:** is GC work performed while mutators keep running?
- **Generational vs non-generational:** does the heap/algorithm distinguish short-lived vs long-lived objects to collect more efficiently?

A collector can be **generational and concurrent** (e.g., modern ZGC), **generational with mostly STW evacuation** (G1), or **concurrent in a non-generational model** (earlier versions of some collectors).

In **JDK 24+**, ZGC **is generational-only**. In **JDK 25+**, generational Shenandoah became a production feature in builds that include Shenandoah. Consequently, statements like "ZGC is always non-generational" or "Shenandoah is single-generation only" **are no longer true for modern Java**.

Typical Java developers do not manually pick "which objects get GC'd". The JVM tracks reachability automatically; changing collectors is primarily done through **runtime JVM options**, not by rewriting business logic.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Concurrent means **zero pauses** | Safepoints, handshakes, short STW phases, or fallbacks can still occur |
| Parallel GC threads mean the app keeps running | Multiple GC workers can run in parallel **during an STW pause** |
| G1 performs all evacuation concurrently | G1 has concurrent marking, but young/mixed evacuation is primarily **STW** |
| Short ZGC pauses mean requests have no latency spikes | Allocation stalls, CPU contention, and other causes can still create spikes |
| Concurrent GC uses no application CPU | GC threads **compete** for CPU/memory bandwidth with mutators |
| Seeing no GC events in a demo means the collector is broken | Heap size, allocation rate, and demo duration may be insufficient to trigger GC |
| `gcDetected=true` proves GC ran concurrently at every nanosecond with mutators | Timestamped logs/JFR are needed to observe phases and overlap |
| Java 24+ ZGC still needs `-XX:+ZGenerational` | The option was removed; ZGC is generational-only |
| `-XX:+UseShenandoahGC` exists on every JDK | Depends on build/platform; must be verified |
| Generational and concurrent are the same concept | They are two distinct design axes |
| `System.gc()` always triggers a low-latency GC right when desired | No such guarantee; explicit GC can cause side effects |
| Reducing GC pauses always increases throughput | Concurrent GC can use extra CPU and lower total throughput |
| GC can fix leaks caused by code holding references | Reachable objects stay retained; fix retention instead |
| `-XX:MaxGCPauseMillis` is a hard deadline | For G1, it is a **soft goal**, and may not always be met |

## 13. Practical Checklist When Choosing a Low-Latency GC

- [ ] Define **realistic SLOs**: p99/p99.9 response time, throughput, and acceptable pauses.
- [ ] Capture a baseline with identical **JDK build, OS, CPU quota, RAM limit, and heap flags**.
- [ ] Distinguish **GC pauses** from allocation stalls and end-to-end latency.
- [ ] Test G1 first if ultra-low pause requirements are not yet confirmed and you are on the HotSpot default.
- [ ] Test ZGC when response time is highly sensitive to GC; provide sufficient heap headroom.
- [ ] Test Shenandoah if supported by your JDK/platform; do not assume every distribution includes it.
- [ ] Check version flags: **JDK 24+ ZGC is generational-only**; **JDK 25+ generational Shenandoah** is optional where supported.
- [ ] Record GC unified logs; use JFR/metrics for percentiles and correlation with requests.
- [ ] Monitor CPU cost, RAM/RSS, overhead, allocation rate, and live-set growth.
- [ ] Run benchmarks with warmup and representative load; do not treat a 500 MiB allocation demo as production data.
- [ ] Alert on Full/Degenerated GC, allocation stalls, OOM, and rising p99.
- [ ] Avoid calling `System.gc()` or using obsolete flags as temporary workarounds.

## 14. Exercises and Answers

**Question 1.** A GC uses 8 worker threads to reclaim garbage, but all Java application threads are paused during that work. Is this concurrent GC in the sense of "the application keeps running"?

**Question 2.** G1 shows `Concurrent Mark` yet logs `Pause Young (G1 Evacuation Pause)`. Do these two observations contradict each other?

**Question 3.** A service has GC pause p99 = 1 ms, yet request p99 = 150 ms. Can you conclude GC is the sole cause?

**Question 4.** An application uses ZGC with `-Xmx128m` and continuously allocates faster than the collector reclaims. Why do `Allocation Stall` events still occur?

**Question 5.** When upgrading from Java 21 to JDK 25, should you keep `-XX:-ZGenerational` to run non-generational ZGC?

**Question 6.** To run generational Shenandoah on JDK 17, should you copy `-XX:ShenandoahGCMode=generational` directly from a JDK 25 guide?

**Question 7.** The Java demo above prints `mutatorProgressed=true` and `gcDetected=true`. Does that conclusively prove a GC phase overlapped with mutator execution at specific moments?

**Question 8.** A cache holds references to millions of objects no longer needed by business logic. Switching from G1 to ZGC—will those reachable objects be reclaimed?

**Answers:**

1. **No.** That is parallel GC work across GC threads, not concurrent execution with mutator threads.
2. **No.** G1 uses concurrent marking for part of its work and still performs STW evacuation for young/mixed collections.
3. **No.** It could be I/O, locks, CPU contention, allocation stalls, or many other factors. Correlate logs and traces.
4. Because the heap runs out of allocation space while GC is running, mutators must wait or the system suffers memory pressure. Provide headroom, reduce allocation, or tune CPU and heap.
5. **No.** Starting in JDK 24, non-generational ZGC was removed and the `ZGenerational` option is no longer valid. Use `-XX:+UseZGC` and measure on the new JDK.
6. **No.** Generational Shenandoah became an official feature in JDK 25; availability also depends on the build. Use modes actually supported by your JVM version.
7. **Not yet.** You need timestamped GC logs/JFR to identify `Concurrent ...` phases and mutator pause intervals.
8. **No.** GC never reclaims objects that remain reachable. Redesign the cache, add TTL/size limits, or remove unnecessary references.

## Official and Current Documentation

- [OpenJDK — JEP 377: ZGC (Production)](https://openjdk.org/jeps/377): ZGC becomes a production collector in Java 15.
- [OpenJDK — JEP 379: Shenandoah (Production)](https://openjdk.org/jeps/379): Shenandoah moves to production in Java 15.
- [Oracle Java SE 15 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/15/gctuning/z-garbage-collector.html): using ZGC at the Java 15 milestone.
- [Oracle Java SE 25 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): concurrent marking, stop-the-world evacuation, pause goals.
- [Oracle Java SE 24 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): concurrent low-pause GC, heap headroom, and generational-only from JDK 24.
- [OpenJDK — JEP 439 / JEP 474 / JEP 490](https://openjdk.org/jeps/490): Generational ZGC and removal of non-generational ZGC in JDK 24.
- [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521): generational mode becomes a production feature in JDK 25.
- [Oracle Java SE 25 — java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:+UseZGC`, `-XX:+UseG1GC`, GC tuning flags.
- [Oracle Java SE 25 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html): choosing and monitoring collectors suited to the workload.
- [Oracle Java SE 25 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): GC counters exposed by the Java Management API.
- [Oracle — JDK Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-api-programmers-guide.html): platform for runtime event collection and measurement.