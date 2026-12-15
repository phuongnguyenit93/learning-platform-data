# Warm-Up, Measurement Duration, and Result Stability When Measuring GC in Java 15+

## 1. Lesson Objectives

When comparing Java application performance or garbage collectors (GC), you can run a program twice and get very different numbers without changing a single line of code. The cause is often not just GC: the JVM involves **class loading**, **JIT compilation**, profiling and code re-optimization, cache initialization, heap expansion, changing object lifetimes, CPU throttling, OS interference, I/O, and load from other processes.

Therefore, three questions must be answered before claiming "GC A is faster than GC B":

1. **Was warm-up sufficient?** Has the program entered a working state representative of the target workload, or do the numbers still largely reflect startup/JIT/class loading?
2. **How long was the measurement?** Does the measurement interval contain enough GC cycles, different load phases, and significant rare events, or is it just an arbitrary slice?
3. **Are the results stable?** Do independent runs reproduce the trends, latency distributions, and throughput, or is the variance between runs larger than the benefit you are trying to prove?

This lesson covers **"Warm-Up, Measurement Duration, and Result Stability"**, part of the parent topic **"GC Measurement"** in Java 15. The focus is on **designing reliable measurements**, not tuning a specific GC flag.

After this lesson, you will be able to:

- Separate **startup**, **warm-up**, **steady-state measurement**, and **cool-down/cleanup** into distinct phases.
- Distinguish **GC pause** duration, **concurrent GC cycle** duration, **wall-clock response time**, **throughput**, **allocation rate**, and **safepoint-related stalls**.
- Choose measurement loop length, observation windows, steady load, and stopping conditions based on SLO requirements, rather than using one "standard number of seconds" for every program.
- Compute and interpret **mean, median, P95, P99, max, standard deviation, and coefficient of variation (CV)** statistically, avoiding percentile interpretations from too few samples.
- Run **multiple independent measurements**, analyze variance across process runs, and identify environmental noise.
- Know when to use **JMH** for microbenchmarks and when to use **load tests + GC logs + JFR** for system-level GC evaluation.
- Compile and run a Java 15-compatible example on warm-up and timing, and observe firsthand how numbers can fluctuate.
- Apply tools, APIs, and guidance that **remain applicable on modern JDK releases**, without using obsolete legacy GC logging flags.

**Version context:** Java 15 brought ZGC to production status (JEP 377); HotSpot GCs and JITs continue to evolve in later JDKs. Starting in **JDK 24, ZGC has only generational mode** (JEP 490), so do not compare two JDKs from different generations and claim every difference comes from heap configuration. Measurements must record **JDK vendor, build, GC mode, flags, and environment**. The warm-up, repetition, and stability principles in this lesson still apply to G1, ZGC, and currently supported HotSpot collectors.

## 2. First, Identify *What Is Being Measured*

No single "GC time" number can represent all aspects of application performance:

| Metric | Question answered | Common unit | Common mistake |
| --- | --- | --- | --- |
| **GC pause duration** | How long does the JVM pause the application to execute one GC phase? | µs/ms | Equating the entire GC cycle with application pause time |
| **Sum of pauses** | Within a GC event/cycle, what is the total duration of application-pausing phases? | ms | Looking only at the longest pause and ignoring accumulated pauses |
| **Concurrent GC cycle duration** | How long does the collector work, including phases concurrent with the application? | ms/s | Treating this entire interval as stop-the-world |
| **GC frequency/count** | How many collections/cycles occurred in the window? | events/s | Assuming fewer GCs is always better |
| **Application throughput** | How many requests/units of work are processed? | req/s, ops/s | Increasing throughput by accepting P99 latency above SLO |
| **Response latency** | How long does a user/consumer wait per request? | P50/P95/P99 ms | Assuming request P99 equals GC pause P99 |
| **Allocation rate** | How many object bytes does the application allocate per second? | MiB/s, GiB/s | Treating net heap growth as gross allocation rate |
| **Live set / heap occupancy** | How many live objects exist and what is the heap pressure? | MiB/GiB | Taking one `used` snapshot mid-concurrent GC as exact live set |
| **CPU/GC CPU** | How much CPU does the collector consume, and how does it affect throughput? | %, CPU-seconds | Ignoring CPU quota, throttling, or runnable queues |
| **Allocation stalls** | Must mutators wait because there is not enough allocation space yet? | count/ms | Thinking short GC pauses eliminate all latency spikes |
| **Process/container memory** | Is total actual memory near the limit? | MiB/GiB, RSS/cgroup | Assuming `-Xmx` equals total process memory |

**Example:** with ZGC, a cycle can last hundreds of milliseconds or more because most work runs concurrently, while application-stopping pauses can be short. If "cycle duration" is mistakenly reported as "GC pause", the comparison is completely invalid.

Conversely, very small pauses do not prove response latency is always low: the application can still be slow due to allocation stalls, CPU contention, thread scheduling, locks, I/O, network, safepoints, or request queueing.

### Which Metric Is the Primary Target?

- **User latency:** measure request latency distributions, especially P99/P99.9 if required by the SLO; correlate with GC events on a timeline.
- **Processing bandwidth:** measure throughput and CPU/GC overhead under the same load.
- **GC-induced latency:** measure GC pauses/sum of pauses via GC logs/JFR; distinguish them from concurrent cycles.
- **Memory cost:** measure heap occupancy, live set, committed/RSS, and container limits.
- **Load resilience:** measure allocation rate bursts, GC pressure, stalls, and failure/recovery.

**Do not rely on a single number.** A collector with lower P99 GC pause that consumes significantly more CPU can still reduce application throughput. Clearly state which metrics take priority before starting.

## 3. What Is Warm-Up and Why Does Java Need It?

**Warm-up** is the phase of running a workload before collecting primary measurements, allowing runtime and application mechanisms to reach a state representative of the workload being measured.

In a modern HotSpot JVM, warm-up may include:

1. **Class loading, verification, linking, and initialization:** touching many classes/libraries for the first time costs more than subsequent calls.
2. **JIT compilation / tiered compilation:** bytecode may initially be interpreted or compiled at different optimization tiers; "hot" methods are optimized based on observed profiling.
3. **Deoptimization and recompilation:** performance can shift again when different data or code branches appear; not every method is compiled once and stays stable forever.
4. **Caches/JVM structures:** configuration loading, pool initialization, regexes, serializers, caches, connection pools, and framework classes.
5. **Heap expansion and GC ergonomics:** early on, committed heap, object generations, remembered-set/card metadata, or heuristics may not reflect the state after the system has run for a while.
6. **Object age distribution:** an application that is steady in request count is not necessarily steady in long-lived object ratio, cache retention, or promotion.
7. **OS/hardware:** page faults, file-system caches, thread scheduling, JIT code pages, CPU frequency, and thermal behavior change over time.
8. **Application behavior:** periodic tasks, cache TTL/eviction, queue growth, and batch flushes may take several minutes or longer to appear.

**Warm-up is not just running one `for` loop and assuming everything is stable.** In GC measurement, you must check whether **heap live set**, **allocation rate**, **throughput**, **GC frequency/behavior**, and **latency distributions** are representative of the target load.

### 3.1. Warm-Up Is Not Startup Measurement

If the goal is **startup latency**, **cold start**, **serverless scale-to-zero**, or time until the JVM is ready for the first request, startup is **the subject being measured**—do not skip it with warm-up and then report "startup is fast".

Conversely, if the goal is **steady-state throughput/GC pause** of a long-running backend, exclude startup and clearly mark when the steady-state measurement window begins.

Good documentation/reports separate the two results:

```text
Cold-start profile:
    from JVM/process start → service ready → first request

Steady-state profile:
    startup → workload-based warm-up → measurement window
```

Do not mix data from both phases and present a single combined average without description.

### 3.2. GC Warm-Up Differs from JIT-Only Warm-Up

JIT may become relatively stable while **live set/GC state** is not yet stable. For example:

- A cache grows gradually over 20 minutes before hitting its cap.
- A queue receives items faster than it processes them, causing retained objects to grow over 10 minutes.
- A batch job allocates a large spike every 5 minutes.
- A newly deployed service has lazy initialization that only happens on rarely called endpoints.
- A workload has old-generation object lifetimes longer than several GC cycles.
- A generational ZGC workload needs time to establish object generations and an appropriate object age profile.

Therefore, **warm-up length must be tied to the application's operational cycle**, not merely method invocation counts.

### 3.3. Do Not Force GC with `System.gc()` to "Warm Up"

`System.gc()` is an explicit GC **request** whose semantics and response depend on collector, flags, and JVM. It can alter GC behavior, live-set timing, and pause distributions compared to a real service.

If production does not actively call explicit GC, do not call `System.gc()` before each measurement as a way to "normalize" state. This easily produces results that do not reflect reality.

If studying **explicit GC behavior** is the goal, design a separate experiment and explicitly document those calls. In this lesson's examples, `System.gc()` is not used.

## 4. When Can Warm-Up End?

There is no universal rule like "warm-up is always enough after 3 seconds", "5 rounds is standard", or "always wait for 10 GCs".

A practical set of criteria may include:

- **Throughput** or time per unit of work no longer changes systematically upward or downward across consecutive windows.
- **Heap occupancy/live set** has reached the expected operating range; caches and long-lived objects are relatively stable.
- **Allocation rate** and object size distribution match the target environment.
- **GC behavior** is no longer dominated by startup, class loading, or initial heap growth.
- Key endpoints/tasks have been exercised enough for lazy initialization and common code paths to execute.
- **CPU utilization/quota** is in a load regime similar to production; there are no major shifts in topology or batch arrivals.
- There is no abnormal long-term *trend* in memory usage/queue depth—if there is, it may indicate a memory leak or unstable workload, not something fixed by simply "waiting longer for warm-up".

### 4.1. Windowed Monitoring

Example using consecutive windows:

```text
Warm-up, 30-second windows:

0–30 s     throughput 4.1k req/s, live set growing, heavy lazy init
30–60 s    throughput 5.4k req/s, cache continues growing
60–90 s    throughput 5.8k req/s, several GC cycles
90–120 s   throughput 5.7k req/s, live set relatively flat
120–150 s  throughput 5.8k req/s, live set relatively flat

→ Better evidence that the workload may enter the measurement phase
  (still must consider longer batch jobs/TTLs/traffic cycles).
```

These are **illustrative numbers**, not mandatory standards. For a system with a job every 10 minutes, a 150-second warm-up still does not cover that cycle.

### 4.2. Use CV or Trends as Signals, Not Proof

You can compute the **coefficient of variation** of time/throughput windows:

\[
CV = \frac{\sigma}{\mu}\times 100\%
\]

Where \(\mu\) is the mean and \(\sigma\) is the standard deviation (with a consistent population/sample definition).

A small CV can suggest **low relative dispersion**, but:

- A small CV **does not prove** there is no long-term trend or bias. A system with a slow memory leak can have a small CV over short windows.
- A large CV may signal **unstable GC/jitter**, or it may come from intentional burst workloads or small sample sizes.
- The CV of **latency** cannot replace P99 tail analysis.
- There is no mandatory 5%/10% CV threshold valid for all systems.
- Consecutive measurement points **can be autocorrelated**, so computing a naive confidence interval as if data were independent can create false confidence.

A useful definition of "stable" must consider **trend + dispersion + workload/SLO requirements**, not a single threshold.

## 5. Measurement Duration: Too Short Leads to Wrong Conclusions

Choosing the **measurement window** must start from the nature of the events you want to observe:

- If you only want to verify a method works and inspect illustrative metrics, a few seconds may suffice for a demo.
- If you want to compare GC pause P99, you need **enough GC pause events** for the percentile to be meaningful.
- If you want to measure the impact of a 15-minute cache TTL, a 30-second window is insufficient.
- If you want to measure hourly traffic bursts, you need to include those bursts or have an appropriate simulated load scenario.
- If you need tail latency for a major service, you must have **enough request samples** at the target concurrency and distribution.
- If GC cycles are very sparse, a window with only 1–2 cycles does not yield a reliable GC pause distribution.
- If load and allocations vary by time of day, separate the hours/load levels or measure each workload profile under controlled conditions.

**Event sample count matters more than wall-clock seconds.** A 10-minute measurement with 2 GC events is not suitable for claiming "P99 GC pause is X ms". Conversely, a workload with hundreds of GC cycles in 10 minutes provides much information, yet still requires multiple process runs to verify reproducibility.

### 5.1. Fixed-Time vs. Fixed-Work

| Measurement style | Meaning | Can be misled by |
| --- | --- | --- |
| **Fixed work**: 40,000 allocations per round | Time to perform a fixed amount of work | Rounds too short; startup/JIT and OS noise dominate |
| **Fixed time**: process as much work as possible in 30 seconds | Throughput within a fixed duration | Shifting load/queue/latency, uneven GC cycle distribution |
| **Open-loop load test**: send requests at a rate independent of responses | Reflects how the system handles arriving load and queueing | Generator failing to sustain rate, overload, and dropped requests |
| **Closed-loop load test**: each client sends the next request after receiving a response | Measures throughput/latency under a fixed concurrent client count | **Coordinated omission**: when the server slows, the generator sends fewer requests, potentially reporting artificially low tail latency |

To compare service GC, specify the load generator type and handle **coordinated omission** when evaluating latency for an arrival-rate workload. Do not infer "best" from a fixed-work microbenchmark and apply it directly to a system with queues and network I/O.

### 5.2. Measurement Window Boundaries Must Be Clear

Example of a run:

```text
[process start]
      |
      | startup / load configuration
      v
[ready]
      |
      | WARM-UP (under load, excluded from primary steady-state stats)
      v
[measurement start marker / timestamp]
      |
      | MEASURE: requests, GC pauses, allocations, CPU, RSS
      |
      | workload maintained per scenario
      v
[measurement end marker / timestamp]
      |
      | write reports / cool down / cleanup
      v
[process end]
```

Ideally, use a shared timeline to align **GC log/JFR events** with **request timestamps** and CPU/cgroup metrics. Avoid lumping warm-up GC events into steady-state conclusions without classification.

### 5.3. `System.nanoTime()` and Wall Clock

- `System.nanoTime()` is suitable for measuring **elapsed time** within one process. Its raw origin has no calendar meaning; use only the **difference** `end - start`.
- `System.currentTimeMillis()` is for approximate calendar/log time, not the primary choice for measuring very short operations; wall clock can be adjusted.
- When correlating data from multiple sources, clear timestamps and clock/timezone synchronization are required. A microbenchmark printing only elapsed time is not enough to align GC events and requests.
- `nanoTime` is not "immune to all noise": thread scheduling, OS scheduling, CPU contention, JIT, and GC are still included in the operation's elapsed time.

If an operation is shorter than meaningful resolution/noise margins, **batch multiple work units into one sample** or use **JMH**; do not trust timing a single few-nanosecond method call with manual code.

## 6. Repeating Measurements, Multiple JVM Forks, and Stability

A sound procedure distinguishes:

1. **Warm-up iterations** inside one JVM process.
2. **Measurement iterations** after warm-up, in the same JVM.
3. **Independent runs/forks**: starting a **new JVM process** and repeating the same configuration.
4. **Environment repetitions**: if important, repeating across representative machines/cgroups/JDK builds.

**Running 100 measurement rounds in the same JVM is not equivalent to starting 100 new JVMs.** In-process rounds share JIT code, heap state, caches, class loading, memory pressure, and certain system noise.

A test plan:

```text
Config A (collector/heap/flags fixed):
  Fork 1: startup → warmup → 10 measurement windows → cleanup
  Fork 2: startup → warmup → 10 measurement windows → cleanup
  Fork 3: startup → warmup → 10 measurement windows → cleanup

Config B:
  Fork 1: startup → warmup → 10 measurement windows → cleanup
  Fork 2: startup → warmup → 10 measurement windows → cleanup
  Fork 3: startup → warmup → 10 measurement windows → cleanup
```

The numbers 3 forks and 10 windows here are an **illustrative plan**, not a standard count for every workload. Choose fork/window counts based on measurement cost, observed variance, and the effect size you want to detect.

### 6.1. Avoid Measuring Config A Before Config B in a Drifting Environment

If A always runs when the machine is idle and B runs after CPU/temperature/background traffic rises, the difference may come from the environment. When comparing collectors or flags:

- Run on equivalent hardware and resource limits.
- **Alternate or randomize the A/B order** across runs.
- Use a **fresh JVM per run** when you need to measure from a clean process state.
- Keep workload definition, request mix, concurrency, payload sizes, dataset, heap, and CPU quota consistent.
- Record JDK version, build, GC mode, kernel/OS, cgroup limits, and environment.
- Do not run two heavy benchmarks concurrently on the same resources and treat their metrics as independent.

**If you change multiple factors at once**, do not conclude which factor caused the improvement. For instance, upgrading the JDK, increasing heap, switching collectors, and changing business code together makes attribution impossible.

### 6.2. Do Not Keep Only the Best Run

A common reporting mistake:

```text
Run 1: 100 ms
Run 2: 210 ms
Run 3: 98 ms

Pick best run = 98 ms and report "latency = 98 ms".
```

That is selection bias. Reports must show the **distribution across runs**, aggregation method, and uncertainty. If run 2 is anomalous, **investigate the cause** (CPU throttling? JIT? GC? I/O? workload?) before discarding it. Do not silently delete outliers just because they make the results look bad.

## 7. Statistics and Conditions for Calling Results "Stable"

### 7.1. Mean, Median, Percentiles, and Max

Given round durations `t1, t2, ..., tn`:

- **Mean**: arithmetic average; sensitive to outliers/tail.
- **Median / P50**: middle of the distribution, less affected by outliers than the mean.
- **P95/P99**: threshold not exceeded by 95%/99% of samples per the chosen percentile rule; specify the algorithm and sample count when exact comparisons are needed.
- **Max**: largest observed value; depends on sample count and measurement duration.
- **Standard deviation**: dispersion in the original units.
- **CV**: relative dispersion compared to the mean, when the mean is positive and appropriate.

**You cannot infer reliable tail percentiles from too few samples.** For example, with **12 rounds**, *nearest-rank P95* gives index `ceil(0.95×12) = 12`, which is literally **max**. It does not give a good estimate of long-term workload P95.

If you want to evaluate **GC pause P99**, measure **many actual GC pause events** across multiple windows/runs—do not take P99 of 12 round runtimes and label it GC pause P99.

### 7.2. Statistical Rules Must Specify the Sample Unit

A **GC pause event** differs from a **request**, which differs from a **measurement window**, which differs from a **JVM fork**.

Examples:

- "P99 request latency" → computed over **individual requests** measured under appropriate load.
- "P99 GC pause duration" → computed over **pause events** recorded by tooling.
- "Median runtime per batch" → computed over **batch executions**.
- "Median of fork means" → a statistic **across forks**, not equal to P50 of all pooled requests.

A chart showing only "P99 = 12 ms" without sample source, measurement interval, units, and method can be misleading.

### 7.3. Stability Is More Than Low CV

Multiple factors should be inspected:

| Signal | Supports stability conclusion | Needs investigation |
| --- | --- | --- |
| Latency over time | No persistent drift; windows match expected profile | Rising steadily across windows |
| Throughput | Sustains target under controlled load | Fluctuating sharply under same workload |
| Heap live set | Near-stable baseline after warm-up | Growing continuously due to cache/queue/leak |
| GC pauses | Relatively consistent distribution; tail adequately observed | Unusually long events linked to load/OS |
| CPU quota/throttling | Equivalent across runs | One run heavily throttled |
| Independent forks | A/B conclusion reproduces | Each fork yields a different "winner" |
| Confidence interval | Uncertainty small relative to desired effect size | Large overlap, insufficient samples |
| JIT/class loading | Measurement phases no longer dominated by startup effects | Prolonged recompilation/lazy init |

**Do not claim "GC is 1% faster" when run-to-run variance is 10–20% without proper statistical analysis.** For time-correlated data, uncertainty methods must treat blocks/windows/forks as independent replication units rather than assuming every in-process sample is strictly independent.

### 7.4. Report Negative Results Too

If sufficient runs still fail to reproduce a difference, the right conclusion may be:

> "Insufficient evidence was found to distinguish the two configurations under the stated workload and measurement limits."

Do not force a "winning configuration" just to give an answer. Document the noise, run count, confidence/variance, and what was not measured.

## 8. Collecting GC Data with Current Tools

### 8.1. Unified GC Logging with `-Xlog`

HotSpot Java 15+ uses the **Unified Logging** framework. Example:

```bash
java -XX:+UseZGC -Xms64m -Xmx128m \
  '-Xlog:gc*:file=gc.log:time,level,tags' \
  GcWarmupMeasurementDemo
```

The `\` in the command above is Unix shell line continuation. On Windows PowerShell, put it on one line as shown in the program execution section.

In a service, log levels and file rotation must be chosen carefully to avoid excessive I/O. Log formats vary by collector/JDK version; when analyzing:

- Identify the **actual collector/GC mode** and JVM build.
- Inspect **GC cycle start/end**, pause phases, heap usage, and allocation pressure/stalls if logged by the collector.
- Include only events with timestamps inside the marked **measurement window**.
- Distinguish **concurrent** events from **stop-the-world pause** events.
- Compute pause distributions over appropriate events, not by summing entire concurrent cycle durations.
- Correlate the GC timeline with response P99 spikes and CPU/cgroup metrics.

**Do not use legacy GC logging flags** such as `-XX:+PrintGCDetails` as recommendations for modern HotSpot; `-Xlog` is the current API/CLI.

### 8.2. Java Flight Recorder (JFR)

**JFR** records JVM events over time, useful for correlating **GC, allocation, thread scheduling, I/O, CPU, and latency**. For an application running long enough to capture a recording:

```bash
java -XX:+UseZGC -Xmx2g \
  -XX:StartFlightRecording=filename=gc-study.jfr,duration=2m,settings=profile \
  -jar service.jar
```

This is an **illustrative** command; `service.jar` must exist. For a very short demo program, `duration=2m` is not suitable for capturing full data if the process exits earlier. Use a sufficiently long-running service or record according to an appropriate procedure.

Reading pause events:

```bash
jfr print --events jdk.GCPhasePause gc-study.jfr
```

When the recording includes corresponding events, each `jdk.GCPhasePause` has a timestamp, duration, GC ID, and phase name. Oracle recommends using pause phase events to compute the **sum of pauses** or find long pauses. In concurrent collectors, **total GC cycle** duration does not equal the time the application was actually paused.

**Important notes:**

- Not every event/type is enabled in every template/profile; check JFR and collector configuration.
- Capture thresholds, sampling, and overhead can omit short events.
- Enabling heap statistics/inspection operations that trigger additional GCs can perturb the measurement; Oracle advises avoiding forced GCs just to collect statistics during a normal GC measurement.
- JFR alone does not prove an issue is caused by GC: combine it with application traces, CPU, scheduling, and I/O.
- Recording files can contain sensitive data such as class names, stack traces, and event metadata; control permissions, retention, and sharing.

### 8.3. `GarbageCollectorMXBean` and JMX Metrics

Java SE provides:

```java
for (GarbageCollectorMXBean bean :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println(bean.getName()
            + ": count=" + bean.getCollectionCount()
            + ", elapsedMs=" + bean.getCollectionTime());
}
```

This is an **illustrative snippet** inside a method with `import java.lang.management.*`.

Per the standard API:

- `getCollectionCount()` returns cumulative collections, **or `-1` if undefined**.
- `getCollectionTime()` returns **approximate accumulated collection elapsed time in milliseconds**, **or `-1` if undefined**.
- One JVM can expose **multiple GC MXBeans**. Collectors may interpret "collection"/time differently.
- MXBean time **is not a per-pause distribution measurement**, which is especially important for collectors with concurrent work like ZGC.
- Time values have limited resolution; count may increase before collection time increments.
- Take the **difference between start and end of the measurement window** when you need a delta; do not treat cumulative numbers since startup as the measurement phase total.

For "What is P99 GC pause?", **use GC logs/JFR pause events** rather than computing P99 from an aggregate `getCollectionTime()`.

### 8.4. Correlating GC Events with the Application

You should collect concurrent data for:

- Request start/end timestamps and completion status.
- Distribution-preserving latency histograms (not just an aggregated mean).
- Allocation rate and heap used/committed/live-set trends.
- GC pause events, concurrent cycles, and stalls.
- CPU utilization, cgroup CPU throttling, process RSS, and container memory.
- Request rate/concurrency/queue depth.
- JIT compilation and class-loading spikes if warm-up effects are suspected.

A single GC pause can affect multiple requests, yet there is **no simple one-to-one relationship** between GC pause count and slow request count. Analyze the timeline and other variables rather than treating a single correlation as causal proof.

## 9. Complete Java Example: 5 Warm-Up Rounds Followed by 12 Measurement Rounds

The example below is a **small measurement experiment** illustrating how to **exclude warm-up from statistics**, use **`System.nanoTime()`**, collect samples, compute dispersion, and read GC MXBean deltas.

**This is not a standard microbenchmark harness, not a GC pause distribution measurement, and 12 rounds must not be used to prove production P95.** Its purpose is to let learners see why longer measurements, multiple JVM forks, and understanding metric limits are necessary.

### 9.1. `GcWarmupMeasurementDemo.java` Program

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;

public final class GcWarmupMeasurementDemo {
    private static final int ARRAY_BYTES = 1024;
    private static final int ALLOCATIONS_PER_ROUND = 40000;
    private static final int WARMUP_ROUNDS = 5;
    private static final int MEASURE_ROUNDS = 12;
    private static volatile byte[] keepAlive;

    private static long work(int round) {
        long checksum = 0;
        for (int i = 0; i < ALLOCATIONS_PER_ROUND; i++) {
            byte[] bytes = new byte[ARRAY_BYTES];
            bytes[0] = (byte) (round + i);
            keepAlive = bytes;
            checksum += bytes[0] & 0xff;
        }
        return checksum;
    }

    private static long gcCountOrMinusOne() {
        long total = 0;
        boolean supported = false;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = bean.getCollectionCount();
            if (count >= 0) {
                supported = true;
                total += count;
            }
        }
        return supported ? total : -1;
    }

    public static void main(String[] args) {
        long checksum = 0;
        for (int i = 0; i < WARMUP_ROUNDS; i++) {
            checksum += work(i);
        }

        long beforeGc = gcCountOrMinusOne();
        double[] durationsMs = new double[MEASURE_ROUNDS];

        for (int i = 0; i < MEASURE_ROUNDS; i++) {
            long start = System.nanoTime();
            checksum += work(100 + i);
            long elapsed = System.nanoTime() - start;
            durationsMs[i] = elapsed / 1000000.0;
        }

        long afterGc = gcCountOrMinusOne();

        double[] sorted = durationsMs.clone();
        Arrays.sort(sorted);
        double min = sorted[0];
        double median = (sorted[5] + sorted[6]) / 2.0;
        double p95 = sorted[(int) Math.ceil(0.95 * sorted.length) - 1];
        double max = sorted[sorted.length - 1];

        double sum = 0.0;
        for (double value : sorted) {
            sum += value;
        }
        double mean = sum / sorted.length;

        double variance = 0.0;
        for (double value : sorted) {
            double diff = value - mean;
            variance += diff * diff;
        }
        double stdev = Math.sqrt(variance / sorted.length);
        double cvPct = mean > 0.0
                ? (100.0 * stdev / mean)
                : Double.NaN;

        System.out.println("warmupRounds=" + WARMUP_ROUNDS);
        System.out.println("measurementRounds=" + MEASURE_ROUNDS);
        System.out.println("checksumPositive=" + (checksum > 0));
        System.out.println("minLeMedian=" + (min <= median));
        System.out.println("medianLeP95=" + (median <= p95));
        System.out.println("p95LeMax=" + (p95 <= max));

        System.out.printf(Locale.ROOT,
                "meanMs=%.3f medianMs=%.3f p95Ms=%.3f "
                + "maxMs=%.3f cvPct=%.1f%n",
                mean, median, p95, max, cvPct);

        if (beforeGc >= 0 && afterGc >= 0) {
            System.out.println("gcCountDelta=" + (afterGc - beforeGc));
        } else {
            System.out.println("gcCountDelta=unavailable");
        }
    }
}
```

### 9.2. Compile and Run

Use a modern JDK whose `javac` supports `--release 15`:

```bash
javac --release 15 -encoding UTF-8 GcWarmupMeasurementDemo.java
```

To try with ZGC in a process with a heap **just small enough for a lab**:

```bash
java -XX:+UseZGC -Xms64m -Xmx128m \
  '-Xlog:gc*:file=gc.log:time,level,tags' \
  GcWarmupMeasurementDemo
```

On **PowerShell**, write on a single line:

```powershell
java -XX:+UseZGC -Xms64m -Xmx128m '-Xlog:gc*:file=gc.log:time,level,tags' GcWarmupMeasurementDemo
```

`-XX:+UseZGC` requires JVM support for ZGC. `-XX:+UnlockExperimentalVMOptions` is not needed from JDK 15 onward, and do not use the legacy `ZGenerational` flag removed in JDK 24. **The small 128 MiB heap** is intended to make GC activity easy to observe in a **lab**, not as a recommended heap size for a production backend.

**Do not run this loop to prove whether G1 or ZGC is "fastest".** It allocates a single simple object type with few threads and a heap not representative of many real services.

### 9.3. Fixed Output Lines

If the program completes normally:

```text
warmupRounds=5
measurementRounds=12
checksumPositive=true
minLeMedian=true
medianLeP95=true
p95LeMax=true
```

The following lines **vary by machine and run**:

```text
meanMs=<mean duration>
medianMs=<median> p95Ms=<nearest-rank P95> maxMs=<max> cvPct=<CV>
gcCountDelta=<increased collection count, or unavailable>
```

The block above is **explanatory notation**, not fixed stdout to copy into test assertions.

**Two actual separate runs on OpenJDK 24/ZGC with the same flags** produced illustrative results:

| Metric | Run 1 | Run 2 |
| --- | ---: | ---: |
| Mean (ms/round) | 15.836 | 14.698 |
| Median (ms/round) | 4.444 | 4.000 |
| Nearest-rank P95 (ms/round) | 80.684 | 75.256 |
| CV (%) | 163.0 | 165.1 |
| `gcCountDelta` | 40 | 38 |

These numbers were recorded from a **specific test environment**, not expected output everywhere. They illustrate that **median is significantly lower than mean**, the tail of a few rounds can raise the mean, and variance remains high even after 5 warm-up rounds. With 12 samples, nearest-rank P95 equals max; neither value should be published as a reliable production P95 estimate.

### 9.4. Line-by-Line Explanation

**`volatile` `keepAlive`:** assigning the newly allocated array to a static volatile field makes the object escape method scope under the observable model, reducing the risk that the JIT completely eliminates allocations as dead code. This is an **experiment-specific** trick, not a recommendation for real applications to use volatile to force GC.

**`checksum`:** confirms the code performed meaningful work and helps avoid dead-code elimination when results go unused. It does not measure GC correctness or business performance.

**`WARMUP_ROUNDS=5`:** five calls to `work` are executed before collecting measurement numbers. None of their timings enter `durationsMs`, keeping the phases separated.

**`MEASURE_ROUNDS=12`:** twelve elapsed-time samples for performing 40,000 allocations each, **not twelve GC pauses**. One round may contain multiple GC events; another round may contain none.

**`System.nanoTime()`:** measures round execution time using a clock intended for elapsed measurement, not a UTC timestamp.

**`Arrays.sort` + median/P95:** computes the round distribution. With 12 samples, `median` is the average of positions 6 and 7 in the sorted sequence (zero-based indices 5 and 6). Nearest-rank P95 takes index `ceil(0.95×12)-1 = 11`, which equals max.

**`variance`/`cvPct`:** variance in the code divides by `n` (**population standard deviation** of the collected rounds), not `n-1`. If reporting sample standard deviation, use a consistent formula. A high CV warns that **the window/benchmark is fluctuating**, without concluding GC is the sole cause.

**`gcCountOrMinusOne`:** sums only `GarbageCollectorMXBean` instances with non-negative counts. `-1` means the API does not define the count, not "zero collections". Even when the delta is positive, this is a **per-bean counter sum**, not pause times or timestamped GC events sufficient for P99.

**`gc.log` file:** `-Xlog` writes a separate log. In a test run it contained `Initializing The Z Garbage Collector`, confirming the collector was enabled. To draw GC conclusions, inspect the logs and align timestamps with the measurement window; the demo does not automatically write a corresponding marker into the GC log.

### 9.5. Why Is This Not Yet a Stable Benchmark?

The experiment is intentionally short so learners can run it:

- Each round has only one allocation type, with no real requests/network/I/O.
- There are 5 warm-up rounds, yet no criterion **confirming compiler, caches, and live set reached steady state**.
- One JVM run has only 12 samples; P95 equals max and P99 is also right at max by nearest-rank, insufficient to describe the tail.
- Rounds within the same process are **autocorrelated** and share heap/JIT state.
- The amount of work is fixed, while memory state and GC events are not fixed across rounds.
- If a GC event occupies most of a round, mean and CV can swing widely.
- Comparing collectors requires **multiple forks, longer controlled load, application metrics, and GC events**.

Thus the program helps **understand measurement methodology and verify tooling**, rather than replacing industrial benchmarks.

## 10. Use JMH When the Goal Is a Microbenchmark

**JMH — Java Microbenchmark Harness** is an OpenJDK project dedicated to creating, running, and analyzing JVM benchmarks at the nano/micro/milli/macro level; it remains actively developed and used in modern Java.

JMH solves many issues of manual benchmarks:

- Declaring **warm-up iterations**, **measurement iterations**, and duration per iteration.
- Running isolated **JVM forks**.
- Providing a framework that manages loops, state, and statistical output.
- Providing result consumption to prevent **dead-code elimination** (e.g., `Blackhole`).
- Providing **GC profilers** such as `-prof gc` to observe allocation/GC-related counters depending on JVM/provider.
- Reducing the risk of timing overly short methods with a few raw `nanoTime` calls.

*Illustrative* syntax in a JMH class (requires setting up a project/dependencies/annotation processing per OpenJDK instructions; **not a standalone Java SE file**):

```java
@State(Scope.Thread)
public class AllocationBenchmark {
    @Benchmark
    @Warmup(iterations = 5, time = 1)
    @Measurement(iterations = 10, time = 1)
    @Fork(3)
    public void allocate(Blackhole bh) {
        byte[] bytes = new byte[1024];
        bytes[0] = 42;
        bh.consume(bytes);
    }
}
```

Requires imports `org.openjdk.jmh.annotations.*` and `org.openjdk.jmh.infra.Blackhole` along with the JMH plugin/processor. **The numbers 5/10/3 are examples**, not mandatory values for every benchmark. Choose durations/fork counts sufficient for your goal and budget.

To get started, see the **OpenJDK JMH official README**: https://github.com/openjdk/jmh and samples: https://github.com/openjdk/jmh/tree/master/jmh-samples

**Important warning:** JMH measures **microbenchmarks** properly, yet **does not replace application-level load testing** when the goal is real-system GC behavior. Artificial allocations in a microbenchmark can differ drastically from object lifetimes, concurrency, caches, thread pools, request queueing, and traffic bursts in production.

If you need P99 request latency or GC impact on request SLOs, use **a load generator + JFR/GC logs + application traces**, not just a JMH summary table.

## 11. A Reproducible GC Measurement Workflow for a Service

A practical plan:

### Step 1 — Define Objectives and SLOs

For example, require:

- P99 request latency below a defined threshold for the workload.
- No significant allocation stalls during peak.
- Throughput reaching target req/s with acceptable error rate.
- Process/container memory staying within quota.
- Reduced GC pause tail without blowing the CPU budget.

The more specific the goal, the easier it is to choose appropriate duration and sample size.

### Step 2 — Lock Environment Variables

Record **JDK vendor/build**, GC and flags, heap `-Xms`/`-Xmx`, CPU architecture, core count/quota, container memory, application artifact, dataset, traffic generator, and host OS/kernel.

Do not combine a JDK 15 ZGC result with a JDK 24 ZGC result and call it "the same collector mode" without explanation: from JDK 24 onward only generational ZGC exists.

### Step 3 — Choose the Load Profile

Specify endpoint ratios, request rate/concurrency, payload distribution, cache warm-up, session counts, retained data, and bursts/periodic tasks.

When comparing collectors, run the exact same workload definition and verify the generator does not become a bottleneck.

### Step 4 — Warm Up the System

Run the workload until JIT/class loading/caches/live set and throughput/GC behavior represent the target operation. Record the **actual warm-up duration and stopping rationale**, not just an arbitrary loop count.

### Step 5 — Start a Clear Measurement Window

Mark the measurement timestamps in the application/load generator. Collect **request samples**, **GC logs/JFR**, heap/cgroup memory, CPU/GC CPU, and allocation metrics simultaneously. Avoid enabling a high-overhead profiling mode mid-measurement without recording it.

### Step 6 — Run Long Enough for Sufficient Data

For rare GC events, measure long enough to observe the distribution. For recurring tasks, cover the relevant cycles. If a run has very few GC events, do not publish P99 GC pause as a confident estimate.

### Step 7 — Stop, Restart, and Repeat

Run **multiple independent JVM processes**. When comparing two options, alternate run order. Ensure data is grouped by **process run** and phase.

### Step 8 — Analyze

Separate startup/warm-up/steady state; summarize application and GC stats in their proper units; plot time-series of heap, GC pauses, CPU, and latency. Compute median, P95/P99, max, and confidence/dispersion according to sample size and data semantics. Investigate anomalies rather than discarding them automatically.

### Step 9 — Draw Conditional Conclusions

Report "Config A performed better under workload X, on JDK Y, with heap/CPU limits Z and N runs" rather than "Config A is always best". If the difference is smaller than noise, state clearly that the results cannot distinguish them.

### Step 10 — Re-Verify After Changes

Every change to JDK, GC mode, flags, object allocation profile, traffic shape, server size, or container quotas may require a **rerun**. Do not use an old benchmark to justify a heavily modified configuration.

## 12. Comparing GC Warm-Up vs. "Forcing All GCs to Complete"

Some suggest "warm up until N GC collections have happened." This has value as a **secondary signal** but is insufficient:

- Many collectors have different **young/old/mixed/concurrent cycles**.
- JDK versions may change bean and event names/semantics.
- A GC during startup is not equivalent to a GC under peak load.
- **Zero GCs during warm-up** is not necessarily wrong if the workload allocates little, though it may indicate the benchmark does not actually stress memory.
- Forcing `System.gc()` to increment the count can skew results.
- One completed GC cycle does not guarantee caches/long-lived objects have stabilized.

Therefore, ending warm-up should be based on **workload behavior + JIT/class loading + heap/GC metrics + measurement goals**, not solely on a GC counter.

## 13. Understanding Sample Size and Coordinated Omission When Measuring P99

### 13.1. Sample Size and Percentiles

Suppose you measure **20 GC pause events**. Nearest-rank P99 takes practically **max**; rare tail events have had little chance to occur. Even with 100 events, P99 relies on a position very close to the end.

Key points:

- To claim **P99**, you need many **independent or near-independent** events under representative conditions; there is no universal N that guarantees accuracy.
- GC events can **cluster with workload**, rather than being i.i.d. random samples.
- P99 can shift substantially with an added burst/old-generation activity or an OS scheduling anomaly.
- Longer measurement windows and multiple forks help more than merely increasing sampling frequency over a short interval.
- Report event counts and confidence/sensitivity intervals when percentiles drive major decisions.

### 13.2. Coordinated Omission in Load Testing

In a **closed-loop generator**, each client waits for a response before sending the next request. When the server slows due to GC or CPU, the generator inadvertently **sends fewer requests** during the slowdown, so the response latency histogram can **miss the impact on arrivals that should have occurred**.

If the application has an external arrival process, use a load model that reflects arrival frequency, record request waiting/queueing, and use tooling that properly accounts for coordinated omission when needed. Do not assume every benchmark tool corrects this automatically.

### 13.3. Reporting P99 GC Pause Is Not Request P99

A request may experience one or more GC pauses while also incurring CPU, locks, I/O, and queueing. Therefore:

- A 5 ms P99 GC pause **does not** imply a 5 ms P99 request latency.
- High P99 request latency **does not** prove GC is the cause.
- To attribute causes, look for **timeline correlation** and break down latency components.
- Inspect both **sum of pauses** and **GC CPU time**, not just a single pause event.

## 14. Environmental Noise Causing Result Instability

| Noise source | Symptom | How to control / report |
| --- | --- | --- |
| **JIT/tiered compilation** | Early rounds steadily faster/slower | Warm up, record compiler/runtime, use JMH for microbenchmarks |
| **Class loading/lazy init** | Unusual initial spike on a code path | Exercise paths before steady state or measure startup separately |
| **Heap expansion/commit** | Memory/GC changes early in run | Track committed, `-Xms`, memory; avoid covert forced GC |
| **Cache warming** | Throughput climbs gradually over time | Run long enough; record cache hit rate/size |
| **CPU throttling** | Latency spikes, CPU quota saturation | Check cgroup CPU stats, not just host CPU % |
| **CPU frequency/thermal** | Later runs slower despite identical workload | Stabilize test environment, randomize run order |
| **Background processes** | Jitter matching OS/agent activity | Isolate resources where allowed; record background load |
| **NUMA / memory placement** | Differences across machines/CPU placement | Keep topology/affinity consistent when relevant |
| **Container memory pressure** | Major page faults, OOMKilled, rising RSS | Maintain memory budget and heap/native headroom |
| **I/O/network** | Response tail rises unrelated to GC | Separate latency sources; compare CPU/I/O/GC timelines |
| **Logging/profiler overhead** | Enabling logs/JFR slows workload | Use equivalent logging levels across configs |
| **Object retention/cache TTL** | Live set grows after short warm-up | Measure across full cache/queue/batch cycles |
| **Traffic generator** | Req/s misses target, dropped requests | Separate generator host / check generator saturation |
| **Data-dependent branches** | One run processes "easier" inputs | Use consistent dataset/seed/case mix |
| **Process state** | Different JVM forks give different results | Report variability across forks |
| **JDK version/GC mode** | Pause/throughput shifts after upgrade | Record exact build and flags; re-benchmark |

**Do not disable CPU frequency scaling or alter OS kernel settings in production just to make numbers look clean.** Control the benchmark environment in an authorized test lab and report what was and was not controlled.

## 15. Common Mistakes and Fixes

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Running once and concluding | Variance across JVM runs is unknown | Multiple forks; report distribution and uncertainty |
| No warm-up for steady-state test | Startup/JIT/class loading pollute measurement | Separate phases; monitor trends and heap/GC state |
| Always warming up for 5 seconds | No universal duration fits every workload | Stop based on workload behavior and cycles being measured |
| Dropping startup from cold-start tests | Removes the very subject being measured | Report startup separately |
| Calling `System.gc()` before every sample | Alters GC behavior and object age dynamics | Do not force GC if production does not |
| Using `System.currentTimeMillis()` for very short ops | Limited resolution / clock adjustments | `nanoTime` or JMH |
| Looking only at mean GC time | Tail, pause count, and concurrency are hidden | P50/P95/P99/max with GC event count and app SLO |
| Using `getCollectionTime()` as P99 pause | API gives approximate cumulative total, not event distribution | GC logs/JFR pause events |
| Treating GC cycle duration as stop-the-world pause | Concurrent collectors do substantial work while app runs | Separate GCPhasePause/sumOfPauses from concurrent phases |
| Taking P99 from 12 samples | Tail percentile collapses to max and is highly unstable | Increase sample count, multiple windows/runs |
| Keeping only the best run | Selection bias | Report all runs; explain anomalies |
| Seeing low CV and concluding steady state | Drift/cache leak can exist with low CV | Inspect trends and multiple metrics |
| Treating in-process rounds as independent forks | Shared JIT/heap/GC state causes correlation | Restart JVM for independent forks |
| Changing JDK + heap + collector together | Cannot identify cause of change | Control one variable at a time or design explicit experiments |
| Comparing old ZGC with modern ZGC without noting mode | Collector behavior changed; JDK24+ is generational-only | Record vendor/build/mode |
| Forgetting CPU/memory cgroup limits | Benchmark host differs from production | Test in an equivalent environment |
| Benchmark code eliminated by JIT | Work has no observable effect, producing fake good numbers | JMH Blackhole / proper result consumption |
| Using only microbenchmarks for production GC decisions | Object lifetimes/concurrency differ from reality | System load-test + observability |
| Measuring only completed requests in closed-loop | Risk of coordinated omission | Choose appropriate load model and account for missing arrivals |
| Enabling detailed profiling for A but not B | Measurement overhead differs | Keep instrumentation equivalent and evaluate overhead |

## 16. Checklist for Reporting Reliable GC Measurements

- [ ] Is the goal startup, throughput, GC pauses, request tail latency, memory footprint, or allocation stalls?
- [ ] Are **GC pauses** distinguished from **concurrent GC cycles**?
- [ ] Are JDK vendor/build, collector, mode, `-Xms`/`-Xmx`, and CPU/cgroup memory limits recorded?
- [ ] Did warm-up run a representative workload long enough for JIT/class loading/caches/object retention?
- [ ] Are warm-up stopping criteria based on actual trends rather than a fixed number of seconds?
- [ ] Are measurement window start/end clear, with logs/JFR/request metrics on the same timeline?
- [ ] Is the measurement duration long enough to observe key GC cycles, events, and traffic bursts?
- [ ] Are **multiple JVM forks** used in comparisons without picking only the best run?
- [ ] For A/B tests, is run order randomized/alternated with equivalent resource and workload conditions?
- [ ] Are sample count, mean, median, percentiles, max, and dispersion reported **for the right event unit**?
- [ ] Have P95/P99 from too few samples and confusing GC events with measurement rounds been avoided?
- [ ] Are instability, outliers, autocorrelation, noise, and uncertainty analyzed?
- [ ] Are GC logs/JFR events collected alongside throughput, CPU, allocation rate, heap, and request latency?
- [ ] Is it understood that `GarbageCollectorMXBean` count/time can be `-1` or only approximate cumulative numbers?
- [ ] Has benchmark code been checked against dead-code elimination, using JMH when appropriate?
- [ ] Does the load model avoid or explicitly account for coordinated omission when measuring request latency?
- [ ] Are limitations, run counts, and inconclusive results (when differences are smaller than noise) clearly stated?
- [ ] Are results re-verified in a staging/production-like environment after JDK/config/code changes?

## 17. Official and Ongoing References

- **OpenJDK — Java Microbenchmark Harness (JMH)**, project guide, warm-up, measurement, and forks: https://github.com/openjdk/jmh
- **OpenJDK — JMH Samples**, illustrating measurements, state, and JVM optimizations: https://github.com/openjdk/jmh/tree/master/jmh-samples
- **Oracle Java SE 25 — `GarbageCollectorMXBean`**, collection count/time semantics and `-1` when undefined: https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html
- **Oracle Java SE 15 — `ManagementFactory`**, GC MXBeans and management/monitoring APIs: https://docs.oracle.com/en/java/javase/15/docs/api/java.management/java/lang/management/ManagementFactory.html
- **Oracle Java SE 24 — Troubleshoot Performance Issues Using Flight Recorder**, `jdk.GCPhasePause` and analyzing sum of pauses: https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html
- **Oracle Java SE 25 — `java` command**, Unified Logging `-Xlog` and `StartFlightRecording`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **Oracle Java SE 25 — Java Flight Recorder**, tools/recordings/analysis: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html
- **Oracle Java SE 25 — HotSpot VM Garbage Collection Tuning Guide**, collector selection and pause/throughput/heap characteristics: https://docs.oracle.com/en/java/javase/25/gctuning/
- **OpenJDK JEP 377 — ZGC Production (JDK 15)**: https://openjdk.org/jeps/377
- **OpenJDK JEP 439 — Generational ZGC (JDK 21)**: https://openjdk.org/jeps/439
- **OpenJDK JEP 490 — Remove Non-Generational ZGC (JDK 24)**: https://openjdk.org/jeps/490

**Conclusion:** a reliable GC measurement must **warm up with the right workload**, define a **measurement window long enough with sufficient events**, and verify **stability using sufficient samples and multiple independent JVM runs**. Reports must clearly state whether they measure **GC pauses, concurrent cycles, application latency, or throughput**, along with JDK/GC mode/flags and environmental limits. When results vary widely or samples are insufficient, the most valuable conclusion may be **more measurement is needed**, rather than declaring a configuration "best" from a single run.
