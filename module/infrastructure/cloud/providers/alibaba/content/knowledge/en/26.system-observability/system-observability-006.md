# Managed Service for Prometheus and Kubernetes Metric Collection

## 1. Why Observe Kubernetes with Metrics?

A Kubernetes system can have all Pods in a **Running** state while users still receive HTTP 500 responses, experience rising latency, or fail to complete orders. Conversely, a Pod restart may merely be a symptom of memory exhaustion, misconfiguration, or an application bug. For reliable operations, we must observe **user-facing behavior**, **workload health**, and **resource utilization** simultaneously.

**Managed Service for Prometheus** is Alibaba Cloud's managed Prometheus metric service. It supports time-series metric collection, storage, and querying, integrating with **Container Service for Kubernetes (ACK)** and compatible dashboarding/alerting tools. Depending on cluster type and version, collectors, integration setup, limits, and billing policies may vary; verify capabilities for your specific environment.

This lesson belongs to the **System Observability** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It ties into building and operating applications on Alibaba Cloud that are secure, scalable, observable, and cost-controlled. We will practice collecting metrics from Pods, Nodes, the Kubernetes API, and applications, then use PromQL to pinpoint faults and configure alerts.

After this lesson, learners will be able to:

1. Explain the metric pipeline from ACK to Managed Service for Prometheus.
2. Distinguish container metrics, Kubernetes object state metrics, and application metrics.
3. Expose HTTP metrics and configure scrape targets accurately.
4. Write PromQL queries for CPU, memory, restarts, replicas, request rate, errors, and p95 latency.
5. Design dashboards/alerts, troubleshoot collection failures, and prevent high cardinality.

## 2. Prometheus and Core Concepts

### 2.1. Time Series, Metrics, and Labels

Prometheus represents measurements as **time series**. A series is uniquely identified by a **metric name** and a set of **labels**, carrying a timestamped value.

~~~text
http_requests_total{service="orders",method="GET",status="200"} 1842
container_memory_working_set_bytes{namespace="shop",pod="orders-7ccf"} 268435456
~~~

In this example, `service` and `status` are analytical dimensions. If `status` changes from 200 to 500, that creates a separate series. Every label combination multiplies the total series count, so label design directly impacts cost and query performance.

| Metric type | Characteristics | Example | How it is used |
| --- | --- | --- | --- |
| Counter | Cumulative value that normally only increases, resetting on process restart | `http_requests_total` | `rate()`, `increase()` |
| Gauge | Instantaneous value that can go up or down | `container_memory_working_set_bytes` | Current level and trends |
| Histogram | Observation distribution across buckets, count, and sum | `http_server_requests_seconds_bucket` | Estimated quantiles via `histogram_quantile()` |
| Summary | Client-side quantile summary | Client-emitted Summary | Use count/sum; never average quantiles across Pods |

Actual metric names and types vary by SDK, exporter, configuration, and version. Never assume every cluster emits every metric listed in the table.

### 2.2. Scrape, Exporter, and Backend

In the traditional Prometheus model, a **collector/scraper** periodically calls a target's HTTP endpoint to fetch metrics (*pull*). An **exporter** translates system state into Prometheus metrics, such as `node-exporter` for Nodes and `kube-state-metrics` for Kubernetes object states. The **backend** stores series and serves PromQL queries.

~~~mermaid
flowchart LR
    subgraph K["ACK / Kubernetes"]
        A["Application /metrics"]
        B["kube-state-metrics"]
        C["Kubelet / cAdvisor"]
        D["node-exporter"]
        E["Collector / Scraper"]
        A --> E
        B --> E
        C --> E
        D --> E
    end
    E --> M["Alibaba Cloud\nManaged Service for Prometheus"]
    M --> Q["PromQL"]
    Q --> G["Dashboard / Grafana"]
    Q --> R["Alert rules"]
    R --> N["Notifications / runbook"]
~~~

Merely exposing `/metrics` does not guarantee scraping: the collector must discover the target, have network/port access, and ship data successfully. Conversely, enabling ACK monitoring does not automatically generate custom business metrics.

### 2.3. Operational Concepts

- **Target:** address and path scraped by the collector, usually tied to a Pod or exporter endpoint.
- **Scrape interval:** sampling cadence, e.g., 30 seconds. Shorter intervals increase sample volume and overhead.
- **Scrape timeout:** wait limit per scrape; must be shorter than the interval.
- **Service discovery:** dynamically discovers Pods, Services, and EndpointSlices as workloads scale or roll out.
- **Relabeling:** selects or modifies target and metric labels; misconfiguration can accidentally drop valid data.
- **Retention:** duration metrics are stored; balance incident investigation needs, policies, and pricing.
- **Recording rules:** precompute frequently used PromQL expressions to lower query cost or standardize indicators.
- **Alert rules:** evaluate expressions over time to notify on threshold violations.

## 3. Metric Sources in Kubernetes

Kubernetes exposes multiple metric sources with distinct roles:

| Source | Data type | Example metrics | Notes |
| --- | --- | --- | --- |
| Kubelet/cAdvisor | Container CPU, memory, I/O | `container_cpu_usage_seconds_total`, `container_memory_working_set_bytes` | Accessibility and labels depend on version/config |
| `kube-state-metrics` | Object state from the Kubernetes API | `kube_deployment_status_replicas_available`, `kube_pod_container_status_restarts_total` | Does not measure HTTP speed or actual app CPU |
| `node-exporter` | Node OS CPU, RAM, filesystem, network | `node_cpu_seconds_total`, `node_filesystem_avail_bytes` | May require installation; managed nodes have specific constraints |
| Application/Micrometer | Requests, errors, latency, JVM, business logic | `http_server_requests_seconds_count`, `jvm_memory_used_bytes` | App must be instrumented and expose endpoint |
| Service exporters | Databases, Redis, ingress, queues | Varies by exporter | Check data permissions and cost |
| Kubernetes control plane | API server, scheduler, controller | Varies by cluster type | Managed ACK control planes may not expose metrics like self-managed clusters |

Organize dashboards into three tiers:

1. **Cluster/Node:** Node readiness, CPU/memory/disk saturation, Pending Pods.
2. **Workload:** desired vs. available replicas, container restarts, OOMKilled, throttling, rollout history.
3. **Application:** request rate, 5xx error rate, p95/p99 latency, queue size, and business task completion rate.

For example, if a Pod is `Running` while **readiness** is false, the Service will not route traffic to it. Thus, `Running` status never replaces available replica counts or user-experienced error rates.

## 4. Enabling Managed Service for Prometheus for ACK

### 4.1. Prerequisites

Before configuring, identify the **ACK cluster**, **region**, namespaces, workloads to monitor, RAM/Kubernetes permissions, and projected budget. Verify product support for your cluster type, Kubernetes version, network plugin, and collector. Ensure the collector has network reachability to Pods/exporters and to the backend if required by the deployment architecture.

Read-only Kubernetes commands to verify cluster context:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
kubectl get pods -A
kubectl get services -A
~~~

Always confirm your context points to the **right cluster**, especially when one admin workstation manages multiple environments.

### 4.2. General Integration Workflow

1. Open **Managed Service for Prometheus** in the Alibaba Cloud Console or observability integration in the **ACK Console**.
2. Choose the right region and ACK cluster. Link or initialize the Prometheus instance/workspace as supported by the product.
3. Follow product instructions to install/verify required collectors or add-ons. Never manually install duplicate collectors with overlapping scrape configs without a deduplication plan.
4. Check collection status and run PromQL/dashboards to confirm fresh cluster metrics arrive.
5. Add application targets using discovery mechanisms or scrape configurations supported by the active collector.
6. Set up access controls, alerts, retention, and monitor sample rate/costs.

Button names, add-ons, and screens may vary across product versions. Integration is verified only when **the backend receives metrics with fresh timestamps and expected labels**, not merely when the console toggle succeeds.

### 4.3. Managed Service for Prometheus vs. Self-Managed Prometheus

| Aspect | Managed Service for Prometheus | Self-operated Prometheus |
| --- | --- | --- |
| Backend and storage | Largely managed by Alibaba Cloud per plan/tier | Operations team manages TSDB, backups, retention, scaling |
| Collectors and targets | Still requires checking cluster collection configs | Operations team configures and maintains everything |
| Queries/alerts | Built-in querying, dashboards, or alerting depending on plan | Must build and maintain components yourself |
| Cost | Based on billing mode, quotas, and selected options | Compute, storage, network, and engineering effort |
| Constraints | Subject to region, permissions, integration config, and service limits | Bounded by hardware capacity and team configuration |

Neither option eliminates the need to **instrument applications** and **control cardinality**.

## 5. Instrumenting a Spring Boot Application to Expose Metrics

Assume a team deploys an order-management API using **Spring Boot 3.x** in namespace **demo**. Before configuring collectors, the app must expose valid HTTP metrics.

### 5.1. Adding the Micrometer Prometheus Registry

With Maven, use versions managed by the Spring Boot BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
~~~

Example **application.yml**:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

This enables histogram buckets for HTTP metrics in supported Micrometer versions. When using Spring Security, Actuator endpoints may require explicit access rules. Allow collector access only via internal networks or supported authentication; never expose sensitive management endpoints to the public Internet.

While the app runs, test:

~~~bash
curl -fsS http://127.0.0.1:8080/actuator/prometheus
~~~

You should see samples such as **`jvm_memory_used_bytes`** or **`http_server_requests_seconds_count`** after actual requests occur. Histogram **`_bucket`** metrics appear only when histogram publishing is configured and active; they are not always present by default.

### 5.2. Illustrative Deployment and Service

The example below assumes namespace **demo**, an accessible application image, and an enabled Actuator readiness endpoint. **`registry.example.com`** is a placeholder and must be replaced with your lab registry/image.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-api
  template:
    metadata:
      labels:
        app: demo-api
    spec:
      containers:
        - name: demo-api
          image: registry.example.com/demo/demo-api:1.0
          ports:
            - name: http-metrics
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-api
  namespace: demo
  labels:
    app: demo-api
spec:
  selector:
    app: demo-api
  ports:
    - name: http-metrics
      port: 8080
      targetPort: http-metrics
  type: ClusterIP
~~~

If Spring Boot readiness probes are not enabled, turn them on or adjust the probe path to match your real endpoint. In a lab environment, create the namespace if missing and apply the manifest with appropriate permissions. Never deploy placeholder sample images to production.

Post-deployment verification commands:

~~~bash
kubectl -n demo get deployment demo-api
kubectl -n demo get pods -l app=demo-api
kubectl -n demo get service demo-api
kubectl -n demo get endpointslice -l kubernetes.io/service-name=demo-api
kubectl -n demo port-forward svc/demo-api 9090:8080
~~~

In a second terminal:

~~~bash
curl -fsS http://127.0.0.1:9090/actuator/prometheus
~~~

`port-forward` only verifies the endpoint serves metrics; it does not configure the collector. With two Pods, ensure the collector scrapes **each Pod/endpoint individually**; scraping a load-balanced Service address without per-Pod discovery mixes Counter values across replicas incorrectly.

## 6. Configuring Target Discovery and Scraping

### 6.1. ServiceMonitor and PodMonitor

In the **Prometheus Operator** ecosystem, `ServiceMonitor` selects Services and endpoints by label, while `PodMonitor` selects Pods. However, **not every Managed Service for Prometheus setup automatically reads these two CRDs**. Verify whether your ACK collector supports the CRDs, selectors, and target namespaces.

If the `ServiceMonitor` CRD exists and the collector is configured to read it, for example:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: demo-api
  namespace: monitoring
  labels:
    observability: demo
spec:
  namespaceSelector:
    matchNames:
      - demo
  selector:
    matchLabels:
      app: demo-api
  endpoints:
    - port: http-metrics
      path: /actuator/prometheus
      interval: 30s
      scrapeTimeout: 10s
~~~

Before applying:

1. The **`servicemonitors.monitoring.coreos.com`** CRD must exist; otherwise Kubernetes will reject the manifest.
2. Namespace **`monitoring`** must exist, or change `metadata.namespace` to a namespace watched by the collector.
3. The collector's **ServiceMonitor selector** must match label **`observability=demo`**.
4. The collector must have discovery permissions in namespace **`demo`** and reachability to Pod/Service port 8080.
5. No other scrape rule should already be collecting those same targets.

Post-scrape series labels (`job`, `instance`, `namespace`, `cluster`) depend on discovery and relabeling configs; inspect live data before writing queries. If your managed collector uses a different configuration UI, apply equivalent settings: namespace, Service/Pod selector, metrics path, port, interval, timeout, and security. Do not install a separate Prometheus Operator solely to use this example.

### 6.2. Scraping Is Not Pushing

Prometheus primarily uses a pull model suited for long-running Deployments. Short-lived jobs, OpenTelemetry pipelines, or specialized collectors may use push mechanisms where supported by the architecture. Avoid forcing regular Pods to push metrics into Pushgateway: doing so leaves stale series from deleted Pods behind and breaks target scrape health visibility.

If combining an OpenTelemetry Collector with a Prometheus collector, clearly separate pipelines to avoid writing duplicate metric sets to the backend.

## 7. Practicing PromQL with Kubernetes Metrics

Before applying queries, open the metric explorer and inspect actual **names**, **labels**, **metric types**, and valid data ranges. The samples below use common metrics; if your environment emits different names or labels, adapt them to your active exporters.

### 7.1. Is the Collector Scraping Targets Successfully?

~~~promql
up
~~~

Normally **`up=1`** means the last scrape succeeded, while **`up=0`** means the target was discovered but scraping failed. If a target **was never discovered**, no `up` series exists at all; do not treat the absence of `up=0` as proof the system is healthy.

If the collector attaches a `namespace` label:

~~~promql
up{namespace="demo"}
~~~

Not every setup attaches `namespace` to `up`. If results are empty, inspect actual labels before assuming Pods are down.

### 7.2. Pod CPU Usage in Cores

~~~promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="demo", container!="", image!=""
  }[5m])
)
~~~

The result typically represents average **CPU cores** consumed over a 5-minute window; `0.5` means roughly half a CPU core. CPU usage differs from CPU throttling. If an exporter omits the `image` label or names containers differently, adjust filters so you do not inadvertently drop every series.

### 7.3. Working Set Memory by Pod

~~~promql
sum by (pod) (
  container_memory_working_set_bytes{
    namespace="demo", container!="", image!=""
  }
)
~~~

Working set memory does not necessarily equal RSS or total Node memory. When investigating OOMs, compare against memory limits, container termination reasons, and spike timestamps rather than checking a single instantaneous sample.

### 7.4. Container Restarts over One Hour

~~~promql
sum by (pod) (
  increase(
    kube_pod_container_status_restarts_total{namespace="demo"}[1h]
  )
)
~~~

`increase()` extrapolates across the range, so results can be fractional even though restarts are discrete integers. Do not assume an error if a Pod restarted once during a planned maintenance rollout; inspect events and logs.

### 7.5. Desired vs. Available Replicas

~~~promql
kube_deployment_spec_replicas{
  namespace="demo", deployment="demo-api"
}
~~~

~~~promql
kube_deployment_status_replicas_available{
  namespace="demo", deployment="demo-api"
}
~~~

If available replicas stay below desired for an extended period, inspect readiness, image pulls, scheduling, quotas, resource requests, and container errors. When a Deployment is intentionally scaled to `0`, handle `desired=0` in ratio expressions to prevent division by zero and false alerts.

### 7.6. Application Request Rate

If Micrometer emits HTTP metrics and the collector attaches **`service=demo-api`**, query:

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    service="demo-api"
  }[5m])
)
~~~

The unit is **requests/second**. If the collector uses a different label such as `job`, swap the matcher. Never omit the service filter on a multi-app cluster, or requests across services will be summed together.

### 7.7. HTTP p95 Latency from Classic Histograms

If **`http_server_requests_seconds_bucket`** exists as a classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      service="demo-api"
    }[5m])
  )
)
~~~

The result is typically in **seconds**. Aggregating **`sum by (le)`** computes the distribution across the entire service. To break down by route, add the normalized `route` label to the grouping if present. Never average per-Pod p95 quantiles together. For native histograms or summaries, query syntax differs—verify the actual metric format.

### 7.8. HTTP 5xx Error Rate

Assuming the metric carries a `status` HTTP code label:

~~~promql
sum(rate(http_server_requests_seconds_count{
  service="demo-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    service="demo-api"
  }[5m])), 1e-9
)
~~~

The output is a ratio between `0` and `1` when traffic exists. When there are zero requests, guarding against division by zero keeps the query runnable, yet **zero traffic does not mean 0% errors or a healthy service**. Dashboards and alerts should handle zero-traffic states explicitly.

## 8. Operationally Meaningful Dashboards and Alerts

A useful dashboard guides on-call responders sequentially: **Are users affected?**, **Which workload?**, **Which resource or dependency is the cause?**

| Dashboard | Key panels | Objective |
| --- | --- | --- |
| Cluster overview | Node readiness, CPU/memory, Pending Pods | Detect infrastructure capacity gaps |
| Workload | desired/available replicas, restarts, OOM, throttling | Identify unstable Deployments |
| Application | request rate, 5xx errors, p50/p95/p99, queues | Measure quality of service |
| Dependency | database connections, cache errors, timeouts | Identify underlying bottlenecks |
| Metric pipeline | scrape targets, `up`, ingestion rate, cardinality | Ensure the monitoring system is trustworthy |

High CPU alone does not prove user impact; rising HTTP 500s at low CPU still demands priority. Assign high severity to SLO-violating error rates and latency, while restarts and missing replicas aid root-cause isolation.

### 8.1. Example Alert Rule in Prometheus Format

If the platform supports Prometheus rule syntax, you can structure rules as follows:

~~~yaml
groups:
  - name: demo-kubernetes
    rules:
      - alert: DemoPodRestarts
        expr: |
          sum by (namespace, pod) (
            increase(
              kube_pod_container_status_restarts_total{
                namespace="demo"
              }[15m]
            )
          ) > 3
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Pod {{ $labels.pod }} is restarting repeatedly"

      - alert: DemoDeploymentReplicaShortage
        expr: |
          kube_deployment_status_replicas_available{
            namespace="demo",deployment="demo-api"
          }
          <
          kube_deployment_spec_replicas{
            namespace="demo",deployment="demo-api"
          }
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Deployment demo-api lacks available replicas"
~~~

This syntax is illustrative. Declaration, activation, labels, routing, and annotation templating on Managed Service for Prometheus may vary by alerting feature. **`for: 5m`** requires the condition to remain true continuously for that duration to dampen noise, at the cost of extra detection delay. For severe outages, tune thresholds and durations to match recovery targets.

### 8.2. SLOs and Alert Governance

For example, an order API may set illustrative targets of **99.9% valid requests succeeding** and **p95 under 500 ms** during peak hours. Clearly define evaluation windows, denominators, client vs. server errors, minimum traffic floors, and service scope. Combining short and long evaluation windows detects incidents quickly while resisting transient noise.

Every critical alert should specify **severity**, recipients, linked dashboards, a runbook, recovery verification steps, and maintenance suppression procedures. Configure a dedicated **missing metrics** alert so collector failures are never mistaken for healthy applications.

## 9. When Metrics Are Missing: Layer-by-Layer Checks

~~~mermaid
flowchart TD
    Q["PromQL returns no data"] --> A{"Does exporter/app\nexpose metrics?"}
    A -->|No| A1["Check process, port,\npath, and access permissions"]
    A -->|Yes| B{"Did collector\ndiscover target?"}
    B -->|No| B1["Check selector, namespace,\nCRD, and discovery permissions"]
    B -->|Yes| C{"Did scrape succeed?"}
    C -->|No| C1["Check Service, EndpointSlice,\nNetworkPolicy, TLS, timeout"]
    C -->|Yes| D{"Is metric in backend?"}
    D -->|No| D1["Check relabel/drop,\ningestion, quota, remote write"]
    D -->|Yes| E["Check metric name, labels,\ntime range, and dashboard query"]
~~~

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| No `up` series for service | Target undiscovered or data not reaching backend | Target list, selector, namespace, scrape config |
| `up=0` | Wrong endpoint, timeout, TLS, NetworkPolicy, 401/403/404 | Scrape error message, port, path, reachability from collector |
| `up=1` but app metrics missing | Metric not yet emitted, dropped, or named differently | Endpoint output, relabeling, SDK version |
| Empty dashboard | Wrong label filter, cluster, region, or time range | Unfiltered query, label list, clock sync |
| Wrong numbers when scaling replicas | Scraping a load-balanced Service instead of each Pod | Actual target list, `instance`/`pod` labels |
| Sudden spike in series count | Dynamic labels, added exporter/buckets, or duplicate scrapes | Cardinality breakdown and target configs |
| Alert not firing | Rule unloaded, missing data, `for` unmet, routing error | Rule state, pending/firing, notification logs |

For `NetworkPolicy`, test connectivity **from the collector Pod to the target Pod/Service metrics endpoint**, not merely via `port-forward` from a laptop. For TLS or authentication, use secrets and official credential mechanisms; never commit tokens into manifests.

Also monitor the collector itself: scrape failures, queues, sample shipping status, and backend errors. If the monitoring pipeline breaks, silence means blindness, not health.

## 10. Cardinality, Cost, and Data Reliability

### 10.1. The Cost of Dynamic Labels

Each label combination creates a distinct time series. A metric with 4 HTTP methods, 5 status classes, and 50 routes can create up to:

~~~text
4 × 5 × 50 = 1,000 series
~~~

That is before multiplying by Pods, instances, or histogram buckets. Adding **`user_id`** with 100,000 values multiplies potential cardinality enormously. Labels holding emails, order IDs, full URLs, session tokens, client IPs, or trace IDs drive up costs and risk leaking sensitive data.

Keep labels bounded to stable, aggregatable dimensions such as **cluster, namespace, service, HTTP method, status class, and route template**. Normalize dynamic paths like **/orders/12345** to **/orders/{id}** in labels; keep `request_id` and `trace_id` inside controlled logs/traces.

### 10.2. Estimating Daily Sample Volume

With **10,000 active series** and a **30-second** interval, the theoretical estimate is:

~~~text
Scrapes/day = 86,400 / 30 = 2,880
Samples/day ≈ 10,000 × 2,880 = 28,800,000
~~~

This assumes one sample per series every cycle. Real numbers vary with target churn, stale markers, exporter failures, relabeling, native histograms, and pipeline behavior. **Do not treat sample counts as an official invoice**: check Alibaba Cloud pricing by region/plan, retention, sample counts, storage, network traffic, and add-on fees.

Shortening the interval from 30 seconds to 15 seconds on the same series roughly doubles scrapes. Higher resolution helps spot brief bursts faster, at the cost of extra overhead and potentially higher fees. Base intervals on SLOs and metric volatility.

### 10.3. Control Measures

1. Collect intentionally: enable only required exporters and namespaces.
2. Eliminate dynamic labels and personal identifiers; use route templates instead of full URLs.
3. Choose histogram buckets aligned with precision needs instead of creating excessive buckets.
4. Pick scrape intervals and retention based on real operational requirements.
5. Prevent multiple collectors or rules from scraping the same target.
6. Audit target relabeling and metric relabeling; misconfigured drop rules can wipe out entire metrics.
7. Track series counts, samples ingested, scrape failures, and costs per team/namespace where attribution exists.

### 10.4. Distinguishing Metrics, Logs, and Traces

Metrics reveal **magnitude and trends**: p95 climbed for 10 minutes, 5xx jumped 4x, replicas are short. To discover which specific request slowed down and which SQL query stalled, cross-check **traces** and **logs**.

An investigation flow:

1. Use PromQL to pinpoint the time window and failing service.
2. Inspect dashboards by Pod, version, namespace, and route to narrow the scope.
3. Inspect application traces (if instrumented) to find slow spans.
4. Inspect structured logs (for instance in **Simple Log Service - SLS** if deployed) and Kubernetes events for exceptions, `OOMKilled`, or rollouts.
5. Re-check metrics after remediation to confirm recovery.

Alibaba Cloud offers complementary observability services such as **ARMS** and **SLS**; specific integration across metrics, traces, and logs depends on your deployment configuration. Never assume dashboards link to traces automatically without instrumentation and correlation setup.

## 11. Hands-On Lab on ACK

**Scenario:** service **`demo-api`** runs two replicas and needs detection for Pod restarts, replica shortages, HTTP 5xx errors, and HTTP p95 threshold breaches.

### Step 1. Preparation

Pick a cluster and region you have permissions for, namespace **`demo`**, a valid app image, and access to Managed Service for Prometheus. Document service quality targets and test boundaries. Never induce test failures on a production cluster.

### Step 2. Verify Kubernetes Metrics

Enable the appropriate ACK integration. Confirm in the Prometheus backend that workload state metrics from `kube-state-metrics` and container resource metrics arrive if those sources are enabled. Record the actual `cluster`, `namespace`, and `pod` labels.

### Step 3. Verify Application Metrics

Enable Actuator Prometheus, deploy the Deployment/Service, and test the endpoint via `port-forward`. Pick the scrape mechanism supported by your collector (`ServiceMonitor` if supported, or the service's discovery config). Confirm targets report successful scrapes.

### Step 4. Build Dashboard and Alerts

Create panels for request rate, error rate, p95 latency, desired/available replicas, Pod CPU/memory, and restarts. Configure rules with clear confirmation durations routed to an authorized alert channel.

### Step 5. Simulate Scenarios

In an authorized lab, generate traffic to test endpoints or scale down replicas in a controlled way. Observe metrics shift, rules transition through pending/firing when criteria are met, and states return to normal after recovery.

### Step 6. Deliver Evidence

| Item | Required evidence |
| --- | --- |
| Metric endpoint | `/actuator/prometheus` response and sample metrics |
| Discovery | Target list and successful scrape status |
| Cluster/workload | CPU, memory, restart, and replica metrics as enabled |
| Application | Request rate, error rate, and latency response under load |
| Alerts | Rule name, threshold, `for`, status, and recipient channel |
| Cost | Target count, interval, daily sample estimate, and cardinality review |

**Self-assessment:** Why can a metric endpoint return HTTP 200 while the Prometheus backend has no data? Why are available replicas more trustworthy than merely checking Pod `Running`? Why is `rate()` usually better than raw Counter values? When p95 rises while CPU stays low, how should you inspect traces, databases, and queue metrics?

## 12. Operations Checklist

- [ ] Collector and Managed Service for Prometheus are linked to the right ACK cluster/region and receiving fresh samples.
- [ ] Node, `kube-state-metrics`, container, and application metrics are clearly distinguished.
- [ ] Internal metric endpoints are secured and expose no credentials or sensitive data via labels.
- [ ] Every required target is scraped properly without duplicate collection across collectors.
- [ ] Metric names, units, and label schemas are standardized across dashboards and alerts.
- [ ] Dashboards cover request rate, error rate, latency, workload health, and resource saturation.
- [ ] Alerts specify thresholds, confirmation durations, notification channels, and runbooks.
- [ ] Scrape failures, missing data, and metric pipeline health are actively monitored.
- [ ] Sample volumes and retention have been estimated and checked against actual billing.
- [ ] Discovery and PromQL queries are re-verified after rollouts, collector changes, or SDK upgrades.

**Conclusion:** Managed Service for Prometheus provides the storage and querying foundation for metrics on Alibaba Cloud; observability quality depends on application instrumentation, target discovery, label hygiene, dashboard design, and alert organization. Combining Kubernetes metrics with logs, traces, and ACK operations lets teams detect user impact sooner and diagnose incidents systematically.
