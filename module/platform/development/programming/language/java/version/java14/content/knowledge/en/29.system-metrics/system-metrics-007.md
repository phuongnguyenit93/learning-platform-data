# Sampling Intervals and Unavailable-Metric Sentinels in Java System Metrics

> **Context:** Java 14 → **System Metrics**. This lesson clarifies sampling intervals, observation windows of CPU/OS metrics, how to interpret negative values indicating missing data, and the difference between polling MXBeans and periodic JFR events. `com.sun.management.OperatingSystemMXBean.getCpuLoad()` was introduced in **Java 14**; all APIs and examples below remain valid in Java 17+ and current JDKs, without teaching deprecated methods as new solutions.

## 1. Objectives

After studying this lesson, you will be able to:

1. Distinguish **polling interval**, **internal observation window**, **event period**, and **callback latency**.
2. Read `getCpuLoad()`, `getProcessCpuLoad()`, `getSystemLoadAverage()`, and `getProcessCpuTime()` without confusing meanings and units.
3. Distinguish **`0.0` = CPU idle per a valid measurement** from **negative value = no metric available**.
4. Understand why the first invocation of CPU load APIs has an **undefined** observation interval and offers no guarantee of returning a valid measurement immediately.
5. Recognize that other callers can affect `getCpuLoad()`'s observation window even if your application polls at a fixed cadence.
6. Use timestamps, monotonic clocks, and sample statuses to emit reliable metrics.
7. Compute CPU utilization from `getProcessCpuTime()` deltas while rejecting invalid samples.
8. Distinguish JFR `jdk.CPULoad#period` from OS MXBean recent CPU usage and `RecordingStream.onEvent` callbacks.
9. Write and run three Java 17+ programs covering live polling, deterministic sample classification, and JFR periodic streaming.
10. Design dashboards that never turn unavailable into zero, never show stale samples as fresh, and track metric coverage.
11. Understand the impact of containers/OS/runtime images and apply testing and troubleshooting checklists.

**Principle:** How often your program **calls** an API is not necessarily the period over which the API **measures** data. And **missing is not zero**.

## 2. Distinguishing Metric Sources and Types

Java provides several diagnostic sources:

| Source | API | Value | Time Semantics |
| --- | --- | --- | --- |
| Standard OS MXBean | `java.lang.management.OperatingSystemMXBean` | `getSystemLoadAverage()`, `getAvailableProcessors()` | 1-minute load average, available CPUs seen by JVM |
| Extended OS MXBean | `com.sun.management.OperatingSystemMXBean` | `getCpuLoad()`, `getProcessCpuLoad()` | Recent CPU load over an implementation-defined interval |
| Extended OS MXBean | `getProcessCpuTime()` | Cumulative CPU time counter, nanoseconds | Requires two valid reads to compute a rate |
| JFR | `jdk.CPULoad` and `RecordingStream` | Periodic CPU metric events | Events emitted periodically, received by consumer after flush/dispatch |
| ThreadMXBean | `java.lang.management.ThreadMXBean` | CPU time per platform thread | Counter may be unavailable/disabled |
| Runtime/MemoryMXBean | `Runtime` and memory beans | Heap/processor state | Snapshot, not synonymous with recent CPU load |

### 2.1. Two Interfaces Sharing the Same Name

`ManagementFactory.getOperatingSystemMXBean()` returns the standard interface `java.lang.management.OperatingSystemMXBean` (module `java.management`). On JDKs with the management extension, the object also implements `com.sun.management.OperatingSystemMXBean` (module `jdk.management`).

```java
java.lang.management.OperatingSystemMXBean base =
        java.lang.management.ManagementFactory
                .getOperatingSystemMXBean();

if (base instanceof com.sun.management.OperatingSystemMXBean os) {
    double cpu = os.getCpuLoad();
    // Handle according to value range and availability status.
}
```

This is an illustrative snippet inside a method, not a runnable standalone program. Checking `instanceof` avoids assuming every JVM/remote implementation provides the extension.

### 2.2. API Names Still Applicable in Current Java

Per Java SE 25 Javadoc, the following methods date from **Java 14** and remain supported:

- `getCpuLoad()`: recent CPU usage of the operating environment.
- `getTotalMemorySize()` and `getFreeMemorySize()`: corresponding memory metrics.

Historical names `getSystemCpuLoad()`, `getTotalPhysicalMemorySize()`, and `getFreePhysicalMemorySize()` have been **deprecated since Java 14**; in new code use the replacement methods listed above. `getProcessCpuLoad()` and `getProcessCpuTime()` also remain documented APIs without needing old names.

This lesson focuses on intervals and unavailable metrics, never treating the presence of a getter as proof the OS always has data for that getter.

## 3. Four Timelines That Cannot Be Merged into One

Suppose a monitor plans to read CPU every second:

```text
App poll:     t0         t1         t2         t3
              |----------|----------|----------|
              scheduled ~1s, may be delayed by scheduler

MXBean:       [recent observation windows]
              depends on implementation and prior callers

JFR producer:    E0          E1         E2
                 |  period configured in JFR

JFR consumer:        C0             C1      C2
                      |  plus buffering/flush/dispatch
```

1. **Polling interval:** The span between application calls to a method; configured via `Thread.sleep()`, `ScheduledExecutorService`, or a framework.
2. **Observation interval:** The window `getCpuLoad()` and `getProcessCpuLoad()` use to compute recent usage. Javadoc states explicitly it is **implementation-specific** and often relates to the duration since the previous call.
3. **Event period:** Setting `jdk.CPULoad#period` in JFR, or `withPeriod(Duration)`, controlling the cadence at which periodic events are emitted.
4. **Callback/arrival latency:** Time from event creation until the consumer receives it; affected by flushing, batching, thread scheduling, and callback work.

**There is no contract saying:** `Thread.sleep(1000)` → method called exactly 1000 ms apart → MXBean measures exactly 1000 ms → JFR callback fires strictly every 1000 ms. These are four distinct concepts.

### 3.1. Actual Call Spacing Must Be Measured

`Thread.sleep(1000)` only requests the thread sleep for roughly one second minimum; it can wake late due to scheduling, GC, or CPU throttling. To measure the gap between two samples, use `System.nanoTime()`:

```java
long t0 = System.nanoTime();
// Read first sample.

Thread.sleep(1000);

long t1 = System.nanoTime();
// Read second sample.

double actualSeconds = (t1 - t0) / 1_000_000_000.0;
```

This is an illustrative snippet inside a method declaring `throws InterruptedException`. `actualSeconds` reflects the interval observed by the caller; it **does not** prove the MXBean measured that exact span. `System.nanoTime()` is for measuring elapsed duration, not Unix timestamps. To attach wall-clock timestamps for dashboards, also record `Instant.now()`.

## 4. `getCpuLoad()` — Environment CPU Usage

Java SE 25 Javadoc for `com.sun.management.OperatingSystemMXBean.getCpuLoad()` specifies:

- Returns a `double` in **`[0.0,1.0]`** when valid data is available.
- `0.0` means CPUs were idle during the recent period.
- `1.0` means CPUs were busy the entire recent period.
- Intermediate values represent relative utilization.
- **Negative value** means CPU usage is **unavailable**.
- Observation interval is **implementation-defined**.
- On the **first invocation**, the recent observation period is **undefined**.
- Other callers can affect the observation interval and return value.

| Raw Value | Interpretation |
| ---: | --- |
| `0.0` | Valid: 0% CPU usage |
| `0.125` | Valid: 12.5% |
| `0.75` | Valid: 75% |
| `1.0` | Valid: 100% |
| `-1.0` | **UNAVAILABLE**, not -100% |
| `-0.01` | **UNAVAILABLE** because Javadoc specifies negative, not solely `-1.0` |
| `NaN` or `Infinity` | Outside the documented API range; classify as **INVALID** |
| `1.1` | Exceeds `[0,1]`; classify as **INVALID** |

**Do not convert `-1.0` to `0.0`.** If you do, the dashboard reports zero CPU usage even though the collector actually failed to obtain a measurement.

### 4.1. No Value Guarantee on the First Call

"First observation period is undefined" does not mean the first call *always* returns -1. Some JVMs return a negative number on the first call; others may return a valid ratio. The right logic is to inspect the **actual value returned on each call** rather than branching on invocation count.

Likewise, "data is guaranteed after the second call" is not promised. If the OS does not support the metric, some or all samples may remain unavailable.

### 4.2. Other Callers Can Alter the Window

Example:

```text
Collector A: t=0.0s              t=1.0s
Collector B:         t=0.4s               t=1.4s
```

If the implementation uses the most recent invocation to define its window, A is not guaranteed to measure a full 1.0 second since **A's own** prior call. The Java API Note warns that other observers can impact the observation interval.

A sound operational design uses a **single shared sampler** and distributes timestamped/status-tagged values to consumers. Do not let multiple dashboards, libraries, and autoscalers poll the same MXBean on short conflicting schedules if that perturbs measurements.

## 5. `getProcessCpuLoad()` — Recent Usage of the JVM Process

`getProcessCpuLoad()` has a similar output domain:

- Valid ratio: `[0.0,1.0]`.
- Negative: unavailable.
- First observation period undefined.
- Recent observation interval implementation-specific.
- Can be affected by other callers.

It differs from `getCpuLoad()` in **scope**: the metric covers only the CPU usage **of the JVM process**, including application threads **and** internal JVM threads such as GC/JIT. It is not a CPU metric for a single Java thread.

Suppose:

```text
overallCpuLoad = 0.80   -> 80%
processCpuLoad = 0.15   -> 15%
```

You may suspect significant CPU load comes from other processes, but do not conclude "exactly 65% belongs to a specific process". Scopes, observation times, and container/VM accounting may differ.

**Rounding note:** Raw process CPU `0.002` is 0.2%; truncating via `(int)(cpu*100)` prints 0 even though the true value is non-zero. Store raw doubles in telemetry and round only at the display layer.

## 6. `getSystemLoadAverage()` — One Minute, but Not CPU %

`java.lang.management.OperatingSystemMXBean.getSystemLoadAverage()` returns the **1-minute system load average**, related to the number of runnable entities running or waiting for a processor. The OS may apply its own smoothing and formulas.

- Non-negative → valid measurement.
- Negative → unavailable.
- Values **greater than 1** can be completely valid.
- Calling the method every 100 ms does not turn it into a "100 ms load average".

```java
var bean = java.lang.management.ManagementFactory
        .getOperatingSystemMXBean();
double avg = bean.getSystemLoadAverage();
System.out.println(avg < 0 ? "UNAVAILABLE" : avg);
```

This is a snippet inside a method; stdout depends on the OS.

A load average of `4.0` **is not 400% CPU**. Even if you divide load average by `availableProcessors()` to produce a relative indicator, that still is not `getCpuLoad()` under the Java API. In containers, available processor counts and load-average scopes can diverge.

## 7. `getProcessCpuTime()` — CPU Time Counter, Not CPU Load

`com.sun.management.OperatingSystemMXBean.getProcessCpuTime()` returns cumulative CPU time of the JVM process in **nanoseconds** (ns units, though accuracy is not necessarily down to single nanoseconds).

- Return value **`-1`** is the sentinel for **operation not supported**.
- This counter is not a CPU percentage; it can grow by more than one CPU-second per wall-second when multiple threads run in parallel.
- Deriving utilization requires at least two valid samples from the **same process** and a valid elapsed wall-time interval.

Mathematical example:

```text
wall:    0s       -> 1s          deltaWall = 1s
CPU:    10s       -> 12s         deltaCPU  = 2s

coreEquivalents = deltaCPU / deltaWall = 2 cores
normalizedCpu   = deltaCPU / (deltaWall * availableCPUs)
```

With 4 CPUs: normalized CPU = `2/(1*4)=50%`. With 2 CPUs: normalized CPU = `2/(1*2)=100%`. This is a **collector-defined** normalization, not a figure every JDK version's `getProcessCpuLoad()` is required to match.

### 7.1. When Must You Not Compute a Delta?

Do not compute a delta if:

1. Either CPU counter is `-1`.
2. The later counter is smaller than the earlier counter due to reset, restart, or mismatched sources.
3. `deltaWall <= 0`.
4. The CPU count denominator is 0 or cannot be determined for the same scope.
5. Measurement spans a major CPU quota/affinity change while assuming constant CPU count.
6. Polling is too fast for the counter's actual update resolution.

Under those conditions, emit **UNAVAILABLE/INVALID** with a reason rather than substituting 0.

## 8. Sentinels Must Be Read Per API — There Is No Universal `-1` Rule

| API | Documented Unavailable Rule | Notes |
| --- | --- | --- |
| `getCpuLoad()` | **Any negative value** | `0.0` is valid idle |
| `getProcessCpuLoad()` | **Any negative value** | Not the CPU of one Java thread |
| `getSystemLoadAverage()` | **Any negative value** | Load average can be > 1 |
| `getProcessCpuTime()` | Exactly **`-1`** | CPU time counter in ns |
| `getCommittedVirtualMemorySize()` | Exactly **`-1`** when unsupported | Byte count, not CPU load |
| `ThreadMXBean.getThreadCpuTime(id)` | **`-1`** when thread is not alive/doesn't exist, measurement disabled, or virtual thread per current JDK | Must verify support and enabled status |
| `getFreeMemorySize()` / `getTotalMemorySize()` | Per corresponding memory method contract | Do not generalize CPU negative rules to every memory getter |
| JFR `jdk.CPULoad` | May have **no event in the observation interval** | Absent event differs from an event with value 0 |

**Three distinct statuses:**

- **OK:** API returned a value in valid range (including 0).
- **UNAVAILABLE:** API returned a documented sentinel indicating missing data.
- **INVALID:** API returned an out-of-range value, such as `NaN` or CPU load > 1.

At the collector layer, you can also track **STALE** (had an older valid sample, but no fresh sample arrived on time) and **NOT_SAMPLED** (collector not started, task failed, or source disabled).

## 9. Java 17+ Example 1: Polling MXBean Three Times with Live Data

Complete program, compiled with `javac --release 17` and tested. Save file **`CpuSamplingDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import java.util.Locale;

public class CpuSamplingDemo {
    static String load(double value) {
        if (!Double.isFinite(value) || value < 0.0) {
            return "UNAVAILABLE";
        }
        if (value > 1.0) {
            return "OUT_OF_RANGE";
        }
        return String.format(Locale.ROOT, "%.1f%%", value * 100.0);
    }

    public static void main(String[] args) throws InterruptedException {
        var base = ManagementFactory.getOperatingSystemMXBean();

        if (!(base instanceof com.sun.management.OperatingSystemMXBean os)) {
            System.out.println("extended-mxbean=UNAVAILABLE");
            return;
        }

        for (int i = 1; i <= 3; i++) {
            double env = os.getCpuLoad();
            double proc = os.getProcessCpuLoad();
            double avg = base.getSystemLoadAverage();
            long cpuTime = os.getProcessCpuTime();

            System.out.println("sample=" + i
                    + " env=" + load(env)
                    + " process=" + load(proc)
                    + " load-average=" +
                    (Double.isFinite(avg) && avg >= 0.0
                            ? "AVAILABLE" : "UNAVAILABLE")
                    + " process-cpu-time=" +
                    (cpuTime >= 0 ? "AVAILABLE" : "UNAVAILABLE"));

            if (i < 3) Thread.sleep(1000);
        }
    }
}
```

Compile/run with JDK 17+ containing `jdk.management`:

```bash
javac --release 17 CpuSamplingDemo.java
java CpuSamplingDemo
```

**Actual stdout from a test run** (not a fixed result):

```text
sample=1 env=UNAVAILABLE process=3.5% load-average=UNAVAILABLE process-cpu-time=AVAILABLE
sample=2 env=50.8% process=0.3% load-average=UNAVAILABLE process-cpu-time=AVAILABLE
sample=3 env=46.9% process=0.2% load-average=UNAVAILABLE process-cpu-time=AVAILABLE
```

**Code explanation:**

1. `ManagementFactory` retrieves the standard bean, and `instanceof` ensures the extension exists before use.
2. `getCpuLoad()` and `getProcessCpuLoad()` read two distinct scopes.
3. `load` displays negative/non-finite as UNAVAILABLE and > 1 as OUT_OF_RANGE; in real systems classify non-finite as INVALID per Section 8.
4. `getSystemLoadAverage()` checks only non-negativity; do not multiply by 100 like a CPU fraction.
5. `getProcessCpuTime()` uses `>= 0` to decide whether the counter has data, without treating it as a percentage.
6. `Thread.sleep(1000)` sets roughly a one-second call cadence without constraining the MXBean's observation interval.
7. The program terminates cleanly after three samples without leaving a background scheduler running.

**Cannot hardcode stdout:** Every OS/JDK/container and CPU load differs; even the first sample may be valid or unavailable. What QA can verify is that the code compiles, classifies value ranges properly, and never prints negative CPU as a percentage.

## 10. Java 17+ Example 2: Synthetic Inputs with Exact Output

This program unit-tests the "0 differs from missing" logic and counter-delta formulas **independently of the OS**.

Save file **`MetricSemanticsDemo.java`**:

```java
import java.util.Locale;

public class MetricSemanticsDemo {
    static String format(double v) {
        if (!Double.isFinite(v)) return "INVALID";
        if (v < 0) return "UNAVAILABLE";
        if (v > 1) return "INVALID";
        return String.format(Locale.ROOT, "%.1f%%", v * 100.0);
    }

    static String normalized(long cpuDeltaNs,
                             long wallDeltaNs, int cpus) {
        if (cpuDeltaNs < 0 || wallDeltaNs <= 0 || cpus <= 0) {
            return "UNAVAILABLE";
        }
        return format((double) cpuDeltaNs /
                      ((double) wallDeltaNs * cpus));
    }

    public static void main(String[] args) {
        System.out.println("negative=" + format(-1));
        System.out.println("idle=" + format(0));
        System.out.println("half=" + format(0.5));
        System.out.println("nan=" + format(Double.NaN));

        System.out.println("two-on-four=" +
                normalized(2_000_000_000L, 1_000_000_000L, 4));
        System.out.println("two-on-two=" +
                normalized(2_000_000_000L, 1_000_000_000L, 2));
        System.out.println("invalid-delta=" +
                normalized(-1L, 1_000_000_000L, 2));
    }
}
```

```bash
javac --release 17 MetricSemanticsDemo.java
java MetricSemanticsDemo
```

**Exact stdout** (verified on current JDK targeting Java 17):

```text
negative=UNAVAILABLE
idle=0.0%
half=50.0%
nan=INVALID
two-on-four=50.0%
two-on-two=100.0%
invalid-delta=UNAVAILABLE
```

**Interpretation:**

- Negative = no data available.
- 0 = valid measurement, 0%.
- `NaN` is not defined as a missing sentinel by the CPU load contract → INVALID.
- A delta of 2 CPU seconds in 1 wall second = 2 core-equivalents; divided by four CPUs is 50%, divided by two is 100%.
- Do not compute a delta when a CPU time value is a sentinel.

**This synthetic sample only validates the formulas**; it does not verify live container measurements or assume CPU count cannot change. Production code must obtain two valid CPU time values, measure wall elapsed time with `System.nanoTime()`, and avoid mixing samples before/after restarts.

## 11. JFR Periodic Event: Separate `period`, Not MXBean Polling

JFR records JVM events. For `jdk.CPULoad`, which supports periodic settings, you can configure:

```java
stream.enable("jdk.CPULoad")
      .withPeriod(java.time.Duration.ofSeconds(1));
```

This is a snippet inside a method with a `RecordingStream` variable `stream`, not a standalone program.

Java SE 25 `jdk.jfr` documentation illustrates setting **`jdk.CPULoad#period`** to **`"1 s"`**. The `period` setting governs the producer's **periodic event-emission cadence**; it does not promise that the `onEvent` callback runs exactly once every second.

```text
JFR timer/periodic producer
       |
       +-- collects event
       |
       v
JFR buffer / flush / batch
       |
       v
EventStream consumer dispatch
       |
       v
onEvent(event)
```

**Separate these cases:**

- Event disabled → no data recorded.
- Recording just started and ran too briefly → matching events may not exist yet.
- Event recorded but not yet flushed → callback may not have seen it yet.
- Slow consumer or early close → fewer observed callbacks.
- OS lacks support for a metric source → do not assume valid events are guaranteed.

No event **does not** mean 0% CPU. And a periodic JFR event **does not** share the exact semantics of calling `getCpuLoad()` via MXBean.

### 11.1. `onFlush` Does Not Force a Flush Every Second

Registering `stream.onFlush(action)` invokes that callback according to the stream's flushing mechanism when data has been flushed; it **does not** schedule a flush for each CPU sample or guarantee `period=1s` delivers 1-second batches.

JFR event arrival latency includes buffering, dispatch, and callback scheduling. An event's `getEndTime()` precedes the callback timestamp; when analyzing event timelines, prefer `RecordedEvent` timestamps and track arrival time separately if needed.

## 12. Java 17+ Example 3: Observing JFR `jdk.CPULoad`

Save file **`JfrCpuPeriodDemo.java`**:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.jfr.consumer.RecordingStream;

public class JfrCpuPeriodDemo {
    public static void main(String[] args) throws Exception {
        AtomicInteger seen = new AtomicInteger();

        try (var stream = new RecordingStream()) {
            stream.enable("jdk.CPULoad")
                  .withPeriod(Duration.ofSeconds(1));

            stream.onEvent("jdk.CPULoad", event -> {
                seen.incrementAndGet();

                double jvmUser = event.getDouble("jvmUser");
                double jvmSystem = event.getDouble("jvmSystem");
                double machine = event.getDouble("machineTotal");

                System.out.println("cpu-event jvmUser=" + jvmUser
                        + " jvmSystem=" + jvmSystem
                        + " machineTotal=" + machine);
            });

            stream.onError(Throwable::printStackTrace);
            stream.startAsync();

            Thread.sleep(3500);
            System.out.println("observed-so-far=" + seen.get());
        }
    }
}
```

Compile/run on JDK 17+ with `jdk.jfr`:

```bash
javac --release 17 JfrCpuPeriodDemo.java
java JfrCpuPeriodDemo
```

**Example real stdout** (not fixed output):

```text
cpu-event jvmUser=0.0 jvmSystem=0.03625074028968811 machineTotal=0.4518463909626007
cpu-event jvmUser=0.0021144445054233074 jvmSystem=0.003700277768075466 machineTotal=0.47212493419647217
observed-so-far=2
```

**Explanation:** `seen` counts callbacks received by the time `main` reads `seen.get()`; it need not equal total events produced/recorded over the entire recording lifetime. `startAsync()` runs the consumer on a separate thread; `AtomicInteger` shares the count safely. `Thread.sleep(3500)` does not promise an exact callback count. `try-with-resources` stops the stream on block exit.

The three fields `jvmUser`, `jvmSystem`, and `machineTotal` belong to the `jdk.CPULoad` event. **Do not apply the MXBean `getCpuLoad()` sentinel contract blindly to all JFR fields**: events have their own schemas, and an absent event is not numeric zero. Inspect event field metadata on your target JDK when building long-lived collectors.

## 13. Scheduling Polling Properly

Simple `Thread.sleep()` fits short demos. In long-running services, use `ScheduledExecutorService`:

```java
// Snippet placed inside a service with clear lifecycle management:
java.util.concurrent.ScheduledExecutorService scheduler =
        java.util.concurrent.Executors.newSingleThreadScheduledExecutor();

var task = scheduler.scheduleAtFixedRate(() -> {
    // Read MXBean, check for negative/invalid,
    // record actual timestamp and publish sample.
}, 0, 1, java.util.concurrent.TimeUnit.SECONDS);

// On service shutdown:
task.cancel(false);
scheduler.shutdown();
```

**This is only an illustrative snippet**, not a complete Java program. In real code, catch exceptions inside the task so a single error does not halt periodic scheduling, keep task work bounded, and shut down the scheduler cleanly.

### 13.1. Fixed Rate vs. Fixed Delay

- `scheduleAtFixedRate` attempts to adhere to a fixed cadence. If a task runs slowly, subsequent runs may start late or back-to-back to catch up.
- `scheduleWithFixedDelay` waits a fixed delay after the previous task **finishes** before starting the next; start-to-start spacing is typically longer than the delay.
- Neither changes the internal observation interval of `getCpuLoad()`; they change only the call cadence.

Increasing polling from 1 second to 1 ms **does not guarantee better sample accuracy**; it may simply read faster than underlying counter granularity, adding noise and overhead.

### 13.2. Metadata to Store with Every Sample

A collector should record:

- **`Instant.now()`** at capture time to represent wall-clock calendar time.
- **`System.nanoTime()`** when internal elapsed durations within the same JVM are needed.
- Raw value and normalized **status**.
- Metric source and unit (`ratio`, `ns`, `bytes`, `load-average`).
- Target poll period, and actual sample spacing if important.

Never use `System.nanoTime()` as a Unix epoch timestamp or compare it directly across different JVMs.

## 14. Status Model: OK, UNAVAILABLE, INVALID, STALE

A telemetry system can model samples as:

```text
MetricSample:
  name: "jvm.process.cpu.load"
  capturedAt: "2026-11-07T10:00:05Z"
  unit: "ratio"
  status: "OK"
  value: 0.42

When unavailable:
  status: "UNAVAILABLE"
  value: null
  reason: "negative CPU-load sentinel"
```

This is an **illustrative data model**, not a standard Java class or mandatory JSON format.

Statuses:

| Status | Meaning |
| --- | --- |
| **OK** | Value within valid range; **`0.0` is still valid** |
| **UNAVAILABLE** | API reported no data, e.g., negative CPU load |
| **INVALID** | API returned non-finite/out-of-range, or delta calculation was invalid |
| **STALE** | Had a prior valid sample, but no fresh sample arrived within deadline |
| **NOT_SAMPLED** | Collector has not run, task failed, or source is disabled |
| **UNSUPPORTED** | Operation explicitly unsupported by platform, e.g., CPU time counter = -1 |

Do not stamp "now" onto a sample from 30 seconds ago and display it as a current reading. Stale states must surface a warning and the timestamp of the last successful sample.

### 14.1. The Mistake of Replacing Unavailable with Zero

```java
double cpu = os.getCpuLoad();
if (cpu < 0) {
    cpu = 0.0; // WRONG: fabricates an idle CPU measurement.
}
```

Better:

```java
double cpu = os.getCpuLoad();
if (!Double.isFinite(cpu) || cpu < 0 || cpu > 1) {
    // Do not publish 0.0; publish status and reason.
} else {
    // 0.0 and any value in [0,1] are valid.
}
```

Both snippets assume `os` is an extended OS MXBean inside a method. Negative CPU measurements get status **UNAVAILABLE**; non-finite or out-of-range values are kept distinct as **INVALID** rather than all being collapsed to zero.

### 14.2. One Missing Sample Can Skew an Average

Suppose three samples:

```text
t0: 20%   OK
t1: -1    UNAVAILABLE
t2: 40%   OK
```

Averaging `(20+0+40)/3=20%` after turning -1 into 0 is **wrong**. You can compute an average of `(20+40)/2=30%` over the **two OK samples**, while reporting **2/3 sample coverage**, without claiming it is the exact average of the entire unmeasured period if time weights are also unknown.

In time series, leave a gap/unavailable marker instead of drawing a line across missing intervals. If the UI interpolates for display, label it "estimated" rather than pretending it was measured.

## 15. Containers, VMs, and OS Scopes Can Change Reported Numbers

The OS MXBean reports information about the **operating environment**. That environment may be a physical OS, a VM, or a container:

- **CPU quota:** caps total CPU time a container may consume.
- **CPU cpuset/affinity:** restricts which logical CPUs the process can run on.
- **JVM available processors:** processor count used by the JVM for many heuristics; may differ from physical cores.
- **Other host processes:** can contribute CPU load outside the JVM process.
- **OS/platform support:** certain getters may lack data and return contract sentinels.

Therefore, when comparing `getCpuLoad()` with `top` on the host, ask **do both sources share the same scope?** and **do they share the same observation interval?** A difference is not automatically a bug.

On Linux cgroup v2, diagnostic commands include:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
```

Paths depend on mount layout, cgroup version, and permissions; they need not exist in every container. On HotSpot, inspect how the JVM perceives system limits using:

```bash
java -XshowSettings:system -version
java -Xlog:os+container=debug -version
```

These are **diagnostic commands**, not fixed-format stdout. Never force host and container measurements to match if their scopes differ.

### 15.1. Investigating Initial Unavailability

Do not trigger an alarm simply because the first `getCpuLoad()` call returns negative. Javadoc notes the initial period is undefined. Retry on a suitable cadence, retain the status, and observe across consecutive polls—while **never promising the second call is guaranteed available**.

If it remains persistently unavailable, check the bean implementation, JDK version, OS support, cgroup visibility, and external collectors polling the same source.

## 16. Testing Checklist

### Unit Tests for Raw Value Classification

```text
getCpuLoad = -1.0        => UNAVAILABLE
getCpuLoad = -0.001      => UNAVAILABLE
getCpuLoad = 0.0         => OK, 0%
getCpuLoad = 0.25        => OK, 25%
getCpuLoad = 1.0         => OK, 100%
getCpuLoad = 1.01        => INVALID
getCpuLoad = NaN         => INVALID
loadAverage = 4.0        => OK, not 400% CPU
processCpuTime = -1      => UNSUPPORTED
```

### Integration Tests on the Target Environment

1. Compile with `javac --release 17` and run `CpuSamplingDemo` on the target OS/JDK.
2. **Never assert a fixed CPU percentage**; assert only valid range/unavailable status.
3. Allow the first sample to be unavailable; do not hardcode that the second is always OK.
4. Measure actual spacing between polls with `System.nanoTime()`.
5. Verify the `jdk.management` module when running a custom runtime image.
6. With JFR, enable `jdk.CPULoad` and run long enough with a finite deadline; do not assert N callbacks in N seconds.
7. Attach `onError` to check stream errors; distinguish missing events from events reporting 0 CPU.
8. Test stopping/restarting the collector to verify STALE and NOT_SAMPLED.
9. Test synthetic negatives, NaN, 0, and boundary 1.0; ensure NaN cannot corrupt averages.
10. When cgroups apply, record CPU quota/cpuset and OS scope to explain differences.
11. When computing counter deltas, test resets, negatives, zero wall elapsed, and changing processor counts.
12. Track missing-sample ratio, collector error count, and sample age on dashboards.

## 17. Common Pitfalls

| Misconception | Correct Behavior |
| --- | --- |
| "Polling every 1s means the JVM measures exactly 1s." | Observation period is implementation-defined and can be affected by other callers. |
| "First call is always -1, second call is always OK." | First period is undefined; inspect each raw result independently. |
| "0.0 CPU means no data." | 0.0 is a valid sample meaning CPU idle. |
| "Only -1.0 means unavailable." | CPU load Javadoc specifies **any negative value**. |
| "`getSystemLoadAverage=2` is 200% CPU." | Load average is not a CPU fraction. |
| "`getProcessCpuTime` is directly a CPU percentage." | It is an ns counter; compute deltas. |
| "`NaN` is the sentinel for `getCpuLoad`." | Not specified by Javadoc; treat as invalid. |
| "Every memory method uses -1 as a sentinel." | Check each method's contract rather than generalizing. |
| "`withPeriod(1s)` makes the JFR callback run strictly every second." | Event producer period and callback timing differ. |
| "No JFR event means CPU = 0." | Event may be disabled, unflushed, stream closed, or collector not yet started. |
| "Replacing missing with zero only affects display." | Corrupts averages, alerts, and autoscaling. |
| "`getAvailableProcessors` is physical core count." | It is processors visible to the JVM, which containers can restrict. |
| "Polling at 1ms improves accuracy." | May exceed counter granularity, adding noise and overhead. |
| "An old value is fine as the current value." | Must mark stale and expose last successful timestamp. |
| "One JVM thread represents the whole process CPU load." | Process metrics include app threads, GC, JIT, and JVM internal threads. |

## 18. Exercises and Answers

### Exercise 1 — Negative and Zero

`getCpuLoad()` returns `-1`, `0`, and `0.5` in sequence. Convert each to a status.

**Answer:** UNAVAILABLE, OK/0%, OK/50%. Never map -1 to 0.

### Exercise 2 — Poll Schedule and Measurement Window

Calling `Thread.sleep(1000)` then `getCpuLoad()` — does it measure exactly the last 1 second of CPU?

**Answer:** No guarantee. The observation interval is implementation-specific, and scheduling plus other callers can affect it.

### Exercise 3 — First Call

The first `getProcessCpuLoad()` is negative. Is that definitely a Java bug?

**Answer:** No. The first recent observation period is undefined; returning unavailable can be valid.

### Exercise 4 — Load Average

Is `getSystemLoadAverage()=3.5` in the valid range?

**Answer:** Yes, if the OS supports load average. It is not a `[0,1]` ratio and does not mean 350% CPU.

### Exercise 5 — CPU Time Delta

In 1 second of wall time, CPU time increases by 2 seconds; budget is 4 CPUs. What is the ratio?

**Answer:** `2/(1*4)=0.5` → 50% of four CPUs, under the defined normalization formula.

### Exercise 6 — Unsupported Counter

CPU time returns `-1`. Can you take a delta with the next sample's counter?

**Answer:** No. `-1` is the unsupported sentinel; the sample pair is invalid.

### Exercise 7 — Two Collectors

A polls `getCpuLoad()` every 1s, B polls every 200ms. Is A guaranteed an exact 1s window?

**Answer:** No. Javadoc warns that other callers can affect the observation interval.

### Exercise 8 — JFR

`jdk.CPULoad` is enabled with period 1s, and a 3s program receives one callback. Was CPU 0 during the other seconds?

**Answer:** No. Callbacks go through JFR batching/flushing; not receiving an event is not a numeric zero sample.

### Exercise 9 — `NaN`

A CPU metric returns `Double.NaN`. Should you record 0% or standard unavailable per Javadoc?

**Answer:** Neither. This is INVALID relative to the Javadoc domain and requires investigation.

### Exercise 10 — Stale Data

The collector has failed for 30s, yet the dashboard still shows "Current CPU 30%" from an old sample.

**Answer:** Wrong. You must display the last sample timestamp and STALE status.

### Exercise 11 — Average and Coverage

Samples are 20%, missing, 40%. What average can be reported?

**Answer:** An average of 30% **across the two valid samples** if equally weighted, accompanied by 2/3 coverage; do not claim it covers the entire period completely.

### Exercise 12 — Source Scope

`getCpuLoad` returns 80%, `getProcessCpuLoad` returns 20%. Can you be sure 60% belongs to one other process?

**Answer:** No. Compare scopes and windows; multiple other processes or measurement differences may be involved.

### Exercise 13 — Java 14 API

In Java 17+ code, should you call `getCpuLoad()` or `getSystemCpuLoad()`?

**Answer:** Use `getCpuLoad()` because `getSystemCpuLoad()` has been deprecated since 14.

### Exercise 14 — Out-of-Range Ratio

If `getCpuLoad()` returns `1.2`, should you clamp it down to 100%?

**Answer:** Do not hide errors. Values outside `[0,1]` should be marked INVALID and the provider/OS scope investigated.

## 19. Implementation Checklist

1. Choose the **right source and scope**: OS environment, JVM process, platform thread, JFR event.
2. Record **units** explicitly: CPU ratio, load average, CPU time ns, or memory bytes.
3. Define **poll interval** separately; do not equate it with the internal window.
4. For JFR, configure **event period** and evaluate delivery latency separately.
5. Handle sentinels **per API**; there is no universal -1 rule for all metrics.
6. Separate **OK/UNAVAILABLE/INVALID/STALE/NOT_SAMPLED** from values.
7. Never emit zero when data is missing.
8. Monitor **sample coverage**, last success, and scheduler jitter.
9. Use `System.nanoTime()` for elapsed time and `Instant.now()` for timestamps.
10. Avoid multiple callers polling the same source at high frequency.
11. Compute CPU rate from counters only when both samples are valid and the denominator is defined.
12. Never clamp out-of-range values without investigating.
13. Verify modules and OS capabilities in custom runtimes/containers.
14. Write integration tests that do not hardcode CPU percentages or JFR event counts.
15. Tune cadence to monitoring needs instead of blindly maximizing frequency.
16. Label clearly whenever dashboards interpolate or retain old values.

## 20. Current Official Documentation

1. [Java SE 25 — `com.sun.management.OperatingSystemMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): `getCpuLoad` Since 14, implementation-specific observation period, first invocation undefined, negative unavailable; `getProcessCpuLoad` and `getProcessCpuTime`; current memory methods.
2. [Java SE 17 — `com.sun.management.OperatingSystemMXBean`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): API cross-reference when compiling with `--release 17`.
3. [Java SE 25 — `java.lang.management.OperatingSystemMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html): `getSystemLoadAverage()` and `getAvailableProcessors()`.
4. [Java SE 25 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): cases where `getThreadCpuTime` has no data.
5. [Java SE 25 — JFR package `jdk.jfr`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): configuring periodic event `jdk.CPULoad#period`.
6. [Java SE 25 — `EventSettings`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withPeriod(Duration)`.
7. [Java SE 25 — `RecordingStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): streaming periodic events via `onEvent`/`startAsync`.
8. [Java SE 25 — `EventStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): batch delivery, flush, and callback lifecycle.
9. [Java SE 25 — `ScheduledExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): fixed rate/fixed delay and scheduler caveats.
10. [Java SE 25 — `System.nanoTime`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic time measurement.
11. [Java SE 25 — `java` launcher options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XshowSettings:system` and `-Xlog:os+container`.
12. [dev.java — Configure JFR](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): JFR settings and event periods.

**Remember:** Java 14+'s `getCpuLoad()` provides recent CPU load over an **implementation-defined observation interval**, **not** the exact seconds between your polls. **Negative CPU load means unavailable**, while `0.0` is valid 0% CPU. `getProcessCpuLoad()` behaves similarly; `getSystemLoadAverage()` is a 1-minute load average (not CPU%), and `getProcessCpuTime()` is a nanosecond counter with `-1` for unsupported. JFR has its own `period`, and callbacks may arrive with latency. Sound observability always preserves **value + unit + timestamp + status**, never fabricating 0 for missing samples.