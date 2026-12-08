# JVM Metrics: Heap, GC, Metaspace, and Thread Counts

A Java application running on Apache Tomcat can gradually slow down even while the HTTP connector remains open, the health endpoint still returns `200`, and CPU stays below 100%. Causes may include the heap retaining many live objects, the Garbage Collector (GC) consuming request-processing time, Metaspace growing because old classloaders are not released after redeployments, or thread counts climbing as requests stall on the database, I/O, or locks. Conversely, heap `used` can look very high while the system is completely healthy—just right before a normal GC cycle. Operators therefore must **read each metric's true meaning, trends over time, and correlation with Tomcat symptoms** instead of staring at a single memory percentage.

This lesson belongs to the **Monitoring** chapter of the Apache Tomcat module. Its scope covers the Java Virtual Machine (JVM) hosting the servlet container and deployed WARs: heap, GC, Metaspace, class loading, platform threads, virtual threads when used, and their relationship with Tomcat's Connectors/Executors. It covers collecting data via JMX/MXBeans, JDK diagnostic commands, Micrometer/Prometheus metrics, dashboard design, alerting, sizing, load testing, and production troubleshooting runbooks.

Examples assume HotSpot/OpenJDK 17+ and Tomcat 11; certain sections cover virtual-thread capabilities on Java 21+. **Memory pool names, GC collectors, MBeans, metric labels, and diagnostic commands can differ across JDKs, GC algorithms, and distributions.** Always confirm the live JVM and effective node configuration before building dashboards or running heavy commands.

## 1. Four metric groups and the questions they answer

| Group | Representative metrics | Operational question |
|---|---|---|
| **Heap** | used, committed, max, memory-pool usage, post-GC live set | How many objects is the JVM retaining, and is headroom left? |
| **GC** | collection count/time, pause duration p95/p99, allocation/promotion rate | Is the JVM collecting too frequently or pausing too long? |
| **Metaspace / class loading** | Metaspace used/committed, loaded/unloaded classes, classloaders | Is Java class metadata growing abnormally across deploys/redeploys? |
| **Threads** | live, peak, daemon, started, states, deadlocks, connector busy threads | Are there more threads than expected, blocked requests, or saturated pools? |

No single group explains JVM health in isolation. For example:

- Rising heap + rising request throughput + stable GC pauses can simply reflect legitimate load.
- Continuously rising post-GC heap + frequent GC + rising p99 HTTP latency signals retention/leak investigation.
- Low heap yet high container RSS can stem from Metaspace, native stacks, direct buffers, code cache, or other native memory.
- Rising threads while connector `currentThreadsBusy` stays flat can point to custom executors, schedulers, JDBC clients, broker listeners, or libraries.
- Rising Metaspace after every redeploy can indicate old classloaders still pinned by threads/listeners/static references.

~~~mermaid
flowchart LR
    A["Client / HTTP traffic"] --> B["Tomcat Connector + Executor"]
    B --> C["Servlet, Filters, WAR"]
    C --> D["Java objects in Heap"]
    C --> E["Class + ClassLoader in Metaspace"]
    C --> F["Platform / Virtual threads"]
    D --> G["GC reclaims memory"]
    D --> H["Heap MXBeans / pool metrics"]
    E --> I["Metaspace + class loading metrics"]
    F --> J["ThreadMXBean / executor / JFR"]
    G --> K["GC MXBeans / JFR / GC logs"]
    B --> L["Tomcat JMX Connector metrics"]
    H --> M["Dashboard + Alerts"]
    I --> M
    J --> M
    K --> M
    L --> M
~~~

Monitoring aims to answer **what is happening**, **what impact users see**, **which node/Context is affected**, and **what further evidence to gather**.

## 2. JVM memory is not total process memory

The JVM uses multiple memory regions:

~~~text
Tomcat process (RSS / memory usage per OS/container)
├── Java heap                    - Java objects, arrays, HTTP session data...
├── Metaspace                    - Class metadata
├── Compressed Class Space       - Class pointer metadata when enabled
├── Code Cache                   - JIT compiled machine code
├── Platform thread stacks       - Native stacks for platform threads
├── Direct / mapped buffers      - NIO and native/off-heap libraries
├── JVM native structures        - GC, compiler, symbol tables, arenas...
└── Native libraries / memory mappings / other overhead
~~~

`-Xmx` sets the effective maximum heap limit, **not the process RSS limit**. For instance, setting `-Xmx4g` inside a container with a 4 GiB memory limit is risky because non-heap/native regions and the runtime/container itself also need room. A JVM reporting `heap used = 2 GiB` does not mean the process consumes only 2 GiB of RAM.

### Three distinct measurement sources

| Source | What it measures | Limitations |
|---|---|---|
| `MemoryMXBean` | JVM-managed heap and non-heap usage | Does not accurately represent all RSS/native allocations |
| JMX `MemoryPoolMXBean` | Individual pools like Old Gen, Metaspace, CodeHeap | Names and availability vary across collectors/JDKs |
| OS/container | RSS, working set, cgroup memory usage/limit, OOM kills | May include page cache, mappings, and non-heap components |

If a pod is `OOMKilled` while heap metrics sit around 50% of `Xmx`, do not assume the exporter is wrong: check **cgroup limits, RSS, direct memory, thread stacks, Metaspace, and native allocations**. Conversely, `java.lang.OutOfMemoryError: Java heap space` while the cgroup still has headroom points to hitting the JVM heap limit.

## 3. Reading MemoryUsage: init, used, committed, and max

Standard JMX provides `java.lang:type=Memory` with `HeapMemoryUsage` and `NonHeapMemoryUsage` attributes. Each `MemoryUsage` object exposes four fields:

| Field | Unit | Meaning |
|---|---|---|
| `init` | Bytes | Initial size requested by JVM; may be `-1` if undefined |
| `used` | Bytes | Memory currently used; heap used may include uncollected garbage |
| `committed` | Bytes | Memory committed for the pool/heap, `committed >= used` |
| `max` | Bytes | Maximum limit if known; `-1` means **undefined** |

Hypothetical example:

~~~text
Heap:
  init       = 1,073,741,824 B   (1 GiB)
  used       = 2,147,483,648 B   (2 GiB)
  committed  = 3,221,225,472 B   (3 GiB)
  max        = 4,294,967,296 B   (4 GiB)
~~~

From this:

\[
\text{Heap used/max} = \frac{2\ \text{GiB}}{4\ \text{GiB}} = 50\%
\]

\[
\text{Heap used/committed} = \frac{2\ \text{GiB}}{3\ \text{GiB}} \approx 66.7\%
\]

Both ratios are valid and answer different questions. `used/max` compares usage against the **configured ceiling**; `used/committed` compares usage against what the **JVM has currently committed**. Neither tells you whether the bytes used are live retained objects or garbage collectable on the next GC.

### Easily overlooked details

- `max = -1` is not a negative size; **never divide `used` by `max`** when the denominator is undefined.
- The JVM can grow or shrink `committed` depending on collector and conditions, so `committed` does not equal `used`.
- Heap usage is sampled at a point in time; it normally forms a sawtooth pattern as allocations grow and GC reclaims them.
- Never infer object lifetimes from `used` alone without GC/JFR/heap analysis.
- When summing memory pool metrics, check whether pools belong to `area=heap` or `nonheap`; never sum both and call it heap.
- JMX-reported memory differs from OS-reported resident memory; do not expect byte-for-byte matches.

### Example using the Java Management API

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public class HeapSnapshot {
    public static void main(String[] args) {
        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = bean.getHeapMemoryUsage();
        MemoryUsage nonHeap = bean.getNonHeapMemoryUsage();

        System.out.printf("heap: used=%d committed=%d max=%d%n",
                heap.getUsed(), heap.getCommitted(), heap.getMax());
        System.out.printf("nonHeap: used=%d committed=%d max=%d%n",
                nonHeap.getUsed(), nonHeap.getCommitted(), nonHeap.getMax());
    }
}
~~~

This illustrative program runs inside **the monitored JVM itself**. Run as a separate Java process, it prints metrics only for itself—it does **not** automatically measure another Tomcat JVM. To read remotely, connect to that instance's JMX or install an agent/exporter inside Tomcat's JVM.

## 4. Memory pools: Eden, Survivor, Old Gen, and collector differences

Instead of watching only total heap, inspect MBeans like `java.lang:type=MemoryPool,name=<pool-name>`. On HotSpot with G1, common pools include:

- `G1 Eden Space`: where most new objects are allocated; rises and drops rapidly.
- `G1 Survivor Space`: holds objects surviving several young GCs.
- `G1 Old Gen`: holds longer-lived or promoted objects.

However, **do not hardcode these three names for every JVM**. Other collectors use different names, organize memory regions differently, or lack G1's Young/Old split. For ZGC or Shenandoah, base dashboards on the actual pools exposed by JMX and the capabilities of the running collector/JDK.

| Region | Typical pattern | If abnormal, inspect |
|---|---|---|
| Eden | Climbs rapidly then drops after young GC | Allocation rate, request rate, object churn |
| Survivor | Varies with live objects across GCs | Short-term retention, tenuring behavior |
| Old / long-lived region | Fairly steady or climbs with long-term load | Large sessions/caches, classloader refs, leaks |
| Total heap | Sawtooth curve with periodic drops | Headroom and post-GC floor growth rate |

### Post-GC baseline matters more than a single snapshot

Suppose:

~~~text
Time            Heap used right after GC
09:00           1.20 GiB
09:10           1.25 GiB
09:20           1.28 GiB
09:30           1.31 GiB
~~~

While traffic and caches warm up, this can be valid. If the floor keeps rising for hours after stabilization alongside rising full/old GCs and GC pauses, inspect the **live set** and retained object graph.

Do not mechanically take the minimum value between two arbitrary scrapes as “after GC”. Better to collect GC event/collection usage or note clearly on dashboards when using a **nearest approximation**.

### MemoryPoolMXBean may support collection usage

Some pools expose `CollectionUsage`—usage recorded right after a collection. Check `isCollectionUsageThresholdSupported()`/`getCollectionUsage()` and your actual collector. Data may be absent or not updated on every expected cycle. Do not carry G1 pool metrics and thresholds over to another collector unverified.

## 5. Garbage Collection: do not look only at GC counts

GC reclaims unreachable objects. Common metrics include:

- `GarbageCollectorMXBean.getCollectionCount()`: cumulative collection count.
- `GarbageCollectorMXBean.getCollectionTime()`: cumulative collection time in **milliseconds**.
- Individual **GC pause** durations, p50/p95/p99 distributions, and long-pause counts.
- Allocation rate, promotion rate, old occupancy, and live-data-size if exposed by exporter/JFR/collector.
- GC causes, GC types, concurrent phases, and full-GC events in GC logs/JFR.

Per Javadoc, `getCollectionCount()` and `getCollectionTime()` may return `-1` if unavailable; `collectionTime` is an **approximate** cumulative total, not a per-request latency metric or exact measure of every pause. With concurrent collectors, collection cycles and times do not map one-to-one to stop-the-world pauses.

### Turning counters into rates

Given two snapshots at times \(t_1\), \(t_2\):

\[
\text{GC events/second} \approx
\frac{\text{count}(t_2) - \text{count}(t_1)}{t_2 - t_1}
\]

\[
\text{Collection time ratio} \approx
\frac{\text{collectionTimeMs}(t_2) - \text{collectionTimeMs}(t_1)}
{1000 \times (t_2-t_1)}
\]

For example, if GC count grows from 1,000 to 1,020 in 60 seconds, that is ~0.333 collections/second. If `collectionTime` grows by 6,000 ms in that window, the ratio is roughly 10%. **Do not interpret this as strictly 10% CPU or 10% stop-the-world time**—with multiple GC workers, concurrent phases, and collector accounting, meanings differ. Use pause histograms, GC logs/JFR, and request latency to assess user impact.

On JVM restarts, cumulative counters reset. Dashboards must handle resets rather than turning negative deltas into “reverse GC”. In Prometheus, use `rate()`/`increase()` over properly scraped counters instead of subtracting across restarts.

### GC signals to combine

| Signal | Question | Pitfall |
|---|---|---|
| GC count/rate | Is GC happening more frequently? | Many brief young GCs can be normal |
| GC time ratio | Is total collection time cost rising? | Collector-specific, not p99 pause |
| GC pause p99/max | Do clients hit long request stalls? | Needs proper histogram/event data |
| Old/live post-GC heap | Is live data accumulating? | Cache warm-up is not always a leak |
| Allocation rate | Is the app allocating too fast? | High allocation can be fine if GC keeps up |
| Full GC/GC cause | Is the JVM under pressure or hitting explicit GC? | Not every collector shares identical concepts |

## 6. Young GC, old GC, concurrent GC, and latency

Under common generational models, most objects are short-lived and reclaimed in young collections. Longer-lived objects reside in old-generation/long-lived regions. Modern collectors also perform concurrent work; a single “collection” can span multiple phases.

**GC throughput** and **GC latency** differ:

- Throughput: fraction of time the application executes useful work vs. GC overhead.
- Latency: duration of application pauses or slowdowns caused by GC activity.
- Headroom: remaining heap before the collector needs emergency reclamation or allocation fails.

An app with high throughput yet occasional 1–2 second pauses can violate a p99 SLO. Conversely, hundreds of tiny pauses may be acceptable if HTTP p99 stays within target.

~~~mermaid
sequenceDiagram
    participant R as HTTP requests
    participant JVM as JVM application threads
    participant GC as Garbage Collector
    participant M as Metrics

    R->>JVM: Process and allocate objects
    JVM->>M: Heap used rises, allocation rises
    GC->>JVM: Start collection / possible pause
    GC->>M: GC event, pause duration, cause
    GC-->>JVM: Resume application
    JVM->>M: Post-GC heap + request latency
~~~

When inspecting charts, align along the same timeline:

1. Heap used/committed/max and Old/long-lived pool.
2. GC pauses p95/p99, count, `collectionTime`, and GC causes.
3. HTTP requests/second, active sessions, p95/p99 latency, and error rate.
4. Process/cgroup CPU throttling and container memory/OOM events.

If spikes correlate without matching direction, dig deeper before increasing heap or switching collectors.

## 7. Enabling controlled GC logs on JDK 17+

Modern JDKs provide **Unified JVM Logging** via `-Xlog`. You can write GC events and safepoints to rotating files:

~~~text
-Xlog:gc*,safepoint:file=/srv/tomcat/instance-a/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

This is a **JVM option**, not a line in `logging.properties`. On tarball Tomcat, declare it via `CATALINA_OPTS` in a managed `setenv.sh`:

~~~bash
# Staging config snippet; confirm path permissions and disk space.
CATALINA_OPTS="$CATALINA_OPTS -Xlog:gc*,safepoint:file=$CATALINA_BASE/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"
export CATALINA_OPTS
~~~

Before applying:

- Verify your actual JDK and `java -Xlog:help` syntax in the target environment.
- Ensure the destination has write permissions, quotas, retention, and log collection.
- Measure overhead; `gc*` is more verbose than `gc`—never enable `trace` broadly.
- Verify file rotation policies: file count, filesize, restarts, open handles, and backups.
- Confirm your launcher (systemd/Windows service/container) actually loads `CATALINA_OPTS`.

JVM GC logs are **separate** from JULI `catalina.YYYY-MM-DD.log` and `catalina.out`. Adding a JULI handler does not enable `-Xlog:gc`.

### Reading a GC event

Logs typically reveal pause cause, duration, before/after heap, reclaimed regions, and relative timestamps. Look for:

- Timestamps matching latency spikes or HTTP timeouts.
- Unusually long pauses and intervals between pauses.
- Whether post-GC heap actually shrinks significantly.
- Full/old collections, evacuation failures, or allocation stalls.
- GC events right before container kills or `OutOfMemoryError`.

Do not infer a “leak” from a single GC reclaiming little memory: live objects may be valid sessions/caches. Look for repeated trends, traffic context, and heap object references.

## 8. Metaspace: tracking class metadata and classloaders

**Metaspace** is native memory managed by HotSpot to store class metadata. It is non-heap and distinct from Java objects in the heap. Related metadata regions may also appear separately, such as `Compressed Class Space` when compressed class pointers are enabled.

In Tomcat, each web application usually has its own `WebappClassLoader`. On WAR deployment, frameworks load servlets, filters, entities, proxies, dynamically generated classes, and libraries. On redeployment, the old classloader can only be reclaimed once **no references keep it or its classes alive**, and the JVM performs class unloading according to collector behavior.

### Metrics to track

| Metric | Source | Meaning |
|---|---|---|
| `Metaspace used` | `java.lang:type=MemoryPool,name=Metaspace` on HotSpot | Metadata currently in use |
| `Metaspace committed` | Same pool | Memory committed for Metaspace |
| `Metaspace max` | Same pool, if defined | Effective limit if exposed by JVM |
| `Compressed Class Space used` | Matching MemoryPool if present | Class pointer metadata |
| `LoadedClassCount` | `java.lang:type=ClassLoading` | Classes currently loaded |
| `TotalLoadedClassCount` | ClassLoading MXBean | Total classes ever loaded |
| `UnloadedClassCount` | ClassLoading MXBean | Total classes unloaded |
| Classloader statistics | `jcmd VM.classloader_stats`, JFR | Class/classloader breakdown and retention |

`TotalLoadedClassCount` and `UnloadedClassCount` are **cumulative counters**. `LoadedClassCount` is a snapshot. Rising class counts right after deployment or warm-up are not automatically a leak.

### Why MaxMetaspaceSize is not viewed like Xmx

`-XX:MaxMetaspaceSize=<size>` caps Metaspace in HotSpot. When unset, usage is mainly bounded by native memory or other JVM/OS limits, and JMX `max` may report `-1`. Read the actual JVM flags rather than assigning an arbitrary ceiling to `Metaspace max`.

Setting the cap too low can trigger:

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

while the heap still has headroom. Raising `MaxMetaspaceSize` helps when the app genuinely needs more metadata, yet does not replace investigating classloader leaks or runaway dynamic proxies/classes.

### Tracking pattern across redeployments

Suppose staging redeploys the same WAR on schedule:

| Time | Post-stabilization Metaspace | Loaded classes | Interpretation |
|---|---:|---:|---|
| After deploy 1 | 160 MiB | 18,000 | Baseline |
| After deploy 2 | 168 MiB | 18,150 | Possible warm-up/caching |
| After deploy 3 | 205 MiB | 21,000 | Needs investigation |
| After deploy 4 | 248 MiB | 24,200 | Suspicious sustained growth |

These numbers are purely hypothetical. Confirming a leak requires evidence that old classloaders remain pinned by `ThreadLocal`s, custom threads, timers, JDBC drivers, logging libraries, static references, JNDI/resource cleanup gaps, or listeners. Class unloading does not always occur immediately on undeploy, so do not expect Metaspace to drop instantly every redeploy.

### Mitigating risk

- Clean up WAR-created threads, executors, timers, listeners, and subscriptions in `contextDestroyed`.
- Avoid caching webapp classes/objects inside static caches owned by a parent classloader.
- Audit `ThreadLocal` usage on pooled threads outliving the Context.
- Close WAR-owned JDBC resources, network clients, and agents.
- Bound uncontrolled dynamic class/proxy generation.
- Use heap dumps, JFR, classloader stats, and Tomcat leak-detection logs to find roots.

Restarting the JVM clears retained classloaders yet only **masks the symptom** if the next redeploy leaks again. Production fixes belong in lifecycle/application code.

## 9. Diagnosing Metaspace without adding unnecessary risk

JDK tools like `jcmd` inspect a running HotSpot JVM. Run under an account with attach permissions, inside a compatible environment/namespace, targeting the exact Tomcat PID.

~~~bash
# PID=12345 is an example only; verify the process before running.
jcmd 12345 VM.version
jcmd 12345 VM.flags
jcmd 12345 VM.metaspace
jcmd 12345 VM.classloader_stats
~~~

- `VM.version` and `VM.flags` confirm JDK/collector/limits.
- `VM.metaspace` prints HotSpot metadata region stats; output varies across versions.
- `VM.classloader_stats` shows class and metadata counts per classloader; it is not itself a full object retention graph.

For unfamiliar options or impact on your JDK:

~~~bash
jcmd 12345 help VM.metaspace
jcmd 12345 help VM.classloader_stats
~~~

Never schedule heavy diagnostic commands in tight cron loops. With large heaps or class counts, some commands add noticeable overhead; collect selectively within investigation windows.

### JFR as an additional layer of evidence

Java Flight Recorder (JFR) captures real-time events with controllable overhead depending on configuration. In authorized environments:

~~~bash
# Lab JFR; path requires capacity, permissions, and retention.
jcmd 12345 JFR.start name=tomcat-diagnostic settings=profile \
    duration=2m filename=/secure-diagnostics/tomcat-diagnostic.jfr
~~~

JFR files can contain stack traces, class names, network/SQL metadata, and sensitive data for enabled events. Protect with encryption/ACLs and never share publicly. Before running `settings=profile` in production, benchmark overhead on the same JDK and workload.

## 10. ThreadMXBean: what thread count is and is not

`java.lang:type=Threading` is the standard MXBean for **platform threads**. Useful attributes:

| Attribute/metric | Meaning |
|---|---|
| `ThreadCount` | Live platform threads at measurement time |
| `PeakThreadCount` | Highest live platform threads since startup or reset |
| `DaemonThreadCount` | Live platform daemon threads |
| `TotalStartedThreadCount` | Total platform threads ever started |
| `ThreadInfo` / `getThreadInfo` | Stack/state/lock details when available |
| `findDeadlockedThreads()` | Detects certain monitor/ownable-synchronizer deadlocks |

**Important for Java 21+:** `ThreadMXBean` does not count or manage virtual threads. Thus a system running tens of thousands of virtual threads can still show a fairly low platform `ThreadCount`. Never treat `ThreadCount` as total Java threads when virtual threads are enabled.

### Thread states must be read in context

| State | High-level meaning | Always bad? |
|---|---|---|
| `RUNNABLE` | Running or possibly waiting on OS/native I/O per implementation | No; does not always mean burning CPU |
| `BLOCKED` | Waiting to enter a Java monitor lock (`synchronized`) | Sustained can indicate lock contention |
| `WAITING` | Waiting indefinitely for a condition | Can be a normal idle pool worker |
| `TIMED_WAITING` | Waiting with a timeout, sleep/park | Usually normal; inspect stacks |
| `TERMINATED` | Thread finished | Excluded from live count |
| `NEW` | Thread not yet started | Excluded from live count |

A server with 150 `WAITING` threads can be completely healthy with idle pool workers. A server with 40 `RUNNABLE` threads can still crawl due to I/O or CPU contention. **Thread count + state + stack trace + throughput/latency** together supply context.

### Interpreting live/peak/started

Example:

~~~text
ThreadCount              = 135
PeakThreadCount          = 280
DaemonThreadCount        = 118
TotalStartedThreadCount  = 9,800
~~~

- 135 platform threads are alive.
- 280 is the historical peak, **not** a current hard cap.
- 118 daemon threads are a subset of the 135, not additive.
- 9,800 threads have started since JVM startup; rapid growth suggests thread churn, though pools normally reuse threads.

Never conclude “thread leak” simply because `TotalStartedThreadCount` climbs—that counter never decreases. Investigate when **live/peak counts climb over time**, unfamiliar thread names accumulate, or threads keep spawning without shutting down.

## 11. Virtual threads and Tomcat Executor

Java 21 officially supports virtual threads; Tomcat 11 includes `org.apache.catalina.core.StandardVirtualThreadExecutor` to run each task on a virtual thread when configured. This is an **explicit opt-in**, not the default for every Tomcat 11 setup.

Example configuration snippet in `server.xml` (placed inside `Service`, before the Connector referencing it):

~~~xml
<Executor name="virtualExecutor"
          className="org.apache.catalina.core.StandardVirtualThreadExecutor"
          namePrefix="tomcat-virt-" />

<Connector port="8080"
           protocol="HTTP/1.1"
           executor="virtualExecutor" />
~~~

This is illustrative, not a default tuning recommendation. Confirm JDK support and test frameworks/dependencies, database/network backpressure, pinning, and resource limits. Virtual threads are cheaper than platform threads on many workloads, yet they do not make database connections, sockets, memory, or downstream concurrency infinite.

### What monitors virtual threads?

- Use JFR virtual-thread events and scheduler metrics if supported by the JVM/exporter.
- On Java 21, Micrometer offers a dedicated `micrometer-java21` binder for events such as pinning and start/unpark failures per runtime capabilities.
- Newer JDKs may expose scheduler MXBeans with virtual-thread statistics; do not assume they exist on JDK 21.
- Use JDK-appropriate diagnostic tools for virtual-thread dumps when needed rather than relying solely on `ThreadMXBean.dumpAllThreads()`.

Conversely, when a Connector uses `StandardThreadExecutor` or its internal platform-thread pool, `ThreadMXBean` remains useful yet reflects **JVM-wide Java platform threads**. That covers Tomcat, JDBC drivers, schedulers, and libraries—not only HTTP request threads. Internal JVM/native workers (like certain GC/JIT threads) may not appear in `ThreadMXBean` and require OS/JVM tools.

## 12. JVM thread count differs from Tomcat busy threads

Tomcat exposes Connector/Executor metrics via dedicated MBeans, such as ThreadPool `Catalina:type=ThreadPool,name="http-nio-8080"` on common Connector setups. **Actual MBean names depend on Service, Connector, protocol, Executor, and version**—query live MBeans instead of hardcoding names.

| Metric | Source | What it tells you |
|---|---|---|
| `ThreadCount` (JVM) | `java.lang:type=Threading` | Total live platform threads in the JVM |
| `currentThreadCount` (Tomcat) | ThreadPool/Executor MBean if exposed | Worker threads currently in the pool |
| `currentThreadsBusy` (Tomcat) | ThreadPool/Executor MBean if exposed | Worker threads actively serving |
| `maxThreads` | Connector/Executor config and MBean | Worker thread cap when applicable |
| `connectionCount` / `maxConnections` | ProtocolHandler/Connector metrics | Connection count and limit |
| `requestCount` / `errorCount` | GlobalRequestProcessor MBean | HTTP traffic and errors |
| `processingTime` / `maxTime` | Request processor | Cumulative/peak container processing time |

When a Connector references a shared Executor, the Connector's own `maxThreads` attribute may no longer be the effective pool ceiling. Moreover, under NIO and HTTP keep-alive, **an open connection does not continuously hold a request worker thread**. Under async Servlets, the worker returns to the pool while async work continues.

### Example identifying a bottleneck

Suppose:

~~~text
JVM ThreadCount               430
Tomcat currentThreadCount     200
Tomcat currentThreadsBusy     198
Tomcat maxThreads             200
HTTP p99 latency              4.2 seconds
DB connection pool active     30/30
CPU process                   35%
~~~

Request workers are likely waiting on the DB pool or external I/O; low CPU does not mean excess capacity. Capture thread dumps and inspect connection-pool wait times, SQL latency, and request queues. **Never blindly raise `maxThreads`** from 200 to 1,000, which can worsen DB/downstream congestion.

In another case, if JVM `ThreadCount` climbs from 400 to 2,000 while `currentThreadsBusy` stays near 30, hunt for webapp-spawned threads (timers, schedulers, messaging SDKs, unclosed executors) or thread leaks across redeploys.

### Manager Server Status is useful but insufficient

Tomcat Manager Server Status displays JVM memory, connector threads, busy threads, and request info. It helps with quick inspection, yet cannot replace time-series monitoring or expose all GC/Metaspace/virtual-thread details needed for deep analysis.

Manager carries sensitive privileges; never expose `/manager/status` or the JMX proxy publicly just to make scraping easier. Require `manager-status` permissions, management networks, and proper authentication, or use a secured exporter.

## 13. Taking a JVM snapshot via ManagementFactory

You can write Java code running inside the Tomcat application to export metrics safely to a metrics backend, or run it in a lab program. Zero-dependency example:

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.ThreadMXBean;

public final class JvmSnapshot {
    private static void printUsage(String name, MemoryUsage usage) {
        if (usage == null) return;
        System.out.printf(
                "%s used=%d committed=%d max=%d bytes%n",
                name, usage.getUsed(),
                usage.getCommitted(), usage.getMax());
    }

    public static void main(String[] args) {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        printUsage("heap", memory.getHeapMemoryUsage());
        printUsage("nonheap", memory.getNonHeapMemoryUsage());

        for (MemoryPoolMXBean pool
                : ManagementFactory.getMemoryPoolMXBeans()) {
            printUsage("pool " + pool.getName(), pool.getUsage());
        }

        for (GarbageCollectorMXBean gc
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = gc.getCollectionCount();
            long timeMillis = gc.getCollectionTime();
            System.out.printf("gc %s count=%d timeMs=%d%n",
                    gc.getName(), count, timeMillis);
            // -1 means statistic is undefined for this collector.
        }

        ClassLoadingMXBean classes =
                ManagementFactory.getClassLoadingMXBean();
        System.out.printf("classes live=%d total=%d unloaded=%d%n",
                classes.getLoadedClassCount(),
                classes.getTotalLoadedClassCount(),
                classes.getUnloadedClassCount());

        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        System.out.printf(
                "platformThreads live=%d peak=%d daemon=%d totalStarted=%d%n",
                threads.getThreadCount(),
                threads.getPeakThreadCount(),
                threads.getDaemonThreadCount(),
                threads.getTotalStartedThreadCount());
    }
}
~~~

**Critical boundary:** running `java JvmSnapshot` as its own process measures only `JvmSnapshot`. To measure Tomcat, run inside Tomcat (integrated into a secured metrics layer), or attach via a **local/remote JMX connection** to that PID/server. Never expose a public endpoint letting arbitrary clients invoke all JVM diagnostic APIs.

### Snapshot limitations

- Cannot reveal p99 GC pauses or allocation rates from two coarse totals alone.
- Does not count Java 21 virtual threads.
- Cannot attribute heap usage to an individual WAR.
- Does not report full process RSS or all native memory.
- `ThreadCount` is point-in-time, and each MXBean call occurs at slightly different instants.
- Long-term alerting requires timestamped time series with node/instance labels and reset/restart handling.

## 14. Using jcmd, jstat, and thread dumps when metrics look abnormal

JMX and metrics backends show **trends**. When you need root-cause detail, JDK tools pull snapshots from the running Tomcat JVM. Safe workflow: confirm PID → run non-destructive commands → gather lightweight data first → run heavy heap dumps/JFR profiles only when necessary and authorized.

### Identify the JVM before attaching

~~~bash
# List running JVMs visible to the current account.
jcmd -l

# PID 12345 is an example: confirm it is the target Tomcat JVM.
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
~~~

In Kubernetes/containers, PIDs inside a container namespace may differ from host PIDs; run `jcmd`/`jstat` from an environment authorized to attach to that JVM with a compatible JDK version. Never grab a PID from a stale pidfile or vague process name and assume it is the right instance.

### Diagnostic commands and impact levels

| Command | Information | Notes |
|---|---|---|
| `jcmd 12345 GC.heap_info` | Heap summary | Collector/JDK-dependent; not a heap dump |
| `jstat -gcutil 12345 1000 5` | GC/heap utilization every 1s, 5 times | Columns/semantics depend on JDK/collector |
| `jcmd 12345 VM.metaspace` | HotSpot Metaspace stats | Requires JDK supporting command |
| `jcmd 12345 VM.classloader_stats` | Classes per classloader | Does not alone prove a classloader leak |
| `jcmd 12345 Thread.print -l` | Platform thread stacks/lock info | Large output; overhead with huge thread counts |
| `jcmd 12345 JFR.start ...` | Timed stack/event recording | Pick appropriate settings/size/retention |
| `jcmd 12345 GC.class_histogram` | Classes by instance count/shallow bytes | Can trigger GC/pause; check impact |
| `jcmd 12345 GC.heap_dump <file>` | Full heap graph | Can cause major pause, huge files, contains secrets |

Even lightweight read commands **do not have zero overhead**. Never run `GC.heap_dump` on a 10-second monitoring timer or during an incident without verifying disk space, latency impact, write permissions, and data-protection rules.

### Example jstat -gcutil

~~~bash
jstat -gcutil 12345 1000 5
~~~

Classic HotSpot JDKs may output columns such as:

~~~text
 S0   S1    E     O      M    CCS    YGC   YGCT   FGC   FGCT    GCT
 ...
~~~

`E` is Eden utilization (%), `O` is Old utilization (%), `M` is Metaspace utilization relative to reported capacity, and `YGC`/`FGC` and `YGCT`/`FGCT` are GC statistics per collector/JDK. Columns and meanings vary across collectors/JDKs; `-gcutil` does not replace pause histograms, and a 5-second reading cannot prove a memory leak.

### When retained objects must be traced

A heap dump is vital yet sensitive evidence:

~~~bash
# ONLY after assessing impact, with authorization and ample disk space.
jcmd 12345 GC.heap_dump /secure-diagnostics/tomcat-heap.hprof
~~~

Analyze with Eclipse Memory Analyzer (MAT) or equivalent:

1. Check histograms for `byte[]`, `String`, `HashMap`, session DTOs, or oversized caches.
2. Inspect Dominator Tree/retained heap to locate retaining roots.
3. Trace paths to `HttpSession`/Manager, static fields, `ThreadLocal`, classloaders, and listeners.
4. Compare two snapshots across comparable load cycles to avoid mistaking traffic peaks for leaks.
5. Delete or restrict dumps according to security retention rules.

Shallow heap size differs from retained heap size. One tiny object can keep an entire `Map` alive via references; a shared-cache entry can survive after a session is deleted. Never decide based solely on a class histogram.

### Thread dump analysis

~~~bash
jcmd 12345 Thread.print -l
~~~

In thread dumps, inspect:

- Thread names (`http-nio-8080-exec-*`, `tomcat-exec-*`, custom workers, schedulers).
- Repeated stack traces across many request threads.
- `BLOCKED` threads on a monitor, the lock owner, and wait chains.
- `WAITING` threads at JDBC connection pools, socket I/O, `Future.get`, or queue polls.
- Webapp-created threads still running after a redeploy.
- Third-party library threads outside Tomcat, e.g., Kafka/HTTP clients/telemetry SDKs.

One snapshot rarely settles everything: take several spaced apart to see whether threads make progress or remain stuck on the same stack. On JDKs using virtual threads, `Thread.print`/`ThreadMXBean` cannot replace virtual-thread diagnostics; use JDK/JFR virtual-thread tools.

## 15. Designing a metric pipeline: JVM + Tomcat + OS/container

A common stack combines:

~~~mermaid
flowchart TD
    A["Tomcat JVM"] --> B["JMX MXBeans + Catalina MBeans"]
    C["WAR application"] --> D["Micrometer binders / app metrics"]
    B --> E["JMX Exporter / monitoring agent"]
    D --> F["Micrometer Prometheus registry / exporter"]
    E --> G["Prometheus / OpenTelemetry Collector"]
    F --> G
    H["Node / cgroup / container exporter"] --> G
    G --> I["Dashboard: heap, GC, Metaspace, threads, Tomcat, latency"]
    I --> J["Alertmanager / on-call"]
~~~

Components in this diagram are **options**, not mandatory all-at-once installs. Spring Boot may already expose Micrometer metrics via Actuator; standalone Tomcat hosting multiple WARs may use a JMX exporter agent instead of adding libraries to every WAR. The key is **avoiding duplicate metrics** from two exporters that get double-counted.

### Choosing sources per metric

| Needed metric | Possible source | Semantic caveat |
|---|---|---|
| Heap/non-heap memory pools | JMX MemoryMXBean/MemoryPoolMXBean, Micrometer `JvmMemoryMetrics` | Scoped by pool/area; `max` may be undefined |
| GC events & pauses | JMX GarbageCollectorMXBean, Micrometer `JvmGcMetrics`, JFR/GC logs | Counts/time differ from pause histograms; check collector |
| Metaspace/class counts | JMX MemoryPool/ClassLoading, Micrometer `ClassLoaderMetrics` | Class unloading may lag redeployments |
| Platform threads | `ThreadMXBean`, Micrometer `JvmThreadMetrics` | Excludes virtual threads |
| Virtual threads | JFR and matching binder/JDK MXBean | Depends on Java 21+/JDK and exporter |
| Tomcat worker busy/connections | Catalina JMX ThreadPool/Executor/GlobalRequestProcessor | Shared executor differs from local Connector pool |
| CPU/RSS/cgroup limits | OS/container agent | Differs from JVM heap; `OOMKilled` differs from Java heap OOME |
| HTTP latency/errors | Tomcat Valve/app framework/tracing | Correlate with GC and error timestamps |

### Keeping labels and cardinality under control

Commonly useful labels:

~~~text
environment, cluster, service, instance, node, connector,
area, memory_pool, collector, gc_action, outcome
~~~

Exact names depend on your exporter. Never create time series **per session ID, request ID, thread ID, or user ID**, because exploding cardinality cripples the observability stack itself. High-detail IDs belong in sampled, protected logs or traces.

### Scrape interval and retention

- Match scrape intervals to metric volatility and SLOs, e.g., 15–30 seconds for many gauges.
- GC pause p99 requires adequate **histogram/event streams**; a 30-second gauge scrape misses brief pauses.
- Thread count, heap used, and request rate should share consistent `instance` labels and timestamps.
- Track uptime/restarts to interpret cumulative counter resets.
- Monitor collector/exporter health so “missing metrics” is never misread as “zero”.
- Retain longer-term trends to spot slow leaks spanning days or multiple deployments.

## 16. Prometheus/Micrometer: sample queries and avoiding misreads

Micrometer provides binders such as `JvmMemoryMetrics`, `JvmGcMetrics`, `ClassLoaderMetrics`, and `JvmThreadMetrics`. Through the Prometheus registry, meter names follow conventions (e.g., `jvm_memory_used_bytes`). **Never assume every exporter uses identical names, tags, or metric types**; inspect `/actuator/prometheus` (when enabled and secured) or live exporter output in staging.

### Heap used per node (when exporter provides area label)

~~~promql
sum by (instance) (jvm_memory_used_bytes{area="heap"})
~~~

### Heap utilization against defined pool max

~~~promql
100 *
sum by (instance) (jvm_memory_used_bytes{area="heap"})
/
sum by (instance) (jvm_memory_max_bytes{area="heap"})
~~~

The second expression is valid only if every included pool has a valid `max`, numerator and denominator cover the exact same pool set, and series are not double-exported. For JVMs/GCs with undefined pool maxes, expose a dedicated metric from `MemoryMXBean.HeapMemoryUsage.max` rather than summing individual pool maxes. **Never silently drop pools with undefined `max` from the denominator while keeping their `used` bytes in the numerator.**

### Cumulative GC pause time rate

~~~promql
sum by (instance) (rate(jvm_gc_pause_seconds_sum[5m]))
~~~

When `jvm_gc_pause_seconds` is exported as a Prometheus timer/histogram with `_sum` and `_count`, this approximates pause seconds recorded per second. It **is not GC pause p99**. With histogram buckets, you can apply `histogram_quantile` carefully across matching labels, buckets, and sample counts; without buckets, reliable p99 cannot be fabricated from `_sum`/`_count`.

### Platform thread count

~~~promql
jvm_threads_live_threads
~~~

This exists only if `JvmThreadMetrics` or an equivalent exporter exposes it. With Java 21 virtual threads, pair with dedicated virtual-thread telemetry; never treat this as “total live virtual+platform threads”.

### Verifying dashboards

1. Take an MBean/`jcmd` snapshot on a test JVM.
2. Compare against exporter metrics for the same `instance`, noting snapshots are not strictly simultaneous.
3. Send brief request load and verify heap, GC, and Tomcat busy series react.
4. Restart the test JVM to verify counter resets are handled cleanly.
5. Test switching collectors in a lab if planned in production; inspect pool names and labels.
6. With multiple WARs in one JVM, remember JVM metrics represent **the entire process**, not individual WARs.

## 17. Minimum operational dashboard

A production JVM/Tomcat dashboard does not need hundreds of panels before delivering value. Organize four primary sections:

| Dashboard section | Minimum panels | Read alongside |
|---|---|---|
| Memory | heap used/committed/max, old/live baseline, nonheap/Metaspace | process RSS, cgroup limits, and OOM events |
| GC | event rate, time ratio, pause p95/p99/max, cause | request p95/p99 latency, CPU/throttling |
| Classes | Metaspace used/committed, loaded/unloaded classes | deploy/redeploy timeline, versions |
| Threads | platform live/peak, Tomcat busy/max, thread states if available | RPS, DB pool waits, connection counts |

Overlay **deployment annotations** on the same timeline. A jump in Metaspace, allocation rate, or thread count right after a rollout stands out immediately when charts mark deploys, restarts, and JVM flag changes.

### Do not blend nodes before isolating causes

Total heap across 20 JVMs can look fine while one node's live set climbs continuously. Provide:

- A service-wide overview for on-call.
- Drill-down by `instance/pod` and `connector`.
- Filters by release/JDK/GC collector.
- Peer comparison charts across identically sized nodes.
- Correlation with traffic, session count, and DB latency.

When aggregating, never sum duplicate scrapes of the same exporter or two agents monitoring the same JVM. For GC pause histograms, sum buckets along matching labels first before computing quantiles—never average individual per-node p99s.

## 18. Alerting on trends and SLOs, not arbitrary ceilings

A rule like “heap > 80% for 1 minute” fires false alarms right before normal GC, yet misses a leak where post-GC baseline climbs from 30% to 75% over days. Good rules consider **metric meaning, duration, load context, and service impact**.

| Condition | Suggested priority | What to verify |
|---|---|---|
| Post-GC/live heap rises steadily for hours | Early investigation | Cache warm-up vs. abnormal object retention? |
| Heap near max + low GC reclamation + errors rising | Urgent | Imminent OOME; inspect live set/GC logs |
| GC pause p99 breaches SLO or prolonged full GCs | High | Request latency, collector cause, CPU throttling |
| Metaspace climbs after each redeploy without dropping | Investigate | Classloader leak, dynamic proxies |
| Metaspace hits configured cap + OOME | Urgent | `MaxMetaspaceSize` and classloader roots |
| Live JVM threads rise without returning to baseline | Investigate | Executor leak, `ThreadLocal`, schedulers |
| Sustained high `currentThreadsBusy/maxThreads` + rising queue | High | DB pool waits, slow dependencies, blocking Servlets |
| Process RSS/cgroup near limit despite low heap | High | Native/direct memory/stacks/Metaspace |
| Restart/OOMKilled or missing JVM metrics | Urgent per SLO | Crashes, node/pod evictions, collector failure |

These priorities are **relative guidance**, not universal thresholds. Build:

- Warnings on shrinking headroom before errors occur.
- Critical pages on user impact and imminent outage risk.
- Alerts on **rates and slopes**, not solely static absolute numbers.
- Proper alert suppression/deploy annotations without hiding broken rollouts.
- Alert validation during load tests and postmortems.

### Example that should not page

A node sees heap used climb from 55% to 85% over 30 seconds, then young GC drops it back to 52%, p99 latency stays normal, and RSS is safe. If GC charts show this cycle repeating steadily, an instant “heap > 80%” page creates pure noise.

### Example requiring action

Post-GC heap climbs from 45% to 75% over three hours, old/live pool grows, session counts stay flat, and GC pause p99 plus request latency climb together. That signals object retention to investigate—not merely raising `-Xmx`.

## 19. Four common diagnostic scenarios

### Scenario A — Heap rises alongside HTTP sessions

Charts:

~~~text
activeSessions             ↑ ↑ ↑
heap used-after-GC         ↑ ↑ ↑
Metaspace                  stable
platform threads           stable
GC pause                   gradually rising
HTTP latency p99           gradually rising
~~~

Reasonable hypothesis: each session holds a substantial object graph or timeouts are too long. Questions to answer:

1. Did traffic or login rates change?
2. Is a public endpoint accidentally creating `HttpSession` via `getSession()` instead of `getSession(false)`?
3. Are attributes storing uploads, images, product lists, Hibernate entities, or per-user caches?
4. Do session timeouts and expiration rates fit the workload?
5. Are logged-out sessions still retained by external references?

**Verification:** pair Manager `activeSessions`, `sessionCounter`, and `expiredSessions` with old/live heap, run load tests covering login/logout/idle timeout, and if needed use MAT to inspect retained graphs under `StandardManager`. Do not blame the GC algorithm when application-retained data exceeds capacity.

### Scenario B — Metaspace climbs after every redeployment

Charts:

~~~text
deployment count        1       2       3       4
Metaspace used          150M    170M    208M    244M
Loaded classes          17k     19k     23k     27k
heap-after-GC           mostly stable
~~~

Hypothesis: old classloaders fail to unload or frameworks keep generating dynamic classes/proxies. Inspect `jcmd VM.classloader_stats`, heap dump paths to GC roots, `ThreadLocal`s, unclosed executors/listeners, JDBC drivers, and logging bridges after redeploys.

**Do not** jump to conclusions from a single post-deploy jump; legitimate JIT/dynamic proxy/cache warm-up occurs on startup. Look for repeated increments across cycles and old classloaders persisting after stabilization.

### Scenario C — Slow HTTP, busy threads, low CPU

Charts:

~~~text
Tomcat currentThreadsBusy       195 / 200
HTTP p99                        7.8s
DB connection pool active       30 / 30
DB pool pending                 180
JVM platform ThreadCount        270
Heap / GC                       normal
CPU                             30%
~~~

Requests are very likely waiting on the DB pool, queries, or a remote dependency. Capture multiple thread dumps and correlate with JDBC pool metrics/SQL latency/tracing.

Raising `maxThreads` will lengthen queues, push more requests onto the database, and trigger more timeouts. Fixes usually focus on wait paths and backpressure: query tuning, timeouts, pool sizing, concurrency limits, circuit breakers, or appropriate caching.

### Scenario D — Pod OOMKilled despite heap at only 55%

Hypothetical telemetry:

~~~text
Container memory limit          4 GiB
Heap max (-Xmx)                 3 GiB
Heap used                       1.65 GiB  (55% Xmx)
Process/cgroup memory           near 4 GiB
Platform threads               1,700
Metaspace committed             450 MiB
Direct buffers / native        unmeasured
Termination reason             OOMKilled
~~~

Never call this a “JVM heap memory leak” solely because the pod was killed. Measure:

- RSS and cgroup memory usage/breakdown, container limits, and kernel OOM events.
- Native thread counts/stacks, direct/mapped buffers, Metaspace, Code Cache.
- JVM Native Memory Tracking if **enabled at startup**.
- File/memory mappings and native library allocations (NMT does not cover every allocation).
- Correlation of cgroup memory spikes with connection counts, request rates, redeploys, and uploads.

If native memory dominates, lowering `-Xmx` only creates headroom rather than fixing the root cause. You may need to fix direct-buffer leaks, thread explosions, or container sizing policy.

## 20. JVM memory sizing and headroom in containers

An approximate budgeting model:

\[
\text{Process memory budget}
\approx
\text{Heap committed} + \text{Metaspace}
+ \text{Code cache} + \text{Thread stacks}
+ \text{Direct/native allocations} + \text{Other overhead}
\]

This is a **conceptual formula**. Some native/committed/virtual metrics overlap or are not fully resident; never mechanically add metrics from disparate sources and call the sum exact RSS. The goal is remembering non-heap regions when sizing container memory limits.

### Hypothetical sizing example

Suppose Tomcat runs in a 6 GiB cgroup memory limit; a proposed budget:

| Component | Provisional budget |
|---|---:|
| Java heap max | 4 GiB |
| Metaspace + class metadata | 350 MiB |
| Code cache and JVM internals | 300 MiB |
| Native stacks, direct buffers, TLS/network | 700 MiB |
| Reserve/headroom/measurement variance | ~650 MiB |

These numbers illustrate how to structure a **budget**, not a “universal 6 GiB Tomcat formula”. Heap committed can stay below max, while native/RSS varies with GC, JDK, thread count, NIO buffers, workloads, and container accounting. Measure on production-like staging and use observed high-water marks.

### Three factors that shift after deployment

1. **WAR versions and libraries**: more classes, larger caches, or different JSON serialization shift Metaspace/heap.
2. **Tomcat/Connector settings**: `maxThreads`, `maxConnections`, Executor, HTTP/2/TLS, session manager, and queues affect memory.
3. **JDK/GC algorithm**: allocation behavior, GC structures, class unloading, native memory, pool names, and metric semantics can change.

Therefore, tuning `-Xmx`, `MaxMetaspaceSize`, or `maxThreads` must pair with load tests and container limits. Never apply a fixed rule like `Xmx = 80%` of memory limit across every service; heap-heavy vs. connection-heavy services have very different native footprints.

## 21. Runbook when JVM/Tomcat performance degrades

### 21.1 Triage in the first minutes

1. **Establish scope:** one pod, one Tomcat instance, one Context, the whole cluster, or one dependency?
2. **Check user symptoms:** HTTP latency, error rate, timeouts, throughput, SLO, and health.
3. **Capture lightweight metrics:** heap used/committed/max, Metaspace, GC pauses, threads, connector busy, RSS/cgroup, CPU, restart counts.
4. **Compare recent changes:** WAR deploys, JVM flags, traffic shifts, DB latency, session TTL, load balancer routing.
5. **Confirm exact PID/instance** before collecting logs/diagnostics; avoid hitting the wrong JVM.
6. **Preserve evidence:** export charts, relevant GC logs, access logs, JVM flags, and sample timelines.
7. **Protect the service:** rate-limit, drain nodes, shed load, or roll back when appropriate; never blindly increase threads or heap.

### 21.2 Heap/GC branch

If heap nears max with frequent GC:

- Inspect GC logs: pause duration, causes, before/after heap, allocation stalls.
- Distinguish rising live set from normal sawtooth heap.
- Correlate active sessions, caches, HTTP payload sizes, and broker consumers.
- If feasible, take a supervised heap histogram/dump and analyze retained graphs.
- Check for leaks in `ThreadLocal`, sessions, static caches, classloaders, or uncleaned user data.
- Apply controlled fixes: cut allocation/retention sources, bound caches, tune session timeouts, batch work, or resize heap based on load tests.

**Never use `System.gc()`, `jcmd GC.run`, or repeated forced full GCs as a production workaround.** Explicit GC can trigger severe pauses and mask symptoms; use only when approved with full awareness of collector/flag behavior.

### 21.3 Metaspace branch

If `Metaspace used` climbs continuously:

- Inspect `ClassLoadingMXBean` and the deployment timeline.
- Run `VM.classloader_stats`/`VM.metaspace` to inspect classloaders and metadata regions.
- Audit thread/executor/listener/driver/resource cleanup after WAR redeploys.
- On `OutOfMemoryError: Metaspace`, evaluate `MaxMetaspaceSize` and genuine class footprint.
- If compromise is suspected, preserve heap/JFR dumps as evidence and verify artifact hashes before cleanup.

For fast recovery, clean rolling restarts temporarily clear old classloaders, yet you must schedule root-cause fixes and multi-cycle redeploy tests.

### 21.4 Threads/executor branch

If JVM `ThreadCount` climbs or Tomcat `currentThreadsBusy` hits limits:

- Capture multiple thread dumps to spot stuck stacks, locks, DB waits, or network timeouts.
- Separate platform vs. virtual threads and shared Executors vs. Connector local pools.
- Check connection pool size, pending queues, HTTP arrival rates, and executor rejections.
- Look for webapp-created schedulers/executors that never shut down.
- Never kill threads with unsafe APIs; fix lifecycles and cooperative cancellation.
- If deadlocks are confirmed, trace lock ordering/owners and fix the code; rolling restarts are only temporary mitigation.

### 21.5 Native/container OOM branch

If the container is `OOMKilled` while heap is low:

- Check cgroup memory events and process RSS, not just JMX heap.
- Inspect native thread counts, `-Xss`/stack usage, direct buffers, Metaspace, Code Cache, and native library allocations.
- Check JFR/GC logs and Native Memory Tracking if enabled.
- Consider lowering concurrency/buffer allocations or raising container headroom backed by evidence.
- Never just raise `-Xmx`, which can trigger native OOM even sooner.

## 22. Native Memory Tracking and its limits

HotSpot provides **Native Memory Tracking (NMT)** to inspect native allocation categories tracked by the JVM. NMT generally must be enabled at JVM startup:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Then authorized admins can run:

~~~bash
# Run only if NMT is enabled and attach is permitted.
jcmd 12345 VM.native_memory summary
~~~

NMT breaks down categories such as Java Heap, Class, Thread, Code, GC, Compiler, and Internal depending on implementation. However:

- NMT incurs overhead; choose `summary`/`detail` per production policy.
- NMT does not profile **all native allocations made by third-party libraries or external code outside the JVM**.
- Reserved, committed, and resident bytes are not identical.
- Categories and names vary across JDKs.
- You cannot retroactively enable NMT on a live JVM via `jcmd` if startup lacked instrumentation.

When NMT is insufficient, pair with OS/container tools, JFR, approved native allocator profiling, and JVM flags. Never declare a “native memory leak” solely from RSS minus NMT without accounting for page cache, memory mappings, allocator arenas, and timing.

## 23. Securing metrics endpoints and diagnostic tools

Monitoring must not become a new attack surface. JMX can expose **administrative operations**, not just read-only metrics; Tomcat Manager/JMX Proxy also exposes sensitive webapp controls.

- Never enable unauthenticated remote JMX or bind it publicly to the Internet.
- Use local JMX where suitable; if remote, enforce TLS, authentication, network ACLs, and least privilege.
- Separate read-only monitoring accounts from MBean admin accounts.
- Never expose `/actuator/prometheus` or exporter endpoints to the Internet without policy/network protection.
- Control metric labels: never place usernames, session IDs, bearer tokens, raw URL queries, or personal data in labels.
- Restrict read permissions on `.hprof`, `.jfr`, GC logs, thread dumps, and diagnostic artifacts.
- Monitor missed scrapes or exporter/collector restarts—never treat missing series as `0`.
- Rate-limit heavy diagnostics and audit authorized JMX/`jcmd` actions.

### Separating monitoring from control

`MemoryMXBean.gc()` is an operation that can force explicit GC. A JMX account allowed to invoke operations is no longer “metrics read-only”. When monitoring over remote JMX, lock down authorization and never deploy an exporter granted unnecessary management operations.

If enabling Manager solely to read server status, grant only `manager-status` per policy with network restrictions. Never grant `manager-script`, `manager-jmx`, or deploy privileges to a scraping account.

## 24. Lab exercises: verifying heap, GC, Metaspace, and thread metrics

Practice on **staging/lab**; never run load generation or heavy diagnostics in production without approval.

### Setup

- A test Tomcat 11 running HotSpot/OpenJDK 17+.
- A WAR with a simple endpoint and safe allocation/concurrency simulation.
- Local JMX/JConsole or JMC access without exposing public remote JMX.
- JDK tools (`jcmd`, `jstat`), logging paths, and a dashboard/metrics exporter if available.
- A baseline record of JDK version, GC flags, `-Xmx`, `MaxMetaspaceSize`, and Connector/Executor settings.

### Lab A — Heap and GC

1. Record `HeapMemoryUsage` used/committed/max and all memory pool names.
2. Record GC count/time and, if available, GC pause histograms.
3. Apply low RPS and step up gradually within safe bounds.
4. Compare heap used, GC frequency, allocation rate, and request latency.
5. Stop load and observe post-GC heap and recovery time back to baseline.
6. Never force `System.gc()` to make charts look clean; observe natural collector behavior.

Expectation: heap is rarely a flat line; a sawtooth pattern is normal. A single spike never proves a leak.

### Lab B — Metaspace and redeploys

1. Record `Metaspace used/committed` and `LoadedClassCount`.
2. Deploy a controlled WAR, allow warm-up, and re-measure.
3. Redeploy in spaced cycles and run `VM.classloader_stats`.
4. Track surviving classloaders and changes across cycles.
5. If numbers climb without returning, inspect executors, listeners, `ThreadLocal`, and references rather than rushing to delete files or raise caps.

Expectation: initial shifts are normal; once app/traffic stabilize, old classloaders should not accumulate indefinitely.

### Lab C — Threads and Connector

1. Record platform `ThreadCount`/`PeakThreadCount` alongside Tomcat `currentThreadsBusy`.
2. Apply moderate concurrency within staging capacity.
3. Observe thread counts while idle, under load, and after stopping load.
4. Simulate a slow dependency with bounded latency to watch `currentThreadsBusy` climb.
5. Capture thread dumps and identify threads waiting on I/O/locks.
6. If testing a JDK 21 virtual executor, verify `ThreadMXBean` excludes virtual threads and use JFR/JDK virtual-thread diagnostics.

Expectation: live thread count does not necessarily equal open connection count, especially with NIO/keep-alive/Servlet async.

### Lab D — Dashboards and alerts

1. Verify exporter metrics align closely with JMX snapshots.
2. Write Prometheus queries for heap, GC pauses, Metaspace, and platform threads from live series.
3. Plot request rate, p99 latency, and deploy annotations on the same timeline.
4. Restart the staging JVM and verify counters do not produce negative deltas.
5. Simulate both a brief heap spike and sustained post-GC growth to test false positives.
6. Document measurement source, units, labels, SLOs, and the runbook linked to each alert.

## 25. JVM monitoring checklist for production Tomcat

- [ ] Identified exact JDK/JVM, collector, `-Xms`/`-Xmx`, `MaxMetaspaceSize`, and real launcher.
- [ ] Monitored heap `used`, `committed`, `max` in bytes; never divide when `max=-1`.
- [ ] Memory pool breakdown matches the active GC; do not hardcode G1 names across collectors.
- [ ] Tracked post-GC old/live heap baseline or clearly noted approximation.
- [ ] Tracked GC count/time, pause p95/p99/max, and GC causes when available.
- [ ] Never misinterpret `collectionTime` as exact total STW pause or CPU time.
- [ ] Configured GC logging or JFR with retention and bounded overhead.
- [ ] Tracked Metaspace used/committed, class loading/unloading, and redeploy timelines.
- [ ] Have a procedure to verify classloader leaks post-redeploy rather than only raising `MaxMetaspaceSize`.
- [ ] Monitored platform threads live/peak/started/daemon and states/locks during incidents.
- [ ] When using Java 21 virtual threads, deployed dedicated observability rather than relying on `ThreadMXBean`.
- [ ] Compared JVM `ThreadCount` against Tomcat `currentThreadsBusy`/`maxThreads` and request queues.
- [ ] Collected DB pool, external latency, and request p95/p99 metrics to pinpoint real bottlenecks.
- [ ] Tracked process RSS, cgroup memory limits, and `OOMKilled` alongside JMX heap.
- [ ] Baselined native memory/threads/direct buffers and NMT where appropriate.
- [ ] Selected metric exporters and labels intentionally, avoiding double-counting across sources.
- [ ] Prometheus counters handle JVM restarts/resets and missing series.
- [ ] Dashboards drill down by instance/pod, connector, JDK, GC, and release.
- [ ] Alerts tie to SLOs, sustained windows, and trends—not instant heap thresholds alone.
- [ ] JMX/exporter endpoints, `.hprof`/`.jfr`/logs are protected from unauthorized access.
- [ ] Runbooks exist for heap pressure, GC pauses, Metaspace leaks, thread saturation, and native OOM.
- [ ] Tested startup/restarts, load spikes, redeploys, exporter failures, and incident drills in staging.

## Conclusion

Monitoring Tomcat's JVM requires viewing **four interconnected groups**: heap reflects retained Java data, GC shows reclamation cost and pauses, Metaspace tracks class metadata/classloader lifecycles, and thread metrics describe part of concurrency and blocking. Values like `heap used`, `collectionTime`, `ThreadCount`, or `Metaspace committed` carry precise meaning, yet **cannot declare a server healthy or sick on their own** without time context, collector behavior, workload, and request latency.

A trustworthy observability system pairs JVM MXBeans, Tomcat Connector/Executor metrics, JFR/GC logs, OS/container memory, application request metrics, and deployment timelines. Operators must understand the difference between heap and RSS, cumulative GC time and p99 pauses, platform threads and virtual threads, and total JVM threads and busy Tomcat workers. Finally, use dashboards to spot **trends**, alerts to guard SLOs, and controlled diagnostics to prove **root causes** before tuning `-Xmx`, GC collectors, or `maxThreads`.

## References

- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Manager App: Server Status](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — The Executor (thread pool)](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Java SE 17 — MemoryMXBean API](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Java SE 17 — MemoryUsage API](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryUsage.html)
- [Java SE 17 — GarbageCollectorMXBean API](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
- [Java SE 21 — ThreadMXBean API and virtual-thread limitations](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE 17 — jcmd Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html)
- [Java SE 17 — jstat Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jstat.html)
- [Java SE 17 — java Command and Unified JVM Logging](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Micrometer — JVM Metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
