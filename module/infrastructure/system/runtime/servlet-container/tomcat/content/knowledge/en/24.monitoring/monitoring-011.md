# Dashboards Combining Proxy, Tomcat, Application, and Database

A Java web system can receive plenty of requests while users still experience slowness, even though Tomcat's CPU chart looks low. The cause may sit in Nginx waiting on upstream, Servlet threads holding onto the connection pool, excessive application retries, or PostgreSQL lock contention. Conversely, Tomcat may report high connection counts while the database sits completely healthy because clients keep HTTP keep-alive sockets open. **A single-layer dashboard rarely suffices to pinpoint an end-to-end bottleneck.**

A multi-layer dashboard brings together data from **proxy/load balancer → Tomcat Connector and JVM → Java application → JDBC pool and database**, plotting signals on a unified timeline with consistent labels for service, environment, version, node, and route. The goal is not merely displaying lots of charts, but rapidly answering operational questions: *How severely are users impacted? Did errors happen before or after Tomcat? Which component is saturated? Was a recent deployment involved? What safe action should we take?*

This lesson belongs to the **Monitoring** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, supporting architecture and operations of Apache Tomcat as a servlet container for Java web apps—from Connectors, Servlet lifecycles, classloaders, WARs, sessions, and JNDI to TLS, logging, performance, and production troubleshooting. Content focuses on signal selection, reference Prometheus/Grafana dashboard design, linking four layers with logs/traces, impact-based alerting, and verifying data before making production decisions.

## 1. Dashboard goals and scope

Suppose the Inventory service has this topology:

~~~mermaid
flowchart LR
    C[Browser / API Client] --> LB[Edge LB]
    LB --> P[Nginx proxy]
    P --> T1[Tomcat node A]
    P --> T2[Tomcat node B]
    T1 --> A[Inventory WAR]
    T2 --> A
    A --> Pool[JDBC pool]
    Pool --> DB[(PostgreSQL)]
~~~

This diagram omits other dependencies like Redis, message brokers, outbound HTTP, DNS, and TLS termination. If your workload relies on those components, include them on the dashboard whenever they can introduce latency or errors. Some nodes also run separate WARs and separate pools rather than sharing one single app or pool in memory as the diagram simplifies.

### 1.1. Four questions in priority order

1. **Impact:** how many requests fail, how many users are affected, and does p95/p99 latency breach SLO?
2. **Location:** are errors occurring at the edge/proxy, before the Servlet, inside the app, acquiring a JDBC `Connection`, or inside the database?
3. **Cause:** is there CPU/thread/connection/pool saturation, slow queries, lock contention, GC pauses, upstream timeouts, or a fresh deployment?
4. **Action:** keep investigating, shed/limit traffic, roll back a release, tune connection pools, remediate the database, or shift traffic to healthy nodes?

A good dashboard guides operators down this sequence rather than forcing them to hunt ad-hoc across hundreds of charts.

### 1.2. Two classes of dashboard consumers

| Viewer | Primary question | Display priority |
|---|---|---|
| On-call / Incident Commander | Is there a real incident? What is severity and blast radius? | SLOs, traffic, errors, p95/p99, recent changes |
| SRE / Platform | Which node/proxy/Tomcat is bottlenecked? | Busy threads, connections, JVM, queues, exporter health |
| Application engineer | Which endpoint or release causes errors? | Route/method/status, exceptions, app timing, outbound calls |
| Database engineer | Is the database or connection pool saturated? | Active sessions, locks, query latency, connection waits, disk/WAL |

An overview dashboard need not cram every detail onto one screen. Typically maintain a shared **Service Overview** paired with drill-down pages for Proxy, Tomcat/JVM, Application, Database, and Deployment.

## 2. Data collection architecture

A common setup:

~~~mermaid
flowchart TB
    PX[Nginx stub_status / LB API] --> PE[Proxy Exporter]
    JMX[Tomcat/JVM MBeans] --> JE[JMX Exporter]
    APP[Inventory app metrics endpoint] --> AM[Application Exporter / Micrometer]
    PG[(PostgreSQL statistics views)] --> PGE[Postgres Exporter]
    PE --> PR[Prometheus / metrics backend]
    JE --> PR
    AM --> PR
    PGE --> PR
    PR --> GF[Grafana Dashboards]
    PR --> AL[Alerting rules / Alertmanager]
    L[Proxy/Tomcat/Application logs] --> LOG[Log backend]
    TR[Distributed traces] --> TRACE[Tracing backend]
    GF -. drill-down .-> LOG
    GF -. drill-down .-> TRACE
~~~

Prometheus typically **scrapes** HTTP metrics endpoints periodically. An exporter reads a source exposing another interface (like JMX or `pg_stat_database`) and translates it into named, typed, labeled metrics. Exporters never speed up database queries or protect Tomcat from overload by themselves.

### 2.1. Who supplies data at each layer?

| Layer | Data source | Common collection method | Key limitations |
|---|---|---|---|
| Nginx OSS Proxy | `stub_status` | NGINX Prometheus Exporter | Mostly connection/request counters; lacks per-route p95 latency/status |
| Nginx Plus / Ingress | Plus API, controller metrics, proxy logs | Exporter/Ingress instrumentation | Metric names and granularity depend on product |
| HAProxy / LB | HAProxy stats, cloud LB metrics | Native endpoint, exporter, vendor integration | Counters/statuses and histograms vary across vendors |
| Tomcat | Catalina JMX MBeans | Prometheus JMX Exporter Java agent | Metric names governed by exporter rules |
| JVM | Memory/GC/thread/class metrics | JMX Exporter, JVM runtime instrumentation | JMX heap/GC does not replace OS/container metrics |
| Application | Timers, counters, histograms | Micrometer, OpenTelemetry, or custom endpoint | Must instrument routes/operations intentionally |
| JDBC pool | Pool MBeans or framework metrics | JMX exporter/Micrometer | Pool active != PostgreSQL active sessions at all times |
| PostgreSQL | Statistics views | `postgres_exporter` or DB monitoring | Lacks per-HTTP-endpoint query traces/latency by itself |
| OS/container | CPU, memory, I/O, network | `node_exporter`, cAdvisor, runtime metrics | Must distinguish container limits from host capacity |

Never assume metric names from an Internet dashboard template match your running exporter version. Inspect the live endpoint first to verify exact metric names, types, and labels; official docs for each version are the authoritative source.

### 2.2. What each observability stream solves

**Metrics** reveal trends and incident magnitude. **Logs** capture specific events and exceptions. **Traces** reveal spans/hops of a single request. **Health checks** decide whether a node should receive traffic. They complement one another:

- Dashboards show rising p99 and pool pending counts.
- Traces show most latency sits in JDBC acquisition.
- Logs show request IDs tied to pool timeouts.
- DB metrics show active sessions and lock waits.

Never cram request IDs, SQL text, or stack traces into time-series labels just to make dashboards “complete”; high-variance data belongs in access-controlled logs and traces.

## 3. RED, USE, and Golden Signals

### 3.1. RED for service-level traffic

RED = **Rate, Errors, Duration**:

| Signal | Example | Answers |
|---|---|---|
| Rate | Requests/second on API `/orders` | How much traffic is being served? |
| Errors | Failing request ratio per SLI definition | How many errors do customers hit? |
| Duration | p50, p95, p99 latency | How long are users waiting? |

This typically sits at the top row of the dashboard alongside deploy/canary indicators and version traffic splits. Compute metrics over the **exact same eligible request population** so error ratios remain valid.

### 3.2. USE for resources

USE = **Utilization, Saturation, Errors**:

| Resource | Utilization | Saturation | Errors |
|---|---|---|---|
| Tomcat worker threads | Busy/available threads | Requests waiting in executor or queue | Thread pool rejections/timeouts, if exposed |
| Tomcat connections | Active/max connections | Backlog/accept pressure if measured | Connection resets/timeouts |
| JVM heap | Used/max or vs. committed | GC pressure/allocation rate | OOM, GC overhead |
| JDBC pool | Active/max connections | Pending/waiting borrowers | Acquire timeouts |
| PostgreSQL | DB CPU, active connections | Locks, long queries, I/O queues | Deadlocks, failed queries |
| Disk | Space/throughput utilization | I/O queue/latency | I/O errors, out-of-space |

Never assume “low CPU means plenty of capacity”. Threads stalled on network or DB locks keep CPU low while request latency skyrockets.

### 3.3. Golden Signals

The four Golden Signals are **latency, traffic, errors, and saturation**. RED reads naturally at the HTTP service level, while USE fits infrastructure components. On a multi-layer dashboard, combine both to trace **customer impact → resource pressure**, avoiding isolated single-number judgments.

## 4. Designing SLIs and SLOs before picking panels

An SLI (Service Level Indicator) measures service quality. An SLO (Service Level Objective) sets the SLI target over a defined time window.

### 4.1. Example for the Inventory service

An **illustrative** model, not a standard imposed on every company:

| SLI | Proposed definition | Example SLO |
|---|---|---|
| Read API availability | `1 - bad/eligible requests` | 99.9% over 28 days |
| Read API latency | Eligible requests finishing within 500 ms | >= 95% over 28 days |
| Order creation latency | Valid requests finishing under 2 s | >= 99% over 28 days |
| Upload availability | Zero server errors on contract-valid uploads | Tailored to product needs |

Explicitly define **eligible requests**: do you exclude health checks, bot traffic, client-bad 4xx, or client-aborted timeouts? Separate system 5xx from intentional `429` rate limits and `499` client disconnects (logged separately by Nginx). A flawed definition leaves dashboards green while real customers suffer.

### 4.2. Error budgets and burn rate

For a 99.9% availability SLO, the allowed error ratio over the window is **0.1% = 0.001** of eligible requests. If the current error ratio is 1%, burn rate is roughly:

~~~text
burn rate = current error ratio / allowed error ratio
          = 0.01 / 0.001
          = 10
~~~

Burn rate 10 means the error budget is burning roughly 10x faster than the sustainable target pace—it does **not** claim the 28-day SLO is already breached. For reliable alerting, inspect short and long windows together, request volumes, traffic shifts, and missing-data behavior.

### 4.3. Dashboards must reflect user impact, not just infrastructure

Tomcat `busyThreads=90%` alone should not wake on-call if p95 latency and error rates remain normal—traffic may just be a brief spike. Conversely, surging 5xx while CPU stays low demands immediate response because the database may be locked or the proxy cannot reach the backend.

Separate **customer-impact alerts** (pages) from **capacity/diagnostic alerts** (tickets/warnings) with clear runbooks and ownership.

## 5. Labels, units, and comparability

Layers can only be compared when metrics share consistent identity. Requests/second from Nginx, Tomcat, and a framework may be sampled at slightly different moments, cover different request sets, and count retries differently. Similar names do not guarantee identical quantities.

### 5.1. Minimum label set

Example metadata normalization:

| Label | Example | Meaning |
|---|---|---|
| `service` | `inventory` | Logical service name |
| `environment` | `production` | Environment |
| `cluster` | `hcm-prod` | Deployment cluster |
| `layer` | `proxy`, `tomcat`, `application`, `database` | Telemetry layer |
| `instance` | `10.0.10.21:9404` | Scrape endpoint; distinct from HTTP node name |
| `node` | `inventory-01` | Node identity when provided |
| `version` | `2.4.0` | Artifact version; only from trusted source |
| `route` | `/api/orders/{id}` | Finite-cardinality route template |
| `method` | `GET` | HTTP method |
| `status` or `status_class` | `200` or `2xx` | Response outcome |

Not every metric needs every label. PostgreSQL metrics carry database/instance, Tomcat metrics carry Connector/Host when relevant, and HTTP traffic carries post-routing templates. Standardizing core label names enables shared service/environment/cluster filters across dashboard rows.

### 5.2. Avoiding cardinality explosion

Every distinct label combination spawns a time series. Example:

~~~text
100 routes × 5 methods × 5 status classes × 30 instances
  = 75,000 series before counting histogram buckets and extra labels
~~~

With 20 histogram buckets, series for one measurement group can expand into hundreds of thousands or more depending on bucket layout and `_count`/`_sum` series. You do not need every label on every bucket to build great dashboards.

Labels you **should avoid** in metrics:

- Request IDs, trace IDs, session IDs.
- User IDs, emails, individual client IPs.
- Raw URLs like `/orders/123456`, query strings, or SQL text.
- Exception messages containing dynamic data details.
- Business object IDs spanning millions of values.

Replace concrete URLs with route templates like `/orders/{id}`, group status codes into classes where appropriate, and audit active series counts after every instrumentation change.

### 5.3. Units must be declared explicitly

| Quantity | Recommended unit in metrics | Grafana display |
|---|---|---|
| Duration | Seconds | ms or s per panel |
| Bytes | Bytes | MiB/GiB for memory and disk |
| Request rate | Requests/second | req/s |
| Error ratio | 0–1 | Percent |
| CPU usage | CPU seconds/second or cores per metric | Cores or normalized percent |
| Connection/thread/session counts | Count | Integer |

Never multiply a metric ending in `_seconds` by 1,000 inside an expression while leaving the panel unit set to seconds. Similarly, never scale JVM used bytes manually when Grafana's unit is already `bytes`.

### 5.4. Time alignment and scrape intervals

If the proxy is scraped every 15s, Tomcat every 30s, and the database every 60s, a 10-second spike may appear in only some panels. That does not prove other layers were unaffected; account for sampling resolution.

Pick scrape intervals by volatility, cost, and diagnostic needs, e.g.:

- Proxy/Tomcat/JVM/app: 15–30 seconds for fast-moving workloads.
- Database: 15–60 seconds depending on exporter query cost and DB headroom.
- Tracing/logs: near-real-time event streams per ingestion pipeline.

These are design examples, not universal optimal numbers. Regardless of interval, synchronize clocks (NTP), align timezones, and account for ingestion lag when comparing across layers during an incident.

## 6. Proxy/LB metrics: knowing where traffic gets blocked

### 6.1. NGINX OSS `stub_status`

Open-source NGINX exposes basic connection/request counters via `ngx_http_stub_status_module`. Example internal endpoint:

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /stub_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

This is an **illustrative** setup when a co-located exporter reaches loopback. If the exporter runs in another container, bind an appropriate management interface/network with firewall rules rather than blindly copying `127.0.0.1` across topologies. Some distributions/builds also do not enable `stub_status` by default.

NGINX Prometheus Exporter scrapes this endpoint and exposes metrics such as:

| NGINX OSS exporter metric | Meaning |
|---|---|
| `nginx_up` | Whether the exporter successfully polled NGINX status |
| `nginx_connections_active` | Active client connections |
| `nginx_connections_reading` | Connections currently reading request headers |
| `nginx_connections_writing` | Connections currently writing responses |
| `nginx_connections_waiting` | Idle keep-alive client connections |
| `nginx_connections_accepted` | Total accepted connections |
| `nginx_connections_handled` | Total handled connections |
| `nginx_http_requests_total` | Total HTTP requests per `stub_status` |

These reflect current NGINX Prometheus Exporter conventions, yet verify exact output on your version. Counters will not match app request counts one-to-one when NGINX handles health checks, HTTP/2 multiplexing, proxy retries, or pre-backend rejections.

### 6.2. Blind spots of NGINX OSS `stub_status`

`stub_status` **does not** natively provide everything you often want to chart:

- Per-route HTTP status breakdowns (`2xx`/`4xx`/`5xx`).
- p50/p95/p99 upstream response latency.
- Per-backend node status or causes of `502`/`504`.
- Per-route request/response bytes.
- Per-hostname TLS handshake errors.

For those panels, add log-pipeline access-log metrics, Ingress controller instrumentation, NGINX Plus API, or supplemental telemetry. Never point a “Nginx 5xx” panel at `nginx_http_requests_total` assuming it carries a `status` label.

### 6.3. NGINX Plus, HAProxy, and cloud LBs

With HAProxy, use its stats/metrics endpoint or matching exporter. With NGINX Plus, its API provides richer telemetry than `stub_status`. Cloud LBs expose metrics like request counts, backend latency, 4xx/5xx, healthy targets, and connect errors, though names and semantics vary by provider.

Overview dashboards should standardize **logical signals**:

~~~text
edge_requests_per_second
edge_server_error_ratio
proxy_upstream_error_ratio
proxy_upstream_p95_seconds
backend_healthy_targets
proxy_active_connections
~~~

These names represent a **desired logical signal model**, not guaranteed Prometheus metrics. Map each to real metrics from your LB/Ingress/log collector before writing PromQL.

### 6.4. Catching failures blocked before Tomcat

A 60 MiB file upload can be rejected by Nginx with `413` due to `client_max_body_size`, never reaching Tomcat. Then:

- Edge/proxy request counters increment.
- Application request counters stay flat.
- Tomcat busy threads barely move.
- Database metrics stay flat.

That makes **edge status vs. application status** charts essential. Watching only app 5xx completely misses proxy-layer `413`/`429`/`502` errors.

### 6.5. Separating frontend 5xx from upstream 5xx

A proxy `502` can stem from failed Tomcat connections, malformed response headers, or backend resets—with zero `502` emitted by the app itself. Conversely, a Servlet returning `503` passes through Nginx and is recorded as `upstream_status=503`.

To diagnose cleanly, measure separately:

- Client-facing response status at edge/proxy.
- Upstream status received by the proxy, if available.
- Tomcat/application response status.
- Upstream connection reset/timeout reasons or counters.

Never add all three 5xx counts into “total customer errors” because **one request can appear in multiple layers**. Pick one canonical SLI measurement point (edge or app) matching your product contract.

## 7. Tomcat metrics via JMX

Tomcat exposes MBeans in the `Catalina` domain—such as `ThreadPool`, `GlobalRequestProcessor`, and `Manager`. JMX provides insight into HTTP processing, lifecycles, sessions, and runtime stats. Exact MBean names and attributes depend on Connector, Host/Context, Tomcat version, and exporter.

### 7.1. Key MBean groups

| MBean / conceptual group | Attributes to watch |
|---|---|
| `Catalina:type=ThreadPool,...` | `currentThreadsBusy`, `currentThreadCount`, `maxThreads`, and relevant connection attributes |
| `Catalina:type=GlobalRequestProcessor,...` | `requestCount`, `errorCount`, `bytesReceived`, `bytesSent`, `processingTime`, `maxTime` |
| `Catalina:type=Manager,...` | `activeSessions`, `expiredSessions`, and per-Context session stats |
| `java.lang:type=Memory` | Heap/non-heap used, committed, max |
| `java.lang:type=GarbageCollector,...` | Collection counts, collection times, or matching GC telemetry |
| `java.lang:type=Threading` | Live thread count, daemon threads, peak thread count |

A Connector's full ObjectName might include `name="http-nio-8080"` or another identifier; verify attributes using a JMX browser or live exporter output. **Do not assume every attribute exists on every Connector or Executor.** With shared Executors or virtual threads, interpret busy/max threads according to the actual runtime model.

### 7.2. Thread pool utilization

A reference panel can plot:

~~~text
Busy thread ratio =
  currentThreadsBusy / maxThreads
~~~

This works for traditional thread pools with matching MBeans/attributes. It does not measure requests waiting in the accept backlog, SQL query latency, or DB pool concurrency limits. When multiple Connectors share an Executor, measure the pool owning the worker threads rather than dividing busy count by an overridden Connector `maxThreads`.

### 7.3. GlobalRequestProcessor

This group typically exposes counters such as:

- `requestCount`: total requests processed within the processor's scope.
- `errorCount`: errors as counted by Tomcat for that processor.
- `processingTime`: cumulative processing duration in the MBean's unit.
- `bytesReceived`/`bytesSent`: total bytes recorded.
- `maxTime`: single longest processing duration recorded in scope.

**Never** treat `maxTime` as p99 latency. It is a historical maximum for that processor MBean, not a distribution. Likewise, mean from `processingTime/requestCount` hides tail latency. Route-level p95/p99 requires histograms or traces from the app or proxy.

When exporting these attributes to Prometheus, verify counter/gauge types and units. Several JMX attributes use milliseconds whereas Prometheus conventions prefer seconds; configure exporter scaling rules if naming metrics `_seconds`.

### 7.4. Tomcat sessions

Session Manager MBeans report `activeSessions`, expired counts, and related stats. These help apps relying on `HttpSession`, yet **`activeSessions` is neither active users nor request concurrency**. One user can hold multiple sessions, sessions sit idle, and stateless/JWT APIs barely create `HttpSession`s.

With session replication/clustering, add replication or sticky-session metrics matching your architecture. Never alert “all users logged out” just because `activeSessions` stays low after shipping a stateless app.

### 7.5. Previewing MBeans safely

In authorized environments, operators can use local JConsole/VisualVM/JMX tools under appropriate OS permissions, or secured MBean inspection. Tomcat's Manager JMX Proxy Servlet is a **sensitive management interface**; never expose it publicly just to feed Grafana.

For continuous collection, use an in-JVM Java agent exporter or internal collector with proper authentication and network isolation instead of opening uncontrolled remote JMX RMI.

## 8. JMX Exporter Java agent and metric naming reality

Prometheus does not natively scrape raw JMX attributes. The Prometheus JMX Exporter runs as a **Java agent** inside Tomcat's JVM, reads local MBeans, and serves an HTTP `/metrics` endpoint for Prometheus.

### 8.1. Reference startup pattern

Assuming you downloaded the verified exporter JAR per dependency policy and prepared its config:

~~~text
-javaagent:/opt/monitoring/jmx_prometheus_javaagent.jar=9404:/etc/monitoring/tomcat-jmx.yml
~~~

This is an **illustrative syntax example**, using placeholder names to avoid locking to one version. Verify exact `javaagent` syntax, file paths, and security flags for your JMX Exporter release. Configure the JVM option in Tomcat's real launch mechanism (systemd, service wrapper, container entrypoint, or `setenv`), which usually requires a JVM restart.

### 8.2. Exporter config should whitelist useful objects

A condensed example showing attribute whitelisting, not a full Tomcat mapping table:

~~~yaml
# tomcat-jmx.yml - structural illustration.
startDelaySeconds: 0
lowercaseOutputName: true
lowercaseOutputLabelNames: true

rules:
  # Each ObjectName/attribute pattern must be verified
  # against your exact exporter and Tomcat versions.
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>Used'
    name: demo_jvm_heap_used_bytes
    type: GAUGE
~~~

This example rule illustrates direction and **is not guaranteed to match MBeans in every version**; JMX Exporter pattern syntax reflects how it formats MBean/CompositeData names—inspect live output and official docs for your release. In production, start from an organization-tested ruleset, keep metric names/units stable across upgrades, and avoid wildcards scraping every MBean.

If unsure whether a rule matches, inspect `/metrics` in staging to verify the time series exists; never see `up=1` and assume all Tomcat MBeans are exporting.

### 8.3. Never expose the exporter to the Internet

Metrics endpoints leak hostnames, runtime versions, class lists, memory, threads, database pools, and operational state. Protect them with network policies, interface/port binding, authentication, or TLS at collectors/proxies when needed. Never open remote JMX RMI if an in-process Java agent covers metrics collection.

If the exporter opens an HTTP listener inside the JVM, also assess its footprint, scrape rate limits, and behavior when collectors stall. A slow exporter scrape should never block business requests.

### 8.4. Distinguishing exporter health signals

- Prometheus `up=1` only proves the scrape HTTP endpoint answered per Prometheus rules.
- Dedicated exporter metrics can show whether the exporter successfully read its target source.
- For Nginx exporter, `nginx_up=1` shows `stub_status` succeeded.
- For DB exporter, `pg_up=1` (when provided) indicates PostgreSQL connectivity/collection per version semantics.
- Business health/readiness requires separate checks; a successful Prometheus scrape **never** proves `/checkout` works.

## 9. JVM and Tomcat node resources

A healthy Tomcat node needs sufficient worker threads plus heap, native memory, CPU, network, and file descriptors.

### 9.1. JVM heap and GC

Key panels:

- Heap used/committed/max, ideally broken down by memory pool/generation if exported.
- Allocation rate and GC counts, pause times, or duration histograms when available.
- Live threads, thread states, deadlock alerts.
- Class loading/unloading and metaspace usage.
- Process uptime and restarts over a window.

High heap used with steady GC does not prove a memory leak. Watch **post-GC trends, allocations, pauses, and OOMs** alongside container memory limits. Do not judge memory pressure solely from heap max, since the JVM also allocates metaspace, thread stacks, direct buffers, and native memory.

### 9.2. OS/container saturation

| Resource | Required metrics | Symptoms |
|---|---|---|
| CPU | CPU usage/quotas/throttling | Latency climbs alongside CPU throttling or run queues |
| Memory | RSS/container working set, limits, OOM kills | Pod restarts or JVM killed |
| Disk | Free space, inodes, write latency | Access/log/temp files fail |
| Network | RX/TX, drops, errors, connection resets | `502`s, handshake failures, retransmits |
| File descriptors | Open FDs/max FDs | Cannot accept new sockets, file open errors |

In Kubernetes, CPU throttling occurs when hitting container quotas even while host CPU sits idle. 20% node CPU does not mean a Tomcat Pod has 80% CPU budget left. Always read container cgroup metrics and actual limits.

### 9.3. `WAITING` threads are not automatically an incident

The JVM normally holds many threads in `WAITING`/`TIMED_WAITING` as idle pool workers. To spot thread starvation, correlate:

- Tomcat busy threads and request concurrency.
- Per-route p95/p99 latency.
- Timely thread dumps.
- JDBC acquire waits, downstream HTTP latency, lock contention.

Never alert merely because total live JVM threads cross an unsized static number.

### 9.4. Virtual threads require different interpretation

When Tomcat uses virtual threads on a supported JDK, virtual thread counts can run high while platform thread pool MBeans no longer reflect request concurrency the same way one-thread-per-request did. Monitor **in-flight requests, queuing, CPU, downstream pool saturation, and virtual-thread diagnostics** instead.

Never carry traditional `busy/maxThreads` alerts unaltered onto workloads migrated to virtual threads.

## 10. Application instrumentation: measuring what users experience

Tomcat JMX sees Connector request totals and thread usage, yet cannot tell which endpoint slowed down in which business method. Application-layer instrumentation provides routes, statuses, exceptions, dependencies, and business outcomes.

### 10.1. Minimum metric groups

| Application signal | Metric type | Recommended labels |
|---|---|---|
| HTTP requests | Counter | `service`, `environment`, `route`, `method`, `status` |
| HTTP duration | Histogram or timer | `service`, `environment`, `route`, `method`, `outcome` |
| In-flight HTTP requests | Gauge | `service`, `node`, coarse route group if needed |
| Outbound HTTP calls | Counter/histogram | `dependency`, `operation`, `status`/`outcome` |
| Retry attempts | Counter | `dependency`, small `reason` enum |
| Queue depth/pending jobs | Gauge | `queue`/`job_type` |
| Business outcomes | Counter | `operation`, `outcome`; never user ID |
| Exceptions | Counter | Bounded exception category, never exception message |

For Inventory: `/api/orders/{id}`, `/api/upload`, and `/api/items` need separate latency distributions. Never lump large file uploads and 30 ms lookup APIs into a single aggregate p95—it masks regressions in both.

### 10.2. Example custom-defined metric contract

For hands-on examples, suppose the application **instruments itself** with these metrics:

~~~text
inventory_http_requests_total
inventory_http_request_duration_seconds_bucket
inventory_http_request_duration_seconds_sum
inventory_http_request_duration_seconds_count
inventory_http_inflight_requests
inventory_outbound_requests_total
inventory_business_operations_total
~~~

These are **hypothetical contract names defined for this lesson**, not metrics automatically emitted when dropping a WAR into Tomcat. Micrometer or OpenTelemetry frameworks use different names—like `http_server_requests_seconds_*` when histogram export is enabled, with tags like `uri`, `method`, `status`, `outcome`. Always map PromQL examples to the actual names exported in your environment.

### 10.3. Instrumenting with Micrometer (example)

Assuming a Micrometer registry exists, Java code timing a business operation:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class OrderService {
    private final Timer orderTimer;

    public OrderService(MeterRegistry registry) {
        this.orderTimer = Timer.builder("inventory.order.process")
                .description("Order processing duration")
                .tag("operation", "create")
                .register(registry);
    }

    public void createOrder() {
        orderTimer.record(() -> {
            // Invoke real business logic; minimal illustration.
            process();
        });
    }

    private void process() {
        // ...
    }
}
~~~

Final Prometheus names and labels depend on registry conventions and histogram settings. Timers emit count/sum by default; to compute p95/p99 via `histogram_quantile` in Prometheus, **enable appropriate buckets** or use native histograms with matching queries. Never pull p95 directly from a counter or timer sum/count alone.

### 10.4. Choosing histogram buckets around SLOs

For an API targeting under 500 ms, cluster buckets around 100, 250, 500, 750 ms plus wider tail buckets. Large uploads need a different bucket layout.

Hypothetical boundaries (in seconds):

~~~text
0.05, 0.1, 0.25, 0.5, 0.75, 1, 2, 5, +Inf
~~~

Classic histogram buckets are cumulative, so `le="0.5"` counts every observation `<= 0.5 s`. Buckets are not exact raw events; arbitrary percentiles cannot be interpolated perfectly. Because `buckets × labels` multiplies cardinality, design around SLOs and actual queries.

### 10.5. Server latency vs. client-facing latency

The app may time requests only from filter/handler entry until response generation, excluding time spent uploading to Nginx or downloading slowly to clients. Proxy client-facing durations can be much larger. Compare the two charts only when measurement points and buffering/streaming behavior are clearly documented.

A request aborted by the proxy with `504` may still run to completion inside the app and log business success. Dashboards must display both **client-facing errors** and **backend processing outcomes** to expose that divergence.

### 10.6. Application metrics do not replace audit logs

`inventory_business_operations_total{operation="order", outcome="success"}` shows order throughput trends. It should never carry `orderId`/`userId` and cannot serve as a transaction ledger. Durable audit/event stores remain the source of truth for per-transaction lookup.

## 11. JDBC connection pool: the layer often confused with Tomcat

Tomcat can expose a JNDI `DataSource`, while actual pooling is managed by DBCP 2, Tomcat JDBC Pool, HikariCP, or a framework pool. Each implementation exposes different MBeans and metric names.

### 11.1. Signals to inspect

| Logical metric | Type | Meaning |
|---|---|---|
| Active connections | Gauge | Connections currently borrowed from the pool |
| Idle connections | Gauge | Connections idle inside the pool |
| Max pool size | Gauge/config | Configured ceiling |
| Pending acquisition | Gauge | Callers waiting to borrow a connection |
| Acquisition duration | Histogram/timer | Time taken to obtain a connection |
| Acquisition timeouts | Counter | Failed borrows due to timeout |
| Connection lifetime/validation failures | Counter/timer | Stale connections or backend connect errors |
| Leak detector warnings | Logs/metrics if supported | Connections held too long or suspected leaks |

**Active/max near 100% plus rising pending counts** indicate pool saturation. However, high active connections do not always mean a leak: legitimate concurrency, slow queries, or long transactions also hold slots.

### 11.2. Match telemetry to your pool implementation

- DBCP 2: read matching pool MBeans and attributes per Tomcat config/factory.
- Tomcat JDBC Pool: pool JMX attributes when enabled.
- HikariCP: Micrometer/`MetricsTracker` or MBeans when configured.

Never look for `hikaricp_connections_active` in an app running Tomcat DBCP 2. Verify the `factory` class in JNDI/`Resource` or app config, how many pools exist, and where each initializes.

### 11.3. Aggregating across nodes properly

Suppose 3 pods each cap pool size at 20. Total capacity 60 is only the theoretical sum of those 3 pools—the database also serves other clients. If pod 1 sits at `20/20` active while pods 2 and 3 sit at `2/20`, a cluster average `24/60 = 40%` **hides the outage on pod 1**.

Include:

- Total active and pending across the service.
- **Max per-pod utilization**.
- A top-N table of pods with pool pending/acquire timeouts.
- Cluster total pool ceiling compared against DB `max_connections`.

Never display only cluster averages.

### 11.4. Pool borrow time vs. SQL execution time

A request can stall like this:

~~~text
HTTP request start
  -> 350 ms waiting on DataSource.getConnection()
  -> 40 ms SQL query
  -> 10 ms response mapping
HTTP response
~~~

Here SQL execution took only 40 ms out of 400 ms total; looking solely at DB query latency makes the database look innocent. Traces and pool acquire timers reveal 350 ms went to pool wait—caused by high concurrency, other slow queries holding connections, transaction leaks, or an undersized pool.

### 11.5. Do not increase pool size reflexively

Raising `maxTotal` from 20 to 100 across 10 nodes allows up to 1,000 connections from one service onto the DB, multiplying lock contention, memory usage, and connection overhead and making everything worse. First check:

1. Request concurrency and workload.
2. Per-pod active/pending/acquire timeouts.
3. DB active sessions, long transactions, and lock waits.
4. DB `max_connections`, CPU, and I/O.
5. Connection leaks and transaction timeouts.

Increase pool sizes only when capacity planning confirms the DB can handle them and tests verify real improvement.

## 12. PostgreSQL: database metrics beyond connection counts

PostgreSQL exposes statistics views such as `pg_stat_database`, `pg_stat_activity`, `pg_stat_user_tables`, `pg_stat_bgwriter`/`pg_stat_io` (version-dependent), replication views, and catalogs. The Prometheus community `postgres_exporter` queries these views via a suitably privileged DB role and exposes HTTP metrics.

### 12.1. Groups to monitor

| Group | Signals | Investigation question |
|---|---|---|
| Availability | DB reachable, scrape success | Can exporter/Prometheus query the DB? Is DB accepting apps? |
| Connections | Total sessions, active, idle, idle in transaction | Are DB connection slots left? Are transactions stuck open? |
| Throughput | Commits/rollbacks per second, rows read/modified | How is DB load changing? |
| Transactions | Long-running transactions, lock waits | Are transactions holding locks too long? |
| Locks/deadlocks | Lock conflicts, deadlock count | Are queries blocking or deadlocking? |
| Disk/I/O | Read/write latency, cache hit, WAL, checkpoints | Storage bottleneck or write spikes? |
| Replication | Replica lag, WAL generation, slot retention | Are read replicas lagging or filling disk? |
| Database size | Bytes per database/table/index | Approaching storage capacity? |

Not every metric is enabled by default in `postgres_exporter`, nor do all PostgreSQL versions share identical statistics views. Enable only needed collectors, audit query cost, and confirm live metric names before building Grafana panels.

### 12.2. Typical `postgres_exporter` metrics

Common example names (verify against version):

~~~text
pg_up
pg_stat_database_numbackends
pg_stat_database_xact_commit
pg_stat_database_xact_rollback
pg_stat_database_blks_read
pg_stat_database_blks_hit
pg_stat_database_deadlocks
~~~

`numbackends` is typically a point-in-time gauge, while `xact_commit`, `xact_rollback`, `deadlocks`, and block reads/hits act as counters depending on exporter. Labels like `datname` filter by database. Never run `rate()` on the `numbackends` gauge; read its current value for session counts.

### 12.3. Pool connections and DB connections can diverge

An app with 20 active JDBC connections can correspond to far more PostgreSQL sessions because of:

- Other instances connecting simultaneously.
- Idle pool connections kept open as DB sessions.
- Batch jobs, migration tools, or admin sessions.
- Other `DataSource`s inside the same WAR.
- Replicas, connection proxies, or PgBouncer between app and DB.

Conversely, under PgBouncer transaction pooling, many client connections multiplex onto fewer PostgreSQL backend sessions. Document real topology on dashboards rather than expecting numbers from two layers to match.

### 12.4. DB query latency needs the right source

`pg_stat_database` counters do not provide per-query execution durations. To pinpoint slow SQL, use:

- Application-side JDBC instrumentation.
- Distributed traces carrying sanitized SQL operations.
- `pg_stat_statements` or DBA-managed database monitoring.
- Database slow-query logs with proper retention and access controls.

Never place raw SQL statements or parameter values into Prometheus labels. When using `pg_stat_statements`, keep fingerprint/`queryid` queries DBA-configured and protected. Never enable full SQL + bind-parameter logging in production without security approval.

### 12.5. Never run the DB exporter as superuser by default

DB monitoring reads statistics views; create a dedicated exporter user granted minimal required roles for your version, such as `pg_monitor` when policy permits. Never grant superuser solely to populate dashboards.

Store database credentials in secret managers or secure configs—never on CLI flags, in source control, or inside Grafana text panels. Restrict network access between exporter and DB, and between Prometheus and exporter.

### 12.6. Never let exporter queries overload the database

Overly frequent scrapes, full-catalog scans, or heavy custom queries can slow down the database itself. Watch `scrape_duration`, `scrape_timeout`, query errors, permissions, response size, and label cardinality. A monitoring dashboard should never become the outage.

## 13. Wiring the Prometheus pipeline: staging config example

Suppose a staging setup has these metrics endpoints:

~~~text
10.0.10.10:9113  -> nginx exporter
10.0.10.21:9404  -> Tomcat A JMX exporter
10.0.10.22:9404  -> Tomcat B JMX exporter
10.0.10.21:9101  -> Inventory A application metrics
10.0.10.22:9101  -> Inventory B application metrics
10.0.20.10:9187  -> PostgreSQL exporter
~~~

IPs, ports, exporters, and dual metric listeners are illustrative. In real deployments, app metrics may share a port or use another path under auth/network policies; never treat sample IPs as production addresses.

### 13.1. Illustrative scrape config

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: inventory-proxy
    static_configs:
      - targets: ["10.0.10.10:9113"]
        labels:
          service: inventory
          environment: staging
          layer: proxy

  - job_name: inventory-tomcat-jmx
    static_configs:
      - targets: ["10.0.10.21:9404", "10.0.10.22:9404"]
        labels:
          service: inventory
          environment: staging
          layer: tomcat

  - job_name: inventory-application
    metrics_path: /metrics
    static_configs:
      - targets: ["10.0.10.21:9101", "10.0.10.22:9101"]
        labels:
          service: inventory
          environment: staging
          layer: application

  - job_name: inventory-postgres
    static_configs:
      - targets: ["10.0.20.10:9187"]
        labels:
          service: inventory
          environment: staging
          layer: database
~~~

This is only a `scrape_configs` skeleton: it omits production service discovery, HTTPS/auth, RBAC, relabeling, high availability, retention, and alert rules. Never expose metrics endpoints publicly. Every job retains Prometheus's built-in `job` and `instance` labels, while `service`/`environment` enable unified cross-layer filtering.

### 13.2. Verify targets before opening Grafana

Once the collector is configured, verify:

1. Targets are scraped and `up` matches each job/instance.
2. Nginx exporter reports `nginx_up` cleanly and `nginx_http_requests_total` rises with traffic.
3. JMX exporter returns required Catalina attributes, not just JVM-only metrics.
4. Application exporter includes request histogram buckets and proper labels.
5. `postgres_exporter` returns live DB stats, not only Go process metrics.
6. Scrape duration stays comfortably below scrape timeout.
7. Series count, label cardinality, and retention fit the observability budget.

Never mix staging and production inside the same aggregate panel without an `environment` filter. One staging target accidentally labeled `production` corrupts error ratios and alerts.

### 13.3. Sample metric names and portability

Subsequent queries assume an application explicitly emits:

~~~text
inventory_http_requests_total
inventory_http_request_duration_seconds_bucket
inventory_db_pool_active_connections
inventory_db_pool_max_connections
inventory_db_pool_pending_connections
inventory_db_pool_acquire_timeout_total
inventory_db_query_duration_seconds_bucket
~~~

These form an **illustrative contract that must be implemented or mapped**; they are not built-in Tomcat 10.1 metrics. Deployments using Micrometer/HikariCP see `http_server_requests_seconds_*` and `hikaricp_connections_*`; DBCP 2 with JMX Exporter emits names defined by your JMX rules. Production dashboards must bind to real live names rather than pasting template queries blindly.

## 14. Multi-layer dashboard layout

A service overview should arrange signals in priority order:

~~~text
╔══════════════════════════════════════════════════════════════╗
║ SERVICE INVENTORY       environment  cluster  version  node  ║
╠══════════════════════════════════════════════════════════════╣
║ SLO availability   Error budget burn   Traffic RPS   p95/p99 ║
╠══════════════════════════════════════════════════════════════╣
║ PROXY / LB: edge 5xx, 413/429, upstream 502/504, connect,    ║
║ active connections, healthy backends                         ║
╠══════════════════════════════════════════════════════════════╣
║ TOMCAT / JVM: request rate, busy threads, active connections,║
║ heap/GC, restarts, pod CPU throttling                        ║
╠══════════════════════════════════════════════════════════════╣
║ APPLICATION: route RPS, errors, p95/p99, in-flight, retries   ║
╠══════════════════════════════════════════════════════════════╣
║ JDBC / DATABASE: pool active/pending, acquire latency,       ║
║ DB sessions, locks, query latency, disk and replication       ║
╠══════════════════════════════════════════════════════════════╣
║ Deploy markers | Relevant alerts | Links to logs/traces      ║
╚══════════════════════════════════════════════════════════════╝
~~~

This is a **conceptual layout**, not a rule forcing all panels into one unscrollable viewport. When dense, group into collapsible rows with drill-downs. Pick Grafana default time ranges matching use cases (e.g., 1h for incidents, 24h for trends, 28d for SLOs) and keep compared panels aligned on the same range.

### 14.1. “Customer impact” row

Prioritize:

- Current availability SLI vs. SLO target.
- Requests/second.
- 5xx error rate and absolute error count.
- p50/p95/p99 latency across key routes.
- Remaining error budget or burn rate with explicit semantics.
- Version traffic split during canaries.

Never show green when metrics have no data. **No data** panels must look visibly distinct from healthy states.

### 14.2. Proxy row

Plot client-facing statuses separately from upstream statuses; include Nginx active/reading/writing/waiting connections if available. Add healthy backend target counts and upstream latency when supported. With standalone Nginx OSS `stub_status`, per-route 5xx is absent—add log-based metrics or ingress telemetry.

### 14.3. Tomcat and JVM row

Broken down by Connector, node, and version:

- Busy vs. max threads on the actual active pool.
- Request rate and errors from `GlobalRequestProcessor` with converted units.
- Active connections, memory/heap, and GC pauses.
- Restarts/uptime and resource limits.

When one node saturates while cluster average stays low, **max per-node utilization** or top-N panels expose load skew immediately.

### 14.4. Application row

Sliced by SLO-covered route/operation:

- Histogram-based latency distribution.
- Request concurrency and errors.
- Outbound dependency calls and retries.
- Business operation success/failure.

Never include individual IDs in route labels, and never display raw SQL/exception text containing PII in charts.

### 14.5. Database row

Place app-side pool metrics on the left and database metrics on the right along a shared time axis. Seeing pool pending jump alongside DB lock waits right after a deploy speeds up triage immediately. High DB session counts paired with high idle pool connections may simply indicate normal connection pooling.

### 14.6. Drill-downs and ownership

Every panel should clarify:

- Units and metric definitions.
- Data source and refresh interval.
- Owning team and dashboard/runbook links.
- Deep links to logs/traces carrying matching time range, service, node, and route.
- Annotations for deploys, config changes, failovers, and incidents.

Avoid “dashboard graveyards”: hundreds of unowned panels querying renamed metrics returning `No data` without runbooks.

## 15. PromQL: computing RPS, errors, p95, saturation, and DB signals

This section uses the **illustrative custom Inventory metrics** defined in Section 13.3. JMX/DB/NGINX names apply only when your exporters expose them. In production, verify labels, types, and units directly against `/metrics`.

### 15.1. RPS by route

~~~promql
sum by (route) (
  rate(inventory_http_requests_total{environment="production"}[5m])
)
~~~

`rate()` converts cumulative counters into per-second rates averaged over the window, handling counter resets on restarts. Pick window length based on scrape interval, traffic burstiness, and use case—`5m` is smoother than `1m`, yet can soften brief spikes.

For total service RPS:

~~~promql
sum(rate(inventory_http_requests_total{environment="production"}[5m]))
~~~

Never add proxy RPS and application RPS to get “total customer RPS” because the same request is counted at both layers.

### 15.2. Server error ratio

~~~promql
sum(
  rate(inventory_http_requests_total{
    environment="production", status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(rate(inventory_http_requests_total{
    environment="production"
  }[5m])),
  1e-9
)
~~~

Result is a ratio from 0 to 1; setting Grafana unit to `Percent (0.0–1.0)` renders 0–100%. **`clamp_min` only avoids mathematical division by zero**—it does not make low-volume samples statistically reliable. For alerting, enforce a minimum request floor and handle `No data`.

If the SLI targets *client-facing error ratio*, measure at the edge/proxy across eligible requests rather than letting app 5xx hide edge-returned `502`/`504`s.

### 15.3. Per-route p95 latency via classic histograms

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(inventory_http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Requirements:

- Metric actually emits cumulative histogram buckets with label `le`.
- Units are seconds and buckets span the SLO range.
- All instances share identical bucket boundaries before aggregation.
- Aggregation preserves the grouping labels needed by viewers.
- Each route receives enough samples over the window for stable percentiles.

`histogram_quantile` returns a **bucket-estimated p95**, not an exact quantile over raw samples. Prometheus native histograms use different syntax and aggregation—follow documentation for whichever histogram format you run.

### 15.4. Mean latency is not p95

~~~promql
sum(rate(inventory_http_request_duration_seconds_sum[5m]))
/
clamp_min(
  sum(rate(inventory_http_request_duration_seconds_count[5m])),
  1e-9
)
~~~

This returns **mean duration**, not p95/p99. A few slow outliers vanish into the mean. Use mean as supplemental context, never in place of tail-latency SLIs.

### 15.5. Per-node pool utilization percentage

~~~promql
100 *
max by (instance) (
  inventory_db_pool_active_connections{environment="production"}
  /
  inventory_db_pool_max_connections{environment="production"}
)
~~~

This assumes both gauges carry **matching label sets** per series, including `pool`/`instance`. If labels differ, use explicit vector matching (`on`/`ignoring`/`group_left`) after verifying cardinality. Never divide active from one pool by max from a different pool.

To view waiting callers:

~~~promql
sum by (instance) (
  inventory_db_pool_pending_connections{environment="production"}
)
~~~

Active pool near max with `pending=0` can simply reflect healthy high utilization. Rising `pending` and acquisition timeouts alongside p95 spikes signal a severe bottleneck.

### 15.6. Querying pool acquisition timeouts

~~~promql
sum by (instance) (
  rate(inventory_db_pool_acquire_timeout_total{
    environment="production"
  }[5m])
)
~~~

This is a **custom-instrumented or mapped pool metric**, not guaranteed out of the box on every JDBC pool. Ensure the counter increments specifically on pool acquisition timeouts rather than lumping every SQL timeout under the same label.

### 15.7. PostgreSQL sessions

When `postgres_exporter` exposes `pg_stat_database_numbackends` with `datname`:

~~~promql
sum by (datname) (
  pg_stat_database_numbackends{datname="inventory"}
)
~~~

This is a scrape-time gauge of backend sessions per database, **not** concurrently executing SQL queries. If multiple exporters scrape the same PostgreSQL instance, `sum` double-counts; distinguish primary/replica/instance identities first before aggregating.

### 15.8. PostgreSQL transaction throughput

~~~promql
sum by (datname) (
  rate(pg_stat_database_xact_commit{datname="inventory"}[5m])
)
~~~

Where exported as a counter, this gives committed transactions/second. Never equate this with HTTP RPS: one HTTP request can open multiple or zero transactions, while background jobs and admin tools generate separate transactions.

### 15.9. NGINX OSS active connections and RPS

~~~promql
sum(nginx_connections_active{service="inventory"})
~~~

~~~promql
sum(rate(nginx_http_requests_total{service="inventory"}[5m]))
~~~

With multiple NGINX exporters, confirm each target maps one unique NGINX instance to avoid double counting. `nginx_http_requests_total` from NGINX OSS `stub_status` typically lacks `status`/`route` labels; never append `status=~"5.."` and mistakenly conclude zero errors exist.

### 15.10. Scrape health vs. application health

~~~promql
up{job="inventory-tomcat-jmx"} == 0
~~~

This catches only **known** targets failing scrapes. If a job vanishes from discovery altogether, the query returns `No data`; add missing-target alerts and monitor discovery config. Furthermore, scrape success never replaces HTTP readiness, dependency health, or customer SLIs.

## 16. Recording rules and lowering dashboard query cost

A heavily viewed service overview repeatedly runs expensive queries across large raw series sets. Recording rules precompute stable aggregations.

Example:

~~~yaml
groups:
  - name: inventory-observability
    interval: 30s
    rules:
      - record: inventory:http_requests:rate5m
        expr: |
          sum by (environment, route) (
            rate(inventory_http_requests_total[5m])
          )

      - record: inventory:http_server_errors:rate5m
        expr: |
          sum by (environment) (
            rate(inventory_http_requests_total{status=~"5.."}[5m])
          )
~~~

These rules target the **illustrative instrumented metrics**. Validate with `promtool` (or your Prometheus config validator), deploy per process, and verify the new recorded series exist. Rules do nothing in Grafana until loaded by Prometheus.

### 16.1. Choosing aggregation granularity

Aggregating too aggressively into one cluster-wide series destroys route/version/node drill-down. Keeping every label in recording rules keeps storage and CPU high. Design a focused set:

- Global/service SLIs for alerts and overview.
- Per-route error/latency for application engineers.
- Per-node capacity/saturation for platform teams.
- Per-dependency/pool for troubleshooting.

Retain raw series over an appropriate retention window for deep investigations.

### 16.2. Counter resets and aggregation order

For counters, always compute:

~~~promql
sum(rate(inventory_http_requests_total[5m]))
~~~

Never apply `rate` after summing raw counters across instances:

~~~promql
rate((sum(inventory_http_requests_total))[5m:])
~~~

Across multiple targets, one instance restarting shifts the combined sum in ways that break reset detection if aggregated beforehand. **Compute `rate` per series first, then `sum`**, so Prometheus detects individual counter resets cleanly.

### 16.3. Avoid dropping labels needed downstream

A recording rule aggregating away `instance` cannot identify which instance is failing. Per-node panels must query raw metrics or rules retaining `instance`. Never compute cluster p99 by averaging per-node p99s; cluster percentiles require aggregating distributions/buckets properly.

## 17. Alerts: prioritizing user impact and avoiding false pages

Great dashboards still fail if operators only learn about incidents from customer complaints. Split alerts into two tiers:

1. **Page:** user impact or SLO burn rate crossing significant thresholds.
2. **Warning/Ticket:** resource saturation, capacity trends, low-impact noisy errors, or exporter health.

### 17.1. Example HTTP 5xx ratio with volume guard

~~~yaml
groups:
  - name: inventory-service-alerts
    rules:
      - alert: InventoryHighServerErrorRatio
        expr: |
          (
            sum(increase(inventory_http_requests_total{
              environment="production", status=~"5.."
            }[10m]))
            /
            clamp_min(
              sum(increase(inventory_http_requests_total{
                environment="production"
              }[10m])),
              1
            )
          ) > 0.02
          and
          sum(increase(inventory_http_requests_total{
            environment="production"
          }[10m])) > 100
        for: 10m
        labels:
          severity: warning
          team: inventory
        annotations:
          summary: "Inventory server 5xx ratio is elevated"
          description: "Check user impact, recent deploys, proxy, and dependencies."
~~~

2%, >100 requests/10m, and `for: 10m` are **purely technical examples**, not standard alerting policies. At 99.9% SLO with solid traffic, prefer multi-window burn-rate alerts over a single arbitrary 5xx ceiling.

### 17.2. Multi-window burn-rate alerting

An SLO alert typically combines:

- A short window for fast spike detection.
- A longer window to avoid paging on brief random blips.
- Burn-rate thresholds tied to the error budget and SLO window.
- Minimum data volume and explicit `No data` behavior.

For a 99.9% SLO, allowed error ratio is 0.001; an observed error ratio of 0.0144 equals a burn rate of 14.4. This is arithmetic, **not** a mandate to page at that exact threshold on every service—tune window pairs and burn thresholds to your error-budget policy.

### 17.3. Contextual saturation alerts

Pool `active/max > 90%` for 2 minutes rarely justifies paging alone. Require corroborating signs like rising pending connections or acquire timeouts:

~~~text
POOL WARNING when:
  sustained high utilization
  AND pending borrowers > 0 / acquire latency rises

POOL PAGE when:
  request SLI is already breaching
  AND pool acquire timeouts rise or latency is impacted
~~~

Calibrate thresholds and durations on live workloads. Avoid paging on every tiny JVM GC pause, brief thread spike, or fleeting DB lock.

### 17.4. Scrape failures vs. application down

If `up{job="inventory-application"}=0`, possibilities include:

- The app JVM died.
- Firewall or auth blocked the metrics endpoint.
- Collector lost network reachability.
- The exporter crashed while the app still serves requests.

A “metrics target down” alert should send responders to a runbook checking readiness and client-facing SLIs. **Never color `No data` green.** When metrics disappear from config/label drift, maintain missing-target checks, panel data-status indicators, and scrape coverage monitoring.

### 17.5. Alertmanager routing and noise control

Every alert needs an owner/team, severity, environment, runbook, and dashboard link. Configure grouping, inhibition, and time-bounded silences with documented reasons. When a DB incident fires dozens of API alerts, avoid paging multiple teams redundantly once root cause is isolated—without suppressing impact alerts so broadly that a second unrelated outage goes unnoticed.

## 18. Multi-layer investigation: reading signals on one timeline

A dashboard's power lies not in panel count, but in following a **verifiable causal chain**. The three scenarios below use hypothetical figures to teach methodology, not fixed rules.

### 18.1. Case A — 504s climb while Tomcat CPU stays low

Suppose an Inventory cluster shows these signals from 10:00–10:10:

| Time | Nginx/LB | Tomcat/App | JDBC/DB |
|---|---|---|---|
| 10:00 | 5xx < 0.2%; p95 200 ms | Busy threads 30/200 | Pool active 6/20, pending 0 |
| 10:03 | p95 3 s; 504s rising | Busy threads 160/200 | Pool active 20/20, pending 12 |
| 10:05 | 504 at 8% | CPU 25%, app acquire timeouts rising | DB shows many sessions waiting on locks |
| 10:08 | Still 504 after raising proxy read timeout | Busy threads stay high | Lock waits and long transactions unchanged |

**Evidence-based deduction:** Because pool `active/max` saturated and `pending` climbed, requests stalled waiting for connections. Because DB lock waits climbed simultaneously, inspect long transactions/lock contention; low CPU does not rule out this bottleneck. Raising `proxy_read_timeout` will not resolve locks.

**Next evidence to gather:** traces showing JDBC acquire and query spans, DB lock graphs, transaction start times, SQL fingerprints, pool leak status, and any deploy/config change near 10:03.

**Possible mitigations:** throttle the lock-inducing workload, roll back an offending query/release if proven involved, resolve blocking transactions per DBA runbook, curb retry amplification. Never blindly kill every DB session or raise pool limits without checking transactional integrity.

### 18.2. Case B — 502s climb with zero HTTP 500s in the app

Clients receive `502` from Nginx while application 5xx counters stay flat. Inspect:

1. Nginx error logs: connection refused, upstream reset, invalid headers, or connect timeouts?
2. Healthy backend targets: did the LB route to an unready or just-stopped node?
3. Tomcat process uptime and restarts: any OOM kills, crashes, or rolling deploys?
4. Tomcat connections/threads: accept backlog, `maxConnections` saturation, or socket errors?
5. Upstream TLS leg: if proxy uses HTTPS to backend, did certs/SNI/trust break?

`502` from a proxy **does not mean a Servlet returned 502**. Connection refused happens before reaching Tomcat, explaining why app logs show nothing.

### 18.3. Case C — 413s climb while Tomcat stays healthy

A frontend release raises valid upload limits from 10 MiB to 20 MiB, while Nginx `client_max_body_size` remains 10 MiB.

Dashboards show:

- Edge/proxy `413` jumps sharply.
- App upload request counters do not rise correspondingly.
- Tomcat busy threads, JVM heap, and DB metrics look normal.

Rejection happens **ahead of the application**. Fix the upload contract across WAF/LB/proxy limits, Servlet `MultipartConfig`, and temp disk headroom—never reflexively raise Tomcat `maxPostSize`, which does not govern every request body type.

### 18.4. Case D — p99 climbs on a single node only

Cluster CPU averages 40% and pool utilization averages 35%, yet p99 latency climbs. Breaking down by node shows Tomcat A hitting long GC pauses or pool A pending spikes while Tomcat B stays healthy.

Cluster-average charts hide this completely. Check:

- Traffic split and LB balancing policy.
- Deployment version on node A vs. B.
- Heap/GC, CPU throttling, and native memory on node A.
- JDBC pool A vs. B and DB server affinity.
- Upstream retries and connection reuse.

Never scale up the entire cluster just because one Pod hit cgroup throttling or config drift.

### 18.5. Case E — database is green yet users remain slow

If DB query latency looks normal and JDBC pool `pending=0`, while proxy upstream p95 and app CPU both climb, suspect serialization, JSON validation, CPU-heavy crypto, thread contention, another external API, or GC. Include outbound dependency timings and JVM profiling signals so not every slow request gets blamed on the DB.

### 18.6. “If X rises, check Y” matrix

| Initial observation | Next signals to inspect | Premature conclusion to avoid |
|---|---|---|
| Edge RPS drops | Upstream health, DNS, error rates, clients | “Lower traffic means healthy” |
| Proxy 502 rises | Backend connects/resets, readiness, Tomcat restarts | “The app returned 502” |
| Proxy 504 rises | App duration, pool pending, SQL locks, retry budget | “Just raise timeouts” |
| App p99 rises | Route/instance, busy threads, GC, dependencies | “Low CPU means not overloaded” |
| Tomcat `busyThreads` high | Queues, active requests, DB waits | “High thread count is a JVM bug” |
| Pool pending rises | DB query latency, tx/locks, leaked connections | “Raising pool size always helps” |
| DB sessions rise | Pool idle/active, other consumers, PgBouncer | “One session equals one active query” |
| GC pauses rise | Post-GC heap, allocation rate, container limits | “Must raise `-Xmx` immediately” |
| 413 rises | Body size limits at edge/proxy/framework | “Tomcat `maxPostSize` is too small” |
| Metric count drops | Scrape failures, relabeling, target discovery | “Errors vanished” |

## 19. Logs, traces, and deployment annotations

Metrics expose anomalies yet cannot prove per-request root causes alone. Multi-layer dashboards need drill-down paths to logs and traces filtered to the same service, environment, node, route, and time window.

### 19.1. One trace linking proxy to DB

Example flow:

~~~text
Trace ID: abc123 (illustrative)
  HTTP GET /api/orders/{id}              900 ms
    AuthFilter                             12 ms
    InventoryService.getOrder             850 ms
      DataSource.acquire                  700 ms
      JDBC SELECT                         110 ms
    JSON serialize                         20 ms
~~~

The trace reveals 700 ms went to pool acquisition rather than SQL execution. Paired with pool pending and DB metrics, operators immediately know the next step. Tracing must omit bind parameters and PII from span attributes. IDs link to logs/traces—never Prometheus labels.

### 19.2. Correlation IDs between proxy and Tomcat

A trusted proxy or API gateway can generate a request ID header:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://inventory_upstream;
}
~~~

Java code puts the ID into logging MDC (or framework equivalent) and clears it at request end so pooled threads do not leak old IDs. For Servlet async/virtual threads, propagate context explicitly to async tasks. Never trust client-supplied request IDs unless the proxy validates or overwrites them.

### 19.3. Adding deploy markers

Suppose error rate jumps right after `inventory:2.4.0` rolls out. An annotation at 10:03 includes:

~~~text
time=10:03
event=deployment
service=inventory
environment=production
version=2.4.0
revision=<immutable artifact digest>
change_ticket=<approved change reference>
~~~

`<...>` fields are placeholders, not requests to insert live sensitive data. Dashboards should plot markers for deploys alongside rollbacks, config changes, cert rotations, and autoscaling for before/after comparisons.

Time correlation alone never proves causation. Compare canary vs. control, affected routes, traces, and dependency metrics before blaming a release.

### 19.4. Respecting trust boundaries and sampling

Distributed traces are often sampled at one or more hops. With 10% trace sampling, exported 5xx traces are not total failing requests. Use metric counters for error rates and traces for sample debugging. When using tail sampling for error traces, budget Collector cost and protect sensitive fields.

### 19.5. Using logs during incidents

From a p99 spike in Grafana:

1. Lock the time range and filter `environment`/`service`/`route`.
2. Verify whether the app and proxy share request IDs.
3. Query application logs by request ID to see exact exceptions/timeouts.
4. Open matching traces to see which span stalled.
5. Cross-check JMX, JDBC pool, and DB metrics at the exact timestamp.
6. Record hypotheses, evidence, and actions in the incident timeline.

Never turn on `FINEST` across all of Tomcat or log raw request bodies just for extra detail without cost, privacy, and rollback controls.

## 20. Verifying dashboards through controlled experiments

A dashboard is trustworthy only after testing the full chain **metric producer → exporter → collector → query → panel → alert**, rather than merely importing community JSON.

### 20.1. Staging verification matrix

| Scenario | Expected signal | What to cross-check |
|---|---|---|
| Send 100 valid requests | App RPS rises, latency histogram populates | Rate matches actual load, labels match route |
| Call controlled 500 endpoint | App 5xx climbs, alert fires after window | Separate app 500 from proxy-generated 502 |
| Proxy blocks oversized upload | Edge 413 climbs, app sees zero requests | Do not blame 413 on DB errors |
| Mark one backend unready | Healthy targets drop, proxy errors may rise | Readiness, draining, upstream routing |
| Run valid slow query on test DB | App latency and SQL timing rise | DB query vs. pool acquire |
| Small `maxTotal`, bounded load | Pool active/max climbs, pending/acquire timeouts fire | Avoid overloading real shared DBs |
| Restart one Tomcat node | `up` dips, `rate()` handles counter reset cleanly | Zero fake reset spikes |
| Restart one exporter | `up` flickers while app stays healthy | Never mistake metrics outage for app outage |
| Roll out canary version | Deploy marker and version filter update | Panels do not blend unintended versions |
| Pause collector ingest briefly in staging | `No data` or ingest lag appears | `No data` never renders green/healthy |

Run all fault injections only in authorized environments with synthetic data—never create deadlocks, full disks, OOMs, or connection storms in production to “prove dashboards work”.

### 20.2. Reconciling numbers at the source

If a load tool sends 600 requests over 1 minute without retries, app RPS should settle near 10 req/s once windows stabilize. If metrics fail to move:

- Is that endpoint actually instrumented?
- Does the metric update only upon response completion?
- Do route labels differ from assumed names?
- Did the proxy block requests before reaching the app?
- Does the collector report `up=1` with the metric visible on `/metrics`?
- Is the dashboard filtering the right `environment`/`cluster`/`version`?

If proxy RPS reads 12/s while app RPS reads 10/s, do not jump to “2 requests/s lost” if the proxy also counts health checks, static files, or other services. Align **exact request populations and time intervals** before comparing.

### 20.3. Testing alerts all the way to responders

A PromQL rule evaluating `true` in Prometheus is not enough. Also verify:

1. Rule syntax is valid and loaded.
2. Evaluation interval, `for` duration, and Pending/Firing transitions work.
3. Alertmanager routing, grouping, inhibition, and silences behave properly.
4. Target channels (on-call/ticketing) and responders actually receive pages.
5. Runbook/dashboard links open the right environment and time range.
6. Alerts auto-resolve cleanly once conditions recover.

Never blast test pages into production channels without coordination. Use staging or clearly tagged, restricted test routes.

### 20.4. Tracing missing metrics through the pipeline

If JMX exporter emits metrics yet Grafana shows blanks:

~~~text
JMX MBean exists?
    -> JMX exporter rule matches?
    -> /metrics returns expected series?
    -> Prometheus target UP?
    -> Scrape contains series?
    -> Recording rule evaluation?
    -> Grafana datasource, time range, variables?
~~~

`No data` often stems from broken filter variables, datasource permissions, scrape errors, or renamed exporter metrics—**not** always a broken Tomcat.

## 21. Security, operational access, and observability cost

Metrics rarely carry passwords, yet expose internal topology: hostnames, runtime versions, database/schema names, endpoint paths, session counts, and memory sizing. Traces and logs carry even greater exposure from payloads, exceptions, and query parameters.

### 21.1. Separating the monitoring plane from the data plane

A secure architecture typically:

- Never publishes exporter/JMX/Prometheus ports directly to the Internet.
- Permits metrics scraping only from authorized collectors.
- Uses TLS/authentication across trust boundaries.
- Enforces Grafana RBAC, datasource permissions, and audit logs.
- Separates dashboard viewers from admins editing alert rules, datasources, or management controls.
- Protects PostgreSQL exporter credentials via secret stores and least-privilege read-only roles.
- Bounds exporter network/resource limits to avoid DoS vectors.

Remote JMX/RMI permits administrative operations, not just reads. Prefer an in-JVM Java agent serving a restricted internal HTTP endpoint unless remote JMX is strictly required. Tomcat Manager's JMX Proxy Servlet is likewise sensitive—never turn it into a public scrape target.

### 21.2. Protecting sensitive data and label values

Never place the following into Prometheus labels, trace attributes, or log events without strict justification and controls:

- Passwords, API tokens, private keys, session cookies.
- Order IDs, user IDs, emails, personal IPs, raw URLs.
- Raw SQL bind parameters and request/response bodies.
- Access tokens embedded in query strings.

Metric labels repeat across countless samples, indexes, and replicas. Even non-sensitive values with millions of distinct strings bloat storage and slow queries. Standardize on route templates, error categories, normalized dependency names, and bounded environments.

### 21.3. Observability itself has failure modes

Plan for these failures:

| Pipeline failure | Consequence | Mitigation |
|---|---|---|
| Prometheus stops scraping | Dashboard gaps, `No data` alerts | Self-monitor collectors, appropriate HA/quorum |
| Overbroad JMX Exporter rules | Series explosion, slow scrapes | Whitelist MBeans, stabilize labels |
| Collector log backlog | Dropped or delayed logs, full local disks | Bounded buffers/queues/retention, backpressure |
| Heavy DB exporter queries | Added DB load | Select lightweight collectors, tune intervals |
| Bad tracing sampling | Missing traces needed for triage | Balanced sampling plus independent metric SLIs |
| Broken Grafana variables | Blank panels or mixed environments | Standardized variables, validated links/defaults |
| Alert routing failure | Incidents never reach on-call | Periodic end-to-end alert drills |

Dashboards must include **health indicators for the observability stack itself**: target `up`/scrape duration, ingestion lag, datasource errors, rule evaluation times, alert delivery health, and cardinality growth.

### 21.4. Estimating cost before increasing granularity

Rough sizing calculation:

~~~text
Series count ≈ targets × metrics_per_target × label_combinations

Samples/day ≈ total_series × (86400 / scrape_interval_seconds)

Example:
  100,000 series × (86400 / 15)
  = 576,000,000 samples/day
~~~

This counts raw samples before compression, replication, indexing, remote write, query, and storage overhead. Adding 10 label values to an existing metric scales series multiplicatively, not additively. Monitor active series counts, chunks, query latency, and storage growth after every instrumentation release.

## 22. Rollout roadmap for a live Tomcat cluster

A phased rollout prevents changing too many production moving parts at once.

### Phase A — define the service contract

1. Select the 3–5 most customer-critical endpoints.
2. Define SLIs and SLOs aligned with product targets.
3. Diagram the traffic path: LB, Nginx/HAProxy, Tomcat nodes, WARs, pools, PostgreSQL.
4. Inventory existing instrumentation/exporters and visibility gaps.
5. Assign layer owners and monitoring access permissions.

**Deliverable:** signal → metric source → unit → labels → owner mapping document.

### Phase B — foundational telemetry

1. Collect proxy status/connections with a matching exporter.
2. Collect Catalina `ThreadPool`, `GlobalRequestProcessor`, and JVM MBeans via JMX Exporter or equivalent.
3. Collect per-route app requests/duration/5xx.
4. Collect JDBC pool active/max/pending/acquire timeouts.
5. Collect PostgreSQL connections, transaction throughput, deadlocks, locks/replication/I/O as needed.
6. Collect node/container CPU, memory, and disk.

**Deliverable:** targets genuinely `UP`, metrics verified for labels/units, sensitive endpoints locked down.

### Phase C — dashboards and drill-downs

1. Build one Service Overview following customer impact → proxy → Tomcat → app → pool/DB.
2. Build layer-specific detail pages where telemetry supports them.
3. Add deploy annotations and log/trace deep links.
4. Test `environment`/`cluster`/`instance` filters and `No data` states.
5. Standardize panel titles, legends, units, and time ranges.

**Deliverable:** on-call can isolate failing nodes/routes and supporting evidence in a few clicks.

### Phase D — alerts and runbooks

1. Alert on SLI/SLO impact rather than raw resource thresholds alone.
2. Add warnings for pool saturation, DB locks, and exporter/scrape failures.
3. Attach runbooks, owners, and severities.
4. Test alert routing end-to-end in authorized environments.
5. Configure silences/inhibition, on-call handoffs, and escalation.

**Deliverable:** every alert has an owner, clear resolution condition, and documented response.

### Phase E — ongoing operations and quality

1. Validate dashboards after every Tomcat, JDK, exporter, or framework upgrade.
2. Confirm metric schemas/versions do not drift silently.
3. Review cardinality, sample costs, and retention periodically.
4. Feed postmortem gaps back into new telemetry signals.
5. Prune duplicate panels, useless labels, and noisy alerts.

**Deliverable:** maintainable, durable dashboards rather than one-time demo artifacts.

### 22.1. First-five-minute incident runbook

| Relative time | Action |
|---|---|
| Minutes 0–1 | Confirm SLI impact, error ratio, p95/p99; record time range, environment, version |
| Minutes 1–2 | Check proxy statuses and healthy targets: did errors happen before Tomcat? |
| Minutes 2–3 | Compare Tomcat busy connections/threads, GC, and pod restarts |
| Minutes 3–4 | Inspect route latency, app exceptions, pool pending, DB locks/queries |
| Minutes 4–5 | Form hypothesis, open traces/logs for matching request ID, choose mitigation/owner |

This table **prioritizes triage order**, not a promise every outage resolves in five minutes. Whenever data integrity is at risk, protect data integrity before tuning performance parameters.

### 22.2. Dashboard/alert rollback workflow

Dashboard edits can blind observability even while the app stays up. Therefore:

- Version-control dashboard JSON and rule configs with peer review.
- Keep compatibility or migration plans during exporter/metric renames.
- Test datasource/rule edits in staging then canary.
- Preserve known-good dashboard versions.
- When rolling back exporters, ensure old rule names/labels do not clash with new metrics.
- Never silently alter SLI definitions mid-SLO reporting period.

## 23. Pitfalls to avoid

**“CPU/RAM charts are enough to monitor Tomcat.”** False. You need client-facing latency/errors plus Tomcat/Servlet/JDBC/DB pressure.

**“Tomcat `requestCount` equals Nginx request count.”** Rarely: health checks, retries, edge rejections, static assets, and measurement boundaries create differences.

**“NGINX `stub_status` exports upstream p95 latency and per-route statuses.”** False for basic NGINX OSS; add supplemental telemetry.

**“JMX Exporter `up=1` means all needed MBeans are exported.”** False. The exporter can return HTTP 200 while regex rules match zero Tomcat MBeans.

**“Tomcat `maxTime` is p99.”** False. It is an MBean-scoped cumulative max, not a percentile.

**“App p95 is what users experience.”** Not necessarily, since proxy queueing, request buffering, and client download times sit outside app timers.

**“Averaging each node's p95 gives cluster p95.”** Statistically wrong; aggregate histogram buckets/distributions properly first.

**“Pool active 95% proves the DB lacks connections.”** Can be fine if `pending=0` and latency holds; inspect acquire waits, query times, and DB limits.

**“High DB sessions mean high concurrent SQL.”** Idle sessions count too; separate active, idle, `idle-in-transaction`, and poolers.

**“On 504, just raise `proxy_read_timeout`.”** The backend may be stuck on locks, GC pauses, or overloaded dependencies; raising timeouts just holds sockets longer.

**“`up=1` means the app is ready to serve.”** `up` only means scraping succeeded; check readiness and customer SLIs.

**“`No data` = zero errors.”** False. `No data` can mean exporter failure or label drift; render it distinctly from healthy states.

**“Adding request IDs and user IDs as labels speeds up log lookup.”** Causes cardinality explosions and data leaks; put those in logs/traces instead.

**“A dashboard packed with panels finds root causes faster.”** Not without priority order, owners, clear units, and drill-down links.

**“During an incident, deploy a custom SQL exporter query straight to production.”** Heavy queries can overload the DB; review and staging-test first.

**“Prometheus completely replaces traces and logs.”** Aggregated metrics lack single-request execution chains; keep correlation and evidence across all three.

**“Importing a community dashboard works immediately.”** Metric names, labels, pool backends, Tomcat Connectors, and JMX rules must match your real setup.

**“A couple of staging requests prove an alert works.”** Alerts involve evaluation intervals, `for` states, routing, and `No data` behavior; test the entire chain to on-call.

## 24. Production dashboard checklist

### 24.1. Scope and SLOs

- [ ] Architecture diagram maps client → edge/LB → proxy → Tomcat → app → JDBC pool → DB accurately.
- [ ] Defined `service`, `environment`, `cluster`, route groups, and dependencies.
- [ ] SLIs define eligible/bad requests clearly matching API contracts.
- [ ] SLO, error budget, and burn-rate panels have clear owners and evaluation windows.
- [ ] Separated client-facing errors from upstream/app errors without double-counting requests.
- [ ] p50/p95/p99 come from proper histograms/traces, never averages or `max`.
- [ ] Request volume accompanies ratios so tiny samples are not misread.

### 24.2. Metrics and labels

- [ ] Verified live `/metrics` output from every exporter at the deployed version.
- [ ] Distinguished illustrative custom-instrumented metrics from built-in exporter names.
- [ ] Confirmed whether each metric is a counter, gauge, classic histogram, or native histogram.
- [ ] Standardized units: seconds, bytes, req/s, ratios, counts.
- [ ] Zero raw URLs, user IDs, SQL, request IDs, or trace IDs in metric labels.
- [ ] Bounded cardinality, active series counts, and storage/remote-write costs.
- [ ] Prevented mixing staging/production or double-scraping identical backends.
- [ ] Verified PromQL applies `rate` before aggregation and handles counter resets.
- [ ] `No data` renders distinctly from healthy; scrape failures fire alerts.

### 24.3. Proxy and Tomcat

- [ ] Proxy panels display request rates, errors, latency, and backend health from supported sources.
- [ ] Accounted for NGINX OSS `stub_status` limits and added log-based metrics where needed.
- [ ] Can distinguish proxy-generated `502`/`504` from application-returned `5xx`.
- [ ] Verified Catalina `ThreadPool`/`GlobalRequestProcessor`/`Manager` MBeans.
- [ ] Tomcat threads, connections, and Executors read accurately for the live configuration.
- [ ] JVM heap/GC/threads, uptime, and OS/container resource pressure have live data.
- [ ] Virtual-thread workloads do not rely on misleading legacy `maxThreads`/`busyThreads` charts.
- [ ] Cluster dashboards include per-node/top-N panels alongside cluster averages.

### 24.4. Application and database

- [ ] Application emits HTTP duration histograms for key route templates.
- [ ] Tracks request counts, error counts, in-flight requests, outbound calls, and retries.
- [ ] Side-effecting business flows expose error/retry/idempotency metrics.
- [ ] JDBC pool metrics include active/max/idle, pending, and acquisition latency/timeouts.
- [ ] Pool ceilings checked both per-pod and cluster-wide against DB limits.
- [ ] PostgreSQL metrics cover sessions, transactions, locks, deadlocks, and I/O as needed.
- [ ] Separate source for query latency or traces, not inferred from `pg_stat_database` counters.
- [ ] DB exporter avoids superuser privileges and uncontrolled heavy custom queries.

### 24.5. Alerts, tracing, and operations

- [ ] Impact alerts (pages) clearly separated from diagnostic alerts (warnings).
- [ ] Alerts specify and test threshold/window/volume/`No data` behavior.
- [ ] Alertmanager routes to the right team with runbook and dashboard links.
- [ ] Request IDs/trace IDs span proxy and application without putting PII into metrics.
- [ ] Annotations mark deploys/config changes, autoscaling, and incidents.
- [ ] Dashboards standardize time ranges, units, legends, owners, datasources, and drill-downs.
- [ ] Staging tested 5xx, 413, DB waits, exporter failures, and canary splits.
- [ ] Protected metrics endpoints, JMX, Grafana, Prometheus, and DB credentials.
- [ ] Self-monitoring covers the pipeline: scrape duration, ingest lag, missing data, alert delivery.
- [ ] Dashboard JSON, rules, and exporter configs live under version control with review, canary, and rollback.

## 25. Official references

- [Apache Tomcat 10.1 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX MBeans, local/remote management, and JMX Proxy Servlet; evaluate security before enabling remote JMX.
- [Apache Tomcat 10.1 — Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): server status, JVM/Connector thread/connection statistics, and management access controls.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): ThreadPool, Executor, limits, and understanding Connector configuration.
- [Apache Tomcat 10.1 — Access Log Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): HTTP access timings and patterns for request correlation.
- [Prometheus — PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, and handling counters/histograms.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): choosing metric names, units, and labels.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): quantiles, histogram buckets, error budgets, and aggregation.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, `for`, `keep_firing_for`, labels, and annotations.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recording rule groups and query precomputation.
- [Prometheus JMX Exporter — Java Agent](https://prometheus.github.io/jmx_exporter/1.5.0/deployment/java-agent/): Java agent mode, HTTP port, and exporter configuration.
- [Prometheus JMX Exporter — Rule Configuration](https://prometheus.github.io/jmx_exporter/1.5.0/configuration/rules/): patterns, type, value factor, and metric name mapping.
- [NGINX Prometheus Exporter](https://github.com/nginx/nginx-prometheus-exporter): `stub_status`, NGINX OSS metrics, and NGINX Plus API.
- [NGINX — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): NGINX connection states and counters.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): access log variables/formats supporting HTTP request metrics.
- [Prometheus Community — postgres_exporter](https://github.com/prometheus-community/postgres_exporter): PostgreSQL exporter, collectors, and database statistics.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_database`, `pg_stat_activity`, locks, I/O, and statistics views.
- [Micrometer — Concepts and Meter Types](https://docs.micrometer.io/micrometer/reference/concepts.html): counters, timers, gauges, and histogram instrumentation.
- [OpenTelemetry — Observability Primer](https://opentelemetry.io/docs/concepts/observability-primer/): metrics, logs, traces, and telemetry correlation.
- [Grafana — Panels and Visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/): building dashboards, variables, units, and drill-downs.
- [Google SRE — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): Golden Signals, effective alerting, and service-level monitoring.

Examples in this lesson use Apache Tomcat 10.1, NGINX, PostgreSQL, and Prometheus/Grafana as reference technologies. **Tomcat/JMX/pool metric names are not standardized across every exporter or version**; Inventory metrics represent an illustrative contract to instrument or map per your environment. Never copy staging addresses or configs verbatim into production. Always cross-check docs matching the live JDK, Tomcat, proxy, exporter, framework, and database versions in use.

**Conclusion:** A trustworthy Tomcat monitoring dashboard puts **user impact** first, then traces signals across **proxy → Tomcat/JVM → application → JDBC pool → database**. What matters is clear SLIs/SLOs, consistent labels/units, metrics with verified sources and semantics, proper latency histograms, alerts with volume/`No data` policies, and drill-down into logs and traces. Pairing per-node/per-route charts with deploy annotations, runbooks, and controlled fault drills turns dashboards into operational decision tools rather than passive metric displays.
