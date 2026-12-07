# Analyzing JVM Memory, GC Activity, and Thread Pool Pressure

A Java application can respond slowly over HTTP even when average CPU is not high. Sometimes the **heap is nearly full**, the Garbage Collector (GC) runs frequently, worker threads are blocked on locks, or executor queues back up because a thread pool has hit its limit. No single signal in isolation diagnoses the issue: high used heap **is not automatically** a memory leak; many threads in `WAITING` **is not automatically** a deadlock; rising total GC time **is not automatically** a sign that current pauses are lengthening.

Within the **Operational Queries** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, this lesson builds practical PromQL queries to **jointly analyze JVM memory, GC activity, and thread pool pressure**. Using data scraped via Prometheus/Micrometer, you will learn how to read Gauges and Counters properly, aggregate by `job`/`instance`, design Grafana dashboards, and know when to escalate to JFR, thread dumps, or heap dumps.

**The goal is not to turn one number into a "root cause."** The goal is to use time series to triage hypotheses, pinpoint the specific JVM, pool, or thread group under pressure, and correlate signals with latency, throughput, request errors, deployments, and JVM configuration.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Verify which JVM metrics an exporter/Micrometer actually emits rather than guessing names.
2. Explain the difference between **heap used, committed, and max**, and why you must not blindly sum all `jvm_memory_max_bytes`.
3. Use PromQL to track **heap utilization**, individual memory pools, non-heap, and direct buffers.
4. Compute **GC pause events/s**, **mean GC pause**, and **pause time fraction** over a window, distinguishing them from p95 pause.
5. Analyze allocation rates, promotion rates, and live data size when collectors and instrumentation support them.
6. Monitor **live/daemon/peak threads**, JVM thread states, and executor/Tomcat thread pool saturation.
7. Distinguish **resource pressure** from **scrape data loss**, labeling issues, Counter resets, and insufficient samples for `rate()`.
8. Write conditional recording/alerting rules and a runbook covering heap, GC, and thread pressure.
9. Choose verification tools when Prometheus reveals **symptoms** without sufficient proof of root cause.

## 2. Three Signal Groups to Inspect Together

| Group | Operational question | Common metrics |
|---|---|---|
| **Memory** | Is heap approaching committed space? Which pool is growing? How are non-heap and direct buffers? | `jvm_memory_used_bytes`, `jvm_memory_committed_bytes`, `jvm_memory_max_bytes`, `jvm_buffer_memory_used_bytes` |
| **GC** | How many GCs per second, how long are pauses, and are they rising alongside allocation pressure? | `jvm_gc_pause_seconds_count`, `jvm_gc_pause_seconds_sum`, `jvm_gc_memory_allocated_bytes_total`, `jvm_gc_memory_promoted_bytes_total` |
| **Threads/pools** | How many threads exist, are many `BLOCKED`, are executors out of workers with growing queues? | `jvm_threads_live_threads`, `jvm_threads_states_threads`, `executor_*` or `tomcat_threads_*` metrics |

These names are **common conventions in Micrometer/Spring Boot**; there is no guarantee every app exposes all of them. Names, `id`/`area`/`action`/`cause`/`name` labels, units, Counter semantics, and histogram publishing depend on **Micrometer version, Prometheus registry, Java/JDK, collector, and app configuration**.

**Verification rule:** start from the exporter endpoint and live Prometheus tables before deploying queries. A dashboard showing "no data" because a metric does not exist must never be read as zero GC or zero thread contention.

## 3. Collection Pipeline: From JVM to TSDB

```mermaid
flowchart LR
    JVM["JVM MXBeans / GC / Executor"] --> MIC["Micrometer / JVM binders"]
    MIC --> ACT["/actuator/prometheus"]
    ACT --> SCR["Prometheus scrape"]
    SCR --> REL["Target & metric relabeling"]
    REL --> TSDB["TSDB: series by job/instance/labels"]
    TSDB --> PQL["PromQL: rate, sum, ratio, trend"]
    PQL --> DASH["Grafana & alerts"]
    PQL --> INVEST["JFR / jcmd / profiling"]
```

Illustrative Spring Boot configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: checkout
```

The application needs Spring Boot Actuator and a compatible **Prometheus registry** (e.g., `micrometer-registry-prometheus`). Property names and auto-configuration details vary by version. Exposing the Prometheus endpoint **does not mean opening it to the public Internet**: restrict access via private networks, authentication policies, or an appropriate proxy.

Example scrape job:

```yaml
scrape_configs:
  - job_name: spring-boot-jvm
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          environment: production
```

This config is **for lab use** and lacks production discovery/TLS/auth. With Kubernetes/Service Discovery, target selection and labels belong in discovery/relabeling. Each Java process needs a clear `job` + `instance` identity so aggregations do not merge separate JVMs.

### 3.1. Inspecting the endpoint and metric types

```bash
# Substitute host, port, and path for your deployment.
curl -fsS http://localhost:8080/actuator/prometheus
```

Look for patterns like:

```text
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",id="G1 Old Gen"} 1.23456789e+08
# TYPE jvm_gc_pause_seconds summary
jvm_gc_pause_seconds_count{action="end of minor GC",cause="G1 Evacuation Pause"} 100
jvm_gc_pause_seconds_sum{action="end of minor GC",cause="G1 Evacuation Pause"} 1.45
# TYPE jvm_threads_live_threads gauge
jvm_threads_live_threads 84
```

This is an **illustrative sample**, not a single mandatory output format. Even `jvm_gc_pause_seconds` can vary in `# TYPE` and whether quantiles or buckets appear depending on config. To analyze GC pauses via `_sum`/`_count`, you only need those series to exist with valid Counter semantics.

### 3.2. Preflight checks in Prometheus

```promql
# Is Prometheus scraping targets successfully right now?
up{job="spring-boot-jvm"}
```

```promql
# Which memory pools/labels are being exported?
jvm_memory_used_bytes{job="spring-boot-jvm"}
```

```promql
# Which GC pause causes exist?
jvm_gc_pause_seconds_count{job="spring-boot-jvm"}
```

```promql
# What thread state label values actually exist?
jvm_threads_states_threads{job="spring-boot-jvm"}
```

If `up=1` yet a metric is absent, **you cannot conclude "no issues."** A binder may be disabled, metric names may differ by version, libraries may be incompatible, or `metric_relabel_configs` dropped samples. Inspect the raw endpoint, Targets, labels, and metric types first.

## 4. JVM Memory: Heap, Non-Heap, and Native Memory Differ

The JVM manages multiple memory regions. Three common per-pool values:

| Metric | Type | Meaning |
|---|---|---|
| `jvm_memory_used_bytes{area="heap",id="..."}` | Gauge | Bytes **currently used** in the pool at scrape time |
| `jvm_memory_committed_bytes{area="heap",id="..."}` | Gauge | Bytes the JVM has **committed/allocated** for the pool |
| `jvm_memory_max_bytes{area="heap",id="..."}` | Gauge | Maximum limit per pool **if known by the JVM**; may be `-1` if undefined |
| `jvm_memory_used_bytes{area="nonheap",id="..."}` | Gauge | Non-heap pools like Metaspace, Code Cache, depending on JVM |
| `jvm_buffer_memory_used_bytes{id="direct"}` | Gauge | Estimated memory in direct buffer pools, if supported by binder and pool |

**Heap** holds Java objects managed by GC. **Non-heap** can include Metaspace, code cache, and compressed class space; **native memory** further includes thread stacks, JNI allocations, `malloc`, direct buffers, and JVM internals—these native areas are **not necessarily reflected in `jvm_memory_used_bytes{area="nonheap"}`**.

A process with low heap used yet very high RSS (resident set size) may be consuming native memory, direct buffers, or memory held by the container runtime/allocator. Never claim a heap leak from a single heap panel alone.

### 4.1. Why not sum `used/max` across all memory pools unconditionally?

Pool `id` names vary by GC and JDK: G1 uses `G1 Eden Space`, `G1 Survivor Space`, `G1 Old Gen`; other collectors lay out pools differently. Some pools report `max=-1` because **no separate per-pool cap is defined**. If you write:

```promql
# ERROR-PRONE: max sum may include -1 or fail to represent -Xmx.
sum by (job, instance) (
  jvm_memory_max_bytes{area="heap"}
)
```

the summed `max` does not necessarily equal JVM `-Xmx`. Likewise, filtering only pools with `max>0` while summing **used across all pools** breaks scope alignment between numerator and denominator.

**Rule:** prefer `used/committed` to measure occupancy of **JVM-committed space**, and use a **trusted JVM-level heap ceiling** (from `-Xmx`/container-aware MXBean or a verified dedicated metric) for utilization against heap max. Never equate the two ratios.

## 5. PromQL for Heap Used and Committed

### 5.1. Total heap used per JVM

```promql
sum by (job, instance) (
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
```

Per-pool metrics sum into total used heap for one JVM. Units are **bytes**. If the same JVM is scraped by multiple jobs or pools are duplicated by instrumentation, totals double-count; inspect label sets first.

### 5.2. Total heap committed

```promql
sum by (job, instance) (
  jvm_memory_committed_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
```

`committed` reflects memory reserved/committed by the JVM for heap pools as reported by `MemoryPoolMXBean`; **it does not mean all committed bytes hold live objects**.

### 5.3. Heap used / committed (%)

```promql
100 *
sum by (job, instance) (
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
/
sum by (job, instance) (
  jvm_memory_committed_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
```

If a JVM uses 2.4 GiB out of 3 GiB committed, the result is **80% used/committed**. This answers "how full is the currently committed heap?", **not** "has the JVM used 80% of `-Xmx`?" The JVM can still commit more heap as workload grows.

**Note:** if the denominator is 0 or series are missing, division returns `NaN`/`Inf` or an empty vector. Never convert those into zero and label the JVM healthy.

### 5.4. Inspecting individual memory pools

```promql
topk(
  10,
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="heap"
  }
)
```

In Grafana, a legend like `job / instance / id` distinguishes pools. Remember that **Eden filling rapidly and dropping after young GC is completely normal**; Old Gen climbing steadily across reclaim cycles is what warrants closer attention. Do not compare pools with very different roles using a single raw byte threshold without understanding what each pool does.

### 5.5. When is pool max meaningful?

```promql
# Inspect only pools reporting a positive max value.
jvm_memory_max_bytes{
  job="spring-boot-jvm",
  area="heap"
} > 0
```

A value of `-1` means **undefined**, not "1 byte left" or a Counter reset. When you have a verified JVM-wide heap max source, use it to measure **used / Xmx** and document the ceiling source on the dashboard. When only unreliable pool-level max values exist, avoid formulas that look neat but divide by the wrong denominator.

## 6. Reading Heap Graph Shapes: Allocation, Reclaim, and Leaks

### 6.1. Common sawtooth pattern

```text
heap used
  ^
  |          /|         /|         /|
  |         / |        / |        / |
  |        /  |       /  |       /  |
  |_______/   |______/   |______/   |______> time
       allocate  GC   allocate GC   allocate GC
```

In typical workloads, continuous object allocation pushes `used` upward; after GC, unreferenced objects are reclaimed and `used` drops. A **sawtooth** shape alone does not prove abnormal GC.

### 6.2. Post-GC baseline climbing over time

If heap used **after comparable collections** keeps climbing, possible causes include:

- Caches holding references too long or lacking eviction policies.
- Internal queues growing and retaining objects in memory.
- `ThreadLocal` or session maps holding per-request data.
- Batch jobs retaining intermediate structures.
- Valid workload growth or slow scaling—**not necessarily** a leak.

Supporting signals:

```promql
# Example: G1 Old Gen pool; run ONLY if the id label actually exists.
jvm_memory_used_bytes{
  job="spring-boot-jvm",
  area="heap",
  id="G1 Old Gen"
}
```

```promql
# Live data size measured after suitable GC cycles, if exported by the binder.
jvm_gc_live_data_size_bytes{job="spring-boot-jvm"}
```

`jvm_gc_live_data_size_bytes` may update only after **certain GC types/cycles**; do not expect a fresh sample every 15 seconds or treat `deriv` over a few points as proof of a memory leak.

### 6.3. Gauges do not use `rate()` like Counters

`jvm_memory_used_bytes` is a Gauge that goes both up **and down**. Do not write:

```promql
# DO NOT use for "allocation rate": this is a Gauge.
rate(jvm_memory_used_bytes{area="heap"}[5m])
```

`rate` assumes Counter resets; when GC drops a Gauge, `rate` misinterprets the drop. For a bounded linear trend:

```promql
deriv(
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="heap",
    id="G1 Old Gen"
  }[1h]
)
```

`deriv` estimates the **slope in bytes/second** of a Gauge over an hour. On sawtooth heap graphs or overlapping GC cycles, slope is not allocation rate; it merely helps explore trends. To measure allocation in bytes/s, use a dedicated **allocation Counter** exposed by instrumentation.

## 7. GC Pauses: Three Distinct Quantities

In Micrometer, `jvm_gc_pause_seconds` is typically a **Timer**. With the Prometheus registry, common series are:

```text
jvm_gc_pause_seconds_count{job="spring-boot-jvm",instance="checkout-1",action="end of minor GC",cause="G1 Evacuation Pause"} ...
jvm_gc_pause_seconds_sum{job="spring-boot-jvm",instance="checkout-1",action="end of minor GC",cause="G1 Evacuation Pause"} ...
```

`action` and `cause` values vary or may be omitted depending on collector/JDK/version. Each `_count` is a Counter of **GC pause observations**; `_sum` is a Counter summing **pause durations in seconds** for those observations.

| Question | PromQL pattern | Unit |
|---|---|---|
| How many GC pause events per second? | `rate(jvm_gc_pause_seconds_count[5m])` | events/s |
| How many pause seconds accumulate per wall-clock second? | `rate(jvm_gc_pause_seconds_sum[5m])` | seconds/second |
| How long does an average GC pause last? | `rate(_sum[5m]) / rate(_count[5m])` | seconds/event |
| How many pause events occurred in 30 minutes? | `increase(_count[30m])` | events (estimated/extrapolated) |
| Total pause time over 30 minutes? | `increase(_sum[30m])` | seconds (estimated/extrapolated) |

**Do not confuse total GC pause time with CPU time consumed by the collector.** `rate(_sum)` derives from **pause durations**. Collectors also perform concurrent work, and the metric may record only instrumented pause phases.

## 8. Querying GC Pause Events/s, Pause Time, and Mean

### 8.1. GC pause frequency per JVM

```promql
sum by (job, instance) (
  rate(
    jvm_gc_pause_seconds_count{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

A result of `0.2` events/s averages **one pause every five seconds** over the window. This **does not prove every pause is long**: frequency counts occurrences only.

### 8.2. Estimated pause time fraction

```promql
100 *
sum by (job, instance) (
  rate(
    jvm_gc_pause_seconds_sum{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

If total pause duration climbs by `0.08` seconds per second via `rate(_sum)`, multiplying by 100 gives **8% wall-clock time equivalent in pauses** over the window. When pauses are non-overlapping and consistently instrumented, this approximates **one JVM's pause duty cycle**—not "GC uses 8% CPU." If instrumentation captures overlapping event types, verify measurement semantics before reading it as true stop-the-world time share.

**Never sum percentages across multiple instances and call it the percentage of time a service was paused**: JVMs run concurrently, so the sum can exceed 100%. This query aggregates `action`/`cause` **within each `job,instance`** only.

### 8.3. Mean GC pause (seconds/event)

```promql
sum by (job, instance) (
  rate(
    jvm_gc_pause_seconds_sum{
      job="spring-boot-jvm"
    }[5m]
  )
)
/
sum by (job, instance) (
  rate(
    jvm_gc_pause_seconds_count{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

With 5 seconds of pauses across 100 pause events in an interval, mean = 0.05 seconds/event = **50 ms/pause**. Each event is an observation; summing both sides before dividing produces an **event-weighted mean**, unlike averaging per-cause means that occur at vastly different frequencies.

When no pauses occur in the window, count rate can be **0** or **series absent**; division yields `NaN` or an empty vector. **Never report 0 ms/pause** when zero pauses occurred to average.

### 8.4. Keeping mean results only when count rate is positive

```promql
(
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_sum{job="spring-boot-jvm"}[5m])
  )
  /
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_count{job="spring-boot-jvm"}[5m])
  )
)
and on (job, instance)
(
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_count{job="spring-boot-jvm"}[5m])
  ) > 0
)
```

`and` filters by **presence** of groups with positive GC frequency (`>0` filters by default). The query emits no mean for JVMs without pauses or data—expressing **"N/A" when no events occurred** rather than hiding missing data.

## 9. GC Pause p95: When Can You Compute It and When Can't You?

From `jvm_gc_pause_seconds_sum` and `_count`, you can compute **mean pause**, yet you cannot derive **p95 pause** from those two totals alone.

**Not true event p95:**

```promql
# This computes p95 across series means, NOT p95 of individual GC pause events.
quantile by (job) (
  0.95,
  rate(jvm_gc_pause_seconds_sum[5m])
  /
  rate(jvm_gc_pause_seconds_count[5m])
)
```

To compute p95 across **GC pause observations**, you need a histogram:

```promql
# Valid ONLY if the exporter actually exposes _bucket for jvm_gc_pause_seconds.
histogram_quantile(
  0.95,
  sum by (job, instance, le) (
    rate(
      jvm_gc_pause_seconds_bucket{
        job="spring-boot-jvm"
      }[5m]
    )
  )
)
```

For classic histograms, `le` is mandatory so `histogram_quantile` can interpolate buckets. When Spring/Micrometer exports only `jvm_gc_pause_seconds_count` and `_sum` **without `_bucket`**, the histogram p95 query returns empty; you cannot fix that by running `quantile` over means and titling the panel p95.

If the metric is configured as a **native histogram counter**, the matching query form is:

```promql
# Run ONLY when the base metric genuinely holds native histogram samples.
histogram_quantile(
  0.95,
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds{job="spring-boot-jvm"}[5m])
  )
)
```

To compare p95 pauses **across GC causes**, keep `cause` in grouping and check label/histogram compatibility. Splitting across too many labels can leave very few observations per group and make p95 noisy.

## 10. GC Allocation and Promotion: Observing Object Creation Pressure

Some Micrometer JVM binders expose Counters:

```text
jvm_gc_memory_allocated_bytes_total
jvm_gc_memory_promoted_bytes_total
```

These names are **Micrometer/JVM-dependent examples**. Not all collectors expose both; allocation/promoted values may be estimated from GC events and differ from exact per-thread allocations.

### 10.1. Allocation rate

```promql
sum by (job, instance) (
  rate(
    jvm_gc_memory_allocated_bytes_total{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Units are **bytes/second**. Pair this with `jvm_gc_pause_seconds_count` and Eden occupancy graphs: rising allocation rates typically drive more frequent young GCs. However, a high allocation rate **does not prove a memory leak**; many Java apps allocate short-lived objects rapidly that GC reclaims efficiently.

### 10.2. Promotion rate

```promql
sum by (job, instance) (
  rate(
    jvm_gc_memory_promoted_bytes_total{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Units are bytes/second. Rising promotion can indicate more objects surviving young collections into the old generation, depending on collector. Monitor alongside **Old Gen used**, live data size, and full/mixed GC behavior. Never assume every JVM exposes a reliable "promoted bytes" metric across different GCs.

### 10.3. Splitting GC causes via `cause`/`action`

```promql
sum by (job, instance, cause) (
  rate(
    jvm_gc_pause_seconds_count{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

```promql
sum by (job, instance, action) (
  rate(
    jvm_gc_pause_seconds_sum{
      job="spring-boot-jvm"
    }[5m]
  )
)
```

Inspect **actual label values** rather than hardcoding regexes to classify "minor"/"major" across all JDKs. A GC cause does not directly point to one application-code bug. When suspecting GC pressure, combine with GC logs/JFR to see collector behavior and pause causes.

## 11. Off-Heap Memory: Metaspace, Code Cache, and Direct Buffers

### 11.1. Non-heap pools

```promql
sum by (job, instance) (
  jvm_memory_used_bytes{
    job="spring-boot-jvm",
    area="nonheap"
  }
)
```

```promql
# Inspect individual non-heap pools to see which region is growing.
jvm_memory_used_bytes{
  job="spring-boot-jvm",
  area="nonheap"
}
```

If Metaspace climbs across repeated hot deploys/classloader reloads, investigate **classloader retention**. By contrast, Metaspace climbing briefly at application startup can be completely normal.

### 11.2. Direct buffer memory

```promql
jvm_buffer_memory_used_bytes{
  job="spring-boot-jvm",
  id="direct"
}
```

```promql
jvm_buffer_count_buffers{
  job="spring-boot-jvm",
  id="direct"
}
```

These come from buffer pools when supported by JVM/binder. They **do not cover all native allocations**. To find why container RSS grows while heap used stays flat, check RSS/process metrics, `-XX:MaxDirectMemorySize` if configured, and JVM Native Memory Tracking (NMT) if enabled.

### 11.3. Comparing heap against RSS without jumping to conclusions

```text
Process RSS / container memory
  ├─ Java heap (used/committed)
  ├─ Metaspace + Code Cache
  ├─ Direct / mapped buffers
  ├─ Thread stacks
  ├─ JVM internal/native allocations
  └─ Memory managed by other runtime/allocator layers
```

`process_resident_memory_bytes` or container memory metrics may **not exist** in the same Spring Boot exporter; check available datasources. Container RSS is also shaped by OS/cgroup accounting; never sum heap and non-heap metrics and expect them to match RSS exactly.

## 12. JVM Thread Metrics: Counts and States

Micrometer commonly emits Gauges like:

| Metric | Meaning |
|---|---|
| `jvm_threads_live_threads` | Live JVM threads at scrape time |
| `jvm_threads_daemon_threads` | Daemon thread count |
| `jvm_threads_peak_threads` | Peak live thread count since JVM tracking began, per MXBean |
| `jvm_threads_states_threads{state="..."}` | Threads currently in each JVM thread state |

These cover **all JVM threads**, including runtime, GC, and background threads—not just HTTP workers or business thread pools. To measure **pressure on a specific thread pool**, you need metrics from that executor or server connector.

### 12.1. Live and peak threads

```promql
jvm_threads_live_threads{job="spring-boot-jvm"}
```

```promql
jvm_threads_peak_threads{job="spring-boot-jvm"}
```

If live threads climb steadily for hours and peak keeps setting new highs, there may be **unbounded thread creation**, repeated executor recreation, or valid traffic growth. A high peak **does not** mean the peak is happening at query time: peak counters often persist over the JVM lifetime.

### 12.2. JVM thread states

```promql
sum by (job, instance, state) (
  jvm_threads_states_threads{job="spring-boot-jvm"}
)
```

Label values may read `runnable`, `blocked`, `waiting`, `timed-waiting`, or other binder spellings. **Never guess `state` values**; inspect live metrics before writing selectors.

Example when `state="blocked"` genuinely exists:

```promql
jvm_threads_states_threads{
  job="spring-boot-jvm",
  state="blocked"
}
```

Percentage of JVM threads in `BLOCKED`:

```promql
100 *
sum by (job, instance) (
  jvm_threads_states_threads{
    job="spring-boot-jvm",
    state="blocked"
  }
)
/
on (job, instance)
jvm_threads_live_threads{job="spring-boot-jvm"}
```

Inspect **absolute counts** alongside ratios. Two blocked threads out of 20 is 10%, while 2 out of 1,000 is 0.2%; real impact depends on **which threads they are, which lock they wait on, and whether they sit on the critical path**.

## 13. Properly Interpreting BLOCKED, WAITING, TIMED_WAITING, and RUNNABLE

JVM `ThreadMXBean` classifies states by `Thread.State`:

| State | Normal interpretation | What *not* to infer |
|---|---|---|
| `RUNNABLE` | Thread is runnable / possibly executing native code | Not equivalent to 100% CPU usage |
| `BLOCKED` | Waiting to acquire a monitor lock to enter a synchronized block/method | Does not identify deadlock or lock owner |
| `WAITING` | Indefinite wait like `Object.wait`/`LockSupport.park` | Not necessarily broken; idle pool workers sit here |
| `TIMED_WAITING` | Timed wait like sleep/`parkNanos`/timed wait | Not necessarily "overloaded" |
| `NEW` / `TERMINATED` | Not yet started / finished | Depends on whether MXBean/binder counts them |

**Many `WAITING` threads is not proof of a deadlock.** Thread pools intentionally park idle workers. **Many `RUNNABLE` threads is also not sole proof of CPU saturation**: check process CPU, CPU throttling, and OS run queues.

If `BLOCKED` climbs persistently alongside high latency, capture **thread dumps/JFR** to inspect stack traces, locks, owners, and waiters. Aggregated per-state metrics tell you **how many threads**, not **who is waiting on whom**.

### 13.1. Sustained high blocked count or a brief spike?

```promql
max_over_time(
  jvm_threads_states_threads{
    job="spring-boot-jvm",
    state="blocked"
  }[30m]
)
```

This returns the **highest scraped blocked-thread count** in 30 minutes per series; it does not tell how long any specific thread stayed blocked. Spikes shorter than the scrape interval can be missed.

```promql
avg_over_time(
  jvm_threads_states_threads{
    job="spring-boot-jvm",
    state="blocked"
  }[30m]
)
```

This averages **across present samples**, not an exact time-weighted integral if scrape gaps or irregular sampling occur. Pair with logs/JFR when proving lock contention duration.

## 14. Thread Pool Pressure: JVM Thread Count Is Not Enough

`jvm_threads_live_threads` gives total JVM threads, **not** that `checkoutWorkerPool` has 20/20 active workers and 10,000 queued tasks. Measuring saturation requires metrics from the executor or thread pool itself.

### 14.1. ExecutorService instrumented by Micrometer

When an app registers `ExecutorServiceMetrics` or equivalent instrumentation, you may see:

```text
executor_active_threads{job="api",name="checkoutWorkerPool"} 20
executor_pool_size_threads{job="api",name="checkoutWorkerPool"} 20
executor_pool_max_threads{job="api",name="checkoutWorkerPool"} 20
executor_queued_tasks{job="api",name="checkoutWorkerPool"} 350
executor_completed_tasks_total{job="api",name="checkoutWorkerPool"} 50000
```

Exact names and `max`/queue metric semantics depend on binder and executor implementation; not every `ExecutorService` exposes measurable queue sizes. Some executors expose no metrics or fluctuating Gauges.

### 14.2. Capacity utilization of a pool

```promql
100 *
executor_active_threads{
  job="api",
  name="checkoutWorkerPool"
}
/
on (job, instance, name)
executor_pool_max_threads{
  job="api",
  name="checkoutWorkerPool"
}
```

`20/20=100%` means **all reported worker capacity is active**. If the executor adjusts `max` threads dynamically or labels mismatch, inspect real configuration. When the denominator is missing or 0, never default utilization to 0%.

If one process hosts multiple executors sharing `name` across distinct `application`/`pool` labels, add those labels to `on(...)` or filter explicitly; never use a global `on(name)` that crosses instances.

### 14.3. Queue growth while active hits max

```promql
executor_queued_tasks{
  job="api",
  name="checkoutWorkerPool"
}
```

```promql
deriv(
  executor_queued_tasks{
    job="api",
    name="checkoutWorkerPool"
  }[10m]
)
```

`executor_queued_tasks` is a Gauge; `deriv` gives the **trend in queued tasks/second** over the window, not exact enqueue/dequeue throughput. When active tasks stay near max, queue depth rises, and request latency rises, pool saturation is far clearer than from `jvm_threads_live_threads` alone.

**Do not call `rate(executor_queued_tasks[5m])`** as if it were a Counter. For completed task throughput:

```promql
rate(
  executor_completed_tasks_total{
    job="api",
    name="checkoutWorkerPool"
  }[5m]
)
```

Units are tasks/s if that metric is genuinely a Counter. Compare completion rate against arrival rate (if available) to understand why the queue grows; completion rate without arrival rate does not tell the full story.

## 15. Tomcat Request Threads and Dependent Pools

When Spring Boot uses embedded Tomcat with connector metrics enabled, it may emit:

```text
tomcat_threads_busy_threads
tomcat_threads_current_threads
tomcat_threads_config_max_threads
```

In some versions/configs, Tomcat metrics require the MBean registry to be enabled; verify `server.tomcat.mbeanregistry.enabled` and actual output instead of assuming they exist.

### 15.1. Busy / max thread ratio

```promql
100 *
tomcat_threads_busy_threads{
  job="api"
}
/
on (job, instance, name)
tomcat_threads_config_max_threads{
  job="api"
}
```

Adjust `name`/`connector` to match **actual labels**; if a version omits `name` on one or both sides, update the join key accordingly. Avoid accidentally merging multiple connectors into a many-to-many join.

Sustained high busy/max **alongside high HTTP latency** suggests thread-pool pressure. Still, the underlying cause could be downstream HTTP timeouts, JDBC pool exhaustion, file I/O, locks, or GC pauses—check multiple signals.

### 15.2. Combining with HikariCP for JDBC workloads

When using HikariCP, you may see:

```promql
hikaricp_connections_active{job="api"}
```

```promql
hikaricp_connections_pending{job="api"}
```

```promql
hikaricp_connections_max{job="api"}
```

**High Tomcat busy + rising Hikari pending + Hikari active near max** points to a connection-pool bottleneck; do not rush to raise Tomcat threads, as that merely lets more requests pile up waiting on the database. Inspect DB latency, query plans, connection timeouts, and pool sizing for your workload.

### 15.3. Virtual threads and non-fixed-pool models

With Java virtual threads or reactive event loops, `jvm_threads_live_threads` cannot capture every pending work unit. Virtual thread lifecycles, pinning, carrier threads, and scheduler metrics require dedicated telemetry; reactive apps typically watch **event loop queues and blocking operations**.

Do not lift a `tomcat_busy/max > 80%` threshold from a blocking synchronous app and apply it blindly to virtual threads or reactive stacks. Choose metrics matching the **active concurrency model**.

## 16. Combining All Three Signal Groups to Triage Scenarios

Quick triage matrix:

| Heap | GC | Threads/pool | Latency | Primary hypothesis |
|---|---|---|---|---|
| High used, drops sharply after GC | Pause frequency up, mean stays low | Pools steady | May rise slightly | High allocation, reclaim keeping up; inspect allocation/capacity |
| Old Gen/live data rises across cycles | Pause time and frequency rising | Threads may look normal | Rising | Retained objects, cache/backlog, heap pressure; need JFR/heap analysis |
| Heap steady | GC low | Active/max ~100%, queued rising | Rising sharply | Executor saturation, blocking I/O, or downstream bottleneck |
| Heap steady | GC low | `BLOCKED` threads clearly up | Rising | Lock contention; need thread dump/JFR |
| Heap not high | GC normal | Tomcat busy high, Hikari pending high | Rising | JDBC pool bottleneck or slow DB |
| Heap low while RSS/container memory rises | GC normal | Thread count rising | May rise | Thread stacks, direct/native memory, off-heap leak |
| Heap/GC/pool metrics vanish together | No metric | No metric | Dashboard empty | Scrape/target/staleness/missing metrics; **never assume healthy** |

This table is a **hypothesis map**, not definitive diagnosis. For instance, "high GC + high latency" can be a **consequence** of traffic spikes, or pauses directly hurting requests. Align timestamps, instances, traffic volume, and deployments to trace causation.

### 16.1. Start from one specific JVM, not the whole cluster

```promql
# Align RSS/heap/GC/thread signals for one instance when metrics exist.
jvm_memory_used_bytes{job="spring-boot-jvm",instance="checkout-1:8080",area="heap"}
```

```promql
jvm_gc_pause_seconds_count{job="spring-boot-jvm",instance="checkout-1:8080"}
```

```promql
jvm_threads_live_threads{job="spring-boot-jvm",instance="checkout-1:8080"}
```

**Never sum thread counts across JVMs to claim a pool is saturated.** Across multiple JVMs, evaluate pressure **per instance** first, then use `topk`/`max by(job)` to surface the worst JVM or view replica distribution.

## 17. Time Dimension: Sampling, Lookback, and Counter Resets

### 17.1. Gauges reflect state at scrape time

`jvm_memory_used_bytes`, `jvm_threads_live_threads`, `executor_queued_tasks`, and `tomcat_threads_busy_threads` are Gauges. They fluctuate between scrapes, and spikes shorter than `scrape_interval` can slip through unobserved.

```promql
# Peak live threads observed across scrapes over one hour.
max_over_time(
  jvm_threads_live_threads{job="spring-boot-jvm"}[1h]
)
```

```promql
# Peak executor queue depth over 30 minutes.
max_over_time(
  executor_queued_tasks{job="api",name="checkoutWorkerPool"}[30m]
)
```

These give the **max of scraped samples**, not a guarantee every spike was caught. Never use `increase()` to "count threads created" from live thread Gauges, as the metric drops when threads exit.

### 17.2. GC Counters must compute rate/increase before aggregating

```promql
# Correct: handle resets per cause/action series individually.
sum by (job, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
```

When multiple JVMs restart, Counters reset at different times. Never sum raw Counters first and call `rate` on the total via a subquery: individual resets can be masked.

### 17.3. Absent data differs from zero

```promql
up{job="spring-boot-jvm"} == 0
```

Catches only targets **being scraped by Prometheus whose latest scrape failed**. If a target is removed from service discovery or dropped by labels, `up` may **have no series**; catching one missing replica among many requires an **expected inventory**.

```promql
absent(up{job="spring-boot-jvm"})
```

Detects only when **zero `up` series** remain for the job; it misses losing one replica while others stay up.

With `rate(jvm_gc_pause_seconds_count[5m])`, a newly started JVM or a metric emitted only after a GC pause can **lack enough samples** to compute. An empty vector is not "0 GC/s." In dashboards and alerts, distinguish:

- `0`: Counter rate has samples and is flat.
- **Empty vector**: insufficient data or unmatched selector.
- **NaN/Inf**: non-finite float operation, typically division by zero.

Never tack `or vector(0)` onto every query to fill "no data": it hides scrape failures or injects a series **without `job`/`instance`**.

## 18. Cardinality and PromQL Cost in JVM Systems

JVM metrics often carry `id` (memory pool), `action` and `cause` (GC pause), `state` (thread state), and `name` (executor/connector). While lower cardinality than `request_id`, they still need discipline:

| Label | Usually stable? | Notes |
|---|---|---|
| `job`, `instance` | Yes, per scrape target | Pods churn `instance`; use consistent naming |
| `area` | Few values | Heap vs. non-heap |
| Memory pool `id` | Few values per JVM/GC | Varies by JVM/collector; do not hardcode across all services |
| GC `action`/`cause` | Few values per collector | Do not reuse one JDK's values blindly on another |
| JVM thread `state` | Finite set | Inspect actual names before filtering |
| Executor `name` | Depends on pool count | Avoid dynamic per-request/per-customer pool names |
| HTTP `route`/`uri` | Can explode if unnormalized | Use route templates, never raw URLs |

### 18.1. Group appropriately before alerting

**Good:**

```promql
sum by (job, instance) (
  rate(jvm_gc_pause_seconds_sum{job="spring-boot-jvm"}[5m])
)
```

Produces one pause duty per JVM, summing across `cause` and `action`. Omitting `by(job,instance)` produces a cluster-wide sum that is hard to interpret and exceeds 100% when turned into a percentage.

### 18.2. Be careful with overly broad queries

```promql
# Avoid using as a continuously refreshing panel across all metrics.
{__name__=~"jvm_.*"}
```

Selecting every JVM metric family mixes sample types, units, and dozens of series. Query **each required metric name explicitly** and preserve exact labels after aggregation.

### 18.3. Recording rules reduce repeated evaluation cost

If 20 dashboards evaluate the same GC pause duty every 15 seconds, precomputing it with a 1-minute recording rule saves CPU; however, recording rules add series to TSDB, costing RAM/retention and introducing evaluation-cadence lag.

## 19. Reusable Recording Rules for JVM Operations

Illustrative configuration with three rules:

```yaml
groups:
  - name: jvm-operational-signals
    interval: 1m
    rules:
      - record: instance:jvm_heap_used_committed:ratio
        expr: |
          sum by (job, instance) (
            jvm_memory_used_bytes{area="heap"}
          )
          /
          sum by (job, instance) (
            jvm_memory_committed_bytes{area="heap"}
          )

      - record: instance:jvm_gc_pause:seconds_per_second5m
        expr: |
          sum by (job, instance) (
            rate(jvm_gc_pause_seconds_sum[5m])
          )

      - record: instance:jvm_gc_pause:events_per_second5m
        expr: |
          sum by (job, instance) (
            rate(jvm_gc_pause_seconds_count[5m])
          )
```

**Explanation of rules:**

- `instance:jvm_heap_used_committed:ratio` is the **0–1** used/committed ratio, not used/Xmx.
- `instance:jvm_gc_pause:seconds_per_second5m` is total pause seconds per second over a 5m window, not GC CPU%.
- `instance:jvm_gc_pause:events_per_second5m` is events/s.

**Before production:** filter by `job`/`environment` as appropriate so recording rules do not create series for every namespace or duplicate targets. Verify internal naming conventions and retained/dropped labels; order dependent rules properly.

## 20. Conditional Alerting Rules and Their Limits

The thresholds below are **illustrative only**. No single heap/GC/thread threshold suits every JDK, GC algorithm, workload, `-Xmx`, or thread-pool model.

### 20.1. Sustained high GC pause duty

```yaml
groups:
  - name: jvm-gc-alerts
    interval: 1m
    rules:
      - alert: JvmGcPauseDutyHigh
        expr: |
          instance:jvm_gc_pause:seconds_per_second5m{
            job="spring-boot-jvm"
          } > 0.15
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "High GC pause time on {{ $labels.instance }}"
          description: "Total GC pause time > 15% of observation window for 15 minutes."
```

If 0.15 means 15% wall time per the underlying metric, **do not rewrite it as "GC CPU >15%"** in annotations. Account for load, latency, JVM flags, and GC implementation before paging.

### 20.2. High heap used/committed is not a leak

```yaml
groups:
  - name: jvm-heap-alerts
    rules:
      - alert: JvmHeapCommittedPressureHigh
        expr: |
          instance:jvm_heap_used_committed:ratio{
            job="spring-boot-jvm"
          } > 0.90
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "High heap used/committed on {{ $labels.instance }}"
          description: "Heap used >90% of committed heap for 15 minutes; does not mean >90% of Xmx."
```

High used/committed can be normal when the JVM commits heap dynamically or allocates fast while GC reclaims effectively. **Combine** used/Xmx from a verified ceiling source, GC pause duty, post-GC occupancy, and OOM/restart signals before declaring a memory incident.

### 20.3. Executor near saturation with growing queue

When real executor metrics exist:

```yaml
groups:
  - name: executor-alerts
    rules:
      - alert: ExecutorQueuePressure
        expr: |
          (
            executor_active_threads{
              job="api",
              name="checkoutWorkerPool"
            }
            /
            on (job, instance, name)
            executor_pool_max_threads{
              job="api",
              name="checkoutWorkerPool"
            }
          ) > 0.90
          and on (job, instance, name)
          (
            executor_queued_tasks{
              job="api",
              name="checkoutWorkerPool"
            } > 100
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Executor {{ $labels.name }} under pressure on {{ $labels.instance }}"
          description: "Worker utilization >90% and queue >100 for 10 minutes."
```

This alert is meaningful only when `active_threads` and `max_threads` match per pool, the denominator is positive, and labels join one-to-one. For unbounded queues or executors without an explicit "max" capacity, use a different threshold design. Tune 100 queued tasks to **expected processing time** and SLOs rather than copying verbatim.

### 20.4. Missing data needs a separate alert path

Threshold rules evaluate only on existing series. If all JVM metrics disappear, `heap_ratio > 0.9` **has no elements** and will not fire.

```yaml
groups:
  - name: jvm-coverage-alerts
    rules:
      - alert: JvmTargetScrapeDown
        expr: up{job="spring-boot-jvm"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus scrape failed: {{ $labels.instance }}"

      - alert: JvmJobCompletelyMissing
        expr: absent(up{job="spring-boot-jvm"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "No up series remaining for JVM job"
```

`absent(...)` catches only **complete loss of the job**, not missing one replica among several. Alerting on expected replicas requires comparing Service Discovery/Deployment inventory with `up`. Furthermore, `up=1` does not guarantee all JVM metrics are exported; binders may be off or metric relabeling may drop them.

## 21. Recommended Grafana Dashboard: One JVM, Multiple Lines of Evidence

**Never build a dashboard with just a single heap% gauge.** Organize panels along the diagnostic flow:

| Panel | Query or quantity | Unit / notes |
|---|---|---|
| Target coverage | `up{job="spring-boot-jvm"}` | 0/1 and compare to expected replica count |
| Heap used | `sum by(job,instance)(jvm_memory_used_bytes{area="heap"})` | Bytes, display MiB/GiB |
| Heap committed | `sum by(job,instance)(jvm_memory_committed_bytes{area="heap"})` | Bytes |
| Heap used / committed | Rule `instance:jvm_heap_used_committed:ratio` | 0–1 ratio, panel formatted as percent |
| Heap pools | `jvm_memory_used_bytes{area="heap"}` | By `id`, inspect Eden/Survivor/Old Gen |
| Non-heap | `jvm_memory_used_bytes{area="nonheap"}` | By `id` |
| Direct buffers | `jvm_buffer_memory_used_bytes{id="direct"}` | Bytes, may be absent |
| GC pause duty | `100 * sum by(job,instance)(rate(jvm_gc_pause_seconds_sum[5m]))` | Percent representing pause time |
| GC frequency | `sum by(job,instance)(rate(jvm_gc_pause_seconds_count[5m]))` | Events/s |
| GC mean pause | `sum(rate(_sum))/sum(rate(_count))` per JVM | Seconds/pause, only when count rate > 0 |
| Allocation/promotion | `rate(jvm_gc_memory_allocated_bytes_total[5m])` / `rate(...promoted...` | Bytes/s |
| JVM thread counts | `jvm_threads_live_threads`, `jvm_threads_peak_threads` | Threads |
| Thread states | `jvm_threads_states_threads` | Threads by state |
| Executor pressure | `executor_active_threads`, `executor_queued_tasks` | Workers/tasks |
| HTTP latency/errors | Histogram p95, error ratio, request rate | Align job/instance/time range |

**Recommended label variables:** use `job`, `instance`, and `environment` variables, adding `environment` to queries only if actually ingested. Ensure panels share the same datasource and time range. Pick matching Grafana units; never multiply by `100` in PromQL and also set a 0–1 percent unit.

### 21.1. Aligning timestamps during investigation

Example timeline:

```text
12:00 new version deployed
12:03 allocation rate climbs
12:04 GC frequency climbs
12:05 HTTP p95 latency climbs
12:07 executor queue climbs
12:10 CPU throttling / request timeouts
```

This is an **illustrative scenario**, not proof GC causes every latency jump. A downstream slowdown can make threads wait longer, retaining objects longer and triggering GC. Inspect chronological order, GC logs, traces, and thread dumps.

## 22. Runbook: From Symptom to Verification Tool

### Scenario A — Rising heap used, frequent GC

1. Select the affected `instance`; verify `up` and pool metrics are still scraping cleanly.
2. Compare `heap used` vs. `committed` and real max/`-Xmx`; watch for `max=-1` pools.
3. Inspect `jvm_gc_pause_seconds_count`/`_sum` per instance, cause, and action; compute GC frequency and pause duty.
4. If allocation/promoted/live-data metrics exist, verify trends and sample sufficiency.
5. Inspect GC logs/JFR for collection types, allocation hotspots, and post-GC occupancy.
6. If object retention is suspected, consider a heap histogram or heap dump **within safe procedures**: heap dumps can be huge, contain sensitive data, and introduce pauses/load.
7. Do not raise `-Xmx` as a default "fix" before diagnosing; it may simply push pressure onto container RAM.

### Scenario B — Rising latency with normal heap and GC

1. Inspect `jvm_threads_live_threads`, `jvm_threads_states_threads`, and existing pool metrics.
2. For executors/Tomcat, check active/max, busy/max, and queue depth.
3. Compare throughput, HTTP latency, Hikari pending, DB/network timeouts, CPU saturation, and thread states.
4. If `BLOCKED` climbs, collect a **thread dump** or JFR to find lock owners and stack traces.
5. If `WAITING` is high while queues are tiny and latency is normal, workers are likely just idle.
6. Do not reflexively raise max threads: higher concurrency can worsen pressure on databases, remote services, or the JVM heap.

### Scenario C — Container near OOM while heap used stays low

1. Check cgroup/container memory, RSS/process memory, and limits.
2. Inspect non-heap pools, direct buffer metrics, thread counts, and stack sizes.
3. If JVM Native Memory Tracking (NMT) was enabled at startup, run `jcmd` to inspect native allocation categories.
4. Inspect heap dumps/live sets only if warranted; a heap dump cannot explain native memory.
5. Correlate restart/OOM events against JVM memory charts to see if the process was killed before GC could act.

### Tools outside Prometheus

```bash
# Example diagnostic commands on the host/container running the JVM.
# Run ONLY with authorization and full awareness of performance and security impact.
jcmd <PID> Thread.print
jcmd <PID> GC.heap_info
```

`jcmd Thread.print` captures stacks and thread states at a point in time; `GC.heap_info` reports heap layout for that JVM/JDK. Java Flight Recorder (JFR) captures allocation/GC/lock events over time; GC logs detail individual pauses. **Never run heap dumps or class histograms blindly in peak production** due to stop-the-world pauses, disk/RAM consumption, and sensitive data exposure.

## 23. Query Troubleshooting Table

| Symptom | Possible cause | Remediation |
|---|---|---|
| Heap max ratio negative or >100% | `jvm_memory_max_bytes=-1` or summing heterogeneous pools | Check pool max, use trusted `-Xmx`, separate used/committed |
| `rate(jvm_memory_used_bytes[5m])` looks nonsensical | Applying Counter rate to a Gauge | Read Gauge directly; use `deriv`/`delta` for trend if needed |
| GC event rate = empty | Counter not emitted, too few samples, scrape gap | Check endpoint, `up`, metric name, and timestamps |
| GC mean = NaN | `_count` rate 0 and `_sum` rate 0 | Display N/A; filter for positive count rate |
| GC mean spikes right after reset | Window lacks samples, label change, inconsistent data | Inspect raw Counter samples and windows |
| GC "CPU%" absurdly high | Summing pause seconds/s across many JVMs | Group by `job,instance`; call it pause duty, not CPU |
| Histogram pause p95 empty | Exporter lacks `_bucket`/native histogram | Check `# TYPE` and Timer configuration |
| Allocation rate missing | Binder/GC implementation does not emit that Counter | Inspect actual metric list rather than guessing names |
| Old Gen `id` selector empty | JVM not using G1 or pool label differs | Query all `jvm_memory_used_bytes{area="heap"}` |
| Hikari pending high, Tomcat threads busy | JDBC pool blocked/slow downstream | Investigate DB instead of merely raising Tomcat max |
| `WAITING` threads rising | Workers waiting for work or waiting on resources | Distinguish idle vs. blocked via thread dumps/queues/latency |
| BLOCKED count = empty | Wrong `state` label or metric absent | Inspect actual `state` label values |
| `executor_*` absent | Executor not bound or different metric names | Instrument pool and verify Micrometer binder |
| `executor_active/max` empty | Labels on both sides do not match | Compare label sets; use proper `on(job,instance,name)` |
| Dashboard looks healthy when JVM vanishes | Alerts check thresholds only without coverage checks | Add `up`/inventory alerts; never fill nulls with 0 |
| Metric duplicates/high cardinality | Multiple scrape jobs or dynamic tags | Inspect targets, relabeling, labels, and instrumentation |

### 23.1. Layer-by-layer debugging checklist

1. **Target:** is `up` 1, 0, or absent? How many targets are expected?
2. **Source:** does `/actuator/prometheus` emit the metric? What are `# TYPE` and units?
3. **Labels:** are `job`, `instance`, `area`, `id`, `action`, `cause`, `state`, and `name` accurate?
4. **Type:** Gauges use instant/trend; Counters use `rate`/`increase`; histograms match classic vs. native.
5. **Group:** inspect per instance/pool before summing; never mash JVMs into one percentage.
6. **Time:** does the scrape interval yield enough samples in `[5m]`? Did the target restart or go stale?
7. **Correlate:** does GC pressure coincide with heap/latency? Does thread pressure coincide with queues/backlogs?
8. **Verify:** use JFR/GC logs/thread dumps since PromQL only narrows hypotheses.
9. **Alert:** do alerts include baselines, `for`, expected inventory, and missing-data paths?

## 24. Lab A — Inventorying JVM Metrics and Sample Types

### Environment

Requires a Prometheus server scraping a Java/Spring Boot application or an equivalent lab setup. Replace `job="spring-boot-jvm"` with your actual job and use only metrics actually emitted. Do not alter production instrumentation just to practice.

1. Run `up{job="spring-boot-jvm"}` and record how many instances report data.
2. Open the exporter endpoint; verify `# TYPE` for `jvm_memory_used_bytes`, `jvm_gc_pause_seconds`, and `jvm_threads_live_threads`.
3. Query `jvm_memory_used_bytes{area="heap"}` and record all actual `id` values.
4. Query `jvm_memory_max_bytes{area="heap"}` and note any pools returning `-1`.
5. Query `jvm_gc_pause_seconds_count`; record `action` and `cause`, verifying the Counter grows over several scrapes.
6. Query `jvm_threads_states_threads` to observe **actual state label names** rather than guessing.
7. Note which metrics do not exist and hypothesize why; **never treat an absent metric as zero activity**.

### Recording template

| Group | Metric exists? | Unit | Observed labels | Type |
|---|---|---|---|---|
| Heap | `jvm_memory_used_bytes` | bytes | `job,instance,area,id` | Gauge |
| GC pause | `jvm_gc_pause_seconds_count` | events | `job,instance,action,cause` | Counter |
| GC pause sum | `jvm_gc_pause_seconds_sum` | seconds | `job,instance,action,cause` | Counter-like sum |
| Threads | `jvm_threads_live_threads` | threads | `job,instance` | Gauge |
| Thread states | `jvm_threads_states_threads` | threads | `job,instance,state` | Gauge |
| Executor | `executor_active_threads` | threads | `job,instance,name` | Gauge if bound |

## 25. Lab B — Hand-Calculating Heap and GC

### Part 1: heap committed ratio

JVM A has:

```text
Heap used = 2.4 GiB
Heap committed = 3.0 GiB
JVM -Xmx = 4.0 GiB (independently verified)
```

Calculate:

- Used/committed = `2.4/3.0 = 0.80`, i.e., **80%**.
- Used/Xmx = `2.4/4.0 = 0.60`, i.e., **60%**.
- If a `MemoryPoolMXBean` reports `max = -1`, why must you never add `-1` into the denominator?

**Answer:** 80% reflects usage of committed memory; 60% reflects usage against the verified heap limit. The two serve different purposes, and `max=-1` means **undefined**, not a byte quantity you can sum.

### Part 2: GC events, mean pause, and pause duty

Over 5 minutes of observation, a JVM records:

```text
GC pause count increased by 120 events
GC pause sum increased by 18 seconds
Elapsed wall time = 5 minutes = 300 seconds
```

Compute:

| Quantity | Calculation | Result |
|---|---|---|
| GC events/s | 120 / 300 | 0.4 events/s |
| Mean GC pause | 18 / 120 | 0.15 s = 150 ms |
| Estimated pause duty | 18 / 300 | 0.06 = 6% |

**Explanation:** a 150 ms mean does not imply p95 is 150 ms. Without `_bucket`/native histogram or raw GC event durations, you cannot compute p95 from `_sum`/`_count` alone. A 6% pause duty does not mean GC consumed 6% CPU.

## 26. Lab C — Separating GC Problems from Thread Pool Problems

### Scenario 1: GC pressure

```text
checkout-1:
  heap used/committed: 60% → 94%
  GC pause duty: 2% → 22%
  GC pause events/s: 0.1 → 0.8
  Tomcat busy/max: steady ~45%
  HTTP p95: 120ms → 650ms
```

**Question:** Which signals support the GC pressure hypothesis? Which additional metrics do you need before suspecting a memory leak? Which tools confirm collector/cause/allocation?

**Guidance:** heap pressure **paired with** rising pause duty/frequency and latency justifies inspecting GC logs/JFR, Old Gen/live data, allocation/promotion, and heap max. Do not diagnose a memory leak solely from 94% used/committed.

### Scenario 2: pool saturation

```text
checkout-2:
  heap used/committed: steady 55%
  GC pause duty: steady 1%
  executor active/max: 20/20
  executor queued tasks: 10 → 1,200
  Hikari pending: rising
  HTTP p95: 150ms → 1,800ms
```

**Question:** Why is increasing `-Xmx` unlikely to help? What should you inspect regarding blocked/waiting threads and the connection pool?

**Guidance:** focus on downstream/DB bottlenecks or concurrency mismatches; inspect active/max, pool queues, thread dumps, Hikari pending, and traces. Enlarging heap will not drain a growing work queue.

### Scenario 3: RSS climbing, heap steady

```text
checkout-3:
  heap used: nearly flat
  GC frequency: normal
  process RSS: rising for hours
  direct buffer used: rising
  JVM live threads: slowly climbing
```

**Guidance:** prioritize inspecting native/direct allocations and thread stacks, using NMT/JFR if enabled. Never infer a JVM heap leak from RSS alone.

## 27. Lab D — Building Four Runbook Queries

Against a running Prometheus, write and save **four expressions**:

**1. Heap used/committed per instance**

```promql
sum by (job, instance) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (job, instance) (
  jvm_memory_committed_bytes{area="heap"}
)
```

**2. Mean GC pause only when events occur**

```promql
(
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_sum[5m])
  )
  /
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_count[5m])
  )
)
and on (job, instance)
(
  sum by (job, instance) (
    rate(jvm_gc_pause_seconds_count[5m])
  ) > 0
)
```

**3. Blocked threads per instance**

```promql
jvm_threads_states_threads{state="blocked"}
```

**4. Executor queue pressure (if exporter provides the metric)**

```promql
executor_queued_tasks{name="checkoutWorkerPool"}
```

For each query, document: **units**, output label set, conditions required for data to appear, one testable hypothesis, and at least one reason the result **is insufficient by itself** to prove that hypothesis. If a metric is not emitted, pick a meaningful substitute or note "not instrumented"—never substitute a fake zero.

## 28. Check Questions

1. **Does heap used/committed = 90% mean used/Xmx = 90%?** No; committed can be smaller than `-Xmx`.
2. **Does `jvm_memory_max_bytes=-1` mean 1 byte remains?** No; it means max is undefined for that pool.
3. **Should you use `rate(jvm_memory_used_bytes[5m])` to measure allocation rate?** No; it is a Gauge, not a Counter.
4. **What unit does `rate(jvm_gc_pause_seconds_count[5m])` return?** Pause events/s.
5. **Does `rate(jvm_gc_pause_seconds_sum[5m])` measure GC CPU or pause time?** Rate of accumulated pause seconds, not CPU time.
6. **How is mean GC pause computed?** `sum(rate(_sum)) / sum(rate(_count))` over matching label scope when count rate > 0.
7. **Can p95 pause be inferred from `_sum`/`_count` alone?** No; distribution/histogram data is required.
8. **Are many JVM threads in WAITING a deadlock?** No; idle workers commonly wait for tasks.
9. **Does `jvm_threads_live_threads` show whether `checkoutWorkerPool` is saturated?** No; executor/pool metrics are needed.
10. **What should you suspect if process RSS climbs while heap used stays flat?** Non-heap/native/direct buffers, thread stacks, or off-heap memory; investigate non-heap sources.
11. **Does `up=0` detect a target completely removed from discovery?** No; compare against expected inventory/Service Discovery.
12. **What definite cause-and-effect conclusion follows from "GC pause duty climbed alongside HTTP p95"?** None yet; confirm with GC logs/JFR/traces, timestamps, and workload context.

## 29. Pre-Production JVM Monitoring Checklist

| Item | Acceptance criteria |
|---|---|
| Instrumentation | Actuator/Micrometer Prometheus registry present with valid binders/types |
| Scrape connectivity | Endpoint secured; `up` and Targets monitored |
| Labels | `job`/`instance` cleanly identify JVMs; environments never mixed |
| Metric names | Verified `# TYPE`, suffixes, and tag values from exporter |
| Heap | Used/committed/max separated; undefined pool max handled |
| Non-heap | Metaspace/Code Cache/direct buffers tracked or gaps documented |
| Memory limit | Trusted `-Xmx`/container limit source available when evaluating ceilings |
| GC | `rate`/`increase` on `_sum`/`_count` with accurate seconds/events units |
| GC mean | Divided only when count rate > 0; never treat NaN as 0 |
| GC p95 | Uses real histogram buckets/native samples; never inferred from mean |
| Allocation/promotion | Confirmed collector/JDK support and measurement semantics |
| Thread states | Actual `state` labels checked; WAITING not treated as error |
| Thread pools | Dedicated active/max/queue/throughput for executors or connectors |
| Cross-signals | HTTP p95, request rate, errors, downstream/DB metrics aligned in time |
| Missing data | Scrape and expected-inventory alerts exist; nulls never filled with zero |
| Alerting | Workload-appropriate baselines/thresholds, `for`, and verification runbooks |
| Performance | Rate windows have enough samples, cardinality bounded, recording rules where needed |
| Diagnostics | Safe procedures in place for JFR/GC logs/thread dumps/heap dumps |
| Validation | Rehearsed GC-pressure, pool-pressure, and off-heap memory scenarios |

## 30. References

- [Micrometer — JVM metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html): memory, GC, thread binders, and JVM metrics; verify names/support by version.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): how Timers export count, total time, and histograms/percentiles.
- [Micrometer — Monitoring ExecutorService](https://docs.micrometer.io/micrometer/reference/reference/jvm.html): executor binders/metrics in Micrometer.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus output, registry/client/version details.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, JVM metrics, Tomcat/Hikari/executor instrumentation, distribution config.
- [Spring Boot — Exposing Prometheus metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus): Actuator endpoint and Prometheus integration.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `deriv`, `max_over_time`, `histogram_quantile`.
- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): `sum by(job,instance)`, `topk`, and grouping.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, staleness, lookback, and selectors.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing expensive expressions.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels, annotations, and alert semantics.
- [OpenJDK — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder.html): collecting and using JFR events for investigation.
- [OpenJDK — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM inspection commands with permission and overhead caveats.

**Key takeaway:** JVM memory must be read via **used, committed, meaningful max, and heap/non-heap/native**. GC requires at least **`_count` and `_sum`** to separate frequency, pause duty, and mean pause; p95 requires histograms. Threads require separating **JVM thread states** from **executor/Tomcat pool saturation**, without treating `WAITING` as deadlock. Every calculation must preserve `job`/`instance`, respect Gauge vs. Counter types, watch for missing data, and sit alongside throughput/latency/errors. PromQL narrows down suspects; GC logs, JFR, thread dumps, and downstream telemetry confirm the root cause.
