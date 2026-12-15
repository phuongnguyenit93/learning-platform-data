# Comparing GC Configurations with Compact Object Headers on a Controlled Workload

## 1. What Problem Does This Integrated Practice Solve?

A Java application holding millions of small objects on the heap can face **memory pressure, frequent garbage collection (GC), lower throughput, or high latency spikes**. When upgrading JDKs, at least two tuning levers exist:

1. **Choosing the garbage collector (GC)**: e.g., **G1** to balance throughput and latency, or **Parallel GC** prioritizing total completed work when the application tolerates longer *stop-the-world* pauses.
2. **Choosing the object header layout**: enabling **Compact Object Headers (COH)** to shrink per-object metadata bytes, especially effective when heaps contain vast numbers of small objects.

These two choices **interact**, yet they are **not the same thing**. The GC governs how objects are marked, reclaimed, and evacuated, and how CPU/pauses are distributed; compact headers govern how HotSpot **represents metadata at the start of each object**. Under the same workload, smaller objects can ease GC pressure and improve cache locality, while different collectors bring distinct pause, CPU, and memory-headroom profiles.

The lesson **"Comparing GC Configurations with Compact Object Headers on a Controlled Workload"** belongs to the **Java 24 Integrated Practice** chapter of module **JAVA_VERSION_JAVA24**. It is a lab on **experimental methodology**: holding one JDK, one program, one dataset, and one resource configuration constant to isolate the effects of **GC**, **compact headers**, and **their interaction**.

> **Current status (29/11/2026):** **Java 24** ships compact headers as an **experimental** feature via **JEP 450**, requiring `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`. **JDK 25–26** promote it to **product/opt-in** via **JEP 519**, requiring only `-XX:+UseCompactObjectHeaders`. **JDK 27** enables compact headers **by default** via **JEP 534**; `-XX:-UseCompactObjectHeaders` remains available for regression investigations, though that opt-out is expected to be deprecated/removed in the future. Version-specific flags **cannot be mixed mechanically**. Java 24 is chosen here for historical study and reproducibility; for new deployments, pick a vendor-supported JDK per organizational policy.

**Expected deliverable:** set up a **2×2 matrix**, run a self-contained Java 24 program generating a **large live set of small objects** plus controlled **allocation churn** across all four configurations, read GC logs, memory, and throughput results, analyze trade-offs, and recognize when data is **not trustworthy enough** for production decisions.

Technical sources: [JEP 450](https://openjdk.org/jeps/450), [JEP 519](https://openjdk.org/jeps/519), [JEP 534](https://openjdk.org/jeps/534), [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html).

## 2. Background: Where Do GC and Compact Headers Differ?

### 2.1. How Many Bytes Does a HotSpot Object Occupy?

On many **64-bit HotSpot** configurations with compressed class pointers and 8-byte object alignment, a **traditional object header** is **12 bytes**. **Compact Object Headers** merge metadata per JEP 450, shrinking the header to **8 bytes**. Those figures are a **typical model**, not a guarantee that every object on every VM/platform automatically saves 4 *allocated* bytes.

Example:

```java
final class Tiny {
    final int id;     // 4 bytes
    final int score;  // 4 bytes

    Tiny(int id, int score) {
        this.id = id;
        this.score = score;
    }
}
```

With 8-byte object alignment and no unusual field/layout rules:

| Component | Traditional header | Compact header |
| --- | ---: | ---: |
| Header | 12 B | 8 B |
| Two `int` fields | 8 B | 8 B |
| Size before padding | 20 B | 16 B |
| Size after 8 B alignment (**illustrative**) | **24 B** | **16 B** |
| Difference in this example | | **8 B/object** |

**Why an 8 B reduction instead of 4 B?** Because alignment added padding under the old layout. For another class, saving 4 header bytes might save 0, 4, or 8 allocated bytes depending on field sizes, alignment, object vs. array types, and JVM settings. **Never cite this illustrative table as proof of real object sizes** on an unverified build.

**Arithmetic illustration, not a benchmark result:** retaining 2 million `Tiny` instances as above yields roughly a **16 MB** difference for the `Tiny` objects alone if each shrinks from 24 B to 16 B. Reference arrays, other objects, GC bookkeeping, region alignment, and native memory are **not** included. In workloads dominated by primitive arrays or direct buffers, the percentage gain can be much smaller.

### 2.2. GC and Object Layout Interact

```mermaid
flowchart TD
    A[Workload: retained small objects + short-lived allocations] --> B[Object count & object sizes]
    B --> C[Heap occupancy / allocation pressure]
    C --> D[GC frequency and amount of live data]
    D --> E[Pauses, concurrent CPU, throughput]
    B --> F[CPU cache locality / object traversal cost]
    F --> E
    G[Compact headers OFF / ON] --> B
    H[GC strategy: G1 / Parallel] --> D
    I[Same JDK / heap / CPU / work] --> A
```

A collector can benefit from a smaller live set, **yet that never guarantees better p99 or higher throughput**. Layout, marking/evacuation, card barriers, JIT, synchronization, and CPU caches all interact. Measurements must cover **actual application cost** and **footprint**, not just GC counts.

### 2.3. Two GCs Well-Suited for the Core Matrix

| Characteristic | **G1**: `-XX:+UseG1GC` | **Parallel**: `-XX:+UseParallelGC` |
| --- | --- | --- |
| Focus | Balances throughput and pause-time goals | Maximizes aggregate throughput using parallel GC worker threads |
| Behavior | Generational, incremental, partially concurrent; has stop-the-world pauses | Generational; collection phases are predominantly stop-the-world and parallel |
| Typical expectation | More controllable pauses on many workloads | Often higher throughput if longer pauses are acceptable |
| Trade-off | Concurrent CPU overhead and region/metadata tracking | Concentrated pauses can hurt tail latency |
| Suitable for every service? | **No**; must measure | **No**; must measure |

In **JDK 24**, **G1 is the default in most environments** and can be selected explicitly via `-XX:+UseG1GC`; Parallel requires `-XX:+UseParallelGC`. In **JDK 27**, **JEP 523** makes G1 **default in all environments**. In this lab, always **specify the GC flag explicitly** so results never hinge on VM/hardware defaults.

**ZGC and Shenandoah are also valuable GCs**, but are omitted from the core 2×2 matrix to keep comparisons focused. Starting in JDK 24, ZGC **is generational-only** (JEP 490) and targets low latency differently from G1/Parallel. Shenandoah support varies by vendor/build, and its generational mode in JDK 24 is **experimental**. To expand to additional collectors, run dedicated experiments, preflight flags, and never mix **default/experimental** statuses into one simplistic conclusion.

Sources: [Oracle JDK 24 — Available Collectors](https://docs.oracle.com/en/java/javase/24/gctuning/available-collectors.html), [G1 GC](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-g1-garbage-collector1.html), [Parallel Collector](https://docs.oracle.com/en/java/javase/24/gctuning/parallel-collector1.html), [ZGC](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html), [JEP 523](https://openjdk.org/jeps/523).

## 3. **2 × 2** Experimental Design and Interpretation

We hold **one JDK 24 build and workload constant**, varying two independent axes:

| Cell | GC | Compact Object Headers | Characteristic flags on **JDK 24** |
| --- | --- | --- | --- |
| **G1-OFF** | G1 | OFF | `-XX:+UseG1GC -XX:-UseCompactObjectHeaders` |
| **G1-ON** | G1 | ON | `-XX:+UseG1GC -XX:+UseCompactObjectHeaders` |
| **PAR-OFF** | Parallel | OFF | `-XX:+UseParallelGC -XX:-UseCompactObjectHeaders` |
| **PAR-ON** | Parallel | ON | `-XX:+UseParallelGC -XX:+UseCompactObjectHeaders` |

**Note:** On JDK 24, place **`-XX:+UnlockExperimentalVMOptions` before `UseCompactObjectHeaders`** in **all four cells**, even when setting `-XX:-UseCompactObjectHeaders`. This keeps startup flags uniform and avoids rejection for referencing an experimental option without unlocking it.

The matrix answers **three questions**, not one:

1. **Effect of compact headers under the same GC**: G1-ON vs. G1-OFF; PAR-ON vs. PAR-OFF.
2. **Effect of collector under the same header layout**: G1-OFF vs. PAR-OFF; G1-ON vs. PAR-ON.
3. **Interaction**: does the gain from compact headers differ across the two collectors?

For example, with throughput:

\[
\Delta_\mathrm{COH,G1}=T_{\mathrm{G1,ON}}-T_{\mathrm{G1,OFF}}
\]

\[
\Delta_\mathrm{COH,Parallel}=T_{\mathrm{PAR,ON}}-T_{\mathrm{PAR,OFF}}
\]

\[
\mathrm{Interaction}=\Delta_\mathrm{COH,G1}-\Delta_\mathrm{COH,Parallel}
\]

If interaction is non-zero, **there is no single universal percentage** by which "compact headers improve throughput" independent of GC. Even then, this is only an **observed difference**; strong causal claims require repeated runs, noise control, sufficient sample size, and uncertainty analysis.

### 3.1. What Makes a **Controlled Workload**?

In this lesson:

- **Fixed live set**: 2,000,000 `Tiny` objects retained across all measurement rounds.
- **Fixed churn**: each round allocates an array and 100,000 short-lived `Tiny` objects, most becoming garbage when replaced on the next round.
- **Warmup separated from measurement**: 20 rounds excluded from the timed window.
- **Measured window**: 100 identical rounds with unchanged logic across all four cells.
- **Checksum**: reads fields so the workload cannot collapse into dead-code-eliminated allocations.
- **Identical heap**: `-Xms512m -Xmx512m`, never changing heap size in just one cell to "avoid GC."
- **Uniform CDS**: `-Xshare:off` across **all four cells** to remove archive-availability noise on JDK 24 (explained in Section 4).

These counts are **moderate lab sizes**. For real services, pick data and volumes mirroring production. On very small-RAM hosts, **scale down parameters identically across every cell** and document why—never shrink only the slower configuration.

## 4. Checking JDK 24, Flags, and **CDS Archives** Before Running

### 4.1. Only an Aligned JDK Supports Valid Comparisons

```bash
java --version
javac --version
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version
```

In `PrintFlagsFinal`, locate **`UseCompactObjectHeaders`, `UseG1GC`, `UseParallelGC`, `ObjectAlignmentInBytes`, and `UseCompressedOops`** and record their values. The output is large; filter with shell tools if helpful, though never treat a one-line grep as a full benchmark manifest.

**Never** assume from a flag name alone that a given JVM supports it. JEP 450 targets **64-bit HotSpot**; **JDK vendors/builds/ports** may differ. If one of the four cells fails to start, record **"unsupported configuration"** with exact stderr and **never** fabricate data for that cell.

### 4.2. Why Does the Lab Use `-Xshare:off`?

Oracle JDK 24 release notes, **JDK-8341553**, document that **CDS archives tailored for compact headers** are not pre-packaged in Oracle JDK 24. Without a matching archive when compact headers are enabled, startup/class sharing behavior can diverge noticeably from traditional headers.

To isolate **GC + object layout**, all commands **pass `-Xshare:off`**:

- It is not required to run compact headers.
- It is not a recommendation to disable CDS/AOT permanently in production.
- It eliminates a **confounding variable** in this lab, particularly if someone also observes startup or lacks a COH-matched archive.

To evaluate **real-world startup**, run a **separate experiment with valid CDS/AOT archives** per the target JDK docs rather than mixing it with GC throughput runs. JDK 25/27 handle compact-header CDS archives differently from JDK 24; **never carry archive-creation flags from one JDK release blindly onto another without checking the manual**.

Sources: [Oracle JDK 24 Release Notes — JDK-8341553](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle JDK 27 Release Notes — Compact Object Headers](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

### 4.3. Fix Heap, CPU, and Workload First

Preflight checklist:

| Parameter | Illustrative value | Why keep it fixed? |
| --- | --- | --- |
| JDK | Same `java 24.x` vendor/build | JIT, header layout, and GC internals change across releases |
| CPU | Same core count/quota and node class | Governs GC parallelism, allocation rate, and JIT warmup |
| RAM | Same container memory limit | OOM/RSS can differ even with identical `-Xmx` |
| Java heap | `-Xms512m -Xmx512m` | Fixed capacity avoids heap resizing during measurement |
| CDS | `-Xshare:off` across all four cells | Stabilizes class-data sharing state |
| TLAB/GC tuning | Keep each GC's defaults; avoid arbitrary targets | Avoid turning a two-axis study into ten variables |
| Objects | `live=2_000_000, batch=100_000` | Identical live set and allocation pressure |
| Rounds | `warmup=20, measured=100` | Comparable JIT/GC warmup and measurement window |
| Observability | Same `-Xlog` and JFR settings | Instrumentation adds overhead |

**Note:** `-XX:MaxGCPauseMillis` is a **soft goal, not a hard guarantee**, primarily meaningful to G1. Never force an identical pause target onto Parallel and call it a fair comparison, as their collection strategies differ. Start with collector-specific defaults; run separate targeted tuning experiments if needed.

## 5. Self-Contained Java 24 Program Generating Live Set and Churn

This example needs no JOL, JMH, or external dependencies. It intentionally uses a **two-`int` object** so the header forms a large fraction of object size. It is a **minimal macro-lab**, not a microbenchmark rigorous enough for production percentage claims.

Create **`GcHeaderMatrix24.java`**:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.Arrays;

public final class GcHeaderMatrix24 {

    // Two ints: small enough for header bytes to have significant layout impact.
    static final class Tiny {
        final int id;
        final int score;

        Tiny(int id, int score) {
            this.id = id;
            this.score = score;
        }
    }

    // Hold strong references so JIT cannot treat all objects
    // as method-local and invisible outside the method.
    static volatile Tiny[] retained;
    static volatile Tiny[] lastBatch;
    static volatile long checksumSink;

    private static int parse(String text, String name, int min, int max) {
        int value = Integer.parseInt(text);
        if (value < min || value > max) {
            throw new IllegalArgumentException(
                    name + " must be in [" + min + ", " + max + "]");
        }
        return value;
    }

    // Objects in batch escape via volatile lastBatch.
    // Read fields to produce a checksum confirming the workload executed.
    private static long allocateBatch(int round, int count) {
        Tiny[] batch = new Tiny[count];
        for (int i = 0; i < count; i++) {
            batch[i] = new Tiny(i + round, i ^ round);
        }

        long sum = 0;
        for (int i = 0; i < count; i += 257) {
            sum += batch[i].id;
            sum ^= batch[i].score;
        }
        lastBatch = batch;
        return sum;
    }

    private static double percentileMs(long[] durations, double p) {
        long[] sorted = durations.clone();
        Arrays.sort(sorted);
        int index = Math.max(0,
                Math.min(sorted.length - 1,
                        (int) Math.ceil(sorted.length * p) - 1));
        return sorted[index] / 1_000_000.0;
    }

    private static double usedHeapMiB() {
        MemoryUsage usage =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
        return usage.getUsed() / 1_048_576.0;
    }

    public static void main(String[] args) {
        // Pass identical four arguments for EVERY cell.
        // Example: 2000000 100000 20 100
        if (args.length != 4) {
            System.err.println(
                "Usage: java GcHeaderMatrix24 <live> <batch> <warmup> <measured>");
            System.exit(2);
        }

        int live = parse(args[0], "live", 1, 5_000_000);
        int batchCount = parse(args[1], "batch", 1, 500_000);
        int warmup = parse(args[2], "warmup", 0, 1_000);
        int measured = parse(args[3], "measured", 1, 1_000);

        long prepareStart = System.nanoTime();
        Tiny[] roots = new Tiny[live];
        for (int i = 0; i < live; i++) {
            roots[i] = new Tiny(i, i ^ 0x5a5a5a5a);
        }
        retained = roots; // Live set remains reachable until process exit.

        long checksum = roots[0].id + roots[live - 1].score;
        for (int r = 0; r < warmup; r++) {
            checksum ^= allocateBatch(r, batchCount);
        }
        lastBatch = null;
        double heapAfterWarmup = usedHeapMiB();
        long prepareNanos = System.nanoTime() - prepareStart;

        long[] roundNanos = new long[measured];
        // JVM uptime helps filter GC logs (tagged with uptime decorator)
        // to the measured window, excluding warmup from primary metrics.
        long windowStartUptimeMs =
                ManagementFactory.getRuntimeMXBean().getUptime();
        long begin = System.nanoTime();
        for (int r = 0; r < measured; r++) {
            long before = System.nanoTime();
            checksum ^= allocateBatch(warmup + r, batchCount);
            roundNanos[r] = System.nanoTime() - before;
        }
        long measurementNanos = System.nanoTime() - begin;
        long windowEndUptimeMs =
                ManagementFactory.getRuntimeMXBean().getUptime();

        double heapAfterMeasure = usedHeapMiB();
        lastBatch = null; // Final batch objects are now eligible for GC.
        checksumSink = checksum;

        long objects = (long) batchCount * measured;
        double measuredSeconds = measurementNanos / 1_000_000_000.0;
        double requestedObjectsPerSec = objects / measuredSeconds;

        System.out.printf(
                "live=%d batch=%d warmup=%d measured=%d%n",
                live, batchCount, warmup, measured);
        System.out.printf(
                "prep_ms=%.1f measurement_ms=%.1f%n",
                prepareNanos / 1_000_000.0,
                measurementNanos / 1_000_000.0);
        System.out.printf(
                "gc_log_window_uptime_ms_start=%d end=%d%n",
                windowStartUptimeMs, windowEndUptimeMs);
        System.out.printf(
                "requested_object_allocations=%d objects_per_sec=%.0f%n",
                objects, requestedObjectsPerSec);
        System.out.printf(
                "round_ms_p50=%.3f p95=%.3f p99=%.3f%n",
                percentileMs(roundNanos, 0.50),
                percentileMs(roundNanos, 0.95),
                percentileMs(roundNanos, 0.99));
        System.out.printf(
                "heap_used_mib_after_warmup=%.1f after_measure=%.1f%n",
                heapAfterWarmup, heapAfterMeasure);
        System.out.println("checksum=" + checksumSink);
    }
}
```

### 5.1. Why Is This Example Useful?

1. `retained` holds an array of **`live` references to `Tiny` objects**, establishing a fixed live set to compare layouts.
2. `allocateBatch` builds short-lived arrays and publishes them to `volatile lastBatch`, making batches **externally observable** rather than easy targets for JIT allocation elimination.
3. `checksum` depends on field reads, preventing dead-code elimination of the reads; **printing the checksum** proves all cells ran identical work.
4. Warmup is separate from measurement. The **100 round latencies** represent **batch processing time**, **not HTTP request p99** or an SLA.
5. **Never call `System.gc()`** or force full GCs during measurement. Explicit GC distorts throughput/timing; measuring "live after-GC" footprint belongs in a separate diagnostic run.

**Limitations:** `objects_per_sec` counts requested allocations from Java code, not a hardware counter or exact `bytes allocated/sec`. HotSpot JIT can optimize parts of the loop, GC/JIT have multi-stage warmups, and **measured window durations may differ per cell**. Cross-check with JFR/GC logs; for rigorous micro-studies, use **JMH** and proper benchmark methodology rather than trusting a single laptop run.

**Memory headroom:** With 2 million `Tiny` instances and `-Xmx512m`, typical 64-bit HotSpot runs comfortably. If a build/GC hits `OutOfMemoryError`, record the exact cell and stderr and check JVM/container limits; **never raise `-Xmx` for only one cell** and then compare throughput.

### 5.2. Compile Without Preview

```bash
javac --release 24 GcHeaderMatrix24.java
```

**The Java source uses only standard APIs.** The compact headers flags live at **JVM startup** and are **unrelated to Java language `--enable-preview`**. No external libraries are required.

## 6. Running All Four Configurations on **JDK 24**

Create a `logs` directory inside your chosen lab folder:

```bash
mkdir -p logs
```

The commands below use **Bash/Linux/macOS** syntax; in PowerShell, place all `java` arguments on **one line** or use PowerShell's backtick line continuation. Each command spawns **a fresh JVM**. Ensure no other benchmarks compete for the same CPU or log files.

### 6.1. G1-OFF — G1 + Traditional Header

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseG1GC -XX:-UseCompactObjectHeaders \
  -Xlog:gc*,safepoint=info:file=logs/g1-off.gc.log:uptime,level,tags \
  GcHeaderMatrix24 2000000 100000 20 100
```

### 6.2. G1-ON — G1 + Compact Header

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseG1GC -XX:+UseCompactObjectHeaders \
  -Xlog:gc*,safepoint=info:file=logs/g1-on.gc.log:uptime,level,tags \
  GcHeaderMatrix24 2000000 100000 20 100
```

### 6.3. PAR-OFF — Parallel + Traditional Header

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseParallelGC -XX:-UseCompactObjectHeaders \
  -Xlog:gc*,safepoint=info:file=logs/par-off.gc.log:uptime,level,tags \
  GcHeaderMatrix24 2000000 100000 20 100
```

### 6.4. PAR-ON — Parallel + Compact Header

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseParallelGC -XX:+UseCompactObjectHeaders \
  -Xlog:gc*,safepoint=info:file=logs/par-on.gc.log:uptime,level,tags \
  GcHeaderMatrix24 2000000 100000 20 100
```

**Expected program behavior:** all four cells **finish cleanly**, print the same `live`/`batch`/`rounds` and **identical checksum**, while `measurement_ms`, `objects_per_sec`, heap snapshots, and GC logs **may differ**. This guide omits "actual benchmark numbers" because no hardware run was executed here.

**Never keep results from a failed cell** caused by unsupported options, `OutOfMemoryError`, missing CPU, or collector build exclusions. Before analyzing numbers, verify startup actually enabled the expected **G1/Parallel** and compact-header ON/OFF state.

## 7. Verifying Actual Flags Instead of Trusting Log Filenames

A file named `g1-on.gc.log` **does not prove** the JVM actually ran with compact headers enabled. The runtime might be a different JDK, have flags overridden via `JDK_JAVA_OPTIONS`, or reject an option and exit before running code.

### 7.1. Commands to Verify JVM State

Example for **G1-ON**, printing flags only:

```bash
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseG1GC -XX:+UseCompactObjectHeaders \
  -XX:+PrintFlagsFinal -version
```

Locate lines showing **`UseG1GC = true`**, **`UseParallelGC = false`**, and **`UseCompactObjectHeaders = true`**; for G1-OFF the last should be `false`. For Parallel, swap `UseG1GC`/`UseParallelGC`. Output includes the flag origin column such as `{command line}`; inspect thoroughly if unsure. Do not paste full `PrintFlagsFinal` output into public docs if it exposes sensitive environment details.

For a live running JVM with an active process ID:

```bash
jcmd PID VM.flags -all
jcmd PID VM.command_line
jcmd PID GC.heap_info
```

`PID` is a placeholder. `GC.heap_info` can **affect latency** depending on JVM/workload: run it in a **separate diagnostic run** or outside the throughput window to avoid skewing p99. `VM.command_line` can expose sensitive JVM arguments; redact before sharing. Since the lab program exits quickly, check `PrintFlagsFinal` at startup rather than racing to attach `jcmd`.

### 7.2. Logs Confirming the Collector

Log headers typically show entries like:

```text
[info][gc] Using G1
...
[info][gc] GC(0) Pause Young ...
```

Or:

```text
[info][gc] Using Parallel
...
[info][gc] GC(0) Pause Young ...
```

**These lines are illustrative**, not guaranteed byte-for-byte formats. Oracle/HotSpot may change tags, message phrasing, and collector phases. Match the **exact log file and run ID**, reading `gc` and `safepoint` tags to confirm collector, phases, and pause durations. Never write a script counting only `Pause Young` lines and claim it measures total GC CPU time.

## 8. Collecting **Heap, GC Pauses, Throughput, and Memory Footprint**

### 8.1. Scorecard Separating Distinct Metric Categories

| Category | Metrics to report | Source | Common misinterpretations |
| --- | --- | --- | --- |
| **Workload** | `measurement_ms`, `objects_per_sec`, checksum | Stdout of `GcHeaderMatrix24` | Calling batch p99 "HTTP request p99" |
| **Heap** | Used/committed after GC, heap occupancy over time | `-Xlog:gc*`, JFR, `jcmd GC.heap_info` | Taking one arbitrary `heap_used` sample as live set |
| **GC pauses** | Total pauses, p95/p99/histogram pauses, max pause | GC logs/JFR | Comparing "fewer GCs" while ignoring total pause time |
| **GC CPU** | Concurrent vs. stop-the-world CPU, CPU load/throttling | JFR, process/container CPU, OS profiler | Equating collection count with CPU time |
| **Process RSS** | Peak RSS, steady RSS | OS/process metrics | Treating `-Xmx` as total RAM |
| **Container memory** | Peak working set/`memory.current`, OOM events | Container/cgroup metrics | Adding NMT `reserved` to "compute RSS" |
| **Reliability** | OOM, exit code, checksum mismatch, compiler/runtime errors | JVM stderr, OS logs | Cherry-picking only the fastest runs |

### 8.2. Reading GC Logs Properly

G1 and Parallel have **different phases and heuristics**. Look at:

- **Frequency**: collections within the measured window (aligned via log timestamps).
- **Pause distributions**: p50/p95/p99/max **of GC pauses**, not application latency.
- **Allocation/evacuation**: young/old regions, survivor/promoted bytes, or collector equivalents.
- **Heap used after collection**: a better live-set estimate than an arbitrary `heap_used` sample, though **still imperfect** if uncollected regions/generations remain.
- **Full GC / `OutOfMemoryError`**: track separately, typically treated as a **failure condition**.

**Timing alignment note:** The lab warms up the JVM before recording `measurement_ms`; **the GC log spans warmup and live-set setup too**. The program prints `gc_log_window_uptime_ms_start/end` so you can filter GC log lines by the `uptime` decorator **within the measured window** (converting ms to seconds). This gives millisecond-resolution alignment, not nanosecond synchronization. **Never** sum the entire GC log file as "GC time during measurement" and compare it against only the measured rounds' duration.

### 8.3. `heap_used` Snapshots Are Not Retained Live Size

`heap_used_mib_after_warmup` and `heap_used_mib_after_measure` in the code are merely **point-in-time heap snapshots mixing live objects with uncollected dead objects**. Differences across four runs may simply reflect **when a GC happened to fire**, not object-header savings alone.

For firmer footprint comparisons:

1. Inspect **heap after GC** across collections at steady state.
2. Collect **JFR allocation events / `GCHeapSummary`** in a dedicated diagnostic run if needed.
3. When exact object counts/sizes are needed, take a heap histogram or heap dump **outside the timing window**, accounting for overhead and GC side effects.
4. Where feasible, compare **retained live bytes** in a trusted memory profiler with identical object counts and types.

**Never force `System.gc()`** inside the measured loop to "align" heap states. `System.gc()` alters workload/GC behavior, induces pauses, and may behave differently across collectors.

### 8.4. JFR in Separate Diagnostic Runs

For long-running services, you can enable JFR with matching profiles on **both configurations**. For our short lab app, a JVM startup flag suffices:

```bash
# Ensure logs/ exists first. Example diagnosing G1-ON only.
java -Xms512m -Xmx512m -Xshare:off \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseG1GC -XX:+UseCompactObjectHeaders \
  -XX:StartFlightRecording=filename=logs/g1-on.jfr,settings=profile,dumponexit=true \
  GcHeaderMatrix24 2000000 100000 20 100

jfr summary logs/g1-on.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.CPULoad \
  logs/g1-on.jfr
```

JFR adds modest overhead. **Never compare G1-ON with JFR `profile` enabled against G1-OFF without JFR** and attribute the difference to compact headers. Enable JFR identically across all four cells, or run **4 separate diagnostic runs** after completing the 4 throughput runs.

### 8.5. RSS/Container Memory and NMT

Compact headers shrink **Java heap objects**, not every memory region in the process. RSS also includes:

- Metaspace, code cache, compiler threads, and GC metadata.
- JVM/native allocations, thread stacks, direct buffers, and JNI/FFM.
- Shared libraries, memory-mapped files, container accounting, and resident pages.

**Native Memory Tracking (NMT)**, enabled at startup via `-XX:NativeMemoryTracking=summary`, reports HotSpot-tracked memory. However, NMT **misses third-party native allocations**, and **`reserved` is not RSS**. Enable NMT in an isolated analysis run; never assume a configuration uses more RAM merely because NMT is turned on for it.

Sources: [Oracle JDK 24 `jcmd` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html), [`jfr` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html), [Oracle JDK 24 Diagnostic Tools](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html).

## 9. Run Order and Repetitions to Avoid Lucky Runs

### 9.1. Do Not Run Only Once Per Cell

Single runs suffer noise from:

- Varying JIT warmup, class loading, and GC timing at exit.
- CPU turbo boost, thermal throttling, and OS scheduling.
- OS page cache, filesystem, container startup, and background host jobs.
- AOT/CDS state, implicit JVM flags, and monitoring agents.

Practical baseline: run **at least 5 iterations per cell** to start seeing spread; add more iterations when differences are small or tail latency is noisy. **Interleave** the cells, for example:

```text
Run 01: G1-OFF -> G1-ON -> PAR-OFF -> PAR-ON
Run 02: PAR-ON -> PAR-OFF -> G1-ON -> G1-OFF
Run 03: G1-ON -> PAR-OFF -> PAR-ON -> G1-OFF
Run 04: PAR-OFF -> G1-OFF -> PAR-ON -> G1-ON
Run 05: G1-OFF -> PAR-ON -> G1-ON -> PAR-OFF
```

**Never run multiple cells concurrently** on the same host when measuring GC throughput/CPU: they will contend for CPU, RAM, and caches. Run **sequentially**, logging host, timestamp, and failure reasons. Abort and inspect on OOM, logic errors, or container-quota mismatches rather than silently discarding bad numbers.

### 9.2. Defining Measurement Windows

| Window | Content | Included in primary throughput? |
| --- | --- | --- |
| **Setup/retention** | Allocate `live` objects | **No** — per lab code |
| **Warmup** | 20 churn rounds | **No** — per lab code |
| **Measured** | 100 churn rounds | **Yes** |
| **Post-measurement analysis** | Inspect logs/JFR/heap | **No** |

This is the **specific rule** for this lab. Production services also distinguish **startup, steady-state, burst, and recovery**. Never arbitrarily trim a measured window that hit a long GC pause; that pause **is part of the result**.

### 9.3. Recording a Manifest for Full Traceability

Template:

```yaml
run_id: "g1-on-03"
workload: "GcHeaderMatrix24"
source_commit: "<your code revision>"
source_sha256: "<source digest>"
jdk_vendor_and_build: "<full java --version>"
gc: "G1"
compact_headers: true
xms: "512m"
xmx: "512m"
cds_mode: "off"
cpu_quota: "<recorded>"
memory_limit: "<recorded>"
live_objects: 2000000
batch_objects: 100000
warmup_rounds: 20
measured_rounds: 100
jfr: "off for main throughput run"
gc_log: "logs/g1-on-03.gc.log"
stdout: "logs/g1-on-03.txt"
status: "success"
```

This template is an **illustrative documentation format**, not a file created or modified by the exercise runner. In real lab runs, **never reuse run 01's log filenames for run 02**—overwriting logs destroys auditability. Redact any passwords, tokens, or private data from JVM args/JFR before sharing scorecards publicly.

## 10. Analyzing a Scorecard with **Hypothetical** Data

The numbers below are **illustrative teaching data**, not real OpenJDK measurements on any hardware.

| Cell | Requested objects/s (millions) | Batch p95 (ms) | Peak heap used (MiB) | Total GC pauses in measured window (ms) |
| --- | ---: | ---: | ---: | ---: |
| **G1-OFF** | 4.80 | 30 | 270 | 310 |
| **G1-ON** | 5.25 | 27 | 235 | 260 |
| **PAR-OFF** | 5.55 | 48 | 286 | 410 |
| **PAR-ON** | 5.40 | 46 | 251 | 375 |

**Example interpretation**, assuming repeated runs with acceptable variance:

- Under **G1**, throughput rose from 4.80 to 5.25 million objects/s when compact headers were enabled: relative change **(5.25 − 4.80) / 4.80 ≈ +9.4%**.
- Under **Parallel**, throughput dropped from 5.55 to 5.40 million objects/s: **(5.40 − 5.55) / 5.55 ≈ −2.7%**. That illustrates **interaction**: compact headers do not affect every GC uniformly.
- With headers OFF, Parallel achieved higher throughput than G1 at the cost of **higher batch p95**; if a real workload has tail-latency SLOs, picking solely by objects/s is wrong.
- **Peak heap used** may drop with compact headers, yet **that is not "retained live bytes."** Check GC logs, heap after-GC, and RSS/container metrics before claiming a guaranteed 35 MiB reduction.

**Never use these hypothetical figures as a production baseline.** No universal rule guarantees G1 always has better pauses, Parallel always has higher throughput, or compact headers always cut RSS by a fixed percentage. This lesson teaches **how to collect and analyze**, not a pre-baked conclusion.

### 10.1. Which Metric Matters Most Depends on the SLO

| Operational goal | Primary metric | Additional checks required |
| --- | --- | --- |
| Cut heap cost in object-dense clusters | **Retained live-set size**, peak heap, RSS/headroom | CPU, p99, OOMs, deployment density |
| Boost batch-job throughput | **Verified jobs/s or records/s** | Timeouts, output correctness, acceptable GC pauses |
| Improve API latency | **Request p95/p99**, error rate | Lab batch p95 is **not** request p99 |
| Services using virtual threads | Request concurrency, p99, blocking | Header layout does not remove synchronization/I/O bottlenecks |
| Lower peak container memory | **Peak working set / OOM headroom** | `-Xmx`, native memory, JIT/GC CPU, cgroup limits |

**An object-heavy system does not always need a GC switch.** Enabling compact headers alone while keeping the existing GC may suffice, or vice versa. The 2×2 matrix isolates **each axis's cost/benefit**, while the **real application SLO** governs the final choice.

## 11. JDK Version Differences That **Must Not Be Confused**

| Version | Compact headers | ON flag to test | Default | Notes |
| --- | --- | --- | --- | --- |
| **JDK 24** | **Experimental — JEP 450** | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` | **OFF** | Use `-Xshare:off` in lab to control CDS; verify build/platform |
| **JDK 25** | **Product — JEP 519** | `-XX:+UseCompactObjectHeaders` | **OFF** | No experimental unlock needed; matching CDS archives available |
| **JDK 26** | **Product** | `-XX:+UseCompactObjectHeaders` | **OFF** | Verify flags on target vendor build |
| **JDK 27** | **Default — JEP 534** | **No flag needed** | **ON** | Temporary opt-out `-XX:-UseCompactObjectHeaders` for regression checks; opt-out expected to be removed |

**Why doesn't the lab use `-XX:+UseCompactObjectHeaders` identically across every JDK?** Because **JDK 24 requires unlocking experimental options**, whereas **JDK 27 enables it by default**. Copying Java 24 flags verbatim to Java 27 is redundant and can mask changing defaults. When upgrading from JDK 24/25 to 27, compact headers are **a variable that flips automatically under defaults**; test with `-XX:-UseCompactObjectHeaders` during investigation while the runtime still permits it.

**Another JDK 27 shift:** G1 becomes the default collector across **all environments** via JEP 523. Thus, when comparing across JDKs, **specify GC flags explicitly**; never assume `java -jar app.jar` runs the same collector or layout defaults across releases.

**Do not use `-XX:-UseCompressedClassPointers` as a "way to recreate legacy object headers" on JDK 27.** JDK 27 release notes state `UseCompressedClassPointers` is **obsolete**. To toggle COH during JDK 27 investigations, use **`-XX:-UseCompactObjectHeaders`** while supported; never conflate compressed klass pointers with compact-header mode.

Sources: [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [Oracle JDK 25 GC Tuning — Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html), [Oracle JDK 27 GC Tuning — Compact Object Headers](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html).

### 11.1. System Limits and Compatibility

Compact headers target 64-bit HotSpot and enforce a cap on the **number of loaded classes**; Oracle's JDK 25/27 GC Tuning Guide notes a **4 million distinct classes** limit when enabled. Most applications never approach this limit, though heavy dynamic class generation/proxy workloads should inventory class counts.

The feature alters **internal object layout**, not Java serialization protocols or `equals`/`hashCode` contracts. However, native code, agents, JVMTI tools, serviceability tools, or libraries using HotSpot internals to **guess object header offsets** must be tested separately. Never rely on "`sun.misc.Unsafe` object-size tricks" as substitutes for real compatibility and performance testing.

## 12. Extending the Exercise by **Workload Profile**, Not Just Flags

### 12.1. Object-Dense vs. Array-Dense

With many `Tiny` objects, 8-byte alignment lets compact headers yield clear savings. In contrast, a workload dominated by a few **large `byte[]` arrays** or off-heap buffers has a **tiny header-to-payload ratio**.

Create two **separate** profiles:

| Profile | Retained state | Hypothesis |
| --- | --- | --- |
| **Object-dense** | Many `Tiny`, `Map.Entry`, AST nodes, domain objects | COH may meaningfully reduce live set and GC pressure |
| **Array-dense** | Few large `byte[]`/`int[]`, bulk payloads | Header savings tiny relative to heap; throughput bound by memory bandwidth |

**Never change the object profile in only one cell of the 2×2 matrix.** To compare workloads, run a **second full 2×2 matrix** using that profile uniformly across all four cells.

### 12.2. Fixed Live-Set Count vs. Fixed Heap Occupancy?

Two experiment styles answer different questions:

- **Same-object-count, same-heap-capacity:** keep object count fixed; enabling COH reduces heap occupancy. **This is the core lab design**, isolating footprint savings and GC impact.
- **Same-heap-occupancy (adjusting object count):** forces both modes to fill roughly equal heap space, meaning **the workloads process different object counts** and are no longer a direct "same work" comparison. Useful for **capacity planning**, provided it is documented as a separate study.

Never report a throughput gain obtained by processing fewer objects as a compact-header speedup. **Identical object counts, business logic, and inputs** define a fair comparison on this axis.

### 12.3. Moving to a Real Service Next

`GcHeaderMatrix24` primarily exercises **Java allocations**. Production adds:

- JSON serialization, SQL queries, socket buffers, and TLS.
- Allocation bursts from traffic spikes, cache evictions, and retained object graphs.
- Transactions with deadlines, p99 latency, and error/timeout budgets.
- Memory leaks, thread stacks, direct memory, and container resource limits.

Therefore, after the lab, run an A/B test on a **service with representative workload/traffic**, matching request mix, dataset, CPU quota, heap, and cache state. Measure **request p50/p95/p99**, successful throughput, errors, and RSS. Never report lab batch p95 as "application p95" in an SRE report.

## 13. Benchmarking and Measurement Pitfalls: Avoiding **Self-Deception**

### 13.1. JIT, Escape Analysis, and Allocation Elimination

HotSpot can **scalar-replace** or **eliminate** objects that do not escape a scope. A microbenchmark like:

```java
// NOT a trustworthy benchmark:
for (int i = 0; i < 10_000_000; i++) {
    new Tiny(i, i + 1); // If unused, JIT may eliminate the allocation entirely.
}
```

may time only an empty loop rather than **allocations**. Our lab retains strong references in `volatile` fields and reads fields to mitigate this. Still, for rigorous micro-claims, use **JMH**, inspect assembly/GC allocation telemetry when needed, and guard against dead-code elimination.

### 13.2. Heap Size and GC Ergonomics

Setting `-Xms == -Xmx` stops the JVM from resizing the heap, simplifying comparisons while **not necessarily reflecting real deployments**. Follow up with production heap configs, `MaxRAMPercentage`, or container limits **as a separate experiment**.

Compact headers can lower the live set, letting GC run differently even with `-Xmx` held fixed. That is the **desired effect**, not something to "equalize by shrinking heap." Conversely, **never** configure different heap sizes and compare raw throughput without explicitly framing it as capacity planning.

### 13.3. GC Pauses Differ from Request Latency

A 40 ms GC pause can stall multiple concurrent requests on top of queues, locks, network, or DB waits. G1 GC and Parallel GC produce different pause counts and shapes; compare **pause distributions** and **request latency** rather than collection counts alone.

With concurrent collectors, application stalls and concurrent GC CPU diverge further. When extending the matrix to ZGC/Shenandoah, analyze pause metrics, concurrent GC CPU, and heap headroom according to each collector's semantics.

### 13.4. NMT, JFR, and Heap Dumps

Observability carries cost:

- `-Xlog:gc*` is usually acceptable for baselines when enabled uniformly across all cells, though it adds I/O/log overhead.
- JFR `profile` and NMT `summary`/`detail` have non-zero overhead. Enable identically across A/B or use separate diagnostic runs.
- `jcmd GC.class_histogram` and `GC.heap_dump` pause the JVM or perform heavy I/O; **never run them inside the main throughput window**.
- Logs, JFR recordings, and heap dumps can expose sensitive data; protect access and enforce retention policies.

## 14. Diagnosing Unexpected Results

| Observation | Possible cause | Diagnostic step |
|---|---|---|
| JVM 24 reports `Unrecognized VM option UseCompactObjectHeaders` | Older JDK, different vendor build, or lacking support | Check `java --version`, JEP 450 applicability, and actual HotSpot binary |
| JDK 24 reports missing `UnlockExperimentalVMOptions` | Missing unlock, or placed **after** experimental flag | Put `-XX:+UnlockExperimentalVMOptions` **before** `-XX:+UseCompactObjectHeaders` |
| G1-OFF passes but G1-ON fails | COH unsupported in this config, conflicting flags, or VM issue | Record stderr/exit; never silently alter flags |
| Parallel has higher throughput yet poor batch p99 | GC throughput vs. pause trade-off | Compare GC pause distributions, batch latencies, and real request p99 |
| COH enabled yet `heap_used` didn't shrink in snapshot | Different GC timing or alignment/padding layout | Check heap after-GC, retained object count, and JFR/allocation data |
| RSS didn't drop proportionally to `heap_used` | Native memory, committed heap, GC metadata, mapped pages | Measure RSS/container footprint + scoped NMT |
| Startup with COH on JDK 24 is unusually slow | COH-specific CDS archive absent in distribution | Keep `-Xshare:off` for GC lab; test production CDS separately |
| Equal `-Xmx` yet one cell hits OOM | Live set + GC headroom/fragmentation/allocation differs | Preserve failure, inspect GC logs/OOM and quotas; never discard data |
| Only one run is 30% faster | JIT warmup, CPU throttling, noisy neighbor, cache | Interleave runs, report median/spread and CPU metrics |
| Throughput jumps yet checksum differs | Workload or correctness altered | Halt comparison, fix bug; identical output is mandatory |
| Zero GCs occurred in measured window | Heap/workload too small or allocations eliminated | Increase batch size **across every cell**; check JFR/GC logs |
| `jcmd` fails to attach | Process already exited, permission/PID namespace mismatch | Use `PrintFlagsFinal` at startup; extend duration in diagnostic runs |
| JDK 25 asks for experimental unlock | Wrong JDK active or script kept old flags | JDK 25+ product option needs no unlock per JEP 519 |
| JDK 27 shows no change adding `+UseCompactObjectHeaders` | Compact headers are **already default ON** | Test ON vs. OFF with `-XX:-UseCompactObjectHeaders` while supported |
| Trying `UseCompressedClassPointers` on JDK 27 | Obsolete option, no longer works as before | Never use compressed class pointers as COH proxy; read JDK 27 release notes |

## 15. Verified Hands-On Exercises

### Task A — Set Up and Verify

1. On **64-bit HotSpot JDK 24**, compile `GcHeaderMatrix24.java`.
2. Create an isolated working directory with `logs/`.
3. Run **G1-OFF** and **G1-ON** with identical `live/batch/warmup/measured`, saving stdout/stderr and logs.
4. Verify exit codes, checksums, and **`PrintFlagsFinal`** for each cell.
5. Repeat for **PAR-OFF** and **PAR-ON**. If a build omits support for a cell, record **N/A + reason** rather than fabricating data.

**PASS criterion:** all runnable cells **yield identical checksums**, JVM settings match metadata, and throughput/GC logs are tagged by run ID.

### Task B — Populate the Measurement Summary Table

Fill in real measured data:

| Metric | G1-OFF | G1-ON | PAR-OFF | PAR-ON |
| --- | ---: | ---: | ---: | ---: |
| Checksum | | | | |
| Measurement seconds | | | | |
| Requested objects/s | | | | |
| Batch latency p50 (ms) | | | | |
| Batch latency p95 (ms) | | | | |
| Batch latency p99 (ms) | | | | |
| GC pause time in measured window (ms) | | | | |
| Max GC pause (ms) | | | | |
| Heap used after-GC (MiB) | | | | |
| Peak process RSS / container working set (MiB) | | | | |
| JVM vendor/build and flags | | | | |

**Note:** `heap_used_mib_after_measure` in stdout is **not** heap used **after-GC**; never swap those labels. If you lack tooling to extract after-GC heap, enter `N/A` and explain why.

### Task C — Answer Analytical Questions

1. Holding **G1 fixed**, how did compact headers change **throughput, after-GC heap, and pauses**?
2. Holding **Parallel fixed**, did the shifts have the same direction and magnitude?
3. With **headers OFF**, how did G1 and Parallel trade off throughput vs. pauses?
4. Why can two runs with the **same `-Xmx`** differ in `heap used` or RSS?
5. Was there an interaction between GC and compact headers? Show using **difference-of-differences** across repeated runs.
6. If the object-dense workload were replaced with an array-dense workload, how would you **predict** compact-header gains change? Design a second matrix to test rather than guessing upfront.
7. When upgrading **from JDK 24 to JDK 27**, why is comparing defaults directly unfair when **both GC and COH defaults** changed?
8. Should an API service with an 80 ms p99 SLO enable compact headers solely because the lab batch throughput rose 10%? What else must be measured?

### Task D — Conditional Rollout Proposal

Pick **one candidate configuration** backed by measured numbers, specifying:

- Priority SLOs: latency/throughput/memory/headroom and thresholds.
- Exact changes: `GC flag`, compact headers ON/OFF, JDK build.
- Evidence: median/spread of repeated runs, GC logs, correctness checks, and RSS.
- Canary plan on real traffic and which error/p99/OOM regressions trigger rollback.
- How to reintroduce CDS/AOT in realistic configs after the GC lab **without changing multiple axes simultaneously**.

## 16. From Lab to Production Rollout and Newer JDKs

### 16.1. Suggested Migration/Rollout Workflow

```text
W1. Inventory JDK & collector flags, object-dense profile, SLO
W2. 2x2 lab on one JDK24 build + verified workload/checksum
W3. Repeat runs + GC pause, heap, CPU/RSS analysis
W4. Select candidate(s); check service-level p99/error/capacity
W5. Trial on supported target JDK (25/27 as appropriate), verify defaults
W6. Canary with matched traffic & container limits, monitor rollback gates
W7. Document which improvements came from GC, COH, AOT/CDS, or other changes
```

**The lab never replaces canary testing.** COH can shift retained heap size, class metadata handling, and native/serviceability tool compatibility; GC shifts pause distributions. Production systems must verify **request correctness, time-to-ready, throughput, p50/p95/p99 latency, peak RSS/container memory, and OOM events**, not merely objects/s from a synthetic example.

### 16.2. Why Not Pin Java 24 Just for COH?

The feature **did not disappear after Java 24**; rather, it progressed from **experimental → product → default ON in JDK 27**. Practicing the Java 24 experimental flags teaches **historical context and evaluation discipline**, not a recommendation to remain long-term on a short-lived release when a vendor-maintained JDK fits better.

On **JDK 27**, if a compact-header regression occurs, `-XX:-UseCompactObjectHeaders` serves as a **temporary diagnostic toggle** while supported; never architect systems assuming the opt-out remains forever. Always check current release notes, vendor support, and live JVM flags.

## 17. Final Checklist

1. **Right problem framing:** compare GC and COH as separate axes, not one combined knob.
2. **Right JDK 24 usage:** experimental `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`, no Java language preview needed.
3. **All four cells verified:** G1-OFF, G1-ON, PAR-OFF, PAR-ON on the exact same JVM build/CPU/heap.
4. **Fixed source and inputs:** identical `Tiny` implementation, live/batch/rounds/checksum.
5. **Fixed environment:** `-Xms/-Xmx`, CPU quota, memory limit, CDS mode, GC-log options.
6. **Preflight flags:** verify `PrintFlagsFinal`, not merely log filenames.
7. **Isolated warmup:** never include setup or JIT warmup inside measured throughput.
8. **Interleaved repetitions:** run multiple rounds per cell, report median and spread, never cherry-pick.
9. **Multi-metric view:** requested objects/s, batch p95/p99, GC pauses, after-GC heap, CPU, RSS/OOM.
10. **Never conflate metrics:** `heap_used` snapshot ≠ retained live set; `-Xmx` ≠ container memory; batch p99 ≠ request p99.
11. **Never hide errors:** checksum mismatches, OOMs, and unsupported flags are failures and must be reported.
12. **Isolate CDS/AOT:** Java 24 lacks prebuilt COH CDS archives; use `-Xshare:off` consistently in the GC lab.
13. **Separate tuning steps:** collector choice, compact headers, AOT/CDS, heap sizing, and JVM major version are distinct axes.
14. **Know current JDKs:** JDK 25–26 opt-in product, JDK 27 defaults both COH and G1 ON; never treat Java 24 flags as permanent.
15. **Check native agents/JVMTI and class-loading limits:** internal layout changes; Oracle docs note a 4-million-class limit.
16. **Canary and rollback on real SLOs:** live service metrics and correctness decide production rollout, not synthetic bench numbers alone.

## 18. Official and Still-Applicable References

1. [OpenJDK — JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): **JDK 24** compact headers design, reducing metadata from 96/128 bits to 64 bits on 64-bit HotSpot.
2. [Oracle JDK 24 Release Notes — JDK-8305895](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`.
3. [Oracle JDK 24 Release Notes — JDK-8341553](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): **COH-specific CDS archives not pre-packaged** in Oracle JDK 24.
4. [OpenJDK — JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) and [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): **product/opt-in** in Java 25.
5. [OpenJDK — JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) and [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): **enabled by default in JDK 27**, temporary opt-out flag.
6. [OpenJDK — JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): G1 default everywhere starting in JDK 27.
7. [Oracle JDK 24 — Available Collectors](https://docs.oracle.com/en/java/javase/24/gctuning/available-collectors.html), [G1 GC](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-g1-garbage-collector1.html), [Parallel Collector](https://docs.oracle.com/en/java/javase/24/gctuning/parallel-collector1.html): collector choices and throughput/pause trade-offs.
8. [Oracle JDK 24 — G1 Tuning](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-garbage-collector-tuning.html): GC ergonomics, heap headroom, and soft pause targets; avoiding over-tuning.
9. [Oracle JDK 24 — `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `-Xms`/`-Xmx`, `-Xshare`, `-Xlog`, `-XX:+PrintFlagsFinal`, `-XX:+UnlockExperimentalVMOptions`.
10. [Oracle JDK 24 — `jcmd` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html), [`jfr` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html): inspecting flags/heap, collecting GC/JFR data, and diagnostic overhead.
11. [Oracle Java 25 — GC Tuning: Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html), [Oracle Java 27 — GC Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html): object-layout benefits and loaded-class limit.
12. [Oracle JDK 24 — ZGC](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) and [JEP 490](https://openjdk.org/jeps/490): ZGC generational-only from Java 24; an extended collector with a different model than the G1/Parallel matrix.

**Conclusion:** Meaningful comparison does not mean "turn on `-XX:+UseCompactObjectHeaders`, see lower RAM, and switch GCs immediately." Instead, run **all four 2×2 cells under identical workload and JDK**, verify **identical valid outputs**, measure **throughput + GC pauses + retained heap + RSS** across repeated runs, and validate against **real system SLOs**. Controlled measurement is what cleanly separates the value of **compact object headers**, **GC strategy**, and their interaction.
