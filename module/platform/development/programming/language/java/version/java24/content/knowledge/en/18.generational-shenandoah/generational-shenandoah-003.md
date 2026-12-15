# Young Generation, Old Generation, and Concurrent Collection Cycles

## 1. Goal: Understanding Generational Shenandoah Without Confusing It with Other GCs

**Shenandoah** is a HotSpot garbage collector (GC) aimed at **short application pause times**. It performs time-consuming tasks such as *marking*, *evacuation*, and reference updates mostly **concurrently** with application threads (*mutator threads*), rather than concentrating all of that work into a long stop-the-world pause.

**Generational Shenandoah** combines that concurrent collection model with splitting the heap into a **young generation** and an **old generation**. This lets the JVM collect newly created objects that usually die early without always traversing the entire set of long-lived objects. The goal of JEP 404 and JEP 521 is to improve **sustainable throughput**, resilience to allocation spikes, and memory utilization while preserving Shenandoah's **low-pause** characteristics.

This lesson belongs to the **Generational Shenandoah** chapter in the `JAVA_VERSION_JAVA24` module. Key questions:

1. How do objects enter the young generation, and when are they retained or moved to the old generation?
2. How do young collection, old marking, mixed collection, and global collection differ?
3. Why do concurrent GCs still need short safepoints/pauses, and when might they fall back to *degenerated* or *Full GC*?
4. How do you properly enable the mode on JDK 24, read GC logs, and test with a repeatable workload?

### Version Status — Updated November 2026

| JDK version | Status | How to select Generational Shenandoah |
| --- | --- | --- |
| **Java 24** | **JEP 404 – Experimental** | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **Java 25** | **JEP 521 – Product feature** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`; **no need** to unlock experimental |
| **Java 26–27** | Generational mode continues to be maintained | Select `ShenandoahGCMode=generational`; on these JDKs the default mode when enabling Shenandoah is still **`satb`** (single-generation) |
| **Java 28 (not yet GA as of 11/2026)** | **JEP 535 – targeted**, planned to make generational the default | **Do not treat this plan as current Java 24–27 behavior** |

**Important regarding JDK distributions:** Shenandoah **is not bundled in every JDK build**. Several OpenJDK distributions support it (Red Hat, Amazon Corretto, Azul Zulu, etc.), whereas Oracle binaries have historically excluded this collector. Before testing, check the exact `java` binary for your target vendor and architecture. If the VM reports that `UseShenandoahGC` is unrecognized, **it may be a distribution limitation**, not a syntax error.

> **Principle for avoiding outdated knowledge:** Java 24 is past its normal update cycle and is a non-LTS release. For new development, prefer a supported JDK such as Java 25 LTS, while still learning JEP 404 accurately to understand the change starting in Java 24. Avoid using internal tuning flags from old experimental Shenandoah builds as general recommendations for current JDKs.

## 2. Why Separate Young and Old?

Generational collectors rely on the **weak generational hypothesis**: most objects die quite early, while those surviving multiple collection rounds tend to live longer.

Consider an HTTP service:

- On every request, the application creates DTOs, intermediate strings, builders, and buffer arrays, most of which lose all references when the request completes.
- A set of caches, sessions, configurations, singletons, and core data structures remain alive across many requests.
- If the GC always marks the entire heap every time it wants to reclaim short-lived garbage, it has to process many long-lived objects repeatedly.

Generational Shenandoah organizes the heap into two logical domains:

```text
                    JAVA HEAP — Generational Shenandoah
┌────────────────────────────────────────────────────┐
│ YOUNG GENERATION                                   │
│  New objects, usually short-lived                  │
│  ┌────────┐  ┌────────┐  ┌────────┐                │
│  │  new   │  │  live  │  │  new   │                │
│  └────────┘  └────────┘  └────────┘                │
│                   │                                │
│                   │ survive cycles, promotion      │
│                   ▼                                │
├────────────────────────────────────────────────────┤
│ OLD GENERATION                                     │
│  Caches, long-lived objects, promoted objects      │
│  ┌──────────────┐   ┌───────────────────┐          │
│  │  live data   │   │  dead objects     │          │
│  └──────────────┘   └───────────────────┘          │
└────────────────────────────────────────────────────┘
```

This is a **logical diagram**, not a requirement that the heap consist of two fixed address ranges or split strictly into Serial/G1's Eden + two survivor spaces model. Shenandoah is a **region-based collector**; regions can be assigned young/old roles and sizes are adjusted dynamically based on conditions.

| Aspect | Young generation | Old generation |
| --- | --- | --- |
| Typical object type | Newly created, short-lived | Long-lived, promoted, or placed in old per JVM policy |
| Collection driver | Many objects die fast, need to reclaim allocation space | Long-lived data can become garbage; old regions must be freed |
| Frequency | Usually **higher** under high allocation rates | Usually **lower**, depending on pressure and live-data volume |
| Key work | Mark live young objects, evacuate/reclaim, promote | Mark live old objects, select old regions, reclaim through appropriate phases |
| Runs concurrently with application? | **Yes**, during Shenandoah concurrent phases | **Yes**, especially old marking; old evacuation is typically tied to mixed collections |
| Absolute guarantee of ultra-short pauses? | No | No |

**Do not treat “young = current thread's RAM” or “old = permanent data”.** Both are GC-managed areas; an old object can become garbage at any time, and a young object can survive multiple young collections.

## 3. Allocation, Object Age, and Promotion

### 3.1. Newly Allocated Objects

In typical cases, new objects are allocated in the young generation, potentially via a **TLAB** (*Thread-Local Allocation Buffer*) to reduce synchronization during allocation. Certain large objects or special cases have separate handling paths depending on the JVM/heap, so do not use a rule like “every `new` definitely goes into young” to deduce memory layout in all cases.

```java
byte[] requestBuffer = new byte[4 * 1024];
// Allocates an array while handling a request;
// actual placement is decided by the JVM and collector.
```

### 3.2. Young Collection Determines Live Objects

A **young-only cycle** primarily processes objects in the young generation. It must start from the set of references that can keep young objects alive: thread stacks/local variables, static roots, and references originating from **old to young**. Unreachable young objects can be reclaimed.

If an object remains alive, the GC may **evacuate it within young** or **promote it to old**, depending on age, memory pressure, and current adaptive algorithms. Not every object surviving *one* young GC is immediately promoted; nor is there a fixed age threshold forming part of a Java language contract.

### 3.3. Old Is Not a “Never-Collected” Region

After many requests, a promoted object may have no remaining references:

```java
// Assume the cache held the object long enough for it to be promoted.
cache.remove(cacheKey);
// The object may become garbage if no other references exist.
```

That object requires **old generation** processing cycles to be reclaimed. Therefore, generational mode also needs **old marking** cycles and mechanisms to select/evacuate old regions; if only young collections ever ran, old would gradually fill with unreclaimed garbage.

## 4. Old → Young References and Remembered Sets

A challenge of generational GC: you cannot read references only from **young** objects during a young collection.

```java
final class Registry {
    Object currentRequest;
}

// Registry may have existed long enough to reside in the old generation:
Registry registry = ...;
// A new young object is referenced by an old object:
registry.currentRequest = new byte[1024];
```

This is a **method-body illustrative snippet**, not a standalone program; `registry` must be an existing instance with a `currentRequest` field.

If young GC scanned only local stacks or young objects, it could miss a young object kept alive **solely by an old object**. Generational Shenandoah uses **remembered set / card-table-based tracking** and **write barriers** to track regions where *old → young* references may need inspection.

```text
Old object (long-lived)
┌───────────────────────────┐
│ Registry.currentRequest ──┼──────────────┐
└───────────────────────────┘              │
            ▲                              ▼
      card / remembered set          Young object
      records where old→young       ┌────────────┐
      references may exist          │ byte[1024] │
                                    └────────────┘
```

**Benefit:** a young cycle can accurately identify reachable young objects **without rescanning the entire old heap** on every round.

**Tradeoff:** remembered sets and barriers add reference-write cost, auxiliary memory, and card-processing work. On workloads that frequently update references from long-lived objects to new ones, overhead can be noticeable. Hence generational mode is **not automatically faster** for every application; gains depend on allocation rate, survival rate, and reference mutation patterns.

Shenandoah also uses **SATB** (*snapshot-at-the-beginning*) and barriers to preserve marking consistency while mutators modify the object graph. Do not confuse the **card/remembered set** (tracking cross-generation references) with the **SATB marking barrier** (preserving reachability during concurrent marking). Specific mechanics may evolve across HotSpot releases.

## 5. Concurrent Collection Cycles: Different Levels

### 5.1. “Concurrent” Does Not Mean “Zero Pause”

A Shenandoah collection cycle typically includes:

1. **Short pause to establish state** (*initial marking / root processing*, depending on cycle type).
2. **Concurrent marking**: identifies live objects while the application continues running.
3. **Short pause to finalize/synchronize data** (*final marking*, state transitions).
4. **Concurrent evacuation**: moves selected objects out to reclaim regions, paired with mechanisms to safely update references.
5. **Concurrent reference updates / cleanup**, depending on implementation, freeing unneeded regions.

Exact phase names and details **are not Java SE APIs**, and may differ across Java 24, 25, 26, and 27. GC logs are the source of truth for a given JVM build.

```text
Time ─────────────────────────────────────────────────────►

Mutator:    run ──▌pause▐──── run ──▌pause▐──── run ──────
GC worker:        init ─ concurrent mark ─ evacuation ─ update

▌pause▐ intervals: short if the collector has enough resources
Concurrent phases: GC still uses CPU/bandwidth alongside the app
```

**Low pause is not free:** GC runs concurrently with the application and consumes CPU, memory bandwidth, and reserve memory for moving objects. If the heap is too tight or the allocation rate outpaces GC, the collector may need to use a longer fallback mechanism.

### 5.2. Young-Only Collection

A **young collection** focuses on freeing newly allocated objects:

- Selects young regions that can be reclaimed/evacuated.
- Computes reachability of young objects from roots and old → young references recorded in the remembered set.
- Marks and evacuates objects to keep; long-lived objects may be **promoted** to old.
- Completes reference updates and reclaims old region space.

Key steps are executed **concurrently** with mutators; synchronization/safepoint intervals still exist. Young GC **is not responsible for reclaiming every dead object in old**.

### 5.3. Old-Generation Concurrent Marking

The old generation also has its own preparation cycle:

- When old pressure or heuristic conditions are met, the collector initiates and performs **concurrent old marking**, identifying live old objects.
- Old marking can **interleave with young collections**; depending on version/heuristics, young GC may preempt old marking work to satisfy urgent allocation needs.
- Once liveness data is gathered, the JVM selects eligible old regions to reclaim/evacuate.

**Do not assume “old GC” is always a stop-the-world Full GC**. Old marking can run concurrently. Likewise, do not describe old marking as a single step that moves and reclaims **all** old regions by itself; reclamation may occur across subsequent phases/cycles.

### 5.4. Mixed Collections and Global Collections

In Generational Shenandoah, the following cycle types can appear:

| Cycle type | Goal | Proper understanding |
| --- | --- | --- |
| **Young-only** | Reclaim short-lived young data | Focuses on young; may promote surviving objects. |
| **Concurrent old mark** | Identify live old objects and reclaimable old regions | Old work runs alongside the application; may interleave with young. |
| **Mixed** | Reclaim/evacuate **young plus some selected old regions** | Does not necessarily process every old region in a single pass. |
| **Global** | Process the entire heap when heuristics/conditions require it, instead of young only | Can still include **concurrent phases**; not synonymous with Full GC. |
| **Degenerated GC** | Collector cannot finish some concurrent phases in time | Fallback path with more noticeable **stop-the-world** pauses. |
| **Full GC** | Whole-heap collection as a last resort under severe pressure / lack of progress | Can cause **long pauses**; investigate and avoid in steady-state operation. |

**Do not use “global = full = old” as three synonyms**. These are distinct mechanisms with different triggers and degrees of concurrency.

```text
Young allocations ──────► Young GC ───────────────────────┐
     │                       │                           │
     │                   survivors                       │
     │                       ▼                           │
     └──────────────────► Promotion ─► Old generation     │
                                           │              │
                                concurrent old marking   │
                                           │              │
                                           ▼              │
                                    old candidates       │
                                           │              │
                                           ▼              │
                                     Mixed cycles ◄───────┘

If heap pressure exceeds concurrent GC capacity:
                      Degenerated / Full GC (fallback)
```

This simplified diagram illustrates the **conceptual flow**, not a rigid fixed schedule of GC events. For instance, a **global cycle** may supersede another cycle depending on heuristic decisions.

## 6. Enabling the Right Mode per Version and Checking JVM Support

### 6.1. Pre-Run Checks

```bash
java -version
javac -version
java -XX:+UseShenandoahGC -version
```

On a JDK with Shenandoah, the last command should run and print the version. If it reports **`Unrecognized VM option 'UseShenandoahGC'`** or **`Shenandoah GC is not supported`**, check vendor, OS, architecture, and build details; **do not attempt to fix it with `--enable-preview`**.

**Java 24 command** (requires experimental unlock):

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -version
```

**Java 25/26/27 command** on a JDK supporting Shenandoah:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -version
```

These are **HotSpot VM flags**, not standard options implemented by every JVM. Place them **before** the main class name or `-jar`. In PowerShell, write the command on one line instead of using `\` line continuations.

### 6.2. Shenandoah's Default Mode Differs from Generational Mode

As of **Java 27**, simply enabling:

```bash
java -XX:+UseShenandoahGC -version
```

**does not guarantee** generational mode. In current releases, the default mode **inside Shenandoah** remains **`satb`**, i.e., **single-generation**; this is distinct from **G1 remaining HotSpot's default collector** when no collector is chosen. For controlled comparisons, set the mode **explicitly** on both sides:

```bash
# Non-generational Shenandoah (single-generation)
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -version

# Generational Shenandoah (Java 25+)
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -version
```

With **Java 24**, add `-XX:+UnlockExperimentalVMOptions` before generational mode. **JEP 535**, the plan to switch the default to generational for **Java 28**, is not a shipped feature on Java 24–27 as of writing.

### 6.3. Heuristics: Keep Adaptive Before Tuning

`-XX:ShenandoahGCHeuristics=adaptive` is the default policy. In **generational mode**, current HotSpot documentation states that **only the `adaptive` heuristic is supported**. Do not take old examples with `ShenandoahGCHeuristics=static`, `compact`, or `passive` from other modes and apply them to generational.

Initially, prioritize adjusting the **heap limit (`-Xmx`)** and ensuring enough headroom for concurrent GC to complete, rather than forcing internal flags for young/old ratios, tenuring, or reserve regions. Supported tuning flags depend on the JDK/build; measure and check release notes before changing them.

## 7. Standalone Java Demo Creating Short-Lived and Long-Lived Objects

We need a workload that continuously allocates new objects while **retaining a set of long-lived objects** to exercise both young and old pressure. Create **`GenerationalShenandoahDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class GenerationalShenandoahDemo {
    // Two root arrays that live for the duration of the program.
    private static volatile byte[][] longLived;
    private static volatile byte[][] oldToYoungRefs;

    // Store the latest batch so arrays genuinely escape, avoiding dead-code elimination.
    private static volatile byte[][] latestBatch;
    private static volatile long checksum;

    public static void main(String[] args) {
        int rounds = args.length == 0 ? 400 : Integer.parseInt(args[0]);
        if (rounds < 1 || rounds > 10_000) {
            throw new IllegalArgumentException("rounds must be 1..10000");
        }

        // Roughly 8 MiB of long-lived objects, excluding headers/alignment.
        byte[][] retained = new byte[1024][];
        for (int i = 0; i < retained.length; i++) {
            retained[i] = new byte[8 * 1024];
            retained[i][0] = (byte) i;
        }
        longLived = retained;

        // Root array that may move to old after multiple young cycles.
        oldToYoungRefs = new byte[512][];
        long localChecksum = 0;
        long started = System.nanoTime();

        for (int round = 0; round < rounds; round++) {
            // Each round allocates roughly 2 MiB of new arrays.
            byte[][] batch = new byte[256][];
            for (int i = 0; i < batch.length; i++) {
                byte[] block = new byte[8 * 1024];
                block[0] = (byte) ((round + i) & 127);
                batch[i] = block;
                localChecksum += block[0];
            }
            latestBatch = batch;

            // Reference written into a long-lived root array.
            // Once the root is promoted, this can become old -> young.
            oldToYoungRefs[round % oldToYoungRefs.length] =
                    new byte[4 * 1024];
        }

        checksum = localChecksum;
        double seconds = (System.nanoTime() - started) / 1e9;
        System.out.println("JDK = " + Runtime.version());
        System.out.println("rounds = " + rounds);
        System.out.println("retained arrays = " + longLived.length);
        System.out.println("latest batch arrays = " + latestBatch.length);
        System.out.println("checksum = " + checksum);
        System.out.printf("elapsed = %.3f s%n", seconds);

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("GC bean: %s, count=%d, time=%dms%n",
                    gc.getName(), gc.getCollectionCount(),
                    gc.getCollectionTime());
        }
    }
}
```

**Expected behavior:** 400 rounds allocate at least roughly **800 MiB of temporary array data** along with ~8 MiB of long-lived data and reference updates; actual total allocation also includes root arrays, object headers, etc. That does not mean 800 MiB must fit in the heap simultaneously. With a `256m` heap, multiple GC cycles can be observed, though **exact GC counts and types are not fixed** because they depend on JIT, machine speed, ergonomics, and collector release.

**Demo limitations:** This is an **exploratory** workload, not a JMH benchmark or proof that Shenandoah is faster than G1. Using `volatile latestBatch` lets the arrays escape ordinary optimizations, without requiring all prior batches to remain live: overwriting the reference allows previous batches to become garbage.

### 7.1. Compiling with JDK 24

```bash
javac --release 24 GenerationalShenandoahDemo.java
```

### 7.2. Running on JDK 24: Experimental Generational Mode

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=shen-gen-24.log:time,uptime,level,tags \
     GenerationalShenandoahDemo 400
```

### 7.3. Control Run on the **Same JDK 24**: Single-Generation

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=shen-satb-24.log:time,uptime,level,tags \
     GenerationalShenandoahDemo 400
```

**Note:** On HotSpot JDK 24, `satb` is the single-generation mode, so it does not require experimental unlock. If the JDK vendor lacks the collector, neither run will start; do not silently switch to another GC while still naming the log files `shen-...`.

### 7.4. Same Measurement on JDK 25+ (Product Feature)

Recompile with the appropriate JDK compiler if needed, or run the compatible Java 24 class on the newer runtime:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=shen-gen-25.log:time,uptime,level,tags \
     GenerationalShenandoahDemo 400
```

The log filename is an example when **running JDK 25**; adjust for your actual JDK and **check `java -version`**. On Java 25+, `-XX:+UnlockExperimentalVMOptions` is **not required** for `generational`.

### 7.5. Windows PowerShell: Single-Line Command

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms256m -Xmx256m "-Xlog:gc*:file=shen-gen-24.log:time,uptime,level,tags" GenerationalShenandoahDemo 400
```

The command above applies to **JDK 24 HotSpot with Shenandoah**. PowerShell **does not use Bash's `\`** for line continuation. Check that the log file was generated and verify the collector identification line before comparing numbers.

## 8. Reading GC Logs to Observe Young, Old, and Concurrent Phases

### 8.1. Start with Configuration Details

Read `shen-gen-24.log` for Shenandoah startup messages, heap size, GC mode, and GC worker count. Exact messages vary by vendor and release. Do not see the word “Shenandoah” and assume generational is active: look for **mode information** and signs of young/old cycles.

In addition to logs, check VM flags:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal -version
```

Look for `UseShenandoahGC`, `ShenandoahGCMode`, and heap settings. **`PrintFlagsFinal` displays flags, but does not replace observing actual GC logs.**

### 8.2. Event Groups to Identify

| Log signal (examples; exact names vary by build) | Meaning to verify |
| --- | --- |
| `Young`, `Concurrent mark`, or marking phases for young | Collector is processing short-lived objects / young regions. |
| `Old`, `Concurrent old marking`, old candidate selection notices | Old generation is being marked / regions selected for reclamation. |
| `Mixed`, `Evacuation` with young and old regions | Collection set includes some old regions alongside young. |
| `Global` | Collection cycle across a broader heap scope than young-only. |
| `Pause Init Mark` / `Pause Final Mark` and similar safepoints | **Short pauses** still exist in a concurrent collector. |
| `Degenerated GC` or `Full GC` | Collector had to fall back; inspect causes, pause durations, and headroom. |
| `OutOfMemoryError` / allocation failure | GC could not satisfy the workload in time or heap is insufficient; investigate rather than merely toggling modes. |

**Do not hard-code a parser around a single log line** from one JDK build. When quantifying, group by GC IDs, time/uptime, tags, and GC statistics using tools that understand that exact JDK's logs.

### 8.3. Distinguishing GC Pause Time from Concurrent Duration

Suppose a log shows the sequence:

```text
[...][gc] GC(12) Pause Init Mark (Young) ...
[...][gc] GC(12) Concurrent Mark ...
[...][gc] GC(12) Pause Final Mark ...
[...][gc] GC(12) Concurrent Evacuation ...
[...][gc] GC(12) Concurrent Update References ...
```

**This is an illustrative example only**, not a log measured from this lesson's program; ordering and labels may vary. Only **Pause** lines contribute directly to mutator stop time for that GC, whereas `Concurrent` phases consume CPU **alongside the application**.

When looking at the **total duration of a GC cycle**, do not confuse the entire concurrent span with a **stop-the-world pause**. Conversely, looking only at pauses while ignoring **CPU spent by concurrent workers** can misjudge the throughput tradeoff.

## 9. When Do Concurrent Cycles Fall Behind?

Shenandoah needs **heap headroom** so the application can keep allocating while GC marks and moves objects. Risk arises when:

- **Allocation rate** spikes suddenly, exhausting free young regions before the collector frees space.
- **Old occupancy / live set** is too high, causing promotion failures or too few regions for evacuation.
- GC competes for CPU with the application and cannot finish in time before the heap fills.
- The workload has too many live or constantly changing old-to-young references, making barriers and scanning costly.
- Container memory limits, CPU quotas, native memory, or the heap-to-live-set ratio are poorly matched.

HotSpot may then invoke **degenerated GC** (finishing work at a safepoint) or **Full GC** (a heavier whole-heap fallback). These are not “proof that Shenandoah stopped being concurrent”, but rather **fallbacks when resources or progress fall short**.

**Investigation order:**

1. Confirm the active collector/mode, build version, and heap `-Xmx`.
2. Inspect logs to identify young, mixed/old cycles, and reasons for degenerated/full GC.
3. Observe **post-GC live set**, allocation rate, promotion rate, old occupancy, GC CPU, and free memory levels.
4. Check load spikes, thread counts, container CPU/memory limits, request concurrency, and batch sizes.
5. Increase heap/headroom or reduce allocation peaks **in a controlled manner**, re-run the same workload, and record p95/p99.

**Not recommended:** toggling a slew of internal `Shenandoah*` flags, forcing heuristics to `static`, or pinning young size without evidence. Flags can change between JDKs and some are invalid for generational mode.

## 10. Designing a Sound Comparison

### 10.1. Controlled-Variable A/B Matrix

| Experiment | JDK/GC | Mode selection flags | Data to record |
| --- | --- | --- | --- |
| A | **Same JDK 24**, single-gen Shenandoah | `UseShenandoahGC + ShenandoahGCMode=satb` | Throughput, p95/p99, GC logs, heap, CPU |
| B | **Same JDK 24**, Generational Shenandoah | `UnlockExperimentalVMOptions + UseShenandoahGC + ShenandoahGCMode=generational` | Same as A; evaluate differences on the same JDK |
| C | **Same JDK 25**, single-gen Shenandoah | `UseShenandoahGC + ShenandoahGCMode=satb` | Fresh baseline since VM/JIT/GC differ from JDK 24 |
| D | **Same JDK 25**, Generational Shenandoah | `UseShenandoahGC + ShenandoahGCMode=generational` | Compare against C, do not extrapolate directly from B |
| E (optional) | G1 on same JDK/heap | `UseG1GC` | Reference baseline for a different collector, not to attribute differences solely to “generational” |

Keep constant: JAR/class artifact, request mix, heap size (`-Xms`/`-Xmx`), CPU limits, GC logging, warm-up duration, run counts, database/network backends, and concurrency. **Do not treat a single short run as a production benchmark.**

### 10.2. Key Metrics

| Metric | Meaning |
| --- | --- |
| **Throughput** (req/s, operations/s) | Useful application work completed per unit time. |
| **p50, p95, p99 latency** | User-facing latency; examine tail latency, not just averages. |
| **GC pause max, p95/p99, total pause** | Mutator pauses; do not sum total concurrent duration. |
| **GC CPU / GC overhead** | CPU resources consumed by GC while the application runs. |
| **Young / mixed / global cycle rate** | Frequency of collection types and effectiveness of generational strategy. |
| **Old occupancy and promotion rate** | Whether old garbage accumulates or promotion outpaces collector capacity. |
| **Post-GC live heap and RSS** | How much memory the app actually retains; RSS also includes native memory. |
| **Degenerated/Full GC and allocation failures** | Signals of insufficient headroom or GC falling behind. |

With a demo program that only prints `elapsed`, checksum, and GC bean counts, **there is no HTTP service p95/p99**; use a separate benchmark or load test (e.g., JMH for suitable microbenchmarks, an HTTP load generator for real services), combined with JFR/GC logs.

### 10.3. Qualitative Expectations, Not Guaranteed Percentages

When a workload has many short-lived objects, Generational Shenandoah **can** reduce repeated GC work on the old heap and improve throughput or burst resilience compared to single-generation mode. When a workload keeps most objects long-lived or has heavy cross-generational references, the benefit may be smaller and remembered-set overhead noticeable.

**There is no fixed percentage improvement** across all machines. GC optimization is a data-driven decision that must account for **availability**, memory headroom, CPU, and tail latency.

## 11. Common Pitfalls and Distinguishing Outdated Knowledge

| Symptom | Cause | Current recommendation |
| --- | --- | --- |
| `Unrecognized VM option 'UseShenandoahGC'` | Vendor/build omits Shenandoah or non-HotSpot JVM | Confirm vendor support, use a binary with Shenandoah. |
| `ShenandoahGCMode=generational` rejected on JDK 24 | Mode is **experimental** under JEP 404 | Add `-XX:+UnlockExperimentalVMOptions` on **JDK 24**. |
| JDK 25 supposedly needs experimental unlock per old docs | Applying Java 24 guidance to JDK 25 | JEP 521 **productized** it; JDK 25+ needs no unlock for generational. |
| Only `UseShenandoahGC` enabled, yet GC log shows `satb` | Shenandoah defaults to **single-generation** through Java 27 | Add `-XX:ShenandoahGCMode=generational` when generational is desired. |
| Using `ShenandoahGCHeuristics=static` in generational | Generational mode supports only `adaptive` | Remove this setting, keep default heuristic, and read JDK docs. |
| Seeing many young GCs and thinking old never cleans | Old marking and mixed/global cycles run by heuristic, possibly less often | Read full logs; monitor old occupancy and promotion. |
| Treating `Global GC` as `Full GC` | Confusing a concurrent whole-heap cycle with an STW fallback | Distinguish `Global`, `Degenerated`, and `Full` tags/phases. |
| 1–2 second measurement with erratic throughput | JVM startup, JIT/GC warm-up, CPU throttling, and scheduling noise | Measure longer, multiple runs, identical CPU/heap. |
| Young GC failing, frequent `Degenerated/Full GC` | Lack of free regions/headroom, old pressure, allocation spikes | Analyze cause in GC logs, check live set, increase headroom reasonably. |
| Copying 2022 experimental build tuning flags into 2026 | Internal flags may change or be unsupported | Use only flags verified in your JDK version and real benchmarks. |
| Claiming JDK 27 defaults to Generational Shenandoah | Confusing **JEP 535 targeted JDK 28** with a GA feature | Through JDK 27 the default with Shenandoah remains `satb`; specify generational explicitly. |
| Confusing Generational Shenandoah with Generational ZGC | Two different collectors, different flags | Do not use `ZGenerational` to control Shenandoah; **`ZGenerational` was removed in JDK 24**. |

## 12. Exercises and Application Checklist

### Exercises

1. **Young vs old:** An app handles 10,000 requests, each creating and discarding an array, while a cache holds 100,000 objects. Why is it beneficial for young GC not to re-mark the entire cache each round? **Because many new objects die early**, processing young can reclaim garbage faster than scanning every old object.
2. **Remembered set:** An old object holds a reference to a young object. If marking only traverses the young heap, what is the risk? **The young object could be falsely treated as garbage**; a remembered set/barrier is needed to track old → young.
3. **Concurrent:** Why does an 80 ms Shenandoah cycle not mean the application froze for 80 ms stop-the-world? **Because most of it can be concurrent work**; check actual pauses separately via `Pause` events.
4. **Promotion:** Do objects promoted to old stay alive forever? **No**; once unreachable, old marking/mixed/global collection can reclaim them later.
5. **Version:** On Java 24, what is needed besides `-XX:+UseShenandoahGC` to enable generational? **`-XX:+UnlockExperimentalVMOptions` and `-XX:ShenandoahGCMode=generational`**. What about Java 25? No unlock needed.
6. **Fallback:** Why can Full GCs still happen even with a low-pause collector? **Because concurrent GC can fall behind or run out of free regions**, forcing a fallback and potentially long pauses.
7. **Default mode:** Why is `java -XX:+UseShenandoahGC ...` on JDK 27 insufficient proof of generational mode? Because through JDK 27 the default is **`satb`**; JEP 535 targets JDK 28.

### Checklist

- [ ] Verify the **JDK vendor/binary includes Shenandoah**, rather than relying solely on version numbers.
- [ ] Distinguish **Java 24 experimental JEP 404** from **Java 25+ product JEP 521**.
- [ ] Understand young, old, promotion, and old → young remembered sets.
- [ ] Distinguish **young-only**, **concurrent old mark**, **mixed**, **global**, **degenerated**, and **Full GC**.
- [ ] Understand low-pause does not mean **zero pause** or zero CPU cost.
- [ ] Explicitly use `generational` mode and verify via VM startup/logs/flags.
- [ ] Keep `adaptive` heuristics before tuning Shenandoah-specific flags.
- [ ] Collect GC logs, live set, old occupancy, allocation/promotion, and latency.
- [ ] Compare on the **same JDK, same workload/heap** across multiple runs.
- [ ] Do not present **JEP 535 JDK 28** as a shipped feature in JDK 27.

## Official and Still-Applicable References

1. [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): introduced in Java 24; young/old model, concurrent cycles, remembered sets, and experimental risks.
2. [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521): product feature starting in Java 25; generational mode must still be selected explicitly.
3. [Oracle JDK 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `UseShenandoahGC`, `ShenandoahGCMode=satb/generational`, `ShenandoahGCHeuristics=adaptive`, and GC options.
4. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): confirms single-generation `satb` remains the default in JDK 27.
5. [OpenJDK — JEP 535: Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535): **targeted to JDK 28**, not yet a default change in GA JDKs as of November 2026.
6. [OpenJDK Wiki — Shenandoah GC](https://wiki.openjdk.org/display/shenandoah/Main): Shenandoah architecture, vendor/distribution support, operational docs, and logging.
7. [Red Hat — Release Notes for OpenJDK 25](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): confirms promotion from experimental in JDK 24 to product in JDK 25 and the flags used.
8. [Oracle Java 24 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-collector-implementation.html): general concepts of generations, allocation, aging, promotion, and tradeoffs.
9. [Oracle Java 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): distinguishes ZGC already running in generational mode in Java 24 from Generational Shenandoah; **G1** remains the default GC when no collector is selected.
