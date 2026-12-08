# Grafana Dashboards and Service Metric Monitoring

## 1. Context and Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning accounts, RAM/VPC, ECS, OSS, databases, containers, AI, and event processing. In the **System Observability** chapter, dashboards must help operators answer whether a service is healthy, whether customers are affected, where the bottleneck lies, and which change improved or degraded behavior.

Suppose an e-commerce system runs `orders-api` in Spring Boot across 3 Pods on **Container Service for Kubernetes (ACK)**, fronted by an **Application Load Balancer (ALB)**. The API calls **RDS/PolarDB** and publishes messages to **ApsaraMQ**. At 10:00, users report slow order creation; one Pod's CPU is only around 45%. With just a CPU/RAM dashboard, operations cannot easily tell whether p99 latency climbed, HikariCP exhausted connections, ALB returned errors, or the database is waiting on locks.

This lesson guides deploying and using **Grafana dashboards with Managed Service for Prometheus** in the Alibaba Cloud ecosystem. After this lesson, you will be able to:

- Distinguish Grafana, Prometheus/ARMS data sources, metrics, labels, panels, dashboards, and alerts.
- Collect Java/Spring Boot metrics and ACK/ECS infrastructure metrics via Prometheus-compatible endpoints.
- Design dashboards around **RED** (Rate, Errors, Duration), **USE** (Utilization, Saturation, Errors), and the four SRE Golden Signals.
- Write and interpret **PromQL** queries for request rate, error rate, p95/p99, JVM, HikariCP, and CPU throttling.
- Create template variables for environment, service, and namespace; use annotations to correlate deploys and link from dashboards to traces/logs.
- Configure SLO-aligned alerts, distinguish alerting from data source issues, handle missing metrics, and reduce alert noise.
- Control access permissions, time-series cardinality, retention, and observability costs.
- Practice investigating a service incident using dashboards combined with logs and traces.

Example scope: **Spring Boot 3.x, Micrometer, Java 17/21, ACK, and Managed Service for Prometheus/Managed Service for Grafana**. Menu names, editions, and metric names may differ by service version, exporter, region, or chosen observability stack; always verify against live metrics before copying queries.

## 2. Metrics, Grafana, and Alibaba Cloud Architecture

A **metric** is a time-series measurement such as HTTP request counts, GC pauses, or active connections. Each series carries a metric name and labels like `service=orders-api`, `namespace=prod`. **Prometheus** collects, stores, and queries metrics; **Grafana** reads one or more data sources and renders dashboards. Grafana does not become a metrics database simply because you build a dashboard.

**Managed Service for Prometheus** is Alibaba Cloud's managed Prometheus-compatible service capable of collecting metrics from ACK, ECS, applications, and cloud services. **Managed Service for Grafana** provides Grafana workspaces/dashboards and syncs selected Alibaba Cloud data sources. **ARMS Application Monitoring** provides application metrics, tracing, and transaction diagnostics; **Simple Log Service (SLS)** provides logs; **CloudMonitor** provides cloud resource metrics. Each data type carries its own scope, retention, pricing, and access permissions.

```mermaid
flowchart LR
    A["Spring Boot / Micrometer<br/>/actuator/prometheus"] -->|"Scrape"| P["Managed Service<br/>for Prometheus"]
    K["ACK kubelet / cAdvisor<br/>kube-state-metrics"] --> P
    E["ECS / ALB / RDS / Redis<br/>cloud metrics integration"] --> P
    R["ARMS Application Monitoring<br/>metrics"] --> P
    P -->|"PromQL"| G["Managed Service for Grafana<br/>workspace + dashboards"]
    G --> U["SRE / developers<br/>dashboards"]
    P --> Q["Prometheus alert rules"]
    Q --> N["Notification policies<br/>on-call"]
    R -. "Trace Explorer" .-> U
    L["SLS logs"] -. "Log correlation" .-> U
```

This diagram shows a **feasible architecture** and does not imply every dataset automatically syncs into a single Prometheus instance. For example, RDS metrics typically require the corresponding integration/extension; app metrics at `/actuator/prometheus` require discovery/scrape setup; ARMS metrics and Spring Boot metrics may have different names even when measuring the same HTTP requests.

### 2.1. Choosing Where to Host Observability

| Option | Best suited when | Caveats |
| --- | --- | --- |
| Managed Service for Prometheus + Managed Service for Grafana | You want minimal Prometheus/Grafana ops overhead with workloads on Alibaba Cloud | Check edition, region, quotas, retention, ingestion/series fees, and permissions. |
| Managed Service for Prometheus + self-managed Grafana | You already run Grafana and want to query Alibaba Cloud data sources | Configure datasource URL/auth, TLS, firewall/VPC, RBAC; operate Grafana yourself. |
| Self-managed Prometheus + Grafana on ACK/ECS | You need full control over control plane, storage, versions, or specialized deployments | You own HA, storage, retention, upgrades, backups, and security. |
| ARMS Application Monitoring dashboards | You want out-of-the-box transaction, dependency, JVM, and slow-trace views via supported agents | Metric scope depends on ingestion and agent; custom dashboards can still be built. |

Per ACK documentation updated in 2026, Managed Service for Prometheus offers **Basic Edition** and **Pro Edition** differing in collector management, retention, and capabilities; for instance, docs cite 7-day retention for Basic and 90 days for Pro in corresponding configurations/editions. These are **edition-specific product attributes**, not guarantees for every instance/account. Check the console and pricing tables before choosing retention, as high cardinality can drive costs up quickly.

## 3. Designing Dashboards Around Operational Questions

A valuable dashboard answers questions fast, progressing from overview to detail:

1. **Are customers impacted?** SLO/availability, success rate, p95/p99, requests/s, 4xx/5xx, ALB and app latency.
2. **Is the service overloaded?** CPU/RAM/GC/threads, HikariCP, connection pools, worker queues, ready Pods, and replicas.
3. **Which dependency is causing delay?** RDS slow SQL, connections, Redis, ALB target errors, external HTTP, MQ lag/backlog.
4. **Which change correlates?** Deployed version, HPA scaling, config changes, restarts/OOMKilled, alerts, and incident annotations.
5. **Is observability still working?** Scrape health, missing series, exporter errors, pipeline lag, and alert evaluation status.

### 3.1. RED, USE, and Golden Signals

| Framework | Indicators to watch | Best suited for |
| --- | --- | --- |
| **RED** | Rate (req/s), Errors (error ratio), Duration (latency histogram) | HTTP/gRPC services, RPC clients, message handlers. |
| **USE** | Utilization (CPU/RAM/connection usage), Saturation (throttling/queue/pending), Errors (OOM/restarts/I/O failures) | CPU/containers, pools, network, storage, and downstreams. |
| **Golden Signals** | Latency, Traffic, Errors, Saturation | High-level service health and SLO dashboards. |

**Note:** 45% CPU utilization does not prove a service is unblocked. A thread pool with 100/100 workers blocked waiting on RDS can still show low CPU while `p99` climbs from I/O/pool waits. Combine **service health** with **resource saturation**.

### 3.2. Dashboard Layout for `orders-api`

| Row / panel | Visualization | Units | Question answered |
| --- | --- | --- | --- |
| SLO status, request rate, error rate, p95/p99 | Stat + time series | req/s, %, ms or s | Are users currently affected? |
| Request duration by route and HTTP status | Time series/heatmap | seconds | Which route is slow, and how many requests are affected? |
| Ready Pods, restart count, CPU, throttling, memory | Stat + time series | count, cores, %, bytes | Does the app still have capacity? |
| JVM heap, GC pauses, thread count | Time series | bytes, seconds, threads | Is there heap/GC/thread pressure? |
| Hikari active/idle/pending/max and acquisition time | Time series | connections, seconds | Are requests waiting for DB connections? |
| Database CPU, sessions, slow SQL, and lock waits | Time series + detail link | %, count, ms | Is RDS/PolarDB slow or is the client pool waiting? |
| ALB request/upstream duration, 502/503/504 | Time series | seconds, count | Is latency at the edge or backend? |
| Deploy annotations, alert states, and log/trace links | Annotation/table/link | UTC timestamp | Which change aligns with the incident? |

For message-processing services, replace request rate with **message receive/processed rate**, errors, processing duration, and queue depth/age. For batch jobs, track succeeded jobs, completion duration, backlog, and failure retries; never force an HTTP dashboard template onto every service type.

## 4. Preparing Data from Spring Boot

### 4.1. Adding the Micrometer/Prometheus Registry

With Maven using the Spring Boot parent/BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
```

Spring Boot Actuator auto-configures metrics for JVM, system/process, HTTP server, and datasource/HikariCP (when supported beans/drivers are present). With Spring MVC and Micrometer conventions, you commonly see **`http.server.requests`** in `/actuator/metrics`, exported to Prometheus as `http_server_requests_seconds_*`. With OpenTelemetry conventions or other exporters, HTTP duration may appear as **`http.server.request.duration`** with different Prometheus names; never force a single query across incompatible data sources.

### 4.2. `application.yml`

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: orders-api
      environment: production
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: [100ms, 300ms, 800ms, 2s]
```

Explanation:

- `/actuator/prometheus` exposes metrics for scraping; this endpoint is **not publicly exposed by default** until configured.
- `percentiles-histogram` enables buckets for `histogram_quantile`; `slo` adds helpful buckets around target thresholds.
- Fixed `application`/`environment` tags aid filtering, though multi-service deployments should standardize tag conventions system-wide.
- `health`/`info`/`prometheus` must not be routed through a public ALB. In production, use a separate management port or internal routing guarded by NetworkPolicy/mTLS/authorization.
- More buckets and labels multiply time series. Enable histograms only on SLO-relevant timers; avoid spawning large numbers of unused buckets.

**Local check:**

```bash
curl --fail --silent http://127.0.0.1:8080/actuator/prometheus | head -n 40
```

If only JVM metrics appear without HTTP metrics, send an HTTP request first: certain meters appear only after their first observation. Run `curl` against protected endpoints only inside internal networks; never open management ports to the Internet for testing.

### 4.3. Creating Low-Cardinality Business Metrics

Suppose the app wants to measure order status lookup latency. Create a dedicated metric and **never** attach `orderId` or `userId`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderStatusReader {
    private final JdbcTemplate jdbc;
    private final Timer timer;

    public OrderStatusReader(JdbcTemplate jdbc, MeterRegistry registry) {
        this.jdbc = jdbc;
        this.timer = Timer.builder("orders.status.lookup")
                .description("Elapsed time to look up an order status")
                .tag("dependency", "rds")
                .publishPercentileHistogram()
                .register(registry);
    }

    public String read(long orderId) {
        return timer.record(() -> jdbc.queryForObject(
                "SELECT status FROM orders WHERE id = ?",
                String.class, orderId));
    }
}
```

The Timer measures **client-side duration from before invoking JDBC until the result returns**, which includes HikariCP pool wait, network transit, and SQL execution. It does not isolate how much time SQL spent on the RDS server itself. Use Hikari metrics, JDBC traces, and slow SQL logs to separate them. For real business data, prevent uncontrolled exposure of `orderId` in metrics/logs; test queries and enforce appropriate timeouts.

## 5. Collecting `/actuator/prometheus` from ACK

### 5.1. Syncing Metrics into Managed Service for Prometheus

On ACK integrated with Managed Service for Prometheus, the basic steps are:

1. Enable/integrate Prometheus monitoring for the cluster in the Alibaba Cloud console; verify instance/region/edition and collector health.
2. Deploy the app exposing internal `/actuator/prometheus`, confirming Service/Pod labels and NetworkPolicies allow collector access.
3. Configure scraping via **service discovery** or a `ServiceMonitor`/`PodMonitor` if the environment has the CRDs installed and sync enabled; pick **one** collection mechanism to avoid duplicate scrapes.
4. Open Managed Service for Prometheus → your instance → **Service Discovery / Targets** and confirm targets show `UP`.
5. Use **Explore/Query** in Grafana/Prometheus to verify `up`, `jvm_memory_used_bytes`, and `http_server_requests_seconds_count` before building dashboards.

Managed Service for Prometheus supports syncing `ServiceMonitor`/`PodMonitor` depending on add-on version. On some clusters, Alibaba Cloud docs instruct adding the annotation `arms.prometheus.io/discovery: "true"` on resources for discovery; **this annotation does not replace enabling sync and matching selectors in the instance**. Before declaring rules, check if another scrape rule already collects the same endpoint; double-scraping causes rates like request rate to double when summed by service.

### 5.2. Example Service and ServiceMonitor

Assume Pods carry `app=orders-api`, Actuator listens on port 8080 in namespace `orders`, and the Service is internal-only:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-metrics
  namespace: orders
  labels:
    app: orders-api
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: metrics
      port: 8080
      targetPort: 8080
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: orders-api
  namespace: orders
  labels:
    app: orders-api
  annotations:
    arms.prometheus.io/discovery: "true"
spec:
  selector:
    matchLabels:
      app: orders-api
  namespaceSelector:
    matchNames: ["orders"]
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 30s
      scrapeTimeout: 10s
```

This example requires the `monitoring.coreos.com/v1` CRD and Managed Service for Prometheus configured **to watch** matching `ServiceMonitor` resources. `namespaceSelector` matches the namespace holding the **Service**; `selector` matches the **Service labels**, not Pod labels. If your cluster's discovery/collector documentation specifies another mechanism, follow what that environment supports. Never create a `ServiceMonitor` alongside annotation/console discovery targeting the same endpoints.

For tighter isolation, production apps often use a dedicated management port or metrics Service plus a NetworkPolicy allowing only the collector. When sharing one HTTP port, ensure Ingress/public ALB never routes `/actuator/*`.

### 5.3. Checking from Kubernetes and the Data Source

```bash
kubectl -n orders get svc orders-api-metrics -o wide
kubectl -n orders get servicemonitor orders-api -o yaml
kubectl -n orders get pods -l app=orders-api -o wide

# With appropriate permissions, verify metrics from the Service via a debug Pod
# or temporary port-forward to a secure admin workstation:
kubectl -n orders port-forward svc/orders-api-metrics 18080:8080
curl -fsS http://127.0.0.1:18080/actuator/prometheus
```

`port-forward` blocks interactively in a terminal session, so run `curl` in a second terminal while forwarding is active. Keep port-forwards bound to localhost and terminate them once verification finishes.

In the Prometheus query editor, test:

```promql
up{job=~".*orders-api.*"}
```

`job` and `instance` are assigned by scrape configuration and may differ from `orders-api`; check actual labels under **Targets** and adjust matchers. `up=1` means Prometheus scraped the target cleanly, **not** that the business API meets SLOs. `up=0` means scraping failed; **do not jump to concluding the Java process crashed**, as NetworkPolicy, auth, TLS, port, or collector issues can cause it.

## 6. Creating a Grafana Workspace and Connecting Data Sources

A typical Alibaba Cloud workflow:

1. In **Managed Service for Grafana**, create/select a workspace matching your region, edition, and permissions. Per current guidance, some dashboard customization features are absent in **Shared Edition** and require Pro/Advanced or another supported edition.
2. In the workspace, open **Cloud Service Integration**, select **Prometheus Monitoring** or **ARMS Application Monitoring**, and sync data sources and dashboards where available. Depending on edition, CloudMonitor/SLS may also be supported as data sources.
3. In Grafana → **Connections/Data sources**, verify the Prometheus instance, region, authentication, query permissions, and `Save & test` (or equivalent health check).
4. In Grafana → **Explore**, run a simple query like `up` to confirm live data and scrape timestamps.
5. Create a folder `Production / Orders` and a new dashboard; configure sensible refresh rates and ranges to avoid heavy queries.

If using self-managed Grafana, connect via the Alibaba Cloud-provided Prometheus query endpoint, storing endpoints/tokens in a secret manager or centrally managed data source configuration; **never** embed usernames/passwords in exported dashboard JSON or public URLs.

ARMS Application Monitoring can sync as a data source providing metrics like `arms_http_requests_count`, whereas Spring Boot Micrometer typically emits `http_server_requests_seconds_count`. Write queries against the **source actually ingested**; never sum ARMS and Micrometer request counts together if both measure the same requests. Per ARMS documentation updated in 2026, apps ingested solely via **Managed Service for OpenTelemetry** may have only *business metrics* without JVM/system metrics; if those are missing, collect them separately via Micrometer or a supported agent.

## 7. Core PromQL for Service Dashboards

Examples assume **Micrometer classic Prometheus histograms** from Spring Boot with labels:

```text
application="orders-api"
environment="production"
uri="/api/orders/{id}"      # route template, containing no real IDs
status="200" or "500"
```

Before using them, inspect actual metric names and labels in **Explore** or raw `/actuator/prometheus`. If using ARMS metrics or OpenTelemetry conventions, adapt expressions to the real metric/counter/histogram types.

### 7.1. Request Rate (req/s)

```promql
sum(
  rate(http_server_requests_seconds_count{
    application="orders-api",environment="production"
  }[5m])
)
```

`rate(counter[5m])` estimates per-second increase from a counter and handles counter resets safely. Never plot raw cumulative counter values as requests/second. For very sparse traffic, widen the window to `15m`; for high traffic needing faster reaction, test `1–5m` depending on scrape interval.

To inspect top routes:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="orders-api",environment="production"
  }[5m])
)
```

Never let full URLs containing `orderId`, emails, query strings, or session IDs become `uri` labels. Routes must be templates like `/api/orders/{id}`; if your exporter fails to normalize them, restrict/filter labels in the app.

### 7.2. Error Rate

```promql
100 *
sum(
  rate(http_server_requests_seconds_count{
    application="orders-api",
    environment="production",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_server_requests_seconds_count{
      application="orders-api",
      environment="production"
    }[5m])
  ), 1e-9
)
```

This expression estimates the **HTTP 5xx response percentage (%)**, not all business errors. Certain HTTP 4xx responses are expected client errors, while some apps return `200` for business failures. Define `success`/`error` according to your service SLI. `clamp_min` avoids division by zero; when there are **no requests**, the panel may show `0` or `No data` depending on series presence, which must never be misread as "100% healthy."

For individual routes:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="orders-api",
    environment="production",
    status=~"5.."
  }[5m])
)
```

Place this panel beside request rate so a single failing request in a low-traffic window is not misinterpreted.

### 7.3. p95/p99 Latency

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",
      environment="production"
    }[5m])
  )
)
```

Change `0.95` to `0.99` for p99. With Prometheus classic histograms, the `le` label is **mandatory** for computing quantiles from buckets; never forget `sum by (le, uri)` when aggregating across Pods/instances.

**Never take `avg` of per-Pod p95/p99 values** to obtain service-wide p95/p99. Never add child span p95s together to estimate endpoint p95. `histogram_quantile` is an **estimate** based on buckets, requiring sufficient samples and well-placed buckets near SLO thresholds; for native histograms or other OpenTelemetry metrics, syntax and metric names differ.

### 7.4. Percentage of Requests Meeting an SLO Threshold

Assume an SLO: successful HTTP requests should complete within **300 ms**. Using bucket `le="0.3"`:

```promql
100 *
sum(rate(http_server_requests_seconds_bucket{
  application="orders-api",
  environment="production",
  le="0.3"
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api",
    environment="production"
  }[5m])), 1e-9
)
```

This measures the percentage of **all HTTP requests** completing in ≤300 ms, including error responses if any. To measure an SLI of "successful within 300 ms," filter/tag outcome appropriately in the numerator or use a dedicated SLI metric so fast error responses are not counted as good. Dashboards must clearly state the denominator/request population.

### 7.5. JVM Heap, GC, and Threads

Verify available metrics before using; names below are **common Micrometer Prometheus examples**:

```promql
# Heap used per instance (bytes):
sum by (instance) (
  jvm_memory_used_bytes{
    application="orders-api",area="heap"
  }
)

# Total GC pause seconds per second, per instance:
sum by (instance) (
  rate(jvm_gc_pause_seconds_sum{
    application="orders-api"
  }[5m])
)

# Live Java threads:
sum by (instance) (
  jvm_threads_live_threads{
    application="orders-api"
  }
)
```

**Heap used** does not reflect total container RSS; native buffers, metaspace, thread stacks, JVM overhead, and page cache also consume cgroup RAM. The GC pause query above measures **pause seconds per second** across samples, not p95 GC pause duration. When investigating spikes, inspect GC logs or JFR for the same window.

### 7.6. HikariCP: Active, Pending, and Max

```promql
hikaricp_connections_active{application="orders-api"}
hikaricp_connections_pending{application="orders-api"}
hikaricp_connections_max{application="orders-api"}
```

When `active≈max` and `pending>0` persist, suspect pool saturation. Still verify root cause using query duration, threads holding connections, slow SQL on RDS/PolarDB, and `Pod count × maximumPoolSize`. A slow SQL query can hold connections and create queues; blindly increasing pool size can overload the database further.

### 7.7. ACK: CPU Usage and Throttling

If the cAdvisor/Prometheus pipeline provides these metrics:

```promql
# Container CPU cores used per Pod:
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="orders",container="orders-api",
    container!="",image!=""
  }[5m])
)

# Percentage of CFS periods throttled, per Pod:
100 *
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="orders",container="orders-api"
  }[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="orders",container="orders-api"
    }[5m])
  ), 1e-9
)
```

A high throttled-period ratio **does not by itself prove latency increased due to CPU limits**, though if p99 is simultaneously high, CPU usage sits near the limit, and JFR/CPU profiles show CPU-bound work, it warrants investigation. Some collectors or cgroup versions do not expose these CFS metrics; read `cpu.stat` inside the container or use verified equivalent metrics.

### 7.8. Alerting on Missing Targets vs. Application Errors

```promql
up{job=~".*orders-api.*"} == 0
```

This query catches only **still-present `up` series** equal to `0`. If a target vanishes from service discovery, its series may **disappear completely**, and this rule will not fire. For critical targets, also alert on **target completeness** (e.g., scraped target count vs. desired replicas), `absent()` on fixed matchers, or Kubernetes availability metrics. Never conclude "the entire service is dead" from `up=0` before checking target discovery.

## 8. Building Dashboards in Grafana

### 8.1. Variables and Layout

Create dashboard variables aligned with metric labels:

| Variable | Sample values | Benefit |
| --- | --- | --- |
| `environment` | `development`, `staging`, `production` | Isolates environments; avoids mistaking test alerts for production. |
| `cluster` | normalized cluster ID label | Compares ACK clusters. |
| `namespace` | `orders`, `billing` | Narrows workload scope. |
| `application` | `orders-api`, `payment-api` | Switches between services. |
| `uri` | `/api/orders/{id}` | Selects route templates. |
| `instance` or `pod` | Specific Pod/target | Drills down from overview into failing replicas. |

Example Grafana template query:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="$application",
    environment="$environment"
  }[5m])
)
```

Variables must be defined in the dashboard beforehand. For multi-select/`All`, regex matchers such as `application=~"$application"` and corresponding Grafana interpolation settings may be required; do not blindly replace `=` with `=~` in every query. Inspect the actual sent query in **Query Inspector** when data fails to appear.

### 8.2. Choosing Panels Matched to Data Types

- **Stat/Gauge:** single current value such as error rate, ready Pod count, or SLO status. Display thresholds and units.
- **Time series:** trends for latency, QPS, pools, CPU; set explicit axis units like `ms/s`, `req/s`, `bytes`, `%`.
- **Heatmap:** histogram distribution for inspecting tail latency and bucket shifts.
- **Table:** top routes by p95, Pod status, active alert list; avoid raw tables dumping tens of thousands of series.
- **Annotations:** deploy/config change/incident timestamps to align onset of anomalies.
- **Data links:** jump from panels to ARMS Trace Explorer, SLS log queries, RDS slow SQL, or drill-down dashboards; use permissioned links and never embed tokens in URLs.

For a service dashboard, place **RED/SLO at the top**, followed by **saturation** and **dependencies**. A cluttered dashboard full of gauges that points to no concrete action wastes responder time.

### 8.3. Units, Time Ranges, and Refresh Rates

If duration metrics are in `seconds`, set the panel unit to `seconds` in Grafana; Grafana auto-scales low values to `ms`, so never multiply by `1000` in the query **and** set the unit inconsistently. If error rate is multiplied by `100`, choose `percent (0–100)`; if kept as a 0–1 ratio, pick the `0–1` percent unit. Specify timezone/UTC clearly when correlating with SLS/ARMS/ALB.

Match query ranges and resolution to `rate` windows and scrape intervals. A 5-second auto-refresh across a heavy dashboard when scrape interval is 30 seconds generates unnecessary query load; for labs 30–60 seconds is suitable, while production depends on operational needs and data source capacity. When investigating p99 incidents, widen the range enough to see the prior baseline and load ramp.

### 8.4. Access Control and Dashboard-as-Code

Separate folders by team/environment using workspace access control and RAM/RBAC to assign Viewer/Editor/Admin roles. For critical dashboards, export JSON for review in Git/IaC or use supported provisioning; back up regularly and re-test queries after data source changes. Never commit credentials, data source tokens, authenticated URLs, or snapshots containing customer data.

With Managed Service for Grafana, note that Alibaba Cloud auto-synced dashboards can change across upgrades; keep custom dashboards in dedicated folders and track changes under version control.

## 9. Designing Useful Alerts

**Dashboards** help operators investigate; **alerts** proactively wake responsible responders when SLOs are at risk or service availability drops. They are related yet distinct: not every metric spike warrants paging an on-call engineer.

### 9.1. Illustrative Thresholds and Evaluation Conditions

| Signal | Illustrative rule for `orders-api` | Why conditions matter |
| --- | --- | --- |
| Error rate | 5xx > 2% for 10 minutes with sufficient traffic | Prevents paging for 1 error during near-zero traffic. |
| p95 latency | p95 > 800 ms for 10 minutes with enough samples | Tracks user-facing target without firing on brief bursts. |
| Availability | Ready Pods below deployment minimum | Detects lost capacity even before traffic arrives. |
| Hikari saturation | Sustained high pending + active near max | Points to verifiable cause instead of alerting on CPU alone. |
| Container OOM/restart | Restart/`OOMKilled` counts rise | Catches disruptions and crash loops. |
| Missing metrics | Scraped targets missing vs. desired endpoints | Prevents silent failure when monitoring stops reporting. |
| SLO burn rate | High error-budget burn rate over short and long windows | Focuses alerts on objective impact rather than arbitrary static thresholds. |

Example error-rate alert query (when metrics carry Micrometer's `status` label):

```promql
(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api",status=~"5.."
  }[10m]))
  /
  clamp_min(
    sum(rate(http_server_requests_seconds_count{
      application="orders-api"
    }[10m])), 1e-9
  )
) > 0.02
and
sum(rate(http_server_requests_seconds_count{
  application="orders-api"
}[10m])) > 5
```

The `5 requests/second` floor is an **illustrative volume guard** and must be tuned to real traffic and alerting needs. If multiple environments share one Prometheus instance, add `environment`/`namespace`/`service` matchers to avoid mixing traffic. On Alibaba Cloud, rules can be configured in **Managed Service for Prometheus → Prometheus Alert Rules** with matching durations, levels, and notification policies. Validate syntax in the query editor before saving rules.

### 9.2. SLOs and Burn Rate

For example, a **99.9%** availability SLO over a 30-day window gives a request-based error budget of **0.1%**. If the system experiences a **1%** error ratio for 1 hour under steady traffic, the error-budget burn rate relative to the allowable average is roughly **10×**. This is **burn rate**, not `p99`.

You do not need to wait 30 days to catch severe outages: configure **multi-window alerts** (e.g., fast window 5m/1h and slow window 1h/6h) with burn-rate thresholds derived from your actual SLO. Compute the denominator properly, exclude non-SLI errors per contract, and ensure sufficient sample counts. Fast alerts shrink time-to-detect; slow windows filter transient noise.

### 9.3. Notification Routing, Silences, and Runbooks

In **Prometheus Alert Rules** and **ARMS/Managed Service for Prometheus alert management**, an operational setup typically comprises:

1. **Detection rule:** PromQL or preset rule, threshold, duration, severity `P1–P4`, labels, and annotations (service, environment, team, runbook link).
2. **Notification policy:** label matching, deduplication/grouping, on-call schedules, recipients, and channels (email/SMS/phone/DingTalk/webhook, per configuration).
3. **Silence policy:** temporarily mutes alerts within an explicit maintenance scope; silences may evaluate before notification policies. Always assign an owner and expiration time.
4. **Escalation/repeat:** reminds and escalates unresolved alerts, tracking acknowledgment and recovery.

Every critical alert should link to a **runbook URL**, a scoped dashboard link (service/region/time range), an owner, and first-check actions. Test real delivery channels in a test environment and avoid routing one incident unintentionally through multiple overlapping policies. Add dedicated `No data` alerts to catch monitoring loss; never treat `No data` as `OK`.

## 10. Missing Data and Common Dashboard Pitfalls

| Symptom | Possible cause | Practical checks |
| --- | --- | --- |
| Panel shows **No data** while app runs | Target undiscovered, wrong endpoint, metric never emitted | Service Discovery/Targets, `up`, `/actuator/prometheus`, label matchers. |
| `up=0` | NetworkPolicy, wrong port/path, TLS/auth, exporter timeout, Pod not ready | Target error message, Service/Endpoints, collector logs, reachability from collector. |
| Targets disappear entirely | Wrong selector, ServiceMonitor not synced, namespace mismatch, Pod label change | CRD/config, target count, namespace/service selector, discovery annotations. |
| Request rate doubles after monitoring change | Two scrape jobs hitting same endpoint, or summing ARMS + Micrometer | Compare `job`/`instance` labels, ServiceMonitor vs. PodMonitor, sync configs. |
| Very high p95 despite low sample count | Coarse histogram buckets, short window, too few requests | Inspect `_count`, bucket boundaries, window, and raw traces. |
| Service-wide p99 looks lower than a few failing Pods | Broken aggregation query or missing data | Check `sum by (le)`, Pod filters, histogram metrics, and sample counts. |
| Query timeouts / slow Grafana | Excessive time range, huge series count, broad regex, high cardinality | Query Inspector, trim labels, recording rules, adjust intervals and refresh. |
| App metrics work in Grafana but JVM metrics missing | ARMS source only ingests business metrics or lacks Micrometer/JVM agent | Confirm data source origin, JVM exporter, and agent type. |
| Grafana has metrics but ARMS has no traces | Metrics and traces use separate pipelines; sampling/filters off | Check tracing instrumentation, sampling, and `service.name`; never assume requests did not happen. |
| Alert not sending notifications | Rule not firing, no matching notification policy, active silence, channel error | Alert rule state, policies, event history, silences/recipients, test alert. |
| Unexpected cost spike | High cardinality, duplicate scrapes, too many buckets, large retention/range queries | Series count/top labels, scrape config, billing/edition, sample ingest. |

### Troubleshooting Flow for Missing Data

```mermaid
flowchart TD
    A["Grafana: No data"] --> B{"Does PromQL at data source\nreturn metrics?"}
    B -->|Yes| C["Check panel time range,\nlabel variables, units, and transforms"]
    B -->|No| D{"Does target appear in\nService Discovery?"}
    D -->|No| E["ServiceMonitor/PodMonitor, selectors,\nnamespace, sync, duplicate discovery"]
    D -->|Yes| F{"Is target UP?"}
    F -->|No| G["NetworkPolicy, path/port,\nauth, TLS, readiness"]
    F -->|Yes| H["Has app emitted metric yet?\nWrong name/label? Enough samples in rate window?"]
```

Trace from the point of missing data back to the collection source, changing only one layer at a time (Grafana, exporter, or backend). When requesting support, capture **secret-redacted** screenshots and configs—never paste bearer tokens, credentials, or customer identifiers into public tickets.

## 11. Cost and High Cardinality

Every label combination creates a separate **time series**. Suppose `http_server_requests_seconds_bucket` has:

```text
10 route templates × 5 statuses × 4 methods × 8 instances × 15 buckets
    = 24,000 bucket series
```

That counts only buckets; `_sum`, `_count`, and other metrics add even more series. Adding `userId` with 100,000 values multiplies combinations dramatically, driving up memory, query latency, and ingestion/retention fees. Therefore:

- Use **route templates** instead of raw paths; never put `traceId`, `requestId`, `orderId`, emails, session tokens, or exact timestamps into metric labels.
- Restrict label sets to what dashboards/alerts need; move dynamic IDs into permissioned logs/traces.
- Pick sensible histogram buckets around SLOs; do not enable percentile histograms unconditionally on every timer.
- Use recording rules for expensive, frequently queried expressions, while checking retention/storage so you do not duplicate data unintentionally.
- Choose scrape intervals by observability value; 15s–60s suits different services depending on SLO requirements and collector capacity.
- Audit duplicate scrapes and unused metrics; monitor series counts, sample rates, retention, and billing.

### 11.1. Securing Observability Data

Metrics can reveal topology, hostnames, bucket names, account IDs, and business KPIs. Enforce RBAC/RAM on Grafana workspaces, isolate production/staging data sources, enable auditing, and require MFA/SSO where available. Store Prometheus data source API keys in a secret manager. When exporting dashboard JSON, strip credentials.

Never put SQL literals, emails, access tokens, user IPs, or request payloads inside labels or annotations. When linking out to SLS/ARMS, enforce least-privilege access and never place auth tokens inside shareable URLs.

## 12. Investigating an Incident with Dashboards: Walkthrough

**Hypothetical incident:** from 09:40 to 10:05 UTC, users experience slow order creation; `orders-api` p99 rises from 400 ms to 2.3 s, 5xx climbs from 0.2% to 1.4%, and QPS increases slightly. From dashboards, operations observes:

| Indicator | Observation | Interpretation |
| --- | --- | --- |
| HTTP p99 and error rate | Both spike on order-creation endpoint | Clear user impact; prioritize this route. |
| Pod CPU | 35–55%, well below CPU quota | Unlikely to be purely CPU-bound, though threads/locks are not ruled out yet. |
| JVM GC pause | No significant spike | No evidence GC is the main bottleneck. |
| Hikari active/pending | Active hits `max=10`, pending climbs | Many requests are queued waiting for DB connections. |
| RDS slow SQL/locks | One transaction jumps from 40 ms to ~1 s | DB locks/queries may be holding connections open. |
| ARMS traces | Child JDBC span dominates critical path | Matches the DB/pool wait hypothesis. |
| Pod restarts | None | OOM/restarts are not the priority. |

**Remediation:** compare Hikari acquisition duration against RDS query execution/lock waits, inspect long-running transactions holding connections, and pinpoint locking queries. Optimize transaction scope/SQL/locks and re-measure under the same load; consider raising pool size only if the database has spare capacity, because `Pods × pool size` amplifies DB connection load.

**Never conclude from a single chart:** high Hikari pending counts can stem from slow SQL, DB/network timeouts, or connection leaks. Traces and SQL diagnostics establish cause-and-effect order.

## 13. Hands-On Lab

Run in a test environment using `orders-api` or an equivalent Java service on ACK, with permissions for Managed Service for Prometheus/Grafana and authorized metrics. Never induce fault loads in production.

### Exercise A — Connect and Verify Data

1. Add `spring-boot-starter-actuator` and `micrometer-registry-prometheus`; expose `/actuator/prometheus` internally.
2. Create a Service and choose **one** discovery/scrape method (verify `ServiceMonitor` if supported by the cluster); confirm target status is `UP`.
3. In Grafana Explore, query `up`, `jvm_memory_used_bytes`, and `http_server_requests_seconds_count`; if HTTP metrics are absent, send test requests first.
4. Record scrape interval, actual labels, and data source origin; distinguish target health from application health.

### Exercise B — RED and SLO Dashboard

1. Build dashboard `Orders API — Production Overview` with variables `environment`, `application`, and `uri`.
2. Add panels for requests/s, 5xx%, p95, and p99 from classic histograms with explicit units.
3. Generate low, medium, and high test traffic; observe sample counts and histogram distributions.
4. Exercise a route with an intentional ~600 ms delay; verify p95 shifts over time on the right route.
5. Explain why `avg(p95_by_pod)` is wrong and why p99 fluctuates heavily under very low traffic.

### Exercise C — USE and JVM Dashboard

1. Add panels for Pod CPU usage, CPU throttling (if metrics exist), container memory, and restart counts.
2. Add panels for JVM heap/GC/threads, Hikari active/pending/max, and one custom business metric.
3. Simulate slow DB queries or a stubbed wait (never against production RDS); compare HTTP p99 against Hikari pending and DB duration.
4. Document cases where CPU stays low while requests stall; diagram the request path and queue.

### Exercise D — Alerts and Investigation

1. Create a test rule for error rate or p95 exceeding a threshold over a few minutes; attach severity, service, owner, and runbook link.
2. Create a notification policy targeting a permitted test group; verify firing/recovered events and a time-bounded silence.
3. Temporarily disable the metrics endpoint in test; observe `up=0` or missing targets and explain how to tell them apart.
4. Add a deploy annotation or change marker, trace a slow request in ARMS/SLS, and consolidate evidence on the dashboard.
5. Export credential-free dashboard JSON; document series counts/estimated cost and active scrape rules.

### Acceptance Criteria

- [ ] Verified data source, healthy target scraping, no duplicate jobs/endpoints.
- [ ] Dashboard displays request rate, error rate, and p95/p99 with accurate metrics/labels and explicit units/windows.
- [ ] Includes JVM, ACK Pod, HikariCP, and at least one dependency panel where data exists.
- [ ] Uses route templates and low-cardinality labels without sensitive data.
- [ ] Diagnoses an anomaly using at least two independent observability signals (e.g., Prometheus + ARMS/SQL logs).
- [ ] Alert tested in a test environment with proper notification policy and runbook link.
- [ ] Reviewed security, data source permissions, sample ingest/retention costs, and dashboard backup capability.

## 14. Self-Check Questions

1. How does Grafana's role differ from Prometheus's? What happens if you create a dashboard without any scrape job?
2. Which layers do RED and USE apply to? Why is 45% CPU insufficient to conclude an API has no bottleneck?
3. In classic histograms, why does `histogram_quantile(0.95, sum by (le) (...))` require the `le` label?
4. Why is averaging per-Pod p95 values not the service-wide p95?
5. How does `rate(counter[5m])` differ from raw counter totals, and what does `rate` handle when a Pod restarts?
6. Does `up=1` mean the order API is meeting its SLO? Why or why not?
7. If a target disappears completely from service discovery, will `up == 0` always fire? What else must you check?
8. You already have `http_server_requests_seconds_count` from Micrometer and also see `arms_http_requests_count`; what happens if you sum them as separate traffic?
9. Why should `orderId` not be a metric label even though it helps look up a specific order?
10. When both Hikari pending and p99 climb, what data distinguishes pool exhaustion from slow SQL?
11. Give three reasons `No data` can appear even when the Java service is running fine.
12. An alert rule is firing yet sends no notifications—which layers should you inspect?

## 15. References

Official documentation for verification by **region, edition, Spring Boot/Micrometer version, Grafana, and collector**:

1. Alibaba Cloud, [What is Managed Service for Prometheus?](https://www.alibabacloud.com/help/en/prometheus/product-overview/what-is-managed-service-for-prometheus) — metric architecture, collectors, storage, and querying.
2. Alibaba Cloud ACK, [Configure Managed Service for Prometheus](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/use-managed-service-for-prometheus-to-monitor-an-ack-cluster) — ACK integration, editions, retention, dashboards, and alerts.
3. Alibaba Cloud, [Cloud service integration in Managed Service for Grafana](https://www.alibabacloud.com/help/en/grafana/manage-cloud-services) — syncing ARMS/Prometheus/CloudMonitor/SLS data sources.
4. Alibaba Cloud, [Use Application Monitoring metrics to create a custom Grafana dashboard](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-application-monitoring-metrics-to-generate-custom-grafana-dashboards) — workspaces, data sources, and editions.
5. Alibaba Cloud, [Application Monitoring metrics](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/application-monitoring-metrics) — ARMS metric names and ingestion scope.
6. Alibaba Cloud, [Enable ServiceMonitor and PodMonitor synchronization](https://www.alibabacloud.com/help/en/arms/prometheus-monitoring/synchronize-the-servicemonitor-and-podmonitor-in-a-cluster) — discovery, annotations, and avoiding duplicate collection.
7. Alibaba Cloud, [Troubleshoot ServiceMonitor or PodMonitor](https://www.alibabacloud.com/help/en/arms/prometheus-monitoring/why-does-the-servicemonitor-or-podmonitor-not-take-effect) — verifying Targets and discovery.
8. Alibaba Cloud, [View Grafana dashboards for Prometheus](https://www.alibabacloud.com/help/en/arms/prometheus-monitoring/view-grafana-dashboards-1) — viewing per-instance dashboards.
9. Alibaba Cloud, [Create and manage Prometheus alert rules](https://www.alibabacloud.com/help/en/prometheus/user-guide/create-an-alert-rule-for-a-prometheus-instance) — PromQL rules, durations, notification behavior.
10. Alibaba Cloud, [Notification policies](https://www.alibabacloud.com/help/en/prometheus/user-guide/create-a-notification-policy) — routing, silences, escalation, and recovery.
11. Spring Boot, [Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer, Prometheus, JVM, HikariCP, and histograms.
12. Prometheus, [Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — `histogram_quantile`, classic/native histograms, and aggregation.
13. Prometheus, [PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `histogram_quantile`, `absent`.
14. Grafana, [Configure dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/) — template variables, selectors, and multi-select.
15. Grafana, [Dashboard best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/) — panels, layouts, units, and maintainability.
