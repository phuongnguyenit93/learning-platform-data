# Measuring Throughput, Latency, Pause Times, and Allocation Distribution When Evaluating G1 and NUMA

## Objectives and Scope

When evaluating the **Garbage-First Garbage Collector (G1 GC)** on a machine with **Non-Uniform Memory Access (NUMA)**, a single "ran faster" measurement is not enough to claim a configuration is better. A change can raise operations completed per second while worsening tail latency; reduce GC count while making individual pauses longer; or increase memory residing on a local NUMA node without improving service response time.

This lesson focuses squarely on four groups of metrics:

1. **Throughput:** the amount of useful work completed per second, along with the associated GC cost.
2. **Latency:** the distribution of time to complete an operation or request, especially p95/p99, not just the mean.
3. **GC pause:** the count, total time, percentiles, and peaks of *stop-the-world* (STW) pauses.
4. **Allocation distribution:** objects allocated by size, class, call stack, thread, and—when real NUMA is present—memory placement by node.

You will build a Java 17+ program that measures a synthetic workload, collects GC logs using **Unified Logging**, uses **Java Flight Recorder (JFR)** to observe allocations, and compares `-XX:-UseNUMA` with `-XX:+UseNUMA` on suitable hardware. Equally important is distinguishing **application metrics**, **GC statistics**, **JFR sampling data**, and **OS-reported memory page statistics**.

**Special Note on currency:** G1 and NUMA-aware allocation support were introduced into G1 in Java 14 (JEP 345) and remain relevant in modern JDKs. The code and hands-on commands use **JDK 17 or later**, `-Xlog`, JFR, and currently supported APIs; obsolete GC logging flags from earlier JDK generations are not used.

## 1. Context: How G1 Manages Memory and What NUMA Affects

G1 divides the Java heap into **regions**, collecting the young generation and portions of the old generation by region groups while performing some concurrent work. G1 aims to **balance throughput with controllable pause durations**, rather than guaranteeing every pause stays below a fixed number of milliseconds.

NUMA is an architecture in which a CPU typically accesses RAM on the **same node** faster than RAM on **another node**. On multi-socket/multi-NUMA-node machines, application threads or GC threads may have to read/write "remote" memory. Access latency and bandwidth can depend on the node, CPU/memory assignment policies, cgroups, VM/container setup, and OS behavior.

JEP 345 added **NUMA-aware memory allocation for G1**. The key optimization direction is improving allocation locality in the **young generation**; you should not generalize that all old/humongous regions or every application access is "hard-pinned" to one node. Specific mechanisms may evolve across HotSpot releases.

### When Does NUMA Matter?

- **Worth measuring:** a real machine with at least two NUMA nodes having usable memory; a workload large enough or parallel enough to generate cross-node memory traffic.
- **Rarely meaningful:** laptops, VMs exposing only one node, containers masking topology, tiny workloads, or execution dominated by I/O without heap pressure.
- **No guaranteed benefit:** `-XX:+UseNUMA` is a setting that must be **benchmarked on the target system**, not an unconditional "speedup switch."

**Check the platform before concluding:** On Linux, utilities such as `numactl --hardware` and `numastat` help identify topology and memory page distribution. They are **not** distributed as part of Java SE. When running a JVM in a container, verify CPU/memory bindings and how many nodes the process actually sees; do not rely solely on overall host topology.

## 2. Four Metric Groups That Cannot Substitute for One Another

| Metric | Question Answered | Good Data Source | Units/Notes |
| --- | --- | --- | --- |
| Throughput | How many valid requests/operations succeed per second? | Load generator or business metrics | requests/s or ops/s |
| Latency | How long does an operation/request take to finish? | Per-request timers, tracing, histograms | ms; p50/p95/p99/p99.9 |
| GC pause | How long does the JVM pause application threads for GC? | `-Xlog:gc*`, JFR GC pause events | ms; count, sum, p95/p99/max |
| Allocation | How many objects/bytes does the app produce and from where? | JFR allocation samples, profiler, instrumented workload | bytes/s; distribution by class/size/stack/thread |
| Memory locality | Which NUMA node do memory pages tend to reside on? | OS `numastat -p`, perf/NUMA tracing | pages/MB per node; **not an object allocation count** |
| GC CPU/overhead | How much CPU or time does GC consume? | GC log `gc+cpu`, OS CPU metrics | CPU time, wall time; not identical to STW pauses |

**Avoid a common mistake:** GC pause does not equal request latency. A request can be slow due to databases, locks, networking, or scheduling even when the GC log has no long pauses. Conversely, throughput may look stable while some requests suffer severe p99 tails during GC pauses.

## 3. Measuring Throughput — Useful Work per Unit of Time

Basic formula:

```text
Throughput (ops/s) = completed operations / measured wall-clock time (seconds)
```

For web services, count only **valid completed requests**; record status codes, errors, and timeouts separately. For internal CPU/memory benchmarks, count the operations the test actually performed.

**Illustrative numbers, not actual measurements:**

- Baseline: 120,000 ops completed in 10 seconds → `12,000 ops/s`.
- NUMA enabled: 126,000 ops in 10 seconds → `12,600 ops/s`.
- Observed difference: `(12,600 / 12,000 - 1) × 100% = +5%`.

One run is not enough basis to conclude NUMA is better: inspect **variance across runs, CPU load, GC pauses, latency SLOs, and the environment**. A small difference may simply be noise from JIT warmup, thermal throttling, or other processes.

**Application throughput is not `100% - GC pause share`.** G1 also incurs concurrent work, card barriers, remembered sets, object copying, and memory overhead; throughput depends on the entire program.

## 4. Measuring Latency — Look at the Distribution Instead of Just the Mean

Suppose `tStart` and `tEnd` are two timestamps taken with `System.nanoTime()` in the same JVM:

```java
long begin = System.nanoTime();
performOneOperation();
long elapsedNs = System.nanoTime() - begin;
```

This snippet is **illustrative code inside a method**, where `performOneOperation()` is the real application operation defined by the learner.

Distinguish:

- **Mean:** arithmetic average, which can mask rare slow events.
- **p50:** half of observations are at or below this threshold (depending on the chosen percentile method).
- **p95/p99:** critical for SLOs/tail latency; requires a sufficient sample count.
- **Max:** helps detect spikes, though very sensitive to a single scheduling event or background load.
- **End-to-end:** measured from when the system **receives the request** to when the response is ready, including queueing, downstream calls, locks, and GC.
- **Micro-operation latency:** measures an internal operation like `new byte[]`; must **not** be labeled as web service latency.

When measuring very short durations, `System.nanoTime()` itself and instrumentation add overhead. Warmup, large sample counts, balanced sampling, and clear reporting of measurement scope are required.

Do not deduce "G1 achieved 10 ms p99" merely from setting `-XX:MaxGCPauseMillis=10`: that is a **GC pause tuning target, not a hard deadline** and not a request latency target.

## 5. Measuring GC Pauses — Distinguishing STW from Other GC Time

G1 performs STW pauses such as young/mixed pauses, remark/cleanup, and potentially Full GCs. Other GC work is concurrent. Therefore:

- **GC pause duration:** how long the JVM pauses application threads in a single pause; analyze from specific events/logs.
- **Total STW pause time:** sum of STW intervals in the measurement window; a metric reflecting service interruption.
- **Pause ratio:** `sum(STW pause duration) / elapsed wall-clock × 100%`, used as a description of paused time, not a formula to derive throughput.
- **GC CPU user/sys/real:** `User` can exceed `Real` because GC workers run in parallel; `Real` is closer to wall time for the reported activity, yet is not a request latency metric.
- **MXBean collection time:** an aggregate/coarse metric provided by the JVM, which **should not be treated as identical to exact total STW GC pauses**.

Read lines like the following from a GC log (**structural example only; numbers vary by JVM**):

```text
[2.123s][info][gc] GC(4) Pause Young (Normal) (G1 Evacuation Pause) ... 6.214ms
[4.211s][info][gc] GC(5) Pause Young (Mixed) (G1 Evacuation Pause) ... 12.074ms
[7.102s][info][gc] GC(6) Pause Full (...) ... 134.892ms
```

From `Pause` and the duration figure, group by collection type and compute count, sum, p95, p99, and max within the **exact benchmark window**. Do not mix in GCs that occurred before warmup or after the measurement period if comparing steady state.

With a small sample size, p99 can be close to max and unstable. Collect enough pauses/runs or report percentiles alongside sample counts instead of presenting false precision.

## 6. Measuring Allocation Distribution — Object Size Is Not NUMA Placement

This area causes much confusion because **allocation distribution** has multiple meanings.

### 6.1. Distribution by Requested Size

If a workload intentionally creates arrays of `byte[256]`, `byte[1024]`, `byte[8192]`, and `byte[16384]`, code can **count allocation operations per bucket**.

```text
Bucket        Count      Requested Payload
256 bytes      70%       70 × 256
1024 bytes     20%       20 × 1024
8192 bytes      9%        9 × 8192
16384 bytes     1%        1 × 16384
```

These ratios are **example distributions defined by the workload**. In particular, `requestedPayloadBytes = count × array size` is **not** total allocated Java heap bytes: array headers, padding/alignment, TLABs, scalar replacement, JIT, JFR/profiler overhead, and auxiliary objects can make actual heap usage different.

Counting by **object count** versus **bytes** often yields different rankings: huge numbers of small objects can dominate count while accounting for fewer bytes than a smaller group of large objects.

### 6.2. Distribution by Class/Call Stack/Thread Using JFR

JFR provides events/capabilities such as `jdk.ObjectAllocationSample` to sample object allocation pressure (on supporting JVMs). Analyze by:

- `objectClass`: type of object allocated.
- Sample `weight`: **estimated weight**, used when aggregating allocation pressure distribution; not the exact size of the sampled object.
- Stack trace: code site producing the allocation.
- Thread: work group responsible for allocating.

**Do not count JFR allocation samples and claim that is the total number of objects allocated.** Sampling has bias and rate limits; comparisons must use consistent sampling configurations.

### 6.3. Distribution by NUMA Node Using the OS

`numastat -p <PID>` on Linux reports **memory page distribution** of a process by NUMA node; `numactl --hardware` describes topology. Distinguish:

- This is **not** the number of Java objects allocated per node.
- OS numbers can include the Java heap, metadata, code cache, native allocations, stacks, and other memory mappings.
- "Many pages on node 0" **does not automatically mean** good local access: check which node threads run on, CPU affinity, remote accesses, page migration, and kernel policies.
- Identical total memory placement can yield very different latencies if threads migrate nodes frequently.

Thus, to know **whether G1/NUMA helps**, combine app throughput/latency, GC pauses, JFR allocation patterns, **and** appropriate OS placement/remote-access counters. Do not rely solely on `numastat`.

## 7. Standalone Java 17+ Program: Generating Allocation Load, Measuring Throughput and Sampled Latency

This example creates a small workload **to learn measurement methodology**, not a benchmark reliable enough for production NUMA conclusions. Multiple worker threads continuously create arrays in a 70% small, 20% medium, 9% large, 1% very large distribution. The program:

- Counts completed operations and computes ops/s from wall-clock time.
- Samples one operation in every 127 operations via `System.nanoTime()`, then prints p50/p95/p99 of the **allocation-operation samples**, not request latency.
- Sums `requestedPayloadBytes` per size bucket without claiming it equals actual JVM allocation bytes.
- Takes the delta of `GarbageCollectorMXBean` collection count and approximate collection time; does **not** claim this is an STW percentile table.
- Bounds inputs (thread count and seconds) to avoid running indefinitely; retains recent arrays in a ring buffer to keep live data alongside allocations.

Create file **`G1NumaMetricsDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class G1NumaMetricsDemo {
    private static final int[] SIZES = {256, 1024, 8192, 16384};
    private static final int SAMPLE_LIMIT = 16000;

    private G1NumaMetricsDemo() {
    }

    private record Result(
            long operations,
            long requestedPayloadBytes,
            long[] counts,
            long[] samplesNs,
            int sampleCount,
            long checksum) {
    }

    private static int groupFor(long operation) {
        int v = (int) (operation % 100);
        return v < 70 ? 0 : v < 90 ? 1 : v < 99 ? 2 : 3;
    }

    private static Result runWorker(int seconds) {
        long[] counts = new long[SIZES.length];
        long[] samples = new long[SAMPLE_LIMIT];
        int sampleCount = 0;
        long operations = 0;
        long requestedBytes = 0;
        byte[][] recent = new byte[128][];
        long checksum = 0;

        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(seconds);

        while (System.nanoTime() < deadline) {
            int group = groupFor(operations);
            boolean sample = operations % 127 == 0
                    && sampleCount < SAMPLE_LIMIT;
            long started = sample ? System.nanoTime() : 0L;

            byte[] array = new byte[SIZES[group]];
            array[0] = (byte) group;
            array[array.length - 1] = (byte) operations;
            recent[(int) (operations & 127)] = array;

            checksum += (array[0] & 0xff)
                    + (array[array.length - 1] & 0xff);
            counts[group]++;
            requestedBytes += array.length;
            operations++;

            if (sample) {
                samples[sampleCount++] = System.nanoTime() - started;
            }
        }

        for (byte[] array : recent) {
            if (array != null) {
                checksum += array.length;
            }
        }
        return new Result(operations, requestedBytes,
                counts, samples, sampleCount, checksum);
    }

    private static long[] gcTotals() {
        long counts = 0;
        long millis = 0;
        boolean countAvailable = false;
        boolean timeAvailable = false;

        for (GarbageCollectorMXBean bean
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            long c = bean.getCollectionCount();
            long t = bean.getCollectionTime();
            if (c >= 0) {
                counts += c;
                countAvailable = true;
            }
            if (t >= 0) {
                millis += t;
                timeAvailable = true;
            }
        }

        return new long[] {
                countAvailable ? counts : -1,
                timeAvailable ? millis : -1
        };
    }

    private static long delta(long before, long after) {
        return before < 0 || after < 0 ? -1 : after - before;
    }

    private static double percentileMs(
            List<Long> sortedSamples, double percentile) {
        if (sortedSamples.isEmpty()) {
            return Double.NaN;
        }
        int index = (int) Math.ceil(
                percentile * sortedSamples.size()) - 1;
        return sortedSamples.get(Math.max(0, index)) / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 2) {
            throw new IllegalArgumentException(
                    "Usage: G1NumaMetricsDemo [threads] [seconds]");
        }

        int threads = args.length >= 1
                ? Integer.parseInt(args[0]) : 2;
        int seconds = args.length >= 2
                ? Integer.parseInt(args[1]) : 5;
        if (threads < 1 || threads > 16
                || seconds < 1 || seconds > 60) {
            throw new IllegalArgumentException(
                    "threads=1..16, seconds=1..60");
        }

        ExecutorService executor =
                Executors.newFixedThreadPool(threads);
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<Result>> futures = new ArrayList<>();
            for (int i = 0; i < threads; i++) {
                futures.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return runWorker(seconds);
                }));
            }

            ready.await();
            long[] before = gcTotals();
            long begin = System.nanoTime();
            start.countDown();

            long totalOps = 0;
            long totalPayloadBytes = 0;
            long checksum = 0;
            long[] buckets = new long[SIZES.length];
            List<Long> samples = new ArrayList<>();

            for (Future<Result> future : futures) {
                Result result = future.get();
                totalOps += result.operations();
                totalPayloadBytes += result.requestedPayloadBytes();
                checksum += result.checksum();

                for (int k = 0; k < SIZES.length; k++) {
                    buckets[k] += result.counts()[k];
                }
                for (int k = 0; k < result.sampleCount(); k++) {
                    samples.add(result.samplesNs()[k]);
                }
            }

            double wallSeconds =
                    (System.nanoTime() - begin) / 1_000_000_000.0;
            long[] after = gcTotals();
            Collections.sort(samples);

            System.out.println("threads=" + threads);
            System.out.println("secondsRequested=" + seconds);
            System.out.printf(Locale.ROOT,
                    "throughputOpsPerSecond=%.1f%n",
                    totalOps / wallSeconds);
            System.out.printf(Locale.ROOT,
                    "sampleLatencyMs p50=%.3f p95=%.3f p99=%.3f%n",
                    percentileMs(samples, 0.50),
                    percentileMs(samples, 0.95),
                    percentileMs(samples, 0.99));
            System.out.println("latencySamples=" + samples.size());
            System.out.println("gcCountDeltaApprox="
                    + delta(before[0], after[0]));
            System.out.println("gcCollectionTimeDeltaMsApprox="
                    + delta(before[1], after[1]));
            System.out.println("requestedPayloadBytes="
                    + totalPayloadBytes);
            System.out.println("sizeBytes,operations,payloadBytes");
            for (int k = 0; k < SIZES.length; k++) {
                System.out.println(SIZES[k] + "," + buckets[k]
                        + "," + buckets[k] * SIZES[k]);
            }
            System.out.println("checksum=" + checksum);
        } finally {
            executor.shutdownNow();
        }
    }
}
```

### Compile and Run

Use JDK 17+:

```bash
javac --release 17 G1NumaMetricsDemo.java
java -XX:+UseG1GC -Xms256m -Xmx256m G1NumaMetricsDemo 2 5
```

**Stdout shape on a successful run** (measured values vary by machine):

```text
threads=2
secondsRequested=5
throughputOpsPerSecond=<measured value>
sampleLatencyMs p50=<measured value> p95=<measured value> p99=<measured value>
latencySamples=<actual sample count>
gcCountDeltaApprox=<measured value or -1>
gcCollectionTimeDeltaMsApprox=<measured value or -1>
requestedPayloadBytes=<byte count>
sizeBytes,operations,payloadBytes
256,<count>,<byte count>
1024,<count>,<byte count>
8192,<count>,<byte count>
16384,<count>,<byte count>
checksum=<computed value>
```

The `<...>` placeholders in the **stdout illustration** describe runtime-generated output fields, not literal output or fabricated measurements. **You cannot predict exact** throughput, p99, GC count, sample count, and checksum before running on specific hardware. The lines `threads=2`, `secondsRequested=5`, and the CSV header are fixed for the sample command; the remaining values are measured at runtime.

### Limitations of the Demo

- `sampleLatencyMs` is the latency of **one sampled allocation and internal counter update**, not end-to-end request latency of a real application. Sampling every 127 operations avoids measuring every operation, yet still introduces overhead and sampling bias.
- `requestedPayloadBytes` sums only the **requested payload sizes** of arrays created by the demo itself, **excluding** headers/padding and other JVM objects. It does not match allocation byte counts estimated by profilers/JFR.
- `gcCollectionTimeDeltaMsApprox` relies on `GarbageCollectorMXBean`, which can be approximate or unsupported (returning `-1`). Do not treat this number as an STW pause p99 table; GC pause analysis must use GC logs/JFR.
- `System.nanoTime()` does not guarantee a measured operation is free from OS scheduler, safepoint, or JIT effects. Short run times and synthetic loads **cannot represent** production.
- Thread count and run duration are capped to prevent the benchmark from accidentally consuming resources too long. Production benchmarks require warmup, real workloads, multiple repetitions, and proper observability policies.

## 8. Enabling GC Unified Logging to Measure Pauses and G1 Behavior

**Do not** use flags like `-XX:+PrintGCDetails` or `-XX:+PrintGCTimeStamps` as the primary collection method in modern JDKs. The supported mechanism is **Unified Logging `-Xlog`**.

Example on Linux/macOS (JVM arguments precede the main class):

```bash
java -XX:+UseG1GC -Xms256m -Xmx256m \
  '-Xlog:gc*,safepoint:file=g1-%p.log:uptime,level,tags:filecount=5,filesize=20M' \
  G1NumaMetricsDemo 2 5
```

On Windows PowerShell, put **one command on a single line**:

```powershell
java -XX:+UseG1GC -Xms256m -Xmx256m '-Xlog:gc*,safepoint:file=g1-%p.log:uptime,level,tags:filecount=5,filesize=20M' G1NumaMetricsDemo 2 5
```

Explanation:

- `-XX:+UseG1GC`: explicitly selects G1 for cross-run comparison.
- `-Xms256m -Xmx256m`: keeps heap limits uniform in the example; **not** large enough for production NUMA testing.
- `gc*`: captures GC info, including relevant subtype tags at info level.
- `safepoint`: provides safepoint information, useful when spotting pauses not solely from GC.
- `file=g1-%p.log`: filename includes the JVM-substituted PID to avoid mixing logs across runs.
- `filecount` and `filesize`: bound file count and log size via rotation.
- `-Xlog:gc+phases=debug` can be enabled separately when analyzing which G1 phase consumes the most time; debug level adds more data and overhead.

`Pause Young` or `Pause Full` lines and their trailing duration are the source for **pause frequency and distribution** statistics. Do not treat every log line containing GC as a separate pause, because one GC ID can emit multiple lines for phases/cpu/heap.

### Recommendations When Analyzing Logs

1. Record start/end timestamps of the **workload window**; exclude warmup pauses when measuring steady state.
2. Extract only lines **describing STW pauses**; separate young/mixed/remark/cleanup/full.
3. Compute count, total, mean, p50, p95, p99, and max per pause type and across all pauses.
4. Inspect `gc+cpu` with `User`, `Sys`, and `Real` to distinguish CPU consumption, OS stalls, and wall time.
5. Inspect `gc+heap` (eden/survivor/old/humongous regions) and G1 region sizing to detect heap pressure.
6. Do not confuse concurrent phase durations with STW pauses; use explicit event/tag names.
7. Do not compare logs across JDK versions with overly brittle regexes; formats can change. For long-term automated analysis, use a parser or JFR event metadata compatible with your JDK version.

## 9. Enabling JFR to Inspect Allocation Distribution by Class and Call Stack

JFR is the official JDK tool suited for sampling JVM activity events without modifying all business code.

Run a test with JFR:

```bash
java -XX:+UseG1GC -Xms256m -Xmx256m \
  '-XX:StartFlightRecording=settings=profile,filename=g1-profile.jfr,dumponexit=true' \
  G1NumaMetricsDemo 2 5
```

On Windows PowerShell, place the arguments on a single line; quoting differs by shell, while JVM option contents stay the same.

After the JVM exits and the JFR file is created, inspect metadata/events:

```bash
jfr summary g1-profile.jfr
jfr print --events jdk.ObjectAllocationSample g1-profile.jfr
```

These commands are included in modern JDKs supporting JFR. If the file does not exist, do not assume events are broken: check whether the recording actually started/closed/dumped and check write permissions. `settings=profile` is **not** a promise that every event is enabled identically across all vendors/versions; check `jfr summary` and your runtime's JFR configuration.

With `jdk.ObjectAllocationSample`, fields like `objectClass` and `weight` help analyze **estimated allocation pressure**. Group by class and stack trace (if recorded). **Do not equate event count with object count** or sum `weight` and claim absolute precision, as this is sampled data.

For real workloads, [JDK Mission Control (JMC)](https://www.oracle.com/java/technologies/jdk-mission-control.html) helps visualize flame graphs, allocation hot spots, GC pauses, and timelines. Other analysis tools can substitute if they understand JFR metadata. **JFR does not directly report "each object resides on NUMA node X"** in every JVM; combine it with OS placement metrics.

## 10. Measuring Memory Distribution by NUMA Node on Linux

On a Linux system supporting NUMA, check topology:

```bash
numactl --hardware
```

If only **one usable NUMA node** exists, there is no basis for a corresponding multi-node locality A/B test. You can run the workload to study GC, but do not claim a NUMA improvement.

With a Java process running long enough (for instance, running the benchmark for 60 seconds instead of 5 seconds), in another terminal:

```bash
numastat -p <PID>
```

Replace `<PID>` with the real PID. `numastat` can display the process's per-node RAM distribution. This is **page residency** data at the OS level, not the exact count of objects created by each `new` statement.

If you need remote access or CPU affinity details, use specialized Linux/perf/hardware-counter tools where permissions and configuration allow; having many MB on a node does not by itself prove low or high latency. If using `numactl --cpunodebind` or `--membind`, recognize that **you are changing OS policy**, which can confound comparisons of enabling/disabling NUMA-aware G1.

Remember **JEP 345**: G1's NUMA-aware optimization focuses on young region allocation and placement near the thread's node; old/humongous behavior uses separate distribution strategies and evolves across HotSpot versions. Do not assume `-XX:+UseNUMA` puts **every byte** of a process onto one specific node.

## 11. NUMA A/B Testing with G1: Designing for Evidence-Based Conclusions

**First verify support on the JDK/runtime being used.** Oracle documentation notes that the `-XX:+UseNUMA` default can depend on the collector and version; do not assume a fixed default across all JDKs, and do not infer from the option name that NUMA works when topology has only one node.

For a clear baseline, explicitly disable JVM NUMA optimization:

```bash
java -XX:+UseG1GC -XX:-UseNUMA -Xms256m -Xmx256m \
  '-Xlog:gc*,safepoint:file=baseline-%p.log:uptime,level,tags:filecount=5,filesize=20M' \
  G1NumaMetricsDemo 2 5
```

And the comparison configuration (only when the system/JVM genuinely supports NUMA):

```bash
java -XX:+UseG1GC -XX:+UseNUMA -Xms256m -Xmx256m \
  '-Xlog:gc*,numa*=debug,safepoint:file=numa-%p.log:uptime,level,tags:filecount=5,filesize=20M' \
  G1NumaMetricsDemo 2 5
```

The examples above use **POSIX shell** line continuation syntax. In Windows PowerShell, put the entire command on one line or use PowerShell's line continuation. For NUMA GC logging, verify actual tags/levels with `java -Xlog:help` on the specific JDK. If the JVM rejects a tag/flag, that is **an environment issue to resolve**, not something to silently drop while still claiming NUMA is active.

This is only a **small hands-on experiment**: a 256 MiB heap, two threads, and five seconds may not yield a measurable NUMA difference. A production benchmark must use the **real application's** heap size, thread count, load generator, and duration on NUMA hardware.

### Variables to Hold Invariant

| Group | What Must Stay Identical Between Baseline and NUMA-Enabled |
| --- | --- |
| Machine | Same CPU sockets, NUMA topology, RAM, kernel, BIOS, power governor |
| JVM | Same JDK build, vendor, GC, CPU/thread limits, heap, JIT, log/JFR settings |
| Application | Same binary, input data, dependencies, batch size, allocation pattern |
| Load | Same incoming request rate, concurrency, request mix, and error rate |
| Environment | Same CPU affinity/cgroup/memory policy; minimize background processes |
| Measurement | Same warmup, steady-state, duration, sampling rate, histograms, and clock |
| Analysis | Same warmup exclusion, pause categorization, percentiles, units, and run count |

In the two illustrative commands above, logging configuration **differs** in `numa*=debug` so NUMA behavior can be observed. When formally measuring throughput/latency, use **the same logging level** in both branches or run a separate diagnostic pass so logging overhead does not skew results.

### Minimum Credible Procedure

1. Verify hardware has multiple NUMA nodes and the JVM version supports the option.
2. Keep G1 defaults relatively standard, setting only `-Xmx` and genuinely needed limits. Do not arbitrarily force `-Xmn` or `-XX:NewRatio`, which disables young-gen adaptiveness before measuring.
3. Warm up sufficiently for class loading and JIT; place the steady-state benchmark after warmup.
4. Run **at least several repetitions** of each configuration, alternating trial order (e.g., A–B–B–A) to reduce time/thermal drift bias.
5. Collect app throughput, end-to-end p50/p95/p99, errors/timeouts, GC pause distribution, GC CPU, JFR allocations, and OS NUMA placement.
6. Report medians/means across runs and **dispersion**, not just a single best number.
7. If NUMA improves throughput yet pushes p99 request latency past the SLO, evaluate against real business goals.
8. If a change is only a few percent while noise exceeds the change, report **insufficient evidence**; do not declare a winner.

## 12. How to Interpret Conflicting Metrics

| Observed Situation | Possible Explanation | Next Verification Step |
| --- | --- | --- |
| Throughput rises, p99 worsens | GC CPU, contention, queueing, or heavier GC tail | Analyze latency by phase and GC pause timeline |
| GC count drops, max pause rises | Each collection does more work | Compare p95/p99/max and pause types, not count alone |
| Throughput drops, pauses drop | Collector trades throughput for latency or workload shifted | Check throughput SLO and CPU/memory budget |
| High JFR samples on `byte[]` | Workload/layer allocates many byte arrays | Group by `weight`, stack trace, and time |
| `numastat` spreads RAM evenly | OS interleaving or policy-driven placement | Check CPU binding, remote accesses, topology |
| NUMA enabled does not change performance | Single node, small heap, CPU cache/locality already good, or non-memory-bound workload | Verify option is active and check hardware |
| GC log shows Full GC | Heap pressure, evacuation failure, humongous regions, or other causes | Read GC cause, occupancy, allocation pattern |
| App latency spikes without GC pauses | OS scheduling, locks, I/O, network, or downstream | Tracing, thread dumps, OS metrics |

The causes in this table are **hypotheses to test**, not strict one-to-one rules.

## 13. Be Careful When Tuning G1 Parameters

Only after establishing a reliable baseline, if a GC-related cause is identified, should you consider tuning. Common options:

- `-XX:MaxGCPauseMillis=N`: a **soft** pause-time goal, not an SLA. Setting it too low can make G1 collect more frequently or hurt throughput.
- `-Xmx`: maximum Java heap limit, which must be sized alongside container memory limits and native memory.
- `-Xms`: initial heap level; setting it equal to `-Xmx` can reduce resizing in some workloads, but changes footprint/commit behavior and must be measured.
- `-XX:+AlwaysPreTouch`: pre-touches heap pages at startup, which can alter startup time, NUMA placement, and page fault patterns; test intentionally rather than treating as mandatory.
- `-XX:G1HeapRegionSize`: examine if the workload has **humongous objects** and fragmentation; do not pick a value by guesswork, as region size affects many heuristics.
- `-Xmn` and `-XX:NewRatio`: **avoid hard-fixing** the young generation when relying on G1 pause prediction, as doing so reduces G1's ability to adapt to pause goals.
- `-XX:+UseNUMA`: only one factor in the whole system; compare on real topology with identical CPU/memory policies.

Newer JDKs may change defaults and heuristics; consult the **G1 Tuning Guide for your deployed version** instead of copying a set of Java 8/11 tuning flags and assuming they are optimal for modern Java.

## 14. Common Mistakes

**Mistake 1 — Measuring GC "throughput" and inferring service throughput.** The GC runtime does not know about successful requests; you need application-level request/operation counters and a load generator.

**Mistake 2 — Reporting mean latency without checking p99.** A slow tail can affect users even when the average looks good. Use histograms and enough samples, especially when error/timeout rates change.

**Mistake 3 — Treating `MaxGCPauseMillis` as a hard limit.** G1 pursues the goal probabilistically, not as a real-time GC, and does not guarantee every STW pause stays below the setting.

**Mistake 4 — Thinking `GarbageCollectorMXBean.getCollectionTime()` is exact total STW pause time.** MXBeans provide JVM-defined aggregate counters with precision limits; use GC logs/JFR events for pause distribution analysis.

**Mistake 5 — Counting JFR samples and calling that total allocated objects.** Allocation sampling does not record every allocation. Use appropriate metadata/weights and treat it as an estimate.

**Mistake 6 — Treating `requestedPayloadBytes` in the demo as bytes allocated by the JVM.** Arrays have headers/padding and JIT can optimize; real measurement requires appropriately scoped profilers/counters.

**Mistake 7 — Treating `numastat -p` as per-class and per-node object statistics.** It is OS page placement data, not resolved down to Java objects.

**Mistake 8 — Enabling `UseNUMA` on a single-node machine and reporting gains.** Verify topology and runtime support, including inside containers.

**Mistake 9 — Changing multiple variables at once.** Changing collector, heap, thread count, and NUMA together makes root-cause attribution impossible.

**Mistake 10 — Benchmarking once without warmup.** JIT, class loading, filesystem caches, CPU thermals, and background load can create false differences.

**Mistake 11 — Using deprecated legacy GC logging flags.** Use Unified Logging `-Xlog` and JFR supported on JDK 17+, not legacy diagnostic flags.

**Mistake 12 — Assuming many local pages means low request latency.** NUMA performance also depends on which CPUs threads run on, which memory is accessed frequently, cache locality, and bandwidth.

## 15. Verification Checklist and Exercises

### Benchmark Checklist

- [ ] Verified `java -version`/build and active collector.
- [ ] Verified NUMA topology via OS and node count usable inside the process/container.
- [ ] Defined useful workload, warmup duration, and steady state.
- [ ] Collected real application throughput and error rate.
- [ ] Collected end-to-end p50/p95/p99, not just averages.
- [ ] Collected GC pause count/sum/p95/p99/max from GC logs/JFR.
- [ ] Collected weighted JFR allocation samples or profiler data with a clear methodology.
- [ ] Collected OS memory placement/remote accesses if NUMA is the target.
- [ ] Kept heap, OS, load, tool overhead, and logging identical.
- [ ] Ran multiple trials, reported variance, and did not discard bad runs without cause.
- [ ] Did not claim an optimization if the difference lies within noise.
- [ ] Clearly documented metrics that **cannot be inferred directly** from the demo.

### Exercise 1 — Run the Program

Compile `G1NumaMetricsDemo.java` and run `G1NumaMetricsDemo 2 5`. Record throughput, sample p50/p95/p99, and the requested-payload CSV table. Explain why group counts follow roughly a 70/20/9/1 ratio while **byte distribution** does not follow that same ratio.

### Exercise 2 — Measure Real Pauses

Run again with `-Xlog:gc*,safepoint`. Extract the `Pause` lines in the steady-state window and compute count/sum/max; if enough data exists, add p95/p99. Compare with `gcCollectionTimeDeltaMsApprox` in stdout and explain why they **do not have to match**.

### Exercise 3 — JFR Allocations

Enable `settings=profile` and analyze `jdk.ObjectAllocationSample`. Find the class/call stack with the highest allocation pressure. Compare with the demo's self-counted histogram; explicitly note that **one is sampled JVM allocation and the other is the workload's requested payload**.

### Exercise 4 — NUMA A/B

On Linux with at least two NUMA nodes, run `-XX:-UseNUMA` and `-XX:+UseNUMA` with the same runtime, heap, and load. Repeat each configuration at least three times; report a table of throughput, p99 latency, total GC pause, and `numastat`. If the environment has only one node, record **insufficient conditions to evaluate NUMA locality** instead of forcing a conclusion.

### Exercise 5 — Analyzing Conflicts

If B increases throughput by 3% while p99 worsens by 25%, would you choose B? Answer using **SLOs and sample reliability**, not a single metric. List additional data to collect (thread scheduling, GC pause timeline, allocation hotspots).

### Exercise 6 — Testing One G1 Parameter

Only when a GC pause bottleneck has been verified, test changing **one** parameter such as `-XX:MaxGCPauseMillis`, holding other factors constant, comparing across multiple runs and checking effects on both throughput and p99. Do not treat a single flag as a magic fix for "every problem."

**Completion criteria:** Learners can measure and distinguish the four metric groups; clearly report scope/source/units; never confuse operation latency with request latency, JFR samples with exact allocation counts, or page placement with object distribution; and design a controlled NUMA A/B test.

## 16. Official and Currently Applicable Documentation

- [Oracle Java SE 26 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html): region mechanics, young/old generations, pause targets, and concurrent work.
- [Oracle Java SE 26 — G1 GC Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html): throughput/latency trade-offs, GC pause phases, and current tuning guidance.
- [Oracle Java SE 26 — `java` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): Unified Logging `-Xlog`, collector flags, heap/NUMA options.
- [Oracle Java SE 17 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): `getCollectionCount`, `getCollectionTime`, and data limitations.
- [Oracle Java SE 17 — JFR](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html): `jfr summary`, `jfr print`, and recording analysis.
- [OpenJDK JEP 345 — NUMA-Aware Memory Allocation for G1](https://openjdk.org/jeps/345): foundation of NUMA-aware G1 since Java 14.
- [OpenJDK JFR event metadata](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/jfr/metadata/metadata.xml): `jdk.ObjectAllocationSample`, `objectClass`, and `weight`; check metadata on your running runtime.
- [Oracle Java SE 26 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/26/jfapi/): event collection for diagnostics.

**Key takeaway:** In **G1 and NUMA**, no single number determines performance. Measure **real throughput**, **percentile latency**, **STW pause distribution**, **allocation pressure**, and **NUMA locality** using the proper data sources; enable/tune NUMA only when hardware qualifies and real comparisons show gains large enough to exceed noise.