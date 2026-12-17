# Collecting JVM Metrics via JMX and Libraries Like Micrometer

The JVM provides key metrics about heap, memory pools, garbage collection, threads, class loading, uptime, and buffers through its Management APIs. These APIs are exposed as MXBeans/MBeans in the platform `MBeanServer`, allowing administration tools to read them via JMX. Inside an application, libraries like Micrometer can bind those measurements into meters with consistent names, tags, and data types, then export them to Prometheus or other metrics backends.

Collecting the right metrics helps answer operational questions: is heap growing because of the live set or allocation bursts? Is GC pausing the application longer? Are threads increasing due to workload or a leak? Is the container experiencing CPU throttling even though the host has spare capacity? Is a connection pool running out of slots or merely showing high utilization? Answering these requires combining JVM metrics with application, operating system, and container metrics. The JVM does not automatically know about business queues, third-party connection pools, or queued requests unless the application instruments those components.

This lesson explains how to read MXBeans/JMX, bind JVM metrics using Micrometer, design registries and exports, choose metric semantics, avoid high cardinality, secure JMX endpoints, and build dashboards and alerts useful for runtime resource management.

## Learning Objectives

After this lesson, learners can:

- Describe the relationship between JMX, `MBeanServer`, platform MXBeans, and metrics backends.
- Read heap, non-heap, memory pool, GC, thread, class loading, and direct buffer metrics.
- Distinguish cumulative counters, gauges, timers, and histograms.
- Bind JVM metrics to a Micrometer `MeterRegistry`.
- Export metrics to Prometheus or other monitoring systems.
- Combine JVM metrics with OS, cgroup/container, and application metrics.
- Understand the limitations of GC count/time and thread metrics.
- Design metric names, tags, and labels with controlled cardinality.
- Secure remote JMX and metrics endpoints.
- Build dashboards and alerts based on saturation, latency, and trends.
- Avoid overly frequent scraping or high-overhead instrumentation.
- Test metric collection and export in realistic environments.

## 1. The Big Picture: From JVM to Dashboards

There are three main layers:

1. **Metric sources:** JVM MXBeans, operating system, container, connection pools, executors, and business code.
2. **Collection/normalization layer:** JMX clients, Micrometer binders, custom meters, or JMX Exporter.
3. **Storage and observability layer:** Prometheus, OpenTelemetry Collector, vendor monitoring backends, dashboards, and alerting.

~~~mermaid
flowchart LR
    A[JVM MXBeans] --> B[Micrometer binders]
    C[Application pools and queues] --> D[Custom meters]
    E[OS and container] --> F[System metrics]
    B --> G[MeterRegistry]
    D --> G
    F --> G
    G --> H[Prometheus or metrics backend]
    H --> I[Dashboards and alerts]
    A --> J[JMX clients]
    J --> K[JConsole / JMC / diagnostics]
~~~

JMX and Micrometer can coexist:

- JMX provides an object-oriented management interface: MBeans, attributes, and operations.
- Micrometer provides a unified metrics model: counters, gauges, timers, distribution summaries, and tags.
- JMX Exporter reads MBeans and converts them into Prometheus-format metrics.
- Micrometer can read JVM MXBeans directly via binders without requiring remote JMX scraping.

Do not confuse remote JMX with metrics scraping. A JMX endpoint can allow reading attributes and invoking management operations; a Prometheus endpoint typically exposes only selected metrics. Their permission scopes and risks are different.

## 2. What Are JMX and MBeans?

JMX (Java Management Extensions) is the management and monitoring API for Java applications. An MBean exposes a set of attributes, operations, and metadata. A JMX client can connect to an `MBeanServer` to read attributes or invoke operations if authorized.

The JVM creates a **platform `MBeanServer`** containing standard MXBeans. An MXBean is a type of MBean designed to expose management data types for straightforward interaction over JMX.

Key platform MXBeans:

| MXBean | Primary Information |
|---|---|
| MemoryMXBean | Heap and non-heap memory |
| MemoryPoolMXBean | Usage per memory pool/generation |
| GarbageCollectorMXBean | Collection count and collection time |
| ThreadMXBean | Thread count, peak, daemon, deadlock support |
| ClassLoadingMXBean | Currently loaded, total loaded, and unloaded class counts |
| RuntimeMXBean | Uptime, start time, runtime metadata |
| OperatingSystemMXBean | Processor count and certain OS metrics |
| BufferPoolMXBean | Direct/mapped buffer count, capacity, and memory used |
| CompilationMXBean | Total compilation time if supported by the JVM |

Exact names and attributes can vary across JVM implementations and versions. Extensions like process CPU load or file descriptor counts are not part of the standard Java SE interface.

### Platform MBeanServer

In Java, you can retrieve the platform `MBeanServer` via:

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server = ManagementFactory.getPlatformMBeanServer();
~~~

Applications usually do not need to create another `MBeanServer` just to read JVM metrics. Using the platform server lets management clients and libraries locate standard MXBeans in a uniform place.

### MXBeans and MBeans Are Not Metric Time Series

MXBeans return point-in-time state or cumulative counters since JVM startup. Metrics backends need time series to compare values over time. A collector reads, normalizes, and stores samples; counters require the backend to compute rates/deltas during analysis.

## 3. Reading Heap and Non-Heap via MemoryMXBean

`MemoryMXBean` returns `MemoryUsage` for heap and non-heap memory:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();

MemoryUsage heap = memoryBean.getHeapMemoryUsage();
long heapUsed = heap.getUsed();
long heapCommitted = heap.getCommitted();
long heapMax = heap.getMax();

MemoryUsage nonHeap = memoryBean.getNonHeapMemoryUsage();
long nonHeapUsed = nonHeap.getUsed();
long nonHeapCommitted = nonHeap.getCommitted();
long nonHeapMax = nonHeap.getMax();
~~~

Meaning:

- **used:** bytes currently in use according to JVM accounting at sample time.
- **committed:** amount of memory guaranteed to be available for the JVM to use in its current state.
- **max:** maximum limit if known by the JVM.
- **init:** initial memory requested or estimated.

`max` may be `-1` if undefined. Do not calculate `used/max` ratios when `max` is non-positive; avoid division by zero or displaying a bogus ratio.

### Heap Used Does Not Equal Live Set

Heap used can climb during allocations and drop after GC. The live set is typically estimated from usage after an appropriate GC cycle, not from heap used at an arbitrary moment.

Do not force a full GC just to measure the live set on every scrape. A full GC causes pauses and alters the behavior being observed. Use GC logs, JFR, or observations after natural GC cycles to understand trends.

### Heap Committed Is Not RSS

Committed heap is memory the JVM has committed for the heap. Process RSS also includes native memory, metaspace, thread stacks, direct buffers, code cache, JNI allocations, mapped pages, and other regions. Container memory limits cover more than just the heap as well.

## 4. MemoryPoolMXBean: Viewing Per-Pool Usage

`MemoryPoolMXBean` provides usage for each memory pool, such as Eden, Survivor, Old Gen, Metaspace, or collector/JVM-specific pools.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();

    if (usage != null) {
        System.out.printf(
            "%s used=%d committed=%d max=%d%n",
            pool.getName(),
            usage.getUsed(),
            usage.getCommitted(),
            usage.getMax()
        );
    }
}
~~~

Pool names should not be hardcoded as a fixed taxonomy. G1, ZGC, Shenandoah, and different JVMs can expose different pool names or structures.

### Usage and Collection Usage

Some pools support `getCollectionUsage()` to check the most recent usage after a GC collection. The result may be `null` if the pool does not support it or has no data yet. This is a useful diagnostic metric, though you should not assume every collector has the same semantics.

### Pool Thresholds

`MemoryPoolMXBean` may support usage thresholds or collection usage thresholds depending on the pool. Threshold notifications can be useful for alerts, but you still need polling/metrics and safe notification handling. Avoid generating excessive notifications or running heavy work directly inside callbacks.

## 5. GarbageCollectorMXBean: Count and Time

`GarbageCollectorMXBean` exposes:

- Collection count.
- Cumulative collection time in milliseconds.
- Collector name.
- Memory pools managed by the collector, if available.

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

for (GarbageCollectorMXBean gc :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.printf(
        "%s count=%d timeMs=%d%n",
        gc.getName(),
        gc.getCollectionCount(),
        gc.getCollectionTime()
    );
}
~~~

Count and time are typically cumulative counters since JVM startup. A value of `-1` can indicate unsupported. When analyzing, take deltas/rates between samples rather than treating absolute totals as a rate.

\[
GC\ time\ rate =
\frac{\Delta cumulativeCollectionTime}{\Delta wallClockTime}
\]

This ratio is the fraction of cumulative time reported by GC within the measurement window; exact calculation and pause scope depend on the collector. Do not equate it with GC CPU percentage or total application pause time.

### GC Count/Time Do Not Show Pause Distribution

Total collection time is insufficient to determine p99 pauses, concurrent phases, allocation stalls, or safepoint pauses. Combine:

- GC logs with timestamps and pause durations.
- Java Flight Recorder events.
- Micrometer GC pause metrics if supported by the binder/version.
- Safepoint logging when investigating stop-the-world behavior.

Do not conclude GC is healthy just because the collection count is low. One long collection can matter more than hundreds of short collections.

## 6. ThreadMXBean: Thread Count and Deadlocks

`ThreadMXBean` provides:

- Current thread count.
- Peak thread count.
- Total started thread count.
- Daemon thread count.
- CPU time/contention monitoring if supported by the JVM and enabled.
- Ability to find deadlocked threads.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();

int live = threads.getThreadCount();
int peak = threads.getPeakThreadCount();
int daemon = threads.getDaemonThreadCount();
long totalStarted = threads.getTotalStartedThreadCount();
long[] deadlocked = threads.findDeadlockedThreads();
~~~

`findDeadlockedThreads()` may need to inspect monitors/synchronizers across many threads. Use it as a controlled diagnostic operation, not necessarily on every short scrape interval.

### Thread Count Is Not Useful Concurrency

A high thread count may include daemon threads, schedulers, frameworks, and workers. It does not tell you how many requests are active or where they are blocked.

Combine:

- Thread count and peak.
- Executor active count.
- Executor queue depth/rejections.
- Thread state distribution.
- Blocked time/lock contention.
- Thread dumps when symptoms appear.

Do not create metric labels for individual thread names or thread IDs; cardinality will grow with thread count and thread churn.

### CPU Time and Contention Monitoring

`ThreadMXBean` can support CPU time and contention monitoring, but enabling some features adds overhead. Enable them only when supported by the JVM and after measuring the cost. JFR/thread dumps are often better suited for point-in-time deep investigations.

## 7. ClassLoadingMXBean and RuntimeMXBean

`ClassLoadingMXBean` provides:

- Current loaded class count.
- Total loaded class count since JVM startup.
- Total unloaded class count.

Continuously increasing class counts can reflect dynamic class generation, proxies, script engines, or classloader leaks. However, loaded class count alone does not prove a leak; inspect unloading, classloader lifecycles, and heap dominators.

`RuntimeMXBean` provides:

- Uptime.
- Start time.
- VM name/version/vendor.
- Input arguments and certain runtime properties.

Do not arbitrarily expose input arguments or system properties on a public endpoint. These values may contain paths, secrets, tokens, or environment details. Export only selected, controlled metadata.

## 8. BufferPoolMXBean: Direct and Mapped Buffers

NIO `BufferPoolMXBean` reports count, total capacity, and memory used for buffer pools, typically including `direct` and `mapped` buffers.

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s count=%d capacity=%d used=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed()
    );
}
~~~

Direct buffers reside outside the Java heap but still consume native/container memory. If you monitor only heap, a process can be killed for exceeding container memory limits even when heap is relatively low.

Buffer pool metrics only reflect buffers managed through JVM-exposed mechanisms. JNI/native allocations or separate native libraries may require NMT, JFR, allocator metrics, or OS tools.

## 9. OperatingSystemMXBean and Process CPU

Standard `OperatingSystemMXBean` can provide available processor count and system load average if supported by the platform. Some JVMs expose extensions like `com.sun.management.OperatingSystemMXBean` with process CPU load, system CPU load, process CPU time, and memory information.

These extensions are not fully portable. APIs and metric semantics can differ across Java versions, vendors, and OSes. Use Micrometer system binders or proper container metrics rather than assuming every method exists on every JVM.

### Host CPU vs. Container CPU

In a container, the host may still have spare CPU while the process is hitting quota/throttling. Track:

- Process CPU usage.
- System CPU usage.
- Container CPU quota/usage.
- Throttled periods/time.
- CPU limit and effective CPU count.
- Run queue/runnable backlog if available.

Do not take `availableProcessors()` as sole proof of CPU quota. Modern JDKs have better container awareness, but configuration and versions still need verification.

## 10. File Descriptors and Non-JVM Resources

JMX platform MXBeans do not have a standard cross-platform interface for all file descriptors. Some JVMs expose Unix-specific extensions or custom attributes. Micrometer provides system binders on supported platforms; container/runtime metrics can also supply FD usage.

Beyond FDs, you need application-level metrics:

- Open file/stream counts if managed by the app.
- HTTP client connection pool active/idle/pending.
- JDBC pool active/idle/pending/acquire latency.
- Executor active/queued/rejected.
- Queue depth, oldest age, and queued bytes.
- Socket connection counts and error rates.
- In-flight requests and request durations.

JVM MXBeans cannot automatically know about every pool managed by third-party libraries. Use library binders, Spring Boot metrics integration, or pool instrumentation APIs.

## 11. Micrometer: A Unified Metrics Model

Micrometer provides a facade over metrics backends. The application creates meters and records measurements via `MeterRegistry`; the specific registry decides how to publish or scrape them.

Core meter types:

| Meter | Used for | Example |
|---|---|---|
| Counter | Monotonically increasing events | Rejected tasks, request errors |
| Gauge | Current value | Heap used, active connections, queue size |
| Timer | Duration and execution count | Pool acquire latency, request duration |
| DistributionSummary | Distribution of non-time values | Payload size, response bytes |
| LongTaskTimer | Long-running operations | Export/report operations |
| FunctionCounter/FunctionTimer | Reading counters/times from existing objects | Pools or components with cumulative stats |

Counters should not decrease. Gauges can go up or down. Timers record count and total time and can export histograms/percentiles depending on backend configuration.

### MeterRegistry

An application typically has a single registry or composite registry managed by the framework. For example:

- `PrometheusMeterRegistry`.
- `SimpleMeterRegistry` for testing/local use.
- `CompositeMeterRegistry` when publishing to multiple backends.

Do not create a new registry for every request or operation. The registry holds meter identities and state; repeated creation causes overhead and can generate excessive series.

## 12. Binding JVM Metrics with Micrometer

Micrometer includes binders that read platform MXBeans and register corresponding meters.

Example using Micrometer Core directly:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.jvm.ClassLoaderMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmGcMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmThreadMetrics;
import io.micrometer.core.instrument.binder.jvm.UptimeMetrics;
import io.micrometer.core.instrument.binder.system.ProcessorMetrics;

JvmGcMetrics bindJvmMetrics(MeterRegistry registry) {
    new ClassLoaderMetrics().bindTo(registry);
    new JvmMemoryMetrics().bindTo(registry);
    new JvmThreadMetrics().bindTo(registry);
    new UptimeMetrics().bindTo(registry);
    new ProcessorMetrics().bindTo(registry);

    JvmGcMetrics gcMetrics = new JvmGcMetrics();
    gcMetrics.bindTo(registry);
    return gcMetrics;
}
~~~

This example illustrates a Micrometer version that provides these binders. Check your artifact/version because binders, metric names, and tags can change across major versions. Some binders such as GC may register listeners; if created manually, keep the returned object in the lifecycle owner and close it on application shutdown according to that version's contract. If the framework manages binders, let the framework own their lifecycle.

### Spring Boot Actuator

In Spring Boot, when Actuator and a compatible Micrometer registry are on the classpath, many JVM/system binders are auto-configured. Avoid manually re-binding the same binders if the framework already registers them, as that can produce duplicate meters or extra listeners.

An illustrative configuration to expose endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
~~~

This is only an illustrative exposure configuration. You must add security policies, network restrictions, and proper registry configuration. Do not expose all Actuator endpoints to the internet just to collect metrics.

### Prometheus Registry

When using the Prometheus registry, the application exposes a scrape endpoint such as `/actuator/prometheus` per framework configuration. Prometheus pulls metrics at the scrape interval and stores time series.

Metric names shown in Prometheus may include suffixes like `_total`, `_seconds`, `_bytes`, or histogram bucket structures depending on the meter and registry. Verify the actual output rather than assuming identical names across backends.

## 13. Common Micrometer Metrics for the JVM

Metric names can vary by version and registry, but common groups include:

| Group | Common Metric | Meaning |
|---|---|---|
| Memory | `jvm.memory.used` | Memory currently used by area/pool |
| Memory | `jvm.memory.committed` | Memory committed |
| Memory | `jvm.memory.max` | Maximum if available |
| GC | `jvm.gc.pause` | Pause events/durations per binder |
| GC | `jvm.gc.live.data.size` | Estimated live data on supported collectors |
| GC | `jvm.gc.max.data.size` | Max data size if supported by binder |
| Threads | `jvm.threads.live` | Live thread count |
| Threads | `jvm.threads.peak` | Peak thread count |
| Threads | `jvm.threads.daemon` | Daemon thread count |
| Class loading | `jvm.classes.loaded` | Current loaded class count |
| Class loading | `jvm.classes.unloaded` | Unloaded class count/rate depending on meter |
| Uptime | `process.uptime` | Process uptime |
| CPU | `process.cpu.usage` | Process CPU usage if supported by binder/OS |
| CPU | `system.cpu.usage` | System CPU usage if supported |

This is an indicative list, not an immutable contract. Always verify names, units, tags, and semantics for the deployed Micrometer version.

## 14. Creating Custom Gauges for Queues and Pools

JVM binders do not automatically expose all application resources. Queue depth and pool pending counts must be instrumented from the real objects.

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

Gauge.builder(
        "worker.queue.size",
        executor,
        e -> e.getQueue().size()
    )
    .description("Tasks waiting in the worker executor")
    .register(registry);
~~~

A gauge should reference an object whose lifecycle outlives the meter. Micrometer gauges typically hold a weak reference to the observed object; if the object is garbage collected, the gauge can stop providing useful values. Keep a strong reference to the executor/pool in its owning component.

Do not create a new gauge every time queue size changes. Register the meter once, and let the gauge read the current value.

### Pool Metrics

If using HikariCP, you can use its corresponding binder/integration or expose:

- Active connections.
- Idle connections.
- Total connections.
- Pending threads.
- Connection timeout count.
- Acquire duration.

Do not share one meter across multiple pools if you need to distinguish them. Use a stable `pool` name tag, never dynamic connection/request names.

### Executor Metrics

Track:

- Active worker count.
- Pool size.
- Queue size/capacity.
- Completed task count.
- Rejected task count.
- Task execution duration.
- Queue wait duration.

`ThreadPoolExecutor` exposes some basic counts; rejected count usually needs instrumentation inside `RejectedExecutionHandler` or the submitter layer.

## 15. Using Counter, Gauge, and Timer with Correct Semantics

### Counter

Used for cumulative event counts:

~~~java
Counter rejected = Counter.builder("worker.tasks.rejected")
    .description("Tasks rejected by the worker executor")
    .register(registry);

rejected.increment();
~~~

Do not use a `Gauge` to count cumulative events if the value only increases. The backend needs `rate`/`increase` to view event counts over a window.

### Gauge

Used for current state:

~~~java
Gauge.builder(
        "database.pool.active",
        dataSource,
        source -> readActiveConnections(source)
    )
    .register(registry);
~~~

The gauge reader function must be cheap, non-blocking, and must never open a new connection just to measure the connection pool.

### Timer

Used for durations:

~~~java
Timer acquireTimer = Timer.builder("database.pool.acquire")
    .publishPercentileHistogram()
    .register(registry);

Connection connection = acquireTimer.recordCallable(dataSource::getConnection);
~~~

Calling `recordCallable` in this example must be inside a method that declares or handles exceptions appropriately; `DataSource.getConnection()` can throw `SQLException`. The Timer records acquire duration while still letting exceptions propagate to the caller.

Measure both count and duration. Percentile histograms have cost and generate extra series; enable them only for critical metrics and choose appropriate buckets.

### Do Not Measure Duration with Wall-Clock Time

Micrometer `Timer` uses a clock abstraction/monotonic timing suitable for durations. In custom code, use `Timer` or `System.nanoTime()` rather than subtracting `currentTimeMillis()`.

## 16. Naming and Units

Metric names should:

- Describe the resource or operation.
- Have clear units following the backend's conventions.
- Contain no dynamic values.
- Maintain identical semantics across instances.
- Follow a consistent naming convention.

Good examples:

- `runtime.heap.used` or standard binder metrics.
- `database.pool.acquire` with seconds unit in the timer.
- `worker.queue.size`.
- `worker.tasks.rejected`.
- `http.client.requests` with bounded `method`/`status`/`outcome` tags.

Avoid names like `heap_used_for_user_123` or `request_to_customer_x`. Distinguishing values should be tags only when cardinality is bounded and useful.

Do not rename standard binder metrics just for aesthetics; dashboards and alerts must remain consistent with the version/backend.

## 17. Tags and Cardinality

Every combination of metric name + tag values can create a new time series. High tag cardinality can drive up backend RAM, CPU, storage, and query times.

Tags that are usually safe when their value sets are finite:

- service.
- environment.
- region.
- endpoint template.
- HTTP method.
- status class.
- configured pool name.
- resource area.
- GC action/cause if finite in count.

Avoid:

- User ID.
- Request ID.
- Session ID.
- Raw URLs with path parameters.
- Full SQL queries.
- Exception messages.
- Thread IDs or dynamic thread names.
- Cache keys.
- Unbounded tenant IDs.

For tenant metrics, use top-N, aggregation, or a bounded set of selected tenants. Per-request details belong in sampled logs/traces, not as labels on every time series.

## 18. Direct JMX vs. JMX Exporter

There are two common ways to read MBeans:

### JMX Client

JConsole, Java Mission Control, or a JMX client can connect to the `MBeanServer` to read attributes and invoke operations. This is useful for investigations, though not always suitable for high-frequency metric scraping.

### Prometheus JMX Exporter

JMX Exporter can run as a Java agent or standalone exporter, reading MBeans and converting them to Prometheus exposition format. Mapping configurations determine which MBean attributes are exported, along with metric names and labels.

Conceptual configuration example:

~~~yaml
rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>(used|committed|max)'
    name: jvm_memory_heap_$1_bytes
    type: GAUGE
~~~

This is an illustrative mapping example; exact rule syntax depends on the JMX Exporter version. Inspect actual sample output, especially for `ObjectName`s with commas, composite attributes, and pool names with special characters.

### Micrometer or JMX Exporter?

| Criterion | Micrometer Binders | JMX Exporter |
|---|---|---|
| JVM source | Reads MXBeans directly in-app | Reads MBeans |
| Application metrics | Integrates directly with code | Must expose as MBeans or another source |
| Naming/tags | Via Meter API and binders | Via mapping rules |
| Configuration | In application/framework | Exporter config |
| Remote JMX | Not required for local binders | May be needed depending on deployment mode |
| Use case | Unified application + JVM metrics | Legacy MBeans or MBean-specific scraping |

You do not strictly have to pick only one. Micrometer fits new instrumentation; JMX Exporter is useful when collecting MBeans from legacy applications or libraries that already expose JMX.

## 19. Securing Remote JMX

Remote JMX can expose extensive runtime details and management operations. Do not bind JMX ports to the internet or untrusted networks.

Principles:

- Enable remote JMX only when there is a clear operational need.
- Restrict network access via private networks, firewalls, or tunnels.
- Enable authentication and TLS appropriate to the environment.
- Use least-privilege accounts, separating read-only access if possible.
- Manage credentials as secrets; do not place them on easily exposed command lines or in logs.
- Never run without authentication in production.
- Monitor access and rotate credentials periodically.
- Check both the RMI registry and connector ports; do not open just one port and assume it is secure.
- Disable remote JMX when not needed.

The local platform `MBeanServer` can still be read in-process by Micrometer without opening a remote JMX port.

### Do Not Expose Management Operations to End Users

MBeans may include operations that mutate runtime state. Metrics endpoints should be read-only and network-restricted. Never allow end users to invoke JMX operations like setting thresholds, triggering GC, or changing configuration.

## 20. Spring Boot Actuator and Metrics Endpoints

Spring Boot Actuator provides health, metrics, and Prometheus endpoints when the corresponding dependencies are configured. The metrics endpoint lets you inspect meters; the Prometheus endpoint outputs the exposition format for scrapers.

An illustrative configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
~~~

Actual configuration depends on the Spring Boot version. Endpoint exposure does not mean the endpoint is secured; use Spring Security or network policies so only the monitoring system and operators are allowed access.

Do not expose `env`, `configprops`, `heapdump`, `threaddump`, or `shutdown` endpoints publicly. They can leak sensitive data or have heavy impact on the process.

## 21. Container and Host Metrics Must Accompany JVM Metrics

JVM metrics do not reflect all container resources.

Also track:

- Container memory current/limit and OOM events.
- CPU usage, quota, and throttling.
- Container PID/thread count.
- File descriptor limits and usage.
- Network bytes, packets, errors, and connection states.
- Disk I/O and ephemeral storage.
- Process RSS and native memory.
- Restart counts and termination reasons.

For example, heap may be at 500 MiB while process RSS is near the container memory limit due to direct buffers/native memory. Watching only `jvm.memory.used` misses the `OOMKilled` risk.

### Cgroup Versions and Runtimes

Cgroup metric paths and filenames differ between cgroup v1/v2 and container runtimes. Use agents/exporters or platform integrations that understand the environment rather than hardcoding paths in the application.

## 22. Sampling Interval and Overhead

Scraping too frequently increases overhead on the collector, network, storage, and query backend. Scraping too infrequently can miss short spikes.

Choose intervals based on:

- How fast the resource changes.
- SLOs and desired detection time.
- Number of instances and metric series.
- Cost of binders or JMX queries.
- Retention and query patterns.

Examples:

- JVM heap/thread/pool metrics can often be scraped every 15–30 seconds for operational dashboards.
- Critical saturation signals may need faster sampling or event-driven notifications.
- JFR/heap dumps/thread dumps are diagnostic artifacts, not periodic scrape metrics.

These intervals are examples only. Test overhead in a production-like environment and avoid having all collectors scrape at the exact same instant if that causes bursts.

### JMX Queries Also Have Cost

Some attributes are cheap to read, while some operations lock or scan many threads. Do not invoke `dumpAllThreads`, `findDeadlockedThreads`, or heap diagnostics on every routine scrape. Separate lightweight metric polling from controlled diagnostic actions.

## 23. Histograms and Percentiles

p50/p95/p99 latencies are more useful than averages when tail latency matters. Micrometer can publish histogram buckets depending on registry and configuration.

Histograms let the backend compute aggregated percentiles across many instances, whereas client-side percentiles generally cannot be accurately aggregated across processes.

Place buckets around SLOs and common latency bands. Histograms multiply series for each tag combination, so enable them only for important operations.

Do not average instance percentiles to produce a cluster percentile. Use histogram bucket aggregation or an appropriate backend query.

## 24. JVM and Resource Dashboards

A practical dashboard can be organized into groups:

### Memory

- Heap used/committed/max.
- Heap pool usage.
- Post-GC live set if available.
- Non-heap/metaspace.
- Direct/mapped buffer used.
- Process RSS/container memory.

### GC

- Pause duration p50/p95/p99.
- Collection count/rate.
- Collection time rate.
- Allocation rate.
- Old-gen occupancy.
- GC CPU if available.

### Threads and Execution

- Live/peak/daemon threads.
- Executor active/queue/rejected.
- Blocked/runnable/waiting distribution.
- In-flight requests.
- Task queue wait and execution duration.

### Pools and Network

- DB/HTTP pool active/idle/pending.
- Acquire latency p95/p99.
- Connection timeouts.
- Socket/FD usage.
- Request errors and timeouts by dependency.

### Runtime Health

- Process uptime/restarts.
- Process/system/container CPU.
- CPU throttling.
- Request throughput and latency.
- Queue depth/oldest age.
- Mode/degradation state.

Align panels on the same time axis to reveal relationships. For example, rising heap, rising GC pauses, rising request p99, and growing executor queues may form one connected causal chain.

## 25. Trend- and Impact-Based Alerting

Do not alert merely because heap used exceeded 80% in a single sample. Combine:

- Thresholds and sustained duration.
- Live set growth rate.
- GC pauses and allocations.
- Queue/pool saturation.
- Request SLOs.
- Container headroom.
- Error/rejection rates.

Conceptual rule example:

~~~text
ALERT HeapPressure
WHEN heap_live_set / heap_max > 0.85
FOR 5 minutes
AND gc_pause_p99 > service_gc_pause_budget
OR allocation_rate remains above sustainable baseline
~~~

This is illustrative logic and must be rewritten in the syntax and grouping rules of your alert engine. Use explicit logical parentheses so AND/OR operator precedence does not trigger unintended alerts.

### Symptom vs. Cause Alerts

- Cause: high heap live set, DB pool pending, CPU throttling.
- Symptom: high request p99, timeouts, rejections, dropping throughput.
- User impact: core SLO violation or failing business operations.

A resource alert does not always require paging if the service remains healthy; however, sustained symptoms must take priority. Dashboards should help operators connect causes and impacts.

## 26. Avoiding Duplicate and Inconsistent Metrics

An application might export JVM memory simultaneously via Micrometer, JMX Exporter, and another agent. That creates duplicate series and makes dashboards hard to read.

Rules:

- Choose a canonical source for each metric family.
- Document metric ownership and naming.
- Avoid binding the same binder multiple times.
- Do not mix bytes and MiB in the same metric.
- Do not add committed memory to used memory.
- Do not treat heap max as container memory limit.
- Standardize `service`/`instance`/`environment` tags.
- Record Micrometer/JDK version changes when metric semantics shift.

If you need to switch sources, maintain dashboard/query compatibility or perform controlled migrations.

## 27. Custom JMX MBeans for Business/Runtime Metrics

Applications can expose custom MBeans for domain-specific runtime state unknown to the JVM, such as:

- Current pending tasks.
- Resource budget mode.
- Retry token balance.
- Active tenant quotas.
- Last successful cleanup timestamp.
- Number of rejected operations.

However, for new time-series metrics, Micrometer is usually more convenient. Custom MBeans remain helpful for administration/diagnostics or legacy integration.

Do not expose object graphs, secrets, or dangerous operations. MBean attributes must have clear semantics and never perform blocking I/O inside getters.

## 28. Example: Combining JVM Binders and Application Meters

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.binder.jvm.ClassLoaderMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmThreadMetrics;
import java.util.concurrent.ThreadPoolExecutor;

final class RuntimeMetrics {
    private final Counter rejected;
    private final Timer taskExecution;
    private final ThreadPoolExecutor executor;

    RuntimeMetrics(
            MeterRegistry registry,
            ThreadPoolExecutor executor) {
        this.executor = executor;

        new JvmMemoryMetrics().bindTo(registry);
        new JvmThreadMetrics().bindTo(registry);
        new ClassLoaderMetrics().bindTo(registry);

        Gauge.builder(
                "worker.queue.size",
                executor,
                e -> e.getQueue().size()
            )
            .description("Tasks waiting in the worker executor")
            .register(registry);

        this.rejected = Counter.builder("worker.tasks.rejected")
            .register(registry);

        this.taskExecution = Timer.builder("worker.task.execution")
            .publishPercentileHistogram()
            .register(registry);
    }

    void onRejected() {
        rejected.increment();
    }

    void recordTask(Runnable task) {
        taskExecution.record(task);
    }
}
~~~

This is a simplified example. In a real application:

- JVM binders should be registered once at the application lifecycle level.
- Do not instantiate `RuntimeMetrics` per request.
- The executor must outlive the gauge.
- `RejectedExecutionHandler` must call `onRejected()` when a task is rejected.
- The timer should measure execution properly; if queue wait is needed, record a separate timer.
- When using Spring Boot auto-configuration, avoid re-registering binders that are already provided.

## 29. Testing Metric Collection

Test across three layers:

### Binder and Meter Registration

- The registry contains expected meters.
- Meter types are accurate: gauge/counter/timer.
- Tag sets are stable.
- Repeated lifecycle runs do not create duplicate meters.
- Gauge values change as the observed object changes.
- Counters increment accurately when events occur.

### Export and Scraping

- The endpoint returns HTTP success with appropriate authorization.
- Prometheus exposition format parses cleanly.
- Metric names, units, and labels are correct.
- Scraping does not noticeably increase request latency.
- The registry is not recreated per request.
- Management endpoints outside scope are not exposed.

### Runtime Behavior

- Heap allocation bursts show up in memory/GC metrics.
- Controlled thread creation changes thread counts.
- Executor queuing/rejections are recorded.
- DB pool pending/acquire latency reflects saturation.
- Direct buffer usage changes as the application allocates/releases.
- Container CPU throttling is observed at the platform layer.

Do not intentionally cause OOM or deadlocks in production to test alerts. Use test environments, load tests, and bounded fault injection.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Looking only at heap used | Misses native/container memory | Combine RSS, direct buffers, and cgroups |
| Using GC total time as p99 pause | Misreads tail pauses | Use GC logs/JFR/histograms |
| Treating thread count as active requests | Wrong capacity analysis | Combine executor and in-flight metrics |
| Running deadlock scans on every scrape | Adds runtime overhead | Run diagnostics in a controlled manner |
| Exposing remote JMX unprotected | Leaks info/management control | Auth, TLS, and network restrictions |
| Exposing all Actuator endpoints | Exposes config/heap/thread dumps | Expose only what is needed and authorize access |
| Tagging request ID/user ID | Cardinality explosion | Tag only bounded value sets |
| Creating a gauge on every update | Duplicate meters/series | Register once, read object state |
| Gauge does not hold owner reference | Gauge loses values when object is GC'd | Manage lifecycle/references |
| Measuring durations with wall clock | Wrong results on clock jumps | Use `Timer` or `nanoTime` |
| Binding JVM binders twice | Duplicate meters/listeners | Register in a single place |
| Not measuring queues/pools | Misses application saturation | Instrument specific components |
| Metric names without units | Hard to compare in backends | Standardize naming/units |
| Scraping too frequently | Increases overhead and storage | Choose intervals based on need |
| Averaging percentiles across instances | Incorrect percentiles | Aggregate histogram buckets |
| Treating host CPU as container CPU | Misses throttling | Track cgroup metrics |
| Blocking I/O inside MBean getters | Scraping stalls the application | Keep getters lightweight, cache snapshots |

## 31. Implementation Checklist

- [ ] Identify JDK, JVM vendor, and Micrometer/Spring Boot versions.
- [ ] Choose a canonical source for each metric family.
- [ ] Bind JVM memory, GC, thread, class loading, and uptime metrics.
- [ ] Monitor direct buffers and native/container memory.
- [ ] Add OS/cgroup CPU, throttling, RSS, and FD metrics.
- [ ] Instrument connection pools, executors, queues, and sockets.
- [ ] Use counters for cumulative events, gauges for state, and timers for durations.
- [ ] Standardize metric names and units.
- [ ] Keep tag cardinality finite.
- [ ] Register binders/registries once per lifecycle.
- [ ] Choose scrape intervals and histogram buckets based on SLOs.
- [ ] Secure remote JMX and metrics endpoints.
- [ ] Do not expose diagnostic/management endpoints publicly.
- [ ] Build dashboards aligning JVM, application, and container signals on the same timeline.
- [ ] Alert on saturation and user impact.
- [ ] Test binders, exports, scraping, and overhead.
- [ ] Record metric changes when upgrading JDK/Micrometer.

## Conclusion

JMX and platform MXBeans provide a way to read JVM management state such as heap, memory pools, GC, threads, class loading, uptime, and direct buffers. Micrometer normalizes those measurements into meters for export to Prometheus or other metrics backends. However, JVM metrics are only part of the runtime picture: queues, connection pools, executors, sockets, and business operations require separate instrumentation; CPU quotas, FDs, RSS, and container memory require OS/platform sources.

To make observability useful, understand each metric's semantics, distinguish counters from gauges and timers, track appropriate percentiles/histograms, control tag cardinality, and avoid scraping heavy diagnostic operations too often. Remote JMX and Actuator endpoints must have restricted access because they can disclose sensitive information or permit administrative operations.

Dashboards should place JVM, application, and container signals on the same timeline to link resource pressure with latency, rejections, and user impact. When upgrading the JDK, Micrometer, or registries, re-verify metric names, units, tags, and semantics before trusting legacy alerts.
