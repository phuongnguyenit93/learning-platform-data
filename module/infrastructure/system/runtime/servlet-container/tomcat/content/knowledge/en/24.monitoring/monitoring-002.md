# Collecting Tomcat Metrics via JMX

Apache Tomcat does not just serve HTTP requests, manage Servlets/Filters, and deploy WARs. In production operations, you need visibility into the **HTTP Connector, Executor/thread pool, request processor, session manager, DataSource, classloader, and JVM** to understand why a service is slow, returning errors, or consuming abnormal memory. **JMX (Java Management Extensions)** is the Java mechanism that lets Tomcat and the JVM expose runtime state through **MBeans**, which administration or monitoring tools can query.

However, JMX is **not** a complete monitoring system, nor is it solely for metrics. Some MBeans expose **operations that mutate runtime state**, so exposing remote JMX without access controls creates security risks. When ingesting JMX data into Prometheus/Grafana or an equivalent system, you must understand the units, distinguish gauges from counters, handle counter resets, filter only the necessary MBeans, and secure the collection endpoint.

This lesson belongs to the **Monitoring** chapter of the Apache Tomcat module, focusing on **collecting Tomcat metrics via JMX** from principles to configuration, verification, dashboarding, alerting, and real-world troubleshooting.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain `MBean`, `MBeanServer`, `ObjectName`, attributes, and operations.
2. Distinguish JVM JMX MBeans from Tomcat container MBeans.
3. Locate ThreadPool, GlobalRequestProcessor, Manager, Executor, and JDBC pool MBeans.
4. Identify busy worker count, throughput, error count, session count, and heap/GC metrics.
5. Distinguish **gauges** from **cumulative counters** and calculate rates over time.
6. Use JConsole and the JMX API to verify actual MBeans present.
7. Set up the JMX Exporter Java agent and connect a metrics collection system.
8. Distinguish local JMX from remote JMX RMI and secure management ports.
9. Design dashboards/alerts by instance, Connector, Context, and version.
10. Troubleshoot missing exporter metrics, connection errors, metric resets, and high cardinality.

## 2. What components make up JMX?

An **MBean** is a managed object registered with an `MBeanServer` inside the JVM. Each MBean has an `ObjectName` identifier consisting of a **domain** and key properties.

```text
ObjectName: Catalina:type=ThreadPool,name="http-nio-8080"

domain = Catalina
type   = ThreadPool
name   = http-nio-8080
```

Key concepts:

| Concept | Meaning | Example |
|---|---|---|
| `MBean` | Component exposing data/management | Tomcat HTTP ThreadPool |
| `MBeanServer` | Registry that hosts, lists, and serves MBeans | Platform MBeanServer |
| `ObjectName` | MBean identifier | `java.lang:type=Memory` |
| `Attribute` | Readable or sometimes writable value | `currentThreadsBusy` |
| `Operation` | Invokable action | Administrative MBean operation |
| JMX client | Tool querying MBeans | JConsole, VisualVM, exporter |
| Monitoring backend | Stores history and runs queries/alerts | Prometheus, other TSDBs |

**Reading metrics** and **having permission to invoke operations** are not the same level of privilege. A monitoring account should be restricted to reading only the required information, without arbitrary permission to invoke operations affecting deployments or runtime.

## 3. JMX is a data source, not a dashboard

```mermaid
flowchart LR
    T[Tomcat JVM] --> M[JVM and Catalina MBeans]
    M --> E[JMX Exporter / Agent]
    E -->|Scrape from trusted network| P[Prometheus / Collector]
    P --> G[Grafana Dashboard]
    P --> A[Alerting]
    B[Business application metrics] --> P
    N[Reverse proxy / DB metrics] --> P
```

Typical pipeline:

1. Tomcat/JVM updates MBean attributes while processing requests.
2. The agent/exporter reads attributes on a schedule.
3. The collector receives the data and stores it as time series.
4. Dashboards display throughput, saturation, memory, and sessions.
5. Alerting detects sustained threshold breaches against SLOs.
6. Engineers correlate JMX with proxy, application tracing, logs, and database metrics to find root causes.

A single JMX chart usually **cannot fully explain a business failure**. For example, `requestCount` does not tell you whether an order payment succeeded.

## 4. JVM MBeans and Tomcat MBeans

**Standard JVM** MBeans usually reside in `java.lang`:

- `java.lang:type=Memory`: heap, non-heap.
- `java.lang:type=Threading`: thread count, peak threads.
- `java.lang:type=GarbageCollector,name=*`: collection count/time per collector.
- `java.lang:type=MemoryPool,name=*`: individual heap/non-heap regions.
- `java.lang:type=ClassLoading`: loaded/unloaded classes.
- `java.lang:type=Runtime`: uptime/start time and runtime info.
- `java.lang:type=OperatingSystem`: standard attributes, with some JDK-specific extensions.

**Tomcat** MBeans usually use the default domain `Catalina`:

- `Catalina:type=ThreadPool,*`: Connector thread pool utilization.
- `Catalina:type=GlobalRequestProcessor,*`: requests, errors, bytes, processing time.
- `Catalina:type=Manager,*`: HttpSession statistics per Context.
- `Catalina:type=Executor,*`: shared Executor if created/registered.
- MBeans for Context, Host, Connector, DataSource/JDBC pool depending on implementation.

The domain can change if the Tomcat Service/Engine is renamed or MBean registration is customized. Use wildcards/query actual MBeans before writing static dashboards.

## 5. Find MBeans by ObjectName instead of guessing names

An ObjectName is a **runtime identifier**, not a string guaranteed to be identical across every system. For instance, an HTTP Connector might be named `http-nio-8080`, while HTTPS or an IP-bound Connector will have a different name. GC names also differ across JDKs and algorithms.

Start from these patterns:

```text
java.lang:type=Memory
java.lang:type=Threading
java.lang:type=GarbageCollector,name=*
Catalina:type=ThreadPool,*
Catalina:type=GlobalRequestProcessor,*
Catalina:type=Manager,*
Catalina:type=Executor,*
```

Approach:

1. Connect to the **exact JVM/node**.
2. List the domains and registered MBeans.
3. Filter by `ThreadPool`, `GlobalRequestProcessor`, `Manager`.
4. Read the actual attribute list and units.
5. Check how `ObjectName` changes when changing Connector, Host, or WAR version.
6. Only then write exporter rules and dashboards.

If a dashboard does not see `Catalina:type=ThreadPool,name="http-nio-8080"`, do not conclude Tomcat has no thread pool: the Connector may be named differently or using a shared Executor.

## 6. ThreadPool: measuring request processing state

Common attributes on Tomcat's ThreadPool MBean:

| Attribute | Meaning |
|---|---|
| `currentThreadCount` | Number of threads currently existing in the pool |
| `currentThreadsBusy` | Number of threads currently busy processing |
| `maxThreads` | Configured thread limit on the corresponding pool/Connector |

Example data at a point in time:

```text
Catalina:type=ThreadPool,name="http-nio-8080"

currentThreadCount = 80
currentThreadsBusy = 72
maxThreads         = 100

busy ratio = 72 / 100 = 72%
```

This is **a snapshot**, not 72 requests/s. To know whether requests are blocked, also look at request latency, thread dumps, backlog, CPU, and upstream dependencies.

**In particular:** when a Connector points to a **shared Executor**, the active thread count/limit may belong to the Executor rather than an individual Connector. With newer concurrency/JDK models, the meaning of “busy worker threads” can also differ. Always verify against actual MBeans and the corresponding Connector/Executor configuration.

Do not increase `maxThreads` simply because busy ratio is high: if all threads are waiting on the database, adding threads will push even more pressure onto the DB.

## 7. GlobalRequestProcessor: aggregate traffic and errors

Tomcat's `GlobalRequestProcessor` MBean typically provides:

- `requestCount`: number of requests processed/recorded.
- `errorCount`: number of errors per Tomcat/processor semantics.
- `bytesReceived` and `bytesSent`: bytes received/sent recorded.
- `processingTime`: cumulative total processing time.
- `maxTime`: maximum request processing time recorded.

Example:

```text
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"

requestCount   = 120000
errorCount     = 650
bytesSent      = 480000000
processingTime = 9600000
```

These are usually **cumulative counters since the processor started**. They do not directly represent “requests in one minute”.

`errorCount` **must not be assumed to equal HTTP 5xx count**: how errors are counted and defined can depend on the Tomcat version. To separate HTTP 2xx/4xx/5xx, collect additional metrics from access logs, the application, or the reverse proxy.

`maxTime` **is not p99 latency**. `processingTime / requestCount` only yields an average over the corresponding scope and unit.

## 8. HttpSession metrics from the Manager MBean

The `Catalina:type=Manager,*` MBean generally describes session management state for a Context.

| Attributes you may encounter | Meaning |
|---|---|
| `activeSessions` | Number of active HttpSessions in that Manager |
| `sessionCounter` | Number of sessions created since the corresponding point |
| `expiredSessions` | Sessions expired/recorded as expired |
| `maxActive` | Peak active sessions or similar statistic, depending on version |
| `rejectedSessions` | Sessions rejected upon hitting configured limit if supported |

Key points to remember:

1. **Active sessions do not equal authenticated users**.
2. One user can open multiple browsers/devices and multiple sessions.
3. A session remains alive after a tab closes until it times out or is invalidated.
4. Parallel deployment `app##version.war` can create **separate Managers per version**.
5. Clustering/replication requires understanding whether session count is per-node or synchronized.
6. Reload/redeploy can reinitialize Managers and counters.

To count real logged-in users, instrument at the authentication/domain layer; `activeSessions` primarily answers questions about load and Session Manager state.

## 9. JVM HeapMemoryUsage and non-heap

The `java.lang:type=Memory` MBean provides compound attributes like `HeapMemoryUsage` and `NonHeapMemoryUsage`. Each value typically contains these fields:

| Field | Meaning |
|---|---|
| `used` | Memory currently used according to the JVM |
| `committed` | Memory committed for the JVM |
| `max` | Maximum limit if known, may be `-1` |
| `init` | Initial amount if known |

Example:

```text
HeapMemoryUsage:
  used      = 1,073,741,824 bytes
  committed = 2,147,483,648 bytes
  max       = 4,294,967,296 bytes
```

The heap `used/max` ratio in the example is 25%, yet that **does not guarantee the process has 75% free resources**. Direct buffers, thread stacks, Metaspace, native allocations, code cache, and container memory limits are not necessarily reflected in heap metrics.

Heap `used` fluctuates with GC cycles. When investigating memory leaks, watch **post-GC heap across multiple cycles**, promotion rate, GC time, allocation pressure, and classloader status after WAR redeployments.

## 10. GC metrics: collection count and time

`java.lang:type=GarbageCollector,name=*` MBeans usually publish:

- `CollectionCount`: number of collections recorded by the collector.
- `CollectionTime`: cumulative collection time, usually in **milliseconds** per the Java API.

Example:

```text
java.lang:type=GarbageCollector,name=G1 Young Generation
CollectionCount = 1520
CollectionTime  = 23500
```

To monitor, compute **deltas** over time:

```text
GC collections/sec = delta(CollectionCount) / delta(seconds)
GC time/sec        = delta(CollectionTime in seconds) / delta(seconds)
```

With modern GCs that have concurrent phases, `CollectionTime` does not always equal stop-the-world pause time. Analyzing p95/p99 GC pauses requires **GC logging/JFR** or a dedicated telemetry source.

## 11. JVM Threading and ClassLoading

The JVM Threading MBean (`java.lang:type=Threading`) typically has:

- `ThreadCount`: live thread count in the JVM.
- `PeakThreadCount`: peak live threads.
- `DaemonThreadCount`: daemon threads.
- Thread info/dump operations depending on granted permissions.

The JVM ClassLoading MBean (`java.lang:type=ClassLoading`) typically has:

- `LoadedClassCount`.
- `TotalLoadedClassCount`.
- `UnloadedClassCount`.

These metrics are useful when the servlet container runs multiple Contexts, Listeners, Executors, and Webapp ClassLoaders. If thread count and Metaspace keep climbing after multiple redeployments, investigate potential **classloader/thread leaks**.

An increase in `LoadedClassCount` during warm-up **does not prove a leak**. Correlate with Context lifecycle, GC, thread dumps, and heap/class histograms when access is authorized.

## 12. JDBC pool and Executor MBeans

Tomcat may use **Tomcat JDBC Pool**, **Tomcat DBCP 2**, or a framework pool like **HikariCP**. MBean ObjectNames, attributes, and how metrics are enabled **are not the same**.

Data to collect if the implementation provides it:

- Active connections currently borrowed.
- Idle connections available for reuse.
- Pending/waiting requests waiting on the pool.
- Pool maximum/current size.
- Connection creation/validation failures.
- Borrow timeouts or acquisition latency.
- Number of suspected leaked/abandoned connections if supported.

With Tomcat JDBC Pool, some JMX features can be enabled via configuration like `jmxEnabled` depending on the implementation. With HikariCP, JMX/metrics must be enabled via Hikari/framework mechanisms. Do not write exporter rules for DBCP names, apply them to Hikari, and assume missing metrics mean the pool is inactive.

If using a shared Executor, collect metrics from the Executor instead of attaching every alert solely to a single Connector's ThreadPool MBean.

## 13. Reading MBeans directly with JConsole

**JConsole** is a JDK tool for viewing local/remote JMX when access is permitted.

Local observation lab:

1. Start staging Tomcat and deploy a small WAR with a health endpoint.
2. Run `jconsole` from a machine with JDK/GUI and permission to attach to the JVM.
3. Select the **right Tomcat Java process**.
4. Open the **MBeans** tab.
5. Browse `java.lang → Memory` and `GarbageCollector`.
6. Browse the `Catalina` domain to find `ThreadPool`, `GlobalRequestProcessor`, `Manager`.
7. Record the ObjectNames, attribute types, and displayed units.
8. Send a few valid HTTP requests to staging Tomcat.
9. Verify `requestCount` and `currentThreadsBusy` change as expected.
10. Close JConsole; do not leave remote management ports open unnecessarily.

JConsole is suited for **interactive debugging**; it does not store long-term time series or replace automated alerting systems.

## 14. Reading MBeans from Java in the same JVM

You can use the Java Management API to inspect MBeans registered by Tomcat inside the **same JVM**:

```java
import java.lang.management.ManagementFactory;
import java.util.Set;
import javax.management.MBeanServer;
import javax.management.ObjectName;

public final class TomcatMBeanInspector {
    public static void inspect() throws Exception {
        MBeanServer mbs = ManagementFactory.getPlatformMBeanServer();

        Set<ObjectName> names = mbs.queryNames(
                new ObjectName("Catalina:type=ThreadPool,*"), null);

        for (ObjectName name : names) {
            Object busy = mbs.getAttribute(name, "currentThreadsBusy");
            System.out.println(name + " busy=" + busy);
        }
    }
}
```

This code must run inside the same JVM containing Tomcat's MBeans in order to see them. If run as a standalone Java app on a laptop, `getPlatformMBeanServer()` only points to the **laptop JVM's** platform MBeanServer and does not automatically connect to a remote Tomcat.

In production:

- Do not expose a Servlet allowing users to enter arbitrary `ObjectName` values or invoke JMX operations.
- Do not query every MBean on every HTTP request.
- Handle `InstanceNotFoundException`/`AttributeNotFoundException` if MBeans disappear during redeployment.
- Do not print secret-bearing attributes, JDBC URLs containing credentials, or user data.
- Periodically read only necessary attributes; keep overhead bounded.

## 15. How do gauges differ from counters?

| Metric | Common classification | How to display |
|---|---|---|
| `currentThreadsBusy` | Gauge | Current value, can go up/down |
| `currentThreadCount` | Gauge | Value at scrape time |
| `activeSessions` | Gauge | Current number of active sessions |
| `HeapMemoryUsage.used` | Gauge | Bytes at scrape time |
| `requestCount` | Counter | Compute growth/rate |
| `errorCount` | Counter | Compute additional error growth/rate |
| `bytesSent` | Counter | Bytes/s via delta |
| `CollectionCount` | Counter | Events/s via delta |
| `CollectionTime` | Counter | Additional GC time |
| `maxTime` | Peak/maximum over lifecycle | Not a latency percentile |

Example `requestCount`:

```text
10:00:00  requestCount = 10000
10:00:30  requestCount = 10900

delta = 900 requests
rate = 900 / 30 = 30 requests/second
```

When the JVM/Connector restarts, counters can reset to 0. **Do not compute raw negative deltas** and interpret them as negative traffic; the monitoring system must handle counter resets (such as `rate()`/`increase()` in Prometheus when mapped properly as counters).

## 16. Calculating average processing time, without confusing it with p99

From `GlobalRequestProcessor`, you can estimate average processing time over a window:

```text
average_processing_time =
    increase(processingTime) / increase(requestCount)
```

If `processingTime` uses **milliseconds** in the running implementation, the result is ms/request. Verify the unit via the MBean/version and convert to seconds when needed.

**Average is not p95/p99.** A group of 5-second requests can be masked by many 5 ms requests. JMX `GlobalRequestProcessor` does not automatically provide per-path latency histograms. Combine with Servlet/filter/framework metrics, ingress/NGINX response time, distributed tracing, or application timers/histograms.

Separate latency before Tomcat (proxy queue), inside Tomcat (thread waiting/processing), in the DB, during downstream calls, and sending responses to clients. A single aggregate container value cannot explain everything.

## 17. Local JMX and remote JMX RMI

There are two ways to access JMX:

**Local:** tools on the same host or inside the same JVM access management interfaces if JDK/OS policy allows. No need to open management ports to the Internet.

**Remote JMX RMI:** the JVM can open an RMI registry port and an RMI server port. The client connects to the registry, then uses the RMI endpoint returned by the registry. If `java.rmi.server.hostname` or the RMI server port is unreachable through firewalls/NAT, you may observe **the registry connects yet the client still times out**.

Common JDK properties:

| JVM property | Meaning |
|---|---|
| `com.sun.management.jmxremote.port` | Management registry port |
| `com.sun.management.jmxremote.rmi.port` | Fixed RMI server port |
| `java.rmi.server.hostname` | Host/IP that RMI clients must connect to |
| `com.sun.management.jmxremote.authenticate` | Enable/disable authentication |
| `com.sun.management.jmxremote.ssl` | TLS protection via the JDK management agent |
| `com.sun.management.jmxremote.password.file` | Credential file when using built-in auth |
| `com.sun.management.jmxremote.access.file` | Read/write permission rules when using built-in auth |

Remote JMX can expose sensitive MBeans and permit runtime-altering operations. **Do not enable unauthenticated and unencrypted remote JMX on a public interface**.

## 18. JMX RMI: security restrictions by environment

The safest approach when the goal is solely metrics is usually an **in-JVM Java agent/exporter**, without opening RMI. If remote JMX is needed for specialized tooling:

1. Place JMX only on a management network or behind a bastion.
2. Pin the registry port, RMI server port, and appropriate hostname.
3. Enable authentication and grant read-only access for monitoring.
4. Enable TLS/secure channel with identity verification per policy.
5. Restrict source IPs via firewall/NetworkPolicy.
6. Protect password/access files per JDK requirements.
7. Do not place passwords in URLs, CLI args, Git, or logs.
8. Test from the actual client location because NAT/containers can break RMI hostnames.
9. Revoke permissions and disable the listener when no longer needed.
10. Monitor anomalous access attempts.

**JMX access is not harmless read-only privilege.** Authorization must restrict invoking operations, not merely guard the socket.

## 19. JMX RMI example for personal labs only

Below is a configuration that is **unsafe on broader networks**, intended only for an isolated lab machine; it disables authentication/TLS to simplify observation. Do not use it on shared staging or production:

```bash
# Example setenv.sh in an isolated lab; do not use in production.
CATALINA_OPTS="$CATALINA_OPTS \
  -Dcom.sun.management.jmxremote \
  -Dcom.sun.management.jmxremote.port=9010 \
  -Dcom.sun.management.jmxremote.rmi.port=9011 \
  -Dcom.sun.management.jmxremote.host=127.0.0.1 \
  -Djava.rmi.server.hostname=127.0.0.1 \
  -Dcom.sun.management.jmxremote.authenticate=false \
  -Dcom.sun.management.jmxremote.ssl=false"
export CATALINA_OPTS
```

The example sets registry port `9010` and RMI server port `9011`, while configuring loopback. Bind address behavior and reachability can depend on the JDK; verify actual listeners and never publish those ports.

A typical JMX service URL:

```text
service:jmx:rmi:///jndi/rmi://127.0.0.1:9010/jmxrmi
```

If authorized to use an SSH tunnel to the lab machine, you sometimes need to forward **both ports**:

```bash
ssh -L 9010:127.0.0.1:9010 \
    -L 9011:127.0.0.1:9011 \
    ops@tomcat-lab.internal
```

After the lab, remove the flags disabling auth/TLS. Production requires a dedicated policy with authentication, TLS, truststores, and proper access control. Do not fix remote JMX connection failures by opening firewalls to any source.

## 20. JMX Exporter Java agent: an operationally friendly collection model

The **Prometheus JMX Exporter Java agent** can read MBeans from inside the same Tomcat JVM and expose metrics as an HTTP `/metrics` endpoint. This avoids enabling the remote RMI connector solely to collect metrics.

```mermaid
flowchart LR
    T[Tomcat JVM / MBeanServer] --> J[JMX Exporter Java Agent]
    J -->|127.0.0.1:9404| S[Local Collector / Sidecar]
    S --> P[Prometheus]
    P --> G[Dashboard / Alert]
```

Example `setenv.sh` **only for environments where the exporter JAR and YAML are properly installed**:

```bash
# Appends Java agent options to Tomcat JVM startup configuration.
CATALINA_OPTS="$CATALINA_OPTS -javaagent:/opt/tomcat/agents/jmx_prometheus_javaagent.jar=127.0.0.1:9404:/etc/tomcat/jmx-exporter.yml"
export CATALINA_OPTS
```

Agent argument syntax, hostname binding, and YAML schema **must be verified against the pinned JMX Exporter version**. Do not treat this JAR name/path as if the file already exists. If the service runs via Windows `setenv.bat`, use the corresponding Windows syntax instead of copying Linux shell scripts.

Port `9404` in the example is **plain HTTP without built-in TLS/auth**; bind only to loopback and let a local collector access it, or protect it with a sidecar/TLS proxy/network policy if remote scraping is required.

## 21. Filtering MBeans in the exporter configuration

An illustrative YAML **showing the scope of MBeans to collect**, not complete metric-renaming rules for every Tomcat/JMX Exporter version:

```yaml
startDelaySeconds: 5
lowercaseOutputName: true
lowercaseOutputLabelNames: true

includeObjectNames:
  - "Catalina:type=ThreadPool,*"
  - "Catalina:type=GlobalRequestProcessor,*"
  - "Catalina:type=Manager,*"
  - "java.lang:type=Memory"
  - "java.lang:type=Threading"
  - "java.lang:type=GarbageCollector,*"
```

Some exporter versions use older property names or different filter rules; check the schema for your exact version. Depending on mapping needs, add `rules` to translate attributes into stable metric names, labels, and desired units.

Design rules:

- Export only needed MBeans/attributes.
- Include units in metric names, e.g., `_bytes`, `_seconds`, or `_total` when appropriate.
- Distinguish gauges and counters in exporter mappings.
- Use labels `instance`, `connector`, `context` with controlled value sets.
- Do not export user IDs, session IDs, query strings, or SQL as labels.
- Verify the exporter **actually matches existing MBeans**, not just that YAML parses cleanly.
- Consider overhead when the number of MBeans/Contexts grows after parallel deployments.

## 22. Verifying the exporter on loopback

After installing the agent and starting staging Tomcat:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:9404/metrics
```

Verify:

1. The endpoint returns metrics-formatted data, not just an HTTP 200 code.
2. JVM metrics such as memory or threads are present.
3. Catalina metrics for the **running Connector** are present.
4. Values actually change when valid requests are sent.
5. No exporter mapping errors appear in startup logs.
6. Sample count and response size are not abnormal.
7. Metric names/labels/units match the monitoring backend policy.
8. The endpoint cannot be reached from outside the trust boundary.

If `/metrics` has JVM data but no ThreadPool, the cause may be non-matching regex/rules, a domain other than `Catalina`, or querying the wrong instance. Query wildcard MBeans first; do not guess “Tomcat does not support JMX”.

## 23. Prometheus scrape for a co-located collector

Example **valid only if Prometheus/the collector runs in the same network namespace** as the loopback-bound exporter:

```yaml
scrape_configs:
  - job_name: "tomcat-jmx"
    metrics_path: "/metrics"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "127.0.0.1:9404"
        labels:
          service: "tomcat"
          environment: "staging"
```

If the collector is on **another machine/container**, `127.0.0.1` is only the collector's loopback, not Tomcat's. In that case, use a local agent/sidecar to collect and forward, or an exporter endpoint protected by proper network policy/TLS/auth proxy.

Do not scrape through a load balancer hostname that randomly routes across multiple Tomcat instances. Each scrape could hit **a different JVM**, causing fake counter resets or gauge swings unrelated to actual load.

Scrape **each JVM/node** as a distinct target, then aggregate and apply labels in the monitoring backend.

## 24. Labels and cardinality: many Contexts may not be the biggest problem

Useful labels:

| Label | Example | Meaning |
|---|---|---|
| `environment` | `production` | Separate environments |
| `cluster` | `orders-apac` | Group nodes in the same cluster |
| `instance` | Node/pod identity | Distinguish JVMs |
| `connector` | `http-nio-8080` | Distinguish HTTP/HTTPS listeners |
| `context` | `/orders` | Session/Context-level metrics |
| `version` | Build ID if needed | Observe parallel deployments |
| `pool` | `jdbc/Orders` | Connection pool |

Labels to avoid:

- `JSESSIONID`, user ID/email, access token.
- Full request URLs containing IDs or query strings.
- Arbitrary user-uploaded filenames.
- Raw SQL, stack traces, per-request client IPs.
- Arbitrary JMX ObjectNames with unbounded dynamic values.

An exporter exposing too many MBeans or attaching dynamic labels can create millions of time series as Contexts/requests grow, slowing down Prometheus or consuming storage. **Filtering and controlling labels is both an operational safeguard and data protection.**

## 25. Counter resets and reasoning over time series

A sample `requestCount=120000` is not “120000 req/s”. Example:

```text
T0: 10:00:00, requestCount = 10000
T1: 10:00:30, requestCount = 10900

delta = 900 requests
rate  = 900 / 30 = 30 req/s
```

When the JVM restarts, `requestCount` can reset to 0. In Prometheus, if the exporter maps it properly as a **counter**, functions like `rate()`/`increase()` handle resets across the time series. Do not compute raw differences that produce negative numbers and interpret them as negative traffic.

Some MBeans/counters also reset when a **Context** reloads or when a Connector is re-registered, not only on JVM restarts. If Tomcat parallel-deploys multiple WAR versions, keep appropriate separate dimensions and observe the lifecycle of each Manager MBean.

## 26. Dashboards should answer four questions

**Traffic:** what are requests/s, bytes/s, and error growth per Connector/node?

**Saturation:** is `currentThreadsBusy` near its maximum? Is the shared Executor full? Does the JDBC pool have waiters?

**Latency:** is average processing time from JMX rising? Are p95/p99 from the app/proxy rising at the same time?

**Availability/errors:** is the Tomcat instance still scrapable? Is the Session Manager changing abruptly? Are DB connection acquisition timeouts, proxy 502/503/504, or JVM OOMKills occurring?

A practical dashboard should combine:

1. Tomcat request/error/bytes rates per instance.
2. ThreadPool/Executor busy and queue if available.
3. Heap/non-heap, GC time/event rates, JVM ThreadCount.
4. JDBC pool active/idle/pending and borrow latency.
5. Active HttpSessions per Context/version.
6. 5xx, p95/p99, and backend connection errors at the proxy.
7. DB active sessions/lock waits/query latency.
8. Restarts/deployment versions and scrape health.

Watching only heap without measuring requests/DB/Connector is rarely enough for production diagnosis.

## 27. Alerting: avoid alerting from a single signal

| Scenario | Illustrative condition | Must correlate with |
|---|---|---|
| Exporter down | Scrape fails for multiple cycles | Is Tomcat down or exporter/network broken? |
| Thread saturation | Busy ratio above 85% for 5 minutes | Right Executor? Latency/queue? |
| JDBC pool exhausted | Active=max + rising waiters | DB locks/SQL latency/leaks |
| Error growth | `rate(errorCount)` rises abnormally | HTTP status logs and app errors |
| Traffic collapse | Tomcat request rate drops while LB still receives traffic | Proxy routing, node down, drops/queues |
| GC pressure | GC overhead increases, post-GC heap remains high | Memory leak or burst/load? |
| Session anomaly | ActiveSessions drops sharply or spikes abnormally | Redeploy, timeouts, login load |
| Restart anomaly | Uptime resets outside maintenance window | Crash, OOM, config update |
| Missing MBean | ThreadPool/Manager metric disappears | Did Context/Connector change? |

**85% for 5 minutes** is an example, not a standard Tomcat threshold. Alerts must be grounded in SLOs, baselines, and multiple signals. With a shared Executor, the Connector's `maxThreads` denominator may not reflect actual capacity.

`GlobalRequestProcessor.errorCount` events should not be labeled “HTTP 5xx” without verifying their semantics on the running version.

## 28. Example investigation of rising p99 latency

Suppose the dashboard shows:

```text
Request rate      200 req/s
Busy threads      195 / 200
HTTP p95          2.5 s (from proxy/app metrics)
Heap used         stable
JDBC active       16 / 16
JDBC waiters      rising
Database lock     rising
```

Hypothesis: request threads are waiting for DB connections or SQL locks, keeping the Connector busy and raising tail latency.

Before making a fix:

1. Check deployment and SQL migration timelines.
2. Inspect thread dumps within the incident window.
3. Measure JDBC acquire latency and transaction duration.
4. Inspect DB active queries, locks, and CPU.
5. Correlate slow traces of the real endpoint.
6. Check whether the application holds connections across external API calls.
7. Test the fix in staging and prepare rollout/rollback.

Immediately increasing `maxThreads` may just push more requests onto an already overloaded database. JMX helps **narrow hypotheses**, not replace system investigation.

## 29. JMX alone does not provide every SLO

The following needs usually require other data sources:

| Requirement | Why container JMX is insufficient | Additional source |
|---|---|---|
| p95/p99 latency per REST route | No per-route histogram by default | Servlet/framework metrics, proxy histograms |
| Exact HTTP 5xx rate | `errorCount` has different semantics | Access logs, proxy/app metrics |
| Business success rate | Tomcat does not understand orders/payments | Application metrics |
| DB SQL lock reason | Pool only sees acquire/active | Database telemetry |
| Cross-service request traces | JMX is snapshot/aggregate | Distributed tracing |
| Real-world client latency | Tomcat does not fully measure DNS/TLS/client networks | RUM, synthetic checks |
| Authenticated user count | ActiveSessions does not fully reflect auth | Auth/business metrics |

Use JMX as the **container observability foundation**, combined with business and infrastructure telemetry.

## 30. Scrape interval, cost, and retention

A starting scrape interval for many workloads may be **15–30 seconds**, then tuned to SLOs. This value is not a mandatory default.

Balance:

- Number of JVMs/nodes/pods.
- Number of MBeans and attributes per target.
- Exporter query duration against MBeanServer.
- Number of labels/time series produced.
- Scrape timeout and retry policy.
- Retention/storage cost.
- How fast or slowly metrics change.
- Load caused by expensive-to-read MBean attributes.

Do not invoke heavy JMX operations on every scrape. Only read necessary attributes. In a fleet of thousands of nodes, a wildcard exporting every MBean can create substantial overhead. When editing exporter rules, measure response size, scrape duration, and series count **before/after the change**.

## 31. Securing JMX and metrics endpoints

Security risks typically come from two surfaces:

**Remote JMX control plane:** can access internal operations/attributes. Needs authentication, least privilege, TLS, firewalling, and auditing.

**Exporter HTTP `/metrics`:** can reveal topology, Context names, pools, ports, runtime versions, or session counts. Even though the endpoint is mainly read-only, it should still not be public.

Controls:

1. Bind the exporter only to loopback/trusted networks.
2. If scraping remotely, protect with network policy, TLS/auth proxy, or a co-located collector.
3. Do not enable unauthenticated RMI on public addresses.
4. Do not put JDBC URLs with passwords, `Authorization`, tokens, or `JSESSIONID` into metrics.
5. Define retention, access control, and secret rotation for monitoring infrastructure.
6. Grant only JMX read-only permissions if a remote connector must be used.
7. Monitor metrics access logs and anomalous source IPs.
8. Clean up lab ports/flags once testing completes.

Properly secured metric endpoints also help prevent operational reconnaissance when a server is under attack.

## 32. Common troubleshooting table

| Symptom | Possible cause | What to check |
|---|---|---|
| No `Catalina` MBeans | Wrong JVM selected, different domain, or Tomcat not registered | PID, JConsole, domain list |
| `http-nio-8080` missing | Different Connector name/port or shared Executor | Query `Catalina:type=ThreadPool,*`, `Executor,*` |
| `requestCount` stays flat | Wrong Connector/node, bad rules, or genuinely no requests | Direct MBean check and HTTP test |
| Counter suddenly drops to 0 | JVM/Connector/Context restart | Uptime and deployment events |
| JConsole reaches registry yet MBeans time out | RMI stub points to another host/port | `rmi.port`, `server.hostname`, NAT/firewall |
| JMX remote Unauthorized | Wrong authentication/access config | Role, file permissions, TLS trust |
| Exporter does not open `9404` | Wrong agent jar/config/port | Catalina startup log, bind address |
| `/metrics` returns 200 yet lacks Catalina | `includeObjectNames`/rules do not match | Check real domain/ObjectNames |
| Metrics through LB fluctuate constantly | Scraping random nodes | Scrape each instance/pod |
| Excessive series count | Dynamic labels or exporting too many ObjectNames | Cardinality audit and metric filtering |
| JDBC pool has no MBean | Pool JMX not enabled or different implementation | Factory, classloader, metrics config |
| Session count mismatches logged-in users | HttpSession differs from authenticated users | App authentication metrics |
| GC normal yet p99 rises | DB waits, proxy queue, slow downstream | ThreadPool/JDBC/traces |
| Busy ratio alert inaccurate | Shared Executor differs from Connector ThreadPool | Effective Executor/worker model |

Do not open public JMX ports to fix connection errors. Fix at the right layer: networking, agent version, MBean registration, authorization, or dashboard queries.

## 33. Lab: measuring request rate and observing threads/GC

**Only perform on a staging/lab Tomcat you are authorized to administer.**

1. Run Tomcat with a sample WAR exposing a simple HTTP endpoint.
2. Open local JConsole and query `Catalina:type=GlobalRequestProcessor,*`.
3. Record `requestCount` and `processingTime` at T0.
4. Send a few dozen valid GET requests to the lab endpoint.
5. After 30 seconds, read again at T1 and compute req/s from the delta.
6. Check `currentThreadsBusy`, `maxThreads`, and determine whether a shared Executor is used.
7. Check `java.lang:type=Memory` and `GarbageCollector,*`.
8. Compare GC counters and heap usage under light load.
9. Perform a controlled restart of **lab Tomcat** to observe counter resets.
10. Record actual ObjectNames alongside Tomcat/JDK versions and how units are determined.

Expected results to demonstrate: gauges are point-in-time values; counters require rate calculation; counters can reset; MBean identity can depend on Connector/Context.

## 34. Lab: JMX Exporter and Prometheus on staging

1. Choose an approved JMX Exporter release, pin the version, and verify checksums.
2. Install the Java agent on staging Tomcat, bound to loopback `127.0.0.1:9404`.
3. Configure `includeObjectNames` for JVM Memory/GC and Catalina ThreadPool/GlobalRequestProcessor.
4. Restart staging Tomcat; confirm the process starts normally.
5. Call `curl http://127.0.0.1:9404/metrics` from the same host.
6. Verify MBeans are exported with accurate metric names/units/labels.
7. Configure the staging collector to scrape the exact target (not via a random LB).
8. Send lab traffic and graph request rate, busy threads, and heap.
9. Restart lab Tomcat and observe rates across counter resets.
10. Create a staging alert when the exporter is down for multiple cycles; verify notifications.
11. Test accessing the metrics endpoint from an unauthorized source; confirm it is blocked.
12. Clean up unused endpoints/configurations and document the deployment runbook.

Do not put real user data or secrets into sample metrics. Every test must have bounded traffic and duration.

## 35. Production monitoring rollout workflow

1. **Inventory:** record Tomcat/JDK versions, Connectors/Executors, Contexts, JDBC pool implementations, and node IDs.
2. **MBean discovery:** verify actual ObjectNames on a production-like staging environment.
3. **Choose collector:** local Java agent when appropriate; remote JMX only if truly required and secured.
4. **Metric design:** choose attributes, units, types, labels, and filter rules.
5. **Security:** lock down JMX RMI/metrics ports with authentication and least privilege.
6. **Staging verification:** compare exporter output against JConsole, test counter rates and resets.
7. **Canary rollout:** deploy the agent on one Tomcat node and check startup/CPU/memory.
8. **Fleet rollout:** scrape per JVM/node, never letting multiple instances share one identity.
9. **Dashboard:** traffic/saturation/errors/latency, JVM/DB/proxy correlation.
10. **Alerting:** clear SLOs, alert windows, on-call owners, and runbooks.
11. **Observe:** measure scrape duration/series count/exporter overhead post-rollout.
12. **Rollback:** keep a fast path to remove the Java agent/config and recover Tomcat if errors occur.

A WAR reload command may not reapply JVM `-javaagent` flags; changing startup flags usually requires a **process restart** per procedure.

## 36. Production checklist

- [ ] Verified actual MBeans present for the Tomcat/JDK version; no guessing names.
- [ ] Collected JVM heap/non-heap, GC, Threading, and related metrics.
- [ ] Collected Catalina ThreadPool or Executor matching the concurrency model.
- [ ] Collected GlobalRequestProcessor request/error/bytes/processingTime.
- [ ] Understood that `errorCount` does not default to HTTP 5xx count.
- [ ] Collected Manager `activeSessions` per Context/version if needed.
- [ ] Collected JDBC pool active/idle/waiters matching the actual implementation.
- [ ] Separated counters/gauges and normalized millis/bytes/seconds.
- [ ] Handled counter resets on JVM/Connector/Context restarts.
- [ ] Did not treat average or `maxTime` as p95/p99 latency.
- [ ] Exporter rules verified from real `/metrics` output.
- [ ] Each JVM/pod is a separate scrape target.
- [ ] Labels carry no user IDs, session cookies, or query strings.
- [ ] Scrape interval, cardinality, and retention are controlled.
- [ ] Remote JMX, if enabled, uses authentication, TLS, read-only access, and network ACLs.
- [ ] Metrics endpoints bind to loopback or are protected by network/proxy controls.
- [ ] Dashboards correlate with proxy, application, database, and GC logs.
- [ ] Alerts use multiple signals, time windows, and runbooks.
- [ ] Monitoring agent tested in staging with a rollback path for startup failures.

## 37. Self-check questions

1. What are JMX, MBean, MBeanServer, and ObjectName?
2. How do `java.lang:type=Memory` and `Catalina:type=ThreadPool,*` MBeans differ?
3. Why can't you hardcode `http-nio-8080` for every Tomcat instance?
4. Is `currentThreadsBusy` a gauge or a counter?
5. How do you compute requests/s from two `requestCount` readings 30 seconds apart?
6. Why must counter resets be handled when Tomcat restarts?
7. Does `errorCount` always equal HTTP 5xx count?
8. Why is `processingTime / requestCount` not p95/p99?
9. Does `activeSessions` equal the number of concurrently logged-in users?
10. How can parallel deployment affect session MBeans?
11. With a shared Executor, which metrics must be inspected in addition to the Connector ThreadPool?
12. Why can the RMI registry port connect while remote JMX still times out?
13. Why should unauthenticated remote JMX never be enabled on the Internet?
14. How does the JMX Exporter Java agent avoid needing remote JMX RMI?
15. If an exporter binds `127.0.0.1`, can Prometheus on another node scrape that address directly?
16. How do you prevent a random LB scrape target from mixing metrics from multiple JVMs?
17. Which metric labels cause high cardinality and data leaks?
18. Which metrics help distinguish thread saturation from an exhausted DB connection pool?
19. Why must busy ratio alerts be calibrated to the Executor/SLO?
20. Why should Tomcat dashboards combine proxy, app, and DB metrics?

## 38. Conclusion

**JMX is a core foundation for observing Tomcat**, providing MBeans for HTTP Connectors, request processors, threads/Executors, Session Managers, JDBC pools, and JVM heap/GC. To use it properly in production, you must **verify actual ObjectNames and attributes**, distinguish **counters from gauges**, compute rates, understand units, and handle resets across restarts/redeploys. JMX data helps spot thread busyness, rising errors, or memory pressure, yet **it does not replace p95/p99 application latency, tracing, access logs, or database metrics**. The **JMX Exporter** Java agent enables time-series collection usually without exposing remote RMI; both the JMX control plane and the metrics HTTP endpoint must still be protected with least privilege and network isolation. Combining per-JVM scraping, multi-signal dashboards, runbook-backed alerts, and staging verification enables safer, evidence-based Apache Tomcat operations.
