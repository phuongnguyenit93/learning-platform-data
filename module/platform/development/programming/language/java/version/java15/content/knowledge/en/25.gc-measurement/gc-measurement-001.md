# Building Representative Workloads and p95, p99 Targets When Measuring GC in Java 15+

## 1. Why Is "Low GC Pause" Not Enough to Evaluate an Application?

When tuning a JVM, a dashboard may show a **maximum stop-the-world GC pause of only a few milliseconds**, while users still experience high **p95 or p99 request latency**. This is not a contradiction: the two measurements describe **two different sets of events**.

- **Request latency** measures how long a request takes to complete at a **defined boundary**: from client/edge/service ingress to response completion.
- **GC pause duration** measures how long the JVM **pauses application threads** during a stop-the-world phase.
- **GC cycle duration** can include substantial work that runs **concurrently** with the application; the entire cycle must not be equated with a pause.
- **p95/p99** are positions in a **sample distribution** (of requests or GC pause events); they are not maximum values or hard deadlines.

A **representative workload** is a load model that faithfully reflects request types, payload sizes, concurrent user count, object allocation rate, long-lived object ratio, cache/DB/RPC behavior, bursts, and resource saturation of the real system.

A service's **p95/p99 targets** must be grounded in user needs and **service-level objectives (SLOs)**, for example **95% of requests ≤50 ms** and **99% of requests ≤100 ms** within a defined window. The 50 and 100 ms thresholds in this article are **only examples**, not default numbers guaranteed by Java, G1, ZGC, or Shenandoah.

**Version scope:** measurement methods such as `System.nanoTime()`, Unified Logging `-Xlog`, Java Flight Recorder, and histograms/SLOs remain applicable from Java 15 through the **current JDK**. Avoid using obsolete GC logging flags or collector modes.

## 2. Define SLI Boundaries Before Choosing a Benchmark

A typical HTTP transaction:

~~~text
Client ─► Load Balancer ─► Queue ─► Java handler ─► DB / RPC
   ▲                                             │
   └────────── Response ◄──── Serialization ◄─────┘

Can be slow due to:
network, proxy, queue wait, CPU, lock, memory pressure,
GC pause, allocation stall, database, retry, timeout...
~~~

If you only measure at the entry/exit of the Java handler, you can **miss queueing at the proxy or executor before the handler**. If the SLO measures client-visible latency, you must account for the relevant intervals on the client/edge/network side.

| SLI or metric | Measurement boundary | Why is it needed? |
| --- | --- | --- |
| `client_round_trip_ms` | Client send to result received | Close to user experience |
| `edge_request_ms` | Edge receive to response returned | May include proxy/queue |
| `service_request_ms` | Service ingress to completion | Useful for service SLO |
| `worker_queue_wait_ms` | Enqueued to processing started | Identifies saturation |
| `downstream_call_ms` | DB/RPC call to completion | Isolates dependencies |
| `gc_stw_pause_ms` | Start to end of a GC pause | JVM metric, **distinct from requests** |
| `gc_cycle_ms` | GC cycle, including concurrent work | Do not treat as total STW |

**Do not add a GC pause on top of request spans if those spans already include the paused time**: that double-counts. For parallel RPCs, the sum of all span durations can exceed the actual end-to-end duration because they overlap.

When defining an SLI, you must specify: **start/end points, request types, which request statuses are included, how errors/timeouts are handled, units, and the measurement window**. This is a prerequisite for comparing GC/JDK builds fairly.

## 3. p95, p99, and the Budget for Slow Requests

For `N` latency values sorted in ascending order, the simple **nearest-rank** rule defines the position of percentile `p` as `ceil(p × N)`, 1-based index:

~~~text
N = 1000 sorted requests:
p50 = x[500]
p95 = x[950]
p99 = x[990]
p99.9 = x[999]
max = x[1000]
~~~

Many observability systems use histograms and **quantile interpolation**, so estimated values may differ from a nearest-rank calculation on raw data. Do not treat small discrepancies as errors when methods and buckets differ.

### Two Illustrative SLOs

| Objective | Out of 1,000 requests, at least | Allowed to exceed threshold at most |
| --- | ---: | ---: |
| **95% complete ≤50 ms** | 950 | 50 requests >50 ms |
| **99% complete ≤100 ms** | 990 | 10 requests >100 ms |

The same 250 ms request **exceeds both thresholds**. **Do not add the budgets 50 + 10 to claim there can be 60 independent slow requests.** If there is an availability SLO, the error budget for availability is a separate definition; do not arbitrarily exclude failed/timed-out requests from the latency denominator.

**Do not choose an SLO merely by copying the current p99.** You need to consult user expectations, workflow sensitivity, client-side experience, business impact, and service capacity. For example, generating a large report may have a different SLO than an interactive read API.

### Percentile Thresholds Are Not Max

Suppose request p99 = 60 ms; there can still be requests taking 500 ms—they fall into the slowest 1% or at `max`. Therefore, you should observe **p50/p95/p99**, max, request count, errors, timeouts, and outlier frequency, not just a single percentile number.

**Sample size matters:** p99.9 over 50 requests lacks resolution. Every dashboard must display the sample count and time window. A p99 computed from a handful of requests in one minute does not deserve to be treated as a statistically meaningful tail metric.

## 4. Build a Representative Request Mix from Production Data

Before measuring, collect authorized data from metrics/logs/traces:

| Attribute | How to obtain or model soundly | Risk if omitted |
| --- | --- | --- |
| **Request types** | Read/write/search/export/heavy ratio | Benchmarking only the fast path |
| **Payload size** | p50/p95/p99 distribution of input/output bytes | Missing large-payload cases |
| **Arrival rate** | Average/peak RPS, peak hours, bursts | Missing queueing and saturation |
| **Concurrency** | Active requests, worker count, connection pools | Confusing low load with real load |
| **Cache hit ratio** | Cache hit/miss and data size | Illusion about CPU/DB latency |
| **Downstream** | DB/RPC latency, retry/timeout, connection pool | Blaming GC wrongly |
| **Allocation rate** | Bytes/request, bytes/second, object churn | GC behaves differently from production |
| **Live set / object age** | Heap occupancy, cache/session retention | Missing old-generation pressure |
| **CPU/memory limits** | CPU quota, heap size, container RSS, cores | Collector trade-offs differ on other hosts |
| **Failures** | Error rate, timeout, cancel, reject | Artificially clean tail when errors are dropped |
| **User populations** | Tier/endpoint/tenant groups with sufficient counts | Aggregation hides critical routes |

**Example request mix for learning** (not ratios from a real application): 80% read, 15% write, 4% heavy, 0.9% slow dependency, and 0.1% outlier. The mix must be replaced with real data before drawing production conclusions.

You should not just run `new byte[1024]` continuously and call it a representative test: the long-lived object ratio, reference graph, allocation rate, and external activity can be completely different from the application.

### Include Full Distributions, Not Just Averages

If 99% of payloads are 1 KiB and 1% are 5 MiB, a benchmark using only the "average payload" may **never trigger the code path for large payloads**. The same applies to DB latency, allocation rate, and batch size.

You should preserve enough **rare but impactful paths**, such as checkout endpoints, exports, or cache-miss requests. However, do not skew the workload toward extreme edge cases if production does not exhibit that ratio; doing so makes the results unrepresentative.

## 5. Required Test Phases

A meaningful benchmark typically separates:

1. **Startup/warm-up:** JVM class loading, JIT compilation, cache/connection pools, and live set beginning to form.
2. **Steady-state:** normal arrival rate and request mix; observe GC cycles, allocation rate, and latency once metrics stabilize.
3. **Expected peak:** expected high traffic according to the traffic profile.
4. **Burst/spike:** rapid load increase used to inspect queue backlog, backpressure, and p99.
5. **Soak:** run long enough to detect live-set growth, memory leaks, promotion, fragmentation, and GC pressure.
6. **Recovery:** after the spike subsides, observe whether queues, GC CPU, latency, and error rates return to normal.
7. **Dependency degradation** (in an authorized environment): simulate slow DB/RPC or timeouts to see whether failure modes cause queue growth.

**There is no fixed warm-up/soak duration for every application.** You must verify that metrics have stabilized, enough GC events have actually occurred, caches are near expected utilization, and the duration is sufficient to collect reliable p99 samples.

If the SLO includes cold-start requests, measure startup **separately** rather than hiding it by unconditionally discarding warm-up; if the SLO is steady-state, you can separate warm-up data from the main evaluation phase, but you must still report it.

## 6. Open-Loop, Closed-Loop, and Coordinated Omission

### Closed-Loop

~~~text
send request A → wait for A to finish → send request B → wait for B to finish → ...
~~~

When the server slows down, the generator also sends fewer requests. As a result, it can **hide the delay of requests that would have arrived while the server was stalled**. This is a common form of **coordinated omission**.

### Open-Loop

~~~text
arrival schedule independent of completion time
  t0      t1      t2      t3      t4
  request request request request request
  (an unfinished request does not delay the next arrival)
~~~

Open-loop is generally appropriate for measuring systems with many independent request sources, but you must control **max in-flight requests**, queues, and rejected work so you do not overwhelm the test environment. Not every application requires a fixed interval; you can use a real/Poisson/burst arrival distribution collected from production.

**You must report all of the following:**

- `offered RPS`: number of requests intended to be sent to the service per second.
- `completed RPS`: number of requests completed per second.
- `in-flight / queue depth` and wait time.
- `rejected / dropped / timeout / cancelled`.
- `scheduled arrival vs actual submission` to detect if the generator itself is lagging.

If offered RPS rises while completed RPS stays flat, queues grow, and p99 degrades, do not look only at completed throughput and say the server is fine. Resource limits or a brief pause near saturation can cause prolonged queue consequences.

A scheduler idea (pseudocode, **not a complete load generator**):

~~~text
nextArrival = monotonicNow()
for each planned request:
    nextArrival += plannedInterArrival
    wait until nextArrival if not reached yet
    if in-flight limit reached: record rejection explicitly
    else: submit without waiting for previous request to complete
    record scheduledTime, sendTime, completionTime, status
~~~

The principle is **never silently drop delayed arrivals**, and do not let the load generator become the bottleneck. Do not assume closed-loop results reflect latency under a fixed arrival rate.

## 7. Group SLOs by Business Path

If a cached read API returns in 10 ms while a valid report export takes several seconds, a combined histogram can be meaningless for both groups.

You should group operations with similar expectations:

- Interactive read/search.
- Writes or transactions with durability requirements.
- Streaming/batch/export with separate SLOs.
- Endpoints with significantly different payload sizes or dependencies.
- Customer tier or region if needed and sample size is sufficient.

**Do not put raw user ID, request ID, session ID, or full URL labels** on histograms, as this creates high cardinality and can leak sensitive information. Use route templates/operation classes and a controlled label set.

Example SLO:

~~~text
SLI: service ingress → response completion
Population: interactive API requests
SLO window: rolling 28 days
Objective A: ≥95% requests ≤50 ms
Objective B: ≥99% requests ≤100 ms
Failures/timeouts: counted per SLI convention, not auto-excluded
Other route classes: separate SLOs if requirements differ
~~~

The rolling 28-day window is also only an example. A 5-minute dashboard helps investigate spikes, which **does not mean** a single 5-minute p99 bucket determines the 28-day SLO result.

## 8. Distinguish Request p95/p99 from GC Pause p95/p99

| Distribution | What is each sample? | How it is collected |
| --- | --- | --- |
| `request_latency_ms` | One request, per SLO boundary | Application/edge histogram/tracing |
| `gc_stw_pause_ms` | One GC stop-the-world pause event | JVM GC log / JFR `jdk.GCPhasePause` |
| `gc_cycle_duration_ms` | One full GC cycle (may be concurrent) | GC logs/JFR |
| `queue_wait_ms` | One request waiting in queue | Worker/executor/ingress instrumentation |

Suppose GC has 100 pauses with 90 events of 2 ms, 9 events of 6 ms, and 1 event of 12 ms. Then **GC pause p95 = 6 ms, p99 = 6 ms, max = 12 ms** by nearest-rank.

This **does not say** request p95 or p99 equals those numbers. A request can take 140 ms due to the DB even when the JVM only pauses for 6 ms. If the JVM is saturated, a short pause can contribute to a backlog that lasts **longer than the pause**.

**Do not infer causation merely because two graphs rise at the same time.** You need GC timelines, request traces, queue depth, CPU, and allocation stalls from the same instance/pod and matching window.

### `-XX:MaxGCPauseMillis` Is Not a Request SLO

With G1:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=100 -jar app.jar
~~~

`MaxGCPauseMillis` is a **soft GC ergonomics goal**, not a hard guarantee that every pause is ≤100 ms, nor is it a threshold for `request p99`. The actual numbers must be **measured** from the application and JVM.

## 9. Prepare the Environment to Compare Collectors

Before concluding that G1, ZGC, or Shenandoah is better:

1. Record `java -version`, vendor/build, OS, CPU architecture, and container/cgroup.
2. Fix request mix, payloads, offered load, cache state, and downstream behavior.
3. Keep heap `-Xms/-Xmx`, CPU quota, and memory limits equivalent when changing only the collector.
4. Collect GC STW pauses, GC CPU/cycles, allocation rate, live set, stalls, and OOMs.
5. Ensure sufficient warm-up, multiple runs/forks where appropriate, and report variance.
6. Check offered/completed RPS, queues, and errors/timeouts to avoid latency improvements caused by **dropping requests**.
7. Do not change JDK + collector + heap + thread pool + SQL index at the same time and claim the collector caused the difference.
8. Compare across steady, peak, burst, and soak scenarios; do not test only a light load.

Illustrative collector selection commands (use only **one** configuration per run; replace `app.jar` with the real application):

~~~bash
java -XX:+UseG1GC -Xms2g -Xmx2g -jar app.jar
java -XX:+UseZGC -Xms2g -Xmx2g -jar app.jar
java -XX:+UseShenandoahGC -Xms2g -Xmx2g -jar app.jar
~~~

**2 GiB is only an example assumption**, not a heap size suitable for every application. Shenandoah availability depends on the build/vendor. On JDK 24+, non-generational ZGC mode has been removed (JEP 490); avoid copying obsolete `ZGenerational` flags. Check runtime documentation before using modern collectors/modes.

**Trade-off:** a low-STW collector may use extra CPU or headroom and affect throughput. Evaluate effectiveness using **request SLO + errors + throughput + resources**, not just max pause.

## 10. Collect GC Pauses Using Unified JVM Logging

For current JDKs, use Unified Logging:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Here `gc*` logs the GC tag group, `safepoint` helps isolate safepoint-induced pauses, and `time` and `uptime` provide timestamps for correlation.

**Reading the logs properly:**

- GC lines formatted as **`Pause ... ms`** describe collector STW pauses.
- **`Concurrent ...`** lines do not mean the JVM paused the application for the entire phase.
- `GC cycle duration`, total pause time, and max pause time are different quantities.
- Allocation failures, heap pressure, concurrent GC CPU, and safepoints can help explain tail latency.
- Correlate logs to the exact **service instance/pod/PID**; do not compare one JVM's GC log against cluster-wide request p99 and attribute causation.

Do not recommend legacy GC logging flags such as `-Xloggc` or `-XX:+PrintGCDetails` for modern JDKs; the current mechanism is `-Xlog`. In production, choose appropriate log levels, file rotation, and retention; `gc*` can produce large volumes of data.

**Do not call `System.gc()` in main load tests to "force GC".** Explicit GC is a request to the JVM whose behavior varies by collector and flags; it can create unrealistic patterns. To trigger representative GC, use **allocation rate, object lifetime, live set, and duration** matching the real workload.

## 11. Java Flight Recorder (JFR) and Timestamp Correlation

Example JFR recording:

~~~bash
java -XX:StartFlightRecording=filename=load-test.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

Once the file exists:

~~~bash
jfr print --events jdk.GCPhasePause load-test.jfr
~~~

`jdk.GCPhasePause` events provide information such as `startTime`, `duration`, `gcId`, and phase name when recorded. Per Oracle documentation, inspect **pause duration / sum of pauses** properly, without equating them to the entire concurrent GC cycle.

JFR can also help inspect CPU, threads, allocations, and other runtime events depending on configuration. **It does not automatically know which business request was slow** unless the system instruments requests/traces; you must combine tracing with the GC timeline.

Notes:

- Seeing no events in a short recording may mean there were no pauses in the window, the event was not enabled, or the recording did not cover the incident.
- `settings=profile` has overhead; choose an appropriate recording level and duration.
- Compare events from the exact same **JVM instance**, using aligned timestamps/time zones and accounting for clock skew.
- `GarbageCollectorMXBean.getCollectionCount()/getCollectionTime()` are useful at an aggregate level, but **do not return p99 of individual pause events** with timestamps. Do not divide collection time by count and call it "GC p99".

## 12. Use Request Histograms to Measure SLOs Properly

Systems like Prometheus offer **classic** or **native** histograms. The example below assumes the service exposes a classic metric:

~~~text
http_server_request_duration_seconds_bucket{route="/checkout",le="0.05"}
http_server_request_duration_seconds_bucket{route="/checkout",le="0.10"}
...
http_server_request_duration_seconds_count{route="/checkout"}
~~~

Metric names and labels are **hypothetical for illustration**, not default metrics present in every framework. The unit here is **seconds**: 50 ms equals 0.05 s; 100 ms equals 0.10 s.

### Estimating 5-Minute p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{route="/checkout"}[5m])
  )
)
~~~

### Estimating 5-Minute p99

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{route="/checkout"}[5m])
  )
)
~~~

This is PromQL over a **classic histogram**. `histogram_quantile` interpolates across buckets, so it only provides an **estimate**, not the exact nearest-rank of raw request durations. Choose denser buckets around SLO thresholds. For **native histograms**, syntax and aggregation differ; consult Prometheus documentation for the histogram type in use.

### Directly Checking the Ratio of Requests ≤50 ms

If the exact `le="0.05"` bucket exists:

~~~promql
sum(rate(http_server_request_duration_seconds_bucket{route="/checkout",le="0.05"}[5m]))
/
sum(rate(http_server_request_duration_seconds_count{route="/checkout"}[5m]))
~~~

This is the ratio of observations falling into the ≤50 ms bucket, provided the metrics and filters cover the same population. This **good-event ratio** form is often clearer when tracking SLOs like "95% of requests ≤50 ms". For long-term SLOs, compute over the **entire defined window**, not just a single 5-minute bucket.

**Do not average per-pod p99 values to get a service-wide p99.** Percentiles are not additive like means. With classic histograms, aggregate compatible buckets with `sum by (le)` first, then compute the quantile. If there are distinct routes/tiers, preserve the required grouping labels.

**Do not drop failed/timed-out requests from the denominator just to make dashboards look good.** Rules for recording errors, cancellations, dropped requests, and deadlines are part of the SLI contract.

## 13. Complete Java Example: Request Mix, Two Loads, and p95/p99

The program below uses **reproducible synthetic samples** to illustrate how to build a request mix and determine "SLO met / not met". **It does not generate HTTP traffic, sleep to simulate requests, or measure real GC.** As a result, stdout is **deterministic** across machines; when evaluating real GC, you need the load generator and JVM telemetry described above.

### 1,000-Request Model

| Type | Samples | Queue + CPU + Dependency + Network | Baseline latency |
| --- | ---: | --- | ---: |
| Read | 800 | 1 + 3 + 5 + 5 ms | 14 ms |
| Write | 150 | 3 + 8 + 18 + 6 ms | 35 ms |
| Heavy | 40 | 5 + 20 + 25 + 10 ms | 60 ms |
| Slow dependency | 9 | 10 + 10 + 100 + 20 ms | 140 ms |
| Queue outlier | 1 | 300 + 40 + 140 + 20 ms | 500 ms |

**Baseline:** baseline latencies. **Burst:** adds **80 ms of simulated queue time** to the last 100 requests to illustrate tail impact. This is not a mandatory physical RPS model; in a real benchmark, queue time must be measured from real timestamps.

An independent set of **100 simulated GC pause events**: 90 events at 2 ms, 9 events at 6 ms, and 1 event at 12 ms. **There is no timestamp link to requests**; the goal is simply to distinguish the two distributions.

### `RepresentativeWorkloadSloDemo.java` Code

Save as UTF-8:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

public class RepresentativeWorkloadSloDemo {
    static final class Sample {
        final String kind;
        final int queueMs, cpuMs, dependencyMs, networkMs;

        Sample(String kind, int queueMs, int cpuMs,
               int dependencyMs, int networkMs) {
            this.kind = kind;
            this.queueMs = queueMs;
            this.cpuMs = cpuMs;
            this.dependencyMs = dependencyMs;
            this.networkMs = networkMs;
        }

        int latencyMs(int extraQueueMs) {
            return queueMs + cpuMs + dependencyMs + networkMs + extraQueueMs;
        }
    }

    static void add(List<Sample> samples, String kind, int n,
                    int queue, int cpu, int dependency, int network) {
        for (int i = 0; i < n; i++) {
            samples.add(new Sample(kind, queue, cpu, dependency, network));
        }
    }

    static int percentile(List<Integer> sorted, int basisPoints) {
        if (sorted.isEmpty() || basisPoints < 1 || basisPoints > 10000) {
            throw new IllegalArgumentException("invalid percentile");
        }
        int rank = (int) (((long) sorted.size() * basisPoints + 9999) / 10000);
        return sorted.get(rank - 1);
    }

    static List<Integer> latencies(List<Sample> samples, boolean burst) {
        List<Integer> values = new ArrayList<>();
        for (int i = 0; i < samples.size(); i++) {
            int extraQueue = burst && i >= 900 ? 80 : 0;
            values.add(samples.get(i).latencyMs(extraQueue));
        }
        Collections.sort(values);
        return values;
    }

    static int atMost(List<Integer> sorted, int thresholdMs) {
        int count = 0;
        for (int latency : sorted) {
            if (latency <= thresholdMs) count++;
        }
        return count;
    }

    static String mean(List<Integer> sorted) {
        long sum = 0;
        for (int value : sorted) sum += value;
        return String.format(Locale.ROOT, "%.2f",
                (double) sum / sorted.size());
    }

    static void printScenario(String name, List<Integer> sorted) {
        int p95 = percentile(sorted, 9500);
        int p99 = percentile(sorted, 9900);
        System.out.println(name + ".p50Ms=" + percentile(sorted, 5000));
        System.out.println(name + ".p95Ms=" + p95);
        System.out.println(name + ".p99Ms=" + p99);
        System.out.println(name + ".p999Ms=" + percentile(sorted, 9990));
        System.out.println(name + ".maxMs=" + sorted.get(sorted.size() - 1));
        System.out.println(name + ".meanMs=" + mean(sorted));
        System.out.println(name + ".countAtMost50Ms=" + atMost(sorted, 50));
        System.out.println(name + ".countAtMost100Ms=" + atMost(sorted, 100));
        System.out.println(name + ".p95GoalMet=" + (p95 <= 50));
        System.out.println(name + ".p99GoalMet=" + (p99 <= 100));
    }

    public static void main(String[] args) {
        List<Sample> samples = new ArrayList<>();
        add(samples, "read", 800, 1, 3, 5, 5);
        add(samples, "write", 150, 3, 8, 18, 6);
        add(samples, "heavy", 40, 5, 20, 25, 10);
        add(samples, "slow-dependency", 9, 10, 10, 100, 20);
        add(samples, "queue-outlier", 1, 300, 40, 140, 20);

        List<Integer> baseline = latencies(samples, false);
        List<Integer> burst = latencies(samples, true);

        List<Integer> gcPauses = new ArrayList<>();
        for (int i = 0; i < 90; i++) gcPauses.add(2);
        for (int i = 0; i < 9; i++) gcPauses.add(6);
        gcPauses.add(12);
        Collections.sort(gcPauses);

        System.out.println("requests=" + samples.size());
        System.out.println("mix=read:800,write:150,heavy:40,slow:9,outlier:1");
        printScenario("baseline", baseline);
        printScenario("burst", burst);
        System.out.println("gcPauseEvents=" + gcPauses.size());
        System.out.println("gcPause.p95Ms=" + percentile(gcPauses, 9500));
        System.out.println("gcPause.p99Ms=" + percentile(gcPauses, 9900));
        System.out.println("gcPause.maxMs=" + gcPauses.get(gcPauses.size() - 1));
        System.out.println("checks=" + (
                samples.size() == 1000
                && percentile(baseline, 5000) == 14
                && percentile(baseline, 9500) == 35
                && percentile(baseline, 9900) == 60
                && percentile(baseline, 9990) == 140
                && baseline.get(999) == 500
                && "20.61".equals(mean(baseline))
                && atMost(baseline, 50) == 950
                && atMost(baseline, 100) == 990
                && percentile(burst, 9500) == 115
                && percentile(burst, 9900) == 140
                && percentile(burst, 9990) == 220
                && burst.get(999) == 580
                && "28.61".equals(mean(burst))
                && atMost(burst, 50) == 900
                && atMost(burst, 100) == 900
                && gcPauses.size() == 100
                && percentile(gcPauses, 9500) == 6
                && percentile(gcPauses, 9900) == 6
                && gcPauses.get(99) == 12));
    }
}
~~~

### Compile and Run

~~~bash
javac --release 17 -encoding UTF-8 RepresentativeWorkloadSloDemo.java
java RepresentativeWorkloadSloDemo
~~~

The code uses APIs available since Java 15. Compiled successfully with **`javac --release 15` and `javac --release 17`**, run on **JDK 24**. Actual stdout:

~~~text
requests=1000
mix=read:800,write:150,heavy:40,slow:9,outlier:1
baseline.p50Ms=14
baseline.p95Ms=35
baseline.p99Ms=60
baseline.p999Ms=140
baseline.maxMs=500
baseline.meanMs=20.61
baseline.countAtMost50Ms=950
baseline.countAtMost100Ms=990
baseline.p95GoalMet=true
baseline.p99GoalMet=true
burst.p50Ms=14
burst.p95Ms=115
burst.p99Ms=140
burst.p999Ms=220
burst.maxMs=580
burst.meanMs=28.61
burst.countAtMost50Ms=900
burst.countAtMost100Ms=900
burst.p95GoalMet=false
burst.p99GoalMet=false
gcPauseEvents=100
gcPause.p95Ms=6
gcPause.p99Ms=6
gcPause.maxMs=12
checks=true
~~~

### Interpreting the Results

- **`baseline.p95Ms=35`, `baseline.p99Ms=60`:** both meet the sample SLO targets (50/100 ms).
- **`baseline.countAtMost50Ms=950`, `baseline.countAtMost100Ms=990`:** exactly 95% and 99% of requests fall within the two thresholds.
- **`baseline.maxMs=500`:** meeting the p99 goal **does not mean** every request is fast.
- **`burst.p50Ms=14`:** the median stays unchanged because the fastest half still dominates.
- **`burst.p95Ms=115`, `burst.p99Ms=140`:** additional queue wait causes both targets to be violated.
- **`burst.countAtMost50Ms=900`, `burst.countAtMost100Ms=900`:** only 90% of requests meet the two thresholds.
- **`gcPause.p99Ms=6`, `gcPause.maxMs=12`:** these two numbers describe only **100 sample GC events**, and do not by themselves explain request latency.
- **`checks=true`:** verifies all calculations and expected results of the demo.

**Important limitation:** do not use these synthetic numbers to conclude whether GC on a machine is fast or slow. There are no real HTTP requests, no real CPU or GC measurements, and no arrival scheduling. The demo aims to clarify **workload design and reading p95/p99** before organizing an actual benchmark.

## 14. Turning the Model into a Real Load Test

### 14.1. A Reviewable Workload Specification

~~~yaml
# Example plan description, NOT a directly runnable format for k6/JMeter/Gatling.
test_name: representative-java-gc-load
population: interactive-api
request_mix:
  read: 80%
  write: 15%
  heavy: 4%
  slow_dependency: 0.9%
  rare_outlier: 0.1%
arrival_model: open-loop-with-bursts
phases:
  - warmup
  - baseline_steady
  - expected_peak
  - burst_and_recovery
  - soak
metrics:
  - offered_rps
  - completed_rps
  - response_duration_histogram
  - errors_timeouts_rejections
  - queue_wait
  - allocation_rate_and_live_set
  - gc_stw_pause_events
  - gc_concurrent_cpu_and_stalls
  - cpu_memory_limits
illustrative_objectives:
  min_percent_within_50ms: 95
  min_percent_within_100ms: 99
~~~

In actual implementation, replace the percentages above with production data, include payload and cache hit/miss variations, and translate the configuration into the **exact syntax of your load-testing tool**. Do not assume the conceptual YAML above is runnable.

### 14.2. Instrumenting a Java Request at the Right Time

Measuring a synchronous handler with `System.nanoTime()`:

~~~java
long startNs = System.nanoTime();
try {
    // Synchronous application work.
    processRequest();
} finally {
    long elapsedNs = System.nanoTime() - startNs;
    // Record into a histogram with explicit units, not just print to console.
}
~~~

This is a **non-standalone illustration**: `processRequest()` and the reporter must be defined by the application. For async/reactive requests, do not record when submitting the task to a queue and call it end-to-end; record **at response completion** per the SLI.

`System.nanoTime()` is suitable for computing elapsed duration within the same JVM, but **do not** use its absolute value to align timestamps across multiple JVMs. When correlating GC and requests, use synchronized wall timestamps and trace/instance metadata.

### 14.3. Bringing Allocation Rate and Live Set into the Test

Measuring GC requires more than RPS:

- Bytes allocated/request and allocated bytes/second.
- Object survival ratio across GC, live-set occupancy, cache/session size.
- Ratio of short-lived objects to long-lived objects; cross-generation references.
- Container CPU quota and memory limit.
- GC cycles, STW pauses, allocation stalls, concurrent GC CPU, and OOMs.
- Soak duration long enough to observe cache growth and heap behavior.

A workload consisting only of a loop allocating and immediately discarding objects may trigger many young GCs, yet **not be representative** of an application with long-lived caches or DB-bound traffic. Conversely, a workload that allocates almost nothing may not trigger enough GC to compare collectors.

### 14.4. Ensuring Test Reproducibility

Record the JDK build, GC flags, heap, cgroup CPU/memory, database version, dataset, traffic seed, generator version, time window, and trial count. If using traffic replay, handle sensitive data safely and obtain authorization from the system owner.

If the generator becomes CPU-bottlenecked, actual emitted requests will not follow planned arrivals; inspect scheduling drift and offered/completed RPS before trusting p99.

## 15. A/B Evaluation Beyond a Single Number

When comparing a heap/GC/JDK change, publish a report covering:

| Category | Required metrics |
| --- | --- |
| **Workload** | Mix, payload, arrivals, offered/completed RPS, active requests |
| **Latency** | p50, p95, p99, p99.9 when sample size suffices, max, and histogram |
| **Reliability** | Success/error/timeout/reject/cancel, retry rate |
| **GC** | Pause event p95/p99/max, pause frequency, GC cycles, stalls |
| **Heap** | Live set, allocation rate, committed/used heap, OOM |
| **Resources** | CPU utilization, throttling, RSS, memory headroom |
| **Correlations** | Request trace/queue depth and GC timestamps on the same JVM |
| **Conditions** | JDK/OS/container, GC mode, heap, build, and test phase |

Draw conclusions strictly aligned with the hypothesis. If ZGC reduces max STW pause but increases GC CPU, worsening queue wait and request p99 in a CPU-limited environment, it cannot be called an SLO improvement. If G1 has slightly longer pauses yet delivers better request p99/throughput/errors for your requirements, it can still be the appropriate choice. **No single collector is optimal for every workload.**

Do not use a single short measurement as absolute proof: warm-up, JIT, caches, OS scheduler, and downstream variance can introduce major noise. Repeat trials and report variability instead of picking the best-looking single run.

## 16. Common Misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "GC pause p99 equals request p99" | Different sample sets and measurement boundaries |
| "GC max 6 ms means the API must finish ≤6 ms" | Requests also incur queue, CPU, DB, network, and retries |
| "p99=60 ms means every request is ≤60 ms" | The slowest 1% of requests can be much larger |
| "Average load alone is representative" | Must include bursts, peaks, live set, and payload mix |
| "Closed-loop automatically measures tail under fixed RPS" | Risks coordinated omission |
| "p95 and p99 SLO error budgets can be added" | Slow requests can violate both thresholds |
| "Averaging p99 across pods yields cluster p99" | Must aggregate compatible histograms/distributions |
| "`MaxGCPauseMillis=50` guarantees 50 ms request p99" | It is a pause-time **goal**, not a response SLO |
| "A 300 ms GC cycle means 300 ms JVM STW" | Cycles include concurrent phases |
| "Few events in GC log means the collector is always fast" | Sample size may be insufficient |
| "Raw p99 over 10 requests is reliable" | Insufficient tail resolution |
| "Dropping timed-out requests from histograms is fine" | Hides bad experience and skews the denominator |
| "Calling `System.gc()` creates a real GC workload" | Explicit GC can distort the workload |
| "Lower p99 alone means better" | Errors or drops may rise, or throughput may fall |
| "Using legacy `ZGenerational` flag on JDK 24+" | Non-generational mode has been removed |
| "Slowness coinciding with GC proves GC caused it" | Correlation is insufficient; check traces/timelines/queues |

## 17. Benchmark and SLO Implementation Checklist

- [ ] Precisely define request population, boundaries, window, and error/timeout counting rules.
- [ ] Derive p95/p99 SLOs from user needs, not by copying JVM defaults.
- [ ] Include representative request mix, payloads, downstream behavior, and cache hit/miss ratios.
- [ ] Match realistic allocation rate, live set, and object lifetimes.
- [ ] Record offered RPS, completed RPS, queue depth, concurrency, and arrival model.
- [ ] Include warm-up, steady, peak, burst, recovery, and soak phases as needed.
- [ ] Verify the generator is not bottlenecked and does not drop arrivals via coordinated omission.
- [ ] Collect request p95/p99 histograms with sufficient sample sizes; retain errors/timeouts/rejections.
- [ ] Collect GC `-Xlog:gc*,safepoint` or JFR `jdk.GCPhasePause`.
- [ ] Distinguish STW pauses from concurrent GC cycles and allocation stalls.
- [ ] Correlate request outliers with GC/CPU/queue/downstream data on the same instance and time window.
- [ ] Compare runs under controlled JDK/GC/heap/quota/workload conditions.
- [ ] Do not rely solely on `-XX:MaxGCPauseMillis` to claim SLO compliance.
- [ ] Do not benchmark using `System.gc()` as the main workload.
- [ ] Publish throughput, CPU/RAM, errors, sampling/window details, and bounded conclusions.

## 18. Self-Check Questions

**Question 1.** GC p99 pause is 5 ms, while request p99 is 130 ms. Is this a contradiction?  
**No.** The two metrics measure different events; requests are also affected by queueing, downstream dependencies, CPU, and other factors.

**Question 2.** Out of 1,000 requests, how many requests >50 ms at most are allowed by the goal "95% ≤50 ms"?  
**50**, provided the population and `≤` convention match the definition.

**Question 3.** Can you add the budgets of 50 requests >50 ms and 10 requests >100 ms to get 60?  
**No**, because requests >100 ms are also part of the >50 ms set.

**Question 4.** Why did p50 remain at 14 ms while p95 rose from 35 to 115 ms in the demo?  
Because queue time increased only for a subset of requests; the median representing the faster half was not yet affected.

**Question 5.** Are four GC pauses enough to estimate a stable GC p99?  
**No.** You need enough events and observation duration; report the count/window so readers can evaluate it.

**Question 6.** Why can a closed-loop load generator make p99 look good?  
It automatically reduces arrivals when the server slows down, omitting requests that would have arrived during congestion (coordinated omission).

**Question 7.** If request p99 drops while errors/timeouts increase, can you conclude optimization succeeded?  
**No**; you must evaluate reliability/throughput alongside the latency SLI denominator.

**Question 8.** Why should you not average per-pod p99 values to obtain cluster p99?  
Percentiles cannot be aggregated by averaging; you must merge histograms/distributions.

**Question 9.** When p99 is high, is changing the collector necessarily the first diagnostic step?  
**No.** Check scope/window, queues, downstream dependencies, CPU, request traces, and GC timestamps before choosing a change.

## 19. Current References

- Oracle Java SE 26 — **Troubleshoot Performance Issues Using Flight Recorder**: `jdk.GCPhasePause`, duration, sum of pauses, and principles for reading GC events. https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html
- Oracle Java SE 25 — **The java Command**, `-Xlog` and `StartFlightRecording`. https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- Oracle Java SE 25 — **G1 GC Tuning**, pause-time goal, heap/throughput trade-offs. https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html
- OpenJDK JEP 377 (ZGC Production) and JEP 379 (Shenandoah Production), Java 15. https://openjdk.org/jeps/377 ; https://openjdk.org/jeps/379
- OpenJDK JEP 490 — **Remove the Non-Generational ZGC Mode**, JDK 24. https://openjdk.org/jeps/490
- Google SRE Workbook — **Implementing SLOs**: latency good events, thresholds, windows, and grouped SLOs. https://sre.google/workbook/implementing-slos/
- Prometheus — **Histograms and Summaries**: rules for using histograms and aggregating distributions. https://prometheus.io/docs/practices/histograms/
- Prometheus — **histogram_quantile**: classic/native histogram syntax and quantile estimation. https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile
