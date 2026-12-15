# Choosing a Garbage Collector by Measurable Goals (Java 15+)

## 1. The Problem: "Which GC Is Fastest?" Is Not a Precise Enough Question

In the JVM, a **garbage collector (GC)** reclaims memory held by objects that are no longer in use. Different collectors prioritize different characteristics: application pause duration, throughput, CPU used for GC, required heap headroom, and actual memory footprint.

Therefore, "which collector is best?" can only be answered after defining the application's **workload**, **measurable goals**, and **resource constraints**.

Examples:

- A **transactional API** requiring p99 response under 50 ms at 20,000 requests/second that cannot tolerate long GC pauses.
- An **ETL batch job** running for several minutes that cares more about total completion time than individual pauses.
- A **containerized service** with a 1 GiB memory budget and limited CPU cores that must avoid OOMKill.
- A **soft real-time system** seeking lower tail latency while maintaining throughput during traffic spikes.

These systems may select different collectors **even when running the exact same Java version**.

**Core principle of this lesson:** quantify criteria into numbers, measure with a representative workload, compare under identical conditions, examine failure modes, and only then choose a collector. Never decide by slogans like "ZGC is always best" or "G1 is always fast enough".

In Java 15, **ZGC** and **Shenandoah** reached production status on supporting builds, expanding low-latency GC options. However, modern JDKs changed how some collectors work; use **options appropriate for your actual JDK**, rather than copying configurations verbatim from older articles.

## 2. Metrics to Agree On Before Comparing

### 2.1. Pause Time: How Long Does the JVM Stop the Application?

A **stop-the-world (STW) pause** is an interval during which the application is paused by a JVM operation, whether for GC or another safepoint. GC pauses are usually measured in milliseconds or microseconds.

Know:

- **Pause count** within a measurement interval.
- **p50/p95/p99/p99.9 pause duration** and **max pause**.
- **Total time paused for GC** in the measurement window.
- **Which phases stop the application vs run concurrently**.
- Whether **Full GC / degenerate / fallback / evacuation failure** or anomalous events occurred.

Note: a p99 GC pause value **does not equal** p99 request latency. For example, GC pause may be 3 ms while a request takes 500 ms due to database, lock contention, or network. Conversely, a 20 ms GC pause can noticeably impact requests hitting right during the pause.

A **GC pause goal** is not a hard real-time guarantee. In G1, `-XX:MaxGCPauseMillis=...` is a **heuristic target** the collector tries to achieve, not a hard cap on all pauses.

### 2.2. End-to-End Latency: How Long Do Real Users Wait?

Measure latency **end-to-end** at the exact service boundary (e.g., from when the server receives an HTTP request until the response completes). Common percentiles:

- **p50:** typical duration.
- **p95:** slower tail.
- **p99:** slowest 1% of requests.
- **p99.9:** slowest 0.1% of requests, requiring sufficient sample volume.

Example: a **hypothetical SLO** of "p99 latency under 50 ms over the measurement window at 20,000 requests/s". This is only an illustrative example of how to state an SLO, **not a default Java SLO**.

To prove GC affects tail latency, **correlate slow request timestamps with GC pause and safepoint events**, rather than guessing from the collector's name.

### 2.3. Throughput: How Much Work Gets Done?

For APIs: requests/s, operations/s, transactions/s. For batches: records/s or total completion time.

Distinguish:

- **Offered load**: load generated and sent to the system.
- **Completed throughput**: requests successfully completed per second.
- **Error/timeout rate**: failure ratio.
- **Saturation**: CPU, queues, connections, or GC falling behind allocations.

**High throughput accompanied by rising errors/timeouts is not a win.** If a workload fails to sustain the target load, even a clean p99 means little for collector selection.

### 2.4. Memory Footprint: Look Beyond `-Xmx`

Quantities to track:

| Metric | Meaning |
| --- | --- |
| **Live set** | Data remaining live after GC; requires enough heap to hold it. |
| **Allocation rate** | Bytes allocated per second; drives collection pressure. |
| **Heap used / committed / max** | Actually used, committed, and maximum heap capacity. |
| **RSS / container working set** | Physical memory actually used by the process/container. |
| **Native memory** | Metaspace, code cache, thread stacks, direct buffers, and non-heap components. |
| **Peak memory under bursts** | Peak footprint during traffic spikes, which can trigger OOMKill. |

`-Xmx512m` caps only the **maximum Java heap**, not total JVM RSS at 512 MiB. A collector needs headroom for concurrent collection; sizing the heap too close to the live set causes back-to-back GCs and hurts throughput.

### 2.5. CPU and Operational Cost

A concurrent collector reduces STW pauses, yet **uses CPU while application threads are running**. Measure:

- Process/container CPU (especially under CPU quotas).
- GC CPU time vs application threads.
- Wait times, scheduling, and contention.
- Thread counts and throughput stability under CPU constraints.
- Latency variance across multiple runs, not just the best run.

Do not treat "low pauses" as CPU-free. A choice must fit within your latency budget **as well as** your CPU and memory budgets.

## 3. Collectors to Consider in Modern HotSpot

Common candidates to evaluate:

| Collector | Typical Strengths | Trade-Offs to Measure | JVM Flag |
| --- | --- | --- | --- |
| **G1 GC** | Balances throughput and pause length; fits many server workloads; default on most HotSpot server configs. | Has STW pauses; `MaxGCPauseMillis` is only a goal, not an absolute guarantee. | `-XX:+UseG1GC` |
| **ZGC** | Concurrent GC optimized for very short pauses across varied heap sizes. | Needs heap headroom and CPU for concurrent work; throughput/footprint may differ from G1. | `-XX:+UseZGC` |
| **Parallel GC** | Prioritizes total throughput for workloads where longer pauses are acceptable. | Full/young pauses can exceed tight latency targets. | `-XX:+UseParallelGC` |
| **Shenandoah** | Concurrent, low-pause collector where supported by the JVM build. | Availability and modes depend on JDK distribution/version; measure CPU and memory. | `-XX:+UseShenandoahGC` when available |
| **Serial GC** | Simple, few GC threads; can fit very small heaps/resources. | Single-threaded STW; unsuitable by default for most high-load, low-latency services. | `-XX:+UseSerialGC` |

**Safe starting point:** test the JVM default with a sensible heap; on most HotSpot servers that is **G1**. Switch collectors only after gathering **evidence that the default misses your targets** or having explicit goals that warrant evaluating alternatives.

### 3.1. G1: An Important Baseline

G1 is a generational, incremental, mostly-concurrent collector. It divides the heap into regions, performing part of its work concurrently and part during **STW evacuation pauses**.

Strengths: solid balance between latency and throughput, with server-tuned defaults and heuristics. G1 attempts to meet pause targets by adjusting how much work each collection does.

Illustrative configuration example:

~~~bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -XX:MaxGCPauseMillis=50 \
     -jar app.jar
~~~

The trailing `\` line continuations follow Bash syntax; on PowerShell/Windows put the command on a single line or use the shell's appropriate continuation syntax. `50` is a **50 ms goal**, not a measured result or hard cap.

**Do not tune dozens of G1 flags from the start.** Check live set, allocation rate, heap headroom, and pause distribution first. Tweaking one flag might raise throughput while worsening p99.

### 3.2. ZGC: Option for Very Tight Pause Requirements

ZGC performs most collection work concurrently with application threads and is designed for **low latency**. Modern HotSpot docs describe very short GC pauses, yet **never turn design descriptions into an absolute SLA guarantee for your application**.

Treat ZGC as a candidate when data confirms the current collector's GC pauses are the real tail-latency bottleneck. Then verify whether **CPU, memory footprint, and throughput** still meet your SLOs.

Example:

~~~bash
java -Xms512m -Xmx512m -XX:+UseZGC -jar app.jar
~~~

**Especially important for the Special Note on current applicability:**

- Java 15 promoted ZGC to production (JEP 377), though its implementation then was not identical to newer JDKs.
- From **JDK 24** onward, ZGC uses **generational mode**, and **non-generational ZGC was removed** (JEP 490). On JDK 24+, `-XX:+UseZGC` suffices to enable ZGC; **do not follow outdated guides asking for `-XX:+ZGenerational` or `-XX:-ZGenerational`**.
- Because ZGC collects concurrently, **the heap needs space for live data plus ongoing allocations while GC is running**. An overly tight heap can severely degrade latency and throughput.
- ZGC may also consume more CPU resources; watch CPU quotas and workloads before selecting it.

### 3.3. Parallel GC: When Throughput Is the True Priority

`-XX:+UseParallelGC` can be a strong candidate for batch jobs or workloads tolerant of pauses. It leverages multiple GC threads for parallel collection, focusing on throughput.

Example:

~~~bash
java -Xms512m -Xmx512m -XX:+UseParallelGC -jar batch.jar
~~~

Do not pick Parallel simply because a short benchmark shows the highest operations/s if your real service has a **tight p99 SLO**. Observe max pause, tail latency, and impact on in-flight requests.

### 3.4. Shenandoah: Useful, Must Confirm Build Support

Shenandoah became production-ready in Java 15 (JEP 379) in OpenJDK builds that include it. **Not every JDK vendor/package necessarily bundles Shenandoah**.

If supported by your runtime:

~~~bash
java -XX:+UseShenandoahGC -jar app.jar
~~~

JDK 25 finalized **Generational Shenandoah** (JEP 521) on supporting builds. To test that mode on a suitable JDK, the syntax is:

~~~bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -jar app.jar
~~~

This option is **conditional on JDK distribution/version**, not a flag to copy blindly onto any JVM. `-XX:ShenandoahGCMode=generational` is **not a required default setting** for Java 15 apps; check the docs for your exact JDK. Do not add experimental unlock flags from older guides if current JDKs do not need them.

### 3.5. Choices Not to Copy from Older Articles

To avoid obsolete guidance:

- **CMS** (`-XX:+UseConcMarkSweepGC`) was removed from HotSpot in JDK 14, and is not a modern Java 15+ GC candidate.
- **ZGC non-generational flags** are no longer used on JDK 24+.
- `-XX:+UnlockExperimentalVMOptions` is unnecessary just to enable production ZGC in Java 15+.
- Never compare collectors using a single metric or a blog benchmark run on a different JDK/hardware.
- Never apply old GC flags to a current GC without checking `java -XX:+PrintFlagsFinal -version` and matching documentation.

## 4. Turning Business Requirements into SLOs and Exclusion Criteria

Before benchmarking, write down **decision criteria**. Hypothetical example for a critical API:

| Category | Example Acceptance Criterion |
| --- | --- |
| Load | Sustain **20,000 successful requests/s** during measurement. |
| Tail latency | `p99 end-to-end < 50 ms` and `p99.9 < 120 ms`. |
| GC pauses | `p99 GC pause < 10 ms`; `max pause < 50 ms` with sufficient samples. |
| Stability | Zero OOM, no sustained GC thrashing, app errors below business threshold. |
| CPU | Average and peak CPU within quota, e.g., **< 75%** across measurement windows. |
| Memory | RSS/container working set under deployment limit, with headroom for spikes. |
| Bursts | Key criteria still hold during short traffic bursts, or graceful degradation policy is met. |

**All numbers in this table are examples**, not JDK standards or defaults for every service.

A transparent selection rule:

> Eliminate configurations that violate any SLO or exceed any quota. Among the remaining candidates, pick the one with the best throughput, footprint, operational cost, and stability. If no configuration passes, revisit application code, heap sizing, load, and SLOs instead of picking a collector by name.

**Do not invent an arbitrary "weighted total score"** that lets a configuration violating p99 latency win because of high throughput. Mandatory criteria should act as **hard exclusion filters** first.

## 5. Measurements to Record When Selecting a GC

### 5.1. Start with a Real Baseline

Run the application with the **default collector** and record:

- JDK vendor/version/build, OS/container image, kernel, CPU count/quota, memory limit.
- `-Xms`, `-Xmx`, relevant JVM flags, and the GC actually selected.
- Throughput, success/error rate, p50/p95/p99/p99.9 latency, max latency.
- GC pauses, GC cycle frequency, allocation rate, live set, and post-GC heap.
- RSS, total CPU, GC/concurrent CPU overhead, memory growth rate.
- **Warm-up** duration and **steady state** measurement duration, iteration/trial count.

You can confirm the active GC from JVM startup logs:

~~~bash
java -Xlog:gc -version
~~~

The log line reports which collector HotSpot picked in that environment. Do not assume all containers/JVM images match; defaults can depend on CPU/RAM and JDK distribution.

### 5.2. Unified GC Logging: Ground-Truth Evidence for Pauses

On HotSpot Java 15+, use **unified logging**:

~~~bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -Xlog:gc*,safepoint:file=g1-gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

For ZGC, change the collector and log file:

~~~bash
java -Xms512m -Xmx512m -XX:+UseZGC \
     -Xlog:gc*,safepoint:file=zgc-gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

`-Xlog:gc*` captures tagged GC events, and `safepoint` captures other JVM pause points. Parse logs to summarize **actual GC pause times**, rather than equating pause time with the total duration of a concurrent GC cycle.

For long-running production services, plan **log rotation**, sensible log levels, and disk space limits. Avoid leaving overly verbose debug logs enabled indefinitely without measuring overhead and retention.

### 5.3. Java Flight Recorder (JFR): Observing GC Alongside the Whole System

**JFR** is a standard profiling/observability tool built into supporting JDKs, useful for viewing **GC events, safepoints, thread stalls, allocations, CPU, and I/O** on one timeline.

Example enabling a recording:

~~~bash
java -XX:StartFlightRecording=filename=run.jfr,settings=profile,dumponexit=true \
     -Xms512m -Xmx512m -XX:+UseG1GC \
     -jar app.jar
~~~

After the application exits and writes the file:

~~~bash
jfr summary run.jfr
jfr print --events jdk.GCPhasePause run.jfr
~~~

`jdk.GCPhasePause` shows GC-related pauses; `jdk.GarbageCollection` and other events add context. Combine with application tracing timestamps and logs to determine whether **slow requests coincide with GC pauses**.

**Overhead note:** `settings=profile` captures more events than `default`. In latency-sensitive benchmarks, evaluate instrumentation overhead and compare with/without the profiler when needed. Certain operations such as heap statistics or path-to-GC-roots can trigger extra GC activity and should not be enabled carelessly while measuring tail latency.

### 5.4. MXBean: Coarse Statistics, Not Pause p99

Java provides `ManagementFactory.getGarbageCollectorMXBeans()` to inspect collector names, `getCollectionCount()`, and `getCollectionTime()`. This API is useful for **high-level monitoring**, yet does not provide a detailed pause distribution.

**Important warning:**

- `getCollectionTime()` can include durations of collection activities per bean; semantics vary by collector/provider.
- For concurrent collectors, total collection time does not equal **the time all application threads were stopped**.
- Summing `getCollectionTime` across all beans **is not an accurate formula for total STW pause time**, and may not be directly comparable across G1, ZGC, and Parallel GC.
- To verify pause SLOs, use **GC logs/JFR** with proper pause events.

The complete Java example below prints MXBean stats as a **quick check**, while emphasizing they do not replace GC pause histograms.

## 6. Designing a Fair Experiment

A collector only "wins" when tested under **appropriate conditions**.

### 6.1. What to Hold Fixed

- **Identical JDK version/build**, application, and bytecode.
- Identical OS/container image, CPU quota, thread count, and memory region limits.
- Identical request volume, payload size distribution, warm-up duration, and measurement duration.
- Identical dataset, live set, and post-warmup cache state.
- Identical `-Xmx` (when comparing under a shared heap budget) and equivalent logging/profiling overhead.
- Identical network/DB dependencies or deterministic mocks so GC comparisons do not turn into network comparisons.
- Identical trial counts and selection rules (never cherry-pick the "best run").

**You do not always need `-Xms == -Xmx` in production.** Benchmarks may set them equal to reduce resizing variance and give candidates a fixed heap budget, yet if footprint and memory uncommitment matter, also test **realistic configurations with `-Xms < -Xmx`**.

### 6.2. Warm-Up, Steady State, and Spikes

A Java program needs time for JIT compilation, class loading, and cache warm-up. Separate at least:

1. **Warm-up** to stabilize JIT/caches and allocation behavior.
2. **Steady state** to measure throughput, latency, and GC.
3. **Burst/spike** to check adaptation and GC behavior when allocation rate jumps.
4. **Sustained high load** to verify whether GC keeps up with mutators.
5. **Memory pressure** to find heap headroom/OOM boundaries, not only light loads.

A 1-second run or a few million synthetic allocations only verifies code/flags/logs—it **is never enough to pick a production collector**.

### 6.3. Avoiding Coordinated Omission and Sparse Statistics

When generating request load, if the load generator pauses sending while the server slows down, latency charts can look "artificially clean" by failing to measure requests that should have arrived. Use load generators suited to your SLO, tracking **offered rate**, **completed rate**, queuing, and errors.

Reliable p99.9 estimation requires large real sample counts, repeated runs, and reported uncertainty; do not extrapolate p99.9 from a few hundred operations.

Reports should pair percentiles with **load, measurement duration, and sample count**—for instance, "p99 end-to-end latency = X ms, n = Y successful, target throughput = Z/s"—rather than stating an isolated number.

## 7. Runnable Java 15 Example: Preliminary Measurements Across Collectors

The program below **is not a production benchmark and does not simulate an HTTP service**. It is educational: it creates an allocation workload, retains some objects across loop iterations, measures approximate throughput, samples **one small allocation operation's** latency, and prints collector and MXBean names.

Key points:

- `runPhase(warmupMs, false)` executes a warm-up phase.
- `runPhase(measureMs, true)` executes the measurement phase.
- Each iteration allocates a `byte[]` of ~1–3 KiB, partially retained in the `retained` ring.
- Every 32 iterations, operation duration is sampled via `System.nanoTime()`; capped at 100,000 samples to bound memory.
- Samples are sorted to compute p50/p95/p99 via nearest-rank.
- `GarbageCollectorMXBean` is read before/after to print **raw** per-bean collection counts and times.
- Never calls `System.gc()` to force collections and never claims these numbers represent production SLOs.

### 7.1. File `GcSloProbe.java`

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public final class GcSloProbe {
    private static volatile long checksum;

    static final class Result {
        final long operations;
        final long elapsedNanos;
        final long[] latencies;
        final int samples;
        final long gcCount;
        final long gcTimeMs;

        Result(long operations, long elapsedNanos, long[] latencies, int samples,
               long gcCount, long gcTimeMs) {
            this.operations = operations;
            this.elapsedNanos = elapsedNanos;
            this.latencies = latencies;
            this.samples = samples;
            this.gcCount = gcCount;
            this.gcTimeMs = gcTimeMs;
        }
    }

    private static long totalGcCount() {
        long sum = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (bean.getCollectionCount() >= 0) {
                sum += bean.getCollectionCount();
            }
        }
        return sum;
    }

    private static long totalGcTimeMs() {
        long sum = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (bean.getCollectionTime() >= 0) {
                sum += bean.getCollectionTime();
            }
        }
        return sum;
    }

    private static Result runPhase(int durationMs, boolean measure) {
        byte[][] retained = new byte[2048][];
        long[] durations = measure ? new long[100_000] : new long[0];
        long count = 0;
        int sampled = 0;
        long localChecksum = 0;
        long beforeGc = totalGcCount();
        long beforeGcMs = totalGcTimeMs();
        long begin = System.nanoTime();
        long endAt = begin + durationMs * 1_000_000L;

        while (System.nanoTime() < endAt) {
            boolean sampledOp = measure && (count & 31L) == 0
                    && sampled < durations.length;
            long opStart = sampledOp ? System.nanoTime() : 0;
            byte[] payload = new byte[1024 + (int) (count & 2047L)];
            payload[0] = (byte) count;
            payload[payload.length - 1] = (byte) (count >>> 8);
            if ((count & 31L) == 0) {
                retained[(int) ((count >>> 5) & 2047L)] = payload;
            }
            localChecksum += payload[0] + payload[payload.length - 1];
            if (sampledOp) {
                durations[sampled++] = System.nanoTime() - opStart;
            }
            count++;
        }

        long elapsed = System.nanoTime() - begin;
        checksum = localChecksum;
        Arrays.sort(durations, 0, sampled);
        return new Result(count, elapsed, durations, sampled,
                totalGcCount() - beforeGc, totalGcTimeMs() - beforeGcMs);
    }

    private static long percentile(Result r, int percentile) {
        if (r.samples == 0) return -1;
        int index = Math.max(0,
                (int) Math.ceil(r.samples * percentile / 100.0) - 1);
        return r.latencies[Math.min(index, r.samples - 1)];
    }

    public static void main(String[] args) {
        int warmupMs = args.length > 0 ? Integer.parseInt(args[0]) : 500;
        int measureMs = args.length > 1 ? Integer.parseInt(args[1]) : 1500;
        if (warmupMs < 100 || measureMs < 100) {
            throw new IllegalArgumentException("Durations must be >= 100 ms");
        }

        List<String> names = new ArrayList<>();
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            names.add(bean.getName());
        }
        runPhase(warmupMs, false);
        Result result = runPhase(measureMs, true);

        double throughput = result.operations * 1_000_000_000.0
                / result.elapsedNanos;
        long p50 = percentile(result, 50);
        long p95 = percentile(result, 95);
        long p99 = percentile(result, 99);

        System.out.println("collectors=" + String.join(", ", names));
        System.out.printf(Locale.ROOT, "operationsPerSecond=%.1f%n", throughput);
        System.out.println("latencySamples=" + result.samples);
        System.out.println("sampledOperationP50Ns=" + p50);
        System.out.println("sampledOperationP95Ns=" + p95);
        System.out.println("sampledOperationP99Ns=" + p99);
        System.out.println("gcCountDelta=" + result.gcCount);
        System.out.println("gcTimeMxBeanDeltaMs=" + result.gcTimeMs);
        System.out.println("measurementsValid=" +
                (result.samples > 0 && throughput > 0 && p50 <= p95 && p95 <= p99));
    }
}
~~~

### 7.2. Compiling and Quickly Comparing G1, Parallel, and ZGC

Save with the exact filename and compile:

~~~bash
javac --release 15 -encoding UTF-8 GcSloProbe.java
~~~

Run each configuration **separately**, on the same machine/JDK with a 256 MiB heap:

~~~bash
java -Xms256m -Xmx256m -XX:+UseG1GC \
     -Xlog:gc*,safepoint:file=g1-gc.log:time,uptime,level,tags \
     GcSloProbe 250 900
~~~

~~~bash
java -Xms256m -Xmx256m -XX:+UseParallelGC \
     -Xlog:gc*,safepoint:file=parallel-gc.log:time,uptime,level,tags \
     GcSloProbe 250 900
~~~

~~~bash
java -Xms256m -Xmx256m -XX:+UseZGC \
     -Xlog:gc*,safepoint:file=zgc-gc.log:time,uptime,level,tags \
     GcSloProbe 250 900
~~~

In PowerShell, place the flags on **one line** or adjust Bash line continuations to match your shell's syntax. Use distinct log filenames so results are not overwritten.

**Compiled with `javac --release 15` and run successfully across all three configurations on JDK 24**. The program outputs:

~~~text
collectors=...
operationsPerSecond=...
latencySamples=...
sampledOperationP50Ns=...
sampledOperationP95Ns=...
sampledOperationP99Ns=...
gcCountDelta=...
gcTimeMxBeanDeltaMs=...
measurementsValid=true
~~~

`...` in this block denotes **variable output values**, not exact predicted stdout. Collector bean names, rates, and percentiles depend on CPU, OS, heap, JIT, and JDK. The final line was verified as `measurementsValid=true` on all three test runs.

Example of **actual stdout measured with G1 on JDK 24**:

~~~text
collectors=G1 Young Generation, G1 Concurrent GC, G1 Old Generation
operationsPerSecond=3554002.5
latencySamples=99957
sampledOperationP50Ns=200
sampledOperationP95Ns=500
sampledOperationP99Ns=900
gcCountDelta=42
gcTimeMxBeanDeltaMs=44
measurementsValid=true
~~~

Separate results from the same quick test:

| Collector | Compile/Run | Valid Conclusion |
| --- | --- | --- |
| G1 | PASS | JVM ran the workload and wrote GC logs successfully. |
| Parallel GC | PASS | JVM ran the workload and wrote GC logs successfully. |
| ZGC | PASS | JVM ran the workload and wrote GC logs successfully. |

**You cannot conclude G1 "won" or ZGC "lost" from this 900 ms run.** It is a smoke test verifying the example and flags work, not a representative experiment. Changing heap size, live set, allocation pattern, or workload can invert the ranking.

**Specific limitations of this learning code:**

- `sampledOperationP99Ns` is the p99 **of sampled allocation operations**, **not HTTP request p99** and not GC pause p99.
- Capped at 100,000 samples; later operations stop being sampled once full, introducing sampling bias.
- `getCollectionTime()` does not accurately measure total STW pauses; semantics vary for concurrent collectors.
- The run is very short; JIT, OS scheduler, and timer overhead can dominate nanosecond-scale numbers.
- Allocations may be optimized differently by the compiler/JIT; real benchmarks should use application workloads or proper harnesses.
- Does not measure RSS, CPU, error rate, end-to-end p99, full safepoint distributions, or production SLOs.

Thus, to **choose a collector**, run the real application under representative load, combine telemetry, and control variables; this code only teaches how to **read results, enable logs, and avoid misinterpreting metrics**.

### 7.3. Verifying JFR

A command executed successfully during JDK 24 testing:

~~~bash
java -Xms256m -Xmx256m -XX:+UseG1GC \
     -XX:StartFlightRecording=filename=g1-probe.jfr,settings=profile,dumponexit=true \
     GcSloProbe 150 700
~~~

`g1-probe.jfr` was generated; `jfr summary` recorded `jdk.GCPhasePause` and `jdk.GarbageCollection` events. This confirms the **measurement toolchain works**, not a benchmark deciding an SLO. If JFR is absent in your JVM build, use supported GC logging/monitoring instead.

## 8. Reading Results Without Picking the Wrong GC

### 8.1. Criterion-Based Decision Matrix

Suppose after **benchmarking the real application**, you obtain the following data. All figures below are **hypothetical for learning decision-making**, not outputs from the Java snippet above:

| Candidate | Throughput | Request p99 | GC pause p99 | Peak RSS | Decision for SLO: ≥20k rps, request p99 <50ms, RSS <2GiB |
| --- | ---: | ---: | ---: | ---: | --- |
| G1 | 24k rps | 65 ms | 23 ms | 1.35 GiB | **Eliminated**: p99 exceeds target. |
| Parallel | 28k rps | 120 ms | 80 ms | 1.22 GiB | **Eliminated**: p99 exceeds target, despite high throughput. |
| ZGC | 22k rps | 38 ms | 0.8 ms | 1.72 GiB | **Passes these three example criteria**; still check CPU, errors, and spikes. |
| Shenandoah (if present) | 21k rps | 43 ms | 1.6 ms | 1.83 GiB | **Passes these three example criteria**; still check CPU and distribution support. |

A configuration passing the table's criteria **is not automatically chosen yet**: inspect stability, CPU, memory headroom, OOM risk, and operational requirements. If your real measurements differ, the decision must differ accordingly.

In particular, **lowering GC p99 does not guarantee a corresponding drop in HTTP p99**; diagnose slow requests with tracing/JFR.

### 8.2. When G1 Misses p99

Do not switch to ZGC without checking:

- Is the heap too tight? Does live set occupy almost the entire heap?
- Are there sudden allocation rate spikes?
- Are large humongous objects causing pressure in G1?
- Does insufficient CPU/quota stretch GC durations?
- Are libraries/tooling calling `System.gc()` and causing pauses?
- Is request latency dominated by databases/locks rather than GC?

After ruling out those causes, if **GC pauses are the true bottleneck**, evaluate ZGC or Shenandoah in a supported environment under the same throughput/memory budget.

### 8.3. When ZGC Has Low GC Pause p99 Yet the Application Is Still Slow

Possible causes:

- Concurrent GC steals CPU from application threads under a low CPU quota.
- Heap headroom is insufficient, forcing heavy GC work or allocation stalls.
- Latency resides in network/DB/locks, unrelated to GC.
- Offered load exceeds capacity, growing queues and hurting end-to-end p99.
- Excessive RSS leads to memory pressure or OOMKill.

**Do not expand the heap endlessly** just to "keep ZGC running": respect container limits, live-set ratios, and off-heap footprint. Tune iteratively from telemetry.

### 8.4. When Parallel Achieves the Best Throughput

For batch jobs without hard tail latency targets, throughput may be the right goal. Still check:

- Total wall-clock completion time, not just operations/s of a tight loop.
- CPU and memory consumption throughout the job.
- Full GC pauses and potential delays to co-located tasks on the same host.
- Impact on other jobs' SLAs and shared resources.

A "low-latency collector" **is not mandatory** when an application has no tight pause requirements.

## 9. Size the Heap Before Fine-Tuning Flags

Collector selection and heap sizing are **coupled decisions**. If the heap is too tight, even the best collector will struggle to achieve desired throughput and latency.

### 9.1. Live Set and Headroom

Think of it as:

~~~text
Xmx must be enough for:
    live-set at peak load
  + allocations while GC runs
  + transient objects / bursts
  + GC-specific reserved space
~~~

The right headroom ratio depends empirically on collector, allocation rate, and CPU; there is no rule like "always size heap at exactly 2× live set" for every application.

When live set climbs steadily without dropping across collections, investigate **memory leaks/cache growth** instead of merely raising `-Xmx`.

### 9.2. Is `-Xms == -Xmx` Always Right?

No.

- During measurements, setting them equal reduces resizing variance and gives candidates an identical fixed heap budget.
- In production, setting `-Xms` lower than `-Xmx` lets the JVM scale memory commitment with load and return memory when supported.
- In containers, **RSS and total process limits** matter; keeping `-Xmx` below the limit alone is not enough.
- Pre-touch and huge pages affect startup/latency/footprint; enable only with clear measurement evidence.

If you change `-Xms/-Xmx` at the same time as switching collectors, document that **two changes occurred simultaneously**, making it hard to attribute effects to the GC alone. Run controlled trials.

## 10. Minimal Verifiable Benchmarking Process

### Phase A — Baseline and Hypothesis

Write down: "The app runs G1, p99 latency exceeds SLO during spikes; GC logs show p99 pauses rise right when requests slow down." Or "the batch job needs higher throughput and has no pause SLO."

If GC is not the bottleneck, **do not switch GCs just because a newer collector exists**.

### Phase B — Valid Candidates

Check `java -version`, `java -XX:+PrintFlagsFinal -version` (read-only), container settings, and collector flags supported by the runtime. On JDK 24+, ZGC is already generational; if testing Shenandoah, ensure that JVM build provides it.

Keep the candidate list small, e.g., **Default G1 → ZGC → Parallel**, adding Shenandoah when available and justified.

### Phase C — Controlled Testing

For each candidate:

1. Warm up long enough.
2. Run identical steady-state load and bursts.
3. Capture GC logs/JFR, application latency, and throughput.
4. Record CPU, RSS, OOM, and native memory where available.
5. Repeat multiple times; report variation/min/median/max as appropriate.
6. Test memory/CPU quota boundaries and post-burst recovery.

Never decide from a single best run.

### Phase D — Configuration Selection

Apply **SLO exclusion criteria** first; only then compare resource efficiency and operational cost among surviving candidates.

If every candidate fails, revisit allocation code, object retention, caches, CPU/heap budgets, or application design. Trying to force a collector to solve a memory leak will never yield a sustainable solution.

### Phase E — Rollout and Monitoring

When deploying:

- Canary/blue-green with an appropriate traffic slice.
- Monitor p99/p99.9 latency, throughput, errors, CPU, RSS, heap, and GC pauses.
- Keep rollback ready and separate GC effects from traffic changes.
- Retain baseline data for comparisons after each JDK upgrade.
- Re-test when upgrading JDK versions, changing container limits, or altering allocation profiles.

**GC tuning is an iterative process**, not a flag picked once and forgotten.

## 11. Common Reasoning Fallacies

| Fallacy | Why Is It Wrong? | Fix |
| --- | --- | --- |
| "Picking the collector with the lowest p99 GC pause is enough." | Request latency, CPU, RSS, and throughput may still miss targets. | Select against all SLOs and constraints. |
| "`-XX:MaxGCPauseMillis=10` guarantees all pauses <10ms." | It is a G1 goal, not a hard guarantee. | Measure actual pause histograms. |
| "JDK 24+ requires adding `-XX:+ZGenerational` for ZGC." | Mode selection flag is unneeded/unsupported after non-generational removal. | Use `-XX:+UseZGC`. |
| "G1 is the default, so we never need to measure." | Defaults fit many servers, not guaranteed for specific workloads. | Measure baseline before and after changes. |
| "Parallel throughput won a toy test ⇒ suitable for a p99 API." | Toy microbenchmarks do not measure end-to-end tail. | Test real API load and GC pauses. |
| "`getCollectionTime` equals total STW pause." | Concurrent GC includes activity times not equal to pauses. | Use GC log/JFR pause events. |
| "Low heap used ⇒ low process memory." | Metaspace, direct buffers, native memory, and threads remain. | Measure RSS/container footprint. |
| "Raising heap always speeds up GC." | Costs RAM, can shift trade-offs, and raises RSS. | Size headroom from measurements. |
| "A single benchmark run suffices to decide." | JIT, scheduler, caches, spikes, and noise interfere. | Warm up, repeat, and report variance. |
| "Shenandoah is always available on every JDK 15+." | Availability depends on vendor/distribution/version. | Verify on the actual runtime before enabling. |
| "Concurrent collector duration equals app pause duration." | Concurrent phases run while the app proceeds. | Separate concurrent cycles from pause phases. |
| "900 ns latency in a toy allocation test is HTTP p99." | Only a sampled internal operation. | Measure request latency at the service boundary. |
| "Only check successful requests; ignore timeouts/errors." | Masks poor latency when the system is overloaded. | Inspect offered load, completed load, and errors. |
| "ZGC should always be used for every batch job." | Can add CPU/footprint cost with little benefit if short pauses aren't needed. | Compare throughput and completion time. |
| "CMS is still a current option." | CMS was removed from HotSpot in JDK 14+. | Use collectors supported by modern JDKs. |

## 12. Self-Check Exercises

**Question 1.** An API has p99=80 ms, SLO p99<50 ms. G1 GC pause p99=2 ms. Can you conclude switching to ZGC will make it meet the SLO?

**Answer:** No. GC pauses are already tiny relative to request p99; the bottleneck likely sits in database, locks, queues, or network. Correlate traces with GC first.

**Question 2.** Parallel GC yields 12% higher throughput, yet request p99 exceeds the 50 ms limit. Should you pick it?

**Answer:** If p99<50 ms is a **mandatory condition**, no. Consider it only if the SLO changes with justification or for a separate workload without strict latency requirements.

**Question 3.** Why is `-XX:MaxGCPauseMillis=50` not proof that max pause is 50 ms?

**Answer:** It is a G1 **heuristic goal**, not a guarantee for every pause. Inspect GC logs/JFR for the real distribution and maximum.

**Question 4.** Setting `-Xmx256m` and observing RSS=340MiB—did the JVM exceed its heap limit?

**Answer:** Not necessarily. RSS includes native memory, metaspace, thread stacks, direct buffers, and other JVM structures outside the Java heap.

**Question 5.** Why can comparing `getCollectionTime` between G1 and ZGC mislead?

**Answer:** Collection activities and concurrent phases have different semantics; total bean time is not a GC pause histogram and does not directly equal app pause duration.

**Question 6.** On JDK 24+, which flag selects ZGC?

**Answer:** `-XX:+UseZGC`; generational ZGC is the current mode, and the `ZGenerational` option was removed.

**Question 7.** Why test both burst and steady state?

**Answer:** Allocation spikes, queue buildup, CPU saturation, and heap headroom can let a collector look good in steady state yet degrade under bursts.

**Question 8.** Writing "p99=5ms" without stating sample count, load, and measurement boundary—is that enough to choose a collector?

**Answer:** No. You must specify whether it is request or GC pause p99, the load level, measurement duration, sample size, and measurement error.

## 13. Takeaways

- **Choose GC by measured goals, not by name.** At minimum inspect end-to-end p99/p99.9, throughput, pauses, CPU, RSS, and errors.
- **Use default/G1 as the baseline** on HotSpot servers, then test ZGC/Parallel/Shenandoah against concrete objectives.
- **ZGC targets very low pauses** while requiring headroom/CPU and throughput checks; **Parallel prioritizes throughput**, **G1 balances**.
- **JDK 24+ ZGC is generational-only**—omit legacy `ZGenerational` flags; select generational Shenandoah only where supported by build/JDK.
- **`MaxGCPauseMillis` is only a goal**, and `getCollectionTime` does not replace pause histograms.
- **GC logs/JFR verify root causes**, yet final decisions rest on real application SLOs.
- **A toy benchmark only proves code/tools run**, never enough for production decisions.
- **Test under identical conditions, warm up, repeat, simulate bursts, check quotas**, and roll out with monitoring/rollback.

### Official and Current Technical Documentation

- [Oracle HotSpot GC Tuning Guide – Available Collectors (JDK 26)](https://docs.oracle.com/en/java/javase/26/gctuning/available-collectors.html): guidance on choosing G1, ZGC, Parallel, and trade-offs.
- [Oracle HotSpot GC Tuning Guide – G1 (JDK 25)](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): G1 as default on many configs; pause goal is not a hard guarantee.
- [Oracle HotSpot GC Tuning Guide – ZGC (JDK 24)](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): current ZGC and headroom for concurrent collection.
- [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): non-generational ZGC removed, `ZGenerational` gone.
- [OpenJDK JEP 377 – ZGC Production](https://openjdk.org/jeps/377): ZGC moved to production in Java 15.
- [OpenJDK JEP 379 – Shenandoah Production](https://openjdk.org/jeps/379): Shenandoah production in Java 15 on supporting builds.
- [OpenJDK JEP 490 – ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): ZGC transition on newer JDKs.
- [OpenJDK JEP 521 – Generational Shenandoah](https://openjdk.org/jeps/521): generational mode in JDK 25.
- [Oracle JDK 26 Troubleshooting – JFR Performance & GC](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html): analyzing GC pauses, stalls, and allocations with JFR.
- [Oracle JDK 26 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html): JFR, heap, and CPU events.