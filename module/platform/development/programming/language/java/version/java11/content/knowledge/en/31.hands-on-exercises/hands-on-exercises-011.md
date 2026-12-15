# Hands-on: Measuring Allocation and Garbage Collector Impact Using Representative Workloads (Java 11+)

## 1. Practice Objective

**Problem:** Build a workload resembling how a real application allocates and retains objects, measure *allocation* (heap allocation volume), observe GC, and compare collector behavior while **holding workload characteristics constant**. The examples use APIs and tools still applicable on modern Java: Java 11+, `com.sun.management.ThreadMXBean`, GC unified logging, and Java Flight Recorder (JFR).

After completing this exercise, you will be able to:

1. Distinguish **allocation rate**, **live set**, heap used, and GC pause.
2. Characterize a workload by request size, frequency, short-lived objects, and long-lived retained data.
3. Measure bytes/request, MiB/s, throughput, p50/p95/p99 latency, and collector activity.
4. Run G1/Parallel GC experiments with identical heap and workload settings, while recognizing unfair comparisons.
5. Use GC logs/JFR to spot events likely contributing to latency spikes and make SLO-driven decisions.

**Limitations:** The example simulates **a single worker processing requests sequentially** with cached data. It produces a controlled test load, but does not accurately reflect multi-threaded services, I/O, networking, queues, and production traffic. To reason about production, calibrate workload characteristics from application logs/traces/metrics and measure in an equivalent environment.

## 2. Metrics That Must Be Measured Accurately

| Metric | What it reflects | How to measure or observe |
| --- | --- | --- |
| **Allocation rate (MiB/s)** | Newly allocated heap bytes per second, **including objects that die immediately** | JMX `ThreadMXBean` in the example; JFR/profiler for deeper breakdown |
| **Allocated bytes/request** | Newly allocated bytes divided by completed requests | Delta allocation / `requests` |
| **Live set** | Objects still referenced that GC must preserve | Fixed cache in the example; heap profiles/GC logs in real systems |
| **Heap used** | Heap capacity currently occupied at a point in time; not equal to total allocated bytes | GC logs/heap metrics |
| **Actual throughput** | Completed requests / elapsed time | `actual_rps` |
| **Latency p50/p95/p99** | Percentiles of single-request processing time | `System.nanoTime()` around `request(...)`; excludes queue/network |
| **GC pause** | Time the application is stopped for a GC/safepoint phase | GC unified log/JFR, inspecting pause distribution and max |
| **JMX GC count/time** | Collection count and GC time reported by the JVM | `GarbageCollectorMXBean`; secondary signal, does not replace pause timeline |
| **CPU, RSS, memory limit** | Resource constraints that can alter GC and throughput | OS/container monitoring, JVM flags |

For instance, a request that allocates an 8 KiB array and immediately drops it **still allocated** 8 KiB even though GC can later reclaim that heap space. Conversely, a cache retaining arrays across requests grows the live set. Reducing allocation can ease GC pressure, yet does not guarantee lower p99 if the bottleneck lies in I/O or locks.

**JMX limitations here:** The program uses `com.sun.management.ThreadMXBean.getThreadAllocatedBytes(long[])` and the IDs of **live platform threads** at each snapshot. The delta is an **allocation estimate** that may include background threads, miss threads that terminated between snapshots, and exclude native allocations or virtual threads on newer JDKs. A JVM may return `-1` if unsupported. Do not treat this as the exact allocation total of a multi-threaded service; corroborate with JFR, profilers, and runtime metrics.

## 3. What Makes a Workload "Representative"?

Before running benchmarks, know what your real application exhibits:

- **RPS:** average, peak, burst, temporal distribution, and rejection rate. Target RPS is only the **load generator's requested rate**; always verify actual achieved RPS.
- **Payloads:** p50/p95 sizes, mix of large vs. small requests, parse/serialize stages, and allocations of buffers/strings/copies.
- **Object lifetimes:** request-scoped temporaries, request contexts, caches, sessions, queues, indices, and data surviving across multiple collections.
- **Concurrency and dependencies:** threads/connections, blocking I/O, data queries, contention. A single-threaded sample load does not capture all of these factors.
- **Resource limits and SLOs:** JVM/JDK, CPU count, memory limit, heap, end-to-end p99, minimum throughput, maximum acceptable pause.

Never copy sensitive user data directly into benchmarks. Extract distributions and replay anonymized data instead.

The sample program simulates each request allocating a payload array, filling it, computing a CRC32 checksum, and building a UTF-8 response. A cache of 8 KiB blocks resides in the heap; every 8 requests, one block is replaced to create longer-lived objects. The program accepts five arguments:

| Parameter | Experiment value | Meaning |
| --- | ---: | --- |
| `warmupSec` | 10 | Warmup seconds for class loading/JIT and heap state |
| `measureSec` | 60 | Actual measurement duration in seconds |
| `targetRps` | 400 | Target pace; verify against `actual_rps` |
| `payloadBytes` | 8192 | Payload bytes allocated per request |
| `retainedMiB` | 32 | Approximate MiB of long-lived cache data (excluding object headers/references) |

Cache size is a **separate variable** from allocation rate; cache churn rate and request volume also matter. Total heap also holds responses, temporary objects, stack metadata, and runtime structures, so `retainedMiB=32` does not mean heap used equals exactly 32 MiB.

## 4. Compilable and Runnable Java 11+ Example

Create **`GcWorkload.java`** exactly as shown below. The program uses supported Java 11 APIs and never calls `System.gc()`:

~~~java
import com.sun.management.ThreadMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.locks.LockSupport;
import java.util.zip.CRC32;

public final class GcWorkload {
    private static final int CACHE_BLOCK = 8 * 1024;
    private static final int MAX_SAMPLES = 50_000;
    private static volatile byte[] lastResponse;
    private static volatile long lastChecksum;
    private static byte[][] cache;
    private static int cacheCursor;
    private static long requestId;

    private static final class Phase {
        long operations;
        long elapsedNanos;
        long missedSlots;
        long allocatedBytes;
        long collections;
        long collectionTimeMs;
        long[] latencySamples;
        int sampleCount;
    }

    public static void main(String[] args) {
        if (args.length != 5) {
            System.err.println("Usage: java GcWorkload "
                    + "<warmupSec> <measureSec> <targetRps> "
                    + "<payloadBytes> <retainedMiB>");
            System.exit(2);
        }

        int warmupSec = Integer.parseInt(args[0]);
        int measureSec = Integer.parseInt(args[1]);
        int targetRps = Integer.parseInt(args[2]);
        int payloadBytes = Integer.parseInt(args[3]);
        int retainedMiB = Integer.parseInt(args[4]);

        if (warmupSec < 1 || measureSec < 1 || targetRps < 1
                || targetRps > 100_000 || payloadBytes < 64
                || payloadBytes > 1024 * 1024
                || retainedMiB < 0 || retainedMiB > 1024) {
            throw new IllegalArgumentException("Invalid workload parameters");
        }

        int slots = (int) (((long) retainedMiB * 1024 * 1024
                + CACHE_BLOCK - 1) / CACHE_BLOCK);
        cache = new byte[slots][];
        for (int i = 0; i < slots; i++) {
            cache[i] = new byte[CACHE_BLOCK];
            cache[i][0] = (byte) i;
        }

        ThreadMXBean allocationBean = allocationBean();
        System.out.printf(Locale.ROOT,
                "java=%s processors=%d collectors=%s%n",
                System.getProperty("java.runtime.version"),
                Runtime.getRuntime().availableProcessors(),
                collectorNames());
        System.out.printf(Locale.ROOT,
                "target_rps=%d payload_bytes=%d retained_mib=%d%n",
                targetRps, payloadBytes, retainedMiB);

        runPhase(warmupSec, targetRps, payloadBytes, allocationBean, false);
        System.out.println("warmup=complete");

        Phase measured = runPhase(
                measureSec, targetRps, payloadBytes, allocationBean, true);
        print(measured);
        System.out.println("sink_checksum=" + lastChecksum);
    }

    private static ThreadMXBean allocationBean() {
        java.lang.management.ThreadMXBean base =
                ManagementFactory.getThreadMXBean();
        if (!(base instanceof ThreadMXBean)) {
            return null;
        }
        ThreadMXBean extension = (ThreadMXBean) base;
        try {
            if (!extension.isThreadAllocatedMemorySupported()) {
                return null;
            }
            if (!extension.isThreadAllocatedMemoryEnabled()) {
                extension.setThreadAllocatedMemoryEnabled(true);
            }
            return extension;
        } catch (SecurityException | UnsupportedOperationException ex) {
            return null;
        }
    }

    private static void request(int payloadBytes) {
        long id = ++requestId;

        // Short-lived: simulates parsing data, computing checksum, and building response.
        byte[] payload = new byte[payloadBytes];
        Arrays.fill(payload, (byte) (id & 0xff));
        CRC32 crc = new CRC32();
        crc.update(payload, 0, payload.length);
        byte[] response = ("id=" + id + ";crc=" + crc.getValue())
                .getBytes(StandardCharsets.UTF_8);

        // Longer-lived: nearly fixed-size cache buffer,
        // replacing one slot every 8 requests.
        if (cache.length != 0 && (id & 7) == 0) {
            byte[] cached = Arrays.copyOf(payload, CACHE_BLOCK);
            cache[cacheCursor] = cached;
            cacheCursor = (cacheCursor + 1) % cache.length;
        }

        lastResponse = response; // Keeps results observable to prevent dead-code elimination.
        lastChecksum = crc.getValue() ^ response.length;
    }

    private static Phase runPhase(int seconds, int targetRps,
                                  int payloadBytes, ThreadMXBean allocationBean,
                                  boolean record) {
        Phase p = new Phase();
        long expected = (long) seconds * targetRps;
        long stride = Math.max(1L,
                (expected + MAX_SAMPLES - 1) / MAX_SAMPLES);
        int capacity = (int) Math.min(MAX_SAMPLES,
                (expected + stride - 1) / stride);
        p.latencySamples = record ? new long[capacity] : new long[0];

        long allocatedBefore = allocatedNow(allocationBean);
        long gcCountBefore = gcCount();
        long gcTimeBefore = gcTimeMs();
        long started = System.nanoTime();
        long deadline = started + seconds * 1_000_000_000L;
        long period = Math.max(1L, 1_000_000_000L / targetRps);
        long next = started;

        while (true) {
            long now = System.nanoTime();
            if (now >= deadline) {
                break;
            }
            if (now < next) {
                LockSupport.parkNanos(Math.min(next - now, 1_000_000L));
                continue;
            }
            if (now - next >= period) {
                p.missedSlots += (now - next) / period;
                next = now;
            }
            long operationStart = System.nanoTime();
            request(payloadBytes);
            long operationNanos = System.nanoTime() - operationStart;
            if (record && p.operations % stride == 0
                    && p.sampleCount < p.latencySamples.length) {
                p.latencySamples[p.sampleCount++] = operationNanos;
            }
            p.operations++;
            next += period;
        }

        p.elapsedNanos = System.nanoTime() - started;
        long allocatedAfter = allocatedNow(allocationBean);
        long gcCountAfter = gcCount();
        long gcTimeAfter = gcTimeMs();
        p.allocatedBytes = difference(allocatedBefore, allocatedAfter);
        p.collections = difference(gcCountBefore, gcCountAfter);
        p.collectionTimeMs = difference(gcTimeBefore, gcTimeAfter);
        return p;
    }

    private static long allocatedNow(ThreadMXBean bean) {
        if (bean == null) {
            return -1;
        }
        long[] ids = ManagementFactory.getThreadMXBean().getAllThreadIds();
        long[] amounts = bean.getThreadAllocatedBytes(ids);
        long total = 0;
        boolean supported = false;
        for (long amount : amounts) {
            if (amount >= 0) {
                total += amount;
                supported = true;
            }
        }
        return supported ? total : -1;
    }

    private static long gcCount() {
        long total = 0;
        boolean supported = false;
        for (GarbageCollectorMXBean bean
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            long n = bean.getCollectionCount();
            if (n >= 0) {
                total += n;
                supported = true;
            }
        }
        return supported ? total : -1;
    }

    private static long gcTimeMs() {
        long total = 0;
        boolean supported = false;
        for (GarbageCollectorMXBean bean
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            long n = bean.getCollectionTime();
            if (n >= 0) {
                total += n;
                supported = true;
            }
        }
        return supported ? total : -1;
    }

    private static long difference(long before, long after) {
        return before < 0 || after < 0 ? -1 : after - before;
    }

    private static String collectorNames() {
        StringBuilder names = new StringBuilder();
        for (GarbageCollectorMXBean bean
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            if (names.length() > 0) {
                names.append(", ");
            }
            names.append(bean.getName());
        }
        return names.toString();
    }

    private static double percentileMs(long[] sorted, double fraction) {
        int index = Math.max(0,
                (int) Math.ceil(sorted.length * fraction) - 1);
        return sorted[index] / 1_000_000.0;
    }

    private static void print(Phase p) {
        double elapsedSec = p.elapsedNanos / 1_000_000_000.0;
        System.out.printf(Locale.ROOT,
                "requests=%d elapsed_sec=%.3f actual_rps=%.1f missed_slots=%d%n",
                p.operations, elapsedSec, p.operations / elapsedSec,
                p.missedSlots);

        if (p.sampleCount != 0) {
            long[] sorted = Arrays.copyOf(p.latencySamples, p.sampleCount);
            Arrays.sort(sorted);
            System.out.printf(Locale.ROOT,
                    "latency_samples=%d p50_ms=%.3f p95_ms=%.3f p99_ms=%.3f%n",
                    p.sampleCount, percentileMs(sorted, 0.50),
                    percentileMs(sorted, 0.95),
                    percentileMs(sorted, 0.99));
        }

        if (p.allocatedBytes >= 0 && p.operations > 0) {
            System.out.printf(Locale.ROOT,
                    "allocated_mib_per_sec=%.2f allocated_bytes_per_request=%.1f%n",
                    p.allocatedBytes / 1_048_576.0 / elapsedSec,
                    (double) p.allocatedBytes / p.operations);
        } else {
            System.out.println("allocation=unavailable_on_this_jvm");
        }

        System.out.printf(Locale.ROOT,
                "gc_collections=%d gc_collection_time_ms=%d%n",
                p.collections, p.collectionTimeMs);
    }
}
~~~

### Analyzing the Measurement Mechanisms in Code

- **Warmup separated from measurement:** `runPhase` executes twice. Warmup runs before reading measurement-phase numbers; in real applications, verify that JIT, caches, and live set have stabilized.
- **Allocation:** before/after the measurement phase, `getAllThreadIds()` lists live platform threads and `getThreadAllocatedBytes(long[])` retrieves estimated allocated bytes. It takes the delta between totals; if unsupported, the program prints `allocation=unavailable_on_this_jvm`. In a single-worker workload, the figure is useful for observing changes; in complex multi-threaded services, numbers should be verified with a profiler.
- **Latency:** times the `request` call from start to finish, samples evenly up to 50,000 requests, sorts samples, and computes percentiles. This is local **service time**, not end-to-end request latency. With only a few dozen samples, p99 is highly unstable.
- **Pacing:** `LockSupport.parkNanos` yields CPU until the next scheduled slot. Timer resolution and OS/container scheduling (especially on Windows or containers) may prevent reaching `target_rps`. `missed_slots` approximates late/skipped slots. For slow requests, the program skips missed ticks rather than bursting to catch up indefinitely.
- **Preventing JIT elimination:** the final response is stored in `lastResponse` (volatile) and the checksum in `lastChecksum`. Even so, micro/synthetic measurements remain subject to JIT, CPU, and JVM-version-specific optimizations.
- **GC time/count:** `GarbageCollectorMXBean` is strictly a secondary signal. Especially with concurrent collectors, JMX collection time does not necessarily equal application stop-the-world pause time. To inspect pause durations, check `-Xlog`/JFR.
- **Non-fixed output:** actual RPS, allocation, and percentiles depend on hardware, collector, JVM, load, and OS. No single numeric stdout applies across all machines.

## 5. Running an Experiment Comparing G1 and Parallel GC

Use JDK 11+ and run in the directory containing `GcWorkload.java`:

~~~bash
javac --release 11 GcWorkload.java
~~~

**Run A — G1**, fixed 128 MiB heap:

~~~bash
java -Xms128m -Xmx128m -XX:+UseG1GC "-Xlog:gc*,safepoint:file=g1-gc.log:uptime,level,tags" GcWorkload 10 60 400 8192 32
~~~

**Run B — Parallel GC**, keeping the same heap and five parameters:

~~~bash
java -Xms128m -Xmx128m -XX:+UseParallelGC "-Xlog:gc*,safepoint:file=parallel-gc.log:uptime,level,tags" GcWorkload 10 60 400 8192 32
~~~

Both G1 and Parallel are still-supported HotSpot collectors. G1 is designed to balance throughput with pause times; Parallel typically favors throughput. These are design goals, **not guarantees** that one collector wins on every workload. In many server-class configurations G1 is the default, though explicit flags should be used when comparing.

`-Xms128m` and `-Xmx128m` keep initial and maximum heap equal; switching collectors is the primary experimental variable. Changing heap size or live set turns it into **a different experiment**. On machines with less RAM/CPU, pick lower values while keeping them identical across runs.

`-Xlog:gc*,safepoint` is unified logging since Java 9 and remains current. Avoid legacy deprecated/replaced GC logging flags like `-Xloggc` or `-XX:+PrintGCDetails` in new benchmark scripts. The log file can contain warmup events, so align by `uptime` when analyzing the measurement phase.

The program prints the following fields, with **actual values varying by environment**:

~~~text
java=... processors=... collectors=...
target_rps=... payload_bytes=... retained_mib=...
warmup=complete
requests=... elapsed_sec=... actual_rps=... missed_slots=...
latency_samples=... p50_ms=... p95_ms=... p99_ms=...
allocated_mib_per_sec=... allocated_bytes_per_request=...
gc_collections=... gc_collection_time_ms=...
sink_checksum=...
~~~

If the JVM does not support JMX allocation tracking, the program prints `allocation=unavailable_on_this_jvm` instead of the two allocation fields. The source code has been verified to compile with `javac --release 11` and run on a real JDK; numeric outputs cannot be predicted accurately without running on your machine.

### Minimum Conditions for a Fair Comparison

1. **Same machine and JDK build:** identical vendor/version/build, visible CPUs, heap, container memory limit, object sizes, cache, duration, and logging configuration.
2. **Same executed load:** inspect `actual_rps` and `missed_slots`. If target is 2500 RPS but scheduling limits actual execution to 700 RPS, do not claim a 2500 RPS test; lower the target or use a proper load generator.
3. **Adequate warmup and duration:** measure long enough to observe multiple collections; rare pauses require longer runs. Repeat across **multiple independent processes** per collector (e.g., 5 runs), alternate A/B order, and report medians plus variance.
4. **Monitor environment:** CPU utilization, throttling, swap, heap after GC, RSS, disk/log I/O speed, and verify no OOMs or abnormal thread blocking occurred.
5. **Do not force GC:** calling `System.gc()` in a measurement loop distorts allocation/collection patterns and invalidates conclusions. Do not shrink the heap solely to "force GC to show up" and extrapolate directly to production.
6. **Measure end-to-end latency separately:** if the target system is an HTTP service, drive load from a client and track response times, queues, and error rates; this code measures only single-worker processing time.

## 6. Analyzing Allocation and GC Effects

**Step 1 — Verify load before looking at the collector.** Record `target_rps`, `actual_rps`, `missed_slots`, and CPU. If RPS is not met, the two runs may be operating at different load points. Higher RPS usually raises MiB/s allocation even when bytes/request stays roughly constant.

**Step 2 — Analyze allocated bytes/request and live set separately.** Changing payload from 8 KiB to 16 KiB generally increases bytes/request; that alone does not tell you how many bytes survive GC. Increasing cache from 16 MiB to 64 MiB can grow the old/live set even with identical request shapes. Cross-check with post-GC heap, GC logs, or heap profiles as needed.

**Step 3 — Inspect real pauses in logs/JFR.** Look for `Pause ...` events, durations, heap regions before/after collection, Full GCs, and concurrent phases. Detailed log lines sharing the same GC ID are not separate collections. Collect pause counts, p95/p99, and max pause; with very few events, percentiles carry little statistical meaning.

**Step 4 — Correlate timelines with request latency.** When service-time p99 spikes, check whether the corresponding timestamp shows a GC pause, CPU throttling, lock contention, or I/O stall. Also track client-side end-to-end p99. Correlation does not automatically prove causation, but narrows down where to profile.

**Step 5 — Compare against SLOs.** A collector with higher average throughput whose p99 pauses breach bounds may be unsuitable for a low-latency service. A collector with short pauses but higher CPU overhead that misses target RPS may also be unsuitable. There is no universal winner: evaluate latency, error rate, throughput, memory, and CPU together.

### Why Is JMX GC Collection Time Only a Secondary Signal?

`gc_collection_time_ms` is the delta of `getCollectionTime()` across the JVM's GC MXBeans. It is not guaranteed to equal total **stop-the-world pause** time, because concurrent collectors and individual MXBean accounting differ. The ratio `gc_collection_time_ms / elapsed_ms` is not a reliable downtime percentage on every JVM. **GC logs/JFR are the right source for true pause distributions**, whereas JMX helps track coarse trends.

## 7. Using Java Flight Recorder (JFR) to Dig Deeper

JFR is built into Java 11 and remains a current tool on newer JDKs. Example capturing a G1 recording with the same workload:

~~~bash
java -Xms128m -Xmx128m -XX:+UseG1GC "-XX:StartFlightRecording=filename=g1.jfr,dumponexit=true,settings=profile" GcWorkload 10 60 400 8192 32
~~~

Inspect using the `jfr` CLI bundled in the JDK:

~~~bash
jfr summary g1.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause g1.jfr
~~~

Open `g1.jfr` in **Java Mission Control (JMC)** to view the GC timeline, CPU, allocation samples, and stack traces of recorded events. JFR may sample allocations; do not treat sample event counts as exact object totals or extrapolate absolute bytes/request without accounting for sampling methodology and recording settings.

When comparing collectors using recordings, enable identical `settings` on both runs because JFR carries overhead. You can use a profiler to pinpoint allocation stacks in real code (parsers, string concatenation, serialization, boxing) and reduce object churn before tuning collector flags.

## 8. Extension Exercises

1. **Vary allocation intensity:** run `payloadBytes=8192` and then `16384`; keep `retainedMiB=32`, RPS/heap/collector fixed, and compare bytes/request, actual RPS, GC count, and pauses.
2. **Vary live set:** hold payload constant, run `retainedMiB=16` and then `64`. Compare post-GC heap, frequency, and pauses. If OOM occurs, note the heap limit in the experiment, reduce live set, or start a new sizing experiment.
3. **Vary RPS:** test 200, 400, 800. Use only levels where `actual_rps` closely tracks target; if `missed_slots` is high, adjust the load generator or lower RPS.
4. **Observe another collector on a suitable JDK:** if your environment supports it, test another modern collector choice in a separate experiment; always check JDK version and actual support rather than assuming newer JDK flags work on Java 11.
5. **Apply to a real application:** capture payload, concurrency, and retention distributions from your app; drive load with anonymized data, observe JFR/GC logs on the server JVM and latency from the client. Assess representativeness before tuning collector/heap settings.

## 9. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Very short benchmark run | Class loading, JIT, CPU scheduling overshadow GC | Warm up, measure longer, run multiple processes |
| Checking only target RPS | When scheduler lags, actual load is much lower | Compare `actual_rps`, `missed_slots`, and CPU |
| Judging pauses solely by GC count | Count reveals neither duration nor max pause | Inspect pause events in GC logs/JFR |
| Assuming allocated MiB = live heap MiB | Short-lived objects die very quickly | Measure allocation and retained heap separately |
| Confusing service time with end-to-end | Ignores queueing, network, downstream | Measure latency at client/ingress |
| Treating JMX total as exact across all threads | Exited threads, virtual threads, native memory are missed | Supplement with JFR/profilers/metrics |
| Enabling profiler on only one configuration | Measurement overhead skews A/B comparison | Enable identical settings on both runs |
| Adding `System.gc()` to "normalize" | Triggers unnatural forced collections | Let collectors respond naturally to workload |
| Changing heap, collector, and RPS at once | Cannot isolate cause of change | Change one variable or controlled group at a time |
| Drawing conclusions from a single run | Run-to-run variance, JIT, and GC noise | Repeat runs, alternate order, compare distributions |
| Using legacy GC log flags | Deprecated flags or altered behavior | Use current unified `-Xlog` |

## 10. Acceptance Criteria for Results

An exercise report should document: JDK vendor/build and collector, CPU/RAM/container specs, `-Xms/-Xmx` heap, load parameters, warmup/measure seconds, **target and actual RPS**, bytes/request, MiB/s (noting JMX limitations), p95/p99 service time, GC pause p95/max from logs/JFR, run count, variance, and an SLO-backed conclusion. When data is insufficient or the workload is not representative, state what is missing instead of making absolute claims.

## 11. Official Reference Documentation

- [Available Collectors — Oracle Java 25](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html): currently supported collectors and selection criteria.
- [Java launcher — Java 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xlog`, collector flags, `-XX:StartFlightRecording`.
- [ThreadMXBean — Java 11](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): `getThreadAllocatedBytes`, support status, and allocation measurement.
- [GarbageCollectorMXBean — Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): meaning of collection count and collection time.
- [Java Flight Recorder API — Java 25](https://docs.oracle.com/en/java/javase/25/jfapi/index.html): recording and analyzing runtime events.

**Technical takeaway:** durable knowledge lies in constructing representative workloads, preserving fair comparison conditions, and accurately measuring allocation and GC pause distributions. No single collector fits every application; data measured on your target JDK and realistic workload dictates the choice.