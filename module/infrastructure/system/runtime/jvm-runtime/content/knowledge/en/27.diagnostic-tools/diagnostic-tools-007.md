# JMX, JConsole, and Monitoring from External Tools

The JVM exposes a wide range of metrics and administrative operations through Java Management Extensions (JMX). Tools such as JConsole can connect to a JVM to inspect heap, garbage collection, threads, class loading, and MBeans registered by the application. External monitoring systems can collect that same data, turn it into metrics, store time series, and trigger alerts.

JMX is useful when answering "What state is the JVM in?" while an application is running. However, JMX is only a management/observation interface. It does not define appropriate dashboards by itself, does not guarantee identical semantics for every metric across JDKs, and does not replace tracing, logs, JFR, or OS metrics. Any JMX result must be interpreted according to its source, unit, sampling time, and MBean scope.

This lesson belongs to the **Diagnostic Tools** chapter of module **RUNTIME_JVM_RUNTIME**. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also practices reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain failures and tune the runtime.

After this lesson, you will be able to:

- Explain JMX architecture, MBean servers, MBeans, and MXBeans.
- Identify key platform MXBeans for JVM diagnostics.
- Connect to local processes using JConsole and read the main tabs.
- Configure and test remote JMX over RMI.
- Secure JMX endpoints using authentication, TLS, and network controls.
- Use JMX Exporter, Jolokia, or external collectors to feed metrics into monitoring.
- Select appropriate metrics for heap, memory pools, GC, threads, class loading, and direct buffers.
- Design polling intervals, labels, and alerts to avoid unnecessary overhead/cardinality.
- Investigate connection errors, abnormal metrics, and discrepancies between heap and RSS.
- Combine JMX with JFR, GC logs, thread dumps, heap dumps, and OS metrics.

## 1. What Is JMX?

Java Management Extensions is a set of APIs and management mechanisms for observing, configuring, or invoking operations on running resources. Resources are represented through management beans, commonly called MBeans.

A JVM can expose MBeans for:

- Runtime information.
- Memory and memory pools.
- Garbage collectors.
- Thread management.
- Class loading.
- JIT compilation.
- Operating system/process information.
- Buffer pools.
- Components registered by the application or libraries.

JMX has two primary usage categories:

1. **Monitoring:** reading attributes such as heap used, thread count, and GC collection time.
2. **Management:** invoking operations or modifying attributes if the MBean permits.

Not every MBean is read-only. Some operations can alter process behavior, trigger dumps, change configurations, or induce load. JMX access must therefore be controlled like administrative privilege.

### JMX Is Not a Metrics Backend

JMX defines how to access management data inside a process. It does not handle historical storage, time-series querying, dashboards, alert routing, or retention. External tools typically read JMX and forward data into an observability backend.

## 2. JMX Architecture

A simplified model:

~~~text
Java application / JVM
        |
        v
  MBean objects
        |
        v
  MBeanServer
        |
        +---- Local connector / Attach
        |
        +---- Remote JMX connector (RMI)
        |
        +---- In-process client
                    |
                    v
             JConsole / JMX client
                    |
                    v
          Monitoring / operator tools
~~~

### MBean

An MBean is a managed object registered with an MBeanServer. It exposes attributes, operations, and may emit notifications.

### MBeanServer

An MBeanServer is the registry and access point for MBeans. A JVM can have a platform MBeanServer and additional MBeanServers created by the application.

### JMX Connector

A connector provides the protocol for clients to access the MBeanServer. Remote JMX typically uses an RMI connector. Local tools can attach to a process via the JDK's mechanism without opening a remote port.

### Client

JConsole and JMX clients send requests to read attributes or invoke operations. Monitoring exporters are also clients or run in-process to expose data via another endpoint.

## 3. MBeans and MXBeans

MBeans can be built using specific conventions or interfaces. An MXBean is a type of MBean designed to map Java data types to open types that are easy to transmit over JMX and less dependent on application-specific classes.

### Attributes

Attributes are readable or writable values depending on design. Examples:

- HeapMemoryUsage.
- ThreadCount.
- LoadedClassCount.
- CollectionCount.
- CollectionTime.

### Operations

Operations are invocable actions. For instance, some MBeans expose a dump or GC operation. Do not invoke an operation simply because it appears in the UI; understand its impact and permissions first.

### Notifications

MBeans can emit notifications when events occur. Clients can subscribe to notifications instead of polling continuously. For example, a memory threshold notification can report when a pool exceeds a configured threshold, if supported by the implementation.

### ObjectName

Each MBean is identified by an ObjectName, typically consisting of a domain and key properties. Examples:

~~~text
java.lang:type=Memory
java.lang:type=GarbageCollector,name=G1 Young Generation
java.lang:type=Threading
java.nio:type=BufferPool,name=direct
~~~

Exact names and properties can vary by JDK, collector, and implementation. Use an MBean browser to discover them on the live runtime.

## 4. Key Platform MXBeans

The JVM provides platform MXBeans to read standard facets of the runtime.

| MXBean | Primary Information | Used to Investigate |
|---|---|---|
| MemoryMXBean | Heap/non-heap usage | Heap pressure and memory thresholds |
| MemoryPoolMXBean | Usage per pool | Eden/survivor/old/metaspace/code cache depending on collector/JDK |
| GarbageCollectorMXBean | Collection count/time | GC frequency and cumulative time |
| ThreadMXBean | Thread count, peak, CPU/time, and deadlock detection depending on support | Thread growth, contention, deadlocks |
| ClassLoadingMXBean | Loaded/unloaded/total loaded classes | Class loading and classloader behavior |
| RuntimeMXBean | Uptime, input arguments, system properties/runtime identity | Confirming process and configuration |
| CompilationMXBean | Compilation time if provided by compiler | JIT compilation activity |
| OperatingSystemMXBean | OS/process CPU and system info depending on JDK | CPU utilization and container/process context |
| BufferPoolMXBean | Direct/mapped buffer count, memory used, capacity | Off-heap buffer growth |

### Do Not Assume Every Field Always Has a Value

Some metrics may return undefined, unsupported, or vendor/JDK-dependent values. For example, thread CPU timing may need to be enabled first; process CPU load may be an extended API; collector pool names may change between versions.

## 5. MemoryMXBean and MemoryPoolMXBean

`MemoryMXBean` provides high-level heap and non-heap memory usage.

`MemoryUsage` typically has these fields:

- init: initial amount if defined.
- used: currently used amount per pool definition.
- committed: amount committed by the JVM for use.
- max: maximum limit if defined; may be undefined.

### Heap and Non-Heap

Heap holds objects. Non-heap includes areas such as class metadata and code cache as exposed by the JVM. Do not treat non-heap as the process's entire native memory.

### Memory Pools

`MemoryPoolMXBean` allows inspecting individual pools. Pool names and counts depend on the collector. G1 has separate pools for Eden, Survivor, and Old Gen; other collectors represent regions differently.

### Thresholds

Some pools support a usage threshold or collection usage threshold. You can set a threshold and subscribe to notifications if the pool supports it. Thresholds do not replace alerting based on trends, GC behavior, and headroom.

### Usage Reading Example

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public class MemorySnapshot {
    public static void main(String[] args) {
        MemoryUsage heap =
            ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.println("used=" + heap.getUsed());
        System.out.println("committed=" + heap.getCommitted());
        System.out.println("max=" + heap.getMax());
    }
}
~~~

This is a point-in-time snapshot. Do not use a single reading to conclude a leak; collect time series and correlate with GC.

## 6. GarbageCollectorMXBean and Interpreting GC Metrics

`GarbageCollectorMXBean` typically provides cumulative collection count and collection time since the collector was created.

### Collection Count

The number of collections recorded by the bean. Some collectors have multiple beans or phases; do not sum values without understanding their semantics.

### Collection Time

Usually the cumulative time reported by the collector in milliseconds. This is not necessarily total stop-the-world pause time or CPU time. Concurrent collectors may perform work concurrently; exact definitions depend on the implementation.

### Calculating Deltas and Rates

If taking two snapshots separated by an interval:

- GC count rate = delta count / elapsed time.
- GC time rate = delta collection time / elapsed time.

If computing a time ratio, understand the collector's units and semantics. Do not label the collection time ratio as "pause percentage" if the metric does not represent pauses.

### Combining with GC Logs

JMX provides quick dashboards; GC logs provide detailed events, causes, before/after occupancy, pauses, and phases. When investigating p99 spikes, correlate request timestamps with GC/safepoint evidence.

## 7. ThreadMXBean and Thread Monitoring

`ThreadMXBean` provides current thread count, peak thread count, total started thread count, and capabilities to retrieve thread CPU time or detect deadlocks.

### Useful Metrics

- ThreadCount.
- PeakThreadCount.
- TotalStartedThreadCount.
- DaemonThreadCount.
- CurrentThreadCpuTime if supported and enabled.
- Thread contention monitoring if supported.
- Deadlocked thread IDs.

### Continuously Growing Thread Count

Can result from thread leaks, executors creating unbounded threads, requests spawning new threads, or dependency clients creating workers. Compare `ThreadMXBean` with thread dumps and OS thread counts.

### Stable Thread Count Does Not Mean Healthy Threads

A pool with a stable thread count can still suffer blocks, deadlocks, or growing queues. Multiple point-in-time thread dumps, executor metrics, and JFR thread/lock events are needed.

### Thread CPU Time

Thread CPU time is not wall-clock time. A thread waiting on a database has high wall time yet low CPU time. When measuring, verify runtime support and permission to enable thread CPU timing.

## 8. ClassLoadingMXBean and CompilationMXBean

`ClassLoadingMXBean` provides currently loaded class count, total loaded classes, and unloaded class count.

### Continuously Growing Class Loading

Can be normal when an application lazy-loads or generates proxies/generated classes. If loaded class count climbs without stopping after workload stabilizes, inspect classloader lifecycles, dynamic generation, and redeploy behavior.

### Class Unload

Classes can only unload when the classloader defining them becomes eligible for reclamation. A reachable classloader can retain all its class metadata. JMX trends help detect this, though heap dump/classloader analysis may be required to find the root cause.

### CompilationMXBean

Can provide total compilation time if supported by the compiler. This is a cumulative metric and not complete data on the JIT queue or individual methods. Use JFR/compiler logging when deep analysis is needed.

## 9. BufferPoolMXBean and Direct Memory

`BufferPoolMXBean` provides information about buffer pools such as `direct` and `mapped` if exposed by the runtime.

Common fields:

- Count: number of buffers.
- MemoryUsed: memory used by the pool per implementation.
- TotalCapacity: total buffer capacity.

### Why Monitor This?

A `DirectByteBuffer` has a wrapper object on the heap while its backing memory lives off-heap. Heap used can remain steady while direct memory grows. `BufferPoolMXBean` is an important source for cross-checking.

### Interpretation Limits

`MemoryUsed` and `TotalCapacity` do not necessarily equal RSS or total native memory. Some native allocations do not belong to buffer pools. Combine with NMT, OS mappings, and cgroup memory when needed.

### Example

If count grows steadily alongside `memoryUsed` and request rate, buffers may be allocated more frequently or not properly recycled/released according to lifecycle. Inspect code ownership, pooling, cleanup, and backpressure.

## 10. What Is JConsole?

JConsole is a GUI tool shipped with the JDK for connecting to a JVM and displaying management data over JMX.

JConsole can typically:

- Connect to local Java processes.
- Connect to remote JMX endpoints.
- Display overviews of heap, threads, classes, and CPU.
- View memory/threads/classes charts.
- Browse MBean attributes, operations, and notifications.
- Perform certain administrative actions if allowed by the MBean.

JConsole is suited for interactive checks, quick debugging, and MBean exploration. For long-term monitoring or multiple instances, a centralized metrics collection system is needed.

## 11. Connecting to Local Processes with JConsole

Launch JConsole from the JDK:

~~~bash
jconsole
~~~

Or pass a PID:

~~~bash
jconsole <pid>
~~~

JConsole can list local Java processes to which the current user has attach permissions. Select the process to connect.

### Common Requirements

- JConsole and the process run on the same host.
- The user has access permissions for that process.
- The attach mechanism is not disabled.
- Compatible JDK/runtime and tooling can attach.
- Container namespace/permissions allow seeing the process.

### When the Process Runs in a Container

The PID inside a container can differ from the host PID. JConsole running outside the container might not see the process if namespaces or attach restrictions block access. You can run JConsole inside the same environment or use securely configured remote JMX.

### Attach Not Working

Some deployments disable the attach mechanism via JVM options or run with restricted permissions/namespaces. Do not arbitrarily enable attach in production if security policy forbids it.

## 12. Main Tabs in JConsole

### Overview

Displays heap, threads, classes, and CPU summaries over time. Used to spot initial abnormal trends.

### Memory

Displays heap/non-heap and memory pools. Allows requesting GC or related actions if supported by the runtime. Do not click the GC button repeatedly to "clean up" production; forced GC can disrupt the service and does not prove a leak is fixed.

### Threads

Displays thread count and thread list. Allows viewing stack traces and detecting deadlocks depending on the runtime. For complex incidents, save multiple thread dumps to compare states over time.

### Classes

Displays loaded/unloaded class counts. Monitor class count after deploys, warm-up, and during soak tests.

### VM Summary

Displays runtime identity, uptime, JVM arguments, class path, library path, and environment info depending on the JDK.

### MBeans

Allows browsing MBean domains, attributes, operations, and notifications. This is useful for discovering metrics not shown in Overview.

## 13. Reading MBeans in JConsole

Open the MBeans tab and select a domain, then select an MBean/ObjectName.

Example:

~~~text
java.lang
  Memory
  MemoryPool
  GarbageCollector
  Threading
  ClassLoading
  Runtime
  OperatingSystem

java.nio
  BufferPool
~~~

### Attributes

Read attributes to inspect current values. Some attributes are composite data—for example, `MemoryUsage` has `used`, `committed`, `max`, and `init`.

### Operations

Operations can execute actions. Before invoking, read the description and understand the impact. For instance, a GC operation can request a collection; diagnostic operations can create large artifacts.

### Notifications

Some MBeans can emit notifications. JConsole can display notifications if the client subscribes and the MBean supports them.

### Do Not Tweak Attributes Just to Experiment

Some writable attributes can change thresholds or runtime configuration. Record original values and a rollback plan if modifications are permitted.

## 14. Remote JMX and RMI

Remote JMX allows a client on another machine to access the MBeanServer. HotSpot typically uses the JMX Remote connector over RMI.

An RMI connection can involve both a registry port and an RMI server port. If only one port is opened while the RMI stub advertises a different port, the client may connect to the registry successfully yet fail on subsequent calls.

### Components to Know

- JMX connector port.
- RMI server port.
- Hostname/IP advertised by the server to clients.
- Authentication.
- TLS/SSL.
- Firewall/network policies.
- JMX access/password files if using file-based authentication.

### Remote JMX Should Not Be Exposed Publicly

JMX can allow reading sensitive information or invoking operations affecting the process. Expose it only on trusted management networks, restrict source access, and enable authentication/TLS per policy.

## 15. Remote JMX Configuration Example

Example JVM arguments on Linux:

~~~bash
-Dcom.sun.management.jmxremote
-Dcom.sun.management.jmxremote.port=9010
-Dcom.sun.management.jmxremote.rmi.port=9011
-Djava.rmi.server.hostname=10.20.30.40
-Dcom.sun.management.jmxremote.authenticate=true
-Dcom.sun.management.jmxremote.ssl=true
-Dcom.sun.management.jmxremote.password.file=/etc/java/jmxremote.password
-Dcom.sun.management.jmxremote.access.file=/etc/java/jmxremote.access
~~~

This is an illustrative example. Check options, file formats, permissions, and behavior for the exact JDK/vendor/version in use.

### Connecting with JConsole

From an admin machine, you can select remote process in the JConsole UI or run:

~~~bash
jconsole 10.20.30.40:9010
~~~

Another JMX client may use a service URL such as:

~~~text
service:jmx:rmi:///jndi/rmi://10.20.30.40:9010/jmxrmi
~~~

Port 9010 in the example is the registry/connector endpoint; the RMI stub must then advertise server port 9011 and a hostname reachable by the client. When authentication is enabled, the client needs credentials matching the access policy.

### Access and Password File Example

With file-based authentication, the access file can assign roles as follows:

~~~text
monitorRole readonly
operatorRole readwrite
~~~

The password file contains corresponding usernames and passwords, structural example:

~~~text
monitorRole <strong-secret>
operatorRole <another-secret>
~~~

This is an illustrative format only; use securely managed secrets and set file permissions as required by the JDK. Do not use these example strings as real credentials.

### Ports and Firewalls

Open all required ports between the monitoring host and the JVM host. In the example above, the registry and RMI server use two separate ports. Firewalls must allow management clients to reach both host/port pairs.

### `java.rmi.server.hostname`

This value affects the host address advertised inside the RMI stub. If set to an incorrect hostname, the registry may be reachable while the client fails to connect to the RMI server. The address must be reachable from the client side.

### Do Not Use Unauthenticated Configurations

Do not disable authentication/TLS just to make connecting "easier" in production. If testing in an isolated environment, restrict network interfaces/firewalls and never leave endpoints accessible from untrusted networks.

## 16. Authentication, Access Files, and TLS

Remote JMX must be protected like a control plane.

### Authentication

Remote JMX can use password files/access files. Password files contain credentials and therefore require strict permissions as demanded by the JDK. Do not commit passwords or certificate private keys to source control.

### Access Control

Access files distinguish read-only and read-write permissions by user. Monitoring accounts should have read-only access unless administrative operations are required.

### TLS

TLS protects data and authenticates peers per configuration. Manage truststores/keystores, certificate lifecycles, hostname verification, and rotation.

### Network Controls

- Bind or advertise only the necessary management address.
- Restrict firewall/security groups by source IP.
- Do not publish JMX ports to the Internet.
- Use VPN, bastion, or private management networks where appropriate.
- Monitor connection attempts and permission changes.
- Separate monitoring identities from admin identities.

### Credential Hygiene

Use a secret manager or secure deployment mechanism. Do not pass passwords on the command line where process listings/logs can expose them. Protect files and endpoint access permissions.

## 17. Sending JMX Metrics to Monitoring Systems

JConsole suits direct interaction with a single JVM. When monitoring many instances, keeping history, and alerting, you need a metric collection pipeline.

Common models:

1. Monitoring server connects via remote JMX to each JVM.
2. Agent runs in-process, reads MBeans, and exposes an HTTP metrics endpoint.
3. Jolokia provides an HTTP/JSON bridge for external clients to query JMX.
4. Observability platform collectors or agents read JMX and translate into unified metrics.

Choose a model based on network policy, operability, overhead, security, and your existing monitoring stack.

### Remote Polling

The monitoring server uses a JMX client to connect to the remote connector. This requires opening network paths to JMX/RMI ports and managing credentials/certificates. Many JVMs mean many connections and endpoint configs to maintain.

### In-Process Exporter

An exporter runs inside the JVM, reads internal MBeans, and opens an HTTP endpoint for Prometheus or collectors to scrape. This model typically avoids opening remote JMX for monitoring, though the metrics endpoint still requires protection via network policies and proper configuration.

### HTTP Bridge

Jolokia provides an HTTP/JSON interface to JMX. It is convenient when tools do not support direct JMX clients, yet it introduces a new management endpoint and requires authentication, TLS, access policies, and network restrictions.

## 18. JMX Exporter and Prometheus

Prometheus JMX Exporter can run as a Java agent or standalone collector. Agent mode reads MBeans in the same process and serves an HTTP metrics endpoint.

Example JVM argument:

~~~bash
-javaagent:/opt/agents/jmx_prometheus_javaagent.jar=9404:/etc/jmx-exporter.yml
~~~

In the example, the exporter opens an HTTP endpoint on port 9404 and uses a configuration file to map MBeans to metrics. Pin the exporter version and check config syntax against documentation for the exact deployed version.

### Minimal Rule Configuration Example

~~~yaml
lowercaseOutputName: true
lowercaseOutputLabelNames: true
rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>(used|committed|max)'
    name: jvm_memory_heap_$1_bytes
    type: GAUGE
~~~

This is an illustrative example of attribute mapping. Actual MBean ObjectNames and rule matching must be checked against the target JVM; do not copy rules without verifying metric output.

### Checking the Endpoint

~~~bash
curl http://127.0.0.1:9404/metrics
~~~

In production, the endpoint should not be publicly exposed. Restrict binding/interfaces or network access per exporter and platform capabilities, use private networks/firewalls, a reverse proxy with TLS/auth if needed, and avoid exposing the endpoint to the Internet.

### Scrape Interval

Choose an interval matching observation needs and cost. Polling too frequently increases overhead, generates excessive samples, and loads MBeans or the exporter. Polling too infrequently can miss short spikes. Evaluate through testing and alert requirements.

## 19. Jolokia and External JMX Clients

Jolokia provides HTTP/JSON access to JMX. Clients can query MBean attributes or invoke operations via configured endpoints.

### When Appropriate

- Monitoring systems that only support HTTP.
- Need a bridge between JMX and API-based collectors.
- Need to query MBeans from automation tools.
- Want to standardize JMX access over an HTTP gateway.

### What Must Be Protected

Jolokia is still a JMX interface. If policy permits invoking operations or writing attributes, the endpoint can directly affect the JVM. Restrict allowed operations, MBean patterns, users, network, and TLS strictly as needed.

### Quick Comparison

| Access Method | Advantages | Considerations |
|---|---|---|
| Local JConsole | Easy to inspect, no remote port needed | Depends on host/attach permissions |
| Remote JMX | Full remote MBean access | RMI, firewall, authentication, and TLS |
| JMX Exporter agent | Exports Prometheus metrics in-process | Adds agent/HTTP endpoint and config rules |
| JMX Exporter standalone | Collects remote JMX out-of-process | Requires secure remote JMX |
| Jolokia | Easy HTTP/JSON integration | Adds management endpoint and access policy |
| Custom JMX client | Full control over queries and workflow | Must self-operate, secure, and handle errors |

## 20. Designing a JVM Dashboard

A good dashboard connects JVM metrics with application and container metrics.

### Memory

- Heap used/committed/max.
- Memory pool usage.
- Metaspace and code cache if available.
- Direct/mapped buffer count, capacity, and memory used.
- Process RSS/PSS.
- Cgroup memory current/limit.

### Garbage Collection

- Collection count and time delta/rate.
- Pause duration from GC logs or JFR.
- Heap occupancy before/after collection.
- Allocation rate if a measurement source exists.
- Correlated GC CPU or process CPU.

### Threads

- Live/peak/daemon thread count.
- Executor active threads and queue depth.
- Rejected task count.
- Deadlock detection signal if collected.
- Thread CPU or lock wait when needed.

### Class Loading and Runtime

- Loaded/unloaded class count.
- Compilation time delta if supported.
- JVM uptime and restart count.
- JDK version, process identity, and deployment revision.

### Application and Dependencies

- Request rate and success/error rate.
- p50/p95/p99 latency.
- Queue wait and backlog.
- Connection pool active/idle/wait.
- Database query latency and broker lag.

A dashboard with only a heap chart misses many causes of high RSS, thread growth, or degraded request latency.

## 21. Metric Semantics: Gauge, Counter, and Delta

Understand metric types before creating dashboards or alerts.

### Gauge

A gauge is a point-in-time value, such as heap used, thread count, queue depth, or direct memory used. Gauges can go up or down.

### Counter

A counter is cumulative, such as total started threads, collection count, or collection time. To find rates, calculate deltas over time or use rate functions in your time-series system.

### Cumulative Time

`GarbageCollectorMXBean` collection time is typically a cumulative value. Do not plot it directly as if it were pause per second. Compute the delta over a window and compare against uptime/window length.

### Resets and Restarts

Counters reset when a process restarts. Use process identity/uptime or appropriate metric labels to avoid negative deltas or merging two process lifecycles.

### Units

Metric names should clarify units such as bytes, seconds, milliseconds, or count. Avoid mixing bytes with MiB or milliseconds with seconds on the same chart without explicit conversion.

## 22. Designing Alerts from JMX Metrics

Do not alert solely because heap used crosses a single percentage. GC naturally causes heap used to fluctuate. Combine utilization, trends, collection behavior, and headroom.

### Heap Pressure

Monitor heap occupancy and post-collection levels. If post-GC live occupancy climbs steadily across multiple cycles, there may be retention or live set growth.

### GC Activity

Alert when GC time rate spikes abnormally alongside p99/throughput degradation, or when collection frequency rises sharply over baseline. Collection count alone does not indicate severity.

### Thread Growth

Alert when thread count rises continuously, approaches OS/container PID limits, or accompanies queue/CPU/memory growth. A stable high thread count may be normal for specific workloads.

### Direct Memory

Monitor `BufferPoolMXBean` memory used/capacity alongside RSS/cgroup. Alert against budgets and trends, not just max heap.

### Missing Metrics

If scraping fails or MBeans disappear, alert on the telemetry gap. Do not mistake "no data" for "healthy JVM."

### Contextual Alerts

Tag alerts with service, instance, environment, JDK version, and deployment revision. Avoid high-cardinality labels like thread names, request IDs, session IDs, or dynamic per-object names.

## 23. Custom MBeans for Application Metrics

Platform MXBeans do not know about business queues, custom caches, batch progress, or rejected task counts. Applications can register custom MBeans/MXBeans to publish those metrics.

Example interface:

~~~java
public interface QueueMonitorMXBean {
    int getQueueDepth();
    long getRejectedCount();
    long getCompletedCount();
}
~~~

An implementation can read from an actual queue/executor:

~~~java
public class QueueMonitor implements QueueMonitorMXBean {
    private final java.util.concurrent.ThreadPoolExecutor executor;

    public QueueMonitor(java.util.concurrent.ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    public int getQueueDepth() {
        return executor.getQueue().size();
    }

    public long getRejectedCount() {
        return rejectedCount;
    }

    public long getCompletedCount() {
        return executor.getCompletedTaskCount();
    }

    private long rejectedCount;
}
~~~

Simplified example: in a real application, updating `rejectedCount` must be thread-safe and wired to the actual rejection handler.

### Registering an MBean

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;

MBeanServer server = ManagementFactory.getPlatformMBeanServer();
ObjectName name = new ObjectName("com.example:type=QueueMonitor");
server.registerMBean(new QueueMonitor(executor), name);
~~~

Register once during startup lifecycle and unregister on component shutdown if needed. Avoid re-registering the same `ObjectName` repeatedly on every redeploy/reinitialization.

### Good MBean Design

- Publish only metrics with clear semantics.
- Attribute getters must not perform heavy or blocking work.
- Do not return large object graphs.
- Do not create dynamic per-request labels.
- Separate read-only metrics from management operations.
- Document units, reset behavior, and lifecycle clearly.

## 24. Overhead and Polling Frequency

JMX access is usually lightweight for simple attributes, yet it is not free.

Overhead can come from:

- Polling too frequently.
- Multiple clients querying the same MBean simultaneously.
- Getters performing computation or locking.
- Large composite data or long object lists.
- Remote RMI serialization/network traffic.
- Exporter rules scanning too many MBeans.
- Profiling/monitoring running concurrently.

### Choosing a Polling Interval

Choose based on rate of change and detection goals. Thread counts or heap occupancy can be sampled periodically; incidents requiring event-level detail may need JFR/GC logs rather than shrinking polling intervals to extreme frequencies.

### Getters Should Not Block

Custom MBean getters should return snapshots or read low-cost metrics. Do not call databases, scan entire caches, or hold long critical sections inside getters because monitoring could degrade the application.

### Checking Overhead

Compare CPU, allocation, latency, and GC with the exporter enabled/disabled or across scrape intervals in a test environment. Note overhead if profilers/agents run inside the same JVM.

## 25. Troubleshooting JMX Connections

### Local Process Does Not Appear in JConsole

Check:

- JConsole runs on the same host and under a matching user.
- PID is in the right namespace.
- Attach mechanism is not disabled.
- Process is not running under a different user.
- JDK/tooling compatibility.
- Container security policy is not blocking attach.

### Remote Connection Timeout

Check DNS/hostname, routing, firewalls, security groups, registry port, and RMI server port. Verify the port advertised by the RMI stub is reachable from the client.

### Registry Connects Yet MBean Calls Fail

A common cause is that the registry port is open while the RMI server port is blocked, or the hostname in the stub is unreachable. Pin both the RMI port and hostname according to topology, then verify both connection paths.

### Authentication Failure

Check username/password, access file, password file format, file permissions, and credentials sent by the client. Do not disable authentication to bypass errors in production.

### TLS Handshake Failure

Check certificate chain, truststore, keystore, hostname/SAN, expiry, protocol/cipher compatibility, and system clock. Do not disable TLS verification as a long-term fix.

### MBean Does Not Exist

`ObjectName` may differ by JDK, collector, or vendor. Browse MBeans on the real runtime instead of hardcoding pool names from another machine.

### Metric Unchanged or Equals -1

Check whether the metric is supported, needs to be enabled first, is cached in the exporter, or has cumulative semantics. Cross-check directly with JConsole and the API.

## 26. Workflow for Investigating a JVM Using JMX

A practical workflow:

1. Confirm exact service, PID, host, container, and JDK.
2. Connect locally with JConsole or via secure remote JMX.
3. Record JVM arguments, uptime, max heap, and collector.
4. Take `MemoryMXBean`/`MemoryPoolMXBean` snapshots.
5. Collect GC count/time and cross-check GC logs.
6. Collect thread count, peak, and executor queues.
7. Collect class loading and buffer pools.
8. Cross-check RSS/PSS and cgroup memory.
9. If p99 spikes occur, correlate timestamps with tracing/JFR.
10. If retention exists, create a heap dump following proper procedures.
11. Save snapshots, logs, and deployment revision.
12. Draw conclusions based on trends and multiple sources of evidence.

### JMX Is a Starting Point

JMX shows current state and metric trends. When deeper root causes are needed, switch to the appropriate tool: JFR for CPU/locks/allocation, GC logs for collection details, thread dumps for stacks/waits, heap dumps for object retention, and OS tools for native/RSS.

## 27. Example: Stable Heap Yet Rising RSS

Suppose the JMX dashboard shows heap used fluctuating within a stable band, while RSS climbs steadily over several hours.

### Step 1: Confirm Heap

Inspect `MemoryMXBean` and each `MemoryPoolMXBean`. Compare post-GC occupancy if GC logs exist.

### Step 2: Direct Buffers

Inspect `BufferPoolMXBean` count, memory used, and total capacity. If the direct pool is growing, locate where buffers are allocated and inspect cleanup lifecycles.

### Step 3: Threads and Classes

Inspect `ThreadMXBean` current/peak/total started thread counts; inspect `ClassLoadingMXBean` loaded/unloaded counts. Continuous growth may indicate abnormal thread or classloader lifecycles.

### Step 4: Native and OS

Cross-check NMT summary/diff if enabled, process RSS/PSS, smaps, and cgroup memory. NMT does not cover all third-party native allocations.

### Step 5: Conclude

Do not call this a heap leak just because RSS is rising. Determine whether the growth comes from direct buffers, thread stacks, metaspace, native libraries, mapped files, allocators, or shared/file-backed memory.

## 28. Example: Rising p99 Alongside GC and Thread Count

A service sees rising p99, rising GC collection time rate, and rising thread count.

### Do Not Conclude from Correlation Alone

GC might be the cause, an effect of an allocation burst, or merely co-occurring. Thread growth can create memory pressure or queueing.

### Collect

- JMX: heap pools, GC count/time, thread count, class count, direct buffers.
- GC logs: cause, pauses, occupancy before/after.
- JFR: allocation, CPU, locks, thread parks, and compilation.
- Thread dumps: multiple snapshots to inspect thread states and stacks.
- Application metrics: request rate, p99, queues, and dependency waits.

### Hypotheses to Test

- Request burst increases allocation and thread creation.
- Unbounded executor queue retains many requests.
- Slow dependency causes threads to wait longer.
- A code path creates large objects or un-released buffers.

Keep timestamps and deployment revisions to align events.

## 29. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| Exposing remote JMX without auth/TLS | Exposes data and JVM control | Private network, auth, TLS, least privilege |
| Watching only heap used | Misses native/direct/thread memory | Combine pools, buffers, NMT, RSS, and cgroup |
| Treating GC collection time as pause time | Misinterprets collector behavior | Cross-check GC logs/JFR |
| Alerting on a single high heap sample | False positives from GC cycles | Use trends/post-GC occupancy and guardrails |
| Polling too frequently | Creates overhead and excessive time series | Pick intervals aligned with goals |
| Heavy work in custom MBean getters | Monitoring impacts the service | Keep getters cheap, snapshotted, non-blocking |
| Using JConsole for long-term monitoring | Lacks history/alerts/fleet view | Use exporters/collectors and time-series backends |
| Assuming MBeans are identical across JDKs | Missing metrics or wrong names | Discover MBeans on the target runtime |
| Triggering GC from JConsole to fix memory | Can cause pauses without fixing retention | Analyze live set and GC evidence |
| Granting read-write monitoring access by default | Increases blast radius | Use read-only accounts whenever possible |
| Not monitoring scrape failures | Telemetry gaps mistaken for health | Alert on target down/no data |

## 30. JMX Monitoring Deployment Checklist

### Before Enabling

- [ ] Define metrics and operational questions to answer.
- [ ] Verify JDK/vendor/version and actual MBeans.
- [ ] Choose local attach, remote JMX, or exporter.
- [ ] Expose endpoints only on management networks.
- [ ] Enable authentication/TLS per policy.
- [ ] Use a read-only identity for monitoring.
- [ ] Manage credentials/certificates securely.
- [ ] Verify ports, hostname, and firewalls.

### When Designing Metrics

- [ ] Distinguish gauge, counter, and cumulative time.
- [ ] Document units and reset behavior.
- [ ] Select heap pools, GC, threads, classes, and buffer pools.
- [ ] Combine process/cgroup metrics.
- [ ] Bound label cardinality.
- [ ] Design alerts around trends and SLOs.
- [ ] Monitor exporter/scrape failures.

### In Operations

- [ ] Measure polling/exporter overhead.
- [ ] Record JDK version and deployment revision.
- [ ] Use JFR/GC/thread/heap diagnostics per hypothesis.
- [ ] Protect dumps and recordings that may hold sensitive data.
- [ ] Re-verify JMX after JDK upgrades or collector changes.
- [ ] Have a process to revoke endpoints/credentials when no longer needed.

## 31. Self-Check Exercises

### Exercise 1: Stable Heap, Growing Direct Memory

JMX shows heap used is flat, yet `BufferPoolMXBean` direct memory used rises steadily.

**Question:** Which metrics and code paths need inspection? Why might a heap dump not show the full backing memory?

**Hint:** `DirectByteBuffer` wrappers, buffer ownership, cleanup, pool lifecycles, NMT, and RSS.

### Exercise 2: Remote JMX Timeout

A client connects to the registry port yet fails to read MBeans remotely.

**Question:** Why could this happen? Which ports and hostnames do you inspect?

**Hint:** RMI server port, stub-advertised hostname, firewall, and network route.

### Exercise 3: Thread Count Growing Continuously

`ThreadMXBean` shows `ThreadCount` rising every minute while heap used stays roughly flat.

**Question:** How do you combine thread dumps, executor metrics, and OS PID limits?

**Hint:** Thread lifecycle, thread factories, unbounded task creation, native stacks, and thread leaks.

### Exercise 4: GC Collection Time Rising

`GarbageCollectorMXBean` collection time grows rapidly yet p99 has not changed.

**Question:** Should you alert immediately? Which additional metrics are needed to assess impact?

**Hint:** GC time delta/rate, pause distribution, throughput, allocation rate, CPU, and request latency.

### Exercise 5: MBean Disappears After JDK Upgrade

A dashboard loses a memory pool metric after upgrading the JDK or changing collectors.

**Question:** How do you determine whether the metric was renamed, is no longer provided, or an exporter rule broke?

**Hint:** Browse MBeans with JConsole, inspect exporter scrape output, and verify runtime version.

### Exercise 6: Securing Remote JMX

A team wants to open a JMX port for monitoring from a shared network.

**Question:** Propose authentication, TLS, firewall, read-only access, and alternative exporter options.

**Hint:** Dedicated management network, credential/certificate lifecycle, and least privilege.

### Exercise 7: Investigating a p99 Spike

p99 spikes simultaneously with heap pool usage, GC time, and thread count.

**Question:** Design a timeline for collecting JMX, GC logs, JFR, thread dumps, and application traces. Which hypotheses should be tested first?

**Hint:** Request burst, allocation, queues, dependency waits, thread growth, and GC pauses.

## 32. Key Takeaways When Using JMX, JConsole, and External Tools

JMX provides a management/observation interface through `MBeanServer`. Platform MXBeans expose memory, GC, threads, class loading, compilation, runtime, and buffer pools. JConsole is a useful GUI tool for inspecting local/remote processes and browsing attributes, operations, and notifications. Remote JMX typically uses RMI, requiring proper configuration of the registry port, RMI server port, and advertised hostname.

In operational environments, exporters or collectors translate MBeans into centralized metrics. JMX Exporter, Jolokia, and JMX clients each have different deployment models; all require network controls, authentication, TLS, and least privilege. Dashboard design must account for gauge/counter/cumulative time semantics, units, reset behavior, polling overhead, and label cardinality.

JMX shows what the JVM reports; it does not explain root causes by itself. Connect JMX time series with GC logs, JFR, thread dumps, heap dumps, NMT, OS/cgroup metrics, and request traces. Only when multiple sources of evidence point toward the same hypothesis do you have grounds to conclude and choose an appropriate operational action.
