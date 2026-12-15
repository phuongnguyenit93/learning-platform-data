# Low-Pause Collection Goals of Shenandoah GC (Java 15+)

## 1. What problem does Shenandoah solve?

**Shenandoah** is a HotSpot/OpenJDK garbage collector (*GC*) designed to **reduce the time an application must pause during garbage collection cycles**. The core difference is that Shenandoah strives to perform much of the heavy GC work **concurrently with Java application threads**, including **marking live objects, relocating objects, and updating references**.

Suppose a Java service continuously receives requests. When a collector keeps all application threads paused for a long time to process many objects in the heap, in-flight requests may also be delayed. Shenandoah reduces the work required while the application is paused, thereby aiming for **low tail latency and less direct dependence on total heap size** compared to some collection strategies that rely heavily on STW phases.

This **does not mean**:

- There are never any **stop-the-world (STW)** pauses.
- There is a hard guarantee that every pause is **always below 1 ms or 10 ms**.
- CPU, RAM, and throughput are free when enabled.
- A low request p99 is definitely caused by Shenandoah.
- An application no longer faces the risk of **Full GC, allocation failure, or OutOfMemoryError**.

**The practical goal** is to reduce pauses that interrupt the application **while still reclaiming garbage fast enough under real load**. If the application allocates faster than the collector's capacity, or if the heap lacks sufficient headroom, Shenandoah may have to resort to fallback mechanisms that cause longer pauses.

This lesson focuses on **Shenandoah in the context of Java 15 and modern JDKs**, covering only mechanisms and knowledge that still apply. Java 15 promoted Shenandoah from experimental to a **production feature** via JEP 379, though availability still **depends on the JDK distribution**.

## 2. Distinguishing GC pauses from GC cycle duration

Two terms frequently appear in GC logs:

- **Pause/STW phase**: application threads must temporarily pause at certain synchronization points with the JVM.
- **Concurrent phase/cycle**: the GC performs work **at the same time the application is running**, using the machine's CPU and memory bandwidth.

Suppose a GC log shows:

~~~text
Pause Init Mark      0.15 ms
Concurrent Marking   5.00 ms
Pause Final Mark     0.30 ms
Concurrent Evacuation ...
~~~

This is an **illustrative example**, not the output of every Shenandoah version. You cannot add the `5.00 ms` from `Concurrent Marking` and conclude that the application experienced a 5 ms STW pause in that phase.

**A GC cycle lasting 100 ms in wall-clock time does not mean the application was paused for 100 ms.** Meanwhile, a short pause within a cycle can still affect request latency when a request happens to wait at that moment.

### 2.1. Types of latency to monitor

| Metric | Question it answers | Appropriate way to measure |
| --- | --- | --- |
| **GC pause duration** | How long does one JVM pause of the application for GC last? | `-Xlog:gc*,safepoint`, JFR `jdk.GCPhasePause`, or GC log analysis tools. |
| **GC cycle duration** | How long does one concurrent GC cycle take? | GC logs/JFR GC events; **not** identical to a pause. |
| **Request end-to-end latency** | How long does the user wait from sending a request until receiving a response? | Application tracing, server metrics, proper load generator. |
| **p99 / p99.9 request latency** | Do the slowest requests exceed the target? | Request latency histogram with sufficient sample count. |
| **Throughput** | How many operations/second does the service successfully process? | Completed requests/s, batch records/s, along with error rate. |
| **CPU and RSS** | Does concurrent GC overhead overload the application's CPU/memory? | Process/container monitoring and native memory analysis. |

**Do not substitute one metric for another.** For example, `GarbageCollectorMXBean.getCollectionTime()` is not a histogram of STW pauses. For collectors with concurrent phases, the total `getCollectionTime()` or the times reported by different beans do not directly equal the total time all application threads were stopped.

## 3. Why can Shenandoah reduce STW pauses?

### 3.1. Heap region model and relocating collection

Shenandoah manages the heap as **regions**. Some regions containing a lot of garbage can be chosen into a **collection set**. Live objects in those regions are **evacuated/relocated** to other regions to reclaim space and avoid fragmentation.

With collectors that perform object relocation primarily during an STW phase, pauses can grow when large amounts of live data must be moved. Shenandoah is designed to **relocate objects concurrently**, while Java threads can continue their work.

To do this safely, the JVM uses appropriate **barriers** on reference operations and coordination mechanisms between GC threads and application threads. A barrier is JVM logic executed at certain reference read/write points to ensure the application always sees the correct object/reference while the GC is marking or moving them.

**In return:** barriers and concurrent work **have CPU/memory bandwidth overhead**, so Shenandoah does not automatically provide the highest throughput.

### 3.2. Typical single-generation (SATB) cycle

Conceptual structure of Shenandoah in traditional `satb` mode:

~~~text
Application threads are processing requests
           |
           v
[Pause Init Mark]              <- brief STW to start certain work
           |
           v
[Concurrent Mark]              <- mark live objects while app runs
           |
           v
[Pause Final Mark]             <- brief STW to finish marking / select set
           |
           v
[Concurrent Evacuation]        <- move live objects while app runs
           |
           v
[Concurrent Update References] <- update references to moved objects
           |
           v
[Cleanup / cycle completion]   <- some brief synchronization points
           |
           v
Application continues with garbage regions reclaimed from the heap
~~~

This is a **conceptual diagram**, not an exact list of every phase in every version: multiple synchronization points, root processing, collection set selection, cleanup, class unloading, and reference processing may appear under different log names. Do not build a parser based solely on this diagram.

### 3.3. What role does each phase group play?

| Phase/work group | What does Shenandoah do? | Impact on pauses |
| --- | --- | --- |
| **Init Mark** | Starts the marking cycle and coordinates with roots/thread state. | Usually has a **brief STW pause**. |
| **Concurrent Mark** | Traverses the reference graph to identify live objects while the app runs. | Not all of that time is STW, though it consumes CPU. |
| **Final Mark** | Completes marking and determines regions to collect. | Can have a **brief STW pause**. |
| **Concurrent Evacuation** | Moves live objects from the collection set to new locations while the app continues. | Reduces the amount of object movement needed during STW. |
| **Reference updating** | Synchronizes/updates references pointing to relocated objects. | Mostly concurrent; some state transitions may pause. |
| **Cleanup** | Reclaims ready regions and prepares for the next cycle. | Depending on the phase, may be concurrent or require synchronization. |

In newer JDKs, stack root processing and many related tasks have been improved; **do not claim that all root scanning must still happen completely inside one long pause as described in very old JDK documentation**.

### 3.4. What do SATB and barriers mean?

`satb` stands for **snapshot-at-the-beginning**, a technique supporting concurrent marking. When the application modifies the reference graph concurrently with the GC, the collector must preserve enough information so it does not miss live objects.

**Barriers** help the GC track important updates/references while also supporting object relocation. This is an **internal JVM** mechanism; regular Java developers do not manually call `barrier()` to support Shenandoah.

Important trade-offs:

- Less concentrated pause time.
- More work distributed alongside application threads.
- Potential increase in CPU overhead on hot paths and heap headroom consumption.
- When CPU is scarce, concurrent cycles may slow down, impacting throughput or leading to allocation pressure.

Do not guess performance from design alone. Measure on a real workload.

## 4. No “0 pause” guarantee: failure modes you must know

**Low-pause** is an **optimization goal**, not a hard real-time contract. Even Shenandoah has the following scenarios.

### 4.1. Allocating faster than GC reclaims

In a service creating many temporary objects, the allocation rate can spike suddenly. Shenandoah still has to collect concurrently to free up space for subsequent allocations. If there are not enough free regions or CPU to finish the cycle in time, the application may experience:

- **Allocation stall/slowdown**.
- Back-to-back GC cycles triggered continuously.
- **Degenerated GC**, a fallback mechanism that may perform more work during STW.
- **Full GC** as a last resort in certain situations.
- `OutOfMemoryError` when memory allocations cannot be satisfied.

Not every JVM logs the exact same event names across all builds/modes. Use the **GC log of the running runtime** to identify events; do not draw conclusions solely from collection bean counts.

### 4.2. Heap too close to the live set

If the **live set** (live data the application genuinely needs) occupies almost the entire heap, Shenandoah has very little room left to relocate objects and absorb new allocations while concurrent GC is running.

Illustrative example:

~~~text
Xmx = 512 MiB
live set at peak = 480 MiB
free headroom ~ 32 MiB (before subtracting other overhead)
high allocation rate + bursts
      |
      +--> concurrent GC struggles to keep up, risk of stalls/degeneration
~~~

This is **illustrative arithmetic**, not an exact free-heap calculation or a standard tuning threshold. The heap is also affected by fragmentation, committed space, object layout, GC policy, and other factors.

Therefore, a sensible approach is:

1. Measure post-GC live set and allocation rate.
2. Check **heap headroom** at peak load.
3. Check for memory leaks, cache growth, or objects retained too long.
4. Adjust heap and workload if appropriate within the memory budget.
5. Re-benchmark while capturing GC logs and request latency.

Do not arbitrarily raise `-Xmx` beyond the **container memory limit** or ignore RSS, metaspace, direct memory, and thread stacks.

### 4.3. Concurrent CPU is not free

Shenandoah uses CPU to mark, evacuate, and update references at the same time the application is running. If a container has only **2 vCPUs** and the application is already near 100% CPU, GC threads competing for resources can make **request latency worse**, even when STW pauses are very low.

What needs monitoring is **end-to-end latency and throughput at a defined load**, not just a single `Pause ... 0.2ms` log line.

### 4.4. Safepoints and other sources of slowdowns

Not every Java thread slowdown is caused by GC. Application locks, database/network I/O, thread scheduling, JIT compilation, class loading, and other safepoint operations can slow down responses.

Therefore, when seeing poor request p99, correlate timestamps across:

- Traces/request latency.
- GC pauses and safepoints.
- CPU saturation/queueing.
- Database and external dependencies.

If **request p99 is high while GC pauses are rare and very short**, switching collectors is unlikely to solve the root cause.

## 5. Java 15 and modern JDKs: which Shenandoah status still applies?

This section is critical to avoid following outdated guidance from Java 12–14.

### 5.1. Shenandoah has been a production feature since Java 15

**JEP 379** promoted Shenandoah from experimental to a production feature in **JDK 15**. When a HotSpot distribution includes Shenandoah, the basic way to enable it is:

~~~bash
java -XX:+UseShenandoahGC -jar app.jar
~~~

**You do not need `-XX:+UnlockExperimentalVMOptions` just to enable production Shenandoah on JDK 15+.** Guides requiring experimental unlock for **all of Shenandoah** are no longer accurate for modern JDKs.

**However:** not every JDK vendor/build includes Shenandoah. Verify with `java -version` and test the flag on the **exact JDK distribution** of the deployment environment. Just because a Java API or documentation mentions Shenandoah does not guarantee the actual binary includes it.

### 5.2. Shenandoah SATB and Generational Shenandoah

In JDK 25, there are two notable choices when supported by the build:

| Mode | Main meaning | Scope of applicability |
| --- | --- | --- |
| **`satb` / single-generation** | Single generation, snapshot-at-the-beginning concurrent mark, evacuate, and update references. | Traditional mode, usable on compatible builds. |
| **`generational`** | Separates young/old data to exploit the hypothesis that many objects die young; aims to optimize throughput, heap usage, and spike resilience. | Standardized as a production feature starting in **JDK 25 (JEP 521)**, when supported by the build. |

On **JDK 25**, syntax to enable generational mode:

~~~bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -jar app.jar
~~~

The `\` in the block above is a Bash-style line continuation character; in PowerShell, it can be entered on a single line.

**Keep version boundaries in mind:**

- **JDK 15**: Production Shenandoah, but **no production Generational Shenandoah per JEP 521**.
- **JDK 24**: Generational Shenandoah was experimental per **JEP 404**, requiring `-XX:+UnlockExperimentalVMOptions` when using `ShenandoahGCMode=generational`.
- **JDK 25**: JEP 521 removed the experimental status of generational mode; it can be enabled **without unlocking experimental options** on compatible builds.
- For **JDK 25**, single-generation `satb` remains the default mode in the corresponding documentation/configuration; generational is **opt-in**. Do not assume defaults for all future JDKs; check the exact deployed version.
- Do not apply a generational flag without checking `java -version`, build details, and the support matrix.

**Note:** “Generational” does not mean “GC no longer needs concurrent phases” or automatically meets SLOs. Measure both `satb` and `generational` on the appropriate JDK if you want to compare them.

### 5.3. Do not overlook the default collector

G1 remains the default collector on most HotSpot server configurations. **Shenandoah did not automatically become Java's default just because JEP 379 promoted it to production.**

To choose a collector responsibly:

1. Measure G1/default as a baseline.
2. Enable Shenandoah and measure the same workload.
3. If the JDK supports it, compare generational mode when there is a clear goal.
4. Compare request p99/p99.9, throughput, CPU, RSS, GC pauses, and behavior under memory pressure.
5. Choose the configuration that **meets whole-application goals**, not merely the lowest GC pause.

## 6. “Low pause” goals must be translated into numbers

An example **hypothetical SLO** for an API service:

| Quantity | Example target | How to interpret |
| --- | --- | --- |
| **Request p99** | `< 50 ms` at 10,000 requests/s | Most requests must complete under 50 ms at the specified load. |
| **Request p99.9** | `< 150 ms` | Observe the extreme slow tail; requires sufficient samples. |
| **GC pause p99** | `< 5 ms` | Only consider actual GC pauses in the measurement window, not concurrent cycles. |
| **Max GC pause** | `< 25 ms` during measured run | Clearly define worst-case and test peak load. |
| **Throughput** | ≥ 10,000 successful requests/s | Fails if the system only finishes a fraction and increases timeouts. |
| **CPU** | Within quota with headroom | Concurrent GC must share cores with the application. |
| **Memory/RSS** | Within container budget | Both heap and non-heap count toward the real limit. |
| **Error rate** | Below business threshold | Fails if OOM, crashes, or timeouts exceed the budget. |

**The thresholds in the table are purely examples for practice**, not standard benchmarks or guarantees of Shenandoah.

### 6.1. Percentiles and sample counts

- **p50**: median, describing the typical case.
- **p95**: slower tail.
- **p99**: slowest 1% of requests/pauses.
- **p99.9**: slowest 0.1%, requiring large sample counts and multiple measurement rounds.

If a benchmark run generates only **20 GC pauses**, the “p99 pause” metric is almost dominated by the single largest value and poorly represents the long-term distribution. Always report **GC count, duration, load, and run count** alongside percentiles.

**GC pause p99 ≠ request p99.** One pause can affect multiple waiting requests, and request latency has many other causes.

### 6.2. SLOs are pass/fail gates, not slogans

If a request p99 target under 50 ms is **mandatory**, a Shenandoah configuration with a 0.2 ms GC pause p99 but a 90 ms request p99 still **fails the SLO**. If Parallel/G1 meets all goals at lower cost, there is no default reason to switch to Shenandoah.

Collector selection should be based on the **feasible boundary** of:

~~~text
latency + throughput + errors + CPU + RSS + memory headroom
~~~

Do not use one “nice” metric to hide other metrics that are over budget.

## 7. Enabling Shenandoah and recording GC logs properly

### 7.1. Verify JDK support

First:

~~~bash
java -version
java -XX:+UseShenandoahGC -Xlog:gc -version
~~~

On a compatible build, the GC log can indicate that the JVM is using Shenandoah, for example:

~~~text
[info][gc] Using Shenandoah
~~~

This is an **illustrative log line**; timestamps and tag layouts depend on the logging configuration. If the JVM reports `Unrecognized VM option` or the collector is unavailable, **do not try obscure flags to bypass it**. Choose a supported JDK distribution or use a collector provided by that environment.

### 7.2. Unified logging with GC and safepoints

Example of running an application:

~~~bash
java -Xms512m -Xmx512m \
     -XX:+UseShenandoahGC \
     -Xlog:gc*,safepoint:file=shenandoah-gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

Components:

- `-XX:+UseShenandoahGC`: selects the collector.
- `-Xms512m -Xmx512m`: equal initial/maximum heap **for a specific measurement**. Not automatically optimal for every application.
- `-Xlog:gc*`: logs GC events by tags.
- `safepoint`: additionally logs safepoint activity to cross-reference pauses that are not solely GC.
- `file=...`: writes logs to a separate file for analysis instead of only terminal output.
- `time,uptime,level,tags`: adds timestamps and labels convenient for correlating with request traces.

**For long-running processes:** configure log rotation, retention, and consider I/O overhead. Adding overly verbose logging in latency-sensitive environments can introduce overhead; evaluate first.

### 7.3. Reading “Pause” and “Concurrent” properly in logs

Some **actually observed** lines on JDK 24 / Azul Zulu with Shenandoah:

~~~text
GC(0) Pause Init Mark (unload classes) 0.152ms
GC(0) Concurrent marking (unload classes) 0.960ms
~~~

These values come from a **short test run** and merely demonstrate that the log contains different phase types. `0.152ms` is a pause; `0.960ms` is the concurrent phase duration, **not another 0.960ms pause**.

When analyzing full data, also look for:

- `Pause Init Mark`, `Pause Final Mark`, and other `Pause ...` lines.
- `Concurrent marking`, `Concurrent evacuation`, and other concurrent work.
- `Degenerated GC` or `Pause Full` if they appear.
- `Allocation Failure`, heap occupancy, free space, trigger/recovery.
- GC activity patterns as load increases.

Do not rely solely on a single `Using Shenandoah` line to conclude the program meets its pause goals.

### 7.4. Java Flight Recorder

**Java Flight Recorder (JFR)** can be enabled:

~~~bash
java -Xms512m -Xmx512m -XX:+UseShenandoahGC \
     -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
     -jar app.jar
~~~

After the file is written:

~~~bash
jfr summary shenandoah.jfr
jfr print --events jdk.GCPhasePause shenandoah.jfr
~~~

Look for **`jdk.GCPhasePause`** events to observe pauses, correlating them with **`jdk.GarbageCollection`**, safepoints, and other CPU/threads/allocations events. Do not assume the `jdk.GarbageCollection` event duration equals the time the application was paused.

A JDK 24 test run produced `sh-pass.jfr` with `jdk.GCPhasePause` and `jdk.GarbageCollection` events, confirming the toolchain works. However, **JFR recording still has overhead**, especially `settings=profile`, so during benchmarking you may test with and without it or use appropriate settings to assess distortion.

## 8. Runnable Java example: allocation workload and GC observation

The educational program below creates many short-lived objects, retains some objects in a `retained` array, and samples the latency of **a small allocation-and-processing operation**. It prints metrics so learners can test the same file under different collectors.

**Important limitation:** the program **does not** measure the request p99 of a real HTTP server; the `sampledOperationP99Ns` values are also **not GC pause p99**. To evaluate Shenandoah's pause goals, combine **GC logs/JFR** with the real application's workload and SLO.

### 8.1. Complete code: `ShenandoahPauseProbe.java`

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;

public final class ShenandoahPauseProbe {
    private static volatile long blackhole;

    static final class Result {
        final long operations, elapsedNanos;
        final long[] samples;
        final int sampleCount;
        final long beanGcCount, beanGcMillis;

        Result(long operations, long elapsedNanos, long[] samples,
               int sampleCount, long beanGcCount, long beanGcMillis) {
            this.operations = operations;
            this.elapsedNanos = elapsedNanos;
            this.samples = samples;
            this.sampleCount = sampleCount;
            this.beanGcCount = beanGcCount;
            this.beanGcMillis = beanGcMillis;
        }
    }

    private static long mxBeanCount(boolean time) {
        long sum = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = time ? bean.getCollectionTime() : bean.getCollectionCount();
            if (value >= 0) sum += value;
        }
        return sum;
    }

    private static Result run(int durationMs, boolean sample) {
        byte[][] retained = new byte[2048][];
        long[] durations = sample ? new long[120_000] : new long[0];
        int nSamples = 0;
        long operations = 0;
        long checksum = 0;
        long beforeCount = mxBeanCount(false);
        long beforeTime = mxBeanCount(true);
        long begin = System.nanoTime();
        long deadline = begin + durationMs * 1_000_000L;

        while (System.nanoTime() < deadline) {
            boolean takeSample = sample && ((operations & 127L) == 0)
                    && nSamples < durations.length;
            long start = takeSample ? System.nanoTime() : 0L;

            byte[] data = new byte[512 + (int) (operations & 1023L)];
            data[0] = (byte) operations;
            data[data.length - 1] = (byte) (operations >>> 8);
            if ((operations & 63L) == 0) {
                retained[(int) ((operations >>> 6) & 2047L)] = data;
            }
            checksum += data[0] + data[data.length - 1];
            if (takeSample) {
                durations[nSamples++] = System.nanoTime() - start;
            }
            operations++;
        }

        long elapsed = System.nanoTime() - begin;
        blackhole = checksum;
        Arrays.sort(durations, 0, nSamples);
        return new Result(operations, elapsed, durations, nSamples,
                mxBeanCount(false) - beforeCount,
                mxBeanCount(true) - beforeTime);
    }

    private static long percentile(Result r, double fraction) {
        if (r.sampleCount == 0) return -1;
        int pos = Math.max(0, Math.min(r.sampleCount - 1,
                (int) Math.ceil(r.sampleCount * fraction) - 1));
        return r.samples[pos];
    }

    public static void main(String[] args) {
        int warmupMs = args.length > 0 ? Integer.parseInt(args[0]) : 500;
        int measurementMs = args.length > 1 ? Integer.parseInt(args[1]) : 1500;
        if (warmupMs < 100 || measurementMs < 100) {
            throw new IllegalArgumentException("Each phase must be >= 100ms");
        }

        StringBuilder names = new StringBuilder();
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (names.length() != 0) names.append(", ");
            names.append(bean.getName());
        }
        System.out.println("gcBeans=" + names);

        run(warmupMs, false);
        Result r = run(measurementMs, true);
        double opsPerSecond = 1_000_000_000.0 * r.operations / r.elapsedNanos;
        long p50 = percentile(r, .50);
        long p95 = percentile(r, .95);
        long p99 = percentile(r, .99);

        System.out.printf(Locale.ROOT, "operationsPerSecond=%.1f%n", opsPerSecond);
        System.out.println("samples=" + r.sampleCount);
        System.out.println("sampledOperationP50Ns=" + p50);
        System.out.println("sampledOperationP95Ns=" + p95);
        System.out.println("sampledOperationP99Ns=" + p99);
        System.out.println("gcBeanCountDelta=" + r.beanGcCount);
        System.out.println("gcBeanTimeDeltaMs=" + r.beanGcMillis);
        System.out.println("probeValid=" + (r.sampleCount > 0
                && opsPerSecond > 0 && p50 <= p95 && p95 <= p99));
    }
}
~~~

### 8.2. Compiling and running

Compiling with JDK 17+ can target Java 15; use the exact file/class:

~~~bash
javac --release 15 -encoding UTF-8 ShenandoahPauseProbe.java
~~~

Run Shenandoah with a **256 MiB fixed heap**:

~~~bash
java -Xms256m -Xmx256m -XX:+UseShenandoahGC \
     -Xlog:gc*,safepoint:file=shenandoah-gc.log:time,uptime,level,tags \
     ShenandoahPauseProbe 300 1100
~~~

To get a G1 baseline with the same JDK version/heap:

~~~bash
java -Xms256m -Xmx256m -XX:+UseG1GC \
     -Xlog:gc*,safepoint:file=g1-gc.log:time,uptime,level,tags \
     ShenandoahPauseProbe 300 1100
~~~

Use **two separate log files**, and do not run them in parallel on a busy machine when you want a fair comparison. Run multiple trials and alternate run order to reduce warm-up/OS caching bias.

**Verified results on JDK 24, Azul Zulu**, after compiling successfully with `--release 15`:

~~~text
gcBeans=Shenandoah Pauses, Shenandoah Cycles
operationsPerSecond=6329236.5
samples=54392
sampledOperationP50Ns=100
sampledOperationP95Ns=200
sampledOperationP99Ns=400
gcBeanCountDelta=155
gcBeanTimeDeltaMs=100
probeValid=true
~~~

This is the **exact stdout from one specific run**, not numbers that will repeat identically on a learner's machine. Numeric values vary with CPU, JIT, OS scheduler, heap, and machine state.

In the same test, the G1 configuration also returned **`probeValid=true`** and generated a GC log. JDK 24 supported generational Shenandoah in the tested build when experimental mode was enabled, and the program ran successfully as well. However, do not use such ultra-short metrics to rank Shenandoah versus G1.

### 8.3. What `ShenandoahPauseProbe` actually measures

| Stdout field | How it is calculated | Limitations |
| --- | --- | --- |
| `gcBeans` | Names of `GarbageCollectorMXBean` in the JVM. | Bean names vary by collector/JDK. |
| `operationsPerSecond` | Completed iterations divided by measurement duration. | Not real service requests/s. |
| `samples` | Number of sampled operation latencies, up to 120,000. | Sampling can skew once the buffer fills. |
| `sampledOperationP50Ns/P95Ns/P99Ns` | Percentiles of operation duration sampled via `nanoTime`. | Not STW GC pauses; timer/JIT overhead is large at nanosecond scale. |
| `gcBeanCountDelta` | Sum of non-negative collection count deltas across MXBeans. | There may be separate beans for concurrent cycles and pauses; cannot infer pause count directly. |
| `gcBeanTimeDeltaMs` | Sum of `getCollectionTime()` deltas. | **Not total STW pause time** and may not be comparable across collectors. |
| `probeValid` | Checks sample presence and valid percentile ordering. | Only confirms structural measurement validity, **does not confirm SLO compliance**. |

**To measure true p99 GC pause**, extract **pause events** from `shenandoah-gc.log` or JFR; do not compute it from `sampledOperationP99Ns` or `gcBeanTimeDeltaMs`.

## 9. Proper workflow for measuring low-pause goals in a real application

### 9.1. Step 1 — Define the workload and environment

Record:

- JDK vendor/version/build and OS/container image.
- CPU cores/quota, maximum process/container memory.
- `-Xms`, `-Xmx`, JVM flags, GC mode.
- Allocation rate, live set, cache size, request/message sizes.
- Thread counts, connection pools, and downstream dependencies.
- Request arrival rate (offered load), completed throughput, errors/timeouts.

Ensure all candidates run the **same application and inputs**. If one environment uses `satb` and another uses `generational`, explicitly record the mode rather than simply writing “Shenandoah”.

### 9.2. Step 2 — Warm-up and steady-state

A valid benchmark should include:

1. **Warm-up** so JIT, class loading, and caches approach steady state.
2. **Steady-state load** at target level.
3. **Burst load** above normal levels.
4. **Sustained high allocation** to see whether GC can keep up.
5. **Controlled memory pressure test** to check for degenerated/full GC risk.
6. **Repeated trials** to assess result variance.

Do not evaluate production based on a 1–2 second run like the educational example.

### 9.3. Step 3 — Collect GC and application metrics simultaneously

At minimum, capture:

- **STW pause histogram**: p50/p95/p99/max, and counts.
- **Concurrent GC cycle time**: not identical to pauses; helps identify cycles running too long.
- **End-to-end request latency**: p50/p95/p99/p99.9 by load level.
- **Success throughput and error rate**.
- **CPU utilization and throttling**, especially inside containers.
- **RSS and heap usage**, and memory headroom status.
- **Degenerated/Full GC counts**, allocation stalls, OOM events.

During analysis, correlate GC pause timestamps with request latency spikes. If GC only had a few 0.3 ms pauses while request p99 was 300 ms due to networking, fix the real bottleneck before switching GC modes.

### 9.4. Step 4 — Targets met, but is it stable?

A test run with a good p99 but a few long **Full GC pauses** or OOM under rising load is a sign of instability. Examine:

- **Worst-case pause/max**, not just p99.
- P99.9 and the tail over many hours.
- Spikes when the heap is nearly full.
- CPU quota/GC concurrency.
- Memory regressions over long-lived deployments.
- Behavior after restarts/warm-up.

In extremely latency-sensitive workloads, sometimes **a single rare long pause** affects many requests, even if the statistical p99 GC pause remains low.

### 9.5. Step 5 — Collector selection rule

Apply SLO thresholds as **pass/fail gates**. If Shenandoah:

- Meets request p99/p99.9 at target load,
- Stays within the CPU/RSS budget,
- Has no abnormal GC fallbacks,
- Meets throughput and operational constraints,

then it is a **viable candidate**. If default G1 meets the same criteria at lower cost, **switching is not mandatory**.

## 10. Tuning Shenandoah by root cause, not old tricks

A sensible sequence:

### 10.1. Check heap headroom first

If logs show allocation failures/degeneration and the heap is nearly full, examine:

- Whether the post-GC live set is too large relative to `-Xmx`.
- Whether objects are retained too long due to caches or memory leaks.
- Whether the allocation rate increased due to recent code changes.
- Whether there is enough CPU for concurrent GC.
- Whether the container memory limit safely allows increasing the heap.

Increasing heap size is only **one option** and must be balanced against RSS, native memory, startup, and cost. Do not apply a generic headroom ratio like “always keep 30%” without measurements.

### 10.2. Heuristics and thread counts

Shenandoah uses **heuristics** to decide when to trigger GC cycles and how much to collect. In `satb` mode, some builds support `-XX:ShenandoahGCHeuristics=adaptive` and other options. **`adaptive` is the common default** and should usually serve as the baseline instead of manual tuning.

In Generational Shenandoah per JDK 25 documentation, `adaptive` is the supported heuristic for that mode. **Do not arbitrarily copy `static`/`compact` from single-generation guides into generational mode**.

CPU/GC worker counts can be configured if needed, but every change must be backed by log evidence and re-measured for latency/throughput. Setting too few GC threads can keep concurrent GC from keeping up; too many can starve the application of CPU.

### 10.3. Do not force `System.gc()` as a tuning tool

`System.gc()` is only a GC hint, not a measurement technique or a way to “clean up immediately to speed up the app.” Calling it indiscriminately on hot paths can increase overhead or worsen latency. Do not add `System.gc()` to production code to try to “fix” spikes.

In benchmarks, let the collector run under real allocation pressure, or only create explicit GC scenarios when testing genuinely requires it.

### 10.4. Minimal configuration and iterative measurement

Start with:

~~~bash
java -Xms512m -Xmx512m -XX:+UseShenandoahGC -jar app.jar
~~~

After establishing a baseline, change **one measured hypothesis at a time**, for example:

- Adjust heap size when live set/headroom is the cause.
- Select generational mode when supported by the runtime and indicated by the allocation profile.
- Adjust concurrency/CPU budget when GC falls behind or the application suffers CPU starvation.
- Modify code/caching if too many objects are created or retained too long.

Do not enable dozens of unverified internal flags just because you found them in an old JVM guide.

## 11. How does Shenandoah differ from G1, ZGC, and Parallel GC?

| Collector | Primary goal | Points to compare when choosing |
| --- | --- | --- |
| **Shenandoah** | Reduce STW pauses via concurrent mark/evacuation/reference update. | Pause tail, CPU/barrier overhead, headroom, mode, availability on the JDK build. |
| **G1** | Balance throughput, footprint, and pause targets across many workloads; usually the HotSpot default. | Evacuation pauses, p99 response, ability to meet targets under heavy load. |
| **ZGC** | Concurrent low-latency collector with its own implementation algorithms. | Pauses, throughput, CPU, memory, and JDK version; generational in JDK 24+. |
| **Parallel GC** | Prioritize throughput, accepting longer STW pauses in many workloads. | Suitable for batch/non-latency-sensitive tasks; evaluate total time and p99. |

**There is no single “best” collector for everything.** One application may see Shenandoah reduce GC pauses at the cost of higher CPU and lower throughput; another may see clear improvements in request p99.

From a design standpoint, **Shenandoah is not simply “G1 with a lower pause target.”** It uses concurrent relocation and reference updating to remove heavy work from STW. Still, low-pause and high-throughput always involve trade-offs that must be measured.

### 11.1. Keep the Java version fixed when benchmarking

Do not compare:

~~~text
G1 on JDK 17
Shenandoah SATB on JDK 21
Shenandoah generational on JDK 25
~~~

and conclude that performance differences are **solely due to the collector**. The JIT, class library, scheduler, code generation, and GC implementations can all change.

To compare collectors, first use the **same JDK build/hardware/workload**, changing only the collector/mode and recording all flags. If you want to measure the effect of upgrading the JDK, design a separate experiment with the JDK version as the controlled variable.

## 12. Common questions and misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| “Shenandoah has no STW.” | Synchronization phases and fallbacks still exist. | Shenandoah **reduces** STW; it does not eliminate all pauses. |
| “Concurrent cycle took 50 ms so Java threads paused for 50 ms.” | Concurrent phases run alongside the application. | Read **Pause** events separately. |
| “A 0.2 ms pause log means request p99 is always 0.2 ms.” | Request latency also includes queues, DB, CPU, and network. | Measure end-to-end p99 and correlation. |
| “Larger heap means pauses must scale linearly.” | Shenandoah moves much work to concurrent phases. | Do not assume linear scaling; still measure roots, threads, and fallbacks. |
| “`-XX:+UseShenandoahGC` works on every JDK.” | Vendors/builds may omit Shenandoah. | Verify the actual binary. |
| “Java 15 Shenandoah is still experimental.” | JEP 379 promoted it to production. | Do not use experimental unlock just to enable the collector. |
| “Generational Shenandoah was already production in Java 15.” | JEP 521 made this mode a product feature in JDK 25. | Choose configuration according to JDK version. |
| “On JDK 24 generational works identically to JDK 25.” | On JDK 24 it was still experimental. | Testing on JDK 24 requires unlocking experimental options and treating it as a version-specific experiment. |
| “`getCollectionTime()` is total STW.” | Beans may reflect concurrent cycles. | Use GC logs or JFR pause events. |
| “Short Shenandoah pauses => Full GC/OOM impossible.” | Insufficient heap/CPU can trigger degeneration/fallback. | Monitor allocation pressure and log errors. |
| “Checking `-Xmx` alone is enough for containers.” | RSS also includes metaspace, stacks, and native buffers. | Measure actual memory and headroom. |
| “p99 didn't change so GC had no impact.” | p99.9 or max spikes may have changed. | Measure multiple percentiles and worst cases. |
| “Increasing `-Xmx` always reduces pauses.” | Can increase footprint/cost and does not fix leaks or CPU limits. | Base changes on live set/allocations/pressure. |
| “Shenandoah always gives higher throughput than G1.” | Concurrent barriers/cycles consume CPU. | Measure throughput at target load. |
| “Use a 1-second toy benchmark to pick a production GC.” | Too short, noisy with JIT/OS, and does not measure request SLOs. | Benchmark the real app with warm-up, repeats, and multiple load profiles. |

## 13. Self-check exercises

**Question 1.** Why does Shenandoah aim for lower pauses even though it still has to collect many objects?

**Answer:** It moves much of the marking, evacuation, and reference-updating work into concurrent phases rather than doing all of it while the application is paused. JVM barriers and synchronization allow the application to keep running correctly while objects are relocated.

**Question 2.** A GC log records `Pause Init Mark 0.2ms` and `Concurrent Marking 40ms`. Was the JVM paused for 40.2ms?

**Answer:** You cannot draw that conclusion. `Concurrent Marking` runs concurrently with application threads; total STW must be calculated separately from actual pause events.

**Question 3.** Does Shenandoah eliminate all possibility of `Full GC` and `OutOfMemoryError`?

**Answer:** No. Under heavy allocation pressure, a live set too large for the heap, or GC falling behind, the JVM can experience stalls, degenerated/full GC, or OOM.

**Question 4.** Should `-XX:+UnlockExperimentalVMOptions` be treated as a required option to enable Shenandoah on Java 15?

**Answer:** No. Shenandoah became a production feature in JDK 15. **Specifically, Generational Shenandoah** on JDK 24 was experimental and required unlocking when tested; on JDK 25 this mode is a production feature per JEP 521.

**Question 5.** If GC pause p99 is only 1 ms while request p99 is 180 ms, can you conclude the service meets a 50 ms SLO?

**Answer:** No. Request SLOs are measured end-to-end; you must examine other bottlenecks and request traces rather than substituting GC pauses.

**Question 6.** Do the metrics `sampledOperationP99Ns` and `gcBeanTimeDeltaMs` in the example measure GC pause p99?

**Answer:** No. One measures sampled code operation duration; the other is coarse statistics from MXBeans. GC pause p99 must be extracted from GC logs/JFR pause events.

**Question 7.** Why might a 2-vCPU service respond slower under Shenandoah despite low GC pauses?

**Answer:** Concurrent GC threads and barriers share CPU with the application; if the CPU quota is already tight, the app can suffer CPU contention and make slower progress.

**Question 8.** When should Generational Shenandoah be considered?

**Answer:** When the JDK distribution/version supports it (JDK 25+ per JEP 521) and the workload has an allocation profile where separating young/old objects looks promising. Measure against a baseline and verify SLOs rather than enabling it just because it is new.

## 14. Key takeaways

- **Shenandoah targets low GC pauses** by moving **marking, evacuation, and reference updates** into phases concurrent with the application.
- **Low-pause does not mean zero-pause or hard real-time.** Brief STW pauses still occur, along with failure modes such as degenerated/full GC and OOM under pressure.
- **Pause duration differs from concurrent cycle duration**; do not add the entire cycle duration to application pause time.
- **Heap headroom and CPU quota are critical**: concurrent GC needs resources to keep up with the allocation rate.
- **JDK 15** promoted Shenandoah to a **production feature** (JEP 379), though availability depends on the JDK vendor/build.
- **JDK 25** standardized **Generational Shenandoah** (JEP 521); in JDK 24 generational was experimental—avoid blindly copying old flags.
- **Measure GC pauses via GC logs/JFR**, and measure request p99/p99.9 via application telemetry; combine with throughput, CPU, RSS, and errors.
- **Do not choose a collector from a single small test**. Benchmark real workloads, compare under identical conditions, test spikes, and define SLO rules before rollout.

### Reliable and up-to-date references

- [OpenJDK JEP 379 – Shenandoah: A Low-Pause-Time Garbage Collector (Production)](https://openjdk.org/jeps/379): Shenandoah promoted to a product feature in Java 15.
- [OpenJDK JEP 521 – Generational Shenandoah](https://openjdk.org/jeps/521): JDK 25 promoted generational mode to a product feature.
- [OpenJDK JEP 404 – Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): JDK 24 context and rationale for changes.
- [OpenJDK Shenandoah Project Wiki](https://wiki.openjdk.org/display/shenandoah/Main): design of concurrent mark/evacuation/update references, tuning, and availability.
- [OpenJDK mainline Java Launcher Options](https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md): `UseShenandoahGC`, `ShenandoahGCMode`, and heuristics in the source tree.
- [Inside Java – The Arrival of Java 15](https://inside.java/2020/09/15/the-arrival-of-java-15/): production Shenandoah in Java 15, with G1 still the default.
- [Red Hat – A beginner's guide to the Shenandoah garbage collector](https://developers.redhat.com/articles/2024/05/28/beginners-guide-shenandoah-garbage-collector): phases, design, and trade-offs.
- [Red Hat OpenJDK 25 Release Notes – Generational Shenandoah](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): generational mode in JDK 25.
- [Oracle Java 25 – Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html): goals and methodology for measuring GC/latency performance on HotSpot.
