# Overload Testing and Recovery When Measuring GC in Java 15+

## 1. Objective: Find Breaking Points and Prove the System Recovers

A Java service may perform smoothly under normal load yet destabilize when **object allocation rate**, concurrent request count, live-set size, or queue/cache retention spikes abruptly. The garbage collector (GC) works to reclaim memory, yet still competes with application threads for CPU, memory bandwidth, and heap headroom.

**Overload/stress** testing does not merely ask "Does the JVM throw `OutOfMemoryError`?". It must establish:

1. What the **supported load** is while meeting p95/p99 latency, throughput, and error-rate targets.
2. Where the **saturation point** lies and what early symptoms appear: growing queues, CPU throttling, allocation stalls, GC pauses, timeouts, or errors.
3. When load **exceeds capacity**, whether the application enforces **resource bounds**, **backpressure/load shedding**, and controlled error responses rather than accepting work until collapse.
4. Once load subsides, whether **latency, error rate, backlog, heap usage, and healthy instance count** return to acceptable thresholds within a defined deadline.
5. If a severe failure occurs (OOM, container OOMKilled, restart), whether the **service** recovers via its supervisor/orchestrator without data loss or idempotency violations.

**Distinguish three concepts:**

- **GC is running:** the collector has been identified and GC logs/events are visible.
- **The test completed:** the test program/workflow did not fail during that specific run.
- **Recovery meets requirements:** the service returned to a steady state meeting SLOs and recovery criteria; this conclusion requires multi-run metrics, never just exit code 0.

This lesson applies to **Java 15+**, prioritizing APIs and flags still current on **JDK 17, 21, and 24–26**. Self-contained Java examples compile with `javac --release 17`. GC options are HotSpot parameters depending on JDK/vendor/OS; never assume every collector is supported on every runtime.

## 2. How GC Gets Overloaded and Its Impact on the Application

When application code calls `new` continuously, the JVM must allocate object memory. Unreachable objects can be reclaimed by GC, yet **GC cannot create infinite memory**, nor can it resolve unbounded data retention.

```text
Higher request rate / larger payloads / wider batches
                |
                v
       Allocation rate rises (MiB/s)
                |
                +-- short-lived objects ---> GC must reclaim frequently
                |
                +-- retained objects ------> live set / old occupancy rises
                |
                +-- large objects ---------> humongous / fragmentation pressure
                |
                v
      GC work + CPU + memory bandwidth + heap headroom
                |
                +-- sufficient capacity --> latency/throughput stable
                |
                +-- near threshold -------> frequent GC cycles, queueing, p99 rises
                |
                +-- beyond threshold -----> allocation stalls / Full GC /
                                            OOME / process death
                |
                v
  Reduce load, drain backlog, verify recovery
```

**Allocation rate** and **heap occupancy** are not the same number:

- Allocating 500 MiB of short-lived objects over **an interval** while keeping only 20 MiB reachable may not require a 500 MiB heap at any single instant.
- Retaining 200 MiB in caches/queues while allocating new objects can starve GC of free space even if average allocation rate is moderate.
- A system with short GC pauses can still suffer **pacing/allocation stalls**, CPU exhaustion, timeouts, or thread-pool saturation.

**GC pressure does not mean GC is the root cause.** Unbounded queues, retry storms, DB bottlenecks, slow downstream services, thread contention, or low CPU quotas can cause allocations to pile up so GC comes under pressure as a **symptom**. Measure both the request path and GC to tell them apart.

## 3. Test Types That Must Be Kept Separate

| Test type | How load is applied | Question to answer |
|---|---|---|
| **Baseline** | Light/steady load after warm-up | Under normal load, what are p95/p99, GC rate, and memory footprint? |
| **Ramp / step test** | Increase request rate or concurrency in steps | At what threshold do latency/errors/queues begin climbing sharply? |
| **Spike / burst** | Sudden short-term load surge | Can headroom and autoscaling/backpressure absorb the peak? |
| **Sustained stress** | Hold above declared capacity | Does the system degrade gracefully or collapse in a cascade? |
| **Soak / endurance** | Moderate or high load over a long period | Are there memory leaks, growing backlogs, fragmentation, or worsening GC trends? |
| **Recovery** | Drop load from stress back to baseline and measure per window | Do p99/errors/heap/backlog return within targets, and how fast? |
| **Fault injection** | Isolate restarts, OOM, node loss, CPU throttling | Are failures handled and services/data recovered as designed? |

**Avoid defining "stress" with a single number like `-Xmx128m`.** A tiny heap may expose bugs/pressure faster, yet production has different heaps, live sets, and concurrency. A meaningful stress test requires a **workload profile** tied to a described environment.

Example distinction:

```text
normal:  400 requests/s for 10 minutes
step 1:  600 requests/s for 5 minutes
step 2:  800 requests/s for 5 minutes
spike:  1600 requests/s for 30 seconds
return:  400 requests/s, observe for 5 more minutes
```

This is an **illustrative scenario**, not valid capacity limits for every service. Choose rates, durations, and concurrency from real capacity/SLOs rather than applying these numbers directly to production.

## 4. Before Running: Define Pass Criteria and Environment

A test can produce impressive charts yet yield no actionable conclusion without upfront **acceptance criteria**.

Specify clearly:

- **SLO under supported load:** e.g., p99 request latency no higher than **200 ms** and error rate under **1%** within declared load. These numbers are **illustrative assumptions**, not Java standards.
- **Controlled overload:** requests beyond capacity should receive `429`, `503`, or an appropriate response within a deadline rather than hanging or queueing unboundedly. Define how rejections vs. service errors count toward SLOs.
- **Recovery:** after load returns to normal, within **2 minutes** p99 and error rate return below those thresholds, backlogs drain, and instances remain healthy. This too is an **example requirement**, not universal.
- **No contract-violating data loss:** verify idempotency, duplicate requests, and retry semantics; pretty latency numbers do not excuse corrupted data.
- **Resource bounds:** heap/RSS, container memory, CPU quota, thread/connection pools, queue depth, and eviction policies.
- **Load scope limits:** authorized staging/lab environments only, isolated from real downstream/tenants, synthetic data, and an abort plan.

**Baselines must be equivalent:** same JDK build, GC, `-Xms/-Xmx`, CPU limits, hardware, traffic mix, dependency latency, and warm-up when evaluating a change. Changing collector and doubling RAM in the same test prevents attributing improvement to the collector.

## 5. How Does the Workload Profile Affect GC?

Capacity depends not just on requests/s, but on **what each request allocates and how long it stays live**.

| Factor | When it changes | What to measure |
|---|---|---|
| **Request size / JSON complexity** | Larger object graphs, more arrays and Strings | Allocated bytes/request, allocations/s, CPU |
| **Concurrency** | Many concurrent live requests | Live request objects, queues, threads, peak heap |
| **Cache/retention** | Keys or results kept long-term | Live set, old-generation occupancy, eviction |
| **Batch size** | One request allocates many objects at once | Allocation bursts, p99, GC pauses |
| **Large payloads** | Humongous allocations or direct buffers | Fragmentation, RSS, large-object allocation failures |
| **Retries/timeouts** | Failed requests come back | Retry amplification, queue growth, churn |
| **Slow downstream** | Requests hold state longer | Object lifetimes, pending futures, backlog |
| **GC CPU** | Concurrent GC shares CPU with app | Throughput, CPU saturation, allocation stalls |
| **Native/direct memory** | `ByteBuffer.allocateDirect`, JNI, TLS | RSS/OOMKilled even before heap reaches `-Xmx` |

**Workloads with the same RPS but different allocation rates** are not equivalent tests. An endpoint returning large documents allocates far more than a health-check endpoint at identical request throughput.

Include a **request mix** or endpoint-split workload rather than a single trivially light route. To test memory pressure, combine **short-lived allocations** and **long-lived live set** instead of just allocating one huge array and holding it forever.

## 6. Metrics to Collect Simultaneously

| Metric | Unit / how to observe | Role in stress/recovery |
|---|---|---|
| **Arrival rate / offered load** | requests/s attempted by load generator | Knows requested load, distinct from completed requests |
| **Completed throughput** | successful requests/s | Measures actual achieved capacity |
| **Latency p50/p95/p99/p99.9** | ms of end-to-end request | Detects tail latency; never replace with average |
| **Timeouts / errors / rejections** | counts and rates, broken down by type | Distinguishes controlled fail-fast from instability |
| **In-flight / pending / queue depth** | count, age of oldest item | Spots backlogs masking overload |
| **Allocation rate** | MiB/s, allocated bytes/request | Measures object creation rate and spikes |
| **Live set / heap used/committed/max** | MiB and ratios over time | Tracks reachable data and headroom |
| **GC cycles, pause histogram** | count, duration, percentiles | Separates GC activity from GC stop-the-world pauses |
| **GC CPU/concurrent work** | time/CPU utilization | Evaluates overhead and collector pace |
| **Allocation stalls / pacing** | count and wait duration | Can degrade p99 even when GC pauses stay short |
| **Full GC / degenerated GC** | count, duration | Signals collector pressure or fallback recovery mode |
| **Process RSS / container memory** | MiB, OOMKilled events | Detects native memory exceeding budget |
| **CPU throttling / saturation** | quota throttling, utilization | Concurrent GC lacks sufficient CPU |
| **Recovery time** | seconds from load drop to meeting thresholds | Primary resilience criterion |
| **Restart count / healthy replicas** | count over time | Evaluates process/service-level recovery |

**Do not equate `GarbageCollectorMXBean.getCollectionTime()` with total application stop time across all collectors.** Across G1, ZGC, Shenandoah, and other JVMs, bean names, count/time semantics, and `-1` support differ. To measure true GC pauses, prefer **GC logs/JFR events** documented for your VM version.

## 7. Current Java Tooling: GC Logs, JFR, JMX, and External Metrics

### 7.1. Unified GC Logging

With HotSpot Java 17+:

```bash
java -Xms64m -Xmx256m -Xlog:gc*=info:file=gc-stress.log:uptime,level,tags -cp . GcOverloadRecoveryDemo
```

`-Xlog` syntax is the current mechanism. The file records JVM events (collector-dependent), including startup, cycles, and other GC data.

When running on **PowerShell**, quote `-XX` and `-Xlog` arguments properly:

```powershell
java '-Xms64m' '-Xmx256m' '-Xlog:gc*=info:file=gc-stress.log:uptime,level,tags' -cp . GcOverloadRecoveryDemo
```

GC logs can change **field names, tags, counts, and timing** across JDK/collectors. Do not snapshot raw files for cross-version QA; inspect signals meaningful to the actual collector, and protect disk quotas/rotation/retention.

### 7.2. Java Flight Recorder (JFR)

**JFR** is the built-in observability tool in current OpenJDK/HotSpot; depending on template/config, it captures GC, allocations, CPU, thread stalls, and related events.

For a running process, use:

```text
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> JFR.start name=GcStress settings=profile duration=60s filename=gc-stress.jfr
jcmd <PID> JFR.check
```

`<PID>` is a placeholder to **replace with the real PID**, without typing angle brackets in the shell. `JFR.start` writes to the specified path if runtime/JFR/tooling/permissions permit. Event names and settings depend on JDK and template, so verify desired events **are actually enabled**.

JFR/heap dumps can contain class details, stack traces, or sensitive application data; enforce **access controls, retention, and output paths**. Never enable full tracing in production or dump heaps in multi-tenant environments without authorization.

### 7.3. JMX/`ManagementFactory`

Java provides APIs:

```java
ManagementFactory.getGarbageCollectorMXBeans();
ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
```

These are **illustrative expressions inside a class with `import java.lang.management.ManagementFactory;`** that read GC counts/times and heap memory usage; however:

- `getCollectionCount()` may return **`-1`** if unsupported by the VM.
- `getCollectionTime()` has VM/collector-dependent semantics and **does not replace a pause histogram**.
- `MemoryUsage.getUsed()` is a heap snapshot, **not an allocation rate**.
- Bean or pool names differ across collectors/JDKs; never hardcode `"G1 Young Generation"`, `"ZGC Cycles"`, or similar names as the sole check that a collector is active.

### 7.4. Metrics Outside the JVM

Also collect **CPU quota/throttling**, RSS/working set, container OOMKilled events, reverse-proxy/LB request metrics, queue depth, thread pools, and dependency latencies. A bad GC episode may be a consequence of a **slow downstream service**, not a GC tuning defect.

All sources should have **synchronized timestamps** for spike correlation. Never rely on a single test-wide average graph to declare recovery.

## 8. Designing a Safe Lab: Three Phases and Bounded Allocations

The lab below runs **in a standalone test process**, with no network traffic and no real external service. We generate a bounded-loop `byte[]` workload to observe GC and verify the code keeps operating after a high-allocation phase.

**Default lab configuration:**

| Phase | Batches | Per batch | Total payload allocated |
|---|---:|---:|---:|
| **Baseline** | 128 | 8 arrays × 32 KiB | **32 MiB** |
| **Burst** | 2048 | 8 arrays × 32 KiB | **512 MiB** |
| **Post-burst** | 128 | 8 arrays × 32 KiB | **32 MiB** |
| **Retained live data** | 256 arrays | 64 KiB/array | **16 MiB** |
| **Total created across 3 phases** | — | — | **576 MiB** transient payload |
| **Including retained region created** | — | — | **592 MiB** payload over time |

**576 MiB of transient allocations does not mean the JVM needs 576 MiB of heap at once.** Loop arrays continuously overwrite references; most objects become unreachable and can be reclaimed. The lab uses `-Xmx256m` with **16 MiB live retained** to leave free headroom. It **does not force the JVM to OOM** and **is not an HTTP traffic load test**.

Specifically: a high-allocation test that finishes quickly has not necessarily reached **saturation/overload**. The term "burst" in this lab means only a phase with **greater total allocation**, whereas actual JVM saturation must be proven via observed rates, CPU, GC cycles, queues, or stalls. Never re-label the output as "the app handles 512 MiB/s", because the program **does not pace to a fixed rate**.

### 8.1. Safety Bounds

The code defaults `demo.burstBatches` to **2048**, accepting only **1–8192**. Each batch creates **256 KiB of transient data**. This is a programmatic guard against an infinite loop, **not a safe limit for every machine**. At `8192`, total transient allocations can be large over time; adjust only in an authorized sandbox/lab.

Do not run multiple copies concurrently on production machines, in containers sharing critical resources, or with real user data/credentials.

## 9. Complete Java 17+ Program

The program allocates arrays in RAM, holds a small live set, samples **batch allocation durations**, inspects GC beans, and prints **11 deterministic lines** under the tested default settings. Set `demo.showMetrics=true` to print measured rates and p99, while **not expecting identical timing values across different machines**.

### 9.1. Create `GcOverloadRecoveryDemo.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.ref.Reference;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public final class GcOverloadRecoveryDemo {
    private static final int KIB = 1024;
    private static final int MIB = KIB * KIB;
    private static final int BLOCK_SIZE = 32 * KIB;
    private static final int BLOCKS_PER_BATCH = 8;
    private static volatile byte[] observable;

    private static final class Phase {
        final int batches;
        final long bytes;
        final long elapsedNanos;
        final long p99BatchNanos;
        final long checksum;

        Phase(int batches, long bytes, long elapsedNanos,
                long p99BatchNanos, long checksum) {
            this.batches = batches;
            this.bytes = bytes;
            this.elapsedNanos = elapsedNanos;
            this.p99BatchNanos = p99BatchNanos;
            this.checksum = checksum;
        }
    }

    private static Phase runPhase(int batches) {
        long[] batchLatency = new long[batches];
        long totalChecksum = 0;
        long started = System.nanoTime();
        for (int i = 0; i < batches; i++) {
            long batchStarted = System.nanoTime();
            for (int j = 0; j < BLOCKS_PER_BATCH; j++) {
                byte[] block = new byte[BLOCK_SIZE];
                block[0] = (byte) (i + j);
                observable = block;
                totalChecksum += Byte.toUnsignedInt(block[0]);
            }
            batchLatency[i] = Math.max(1L, System.nanoTime() - batchStarted);
        }
        long elapsed = Math.max(1L, System.nanoTime() - started);
        Arrays.sort(batchLatency);
        int index = Math.max(0, (int) Math.ceil(0.99 * batches) - 1);
        return new Phase(batches, (long) batches * BLOCKS_PER_BATCH * BLOCK_SIZE,
                elapsed, batchLatency[index], totalChecksum);
    }

    private static long gcCount() {
        long sum = 0L;
        boolean anySupported = false;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionCount();
            if (value >= 0) {
                sum += value;
                anySupported = true;
            }
        }
        return anySupported ? sum : -1L;
    }

    private static double allocationRateMiBps(Phase phase) {
        return (phase.bytes / (double) MIB)
                / (phase.elapsedNanos / 1_000_000_000.0);
    }

    public static void main(String[] args) {
        int burstBatches = Integer.getInteger("demo.burstBatches", 2048);
        if (burstBatches < 1 || burstBatches > 8192) {
            throw new IllegalArgumentException("demo.burstBatches must be 1..8192");
        }

        final int baselineBatches = 128;
        final int recoveryBatches = 128;
        List<byte[]> retained = new ArrayList<>();
        for (int i = 0; i < 256; i++) {
            byte[] block = new byte[64 * KIB];
            block[0] = (byte) i;
            retained.add(block);
        }

        long gcBefore = gcCount();
        Phase baseline = runPhase(baselineBatches);
        Phase burst = runPhase(burstBatches);
        Phase recovery = runPhase(recoveryBatches);
        long gcAfter = gcCount();

        boolean samplesValid = baseline.p99BatchNanos > 0
                && burst.p99BatchNanos > 0 && recovery.p99BatchNanos > 0;
        boolean ratesPositive = allocationRateMiBps(baseline) > 0
                && allocationRateMiBps(burst) > 0
                && allocationRateMiBps(recovery) > 0;
        boolean gcMonotonicOrUnsupported = gcBefore < 0 || gcAfter < 0
                || gcAfter >= gcBefore;

        System.out.println("gcBeansPresent="
                + !ManagementFactory.getGarbageCollectorMXBeans().isEmpty());
        System.out.println("baselineAllocatedMiB=" + (baseline.bytes / MIB));
        System.out.println("burstAllocatedMiB=" + (burst.bytes / MIB));
        System.out.println("recoveryAllocatedMiB=" + (recovery.bytes / MIB));
        System.out.println("retainedPayloadMiB=" + (256L * 64 * KIB / MIB));
        System.out.println("allPhasesCompleted=true");
        System.out.println("postBurstOperationsSucceeded=" + (recovery.batches == recoveryBatches));
        System.out.println("p99SamplesMeasured=" + samplesValid);
        System.out.println("allocationRatesPositive=" + ratesPositive);
        System.out.println("gcCountMonotonicOrUnsupported=" + gcMonotonicOrUnsupported);
        System.out.println("checksum=" + (baseline.checksum + burst.checksum + recovery.checksum));

        if (Boolean.getBoolean("demo.showMetrics")) {
            System.out.printf(Locale.ROOT,
                    "observedRatesMiBps=%.1f,%.1f,%.1f%n",
                    allocationRateMiBps(baseline),
                    allocationRateMiBps(burst), allocationRateMiBps(recovery));
            System.out.printf(Locale.ROOT,
                    "observedP99BatchMs=%.3f,%.3f,%.3f%n",
                    baseline.p99BatchNanos / 1_000_000.0,
                    burst.p99BatchNanos / 1_000_000.0,
                    recovery.p99BatchNanos / 1_000_000.0);
            System.out.println("gcCountDelta="
                    + (gcBefore >= 0 && gcAfter >= 0 ? gcAfter - gcBefore
                            : "UNAVAILABLE"));
        }
        Reference.reachabilityFence(retained);
    }
}
```

### 9.2. Compile and Run

Save source as UTF-8 in a test-only directory:

```bash
javac --release 17 -encoding UTF-8 GcOverloadRecoveryDemo.java
java -XX:+UseG1GC -Xms64m -Xmx256m -cp . GcOverloadRecoveryDemo
```

**Exact verified stdout** on **OpenJDK Zulu 24.0.2, HotSpot, Windows** with G1, ZGC, and Shenandoah run in **separate processes**:

```text
gcBeansPresent=true
baselineAllocatedMiB=32
burstAllocatedMiB=512
recoveryAllocatedMiB=32
retainedPayloadMiB=16
allPhasesCompleted=true
postBurstOperationsSucceeded=true
p99SamplesMeasured=true
allocationRatesPositive=true
gcCountMonotonicOrUnsupported=true
checksum=2226176
```

**Important:** this is a **demo-specific result in a test environment**, not a promise that every JVM/OS exposes GC beans or fits every memory limit. Systems running on different VMs or tight memory may fail. Values like `gcBeansPresent=true` may not be portable across all VMs, and the test completing **does not prove an HTTP service recovered to its p99 SLO**.

### 9.3. Which Parts of the Output Are Invariant?

- **`baselineAllocatedMiB=32`**: `128 × 8 × 32 KiB`.
- **`burstAllocatedMiB=512`**: `2048 × 8 × 32 KiB`.
- **`recoveryAllocatedMiB=32`**: same batch count as baseline.
- **`retainedPayloadMiB=16`**: `256 × 64 KiB` arrays held in the `List`.
- **`checksum=2226176`**: sum of all `Byte.toUnsignedInt(block[0])` assigned by the program in the loops.
- **`gcCountMonotonicOrUnsupported=true`**: GC count did not decrease if supported, or an unsupported `-1` sample was handled properly. It **does not** guarantee at least one GC cycle ran.
- **`allPhasesCompleted=true`**: printed only after all loops finish without an uncaught exception; does not replace an application health check.
- **`postBurstOperationsSucceeded=true`**: the code completed **128 batches after the burst**, not proof that latency returned to SLO.

The code uses the `volatile` field `observable` to publish newly allocated objects, limiting dead-code elimination of unobservable allocations. `Reference.reachabilityFence(retained)` ensures the retained list remains reachable until test end. This is an artificial model, not a real service's retention pattern.

### 9.4. Why Does Total Allocation Exceed `-Xmx` Yet the Program Still Runs?

Total **592 MiB of payload over time** (including retained arrays) differs from **592 MiB simultaneously live**. Short-lived arrays are reclaimed by GC and their heap space reused within the `256 MiB` max heap. Other objects, class metadata, and object headers also consume memory outside the byte-array payload totals tracked here.

Do not conclude "the JVM can hold 592 MiB at once inside a 256 MiB heap", nor assume a minimum GC cycle count from the program's total bytes. Collector behavior, timing, and heap policy decide what happens at runtime.

## 10. Enabling Detailed Metrics: Rate, Batch p99, and GC Count

You can run:

```bash
java -XX:+UseG1GC -Xms64m -Xmx256m -Ddemo.showMetrics=true -cp . GcOverloadRecoveryDemo
```

Three **additional** lines will look like:

```text
observedRatesMiBps=3612.0,9713.0,13192.6
observedP99BatchMs=0.062,0.077,0.022
gcCountDelta=12
```

**This is only one observed run on a test machine**, not fixed expected stdout. Rates, p99, and GC counts can vary widely across runs even on the same host due to JIT, scheduler, CPU, GC activity, system load, and platform. Never use those three sample numbers as thresholds.

`observedRatesMiBps` reports, in order:

```text
baseline MiB/s, burst MiB/s, post-burst MiB/s
```

They are computed as **bytes explicitly allocated by the test code** divided by `System.nanoTime()` wall-clock duration. This is **not total JVM-wide object allocation**, not GC reclaim rate, and not request/s capacity.

`observedP99BatchMs` is the 99th percentile of **8-array batch allocation duration** in each phase. It is **not HTTP request p99**; there is no network, queue, serialization, downstream, or server thread pool. If the burst phase shows lower p99 than baseline on one run, that may stem from JIT/warm-up and sampling, **not** proof that stress makes applications faster.

### How p99 Is Computed in the Demo

For a set of `N` batch latencies, the code sorts values ascending and picks index:

```text
index = max(0, ceil(0.99 × N) - 1)
p99   = sortedLatency[index]
```

This is the **nearest-rank percentile** method for lab data. When measuring real systems, ensure **enough samples** per window, use a consistent percentile definition, and distinguish windowing, sampling, completion latency, and offered-load latency.

### Why Is p99 Not Printed as a Fixed Number?

Even with identical payloads and checksums, allocation timings depend on GC/JIT/CPU, so a hardcoded "exact stdout" containing three floating-point p99 numbers would be brittle and wrong. The demo prints a deterministic **`p99SamplesMeasured=true`**, while providing p99 values in diagnostic mode **for learners to observe directly**.

## 11. Comparing G1, ZGC, and Shenandoah Properly

Java/HotSpot supports multiple collectors depending on version/runtime. A valid test must launch a **separate JVM per collector**; never attempt to switch GC via `System.setProperty` inside the same process.

On a **JDK verified to support these collectors**:

```bash
java -XX:+UseG1GC -Xms64m -Xmx256m -Xlog:gc=info:file=g1-gc.log:uptime,level,tags -cp . GcOverloadRecoveryDemo
java -XX:+UseZGC -Xms64m -Xmx256m -Xlog:gc=info:file=zgc-gc.log:uptime,level,tags -cp . GcOverloadRecoveryDemo
java -XX:+UseShenandoahGC -Xms64m -Xmx256m -Xlog:gc=info:file=shenandoah-gc.log:uptime,level,tags -cp . GcOverloadRecoveryDemo
```

On the tested **OpenJDK 24.0.2**, **G1, ZGC, and Shenandoah** all compiled and ran the program with **matching 11-line stdout** and produced GC logs. **Do not** assume every JDK vendor, platform, or version supports all three options. If a VM lacks a collector, the JVM may refuse to start; the proper result is **UNSUPPORTED CONFIGURATION**, not "the GC lost the benchmark".

### What Comparisons Must Keep Fair

- Same JDK major/minor/vendor whenever possible; if different, disclose explicitly.
- Same `-Xmx`, `-Xms`, container memory/CPU limits, and OS policies.
- Same traffic mix, arrival rate, duration, concurrency policy, and warm-up.
- Same cache/dataset state and downstream systems.
- Multiple runs with rotated order if needed to reduce thermal throttling/OS state bias.
- Compare **app latency/errors/throughput, GC pauses, CPU, RSS, allocation stalls, and recovery**—never GC cycle counts alone.

**A "better" collector depends on goals:** G1 may suit throughput and footprint for many services; ZGC and Shenandoah may improve low-pause latency on suitable workloads, while concurrent work carries CPU/RAM trade-offs. A few hundred MiB of transient allocations in a demo is insufficient to rank collectors.

**Current versions:** from JDK 24, ZGC supports generational mode only; Shenandoah has its own generational history/mode (JDK 25+). Do not use removed transition flags or assume collectors share identical lifecycle flags. This lesson prioritizes **standard supported startup flags** rather than microtuning from outdated guides.

## 12. Why Load Tests Must Avoid *Coordinated Omission*

When a load generator sends the next request **only after the previous request finishes**, a slowing system automatically receives fewer requests. Recording statistics only on completed requests while ignoring intervals when clients would have sent requests can make p99 **look artificially better** than under a real arrival rate.

This issue is commonly called **coordinated omission**.

### 12.1. Closed-Loop vs. Open-Loop

- **Closed-loop:** each client/virtual user sends the next request after the prior one completes. Useful for modeling a fixed user pool, though offered load drops automatically when the server slows.
- **Open-loop / arrival-rate:** the generator attempts to emit requests on a fixed arrival schedule without slowing offered load when responses lag. Appropriate for measuring how a service reacts to fixed incoming traffic, provided the generator itself has sufficient capacity.

No single model fits every product. Choose based on real workloads and **explicitly report** the generator type; in capacity/overload tests, never look only at completed throughput and forget **offered RPS**.

### 12.2. Is Low Latency Always a Pass?

No. For example:

```text
Offered load       : 2000 requests/s
Completed          : 800 requests/s
Rejected/Timed out : 1200 requests/s
p99 successful only: 25 ms
```

Looking only at `p99 successful=25ms` makes things look fine, yet **60% of requests failed to complete successfully**. Track **timeouts, rejections, backlogs, and deadline violations** separately. SLO definitions must state whether shed requests count against the error budget or are permitted behavior under overload.

**Do not drop timed-out requests from test metrics merely because they lack a normal completion latency.** Record outcomes and deadlines; in latency histograms, define how incomplete requests are accounted.

## 13. Backpressure, Bounded Queues, and Load Shedding Are Resilience

A service can avoid OOME by **not retaining unbounded queued work**. Current application-tier measures include:

- **Bounded thread/connection pools:** cap concurrent work; never spawn arbitrary threads per request.
- **Bounded queues:** cap waiting requests/tasks, avoiding millions of queued DTOs or `CompletableFuture`s causing live-set growth.
- **Admission control:** reject cleanly when capacity is full.
- **Backpressure:** downstream/clients slow down or send only when slots open.
- **Timeouts + deadline propagation:** expired requests stop holding objects/resources needlessly.
- **Retry budgets + jitter:** prevent "retry storms" from re-overloading a recovering service.
- **Circuit breakers:** when downstream fails repeatedly, stop sending extra load and probe recovery safely.
- **Autoscaling:** adds capacity over time, yet **is not an instant fix** for sub-second bursts due to startup/warm-up lag.

**Load shedding can signal a healthy system** under excess load: some requests fail fast, while accepted requests stay stable and recovery is rapid when load drops.

However, never treat `429`/`503` as "success": report **rejection rates and error budgets transparently**, and verify API/client retry contracts. If a payment API times out after already committing a transaction, retrying without an idempotency key can corrupt business state.

### Application-Level Decision Diagram

```text
Incoming request
     |
     +-- deadline expired? ---> return timeout/reject per contract
     |
     +-- processing slot & queue below threshold?
             |
             +-- yes ---> accept, process, release slot in finally
             |
             +-- no ----> reject fast / backpressure
                                   |
                                   v
                        track admitted/rejected
```

GC tuning cannot magically rescue an unbounded queue. While live objects stay referenced inside a queue, GC **cannot** free them.

## 14. Measuring Recovery Verifiably

**Recovery** needs explicit timestamps and criteria:

```text
T0  baseline load starts
T1  spike/stress starts
T2  stress ends; offered load returns to baseline
T3  request p99/errors/queues/healthy replicas meet criteria
    across N consecutive observation windows
Recovery time = T3 - T2
```

Do not declare "recovered immediately at T2" just because clients stopped sending extra load. The system may still hold backlogs, pending retries, concurrent GC work, Full GCs, uncollected old objects, or restarting replicas.

### Example Structured Acceptance Criteria

Suppose a service declares at baseline:

```text
Illustrative targets (NOT universal standards):
  latency p99 <= 200 ms
  errors < 1% under supported load
  queue depth <= 100
  at least 2 healthy replicas
  recovery <= 120 s after offered load returns to baseline
```

To avoid relying on a few lucky samples, define **10-second windows** and require, say, **3 consecutive windows** meeting all conditions. Durations and thresholds must be agreed upfront before running—never just a single HTTP 200 health check.

**Recovery may span multiple layers:**

1. **Application recovery:** accepting new requests, queues drained, circuit breakers closed if appropriate, no hidden data corruption.
2. **GC/memory recovery:** no ongoing memory/GC errors, heap used/live stable at new load with enough headroom; do not require committed heap/RSS to drop immediately to pre-stress values.
3. **Infrastructure recovery:** readiness, replica count, restart count, and memory throttling back to normal.
4. **Data recovery:** accepted work is neither lost nor duplicated beyond contract; retries and idempotency verified.

**Committed heap need not shrink back to initial levels for an app to be recovered:** JVMs often keep committed heap for reuse. Conversely, if heap used is low while backlogs keep growing and errors stay high, the service has **not** recovered.

## 15. Testing OOM and Process Death Safely

The demo **deliberately avoids triggering `OutOfMemoryError`**. OOM and failover testing are separate tasks that can affect data, filesystems, heap dumps, pods, and downstream dependencies.

When testing **OOM handling / restarts**:

- Run only in an **isolated, authorized sandbox/staging environment** with synthetic data and resource limits.
- Maintain a **process boundary**: when a JVM dies, an external test harness records exit status, OOMKilled, restart count, and health state. Code inside the OOMing JVM **is not** a reliable sole reporter of "recovered".
- Enforce strict memory/CPU quotas; verify neighbor containers remain unaffected.
- Inject one failure mode at a time to isolate causality.
- Verify readiness/liveness probes, replica replacement, backlog/idempotency, and client behavior post-restart.
- Never run unbounded allocation loops just to "see when it dies".
- If using `-XX:+HeapDumpOnOutOfMemoryError`, dumps can hold sensitive data; configure **path, quota, permissions, and retention**, and never store them with public logs.

**Key distinction:** `OutOfMemoryError: Java heap space` is a JVM error when heap allocation fails. **OOMKilled** from an OS/container memory limit can kill the process without a Java exception or cleanup hook. They are not the same signal, and monitoring/recovery differ.

### Should You `catch (OutOfMemoryError)` and Keep Serving?

Do not treat catching `OutOfMemoryError` as a general strategy for safe recovery: under memory exhaustion, loggers, exception formatters, cache cleanup, or response allocation can also fail. Specialized systems may handle specific allocation failures under tested contracts, while **process/orchestrator-level** recovery generally needs separate design.

**Never use `System.gc()` as a default "OOME rescue" tool.** It is a hint/request depending on collector/config, can hurt latency, and cannot free reachable objects.

## 16. Interpreting GC Logs Under Overload

Once you have GC logs and a workload timeline, inspect the **exact relevant phase** rather than just grepping keywords.

| Signal | Possible meaning | Investigation step |
|---|---|---|
| GC cycles jump sharply | Rising allocation pressure or shrinking headroom | Compare allocation rate, live set, throughput in same window |
| Pause histogram spikes | GC/safepoints halting application | Correlate with request p99, CPU/scheduling, collector phase |
| `Pause Full` (G1) | Full GC can take substantial time | Check allocation failure, humongous objects, retained/old occupancy |
| ZGC allocation stalls | Concurrent GC falling behind allocation | Check heap headroom, live set, rate, CPU |
| Shenandoah pacing | Mutators throttled so GC catches up | Separate pacing delay from stop-the-world pauses |
| Shenandoah degenerated/full | Collector recovery incurs longer pauses | Check reserve/free-set, allocation bursts, fragmentation |
| Heap used rises and stays up | Growing retained set or GC phase timing | Use JFR/heap profiling and queue/cache instrumentation |
| High GC CPU, lower app throughput | CPU contention with concurrent GC or overhead | Compare collectors, CPU quota, thread allocation |
| Container RSS rises continuously | Heap + native/direct buffers/threads | Separate committed heap from native memory and page cache |
| Errors during load ramp-down | In-flight requests or leaked resources | Check draining, deadlines, cleanup, thread states |

Do not assume a Full GC always has one cause like "heap too small". It may stem from memory leaks, humongous fragmentation, explicit `System.gc()`, native pressure, or specific heap policies; use timestamps, logs, and profiles to pinpoint.

**GC logs are not an SLO:** even if no GC pause exceeds 1 ms, users may hit request timeouts from queues or dependencies. Always combine external metrics.

## 17. Comparative Experiment Across Multiple Heap Sizes

To observe how headroom affects GC, launch **three separate JVMs** with the default demo workload:

```bash
# 128 MiB heap (can create higher pressure)
java -XX:+UseG1GC -Xms64m -Xmx128m -Xlog:gc=info -cp . GcOverloadRecoveryDemo

# 256 MiB heap used in QA baseline
java -XX:+UseG1GC -Xms64m -Xmx256m -Xlog:gc=info -cp . GcOverloadRecoveryDemo

# 512 MiB heap for further comparison
java -XX:+UseG1GC -Xms64m -Xmx512m -Xlog:gc=info -cp . GcOverloadRecoveryDemo
```

**These commands are for lab environments only**; there is no guarantee GC count, p99, or rates scale linearly. Raising `-Xmx` can alter GC ergonomics for young generation size, heap regions, or GC thresholds, shifting cycle counts.

A reliable experiment inspects:

- `p99` across multiple runs with sufficient sample counts.
- Whether allocation rate and work completed remain equivalent.
- Whether live set/retention is stable without warm-cache drift or leaks across runs.
- GC pauses and CPU time, not cycle count alone.
- Total RSS/native memory and container budget.
- Startup/JIT warm-up and OS noise.

**Do not equate "bigger heap" with "always better recovery":** larger heaps add headroom for some workloads yet consume more RAM, affect density/cost, and alter GC scheduling. Sustainable fixes often reduce object churn, bound queues, or plug leaks rather than endlessly growing heap.

## 18. Building a Test Matrix for CI and Release Workflows

Automated test suites can separate **smoke**, **load**, **stress**, and **chaos/failover** tests. Not every PR needs cluster-breaking stress runs.

| Test tier | When to run | Pass/fail criteria |
|---|---|---|
| **In-JVM unit/smoke** | Frequent PR/CI | Demo compiles, passes output invariants, does not hang, exits 0 |
| **Integration/GC config** | Image build or JDK/GC flag change | Collector supported, GC logs/JFR work, heap flags valid |
| **Performance baseline** | Scheduled releases | p95/p99, throughput, error rate vs. history/SLO in standard env |
| **Stress/soak** | Release gate / off-hours schedule | Saturation, GC stalls, queue bounds, stability under high load |
| **Recovery test** | Release gate for critical services | Meets SLOs after load drop within deadline |
| **Fault-injection/chaos** | Isolated staging, authorized | Restarts/failover, idempotency, backlog drain, no contract-violating loss |

### 18.1. Useful Smoke Checks

For the sample class, verify:

- `javac --release 17` succeeds.
- `java -XX:+UseG1GC -Xms64m -Xmx256m` exits **0** on a compatible HotSpot VM.
- All 11 output lines match the provided reference **for the default configuration**.
- `gc-stress.log` exists when `-Xlog` is enabled.
- Do not hardcode `gcCountDelta>0` across all VMs/workloads.
- If `-Ddemo.burstBatches` differs from 2048, **burst and checksum values change**; do not assert against default output.

### 18.2. Service-Level Overload Verification Outline

An external **out-of-process** test harness should record:

```text
test metadata:
  jdk, vendor, os, arch, heap flags, GC, pod CPU/memory limits
  load_generator + arrival rate schedule + request mix + concurrency
  app build version + dataset + dependency topology

time series:
  offered/s, completed/s, errors/s, rejects/s, timeouts/s
  request p50/p95/p99/p99.9 per window
  queue depth, in-flight, max queue age
  alloc MiB/s, GC pause histogram, stalls, cycles
  heap used/committed/max, process RSS, CPU throttling
  healthy replicas, restarts, OOMKilled, autoscaling events

conclusion:
  saturation threshold
  recovery T3-T2 and valid window count
  SLO pass/fail + error budget
  root cause evidence (not mere GC guesses)
```

This is a **suggested schema**, not a format emitted by Java itself. The test harness must compute percentiles and outcomes accurately without dropping timed-out requests.

## 19. Common Mistakes and How to Avoid Them

| Mistake | Why it is wrong | Better practice |
|---|---|---|
| Treating `java` exit 0 as "survived overload" | Only a tiny lab process finished | Stress by offered load and collect service metrics |
| Calling 512 MiB total allocation "512 MiB/s" | Does not divide by time | Compute `bytes / seconds` and state measurement scope |
| Treating 512 MiB transient as 512 MiB live set | Objects may already be dead and reclaimed | Track retention/heap occupancy |
| Looking only at average latency | Hides p99/p99.9 spikes | Percentiles/histograms with sufficient samples |
| Excluding timed-out requests from stats | Causes coordinated omission / biased reporting | Track offered, completed, timed-out, and deadlines |
| Measuring only successful requests | Service rejects 60% yet p99 looks "clean" | Evaluate error/rejection rates per SLO |
| Watching only GC cycle count | Many short cycles can hurt less than a few long pauses | Use GC pause histograms and app latency |
| Treating `GC MXBean collectionTime` as standard STW pause | Semantics depend on collector/JVM | Use GC logs/JFR pause events |
| Running soak tests too briefly | Memory leaks can take hours to surface | Run long enough and monitor live-set slope |
| Raising concurrency without recording actual RPS | Offered load is unknown and generator may bottleneck | Measure arrival rate and generator saturation |
| Only lowering `-Xmx` and calling it production stress | Differs from production resource profile | Use realistic load, heap, CPU quota, and state objective |
| Retrying infinitely on server overload | Retry storms worsen GC and queues | Retry budgets, exponential backoff + jitter |
| Using unbounded queues to "never drop requests" | Live set grows, causing OOM and unbounded latency | Bounded queues and admission control |
| Calling `System.gc()` to reset before recovery | Alters measured behavior and cannot free reachable objects | Measure natural recovery per service protocol |
| Assuming ZGC/Shenandoah can never stall | Concurrent collectors still need CPU/heap headroom | Monitor stalls, pacing, Full/Degenerated GCs |
| Setting `-Xmx` equal to container memory limit | Native memory exceeds limit -> OOMKilled | Reserve native headroom and monitor RSS |
| Comparing collectors while changing hardware/dataset | Cannot isolate causes | Change one variable at a time and repeat runs |
| Capturing heap dumps/JFR without controls | Dumps can expose sensitive data | ACLs, encryption, quotas, retention |
| Running chaos tests in production unapproved | Risk of outages and corrupted data | Isolated testing, abort criteria, and rollback |
| Using this synthetic code to claim service SLOs | Demo lacks network, request mix, and backpressure | End-to-end load testing outside the JVM |

## 20. Investigation Workflow When p99 Spikes Under Overload

Suppose during a load increase, p99 jumps from 80 ms to 900 ms. Investigate in order:

1. **Verify actual load:** did arrival rate, completion rate, and request mix change as planned?
2. **Check queues/in-flight:** if queue age rises before p99, the service is backlogged.
3. **Check CPU/quota:** throttled CPU slows both the application and concurrent GC.
4. **Check allocation rate and live set:** did object churn or retained data rise?
5. **Check GC logs/JFR:** were there Full GCs, evacuation failures, ZGC allocation stalls, or Shenandoah pacing at that exact time?
6. **Check downstream metrics:** did database/cache/network latency rise before GC pressure?
7. **Check rejections/timeouts/retries:** is amplification pushing load above original client traffic?
8. **When load returns to baseline:** measure backlog drain time and p99/error stabilization, not a single sample.
9. **Conclude:** present bottleneck evidence, action (bounded queue, heap headroom, code allocations, CPU), and re-verify on the same test.

If the root cause is a queue holding millions of requests waiting on the DB, switching `UseG1GC` to `UseZGC` may shorten GC pauses yet **cannot clear references inside the queue**. Tuning backpressure or DB timeouts will be far more effective.

Conversely, if GC logs show Full GCs or allocation stalls with low free heap and a stable live set, consider **heap headroom or reducing allocation churn** before tweaking dozens of collector flags.

## 21. Comprehensive Checklist to Avoid Flawed QA Reports

- [ ] Documented **test plan**: goals, workload, duration, SLOs, and recovery definition.
- [ ] Locked JDK/vendor/collector/heap flags, CPU/RAM/OS/container image.
- [ ] Workload includes short-lived allocations, live set, and application-matching traffic mix.
- [ ] Included warm-up, repeated runs, and identical comparison conditions.
- [ ] Measured offered load **and** completed throughput, not just successful responses.
- [ ] Captured p95/p99 alongside errors/timeouts/rejections, avoiding coordinated omission.
- [ ] Collected full GC metrics: pauses, cycles, allocation rate, headroom, stalls, and CPU.
- [ ] Collected queue depth, thread/connection pools, downstream latency, and RSS.
- [ ] Tested ramp/spike/sustained stress **up to approved thresholds** with abort conditions.
- [ ] Avoided unauthorized OOM/kills/CPU throttling in shared environments.
- [ ] Verified bounded queues, admission control, retries, and idempotency.
- [ ] After load drop, measured **T3−T2** and confirmed consecutive windows meeting SLOs.
- [ ] Did not treat unshrunk committed heap/RSS as automatic recovery failure.
- [ ] Did not treat one successful request or exit code 0 as satisfactory recovery.
- [ ] Used JFR/GC logs and `jcmd` appropriate to the target JDK without hardcoding log schemas.
- [ ] For failover, tested at the **process/orchestrator boundary** and verified data consistency.
- [ ] Prepared a rollback plan for GC/JDK tuning changes.
- [ ] Bounded log sizes, protected diagnostic data, and archived metrics for comparison.

## 22. Conclusion

**GC overload testing** spans the **JVM, application, request scheduler, and operational infrastructure**. Understanding capacity limits requires simultaneously measuring **allocation rate, live set, GC pauses/stalls, CPU, RSS, p99 latency, errors, backlogs, and throughput**. Proving **recovery** requires measuring the return to SLO thresholds after load drops—alongside **recovery time** and data correctness—rather than merely checking for the absence of `OutOfMemoryError`.

The Java 17 demo in this lesson executes **baseline 32 MiB → burst 512 MiB → post-burst 32 MiB** with **16 MiB retained payload**, computing a checksum and sample latencies. It compiled and ran on **OpenJDK 24** with **G1, ZGC, and Shenandoah**, producing **11 exact stdout lines**. It serves as a learning tool and GC observation smoke test—**not a certification of performance, overload limits, or recovery SLOs for a production service**.

### Current Official Documentation

- [Oracle Java SE 26 — HotSpot Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/26/gctuning/index.html): collector selection, GC behavior, and tuning.
- [Oracle Java SE 26 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html): Full GCs, evacuation issues, and reading GC logs.
- [Oracle Java SE 26 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html): diagnosing bottlenecks with JFR, beyond GC alone.
- [Oracle Java SE 26 — `jcmd` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `VM.flags`, `GC.heap_info`, `JFR.start`.
- [Oracle Java SE 26 — `java` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `-XX:+UseG1GC`, `-XX:+UseZGC`, `-XX:+UseShenandoahGC`, heap flags, and `-Xlog`.
- [Oracle Java SE 26 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html), [`MemoryMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): observing the JVM via APIs.
- [OpenJDK — JEP 271: Unified GC Logging](https://openjdk.org/jeps/271): unified logging used across modern JDKs.
