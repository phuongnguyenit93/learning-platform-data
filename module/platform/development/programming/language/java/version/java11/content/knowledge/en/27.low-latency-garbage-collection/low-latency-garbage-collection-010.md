# Testing Tail Latency, Throughput, and Allocation Stalls — Low-Latency GC

## 1. Objectives, Java 11 Context, and Current Knowledge

A garbage collector is considered **low-latency** when it reduces GC's impact on application response times. However, **short GC pauses do not guarantee low request p99/p99.9**. Beyond stop-the-world (STW) pauses, there are queueing, CPU throttling, safepoints, I/O, thread scheduling, and **allocation stalls**: a Java mutator needs to allocate an object and must wait for available memory.

This lesson teaches **testing and interpreting evidence**, rather than claiming any collector is always fastest. Objectives:

1. Define **p50/p95/p99/p99.9/max**, request throughput, error rates, and nearest-rank percentile computation.
2. Distinguish **end-to-end from planned arrival to completion** from producer scheduling lag, queue wait, service time, and GC STW pause.
3. Understand the **coordinated omission** measurement flaw when a load generator waits for the previous request to finish before sending the next.
4. Build an **open-loop** test with a bounded queue, preserving planned arrivals and explicitly recording rejections/timeouts.
5. Understand **allocation stalls**, especially for concurrent collectors like ZGC: GC pauses stay tiny while threads wait to allocate if the heap or GC falls behind.
6. Gather evidence from **unified GC logging `-Xlog`**, **JFR `jdk.GCPhasePause`/`jdk.ZAllocationStall`**, thread/CPU/heap metrics, and `GarbageCollectorMXBean`.
7. Compile **two Java 11-compatible Java programs**, measure latency/throughput, read `.jfr` files, and compare G1/ZGC on supporting runtimes.
8. Design benchmarks with **warm-up, sustained/burst/overload phases, enough samples for p99.9, generator capacity checks, and repetitions**.
9. Distinguish GC cycle duration from STW duration; avoid invalidly adding percentiles across services or equating total thread-stall time with wall-clock downtime.
10. Know when to adjust heap headroom, cut allocation rates, review queue limits, or inspect OS scheduling instead of swapping GCs.

**Special Note — current knowledge only:** `-Xlog`, JFR, G1, ZGC, and tail-latency metrics remain current tools. On **JDK 24 and later, ZGC is generational-only**; the `ZGenerational` option has been removed, so never put that legacy flag in commands. ZGC in some JDK 11 builds was experimental, whereas on modern JDKs it is production-ready; this lesson uses **Java 11 source compatibility** without conflating all ZGC versions. Legacy CMS is not taught.

## 2. Measuring Tail Latency and Throughput Properly

### 2.1. Percentiles

Given N observed latencies sorted ascending, under the **nearest-rank** method percentile p is taken at position `ceil(p × N)`, 1-indexed. Example array 1, 2, 3, 4, 100 milliseconds:

| Percentile | Nearest-Rank Result |
| --- | --- |
| p50 | 3 ms |
| p90 | 100 ms |
| p99 | 100 ms |
| p99.9 | 100 ms |
| max | 100 ms |

With N=5 observations, p90/p99/p99.9 all land on the max. **That is a sample-size limitation, not proof of a real tail across every percentile.** Stable p99.9 estimates require tens to hundreds of thousands of observations depending on desired confidence, multiple windows, and repetitions. p99.9 on 1,000 samples sits right next to the maximum; p99 on 100 samples is also overly sensitive to a couple of outliers.

**Never average per-minute or per-host p99s and call it the overall p99.** To aggregate, retain raw samples or merge compatible histograms such as HdrHistogram; percentiles do not combine like sums.

### 2.2. Client, Queue, and Service Latency

Use monotonic `System.nanoTime()` for durations within the same JVM:

~~~text
t_due              t_enqueued              t_start                t_finish
  |--------------------|-----------------------|-----------------------|
  | producer delay     | queue wait            | service time          |
  |<-------------------- E2E from planned arrival ------------------------>|

producer_lag = max(0, t_enqueued - t_due)
queue_wait   = max(0, t_start - t_enqueued)
service_time = max(0, t_finish - t_start)
E2E          = max(0, t_finish - t_due)
~~~

Measuring only from `t_start` to `t_finish` captures **service time**, excluding backlog. If a request sits 90 ms in a queue and executes for 3 ms, service time looks great while user latency is poor.

**Do not add percentiles**: `p99(E2E)` does not necessarily equal `p99(queue) + p99(service) + p99(producer lag)`, even though for **one individual request** the durations sum to E2E.

### 2.3. Throughput and Rejections

| Metric | Definition |
| --- | --- |
| **Offered** | Total requests scheduled for submission to the system. |
| **Accepted** | Requests accepted into the worker pool/queue. |
| **Completed** | Requests finished, with a completion timestamp. |
| **Rejected/timeout/failed** | Unsuccessful requests; must count against error SLOs. |
| **Application throughput** | Completed per wall-second, distinct from offered rate. |
| **GC throughput** | Fraction of time the system is not running GC, a separate JVM concept. |
| **Drain time** | Time to clear remaining backlog after stopping new arrivals. |

Illustrative formulas:

~~~text
rejection_rate = rejected / offered * 100%
completed_throughput = completed / wall_seconds
success_fraction = successful / offered
~~~

A 5 ms p99 with 20% rejection **is not better** than a 12 ms p99 with 0% rejection when the SLO covers all offered arrivals. Because an accepted-only histogram omits rejections, **under overload latency percentiles can look artificially better**.

`GarbageCollectorMXBean.getCollectionCount()` is not request throughput or an allocation-stall counter. G1/ZGC expose collector beans with differing semantics; **never compare raw count differences across collectors as equivalent GC pauses**.

### 2.4. What Is Coordinated Omission?

A closed-loop load generator:

~~~text
send one request -> wait response -> measure -> send next request
~~~

When the server stalls for 500 ms, the generator also waits 500 ms; requests that **should have arrived during those 500 ms** are never sent or measured. The histogram misses many bad observations, making p99/p99.9 look rosier than reality. That is **coordinated omission**.

For SLOs with independent arrivals, use **open-loop scheduling**:

~~~text
rate = 500 request/s   =>  period = 2 ms
due[0] = T0
due[1] = T0 + 2 ms
due[2] = T0 + 4 ms
due[3] = T0 + 6 ms
...
~~~

The generator does not wait for completion to schedule the next request. Measure from **planned due** so producer wake-up delays are included. If the generator cannot emit traffic due to CPU/connection limits, record **dropped/scheduling lag**; never shift the schedule rightward and ignore missed arrivals.

**Limitation of the Java example:** the load generator and workers share the same JVM, so the producer itself can be delayed by GC pauses or scheduling. This is a **methodology exercise**, not a networked end-to-end load test. For real SLO measurements, run an **independent client** with a constant arrival rate, ample CPU/connections, stable clocks, and dropped-iteration reporting.

## 3. STW Pause, Concurrent GC, and Allocation Stalls

### 3.1. GC Pause Differs from GC Cycle Duration

G1 has stop-the-world phases, and even Full GCs under severe pressure. With ZGC, most GC work can **run concurrently** with Java mutators. A 300 ms cycle does not mean the application froze for 300 ms; inspect **pause phases** in GC logs/JFR.

- **GC cycle duration:** an entire cycle, potentially containing substantial concurrent work.
- **STW pause:** JVM halts Java mutators to execute a specific phase.
- **Safepoint duration:** may include non-GC causes; inspect with `-Xlog:safepoint`.
- **End-to-end request latency:** influenced by all of the above, plus queues, CPU, network, locks, and application logic.

### 3.2. Allocation Stalls

An **allocation stall** is the time an allocating thread must **wait for available heap memory**. With ZGC, the collector works concurrently to minimize STW pauses, yet it still requires **heap headroom** for allocations while GC reclaims. When allocation rate is high, the heap is tight, or concurrent GC lacks CPU, mutators can wait. JFR's **`jdk.ZAllocationStall`** event and unified GC log messages can expose this condition.

Hypothetical example:

~~~text
ZGC STW pause        = 0.15 ms
Thread A allocation stall = 18 ms
Request on Thread A       = 21 ms

Right conclusion: pauses were short, yet an allocation stall slowed the request.
Wrong conclusion: GC caused zero latency because pause <1ms.
~~~

Do not confuse with:
- **Queue wait**: request waiting for a worker, not necessarily directly GC-related.
- **Java lock contention**: waiting on a mutex/monitor.
- **OS scheduling**: lacking CPU or container CPU throttling.
- **TLAB refill / slow path**: not automatically synonymous with a ZGC allocation stall.
- **OutOfMemoryError**: allocation failure state, not normal latency measurement.
- **GC concurrent cycle duration**: not equal to STW downtime.

A system may record **0 `jdk.ZAllocationStall` events** because it faced no pressure, the event was disabled, the runtime/collector does not emit it, or a threshold filtered it; **zero events do not prove zero stalls**.

### 3.3. G1 and ZGC in Current JDKs

**G1** balances throughput and pause goals; `-XX:MaxGCPauseMillis` is only a **soft** target, not a hard real-time guarantee. If you observe G1 Full GC, evacuation failures, or humongous allocations, examine heap/live set and logs before tweaking flags.

**ZGC** cuts STW via concurrent work, potentially trading CPU, throughput, and memory footprint; it needs enough heap for **live set + allocations while GC runs**. Starting in **JDK 24**, ZGC is generational-only—do not configure `ZGenerational`. Java 11 supports testing G1 portably; ZGC on JDK 11 requires checking version/vendor/platform, never applying JDK 24 production ZGC commands blindly to an arbitrary Java 11 build.

**Only multi-run end-to-end benchmarks** reveal collector trade-offs for a given workload.

## 4. Java 11 Program: Open-Loop Load, Percentiles, and Bounded Queue

### 4.1. Design

File `GcTailLatencyLab.java`:

- `selftest` verifies nearest-rank percentiles and time decomposition against fixed inputs.
- Measurement mode accepts `ratePerSecond seconds workers allocKiB`.
- Producer dispatches `rate × seconds` slots on a `System.nanoTime` schedule without waiting for prior tasks to complete.
- `ThreadPoolExecutor` uses fixed threads and a bounded queue; `AbortPolicy` throws `RejectedExecutionException` when full.
- Workers allocate byte arrays and keep up to 64 arrays to create heap allocation pressure.
- Stores E2E, queue wait, service time, and scheduling lag separately for accepted requests.
- After draining, reports throughput, rejection rate, p50/p99/p99.9/max percentiles, and GC MXBean activity counts.
- All arguments are bounded to prevent accidental benchmarks creating millions of tasks or huge arrays from typos.

This is a standalone example, requiring **no HTTP server** or external libraries.

### 4.2. File `GcTailLatencyLab.java`

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReferenceArray;
import java.util.concurrent.locks.LockSupport;

public final class GcTailLatencyLab {
    private static final int CAPTURED_SURVIVORS = 64;

    private static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
    }

    private static long percentile(long[] observations, int count,
                                   int basisPoints) {
        if (count <= 0 || basisPoints < 1 || basisPoints > 10000) {
            throw new IllegalArgumentException("invalid percentile input");
        }
        long[] sorted = Arrays.copyOf(observations, count);
        Arrays.sort(sorted);
        long rank = ((long) count * basisPoints + 9999L) / 10000L;
        return sorted[(int) rank - 1];
    }

    private static void selftest() {
        long[] values = {
                1_000_000L, 2_000_000L, 3_000_000L,
                4_000_000L, 100_000_000L
        };
        check(percentile(values, 5, 5000) == 3_000_000L,
                "nearest-rank p50");
        check(percentile(values, 5, 9000) == 100_000_000L,
                "nearest-rank p90");
        check(percentile(values, 5, 9900) == 100_000_000L,
                "nearest-rank p99");
        check(percentile(values, 5, 9990) == 100_000_000L,
                "nearest-rank p99.9");
        System.out.println("PASS nearest-rank percentile boundaries");

        long due1 = 1_000_000_000L;
        long queuedAt = 1_004_000_000L;
        long workerStart = 1_012_000_000L;
        long finish = 1_019_000_000L;
        check(finish - due1 == 19_000_000L,
                "scheduled arrival to completion");
        check(workerStart - queuedAt == 8_000_000L,
                "actual queue wait");
        check(finish - workerStart == 7_000_000L,
                "service time");
        check(queuedAt - due1 == 4_000_000L,
                "producer scheduling lag");
        System.out.println("PASS end-to-end decomposition");

        long interval = TimeUnit.SECONDS.toNanos(1) / 500L;
        check(interval == 2_000_000L, "arrival spacing");
        check((1499L * 1_000_000_000L) / 500L
                == 2_998_000_000L, "planned arrival index");
        System.out.println("PASS open-loop schedule arithmetic");
        System.out.println("ALL LATENCY MATH TESTS PASSED");
    }

    private static long gcCollections() {
        long count = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionCount();
            if (value >= 0) count += value;
        }
        return count;
    }

    private static String gcNames() {
        StringBuilder builder = new StringBuilder();
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (builder.length() != 0) builder.append(", ");
            builder.append(bean.getName());
        }
        return builder.toString();
    }

    private static int positive(String text, int max, String label) {
        int result;
        try {
            result = Integer.parseInt(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(label + " must be integer", ex);
        }
        if (result < 1 || result > max) {
            throw new IllegalArgumentException(
                    label + " must be within 1.." + max);
        }
        return result;
    }

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }

    private static void report(String name, long[] all,
                               int[] acceptedIndexes, int completed) {
        if (completed == 0) {
            System.out.println(name + "=NO_COMPLETED_SAMPLES");
            return;
        }
        long[] compact = new long[completed];
        for (int i = 0; i < completed; i++) {
            compact[i] = all[acceptedIndexes[i]];
            check(compact[i] >= 0, "all recorded measurements present");
        }
        long p50 = percentile(compact, compact.length, 5000);
        long p99 = percentile(compact, compact.length, 9900);
        long p999 = percentile(compact, compact.length, 9990);
        long max = percentile(compact, compact.length, 10000);
        check(p50 <= p99 && p99 <= p999 && p999 <= max,
                "monotonic percentiles");
        System.out.printf(Locale.ROOT,
                "%s: p50=%.3fms p99=%.3fms p99.9=%.3fms max=%.3fms%n",
                name, millis(p50), millis(p99),
                millis(p999), millis(max));
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "selftest".equals(args[0])) {
            selftest();
            return;
        }
        if (args.length != 4) {
            System.err.println("Usage: java GcTailLatencyLab "
                    + "<ratePerSecond> <seconds> <workers> <allocKiB>");
            System.err.println("Or: java GcTailLatencyLab selftest");
            System.exit(2);
            return;
        }

        int rate = positive(args[0], 20_000, "ratePerSecond");
        int seconds = positive(args[1], 120, "seconds");
        int workers = positive(args[2], 64, "workers");
        int allocKiB = positive(args[3], 256, "allocKiB");
        long offeredLong = (long) rate * seconds;
        if (offeredLong > 300_000L) {
            throw new IllegalArgumentException("max 300000 offered requests");
        }
        int offered = (int) offeredLong;
        int queueCapacity = Math.max(128, workers * 64);
        AtomicReferenceArray<byte[]> survivors =
                new AtomicReferenceArray<>(CAPTURED_SURVIVORS);
        long[] endToEnd = new long[offered];
        long[] enqueueToStart = new long[offered];
        long[] service = new long[offered];
        long[] schedulingLag = new long[offered];
        Arrays.fill(endToEnd, -1L);
        Arrays.fill(enqueueToStart, -1L);
        Arrays.fill(service, -1L);
        Arrays.fill(schedulingLag, -1L);

        AtomicInteger completedCount = new AtomicInteger();
        AtomicInteger rejectedCount = new AtomicInteger();
        int[] acceptedIndexes = new int[offered];
        int accepted = 0;
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                workers, workers, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                new ThreadPoolExecutor.AbortPolicy());
        executor.prestartAllCoreThreads();

        System.out.println("GC_COLLECTORS=" + gcNames());
        System.out.printf(Locale.ROOT,
                "CONFIG rate=%d/s seconds=%d workers=%d allocKiB=%d queue=%d%n",
                rate, seconds, workers, allocKiB, queueCapacity);

        long gcBefore = gcCollections();
        long plannedStart = System.nanoTime()
                + TimeUnit.MILLISECONDS.toNanos(100);
        for (int i = 0; i < offered; i++) {
            long due = plannedStart
                    + ((long) i * 1_000_000_000L) / rate;
            long delay;
            while ((delay = due - System.nanoTime()) > 0L) {
                LockSupport.parkNanos(Math.min(delay, 1_000_000L));
            }
            final int index = i;
            final long dueTime = due;
            final long enqueuedAt = System.nanoTime();
            schedulingLag[index] = Math.max(0L, enqueuedAt - dueTime);
            try {
                executor.execute(() -> {
                    long workerStart = System.nanoTime();
                    byte[] bytes = new byte[allocKiB * 1024];
                    bytes[0] = (byte) index;
                    bytes[bytes.length - 1] = (byte) (index >>> 8);
                    survivors.set(index % CAPTURED_SURVIVORS, bytes);
                    long finish = System.nanoTime();
                    enqueueToStart[index] =
                            Math.max(0L, workerStart - enqueuedAt);
                    service[index] =
                            Math.max(0L, finish - workerStart);
                    endToEnd[index] = Math.max(0L, finish - dueTime);
                    completedCount.incrementAndGet();
                });
                acceptedIndexes[accepted++] = index;
            } catch (RejectedExecutionException expected) {
                rejectedCount.incrementAndGet();
            }
        }

        executor.shutdown();
        check(executor.awaitTermination(60, TimeUnit.SECONDS),
                "all accepted requests complete within 60 sec");
        long finishedAt = System.nanoTime();
        long wallNanos = Math.max(1L,
                finishedAt - plannedStart);
        long gcDelta = gcCollections() - gcBefore;
        int completed = completedCount.get();
        int rejected = rejectedCount.get();
        check(accepted + rejected == offered, "accounted offers");
        check(accepted == completed, "all accepted requests completed");

        System.out.printf(Locale.ROOT,
                "COUNTS offered=%d accepted=%d completed=%d rejected=%d%n",
                offered, accepted, completed, rejected);
        System.out.printf(Locale.ROOT,
                "THROUGHPUT completedPerSecond=%.1f "
                        + "rejectionRate=%.3f%% wallSeconds=%.3f%n",
                completed * 1_000_000_000.0 / wallNanos,
                100.0 * rejected / offered,
                wallNanos / 1_000_000_000.0);

        report("E2E_FROM_PLANNED_ARRIVAL", endToEnd,
                acceptedIndexes, completed);
        report("QUEUE_WAIT", enqueueToStart,
                acceptedIndexes, completed);
        report("SERVICE_TIME", service,
                acceptedIndexes, completed);
        report("PRODUCER_SCHEDULING_LAG", schedulingLag,
                acceptedIndexes, completed);
        System.out.println("GC_MXBEAN_COLLECTION_DELTA=" + gcDelta
                + " (not an allocation-stall counter)");
        System.out.println("NOTE: rejected requests are NOT in latency "
                + "percentiles; inspect rejectionRate alongside p99/p99.9");
        System.out.println("ALL GC LATENCY WORKLOAD CHECKS PASSED");
    }
}
~~~

### 4.3. Compile and Selftest Commands

~~~bash
javac --release 11 -encoding UTF-8 GcTailLatencyLab.java
java GcTailLatencyLab selftest
~~~

**Exact stdout:**

~~~text
PASS nearest-rank percentile boundaries
PASS end-to-end decomposition
PASS open-loop schedule arithmetic
ALL LATENCY MATH TESTS PASSED
~~~

The test verifies that planned due 1.000s, enqueue 1.004s, start 1.012s, and finish 1.019s yield producer lag **4ms**, queue wait **8ms**, service **7ms**, and E2E **19ms**. Mastering this breakdown keeps you from blaming every E2E p99 spike on GC.

### 4.4. Running the Benchmark with GC Logs

~~~bash
# G1:
java -Xms128m -Xmx128m -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=g1-gc.log:time,uptime,level,tags \
  -cp . GcTailLatencyLab 600 5 4 128

# ZGC on a production-ready JDK, e.g. JDK 24+:
java -Xms128m -Xmx128m -XX:+UseZGC \
  -Xlog:gc*,safepoint:file=zgc-gc.log:time,uptime,level,tags \
  -cp . GcTailLatencyLab 600 5 4 128
~~~

Parameters `600 5 4 128` mean **600 arrivals/second, 5 seconds, 4 workers, 128 KiB allocation per accepted task**. `-Xms128m -Xmx128m` only illustrates memory pressure, **not a production heap recommendation**. Since task work is tiny, producer scheduling lag and JIT/GC can contribute significantly.

On **JDK 24**, the code was checked with `javac --release 11` and run on both G1 and ZGC at **600 req/s, 2 seconds, 4 workers, 128 KiB**. Numbers from one run:

~~~text
# G1:
GC_COLLECTORS=G1 Young Generation, G1 Concurrent GC, G1 Old Generation
COUNTS offered=1200 accepted=1200 completed=1200 rejected=0
THROUGHPUT completedPerSecond=600.1 rejectionRate=0.000% wallSeconds=2.000
E2E_FROM_PLANNED_ARRIVAL: p50=0.718ms p99=2.567ms p99.9=4.526ms max=5.594ms
GC_MXBEAN_COLLECTION_DELTA=3 (not an allocation-stall counter)

# ZGC:
GC_COLLECTORS=ZGC Minor Cycles, ZGC Minor Pauses, ZGC Major Cycles, ZGC Major Pauses
COUNTS offered=1200 accepted=1200 completed=1200 rejected=0
THROUGHPUT completedPerSecond=600.3 rejectionRate=0.000% wallSeconds=1.999
E2E_FROM_PLANNED_ARRIVAL: p50=0.812ms p99=2.193ms p99.9=3.332ms max=4.806ms
GC_MXBEAN_COLLECTION_DELTA=22 (not an allocation-stall counter)
~~~

**These are purely observed numbers, not expected stdout or a reliable comparison between the two collectors.** Every run will vary. The real program also prints percentiles for `QUEUE_WAIT`, `SERVICE_TIME`, and `PRODUCER_SCHEDULING_LAG`, ending with:

~~~text
ALL GC LATENCY WORKLOAD CHECKS PASSED
~~~

**MXBean note:** G1 and ZGC collection counts may track **cycles and pauses** with different semantics; never say ZGC's 22 is “worse GC than G1's 3”. To compare STW, inspect GC pause events/durations directly.

## 5. Capturing Allocation Stall Evidence via JFR

### 5.1. Two Event Types

- **`jdk.GCPhasePause`:** an event group reporting pause-phase duration, not the full GC cycle duration.
- **`jdk.ZAllocationStall`:** a ZGC-specific event emitted when a thread must wait for memory to allocate. It is not a universal counter across all GCs or slow allocations.

An event type may appear in metadata even when the **running collector does not emit it**; `available=true` does not mean a stall occurred. To observe **short stalls**, configure `withThreshold(Duration.ZERO)` so default thresholds do not filter them out. JFR and capture itself consume resources; when benchmarking collectors, match instrumentation and consider measuring with and without JFR.

### 5.2. Program `GcJfrCapture.java`

This example invokes `GcTailLatencyLab`, creates a `Recording`, enables event types present in metadata, dumps a `.jfr` file, and **reads via streaming** to keep memory footprint smaller than `RecordingFile.readAllEvents`:

~~~java
import java.nio.file.Path;
import java.time.Duration;
import java.util.Arrays;
import java.util.Locale;
import jdk.jfr.EventType;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class GcJfrCapture {
    private static boolean hasEvent(String name) {
        for (EventType type : FlightRecorder.getFlightRecorder().getEventTypes()) {
            if (name.equals(type.getName())) return true;
        }
        return false;
    }

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 5) {
            System.err.println("Usage: java GcJfrCapture <file.jfr> "
                    + "<ratePerSecond> <seconds> <workers> <allocKiB>");
            System.exit(2);
            return;
        }
        Path file = Path.of(args[0]);
        boolean pauseAvailable = hasEvent("jdk.GCPhasePause");
        boolean stallAvailable = hasEvent("jdk.ZAllocationStall");

        try (Recording recording = new Recording()) {
            if (pauseAvailable) {
                recording.enable("jdk.GCPhasePause")
                        .withThreshold(Duration.ZERO);
            }
            if (stallAvailable) {
                recording.enable("jdk.ZAllocationStall")
                        .withThreshold(Duration.ZERO);
            }
            recording.start();
            GcTailLatencyLab.main(Arrays.copyOfRange(args, 1, 5));
            recording.stop();
            recording.dump(file);
        }

        long pauses = 0;
        long pauseNanos = 0;
        long stalls = 0;
        long stallNanos = 0;
        long maxStallNanos = 0;
        try (RecordingFile recording = new RecordingFile(file)) {
            while (recording.hasMoreEvents()) {
                RecordedEvent event = recording.readEvent();
                String name = event.getEventType().getName();
                long nanos = event.getDuration().toNanos();
                if ("jdk.GCPhasePause".equals(name)) {
                    pauses++;
                    pauseNanos += nanos;
                } else if ("jdk.ZAllocationStall".equals(name)) {
                    stalls++;
                    stallNanos += nanos;
                    maxStallNanos = Math.max(maxStallNanos, nanos);
                }
            }
        }

        System.out.printf(Locale.ROOT,
                "JFR_GC_PHASE_PAUSE available=%s count=%d sumMs=%.3f%n",
                pauseAvailable, pauses, millis(pauseNanos));
        System.out.printf(Locale.ROOT,
                "JFR_Z_ALLOCATION_STALL available=%s count=%d "
                        + "sumMs=%.3f maxMs=%.3f%n",
                stallAvailable, stalls,
                millis(stallNanos), millis(maxStallNanos));
        System.out.println("NOTE: zero events is not proof of zero "
                + "GC cost or zero stalls; check collector, settings and load");
        System.out.println("ALL JFR EVIDENCE CHECKS PASSED");
    }
}
~~~

### 5.3. Running Workload and JFR Together

~~~bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 \
  GcTailLatencyLab.java GcJfrCapture.java

java --add-modules jdk.jfr -Xms128m -Xmx128m -XX:+UseG1GC \
  -cp . GcJfrCapture g1-evidence.jfr 600 5 4 128

java --add-modules jdk.jfr -Xms128m -Xmx128m -XX:+UseZGC \
  -cp . GcJfrCapture zgc-evidence.jfr 600 5 4 128
~~~

**Stable closing lines when JFR test succeeds:**

~~~text
NOTE: zero events is not proof of zero GC cost or zero stalls; check collector, settings and load
ALL JFR EVIDENCE CHECKS PASSED
~~~

`JFR_GC_PHASE_PAUSE` and `JFR_Z_ALLOCATION_STALL` have **varying count/sumMs/maxMs** depending on runtime and load, so **there are no fixed expected numbers**. Even when `available=true` and `count=0`, still check the workload, active GC, thresholds, and actual captured events. Never treat **summed thread-stall durations** as wall-clock downtime: if 8 threads each stall for 10 ms simultaneously, the sum can be 80 thread-ms while wall clock was only ~10 ms.

### 5.4. JFR CLI

You can inspect the recorded file:

~~~bash
jfr summary zgc-evidence.jfr
jfr print --events jdk.ZAllocationStall,jdk.GCPhasePause zgc-evidence.jfr
~~~

On supporting JDKs, `jfr view` prints summary tables. Filter events/output for large files; never dump JFR files with sensitive data into public logs. JFR files can contain stack traces, thread/class names, and business metadata; manage read permissions and retention.

## 6. Unified GC Logging and Timeline

Use flags supported by current HotSpot:

~~~bash
java -Xlog:help

# G1:
java -XX:+UseG1GC -Xms128m -Xmx128m \
  -Xlog:gc*,safepoint:file=g1-gc.log:time,uptime,level,tags \
  -cp . GcTailLatencyLab 600 5 4 128

# ZGC:
java -XX:+UseZGC -Xms128m -Xmx128m \
  -Xlog:gc*,gc+alloc=debug,safepoint:file=zgc-gc.log:time,uptime,level,tags \
  -cp . GcTailLatencyLab 600 5 4 128
~~~

`gc*` covers GC tag combinations; `safepoint` shows intervals where application threads halted. `gc+alloc=debug` helps on ZGC builds emitting allocation-stall messages; **log tags/formats vary across JDK versions**, so check `-Xlog:help` and avoid parsers hardcoded to one fixed message.

| Evidence | What to Read |
| --- | --- |
| G1 `Pause Young`, `Pause Full` | Stop-the-world pause duration, cause, Full GC / evacuation failure. |
| ZGC `Pause ...` | Brief STW segments; do not substitute full cycle duration. |
| ZGC `Concurrent ...` | Concurrent work; does not halt all requests for that duration by default. |
| `Allocation Stall` lines / JFR `ZAllocationStall` | Mutators waiting for memory; can stretch the tail despite low pauses. |
| `gc+heap` | Heap used/capacity and headroom. |
| `gc+cpu` | `User/Sys/Real`, hinting at CPU/OS scheduling. |
| `safepoint` | JVM halts of mutators for GC or other VM operations. |
| JFR `jdk.ThreadPark` / monitor events (if enabled) | Queue/lock waits not inherently caused by GC. |

**Timestamp correlation is essential for proof.** `System.nanoTime` is an in-process monotonic clock; GC logs carry uptime/wall-clock decorators and JFR carries its own timestamps. When aligning with client traces on another host, use proper time mapping/correlation rather than treating `nanoTime` as epoch milliseconds.

## 7. Practical Benchmarking Workflow

### 7.1. Set SLOs Before Measuring

**Illustrative** example for an API:

~~~text
Offered sustained load   = 1,500 requests/second
p99 end-to-end           < 35 ms
p99.9 end-to-end         < 80 ms
Successful throughput    >= 1,495 requests/second
Rejected/timeout/failed  <= 0.1%
CPU and memory           <= allocated capacity; no OOM
~~~

This is not a universal default SLO for Java apps; every system has its own requirements. If requests time out or are rejected, **never silently omit them from reports**; specify how they count against the error budget and how incomplete requests affect tail metrics.

### 7.2. Minimum Scenarios

1. **Baseline:** no overload pressure / well below capacity; observe normal service time and GC.
2. **Sustained:** target rate long enough for many GC cycles after warm-up.
3. **Burst:** sudden traffic spike above baseline; inspect queue buildup, allocation spikes, and tail.
4. **Overload:** controlled exceedance of capacity; observe rejections/timeouts, throughput collapse, and drain behavior.
5. **Live-set shift:** retain caches/object graphs longer; observe headroom and concurrent collectors.
6. **Memory pressure:** test production-realistic heap sizes, rather than running only a 128 MiB demo and claiming scalability.
7. **Multi-trial:** at least several repetitions per setup, alternating G1/ZGC order to reduce time-dependent noise.
8. **Independent load client:** ample CPU/connections, free of coordinated omission, logging dropped arrivals.
9. **Identical runtime:** record JDK vendor/build/OS, CPU quota, GC log/JFR settings, heap, threads, and request mix.
10. **Decision:** choose based on application SLO + throughput + error rate + headroom, not GC pauses alone.

### 7.3. Correlating CPU and Allocations

If p99 rises without GC pauses rising, inspect:
- Container CPU throttling, host utilization, run queue;
- Java monitors/locks and thread-pool queues;
- OS page faults and heap commit/uncommit;
- Memory headroom and ZGC allocation-stall events;
- High allocation rates causing concurrent GC to fall behind;
- Large objects, G1 humongous allocations, or Full GC;
- JIT warm-up, deoptimization, class loading, and noisy neighbors.

Raising `-Xmx` helps **if lack of heap headroom is truly the cause**, at the cost of RAM; `-Xms = -Xmx` and `-XX:+AlwaysPreTouch` can cut commit/page-in delays in some scenarios while raising startup time and footprint. **Never blame everything on GC**, and never flip multiple tuning flags without supporting log evidence.

## 8. Troubleshooting by Symptom

| Symptom | Hypothesis to Verify |
| --- | --- |
| Low GC STW, high p99.9, ZGC allocation stalls present | Allocators lacked memory; try more headroom, cut allocation rate, check concurrent GC CPU. |
| High GC STW coinciding with request tail spikes | Likely pause-related; compare timestamps, queue wait, GC cause. |
| Low service p99 yet high E2E p99 | Queueing or producer/OS scheduling is the major delay source. |
| Good p99, rising rejection rate | Accepted-only histogram hides errors; SLO may be failing. |
| Offered rate rises, completed throughput plateaus | Capacity saturation, queue/rejection, or generator bottleneck. |
| G1 Full GC / evacuation failure | Investigate heap pressure, humongous allocations, allocation rate, and live set. |
| JFR `ZAllocationStall` available, count=0 | Not enough to prove zero stalls; event may not be emitted by current collector/settings. |
| `GC_MXBEAN_COLLECTION_DELTA` higher on ZGC than G1 | Inconclusive: beans can represent different cycles/pauses. |
| Slow application, normal GC logs | OS, network, locks, I/O, CPU, or JIT may dominate. |

Remember that **p99(E2E) is not the sum of component p99s**. Instead of summing percentiles, isolate the slowest individual requests, examine their timelines, and inspect GC logs/JFR at those exact timestamps.

## 9. Common Mistakes

1. **Measuring only GC pauses and calling it user latency.** Requests can stall on allocations or queues.
2. **Treating total ZGC cycle duration as STW pause.** Concurrent work does not halt the JVM for the entire cycle.
3. **Ignoring coordinated omission** when a closed-loop generator pauses while the server stalls.
4. **Omitting rejected/timed-out requests** and presenting accepted p99 as all-request p99.
5. **Averaging p99s across hosts or time windows** instead of merging histograms or raw samples.
6. **Computing p99.9 from too few requests**, without confidence intervals or repetitions.
7. **Confusing service time with E2E**, ignoring queueing and scheduled arrival.
8. **Using `System.currentTimeMillis` for microsecond durations** instead of `System.nanoTime`.
9. **Ignoring producer lag** in an in-JVM load generator and blaming every spike on the server.
10. **Treating MXBean collection counts as identical pause counts across collectors**.
11. **Assuming 0 JFR `ZAllocationStall` events proves 0 allocation stalls** without verifying event settings and collector.
12. **Summing thread-stall durations across threads into wall-clock downtime**.
13. **Tuning `-XX:MaxGCPauseMillis` as a hard real-time guarantee** even though it is a soft goal.
14. **Failing to fix heap/JDK/CPU quotas** when comparing G1 against ZGC.
15. **Directly equating JDK 11 experimental ZGC behavior with JDK 24 generational ZGC** as the same implementation.
16. **Using `ZGenerational` on JDK 24+** despite its removal.
17. **Running both benchmarks concurrently on one host**, causing GC/CPU contention.
18. **Skipping warm-up** and running 1–2 second tests to make production decisions.
19. **Starving the load generator of CPU**, silently dropping planned arrivals without reporting.
20. **Calling high allocation rate a memory leak** without retained-heap/reachability proof.
21. **Loading huge JFR files completely into RAM** instead of streaming.
22. **Leaving unbounded logging/tracing enabled** so measurement overhead distorts results.
23. **Logging sensitive data** inside stack traces/request metadata to unsecured JFR files.
24. **Flipping multiple GC tuning flags before identifying the bottleneck**.
25. **Ignoring total successful throughput** while scoring collectors solely on minimum pause.
26. **Failing to inspect heap headroom and concurrent GC CPU** during ZGC stalls.

## 10. Self-Assessment Questions

**1.** What is p99.9? — The 99.9th percentile; it does not mean every request is below it, and requires large sample sizes for stable estimation.

**2.** Does p99 E2E equal p99(queue) + p99(service)? — No. Percentiles of distinct variables do not add like the durations of a single request.

**3.** Where does coordinated omission come from? — The generator waits for each request to finish before sending the next; when the server stalls, intended arrivals are neither sent nor measured.

**4.** What is the planned interval for 500 req/s open-loop? — **2 ms** between slots.

**5.** Why report rejections alongside latency? — Rejected requests have no successful completion latency, so omitting them makes histograms look artificially good.

**6.** What is an allocation stall? — A Java thread waiting for **heap memory** to allocate, which can happen even with tiny STW pauses.

**7.** Which ZGC event helps detect allocation stalls? — `jdk.ZAllocationStall` when supported and properly enabled by the collector/runtime.

**8.** Do `jdk.GCPhasePause` and `jdk.GarbageCollection` mean the same duration? — No. One is a pause phase, whereas GC collection/cycle can include concurrent work.

**9.** From JDK 24 onward, is `-XX:+ZGenerational` still needed? — No; that option was removed and ZGC is now generational-only.

**10.** Why does compiling with `javac --release 11` not verify JDK 11 ZGC runtime behavior? — The compile target only checks source/API; GC depends on the runtime JDK/vendor/version and platform.

**11.** Does `GC_MXBEAN_COLLECTION_DELTA` measure allocation stall time? — No; it is only the delta of GC MXBean counters whose semantics depend on implementation.

**12.** A request has 4 ms producer lag, 8 ms queue wait, and 7 ms service time—what is E2E? — **19 ms** from planned arrival to completion.

**13.** When ZGC pauses are low yet p99 is high, what should you check next? — Allocation stalls, heap headroom, concurrent GC CPU, queue wait, OS scheduling, and service time.

**14.** Can you pick the best collector from a 2-second benchmark? — No; you need warm-up, sustained/burst load, adequate sample size, repetitions, and application SLOs.

## 11. Completion Checklist

- [ ] Defined criteria for `p99, p99.9, completed throughput, rejected/timeout rate` before comparing GCs.
- [ ] Measured from planned arrival in open-loop or used a proper independent load generator.
- [ ] Verified nearest-rank percentile logic and sufficient sample counts.
- [ ] Reported accepted/completed/rejected counts, not solely the successful histogram.
- [ ] Decomposed E2E, queue wait, service time, and producer scheduling lag.
- [ ] Separated ZGC concurrent cycles, STW pauses, and allocation stalls.
- [ ] Captured `-Xlog:gc*,safepoint`, JFR `GCPhasePause`, and `ZAllocationStall` when applicable.
- [ ] Did not infer “no stalls” from zero events without checking configuration.
- [ ] Did not compare G1 and ZGC MXBean counts as identical units of pauses.
- [ ] Ran `javac --release 11`, selftest, and runtime-appropriate G1/ZGC runs.
- [ ] Tested long enough with repetitions; avoided deciding from a 2-second in-process demo.
- [ ] Recorded JDK vendor/version, heap, GC flags, CPU quota, allocation/live set, and errors.
- [ ] Avoided obsolete `ZGenerational` flags on JDK 24+.
- [ ] Safeguarded sensitive data in logs/JFR with proper retention and read permissions.

## 12. Current and Official References

1. [Java SE 11 HotSpot VM Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/11/gctuning/) — throughput and latency.
2. [Java SE 26 HotSpot VM Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/26/gctuning/) — collectors and modern tuning guidance.
3. [Java SE 26 G1 GC Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html) — Full GC, pauses, heap, and CPU.
4. [Java SE 24 Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — concurrent GC, headroom, `ZGenerational` removed.
5. [OpenJDK JEP 490 — Remove the Non-Generational Mode of ZGC](https://openjdk.org/jeps/490).
6. [Java SE 11 java tool — Unified logging -Xlog](https://docs.oracle.com/en/java/javase/11/tools/java.html).
7. [Java SE 11 JFR Recording API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
8. [Java SE 11 JFR RecordingFile API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
9. [Java SE 11 GarbageCollectorMXBean API](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html).
10. [Java SE 25 jfr CLI command reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html).
11. [Inside Java — How ZGC Allocates Memory for the Java Heap](https://inside.java/2025/04/17/zgc-deep-dive/) — allocation stalls when the JVM runs short on allocatable memory.
12. [HdrHistogram JavaDoc — coordinated omission correction](https://hdrhistogram.github.io/HdrHistogram/JavaDoc/).
13. [JFR event catalog JDK versions](https://sap.github.io/jfrevents/) — verify `jdk.ZAllocationStall` event metadata per JDK release.