# Testing GC Under Steady Load, Ramp Load, and Constrained Memory (Modern Java)

> **Context:** Testing Java applications with continuous object allocation. Scope uses mechanisms still supported in JDK 17+ and modern JDKs: G1 GC, Unified JVM Logging (`-Xlog`), Java Flight Recorder (JFR), JVM management MXBeans, heap limits via `-Xmx`, and awareness of process/container memory limits. **GC under load** must be evaluated alongside application performance and memory usage, never by a single "how many times did GC run" number.

## 1. Testing Goals and Core Concepts

Garbage collection (GC) allows the JVM to reclaim heap space occupied by objects **no longer reachable** from GC roots. GC is not responsible for reclaiming objects still referenced by the application; therefore, an application retaining ever more unneeded data can still exhaust the heap even while the collector works properly.

Concepts to distinguish:

- **Heap used:** amount of heap currently in use at measurement time; normally rises during allocation and drops after collections. A sawtooth graph is normal.
- **Live set:** data that remains reachable and must be retained; the live set size determines the minimum heap the collector cannot reclaim.
- **Allocation rate:** bytes of new objects allocated per second, e.g. MiB/s; distinct from live set. A service can allocate rapidly while keeping very few long-lived objects.
- **GC pause:** duration during which application threads are paused in a stop-the-world phase. Do not equate total GC time or concurrent collector work with total application pause time.
- **Application latency/throughput:** response-time percentiles p50/p95/p99 and completed tasks/sec—the metrics users experience. One short pause can affect many requests, yet p99 GC pause **does not equal** p99 request latency.
- **Heap committed/reserved/used:** committed memory, reserved address space, and current usage are different figures. `heap used` being below `-Xmx` does not prove the process has sufficient native memory.
- **RSS/container memory:** physical memory consumed by the process/container, which also includes metadata, thread stacks, code cache, direct buffers, native allocations, and other non-heap components.

**Hypotheses to test:** under steady load, the system keeps throughput and latency within acceptable thresholds; as load ramps up, GC may run more frequently, yet the service must still meet SLA/SLO across expected capacity; under constrained memory, identify the performance degradation or failure point and the actual failure mode.

## 2. Three Scenarios to Test

| Scenario | Load control | What to observe | Abnormal signs |
| --- | --- | --- | --- |
| **Steady** | Requests/s, concurrent users, or allocation/s kept nearly constant after warm-up | Throughput meets target; p95/p99 response times stay stable; GC pauses and post-GC heap show no sustained upward drift | Back-to-back Full GCs, p99 exceeding SLO, unexplained creeping post-GC heap, saturated CPU |
| **Ramp** | Step up load, e.g. 8 → 16 → 32 MiB/s allocation or stepped requests/s | Point where GC frequency rises; capacity ceiling; growth in queues, CPU, pauses, and latency | Throughput plateaus below offered load, sharp tail-latency spike, large backlog, errors/timeouts |
| **Memory-constrained** | Hold load steady, reduce `-Xmx` or container limits; control live set | Whether GC has enough headroom to copy/reclaim; old-generation pressure; RSS and OOM | Allocation stalls, repeated Full GCs, `OutOfMemoryError`, container OOM kill, native memory errors |

These scenarios are comparable only under **identical code, JDK, collector, CPU count, environment, input data, measurement methodology**, and equivalent warm-up. Never change collector, heap size, and load in the same experiment and claim a single root cause.

### Setting Up a Meaningful Experiment

1. Pick a realistic workload: read/write ratio, payload sizes, live data size, worker count, connection pool, and request mix. Measure **offered** load separately from **completed** throughput.
2. Define budgets: max heap, CPU, RAM/container limit, SLA/SLO targets (e.g. p99 under system threshold), error budget, and safe abort criteria.
3. Include at least two phases: **warm-up** so JIT, caches, and pools stabilize; **measurement** long enough to span multiple GC cycles, not just a few seconds.
4. Capture application, JVM, OS/container metrics, and logs simultaneously; align timestamps or phase markers for correlation.
5. Repeat runs in a low-noise environment; compare distributions rather than a single run.
6. Hold the JDK version constant within a comparison; when upgrading JDKs, establish a new baseline because GC ergonomics may change.

## 3. G1 GC as a Suitable Baseline

G1 is the default HotSpot collector in common configurations, including modern JDKs. It operates on regions, performs young and mixed collections, runs concurrent phases, and has stop-the-world pauses. G1's `-XX:MaxGCPauseMillis` is a **tuning goal**, not a hard guarantee that every pause stays below the target.

For baseline tests, you can pass `-XX:+UseG1GC` to make the collector explicit. Only afterward test other collectors if you have specific latency or throughput goals and your JDK distribution supports them. ZGC is a modern option for very low pause targets; it trades off CPU, heap headroom, and throughput, so it is **not automatically better** for every workload. Shenandoah should likewise be tested only when provided by your JDK build. Avoid reusing legacy flags from old CMS or pre-JDK-9 GC logging articles.

Key G1 concepts when reading logs:

- **Young GC** typically reclaims short-lived objects, especially under high allocation rates.
- **Concurrent marking/mixed collections** reclaim eligible old-generation regions; details evolve across JDK releases.
- **Full GC** can occur under unusual pressure and lengthen pauses; read the **GC cause** and surrounding lines rather than counting occurrences blindly.
- **Humongous allocations** (objects very large relative to region size) impose different pressure than many small arrays. Treat this as a separate test variable.
- When live set approaches max heap, running GC more often does not mean enough space can be freed: still-referenced objects must remain on the heap.

## 4. Minimum Metrics and How to Interpret Them

| Metric | How to collect | Interpretation / notes |
| --- | --- | --- |
| Request throughput, offered vs. completed | Load generator and service metrics | If offered rises while completed stalls, a capacity limit is reached; GC is only one possible cause |
| Response time p50/p95/p99, errors/timeouts | Application metrics or load tool | Compare across phases and time windows; inspect alongside CPU/queues/I/O |
| Heap used, committed, and max; estimated live set | JMX/MXBeans, JFR, GC logs | Instantaneous heap used fluctuates; track the trend after comparable GCs post-warm-up |
| Allocation rate and allocation hot spots | JFR allocation sampling; app metrics | High rates trigger more frequent GC; sampling is an **estimate**, not exact byte accounting |
| GC pause duration, count, cause | `-Xlog:gc*`, JFR GC events | Totals and p95/p99 pauses enable comparison; distinguish pause time from concurrent work |
| Full GC, evacuation failure, allocation failure | Collector-specific GC logs | Read context around each failure; do not treat every GC as a bug |
| Process/GC thread CPU, run queue | OS, profiler/JFR | Concurrent GC threads can consume CPU even when pauses are small |
| RSS, memory limit, container OOM events | OS/container metrics | Java heap does not cover the entire process memory footprint |
| Time in GC / mutator utilization | Computed from pause logs and elapsed time, clearly defined | STW pause ratio = sum of non-overlapping STW pause durations / wall time; never double-count subphases |

**Reading graphs properly:** Once warmed up, if heap oscillates within a band and SLO metrics stay healthy, more frequent Young GCs proportional to allocation rate can be completely healthy. If the post-GC heap floor keeps climbing after every collection, check caches, queues, retained data, and potential memory leaks via JFR/heap analysis; do not declare a leak from a single upward segment.

A clear sign of degradation is **GC consuming increasing resources while application throughput stops scaling**. Even then, rule out CPU saturation from business logic, I/O, locks, cache misses, and an under-provisioned load generator.

## 5. Standalone Java Program to Reproduce Three Load Modes

The example below creates two allocation streams: a **configurable live set** held by strong references, and fresh arrays allocated at a steady MiB/s rate that rotate through a ring buffer. Using `byte[16 * 1024]` keeps the experiment simple and avoids creating humongous objects unintentionally. Each one-second interval is paced across ~1 MiB batches to avoid dumping all allocations at the start of the second.

**Save as `GcLoadStudy.java`**. The program runs on Java 17+; commands and sample values are illustrated on HotSpot. It controls **targeted allocation rate**, not a real request generator. `gcCountDelta` comes from GC MXBeans if supported by the collector and is **not total pause time**; inspect GC logs/JFR for exact pauses.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Locale;
import java.util.concurrent.locks.LockSupport;

public final class GcLoadStudy {
    private static volatile byte[][] longLived;
    private static final byte[][] shortLivedRing = new byte[64][];
    private static volatile byte sink;

    private static long gcCount() {
        long total = 0;
        for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = gc.getCollectionCount();
            if (count >= 0) total += count;
        }
        return total;
    }

    private static void holdMiB(int liveMiB) {
        byte[][] data = new byte[liveMiB * 64][];
        for (int i = 0; i < data.length; i++) {
            data[i] = new byte[16 * 1024];
            data[i][0] = (byte) i;
        }
        longLived = data;
    }

    private static long churnForOneSecond(int rateMiB) {
        long start = System.nanoTime();
        for (int mb = 0; mb < rateMiB; mb++) {
            for (int c = 0; c < 64; c++) {
                byte[] bytes = new byte[16 * 1024];
                bytes[0] = (byte) (mb + c);
                shortLivedRing[c] = bytes;
            }
            long due = start + (mb + 1L) * 1_000_000_000L / rateMiB;
            long wait = due - System.nanoTime();
            if (wait > 0) LockSupport.parkNanos(wait);
        }
        sink = shortLivedRing[63][0];
        return System.nanoTime() - start;
    }

    public static void main(String[] args) {
        if (args.length != 4 ||
                (!args[0].equals("steady") && !args[0].equals("ramp"))) {
            throw new IllegalArgumentException(
                    "Usage: GcLoadStudy steady|ramp seconds liveMiB baseMiBPerSec");
        }
        String mode = args[0];
        int seconds = Integer.parseInt(args[1]);
        int liveMiB = Integer.parseInt(args[2]);
        int baseRateMiB = Integer.parseInt(args[3]);
        if (seconds < 1 || liveMiB < 0 || liveMiB > 1024 ||
                baseRateMiB < 1 || baseRateMiB > 128) {
            throw new IllegalArgumentException("Invalid workload size");
        }

        holdMiB(liveMiB);
        System.out.printf(Locale.ROOT, "mode=%s maxHeapMiB=%d liveMiB=%d%n",
                mode, Runtime.getRuntime().maxMemory() / (1024 * 1024), liveMiB);
        long previousGC = gcCount();
        for (int t = 1; t <= seconds; t++) {
            int stage = mode.equals("ramp") ?
                    Math.min(2, (t - 1) * 3 / seconds) : 0;
            int rate = Math.multiplyExact(baseRateMiB, 1 << stage);
            long elapsed = churnForOneSecond(rate);
            double actualRate = rate * 1_000_000_000.0 / elapsed;
            double usedMiB = ManagementFactory.getMemoryMXBean()
                    .getHeapMemoryUsage().getUsed() / 1048576.0;
            long nowGC = gcCount();
            System.out.printf(Locale.ROOT,
                    "step=%d targetMiBPerSec=%d actualMiBPerSec=%.1f heapUsedMiB=%.1f gcCountDelta=%d%n",
                    t, rate, actualRate, usedMiB, nowGC - previousGC);
            previousGC = nowGC;
        }
    }
}
```

Compile (JDK 17+):

```bash
javac -encoding UTF-8 GcLoadStudy.java
```

Two things to note about this harness:

- `longLived` is a static field retaining references to the live set, so GC **cannot** reclaim that data while held. `shortLivedRing` holds the latest 64 arrays and overwrites older entries, which become garbage. Keeping references in static fields prevents the JIT from optimizing the workload into "no allocations."
- `LockSupport.parkNanos` spaces out allocations, though thread wakeup is best-effort. `actualMiBPerSec` can drop below `targetMiBPerSec` if the JVM or OS falls behind; **never assume targets were achieved just by looking at generator inputs**. `heapUsedMiB` is a snapshot at the end of each second, not the live set or RSS.

### 5.1. Steady Load, 128 MiB Heap

```bash
java -Xms64m -Xmx128m -XX:+UseG1GC "-Xlog:gc*,safepoint:file=gc-steady.log:uptime,level,tags" GcLoadStudy steady 30 16 24
```

Arguments mean: `steady`; run for 30 seconds; retain ~16 MiB live data; target 24 MiB/s allocation. `-Xms64m` sets initial heap, `-Xmx128m` sets maximum heap. `gc-steady.log` captures GC and safepoint logs. Run real experiments longer than 30 seconds after warm-up when evaluating p99 and stability.

### 5.2. Three-Step Ramp Load

```bash
java -Xms64m -Xmx128m -XX:+UseG1GC "-Xlog:gc*,safepoint:file=gc-ramp.log:uptime,level,tags" GcLoadStudy ramp 30 16 8
```

Across each consecutive 10-second interval, the target steps `8 → 16 → 32 MiB/s`. Real benchmark steps must be long enough to avoid mistaking step-transition transients for a new steady state. If actual throughput can no longer keep up with target rate, record the **saturation point** and combine CPU, GC logs, queues, and latency to isolate the bottleneck.

### 5.3. Constrained Heap

```bash
java -Xms64m -Xmx64m -XX:+UseG1GC "-Xlog:gc*,safepoint:file=gc-limited.log:uptime,level,tags" GcLoadStudy steady 30 40 24
```

Holds ~40 MiB live set inside a 64 MiB max heap while still targeting 24 MiB/s allocation. In real test environments, this can trigger heavy GC, promotion pressure, or OOME depending on JVM/OS and load. **Do not claim 64 MiB will always succeed** just because data is 40 MiB: object headers, reference arrays, short-lived objects, and VM overhead all consume space.

To compare fairly, re-run the exact same workload with `-Xmx128m` and contrast logs, elapsed times, and metrics. Never change live set and heap size simultaneously in an initial comparison.

### 5.4. Sample Output Recorded from a Short Test Run

A short OpenJDK 24 run on a test machine (only 2 or 3 seconds to smoke-test the program and JVM flags—**not sufficient for SLO conclusions**) produced:

```text
mode=steady maxHeapMiB=128 liveMiB=16
step=1 targetMiBPerSec=24 actualMiBPerSec=24.0 heapUsedMiB=27.0 gcCountDelta=1
step=2 targetMiBPerSec=24 actualMiBPerSec=24.0 heapUsedMiB=32.7 gcCountDelta=1
```

A `ramp 3 16 8` run produced targets `8`, `16`, `32` MiB/s; a `steady 2 40 24` run with `-Xmx64m` also finished on the same machine with higher GC counts. **GC counts, heap used, and actual rates have no fixed stdout**; they vary by JDK version, CPU configuration, machine speed, and run. Never write unit tests asserting `gcCountDelta == 1`.

## 6. Recording and Reading GC Logs with Modern Tools

Since JDK 9, Unified Logging is the supported way to record GC activity: `-Xlog:gc` for basic info; `-Xlog:gc*` for related GC tags; optionally add `safepoint` for non-GC pauses. Example with log rotation:

```bash
java -Xms64m -Xmx128m "-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M" GcLoadStudy steady 60 16 24
```

This is standard Unified Logging syntax in modern Java. `time` logs wall-clock time and `uptime` logs time since JVM startup; use phase markers or timestamps to align with application graphs. More verbose logging adds overhead, so keep logging levels identical across compared runs.

When reading logs, identify:

1. Actual collector and max heap; verify input flags actually took effect (never trust launch commands blindly).
2. GC event count, **GC type** (young/mixed/full or collector-specific terms), cause, heap before/after, and pause duration.
3. Anomalies such as allocation/evacuation failures, repeated Full GCs, non-shrinking post-GC heap, or elongated pauses under large live sets.
4. Log timestamps aligned with load-ramp steps and application p99/error spikes.

A line showing `Pause Young` does not by itself prove a bottleneck. Inspect **durations** and reclaimed space alongside concurrent SLO metrics. Never guess "Full GC" solely from heap-used fluctuations.

Legacy flags like `-XX:+PrintGCDetails` or `-Xloggc` should not be used in modern Java documentation; use `-Xlog`. Never force `System.gc()` to fabricate "realistic GC test data"; that is an artificial GC request whose behavior varies by collector/flags and does not represent production workload pressure.

## 7. Using JFR to Inspect GC Alongside Allocation and CPU

JFR is the built-in JVM event recorder in modern JDKs. To record a flight recording for a test run:

```bash
java -Xms64m -Xmx128m "-XX:StartFlightRecording=filename=gc-steady.jfr,settings=profile,dumponexit=true" GcLoadStudy steady 60 16 24
```

After the JVM exits:

```bash
jfr summary gc-steady.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary gc-steady.jfr
```

Open `gc-steady.jfr` in JDK Mission Control to correlate GC, allocation sampling, CPU, and thread activity over time. Event sets differ by JDK version and recording profile; run `jfr summary` to confirm events were **actually captured** before drawing conclusions from an absent event.

Against a running JVM, locate its PID with `jcmd -l`, then:

```bash
jcmd <PID> JFR.start name=gc-study settings=profile
jcmd <PID> JFR.dump name=gc-study filename=gc-study.jfr
jcmd <PID> JFR.stop name=gc-study
```

Here `<PID>` is a placeholder for the numeric PID; this is a command template, not a verbatim command. `jcmd` must run on the matching host/container namespace with process permissions. Starting or dumping recordings while the system is saturated adds overhead; note that impact in test results.

**Analysis:** examine pause durations over time, collection counts, post-GC heap sizes, allocation rates, and CPU. JFR helps pinpoint allocation hot spots, yet sampling does not record every single allocation; never treat sample totals as exact byte accounting without proper calibration.

## 8. Memory Limits: `-Xmx` vs. Container Limits

`-Xmx64m` caps only the maximum **Java heap**, not total process RSS/working set. `OutOfMemoryError: Java heap space` means heap allocation failed after appropriate GC attempts, whereas exhausting native memory, metaspace, or direct buffers can fail differently; when the OS/container kills a process for exceeding memory limits, there may be **no** Java OOME stack trace.

Consider a container limited to 256 MiB RAM: if max heap is also set to 256 MiB, off-heap consumers still need memory and risk triggering an OOM kill. `-XX:MaxRAMPercentage=60` can be used **when letting the JVM size max heap from available RAM**, though 60% is not a universal formula for every service. Budget for thread stacks, metaspace, code cache, JIT, direct/mapped buffers, native libraries, network traffic, and transient memory pressure. Once `-Xmx` is set explicitly, verify flag precedence and the actual max heap rather than assuming percentages override it.

Commands to inspect JVM settings:

```bash
java -XshowSettings:vm -version
java -XshowSettings:system -version
java -Xlog:os+container=info -version
```

`-XshowSettings:system` and OS/container logs depend on the OS and JDK build; some environments lack cgroups or omit details. Verify the container's **actual memory limit** with your orchestration/OS tooling; `Runtime.maxMemory()` shows the heap ceiling seen by the JVM, not the total process limit.

When failures occur, classify them:

- Heap exhaustion from a **large live set** or **unintended retention**: GC cannot free still-referenced data; reduce retained state, audit queues/caches, and analyze heap dumps.
- **High allocation rate** with tight headroom: GC runs frequently or lacks copy space; evaluate larger heap, lower allocation, concurrency limits, and pause/throughput trade-offs.
- **`OutOfMemoryError: Java heap space`**: heap allocation failure; inspect logs/heap dumps per security policy and disk capacity.
- **Native/direct/metaspace/thread memory**: problems can arise even with low `heapUsed`; inspect RSS, Native Memory Tracking (if enabled at startup), and allocator/direct-buffer metrics.
- **Container OOMKilled**: check runtime/container events and exit codes alongside memory usage; do not automatically blame GC.

Do not try to "tune away" memory pressure with arbitrary GC flags before identifying which memory region is constrained and how much live data the workload retains.

## 9. Practical Test Plan for a Java Service

For a backend handling HTTP requests or messages, the harness in Section 5 only **isolates** allocation/live-set effects. To evaluate the real service, use a load generator such as Gatling, JMeter, or k6 (tool choice depends on stack) and measure **offered rate**, completed RPS/TPS, data throughput, retries, queue depth, and error rate.

Example minimal design matrix (numbers are illustrative, not universal SLOs):

| Test | Offered load | Heap / RAM | Conditions | What to conclude |
| --- | --- | --- | --- | --- |
| Baseline | 100 RPS | Xmx 512 MiB, env RAM | Post-warm-up, sustained duration | Baseline p95/p99, GC pauses, live set |
| Steady-high | 300 RPS | Same as baseline | Hold constant | Meets completed RPS and error budget? |
| Ramp | 100 → 200 → 300 → 400 RPS | Same as baseline | Each step long enough | At which step do p99/queues/GC degrade? |
| Limited heap | 300 RPS | Xmx 256 MiB, same CPU/other config | Controlled heap reduction | How does tighter heap headroom affect behavior? |
| Limited container | 300 RPS | Heap budgeted below RAM; lower container RAM | Watch RSS/OOM events | Any OOM kills or native memory pressure? |

To isolate one factor, hold all other variables constant within each comparison pair. If you raise load and shrink heap at once, you only know the combined setting failed; you **do not know** which factor dominated.

A test report should record: commit/release, JDK vendor/version, collector and GC flags, host/container CPU/RAM, heap min/max, phase start/end, workload profile, iteration count, throughput, latency percentiles, errors, heap metrics, notable GC events, archived logs/JFR files, and evidence-backed conclusions. Always distinguish **actually measured** runs from projections or hypotheses.

### Derive PASS/FAIL Criteria from SLOs

Example criteria for a steady-load test:

1. Completed throughput meets target; errors/timeouts stay within the error budget.
2. Request p95/p99 stays under threshold over sufficient request volume and time window.
3. Zero OOMEs or OOM kills; post-warm-up heap and RSS do not grow uncontrollably.
4. GC pauses and overhead stay within the budget defined **for the collector/heap under test**.
5. The application retains enough headroom for normal variance rather than merely "surviving a few seconds."

For ramps, steps above design capacity need not all PASS; the objective is finding the **saturation threshold**, graceful degradation, and recovery when load subsides. For memory-constrained tests, record both failure mode and limits: fast, controlled failure with clear errors may be acceptable in limit-breaking tests, whereas slow leaks and uncontrolled OOM kills must be fixed.

## 10. Diagnostic Workflow from Observations

**Symptom A: More Young GCs during ramp, throughput remains healthy.**  
Often normal as allocation rate rises. Check pause durations, CPU, and p99; do not mark FAIL just because GC counts increased.

**Symptom B: Post-GC heap used keeps climbing throughout steady load.**  
Check whether warm-up finished, whether caches are still filling toward their cap, or whether queues/backlogs, long-lived request objects, or leaks exist. Compare live sets at equivalent points (never compare a pre-GC sample to a post-GC sample).

**Symptom C: Limited heap triggers back-to-back Full GCs and throughput drops.**  
Live set and allocation pressure may be pushing too close to the ceiling. Re-run the same workload with a larger heap; inspect causes, old-gen occupancy, and live objects. Never use `System.gc()` or guesswork flags to "suppress" the symptom.

**Symptom D: High p99 while GC pauses are tiny.**  
Do not blame GC blindly. Check queueing, lock contention, CPU throttling, I/O, networking, databases, thread pools, JIT, and scheduling. Concurrent collectors also consume CPU; inspect total and per-thread CPU usage.

**Symptom E: Container OOMKilled while `heapUsed` is low.**  
Inspect max heap, metaspace, thread stacks, direct/mapped memory, native memory, and cgroup limits. This is a total memory-footprint problem and will not be solved by tuning Young GC alone.

## 11. Common Pitfalls and Outdated Baselines to Avoid

- Do not use **CMS**, `-XX:+UseConcMarkSweepGC`, legacy `PrintGC...` flags, or log parsers limited to pre-JDK-9 formats. CMS was removed from modern HotSpot.
- Do not assume all Java versions implement ZGC identically: ZGC modes have evolved across JDK releases. On modern JDKs, select collectors and flags using **version-exact** documentation and verify via startup logs.
- Do not conclude `-XX:MaxGCPauseMillis=100` guarantees pauses ≤100 ms. It is a collector goal bounded by load and heap.
- Do not automatically call `System.gc()` between phases and treat results as production-representative; it alters behavior and skews data.
- Do not use `freeMemory()` alone to diagnose leaks or RAM exhaustion. It reflects neither live set, max heap, nor RSS.
- Do not compare p99 over 10 requests with p99 over 100,000 requests without accounting for sample size and measurement window.
- Do not treat a few-second run with few GCs as proof of stability. GC may not have completed a marking/old-collection cycle, and the service may not have finished warming up.
- Do not run the load generator and service on the same CPU-starved machine and blame every throughput drop on GC; the generator itself may be the bottleneck.
- Do not constantly tweak GC flags without a baseline and clear success metric. G1 self-tunes many parameters; premature tuning can hurt performance.

## 12. Exercises and Self-Check Questions

**Exercise 1 — Steady:** Run `steady 60 16 24` twice with `-Xmx128m`. Inspect the logs and record total pauses, max pause, pause distribution, post-GC heap, and actual allocation rate. Compare differences between the two runs; explain why `gcCountDelta` is not constant.

**Exercise 2 — Ramp:** Run `ramp 30 16 8`. Split results across the three steps `8/16/32 MiB/s`. Which step increases GC frequency? If actual rate in the final step lags target, what else besides GC should you check?  
**Hint:** CPU, scheduling limits, measurement/logging overhead, OS behavior, and heap state.

**Exercise 3 — Limited heap:** Keeping `steady 30 40 24`, test `-Xmx64m` and `-Xmx128m`. Does the smaller heap necessarily throw OOME?  
**Answer:** No. Outcome depends on actual live set, overhead, and collector/JVM. Observe GC logs alongside process results rather than guessing from the 40/64 ratio alone.

**Exercise 4 — Isolating failures:** A container has a 256 MiB limit, JVM `-Xmx192m`, and the process is killed when RSS exceeds the cap while heap used reports 140 MiB. Is there enough evidence to claim a Java heap memory leak?  
**Answer:** No. Inspect OOM events, native/direct/metaspace/thread memory, and other RSS contributors before assigning root cause.

**Exercise 5 — Metric:** If logs record 1.2 seconds total stop-the-world pause over a 60-second measurement window (excluding overlapping subphases), what is the pause ratio?  
**Answer:** `1.2 / 60 × 100% = 2%`. This differs from `gcCountDelta` and does not replace request p99 measurements.

## Reference Documentation (Current APIs and Guides)

- [Oracle JDK 25 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): GC concepts, pause goals, and G1 behavior under allocation pressure.
- [Oracle JDK 25 — `java` launcher options / Unified Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xlog` syntax, GC log rotation, heap sizing, and `MaxRAMPercentage`.
- [Oracle JDK 25 — `jcmd`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): diagnostic commands and JFR.start/JFR.dump/JFR.stop.
- [Oracle JDK 25 — `jfr`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): inspecting and summarizing JFR files.
- [OpenJDK — G1 Tuning](https://ops.java/performance/jvm/articles/tuning-g1/): operating G1 on modern JVMs.
