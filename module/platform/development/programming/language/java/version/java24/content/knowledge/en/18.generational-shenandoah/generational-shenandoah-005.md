# Comparing Generational and Non-Generational Modes of Shenandoah in JDK 24

## 1. Problem Statement and Version Milestones

**Shenandoah** is a HotSpot garbage collector (GC) designed to keep **application pause times (stop-the-world pauses) low** by performing most object marking and relocation work **concurrently with application threads**. Traditional Shenandoah uses a **single generation (non-generational)**; starting in Java 24, the project adds a **generational mode** to better address the reality that most newly created Java objects die early.

This lesson belongs to the **Generational Shenandoah** chapter of the **JAVA_VERSION_JAVA24** module, focusing on **“Comparing Generational and Non-Generational Modes of Shenandoah in JDK 24”**. We need to distinguish algorithms, workload characteristics, JVM options, logging, benchmarking methodology, and upgrade paths—especially avoiding reusing guidance that only applied to experimental builds.

> **Status updated November 29, 2026:** **JEP 404** introduced Generational Shenandoah in **JDK 24 as an experimental JVM feature**, not a preview language feature. **JEP 521** promoted it to an **opt-in product feature starting in JDK 25**. **On JDK 25–27, the default mode *within Shenandoah* remains non-generational `satb`**; to use generational mode you must specify `-XX:ShenandoahGCMode=generational`. **JEP 535 was integrated into the JDK 28 branch on 16/11/2026** to switch Shenandoah's default to generational and deprecate non-generational mode, **but JDK 28 has not reached GA** at this time. Therefore, for new deployments, evaluate the generational **product mode of a supported JDK**, rather than treating Java 24's experimental mode as a production default.

| Release | Generational mode status | Default once Shenandoah is selected | Command to select generational on supported HotSpot |
| --- | --- | --- | --- |
| **JDK 24** | **JEP 404 — Experimental** | `satb` (non-generational) | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 25** | **JEP 521 — Product feature** | `satb` | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 26–27** | Product feature | `satb` | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 28 — in development** | **JEP 535 integrated** | **Planned `generational`** | `-XX:+UseShenandoahGC` expected to suffice for generational; verify on the actual build when used |

**Distinguish two kinds of “default”:** `ShenandoahGCMode` is the mode **once the Shenandoah collector is enabled**. **JEP 535 does not make Shenandoah the default GC for the entire JVM**. In many environments, HotSpot selects G1 if the operator specifies no collector; always verify the **actual distribution and version**.

Authoritative sources: [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404), [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521), [JEP 535 — Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535), [Oracle `java` manual JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle `java` manual JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

### Learning Objectives

After this lesson, you will be able to:

1. Explain how **non-generational SATB** and **generational Shenandoah** differ in heap organization and GC scope.
2. Clearly state the **benefits and costs** of young/old generations, promotion, and remembered sets in real workloads.
3. Use the right **JDK 24 experimental** and **JDK 25–27 product** flags to select modes without confusing them with ZGC or preview flags.
4. Measure **GC pauses, throughput, GC CPU, allocations, heap footprint, degenerated/full GC**, and tail latency on the same workload.
5. Decide whether to switch to generational mode when upgrading JDKs, recognize the planned default change in in-development JDK 28, and avoid relying on outdated tuning tips.

## 2. Shared Foundation: Shenandoah Is a Concurrent GC, Not a “Never-Pause” GC

In both modes, Shenandoah strives to do most of its work **concurrently**:

- **Marking:** identifies live objects; applies *snapshot-at-the-beginning* (SATB) marking alongside marking barriers.
- **Evacuation / compaction:** moves live objects out of regions to be collected so memory can be reclaimed; performs most work concurrently with the program.
- **Update references:** updates pointers to match objects' new locations, assisted by JVM barriers and collector algorithms.
- **Safepoint/stop-the-world phases:** brief pauses still exist to coordinate GC steps. Under severe heap headroom shortages, the collector may fall back to **degenerated GC** or **Full GC** with larger pauses.

Thus, a “low latency” goal **does not mean zero pause**, nor does it guarantee higher throughput than every other collector for every app. Shenandoah spends CPU and memory bandwidth on concurrent GC; when CPU cores are scarce or throughput demands are extreme, this cost can be a notable tradeoff.

A simple breakdown:

```text
Application threads (mutators): create objects, read/write refs, handle requests
                                  ↕ barriers
Shenandoah GC threads:           mark + evacuate + update refs concurrently
                                  ↕ a few brief STW phases
JVM heap:                       regions, live/dead objects
```

The main difference between the two modes lies in **how object regions are organized and which portion of the heap is selected for collection**, not in one mode being “concurrent” and the other “stop-the-world”.

## 3. Non-Generational Shenandoah: `satb`, Single Generation Only

### 3.1. Single-Generation Model

In **non-generational mode**, Shenandoah manages all objects within a single *logical generation* space. There is no **young/old** boundary used by the GC to isolate frequent collections; marking/evacuation cycles generally look across an object set that can span the **entire heap**.

```text
Non-generational (ShenandoahGCMode=satb)

┌────────────────────────────────────────────┐
│ Heap regions:                              │
│ [new] [long-lived] [new] [cache] [new] [..]│
└────────────────────────────────────────────┘
       ↑ single-generation SATB collection
         often must examine long-lived objects too
```

Per the [JDK 27 `java` manual](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), `satb` is the **snapshot-at-the-beginning, concurrent mark–evacuate–update** mode with **one generation**. It still reclaims regions rich in garbage; “non-generational” **does not** mean the collector copies the whole heap unconditionally or stops the entire application on every GC.

### 3.2. When Can Non-Generational Compete Well?

- **Small or relatively stable heaps** with low allocation churn, where whole-heap marking adds minimal overhead.
- Workloads dominated by **long-lived objects** with little distinction between short-lived and long-lived lifetimes.
- Certain applications where the **added cost of remembered sets, cross-generation barriers, or promotion** is not offset by young-collection savings.
- When you need a **control baseline** to isolate collector regressions on JDK 24–27.

However, looking ahead to JDK 28, **JEP 535 aims to deprecate non-generational mode and remove it in the future**. Therefore, do not build new architectures with a long-term dependency on `-XX:ShenandoahGCMode=satb`; use it for understanding, testing, and migration planning.

## 4. Generational Shenandoah: Young and Old Generations

### 4.1. Exploiting the Fact That Most Objects Die Young

The **generational hypothesis** is based on the observation that many newly allocated objects die very quickly. If the GC can focus on regions containing these objects, it avoids repeatedly doing the same amount of work on long-lived objects in every cycle.

**Generational Shenandoah** logically splits the heap into:

- **Young generation:** area for new allocations, collected more frequently. Early-dying objects can be reclaimed without necessarily processing every old region.
- **Old generation:** set of longer-lived objects, collected under its own policy, usually less frequently.
- **Promotion/aging:** objects surviving young GC rounds are moved or classified into the old generation.
- **Cross-generation references:** reachability must still be preserved when, for example, an old object holds a reference to a young object. The collector needs tracking/barriers, typically described via **remembered sets** and write-tracking mechanisms.

```mermaid
flowchart LR
    A[New allocations] --> Y[Young generation]
    Y -->|Young GC: most objects dead| R[Fast region reclamation]
    Y -->|Objects survive long enough| O[Old generation]
    O -->|Old / mixed / global work when needed| G[Reclaim dead long-lived objects]
    O -->|Old → young references| S[Barriers and remembered-set metadata]
    S --> Y
```

Specific cycle names or young/old partitioning algorithms can vary across JDK builds; in real logs, read the **cycle type** reported by the collector rather than assuming this diagram guarantees the exact same “mixed” phase as G1. **Generational Shenandoah remains a concurrent low-pause collector**; it does not become G1 just because both use young/old generations.

### 4.2. Why Can It Save CPU and Boost Throughput?

Imagine a service holding a 2 GB cache while allocating thousands of DTOs, JSON nodes, and temporary buffers per request. In **single-generation** mode, repeated GC marking cycles can spend effort traversing many cache objects that remain alive. In **generational** mode, **young collections** can concentrate on newly created objects so the old generation is not scanned in the same way on every cycle.

Possible outcomes, depending on workload:

1. Lower **GC CPU**/marking work for short-lived allocations.
2. Higher **sustainable throughput** or lower tail latency under growing load when GC CPU is the bottleneck.
3. Better behavior in **smaller heaps** when young/old balancing and promotion fit well.
4. Improved resilience to **allocation spikes** because the collector can work flexibly across generations.

These are **design goals of JEP 404/521**, not guaranteed performance gains for every application.

### 4.3. Cost Tradeoffs

Generational mode also performs additional work:

- **Write/read barriers and remembered-set tracking** to detect cross-generation references, especially **old → young**.
- **Promotion** and young/old capacity balancing; if too many objects survive long or spike suddenly, old-generation pressure can emerge.
- Coordinating **young and old** cycles concurrently with mutators and changing heap regions.
- Metadata/CPU/memory-bandwidth costs that differ from single-generation mode.

In workloads dominated by very long-lived objects with few new allocations, this overhead may not pay for itself. Never claim “generational is always faster” or “non-generational cannot run well in production”.

## 5. Comparison Table of Both Modes Specifically in JDK 24

| Criterion | `satb` / Non-generational | `generational` / JEP 404 |
| --- | --- | --- |
| **Support level in Java 24** | **Production Shenandoah mode**, default when selecting the collector | **Experimental VM feature**, not default |
| Heap organization | Logically one generation | Two groups: young and old |
| New objects | Reside in regions of the shared heap | Primarily allocated in young |
| Marking/GC work | Can reprocess long-lived objects across cycles | Young collections target new objects; old handled when needed |
| Cross-generation tracking | No remembered set needed **for a young/old boundary** | Must track old → young references |
| Promotion | No promotion step between two generations | Uses aging and promotion |
| Best-fit workloads | Low churn, mostly long-lived objects, single-gen cost acceptable | High churn, many short-lived objects, heap/GC CPU under pressure |
| Main tradeoff | Higher mark/GC work on large live heaps | Remembered-set/barrier/promotion overhead |
| Latency/pauses | Low-pause concurrent, with STW phases | Also low-pause concurrent, with STW phases |
| Under extreme heap pressure | Risk of degenerated/full GC | Still at risk of degenerated/full GC |
| Java 24 option | `-XX:ShenandoahGCMode=satb` | Requires `-XX:+UnlockExperimentalVMOptions` and `-XX:ShenandoahGCMode=generational` |
| Heuristics | Can use mode-supported heuristics such as `adaptive`/`static`/`compact` | **Only `adaptive` is supported** in JDK 24 and JDK 27 docs |
| Outlook past JDK 27 | JEP 535 aims to deprecate in JDK 28 | JEP 535 switches it to the default mode in in-development JDK 28 |

**Common point of confusion:** `SATB` (*snapshot-at-the-beginning*) is a marking technique, whereas `non-generational` is a heap organization. JDK 26–27 `java` docs state that **both modes use SATB/concurrent marking**. `satb` is the **mode name for the single-generation variant**, not an indication that generational mode stops using snapshot-at-the-beginning.

## 6. How to Enable Properly on Java 24 and Newer JDKs

### 6.1. First Check Whether the JDK Build Supports Shenandoah

Not **every** Java runtime includes Shenandoah. Some distributions or builds disable the collector; for example, certain Oracle JDK builds do not bundle Shenandoah whereas many OpenJDK/Temurin/Red Hat builds do.

```bash
java --version
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
```

If you see a message like `Option -XX:+UseShenandoahGC not supported`, that is a **distribution/VM limitation**, not a Java code error or a cue to enable preview. Verify the vendor, operating system, CPU architecture, and a **build with the collector enabled** before proceeding.

When it succeeds, you can inspect entries such as **`Mode: Snapshot-At-The-Beginning (SATB)`** or the corresponding mode name from `-Xlog:gc+init`, depending on the JDK build. Conclude from the **actual process log**, not by guessing the mode from the version number alone.

### 6.2. Java 24: Comparing Both Modes

**SATB/non-generational** (default when Shenandoah is selected):

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc+init=info \
     -version
```

**Generational** (Java 24 experimental):

```bash
java -Xms256m -Xmx256m \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info \
     -version
```

In the commands above, `\` is only for Bash line continuation; in Windows PowerShell 5.1, place the command on a single line. `-XX:+UnlockExperimentalVMOptions` is a flag to **unlock experimental JVM options**, **distinct** from `--enable-preview` for preview language/VM features.

**Java 24 generational mode is experimental**, so Java 24 benchmark results should only be used to understand behavior and test for regressions. Do not treat experimental results on that release as long-term quality guarantees; prefer the product release on JDK 25+ when building new applications.

### 6.3. Java 25–27: Generational Is Now a Product Feature

On JDK 25/26/27 builds supporting Shenandoah:

```bash
# Explicitly keep single-generation SATB (for diagnosis/comparison)
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb \
     -Xlog:gc+init=info -version

# Generational product mode
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info -version
```

You do not need `-XX:+UnlockExperimentalVMOptions` **just to select Generational Shenandoah** starting in JDK 25. If you pass `-XX:ShenandoahGCMode=generational` yet **forget `-XX:+UseShenandoahGC`**, do not assume the JVM selected Shenandoah: check `-Xlog:gc+init` and `VM.flags`.

On **JDK 27**, `satb` **remains** the default mode within Shenandoah. JDK 27 **does not yet** have JEP 535's generational-by-default behavior.

### 6.4. JDK 28: Planned New Default, Not Yet GA

Under **JEP 535**, starting in JDK 28, selecting `-XX:+UseShenandoahGC` without specifying a mode is designed to **select generational**. `satb` mode becomes **deprecated**, with plans for removal in a later release. The change was integrated into the JDK 28 branch on **16/11/2026**, but as of **29/11/2026** Java 28 **has not reached GA**.

If testing JDK 28 EA or upgrading later, run:

```bash
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version
```

**Inspect the actual mode in logs/flags**, because EA builds, vendor builds, and `java` documentation may update on different schedules. Do not treat `satb` as a durable tuning direction once JEP 535 outlines its deprecation path.

## 7. A/B Lab: One Java Program, Two Modes on the Same JDK

The experiment below allocates many **short-lived byte arrays** (similar to temporary buffers) while retaining a small set of **long-lived arrays**. The goal is to create a contrast in **object lifetimes** to observe young/old behavior, not to simulate full HTTP/database workloads.

Create `ShenandoahModesLab.java`:

```java
public final class ShenandoahModesLab {
    private static final int BATCH_SIZE = 8_192;
    private static final byte[][] LONG_LIVED = new byte[4_096][];
    private static volatile long observedChecksum;

    public static void main(String[] args) throws InterruptedException {
        int rounds = args.length == 0 ? 160 : Integer.parseInt(args[0]);
        if (rounds < 1) {
            throw new IllegalArgumentException("rounds must be positive");
        }

        // A set of objects alive throughout the entire workload (~16 MiB payload).
        for (int i = 0; i < LONG_LIVED.length; i++) {
            LONG_LIVED[i] = new byte[4_096];
            LONG_LIVED[i][0] = (byte) i;
        }

        long checksum = 0;
        long start = System.nanoTime();
        for (int round = 0; round < rounds; round++) {
            // 8,192 arrays × 1 KiB ≈ 8 MiB payload per round.
            byte[][] batch = new byte[BATCH_SIZE][];
            for (int i = 0; i < batch.length; i++) {
                byte[] value = new byte[1_024];
                value[0] = (byte) (i ^ round);
                batch[i] = value;
            }
            // Read actual data to prevent certain dead-allocation optimizations.
            for (int i = 0; i < batch.length; i += 257) {
                checksum += batch[i][0];
            }
            checksum += LONG_LIVED[round % LONG_LIVED.length][0];

            if (round % 20 == 0) {
                Thread.sleep(10); // Simulate small pauses between bursts.
            }
        }

        observedChecksum = checksum;
        double seconds = (System.nanoTime() - start) / 1_000_000_000.0;
        System.out.printf("rounds=%d checksum=%d elapsed=%.3f s%n",
                rounds, observedChecksum, seconds);
    }
}
```

Compile on **JDK 24** using standard APIs, **without `--enable-preview`**:

```bash
javac --release 24 ShenandoahModesLab.java
```

Measure **A = single-generation SATB**:

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc*,safepoint=info:file=gc-satb.log:time,uptime,level,tags \
     ShenandoahModesLab 160
```

Measure **B = experimental generational, on the same JDK 24**:

```bash
java -Xms256m -Xmx256m \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*,safepoint=info:file=gc-generational.log:time,uptime,level,tags \
     ShenandoahModesLab 160
```

The two commands differ only in **GC mode** and the required experimental unlock flag; they use the **exact same class file, same JDK 24 build, same heap, and same input data**. Do not run both processes simultaneously on a resource-constrained machine.

Re-measure on **JDK 25–27 product**: keep the same Java source/class file, select the same JDK build for both runs, and **drop `UnlockExperimentalVMOptions` from command B**. You can compile the source on JDK 27 with `javac --release 24` to run on both JDK 24 and 27; a compiled class with Java 24 bytecode does not require runtime preview just because a GC mode was experimental.

**Output:** the checksum should match between A and B (for the same `rounds`), while `elapsed` time will vary due to JIT, GC, CPU, OS, and thread scheduling. **There is no fixed number of seconds**. This simple test is **not enough** to decide which collector is better in production.

### 7.1. Why Keep Workloads Representative?

The program above is almost pure allocation churn plus a small long-lived set. It tends to highlight the generational hypothesis; real applications also involve:

- Long-lived data held in large caches, making the old generation behave very differently.
- Network, database, disk, message brokers, RPC retries, and serialization.
- Multiple threads allocating concurrently, burst traffic, rate limits, and locks.
- Direct buffers/native memory, class metadata, thread stacks, and resources outside the young/old Java heap.

For production decisions, build a **load test matching production request distribution, payloads, heap size, CPU quota, and concurrency**. Do not treat an advantage in a synthetic allocation lab as a promise of fixed throughput gains.

## 8. Reading GC Logs and Validating the Active Mode

### 8.1. Verify Collector and Mode Before Comparing Numbers

On a JDK with Shenandoah:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb \
     -Xlog:gc+init=info -version

java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info -version
```

These two commands apply to **JDK 25–27**. When testing generational mode on **JDK 24**, add `-XX:+UnlockExperimentalVMOptions` as shown in Section 6.2.

Startup messages may print **`Mode: Snapshot-At-The-Beginning (SATB)`** or **`Mode: Generational`**. Since log formatting can change across JVM releases, check `java -Xlog:help` and `java -XX:+PrintFlagsFinal -version` rather than hardcoding grep on a single phrase.

For a running process, use JDK tools from the **same distribution**:

```bash
jcmd <PID> VM.flags
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
```

Check `UseShenandoahGC` and `ShenandoahGCMode` in the flags. **You cannot change GC mode on a live running JVM** with `jcmd`: mode is a startup choice with corresponding data structures and algorithms. Switching modes requires a **new JVM invocation**.

### 8.2. Metrics to Compare

| Metric | Why it matters | Interpretation notes |
| --- | --- | --- |
| **Allocation rate (MiB/s)** | Measures object creation pressure | Same input; do not trade off by processing less business work |
| **Young GC count, duration, heap after GC** | Shows effectiveness of reclaiming early-dying objects | Appears/classified this way only in generational mode; do not compare 1:1 cycle-for-cycle with SATB |
| **Old/major collection activity** | Indicates long-lived and promotion pressure | A mode with fewer young GCs yet excessive old work is not necessarily better |
| **GC concurrent CPU time** | Measures collector overhead | Can decrease in generational if old no longer needs frequent re-marking |
| **Safepoint/STW pause P95/P99/max** | Reflects tail latency requirements | Do not look only at *average* pause; check degenerated/full GC |
| **Throughput (req/s)** | Application-level output | Compare only at equal error rates, payloads, and downstream saturation |
| **End-to-end p95/p99 latency** | Request experience | Includes GC, CPU scheduling, I/O, and lock contention; cannot be attributed entirely to GC |
| **Heap occupancy / live set** | Shows footprint, young/old areas | Fixed `-Xmx` does not prove identical live sets |
| **RSS/container working set** | Impacts deployment density | Beyond heap, includes metaspace, code cache, thread stacks, direct memory |
| **Degenerated / Full GC** | Signals insufficient headroom / GC falling behind allocations | Repeated occurrences defeat the low-pause goal |

**In generational mode**, some statistics are broken down by **young/old**, though log event names and details can change between Java 24 experimental, Java 25 product, and Java 27. For quantitative analysis, preserve **raw GC logs and the JDK version** instead of mechanically merging lines across releases.

### 8.3. Using JFR for Cross-Verification

JFR helps confirm **GC duration, safepoints, heap summaries, and thread CPU** during a test window:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
     -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
     -Xms512m -Xmx512m -jar app.jar

jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary shenandoah.jfr
```

The command above suits **JDK 25–27** with an existing `app.jar`; on JDK 24 add the experimental unlock flag. Pick events/thresholds suited to your JFR profile and release. JFR files **may contain application details**, so do not share them publicly if sensitive data is present.

Do not use `System.gc()` as a primary strategy to trigger GCs during benchmarking; JVM handling of explicit GC can differ from real allocation conditions.

## 9. Common Misconceptions When Comparing

| Misconception | Accurate explanation |
| --- | --- |
| “JDK 24 has Generational Shenandoah so it's already a production feature” | **False**: Java 24 is **experimental JEP 404**; **product starting in Java 25 (JEP 521)** |
| “`-XX:+UseShenandoahGC` in JDK 27 definitely runs generational” | **False**: Shenandoah's **default mode is `satb` through JDK 27** |
| “JEP 535 was integrated so Java 28 is already GA” | **False**: the **JDK 28 branch is in development**, with GA still in the future as of 29/11/2026 |
| “Generational mode only has STW young GC, no longer concurrent” | **False**: Generational Shenandoah **remains a concurrent collector** |
| “Non-generational must copy every object in every cycle” | **False**: the collector selects regions; it is not an unconditional whole-heap copier |
| “Young GC means never looking at old” | **False**: GC must handle **old → young references**, reachability, and proper bookkeeping |
| “Generational means the same as ZGC or G1” | **False**: G1, ZGC, and Shenandoah have different algorithms, barriers, and tradeoffs |
| “Small GC pauses guarantee high throughput” | **Uncertain**: GC concurrency and barriers can cost CPU even when STW pauses are brief |
| “Obsolete non-generational mode was already removed in JDK 27” | **False**: `satb` is present and the default in JDK 27; **JEP 535** plans deprecation in JDK 28 |
| “You can use any `ShenandoahGCHeuristics` with generational” | **False**: Oracle's `java` manual states generational only supports `adaptive` |
| “Selecting Shenandoah changes the default GC for the entire JVM” | **False**: you must select `UseShenandoahGC`; JEP 535 only changes **Shenandoah's internal mode** |
| “Shenandoah exists on every Oracle JDK/JVM” | **False**: availability depends on vendor/platform/build; test `UseShenandoahGC` and check for errors |

## 10. When to Favor Generational, and When to Be Cautious?

### 10.1. Workloads Often Worth Testing with Generational Product Mode

1. **Web/API services** allocating many DTOs, JSON objects, messages, and temporary buffers per request.
2. **Systems with large caches/long-lived entities** alongside substantial short-lived allocations in each processing cycle.
3. **Bursty allocation loads** causing high GC CPU or heap pressure in SATB mode.
4. **RAM/container-constrained services** that still need low pauses; generational mode may improve throughput at the same footprint.

Prefer a JDK 25/26/27 build with Shenandoah support; specify `-XX:ShenandoahGCMode=generational` explicitly and measure alongside a `satb` baseline on the **same JDK**.

### 10.2. Workloads Requiring Closer Comparison

1. **Very low allocation rates**, where most memory consists of long-lived arrays/object graphs; young collection gains are small.
2. **Rapidly growing old generation**, with many young objects surviving and continuous promotion; watch old pressure and degenerated GC.
3. **CPU-constrained environments**, where cross-generation barriers and concurrent GC threads contend with mutators for CPU.
4. **Heavy native/direct memory usage**, where Java heap savings do not reflect total RSS.
5. **Apps sensitive to custom compiler/GC flags**, if relying on heuristics unsupported in generational mode.

For workloads needing primarily **maximum throughput** without strict low-pause goals, also include a G1 or Parallel GC baseline on the same JDK; for **very strict low latency**, compare against ZGC based on requirements, CPU cost, and target platform. Do not pick Shenandoah solely because it was highlighted in Java 24.

### 10.3. Do Not Turn Assumed Gains into SLA Numbers

JEP 404 and JEP 521 state goals of **improving sustainable throughput, stability under load spikes, and memory utilization**. They do not guarantee a fixed percentage improvement for all services. If an SLA demands p99 under 50 ms, measure **request latency** (not just GC pauses), error rate, throughput, GC CPU, and headroom under equal load before deciding.

## 11. Current Best-Practice Benchmarking and Rollout Process

### 11.1. A/B on the *Same JDK*, Do Not Compare Java 24 Directly Against Java 27

Upgrading from JDK 24 to 27 simultaneously alters the JIT, runtime libraries, default JVM flags, GC implementation, CDS/AOT, and more. Results may improve, yet you cannot attribute the entire gain to Generational Shenandoah.

Therefore:

1. Select **a JDK 25/26/27 product build** with Shenandoah.
2. Set up two identical environments: **A = `satb`** and **B = `generational`**, differing only in mode.
3. Lock down JAR/dependencies, `-Xms`/`-Xmx`, OS/CPU, container quotas, load generator, database, caches, concurrency, and data.
4. Warm up both long enough, then run the same workload sequence: steady baseline, burst, recovery, high-occupancy.
5. Collect throughput, p95/p99, error rate, allocations, GC CPU, pauses, degenerated/full GC, RSS, and total process CPU.
6. Repeat multiple runs, **alternating A/B order** if on the same host to reduce cache/thermal/system-load bias.
7. Treat a mode **missing SLA or hitting frequent Full GCs** as a signal to stop rollout, not something to rationalize away.

In a Java 24 lesson, experimental flags can be used to reproduce historical differences. For new production systems, it is **not** recommended to stay on JDK 24 solely to preserve flags that have a product alternative in newer releases.

### 11.2. GC Overhead and Heap Margin

Shenandoah depends on **headroom** to run GC concurrently. If application allocation outpaces collection, both modes can exhaust free regions and fall back to **degenerated/full GC** with long pauses.

Do not apply rigid formulas like “young = 25% of heap” from G1 tuning guides to Shenandoah; Generational Shenandoah uses **adaptive** policies and its own heuristics. Start with the fewest flags possible and collect telemetry before touching specialized Shenandoah flags; many internal flags can change or lose support across JDK upgrades.

### 11.3. Production Rollout

- **Canary** a small fraction of replicas on generational mode, keeping collector/JDK rollback ready via immutable deployments.
- Set **alert thresholds** for GC pauses, degenerated/full GC, container OOM, and p99; also track heap/RSS and GC CPU.
- Keep a **safety margin** for load spikes, non-heap allocations, and post-failover recovery. Do not shrink `-Xmx`/memory limits immediately just because a small benchmark appears to save heap.
- Record **JDK vendor, exact build, flags, and GC mode** in observability metadata; a “Java 27” tag alone does not tell whether `satb` or `generational` is running.
- **Inspect startup logs** after deploy to ensure the intended mode is active. If the GC is missing in a new build, never allow a “silent fallback” without an explicit change record.

## 12. Migration Path from JDK 24 to Newer Releases

### Scenario A — Currently Using Java 24 Experimental Config

```bash
# Use only on JDK 24 with Shenandoah support: historical experimental config
java -XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational -jar service.jar
```

When moving to **JDK 25–27** with Shenandoah support:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational -jar service.jar
```

Remove `UnlockExperimentalVMOptions` if your project uses no other experimental flags. Re-test GC logs, throughput, memory, and JDK compatibility in your actual environment; do not reuse benchmark assumptions from JDK 24.

### Scenario B — Using `-XX:+UseShenandoahGC` Without Specifying Mode

On **JDK 24–27**, this selects **non-generational SATB** Shenandoah by default. When upgrading to **JDK 28 (after GA and build verification)**, JEP 535 aims to switch to **generational by default**.

**Recommendation:** On JDK 27, proactively test `-XX:ShenandoahGCMode=generational` against SATB; prepare performance baselines and canaries. Do not wait until the default flips to start testing. You can still specify the mode explicitly for reproducibility, but **`satb` is on a deprecation path** and long-term reliance on it should be avoided.

### Scenario C — Using a Different Collector

There is no mandatory reason to switch to Shenandoah because of JEP 535. This JEP **does not change the JVM-wide default collector**. Base your choice on latency, throughput, CPU, RAM, vendor support, and application stability.

## 13. Checklist and Official References

### Decision Checklist

1. **Right JDK version:** Java 24 experimental, Java 25–27 opt-in product, in-development JDK 28 planned generational default.
2. **Right VM:** verify `java --version` and `-XX:+UseShenandoahGC` support; not every vendor/build includes this collector.
3. **Right mode:** inspect `-Xlog:gc+init` and `VM.flags`; do not infer from collector name alone.
4. **Right flags:** JDK 24 generational needs `UnlockExperimentalVMOptions`; JDK 25–27 do not need it just for generational; `--enable-preview` is unrelated.
5. **Distinguish algorithms:** `satb` single generation, `generational` young/old, remembered sets, promotion; both are concurrent and can still incur STW pauses.
6. **Avoid legacy tuning:** generational supports only `adaptive` heuristics per the Oracle JDK 27 `java` manual.
7. **Measure real workloads:** allocation rate, young/old work, GC CPU, pauses, tail latency, throughput, heap/RSS, and degenerated/full GC.
8. **Same-build A/B:** fix `-Xms`/`-Xmx`, CPU quotas, container limits, dependencies, data, and load; change only mode.
9. **Rollback ready:** canary, log mode, watch OOM/Full GC, maintain headroom; avoid lowering `Xmx` without data.
10. **Prepare for JDK 28:** JEP 535 changes the default *within Shenandoah* and outlines removing SATB, but do not describe JDK 28 as GA as of 29/11/2026.

### Version-Specific References

1. [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): mechanics and goals of **generational mode in JDK 24**, and experimental enabling flags.
2. [Oracle Java 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `UseShenandoahGC`, `ShenandoahGCMode=satb/generational`, `ShenandoahGCHeuristics`, `UnlockExperimentalVMOptions`.
3. [Red Hat — Release Notes for OpenJDK 25](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk25-features): confirms **JEP 404 experimental JDK 24 → JEP 521 product JDK 25** with corresponding flags.
4. [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521): product status, design, benefits, and tradeoffs.
5. [Inside Java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): confirms Generational Shenandoah became a **product feature in JDK 25**.
6. [Oracle Java 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `satb` as default, `generational` as opt-in mode, and `adaptive` heuristics.
7. [OpenJDK — JEP 535: Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535): default change **planned for JDK 28**, deprecating non-generational with intent for future removal.
8. [OpenJDK JDK 28 integration — Implement JEP 535](https://bugs.openjdk.org/browse/JDK-8379683): integration milestone **16/11/2026** on the development branch, **not** a GA date.
9. [Red Hat Developer — A Beginner’s Guide to the Shenandoah Garbage Collector](https://developers.redhat.com/articles/2024/05/28/beginners-guide-shenandoah-garbage-collector): traditional concurrent Shenandoah architecture; **use only for single-generation background**, and do not treat 2024 statements that “Shenandoah has no generational mode” as describing newer JDKs.
