# Organizing JVM, Heap, GC, and Thread Panels with Context

## Learning objectives

After this lesson, learners will be able to:

- Explain the relationships among the JVM process, heap, non-heap memory, garbage collection (GC), threads, and Java application performance.
- Design a Grafana dashboard with a reading flow from **process health → memory → GC → threads → application signals**, using service, environment, instance, and runtime version as context.
- Distinguish heap used, committed, and max; non-heap memory; memory pools; direct buffers; and container memory.
- Choose the right panels, units, aggregations, and PromQL for memory usage, GC frequency/pauses, thread counts/states, and CPU.
- Identify post-GC heap trends, rising GC pauses, abnormal thread pools, blocked threads, and resource exhaustion risks.
- Distinguish Micrometer metric naming from JMX Exporter naming and verify the actual schema before copying queries.
- Organize variables, repeated panels, transformations, and data links to transition from service overview to a specific instance.
- Combine JVM metrics with logs, GC logs, traces, and Kubernetes/container metrics to investigate root causes.
- Design alerts based on baselines and sustained durations, avoiding a single universal threshold for all applications.
- Document context-aware conclusions stating instance, workload, time range, metric semantics, and data limitations.

## 1. Why does a JVM dashboard need context?

A rising heap chart alone does not prove a memory leak. A high thread count alone does not prove threads are stuck. Long GC pauses can be a symptom of heap pressure, allocation bursts, object retention, or changing workloads. Operators need to view signals together and know **which JVM, which service, which environment, which workload, and over what time range they are looking at**.

A good JVM dashboard answers these questions:

- Is the process running and is scraping working?
- How much heap is used, how much is committed, and what is the maximum limit?
- After each GC, does heap drop back to baseline or keep climbing?
- Is GC running more frequently or pausing longer than usual?
- Have thread counts and state distributions changed?
- Are CPU, container memory, and request latency rising together?
- Is a specific instance behaving differently from the remaining replicas?

A dashboard with only a "Heap Used" panel lacks context. Viewers need heap max, committed, GC activity, process uptime, instance, and load level to interpret the number.

## 2. JVM observability model

The JVM runs inside an OS process or container. The heap is the memory area for object allocation; non-heap includes areas such as Metaspace and Code Cache. The JVM also manages threads, class loading, buffers, and other runtime activities.

~~~mermaid
flowchart TD
    A["Java application process"] --> B["Heap memory"]
    A --> C["Non-heap memory"]
    A --> D["Threads"]
    A --> E["GC activity"]
    A --> F["CPU / uptime"]
    B --> G["Grafana JVM dashboard"]
    C --> G
    D --> G
    E --> G
    F --> G
    G --> H["Prometheus metrics"]
    G --> I["Loki logs / GC logs"]
    G --> J["Tempo traces"]
    G --> K["Container / host metrics"]
~~~

Metrics are typically collected via Micrometer, JMX Exporter, OpenTelemetry, or compatible exporters. Metric names, labels, and level of detail depend on instrumentation.

### 2.1. Signal groups

| Group | Question | Common metrics/sources |
| --- | --- | --- |
| Process | Is the JVM alive and scrapable? | `up`, process uptime, start time |
| Heap | How much heap is used and still available? | used, committed, max by area/pool |
| Non-heap | Is Metaspace/Code Cache growing abnormally? | memory pools |
| GC | How often does GC run and how long does it pause? | pause count/sum, collector metrics |
| Threads | How many threads exist and in what states? | live, daemon, peak, state |
| CPU | Is the process consuming high CPU? | process/system CPU |
| Buffers | Are direct/mapped buffers growing? | buffer memory/capacity |
| Runtime | Which JVM/JDK and instance is running? | JVM info, version, labels |

Not every exporter provides all groups. The dashboard should clearly indicate which panels lack metrics or instrumentation.

## 3. Identify the metric source before writing PromQL

A common mistake is taking a Micrometer query and applying it to JMX Exporter, or vice versa. Two sources can describe the same concept with different metric names and labels.

### 3.1. Micrometer example

Micrometer with the Prometheus registry typically exports JVM metrics such as:

| Concept | Common name | Possible labels |
| --- | --- | --- |
| Heap/non-heap used | `jvm_memory_used_bytes` | `area`, `id` |
| Heap/non-heap committed | `jvm_memory_committed_bytes` | `area`, `id` |
| Heap/non-heap max | `jvm_memory_max_bytes` | `area`, `id` |
| GC pause timer | `jvm_gc_pause_seconds_count`, `jvm_gc_pause_seconds_sum` | `action`, `cause` |
| Live threads | `jvm_threads_live_threads` | usually no pool label |
| Daemon threads | `jvm_threads_daemon_threads` | usually no pool label |
| Peak threads | `jvm_threads_peak_threads` | usually no pool label |
| Threads by state | `jvm_threads_states_threads` | `state` |
| Buffer memory | `jvm_buffer_memory_used_bytes` | `id` |
| Buffer capacity | `jvm_buffer_total_capacity_bytes` | `id` |

Exact names may vary across Micrometer versions, registries, and instrumentation. Check actual Prometheus targets/series.

### 3.2. JMX Exporter example

JMX Exporter maps MBeans to Prometheus metrics via rules. Metric names are determined by rule configurations; examples you might see include:

- `jvm_memory_bytes_used`
- `jvm_memory_bytes_committed`
- `jvm_memory_bytes_max`
- `jvm_gc_collection_seconds_count`
- `jvm_gc_collection_seconds_sum`
- `jvm_threads_current`
- `jvm_threads_daemon`

These are merely common names found in sample exporter configs, not a mandatory schema. Custom rules can change names, labels, and aggregations.

### 3.3. Inspect actual metrics in Prometheus

Before building the dashboard:

1. Open the Prometheus expression browser or Grafana Explore with Prometheus.
2. Search for prefix `jvm_`.
3. Expand a series and inspect all labels.
4. Confirm units and metric type (counter, gauge, histogram/timer).
5. Verify the metric appears on all instances.
6. Record label mappings for service, environment, cluster, namespace, and instance.

Do not build panels around an assumed metric name and leave them showing No data in production. Verify the schema first.

## 4. Organizing the dashboard by operational questions

An easy-to-read layout puts overview signals first, followed by memory, GC, and thread details.

~~~text
JVM / Java Runtime – Service Overview
  Environment | Cluster | Namespace | Service | Instance | JDK

  Row 1 – Process health
    [Targets up] [JVM uptime] [Process CPU] [Container memory]

  Row 2 – Memory
    [Heap used / committed / max]
    [Heap usage %]
    [Non-heap by pool]
    [Direct / mapped buffers]

  Row 3 – Garbage collection
    [GC pause count rate]
    [Average pause duration]
    [Total pause time]
    [GC pause distribution, if histogram exists]

  Row 4 – Threads
    [Live / daemon / peak threads]
    [Threads by state]
    [Blocked / waiting trend]

  Row 5 – Investigation
    [Selected instance details]
    [GC / application logs]
    [Related traces and deployment context]
~~~

### 4.1. Read from overview to detail

On-call engineers should first know which service is abnormal, then identify the specific instance and open relevant panels. Do not put dozens of memory pools and thread states at the top of the dashboard before viewers even know whether the service is healthy.

### 4.2. Each row should answer one question

| Row | Question |
| --- | --- |
| Process health | Is the JVM still running and scrapable? |
| Memory | How are heap/non-heap/buffers changing? |
| GC | Is the JVM collecting frequently or pausing for long? |
| Threads | Are thread counts rising, blocked, or imbalanced across states? |
| Investigation | Which logs/traces/deployments explain the signal? |

### 4.3. Always display the active scope

Place variables at the top of the dashboard: environment, cluster, namespace, service, and instance. If the dashboard aggregates the whole service, the title must state so clearly. If filtering to a single instance, panels must display the corresponding instance.

Do not let viewers confuse "heap used of one JVM" with "total heap across 6 replicas".

## 5. Variables and labels for JVM dashboards

Commonly useful variables:

| Variable | Purpose | Example |
| --- | --- | --- |
| `environment` | Environment | production |
| `cluster` | Cluster running the app | prod-ap-southeast |
| `namespace` | Namespace | commerce |
| `service` | Application/service name | checkout |
| `instance` | One JVM target | 10.0.2.15:8080 |
| `pod` | Kubernetes pod if applicable | checkout-7f9c... |
| `jdk_version` | Runtime version if label exists | 21 |

### 5.1. Selection order

A multi-replica dashboard should let users select environment → cluster → namespace → service → instance. Dependent variables must refresh based on upstream choices so instance lists do not mix environments.

### 5.2. Multi-value and All

If the `instance` variable allows selecting multiple JVMs, PromQL selectors typically use regex matchers:

~~~promql
jvm_memory_used_bytes{
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
~~~

The All value must be configured to match allowed regex. Do not use an exact matcher when a variable can hold multiple values and expect it to act as OR automatically.

### 5.3. Preserving labels during aggregation

Query:

~~~promql
sum by (service) (jvm_memory_used_bytes{area="heap"})
~~~

leaves only the `service` dimension. This query can be useful for an overview, but cannot be used to compare individual instances once labels are dropped. For JVM dashboards, detailed panels should generally retain `service` and `instance`.

### 5.4. Do not use request ID or thread ID as labels

High-cardinality labels like request ID, trace ID, or thread name can cause Prometheus series counts to grow dramatically. Do not add them as labels just for drilldown. Keep trace IDs in logs/traces and use exemplars/data links when supported.

## 6. Understanding heap: used, committed, and max

The heap is the memory region used to allocate objects. The garbage collector reclaims unreachable objects per the JVM memory management model.

Three concepts to distinguish:

- **Used:** amount of heap currently in use.
- **Committed:** amount of memory the JVM has committed for heap use.
- **Max:** maximum limit the JVM can use for the heap per config/runtime.

Normally:

~~~text
Used ≤ Committed ≤ Max
~~~

This is the usual relationship when interpreting heap; metric values may be absent or undefined for certain memory pools.

### 6.1. Example

| Quantity | Value |
| --- | ---: |
| Heap used | 3.2 GiB |
| Heap committed | 4.0 GiB |
| Heap max | 6.0 GiB |
| Used / max | 53.3% |
| Used / committed | 80% |

Used/max indicates the ratio against the maximum limit. Used/committed indicates how full the committed region is. The two ratios answer two different questions.

### 6.2. Rising heap used does not prove a memory leak

Heap used can rise while workloads allocate many objects and then drop after GC. A more concerning trend is **post-GC heap level** climbing steadily over multiple cycles under similar workload without returning to baseline.

To conclude a leak, inspect:

- Post-GC heap across multiple cycles.
- Allocation rate and object retention.
- GC logs or heap dumps when needed.
- Workload, traffic, and cache behavior.
- Application lifetime and release changes.

### 6.3. Max does not always have a valid value

Some memory pools may not provide a clear max limit; exporters may omit the series or return a special value. Never divide by 0, negative values, or a meaningless max. For non-heap, never assume max is always defined.

## 7. Heap panels: organization and units

### 7.1. Used / Committed / Max panel

A Time series panel can plot three series:

~~~promql
sum by (service, instance) (
  jvm_memory_used_bytes{area="heap"}
)
~~~

~~~promql
sum by (service, instance) (
  jvm_memory_committed_bytes{area="heap"}
)
~~~

~~~promql
sum by (service, instance) (
  jvm_memory_max_bytes{area="heap"}
)
~~~

These queries assume Micrometer metrics and `area`, `service`, `instance` labels. If your exporter uses different names, adjust to the actual schema.

### 7.2. Heap Used % panel

When the `max` metric has positive values and aggregates cleanly by pool:

~~~promql
100 *
sum by (service, instance) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (service, instance) (
  jvm_memory_max_bytes{area="heap"} > 0
)
~~~

This query illustrates the used/max ratio across pools with positive max. Before using it, verify exported memory pools have valid max values and summed max reflects the heap limit. Otherwise, use a separate used/committed/max panel or an aggregated heap metric from a reliable source.

Panel unit is **percent (0–100)** because the query already multiplies by 100. If the query returns a 0–1 ratio, pick the matching unit and do not multiply by 100 again.

### 7.3. Do not simply sum all instances and divide

A service total heap panel can compute:

~~~promql
sum by (service) (
  jvm_memory_used_bytes{area="heap"}
)
~~~

This sum is useful for knowing total memory consumed by the fleet. However, it cannot detect a single nearly full instance if other instances remain low. Always include per-instance panels or suitable min/max/quantiles alongside the sum.

### 7.4. Use Table panels to compare replicas

A Table can display service, instance/pod, heap used, committed, max, heap used %, and JVM uptime. Sort descending by heap used % to spot instances under high pressure. Never display only the service total.

## 8. Non-heap, Metaspace, and Code Cache

Non-heap memory contains runtime areas outside the Java object heap. Commonly observed pools:

- **Metaspace:** class metadata.
- **Compressed Class Space:** metadata for compressed class pointers when used by the JVM.
- **Code Cache:** native code generated by the JIT compiler.

### 8.1. Non-heap panel by area and pool

With Micrometer:

~~~promql
sum by (service, instance, id) (
  jvm_memory_used_bytes{area="nonheap"}
)
~~~

Use `id` to distinguish pools like Metaspace or Code Cache. Pool names depend on JVM vendor/version and GC/runtime.

### 8.2. Rising Metaspace

Rising Metaspace can relate to:

- Many classes being loaded.
- Dynamic class generation/proxies.
- Classloaders retaining references and failing to unload.
- Framework/plugin or redeploy behavior.

Do not conclude a classloader leak from one upward line alone. Cross-check class loading/unloading metrics, deployments, heap/classloader analysis, and logs.

### 8.3. Code Cache

Code Cache holds compiled code. When this region faces pressure, JIT compilation can be affected. Specific metrics vary by exporter; if absent, use JMX/runtime diagnostics rather than creating panels with non-existent metrics.

### 8.4. Do not apply Heap Max logic to non-heap

Non-heap pools may lack a max or have different semantics. Do not show "Non-heap used %" by dividing by max if the denominator is invalid. Use used and committed, or an explicitly defined limit from JVM configuration.

## 9. Direct and mapped buffers

Java NIO can use direct buffers allocated off-heap. Stable heap usage does not mean the process isn't growing in memory. Direct/mapped buffers can consume native memory and impact container limits.

With Micrometer, common metrics include:

~~~promql
sum by (service, instance, id) (
  jvm_buffer_memory_used_bytes
)
~~~

Capacity:

~~~promql
sum by (service, instance, id) (
  jvm_buffer_total_capacity_bytes
)
~~~

Monitor `id` such as `direct` or `mapped` if provided by the exporter. Buffer memory/capacity is not the same as heap used/committed.

### 9.1. Heap is stable but container memory rises

You may need to inspect direct buffers, thread stacks, Metaspace/Code Cache, native libraries, memory-mapped files, JVM native memory overhead, and sidecar/container processes if cgroup metrics include them.

Do not attribute the entire difference between container memory and heap to a single source without measuring.

## 10. Garbage collection: counts, duration, and pauses

GC reclaims memory from unreachable objects. Depending on collector (G1, ZGC, Shenandoah, Parallel, Serial), pause characteristics and concurrent work differ. Dashboards should monitor **frequency**, **pause duration**, and **post-GC heap trend**.

### 10.1. GC pause count rate

With a Micrometer timer:

~~~promql
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
~~~

This is the rate of pauses/second over a 5-minute window. Metric names/labels depend on Micrometer and runtime. Some exporters provide GC collection counts under different names.

### 10.2. Average GC pause duration

~~~promql
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_sum[5m])
)
/
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
~~~

This is average pause duration per event in the window, provided timer `count`/`sum` share the same schema. Panel unit is seconds or milliseconds depending on display settings. To display ms, multiply the result by 1000.

### 10.3. Total pause time rate

~~~promql
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_sum[5m])
)
~~~

The result is accumulated pause seconds per second of wall-clock time in the window. It helps observe trends in time spent paused; do not call it CPU utilization. Interpreting it as a wall-clock percentage is only valid if timer semantics hold and pauses are not summed in overlapping ways that distort the ratio.

### 10.4. Percentiles only when histogram buckets exist

If the exporter is configured to export histogram buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, instance, le) (
    rate(jvm_gc_pause_seconds_bucket[5m])
  )
)
~~~

You cannot compute accurate p95 from `_sum` and `_count` alone. If `_bucket` metrics do not exist, use average and total pause time or configure histograms appropriately; do not invent metric names.

### 10.5. Distinguishing collector and cause

GC metrics may carry `action`/`cause` labels or collector names. Keep those labels if helpful to separate young/mixed/full GC, but do not assume identical names/labels across JDKs and exporters. Use clear legends so viewers know which event types are being compared.

## 11. Reading GC alongside heap

A single GC panel cannot explain memory pressure. Place GC pause count/time next to heap used/committed/max to see their relationship.

### 11.1. Common patterns

| Observation | May suggest | Further check needed |
| --- | --- | --- |
| Heap used rises then drops after GC | Normal allocation | Workload and baseline |
| Post-GC heap rises across cycles | Retained objects or increased workload | Heap dump, object histogram, releases |
| GC pause count increases | More GC events | Allocation rate, collector, traffic |
| Average pause increases | Each pause takes longer | Heap size, live set, collector logs |
| Full GC occurs frequently | Memory pressure or abnormal configuration | GC logs, heap dump, JVM flags |
| Heap stable, direct buffers rise | Native/direct memory pressure | Buffer pools, container memory |

These patterns are investigation clues, not automatic diagnoses.

### 11.2. Observing post-GC levels

To separate allocation bursts from retained heap, observe the low points of heap after each GC. Periodic metric scraping may miss the exact instant right after GC; GC logs or event-level telemetry provide finer detail.

### 11.3. Young GC vs. Full/Major GC

Names and semantics of GC types depend on collector/JDK. Do not label every event named "major" as a Full GC across all runtimes. Use collector/cause attributes or the actual JVM's GC logs.

## 12. Threads: counts and states

The JVM manages platform threads and may also have virtual threads depending on JDK/runtime. Traditional thread metrics do not necessarily fully reflect virtual threads in all instrumentation.

### 12.1. Live, daemon, and peak

Micrometer commonly provides:

~~~promql
jvm_threads_live_threads
~~~

~~~promql
jvm_threads_daemon_threads
~~~

~~~promql
jvm_threads_peak_threads
~~~

These gauges track live threads, daemon threads, and peak since JVM startup or reset per exporter semantics. With multiple JVMs, keep `service` and `instance`.

### 12.2. Threads by state

~~~promql
sum by (service, instance, state) (
  jvm_threads_states_threads
)
~~~

Common states:

- **RUNNABLE:** thread may be running or ready to run; does not guarantee it is actively using CPU.
- **BLOCKED:** thread waiting on a monitor lock.
- **WAITING:** thread waiting indefinitely for a condition/signal.
- **TIMED_WAITING:** thread waiting with a timeout, e.g., sleep or timed wait.
- **NEW/TERMINATED:** lifecycle states that may be reported depending on instrumentation.

Not every exporter outputs all states or uses the same casing in labels.

### 12.3. Blocked threads

~~~promql
sum by (service, instance) (
  jvm_threads_states_threads{state="blocked"}
)
~~~

A few blocked threads briefly can be normal. A sustained upward trend, paired with latency and thread pool saturation, warrants investigating lock contention.

### 12.4. WAITING does not mean stuck

Worker threads waiting on a queue, connection pool, or executor can sit in WAITING/TIMED_WAITING when idle. A large number of WAITING threads can be normal thread pool behavior. Examine states over time alongside pool configuration, queue size, task rate, and request latency.

### 12.5. Deadlocks require dedicated diagnostics

Not every Micrometer/JMX metric set includes a default deadlock gauge. To monitor deadlocks:

- Verify whether JMX beans or exporter rules expose deadlocked thread counts.
- Use thread dumps or JMX diagnostics during incidents.
- Cross-check thread IDs, lock owners, and stack traces.
- Document custom metrics if the organization instruments them directly.

Thread dumps can be large and contain sensitive data; store/share according to operational policy.

## 13. Process CPU, uptime, and JVM identity

CPU helps distinguish thread contention from CPU saturation. For example, Micrometer can provide:

~~~promql
process_cpu_usage
~~~

Values are typically a 0–1 ratio; multiply by 100 to display percentage:

~~~promql
100 * process_cpu_usage
~~~

`system_cpu_usage` may represent system CPU usage per instrumentation semantics. Do not confuse process CPU with host CPU or container CPU limit.

### 13.1. JVM uptime

~~~promql
process_uptime_seconds
~~~

Uptime dropping to a low value can signal a recent process restart. If this metric does not exist, use `process_start_time_seconds` or an equivalent runtime metric.

### 13.2. Distinguishing restart from memory recovery

Heap used dropping suddenly to a low value could be caused by GC, or by a JVM restart. Cross-check uptime/start time, pod/container restart count, process labels and instance identity, `up`, and scrape gaps.

Do not conclude GC just freed heap if the process actually restarted.

### 13.3. JVM version and collector

If `jvm_info` metrics or resource labels contain JDK/vendor/version, use them as context or annotations. Comparing two instances running different collectors/JDKs can lead to wrong conclusions unless runtimes are clearly noted.

## 14. Panel types, units, and legends

Choose visualizations according to the question:

| Data | Visualization | Suggested unit |
| --- | --- | --- |
| Heap used/committed/max | Time series | bytes (IEC) |
| Heap used/max ratio | Time series or Gauge | percent (0–100) |
| Memory pool by ID | Bar chart/Table | bytes (IEC) |
| GC pause count rate | Time series | events/s |
| Average pause | Time series | milliseconds |
| GC pause total time rate | Time series | seconds/s |
| Live/peak threads | Time series/Stat | short |
| Threads by state | Time series/Bar chart | short |
| Process CPU ratio | Time series/Gauge | percent |
| JVM uptime | Stat/Time series | seconds or duration |

### 14.1. Context-rich legends

A helpful legend can show:

~~~text
service / instance / area
service / instance / id
service / instance / state
~~~

Exact label syntax in legends depends on Grafana/Prometheus query format. Pick real labels from the query. Avoid legends like `Value A` or `Series 1` on operational dashboards.

### 14.2. Units must match queries

- Bytes: choose bytes IEC to display KiB/MiB/GiB.
- Ratio 0–1: unit percent (0.0–1.0), or multiply by 100 and pick percent (0–100).
- Seconds: use seconds/milliseconds as needed.
- Count: use short or integer.
- Rate: state clearly `events/s` or `seconds/s`.

Never choose percent unit for a query returning bytes or milliseconds.

### 14.3. Axes and stacking

Do not stack `used`, `committed`, and `max` as if they were three additive quantities. They are three distinct levels of the same memory region. For thread states, stacked area can be used if states form non-overlapping partitions and the metric truly counts threads per state; verify semantics first.

## 15. PromQL patterns for JVM dashboards

The following queries illustrate Micrometer metric naming. Before using them, confirm `service`, `instance`, `area`, `id` labels and metrics exist.

### 15.1. Heap used by instance

~~~promql
sum by (service, instance) (
  jvm_memory_used_bytes{area="heap"}
)
~~~

### 15.2. Heap committed by instance

~~~promql
sum by (service, instance) (
  jvm_memory_committed_bytes{area="heap"}
)
~~~

### 15.3. Non-heap used by pool

~~~promql
sum by (service, instance, id) (
  jvm_memory_used_bytes{area="nonheap"}
)
~~~

### 15.4. GC pause events per second

~~~promql
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
~~~

### 15.5. Average pause milliseconds

~~~promql
1000 *
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_sum[5m])
)
/
sum by (service, instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
~~~

### 15.6. Thread count by state

~~~promql
sum by (service, instance, state) (
  jvm_threads_states_threads
)
~~~

### 15.7. Process CPU percent

~~~promql
100 *
process_cpu_usage
~~~

### 15.8. Scrape health

~~~promql
up{job=~".*java.*"}
~~~

The job selector is illustrative only. In real dashboards, filter by verified job/service labels.

### 15.9. Comparing an instance to the fleet

One panel can display per-instance heap used while another displays fleet average/quantiles. Do not use only the average, because a single JVM can experience pressure while the fleet average stays low.

## 16. Transformations and data frames

Grafana transformations can help merge or reshape results for Tables, but should not obscure metric semantics.

Common operations:

- **Labels to fields:** turn labels into Table columns.
- **Organize fields:** rename, reorder, and hide unneeded columns.
- **Join by field:** combine heap, GC, and thread queries by `service`/`instance` keys.
- **Merge:** merge data frames when schemas are compatible.
- **Reduce:** compute last/mean/max over a series.
- **Add field from calculation:** compute ratios if not already computed in PromQL.

### 16.1. Choosing the right join key

If joining heap with threads, use `service + instance` as the key when each instance has one matching value. Joining only on `service` can cross-join multiple instances or create ambiguous results.

### 16.2. Do not join on non-unique fields

Memory pool name `id` can repeat across instances. Joining only by `id` can mismatch data across instances. Include `instance`/`service` in the key.

### 16.3. Compute in PromQL or transformation?

If the heap used/max ratio can be computed cleanly in PromQL, it is usually better to do it in the query so results remain clear and reusable. Transformations are useful for display layout, but viewers must know which frame and post-aggregation stage the calculation runs on.

### 16.4. Reduce can hide spikes

Reducing via Last or Mean is useful for Stat panels, yet can miss GC/heap spikes inside the time range. Keep Time series panels nearby to see trends.

## 17. Context: service, instance, deployment, and workload

A JVM dashboard should display attributes that explain differences across processes:

- Service/application name.
- Environment, cluster, namespace.
- Instance/pod.
- JDK vendor/version.
- GC collector and key JVM flags if metrics/annotations exist.
- Application version/release.
- Container CPU/memory limits.
- Traffic/request rate.

Not every piece of context should become a Prometheus label. Some information belongs in dashboard variables, annotations, or deployment metadata.

### 17.1. Annotations for deploys/restarts

Add annotations for deployments, config changes, JVM restarts, or scaling events when suitable data sources exist. This helps show how heap/GC/thread behavior shifted after a release.

### 17.2. Workload context

5 GiB heap may be normal when traffic doubles. Place request rate, active requests, or queue depth next to JVM panels so on-call engineers understand load levels.

### 17.3. Comparing replicas

Use Tables or repeated panels by instance to spot outliers. If one pod has higher post-GC heap than peers under equivalent workload, that is a better starting point than the fleet average.

## 18. Linking JVM metrics with logs and traces

When GC pauses spike, operators may need to open application logs around the spike, GC logs for collector phase/pause cause/heap occupancy, thread dumps when thread states look abnormal, slow traces, and container/host metrics.

### 18.1. Data links from JVM panels

A data link can pass service, instance, environment, and time range to a logs dashboard. Label names in Loki may differ from Prometheus; map them explicitly before building links.

Target dashboard URL template:

~~~text
/d/java-logs/logs?var-service=${__field.labels.service}&var-instance=${__field.labels.instance}&${__url_time_range}
~~~

This is an illustrative example; use the variable picker and link preview on your deployed Grafana version.

### 18.2. LogQL for GC logs or application logs

If Loki labels include `service`/`instance`:

~~~logql
{service_name="$service",instance="$instance"} |= "GC"
~~~

Or searching for OOM:

~~~logql
{service_name="$service",instance="$instance"} |= "OutOfMemoryError"
~~~

GC logs may be written to a separate file or another structured stream. Selectors must match actual labels; content and format depend on JDK/collector.

### 18.3. From metrics to traces

Metrics carry exemplar trace IDs if instrumentation and backends support them. Clicking an exemplar lets Grafana open the trace. Trace ID should not be a Prometheus label. After opening the trace, Tempo-to-logs correlation can be used if logs share the same trace ID.

### 18.4. Do not assume every GC pause caused a slow request

If a request span slows down at the same time GC pauses rise, that is correlation. Verify timestamp overlap, instance, GC pause duration, trace spans, and workload. A GC pause on another JVM or outside the request window cannot explain the latency of the investigated request.

## 19. Alerting for JVM dashboards

Alerts should tie to meaningful behaviors sustained long enough to avoid noise.

### 19.1. Heap pressure

You can alert when heap used/max exceeds a threshold for a sustained period, provided `max` is valid; pick thresholds based on workload, heap size, and GC collector; combine with post-GC heap trends; avoid alerting solely on brief allocation bursts.

### 19.2. GC pause

Alert when average pause or total pause time rises alongside latency. If tail pauses p95/p99 are needed, actual histogram buckets are required; do not derive percentiles from `sum`/`count`.

### 19.3. Thread pressure

Monitor live thread count, blocked thread count, and pool saturation if metrics exist. Do not alert solely because many threads are WAITING; thread pools normally have workers waiting for work.

### 19.4. Process unavailable/restart

Alert when `up = 0` long enough, or when restarts/uptime change abnormally. Distinguish scrape failures from process crashes using target health, pod status, and logs.

### 19.5. Heap usage rule example

~~~promql
100 *
sum by (service, instance) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (service, instance) (
  jvm_memory_max_bytes{area="heap"} > 0
)
> 85
~~~

This is an illustrative condition, not a recommended threshold for every JVM. A complete rule needs `for`, labels, annotations, and verified `max` semantics.

## 20. Common mistakes when designing JVM dashboards

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using Micrometer metric names for JMX Exporter | Panel shows No data | Verify actual schema/labels |
| Showing only heap used | Unknown remaining headroom | Show committed/max and ratios |
| Dividing by invalid max | NaN/Inf or wrong ratios | Filter positive max and verify semantics |
| Treating rising heap used as memory leak | Misdiagnosing normal allocation | Track post-GC heap over multiple cycles |
| Merging all instances into one number | Missing a single outlier JVM | Keep instance-level panels/tables |
| Assuming non-heap max always exists | Meaningless percentage | Show used/committed by pool |
| Confusing direct buffers with heap | Missing native memory pressure | Monitor buffer metrics and container memory |
| Summing GC pause sum as CPU usage | Misinterpreting units | State seconds/s and semantics clearly |
| Computing p95 from sum/count | Inaccurate percentile | Use histogram buckets if available |
| Looking only at GC average | Missing pause tail | Check histograms/GC logs if instrumented |
| Treating WAITING as stuck threads | False positives | Check pool, queue, state trend, and stacks |
| Assuming RUNNABLE always uses CPU | Scheduling misconception | Cross-check process CPU and thread dumps |
| Ignoring restarts/uptime | Mistaking restart for GC recovery | Show uptime/start time and pod restarts |
| Using thread name/request ID as labels | Cardinality explosion | Keep details in logs/diagnostics |
| Joining transformations only by pool ID | Cross-matching instances | Join by service + instance + pool |
| Using Reduce Last instead of Time series | Hiding spikes | Keep both Stat and trend panels |
| Missing JDK/collector context | Flawed cross-runtime comparisons | Add version/collector metadata |
| Treating metric correlation as root cause | Jumping to conclusions | Cross-check GC logs, traces, workload |
| Using one heap threshold for all services | Alert noise or missed incidents | Baseline per application/runtime |
| Not checking scrape gaps | Interpreting missing data as zero | Panel `up`, No data, and scrape health |

## 21. Investigation scenario: high heap, rising GC, and slow requests

**Hypothetical scenario:** the checkout service has three replicas. One instance shows rising heap used, rising GC pause rate, and rising p95 request latency.

### Step 1 — Define scope

Select production, service checkout, and view by instance. Confirm `up`, uptime, JDK version, and container memory limit.

### Step 2 — Read heap

Compare used, committed, and max. Check whether heap used drops after GC. If one instance shows steadily rising post-GC heap while the other two stay flat, note the outlier.

### Step 3 — Read GC

Compare pause count rate, average pause, and total pause time. If only count increases while average stays low, allocation rate may have increased; if average/tail increases, inspect collector and heap pressure.

### Step 4 — Read threads and CPU

Check live/peak threads, BLOCKED, RUNNABLE, WAITING, and process CPU. If blocked rises with latency, check thread dumps/lock contention. If CPU is high and runnable rises, check CPU limits/scheduling.

### Step 5 — Open logs

Use data links with exact instance/time range. Look for GC logs, OOM warnings, class loading errors, timeouts, or application retries. Verify logs aren't delayed and selectors aren't mixing replicas.

### Step 6 — Cross-check traces

Open slow request traces if exemplars or trace IDs exist in logs. Check which spans are prolonged and whether they overlap with GC pauses on that exact instance.

### Step 7 — Document conclusion

Example evidence-based conclusion:

"During the observation window, instance `checkout-2` exhibits rising post-GC heap across multiple cycles, increased GC pause time, and increased p95 request latency. The remaining two replicas are stable. This is evidence of memory/GC pressure isolated to one instance; heap dumps and GC logs are needed to identify object retention or allocation sources."

Do not conclude a memory leak from three charts alone; heap analysis or object retention evidence is required.

## 22. Guided hands-on lab

**Prerequisites:** Grafana with a Prometheus data source and a Java lab application exposing JVM metrics via Micrometer or JMX Exporter. Learners have Explore and lab dashboard edit permissions. If real metrics are unavailable, use provided sample data and clearly note unverified parts.

### Part A — Explore schema

1. Search for series starting with `jvm_`.
2. Identify whether the exporter is Micrometer or JMX Exporter.
3. Record metric names for heap used/committed/max.
4. Record `service`, `instance`, `area`, `id` labels.
5. Find GC count/sum or equivalent metrics.
6. Find live/peak/state thread metrics.
7. Note any metrics absent in the environment.

### Part B — Build dashboard

8. Create `environment`, `cluster`, `namespace`, `service`, and `instance` variables.
9. Create Process health row with `up`, uptime, and CPU.
10. Create Memory row with heap used/committed/max.
11. Create heap used % panel only when `max` is valid.
12. Create non-heap panel by memory pool.
13. Create direct buffer panel if metrics exist.
14. Create GC row with pause rate, average pause, and total pause time.
15. Create Threads row with live/peak/state.
16. Set units and legends containing `service`/`instance`/`pool`/`state`.

### Part C — Verify behavior

17. Observe heap under normal workload and after an allocation burst.
18. Record pre-/post-GC heap; do not conclude a leak from a single spike.
19. Compare GC pause count rate and average pause.
20. Compare thread states with process CPU and request latency.
21. Filter to a single instance and compare against the fleet.
22. Check restarts/uptime to avoid mistaking process restarts for GC.

### Part D — Drilldown

23. Create a data link from instance/panel to the logs dashboard.
24. Pass `service`, `instance`, and time range.
25. Query GC logs or OOM messages in Loki if available.
26. Open corresponding traces when trace IDs/exemplars exist.
27. Confirm whether metrics/logs/traces share the same instance and time range.

### Acceptance table

| Check | Required evidence | Result |
| --- | --- | --- |
| Metric schema | Verified Micrometer/JMX names and labels | PASS / FAIL / NOT TESTED |
| Dashboard context | Environment/service/instance selected properly | PASS / FAIL / NOT TESTED |
| Heap | Used/committed/max with accurate units | PASS / FAIL / NOT TESTED |
| Heap percentage | Valid max, accurate division | PASS / FAIL / NOT TESTED |
| Non-heap | Metaspace/Code Cache by pool if present | PASS / FAIL / NOT TESTED |
| Direct buffers | Distinguished from heap if metrics exist | PASS / FAIL / NOT TESTED |
| GC | Count, average pause, total pause with right units | PASS / FAIL / NOT TESTED |
| GC percentile | Used only when histogram buckets exist | PASS / FAIL / NOT TESTED |
| Threads | Live/peak/state distinguished | PASS / FAIL / NOT TESTED |
| Process | CPU, uptime, scrape health have context | PASS / FAIL / NOT TESTED |
| Instance comparison | Outliers not hidden by fleet average | PASS / FAIL / NOT TESTED |
| Drilldown | Logs open with matching service/instance/time range | PASS / FAIL / NOT TESTED |
| Interpretation | Does not conclude leak/deadlock without evidence | PASS / FAIL / NOT TESTED |

## 23. Self-assessment questions

### Question 1

Heap used increases from 2 GiB to 4 GiB over an hour. Can we conclude a memory leak?

**Hint:** Not yet. Inspect post-GC heap over multiple cycles, workload, allocation, and object retention.

### Question 2

Heap used is 3 GiB, committed 4 GiB, max 8 GiB. How do used/max and used/committed differ?

**Hint:** 37.5% of max; 75% of committed. The two ratios answer two different questions.

### Question 3

Can you compute p95 GC pause from `sum` and `count` metrics?

**Hint:** No. Sum/count only yields the average; p95 requires histogram buckets or equivalent distribution data.

### Question 4

Does having many threads in WAITING mean the application is deadlocked?

**Hint:** No. Worker pools normally wait for tasks. Thread dumps and lock ownership are needed to identify deadlocks.

### Question 5

Heap is stable while container memory rises. Which regions should you inspect?

**Hint:** Direct buffers, thread stacks, Metaspace, Code Cache, native libraries, and memory-mapped files.

### Question 6

Why do you need per-instance panels alongside total service heap?

**Hint:** Totals/averages can mask a single outlier JVM nearing heap exhaustion.

### Question 7

Does an increase in `jvm_gc_pause_seconds_sum` mean CPU utilization increased by the same amount?

**Hint:** No. That is accumulated pause duration, not CPU usage.

### Question 8

Heap used drops suddenly to a low level. How do you distinguish GC from a JVM restart?

**Hint:** Cross-check uptime/start time, pod restart count, scrape gaps, and instance identity.

## 24. JVM dashboard operational checklist

- [ ] Dashboard displays environment, cluster, namespace, service, and instance.
- [ ] Metric names/labels verified against Micrometer or JMX Exporter.
- [ ] Process health, uptime, and scrape health placed at the top.
- [ ] Heap used/committed/max have clear units and legends.
- [ ] Heap percentage is only calculated when max is valid.
- [ ] Post-GC heap is examined across multiple cycles before concluding a leak.
- [ ] Non-heap pools are distinguished from heap.
- [ ] Direct/mapped buffers are monitored separately if metrics exist.
- [ ] GC count, average pause, and total pause have accurate semantics/units.
- [ ] GC percentiles are only used when histogram buckets actually exist.
- [ ] Thread live/daemon/peak/state are distinguished.
- [ ] WAITING is not mislabeled as deadlock.
- [ ] CPU, container limits, and workload have context.
- [ ] Restarts are distinguished from GC recovery.
- [ ] Dashboard includes per-instance panels to find outliers.
- [ ] Legends, units, axes, and transformations do not distort meaning.
- [ ] Join keys include service/instance when needed.
- [ ] Data links preserve service/instance/time range.
- [ ] Logs, GC logs, and traces are cross-checked when available.
- [ ] Alert thresholds are based on baselines and sustained durations.
- [ ] No data/scrape gaps are not displayed as zero.
- [ ] Missing metrics are marked NOT TESTED or unavailable.

## 25. References

- [Micrometer: JVM metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html) — JVM meters and memory/thread/GC semantics.
- [Micrometer: Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — how metrics are exported to Prometheus.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — selectors, labels, range vectors, and PromQL.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, and `histogram_quantile`.
- [Grafana: Dashboards](https://grafana.com/docs/grafana/latest/dashboards/) — dashboards, variables, panels, and annotations.
- [Grafana: Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — join, merge, organize, and reduce transformations.
- [JMX Exporter](https://github.com/prometheus/jmx_exporter) — exporter and rule configuration mapping JMX MBeans to Prometheus metrics.

Metric names, labels, JVM memory pool semantics, and UI options vary by JDK, exporter, Micrometer, and Grafana version. Verify against real targets and trace data before deploying production dashboards.

## 26. Remember

**A JVM dashboard must place heap, GC, and threads in the shared context of service, instance, runtime, and workload.** Heap used must be read alongside committed/max and post-GC trends; non-heap and direct buffers have their own semantics. GC should have panels for frequency and pause duration; sum/count gives only the average, while percentiles require histogram buckets. Thread states must be interpreted in terms of thread pool behavior, without misclassifying WAITING as deadlock.

Start with process health, then read memory, GC, threads, and CPU; retain per-instance panels to catch outliers, add logs/traces to test hypotheses, and set alerts based on application baselines. Always verify Micrometer/JMX Exporter metric schemas, units, and labels. **Charts reveal symptoms; confirming leaks, deadlocks, or causes of slow requests requires GC logs, thread dumps, heap analysis, traces, and workload context.**
