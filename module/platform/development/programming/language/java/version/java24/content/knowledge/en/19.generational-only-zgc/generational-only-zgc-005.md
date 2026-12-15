# Comparing Characteristics of ZGC, Shenandoah, and G1 by Workload

## 1. Objectives and Version Boundaries

After this lesson, you will be able to:

1. Explain why **ZGC is generational-only** as of Java 24 and recognize that the `ZGenerational` flag in older docs is no longer valid.
2. Compare **Generational ZGC**, **Shenandoah**, and **G1** across **GC pause times**, throughput, CPU, memory, allocation rate, and long-lived object ratio.
3. Choose a collector **based on workload goals**, rather than applying blanket rules such as "ZGC is always best" or "G1 always saves the most RAM."
4. Distinguish single-generation **SATB Shenandoah** from **Generational Shenandoah**, especially between JDK 24 and JDK 25–27.
5. Write scripts to run the same application across all three GCs, capture **Unified GC logs/JFR**, and measure metrics sufficient for deployment decisions.
6. Recognize risks when upgrading JDKs: default collector changes, JVM options, operational costs, observability, and vendor supportability.

> **Status as of November 2026:** Java 21 introduced **Generational ZGC (JEP 439)**; Java 23 made generational the default **when ZGC is selected** per **JEP 474**; **Java 24 completely removed non-generational ZGC per JEP 490**. From Java 24 through JDK 27, `-XX:+UseZGC` selects **Generational ZGC** without needing `-XX:+ZGenerational`; the `ZGenerational` option has been **removed**. **ZGC is not the JVM's default garbage collector.** On JDK 27, **G1 is the default collector in all environments (JEP 523)**. Generational Shenandoah was **experimental in JDK 24 (JEP 404)** and became a **product mode in JDK 25 (JEP 521)**; through JDK 27, enabling Shenandoah with `-XX:+UseShenandoahGC` alone still defaults to the single-generation `satb` mode, and generational mode requires adding `-XX:ShenandoahGCMode=generational`.

GCs are JVM mechanisms, not language preview APIs; **`--enable-preview` is not needed** to use G1/ZGC. Selecting Generational Shenandoah on **JDK 24** requires **`-XX:+UnlockExperimentalVMOptions`**, not a preview flag. JDK 24 is a non-LTS release past its regular update cycle: new projects should target a vendor-supported JDK, such as JDK 25 LTS, and measure on that exact runtime and platform.

This lesson belongs to the **ZGC Is Now Generational-Only** chapter of module `JAVA_VERSION_JAVA24`. Newer APIs (Stream Gatherers, Class-File API, virtual threads, AOT, post-quantum cryptography) can affect workloads, **but do not determine the GC on their own**. Virtual thread concurrency or AOT capabilities do not make CPU/heap limits, allocation rates, or GC pause times irrelevant.

## 2. Three Different Goals: Latency, Throughput, and Footprint

Collector selection must start from **service objectives**, because a GC balances three groups of costs:

| Goal | Accurate Interpretation | What to Measure |
|---|---|---|
| **Pause latency** | Duration during which Java application threads are paused by GC/safepoints; pay special attention to the tail | GC pause p95/p99/max, pause distribution, fraction of requests affected |
| **Application latency** | Time to complete a request/job; GC is only **one** source of delay | Request p50/p95/p99/max, timeouts, errors, queuing |
| **Throughput** | Requests/s, events/s, or bytes/s processed while still meeting latency targets | Throughput and CPU utilization at the same load level |
| **Memory footprint** | Real process/container memory, including committed heap, non-heap, thread stacks, native, and metadata | RSS, cgroup peak, `-Xmx`, heap occupancy, native memory |
| **GC overhead** | CPU/bandwidth/metadata/memory spent collecting and maintaining barriers | GC CPU time, concurrent cycles, remembered-set cost, allocation stalls |
| **Headroom** | Free capacity allowing the application to keep allocating while GC runs concurrently | Free heap, live set, allocation spikes, container memory limit |

**GC pause is not request p99.** For instance, if a request takes 300 ms due to the database, reducing a GC pause from 20 ms to 2 ms **does not automatically guarantee** request p99 drops by the same amount. Conversely, when a workload is ultra-sensitive to tail latency, a rare but long pause can violate SLAs even when average throughput is excellent.

```text
Request latency = application processing + I/O + resource waiting
                + GC / scheduling / safepoints impact
                + other overhead

Very small GC pauses ≠ every request is fast.
Very high throughput ≠ tail latency always meets SLA.
Small -Xmx ≠ proportionally small RSS/container memory.
```

When comparing GCs, **use the same JDK release/build, CPU quota, heap, and workload**, changing only the collector. Do not compare G1 on JDK 24 with ZGC on JDK 27 and attribute the difference solely to the GC: JIT, class headers, GC implementations, and many other runtime optimizations have also changed.

## 3. Architectural Overview of G1, ZGC, and Shenandoah

### G1: Balanced, Mostly Concurrent, Still Pauses the App to Evacuate

**Garbage-First (G1)** is a **generational** collector using **heap regions**; it prioritizes regions holding the most reclaimable garbage and predicts costs to pursue a pause target. Some marking runs concurrently with the application, but **young/mixed evacuations are stop-the-world pauses**.

```text
          G1 heap (region-based)
   +-----------+-----------+-----------+
   | Young     | Old       | Free      |
   +-----------+-----------+-----------+
   | Eden      | Old       | Survivor  |
   +-----------+-----------+-----------+
         |             |
     Young GC      Concurrent mark
         |             |
         +--- Mixed GC (selects eligible old regions)

Young/Mixed evacuation incurs measurable STW pauses.
```

G1 is a **sensible starting point** when an application has no ultra-low pause requirement and wants strong throughput with relatively automatic tuning. `-XX:MaxGCPauseMillis=200` is a **heuristic goal**, **not a hard ceiling guaranteed by the JVM**; G1's default on modern JDKs is typically a 200 ms target. Under pressure from large heaps, remembered-set work, humongous objects, or full GCs, pauses can exceed the target.

### ZGC: Generational, Heavy Work Runs Concurrently to Prioritize Very Low Pauses

**ZGC** collects by performing most object marking and relocation **concurrently** with application threads, using JVM pointer/barrier coordination mechanisms to minimize pause durations.

```text
            Generational ZGC (Java 24+)
  Application threads  <----->  Concurrent GC threads
         |                          |
         +-- Young generation       +-- Young collections
         +-- Old generation         +-- Old collections
                                        |
                           minimal app pauses for heavy work
```

Key points to remember:

- ZGC **still has short pauses**, not "zero pause." Oracle documentation targets very small pauses, near or below the millisecond range under suitable conditions, but **makes no absolute SLA guarantee** on every machine.
- With generational mode, ZGC leverages the fact that many objects die young, tuning **generation sizes, GC thread counts, and tenuring thresholds** to the workload.
- The cost traded for low latency can be **CPU/bandwidth**, barriers, metadata, and **the need for heap headroom** so Java threads can keep allocating while GC runs.
- The first critical parameter is **`-Xmx` large enough for the live set and allocation bursts**. If GC cannot free memory fast enough, the application can suffer **allocation stalls** and rising latency despite short GC pauses.

### Shenandoah: Concurrent Collection/Evacuation, Two Modes Through JDK 27

**Shenandoah** also prioritizes low pauses by marking, evacuating, and updating references **concurrently** with application threads, using different implementation/barrier designs than ZGC.

```text
Shenandoah (JDK 25–27)
    |
    +-- satb                 : single-generation, default when selecting Shenandoah
    |
    `-- generational         : young/old, opt-in required,
                               product mode since JDK 25
```

- **Single-generation SATB** manages the heap under a single-generation policy; it is neither G1 nor modern ZGC.
- **Generational Shenandoah** applies the weak generational hypothesis, adding young/old generations, remembered sets, and corresponding collection paths; it can reduce GC work in high-allocation workloads while adding barrier/metadata overhead.
- Shenandoah can fall back to **degenerated/full GC** if the concurrent collector falls behind or runs out of space, significantly increasing pauses.
- **Availability depends on JDK vendor, OS, and CPU architecture**: verify that your runtime includes `UseShenandoahGC`, rather than assuming every Oracle/Temurin/Red Hat build is identical.

## 4. Decision-Making Comparison Matrix

| Criterion | G1 | Generational ZGC (JDK 24+) | Shenandoah (`satb` / generational) |
|---|---|---|---|
| Default in JDK 27 | **Yes**, JEP 523 in all environments | No | No |
| Generational | **Yes** | **Yes; ZGC's only option** | `satb`: no; `generational`: yes |
| Focus | Balancing throughput and pauses | **Ultra-low** pauses with concurrent GC | Low pauses with concurrent GC |
| Primary evacuation | Much work happens in **STW pauses** | Mostly concurrent | Mostly concurrent |
| Observed pauses | Can range from a few ms higher depending on heap/workload; heuristic goal | Typically targets very low, not zero | Typically targets low; can spike on degenerated/full |
| Throughput | Often competitive since substantial work runs in pauses | May trade throughput due to concurrent GC/barriers | May trade throughput due to concurrent GC/barriers |
| CPU pressure | Has concurrent marking and STW phases | Concurrent threads contend continuously for CPU during active GC | Concurrent threads contend for CPU; modes differ in overhead |
| Heap headroom | Needs space for allocation/evacuation; can full GC if exhausted | **Critical** for concurrent collection and spikes; avoids allocation stalls | **Critical** for concurrent evacuation/promotion; avoids degenerated/full |
| Self-tuning | Region sets, adaptive young, pause heuristics | Adaptive generations/threads/tenuring | Adaptive heuristics; generational supports `adaptive` |
| When to use | Pause SLA is moderate and a strong baseline is needed | p99/p999 is very sensitive to **GC-induced pauses** | Low pauses are needed and evaluating another concurrent collector |
| Special notes | `MaxGCPauseMillis` is a **goal**, not a guarantee | `ZGenerational` **has been removed** | Java 24 generational experimental; JDK 25+ product; JDK 27 default still `satb` |

**Do not treat the "pause" row as benchmark numbers.** Each collector is designed around different priorities, yet real-application results can invert due to allocation rate, live set, CPU quota, cache/NUMA effects, heap size, container memory limits, or workloads with heavy old→young references.

In particular, **memory** must be measured across `heap committed`, RSS, cgroup memory charges, and native footprint. Do not use `-Xmx` as the sole metric, nor claim "ZGC always uses more RAM than Shenandoah" or "Shenandoah is always lighter than G1" without data from your deployment environment.

## 5. From Non-Generational ZGC to Generational-Only: The Right Path

| Release | ZGC Status | Proper Command / Habit |
|---|---|---|
| JDK 21–22 | Generational ZGC available, not always default | Older docs may use `-XX:+ZGenerational` |
| JDK 23 | Generational ZGC **default when ZGC is selected** per JEP 474; non-generational still present but deprecated | `-XX:+UseZGC` already selects generational |
| **JDK 24** | **JEP 490: removed non-generational ZGC** | Only **`-XX:+UseZGC`** needed |
| JDK 25–27 | **Still generational-only** | Keep `-XX:+UseZGC`; **remove** both `-XX:+ZGenerational` and `-XX:-ZGenerational` |

More specifically:

- `-XX:+UseZGC` **does not mean all JVMs use ZGC by default**; this flag is only used when you **explicitly select** the collector.
- `-XX:+ZGenerational` / `-XX:-ZGenerational` belong to earlier releases; **they were removed in Java 24+**. Do not attach those flags to JDK 24 in an attempt at a "universal old-and-new" configuration.
- Do not look for ways to "re-enable non-generational ZGC" via `-XX:ZGenerational=false` or undocumented aliases: **that mode no longer exists in JDK 24+**.
- Do not stay on Java 21–23 solely to preserve non-generational ZGC. If your goal is security-patched upgrades, move to a supported collector and test its actual impact.

Verify on JDK 24+:

```bash
java --version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

Confirm the startup log reflects ZGC rather than assuming the mode just because `ZGC` appears on the command line. If the JVM reports an unrecognized flag or missing collector, inspect `java -version`, vendor/build, OS/architecture, and parameters injected by the launcher/container.

## 6. Commands to Run All Three GCs on **JDK 24**

### 6.1. G1 Baseline

```bash
java -XX:+UseG1GC \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=g1.log:time,uptime,level,tags \
     -jar app.jar
```

G1 is an important baseline: before trying concurrent collectors, determine whether the application **actually suffers from GC pause problems** or whether latency is dominated by databases, networks, queues, scheduling, or locks. When a specific pause target is needed, you can try `-XX:MaxGCPauseMillis=100`, remembering **this is only a goal**, not a "hard timeout."

### 6.2. Generational ZGC — **Do Not Use ZGenerational**

```bash
java -XX:+UseZGC \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=zgc.log:time,uptime,level,tags \
     -jar app.jar
```

**Do not add `-XX:+ZGenerational`.** On JDK 24, ZGC is generational-only. Under allocation spikes, `-Xmx` must provide enough headroom for both the live set and concurrent GC execution.

### 6.3. Shenandoah SATB (Single-Generation)

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=shen-satb.log:time,uptime,level,tags \
     -jar app.jar
```

The `satb` mode is a reasonable baseline if you want to evaluate **single-generation Shenandoah** on JDK 24/25/26/27. Depending on the JDK build, Shenandoah may not be included; if the JVM rejects `UseShenandoahGC`, do not try to "fix" it with undocumented GC flags.

### 6.4. Generational Shenandoah on Java 24 — Experimental

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=shen-gen24.log:time,uptime,level,tags \
     -jar app.jar
```

**Why unlock?** On JDK 24, Generational Shenandoah is an **experimental** VM mode under JEP 404. `-XX:+UnlockExperimentalVMOptions` enables experimental VM options along with their associated risks; it is **different from `--enable-preview`** for language/API previews. It should not be adopted as a long-term default simply because it has "generational" in the name.

The command blocks use POSIX line continuation (`\`). On PowerShell/CMD, enter each command on **a single line** while keeping the flags intact.

## 7. Running on JDK 25–27 and JVM Default Changes

Starting in **JDK 25**, Generational Shenandoah became a product mode under JEP 521. Command:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=shen-gen.log:time,uptime,level,tags \
     -jar app.jar
```

**No need** for `-XX:+UnlockExperimentalVMOptions` just to select generational mode. However, on JDK 27, if you run:

```bash
java -XX:+UseShenandoahGC \
     -Xlog:gc+init=info \
     -version
```

Shenandoah's default mode **is still `satb`**, according to the JDK 27 launcher docs. To use generational, you must specify `-XX:ShenandoahGCMode=generational`.

**G1 and JDK 27:** JEP 523 changed the JVM's default collector selection so that **G1 is the default in all environments**, including small-resource configurations that previously might have chosen Serial GC automatically. Therefore, in benchmarks, **select the collector explicitly** (`-XX:+UseG1GC`, `-XX:+UseZGC`, etc.) instead of measuring "default" across JDKs and assuming it stays unchanged.

When moving from JDK 24 to JDK 27, the JVM, JIT, object header layout (JEP 534), collectors, and heuristics can all differ. To compare **GCs in isolation**, use the same release/build across all three options; then run a separate **JDK upgrade** benchmark pass.

## 8. Choosing a Collector by Workload Scenario

This table offers **experimental suggestions**, not measured outcomes or mandatory rules.

| Workload | What to Watch | Collector to Try First | Conditions That Can Change the Decision |
|---|---|---|---|
| Small/medium **CRUD Web API**, p99 dominated by I/O | Throughput, CPU, RSS, operational cost, moderate pause needs | **G1** | If GC pauses genuinely break SLAs, compare with ZGC/Shenandoah |
| **Real-time trading/transaction service** needing ultra-short GC pauses | GC pause p99/max, request p999, allocation stalls | **Generational ZGC**; test **Generational Shenandoah** on supported JDKs | Re-evaluate if GC CPU/RSS grows too high or tail remains network/lock-bound |
| **Event streaming/ingestion service**, allocating millions of small objects | Allocation rate, survivor/promote, GC CPU, heap headroom | **G1 and ZGC**; generational Shenandoah is a candidate | If long-lived objects grow, generational gains shrink |
| **Large in-memory cache/index** with a large old live set | Heap occupancy, concurrent work, RSS, throughput, pauses | Compare **G1/ZGC/Shenandoah** under identical conditions | If heap is nearly full or heavily long-lived, concurrent GC needs headroom |
| **Batch/ETL** focused purely on fast completion | Throughput, CPU, total wall-clock, GC overhead | **G1**; also benchmark **Parallel GC** if appropriate | If individual phases have tight latency deadlines, test a low-pause collector |
| **Containerized app** with tight CPU/memory quotas | RSS/cgroup peak, CPU quota, allocation stalls, OOM kills | **G1** as baseline | ZGC/Shenandoah can work well if given sufficient headroom and CPU |
| **Heavy interaction with many virtual threads** | Allocation speed, many stack/continuation objects, request p99 | **Measure G1 first**; compare ZGC/Shenandoah if pauses bottleneck | Virtual thread count alone does not dictate the best GC |
| **Short-lived desktop/CLI app** | Startup, footprint, exit time | Default collector **G1** or another runtime option | Concurrent pause optimization does not necessarily benefit startup |

### Two Decision Examples

**Example A — 4 CPUs, 1 GiB heap, request p99 250 ms, GC pause p99 8 ms.** Before switching to ZGC, analyze I/O, thread pools, SQL, and resource contention. If most latency originates outside GC, a low-pause collector may only increase overhead without improving the SLA.

**Example B — 16 CPUs, 16 GiB heap, request p99 45 ms with 300 ms spikes coinciding with long GC pauses.** ZGC or Shenandoah are strong candidates to test. When switching, measure **GC CPU**, memory headroom, allocation stalls, throughput, and RSS. If GC pauses drop while higher CPU lengthens request queues, application targets might still be missed.

The numbers above are **hypothetical scenarios for practicing analysis**, not actual benchmark results across collectors.

## 9. Where Should Tuning Start?

### For G1: Heap and Pause Goal First, Details Later

Start with default G1 and an appropriate heap:

```bash
java -XX:+UseG1GC \
     -Xmx2g \
     -XX:MaxGCPauseMillis=100 \
     -Xlog:gc*=info:file=g1-tuned.log:time,uptime,level,tags \
     -jar app.jar
```

- `MaxGCPauseMillis=100` is only a **goal**, not a guarantee that every pause stays under 100 ms.
- G1 dynamically sizes the young generation to pursue that goal; **avoid forcing `-Xmn`, `NewRatio`, or fixed young sizes** without clear evidence.
- If throughput matters more than latency, a **more relaxed** pause target can let the GC do more work per pause with lower overall overhead.
- When observing full GCs or frequent humongous objects, investigate root causes rather than continuously lowering `MaxGCPauseMillis`.

### For ZGC: Prioritize `-Xmx` and Tolerance for Allocation Spikes

```bash
java -XX:+UseZGC \
     -Xms512m -Xmx2g \
     -Xlog:gc*=info:file=zgc-tuned.log:time,uptime,level,tags \
     -jar app.jar
```

- The heap must accommodate the **live set** plus enough **headroom** for concurrent GC to run while the application keeps allocating.
- `-XX:SoftMaxHeapSize=1536m` is a **soft target** when `-Xmx2g` is set: ZGC can grow past soft max up to hard max to avoid stalls. **Do not** replace `-Xmx` with soft max.
- By default, ZGC supports **uncommitting unused memory** (under suitable conditions). If **`-Xms` equals `-Xmx`**, shrinking the heap below `-Xms` cannot occur, so do not expect RSS to drop substantially.
- For ultra-strict latency goals with plenty of RAM, Oracle documentation suggests considering `-Xms` equal to `-Xmx` and `-XX:+AlwaysPreTouch` to reduce commit/page-fault jitter; this trades off **startup time and memory commitment**.
- Do not arbitrarily tweak `ConcGCThreads`, `ZCollectionInterval`, `ZAllocationSpikeTolerance`, or `ZUncommitDelay` before understanding the workload; start with ergonomic defaults.

### For Shenandoah: Check Mode, Headroom, and Fallbacks

```bash
# JDK 25+ with Shenandoah:
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms512m -Xmx2g \
     -Xlog:gc*=info:file=shen-tuned.log:time,uptime,level,tags \
     -jar app.jar
```

- For generational mode, Oracle notes **`ShenandoahGCHeuristics=adaptive` is the supported option**. Do not copy tuning heuristics from old `satb` tutorials into generational mode.
- If logs show degenerated/full GCs, inspect **headroom, allocation spikes, old live set**, cgroup pressure, and whether the collector is falling behind concurrent work.
- If the application performs many old→young reference updates, remembered-set/barrier overhead can be significant; compare throughput and CPU against G1/ZGC.
- Do not push `-Xmx` right up to the container's memory limit while ignoring native memory, thread stacks, JIT code cache, metadata, and collector overhead.

## 10. Hands-On: A Reproducible Workload in Java 24+

To compare without external libraries, create **`GcWorkload.java`**:

```java
public class GcWorkload {

    // Hold arrays in an object graph reachable from a static field.
    private static final byte[][] LONG_LIVED = new byte[128][];
    private static final byte[][] RECENT = new byte[64][];
    private static volatile long sink;

    public static void main(String[] args) throws InterruptedException {
        int count = args.length == 0 ? 600_000
                                     : Integer.parseInt(args[0]);
        if (count < 0) throw new IllegalArgumentException("negative count");

        // ~4 MiB long-lived payload (128 x 32 KiB).
        for (int i = 0; i < LONG_LIVED.length; i++) {
            LONG_LIVED[i] = new byte[32 * 1024];
        }

        long started = System.nanoTime();
        long checksum = 0;

        for (int i = 0; i < count; i++) {
            // ~2 KiB per iteration; older arrays are evicted from the 64 slots.
            byte[] buffer = new byte[2048];
            buffer[0] = (byte) i;
            buffer[buffer.length - 1] = (byte) (i >>> 8);
            RECENT[i % RECENT.length] = buffer;
            checksum += buffer[0] & 0xff;

            // Periodically update the long-lived array set.
            if (i > 0 && i % 20_000 == 0) {
                LONG_LIVED[(i / 20_000) % LONG_LIVED.length] =
                        new byte[32 * 1024];
                Thread.sleep(2);
            }
        }

        // Consume results and long-lived state to prevent optimizations
        // from eliminating unreferenced work.
        for (byte[] value : LONG_LIVED) {
            if (value != null) checksum += value.length;
        }
        sink = checksum;
        long elapsedMs = (System.nanoTime() - started) / 1_000_000;

        System.out.printf("iterations=%d elapsedMs=%d checksum=%d%n",
                count, elapsedMs, sink);
    }
}
```

This code uses **standard Java**, with no incubator/preview API dependencies; it compiles on JDK 24 or newer:

```bash
java --version
javac --version
javac GcWorkload.java
```

**Explaining the allocation pattern:**

- `LONG_LIVED` holds roughly 4 MiB of live data throughout the run. It is a *long-lived object graph* by reachability, **not proof that every array sits in the old generation** at every instant.
- `RECENT` keeps at most the 64 newest arrays; most evicted arrays become **collection candidates** if no other references exist.
- `600_000 × 2048` bytes is a theoretical total allocated payload of around 1.17 GiB before overhead, **not the simultaneous heap size**.
- The simulation includes periodic `Thread.sleep(2)` pauses to create windows for concurrent GC; thus **the printed time is not a pure GC benchmark**.
- JIT, escape analysis, and the OS scheduler can still optimize or influence cost; this is a **mechanism-observation exercise**, not a production performance measurement.

### Running Sequentially on the Same JDK, CPU Quota, and Heap

**G1:**

```bash
java -XX:+UseG1GC -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=g1.log:time,uptime,level,tags \
     GcWorkload
```

**ZGC (Java 24+ generational-only):**

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=zgc.log:time,uptime,level,tags \
     GcWorkload
```

**Shenandoah SATB:**

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb \
     -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=shen-satb.log:time,uptime,level,tags \
     GcWorkload
```

**Generational Shenandoah on JDK 24:**

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=shen-gen24.log:time,uptime,level,tags \
     GcWorkload
```

**Generational Shenandoah on JDK 25–27:**

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=shen-gen.log:time,uptime,level,tags \
     GcWorkload
```

Within **the same comparison**, use **one** JDK release/build. If your JDK or deployment platform does not support Shenandoah, omit it from the comparison and document why; never claim results for a GC **that could not be executed**.

The commands above use POSIX shell line continuation. On Windows PowerShell/CMD, put each command on **one line**.

## 11. Reading GC Logs and Java Flight Recorder with Purpose

### Unified GC Logging

The files `g1.log`, `zgc.log`, and `shen-*.log` can contain:

- Collector/mode selected at JVM startup.
- Start and end timestamps of GC cycles/phases.
- Pause times, concurrent work times, and heap before/after GC.
- For G1: Young, Mixed, Concurrent Mark, and Full GC if any.
- For ZGC: Young/Old and concurrent phases, plus signs of **allocation stalls** when headroom is tight.
- For Shenandoah: cycle/mode names and any **degenerated/full events** if triggered.

Do not assume **all collectors use the same event names and log formats**. Compare using commonly defined metrics such as pause percentiles, GC CPU, live/committed heap, and application latency—not by simply counting lines containing `GC`.

To inspect more detail in a diagnostic run:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
     -Xlog:gc*=debug:file=zgc-debug.log:time,uptime,level,tags \
     GcWorkload
```

**Do not use debug logging as a default benchmark setting** because detailed logging adds I/O/CPU overhead and can skew timings.

### Measuring with JFR to Correlate GC with the Application

On JDKs with JFR:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
     -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true \
     GcWorkload

jfr summary zgc.jfr
jfr print --events jdk.GarbageCollection zgc.jfr
```

Use the same JFR settings when running G1 and Shenandoah for comparison. `jdk.GarbageCollection` is a starting point; detailed allocation, safepoint, pause, or heap statistics events can vary by JDK/collector, event thresholds, and `.jfc` profile. You can open `.jfr` files in Java Mission Control to align **GC pauses on the same timeline as request spikes, CPU, and threads**.

**JDK 27 Note:** Oracle has documented that the JFR event **`jdk.OldObjectSample` is disabled when using Generational ZGC**. Therefore, the absence of that event **does not prove the application has no long-lived objects or memory leaks**. For leak analysis, consider heap dumps, allocation profiling, and tools suited to your collector/version rather than relying on a disabled event.

### Metrics to Collect for Each GC

| Metric | How to Use |
|---|---|
| **Request throughput** | Compare requests/s under the same load and SLA |
| **Request p95/p99/p999** | Identify real tail latency at the application level |
| **GC pause p50/p95/p99/max** | Compare Java thread pause durations, distinct from request latency |
| **GC CPU time / total CPU** | Evaluate concurrent collection overhead relative to throughput |
| **Allocation rate (MB/s)** | Quantify allocation pressure and spikes |
| **Live set / old occupancy / promotion** | Assess longevity ratios and impact on generational GC |
| **RSS, committed heap, cgroup peak** | Prevent OOM kills and off-heap memory surprises |
| **Allocation stalls, Full/Degenerated GC** | Detect GC falling behind or insufficient heap headroom |
| **Startup/warm-up** | Avoid confusing JIT, AOT, GC, and class-loading effects |
| **Timeouts/errors** | Confirm the GC change does not break functionality or SLOs |

## 12. Designing a Fair Benchmark

Do not run `GcWorkload` once and declare "ZGC is 20% faster than G1." Use a process like this:

1. **Hold constant** source code, artifact/JAR, JDK vendor/build, OS/CPU architecture, available CPU count, `-Xms`/`-Xmx`, container memory limit, framework version, and input data.
2. Run sufficient **warm-up** for JIT and caches to stabilize; JMH can be used for microbenchmarks, but prioritize **end-to-end benchmarks** for systems with I/O and multiple services.
3. Run multiple iterations, rotating GC order (`G1 → ZGC → Shenandoah`, then `Shenandoah → G1 → ZGC`) to reduce bias from CPU thermals, host GC, and noisy neighbors.
4. Measure **several load levels**: low, moderate, near saturation, and allocation spikes; include a case with a large old live set.
5. Run each option at the **same heap limit**, then optionally conduct an experiment **tuning heap/headroom individually** for each GC. Label them clearly because they are **two different comparisons**.
6. Separate **GC pauses** from **request latency** and **CPU overhead**; high request p99 can stem from DB/network/locks even when GC pauses are tiny.
7. Define **clear winning criteria**: e.g., request p99 ≤ 80 ms, throughput ≥ N req/s, RSS/cgroup peak below a safe limit, and no prolonged allocation stalls.
8. Test **rollback**: switching flags and returning to the prior collector in deployment pipelines if regressions or vendor-support issues arise.
9. Record **full command line/JVM flags, release/build, CPU and memory quotas, workload version, GC logs/JFR, and statistics** so the test is reproducible.

In containers, `-Xmx` excludes native/JIT/metaspace/threads/GC metadata; never set `-Xmx` right against the cgroup limit. **Concurrent collectors need both CPU and RAM headroom**, especially under spiky workloads. An application can be OOMKilled when RSS exceeds quota even while the heap has not reached `-Xmx`.

### Making Decisions with a Short Template

```text
Mandatory SLOs:
  request p99, request p999, GC pause max, throughput, RSS limit

Workload:
  allocation rate, live set, transient/long-lived ratio, CPU quota

Tested candidates:
  G1 / Generational ZGC / Shenandoah satb / Shenandoah generational

Measured results:
  request p99, GC pause p99/max, throughput, CPU, memory peak,
  allocation stalls or degenerated/full GC

Decision:
  collector, JDK version/build, flags, rollback plan, owner
```

If measurements have not shown that **GC pauses are actually the bottleneck**, it is usually better to keep a solid G1 baseline rather than switching collectors reflexively.

## 13. Errors and Outdated Claims

| Error/Claim | Accurate Explanation on Java 24+ |
|---|---|
| "Add `-XX:+ZGenerational` to enable the new ZGC." | **False**. JEP 490 removed the flag; `-XX:+UseZGC` suffices to select generational ZGC. |
| "ZGC is the default GC in Java 24." | **False**. `UseZGC` must be selected; G1 is the common default, and JDK 27 JEP 523 makes G1 default in all environments. |
| "I want to revert to non-generational ZGC in Java 24." | **Mode no longer exists**. Choose another supported collector and test instead of hunting for leftover flags. |
| "Shenandoah defaults to generational on JDK 27." | **False**. Default is `ShenandoahGCMode=satb`; add `generational` if desired. |
| "Generational Shenandoah is still experimental on every JDK." | **False**. Experimental on JDK 24, product mode since JDK 25 (JEP 521). |
| "ZGC never pauses or stalls." | **False**. It has short pauses; insufficient heap headroom can trigger **allocation stalls**. |
| "G1 guarantees `MaxGCPauseMillis=100` stays under 100 ms every time." | It is a **heuristic target**, not a hard cap. |
| "Shenandoah never does a Full GC." | Degenerated/full collections can occur if space runs out or GC falls behind. |
| "Lowest GC pause automatically yields the best request p99." | Not guaranteed; concurrent GC consumes CPU/bandwidth, and requests are affected by many other sources. |
| "RSS equals `-Xmx`." | Native memory, JIT, metaspace, thread stacks, GC metadata, and filesystem/page effects also count. |
| "Seeing no `jdk.OldObjectSample` in JFR means there are no leaks." | Since JDK 27 this event is disabled with Generational ZGC; use other diagnostic tools. |
| "A benchmark run on JDK 24 applies directly to JDK 27." | Runtime/collector/JIT/header defaults change; **re-run measurements** on the target version. |
| "G1 is always faster, Shenandoah always uses less RAM, ZGC always has the lowest p99." | Absolute claims are unfounded; compare by **real workload and SLO**. |

## 14. Hands-On Exercises and Checklist

### Exercises

1. Build a table comparing **JEP 439**, **JEP 474**, and **JEP 490**. In which Java version does `ZGenerational` cease to be usable?
2. Explain why **ZGC is generational-only** while the **JVM still defaults to G1**. Distinguish the "default mode **of ZGC**" from the "default **garbage collector of the JVM**."
3. Run `GcWorkload` on JDK 24 with G1 and ZGC and collect logs. Do not draw performance conclusions from a single `elapsedMs` number.
4. If you have JDK 25+ with Shenandoah support, compare `satb` and `generational` under identical conditions. Why does only one mode exploit young/old?
5. Modify the workload to retain objects longer (increase `LONG_LIVED`, change `RECENT` retention) and measure the impact on GC cycles, RSS, and stalls.
6. Increase `-Xmx` while holding live data constant, and check whether ZGC reduces allocation stalls. Why do concurrent GCs need headroom?
7. On G1, set `-XX:MaxGCPauseMillis=100` and observe max pauses. If a 130 ms pause occurs, why does that not mean the JVM broke a contract?
8. Describe how to use the JFR timeline to distinguish a GC-pause-induced request spike from a database-induced request spike.
9. On JDK 27, check whether `-XX:+UseShenandoahGC` enables generational mode by default, and explain how JEP 523 affects the default collector.
10. Build a comparison table of all three GCs covering **request p99, GC pause p99/max, throughput, CPU, RSS, errors, and footprint** at two load levels; propose a canary/rollback decision.

### Checklist

- [ ] Know that **non-generational ZGC was removed in JDK 24** and avoid `ZGenerational` on modern JDKs.
- [ ] Know that `-XX:+UseZGC` selects **Generational ZGC** and does not make ZGC the JVM default.
- [ ] Know that G1 is the default in JDK 27, has STW young/mixed evacuations, and its pause target **is not a hard SLA limit**.
- [ ] Know that Shenandoah supports low-pause concurrent collection and that `satb` vs. `generational` differ.
- [ ] Know that Generational Shenandoah is experimental in JDK 24, product in JDK 25+, yet still opt-in through JDK 27.
- [ ] Distinguish request latency, GC pause, throughput, GC CPU, and memory footprint.
- [ ] Know that ZGC needs heap headroom, `SoftMaxHeapSize` does not replace `-Xmx`, and uncommit depends on `-Xms`.
- [ ] Know that Shenandoah also needs headroom and can fall back to degenerated/full collections.
- [ ] Capture GC logs and JFR to compare on **the same JDK/build and workload**.
- [ ] Avoid absolute claims without benchmarks.
- [ ] Have a JDK upgrade plan checking vendor/platform support and flag/collector rollback.

## Official Sources and Current References

1. [OpenJDK — JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — core Java 24 change.
2. [OpenJDK — JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — introduces generational support for ZGC.
3. [OpenJDK — JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — switches the default **within ZGC** in Java 23.
4. [Oracle Java 24 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — `ZGenerational` removed, heap headroom, `SoftMaxHeapSize`, uncommit.
5. [Oracle Java 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms JEP 490.
6. [Oracle Java 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html) — choosing G1/ZGC by workload.
7. [Oracle Java 27 — Garbage-First (G1) Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — regions, young/mixed pauses, and default.
8. [Oracle Java 27 — G1 Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — pause goal, heap, and tuning flags to avoid.
9. [Oracle Java 27 — `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `UseZGC`, `UseG1GC`, `UseShenandoahGC`, `ShenandoahGCMode`.
10. [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404) — experimental in Java 24.
11. [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521) — product mode starting in Java 25.
12. [OpenJDK — JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — JDK 27.
13. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirms JEP 523 and JFR `jdk.OldObjectSample` note with Generational ZGC.
14. [Oracle Java 27 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/) — basis for evaluating collectors on current releases.
