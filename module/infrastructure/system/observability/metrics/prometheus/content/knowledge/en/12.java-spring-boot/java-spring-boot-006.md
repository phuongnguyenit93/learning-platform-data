# Reading JVM, Memory, GC, Thread, and Process Metrics

## 1. Why Read Spring Boot Application JVM Metrics Correctly?

In the **Java and Spring Boot** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, you have an application running on the JVM and want to know: is heap memory still sufficient, is the Garbage Collector (GC) causing pauses, is the thread count growing abnormally, is process CPU saturated, and is the container running short on resources? **Micrometer** together with **Spring Boot Actuator** enables the application to expose these metrics for **Prometheus** to scrape and store as time series. From there, you use **PromQL**, recording/alerting rules, and Grafana for monitoring and incident response.

However, seeing a metric name appear does not mean the measurement is understood properly. Three examples:

- `jvm_memory_used_bytes` rising sharply over a few minutes **may be a normal allocation cycle** before GC, not proof of a memory leak.
- `jvm_gc_pause_seconds_sum` is cumulative pause duration; **it cannot be read directly as "current" pause seconds**.
- `process_cpu_usage` and `rate(process_cpu_time_seconds_total[5m])` express CPU under **different conventions**; seeing `0.7` and labeling it "70% of CPU limit" lacks basis.

**Core message:** you must know **what the meter measures, its unit, its labels, which JVM/process/container it belongs to, whether it is a Counter or Gauge, and what support conditions apply** before turning it into a dashboard or alert threshold.

### Learning Objectives

After this lesson, you will be able to:

1. Export metrics from Spring Boot Actuator using the Micrometer Prometheus registry and scrape the right endpoint.
2. Distinguish **JVM meter names** from normalized **Prometheus metric names**.
3. Properly interpret **heap, non-heap, memory pools, committed, max, and RSS/working set**.
4. Compute GC pause frequency, average pause, and evaluate post-GC memory trends without fabricating p95 when histogram buckets are absent.
5. Monitor live/daemon/peak threads, thread states, and limitations when analyzing thread pools or virtual threads.
6. Distinguish JVM process CPU usage, cumulative CPU time, uptime, and host/container metrics.
7. Build PromQL queries, recording/alerting rules, dashboards, and runbooks following label, cardinality, and no-data rules.

## 2. Metric Data Path Architecture

```mermaid
flowchart LR
    JVM["JVM: MemoryMXBean<br/>GC MXBeans, Threads, OS MXBean"] --> M["Micrometer MeterRegistry<br/>JVM + system binders"]
    M --> A["Spring Boot Actuator<br/>/actuator/prometheus"]
    A -->|"HTTP scrape"| P["Prometheus<br/>TSDB"]
    P --> Q["PromQL / recording rules"]
    Q --> G["Grafana"]
    P --> R["Alerting rules"]
    R --> AM["Alertmanager"]
    C["Container / cgroup metrics<br/>cAdvisor / kubelet"] --> P
    N["Host metrics<br/>node_exporter"] --> P
```

Spring Boot auto-configures many **Micrometer meter binders** when the appropriate dependencies are on the classpath, including JVM memory, GC, threads, class loader, and process/system metrics. The Prometheus registry translates data from these meters into a scrapeable format.

### Three Ways of Looking at the Same Quantity

| Location | Example Name | Meaning |
| --- | --- | --- |
| Micrometer meter | `jvm.memory.used` | Meter name inside the application/Actuator; dot-separated with Micrometer's unit model |
| Prometheus exposition | `jvm_memory_used_bytes{area="heap",id="G1 Old Gen"}` | Series after the registry normalizes the name, appends unit suffix, and attaches labels |
| PromQL/Grafana | `sum by(job,instance)(jvm_memory_used_bytes{area="heap"})` | Expression aggregating multiple memory pools per target |

**Do not** query `jvm.memory.used` in PromQL and conclude the metric is missing. Conversely, when calling `/actuator/metrics/jvm.memory.used`, you must use the **Micrometer meter name**, not the Prometheus-normalized `jvm_memory_used_bytes`.

Metric families and label keys can vary by Spring Boot version, Micrometer version, JDK, GC type, and meter filters. Throughout this document, Prometheus names represent **commonly seen defaults**, not a guarantee that every system emits every series.

## 3. Lab: Enabling Actuator and Prometheus Registry for Spring Boot

### 3.1. Prerequisites

- JDK and Maven or Gradle compatible with your **chosen Spring Boot version**.
- A Spring Boot application with Spring Web or another dependency supporting HTTP Actuator.
- Docker/Prometheus or a Prometheus server with network access to the application.
- Permission to modify configuration in a **lab environment**; do not expose management endpoints on the public Internet.

For reproducibility, you can generate an app using **Spring Initializr** (https://start.spring.io/) with Java, your chosen build tool, an **organization-supported** Spring Boot version, and dependencies: **Spring Web**, **Spring Boot Actuator**, **Prometheus**. Pick a verified version before running rather than copying an unspecified "latest" tag at reading time.

If you already have an application, simply add the missing dependencies. With Maven:

```xml
<!-- Place inside <dependencies> of your existing Spring Boot pom.xml. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

With Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

These snippets are **additions to a Boot project that already configures a BOM/dependency management**, not complete standalone `pom.xml`/`build.gradle` files. Use Spring Boot's dependency version management to avoid mixing incompatible Micrometer releases.

### 3.2. Configuring the Actuator Endpoint

Create or edit `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: orders-api
```

Here:

- `health` checks application status and does not replace metrics.
- `metrics` provides **JSON diagnostics for meter names and tags**.
- `prometheus` is the **endpoint for Prometheus scraping**, typically at `/actuator/prometheus`.
- `application: orders-api` is a **common tag** identifying the app across series. Its value must be stable across replicas—never derive it from a request ID or per-scrape UUID.

You do not need custom code to enable standard JVM binders when Spring Boot auto-configures them. However, some meters may be absent if the runtime/OS lacks the corresponding attributes, the feature is disabled, or the process has not yet triggered the measured event.

**Security:** this exposure configuration is only safe when network/application access controls are enforced. With Spring Security present, access also depends on `SecurityFilterChain`, Boot version, and organizational policy. In production, restrict management endpoints via network policy, TLS, authentication, or a dedicated management port; do not expose `metrics` and `prometheus` publicly just for dashboard convenience.

### 3.3. Starting the Application and Checking Endpoints

With the Maven wrapper generated by Spring Initializr:

```bash
./mvnw spring-boot:run
```

With the Gradle wrapper:

```bash
./gradlew bootRun
```

From a host allowed to reach port 8080:

```bash
curl -fsS http://127.0.0.1:8080/actuator/health
curl -fsS http://127.0.0.1:8080/actuator/metrics
curl -fsS http://127.0.0.1:8080/actuator/prometheus
```

If the app uses a different `server.port` or `management.server.port`, adjust the URLs. Never assume port 8080 across all services. If you get `404`, check that the Prometheus registry is on the classpath and the endpoint is exposed; if `401/403`, check `SecurityFilterChain`; if connection errors occur, check the process, port, and network.

## 4. How Reading Actuator Metrics Differs from Prometheus Exposition

### 4.1. Exploring Meter Names via Actuator

```bash
# List meter names following Micrometer conventions.
curl -fsS 'http://127.0.0.1:8080/actuator/metrics'

# Details for jvm.memory.used, including availableTags.
curl -fsS 'http://127.0.0.1:8080/actuator/metrics/jvm.memory.used'

# View only heap memory. Use URL encoding if your shell treats special characters specially.
curl -fsS 'http://127.0.0.1:8080/actuator/metrics/jvm.memory.used?tag=area:heap'
```

A detailed JSON response includes `measurements` and `availableTags`. This endpoint helps confirm whether a meter **exists** and with which tags. It is a diagnostic tool, **not** a production scraping endpoint for Prometheus.

When a meter has multiple tag combinations, `/actuator/metrics/jvm.memory.used` aggregates measurements matching the filter rather than listing individual series the way Prometheus does. Use `tag=area:heap` or `tag=id:...` to narrow down and compare against exposition.

### 4.2. Exposition Uses Prometheus Names

```text
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{application="orders-api",area="heap",id="G1 Old Gen"} 6.0e+07
jvm_memory_used_bytes{application="orders-api",area="nonheap",id="Metaspace"} 5.0e+07
```

This is **illustrative** data, not guaranteed output for your specific GC/JDK. Pool name `G1 Old Gen` only appears when the JVM uses G1; with ZGC, Shenandoah, or another GC, `id` names and pool counts differ.

Once Prometheus attaches target labels such as `job`, `instance`, `service`, and `env` during scrape/discovery, the ingested series carries **more labels** than the initial HTTP exposition. Inspect post-ingest labels when designing queries.

## 5. Scraping the Spring Boot Application from Prometheus

Example `prometheus.yml` when Prometheus and Spring Boot run on **the same host machine**, not separated across different containers:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: spring-jvm
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets: ["127.0.0.1:8080"]
        labels:
          service: orders-api
          env: lab
```

If Prometheus runs **inside a Docker container**, `127.0.0.1` refers to **the Prometheus container itself**, not the host running Spring Boot. When both services share a Docker Compose network, the target is typically `orders-api:8080` (service name + internal port); if Spring Boot runs on the host, use a host-access address supported by Docker/the platform. Do not change `/actuator/prometheus` to `/actuator/metrics`: they serve different purposes and formats.

Before loading a new config file, validate it with `promtool check config prometheus.yml` where the file resides, then reload/restart per procedure; a running server does not automatically adopt edits saved to disk.

Check with PromQL:

```promql
up{job="spring-jvm"}
```

```promql
jvm_memory_used_bytes{job="spring-jvm",area="heap"}
```

```promql
jvm_threads_live_threads{job="spring-jvm"}
```

After a successful scrape, `up=1`. However, `up=1` only proves the endpoint was scraped successfully; it does **not** guarantee every GC, thread, or process metric exists with the expected labels.

## 6. Map of JVM, Thread, and Process Metric Groups

| Group | Common Prometheus Name | Type | Unit and How to Read |
| --- | --- | --- | --- |
| Heap/non-heap | `jvm_memory_used_bytes` | Gauge | Bytes currently used, by `area` and `id` |
| Memory allocated to JVM | `jvm_memory_committed_bytes` | Gauge | Bytes committed per pool |
| Memory pool limit | `jvm_memory_max_bytes` | Gauge | Max bytes; can be **-1** when undefined |
| Memory after GC | `jvm_memory_used_after_last_gc_bytes` | Gauge | Observed bytes after GC, possibly only for some pools |
| Buffer pools | `jvm_buffer_memory_used_bytes` | Gauge | Bytes in direct/mapped buffer pools if supported |
| Buffer capacity | `jvm_buffer_total_capacity_bytes` | Gauge | Total capacity per buffer pool |
| GC pause | `jvm_gc_pause_seconds_count` | Counter | Recorded GC pauses count |
| GC pause | `jvm_gc_pause_seconds_sum` | Counter | Total duration of recorded pauses, seconds |
| GC allocation | `jvm_gc_memory_allocated_bytes_total` | Counter | Estimated bytes allocated between GCs, when binder supports it |
| GC promotion | `jvm_gc_memory_promoted_bytes_total` | Counter | Estimated bytes promoted during GC |
| Live data / max data | `jvm_gc_live_data_size_bytes`, `jvm_gc_max_data_size_bytes` | Gauge | Live data size after GC and related max; may be absent |
| Threads | `jvm_threads_live_threads` | Gauge | Number of live threads |
| Thread states | `jvm_threads_states_threads` | Gauge | Threads broken down by `state` |
| Daemon/peak threads | `jvm_threads_daemon_threads`, `jvm_threads_peak_threads` | Gauge | Daemon threads and peak live threads since JVM start/reset |
| Class loading | `jvm_classes_loaded_classes` | Gauge | Currently loaded classes |
| Classes unloaded | `jvm_classes_unloaded_classes_total` | Counter | Cumulative unloaded classes |
| Process CPU | `process_cpu_usage` | Gauge | Normalized CPU usage reported by JVM/OS bean |
| Process CPU time | `process_cpu_time_seconds_total` | Counter | Cumulative process CPU time, seconds, if runtime supports it |
| System CPU | `system_cpu_usage` | Gauge | System CPU usage as seen by JVM/OS |
| Reported CPU count | `system_cpu_count` | Gauge | Number of processors visible to the runtime |
| Process age | `process_uptime_seconds` | Gauge | Seconds the process has been running |
| Process start time | `process_start_time_seconds` | Gauge | Unix timestamp when the process started |

This list reflects **common meters**, not a mandatory contract across every version. Some binders, meter conventions, or newer settings may change names/tags. A missing metric family must be diagnosed at the source before adding `or vector(0)` to queries.

## 7. JVM Memory: Distinguishing Heap, Non-Heap, and Memory Pools

### What Is Heap?

**Heap** holds Java objects managed by GC. In many generational collectors, regions such as Eden, Survivor, and Old Generation exist, though names and layouts depend on the GC and JDK. Not every JVM exposes `G1 Eden Space`, `G1 Survivor Space`, and `G1 Old Gen` pools.

**Non-heap** covers other JVM areas such as Metaspace, Code Cache, and runtime-specific off-heap pools. In addition, the process consumes **native** memory, thread stacks, direct buffers, mapped memory, and regions not deducible solely from `jvm_memory_used_bytes`.

### The Used – Committed – Max Trio

| Meter | Interpretation | Should Not Be Interpreted As |
| --- | --- | --- |
| `jvm.memory.used` | Memory currently used inside the pool | Total resident set size (RSS) of the entire process |
| `jvm.memory.committed` | Memory guaranteed available to the pool by the JVM | Disk size or exact physical RAM actively paged in |
| `jvm.memory.max` | Maximum size reportable by the JVM for the pool | Always finite or always equal to `-Xmx` |

A pool can report `max=-1`, meaning **the maximum is undefined** for that pool. Nor do individual pool `max` values necessarily add up to the exact heap max because collectors can resize boundaries across generations. Before computing usage/max ratios across pools, verify semantics and undefined sentinel values.

### PromQL for Individual Pools

```promql
# Series per pool, including area/id labels.
jvm_memory_used_bytes{job="spring-jvm"}
```

```promql
# Heap memory pools only.
jvm_memory_used_bytes{job="spring-jvm",area="heap"}
```

```promql
# Non-heap only, e.g., Metaspace/Code Cache depending on JDK.
jvm_memory_used_bytes{job="spring-jvm",area="nonheap"}
```

```promql
# Per JVM target: total heap used across exported pools.
sum by (job, instance, application) (
  jvm_memory_used_bytes{job="spring-jvm",area="heap"}
)
```

```promql
# Compare committed memory with the same grouping.
sum by (job, instance, application) (
  jvm_memory_committed_bytes{job="spring-jvm",area="heap"}
)
```

**Condition to verify:** each `area="heap"` series corresponds to a distinct memory pool with no duplicate scrape jobs or colliding `id` labels. In a normal JVM, summing `used` across heap pools is useful for trend tracking, but never sum JVM-wide totals with pool-level metrics if they overlap.

### Heap Used/Committed Ratio Differs from Used/Max

\[
\text{heap used / committed}
=
\frac{\sum \text{used pool bytes}}{\sum \text{committed pool bytes}}
\]

```promql
sum by (job, instance, application) (
  jvm_memory_used_bytes{job="spring-jvm",area="heap"}
)
/
sum by (job, instance, application) (
  jvm_memory_committed_bytes{job="spring-jvm",area="heap"} > 0
)
```

This ratio compares `used` against **currently committed heap**, not heap max. A JVM still expanding its committed heap may show a high ratio while still having headroom to grow; conversely, a low ratio does not prove the container lacks memory pressure. If the denominator is empty or zero, the result is meaningless; inspect raw values and labels directly.

**Do not use `sum(jvm_memory_max_bytes{area="heap"})` as a universal denominator** for a "90% heap" alert across every collector: pools can report `-1`, or max depends on region partitioning. To measure against the **official JVM heap limit**, pick a verified finite limit source (such as JMX `HeapMemoryUsage.max` or runtime config); container memory limits are a separate concern altogether.

## 8. Investigating Growing Heap: Allocation Churn or Memory Leak?

A normal cycle:

```text
Continuous object allocation
      |
Heap used rises (sometimes sharply)
      |
GC reclaims unreferenced objects
      |
Heap used drops
      |
Repeats with amplitude/cadence per workload and collector
```

Do not conclude a memory leak simply because `jvm_memory_used_bytes` rises over a short window. Analyze:

1. **Trend across multiple GC cycles**: does **post-GC** `used` climb across repeated GCs under comparable load?
2. **Old/live data**: if the collector provides `jvm_gc_live_data_size_bytes` or pool-level `jvm_memory_used_after_last_gc_bytes`, check the live baseline trend.
3. **Throughput and allocation rate**: higher request load can legitimately raise allocation rate.
4. **GC behavior**: is GC running more frequently, pause time climbing, and heap headroom shrinking?
5. **Container memory and OOM**: a process can leak native memory while heap stays flat.
6. **Application-level evidence**: heap dumps, allocation profilers, thread leaks, caches, static maps, and retained references when permitted.

### After the Last GC

Some Micrometer versions provide:

```promql
jvm_memory_used_after_last_gc_bytes{job="spring-jvm",area="heap"}
```

Do not assume every pool reports "used after last GC" or updates on every GC type. Different collectors may omit the underlying beans; check timestamps, pool IDs, and update frequency. Never rely on a stale, un-updated value to claim a memory leak disappeared.

### Practical Patterns When Reading Memory Pools

| Chart Pattern | Reasonable Explanation | What Else to Verify |
| --- | --- | --- |
| Heap used rises and drops in a sawtooth | Normal allocation + GC reclamation | GC pause count/rate, latency |
| Post-GC heap climbs steadily over hours | Possible accumulation of live objects/caches | Workload, heap max, profiler/heap dump |
| Non-heap Metaspace grows after deploy | Class loading, proxies/dynamic class generation | Class count, plugin/classloader churn |
| Heap stable yet container OOMKilled | Native memory, direct buffers, thread stacks, page cache, or container limit | Kubelet/container events, RSS/cgroup stats |
| One pool's used sits near max | Pool partitioning, sentinel max, or GC self-tuning | Total heap, collector, pool semantics |

## 9. Garbage Collection: Reading Duration, Count, and Event Rate

GC manages memory; **GC occurring is not an incident by itself**. Problems arise when pauses hurt latency, collector CPU usage spikes, or memory fails to be reclaimed under load.

Micrometer `JvmGcMetrics` can emit a Timer named `jvm.gc.pause`. When exported to Prometheus, common series include:

```text
# Illustrative excerpt: labels and values vary by GC/JDK/version.
jvm_gc_pause_seconds_count{action="end of minor GC",cause="G1 Evacuation Pause"} 42
jvm_gc_pause_seconds_sum{action="end of minor GC",cause="G1 Evacuation Pause"} 0.85
```

For this `Timer`:

- `_count` is the **number of recorded pauses** so far (Counter).
- `_sum` is the **total recorded pause duration** in seconds (Counter).
- `_max` may appear depending on registry/convention, usually reflecting a rolling time-window max or meter setting; do **not** treat it as an all-time absolute max without checking how the registry computes it.
- `_bucket` is **not guaranteed by default**. Use `histogram_quantile` only when the endpoint actually exports appropriate histogram buckets.

### GC Pause Frequency

```promql
# Pauses/second, per action/cause label combination.
rate(jvm_gc_pause_seconds_count{job="spring-jvm"}[5m])
```

```promql
# Pauses per minute per JVM.
60 * sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_count{job="spring-jvm"}[5m])
)
```

Pause count/second does not equal total GC events for every collector type. Some concurrent GC phases or events are instrumented differently. Inspect `action` and `cause`, and consult JDK/JFR metrics when deep collector analysis is required.

### Total Pause Time per Wall-Clock Second

```promql
sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
)
```

The unit is **seconds of recorded pause per second** over the window. A value of `0.02` roughly means 0.02 seconds of recorded pause per wall-clock second (~2% of time) when events do not overlap and Timer semantics match. With concurrent GC or overlapping events, do not blindly translate that into "the entire app was frozen 2% of the time."

### Average Pause Duration

\[
\text{Average pause (s)} =
\frac{\text{rate}(jvm\_gc\_pause\_seconds\_sum[5m])}
{\text{rate}(jvm\_gc\_pause\_seconds\_count[5m])}
\]

```promql
sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
)
/
sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_count{job="spring-jvm"}[5m])
)
```

This is the **mean of pauses that occurred**, not p95/p99. If the window had zero GC events, division by 0 produces `NaN`/`Inf` or no useful value; dashboards should indicate "insufficient events" rather than treating it as an error. Before wiring this into an SLO alert, account for minimum event counts and real request latency impact.

**Apply `rate` before `sum`** to handle independent Counter resets across instances, then take the ratio. Do not write `rate(sum(...[5m]))`, which has invalid range/aggregation types and hides per-instance resets.

## 10. GC Pause p95: When Can You Use `histogram_quantile`?

A frequent mistake is seeing `jvm_gc_pause_seconds_count` and `_sum` and assuming p95 can be computed. Those two metrics **only provide event count and total duration**, not the distribution needed for quantiles.

Only when the endpoint **actually exports classic histogram buckets**, such as:

```text
jvm_gc_pause_seconds_bucket{le="0.01",action="...",cause="..."} ...
jvm_gc_pause_seconds_bucket{le="0.1",action="...",cause="..."} ...
jvm_gc_pause_seconds_bucket{le="+Inf",action="...",cause="..."} ...
```

can you write:

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, application, le) (
    rate(jvm_gc_pause_seconds_bucket{job="spring-jvm"}[5m])
  )
)
```

**Mandatory conditions:**

1. `_bucket` series exist and measure duration in seconds consistently.
2. Classic histograms carry `le`, which must be **preserved** during aggregation.
3. Aggregated histograms share compatible bucket boundaries and semantics.
4. Enough samples/events occurred in the window; do not draw strong conclusions from p95 over just a few events.
5. Distinguish classic histograms from native histograms if your project adopts the newer format; queries and export settings differ.

In Spring Boot/Micrometer, enabling histogram/SLO buckets requires **explicit configuration**; never assume it is on by default for every `Timer`. Overly broad distribution settings increase series count, bucket cardinality, and TSDB cost. Weigh whether you truly need GC pause quantiles or if count, average, max, and JFR suffice.

**Never call average pause "p95,"** and never compute service-wide p95 by averaging per-instance p95 values.

## 11. GC Allocation, Promotion, and Live Data: Measuring Collection Pressure

Some binders expose these metrics:

```promql
# Estimated allocation rate across GC cycles, bytes/s.
rate(jvm_gc_memory_allocated_bytes_total{job="spring-jvm"}[5m])
```

```promql
# Promotion rate, bytes/s.
rate(jvm_gc_memory_promoted_bytes_total{job="spring-jvm"}[5m])
```

```promql
# Live data size after GC, if collector supports it.
jvm_gc_live_data_size_bytes{job="spring-jvm"}
```

```promql
# Max data size of the GC pool, if available.
jvm_gc_max_data_size_bytes{job="spring-jvm"}
```

**Watch the semantics carefully:**

- `jvm_gc_memory_allocated_bytes_total` is an **estimate derived from GC/binder events**, not real-time instrumentation of every allocation instruction. It updates on GC events and may be absent on unsupported collectors.
- Promotion tracks data moving across generations in generational models; non-generational collectors may not report equivalent values.
- Live data size after GC may only update after certain GC types (such as full/major GCs). If no relevant GC has run, do not draw conclusions from `0` or stale values.
- `jvm_gc_max_data_size_bytes` is not a container memory limit and does not automatically equal `-Xmx`.

### Recognizing Memory Pressure

If allocation rate scales proportionally with request rate while used-after-GC stays flat, that is usually normal workload behavior. If live data/used-after-GC rises over time, GC pauses lengthen, and the container nears its limit, examine retained objects, cache growth, memory pressure, and GC tuning. Never pin a root cause on a single GC panel alone.

## 12. Thread Metrics: Live, Daemon, Peak, and States

Java uses threads for HTTP servers, executor pools, database workers, GC, and background tasks. The Micrometer JVM thread binder typically emits:

```promql
jvm_threads_live_threads{job="spring-jvm"}
```

```promql
jvm_threads_daemon_threads{job="spring-jvm"}
```

```promql
jvm_threads_peak_threads{job="spring-jvm"}
```

```promql
jvm_threads_states_threads{job="spring-jvm"}
```

**Meaning:**

| Metric | How to Read | What Cannot Be Concluded Directly |
| --- | --- | --- |
| Live threads | Number of live threads in the JVM | Number of active HTTP requests |
| Daemon threads | Number of live daemon threads | Number of threads created by app code |
| Peak threads | Peak live threads since JVM/binder start or reset | Cumulative total threads ever created |
| States | Threads grouped by Java thread state | CPU usage per thread or whether threads are deadlocked |

**Thread states are not instant root causes:**

- `RUNNABLE` in Java includes threads ready/running as well as some native I/O operations; it does not guarantee 100% CPU consumption.
- `BLOCKED` indicates waiting to acquire a monitor lock, not every kind of application "blocking."
- `WAITING` and `TIMED_WAITING` are completely normal for idle worker pools.
- `NEW`/`TERMINATED` threads may not appear when counting only live threads.

`state` label values in exposition are usually normalized strings, so **never guess label values** before inspecting raw `jvm_threads_states_threads` on your system.

### Reading Blocked Threads Once the Label Is Verified

If actual data uses `state="blocked"`:

```promql
jvm_threads_states_threads{
  job="spring-jvm",
  state="blocked"
}
```

When this spikes unusually, inspect `/actuator/threaddump`, thread dumps from `jcmd Thread.print`, profiling, and involved locks. **Do not alert simply because 1 blocked thread appears**: brief contention can be transient and normal. Evaluate persistence across multiple scrapes alongside load and request latency.

### Rising Thread Count Is Not Necessarily a Thread Leak

Thread pools scale with load, web servers maintain configured worker pools, schedulers keep sleeping threads, and the JVM runs GC/compiler threads. A stronger sign worth investigating is **live threads climbing steadily without dropping when traffic subsides**, accompanied by rising latency, memory, or OS thread count, confirmed via thread dumps.

## 13. Executor Pools and Virtual Threads Cannot Be Inferred from JVM Totals

`jvm_threads_live_threads` is a **JVM-wide thread total per binder**—it does not separate HTTP pool threads from scheduled executors or library threads. To diagnose thread-pool starvation:

1. Use live/state thread counts to spot broad symptoms.
2. Instrument individual executors using Micrometer executor binders or configured Spring/Actuator metrics.
3. Monitor `active`, `queued`, `pool.size`, and `pool.max`/queue capacity **by executor name**.
4. Check rejections, latency, timeouts, and backlogs in the application.

Executor metric names vary by binder/framework, so verify against `/actuator/metrics` and `/actuator/prometheus` for your app. Never assume Spring Boot automatically instruments every executor created manually with `new ThreadPoolExecutor(...)`.

### Java 21+ Virtual Threads

Virtual threads have a different model from platform threads. **Live platform thread count** does not reveal how many virtual threads exist or are awaiting scheduling. Micrometer supports virtual-thread metrics via dedicated dependencies/binders (e.g., `micrometer-java21`), and some scheduler metrics require newer JDKs and matching MXBeans.

Therefore:

- Do not apply a formula to `jvm_threads_live_threads` to estimate virtual threads.
- Do not assume virtual-thread metrics appear automatically simply because the runtime is Java 21.
- Check enabled dependencies and binders, JDK version, and feature support.
- When investigating pinning, stalled carrier threads, or scheduling delays, combine JFR, thread dumps, and specialized metrics rather than relying solely on basic JVM thread gauges.

## 14. Process Metrics: CPU, Uptime, and Scope Limits

The JVM runs as **an OS process** (or set of processes depending on topology). Process metrics usually come from OS/JMX beans and can be missing or carry different semantics across JDKs, containers, and OSes.

### 14.1. Process CPU Usage

```promql
process_cpu_usage{job="spring-jvm"}
```

This is typically a **normalized CPU usage ratio** reported by the runtime, not a CPU-seconds Counter. If the value is `0.6`, do not immediately label it "60% of container CPU limit": the JVM may normalize against **available processors** per cgroup/JVM flags/OS view. Verify JDK behavior, MXBeans, and how metrics are emitted under container CPU quotas.

Related metrics:

```promql
system_cpu_usage{job="spring-jvm"}
```

```promql
system_cpu_count{job="spring-jvm"}
```

CPU count reflects the JVM/OS bean's view, which may differ from physical host cores. If multiple JVM instances report system CPU, those measurements may reflect **the same host/cgroup scope**—never sum them and call it cluster-wide CPU.

### 14.2. Process CPU Time Counter

If supported by the JVM/OS:

```promql
process_cpu_time_seconds_total{job="spring-jvm"}
```

```promql
# CPU-seconds/second ~ CPU cores consumed by the process.
rate(process_cpu_time_seconds_total{job="spring-jvm"}[5m])
```

Unlike normalized `process_cpu_usage`, `rate(process_cpu_time_seconds_total[5m])` represents **equivalent CPU cores**. If the process consumes 1.6 CPU cores on average, the result is ~1.6. To compare against container quotas or CPU requests, fetch a verified limit metric separately—never slap "%" onto the raw rate output.

### 14.3. Uptime and Start Time

```promql
process_uptime_seconds{job="spring-jvm"}
```

```promql
process_start_time_seconds{job="spring-jvm"}
```

Uptime is seconds since process start; start time is typically a Unix timestamp. When the app restarts, uptime drops back to a small number and start timestamp updates. Use these two metrics to explain **Counter resets, GC meter restarts, or shifts in loaded classes and peak threads**.

### Be Careful with Restart Alerts

```promql
# Illustrates checking whether start timestamp changed in a window;
# only useful when the series persists continuously with stable target labels.
changes(process_start_time_seconds{job="spring-jvm"}[30m]) > 0
```

When a rollout replaces a Pod/instance and the `instance` label changes, a **new series** is created rather than updating the old timestamp in the same series; this expression may **miss many restarts**. In Kubernetes, use `kube-state-metrics` resource statuses/counters or event streams to track container restarts alongside JVM uptime.

## 15. Class Loading, Metaspace, and Direct Buffers

Not every "process memory growth" issue is a heap leak.

### Classes and Metaspace

```promql
jvm_classes_loaded_classes{job="spring-jvm"}
```

```promql
rate(jvm_classes_unloaded_classes_total{job="spring-jvm"}[5m])
```

```promql
# Filter pool by regex after verifying the actual id label.
jvm_memory_used_bytes{
  job="spring-jvm",
  area="nonheap",
  id=~".*Metaspace.*"
}
```

`jvm_classes_loaded_classes` is a Gauge; `jvm_classes_unloaded_classes_total` is a Counter. If loaded classes and Metaspace climb continuously, look into classloader retention, dynamic proxies, hot reloads, and plugin lifecycles; however, rising class count alone **does not prove** a classloader leak—an app can lazily load classes as new routes or code paths are exercised.

### Direct and Mapped Buffers

```promql
jvm_buffer_memory_used_bytes{job="spring-jvm"}
```

```promql
jvm_buffer_total_capacity_bytes{job="spring-jvm"}
```

```promql
jvm_buffer_count_buffers{job="spring-jvm"}
```

On supported JDKs, `id` separates direct vs. mapped buffer pools. These metrics help investigate native/off-heap memory, yet they **do not cover all native allocations**, code cache, thread stacks, or JNI/native library allocators. When container memory grows while heap stays flat, check cgroup metrics, container OOM events, Native Memory Tracking (when enabled and permitted), OS process stats, and application profiling.

## 16. PromQL Dashboard: A Minimal Yet Meaningful Panel Set

A dashboard for `orders-api` should present panels **per JVM instance**, accompanied by application, service, environment, and deployment markers. Expressions below assume Prometheus sets `job="spring-jvm"` and common tag `application` as in the lab.

| Panel | Illustrative Query | Unit / Notes |
| --- | --- | --- |
| Scrape health | `up{job="spring-jvm"}` | 0/1; does not replace metric presence |
| Heap used | `sum by(job,instance,application)(jvm_memory_used_bytes{area="heap"})` | bytes; add appropriate job filter |
| Heap committed | `sum by(job,instance,application)(jvm_memory_committed_bytes{area="heap"})` | bytes |
| Non-heap used | `sum by(job,instance,application)(jvm_memory_used_bytes{area="nonheap"})` | bytes |
| GC pauses / min | `60 * sum by(job,instance,application)(rate(jvm_gc_pause_seconds_count[5m]))` | pauses/min |
| GC pause time / s | `sum by(job,instance,application)(rate(jvm_gc_pause_seconds_sum[5m]))` | seconds/s |
| JVM live threads | `jvm_threads_live_threads{job="spring-jvm"}` | threads |
| Process CPU time rate | `rate(process_cpu_time_seconds_total{job="spring-jvm"}[5m])` | CPU cores, if metric exists |
| Process uptime | `process_uptime_seconds{job="spring-jvm"}` | seconds |

**Verify queries before copying:** several expressions in the table omit `job="spring-jvm"` inside the metric selector for brevity. In multi-job/multi-registry setups, include exact selectors to avoid mixing data from unrelated systems.

### Detailed Per-Instance Query Forms

```promql
sum by (job, instance, application) (
  jvm_memory_used_bytes{job="spring-jvm",area="heap"}
)
```

```promql
sum by (job, instance, application) (
  jvm_memory_used_bytes{job="spring-jvm",area="nonheap"}
)
```

```promql
sum by (job, instance, application) (
  rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
)
```

```promql
sum by (job, instance, application) (
  jvm_threads_live_threads{job="spring-jvm"}
)
```

When using Grafana variables, base filters on real labels such as `application`/`service`, `env`, and `cluster`/`namespace`/`pod`. Never mix `instance` values from jobs with different scrape paths assuming each line represents a single JVM.

### Three Dashboard Rules

1. **Clear units**: heap in bytes/MiB, CPU time rate in cores, GC pause in seconds, counts in events.
2. **Never hide missing data**: if a metric is absent, show no-data or unsupported status; never coerce missing values to 0 and pretend things are fine.
3. **Sufficient context**: place request rate, error rate, p95 latency, and deploy markers alongside JVM metrics to assess real user impact.

## 17. Recording Rules and Alerting Rules: Bounded Examples

### 17.1. Reusable Recording Rules

Create `jvm.rules.yml` in the lab environment:

```yaml
groups:
  - name: spring-jvm-recordings
    interval: 30s
    rules:
      - record: app_jvm:heap_used_bytes
        expr: |
          sum by (job, instance, application, service, env) (
            jvm_memory_used_bytes{job="spring-jvm",area="heap"}
          )

      - record: app_jvm:gc_pause_seconds:rate5m
        expr: |
          sum by (job, instance, application, service, env) (
            rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
          )

      - record: app_jvm:gc_pause_events:rate5m
        expr: |
          sum by (job, instance, application, service, env) (
            rate(jvm_gc_pause_seconds_count{job="spring-jvm"}[5m])
          )
```

These create new **instance-level** series, not a service-wide aggregate. Summing `jvm_memory_used_bytes` by `service` while dropping `instance` produces **total heap across multiple JVMs**, which no longer reflects per-process heap pressure and breaks thresholds.

Recording rules are also part of the metric contract: names, units, and output labels must stay consistent across Spring Boot/Micrometer changes.

### 17.2. Alerting on Missing Metrics Despite Successful Scrapes

```yaml
groups:
  - name: spring-jvm-telemetry
    rules:
      - alert: SpringJvmScrapeDown
        expr: up{job="spring-jvm"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus failed to scrape Spring Boot JVM"

      - alert: SpringJvmMemoryMetricMissing
        expr: |
          (up{job="spring-jvm"} == 1)
          unless on (job, instance)
          jvm_memory_used_bytes{job="spring-jvm",area="heap"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Spring Boot target is UP but heap memory metric is missing"
```

The `unless` rule only fits when every Spring Boot target **must emit at least one heap metric** and both sides share matching `job`/`instance` labels. If scraping succeeds yet JVM instrumentation was disabled or a different app type shares the job, adjust selectors or split jobs accordingly.

### 17.3. High GC Pause Time Alert

A **lab-threshold** example:

```yaml
groups:
  - name: spring-jvm-gc
    rules:
      - alert: SpringJvmHighGcPauseFractionLab
        expr: |
          sum by (job, instance, application) (
            rate(jvm_gc_pause_seconds_sum{job="spring-jvm"}[5m])
          ) > 0.1
        for: 10m
        labels:
          severity: info
        annotations:
          summary: "Sustained high recorded GC pause time"
```

The value `0.1` corresponds to ~0.1 seconds of recorded GC pause per second over the window—**not a production SLO standard**. Evaluate GC type, phase measurement, latency impact, traffic, and overload conditions before setting severity.

### 17.4. Why Not Write a Blanket "heap > 90%" Alert?

If the denominator is `jvm_memory_max_bytes` with a pool returning `-1` or not representing total JVM heap max, the ratio breaks. If the denominator is `jvm_memory_committed_bytes`, it answers a different question. If a container's memory limit is smaller than combined native + heap demand, the container can be OOMKilled before heap usage ever reaches 90% of `-Xmx`.

A sound production memory alert relies on a **finite, properly scoped limit definition**, sustained duration, and correlation with GC/live data and container OOM/restart signals. For suspected memory leaks, sustained growth **after multiple GC cycles** is far more informative than an instantaneous heap sample.

## 18. Controlled Lab: Observing GC, Threads, and Process Under Light Load

### 18.1. Creating a Small Demo Endpoint

If your project uses Spring Web, add a controller inside a component-scanned package:

```java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoController {

    @GetMapping("/demo/allocate")
    public String allocateSmallBuffer() {
        // Allocate only ~128 KiB per request.
        // Hold no static references; do not intentionally leak memory.
        byte[] payload = new byte[128 * 1024];
        int checksum = 0;
        for (int i = 0; i < payload.length; i += 4096) {
            payload[i] = (byte) (i & 0x7f);
            checksum += payload[i];
        }
        return "allocatedBytes=" + payload.length + ",checksum=" + checksum;
    }
}
```

This code is a **safe lab example**—never add arbitrary allocation endpoints in production. The allocation is fixed and small; GC may or may not trigger depending on heap size, collector, and request rate. Never call `System.gc()` in a loop to force results, and never expose unbounded allocation endpoints.

### 18.2. Sending a Bounded Batch of Requests

In a second terminal once the application is ready:

```bash
for i in 1 2 3 4 5 6 7 8 9 10; do
  curl -fsS 'http://127.0.0.1:8080/demo/allocate'
done
```

On PowerShell, use PowerShell loop syntax instead of copying Bash `for/do/done`.

Then inspect Prometheus:

```promql
jvm_memory_used_bytes{job="spring-jvm",area="heap"}
```

```promql
jvm_gc_pause_seconds_count{job="spring-jvm"}
```

```promql
jvm_threads_live_threads{job="spring-jvm"}
```

```promql
process_uptime_seconds{job="spring-jvm"}
```

What you can reliably expect is that **these JVM/process meters appear** when supported by the runtime. There is no guarantee 10 requests will trigger a new GC event or increase thread count: the JVM may already have ample heap/thread-pool headroom, and JIT/compiler activity operates independently.

### 18.3. Lab: Observing Process Restarts

In the lab, stop the app with `Ctrl+C`, restart it, and compare:

```promql
process_start_time_seconds{job="spring-jvm"}
```

```promql
process_uptime_seconds{job="spring-jvm"}
```

When target labels stay identical and scraping resumes, a newer start time and smaller uptime show a fresh process started. A brief `up=0` gap can appear while stopped; if `instance` changes, inspect old vs. new series by label.

### 18.4. Do Not Use Lab GC Results for Production Tuning

Small requests on an almost idle lab JVM do not reflect production allocation profiles, thread pools, heap sizing, or pause distributions. Proper GC tuning requires representative workloads, sufficient observation duration, GC logs/JFR, application latency, and real container limits.

## 19. Java Process and Container: Three Memory Boundaries to Distinguish

A containerized Java process involves:

1. **JVM heap max** from `-Xmx` or ergonomic JVM options.
2. **Off-heap/native process memory**: direct buffers, Metaspace, code cache, thread stacks, JNI/native allocations.
3. **Container/cgroup memory limit** enforced by Docker/Kubernetes, governing total memory accounted to the cgroup.

`jvm_memory_used_bytes{area="heap"}` measures **only heap**, not total container memory. Even with plenty of free heap space, the OS/OOM killer can terminate the container if total cgroup memory exceeds its limit.

### Memory Scope Diagram

```mermaid
flowchart TD
    C["Container / cgroup memory accounting"] --> P["Java process"]
    C --> O["Page cache / other cgroup components"]
    P --> H["Java heap<br/>jvm_memory_* area=heap"]
    P --> NH["Metaspace / Code Cache / native memory"]
    P --> T["Thread stacks"]
    P --> B["Direct/mapped buffers"]
    H --> GC["GC reclaims Java objects"]
```

When investigating "heap was only 60% yet the Pod got OOMKilled," check:

- `container_memory_working_set_bytes` or the relevant kubelet/cAdvisor cgroup metric **for the exact Pod/container**.
- Kubernetes resource limits and termination reason (`kube-state-metrics`/API/events).
- Direct buffer / non-heap metrics, Native Memory Tracking, or JFR where permitted.
- `-Xmx`, `-XX:MaxRAMPercentage`, container memory limits, and thread counts.
- Sidecars in the Pod (if limits apply at specific Pod/cgroup levels) and the right memory metric source.

### Process CPU and Container CPU Are Not Identical Either

`process_cpu_usage` reflects the **JVM process** via Micrometer's beans. `container_cpu_usage_seconds_total` from cAdvisor/kubelet tracks the **cgroup/container**. They can differ due to scope, normalization, sibling processes in the cgroup, GC/compiler/native work, and scrape timing. When comparing, normalize units (ratio vs. cores), labels, and identity. Never add both CPU metrics together as "total app CPU."

## 20. Labels, Cardinality, and Compatibility Across JVM/Micrometer Versions

### Common Labels

| Label | Role | Notes |
| --- | --- | --- |
| `job` | Prometheus scrape group | Do not rename casually if dashboards/rules filter on it |
| `instance` | Distinguishes target/replica | May change when Pod IP changes |
| `application` | Micrometer common tag | Use a stable name, e.g., `orders-api` |
| `service`, `env`, `cluster` | Scrape-pipeline labels | Assign a single owner; standardize values |
| `area` | `heap` or `nonheap` | Appears on certain memory metrics |
| `id` | Memory/buffer pool name | Depends on GC/JDK; not a stable business ID |
| `action`, `cause` | GC pause categorization | Names/domains vary by GC |
| `state` | Java thread state | Use only when the label actually exists on the series |

**Never attach `request_id`, `user_id`, `session_id`, `trace_id`, or error strings** to JVM metrics. Process-level metrics need no per-request labels; dynamic labels rapidly drive up cardinality and TSDB churn.

### Impact Across Many Replicas

Suppose 40 application instances each emit:

```text
30 memory pool series
10 GC pause series
15 thread + process + buffer series
------------------------------
55 series/instance × 40 instances ≈ 2,200 series
```

This is an **illustrative estimate**. Real counts depend on GC/JDK, labels, histogram buckets, GC event tags, meter filters, and active series. Enabling GC pause histograms with many buckets multiplies series significantly. If a Micrometer common tag like `version` changes on every release, every new release produces fresh series, increasing churn and complicating selectors.

### Preserving Names and Meaning Across Upgrades

When upgrading Spring Boot, Micrometer, Java, or switching garbage collectors:

1. Diff `/actuator/metrics` before/after.
2. Diff `/actuator/prometheus` exposition, including `TYPE`, metric names, `area/id/action/cause/state` labels, and presence of `_bucket`.
3. Audit recording/alerting rules for selectors hardcoded to `id="G1 Old Gen"`.
4. Distinguish **schema-changed** metrics from metrics unsupported by the new runtime/JDK.
5. Test queries, no-data handling, and cardinality across target JVM versions and GC algorithms before production rollout.

Avoid silently changing a metric's meaning under the same name. For long-lived dashboards, prefer stable aggregates like `area="heap"` and verified limit rules rather than permanent dependencies on G1-specific pool names.

## 21. Runbook When Metrics Vanish or Charts Mislead

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `/actuator/prometheus` returns 404 | Missing registry dependency, endpoint not exposed, different base path/port | Check dependencies, `management.endpoints.web.exposure.include`, management port |
| HTTP 401/403 | SecurityFilterChain or network policy guarding management | Verify allowed auth, scrape permissions, TLS/auth |
| Prometheus target `DOWN` | Wrong `metrics_path`, DNS/network/port/timeout | Targets page and `lastError` |
| `up=1` yet `jvm_memory_used_bytes` empty | JVM binder disabled, meter filter, wrong query/labels | Compare raw endpoint and `/actuator/metrics/jvm.memory.used` |
| `jvm_memory_max_bytes` is negative | Pool has no defined maximum | Inspect `area/id`; do not use as ratio denominator |
| Heap used shows a sawtooth rise | Normal allocation/GC | Check post-GC trend, pause count, and workload |
| Heap steady yet OOMKilled | Native memory/container limit | K8s events, cgroup memory, buffers, thread stacks |
| `jvm_gc_pause_seconds_count` flat | No new GCs in window, or different binder/collector | Check raw metric, process uptime, GC logs/JFR |
| No `jvm_gc_pause_seconds_bucket` | Histogram not enabled or registry doesn't export buckets | Do not use `histogram_quantile`; configure intentionally if needed |
| Avg GC pause shows NaN | Division by `rate(count) = 0` | Check minimum events; handle no-events explicitly |
| `jvm_threads_live_threads` climbs steadily | Rising load, pool scaling, or thread leak | Load, states, thread dumps/executor metrics |
| Some BLOCKED thread samples appear | Transient or expected lock contention | Check duration and request latency |
| `process_cpu_usage` "disagrees" with cAdvisor | Different scope/normalization/limits | Compare CPU time rate, cgroup quota, JDK container awareness |
| `process_uptime_seconds` resets | JVM restart | Check start time, deploy markers, container restarts |
| `id="G1 Old Gen"` empty after GC switch | Pool names changed | Query raw `id`; review GC/JDK |
| Grafana "No data" after Micrometer upgrade | Metric name/tag conventions or job labels changed | Exposition diff, raw selector, config/relabeling |
| TSDB series surge | Histograms, dynamic common tags, duplicate scrapes | `count by(__name__)`, target count, scrape samples |

### Layered Diagnostic Sequence

**Step 1 — Process and config:** is the app running with matching Spring Boot version, Actuator, and registry dependencies?

**Step 2 — HTTP:** do `/actuator/health`, `/actuator/metrics`, and `/actuator/prometheus` return valid responses? Are security and management port configured properly?

**Step 3 — Scrape:** are `up{job="spring-jvm"}`, `scrapeUrl`, `job/instance` labels, scrape errors, and relabeling clean?

**Step 4 — Metric presence:** inspect **raw** `jvm_memory_used_bytes`, `jvm_gc_pause_seconds_count`, `jvm_threads_live_threads`, and `process_cpu_usage` before narrowing labels or aggregating.

**Step 5 — Semantics:** verify memory `area/id`, GC collector, count/sum/buckets, thread state labels, and CPU units.

**Step 6 — Container:** when JVM metrics do not explain OOM or CPU issues, compare cgroup, runtime, kubelet/cAdvisor, host, and resource limits.

**Step 7 — Users:** correlate with latency, error ratio, throughput, and deployment timeline. An unusual infrastructure metric alone does not prove an SLO breach.

**Step 8 — Fix and regression check:** fix config/instrumentation, re-verify PromQL/alerts/Grafana, and add tests checking JVM metric presence and labels.

## 22. Practice Exercises with Suggested Answers

### Exercise 1 — Meter Name or Prometheus Name?

You want to inspect heap used in Actuator and Prometheus. Which two names apply?

**Answer:** use `/actuator/metrics/jvm.memory.used?tag=area:heap` in Actuator; use `jvm_memory_used_bytes{area="heap"}` in Prometheus. Never swap dot notation and underscores/units between the two APIs.

### Exercise 2 — Used, Committed, and Max

A memory pool reports `used=100 MiB`, `committed=128 MiB`, `max=-1`. Can you compute what percentage of max the pool is using?

**Answer:** you cannot compute a finite max percentage because `max=-1` means undefined. You can compute `used/committed = 100/128 ≈ 78.1%`, but that is **not % of heap max**, and certainly not % of container memory limit.

### Exercise 3 — Computing Average GC Pause

Over 5 minutes, `increase(jvm_gc_pause_seconds_count[5m])` is 20 and `increase(jvm_gc_pause_seconds_sum[5m])` is 0.6 seconds (same label set after aggregation). What is the average pause?

**Answer:** 0.6 / 20 = 0.03 seconds = 30 ms/event. You cannot derive p95/p99 from these two numbers; you need histogram buckets or a dedicated distribution source.

### Exercise 4 — GC Pause Rate vs. GC Frequency

Two JVMs both have 10 pauses/minute. JVM A totals 0.1 s/minute paused; JVM B totals 8 s/minute paused. Which has higher latency pressure?

**Answer:** JVM B has a markedly higher total pause duration, though you still need to check individual pause sizes, collector semantics, request latency, and SLO impact. Counting GC events without duration can mislead.

### Exercise 5 — Process CPU vs. CPU Cores

A PromQL query returns:

```promql
rate(process_cpu_time_seconds_total{job="spring-jvm"}[5m]) = 1.5
```

Does this mean the process is using "150% of its CPU limit"?

**Answer:** no. This is approximately **1.5 CPU cores**. To express against a quota, you need a finite, verified core limit for that process/container and divide 1.5 by that limit; do not confuse it with `process_cpu_usage`.

### Exercise 6 — Thread States

`jvm_threads_states_threads{state="waiting"}` rises, yet request p95 is unchanged and CPU is low. Should you conclude a deadlock?

**Answer:** no. Idle worker pools also sit in WAITING. Check thread dumps, lock/deadlock detection, executor queues, and app health. Thread counts by state are signals, not final diagnoses.

### Exercise 7 — Healthy Heap Yet Container OOM

Heap used is ~55% of confirmed heap max, yet Kubernetes reports `OOMKilled`. Propose at least four investigation areas.

**Answer:** (1) check cgroup memory resource limits, (2) native/off-heap, direct buffers, Metaspace, (3) thread stacks/thread counts, (4) page cache/other processes sharing the cgroup, (5) container events/OS logs and short spikes between scrapes, (6) JVM heap sizing/`-XX:MaxRAMPercentage`.

### Exercise 8 — Missing Histogram Buckets

The application emits only `jvm_gc_pause_seconds_count` and `_sum`. Someone proposes:

```promql
histogram_quantile(0.99, rate(jvm_gc_pause_seconds_sum[5m]))
```

**Answer:** invalid: `histogram_quantile` requires a histogram distribution (classic buckets with `le` or a matching native histogram). `_sum` alone cannot give p99. You can compute mean pause from `_sum / _count` after `rate`, or deliberately instrument a histogram if quantiles are genuinely required.

### Exercise 9 — Switching GC Collectors

After switching from G1 to another collector, a dashboard filtering `id="G1 Old Gen"` goes blank while `up=1`. Where is the issue?

**Answer:** pool IDs are JVM/collector-specific and `G1 Old Gen` may no longer exist. Inspect raw `jvm_memory_used_bytes{area="heap"}` and `id` values; update dashboards/recording rules to a stable contract rather than coalescing missing data to 0.

### Exercise 10 — CPU Throttling and GC

The app shows rising GC pauses and high container CPU throttling. Can you conclude GC is causing all the throttling?

**Answer:** not enough evidence yet. GC uses CPU, but application threads, JIT/compiler, and other threads share the CPU quota. Check CPU profiles, GC logs/JFR, container throttling, app throughput, and quotas to establish timing relationships.

### Exercise 11 — Missing Target vs. Missing Metric

`up{job="spring-jvm"}=1`, yet `jvm_memory_used_bytes{area="heap"}` is empty. What should you inspect first?

**Answer:** raw `/actuator/prometheus`, `/actuator/metrics/jvm.memory.used`, Micrometer binders/meter filters, post-ingest `area` labels, and `metric_relabel_configs`. Do not conclude the JVM has no heap.

### Exercise 12 — Designing a Meaningful Dashboard

Propose five panels for a multi-replica Spring Boot service.

**Suggested answer:** (1) heap used and committed **per instance**, (2) GC pause time rate/average alongside event count, (3) live/blocked threads, (4) process CPU cores/uptime per instance, (5) request latency/error rate per service; plus scrape health, deploy annotations, and no-data checks. Never sum heap across all JVMs and label it "heap % of one Pod."

## 23. Summary Checklist and References

### Production Readiness Checklist for JVM Metrics

- [ ] Spring Boot Actuator and Micrometer Prometheus registry configured with matching dependencies/versions.
- [ ] `/actuator/prometheus` exposed over a secure channel; `/actuator/metrics` used only for authorized diagnostics.
- [ ] Prometheus scrapes the right `metrics_path`/network/port; `up=1` and raw JVM series are present.
- [ ] Verified **Micrometer meter names vs. Prometheus metric names** and live labels.
- [ ] Heap/non-heap, pool `id`, used/committed/max interpreted properly; `-1` max never used as a denominator.
- [ ] Working set/used-after-GC and live data interpreted in GC collector/JDK context.
- [ ] GC `_count` and `_sum` processed with `rate`/`increase`; mean is never mislabeled as p95.
- [ ] `histogram_quantile` used only when appropriate buckets/native histograms exist.
- [ ] Live/state thread metrics not confused with executor backlogs or deadlocks.
- [ ] CPU time rate (cores), normalized CPU usage (ratio), and container CPU limits distinguished.
- [ ] Process uptime/start time, deployment markers, and Counter resets interpreted properly.
- [ ] Container memory/CPU cross-checked with JVM metrics during OOM/throttling investigations.
- [ ] Dashboards and recording/alerting rules use stable `job/instance/application/service/env` labels.
- [ ] No high-cardinality labels or sensitive data; histogram buckets fit within TSDB budgets.
- [ ] Runbooks exist for when a JVM metric family disappears or changes after a JDK/Micrometer upgrade.
- [ ] JVM metrics read **alongside application latency/errors/throughput**, never replacing SLO signals.

### Technical References

- **Spring Boot Actuator — Metrics:** https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- **Spring Boot Actuator — Endpoints:** https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- **Micrometer — JVM metrics:** https://docs.micrometer.io/micrometer/reference/reference/jvm.html
- **Micrometer — Histograms and Percentiles:** https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html
- **Prometheus — Query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — Metric and label naming:** https://prometheus.io/docs/practices/naming/

All metric names, label sets, and behaviors described here must be verified against your **running JDK, collector, Spring Boot, Micrometer, and Prometheus versions**. When a feature is unsupported, consult official docs to confirm specific configuration rather than fabricating series so a Grafana panel always draws a line.

**Conclusion:** Micrometer and Spring Boot Actuator bring critical JVM signals into Prometheus: **heap/non-heap, GC pauses, allocation, threads, classes, buffers, CPU, and process age**. Turning those signals into reliable observability requires using the right units and metric types, choosing the right pool/process/container level, verifying presence before computing ratios, and understanding how GC/JDK affect labels. Combining JVM metrics with cgroup/host metrics, verified PromQL, and tested recording/alerting rules makes Grafana a genuinely diagnostic tool rather than a source of misleading charts.
