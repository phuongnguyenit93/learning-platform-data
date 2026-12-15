# Comparing Collectors Under Identical Load and Hardware Conditions (Java 11+)

## 1. Why Is a Fair Test Needed?

When optimizing a Java application's latency, you may evaluate **G1**, **ZGC**, or **Shenandoah**. These collectors differ in application pause duration (*GC pause*), collection work executed concurrently (*concurrent GC work*), overall throughput, CPU usage, and memory footprint. A GC with **very short pauses** that consumes heavy concurrent resources can still leave **application request latency or throughput no better**.

A valid comparison must answer all of these simultaneously:

- **GC pause:** How long does the JVM halt application threads in each GC pause, and what are p50/p95/max?
- **Application latency:** How long do requests or batches take, and are there p95/p99 outliers?
- **Throughput:** How many **successful** requests or batches complete per second?
- **Memory:** Do Java heap, live set, **RSS**, and headroom for allocation spikes fit the budget?
- **CPU:** Does concurrent GC work contend with mutator threads for CPU?
- **Correctness:** Do identical inputs produce identical outputs with no rise in errors/OOM/timeouts?
- **Stability:** Are measurements repeatable across multiple trials on the target system itself?

**Central rule:** change **only the collector/mode** in the first benchmark round; keep **code, data, workload, JDK build, machine, CPU limit, heap budget, GC logs, and JFR settings identical**. Changing JDK, CPU quota, or business code at the same time makes it impossible to attribute differences solely to the collector.

This lesson implements a program **compilable with `javac --release 11`**, running the exact same allocation workload under G1, Generational ZGC, and Shenandoah on OpenJDK 21. We use **JDK Flight Recorder (JFR)** and `jdk.GCPhasePause` to measure GC pauses alongside `System.nanoTime()` for batch latency and throughput. Measured numbers are purely illustrative: no collector is claimed to always win.

## 2. Current Collectors with Accurate Version Context

### G1: The Starting Point for Most Applications

**Garbage-First (G1)** is the default GC across most current HotSpot configurations. It is generational, mostly concurrent, uses **stop-the-world (STW)** phases for evacuation, and balances throughput with pause times.

- Selected via `-XX:+UseG1GC`.
- Usually appropriate as a baseline before tuning or switching collectors.
- `-XX:MaxGCPauseMillis` is a **soft goal**, not a guarantee that every pause stays below the threshold.
- Overly tight heap or young-generation constraints can hinder G1's ability to self-size young space and meet pause goals.
- G1 can encounter long/Full GCs under severe conditions such as high allocation pressure, tight heaps, or many humongous objects.

### ZGC: Minimal Pause Time, Measure the Concurrent Work Cost

**Z Garbage Collector (ZGC)** performs most GC work concurrently with application threads, targeting **ultra-short pauses**. Trade-offs can include CPU, memory headroom, throughput, or allocation stalls if the collector falls behind allocation rates.

- Selected on modern JDKs via `-XX:+UseZGC`.
- **Specifically on JDK 21**, **Generational ZGC** requires `-XX:+UseZGC -XX:+ZGenerational`.
- **From JDK 24 onward**, ZGC is generational-only; **the `-XX:+ZGenerational` flag was removed**. On JDK 24/25/26, use `-XX:+UseZGC` alone.
- In **JDK 11**, ZGC was still experimental. Never present JDK 11 experimental examples as modern production guidance; test on a supported LTS JDK in the proper mode.

**Why does recording the version matter?** Non-generational JDK 21 ZGC, Generational JDK 21 ZGC, and JDK 24+ ZGC are not three identical algorithms. Comparing G1 on JDK 21 against ZGC on JDK 25 mixes JVM version differences into the result.

### Shenandoah: Concurrent Low-Pause, Build and Mode Dependent

**Shenandoah** likewise aims for low pause times via concurrent collection work alongside the application.

- Basic flag when supported by the HotSpot build: `-XX:+UseShenandoahGC`.
- Integrated into OpenJDK in JDK 12 and promoted to a **product feature in JDK 15**.
- Do not assume every Java 11 distribution ships Shenandoah.
- Modern JDKs such as JDK 25 support **Generational Shenandoah** via `-XX:ShenandoahGCMode=generational` on supporting builds. Always specify mode and version in benchmarks; default JDK 21 Shenandoah is not equivalent to JDK 25 generational mode.
- If a runtime rejects the flag, that means **collector unavailable**, not a “0 ms” performance result.

### Qualitative Comparison Table

| Collector | Primary Goal | Costs and Risks to Measure | How to Select |
| --- | --- | --- | --- |
| G1 | Balanced pauses/throughput, common default | STW evacuation/Full GC outliers, concurrent phases | `-XX:+UseG1GC` |
| Generational ZGC | Very low GC pauses | Concurrent CPU, heap headroom, allocation stalls, throughput | JDK 21: `-XX:+UseZGC -XX:+ZGenerational`; JDK 24+: `-XX:+UseZGC` |
| Shenandoah | Lower pauses via concurrent collection | Concurrent CPU, throughput/footprint, mode/build | `-XX:+UseShenandoahGC` |
| Parallel GC | Prioritizes throughput when pauses are relaxed | Usually noticeably larger STW pauses | `-XX:+UseParallelGC` |

**“Low-pause” collector does not mean “low CPU cost” or “maximum throughput”.** Applications with strict latency SLAs are worth testing on ZGC/Shenandoah, yet decisions should rest solely on data measured under equivalent load.

## 3. Setting Up a Fair Measurement

An **experimental contract** should document:

| Category | Keep Consistent During Collector Comparison |
| --- | --- |
| Application | Same source/binary, dependencies, business logic, outputs |
| Data | Same dataset, seed, payload sizes, key distribution, valid/invalid ratio |
| Load | Same request/batch counts, concurrency, allocation profile, live set, request mix, ramp-up |
| Runtime | Same **JDK vendor + full build**, with only GC varied |
| Hardware | Same CPU model/NUMA, RAM, OS/kernel, I/O, and background load |
| Container | Same cgroup CPU quota/cpuset, memory limit, swap/affinity |
| Heap | Same `-Xms` and `-Xmx` in the initial round |
| JVM options | Same flags unrelated directly to GC |
| Warm-up | Same iteration count / duration before the measured window |
| Measurement | Same timers, JFR event types/thresholds, GC log verbosity, and recording window |
| Correctness | Same checksum/outputs, success/error/timeout counts |
| Analysis | Same percentile statistics and same operations/time denominators |

**`-XX:ActiveProcessorCount=2` is not CPU pinning.** It only tells HotSpot how many logical CPUs to assume for ergonomics. It **does not** enforce cgroup quotas/cpusets or prevent noisy neighbors from stealing resources. Rigorous benchmarks must also control CPU affinity, throttling, host load, and frequency/turbo policies.

### Equal Heap Does Not Mean Equal RSS

`-Xms256m -Xmx256m` caps the Java heap, **not** the JVM's RSS at 256 MB. Different GCs use different amounts of native memory, metadata, page mappings, GC threads, stacks, and concurrent CPU. When evaluating cost per instance, measure:

- Heap used/committed and live set.
- Process **RSS/peak RSS**, container memory usage, and OOM events.
- CPU utilization/CPU time, especially concurrent GC workers.
- Native memory via appropriate tools configured consistently.
- Reserve capacity for allocation spikes.

**There are two distinct comparison rounds:** (1) fix heap/CPU budgets and **change only the collector**; (2) allow **collector-specific tuning** within the same cost and SLO budget, then compare tuned setups. Never mix both rounds into one conclusion.

## 4. Load Scenarios Must Trigger Real GC and Verifiable Outputs

A credible measurement needs realistic allocations and retained data:

- **Allocation rate:** bytes/second, object sizes/second.
- **Object lifetime:** mostly short-lived or surviving across multiple GC cycles.
- **Live set:** whether reachable objects occupy a substantial share of the heap.
- **Reference patterns:** heavy pointer updates or cross-generational references.
- **Concurrency:** how many application threads allocate simultaneously.
- **Spikes:** how much peak allocation differs from steady state.
- **I/O:** whether DB/network/file latency masks GC's effect on end-to-end latency.

**Never force GC with `System.gc()` in every loop just to “get data”.** Explicit GC semantics depend on collector and flags, producing an unrealistic workload.

### Avoiding Benchmarks Where JIT Eliminates Allocations

Code such as:

~~~java
for (int i = 0; i < 100_000; i++) {
    byte[] unused = new byte[1024];
}
~~~

can be optimized away by the JIT because the array is unused. The demo below uses a **static ring buffer** retaining references to recent arrays and computes a checksum from their contents. That gives allocations observable effects rather than dead writes.

### Warm-Up and Measured Phase

~~~text
JVM startup --> warm-up 8 rounds --> START JFR --> measure 40 rounds
                                               |     |
                                               |   durations + checksum
                                               |     |
                                               +---- STOP/DUMP JFR
                                                     |
                                                 print metrics
~~~

JFR starts **after warm-up**, preventing startup GC pauses from mixing into measured-phase latencies. CLI GC logs capture **both warm-up and measured phases**, so separate those scopes when reading logs.

If your goal is **startup latency**, run a separate experiment recording from JVM launch (`-XX:StartFlightRecording`) with an explicit startup boundary. Never use steady-state numbers to claim fast or slow startup.

## 5. Choosing Metrics: GC Pause Differs from Request/Batch Latency

| Metric | Source | Meaning |
| --- | --- | --- |
| GC pause count, p50/p95/max | JFR `jdk.GCPhasePause` | Duration of each phase where the JVM paused |
| Total pause duration | Sum of GC pause event durations | Total stop time inside the measured window |
| GC cycle count/duration | `jdk.GarbageCollection` / GC logs | Collection activity, concurrent cycles, causes |
| Application latency p50/p95/p99 | In-app timers or load generator | User/task-facing latency of interest |
| Throughput | Successful work / measured seconds | Work completed per unit time |
| Peak RSS / heap occupancy | OS/container and JVM | Memory budget feasibility |
| CPU, GC CPU contention | CPU metrics / profiling | Cost of concurrent work |
| Allocation stalls, fallback/Full GC | GC logs / JFR | Is the collector keeping up with allocation rate? |
| Errors, OOM, timeouts | Application / load generator | Are the results valid? |

### Two Common Misinterpretations

**Do not treat `jdk.GarbageCollection` duration as JVM stop-the-world time.** A ZGC or Shenandoah cycle can include long concurrent segments without pausing the whole application. To measure pauses, pick **`jdk.GCPhasePause`**.

**Do not treat the count of `GCPhasePause` events as the count of GC cycles.** One cycle can span multiple pause phases. If ZGC emits 63 pause events while G1 emits 10, do not conclude ZGC ran “6.3x more GCs” or had “6.3x higher total pause”. Separate **phase count, per-phase duration, total pause duration**, and GC cycle count.

If `GCPhasePause` does not appear in a brief recording, report **“insufficient samples”**, never print `p95=0 ms`. Event settings, thresholds, or recording windows can omit data.

### G1's Soft Goal Is Not an SLO

`-XX:MaxGCPauseMillis=100` means G1 will **try** to target 100 ms pauses, with no guarantee every pause stays below it. Request SLOs are also shaped by CPU, locks, network, queueing, and DBs. **Never force the exact same GC tuning flag onto every collector** and call it a fair setup.

## 6. Running a Java 11-Compatible Program Under Three GCs on JDK 21

The practical example was verified on **OpenJDK 21.0.12.1**. The Java source compiles with `javac --release 11`, while the Generational ZGC flag is **specific to JDK 21**.

Identical JVM budget:

~~~text
-Xms256m -Xmx256m -XX:ActiveProcessorCount=2
~~~

Collector flags:

~~~text
G1:           -XX:+UseG1GC
ZGC (JDK 21): -XX:+UseZGC -XX:+ZGenerational
Shenandoah:   -XX:+UseShenandoahGC
~~~

**JDK 21 only:** first verify whether the commands work on the exact JDK you plan to benchmark:

~~~bash
java -XX:+UseG1GC -version
java -XX:+UseZGC -XX:+ZGenerational -version
java -XX:+UseShenandoahGC -version
~~~

A JVM build without Shenandoah support will reject the third command. Do not force experimental/unsupported flags just to “make it run”. On JDK 24+, **drop `-XX:+ZGenerational`** and use `-XX:+UseZGC` alone for generational ZGC. Never compare G1 on JDK 21 against ZGC on JDK 25 and attribute everything to the collector.

## 7. Complete Java 11 Example: Generating Identical Load and Recording JFR

`GcSameLoadDemo.java` executes the exact same workload across every collector:

- **8 warm-up rounds**, followed by **40 measured rounds**.
- **50,000 allocations per round**.
- Byte array lengths cycling through **512, 640, 768, 896 bytes**.
- **35,200,000 bytes of requested array payload per round** (excluding object headers and alignment).
- Array references pass through a 4,096-entry ring buffer `LIVE`.
- Each array has two bytes written; checksum sums values actually read back from the arrays.
- JFR `default` configuration plus `jdk.GCPhasePause` and `jdk.GarbageCollection` enabled with threshold 0.
- JFR **starts after warm-up and stops immediately after measured rounds**.
- `System.nanoTime()` measures each batch duration, p50/p95/max, and measured rounds/second.
- No `System.gc()`, and no source changes between runs.

### File `GcSameLoadDemo.java`

~~~java
import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Arrays;
import java.util.Locale;

public class GcSameLoadDemo {
    private static final int WARMUP = 8;
    private static final int ROUNDS = 40;
    private static final int ITEMS = 50_000;
    private static final int SLOTS = 4_096;
    private static final byte[][] LIVE = new byte[SLOTS][];

    private static long batch(int round) {
        long checksum = 0;
        for (int i = 0; i < ITEMS; i++) {
            int len = 512 + (i & 3) * 128;
            byte[] payload = new byte[len];
            payload[0] = (byte) i;
            payload[len - 1] = (byte) (round + i);
            LIVE[i & (SLOTS - 1)] = payload;
            checksum += len + (payload[0] & 255)
                    + (payload[len - 1] & 255);
        }
        return checksum;
    }

    private static double percentileMillis(
            long[] values, double fraction) {
        long[] sorted = values.clone();
        Arrays.sort(sorted);
        int index = (int) Math.ceil(fraction * sorted.length) - 1;
        return sorted[index] / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1)
            throw new IllegalArgumentException("Usage: out.jfr");
        for (int i = 0; i < WARMUP; i++) batch(i);

        long checksum = 0;
        long[] elapsed = new long[ROUNDS];
        double wallSeconds;

        try (Recording rec =
                     new Recording(Configuration.getConfiguration("default"))) {
            rec.setToDisk(true);
            rec.enable("jdk.GCPhasePause")
                    .withThreshold(Duration.ZERO);
            rec.enable("jdk.GarbageCollection")
                    .withThreshold(Duration.ZERO);
            rec.start();

            long started = System.nanoTime();
            for (int i = 0; i < ROUNDS; i++) {
                long a = System.nanoTime();
                checksum += batch(i);
                elapsed[i] = System.nanoTime() - a;
            }
            wallSeconds = (System.nanoTime() - started)
                    / 1_000_000_000.0;
            rec.stop();
            rec.dump(Path.of(args[0]));
        }

        System.out.println("warmupRounds=" + WARMUP);
        System.out.println("measuredRounds=" + ROUNDS);
        System.out.println("allocationsPerRound=" + ITEMS);
        System.out.println("bytesPerRound="
                + (ITEMS / 4 * (512 + 640 + 768 + 896)));
        System.out.println("checksum=" + checksum);
        System.out.printf(Locale.ROOT, "batchP50Ms=%.3f%n",
                percentileMillis(elapsed, 0.50));
        System.out.printf(Locale.ROOT, "batchP95Ms=%.3f%n",
                percentileMillis(elapsed, 0.95));
        System.out.printf(Locale.ROOT, "batchMaxMs=%.3f%n",
                percentileMillis(elapsed, 1.0));
        System.out.printf(Locale.ROOT, "measuredRoundsPerSecond=%.2f%n",
                ROUNDS / wallSeconds);
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("collectorBean=" + bean.getName());
        }
    }
}
~~~

### Key Points About the Code

`LIVE` is a static array holding array references, creating observable work to discourage the JIT from eliminating all allocations. Every round processes the exact same array count and computes a comparable checksum.

**`bytesPerRound` is only requested payload array bytes**, not exact heap bytes allocated by the JVM after overhead, and certainly not RSS.

JFR captures events only during measured rounds. `rec.stop()` and `rec.dump()` execute **after** the measured-window timer closes, so file-writing overhead stays out of the throughput counter. However, JFR instrumentation overhead while running can still affect the application; therefore every collector uses the **same JFR setup**.

`ManagementFactory.getGarbageCollectorMXBeans()` prints runtime collector bean names. Bean names and counts vary across G1/ZGC/Shenandoah and JDK versions. **Never use bean names as performance metrics.**

### Compilation

~~~bash
javac --release 11 GcSameLoadDemo.java
~~~

The code uses JFR/management/Path/Duration APIs present in Java 11. **Java 11-compatible code** differs from **JVM collector options**: the `-XX:+ZGenerational` flag in the matrix below is valid only for specific JDK versions (JDK 21 in this example).

## 8. Running All Three GCs with Identical Heap and CPU Ergonomics on JDK 21

From the directory containing `GcSameLoadDemo.class`:

~~~bash
mkdir -p results

# G1
java -XX:+UseG1GC \
  -Xms256m -Xmx256m -XX:ActiveProcessorCount=2 \
  -Xlog:gc:file=results/g1.gc.log:uptime,level,tags \
  GcSameLoadDemo results/g1.jfr > results/g1.stdout

# Generational ZGC (JDK 21 only: needs -XX:+ZGenerational)
java -XX:+UseZGC -XX:+ZGenerational \
  -Xms256m -Xmx256m -XX:ActiveProcessorCount=2 \
  -Xlog:gc:file=results/zgc.gc.log:uptime,level,tags \
  GcSameLoadDemo results/zgc.jfr > results/zgc.stdout

# Shenandoah (only if this JDK build supports it)
java -XX:+UseShenandoahGC \
  -Xms256m -Xmx256m -XX:ActiveProcessorCount=2 \
  -Xlog:gc:file=results/shenandoah.gc.log:uptime,level,tags \
  GcSameLoadDemo results/shenandoah.jfr > results/shenandoah.stdout
~~~

**Run these commands sequentially**, not concurrently on a small host; running simultaneously makes collectors compete for CPU, memory, and disk, invalidating independence. Give each collector/run its own result filenames to avoid overwriting earlier outputs.

**Verified constant checksum data** on OpenJDK 21.0.12.1:

~~~text
warmupRounds=8
measuredRounds=40
allocationsPerRound=50000
bytesPerRound=35200000
checksum=1917499200
~~~

In our test, all three collectors printed **checksum = 1,917,499,200**. If a run produces a different checksum, investigate why work or output diverged before comparing latencies.

The following lines vary by environment:

~~~text
batchP50Ms=...
batchP95Ms=...
batchMaxMs=...
measuredRoundsPerSecond=...
collectorBean=...
~~~

This is an abbreviated output template showing field types, **not fixed stdout**. Microsecond/millisecond timings vary with JIT, OS scheduler, GC, allocation pressure, and background jobs.

## 9. Java 11 Reader: Computing p50, p95, and Maximum GC Pause from JFR

`jdk.GCPhasePause` records GC pause phases. **Do not add `jdk.GCPhasePauseLevel1/2/...` together with the parent event when measuring top-level pauses**, or you risk double-counting nested subphases.

To compare on equal terms, the parser reads only events named **exactly `jdk.GCPhasePause`** and takes duration from `RecordedEvent.getDuration().toNanos()`.

### File `GcPauseFromJfr.java`

~~~java
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Locale;

public class GcPauseFromJfr {
    private static double percentileMs(
            ArrayList<Long> values, double fraction) {
        int pos = (int) Math.ceil(fraction * values.size()) - 1;
        return values.get(Math.max(0, pos)) / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        ArrayList<Long> pauses = new ArrayList<>();
        try (RecordingFile file = new RecordingFile(Path.of(args[0]))) {
            while (file.hasMoreEvents()) {
                RecordedEvent e = file.readEvent();
                if ("jdk.GCPhasePause".equals(
                        e.getEventType().getName())) {
                    pauses.add(e.getDuration().toNanos());
                }
            }
        }

        Collections.sort(pauses);
        System.out.println("gcPauseEvents=" + pauses.size());
        if (!pauses.isEmpty()) {
            System.out.printf(Locale.ROOT, "gcPauseP50Ms=%.3f%n",
                    percentileMs(pauses, 0.50));
            System.out.printf(Locale.ROOT, "gcPauseP95Ms=%.3f%n",
                    percentileMs(pauses, 0.95));
            System.out.printf(Locale.ROOT, "gcPauseMaxMs=%.3f%n",
                    percentileMs(pauses, 1.0));
        } else {
            System.out.println("gcPauseStats=NOT_AVAILABLE_IN_RECORDING");
        }
    }
}
~~~

### Running the Parser and JFR CLI

~~~bash
javac --release 11 GcPauseFromJfr.java

jfr summary results/g1.jfr
jfr summary results/zgc.jfr
jfr summary results/shenandoah.jfr

java GcPauseFromJfr results/g1.jfr
java GcPauseFromJfr results/zgc.jfr
java GcPauseFromJfr results/shenandoah.jfr
~~~

If the JVM does not support a collector, no valid JFR file exists for it. **Never replace “collector could not run” with 0 ms.**

**Reader design:** the `RecordingFile.hasMoreEvents()/readEvent()` loop streams events rather than loading the entire recording into RAM via `readAllEvents()`. Filtered durations are sorted and computed using **nearest-rank** percentiles. When zero pause events exist, the parser prints `NOT_AVAILABLE_IN_RECORDING` instead of dividing by zero or assuming 0 ms GC pause.

Inspect real events using the CLI:

~~~bash
jfr print --events jdk.GCPhasePause results/g1.jfr
jfr print --events jdk.GCPhasePause results/zgc.jfr
jfr print --events jdk.GCPhasePause results/shenandoah.jfr
~~~

**A JFR file is binary data**, not a text log. Never use `Files.readString(...)` to parse it. For production files, read from trusted sources with file-size limits, access controls, and retention policies.

## 10. Real Measured Results in the Same Environment

**Test environment:** OpenJDK **21.0.12.1**, Linux, single container host, identical `-Xms256m -Xmx256m -XX:ActiveProcessorCount=2`, identical Java 11-compatible binary, identical load, identical `jdk.GCPhasePause` threshold 0, and identical JFR recording window.

Workload per collector:

~~~text
8 warm-up rounds
40 measured rounds
50,000 byte-array allocations / measured round
35,200,000 requested payload bytes / round
checksum = 1,917,499,200 (identical)
~~~

**The table below is a single concrete run. Do not treat it as a universal performance ranking across workloads or JDKs.**

| Metric | G1 | Generational ZGC | Shenandoah |
| --- | ---: | ---: | ---: |
| Measured rounds | 40 | 40 | 40 |
| Checksum | 1,917,499,200 | 1,917,499,200 | 1,917,499,200 |
| GC pause events | 10 | 63 | 22 |
| GC pause p50 (ms) | 2.321 | 0.004 | 0.010 |
| **GC pause p95 (ms)** | **3.354** | **0.009** | **0.036** |
| GC pause max (ms) | 3.354 | 0.225 | 0.220 |
| Batch latency p50 (ms) | 1.963 | 2.137 | 29.946 |
| **Batch latency p95 (ms)** | **8.575** | **8.423** | **60.485** |
| Batch latency max (ms) | 10.750 | 8.887 | 60.596 |
| Measured rounds/s | 288.43 | 326.74 | 33.26 |

Decimals in the Vietnamese source used commas; the Java program uses `Locale.ROOT`, so stdout uses decimal points.

### Interpreting Results Correctly

- **GC pause p95 was far lower with ZGC/Shenandoah** in the test run, aligning with concurrent collector goals.
- **Application batch p95 did not drop proportionally with GC pauses.** Concurrent collection consumes CPU, and batch duration depends on all application and OS work.
- **Shenandoah had very low throughput in this small synthetic test with a 256 MB heap and only 2 logical CPUs for the JVM.** This **does not prove Shenandoah is always slow**; workloads with more CPUs, different live sets, or newer generational modes can behave differently.
- **ZGC had 63 pause events, not 63 GC cycles.** A collector can execute multiple pause phases within a single cycle. Use GC logs/JFR cycle events to separate them.
- **40 batch samples and 10–63 pause events are far too few to claim production p99.** Both p95 and max exhibit high variance.

### Repeated Runs Illustrating Noise

Two additional G1/ZGC pairs on the exact same environment kept checksum **1,917,499,200** while latency/throughput varied:

| Run | Collector | Batch p95 (ms) | Rounds/s | GC pause p95 (ms) |
| --- | --- | ---: | ---: | ---: |
| 2 | ZGC | 5.838 | 371.42 | 0.008 |
| 2 | G1 | 7.731 | 330.09 | 2.970 |
| 3 | ZGC | 6.625 | 345.42 | 0.011 |
| 3 | G1 | 7.753 | 297.75 | 4.399 |

**Lesson learned:** never cherry-pick the single fastest run as “the benchmark result”. Small workloads fluctuate even with identical source and checksum; production reports require multiple independent runs and realistic load data.

## 11. Reading GC Logs and JFR with Correct Semantics

### Unified Logging (Java 11+)

`-Xlog:gc:file=...:uptime,level,tags` produces GC logs. When phase/heap occupancy details are needed, enable richer logging:

~~~bash
java -XX:+UseG1GC -Xms256m -Xmx256m \
  -Xlog:gc*=info:file=results/g1-detail.log:uptime,level,tags \
  GcSameLoadDemo results/g1-detail.jfr
~~~

This example uses G1. For strict comparisons, keep log verbosity/IO equivalent across collectors or measure logging overhead separately. GC logs include both warm-up and measured rounds; **JFR in our code covers only the measured window**.

**Do not parse every line containing “GC” as a pause.** With concurrent collectors, logs include concurrent phases and many record types. Log formats vary across JDKs/collectors, so understand each collector's schema/phases or use targeted JFR `jdk.GCPhasePause` analysis.

### `jdk.GarbageCollection` Differs from `jdk.GCPhasePause`

`jdk.GarbageCollection` tracks GC cycles. Yet **the duration of a concurrent GC cycle does not equal total stop-the-world pause time**. Use `GCPhasePause` for pause durations, noting there may be **multiple pause phases per cycle**. To compute total application stop time within a cycle, group phases properly by `gcId` and sum only non-overlapping pause intervals without double-counting nested levels.

### Adding Application SLOs

A real system may require:

~~~text
Successful RPS >= agreed target
End-to-end request p99 <= SLO
Error rate <= error budget
Peak RSS <= container memory budget
GC pause p99 and total pause time monitored
No allocation stalls / GC fallbacks causing severe outliers
~~~

This is a **target framework**, not metrics proven by the demo. **GC pauses are not total request latency**: queueing, lock contention, I/O, network, DB, thread scheduling, CPU starvation, and application logic all contribute.

## 12. Two Comparison Rounds: Baseline and Tuned Configurations

### Round 1: Fix Resources, Change Only the Collector

- Keep code, workload, dataset, JDK, `-Xms/-Xmx`, CPU quota, and JFR settings identical.
- Leave collector-specific tuning at defaults where possible.
- Record P50/P95/max GC pause, request/batch latency, throughput, CPU/RSS, and errors.
- Determine which collector meets SLOs **within the same budget** before deep tuning.

### Round 2: Collector-Specific Tuning to Meet SLO/Cost

- **G1:** evaluate heap/`-XX:MaxGCPauseMillis` soft targets; analyze Full GCs/humongous regions and avoid disabling pause adaptation with unnecessary fixed young-gen sizes.
- **ZGC:** evaluate heap headroom, concurrent GC CPU, allocation spikes, and memory uncommit. Avoid shrinking the heap excessively to “reduce RSS” if allocation stalls rise.
- **Shenandoah:** verify heuristics and modes **actually supported on the running JDK**; measure concurrent CPU, throughput, and memory budget trade-offs.
- **All:** test under realistic peak loads, judging by SLOs and cost/instance rather than one pretty pause number.

Round two compares **“best tuned configuration within the same cost/SLO budget”**, no longer “changing only the collector flag”. Reports must clearly distinguish the two tests.

## 13. Sources of Bias and How to Reduce Them

### CPU and Noisy Neighbors

Concurrent GC needs CPU while mutator threads also need CPU. CPU quotas, thermal throttling, frequency scaling, host load, and I/O contention skew results. `ActiveProcessorCount` alone provides no isolation. For rigorous benchmarks, check cpusets, cgroup metrics, CPU throttling, and host state.

### Heap Headroom and Live Set

A tight heap can trigger allocation stalls or GC fallbacks even when normal pauses look tiny. Workloads with large live sets or humongous objects behave differently from short-lived arrays in a ring buffer. Test both steady state and spikes, not just a 256 MB demo.

### Warm-Up, JIT, and Caches

The same 8 warm-up rounds may not reach steady state on every JVM and collector. JIT compilation can occur inside the measured window. In production-like load tests, warm up longer, run multiple trials, and inspect JFR/JIT/GC timelines.

### Small Sample Counts and Tails

The nearest-rank `p95` of 40 batches is element `ceil(0.95*40)=38` after sorting. A single GC or OS scheduling outlier can shift p95 dramatically. A `p95` over 10 GC pauses does not represent a multi-hour service either. Increase sample counts and trials; distinguish **max observed** from **SLO percentiles**.

### Non-Equivalent JDKs or Modes

JDK 21 Generational ZGC requires `-XX:+ZGenerational`, whereas JDK 24+ removed that flag. JDK 21 Shenandoah and JDK 25 Generational Shenandoah are different modes. **Never place results from two different JDKs into the same table and blame differences solely on GC.**

### Business Correctness

Running faster by dropping requests, corrupting data, timing out, or throwing OOM is not an improvement. Compare successful requests, responses, and side effects; the demo's checksum is a minimal consistency signal.

## 14. Repetition and Reporting

An experimental sequence:

~~~text
Fix JDK, machine, data, CPU/heap budget
                |
        warm-up -> G1 run 1
        warm-up -> ZGC run 1
        warm-up -> Shenandoah run 1
                |
        warm-up -> Shenandoah run 2
        warm-up -> ZGC run 2
        warm-up -> G1 run 2
                |
       ... repeat AB/BA/ABBA to mitigate order bias
                |
   compare per run + aggregate distribution + SLO decision
~~~

Never run three JVMs competing for the same resources when **independent measurement** is the goal. Alternating run order across trials reduces order bias, though it does not replace proper load/CPU isolation.

A complete results table should record:

| Metadata Group | Contents |
| --- | --- |
| Version/mode | Collector, JDK vendor/build, generational mode |
| Hardware | CPU model/cores, NUMA, RAM, OS/kernel |
| Limits | Heap, CPU quota/cpuset, container memory |
| Workload | Dataset/seed, request mix, allocation rate, live set, concurrency |
| Recording | JFR settings, event types/threshold, warm-up and measured window |
| Correctness | Checksum, successful responses, errors, timeouts, OOM |
| Pause | GC pause count, p50/p95/max, total pause time, cycles/stalls |
| App | Request/batch p50/p95/p99, throughput |
| Cost | CPU usage, peak RSS/native memory, memory headroom |
| Conclusion | Meets SLO? Repeatable? Trade-offs? Rollback plan? |

When results fluctuate, inspect allocation spikes, GC phases, CPU throttling, JIT, caches, background jobs, and the load generator before assigning a cause.

## 15. Common Pitfalls

| Misconception | Why It Is Wrong | Right Practice |
| --- | --- | --- |
| Lowest ZGC pause means fastest app | Concurrent work/CPU/heap trade-offs | Measure app latency and throughput too |
| Comparing pause event counts as GC cycles | One cycle has multiple phases | Separate phase counts from cycle counts |
| Summing `jdk.GarbageCollection` durations as STW | Cycles include concurrent work | Use `jdk.GCPhasePause` |
| Adding `GCPhasePauseLevel1/2` onto parent | Double-counts nested intervals | Pick the right event type |
| Zero pause events means 0 ms | May mean no GC ran or events weren't captured | Print `NOT_AVAILABLE`, lengthen recording |
| Changing code, heap, and JDK together | Cannot isolate cause | Change only GC in baseline round |
| Equal `-Xmx` means equal RSS | Native/metadata/threads differ | Measure peak RSS and container memory |
| `-XX:ActiveProcessorCount=2` pins 2 cores | Only adjusts JVM ergonomics | Control cpuset/quota/CPU contention |
| `-XX:MaxGCPauseMillis` is a hard guarantee | G1 pause target is a soft goal | Check actual p95/p99 |
| Forcing `System.gc()` to compare GCs | Alters workload and collector behavior | Generate realistic allocation load |
| Picking the single best run as final | Outliers/JIT/OS noise | Multiple runs with alternating order |
| G1 JDK 21 vs. ZGC JDK 25 “same conditions” | Different JVM and algorithms | Use the exact same JDK build |
| Passing `-XX:+ZGenerational` on JDK 25 | Flag was removed in JDK 24 | Use `-XX:+UseZGC` alone |
| Listing Shenandoah when absent from build | Collector never ran | Check availability first |
| Reporting production p99 from 40 samples | Tails are unstable | Collect many samples under real load |
| Faster yet wrong checksum/responses | Meaningless benchmark | Enforce correctness |
| GC logs include warm-up while JFR only covers measured | Different windows | State recording windows explicitly |
| JFR files are non-sensitive | Contain metadata/stack/path details | Restrict access and retention |

## 16. Checklist Before Changing Collectors in Production

- [ ] Defined **latency SLO**, throughput target, error budget, and cost/CPU/memory budgets.
- [ ] Collected a G1 baseline under representative workload.
- [ ] Verified candidate collectors exist in the exact JDK/vendor/build and flags are supported.
- [ ] Recorded exact Generational ZGC/Shenandoah mode per JDK.
- [ ] Kept code, inputs, work volume, concurrency, and live set identical.
- [ ] Kept JDK, heap/CPU limits, hardware, warm-up, and measurement window identical.
- [ ] Did not force `System.gc()` or rely on a tiny non-representative micro-workload.
- [ ] JFR captured `jdk.GCPhasePause` with identical thresholds inside the measured window.
- [ ] GC logs parsed per collector without confusing cycles/concurrent work with STW.
- [ ] Compared GC pause p50/p95/max and total pause time **alongside application p50/p95/p99**.
- [ ] Compared throughput, errors/timeouts/OOM, peak RSS, CPU, and allocation stalls.
- [ ] Verified identical business outputs/responses/checksums.
- [ ] Executed multiple runs, alternated order, and reported variance—not just the best run.
- [ ] If individually tuned, clearly separated baseline vs. best-tuned rounds.
- [ ] Prepared canary rollout, monitoring, and rollback before switching in production.
- [ ] Protected JFR/GC log files without exposing sensitive details.

**Conclusion:** The best GC is determined by **application SLOs on real hardware and load**, not by p95 GC pauses alone. Hold workload, JDK, heap, and CPU budgets constant in the first round, capture GC pauses properly via JFR, and always check **application latency, throughput, CPU, RSS, and correctness**. **Very low pauses can still accompany poor throughput** if a concurrent collector does not fit the resource budget or workload. Choose only after repeated runs, accurate modes, and a rollback plan.

## Official Still-Applicable References

- [Oracle Java SE 25 — Available Collectors](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html): recommendations for choosing G1/ZGC/Parallel.
- [Oracle Java SE 25 — G1 Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): soft pause targets and throughput trade-offs.
- [Oracle Java SE 21 — ZGC Tuning](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html): Generational ZGC in JDK 21.
- [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): JDK 21.
- [OpenJDK JEP 490 — Remove Non-Generational ZGC](https://openjdk.org/jeps/490): JDK 24 removal of the `ZGenerational` option.
- [OpenJDK JEP 379 — Shenandoah Production](https://openjdk.org/jeps/379): Shenandoah product feature since JDK 15.
- [OpenJDK JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): generational mode in modern JDKs.
- [Oracle Java SE 11 — The java Command](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-Xlog` and current JVM flags.
- [Oracle Java SE 25 — Troubleshooting GC using JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): `jdk.GCPhasePause` and pause analysis.
- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): `enable`, `start`, `stop`, `dump`.
- [Oracle Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): streaming JFR file reader.
- [Oracle Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): duration events.
- [Oracle Java SE 25 — GC Implementation](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html): GC logs, throughput, and footprint.

This lesson uses only **still-applicable Java 11+ knowledge** and does not recommend legacy JVM/GC flags. The Java code was **compiled with `javac --release 11`** and executed under G1, Generational ZGC, and Shenandoah on the same OpenJDK 21; timing numbers are merely observed examples in one environment, not guarantees for other systems.