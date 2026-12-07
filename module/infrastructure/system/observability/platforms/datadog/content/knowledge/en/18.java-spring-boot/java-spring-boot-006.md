# JVM Runtime Metrics, Heap, GC, and Execution Threads

A slow trace shows where a request spent time along instrumented call paths. JVM runtime metrics add visibility into the process's state during the same window: whether the heap is under pressure, whether garbage collection is increasing, whether thread counts are growing abnormally, and whether resources are constrained.

To investigate properly, these signals must be read together. High heap does not prove a memory leak; many waiting threads do not prove a deadlock; a rising GC count does not tell you how long requests were paused. This lesson covers how to collect and use runtime metrics for a Java/Spring Boot application in Datadog to build evidence-based hypotheses.

## 1. What Questions Do Runtime Metrics Answer?

Distinguish three observability layers:

| Data layer | Primary question | Examples |
| --- | --- | --- |
| Application/APM metrics | What outcomes are users experiencing? | Request rate, error rate, latency |
| JVM runtime metrics | How is the Java process using and waiting on resources? | Heap, GC, thread count, direct buffers |
| Host/container metrics | How is the environment allocating resources to the process? | CPU, memory limit, throttling, restarts |

For example, the same rising-latency symptom can point in several directions:

```text
Latency increases
├─ Dependency span spikes → check external service
├─ GC pauses rise in the same window → check memory pressure and allocation
├─ Workers busy, queues grow → check pool saturation or slow dependency
├─ CPU constrained → check actual CPU, throttling, and load
└─ Only one instance differs → inspect that instance's JVM and config
```

This is a hypothesis map. Two graphs rising together do not prove causality; more detailed data is needed for confirmation.

## 2. Verify the Runtime Metrics Collection Path

In Java tracer configurations that support runtime metrics, runtime data is collected from the JVM and sent to the Datadog Agent. Java exposes options such as `DD_RUNTIME_METRICS_ENABLED` and `DD_RUNTIME_METRICS_RUNTIME_ID_ENABLED`; check the values and support scope for your tracer version instead of assuming they work just because HTTP traces appear. [Java SDK configuration documentation](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

An illustrative lab configuration when the JVM and Agent share a host, using DogStatsD over UDP:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_RUNTIME_METRICS_ENABLED=true \
DD_AGENT_HOST=127.0.0.1 \
DD_DOGSTATSD_PORT=8125 \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

The example assumes the tracer, artifact, and Agent are already prepared. Do not treat it as a universal config for every container, socket, or JMXFetch version. If custom metrics destination settings exist, check the effective values of that collection path.

The two ports in the example serve different purposes:

| Stream | Illustrative destination | What to verify |
| --- | --- | --- |
| APM traces | HTTP to trace receiver on 8126 | Tracer sends and Agent receives traces |
| Runtime metrics via DogStatsD | UDP to 8125 | Client emits metrics and Agent receives datagrams |

DogStatsD defaults to UDP 8125 in typical Agent setups and supports other connection methods depending on environment. Traces succeeding over one endpoint do not prove the metrics path works. [DogStatsD documentation](https://docs.datadoghq.com/extend/dogstatsd/).

In a container, `127.0.0.1` is the container's own network loopback. Switch to an endpoint the JVM can actually reach and configure the corresponding receiver; do not change only the trace endpoint and forget the metrics path.

## 3. Avoid Collecting the Same JVM via Multiple Paths Unknowingly

A JVM might simultaneously be collected via the Java tracer, an Agent JMX configuration, Micrometer, or an OpenTelemetry pipeline. These sources can differ in metric names, tags, units, sampling intervals, and semantics.

Before building a dashboard, determine:

- Which source emits each metric.
- Whether it describes one JVM, a pool, or a sum across processes.
- Which tag distinguishes each instance properly.
- Whether a second path is emitting the same metric with the same tag set.

Do not sum two collection paths of the same value and call it total heap. If you must keep two sources during a migration, scope or tag them clearly and verify results during the parallel period.

The Agent JMX integration has its own setup and verification steps. You do not need to open remote JMX just to view heap if the runtime metrics path already meets your needs. [Java integration documentation](https://docs.datadoghq.com/integrations/java/).

## 4. Use Exact Process Identity When Reading Metrics

`service`, `env`, and `version` select the application and release. When investigating a specific JVM, you need an instance-identifying dimension such as host/container plus `runtime_id` when supported by the collection path.

`runtime_id` correlates data with a single application run. Do not treat it as a service name, do not assume it equals the OS PID, and do not merge restarts into one continuous process merely because they share `service`.

When a service has multiple instances, inspect at least two views:

| View | Purpose |
| --- | --- |
| Service overview | Detect broad trends and when anomalies started |
| Per-instance/JVM | Spot a single process diverging from the rest |

For example, nine instances use 30% heap while one uses 95%. The average can still look normal while the 95% instance serves errors or is about to restart. You need per-instance tables or charts to spot outliers.

Keep cardinality intentional. Do not attach request IDs, user IDs, or dynamic URLs to every runtime metric. Those dimensions are unnecessary to describe a JVM and can inflate time series volume sharply.

## 5. Understand Heap Used, Committed, and Max

The heap is the JVM memory region for objects and arrays. When inspecting memory usage, three common concepts appear:

| Value | How to read |
| --- | --- |
| Used | Portion currently recorded as in use within the measured region |
| Committed | Portion guaranteed/allocated by the JVM for that region |
| Max | Maximum limit reported for the measured region, if defined |

These values describe JVM-managed memory; they are not three separate parts to sum. For example, 1.2 GiB used, 2 GiB committed, and 3 GiB max does not mean the process uses 6.2 GiB. [MemoryMXBean documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html).

Common metric names from the Datadog Java collection path:

```text
jvm.heap_memory
jvm.heap_memory_committed
jvm.heap_memory_max
jvm.non_heap_memory
jvm.thread_count
```

Metric lists and units must be checked against your actual collection path in Metrics Explorer. Do not swap a Micrometer or OpenTelemetry metric name into a formula built for JMX metrics and assume identical structure. [Java runtime metrics list](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/?tab=java).

If `max` is undefined or not a valid positive value, do not compute a percentage by dividing by it. Display missing data or pick a better indicator; turning an invalid denominator into 0% hides the problem.

## 6. Compute Heap Ratio per Exact JVM

When both used and max describe the same JVM at the same point in time:

```text
Heap usage ratio = heap used / heap max
```

Example:

```text
Used = 1.5 GiB
Max  = 2.0 GiB
Ratio = 75%
```

This is the reported heap usage ratio, not the container's total memory usage ratio. Keep matching tag scopes and time aggregation for numerator and denominator.

Do not divide instance A's maximum `used` by instance B's maximum `max`. Across multiple JVMs with different heap sizes, two aggregation approaches have different meanings:

```text
Fleet-wide capacity ratio = sum(used) / sum(max)
Most pressured JVM        = max(used/max ratio of each JVM)
```

For example, JVM A uses 1/2 GiB and JVM B uses 7/8 GiB:

```text
Fleet-wide: (1 + 7) / (2 + 8) = 80%
Highest JVM: max(50%, 87.5%) = 87.5%
```

Both can be useful, yet serve different decisions. Investigating a single instance nearing heap exhaustion requires the second view.

With gauge charts, observe current levels, trends, and per-instance distribution; do not sum `used` points over time and call it total memory consumed.

## 7. High Heap, Sawtooth Patterns, and Object Retention Signs

Heap charts typically show rises from allocation followed by drops when GC reclaims memory. A sawtooth shape can be completely normal behavior.

To tell situations apart, ask:

| Observation | Initial hypothesis | Further evidence |
| --- | --- | --- |
| Used rises then drops back to a similar baseline | Temporary allocations and GC still reclaims them | Traffic, allocation rate, and GC behavior |
| Post-appropriate-collection baseline climbs steadily | Retained object set is growing | Caches, queues, sessions, workload, and object analysis |
| Used stays high yet latency is steady | Large working set or fitting GC policy | Longer trend, headroom, and latency targets |
| Used climbs when a dependency slows down | Requests/queues hold data while waiting | Concurrent requests, queues, retries, and timeouts |
| Heap is steady while process/container memory rises | Off-heap sources or measurement differences | Direct buffers, threads, native memory, and OS metrics |

A "rising post-GC baseline" is only a signal to investigate. It can also stem from cache warmup, valid data growth, long batches, or workload shifts. Proving a leak requires identifying retained objects and unintended reference paths, not merely pointing at an upward metric line.

Do not force a full GC in production just to tidy up a graph or capture a data point. Interfering with GC can impact latency and alter the very behavior under investigation.

## 8. Heap Does Not Equal Total Process Memory

Beyond the heap, a Java process has other regions and overhead: class metadata, JIT-compiled code, direct buffers, thread stacks, and native JVM/library allocations. Process RSS or container memory also depends on OS definitions, shared pages, and platform accounting.

Therefore, do not rely on a simplistic equation such as:

```text
RSS = heap used
```

Nor should you assume summing every pool metric reproduces container memory usage exactly.

A memory budget must leave room for non-heap components. Setting `-Xmx` equal to the entire container memory limit can starve the process of space for the rest even before heap hits its limit.

Illustrative example:

```text
Container limit:      4 GiB
Heap max:             3 GiB
Heap used:            2 GiB
Container memory:     near limit
```

This situation does not allow concluding "1 GiB of heap remains so we are safe." Check total container memory, native/direct memory, threads, and other components inside the container. If a pod has sidecars, separate per-container memory from total pod memory.

An OOM kill at the container level also differs from Java throwing `OutOfMemoryError`. Check process exit status, platform events, and JVM logs to tell which mechanism occurred.

## 9. Read GC via Frequency, Duration, and Reclamation

Three questions to separate:

1. How often does GC occur?
2. How much time does it spend or what pauses does it cause?
3. After appropriate collections, is enough memory reclaimed?

High GC count alone does not prove the system is slow. Many short collections can have less impact than a few long pauses. Conversely, low total GC time does not rule out a single long pause causing timeouts.

GC metric names and meanings depend on the collector, JVM, and collection configuration. In the Datadog Java integration, some metrics containing `count` are described as rates; some `collection_time` metrics are described as a fraction of time in permille units when using the corresponding GC metrics configuration. Read the metadata rather than guessing from name suffixes. [Java integration GC metric descriptions](https://docs.datadoghq.com/integrations/java/).

Calculation principles:

| Actual data shape | How to use |
| --- | --- |
| Cumulative counter since JVM start | Compute delta/rate, handling resets on restart |
| Pre-computed rate | Do not take another derivative on top |
| Fraction or permille of time | Convert units properly before displaying as percent |
| Per-event pause duration | Analyze distribution, extremes, and affected request windows |
| Total collection time | Do not assume it equals request pause distribution |

Do not assume young/minor, old/major, and full GC mean identical things across all collectors. Inspect the actual collector name and event types before setting thresholds or drawing conclusions.

## 10. Example of Reading GC Time in the Right Units

Suppose a verified diagnostic source reports non-overlapping pauses totaling 800 ms over a 60-second window:

```text
Pause fraction = 800 ms / 60,000 ms ≈ 1.33%
```

If that 800 ms includes one 700 ms pause plus minor pauses, requests overlapping the 700 ms pause can suffer noticeably even though 1.33% looks small. You cannot infer p95 or p99 pause duration from the 800 ms sum alone.

This is a mathematical example for a known pause source, not a formula to apply blindly to every `jvm.gc.*` metric. If a metric is already reported in permille, say 10‰, that equals 1%; do not divide it again by the window length like a millisecond counter.

Collectors can perform part of their work concurrently with the application. Collection time and stop-the-world pause time are not always the same quantity. Confirming pauses that hit requests may require GC logs or JFR events from the exact timeframe, not only aggregated metrics.

## 11. Read Thread Count Alongside Pools, Queues, and States

Thread count reflects thread volume within the collector's scope; it does not directly tell you how many workers are actively handling requests or CPU utilization.

In Spring Boot, distinguish:

| Subject | What to observe |
| --- | --- |
| Total JVM threads | Up/down trends, shifts after releases or restarts |
| HTTP worker pool | Active, limit, queue, and wait time if metrics exist |
| Business executors | Active, queue, completed, rejected per actual configuration |
| Connection pools | Active, idle, pending, timeouts |
| Event loop/reactive schedulers | Blocking tasks, backlog, and serviceability |

Do not assume runtime metrics automatically include every executor or pool metric. You may need application instrumentation, Micrometer, or extra integrations; keep data sources clear.

For example, a slow dependency makes workers block on I/O longer. Total JVM threads may stay flat if the pool is bounded, while queues and latency climb steeply. Alerting only on "thread count rising" misses this form of saturation.

Conversely, a pool pre-allocating many idle threads waiting for work can have a high thread count while healthy. Enlarging a thread pool further may not improve throughput; it can raise CPU contention, stack memory, and downstream load.

## 12. Understand Thread States Before Concluding

Common Java thread states:

| State | High-level meaning in a thread dump |
| --- | --- |
| `RUNNABLE` | Executing or runnable from the JVM's perspective |
| `BLOCKED` | Waiting for a monitor lock to enter a synchronized region |
| `WAITING` | Waiting indefinitely for another action |
| `TIMED_WAITING` | Waiting with a timeout limit |

JVM thread state does not equal OS scheduling state. `RUNNABLE` does not prove a thread is burning CPU continuously; `BLOCKED` refers specifically to monitor locks, not a generic label for all I/O waits. [Thread.State documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.State.html).

A worker waiting on an empty queue can sit in `WAITING` or `TIMED_WAITING` normally. A thread waiting on a connection pool must also be explained using its stack trace and pool metrics rather than only the state name.

To identify contention or deadlocks, inspect stack traces, lock owners, and waiting relationships across threads. Taking multiple snapshots over a short interval helps separate transient states from persistent stalls. Many `BLOCKED` threads alone do not prove a deadlock cycle.

## 13. Limitations When Applications Use Virtual Threads

If an application uses virtual threads, know which kind of threads a metric counts. `ThreadMXBean` in Java 21 manages platform threads and does not include virtual threads in its corresponding counters. Thus, a metric from that source cannot be assumed to represent the application's total virtual thread count. [ThreadMXBean documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html).

Do not directly compare "thread count before and after migrating to virtual threads" when the data definition is no longer equivalent. Also inspect in-flight tasks, downstream limits, queue lengths, and profiling/diagnostic tools suited to the running JDK.

Nor should "few platform threads" be turned into "plenty of capacity left." The system can still saturate CPU, connection pools, or external services even when platform thread count is modest.

Scheduler, carrier, and pinning details can change across JDK releases. Use documentation for the exact version and evidence from the actual process before optimizing.

## 14. Organize a Dashboard to See Relationships

A useful JVM dashboard can be divided into four sections:

### Application Impact

Request rate, error rate, latency, and deployment markers. This shows whether an anomaly actually affects users or is just resource movement.

### Memory

Heap used/committed/max, per-JVM ratio, non-heap, direct buffers if available, and container/process memory. Surface outlier instances instead of only service averages.

### GC

Frequency, duration in proper units, collector, and extra pause data when available. Sharing a time axis with heap and latency makes hypothesis building easier.

### Execution and Limits

Thread count, CPU, throttling, pool/queue/connection metrics, and restarts. Annotate scaling events, resource limit changes, or JVM/tracer upgrades.

Example event timeline analysis:

```text
10:10  payment dependency latency begins rising
10:11  concurrent requests and queues in orders grow
10:12  heap used climbs as in-flight requests retain data
10:13  GC increases, orders latency worsens further
```

The timeline suggests a slow dependency may be the initial trigger while heap/GC are amplifying effects. This remains a hypothesis requiring trace and pool checks. Raising `-Xmx` solely upon seeing high heap may miss the root cause creating the backlog.

## 15. Workflow to Investigate a JVM with Rising Latency

### Step 1: Scope the Impact

Select service, environment, version, and time window. Determine whether all instances or only a subset are affected. Cross-check traffic and releases.

### Step 2: Check Data Quality

Verify runtime metrics are still arriving steadily, whether the process restarted, and whether tags changed. A sudden heap drop can reflect a fresh JVM restart rather than GC freeing everything.

### Step 3: Place Metrics Beside Traces

Open slow/error traces for the same instance if linked. Inspect dependencies, wait times, and uninstrumented gaps. A blank gap in a trace does not automatically prove a GC pause; you need matching event sources to confirm.

### Step 4: Pick a Hypothesis and Gather Detailed Evidence

| Hypothesis | Supplemental evidence |
| --- | --- |
| Excessive temporary object allocation | Allocation profiling or JFR |
| Unintended object retention | Heap/reference-path analysis via diagnostic workflow |
| Contention or deadlock | Thread dumps, lock owners, and repeated snapshots |
| Threads waiting on downstream | Dependency traces, stacks, and pool metrics |
| Container starved of CPU/memory | Limit metrics, throttling, events, and exit status |

Use tools compatible with the JDK and process permissions. Thread dumps, JFR, and heap dumps carry different costs and detail levels; choose per hypothesis. Heap dumps can also contain application data, so storage location and access permissions must follow operational procedures.

### Step 5: Small Change and Remeasure

If adjusting timeouts, pool limits, caches, or heap, record the timestamp and rollout scope. Compare matching traffic after warmup. Measure both latency/errors and resources to avoid shifting the bottleneck to another dependency.

## 16. Build Alerts from Real Pressure

No single heap or thread-count threshold works well for every JVM. Choose thresholds from baselines, collectors, limits, and operational goals.

Ideas to tailor to your system:

| Observed condition | Way to build a more useful alert |
| --- | --- |
| Heap near limit persistently | Inspect per-JVM, GC behavior, traffic, and post-appropriate-collection baseline |
| Rising GC overhead | Use proper units, wide enough window, and correlate with latency |
| Thread count rising without falling | Check trend, configured pools, and related memory |
| Queue or pending connections growing | Combine active/limit, timeouts, and downstream latency |
| Missing runtime metrics | Treat as lost visibility, not as the JVM using 0 resources |
| One instance diverges sharply | Compare against peers with same version and traffic mix |

An alert should tell responders the service, instance, timeframe, and next check. Paging simply "high heap" without a valid max, history, or dashboard link usually creates extra triage work.

Do not use periodic restarts as a default cure for rising heap. Restarts may temporarily ease symptoms, yet you still need to find what data is retained and why.

## 17. Common Mistakes

| Misreading | How to re-check |
| --- | --- |
| Heap used equals JVM RAM | Check non-heap, native/direct, and process/container memory |
| High heap means memory leak | Check trend after appropriate collection, workload, and retained objects |
| High GC count means long pauses | Check duration, pause distribution, and collector |
| Metric ending in `time` is always cumulative milliseconds | Read metadata, unit, and metric type |
| Total threads equals running requests | Check worker pools, active/queue, and thread types |
| `WAITING` is an error | Check stack trace and thread role |
| Many `BLOCKED` threads definitely mean deadlock | Check lock owners and wait cycles |
| `RUNNABLE` definitely burns CPU | Cross-check CPU profiling and OS state |
| If traces arrive, runtime metrics must arrive | Check the metrics path to the Agent separately |
| Service average suffices to catch near-OOM JVMs | Inspect distribution and max instance |
| Thread metrics always count virtual threads | Verify source and counting scope |
| Increasing heap or pool always boosts throughput | Remeasure app, GC, CPU, and downstream |

## 18. Lab Exercise

Use a test Spring Boot service with tracing and runtime metrics enabled. Bound test traffic; do not generate uncontrolled memory load in production.

Perform the following:

1. Verify the runtime metrics source, service identity, and JVM-identifying dimensions.
2. Build a dashboard with latency/errors, heap, GC, threads, and environment memory/CPU.
3. Record a steady-traffic baseline including Java version, collector, resource limits, and heap settings.
4. Run a bounded scenario allocating temporary objects, observe heap and GC, and cross-check latency.
5. Run a controlled slow-dependency scenario, observe concurrent requests, queues/pools, and heap.
6. Distinguish normal thread states from prolonged waits using appropriate diagnostic tools.
7. Pick one instance and explain why its measurements differ from the service average.
8. Write one supported hypothesis, one ruled-out hypothesis, and what data is still missing to conclude.

The exercise achieves its goal when you can read JVM signals in the context of real requests: which memory is growing, what GC is doing, where threads are waiting or running, and which environment limits can affect the application.