# Low-Latency GC — Concurrent Marking, Relocation, and Work Parallel to the Application (Java 11+)

## Lesson Objectives

When a Java application serves HTTP requests, transactions, streaming, or workloads with **P95/P99 latency** requirements, you cannot look only at “how many times GC ran”. You must understand **what GC does while the application is still running**, which work must be **stop-the-world (STW)**, and why **concurrent marking** differs from **concurrent relocation**.

From Java 11 to modern JDKs, collectors such as **G1**, **ZGC**, and **Shenandoah** use different strategies to balance **pause time, throughput, CPU, memory headroom, and barrier complexity**. G1 performs concurrent marking but still carries out many evacuations in STW pauses; modern ZGC performs most heavy work concurrently, including relocation; Shenandoah also performs concurrent evacuation and concurrent reference processing with its own implementation mechanisms. No collector turns an application into a real-time system with strictly guaranteed deadlines.

**After this lesson, you will:**

1. Accurately distinguish **concurrent**, **parallel**, **incremental**, and **stop-the-world**.
2. Explain concurrent marking: traversing the reachability graph while **mutator threads** continuously create, modify, and clear references.
3. Understand the role of **write/read/load barriers**, **marking invariants**, **snapshot-at-the-beginning (SATB)**, remembered sets, and forwarding information.
4. Describe **object evacuation/relocation** and why moving objects while the application runs requires updating references safely.
5. Compare G1, ZGC, and Shenandoah around the core questions: which phases run concurrently with the application, which are STW, and where the cost is shifted.
6. Understand version differences: G1 is built into Java 11; ZGC was initially experimental in Java 11 but is a production collector in modern JDKs; **modern ZGC became exclusively generational starting in JDK 24**, so do not use outdated instructions for toggling non-generational mode.
7. Use a **runnable Java 11 program** with `-Xlog:gc` to observe mutators creating allocation pressure while the collector runs, without mistaking collection counts for pause durations.
8. Read GC logs/JFR, measure **tail latency and CPU/memory**, and design realistic A/B tests rather than picking a GC based on marketing claims.
9. Avoid typical pitfalls: undersized heaps, insufficient CPU for concurrent workers, pinned objects, allocation stalls, full/degenerate collections, flawed benchmarks, premature tuning, and claiming “zero GC pause”.

**Special Note:** use only knowledge that **still applies** on Java 11+ and modern JDKs. This lesson distinguishes **historical characteristics to explain compatibility**, but does not present removed flags or options as current production configurations.

---

## 1. Why Do “Low-Latency” GCs Exist?

In the JVM, objects are allocated and many quickly become **unreachable**. A collector must identify memory that can be reclaimed while ensuring the program reads and writes references correctly according to the Java Memory Model and JVM specification.

The problem for latency-sensitive applications is **how long threads are paused**:

```text
Stop-the-world collector (conceptual diagram)

Time  ------------------------------------------------------------->
Application: RUN RUN RUN |------- PAUSED FOR GC -------| RUN RUN RUN
GC work:             ... |  mark / move / update / free | ...
Latency:                 ^ requests can be delayed      ^
```

A low-latency collector tries to shift most of the heavy work into **concurrent phases**:

```text
Mostly/fully concurrent design (conceptual diagram)

Time  ----------------------------------------------------------------->
Application: RUN RUN |short STW| RUN RUN RUN RUN |short STW| RUN RUN RUN
GC:                root init   [mark / relocate ...]    handoff  [cleanup]
CPU:                             GC threads share CPU with mutators
```

These diagrams illustrate only the **concept**, not a guaranteed phase order across every collector or JDK. A collector may still require safepoints, root handshakes, reference processing, termination checks, barriers, and fallbacks; one should never claim “the application is never stopped”.

**Core trade-off:** reducing STW duration typically shifts cost onto **CPU while the application is running, barriers on reference reads/writes, memory headroom, and GC complexity**. As a result, P99 latency may improve, while throughput or resource cost may not necessarily improve.

## 2. Four Terms That Are Commonly Misused

| Term | Core Meaning | Forces Application to Pause? |
| --- | --- | --- |
| **Stop-the-world (STW)** | Mutator threads are paused so the JVM can execute a phase or handshake | **Yes**, during that pause |
| **Concurrent** | GC work overlaps in time with **mutator/application threads** | **Not necessarily**, except for associated pause/sync points |
| **Parallel** | Multiple GC worker threads perform **the same kind of GC work** simultaneously | Can be **STW parallel** or concurrent parallel |
| **Incremental** | Large work is divided into smaller batches/steps | Steps can be STW or concurrent; not synonymous with concurrent |

**Distinction:** G1 typically uses **multiple GC threads during an evacuation pause**. That is *parallel stop-the-world evacuation*: multiple cores execute GC work simultaneously, yet **the application is still paused**. Therefore, do not see `ParallelGCThreads` and conclude “GC runs concurrently with the application”.

Conversely, **concurrent marking** typically uses worker threads competing with the application for CPU. It is concurrent with *mutators*; the marking itself may be processed by **multiple GC workers**.

### Who Is the Mutator?

In GC terminology, the **mutator** is the application/JVM code modifying the heap object graph: allocating objects, assigning field references, adding items to lists, and so on. Mutator threads are not something separate from Java application threads. Saying “GC runs concurrently with mutators” means Java code **keeps executing and modifying references** while GC works.

Example:

```java
Object old = holder.next;   // read reference
holder.next = new Node();   // mutate object graph
Object use = holder.next;   // continue accessing
```

This is illustrative code with application-defined `holder` and `Node`, not a complete program. GC must handle those reads and writes correctly even while marking or moving objects.

## 3. Concurrent Marking: Finding Live Objects While the Graph Changes

### 3.1. What Does Marking Determine?

Marking starts from **GC roots** (such as references on stacks, static fields, and other roots) and follows edges in the object graph to identify **reachable objects**.

```text
GC roots
   |
   +-- A --> B --> C
   |          \
   |           +--> D
   |
   +-- X --> Y

Object Z is no longer reachable => candidate for reclamation
```

If mutators are paused, the graph is relatively stable during marking. When marking is **concurrent**, however, the application can:

- Allocate a new object.
- Assign field `A.child = E`.
- Clear edge `A.child = null`.
- Move an edge from one object to another.
- Move objects across memory regions or generation ages as part of GC activity.

If GC merely traverses a “changing” graph without an invariant, it could **miss an object that is still live** and reclaim memory the application still uses. That is unacceptable.

### 3.2. Write Barriers Preserve the Marking Invariant

The collector inserts runtime operations around reference writes/reads, called **barriers**. They are not Java API calls invoked by programmers; the JIT/interpreter/runtime supplies them according to the chosen collector.

Conceptual example:

```text
Mutator:
    oldReference = object.field
    object.field = newReference

Write barrier:
    notifies / records the relevant reference
    so the concurrent marker does not miss reachable objects
```

Details depend on the collector. Do **not** assume every GC uses the same write barrier or the same SATB policy.

### 3.3. SATB — Snapshot-At-The-Beginning

**G1** uses marking based on **SATB**: logically preserving objects considered live at the start of the marking cycle, even if some references are cleared while marking proceeds.

One idea behind the **SATB pre-write barrier** is recording the old reference before a mutator overwrites an edge, so the marker does not miss objects present in the logical snapshot. Example:

```text
T0: Root --> A --> B       (B is live at start of mark cycle)
T1: Mutator changes A.next from B to C
T2: Marker would not see B if it only reads A.next at T2

The SATB barrier records the old reference B,
so the marker does not treat B as dead merely because the edge changed during traversal.
```

**Consequence:** an object that became unreachable while marking was running may still be marked live according to the snapshot and not reclaimed until a subsequent cycle. This is commonly called *floating garbage*, a valid cost for preserving correctness under concurrent mutation.

Do not confuse SATB with an actual copy of the heap snapshot stored in memory; it is an **invariant model and barrier technique**, not a snapshot file.

### 3.4. Marking Can End with a Short Pause

Concurrent marking does not mean all of marking avoids pausing the application:

- A collector may start marking at a safepoint/handshake.
- There may be a **remark** phase to drain/consolidate work queues and handle reference processing.
- Root scanning, class unloading, or specialized phases may be needed.
- If the collector cannot keep up with the allocation rate, it may have to take a fallback path.

For G1, Oracle documentation explicitly states that **Remark** and **Cleanup** are stop-the-world phases associated with the marking cycle. Thus **G1 has concurrent marking, but not every part of the cycle is concurrent**.

## 4. Relocation / Evacuation: Moving Live Objects

### 4.1. Why Move Objects?

If you only reclaim dead memory slots, the heap can suffer from **fragmentation**. A large new object requires a contiguous region of memory even when total free bytes remain high.

*Moving/compacting* collectors can relocate live objects out of garbage-heavy regions into new regions:

```text
Before:
Region A: [LIVE 1][dead][LIVE 2][dead][LIVE 3] ...

After evacuation:
Region B: [LIVE 1][LIVE 2][LIVE 3][free ...]
Region A: [reclaim entire source region when safe]
```

*Evacuation* usually refers to copying live objects to another region; *relocation/compaction* is the broader concept of moving/condensing layout. Implementations and phase names differ by collector.

### 4.2. The Challenge of Moving Concurrently with Mutators

Suppose a mutator holds a reference `refA` pointing to object A at its old address while the collector copies A to a new address:

```text
T0: Application refA --> old A
T1: GC copies old A to new A
T2: Application reads/writes refA
T3: GC wants to reclaim old region
```

The collector must ensure threads continue interacting with **a single consistent logical object**, rather than reading stale values or mistakenly modifying two inconsistent copies. Mechanisms are needed to locate/redirect objects, track forwarding state, and update references appropriately.

Do **not** assume GC can just copy bytes and immediately free the old region. Between T1 and T3, stale references may still exist on stacks, in fields, or in compiled code.

### 4.3. Load/Read Barriers and Forwarding

One family of solutions places barriers on reference access paths:

```text
Application reads a reference
        |
        v
  GC/runtime inspects reference/object state
        |
        +--> stable: proceed
        |
        +--> relocated:
               resolve/update valid target address
               then proceed with the current object
```

Modern **ZGC** uses techniques involving *colored references/pointers*, metadata bits, and load/store barriers according to current design; barrier details have evolved across ZGC generations. **Shenandoah** uses its own barrier/forwarding and reference-updating mechanisms, which have also evolved across versions. You should not copy a 2018 implementation description and claim the bit layout or forwarding path is identical in JDK 25+.

The key point is that **barriers protect correctness while the application keeps reading and writing objects during relocation**. Their cost occurs on normal execution paths and is part of the trade-off of low-latency GC.

### 4.4. When Can the Source Region Be Reclaimed?

Not immediately after copying an object. The collector must guarantee that references have been updated or old access paths are safely handled so nothing can read freed memory. How the work finishes (remapping/healing references, update-refs, handshakes, epoch changes, etc.) is collector-specific.

**Concurrent cleanup/reclaim** phases can execute while mutators continue allocating objects. However, insufficient headroom, pinned references, or runtime limits can force the collector into fallbacks or stalls.

## 5. Comparing Three Actively Used Collectors

| Property | G1 | Modern ZGC | Modern Shenandoah |
| --- | --- | --- | --- |
| Typical goal | Balance throughput and pause-time goals | Very low latency and scalable heaps | Low latency via concurrent work |
| Concurrent marking | **Yes** | **Yes** | **Yes** |
| Evacuation/relocation | **Mostly STW** (young/mixed evacuation pauses) | **Concurrent** for most relocation | **Concurrent** for most evacuation |
| Has STW phases? | **Yes**, notably evacuation, remark, cleanup | **Yes**, several brief coordination phases | **Yes**, several brief coordination phases |
| Barrier work with mutators | SATB, card/remembered sets, and corresponding barriers | Colored references/barriers and modern scheme | Barriers/forwarding depending on mode/version |
| Heap generations | Generational (young/old) | **Generational-only since JDK 24** | Generational mode available on supported modern JDKs; varies by version/mode |
| Failure modes to watch | Evacuation failure, STW Full GC | Allocation stalls / CPU starvation / insufficient headroom | Degenerated/Full GC fallback when concurrent cycle falls behind |
| Flag to select collector | `-XX:+UseG1GC` | `-XX:+UseZGC` | `-XX:+UseShenandoahGC` if supported by runtime |

**This is a classification of mechanisms, not a performance ranking.** G1 can win on throughput/CPU in specific workloads; ZGC or Shenandoah can reduce tail pauses but require headroom and CPU; if misconfigured, application latency will still be poor.

## 6. G1: Concurrent Marking, Object Movement in STW

**G1** has been available since Java 11 and remains current, commonly serving as the default on popular HotSpot configurations. G1 divides the heap into **regions** and uses a young/old generational model.

A high-level progression:

```text
Young-only collections:
    [STW Young GC: evacuate live objects]

When old occupancy/heuristics indicate marking is needed:
    [STW Concurrent Start] --> [Concurrent Mark]
                                     |
                      application keeps running, creating/mutating objects
                                     |
                          [STW Remark] [STW Cleanup]
                                     |
Mixed collections:
    [STW Mixed GC: evacuate young + selected old regions]
    [STW Mixed GC: ...]
```

G1 uses **SATB** for marking while the application modifies the graph. G1 then selects regions with high garbage / favorable reclamation ratios to collect in smaller pauses compared to scanning/compacting the entire heap every time.

**Core takeaways of the lesson:**

- **Concurrent marking does not mean concurrent evacuation.**
- G1 **evacuation** of regions in young/mixed collections happens primarily in **STW pauses**, which can use multiple GC worker threads in parallel.
- `-XX:MaxGCPauseMillis` is a **goal/heuristic**, not a hard SLA.
- G1 can occasionally encounter a **Full GC** with a longer STW pause, especially when space runs out or evacuation fails.
- A cycle does **not necessarily** trigger concurrent marking during a short test: if few objects survive or heuristics have not triggered marking, logs will show only Young evacuation pauses; that does not prove G1 lacks concurrent marking.

### Why Does `Pause Young (G1 Evacuation Pause)` Matter?

In the practical test below, a G1 line looks like:

```text
[0.094s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 96M->50M(128M) 1.584ms
```

That is an **actual log from one run**, not fixed output across every machine. Interpreting the numbers:

- `0.094s` is the uptime at log time.
- `GC(0)` is the cycle/event ID per the logging implementation.
- `Pause Young ... (G1 Evacuation Pause)` confirms an **STW pause** to evacuate young regions.
- `96M->50M(128M)` shows heap occupancy before/after within the heap/gc-heap context of the log line.
- `1.584ms` is the duration of this pause, **not total GC CPU time and not end-to-end request latency**.

A 1.584 ms pause in a fixture does not prove production has P99 pauses under 2 ms. You must measure under real live sets, CPU quotas, allocation spikes, and traffic.

### SATB and Remembered Sets

- SATB maintains the marking invariant.
- Remembered sets / card tables track cross-region/inter-generational references so G1 can collect regions individually without scanning the entire heap on every pause.
- Those updates carry CPU/memory costs and can lengthen GC pauses under certain conditions.
- If the application mutates references heavily, barrier overhead and remembered-set refinement become important factors to monitor.

## 7. ZGC: Concurrent Marking and Relocation with Mutators

**ZGC** targets **very low pause times** by shifting most heavy work — marking, relocation/compaction, and related tasks — into concurrent phases. On modern JDKs, **`-XX:+UseZGC`** selects this collector on supported builds/platforms.

### Java Versions Must Be Stated Accurately

| Milestone | What You Need to Know Today |
| --- | --- |
| **Java 11** | ZGC appeared as **experimental** with historical platform/version limits; do not use old transition commands as recommended setups for new JDKs |
| **Java 15** | ZGC became a **production** feature |
| **Java 21** | Generational ZGC was introduced |
| **JDK 23** | Generational ZGC became the default choice within ZGC |
| **JDK 24+** | Non-generational ZGC mode **was removed**; ZGC is **generational-only** and `ZGenerational` is no longer a usable flag |

Because the Special Note requires current knowledge, the hands-on examples do **not** use `-XX:+ZGenerational`/`-XX:-ZGenerational` from transitional releases, nor legacy commercial flags. When testing on **actual JDK 11**, use G1 for the baseline example and consult version/vendor documentation for JDK 11's experimental ZGC support; do not assume modern production ZGC commands apply 1:1 to Java 11.

### What Is in a ZGC Cycle?

A conceptual diagram:

```text
Application mutators: RUN  |short pause| RUN RUN RUN RUN |short pause| RUN

ZGC:
  start/root coordination
       |
       +-- concurrent mark / process reachability
       |
       +-- select regions / relocation work
       |
       +-- concurrent relocation and reference healing
       |
       +-- reclaim when safe
```

**This diagram is not an exact phase listing for every JDK.** Generational ZGC has young/old generations, work queues, remembered-set/barrier information, and its own policies. Log event naming can differ between experimental JDK 11 and modern JDK 25.

### Why Does ZGC Need Heap Headroom?

A concurrent collector must **keep pace with the allocation rate**. While GC marks and moves live objects, mutators keep creating new objects and consuming heap.

Without enough headroom:

- A GC cycle may not reclaim enough free space in time.
- Mutators may have to wait to allocate (**allocation stall**).
- A tight CPU quota slows concurrent GC workers, stretching the cycle.
- Barrier and relocation costs can affect throughput.
- The system can hit OOM or unexpected fallback paths if the workload exceeds heap/runtime capacity.

Therefore, when using `-XX:+UseZGC`, the most important parameters are usually **maximum heap size and free headroom** sufficient for concurrent work while the application keeps allocating. Do not raise `ConcGCThreads` arbitrarily: adding workers also competes with the application for CPU.

### Colored Pointers / Barriers — Understand at the Right Level

ZGC uses metadata mechanisms on references and barriers to detect liveness/relocation status and fix up references when needed. This lets **the application continue using the right logical object** even while the collector changes the object's physical location.

Do **not** memorize metadata bit counts, memory addresses, or a barrier sequence from an older article as an immutable rule across all JDKs; modern generational ZGC continues to evolve with major internal changes. For typical Java applications, the interface that matters is **JVM-guaranteed correctness**, while GC/heap choices are validated through performance evidence.

## 8. Shenandoah: Concurrent Evacuation and Reference Updating

**Shenandoah** is a low-latency collector featuring **concurrent evacuation**; it is integrated into modern OpenJDK releases, though **not every distribution/build enables or packages it**. Use `-XX:+UseShenandoahGC` **only when the JVM actually supports it**.

High-level diagram:

```text
Shenandoah cycle (phase names vary by mode/JDK):
    short initialization / root coordination
                    |
           concurrent marking
                    |
             final mark / pause
                    |
          concurrent evacuation
                    |
       concurrent reference updates/cleanup
                    |
              reclaim safely
```

Shenandoah uses barriers/forwarding to protect application accesses to objects being relocated. Across different modes/versions, barrier operations and reference-update phases can be designed differently; you should not claim every release uses the exact same fixed Brooks-pointer algorithm.

### Modern Shenandoah and Generational Mode

In supported modern JDKs/builds, Shenandoah adds a **generational mode** to improve efficiency for short-lived objects. In JDK 25, generational mode became a production feature and can be selected via build-supported options, such as `-XX:ShenandoahGCMode=generational`. However, **do not assume it is the default mode** or that the feature exists in every vendor/JDK 11 build.

For Java 11: Shenandoah is not uniformly available in every JDK 11 build; some vendors provide separate backports. Before using `UseShenandoahGC` on Java 11, verify `java -version`, build info, and supported flags. This lesson does not rely on backport-specific details to explain generally applicable concepts.

### Concurrent GC Still Has Fallbacks

If concurrent marking/evacuation cannot finish in time due to allocation rate, insufficient memory headroom, thread scheduling, or other limits, Shenandoah can enter a **degenerated/full GC** with a longer STW pause. Thus `-XX:+UseShenandoahGC` is not a promise of “always under 1 ms”. Monitor rare fallback cycles too, especially because **P99.9** is sensitive to long-tail outliers.

### Evidence in Real Logs

In the fixture tested in section 10, Shenandoah logs on a supported runtime contain lines such as:

```text
[0.059s][info][gc] GC(0) Concurrent marking roots 0.180ms
[0.060s][info][gc] GC(0) Concurrent marking (unload classes) 0.974ms
[0.061s][info][gc] GC(0) Concurrent evacuation 0.102ms
```

This is an **actual log from a test run** on a JDK with Shenandoah, not a chart guaranteeing cycle lengths. Lines labeled `Concurrent ...` indicate GC work occurring **while mutators can run**, unlike `Pause Young` in G1.

**Note:** the duration of a concurrent phase is **not GC pause time**. Do not sum `0.180ms + 0.974ms + 0.102ms` and report that the application “froze for 1.256ms”. GC workers and the application may have been progressing concurrently for most of that interval.

## 9. Interpreting Phases Along Three Independent Axes

A table helps prevent confusion:

| Phase / Work | Can Be Concurrent with Mutators? | Can Use Multiple GC Workers in Parallel? | Expected Impact |
| --- | --- | --- | --- |
| G1 concurrent mark | **Yes** | **Yes** | CPU/barrier overhead while the application runs |
| G1 young/mixed evacuation | **No**, mostly STW | **Yes** | Causes actual pauses; aims to split into short batches |
| G1 remark/cleanup | **No** during the respective pauses | Yes depending on implementation | Short or long STW depending on workload |
| ZGC concurrent mark | **Yes** | **Yes** | CPU, barriers, live-set headroom |
| ZGC concurrent relocation | **Yes** | **Yes** | Additional work and memory headroom, load/store barriers |
| Shenandoah concurrent mark | **Yes** | **Yes** | CPU/barriers concurrent with mutators |
| Shenandoah concurrent evacuation | **Yes** | **Yes** | Object movement while the app runs |
| Full/degenerate fallback | Depends on collector, often **STW** on many paths | Possible | Long-tail pause / throughput degradation |

**Parallelism among GC workers** is a different axis from **concurrency between GC and the application**. Do not translate both loosely as “parallel GC” and infer identical latency behavior.

## 10. Runnable Java 11 Program: Mutators Generating Allocation Pressure

Fixture goal: create a workload with **many short-lived arrays** plus a set of retained objects while 2 mutator threads remain active. Use `GarbageCollectorMXBean` to observe the **number of collection cycles reported by the JVM**, without treating this count as a measure of pause latency or the collector's phase model.

**The program does not attempt to construct a synthetic object graph to simulate internal barriers.** That is the JVM's responsibility; we must read GC logs/JFR to see what the real collector did.

### 10.1. File `ConcurrentGcWorkDemo.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public final class ConcurrentGcWorkDemo {
    private static final int WORKERS = 2;
    private static final int LOOPS = 120_000;
    private static final int BUFFER_BYTES = 4096;
    private static volatile Object published;

    private static long collectionCount() {
        long count = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionCount();
            if (value >= 0) {
                count += value;
            }
        }
        return count;
    }

    public static void main(String[] args) throws Exception {
        List<byte[]> retained = new ArrayList<>();
        for (int i = 0; i < 24; i++) {
            retained.add(new byte[1024 * 1024]);
        }

        long gcBefore = collectionCount();
        AtomicLong completed = new AtomicLong();
        AtomicReference<Throwable> failure =
                new AtomicReference<>();
        CountDownLatch start = new CountDownLatch(1);
        List<Thread> workers = new ArrayList<>();

        for (int workerId = 0; workerId < WORKERS; workerId++) {
            final int id = workerId;
            Thread worker = new Thread(() -> {
                try {
                    byte[][] recent = new byte[128][];
                    start.await();
                    for (int i = 0; i < LOOPS; i++) {
                        byte[] bytes = new byte[BUFFER_BYTES];
                        bytes[0] = (byte) (i ^ id);
                        recent[i & 127] = bytes;
                        if ((i & 1023) == 0) {
                            published = bytes;
                            Thread.yield();
                        }
                    }
                    if (recent[(LOOPS - 1) & 127] == null) {
                        throw new AssertionError(
                                "missing allocation");
                    }
                    completed.incrementAndGet();
                } catch (Throwable ex) {
                    failure.compareAndSet(null, ex);
                }
            }, "mutator-" + workerId);
            workers.add(worker);
            worker.start();
        }

        start.countDown();
        for (Thread worker : workers) {
            worker.join();
        }
        if (failure.get() != null) {
            throw new IllegalStateException(
                    "Work failed", failure.get());
        }
        if (completed.get() != WORKERS
                || retained.size() != 24) {
            throw new AssertionError(
                    "Mutator work incomplete");
        }

        long gcAfter = collectionCount();
        long delta = gcAfter - gcBefore;
        System.out.println("mutatorThreadsCompleted="
                + completed.get());
        System.out.println("allocatedByMutatorsMiB="
                + (WORKERS * (long) LOOPS * BUFFER_BYTES
                        / 1024 / 1024));
        System.out.println("retainedMiB=" + retained.size());
        System.out.println("gcCollectionCountDelta=" + delta);
        System.out.println("workCompleted="
                + (completed.get() == WORKERS));
        System.out.println("gcObserved=" + (delta > 0));
    }
}
```

**Important points when reading the code:**

- `WORKERS=2`: 2 mutator threads perform allocations concurrently.
- Each thread allocates `120,000` arrays of `4096` bytes.
- `allocatedByMutatorsMiB` is an **estimate of requested payload bytes**, computed with integer division and **excluding** array headers, padding, object metadata, JVM runtime allocations, or GC overhead; it is **not** a measurement of actual heap allocation.
- `retained` keeps 24 arrays of 1 MiB each; `retainedMiB=24` is how the demo checks the number of retained slots, **not measured live-set memory**.
- `recent` keeps a ring buffer of arrays to simulate continuously changing references; `published` is a volatile reference used in the fixture.
- `CountDownLatch` starts the two threads close together; Java threads may be interleaved differently by the scheduler.
- `GarbageCollectorMXBean.getCollectionCount()` gives the collection count reported by each bean; if a bean returns `-1`, the code skips it. You **cannot** know individual pauses, concurrent phases, or application wait times from a count alone.
- The code does not call `System.gc()` to force a full GC, avoiding an operation that can skew latency results.
- If a collector/JDK does not trigger GC in a short run, `gcObserved=false` does not mean the collector does not exist; increase the workload or shrink the heap in the test environment instead of claiming the GC mechanism is broken.

**Note:** this is a **local stress test**, not a standard benchmark for declaring one collector faster than another. Do not run with a tiny heap in production services, and do not infer throughput or tail latency from short startup test times.

### 10.2. Compiling and Running with the Java 11 API

Save the file as `ConcurrentGcWorkDemo.java`. To test **G1**, compatible with Java 11 and modern JDKs:

```bash
javac --release 11 -encoding UTF-8 ConcurrentGcWorkDemo.java

java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc=info ConcurrentGcWorkDemo
```

On a **modern JDK with ZGC**, perform a separate run for comparison:

```bash
java -Xms128m -Xmx128m -XX:+UseZGC -Xlog:gc=info ConcurrentGcWorkDemo
```

On a **JDK/build with Shenandoah**, perform a separate run:

```bash
java -Xms128m -Xmx128m -XX:+UseShenandoahGC -Xlog:gc=info ConcurrentGcWorkDemo
```

**Do not enable multiple collectors simultaneously on a single JVM.** These are three **independent** runs, not three flags to combine together. If the JVM reports `Unrecognized VM option` or an unavailable collector, verify the JDK/vendor/platform rather than silently switching to another collector and recording results as if the requested collector ran.

### 10.3. Program Stdout and GC Logs Must Be Kept Separate

In an actual test run with **G1 on a modern JDK**, the lines printed by the **Java program** were:

```text
mutatorThreadsCompleted=2
allocatedByMutatorsMiB=937
retainedMiB=24
gcCollectionCountDelta=16
workCompleted=true
gcObserved=true
```

The value `gcCollectionCountDelta=16` is an **observed result of that specific run**, not fixed output across every machine. When run with **ZGC**, a test of the same fixture showed `gcCollectionCountDelta=92`; both mutator threads still completed. **Do not infer that ZGC is 92/16 times worse than G1**: GC beans, cycle definitions, thresholds, and heap management do not measure the same unit of work or latency.

The deterministic values produced by the code on a successful run are:

```text
mutatorThreadsCompleted=2
allocatedByMutatorsMiB=937
retainedMiB=24
workCompleted=true
```

Meanwhile, `gcObserved` and the GC count depend on the collector, heap, CPU, JIT optimizations, and timing. When you enable `-Xlog:gc=info`, the JVM also prints **separate GC log lines**, which are not part of the application fixture's deterministic stdout.

### 10.4. Actual Validation Results

The source code was tested with:

- `javac --release 11 -encoding UTF-8` → **PASS**.
- G1: **PASS**, 2 mutators ran, generated the expected allocation volume, logged multiple **`Pause Young (G1 Evacuation Pause)`** events.
- ZGC on a modern runtime: **PASS**, program finished, GC beans recorded activity in the fixture.
- Shenandoah on a supporting runtime: **PASS**, logs clearly showed **`Concurrent marking roots`**, **`Concurrent marking`**, and **`Concurrent evacuation`**.
- Variants ran with `-Xms128m -Xmx128m` without modifying repository/project files; only a temporary test directory was used.

**Experimental warning:** do not use numbers from this single run as a performance report; you must warm up, measure repeatedly, use a realistic workload, and specify SLAs, resources, JDK version, CPU quotas, and heap sizes.

## 11. Reading GC Logs to Distinguish STW and Concurrent Phases

Java 11 and later include **Unified JVM Logging (JEP 158)** via `-Xlog:...`. The simplest form:

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC \
     -Xlog:gc=info ConcurrentGcWorkDemo
```

In Windows PowerShell/CMD, do not use Bash-style `\` line continuations; put the command on **one line**. The equivalent command:

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc=info ConcurrentGcWorkDemo
```

For detailed tag/level output on supporting JVMs:

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc*=info ConcurrentGcWorkDemo
```

A command with `gc*=info` can print **a great many lines**; use it for local investigation and consider writing to a file with rotation/retention in production. `-Xlog` syntax has been supported since Java 9 and remains current; tags and phase names vary by collector and JDK.

### Correctly Identifying Log Lines

| Log Phrase | Intended Meaning |
| --- | --- |
| `Pause Young ... (G1 Evacuation Pause)` | The application experienced an **STW young evacuation** |
| `Pause Remark` / `Pause Cleanup` (G1) | An **STW** marking/cleanup preparation phase |
| `Concurrent Mark`, `Concurrent marking` | GC performs marking **concurrently with mutators** |
| `Concurrent evacuation`, `Concurrent relocation` | GC moves live objects during a concurrent phase |
| `Allocation Stall` | A mutator could not allocate fast enough because of GC/memory |
| `Full GC` / `Degenerated GC` | Likely a fallback path with a long pause |
| `GC(n) ... Xms` | Duration of the **logged event**, not by default the time the entire JVM was paused |

**Important question:** does a line `Concurrent marking 120ms` mean requests were paused for 120 ms? **No.** It means the concurrent phase spanned 120 ms, during which Java code could keep running. Conversely, a line `Pause Young 5ms` usually reflects an actual STW pause and can affect request latency.

### When Collector Logs Do Not Print the Expected Phase

If the G1 fixture only produces Young pauses without Concurrent Mark, it may simply be because heap occupancy and live-set size did not cause G1 to trigger concurrent marking during the short test. Do not relabel Young evacuation as concurrent mark. To study G1 marking, use a workload that retains more old objects longer, sufficient heap pressure, and matching logging; **there is no need to force a series of obsolete internal flags** just to see a specific keyword.

## 12. JFR and Metrics: Observing Concurrent GC Without Reading Logs by Eye

You can combine GC logs with **JDK Flight Recorder** for timeline analysis:

```bash
jcmd -l
jcmd 12345 JFR.start name=GcStudy settings=profile disk=true maxage=10m maxsize=64m
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=GcStudy filename=gc-study.jfr
jcmd 12345 JFR.stop name=GcStudy
```

`12345` is only an **illustrative** PID; use the actual PID from `jcmd -l`. Relative filenames are created by the target JVM in the filesystem/working directory seen by the target, which may differ from the terminal directory where `jcmd` runs.

Once you have the file:

```bash
jfr summary gc-study.jfr
jfr print --events jdk.GarbageCollection gc-study.jfr
```

**Do not assume JFR contains only one kind of GC event.** Depending on JDK/settings, events for GC pauses, phases, allocations, heap summaries, or concurrent phases may differ. Use `jfr summary`/`jfr metadata` to inspect the actual types in the file, then use `jfr print` or JDK Mission Control to analyze.

**`JFR.dump` takes a snapshot and does not stop the recording**; `JFR.stop` ends it. Depending on settings, low-detail or disabled events may not appear. JFR files can contain class/method names, host/paths, and sensitive data; apply appropriate access controls and retention policies.

### Which Metrics Should You Monitor?

| Goal | Suitable Metric or Source | Why |
| --- | --- | --- |
| User latency | P50/P95/P99/P99.9 request duration by route/operation | The SLA lives in the application, not in GC logs |
| GC pauses | STW pause duration distribution, max/p99 | Measures intervals where the JVM stops mutators |
| Concurrent GC | Cycle count and concurrent phase durations | Shows concurrent CPU/time consumed |
| Allocation pressure | Allocation rate, young/old occupancy, live-set | GC must keep up with garbage creation rate |
| Headroom | Heap used/committed/max, free before/during cycle | Prevents allocation stalls/OOM |
| CPU contention | GC worker CPU + application CPU + cgroup quotas | Concurrent workers contend with mutators |
| Fallbacks | Full/degenerate collections, stalls, evacuation failures | Long-tail latency often degrades in these rare cases |
| Application throughput | Requests/s, transactions/s, CPU per request | Evaluates the cost traded for low pauses |
| Memory footprint | RSS, native memory, committed heap | The JVM also uses memory outside the heap |
| Business outcomes | Error rate, timeouts/retries/backpressure | GC is only one of many contributing factors |

**Do not evaluate using only `getCollectionCount()`.** Counter semantics differ across beans and collectors. Combine them with pause times, concurrent phase times, CPU usage, and **actual application latency**.

## 13. When Does Concurrent GC Fail to Reduce Latency as Expected?

### 13.1. Heap Too Small

Mutators generate garbage quickly while concurrent GC needs time to mark and copy. If free space runs out before completion, the application can **allocation-stall** or hit a fallback, or even OOM.

**Remediation:** provision enough heap for **live-set + allocation during concurrent cycle + safety margin**, measured rather than copied as a fixed percentage formula from another workload.

### 13.2. Insufficient CPU Quota

In a container with a low CPU quota, concurrent GC threads and application threads compete for the same allotted CPU. A GC cycle can stretch out, driving higher pressure even when individual STW pauses are short.

**Remediation:** monitor cgroup CPU throttling, throughput, JVM CPU usage, and heap pressure; adjust resources/tuning based on real benchmarks rather than increasing GC threads indefinitely.

### 13.3. Write-Heavy Reference Churn

An application that continuously mutates edges (large maps, caches, intrusive linked structures) increases barrier and remembered-set work. The collector remains semantically correct, but throughput can drop.

**Remediation:** measure allocation rate, object lifetimes, and reference mutation patterns; prioritize reducing object churn and improving design when evidence warrants, before touching internal barrier flags.

### 13.4. JNI / Pinned Objects

Certain native/foreign API paths or pinned memory regions can make moving objects harder. The impact varies by collector and JDK and may trigger fallbacks or longer pauses under certain conditions.

**Remediation:** identify native/critical sections, check GC logs, runtime version, and vendor-supported JEPs/flags; avoid claiming every collector has identical pinning behavior.

### 13.5. Reference Processing and Class Unloading

Soft/weak/phantom references, legacy finalization, class unloading, and metadata management all have costs. Some of this work can be concurrent; some still has coordination points. Do not assume “concurrent marking and relocation” means **every single GC task** needs zero pauses.

### 13.6. Full GC, Degenerated Cycles, or Allocation Stalls

These are **long-tail outliers**. An application with good pauses 99% of the time can still violate a P99.9 SLO due to 0.1% long fallbacks. Track fallback counts, causes, and specific contexts.

### 13.7. Overcommit or Off-Heap Memory

Do not treat `-Xmx` as a proxy for RSS or cgroup limits. The JVM also uses native stacks, metaspace, direct buffers, JIT code cache, GC metadata, and native library memory. Setting heap `-Xmx` close to the entire memory limit can cause the process to be OOM-killed even while GC works properly.

### 13.8. Compiler/JIT Warm-Up and Other Effects

In short benchmarks, JIT compilation, class loading, filesystem caches, scheduling, and background services can overshadow GC effects. To compare collectors, warm up sufficiently and run repeatedly under comparable conditions.

## 14. Process for Evaluating a Collector for a Real Application

### Step 1 — Establish SLOs

Examples (illustrative only):

- P99 HTTP latency below a threshold established by the team.
- Minimum required throughput.
- Finite CPU/cgroup limits and memory limits.
- Acceptable rates for timeouts, retries, full GCs, and allocation stalls.

Do not use “max GC pause under 10ms” as the sole application SLO if queueing/I/O remains large.

### Step 2 — Measure Baseline Before Changing Anything

Collect:

- P50/P95/P99/P99.9 latency by endpoint.
- GC pauses, concurrent phase durations, and fallback counts.
- Allocation rate, live heap, occupancy, CPU, RSS, and cgroup throttling.
- Business error rate and throughput.
- Current JVM settings, JDK vendor/version, GC flags, and container resources.

### Step 3 — Compare G1 Against an Appropriate Alternative Collector

G1 is a reasonable starting point for many Java 11+ services. If user-facing tail latency is dominated by G1 pauses and resource headroom exists, test ZGC/Shenandoah on a **supported JDK/build**. Do not enable an experimental collector on Java 11 merely to imitate a newer blog post.

### Step 4 — Hold Workload and Resources Constant

For a meaningful A/B comparison:

- Same JDK build, or explicitly state differences if a GC feature requires a newer version.
- Same CPU/memory limits, heap settings, and storage/network conditions.
- Same allocation workload, live-set, request mix, load shape, and retry patterns.
- Sufficiently long warm-up and sampling duration.
- Repeat multiple times to estimate variance, especially for tail percentiles.

### Step 5 — Compare Trade-Offs Instead of a Single Number

A collector with lower P99 pauses may consume **more CPU**, reduce throughput, or need a larger heap. If the application is already CPU-bound, concurrent GC can compete for resources so **end-to-end latency** does not improve accordingly.

### Step 6 — Uncover Risks During Load Spikes

Test allocation spikes and sustained load, not just steady-state averages. Watch whether the collector starts **falling behind mutators**, leading to stalls or fallbacks.

### Step 7 — Optimize One Change at a Time

Practical order:

1. Choose the collector and heap sized for the requirements.
2. Measure bottlenecks under realistic traffic.
3. Increase memory headroom or CPU when needed.
4. Reduce allocation churn and reference churn in code.
5. Only then try advanced GC knobs documented for the current release and re-measure.

**Do not change dozens of `-XX` flags at once** without knowing which helped or hurt; especially avoid internal/experimental flags no longer appropriate for the JDK version.

## 15. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| “Concurrent = parallel GC workers” | Parallelism can happen inside STW | Concurrent is **with mutators**; parallel is **among GC workers** |
| “G1 marks concurrently, so object relocation is also concurrent” | G1 evacuates young/mixed regions primarily inside pauses | Separate marking from evacuation |
| “G1 with `MaxGCPauseMillis=...` will never exceed it” | Heuristic goal, not a hard SLA | Measure pause distribution and fallbacks |
| “ZGC never has STW pauses” | Still has short coordination/pause points | Say most work is concurrent, not zero-pause |
| “Modern ZGC still has a non-generational mode” | That mode was removed in JDK 24 | Use `-XX:+UseZGC` on supported JDKs |
| “Need to enable `-XX:+ZGenerational` on JDK 25” | Transitional flag is obsolete/removed | Do not use it as a current configuration |
| “Every vendor's Java 11 includes Shenandoah” | Support/backports depend on the distribution | Check JDK/build and flags |
| “Concurrent mark 100ms = 100ms pause” | Mutators can run during the phase | Rely on STW pause durations |
| “Fewer GC cycles automatically means better performance” | Counts differ by collector and do not measure latency | Compare pause p99 + application latency + CPU |
| “Extra headroom is definitely wasted” | Concurrent GC needs space for allocations while running | Right-size based on live-set and pressure |
| “Adding more GC threads is always better” | GC workers compete with the app for CPU | Measure rather than tuning by intuition |
| “Barriers are free” | They add work on reference read/write paths | Compare throughput/CPU alongside pauses |
| “SATB means zero floating garbage” | Snapshot can retain recently dead objects until the next cycle | This is a valid correctness trade-off |
| “Full/degenerate GC cannot happen with low-latency collectors” | Insufficient memory/resources can trigger fallbacks | Monitor long-tail events and stalls |
| “A JFR heap event is a heap dump” | JFR events do not contain the full object graph | Distinguish JFR from heap dumps |
| “Running a benchmark once is enough” | JIT/OS/scheduler noise and tail latency fluctuate | Warm up, repeat runs, measure quantitatively |
| “`-Xmx` equals container RSS” | The JVM also uses native memory outside the heap | Track RSS and memory limits |
| “Not seeing concurrent mark in GC logs means the JVM lacks it” | The workload may not have crossed the trigger threshold | Check thresholds, phases, and log level |
| “Every collector uses the same write barrier” | Implementations and generations differ | Learn invariants first, details by version |
| “Low GC pause => low request latency” | Requests also involve DB/network/queues/locks | Measure the application end-to-end |

## 16. Exercises and Solutions

**Exercise 1 — Concurrent vs. parallel.** A GC uses 8 workers to evacuate objects during an STW pause. Is that GC concurrent with mutators? **No.** That is parallel GC work while the application is paused.

**Exercise 2 — G1.** Does G1 have concurrent marking? **Yes.** Does G1 perform concurrent evacuation of all young/mixed regions in Java 11? **No**, evacuation happens mainly in STW pauses.

**Exercise 3 — SATB.** Object B was live when marking started, then the edge to B was cleared. Why might B be kept through the current cycle? SATB treats B as **live according to the logical snapshot**, ensuring safety while mutators modify the graph.

**Exercise 4 — Barriers.** When a mutator writes a reference during marking, what might GC need to do? **Record or process the old/new reference** per the collector's invariant to avoid missing live objects.

**Exercise 5 — Relocation.** Why can a concurrent GC not simply copy object A and immediately free the old address? Because old references may still be in use by mutators; **forwarding/healing/remapping/barriers** and safety checks are required before reclamation.

**Exercise 6 — G1 log.** What does `Pause Young (G1 Evacuation Pause) ... 2ms` tell us? There was an **STW pause** of about 2 ms for that event. It does not prove service P99 latency is 2 ms.

**Exercise 7 — Concurrent log.** Does `Concurrent marking 120ms` mean requests were stopped for 120 ms? **No**. That is the duration of a concurrent phase that can overlap with application execution.

**Exercise 8 — ZGC version.** On JDK 25, do you need `-XX:+ZGenerational` to select generational mode? **No**; non-generational mode was removed in JDK 24, so use `-XX:+UseZGC` on supported JVMs.

**Exercise 9 — Shenandoah availability.** Can you assume every JDK 11 has `-XX:+UseShenandoahGC`? **No**, it depends on vendor/backports.

**Exercise 10 — Heap.** If ZGC frequently hits allocation stalls, will simply lowering `-Xmx` help? **Not by default**; inspect headroom, allocation rate, live-set, CPU, and memory limits.

**Exercise 11 — CPU.** Can concurrent workers slow an application down even with low pauses? **Yes**, when CPU is contended or throttled.

**Exercise 12 — Count.** In the fixture, G1 shows 16 collections while ZGC shows 92. Which collector is definitely better? **Impossible to tell** from counts alone; you must measure pauses/application latency/throughput and understand bean semantics.

**Exercise 13 — JFR.** What should you use to inspect phases/pauses alongside request latency? **GC logs, JFR/JMC, and metrics/traces**; not heap size alone.

**Exercise 14 — Full GC.** Does a low-latency GC guarantee zero long fallbacks? **No**; you must monitor full/degenerate cycles, allocation stalls, and failures.

**Exercise 15 — Heap memory.** Why does `Xmx=4G` not guarantee a 4 GiB container is enough? Because of metaspace, code cache, stacks, direct/native memory, GC metadata, and OS overhead.

**Exercise 16 — Java 11.** Does `javac --release 11` on a newer JDK prove the program ran on actual JDK 11? **Not yet**; you must test on a Java 11 runtime if that is your support commitment.

### End-of-Lesson QA Checklist

1. Can you accurately distinguish STW, concurrent, parallel, and incremental?
2. Can you explain concurrent marking while the object graph mutates?
3. Do you understand the role of SATB and barriers in preserving correctness?
4. Do you distinguish concurrent marking from concurrent relocation?
5. Do you describe G1 evacuation as STW rather than calling it concurrent?
6. Do you understand that modern ZGC is generational-only since JDK 24?
7. Do you verify Shenandoah availability by vendor/JDK?
8. Can you identify `Pause` and `Concurrent` lines in GC logs?
9. Do you distinguish concurrent phase duration from application pause time?
10. Do you measure headroom, CPU quota, throughput, and tail latency?
11. Do you watch for allocation stalls, full/degenerate GC, and OOM?
12. Do you test on an actual Java 11 runtime when required, not just `--release 11`?
13. Do you avoid obsolete/experimental flags that no longer apply?
14. Do you use JFR/GC logs from **realistic workloads** to test hypotheses?
15. Do you manage logging overhead, recording files, and sensitive data?

## 17. Official and Current References

- [Oracle Java SE 11 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/11/gctuning/garbage-first-g1-garbage-collector3.html): G1, concurrent marking, SATB, mixed evacuation, and STW phases.
- [Oracle Java SE 25 — Garbage-First GC](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): G1 in modern JDKs, pause goals/marking.
- [Oracle Java SE 25 — Available Collectors](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html): choosing G1 or ZGC by latency/throughput goals.
- [Oracle Java SE 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): generational-only ZGC and removal of `ZGenerational`.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:+UseG1GC`, `-XX:+UseZGC`, `-XX:+UseShenandoahGC`, and build-supported JVM flags.
- [OpenJDK JEP 333 — ZGC: A Scalable Low-Latency Garbage Collector](https://openjdk.org/jeps/333): origin of ZGC in JDK 11.
- [OpenJDK JEP 377 — ZGC: A Scalable Low-Latency GC (Production)](https://openjdk.org/jeps/377): production ZGC since Java 15.
- [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): generational ZGC.
- [OpenJDK JEP 490 — Remove the Non-Generational ZGC Mode](https://openjdk.org/jeps/490): removal of non-generational mode in JDK 24.
- [OpenJDK JEP 379 — Shenandoah: A Low-Pause-Time Garbage Collector (Production)](https://openjdk.org/jeps/379): concurrent evacuation/production Shenandoah.
- [OpenJDK JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): experimental phase of generational Shenandoah.
- [OpenJDK JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): generational Shenandoah in modern JDKs.
- [Oracle Java SE 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collection count/time and counter limitations.
- [Oracle Java SE 11 — java Command / Unified Logging](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-Xlog:gc` and GC logging on Java 11.
- [Oracle Java SE 11 — jcmd](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html): inspecting a running JVM.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR built into OpenJDK 11+.
- [JDK Mission Control project](https://openjdk.org/projects/jmc/): analyzing JFR, threads, memory, GC, and runtime events.

**Conclusion:** **concurrent marking** identifies live objects while mutators keep modifying the graph; **concurrent relocation** moves objects while mutators keep accessing them, requiring barriers and forwarding to preserve correctness. **G1 has concurrent marking but evacuation is typically STW; ZGC and Shenandoah move most marking/relocation into concurrent phases.** That trades pause latency for CPU, barrier, and memory headroom—**never a promise of zero pauses or real-time behavior**. Read `Pause` vs `Concurrent` in GC logs, correlate JFR with P99 latency, and test on the right JDK and workload to select the appropriate GC.