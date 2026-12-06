# Metrics Server, kube-state-metrics, and Metric Storage Systems Serve Different Purposes

In Kubernetes, the questions "How much CPU is the Pod using?", "Does the Deployment have enough replicas yet?", and "How did resource usage change over 7 days?" all sound like *metric* questions, yet they require three different types of data and processing. **Metrics Server** provides near-real-time resource usage measurements; **kube-state-metrics** turns Kubernetes object states into metrics; and a **time-series collection and storage system**—typically Prometheus combined with extension components—retains history for querying, visualization, and alerting.

This is a core part of **cluster observability** in operating Kubernetes: from Pods, Deployments, and Services to scheduling, networking, storage, RBAC, and autoscaling. Understanding the right metric source helps you pick diagnostic tools, build useful alerts, and avoid making operational decisions from a data type that cannot answer your question.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **resource usage**, **object state**, and **historical time series**.
2. Describe the path from kubelet to Metrics Server, `metrics.k8s.io`, `kubectl top`, and Horizontal Pod Autoscaler (HPA).
3. Explain how kube-state-metrics reads state from the Kubernetes API and exposes metrics for Prometheus to collect.
4. Select the right metric source when inspecting Deployments, debugging HPA errors, building dashboards, or designing alerts.
5. Diagnose missing data, mismatched labels, unit confusion, or mistaking desired state for actual measurements.

## 2. Three data layers, three responsibilities

| Component | Primary data | How it collects data | Long-term history? | Typical use cases |
|---|---|---|---|---|
| **Metrics Server** | Current CPU and memory usage of Nodes/Pods/containers | Collects resource metrics from kubelet and serves them via `metrics.k8s.io` | **No**; only keeps short-term metrics to serve the API | `kubectl top`, CPU/memory-based HPA |
| **kube-state-metrics (KSM)** | Object state and configuration: desired/ready replicas, Pod phases, restarts, requests/limits, Job/PVC state... | Reads and watches objects via the Kubernetes API; exposes `/metrics` endpoint | **No**; the exporter itself only presents observed state | Tracking desired/actual gaps, workload lifecycle, failing objects |
| **Prometheus or equivalent metric storage** | **Time-stamped** metric samples from multiple exporters/endpoints | Scrapes/pulls or receives data via collector/remote-write depending on architecture | **Yes**, according to retention and storage configuration | Historical dashboards, PromQL, alerting, trend analysis, capacity planning |

Do not treat these three components as interchangeable substitutes:

- Metrics Server is not a historical database for Grafana to plot multi-day charts.
- kube-state-metrics does not measure live CPU execution; `requests.cpu` in a Pod spec is only **requested** resources, not **actual usage**.
- Prometheus does not automatically know all cluster state and resources; appropriate collection sources must be configured.

### Data flow diagram

```mermaid
flowchart TB
    Kubelet["Kubelet on Node<br/>resource metrics"]
    APIServer["Kubernetes API Server<br/>Pod, Deployment, Job, PVC..."]
    MS["Metrics Server"]
    MetricsAPI["Aggregated API<br/>metrics.k8s.io"]
    Top["kubectl top"]
    HPA["HPA CPU / memory"]
    KSM["kube-state-metrics<br/>/metrics"]
    Cadvisor["Kubelet / cAdvisor<br/>container usage metrics"]
    Prom["Prometheus / metric collector<br/>time-series storage"]
    Dashboard["Grafana / PromQL queries"]
    Alert["Alerting rules<br/>Alertmanager"]
    LongTerm["Long-term storage / HA<br/>Mimir, Thanos, VictoriaMetrics..."]
    Adapter["Metrics adapter<br/>optional"]

    Kubelet --> MS --> MetricsAPI
    MetricsAPI --> Top
    MetricsAPI --> HPA
    APIServer --> KSM --> Prom
    Kubelet --> Cadvisor --> Prom
    Prom --> Dashboard
    Prom --> Alert
    Prom --> LongTerm
    Prom --> Adapter -->|"custom.metrics.k8s.io / external.metrics.k8s.io"| HPA
```

The diagram shows **two independent collection paths**. Prometheus typically scrapes container CPU/memory from kubelet/cAdvisor metric endpoints rather than relying on Metrics Server for workload usage history. Standard CPU/memory HPA can operate via Metrics Server without installing Prometheus.

## 3. Metrics Server: resource measurements for APIs and autoscaling

### 3.1. How does it work?

1. Each Node's kubelet exposes CPU and memory usage measurements for the Node, Pods, and containers. How kubelet exposes these measurements depends on the Kubernetes version and configuration.
2. Metrics Server collects and normalizes resource measurements from kubelet on short intervals.
3. The API Server registers the aggregated `metrics.k8s.io` API via an `APIService` object, forwarding requests to Metrics Server.
4. Clients such as `kubectl top` or HPA fetch data through the resource metrics API.

Common inspection commands:

```bash
# List Node CPU/memory usage.
kubectl top nodes

# View Pods across all namespaces; --containers splits by container.
kubectl top pods -A
kubectl top pods -n demo --containers

# Check the aggregated API and Metrics Server (if installed in kube-system).
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl -n kube-system get deployment metrics-server

# Read the resource metrics API directly.
kubectl get --raw /apis/metrics.k8s.io/v1beta1/nodes
kubectl get --raw /apis/metrics.k8s.io/v1beta1/namespaces/demo/pods
```

Commands specifying namespace `demo` only work when that namespace exists and RBAC permits access; Metrics Server's deployment location may differ from `kube-system` in some distributions. In `kubectl top`, CPU is typically shown in **millicores** (`m`) and memory in units like **Mi**; these are usage numbers over a recent measurement window, not resources declared in manifests.

### 3.2. Why does Metrics Server serve HPA?

Consider a container with:

```yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

If it is using `150m` CPU on average, usage as a **ratio of request** is:

```text
CPU utilization = (CPU usage / CPU request) x 100%
                = (150m / 200m) x 100%
                = 75%
```

Suppose HPA sets `averageUtilization: 70`; 75% is a signal that more replicas may be needed. HPA also accounts for current Pod count, missing data, stabilization windows, tolerance, and scaling policies; therefore, do not assume crossing 70% adds a Pod instantaneously.

Example HPA configuration when Deployment `web` exists in namespace `demo`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web
  namespace: demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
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

Request-based CPU HPA **requires containers to declare `requests.cpu`**. If the required request is missing, HPA may be unable to compute relative CPU utilization and report the metric as unavailable. `limits.cpu` is the upper execution cap on CPU, **not the denominator** in the HPA utilization formula.

Commands to observe controller decisions:

```bash
kubectl get hpa -n demo
kubectl describe hpa web -n demo
kubectl get deployment web -n demo
```

Events in `describe hpa` help distinguish missing metrics, non-existent targets, and replica limits. When using memory targets, remember memory can stay elevated due to caches or heap retention; autoscaling decisions should match application characteristics rather than assuming every memory increase requires more replicas.

### 3.3. What Metrics Server does not answer

- "What was average CPU last week?" — requires a time-series storage system.
- "How many replicas is the Deployment short of compared to desired?" — read the Kubernetes API or metrics from kube-state-metrics.
- "What are disk I/O, network throughput, HTTP latency, or 5xx errors?" — requires exporters, kubelet/application metrics, and corresponding collectors.
- "Which probe caused the Pod to be not Ready?" — requires combining status, events, logs, and probe results; CPU/memory numbers alone do not explain it.

## 4. kube-state-metrics: turning Kubernetes state into metrics

### 4.1. Its data source is the Kubernetes API, not kubelet usage

kube-state-metrics is an exporter usually run inside the cluster. It uses **list/watch** permissions on configured resources to receive changes from the API Server, then exposes metric families on `/metrics` in a format systems like Prometheus can scrape. KSM itself does not directly measure container CPU consumption and is not a source of logs or traces.

Some typical metric families (exact availability and labels vary by version and configuration):

| Metric | What does it reflect? | Interpretation |
|---|---|---|
| `kube_deployment_spec_replicas` | Configured replica count in Deployment | **Desired state** |
| `kube_deployment_status_replicas_available` | Replicas currently Available per status | **Observed state** |
| `kube_pod_status_phase{phase="Pending"}` | Whether the Pod is in the Pending phase | State, not CPU consumption |
| `kube_pod_container_status_restarts_total` | Number of container restarts | Investigation indicator; rising value alone does not explain why |
| `kube_pod_container_resource_requests{resource="cpu"}` | Declared CPU request of container | Resource configuration, not CPU usage |
| `kube_persistentvolumeclaim_status_phase` | PVC status phase | Storage lifecycle observation |

To detect a Deployment short on replicas, compare the two state types:

```promql
kube_deployment_spec_replicas{namespace="demo", deployment="web"}
```

```promql
kube_deployment_status_replicas_available{namespace="demo", deployment="web"}
```

For example, `spec_replicas = 5`, `available_replicas = 3`: there is a gap between desired and actual state. Next, inspect Pending Pods, ImagePullBackOff, readiness probes, resource quotas, scheduler, or rollout; you **cannot** conclude "out of CPU" from these two metrics alone.

To see Pending Pods by namespace:

```promql
sum by (namespace) (kube_pod_status_phase{phase="Pending"} == 1)
```

To find Pods with container restarts in the last 15 minutes:

```promql
sum by (namespace, pod) (
  increase(kube_pod_container_status_restarts_total[15m])
)
```

These are **PromQL queries executed on a system scraping kube-state-metrics**, not `kubectl` command syntax. Pod deletion/recreation or time-series identity changes can affect restart counts over a window.

### 4.2. Why is a collection system still needed?

KSM provides a **state snapshot at scrape time**; it cannot answer "How long was this Deployment short of replicas over 24 hours?" without a system storing the metric samples. Prometheus can scrape `/metrics` periodically, attach timestamps, and store samples. From there we distinguish:

- A brief replica shortfall during a normal rollout.
- A prolonged replica shortfall requiring an alert.
- Increasing Pending Pods at the exact time Nodes ran out of scheduling capacity.

In systems using Prometheus Operator, **ServiceMonitor/PodMonitor** can declare how to discover and scrape KSM. These are Custom Resources belonging to Prometheus Operator, not built-in Kubernetes resources. Service name, port, label selector, and namespace must match the actual deployment.

## 5. Metric storage systems: from metric samples to charts and alerts

### 5.1. Common components

1. **Metric sources:** kube-state-metrics, kubelet/cAdvisor, node-exporter, ingress controllers, and apps exposing `/metrics`. They answer different groups of questions.
2. **Discovery and collection:** Prometheus discovers targets and scrapes periodically; another collector may receive, process, or forward metrics.
3. **Time-series database (TSDB):** stores samples with metric name, label set, value, and timestamp according to retention policy.
4. **Querying and UI:** PromQL and dashboards (commonly Grafana) to view current state and trends.
5. **Alerting:** rules evaluating time series; alerts can be routed to Alertmanager for grouping, routing, deduplication, and notifications.
6. **Long-term storage / high availability when needed:** Prometheus has local storage; solutions such as Thanos, Mimir, or VictoriaMetrics extend queryability, retention, or multi-replica operation using their own architectures. Not all solutions use the same transport mechanism; for example, some use `remote_write` while others use object storage/sidecars.

For example:

- **Container CPU usage:** may come from `container_cpu_usage_seconds_total` on kubelet/cAdvisor. This is a CPU-seconds counter; to view core usage, compute `rate(...[5m])`.
- **Available replicas:** comes from KSM's `kube_deployment_status_replicas_available`. This is the state at each scrape.
- **Application API latency:** comes from instrumentation inside the application or telemetry collector; neither Metrics Server nor KSM can measure it on their own.

Example query for CPU usage by Pod (if Prometheus actually collects the corresponding metric from kubelet/cAdvisor):

```promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="demo",
    container!="",
    container!="POD"
  }[5m])
)
```

The result is in **CPU cores**: `0.25` corresponds to roughly `250m`. Metric names, labels, and accessibility of kubelet/cAdvisor endpoints depend on the environment; verify targets and labels before copying queries. This metric is **actual usage**, different from `kube_pod_container_resource_requests` published by KSM.

### 5.2. Alerts must reflect metric semantics

Suppose you want to alert when a Deployment continuously lacks replicas:

```yaml
groups:
  - name: kubernetes-workloads
    rules:
      - alert: DeploymentReplicasUnavailable
        expr: |
          kube_deployment_spec_replicas
            > on(namespace, deployment)
          kube_deployment_status_replicas_available
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Deployment {{ $labels.namespace }}/{{ $labels.deployment }} missing replicas"
```

This example illustrates a **Prometheus alerting rule**, not a Kubernetes resource that runs automatically on `kubectl apply`. The rule must be loaded into Prometheus (directly or via operator mechanisms), KSM scraping must be configured, and real data verified. `for: 10m` avoids immediate paging for most short fluctuations during rollouts, though the right duration depends on the app's SLO. For a Deployment with 0 desired replicas, `spec > available` does not fire.

A reliable observability system must also alert on **collection sources losing data** (e.g., scrape target no longer `up`); otherwise, an empty dashboard can be mistaken for "a healthy system".

### 5.3. Retention, cardinality, and cost

Each combination of metric name and label set defines one time series. Adding labels with very large or continuously changing value sets (request ID, user ID, dynamic URL) rapidly increases series count, consuming memory, disk, and query time. Especially with KSM, be cautious when enabling allowlists for Kubernetes labels/annotations: metadata may contain internal details while also increasing cardinality.

Storage design should consider retention period, data volume, scrape frequency, incident recovery, and access control. A Prometheus storing only on an ephemeral Pod disk can lose history if the volume is deleted; dashboards and alerts must be evaluated alongside storage, HA, and backup requirements.

## 6. Choosing the right tool for the situation

| Operational question | Appropriate source | Why? |
|---|---|---|
| How much CPU and RAM are Nodes/Pods currently consuming? | `kubectl top` via Metrics Server | Needs near-real-time resource usage |
| Can CPU HPA automatically scale replicas up/down? | Metrics Server + `metrics.k8s.io` + declared requests | HPA Resource metric needs usage and baseline request |
| Deployment wants 6 Pods but only 4 are Available? | `kubectl get/describe deployment` or KSM | Needs desired vs. observed state comparison |
| How long has a Pod been Pending? | KSM + Prometheus | Needs state over time |
| Has container CPU been rising steadily for 3 days? | Kubelet/cAdvisor metrics + time-series storage | Needs historical actual usage |
| HTTP 5xx rate, p95 latency, business throughput? | Application/ingress metrics + Prometheus/collector | Needs request and business measurements |
| Scale HPA by queue message count? | Appropriate external metric provider/adapter | HPA needs metrics beyond standard CPU/RAM |
| Why is a Pod in CrashLoopBackOff? | `kubectl describe`, events, logs; paired with KSM and usage metrics | State/restarts are indicators; root cause is in events, logs, config, or runtime |

**Note on autoscaling beyond CPU/memory:** HPA also supports custom/external metrics via APIs such as `custom.metrics.k8s.io` and `external.metrics.k8s.io` when a suitable adapter is present. Installing Prometheus alone **does not automatically** turn PromQL into an HPA source; a component providing the corresponding metrics API must be present.

## 7. Practice: diagnosing a workload

Suppose a cluster has namespace `demo`, Deployment `web`, HPA `web`, Metrics Server, and a Prometheus/KSM stack installed. This sample setup focuses on **observation and reasoning** and does not assume every cluster has these addons installed.

### Step 1: Identify the three sources of truth

```bash
# Desired/observed state directly from Kubernetes API.
kubectl get deployment web -n demo
kubectl describe deployment web -n demo
kubectl get pods -n demo -o wide

# Near-real-time usage metrics.
kubectl top pods -n demo --containers

# Autoscaling evaluation results.
kubectl describe hpa web -n demo
```

Ask in order: (1) How many replicas does the Deployment want? (2) How many replicas are Available? (3) What metric is HPA reading and what is its target? (4) How much CPU/memory are Pods using compared to requests? If HPA displays `<unknown>`, check events and the resource metrics path first; do not conclude the workload needs more Nodes yet.

### Step 2: Compare historical data

In a Prometheus/Grafana UI connected to kube-state-metrics, inspect:

```promql
kube_deployment_spec_replicas{namespace="demo", deployment="web"}
```

```promql
kube_deployment_status_replicas_available{namespace="demo", deployment="web"}
```

If the two lines diverge for 2–3 minutes during a rolling update and then converge again, that may be normal rollout fluctuation. If they remain diverged, inspect further:

```bash
kubectl get events -n demo --sort-by=.lastTimestamp
kubectl describe pod -n demo <pod-name>
kubectl logs -n demo <pod-name> -c <container-name> --previous
```

Replace `<pod-name>` and `<container-name>` with actual names; `--previous` only has data if the container had a prior run. For instance, a `FailedScheduling` event points toward checking requests, taints/tolerations, quotas, or Node capacity; a `FailedMount` event points toward the storage layer. Metrics only **locate the symptom**, while root-cause conclusions must rely on this evidence.

### Step 3: Form a hypothesis and pick measurements

If CPU rises while the Deployment still has enough replicas, check whether the application is under legitimate load, whether HPA has an appropriate CPU target, and whether CPU requests are reasonable. If Available replicas drop while CPU is very low, prioritize readiness probes, image pull, PVC, or scheduling. If all metrics "disappear" simultaneously on the dashboard, check Prometheus targets, scrape permissions, and storage paths before assuming the cluster has zero load.

## 8. Common errors and how to isolate them

| Symptom | Check first | Resolution direction |
|---|---|---|
| `kubectl top` reports `Metrics API not available` | `kubectl get apiservice v1beta1.metrics.k8s.io`; Metrics Server Pod/logs | Check APIService `Available`, whether addon is running, Metrics Server connectivity to kubelet, DNS/network, certificates, and RBAC |
| Metrics Server is Running but fails to fetch metrics from some Nodes | Metrics Server logs, Node status, kubelet endpoints, TLS | Verify Node addresses are reachable and certificates are valid; fix actual connection config |
| HPA displays `<unknown>` or `FailedGetResourceMetric` | `kubectl describe hpa`, `kubectl top`, container requests | Fix resource metric source or missing requests; verify workload target |
| Prometheus lacks `kube_deployment_*` metrics | Is KSM target `up`, `/metrics` endpoint, ServiceMonitor/selector | Fix scrape/discovery; check namespace, service port, permissions, and exporter config |
| Dashboard shows different CPU from `kubectl top` | Metric source, timestamp, `rate` window, unit, and label grouping | Compare same Pod/container and time window; distinguish millicores, cores, working set, and requests |
| Charts lack last week's data even though `kubectl top` works | Prometheus scraping, retention period, long-term storage system | Do not use Metrics Server as a history source; check collection/storage pipeline |
| KSM metrics show duplicate series or doubled values | Same exporter target scraped twice, replica/instance labels, aggregation method | Fix discovery and aggregation to prevent double-counting |

**On security:** Avoid disabling TLS verification in Metrics Server as a default workaround for kubelet certificate errors. Find the underlying cause in certificates, addresses, and trust chains. Restrict access to metric endpoints, configure RBAC as needed, and do not put sensitive metadata into metric labels arbitrarily.

## 9. Misconceptions to avoid

1. **"Once Metrics Server is installed, Grafana has all the metrics it needs."** False: Metrics Server mainly serves short-lived resource metrics APIs. Historical charts require a scraper/TSDB and appropriate measurement sources.
2. **"KSM tells you a Pod is consuming 1 CPU."** False: KSM knows `requests.cpu` or `limits.cpu` from the spec; live CPU consumption is a runtime measurement from kubelet/cAdvisor or Metrics Server.
3. **"Drop in replicas means out of CPU."** Insufficient basis: compare Deployment status, Pod events/logs, readiness, scheduler, and usage metrics.
4. **"Once Prometheus is running, HPA will scale on any PromQL."** False: HPA only reads exposed metrics APIs; custom/external metrics require a suitable adapter or provider.
5. **"`kubectl top` and Prometheus must match identically."** Not necessarily: different sources, sampling windows, metric definitions, update latencies, and unit conversions can create discrepancies.
6. **"No series means the value is 0."** False: a target may have lost connectivity, an exporter failed, a Pod was deleted, or a query filtered the wrong labels. Alert design should account for missing data.

## 10. Self-check

**Scenario A.** `kubectl top pod` works normally, yet Grafana cannot display the Pod's CPU from last week. What should be done?  
**Hint:** Verify that Prometheus scrapes actual usage from an appropriate source such as kubelet/cAdvisor, and check retention and targets; Metrics Server does not provide that history.

**Scenario B.** `kube_deployment_spec_replicas = 5` but `kube_deployment_status_replicas_available = 3`, while CPU usage is low. Should you raise CPU limits immediately?  
**Hint:** Not yet. First inspect Pod status, scheduler, readiness, events, and logs to see why replicas are not Available.

**Scenario C.** HPA target CPU is 70%, Pod declares request 200m and uses 100m. Roughly what is the utilization?  
**Answer:** `100m / 200m = 50%`, below the 70% target. That is only one signal in scaling decisions; still check replica count and HPA policy.

**Scenario D.** A business wants to scale by queue depth. Are Prometheus and Metrics Server alone enough?  
**Answer:** Not enough. You need a queue depth measurement source and an adapter/provider exposing custom or external metrics compatible with HPA.

## 11. Operational takeaways

- **Metrics Server → near-real-time resource usage → `kubectl top` and CPU/memory HPA.**
- **kube-state-metrics → Kubernetes object state → desired/observed state analysis.**
- **Prometheus/TSDB → collect and store metrics from multiple sources → history, dashboards, alerts, and trend investigation.**
- **Metrics do not replace events, logs, and traces.** During troubleshooting, connect metrics with Pod/Deployment status, scheduling, configuration, networking, and storage.

When selecting tools, start with the question to answer and the time horizon to observe. Choose the right metric source, verify the data path, and only then design dashboards or autoscaling rules. That is how you apply Kubernetes' **desired state** model alongside real signals to operate clusters safely and explainably.
