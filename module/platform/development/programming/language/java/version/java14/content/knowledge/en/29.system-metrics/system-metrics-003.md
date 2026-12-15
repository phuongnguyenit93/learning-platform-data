# `getCpuLoad()` for Java Operating Environments — Measuring, Interpreting, and Monitoring Modern CPU

> **Objective:** properly use `com.sun.management.OperatingSystemMXBean.getCpuLoad()` to observe **recent** CPU usage of the environment in which the JVM runs; convert the `0.0–1.0` ratio into a percentage, handle negative values when the metric is unavailable, and avoid confusing it with `getProcessCpuLoad()` or load average. This lesson focuses on operating services on servers, virtual machines, and containers, along with a complete Java 17+ program. `getCpuLoad()` is an API introduced in **Java 14** and **still supported in Java SE 17/21/25/26**; do not use `getSystemCpuLoad()`, deprecated since Java 14, as the primary choice.

## 1. Why Is `getCpuLoad` Needed in Operations?

When a Java application is running, CPU information helps operators answer questions such as: is the execution environment busy, does load rise alongside service latency, is high CPU caused by the **current JVM** or other actors, and should additional GC, CPU throttling, thread, or container resource metrics be collected.

For example, an HTTP service reports increased latency alongside a CPU spike. Looking only at numbers from the Java application makes it very easy to get confused:

- **The environment is busy:** this could come from the JVM, other processes, or overall CPU activity within the OS/container scope visible to the JVM.
- **Only the JVM is busy:** monitor this with `getProcessCpuLoad()`, not `getCpuLoad()`.
- **Growing queue/runnable entities:** this may show up in `getSystemLoadAverage()`, though that number **is not a CPU percentage**.
- **CPU quota throttling:** check metrics from the OS/cgroup/orchestrator; a CPU load ratio alone cannot prove throttling.

`getCpuLoad()` is suitable as an **observational signal** in a monitoring system, not a comprehensive measure of performance, capacity, or incident root cause.

## 2. Right Interface and Right Module: `com.sun.management.OperatingSystemMXBean`

Java has **two interfaces sharing the same name** that you need to distinguish:

| Interface | Module | Role |
|---|---|---|
| `java.lang.management.OperatingSystemMXBean` | `java.management` | Standard management interface with `getAvailableProcessors()`, `getSystemLoadAverage()`, OS name, architecture... |
| `com.sun.management.OperatingSystemMXBean` | `jdk.management` | JDK extended interface, inheriting the interface above and providing **`getCpuLoad()`**, `getProcessCpuLoad()`, `getProcessCpuTime()`, and other resource metrics |

**`getCpuLoad()` is not declared on the standard interface `java.lang.management.OperatingSystemMXBean`.** If your variable has the standard interface type, the compiler will not see that method until you access a bean implementing the extended interface.

Recommended access pattern for modern JDK/HotSpot:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.OperatingSystemMXBean;

var standardBean = ManagementFactory.getOperatingSystemMXBean();

if (standardBean instanceof OperatingSystemMXBean extended) {
    double ratio = extended.getCpuLoad();
    // ratio >= 0.0 && ratio <= 1.0: valid data per the API contract.
    // ratio < 0.0: data unavailable; must not be treated as 0%.
}
```

This is a **snippet** inside a method, not a complete Java program. Pattern matching syntax for `instanceof` has been stable since Java 16 and is completely valid in JDK 17+. Type checking lets the program provide a fallback branch when the JVM in use does not supply the corresponding extended bean.

An alternative when the JDK supports this platform MXBean:

```java
OperatingSystemMXBean extended =
    ManagementFactory.getPlatformMXBean(OperatingSystemMXBean.class);
```

You may need to check the result for null when the environment lacks a supported interface. If developing as a separate JPMS module, declare the appropriate dependencies in `module-info.java`, e.g., `requires jdk.management;` and `requires java.management;` when using both. This is a **public API provided by the JDK in the `jdk.management` module**, requiring no reflection hacks or `--add-opens` to access.

## 3. Exact Meaning of `getCpuLoad()`

Signature:

```java
double getCpuLoad()
```

Per Oracle JavaDoc, this method returns the **"recent CPU usage"** of the **operating environment** in which the JVM is running, with two kinds of outcomes:

| Return Value | Interpretation |
|---|---|
| `0.0` | During the corresponding observation window, all observed CPUs were idle |
| `0.25` | Recent CPU activity ratio of roughly **25%** as defined by the implementation |
| `0.80` | Roughly **80%** |
| `1.0` | Observed CPUs were completely busy during that period |
| **Negative value** | **No valid recent CPU metric available**; must be treated as unavailable |

`getCpuLoad` returns a **ratio**, not an "integer percentage" or "number of CPU cores used". If you want to display %, compute **`ratio * 100.0`** after confirming valid input. Do not multiply further by `getAvailableProcessors()` just to display **environment-wide CPU %**.

Example:

```text
getCpuLoad() = 0.32
=> recent CPU usage is approximately 32.0% of the environment observed by the JVM.
```

**The sampling window is implementation-specific:** it typically relates to the interval since the previous `getCpuLoad()` / `getSystemCpuLoad()` call. The very first call may have an undefined observation interval. More importantly, **other clients reading this same metric can affect the observation period** and results. Therefore:

- Do not treat the method as an instantaneous snapshot at a single nanosecond.
- Do not claim it always measures exactly one second or the exact duration of the `Thread.sleep` you chose.
- Do not compare two closely spaced consecutive reads and claim they represent a true CPU trend.
- Do not rely on a single spike to automatically scale resources or restart services.

Describe the metric as **recent CPU load ratio of the operating environment**, attaching timestamps and environment metadata when feeding it into monitoring.

### Handling Negative Numbers Instead of Guessing Errors

Oracle specifies that if no metric is available, the result is **negative**. Do not replace negative values with `0.0`, as that distorts the metric into "0% idle".

```java
static boolean validCpuRatio(double r) {
    return Double.isFinite(r) && r >= 0.0 && r <= 1.0;
}
```

This is a **standalone helper function** placed inside a Java class. The `Double.isFinite` and `<= 1.0` bounds act as an extra defensive layer against invalid data outside the normal contract (e.g., buggy implementations or instrumentation). If a measurement is invalid, **do not emit a fake 0% gauge**; instead mark it unavailable/skip the sample or emit a separate metric tracking collection health.

## 4. Do Not Confuse `getCpuLoad` with Other CPU Metrics

| Method | Value | What Question Does It Answer? |
|---|---|---|
| **`getCpuLoad()`** | Ratio `[0,1]` or negative if unavailable | How busy has the JVM's **operating environment** CPU been recently? |
| **`getProcessCpuLoad()`** | Ratio `[0,1]` or negative | How busy has the **JVM process** CPU been recently? |
| **`getProcessCpuTime()`** | Total CPU time in **nanoseconds** or `-1` | Cumulative CPU time consumed by the JVM; not a direct CPU ratio |
| **`getAvailableProcessors()`** | Number of processors the JVM considers available, `>= 1` | Processor capacity visible to the JVM, potentially affected by the environment |
| **`getSystemLoadAverage()`** | 1-minute system load average or negative if unavailable | Amount of runnable/running work and queue pressure, **not % CPU** |

Illustrative example of reading them together:

```java
double environment = extended.getCpuLoad();
double jvmProcess  = extended.getProcessCpuLoad();
long processCpuNs  = extended.getProcessCpuTime();
int cpuCount       = standardBean.getAvailableProcessors();
double loadAverage = standardBean.getSystemLoadAverage();
```

This is a **snippet** assuming `extended` and `standardBean` exist with their respective types. Do not treat these expressions as a promise that every JVM supports all metrics.

### 4.1. Environment Load vs. Process Load

Suppose `getCpuLoad() = 0.80`, while `getProcessCpuLoad() = 0.05`. This suggests the **CPU environment is much busier than the activity of this single JVM**, so you should investigate other processes, non-JVM workloads, or container CPU accounting. However, because the two methods have **implementation-dependent observation windows and normalization**, do not treat `0.80 - 0.05` as an exact "75% CPU used by other processes" without inspecting the system.

Conversely, if both remain high over time, the JVM may be contributing heavily to CPU busyness; investigate further with a profiler, thread metrics, GC logs, or OS monitoring to see which code or threads are generating load. Do not blame all busy CPU on the garbage collector solely from `getProcessCpuLoad()`.

### 4.2. Load Average Is Not a `0–1` Ratio

`getSystemLoadAverage()` is the average number of runnable entities running or queued over a defined interval, depending on the OS. Its value can be **greater than 1.0**, and you cannot simply multiply by 100 to call it "150% CPU". On some OSes (e.g., certain Windows environments), the API may return a **negative value** when unsupported.

When reading load average, interpret it relative to available processor count and OS specifics; **do not** place it in the same dashboard column as `getCpuLoad()` without explicit units.

### 4.3. Process CPU Time Is Not a Percentage

`getProcessCpuTime()` returns the total CPU time of the JVM in **nanoseconds**, which can grow faster than wall-clock time in a multi-threaded process running in parallel. To derive CPU utilization from the difference between two reads, you must account for elapsed wall-clock time and a CPU count/CPU quota denominator **matching the environment**. Simply dividing `cpuTimeDelta / wallTimeDelta` without normalization will not automatically match `getProcessCpuLoad()`.

**When you only need recent JVM CPU monitoring, prefer `getProcessCpuLoad()`**. Use `getProcessCpuTime()` to track cumulative CPU time or when you need explicit model calculations and checks.

## 5. Complete Java 17+ Program with Deterministic Output Testing

The program provides two modes:

- **Default:** tests only the ratio → percentage converter with fixed inputs to yield **deterministic stdout** on every machine.
- **`--live`:** retrieves the running JVM's bean, reads available processors, and takes **three samples of `getCpuLoad()` and `getProcessCpuLoad()`**, spaced 750 ms apart in the demo. Live values vary with machine load, OS/JDK, and concurrent observers.

Create file **`CpuLoadOperationsDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import java.util.Locale;
import com.sun.management.OperatingSystemMXBean;

public class CpuLoadOperationsDemo {
    static String formatRatio(double ratio) {
        if (!Double.isFinite(ratio) || ratio < 0.0 || ratio > 1.0) {
            return "unavailable";
        }
        return String.format(Locale.ROOT, "%.1f%%", ratio * 100.0);
    }

    static void testFormatter() {
        System.out.println("negative=" + formatRatio(-1.0));
        System.out.println("zero=" + formatRatio(0.0));
        System.out.println("quarter=" + formatRatio(0.25));
        System.out.println("full=" + formatRatio(1.0));
        System.out.println("nan=" + formatRatio(Double.NaN));
        System.out.println("aboveOne=" + formatRatio(1.1));
    }

    static void sampleEnvironment() throws InterruptedException {
        var standard = ManagementFactory.getOperatingSystemMXBean();
        if (!(standard instanceof OperatingSystemMXBean mx)) {
            System.out.println("extendedMxBean=unavailable");
            return;
        }

        int processors = standard.getAvailableProcessors();
        System.out.println("availableProcessors=" + processors);
        for (int i = 1; i <= 3; i++) {
            Thread.sleep(750);
            double environment = mx.getCpuLoad();
            double process = mx.getProcessCpuLoad();
            System.out.println("sample" + i + " environment=" +
                formatRatio(environment) + " process=" +
                formatRatio(process));
        }
    }

    public static void main(String[] args) throws InterruptedException {
        testFormatter();
        if (args.length == 1 && "--live".equals(args[0])) {
            sampleEnvironment();
        }
    }
}
```

Compiling/running with JDK 17+:

```bash
javac -encoding UTF-8 CpuLoadOperationsDemo.java

# Format test with deterministic stdout:
java CpuLoadOperationsDemo

# Observe live operating environment, metrics NOT fixed:
java CpuLoadOperationsDemo --live
```

**Exact stdout of `java CpuLoadOperationsDemo` verified on OpenJDK 24:**

```text
negative=unavailable
zero=0.0%
quarter=25.0%
full=100.0%
nan=unavailable
aboveOne=unavailable
```

Interpretation:

- `negative=unavailable`: `-1.0` indicates missing data; **must not** be output as `-100%` or `0%`.
- `zero=0.0%`: per contract, `0.0` corresponds to idle during the observation interval.
- `quarter=25.0%`: illustrates `0.25 * 100`.
- `full=100.0%`: maximum valid value `1.0`.
- `nan=unavailable` and `aboveOne=unavailable`: input validation rejects out-of-contract values, even though JavaDoc normally promises `[0,1]` or negative.

**Example of a real `--live` run on Windows/OpenJDK 24:**

```text
negative=unavailable
zero=0.0%
quarter=25.0%
full=100.0%
nan=unavailable
aboveOne=unavailable
availableProcessors=28
sample1 environment=100.0% process=3.1%
sample2 environment=32.8% process=0.3%
sample3 environment=34.8% process=0.3%
```

This is **observed output from the test machine**, not guaranteed stdout for learners. Different machines have different CPU counts and continuously changing ratios; you may also see `unavailable` if data is absent. In particular, the first sample `100.0%` in the example reflects only the initial result from the JVM/OS during that run; **do not** infer "the server is always 100% busy" when running the demo.

Do not treat `Thread.sleep(750)` as a "standard 750 ms sampling rule" of the API. Sleep simply spaces out calls enough to observe easily; the **internal window** is still managed by the implementation.

### Why Separate Deterministic Tests from Live Tests?

Testing the converter checks **application logic**: boundary handling, sentinels, and formatting. Testing `getCpuLoad()` live checks **environment observability**: values vary with scheduling, Windows/Linux, other processes' CPU usage, and current load.

A unit test should not assert `getCpuLoad() == 0.32` or `getProcessCpuLoad() == 0.05`. An integration test can only verify that the output is a valid ratio or an unavailable status, and that the monitoring system handles both branches properly.

## 6. Sampling Frequency and Collector Design for Production

### 6.1. Using a Scheduler for Periodic Sampling

Design pattern (snippet) using `ScheduledExecutorService`:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

ScheduledExecutorService poller =
    Executors.newSingleThreadScheduledExecutor();

poller.scheduleAtFixedRate(() -> {
    try {
        double ratio = extended.getCpuLoad();
        if (Double.isFinite(ratio) && ratio >= 0.0 && ratio <= 1.0) {
            metrics.recordGauge("app_operating_cpu_load_ratio", ratio);
        } else {
            metrics.incrementCounter("app_cpu_sample_unavailable");
        }
    } catch (RuntimeException ex) {
        logger.warn("CPU metric sampling error", ex);
    }
}, 0, 5, TimeUnit.SECONDS);

// Manage poller.shutdown() on application shutdown.
```

This is **annotated Java pseudocode**, **not a standalone program**: `metrics` and `logger` are undefined application observability interfaces. It only illustrates collection strategy, error handling, and scheduler cleanup. The **5-second** interval is an example, not a Javadoc requirement or fixed constant.

A real collector design should:

1. Use a controlled sampling component, avoiding multiple threads calling `getCpuLoad()` at conflicting cadences.
2. Pick an interval suited to volatility, observation overhead, and dashboards/alerts; do not poll extremely tightly just because the API is cheap.
3. Store a **timestamp** or emit through telemetry to track sample freshness.
4. If the metric is unavailable, mark it clearly or skip the sample and track collector health; do not default to `0.0`.
5. Design filtering/aggregation to prevent noisy alerts from transient spikes, such as checking consecutive samples and combining with latency/throughput.
6. When sampling timing matters, record actual elapsed intervals and account for scheduler delay, GC pauses, and clock scheduling.
7. Clean up the scheduler on shutdown to avoid thread/task leaks.

**Reminder:** another client calling `getCpuLoad()` or its deprecated alias `getSystemCpuLoad()` can affect the observation window. Do not treat sampling intervals of multiple monitoring agents as completely independent across all JDKs.

### 6.2. Clear Metric Names, Units, and Statuses

A dashboard should state clearly:

| Illustrative Metric Name | Storage Unit | Rule |
|---|---|---|
| `app_operating_cpu_load_ratio` | Ratio `[0,1]` | Validated data from `getCpuLoad()` |
| `app_jvm_process_cpu_load_ratio` | Ratio `[0,1]` | Data from `getProcessCpuLoad()` |
| `app_available_processors` | Count | `getAvailableProcessors()`, may change |
| `app_cpu_sample_unavailable` | Counter | Incremented when CPU value is invalid/unavailable |
| `app_jvm_process_cpu_time_seconds_total` | Seconds | Convert `getProcessCpuTime()` from ns to s **when >= 0** |

The names above are **illustrative suggestions**, **not** mandatory standard names from JMX/Prometheus/Micrometer. If you already use an observability framework, inspect existing metrics before publishing custom ones to avoid duplicates or conflicting normalizations.

**Do not mix `0.42` ratios with `42` percentages in the same metric.** Choose to store ratios and display % in dashboards, or store percentages with explicit units, keeping consistency across dashboards, alert rules, and documentation.

## 7. Containers, VMs, and Differences Between Environment and Physical Host

Oracle Java SE 26 describes the extended `OperatingSystemMXBean` as providing information about the **operating environment**: it can be a **native OS, a virtualized operating system, or a container-managed environment**. This is why the new name `getCpuLoad()` fits better than the historical `getSystemCpuLoad()`.

Several contexts:

- **Bare metal:** the environment observed by the JVM typically aligns with available physical OS/CPU resources.
- **Virtual machine:** processor count and CPU load may reflect virtual CPUs. The host hypervisor may still have scheduling/CPU contention outside the JVM's visibility.
- **Container/Kubernetes:** CPU limits, quotas, cpusets/cgroups, and JDK/OS versions can affect how the JVM sees and reports CPU. **Do not assume `getCpuLoad()` is always a percentage of total physical host CPU or always an exact percentage of the container quota**; verify against the specific JDK vendor/version and live runtime.

Example: a Java service runs in a container with a 2-vCPU quota on a 32-logical-CPU host. If the displayed CPU load differs from the host dashboard, it may be a **difference in observation scope** rather than a % calculation bug. Compare the specific JDK's documentation and behavior with cgroup CPU usage/quota/throttling metrics.

### What to Check When Container CPU Metrics Look Suspect

- `java -version` to identify vendor/build, since releases differ in cgroup support and normalization.
- `getAvailableProcessors()` to see how many logical processors the JVM sees as available, **not** as sole proof of physical topology.
- On applicable HotSpot builds, `java -XshowSettings:system -version` can display container/OS details; depending on JDK/OS and configuration, information may be limited.
- Orchestrator-level metrics such as CPU usage, quota, throttled time, saturation, pod count/CPU requests if on Kubernetes; align units and sampling intervals.
- `getProcessCpuLoad()` and GC pause metrics to separate JVM load from environment load.

Do not conclude "CPU is weak so increase heap" from `getCpuLoad()` alone. Heap sizing, GC, thread pools, CPU quota, and container limits must be analyzed alongside workload.

## 8. Reading via JMX, Monitoring Agents, and Health Checks

### 8.1. Local Java Code vs. JMX

`ManagementFactory.getOperatingSystemMXBean()` accesses the MXBean in the current JVM. This MXBean is also registered in the platform `MBeanServer` under the **ObjectName**:

```text
java.lang:type=OperatingSystem
```

JMX-compatible tools and monitoring agents can observe the bean's data from the platform MBeanServer. However, **do not assume Java method names and JMX attribute names are identical**, because JMX MXBeans expose getters following attribute conventions (for instance, getter `getCpuLoad()` corresponds to attribute `CpuLoad` when exposed by the implementation). Inspect actual metadata from the agent/JMX before writing dashboard rules.

When using **remote** monitoring, protect JMX endpoints with authentication, TLS, network ACLs/tunnels, and proper account policies; never open unauthenticated JMX to the Internet just to read CPU.

### 8.2. Health Checks and Autoscaling

CPU load is a useful observational signal, **not a standalone liveness test**. A low-CPU process can still be deadlocked, backlogged, or failing connections; high CPU can be expected batch processing. Never use a single `getCpuLoad()` value to automatically mark a process healthy or unhealthy.

For autoscaling, combine load ratio, saturation, request rate, response latency, and CPU limits/throttling at the proper system layer. Internal CPU metrics may not be directly compatible with autoscaler metrics if **denominators and scopes** differ. Only use them as scaling signals after verifying normalization.

### 8.3. Safe Logging and Avoiding Confusion Around Missing Data

When a metric is unavailable, loggers should record something like `cpuLoad=unavailable` and may include permitted JDK/OS context; **do not** print the full process environment, access tokens, container secrets, or customer data. Avoid logging an error every 100 ms so you do not cause a log storm.

If an agent observes negative load, do not record `0` to "make the chart look nice". A missing sample and a `0.0` sample have **different meanings**: one means missing data, the other means truly idle during that observation window.

## 9. Example of Interpreting an Incident in Operations

Suppose a dashboard reports high HTTP p99 latency and rising environment CPU load:

```text
Time T1: getCpuLoad()        = 0.84  -> 84% environment
         getProcessCpuLoad() = 0.12  -> 12% JVM
         Request p99         = rising

Time T2: getCpuLoad()        = 0.92  -> 92% environment
         getProcessCpuLoad() = 0.76  -> 76% JVM
         Request p99         = continues rising
```

These are **hypothetical numbers for learning analysis**, not an actual performed measurement.

- At **T1**, environment CPU is busy while the CPU reported by the JVM is relatively low; check other processes, throttling time, noisy neighbors, VM contention, or scope differences.
- At **T2**, JVM process load rises as well; investigate JVM thread activity, profiler, JFR, GC pressure, hot methods, and inbound traffic.
- **Do not claim** the Java method `getCpuLoad` alone identifies the culprit, because it is an aggregate signal with an implementation-specific observation window.
- If readings are very close together or come from different agents, align sampling periods before comparing trends.

Good analysis combines **multiple independent sources** to test hypotheses, rather than inferring root cause directly from a single ratio.

## 10. Common Pitfalls to Avoid

| Misconception / Symptom | Why It Is Wrong | How to Fix |
|---|---|---|
| Calling `getCpuLoad()` on `java.lang.management.OperatingSystemMXBean` and failing to compile | The method lives in the **`com.sun.management` extension** | Use the extended interface type or check `instanceof` |
| Using `getSystemCpuLoad()` as the modern API | **Deprecated since Java 14** | Use `getCpuLoad()` |
| Receiving `0.47` and displaying "0.47%" | It is a ratio, not yet a percent | Convert to **47.0%** |
| Receiving `-1.0` and displaying "-100%" | Negative values mean unavailable | Skip sample/mark missing data |
| Treating any negative CPU metric as a JVM crash | May be unsupported or temporarily unavailable | Degrade gracefully and monitor metric availability |
| Thinking `getCpuLoad()` is Java-only CPU | It is the **operating environment** | Use `getProcessCpuLoad()` for the JVM |
| Thinking `getSystemLoadAverage()` returns % CPU | It is a 1-minute load average, which can be >1 | Label and interpret separately |
| Thinking `getProcessCpuTime()` is instantaneous percentage | It is cumulative CPU nanoseconds | Use proper delta/normalization or `getProcessCpuLoad()` |
| Assuming the first `getCpuLoad()` is accurate for "the past second" | First observation interval is undefined | Use multiple timestamped samples; do not assume fixed windows |
| Multiple agents reading the metric while assuming complete sample independence | Other calls can alter the observation period | Coordinate sampling; check for interference on anomalies |
| Assuming container `getCpuLoad` always equals host CPU percentage | JDK describes **operating environment** | Verify cgroup/VM/host and JDK version |
| Assuming CPU load = 1.0 guarantees an application error | High load may reflect expected workload | Compare with latency, saturation, throttling, and SLOs |
| Autoscaling/restarting immediately on a single spike | One noisy sample is insufficient for diagnosis | Apply smoothing and multi-signal conditions |
| Displaying `NaN`/`Infinity` as normal metrics | They are not valid ratios | Use `Double.isFinite` and range checks |
| Treating suggested metric names as JMX standards | Example names are application-defined | Check official exporter/JMX metadata |
| Opening unauthenticated remote JMX for easy monitoring | Increases risk of exposing control/metrics | Use secured connections and least privilege |

## 11. Checklist Before Taking `getCpuLoad` to Production

1. Verify the **JDK vendor/build, OS, and container/VM environment** the service actually runs on.
2. Use `com.sun.management.OperatingSystemMXBean`, without confusing it with the standard `java.lang.management` interface.
3. Choose `getCpuLoad()` — the current API since Java 14 — over the deprecated `getSystemCpuLoad()`.
4. Handle results: `[0,1]` is a valid ratio; **negative → unavailable**; check for out-of-range values.
5. Display % via `ratio * 100` if needed, keeping units consistent across metrics, charts, and alerts.
6. Sample periodically and store timestamps; understand implementation-specific observation windows and multi-caller effects.
7. Distinguish environment load from process load, process CPU time, and load average.
8. Verify scope in containers/VMs, CPU quota, cpuset, throttling, and the processor count visible to the JVM.
9. Never turn a missing sample into `0%`; monitor metric availability separately if critical.
10. Do not tune JVM/GC/CPU quotas or auto-restart based on a single CPU sample.
11. Design collector lifecycle properly, avoid overly tight polling, and secure JMX/telemetry endpoints.
12. Test formatting/sentinels with fixed inputs; integration tests should assert only validity/status, **never a machine's live %**.
13. During incidents, correlate CPU with latency, throughput, GC/JFR, threads, container resources, and OS metrics.
14. Use only current Java APIs and syntax; avoid `SecurityManager`, reflection workarounds, or deprecated CPU getters on the primary path.

## Official References

- Oracle Java SE 26 API, **`com.sun.management.OperatingSystemMXBean`** — `getCpuLoad()`, `getProcessCpuLoad()`, negative values, meaning of operating environment: https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html
- Oracle Java SE 21 API, **`com.sun.management.OperatingSystemMXBean`** — confirms `getCpuLoad` remains supported on LTS JDKs: https://docs.oracle.com/en/java/javase/21/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html
- Oracle Java SE 17 API, **`com.sun.management.OperatingSystemMXBean`** — stable methods for Java 17+: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html
- Oracle Java SE 26 API, **`java.lang.management.OperatingSystemMXBean`** — `getAvailableProcessors` and `getSystemLoadAverage`: https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html
- Oracle Java SE 26 API, **`ManagementFactory`** — local/remote MXBeans and `ObjectName`: https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html
