# Distinguishing Resource Metrics, Object-State Metrics, and Application Metrics

## 1. Why distinguish the three metric groups?

In Kubernetes, a workload can be running, consuming little CPU, and still returning errors to users. Conversely, CPU can spike while the application still responds well and all replicas remain ready. Therefore, cluster observability cannot rely solely on a CPU graph or a Pod's `Running` status.

The three metric groups answer three different questions:

1. **Resource metrics:** **How much** CPU, memory, and other resources is the system currently consuming?
2. **Object-state metrics:** **Have Kubernetes objects reached their desired state yet**, such as a Deployment wanting four replicas but how many are actually available?
3. **Application metrics:** **How well is the service handling business requests**, such as error rate, latency, and traffic?

These are three complementary perspectives. They tie directly to the *desired state* principle: Kubernetes continuously reconciles resources toward the desired configuration, but a Deployment having enough replicas does not mean user transactions are succeeding.

**Learning objective:** After this lesson, you can choose the right metric group for an operational question, identify the appropriate collection source, write basic PromQL queries, distinguish signals used for autoscaling from application health signals, and combine all three groups to troubleshoot incidents.

## 2. Where do metrics in Kubernetes observability come from?

A metric is usually a **time series** consisting of a metric name, numeric value, timestamp, and a set of *labels* identifying the object. For example:

```text
container_memory_working_set_bytes{namespace="demo",pod="checkout-abc",container="app"} 157286400
http_requests_total{service="checkout",method="GET",route="/orders",status_code="200"} 8351
```

The first metric represents working-set memory at a point in time, in bytes; the latter counts total HTTP requests since the process started or the counter was reset. To know the request rate per second, you must calculate the counter's rate of change over time.

A common collection flow:

```mermaid
flowchart TD
    K["Kubelet on node<br/>Container CPU, memory"] --> MS["Metrics Server<br/>Resource Metrics API"]
    MS --> TOP["kubectl top / HPA using resource metrics"]
    K --> PROM["Prometheus"]
    API["Kubernetes API Server<br/>Deployment, Pod, Node..."] --> KSM["kube-state-metrics"]
    KSM --> PROM
    APP["Application<br/>/metrics, instrumented code"] --> PROM
    EXP["node-exporter / other infra sources"] --> PROM
    PROM --> G["Dashboards, PromQL queries, alerts"]
```

This diagram shows data paths that **can be deployed**; it does not mean a default cluster has every component installed:

- **Kubelet/cAdvisor** provides container resource usage data; **Metrics Server** aggregates data suitable for `kubectl top` and the `metrics.k8s.io` API. Metrics Server is not a long-term metric history store.
- **Prometheus** can scrape resource metrics from kubelet/cAdvisor and exporters, store time series, and serve dashboards, queries, and alerts.
- **kube-state-metrics (KSM)** reads object state from the Kubernetes API and exposes it as metrics. It does not directly measure a container's actual CPU usage.
- **Applications or instrumentation libraries** emit business metrics, usually at an HTTP `/metrics` endpoint; Prometheus or a compatible collector must be configured to scrape that endpoint.

The Kubernetes API, Metrics API, and Prometheus are different interfaces. For instance, `kubectl get deploy` queries the Kubernetes API to inspect Deployment state; `kubectl top pod` queries the Resource Metrics API; and PromQL queries a metrics database such as Prometheus.

## 3. Resource metrics: actual load currently occurring

### 3.1. Meaning and examples

Resource metrics measure actual resource usage or pressure, typically at the container, Pod, or node level.

| Signal | Example | Unit/type | Can answer |
| --- | --- | --- | --- |
| Container CPU | `container_cpu_usage_seconds_total` | Counter: cumulative CPU seconds | How many CPU cores is the container using? |
| Container memory | `container_memory_working_set_bytes` | Gauge: bytes | What is the current working-set memory? |
| Node CPU | `node_cpu_seconds_total` from node-exporter | Counter: CPU seconds by mode | Is the node under CPU pressure? |
| Node memory | Metric from node-exporter, e.g. `node_memory_MemAvailable_bytes` | Gauge: bytes | Roughly how much available memory remains on the node? |
| Short-term CPU/memory load | Data from `kubectl top` | CPU: millicores; memory: usually MiB | Which Pod/container is using the most resources? |

**CPU is represented differently from memory.** One CPU core equals `1000m`; a container using `250m` is using roughly 0.25 CPU cores over the sampling interval. `container_cpu_usage_seconds_total` is a **counter**, so use `rate(...[5m])` to convert it into average cores used. For memory, `container_memory_working_set_bytes` is a **gauge**, which can be read directly at the measurement time.

PromQL examples for namespace `demo`, Pods belonging to Deployment `checkout`:

```promql
# Average CPU cores over 5 minutes, by Pod
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="demo",
    pod=~"checkout-.*",
    container!="",
    container!="POD"
  }[5m])
)
```

```promql
# Memory working set (bytes), by Pod
sum by (pod) (
  container_memory_working_set_bytes{
    namespace="demo",
    pod=~"checkout-.*",
    container!="",
    container!="POD"
  }
)
```

Actual metric names and labels depend on the kubelet version, scrape configuration, and monitoring stack; verify that the metric exists before putting queries into dashboards. The two queries above do not automatically show requests/limits or total node resource usage.

### 3.2. Distinguishing *usage* from *request*, *limit*, and *capacity*

This is a very common point of confusion:

| Concept | Meaning | Nature |
| --- | --- | --- |
| **Usage** | CPU/memory the container is actually consuming | Operational observation; resource metric |
| **Request** | Amount of CPU/memory a Pod declares it needs so the scheduler can place it on a node | Object configuration; can be exported as an object-state metric |
| **Limit** | Maximum resource bound configured for the container | Configuration; not actual consumption |
| **Capacity/allocatable** | Total capacity and allocatable portion of a node | Node property/state; not usage |

For example, a container has `requests.cpu: 200m`, `limits.cpu: 500m`, and actually uses `140m`. It is using `0.14` cores, equivalent to **70% of CPU request** and **28% of CPU limit**; it must never be called "70% node CPU". A CPU limit can cause throttling when the process tries to exceed the cap, while exceeding a memory limit can lead to an OOM kill.

Metrics about declared `requests` or `limits` exported by kube-state-metrics or kube-scheduler still describe **object configuration information**, even though their names contain the word "resource". Do not treat them as actual usage.

### 3.3. Quick observation with kubectl

```bash
kubectl top nodes
kubectl -n demo top pods
kubectl -n demo top pod -l app=checkout --containers
```

`kubectl top` commands require Metrics Server and the `metrics.k8s.io` API to be functioning. If you get "Metrics API not available", check the metric collection path first; this error by itself **does not prove** the application is failing. `top` output is a near-real-time snapshot, without enough history to infer trends, p95, or a recently ended incident.

## 4. Object-state metrics: has Kubernetes converged?

### 4.1. Objects and desired state

These are metrics reflecting *spec*, *status*, conditions, and lifecycle of Kubernetes objects: Deployment, StatefulSet, DaemonSet, Pod, Node, Job, PVC, HPA, etc.

For example, Deployment `checkout` has `spec.replicas = 4` but only two Pods are ready:

- `kube_deployment_spec_replicas{namespace="demo",deployment="checkout"} = 4`: desired replica count.
- `kube_deployment_status_replicas_available{namespace="demo",deployment="checkout"} = 2`: replicas currently available to serve according to Deployment status.
- A difference of `2` indicates the workload **has not reached the requested number of available replicas**. Causes may include unschedulable Pods, image pull errors, crashes, failing readiness probes, or an ongoing rollout.

These metrics typically come from **kube-state-metrics**:

| Metric | Reflects | Interpretation |
| --- | --- | --- |
| `kube_deployment_spec_replicas` | Declared replica count | Desired state |
| `kube_deployment_status_replicas_available` | Available replicas | Actual/observed state |
| `kube_pod_status_phase` | Pod phase by `phase` label | Gauge equal to 0 or 1 per phase; `Running` does not prove app readiness |
| `kube_pod_container_status_restarts_total` | Container restarts reported by Kubernetes | May indicate a crash loop; must be placed in Pod lifecycle context |
| `kube_node_status_condition` | Node conditions such as `Ready` | Reflects status reported to the API |
| `kube_persistentvolumeclaim_status_phase` | PVC phase | Helps identify whether a PVC is `Pending` or `Bound` |
| `kube_horizontalpodautoscaler_status_desired_replicas` | Replica count proposed by HPA | Control state, not traffic or app latency |

Precision and metric sets can vary by KSM version and which metrics are enabled in configuration. Some object-state metrics carry multiple identifying labels to trace back to the right namespace and object.

### 4.2. Queries comparing desired and observed state

```promql
# Number of replicas still missing to reach desired available replicas
kube_deployment_spec_replicas{
  namespace="demo", deployment="checkout"
}
-
on (namespace, deployment)
kube_deployment_status_replicas_available{
  namespace="demo", deployment="checkout"
}
```

```promql
# Container restarts increased over the past 15 minutes,
# summed by Pod (does not replace checking events/logs)
sum by (namespace, pod) (
  increase(kube_pod_container_status_restarts_total{
    namespace="demo", pod=~"checkout-.*"
  }[15m])
)
```

The restart counter can reset when a Pod/container is recreated, and old time series may disappear after a Pod is deleted; therefore, do not infer total restarts across multiple Pod lifetimes using this query alone. For incidents, always cross-check events, exit codes, termination messages, and logs.

Querying state directly:

```bash
kubectl -n demo get deploy checkout
kubectl -n demo describe deploy checkout
kubectl -n demo get pods -l app=checkout -o wide
kubectl -n demo describe pod <pod-name>
kubectl -n demo get events --sort-by=.lastTimestamp
```

`kubectl get/describe` reads current object state and events, **not** KSM queries. They are useful for confirming what a dashboard reflects and finding the cause immediately when available replicas fall below desired.

### 4.3. Limits of object-state metrics

- `Pod Running` only states that containers have been created/are running in the Pod per the phase definition; readiness probes may not be passing.
- `Deployment available = desired` indicates available replicas met the target, **not** request success rate or API latency.
- `PVC Bound` confirms the volume claim is bound, not whether database queries are slow or the app is writing data successfully.
- KSM observes state through the API Server; data can lag behind instantaneous changes. It does not replace events/logs when explaining why a state transition occurred.

## 5. Application metrics: service quality experienced by users

### 5.1. Signals to instrument

The application must emit metrics itself (or rely on middleware, runtime, service mesh, or OpenTelemetry/Prometheus instrumentation accordingly). Kubernetes cannot infer successful order transactions from CPU and replica count.

A commonly used group is **RED** (*Rate, Errors, Duration*):

| Question | Example metric | Interpretation |
| --- | --- | --- |
| How many requests? | `http_requests_total` | Counter; use `rate()` to compute requests/second |
| How many failed requests? | `http_requests_total{status_code=~"5.."}` | Compute 5xx ratio over total requests; add business errors if needed |
| How long do requests take? | `http_request_duration_seconds_bucket` | Histogram; compute p95/p99 percentiles with `histogram_quantile()` |
| Is the queue backing up? | `checkout_queue_depth` | Application-defined gauge |
| How many orders completed? | `checkout_orders_completed_total` | Business counter |

The names `http_requests_total`, `status_code`, `service`, and `checkout_*` metrics are **examples**: instrumentation libraries may choose different names and labels (such as `http_server_requests_seconds_count` or `code`). Inspect the actual `/metrics` endpoint before copying PromQL.

### 5.2. Calculating RPS, error rate, and p95

Suppose the application exposes counter `http_requests_total` with labels `service`, `status_code`, and histogram `http_request_duration_seconds` with label `service`.

```promql
# Requests per second across the service over 5 minutes
sum(rate(http_requests_total{service="checkout"}[5m]))
```

```promql
# HTTP 5xx error ratio over 5 minutes (0.05 = 5%)
sum(rate(http_requests_total{
  service="checkout", status_code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

```promql
# p95 HTTP latency over 5 minutes, in seconds
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
```

**Why do the queries differ?**

- **Counter** only increases during a process lifetime and can reset on restart. `rate()` calculates the rate of change and handles resets within the observed time window.
- **Gauge** expresses a point-in-time value such as queued jobs; usually viewed directly, or using `avg_over_time`/`max_over_time` depending on the question.
- **Histogram** records counts of observations falling into buckets. `histogram_quantile` requires `_bucket` series and must preserve the `le` label when aggregating. Do not compute "system-wide p95" by averaging each Pod's p95.

The 5xx ratio above does not count 4xx errors, client timeouts, or business errors returning HTTP 200; supplement it with signals aligned to your service's SLI/SLO. When request sample counts are low or zero, error ratios can swing wildly or be undefined; dashboards/alerts should include a minimum traffic condition.

### 5.3. Choosing labels and measurement points

Reasonable labels: `service`, `namespace`, `method`, templated `route` (e.g., `/orders/:id`), `status_code` or `2xx/5xx` status class. Avoid putting `user_id`, `request_id`, email, URLs with unique IDs, or secrets into labels: the number of time series will grow rapidly and sensitive data may leak.

Place measurement points close to the request-serving boundary (HTTP middleware, RPC handler, message consumer) and at key business steps. Combine metrics with **logs** and **traces**: metrics tell *when and how severe*, while logs/traces help find *which request and why*.

## 6. Quick comparison of the three metric groups

| Criterion | Resource | Object state | Application |
| --- | --- | --- | --- |
| Primary question | "What is being consumed, and how much?" | "Has Kubernetes brought objects to desired state?" | "Is the service meeting user expectations?" |
| Observed subject | Container, Pod, node, infrastructure | Pod, Deployment, HPA, Node, PVC, Job... | HTTP/RPC, queues, business logic |
| Typical sources | Kubelet/cAdvisor, Metrics Server, node-exporter | Kubernetes API, kube-state-metrics | App code, middleware, SDKs, specialized exporters |
| Examples | CPU cores, working-set memory | Desired/available replicas, Pod phase, restarts | RPS, 5xx ratio, p95 latency, failed transactions |
| Value in troubleshooting | Detects overload, resource shortage, throttling | Identifies scheduling, rollout, readiness, state reconciliation issues | Quantifies user impact |
| Cannot conclude alone | Whether users are seeing errors | Whether the app is executing business logic correctly | Whether the root cause is CPU, memory, or scheduling |

**Classify by meaning, not solely by metric name or storage source.** Prometheus can hold all three groups. A "CPU request" read from a Pod object is state/configuration even though it contains the word CPU, whereas CPU *usage* measured from kubelet is a resource metric.

## 7. Operational scenarios: same cluster, three different conclusions

Suppose Deployment `checkout` in namespace `demo` desires four replicas.

| Evidence | Scenario A | Scenario B | Scenario C |
| --- | --- | --- | --- |
| Average CPU / container | High and rising | Low | Normal |
| Available / desired replicas | 4 / 4 | 2 / 4 | 4 / 4 |
| 5xx rate | Low | Rising | Rising |
| p95 latency | Stable | Rising | Rising |
| Investigation direction | Resource pressure, CPU throttling, expected load | Pod Events, scheduling, readiness, image/CrashLoopBackOff | Code bugs, database, upstream, connectivity, or business logic |

### Scenario A: High CPU, but healthy service

Rising CPU is not necessarily an incident. If available replicas are sufficient, error rate is low, and latency stays within SLO, the app may simply be utilizing resources efficiently. Check CPU throttling, HPA trends, and headroom before changing requests/limits or adding replicas.

### Scenario B: Low CPU, but Deployment only at 2/4

Do not conclude you should scale down because CPU is low. Two Pods may be `Pending` due to resource shortage or scheduling constraints, in `ImagePullBackOff` or `CrashLoopBackOff`, or failing readiness. Read `describe`/events/logs first to confirm the cause.

### Scenario C: Deployment has enough replicas, but 5xx increases

Kubernetes can consider a workload available while the database loses connectivity, a downstream times out, or processing logic fails. Priority here goes to application metrics by route/dependency, error logs, and traces; blindly adding replicas may overload the downstream further.

## 8. Practice: investigating a Deployment across three layers

Assume namespace `demo` exists, Deployment `checkout` has Pod label `app=checkout`, the cluster has Metrics Server, and Prometheus/KSM/application metrics are installed if you want to run the PromQL steps. The steps below are mainly read-only, suitable for production troubleshooting.

**Step 1 — Check desired/observed state and why Pods are not ready.**

```bash
kubectl -n demo get deployment checkout -o wide
kubectl -n demo rollout status deployment/checkout
kubectl -n demo get pods -l app=checkout -o wide
kubectl -n demo describe deployment checkout
kubectl -n demo get events --sort-by=.lastTimestamp
```

Compare `DESIRED`/`AVAILABLE` in Deployment status and see which Pods are `Pending`, `Running` with `0/1 Ready`, or restarting. If any Pod is abnormal:

```bash
kubectl -n demo describe pod <pod-name>
kubectl -n demo logs <pod-name> --all-containers=true --tail=100
# When a container just restarted, you may need logs from the previous run:
kubectl -n demo logs <pod-name> -c <container-name> --previous --tail=100
```

`--previous` only has logs if the prior container is still retained by the runtime; container names can be checked in Pod description. Check readiness/liveness probes, Events, exit reason, and scheduling constraints before modifying the Deployment.

**Step 2 — Check container usage and limits.**

```bash
kubectl -n demo top pods -l app=checkout --containers
kubectl -n demo get deployment checkout -o yaml
```

Read `resources.requests`/`resources.limits` in YAML and compare against usage. If Metrics Server is absent, check resource metrics in the deployed monitoring system; do not modify the workload just to make a `kubectl top` error disappear. For suspected OOM, cross-check `OOMKilled` reason, memory limit, and historical usage/peaks; a low current working-set sample does not rule out a memory spike before the container was killed.

**Step 3 — Assess user impact.**

In Prometheus/Grafana, check RPS, 5xx ratio, and p95 for `service=checkout`; if available, split by route, rollout version, and upstream. Check whether error rate jumped at rollout time, during Pod replacement, or when resource usage crossed a threshold. Missing application metrics is an **observability gap** to instrument; do not infer the app is healthy just because infrastructure dashboards are green.

**Step 4 — Target actions to the root-cause layer.**

- If **available replicas are missing**, prioritize fixing image, probes, resource requests, PVC, taint/toleration, or scheduling errors based on evidence.
- If **resources hit limits**, confirm throttling/OOM, distinguish legitimate traffic growth from resource leaks, and only then consider scaling, right-sizing, or application optimization.
- If **application SLIs degrade** while Kubernetes and usage look normal, inspect dependencies, network paths, databases, configuration, and the release.

After making a change, re-verify **all three layers** to confirm state has recovered and user errors actually dropped.

## 9. Connection to HPA and autoscaling

HPA is a controller that adjusts replicas so a target metric reaches its threshold. For `Resource` type CPU/memory, HPA fetches data via the Resource Metrics API, typically provided by Metrics Server; it requires proper `requests` when using CPU `Utilization`.

Example partial HPA configuration:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout
  namespace: demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

Suppose a container declares CPU request `200m` and uses `140m`; that container's CPU utilization is `70%` relative to **request**. HPA evaluates the appropriate average utilization across counted Pods and adjusts replica count; `70` here is not 70% of node CPU.

To autoscale based on RPS, queue length, or another application metric, you need to define a suitable metric and expose **Custom Metrics API/External Metrics API** through an appropriate adapter. Prometheus collecting `http_requests_total` **does not automatically** make that metric usable by HPA. A metric that scales well is also not always enough to verify SLOs; watch errors and latency after scaling.

When HPA increases desired replicas but the Deployment does not reach available replicas, check HPA/object-state metrics alongside scheduling, quota, node capacity, or Pod startup. This is a classic case requiring **resource + object-state + application** metrics together.

## 10. Configuring application metric collection: an example

Suppose container `checkout` has instrumented HTTP metrics and listens on `/metrics` at port 9090. If the cluster uses **Prometheus Operator** and has the `ServiceMonitor` CRD installed, you can declare a Service and ServiceMonitor like this:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: demo
  labels:
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 9090
      targetPort: 9090
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: demo
  labels:
    release: kube-prometheus-stack
spec:
  selector:
    matchLabels:
      app: checkout
  namespaceSelector:
    matchNames:
      - demo
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

This is an **illustrative example**, not a manifest to apply verbatim to every cluster. The Service only selects Pods with label `app=checkout`; port and path must match the application. Prometheus Operator must be configured to select ServiceMonitors in namespace `demo` with the appropriate label set (such as the `release` label above), and have network/auth access to the endpoint. If not using Prometheus Operator, declare scrape targets using the mechanism of your collection system.

After wiring up the data source, verify the target is `UP`, check that `http_requests_total` has fresh samples, and only then build dashboards/alerts. `up == 1` only confirms the scrape target responds as configured; it **does not guarantee** application transactions succeed.

## 11. Designing meaningful dashboards and alerts

A dashboard for the `checkout` service should answer questions in this order:

1. **Are users impacted?** RPS, error rate, p95/p99 latency, failed transactions.
2. **Is Kubernetes maintaining desired state?** Desired/available replicas, rollouts, restarts, Pod readiness, HPA, PVC/Node conditions when relevant.
3. **Where is the bottleneck?** CPU, working-set memory, throttling, OOM, disk/network, or dependency metrics.

Example PromQL condition detecting missing replicas:

```promql
(
  kube_deployment_spec_replicas{
    namespace="demo", deployment="checkout"
  }
  -
  on(namespace, deployment)
  kube_deployment_status_replicas_available{
    namespace="demo", deployment="checkout"
  }
) > 0
```

This condition should have a suitable `for` duration to avoid paging during brief replica dips in healthy rollouts. Application error alerts should use error ratios over a representative time window, combined with traffic conditions and SLO thresholds. Standalone CPU thresholds are useful investigative signals, not a substitute for user-experience alerts.

**Common traps:**

| Trap | Consequence | How to avoid |
| --- | --- | --- |
| Reading `CPU 80%` without knowing the denominator | Confusing request utilization with node CPU | Explicitly state cores, request, limit, and formula |
| Treating `Pod Running` as a healthy service | Missing readiness and business logic failures | Combine available replicas, success rate, and latency |
| Using a counter like a gauge | Graph keeps climbing even when traffic drops | Use `rate()`/`increase()` as appropriate for the question |
| Averaging per-Pod p95 values | Overall percentile is mathematically inaccurate | Aggregate histogram buckets first, then compute `histogram_quantile` |
| Using `request_id`/`user_id` labels | Cardinality explosion, high resource cost | Use bounded labels and templated routes |
| Assuming Metrics Server gives Grafana historical dashboards | No long-term time-series storage | Use a monitoring system with proper retention |
| Exposing `/metrics` without configuring scraping | No data in Prometheus | Check discovery, permissions, target health, and labels |
| Looking only at a snapshot right after container restart | Missing memory peaks or past incidents | Correlate metric history, events, logs, and restarts |

## 12. Operational takeaways

Ask the right question to choose the right metric:

- **"How much CPU and memory is this Pod currently using?"** → **Resource** metrics, via `kubectl top` or kubelet/cAdvisor in Prometheus.
- **"The Deployment wants four replicas; why are only two available?"** → **Object-state** metrics, combined with `kubectl describe`, events, and logs.
- **"Are users experiencing slow or failing API calls?"** → **Application** metrics, tracking RPS, 5xx, p95/p99, and business signals.

When deploying, updating, monitoring, and troubleshooting workloads, the three metric groups form a coherent picture: **resource** metrics show cost and actual pressure, **object-state** metrics show how far Kubernetes reconciliation has progressed, and **application** metrics show the outcome users receive. Safe decisions to scale, rollback, or adjust configuration must rest on the relationship among all three, together with logs, traces, and events when pinpointing root cause.
