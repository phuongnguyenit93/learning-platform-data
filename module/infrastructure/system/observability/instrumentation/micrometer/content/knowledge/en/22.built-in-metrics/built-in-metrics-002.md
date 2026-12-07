# Measuring GC, CPU, Process Uptime, and System Resources

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Micrometer provides not only APIs for custom business instrumentation but also built-in binders that collect telemetry from the JVM and the operating system. These binders read information from JVM MXBeans, system APIs, or data sources exposed by the Java platform, and then register them into a `MeterRegistry`.

Important metric groups include heap/non-heap memory, garbage collection (GC) activity, threads, classloaders, CPU, uptime, file descriptors, and disk space. They help answer whether the application is under memory pressure, spending excessive time in GC, consuming high CPU, leaking threads, or running low on system resources. Correct interpretation requires understanding the measurement source, units, limits across JVM/OS/container environments, and relationships among metrics.

## 1. Built-in Metrics and MeterBinder

Micrometer provides classes implementing `MeterBinder`. Each binder reads a group of signals from the JVM or system and registers meters into the registry passed to `bindTo()`.

| Binder | Primary Data Group |
| --- | --- |
| `JvmMemoryMetrics` | Heap, non-heap, and buffer pools |
| `JvmGcMetrics` | GC pause duration, allocation, and post-GC heap data when provided by the JVM |
| `JvmThreadMetrics` | Thread counts by state, live/daemon/peak threads |
| `ClassLoaderMetrics` | Loaded and unloaded class counts |
| `ProcessorMetrics` | Process CPU, system CPU, processor count, and load average where supported by the platform |
| `UptimeMetrics` | Process uptime and start time |
| `FileDescriptorMetrics` | Open file descriptors and maximum limit on supported operating systems |
| `DiskSpaceMetrics` | Free space and total space for a chosen path |

When using Spring Boot Actuator with Micrometer, many JVM and system binders are typically auto-configured. Therefore, before manually registering a binder, check which meters are already present in the registry. Registering the same binder again can cause duplicate registrations, warnings, or meter conflicts depending on meter type and configuration.

## 2. Spring Boot Auto-Registration of JVM and System Metrics

With Spring Boot, add Actuator and the corresponding registry exporter:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Expose the required endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
```

Once the application starts, `/actuator/metrics` lets you discover and inspect individual meters, such as `/actuator/metrics/jvm.memory.used`. `/actuator/prometheus` provides the exposition format for Prometheus scraping if the Prometheus registry is on the classpath and the endpoint is exposed.

The exact meters depend on Spring Boot version, Micrometer version, JVM, and operating system. Some meters may be absent if the platform does not provide the underlying data source, the binder is excluded, or a filter configuration denies the meter.

## 3. Manual Binder Registration Without Auto-Configuration

In Java applications without Spring Boot, you can register binders directly with the registry:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.jvm.ClassLoaderMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmGcMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmThreadMetrics;
import io.micrometer.core.instrument.binder.system.ProcessorMetrics;
import io.micrometer.core.instrument.binder.system.UptimeMetrics;

public final class RuntimeMetrics implements AutoCloseable {
    private final JvmGcMetrics gcMetrics = new JvmGcMetrics();

    public void bindTo(MeterRegistry registry) {
        new ClassLoaderMetrics().bindTo(registry);
        new JvmMemoryMetrics().bindTo(registry);
        gcMetrics.bindTo(registry);
        new JvmThreadMetrics().bindTo(registry);
        new ProcessorMetrics().bindTo(registry);
        new UptimeMetrics().bindTo(registry);
    }

    @Override
    public void close() {
        gcMetrics.close();
    }
}
```

Create a `RuntimeMetrics` instance, call `bindTo(registry)` once during application startup, and call `close()` when the application shuts down to release GC listeners. If file descriptor or disk metrics are needed, register the corresponding binders according to the operating system and path the application wants to monitor. For Spring Boot applications that already auto-configure these binders, do not copy this manual registration snippet into the default configuration.

Some binders hold resources or listeners that must be closed on application shutdown. Follow the lifecycle API of your Micrometer version; do not instantiate binders repeatedly per request or per task execution.

## 4. Reading JVM Memory: heap, non-heap, and buffers

Common memory meters:

| Micrometer Metric | Meaning | Unit |
| --- | --- | --- |
| `jvm.memory.used` | Memory currently used in the memory pool | bytes |
| `jvm.memory.committed` | Memory the JVM has committed for use by the pool | bytes |
| `jvm.memory.max` | Maximum pool limit if defined by the JVM | bytes |
| `jvm.buffer.memory.used` | Memory used by the buffer pool | bytes |
| `jvm.buffer.total.capacity` | Total capacity of the buffer pool | bytes |
| `jvm.buffer.count` | Number of buffers in the pool | count |

`jvm.memory.*` meters typically include an `area` tag with value `heap` or `nonheap`, along with an `id` tag identifying the memory pool such as Eden, Survivor, Old Gen, Metaspace, or Code Cache. Pool names depend on the JVM and garbage collector in use.

The heap holds Java objects managed by GC. Non-heap includes areas such as Metaspace and Code Cache. Direct buffers may be reflected through `jvm.buffer.*`; they are not equivalent to the entire native memory of the process.

Example PromQL calculating heap usage relative to maximum limit:

```promql
sum(jvm_memory_used_bytes{area="heap"})
/
sum(jvm_memory_max_bytes{area="heap"} > 0)
```

The Prometheus names shown here are normalized from Micrometer meters. If `max` is undefined or non-positive, the ratio is meaningless; inspect the actual series and consider using committed as an alternative perspective. High heap usage alone is not enough to conclude a memory leak: you must examine the post-GC trend, allocation rate, live data, and load behavior.

## 5. Monitoring Garbage Collection Activity

`JvmGcMetrics` provides information on GC events and several related memory statistics. Common meters include:

| Micrometer Metric | Meaning | Data Type |
| --- | --- | --- |
| `jvm.gc.pause` | Duration of GC pauses | Timer |
| `jvm.gc.memory.allocated` | Cumulative memory allocated per JVM source | Counter/function counter depending on implementation |
| `jvm.gc.memory.promoted` | Amount of data promoted to longer-lived regions | Counter/function counter depending on implementation |
| `jvm.gc.live.data.size` | Size of live data remaining after GC per JVM source | Gauge |
| `jvm.gc.max.data.size` | Maximum/estimated live data threshold per JVM source | Gauge |

`jvm.gc.pause` includes tags such as `action` and `cause` to distinguish GC action types and causes. The Timer provides count and total pause time; if histograms are enabled, percentiles can be computed from buckets. Specific action/cause names and memory meters depend on the garbage collector and JVM.

Rapidly rising total pause time can indicate that GC is impacting response times. However, not all GC work consists of stop-the-world pauses; some collectors perform work concurrently with the application. Combine pause metrics with allocation rate, post-GC heap, CPU, and JVM GC logs.

## 6. Calculating GC Pause Rate and Allocation Rate

With Prometheus, the rate of GC pauses over 5 minutes:

```promql
sum by (instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
```

Average pause duration per GC event within the window:

```promql
sum by (instance) (
  rate(jvm_gc_pause_seconds_sum[5m])
)
/
sum by (instance) (
  rate(jvm_gc_pause_seconds_count[5m])
)
```

Approximate fraction of pause time per wall-clock second:

```promql
sum by (instance) (
  rate(jvm_gc_pause_seconds_sum[5m])
)
```

For example, a result of `0.03` can be read as roughly 3% of the time in the window recorded as GC pauses, across the aggregated timer scope. This is an approximate signal; verify the meter scope, number of JVMs, and pause types before interpreting it.

Memory allocation rate, if the corresponding counter series is exported:

```promql
rate(jvm_gc_memory_allocated_bytes_total[5m])
```

Series names may vary by registry version. Confirm actual names and suffixes at `/actuator/prometheus`. A high allocation rate combined with increasing GC pauses can indicate that the application is allocating many objects or that workload patterns have changed; it does not by itself prove a memory leak.

## 7. Threads and Classloaders

`JvmThreadMetrics` provides thread counts and thread states. Common meters:

- `jvm.threads.live`: number of currently live threads.
- `jvm.threads.daemon`: number of daemon threads.
- `jvm.threads.peak`: highest live thread count since the JVM tracking baseline.
- `jvm.threads.states`: thread count by state such as `runnable`, `blocked`, `waiting`, `timed-waiting`.

Continuously rising thread counts can signal unbounded thread creation or unmanaged executors. Many threads in `blocked` state may suggest lock contention; many `waiting` threads are not necessarily an error because thread pools routinely wait for work.

`ClassLoaderMetrics` typically provides:

- `jvm.classes.loaded`: number of classes currently loaded in the JVM.
- `jvm.classes.unloaded`: cumulative count of unloaded classes.

Gradually rising loaded classes can be normal during startup or module loading. If it rises continuously under a steady workload, examine dynamic class generation, proxies, or long-lived classloaders. Combine with heap dumps and JVM diagnostic tools to confirm the root cause.

## 8. CPU and System Load

`ProcessorMetrics` may provide these meters:

| Metric | Meaning | Typical Unit/Range |
| --- | --- | --- |
| `process.cpu.usage` | CPU fraction used by the JVM process | ratio from 0 to 1 if supported by source |
| `system.cpu.usage` | CPU fraction used across the entire system | ratio from 0 to 1 if supported by source |
| `system.cpu.count` | Number of processors visible to the JVM | count |
| `system.load.average.1m` | One-minute load average if supported by OS | load average value |

`process.cpu.usage` reflects the Java process CPU; `system.cpu.usage` reflects the broader system. If process CPU is high while system CPU is low, the process may be consuming most of the CPU capacity allocated to it. If both are high, the machine or node may be under load from multiple processes.

In containers, the processor count visible to the JVM may be constrained by cgroups or runtime configuration and does not necessarily equal the physical host CPU count. CPU quotas, throttling, and container limits must be cross-checked against platform metrics. `system.load.average.1m` may not be supported on some OSes or may have different semantics; the meter may be omitted or return unusable values.

To display process CPU as a percentage, multiply the ratio by 100:

```promql
process_cpu_usage * 100
```

Reading overall system CPU ratio:

```promql
system_cpu_usage * 100
```

Both values are ratios, not counts of cores used. When assessing throttling or usage relative to container quotas, compare against cgroup/container metrics provided by the platform.

## 9. Uptime and Process Start Time

`UptimeMetrics` typically registers:

- `process.uptime`: how long the process has been running, in seconds.
- `process.start.time`: when the process started, typically expressed as epoch seconds.

Uptime helps detect unexpected restarts and correlate with deployments. If `process.uptime` suddenly drops back down, the JVM may have restarted or a new instance may have been created. When a system runs multiple replicas, preserve the `instance`/`pod` label to distinguish the lifecycle of each process.

Do not use uptime alone to conclude an application is healthy. A long-running process can still be deadlocked or leaking resources; a newly started process may simply be warming up.

## 10. File Descriptors and Disk Space

On supported operating systems, `FileDescriptorMetrics` may export:

- `process.files.open`: number of open file descriptors.
- `process.files.max`: maximum file descriptor limit the process can use.

File descriptor utilization ratio:

```promql
process_files_open / process_files_max
```

A steadily climbing ratio can suggest unclosed files/sockets or growing connection load. Compare against traffic, connection pools, and container/OS limits.

`DiskSpaceMetrics` tracks space for a configured path, typically with `disk.free` and `disk.total` meters in bytes. It reflects only the path monitored by the binder, and does not automatically represent every filesystem or volume in a container.

Used space ratio for the path:

```promql
1 - (disk_free_bytes / disk_total_bytes)
```

Disk metrics typically include a `path` tag; if monitoring multiple paths, keep this tag in queries so distinct filesystems are not summed together incorrectly. Multiply by 100 to display percentages.

Example of manual registration for a path:

```java
import io.micrometer.core.instrument.binder.system.DiskSpaceMetrics;
import java.io.File;

new DiskSpaceMetrics(new File("/var/lib/app"))
    .bindTo(registry);
```

On Windows, the path must be a valid directory/drive in the deployment environment. In containers, monitor the mount point containing actual data; the host filesystem and the filesystem visible from inside the container may differ.

## 11. Summary of Meters and Operational Questions

Metrics are most informative when read together:

| Symptom | Meters to Correlate | Follow-Up Question |
| --- | --- | --- |
| Rising heap usage | `jvm.memory.used`, `jvm.memory.max`, `jvm.gc.live.data.size` | Does post-GC heap grow across multiple cycles? |
| Increasing GC pauses | `jvm.gc.pause`, allocation rate, CPU | Is there an allocation burst or is the collector under pressure? |
| High process CPU | `process.cpu.usage`, `system.cpu.usage`, `system.cpu.count` | Is CPU driven by workload, GC, or a busy-loop thread? |
| Continuously rising threads | `jvm.threads.live`, `jvm.threads.states` | Is there an unbounded executor or unreleased threads? |
| File descriptors near limit | `process.files.open`, `process.files.max` | Are sockets/files being retained or is a connection pool oversized? |
| Disk filling up | `disk.free`, `disk.total` | Are logs, temp files, or application data growing? |
| Frequent instance restarts | `process.uptime`, `process.start.time` | Are there OOMs, liveness probe failures, deployments, or crashes? |

Metrics provide signals for localization. Confirming the root cause may require GC logs, thread dumps, heap dumps, profilers, application logs, or container/orchestrator metrics.

## 12. Inspecting via Actuator and Prometheus

With the Actuator endpoint, you can inspect a specific meter:

```text
GET /actuator/metrics/jvm.memory.used
GET /actuator/metrics/jvm.gc.pause
GET /actuator/metrics/process.cpu.usage
GET /actuator/metrics/process.uptime
```

The metrics endpoint typically returns the meter name, measurements, and available tags. You can pass the `tag` query parameter to filter by a specific tag, depending on the endpoint and Spring Boot version.

With Prometheus, inspect the exposition output:

```text
GET /actuator/prometheus
```

Meter names are typically normalized to snake case with unit suffixes appended, such as `jvm_memory_used_bytes`, `process_cpu_usage`, `process_uptime_seconds`, or `jvm_gc_pause_seconds_count`. Do not copy names mechanically from documentation; verify the actual metric names and labels produced by your exporter.

When checking, verify:

- Does the meter appear after the application starts?
- Do tags such as `area`, `id`, `state`, `action`, and `cause` have the expected values?
- Is the unit bytes, seconds, count, or ratio?
- Do values change when generating load or triggering GC?
- Is the meter denied or renamed by a `MeterFilter`?

## 13. Alerting and Interpretation Limits

Do not configure alerts based solely on a single instantaneous value. High heap usage can be normal right before GC; waiting threads can reflect an idle state; brief CPU spikes can come from warm-up or batch jobs. Alerts should consider trends, sustained duration, and impact on SLOs.

Key limitations:

- **GC depends on the collector:** action/cause names and metrics can differ across G1, ZGC, Shenandoah, or other collectors.
- **CPU depends on OS/JVM:** some MXBean sources do not support it or return unavailable values.
- **Containers limit resources:** CPU counts and memory visible to the JVM depend on cgroups, runtime, and Java version.
- **Heap is not all memory:** native memory, thread stacks, direct buffers, and memory mappings may not be included in `jvm.memory.used`.
- **Disk path specificity:** `disk.free` only reflects the registered path, not all volumes.
- **An absent metric is not always 0:** the binder may have no data on the current platform, or the metric may be filtered out.

Do not place PIDs, arbitrary filenames, user IDs, or high-cardinality values into tags. Standard binders typically use bounded tag sets like `area`, `id`, `state`, `action`, and `cause`; still monitor cardinality when many memory pools or collector-specific labels exist.

## 14. Common Errors

| Symptom | Causes to Check |
| --- | --- |
| Missing `jvm.*` metrics | Missing Actuator/Micrometer binder, auto-configuration disabled, or filter denying meters |
| Heap max missing or invalid | JVM cannot determine pool limit or pool has no fixed max |
| GC pause equals 0 | No GC pauses in the observation window, collector does not expose data, or metric not yet scraped |
| CPU usage is NaN/absent | OS/JVM does not support measurement source or no valid sample yet |
| `system.cpu.count` differs from host CPUs | JVM/container sees only allocated or limited CPUs |
| File descriptor metrics absent | OS does not support the underlying API or binder not registered |
| Disk metrics do not reflect target volume | Binder monitors a different path than the data mount point |
| Duplicate metrics or registration warnings | Binder already registered by Spring Boot while code also binds manually |
| High heap immediately diagnosed as leak | Live data after GC, allocation, and multi-cycle trends not yet reviewed |

During investigation, check the Actuator endpoint first, determine whether the binder is active, inspect tags and units, and then correlate with JVM/OS sources and container state. Use deep diagnostic tools to confirm leaks, deadlocks, or CPU hotspots.

## 15. Application Principles

Prefer built-in JVM and system metrics binders to collect GC, memory, thread, classloader, CPU, uptime, file descriptor, and disk metrics. With Spring Boot Actuator, let auto-configuration manage default binders; only register manually when the application manages its own registry or needs to monitor an additional source/path.

Read each metric together with its unit and tags, distinguish heap from native memory, process CPU from system CPU, state gauges from cumulative counters, and data that may be missing due to platform limits. Combine GC trends, allocations, post-GC heap, CPU, threads, and uptime to narrow down issues; then use GC logs, thread dumps, heap dumps, or profilers to confirm the root cause. Built-in metrics establish a runtime observability baseline without requiring custom instrumentation for every JVM parameter.
