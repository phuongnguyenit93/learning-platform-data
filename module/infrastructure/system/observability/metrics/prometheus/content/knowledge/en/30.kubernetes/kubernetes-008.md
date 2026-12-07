# Distinguishing kubelet, cAdvisor, and kube-state-metrics Metrics

A Deployment <code>checkout</code> requests three replicas. A dashboard shows **two Pods Ready**, while one container's CPU reaches 0.9 cores, and the node's kubelet repeatedly logs container startup errors. These three questions are not answered by the same metrics source:

- **Kubernetes API objects** tell you how many replicas the Deployment desires, what phase each Pod is in, and whether containers are Ready or Waiting.
- **Kubelet and container statistics** tell you how the node handles Pod lifecycles, the runtime, and actual resource consumption.
- **Prometheus** scrapes those endpoints, attaches labels, and stores time series for querying and alerting.

Confusing <code>kube_pod_container_resource_requests</code> with <code>container_cpu_usage_seconds_total</code> can make a dashboard claim 500m CPU "usage" when that is actually the **declared CPU request**. Confusing <code>kubelet_running_pods</code> with <code>kube_pod_status_phase{phase="Running"}</code> blurs the distinction between node-level observations and Kubernetes API state.

This lesson belongs to the **Kubernetes** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, where learners operate Prometheus from scraping, service discovery, relabeling, labels, PromQL, and recording/alerting rules to TSDB, Grafana, and cardinality. Focus: **origins, semantics, latency, and combining** the three metric families: **kubelet**, **cAdvisor/container**, and **kube-state-metrics**.

> **Version boundary:** metric names, labelsets, stability stages, and endpoint contents vary by Kubernetes/kubelet, container runtime, kube-state-metrics, distribution, and chart. Examples use officially documented metric names, yet you must verify against your cluster's version and effective scrape output. Never infer metric names solely from a pre-built Grafana dashboard.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **resource usage**, **node-agent operations**, and **desired/observed Kubernetes object state**.
2. Identify kubelet <code>/metrics</code>, <code>/metrics/cadvisor</code>, <code>/metrics/resource</code>, <code>/metrics/probes</code>, and kube-state-metrics <code>/metrics</code>.
3. Understand the relationship between kubelet-embedded cAdvisor, CRI runtime metrics, and Metrics Server.
4. Pick the right metric for actual CPU usage, memory working set, restarts, Pod readiness, Deployment availability, and HPA/requests.
5. Explain why <code>container_cpu_usage_seconds_total</code> is a **Counter in core-seconds** requiring <code>rate()</code>, whereas <code>container_memory_working_set_bytes</code> is a **Gauge in bytes**.
6. Distinguish kubelet operation counters/histograms from API Pod status.
7. Understand <code>kube_pod_container_resource_requests</code> as declared per-container requests rather than CPU usage, and know when scheduler effective Pod requests are needed.
8. Write PromQL without mixing up <code>job</code>, <code>instance</code>, <code>node</code>, <code>namespace</code>, <code>pod</code>, <code>container</code>, and <code>uid</code>.
9. Combine usage from cAdvisor/resource endpoints with object state from KSM via controlled aggregation or vector matching.
10. Configure endpoint scrapes and ServiceMonitors while verifying TLS/RBAC/target discovery.
11. Prevent double-counting CPU/memory when scraping the same metric from both <code>/metrics/cadvisor</code> and <code>/metrics/resource</code>.
12. Diagnose missing KSM metrics caused by permissions/list-watch failures, API lag, opt-in flags, or allowlists.
13. Evaluate `metrics-server`, <code>kubectl top</code>, scheduler requests, and `node-exporter` as complementary sources **distinct** from KSM or cAdvisor.
14. Design dashboards, SLIs/alerts, read-only labs, and runbooks anchored on the right data sources.

## 2. Architectural Overview of the Three Metric Groups

~~~mermaid
flowchart LR
    API["Kubernetes API Server<br/>Pod/Deployment/Node spec+status"] -->|list/watch| KSM["kube-state-metrics<br/>/metrics:8080"]
    API -->|Pod assignments/config| KL["kubelet on each Node"]
    CRI["Container runtime / CRI"] -->|Container stats, status| KL
    CAD["cAdvisor / node cgroups"] -->|Container/node stats by mode| KL
    KL --> KM["kubelet /metrics<br/>runtime, pod workers, PLEG"]
    KL --> KC["kubelet /metrics/cadvisor<br/>container CPU/memory/fs"]
    KL --> KR["kubelet /metrics/resource<br/>CPU/memory resource"]
    KM --> PROM["Prometheus TSDB"]
    KC --> PROM
    KR --> PROM
    KSM --> PROM
    PROM --> G["Grafana / PromQL / alerts"]
~~~

Some distributions use managed agents/collectors, proxy/API-server forwarding, or custom security models; this diagram captures **source semantics** rather than asserting every cluster scrapes <code>https://node:10250</code> directly.

## 3. Quick Comparison: Choosing the Source by Question

| Question | Right Source | Example |
|---|---|---|
| How long does kubelet take to sync a Pod? | **kubelet <code>/metrics</code>** | <code>kubelet_pod_worker_duration_seconds</code> |
| Are container runtime start/create calls failing? | **kubelet <code>/metrics</code>** | <code>kubelet_runtime_operations_errors_total</code> |
| Which Pod actually consumes 0.8 CPU cores? | **container resource statistics** | <code>rate(container_cpu_usage_seconds_total[5m])</code> |
| How much memory working set is a container using? | **cAdvisor/resource metrics** | <code>container_memory_working_set_bytes</code> |
| How many replicas does the Deployment desire? | **kube-state-metrics** | <code>kube_deployment_spec_replicas</code> |
| How many replicas are available in the Deployment? | **kube-state-metrics** | <code>kube_deployment_status_replicas_available</code> |
| Is the Pod phase Pending/Running/Failed? | **kube-state-metrics** | <code>kube_pod_status_phase</code> |
| Was the container declared with a 250m CPU request? | **kube-state-metrics** or scheduler | <code>kube_pod_container_resource_requests{resource="cpu"}</code> |
| How many container restarts appear in object status? | **kube-state-metrics** | <code>kube_pod_container_status_restarts_total</code> |
| Where does <code>kubectl top pods</code> get data? | **Metrics Server / Metrics API** | <code>metrics.k8s.io</code>, not KSM |
| Detailed host CPU/disk/filesystem stats? | **node-exporter** or host instrumentation | <code>node_cpu_seconds_total</code>, distinct from KSM |

**Principle:** "*how many resources are being consumed?*" usually requires cgroup/runtime statistics; "*what does Kubernetes desire/report for object state?*" requires KSM; "*is the node-agent failing Pod/container lifecycle operations?*" requires kubelet component metrics.

## 4. Do Not Treat kubelet, cAdvisor, and KSM as Three Versions of One Metric

These datasets live in three different layers:

| Axis | kubelet <code>/metrics</code> | kubelet <code>/metrics/cadvisor</code> | kube-state-metrics <code>/metrics</code> |
|---|---|---|---|
| Subject | **Node-agent process** | Container/pod/node resource stats | **Kubernetes API objects** |
| Granularity | Node/process/operation/latency | Container/pod/cgroup/time/bytes | Pod/Deployment/Job/PVC/Node object |
| Mechanism | Kubelet internal instrumentation | cAdvisor or CRI per config/version | List/watch API objects |
| Purpose | Debug kubelet, runtime, pod lifecycle | Track CPU/memory/network/storage usage | Desired/status/owner/phase/requests |
| Example | <code>kubelet_runtime_operations_total</code> | <code>container_cpu_usage_seconds_total</code> | <code>kube_deployment_spec_replicas</code> |
| Label set | <code>operation_type</code>, <code>node</code>, metric-specific | <code>namespace</code>, <code>pod</code>, <code>container</code>, <code>id</code>... | <code>namespace</code>, <code>pod</code>, <code>uid</code>, <code>deployment</code>... |
| What it cannot prove | Whether Pod is Ready | Deployment desired replica count | Whether container uses 0.9 cores |
| When source drops | Kubelet endpoint/auth/process issue | kubelet stats/CRI/cgroup/permission | API list/watch/RBAC/KSM process issue |

`job` names like <code>kubelet</code>, <code>cadvisor</code>, and <code>kube-state-metrics</code> **are not guaranteed by Kubernetes**. They are set by scrape configs, charts, or collectors and differ across clusters; never treat `job` alone as proof of the underlying source.

## 5. What Is Kubelet?

<code>kubelet</code> runs on every Kubernetes Node, manages assigned Pod lifecycles, talks to the container runtime over CRI, and reports status to the control plane. It exposes several distinct metrics endpoints:

| Path on Kubelet | Information Type |
|---|---|
| <code>/metrics</code> | Kubelet **internal operations**: pod workers, runtime operations, PLEG, image pulls, running pods, volume stats... |
| <code>/metrics/cadvisor</code> | **Container/node resource metrics**, backed by cAdvisor or CRI depending on mode/version |
| <code>/metrics/resource</code> | Concise resource metrics for node, pod, container: CPU/memory and collection status |
| <code>/metrics/probes</code> | Probe execution metrics for liveness/readiness/startup, version-dependent |
| <code>/stats/summary</code> | **JSON Summary API**, not Prometheus exposition |

Kubelet typically serves HTTPS on port <code>10250</code> with authentication/authorization. Not all endpoints are exposed in every distribution or accessible from lab sandboxes. Read-only port 10255 is no longer recommended; never reopen an unauthenticated read-only port just to scrape.

## 6. Kubelet <code>/metrics</code>: Measuring Node-Agent Operations

Examples from Kubernetes metrics reference (availability/stability vary by version):

~~~promql
# Operations kubelet invokes on the container runtime, Counter.
kubelet_runtime_operations_total

# Runtime errors by operation type, Counter.
kubelet_runtime_operations_errors_total

# Runtime operation durations, classic histogram family.
kubelet_runtime_operations_duration_seconds_bucket

# Number of Pods with running pod sandboxes according to kubelet.
kubelet_running_pods
~~~

### Container Runtime Error Ratio

~~~promql
sum by (instance, operation_type) (
  rate(kubelet_runtime_operations_errors_total[5m])
)
/
clamp_min(
  sum by (instance, operation_type) (
    rate(kubelet_runtime_operations_total[5m])
  ),
  1e-9
)
~~~

This calculates the **error-to-operation ratio** of recorded kubelet operations—not "HTTP 5xx rate." <code>clamp_min</code> prevents division by zero, though near-zero operation volume makes ratios noisy; add a minimum volume filter on dashboards/alerts.

### Pod-Worker Duration

~~~promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(kubelet_pod_worker_duration_seconds_bucket[5m])
  )
)
~~~

Use classic <code>_bucket</code> queries only when the metric family actually exposes buckets and expected labels; version changes in histogram naming/mode may require adjusted PromQL. This measures **kubelet control-loop sync latency**, not user-facing API latency.

## 7. What Does cAdvisor Measure?

**cAdvisor** collects container/cgroup statistics such as CPU time, memory working set, I/O, filesystem, and select network metrics. In Kubernetes, users typically see `container_...` metric families via **kubelet <code>/metrics/cadvisor</code>**, without deploying a separate cAdvisor exporter.

Examples:

~~~promql
# Cumulative CPU time (core-seconds), Counter.
container_cpu_usage_seconds_total

# Current memory working set (bytes), Gauge.
container_memory_working_set_bytes

# Filesystem usage, may be absent depending on runtime/storage mode.
container_fs_usage_bytes
~~~

**Never assume** every node exposes all <code>container_...</code> metrics: container runtimes, CRI implementations, cgroup versions, kubelet flags, and managed Kubernetes platforms alter metric coverage and labels.

## 8. Computing Actual CPU Usage from Core-Seconds Counters

<code>container_cpu_usage_seconds_total</code> tracks cumulative **CPU seconds consumed**. Because it is a Counter, compute its rate of change over time:

~~~promql
sum by (namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      namespace="payments",
      pod!="",
      container!="",
      container!="POD"
    }[5m]
  )
)
~~~

Result units are **equivalent CPU cores**:

~~~text
Container accumulates 30 CPU-seconds over 60 wall-clock seconds
=> rate ≈ 30/60 = 0.5 cores

Container saturates 2 cores over 60 seconds
=> increases by ≈ 120 CPU-seconds
=> rate ≈ 2.0 cores
~~~

A Pod running multithreaded code can legitimately exceed **1 core**. This is not a fixed 0–100% percentage; to express % of request/limit/allocatable, divide by the **matching denominator type**.

### Why Filter <code>container!="POD"</code> and <code>container!=""</code>?

cAdvisor/CRI data often includes series for the pause/sandbox container (<code>container="POD"</code>) or aggregate parent cgroups (<code>container=""</code>). Summing both parent cgroups and child containers **double-counts** CPU. However, **never treat this filter as invariant across all runtimes**: inspect actual labels, especially across CRI providers and cluster upgrades.

### Never Run <code>rate()</code> on Memory Working Set

<code>container_memory_working_set_bytes</code> is a Gauge; inspect current values or <code>max_over_time</code> for peaks instead of applying <code>rate()</code> like a request Counter.

## 9. What Is Memory Working Set?

~~~promql
# Total container working set per Pod.
sum by (namespace, pod) (
  container_memory_working_set_bytes{
    namespace="payments",
    pod!="",
    container!="",
    container!="POD"
  }
)

# Peak working set per container over 30 minutes:
max_over_time(
  container_memory_working_set_bytes{
    namespace="payments",
    container!="",
    container!="POD"
  }[30m]
)
~~~

Working set is a cgroup/runtime figure representing **active/non-easily-reclaimable memory** per source semantics; it is **not synonymous** with application heap, pure RSS, Node memory used, or memory limits. Page cache behavior can influence it; to investigate OOMs, combine requests/limits, cgroup memory, container termination reason, and node memory pressure.

Do not compare <code>container_memory_working_set_bytes</code> directly against <code>kube_node_status_capacity{resource="memory"}</code> while ignoring units, labels, and metric scope.

## 10. How Does <code>/metrics/resource</code> Differ from <code>/metrics/cadvisor</code>?

Kubelet exposes <code>/metrics/resource</code> with focused CPU/memory metrics at Node, Pod, and container levels—for example, per Kubernetes metrics reference:

~~~text
node_cpu_usage_seconds_total
node_memory_working_set_bytes
pod_cpu_usage_seconds_total{namespace="payments",pod="checkout-..."}
pod_memory_working_set_bytes{namespace="payments",pod="checkout-..."}
container_cpu_usage_seconds_total{namespace="payments",pod="...",container="api"}
container_memory_working_set_bytes{namespace="payments",pod="...",container="api"}
resource_scrape_error
~~~

**Keep two things clear:**

1. The same metric name <code>container_cpu_usage_seconds_total</code> can appear on both <code>/metrics/cadvisor</code> and <code>/metrics/resource</code> depending on version.
2. Both endpoints differ in **purpose, metric sets, cadence/provider, and labels**; never sum both sources together as "total CPU."

When Prometheus scrapes both jobs, filter by standardized source labels (<code>job</code>/<code>metrics_path</code>) or authoritative recording rules to avoid double counting. When filtering by `job`, verify real job names in your deployment rather than assuming every chart uses <code>job="kubelet-resource"</code>.

## 11. Important Shift: <code>/metrics/cadvisor</code> Can Source Metrics from CRI

**Do not treat the URL <code>cadvisor</code> as proof that all metrics still come directly from cAdvisor.** In Kubernetes versions supporting **PodAndContainerStatsFromCRI**, kubelet can fetch pod/container resource statistics from the **Container Runtime Interface (CRI)** instead of cAdvisor and still expose them on the familiar path:

~~~text
Kubelet /metrics/cadvisor
   ├─ traditional mode: pod/container stats from cAdvisor
   └─ CRI mode:         pod/container stats from CRI runtime
                        node/machine stats still from cAdvisor
~~~

Per Kubernetes CRI pod/container metrics documentation:

- Requires runtime support (e.g., containerd 2.2+ or CRI-O 1.31+ per current guidance) and the corresponding feature gate enabled.
- When the runtime omits expected metrics, kubelet may **fall back** to cAdvisor.
- Metric <code>kubelet_metrics_provider{provider="cri"}</code> or <code>{provider="cadvisor"}</code> on kubelet <code>/metrics</code> identifies the active provider, **when present in that version**.
- Label compatibility issues can arise. Docs note CRI-O only adds `namespace`, `pod`, and `container` labels to CRI metrics on <code>/metrics/cadvisor</code> starting in **CRI-O 1.36.3**; older releases may omit them.

~~~promql
# Check active provider if exposed by kubelet.
kubelet_metrics_provider
~~~

**Operational impact:** after a kubelet/runtime upgrade, `sum by(namespace,pod)(rate(container_cpu_usage_seconds_total[5m]))` can drop series even while scraping stays `up=1`, simply because labels shifted. Before rewriting PromQL or assuming "the Pod uses zero CPU," check the active provider, runtime version, and raw labels per node.

## 12. <code>/stats/summary</code> Is Not a Prometheus Endpoint

Some older guides or scripts use:

~~~bash
# READ-ONLY, requires node proxy read permissions.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/stats/summary"
~~~

This returns the **JSON Summary API** containing node/pod/container stats, not Prometheus text exposition. While related to kubelet and cAdvisor/CRI providers, it differs:

~~~text
GET /metrics/cadvisor  → Prometheus exposition
GET /metrics/resource  → Prometheus exposition
GET /stats/summary     → Kubernetes kubelet JSON summary
~~~

Never set <code>metrics_path: /stats/summary</code> in a normal Prometheus scrape job expecting JSON to parse into <code>container_...</code> metrics. Consuming `/stats/summary` requires an adapter/collector or using the Prometheus endpoints instead.

## 13. Metrics Server and <code>kubectl top</code> Are a Separate Pipeline

`metrics-server` collects resource usage from kubelets and serves the `metrics.k8s.io` API. Commands like:

~~~bash
kubectl top nodes
kubectl top pods -A
~~~

rely on Metrics Server (or a compatible Metrics API provider), not Prometheus, cAdvisor scrapes, or KSM. Per Kubernetes node metrics docs, since **metrics-server 0.6.x**, it queries kubelet <code>/metrics/resource</code> instead of <code>/stats/summary</code> as its primary source.

| Tool | Data | Designed For |
|---|---|---|
| Metrics Server / Metrics API | Near-current CPU/memory, short-lived | Resource-based HPA and <code>kubectl top</code> |
| Prometheus scraping cAdvisor | Detailed container/node resource time series | Dashboards, long-term analysis, alerting |
| Prometheus scraping kubelet <code>/metrics/resource</code> | Standardized kubelet resource metrics | Resource tracking via that endpoint, distro-dependent |
| kube-state-metrics | API object spec/status | Desired state, readiness, restarts, requests/limits |

HPA can consume resource metrics, custom metrics, or external metrics via respective adapters; **never assume every HPA uses Prometheus**. KSM is **not Metrics Server** either, as KSM does not serve `metrics.k8s.io`.

If `kubectl top` shows CPU while Prometheus lacks `container_cpu_usage_seconds_total`, that is a divergence between **two separate pipelines**, not necessarily contradictory source metrics. Check scrape permissions, paths, and time windows first.

## 14. What Does kube-state-metrics (KSM) Do?

**kube-state-metrics** is an add-on that **lists/watches Kubernetes API resources** and converts **object spec/status/metadata** into gauge/counter metrics—such as Node allocatable capacity, Pod phase, Deployment desired replicas, Job status, and PVC capacity requests.

~~~mermaid
flowchart LR
    APIS["Kubernetes API Server<br/>Deployment/Pod/Node/PVC objects"] -->|LIST + WATCH| INF["KSM informers/cache"]
    INF -->|Kubernetes object state| EXP["KSM /metrics"]
    EXP --> SCRAPE["Prometheus scrape"]
    SCRAPE --> TSDB["TSDB + PromQL"]
~~~

KSM does not ask kubelet "how many CPU cores is this container using?" to generate <code>kube_deployment_spec_replicas</code>. It reads **Kubernetes API object fields**. KSM exposes **current object state** without trying to mimic `kubectl get` display heuristics or event logs.

Per current KSM docs:

- Default HTTP object-metrics endpoint is usually <code>:8080/metrics</code>.
- **KSM process self-telemetry** is typically on <code>:8081/metrics</code> (or configured host/port), exposing list/watch and HTTP metrics.
- KSM needs a ServiceAccount with **get/list/watch on watched resources** using least privilege.
- Several metrics/resources are opt-in via flags; not everything is enabled by default.
- KSM stores no long-term history: Prometheus must scrape and retain samples.

## 15. KSM: Deployment Desired and Available Replicas

Two commonly used gauges:

~~~promql
# Desired replicas declared on the Deployment.
kube_deployment_spec_replicas

# Currently available replicas per Deployment status.
kube_deployment_status_replicas_available
~~~

Example:

~~~text
kube_deployment_spec_replicas{
  namespace="payments",deployment="checkout"
} 3

kube_deployment_status_replicas_available{
  namespace="payments",deployment="checkout"
} 2
~~~

**Scenario:** desired is 3, available is 2; KSM reflects **an object status mismatch**. It **does not** tell you which container is burning CPU. To dig deeper, inspect KSM readiness, waiting reasons, and restarts, then correlate with kubelet/CRI resource usage and app logs.

### PromQL for Missing Replicas

~~~promql
clamp_min(
  kube_deployment_spec_replicas
    -
  kube_deployment_status_replicas_available,
  0
)
~~~

These two metrics usually share `namespace`/`deployment`, though labelsets can differ by distro/version. If subtraction returns empty, check labelsets and use explicit vector matching:

~~~promql
kube_deployment_spec_replicas
  - on (namespace, deployment)
kube_deployment_status_replicas_available
~~~

**Note:** scraping multiple KSM replicas with differing `job`/`instance` labels produces duplicate series; arithmetic fails unless both sides match one-to-one. In production, ensure one authoritative KSM series per Deployment or aggregate/deduplicate properly.

## 16. KSM: Pod Phase Is a One-Hot Gauge, Not a CPU Metric

A KSM metric family:

~~~promql
kube_pod_status_phase{phase="Pending"}
kube_pod_status_phase{phase="Running"}
kube_pod_status_phase{phase="Succeeded"}
kube_pod_status_phase{phase="Failed"}
kube_pod_status_phase{phase="Unknown"}
~~~

These emit multiple series per `phase` label holding **1 or 0** depending on status. To count Pods actually Pending:

~~~promql
sum by (namespace) (
  kube_pod_status_phase{phase="Pending"} == 1
)
~~~

Running `count(kube_pod_status_phase{phase="Pending"})` counts **all Pending series, including Pods with value 0**. Always filter with `== 1` (without `bool`) when counting active states.

**Phase Running ≠ Container Ready.** A Pod can be in `Running` phase while a container is NotReady; check `kube_pod_status_ready`/`kube_pod_container_status_ready` and matching flags.

## 17. KSM: Container Restarts and CrashLoopBackOff

~~~promql
# Cumulative restart Counter per container from API status.
kube_pod_container_status_restarts_total

# Restart increase over 15 minutes by Pod and container.
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total[15m])
)

# Containers currently Waiting due to CrashLoopBackOff, when exposed.
kube_pod_container_status_waiting_reason{reason="CrashLoopBackOff"} == 1
~~~

`kube_pod_container_status_restarts_total` is a Counter from **KSM API object status**, unrelated to `kubelet_runtime_operations_errors_total`. Container restarts can come from app exit codes, failed liveness probes, OOMKilled, or node disruption; investigate terminated reasons, logs, events, probes, and node stats.

**Lifecycle pitfall:** Pod recreation assigns a new `uid`; tracking restarts by Pod name alone can miss replacements across distinct Pod objects. For long-term workload crash counts, handle Pod UID changes explicitly rather than blindly summing Counters by name.

## 18. KSM: Requests/Limits Are Declarations, Not Actual Usage

Pod spec example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-example
  namespace: payments
spec:
  containers:
    - name: app
      image: example.invalid/checkout:demo
      resources:
        requests:
          cpu: "250m"
          memory: "256Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
~~~

KSM emits:

~~~promql
# CPU request per container, resource cpu, unit core.
kube_pod_container_resource_requests{resource="cpu",unit="core"}

# Memory limit per container, resource memory, unit byte.
kube_pod_container_resource_limits{resource="memory",unit="byte"}
~~~

Here `cpu: 250m` equals **0.25 requested cores**, not 0.25 cores actually consumed. `memory: 512Mi` equals **536,870,912 bytes limit**, not current memory used.

**Recent version note:** KSM Pod metrics docs point to **kube-scheduler `/metrics/resources`** metrics such as `kube_pod_resource_request`/`kube_pod_resource_limit` for **effective Pod-level requests/limits**, since init containers, pod overhead, and Pod-level resources can make summed container requests in KSM differ from what the scheduler actually reserves. Never treat `sum(kube_pod_container_resource_requests)` as an exact scheduling model for all Pods.

## 19. Distinguishing Capacity, Allocatable, Requests, and Usage

For a Node:

~~~text
Node capacity CPU:        8 cores
Node allocatable CPU:     7.5 cores
Pods' declared requests:  5 cores
Actual CPU use now:       3.2 cores
~~~

| Metric | Meaning |
|---|---|
| `kube_node_status_capacity{resource="cpu"}` | Total Node capacity in Node status, usually from **KSM** |
| `kube_node_status_allocatable{resource="cpu"}` | Schedulable Node resources (after reservations), usually from **KSM** |
| `kube_pod_container_resource_requests{resource="cpu"}` | Declared per-container requests, **KSM** |
| `kube_pod_resource_request` | Effective Pod resource request from **scheduler metrics**, version/config-dependent |
| `rate(container_cpu_usage_seconds_total[5m])` | Actual CPU consumed from **kubelet resource/cAdvisor statistics** |

You cannot infer "the Node is using 5 cores" from 5 cores of CPU requests; nor can you compute scheduling headroom as 7.5 - 3.2, since scheduling reserves against requests (and policies), not instantaneous usage.

A clear capacity dashboard separates **capacity, allocatable, effective requested, and usage** with explicit labels and units instead of lumping them into one "CPU" metric.

## 20. KSM `kube_*_labels`, Opt-In Flags, and Cardinality Risks

KSM can expose approved Kubernetes labels/annotations as Prometheus labels:

~~~text
kube_pod_labels{
  namespace="payments",
  pod="checkout-...",
  label_app="checkout",
  label_team="payments"
} 1
~~~

To expose governed labels, configure flags like:

~~~text
--metric-labels-allowlist=pods=[app,team],deployments=[team]
--metric-annotations-allowlist=pods=[example.com/owner]
~~~

These are **illustrative flag names/formats**; verify Kubernetes label keys and your deployed KSM version. KSM does not necessarily export all Kubernetes labels/annotations by default. **Never enable** `pods=[*]` or global annotations indiscriminately: Pod labels can contain commit hashes, UIDs, build IDs, or request IDs causing series churn, cost spikes, and metadata leaks.

KSM also provides `--metric-opt-in-list`, `--resources`, and release-specific metric filters; a missing metric may simply be **disabled**, rather than the Kubernetes object being absent.

## 21. KSM Self-Metrics and List/Watch Errors

KSM mirrors object state using Kubernetes informers, requiring API permissions and stable connectivity. KSM exposes self-telemetry such as:

~~~promql
# KSM Kubernetes API LIST operations (labels resource, result).
kube_state_metrics_list_total

# KSM Kubernetes API WATCH operations.
kube_state_metrics_watch_total
~~~

Per KSM README, versions emit series like:

~~~text
kube_state_metrics_list_total{resource="*v1.Node",result="error"}
kube_state_metrics_watch_total{resource="*v1.Pod",result="success"}
~~~

If counters with `result="error"` rise, check:

- Does the ServiceAccount/ClusterRole have `list`/`watch` on the exact resource and API group?
- Is the API server returning 403, 429, connection resets, or timeouts?
- Is KSM CPU/memory-starved, lagging informer caches?
- Is a newer Kubernetes resource incompatible with KSM's `client-go`?
- Can the KSM Pod reach the API server with valid TLS?

**KSM `up=1` does not guarantee API list/watch is succeeding.** KSM can return HTTP 200 on `/metrics` with an incomplete cache caused by RBAC or network failures. Monitor list/watch errors and cross-check with `kubectl get` when suspicious.

KSM typically serves **two endpoints**: object-state metrics (usually port 8080) and process/self-telemetry (usually port 8081). Scraping only one gives object state without diagnostic telemetry; check ports/ServiceMonitors before assuming telemetry was removed.

## 22. RBAC for KSM Differs from RBAC for Kubelet Metrics

| Source | Typical Permissions | Security Notes |
|---|---|---|
| KSM | Kubernetes API `list`/`watch` on watched resources | KSM sees broad namespaces/objects; metrics can expose sensitive metadata |
| Prometheus → kubelet directly | Kubelet authn/authz and metrics permissions | Never open unauthenticated kubelet ports |
| Prometheus → kubelet via API Server node proxy | Kubernetes API `nodes/proxy` `get` plus discovery permissions | `nodes/proxy` is sensitive; grant minimally |
| Prometheus → KSM `/metrics` | Network/Service access; auth/TLS if configured | Reading KSM does not grant direct API access |
| Prometheus Service Discovery | K8s API `get/list/watch` per role (nodes/pods/services/endpoints/EndpointSlices) | Discovery RBAC is separate from scrape RBAC |

A 403 fetching kubelet `/metrics/cadvisor` **does not prove KSM lacks permissions**; they are completely separate request paths. Conversely, KSM may miss Deployments due to missing watch RBAC while kubelet container CPU scraping works fine.

**Avoid** granting `cluster-admin` just to get a metrics path working. On kubelet, `nodes/proxy` carries a wide privilege surface requiring cluster policy review; many stacks use authentication proxies, API server proxies, or managed agents instead of direct access.

## 23. Reading Kubelet Endpoints via Kubernetes API Server Proxy (Read-Only Lab)

Assuming you **already have permission** to run `kubectl get --raw` on Node proxy. Replace `NODE_NAME` with a real Node name:

~~~bash
# READ-ONLY: internal kubelet metrics.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics"

# READ-ONLY: cAdvisor/CRI container resource metrics.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics/cadvisor"

# READ-ONLY: kubelet resource endpoint.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics/resource"

# READ-ONLY: probe telemetry.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics/probes"
~~~

Expected output on all four paths (when supported by cluster/version) is **Prometheus exposition**, not Kubernetes JSON objects. If you hit 401/403/404, record the **exact path, permissions, API server proxy policy, and version** rather than recklessly altering ClusterRoles or switching to an unauthenticated kubelet port.

### Inspecting Node Identity

~~~bash
# READ-ONLY.
kubectl get nodes -o wide
kubectl get node NODE_NAME -o json
~~~

Kubernetes API JSON describes the Node object (status/capacity/conditions), which **differs** from cgroup CPU time metrics. Compare object status alongside resource metrics for investigation, never conflating them as the same samples.

## 24. Scraping Kubelet: Sample Prometheus Config via API Proxy

The snippet below **illustrates a kubelet internal metrics job** through the API Server proxy. In practice, `kube-prometheus-stack`/Operator setups already provision matching ServiceMonitors—**check existing inventory before adding duplicate jobs**.

~~~yaml
scrape_configs:
  - job_name: "kubelet-internal-lab"
    scheme: https
    kubernetes_sd_configs:
      - role: node
    bearer_token_file: /var/run/secrets/kubernetes.io/serviceaccount/token
    tls_config:
      ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
    relabel_configs:
      - source_labels: [__meta_kubernetes_node_name]
        target_label: node
      - target_label: __address__
        replacement: kubernetes.default.svc:443
      - source_labels: [__meta_kubernetes_node_name]
        regex: (.+)
        target_label: __metrics_path__
        replacement: /api/v1/nodes/$1/proxy/metrics
~~~

To scrape the other endpoints, define **separate jobs** with corresponding `__metrics_path__`:

~~~text
/api/v1/nodes/$1/proxy/metrics/cadvisor
/api/v1/nodes/$1/proxy/metrics/resource
/api/v1/nodes/$1/proxy/metrics/probes
~~~

Requirements:

1. Prometheus ServiceAccount has Kubernetes Node discovery permissions and proxy/metrics permissions per cluster policy.
2. API Server DNS/CA/service token are accessible from the Prometheus Pod.
3. Never disable TLS verification (`insecure_skip_verify`).
4. Only one logical scrape job per endpoint/metric group unless HA redundancy is intentional.
5. Scrape timeout and interval accommodate Node count and stat payload size without overloading the API Server proxy.

**Load and RBAC:** API Server proxying adds a hop; on large clusters, direct authorized kubelet scrapes or managed endpoints often scale better. Do not finalize infrastructure choices solely from this illustrative YAML.

## 25. ServiceMonitor for KSM: Matching Service Labels and Named Port

Prometheus Operator/Kube Prometheus uses `ServiceMonitor` to select **Service endpoints** to scrape. **Conceptual manifest** example:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: ksm-object-state
  namespace: monitoring
  labels:
    release: monitoring-stack
spec:
  namespaceSelector:
    matchNames:
      - monitoring
  selector:
    matchLabels:
      app.kubernetes.io/name: kube-state-metrics
  endpoints:
    - port: http
      path: /metrics
      interval: 30s
~~~

Things to verify:

- Does a KSM Service carry label `app.kubernetes.io/name=kube-state-metrics` in the selected namespace?
- Is the **Service port name** actually `http`? If the chart names it `http-metrics`, this manifest will not match.
- Do the Prometheus CR's `serviceMonitorSelector` and `serviceMonitorNamespaceSelector` accept this ServiceMonitor?
- Does Prometheus scrape **both KSM metrics (8080) and telemetry (8081)** or just one?
- Does the KSM Service back multiple replicas emitting **identical full object metrics**? If so, prevent double counting.

`ServiceMonitor` is a Prometheus Operator CRD, **not core Kubernetes API**; do not apply if the cluster lacks the CRD/Operator. Avoid concurrently enabling annotation-based scraping if it scrapes KSM twice.

## 26. Why Not Use That Same ServiceMonitor to Scrape Kubelet?

KSM runs as a Deployment/Service in the cluster, whereas kubelet is a **node-level component** exposing endpoints on every Node. Operators/charts typically create a dedicated kubelet Service/Endpoints/EndpointSlice and a specialized kubelet ServiceMonitor covering multiple paths:

~~~text
Target group: kubelet /metrics
Target group: kubelet /metrics/cadvisor
Target group: kubelet /metrics/resource
~~~

A KSM ServiceMonitor matching KSM Pods **does not** discover kubelet Node endpoints. If `container_cpu_usage_seconds_total` is missing while `kube_deployment_spec_replicas` is present, inspect kubelet cAdvisor/resource target discovery instead of only checking KSM.

In `kube-prometheus-stack`, chart values control `kubelet`, `cAdvisor`, `resource`, and `kube-state-metrics`, though **exact names and paths vary by chart version**. Inspect rendered manifests and active targets rather than copying values from another version assuming identical behavior.

## 27. Labels Across the Three Sources Often Do Not Match

| Metric | Representative Labels | Notes |
|---|---|---|
| `kubelet_runtime_operations_total` | `instance`, `operation_type` | `instance` is typically the scrape target, not a Pod |
| `container_cpu_usage_seconds_total` | `namespace`, `pod`, `container`, `id`, `image`, `instance` | Labels depend on runtime/provider; parent cgroups need filtering |
| `pod_cpu_usage_seconds_total` | `namespace`, `pod` | From `/metrics/resource`, not a KSM metric |
| `kube_pod_container_status_ready` | `namespace`, `pod`, `container`, `uid` | API object, Ready state |
| `kube_pod_container_resource_requests` | `namespace`, `pod`, `container`, `resource`, `unit`, `node` | Declared requests, not usage |
| `kube_deployment_status_replicas_available` | `namespace`, `deployment` | Deployment object, no `container` label |
| `kube_node_status_allocatable` | `node`, `resource`, `unit` | Node object; check units carefully |

**Never join kubelet/cAdvisor and KSM on `instance`.** `instance` on cAdvisor may be `NodeIP:10250`, whereas on KSM it is `PodIP:8080`. Identical label name, **completely different entities**.

To join CPU usage with container requests, typically match on `namespace,pod,container` after removing duplicates; for Node status, use `node`; for Deployment status, use `namespace,deployment`. Always check actual labelsets and RHS cardinality before joining.

## 28. PromQL: Comparing CPU Usage to CPU Request with Matching Units

Computing **per-container** ratio from a chosen usage source and KSM requests:

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    job="kubelet-cadvisor",
    namespace!="",
    pod!="",
    container!="",
    container!="POD"
  }[5m])
)
/
on (namespace, pod, container)
sum by (namespace, pod, container) (
  kube_pod_container_resource_requests{
    job="kube-state-metrics",
    resource="cpu",
    unit="core"
  } > 0
)
~~~

**Replace job selectors** with your environment's real values. Example ratio output:

~~~text
Usage 0.75 cores / request 0.25 cores = 3.0
=> container is using 300% of its CPU request
~~~

This is not "300% of CPU limit" and does not prove throttling: CPU requests are scheduling weights, not hard caps; measuring throttling requires dedicated counters when exposed by your runtime (e.g., `container_cpu_cfs_throttled_periods_total`, subject to cgroup version caveats).

If two KSM replicas emit duplicate request series, `sum by` on the RHS **doubles the request** and artificially halves the usage/request ratio. Select one authoritative KSM series or deduplicate properly prior to aggregation rather than letting `sum` mask duplicates.

## 29. Use Pod-Level Metrics Instead of Summing Containers for Pod Totals

When kubelet `/metrics/resource` provides:

~~~promql
rate(pod_cpu_usage_seconds_total{namespace="payments"}[5m])
pod_memory_working_set_bytes{namespace="payments"}
~~~

this can be cleaner than summing all container series in a Pod. However:

- Never sum **both Pod-level and container-level** metrics into one total CPU figure; they measure overlapping resource scopes.
- Pod-level CPU usage and summed container CPU can differ due to overhead/infra containers, sampling/providers, and accounting rules.
- Never sum parent + child cgroups indiscriminately.
- Pod resource usage is still not **Pod requested resources** in the scheduler.

Query for "top CPU-consuming Pods":

~~~promql
topk(
  10,
  rate(pod_cpu_usage_seconds_total{
    namespace="payments",
    job="kubelet-resource"
  }[5m])
)
~~~

If your cluster does not scrape `/metrics/resource` or uses another job label, the query returns empty; fall back to summing standardized cAdvisor container CPU rather than assuming Pods use zero CPU.

## 30. Combining KSM Phase/Ready with Resource Usage via Tight Joins

Suppose you want **CPU usage of Running Pods** in a namespace:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    job="kubelet-cadvisor",
    namespace="payments",
    container!="",
    container!="POD"
  }[5m])
)
and on (namespace, pod)
(
  kube_pod_status_phase{
    job="kube-state-metrics",
    namespace="payments",
    phase="Running"
  } == 1
)
~~~

`and on` **filters** usage series by Pod state without multiplying usage by the state gauge. Note that a Running Pod might still be NotReady; when readiness is required, use the appropriate readiness metric and filter one-hot labels carefully.

**Limitation:** when a Pod is deleted, KSM immediately drops the object from its cache while recent container usage samples still linger in Prometheus lookback; the join drops those rows, which does not mean container usage never occurred. Also, overlapping KSM instances create duplicate RHS series; while set operator `and` avoids arithmetic one-to-many errors, an authoritative source is still good hygiene.

## 31. Verify All Three Sources Independently in Prometheus

Before writing combined queries, validate each stream separately:

~~~promql
# 1. kubelet node-agent:
kubelet_runtime_operations_total

# 2. Container resource statistics (after selecting one authoritative job):
container_cpu_usage_seconds_total{job="kubelet-cadvisor"}

# 3. KSM object-state:
kube_deployment_spec_replicas{job="kube-state-metrics"}
~~~

If any stream is empty:

1. Check Prometheus **Targets** and `/api/v1/targets?state=active`.
2. Inspect `job`, `instance`, `metrics_path`, `health`, `lastError`, and scrape interval.
3. Temporarily run the query **without a `job` filter** in read-only mode to see actual job labels.
4. Check if `metric_relabel_configs` dropped the metric.
5. For KSM, check API list/watch and version/opt-in flags; for kubelet, check CRI/cAdvisor provider and endpoint permissions.
6. Only afterward build joins/recording rules or conclude the metric is absent.

`up{job=...}=1` is necessary for a successful scrape, **not proof that specific metric families exist**.

## 32. Suggested Dashboard: Organized by Source

| Panel | Metric / Expression | Source |
|---|---|---|
| Kubelet runtime operation error rate | `rate(kubelet_runtime_operations_errors_total[5m])` | Kubelet |
| Kubelet pod sync duration p99 | `histogram_quantile(...kubelet_pod_worker_duration_seconds_bucket...)` | Kubelet |
| Containers CPU cores | `rate(container_cpu_usage_seconds_total[5m])` | cAdvisor/CRI |
| Containers memory working set | `container_memory_working_set_bytes` | cAdvisor/CRI |
| Node/pod CPU, when using resource endpoint | `node_cpu_usage_seconds_total`/`pod_cpu_usage_seconds_total` | Kubelet resource |
| Deployment desired/available replicas | `kube_deployment_spec_replicas`/`kube_deployment_status_replicas_available` | KSM |
| Pod Pending/Failed count | `kube_pod_status_phase` filtered `== 1` | KSM |
| Container restarts | `increase(kube_pod_container_status_restarts_total[15m])` | KSM |
| Declared CPU/memory requests | `kube_pod_container_resource_requests` | KSM |
| Effective Pod resource requests | `kube_pod_resource_request` | Scheduler if exposed |
| KSM list/watch errors | `kube_state_metrics_list_total`/`watch_total` | KSM telemetry |
| Scrape health | `up`, `scrape_duration_seconds` | Prometheus-generated |

A good dashboard labels panels explicitly—**"Used CPU (cores)"**, **"Requested CPU (cores)"**, **"Pod Ready"**, **"Kubelet errors/s"**—instead of a vague "Kubernetes health." For global dashboards, scope by `cluster`/`region` and never double-count HA replicas.

## 33. Alert Example: Deployment Missing Available Replicas

This alert relies on **KSM**, not container CPU:

~~~yaml
groups:
  - name: kubernetes-object-state
    rules:
      - alert: KubernetesDeploymentReplicasUnavailable
        expr: |
          (
            kube_deployment_spec_replicas
              - on(namespace, deployment)
            kube_deployment_status_replicas_available
          ) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Deployment has fewer available replicas than desired"
          description: "{{ $labels.namespace }}/{{ $labels.deployment }} short of desired replicas for 10m"
~~~

**Prerequisite:** a single logical KSM series per `namespace,deployment` at query time. If scraping two KSM replicas with distinct labelsets, select/deduplicate first; if the RHS is absent, subtraction returns an empty vector and will not fire.

Edge cases:

- `desired = 0` is a valid scaled-down state; this alert stays quiet when `available` is also 0.
- When the Kubernetes control plane or KSM loses data, maintain a **separate No-data/scrape alert** instead of treating silence as healthy.
- `for: 10m` measures sustained rule evaluations, distinct from scrape intervals. Tune thresholds and rollout allowances to your SLO.
- Deployment unavailability alone does not explain root cause; inspect Pod/container readiness, restarts, kubelet errors, and CPU/memory usage.

## 34. Alert Example: High Pod CPU Does Not Mean Pod NotReady

~~~yaml
groups:
  - name: kubernetes-container-usage
    rules:
      - alert: ContainerHighCPUCoreUsage
        expr: |
          sum by (namespace, pod, container) (
            rate(container_cpu_usage_seconds_total{
              job="kubelet-cadvisor",
              namespace!="",
              pod!="",
              container!="",
              container!="POD"
            }[5m])
          ) > 0.8
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Container using over 0.8 CPU cores continuously"
~~~

**This is an absolute 0.8-core threshold**, not "CPU >80% of limit." A container with a 4-core limit using 1 core is completely normal; calibrate thresholds to workload capacity/requests/limits and SLOs. On a container requesting 0.25 cores, 0.8 cores is 320% of request without necessarily hitting throttling.

To alert on usage/request ratio, use the expression in section 28 and **guard against zero/missing requests** causing silent gaps or false readings. Never rely on CPU usage alone to claim a Pod is unhealthy: kubelet, requests, readiness, and latency are separate axes.

## 35. Case Study A — KSM Reports Missing Deployment Replicas While CPU Looks Low

One morning:

~~~text
kube_deployment_spec_replicas{deployment="checkout"}             3
kube_deployment_status_replicas_available{deployment="checkout"} 2
container CPU checkout pods                                      ~0.2 cores/pod
kube_pod_container_status_waiting_reason{reason="CrashLoopBackOff"} 1
~~~

**Common mistake:** seeing low CPU and assuming there is no resource or application issue. In reality, a Pod stuck in `CrashLoopBackOff` **never stays running long enough to burn significant CPU**.

Logical investigation order:

1. Confirm **KSM state** shows desired=3, available=2, and identify which Pod/container is NotReady.
2. Run `kubectl describe pod` / `kubectl logs --previous` **where authorized** to inspect restart reasons, probes, exit codes, or OOMKilled.
3. Check `kube_pod_container_status_restarts_total` and waiting/terminated reasons.
4. Check kubelet `runtime_operations_errors_total`, image pulls, and node events if runtime/node issues are suspected.
5. Check cAdvisor/CRI CPU/memory **of that container during its brief running intervals**, rather than trusting an averaged low CPU figure.
6. Verify Deployment available replicas return to 3 and the alert clears as expected.

**Conclusion:** KSM reports **control-plane availability**; resource usage helps diagnose causes without replacing object state.

## 36. Case Study B — CPU Dashboard Doubles After Enabling `/metrics/resource`

Before rollout, Prometheus scraped kubelet `/metrics/cadvisor` and queried:

~~~promql
sum(rate(container_cpu_usage_seconds_total[5m]))
~~~

Post-rollout, the team enabled `/metrics/resource` as well. Both endpoints emit `container_cpu_usage_seconds_total` under different scrape job labels:

~~~text
container_cpu_usage_seconds_total{job="kubelet-cadvisor",pod="checkout-1",...}
container_cpu_usage_seconds_total{job="kubelet-resource",pod="checkout-1",...}
~~~

An unfiltered query **sums both series**, roughly doubling reported CPU despite unchanged workload.

### Resolution

1. Run `count by(job)(container_cpu_usage_seconds_total)` to see how many sources emit the metric.
2. Check active targets' `metrics_path` and new config.
3. Pick **one authoritative source** for container CPU dashboards (e.g., `job="kubelet-cadvisor"`) and verify consistency.
4. Do not accidentally drop pod/container metrics needed by HPA or other consumers; keep endpoints deliberately based on actual needs.
5. If retaining both endpoints for debugging, keep distinguishing labels and build deduplicated recording rules.
6. Audit other panels/rules using `container_memory_working_set_bytes` for the same double-counting bug.

**Conclusion:** identical metric names can come from multiple endpoints; `sum` never knows they represent copies of the same resource.

## 37. Case Study C — KSM `up=1` Yet Deployment Metrics Are Missing

After applying an RBAC update:

~~~text
up{job="kube-state-metrics"} = 1
kube_pod_status_phase          has data
kube_deployment_spec_replicas  missing
KSM list/watch errors for Deployments rising
~~~

Prometheus still scrapes KSM successfully, yet KSM **lacks list/watch permissions for Deployments** or Deployments were excluded by `--resources`/`--metric-allowlist`.

Sequence:

1. Check KSM logs, list/watch self-telemetry, and ServiceAccount permissions for the exact API group.
2. Check flags `--resources`, `--metric-allowlist`, `--metric-denylist`, and KSM/Kubernetes version compatibility.
3. Compare authorized `kubectl get deployments` output against Prometheus to confirm objects actually exist.
4. Verify the right KSM metrics endpoint (port 8080/ServiceMonitor) vs. telemetry port 8081.
5. Confirm Prometheus metric relabeling does not drop `kube_deployment_.*`.
6. Update RBAC/flags strictly via GitOps and least privilege; never grant `cluster-admin` as a shortcut.

**Conclusion:** HTTP scrape `up=1` does not guarantee **KSM's informer cache is complete**.

## 38. Case Study D — After a CRI Upgrade, Some Pods Lose Usage Labels

A cluster switches Kubelet from cAdvisor to the CRI provider for pod/container stats. Scrape targets remain UP and `container_cpu_usage_seconds_total` still appears, yet:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{namespace!=""}[5m])
)
~~~

suddenly drops Pods on a subset of Nodes.

### Analysis

Kubernetes docs highlight changes in **the provider behind `/metrics/cadvisor`** and label differences across runtime versions; specifically, for CRI-O, `namespace`/`pod`/`container` labels on CRI metrics were added only in release 1.36.3. If some Nodes run older runtime versions, series still exist yet **omit `namespace`/`pod`**.

### Verification

~~~promql
# Partition by provider if exposed by your kubelet version.
kubelet_metrics_provider

# Drop namespace/pod filters to count total present series.
count by (job, instance) (container_cpu_usage_seconds_total)

# Compare against series with non-empty namespace.
count by (job, instance) (
  container_cpu_usage_seconds_total{namespace!=""}
)
~~~

Then inspect kubelet versions, container runtime versions, feature gates, raw sample labels per node, and active metrics provider. **Never extract `namespace` via regex from cgroup IDs** without proving accuracy—misattribution across Pods or reused containers can result.

**Conclusion:** identical metric names and URLs do not guarantee identical providers or labelsets. Checking `kubelet_metrics_provider` and release notes belongs in Kubernetes upgrade regression testing.

## 39. Troubleshooting: Symptoms and Where to Check First

| Symptom | Check Which Source First? | Investigation Path |
|---|---|---|
| Deployment desired 3, available 2 | **KSM** | Spec/status, readiness, restarts, controller observed generation |
| Container CPU very high | **cAdvisor/CRI/resource** | `rate(container_cpu_usage_seconds_total)`, memory/limits |
| Kubelet pod-worker p99 high | **kubelet `/metrics`** | Pod worker histogram, PLEG/runtime operation latency |
| Node has frequent container creation errors | **kubelet `/metrics`** | Runtime operation errors, kubelet logs |
| Pod Pending while CPU is 0 | **KSM + scheduler** | Scheduling/events/requests; unstarted Pods naturally use zero CPU |
| KSM `up=1` yet Pod metrics missing | **KSM list/watch** | RBAC, resources/allowlists, list/watch errors |
| cAdvisor metric vanishes post-upgrade | **kubelet/CRI provider** | Feature gate, runtime version, metric family/labels |
| CPU metrics doubled | **Prometheus scrape jobs** | `/cadvisor` and `/resource` overlap, duplicate jobs |
| `kubectl top` shows CPU yet Prometheus has No data | **Metrics Server vs. Prometheus** | Two separate pipelines, scrape target/permissions |
| Pod Ready yet Deployment unavailable | **KSM** | Readiness/availability conditions, `minReadySeconds`, rollout |
| Pod Running yet app not serving | **KSM + app telemetry** | Container Ready/liveness and HTTP SLIs, not just phase |
| Container OOMKilled yet current memory low | **KSM + historical cAdvisor** | Last terminated reason, memory peak, Pod recreation |
| Usage/request join query returns empty | **KSM & cAdvisor labels** | Mismatched `namespace`/`pod`/`container`/`uid`, multi-RHS, missing requests |
| Usage/request ratio looks artificially tiny | **KSM duplicates/units** | Double-summed replicas, cores vs. millicores, requests vs. limits |
| `container_fs_usage_bytes` absent | **Runtime/storage/kubelet** | Coverage, CRI/cgroup/container filesystem mode |
| `node_cpu_seconds_total` empty | **node-exporter**, not KSM | Node exporter ServiceMonitor and host agent |
| `kube_node_status_allocatable` empty | **KSM Node informer** | RBAC/`--resources=nodes`, KSM scrape |
| Metrics missing for one namespace only | **KSM flags + RBAC** | `--namespaces`, namespace selector, permissions |
| Metrics vanish after object deleted | **KSM object lifecycle** | KSM stops exposing deleted objects; Prometheus staleness |
| `kube_*_labels` missing team label | **KSM labels allowlist** | Opt-in flag, real label, cardinality policy |
| KSM process CPU/memory high | **KSM telemetry** | API object count, allowlists, list/watch, sharding, limits |
| Prometheus scrapes KSM twice | **Prometheus discovery** | Duplicate ServiceMonitors/jobs/annotation scraping |
| KSM metric renamed or removed | **Version/stability stage** | KSM release docs STABLE/EXPERIMENTAL/DEPRECATED |
| Node stats missing on `/metrics/resource` | **Kubelet endpoint** | Version, permissions, container runtime |
| HPA scales yet CPU dashboard differs from `kubectl top` | **Metrics Server/Prometheus** | Cadence/aggregation/windows, requests, multiple sources |

**Diagnostic order:** clarify the business question → identify metric/source → check scrape target/`lastError` → inspect raw samples/labels → check versions/feature flags → fix PromQL logic/joins → update dashboards/rules. Never change multiple sources simultaneously.

## 40. Lab A — Read-Only Survey of All Three Sources

**Prerequisites:** authorized access to Prometheus and a Kubernetes cluster. No RBAC edits, ServiceMonitor creation, or Admin API enabling needed.

### Step 1 — Inspect What Prometheus Currently Scrapes

~~~bash
# READ-ONLY against an authorized Prometheus.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

From `activeTargets`, build this table:

| Target (from API) | `scrapeUrl` / `metrics_path` | `job` | `health` | `lastError` | Source Group |
|---|---|---|---|---|---|
| Node A | `.../metrics` | ... | ... | ... | kubelet |
| Node A | `.../metrics/cadvisor` | ... | ... | ... | cAdvisor/CRI |
| Node A | `.../metrics/resource` (if present) | ... | ... | ... | resource |
| KSM Service | `.../metrics` | ... | ... | ... | KSM objects |
| KSM telemetry (if present) | `.../metrics` | ... | ... | ... | KSM process |

**Never fabricate** endpoints that do not exist; record "not configured" or "insufficient permissions to observe."

### Step 2 — Query Each Source Independently

~~~bash
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=kubelet_runtime_operations_total'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=container_cpu_usage_seconds_total'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=kube_deployment_spec_replicas'
~~~

For each query, note labels, `job`/`instance`, sample values, and endpoint source. Do not merely record yes/no: `container_cpu_usage_seconds_total` can arrive from two jobs.

### Step 3 — Conclusion

**Lab A PASSES** when you identify at least one representative metric per available source, explain its type/unit/labels, and cleanly separate "operations," "resource usage," and "Kubernetes object state."

## 41. Lab B — Correlating Object Status with Raw Usage

**Objective:** separate "Pod NotReady" from "Pod consuming high CPU" without mutating the cluster.

### Step 1 — KSM Object State

~~~promql
kube_deployment_spec_replicas{namespace="payments",deployment="checkout"}
kube_deployment_status_replicas_available{namespace="payments",deployment="checkout"}
kube_pod_status_phase{namespace="payments",phase="Running"} == 1
kube_pod_container_status_ready{namespace="payments"} == 0
~~~

### Step 2 — cAdvisor/CRI Resource Usage

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="payments",
    container!="",
    container!="POD"
  }[5m])
)

sum by (namespace, pod) (
  container_memory_working_set_bytes{
    namespace="payments",
    container!="",
    container!="POD"
  }
)
~~~

### Step 3 — Comparative Analysis

| Observation | Likely Meaning |
|---|---|
| Pod Running, low CPU, container NotReady | App still initializing or readiness probe failing |
| Pod Pending, no resource usage | Not yet scheduled/running; do not assume scrape error |
| Pod Running, high CPU, Ready | Active load, not necessarily an incident |
| Pod Running, high CPU, NotReady | Inspect probes/events/logs and resource throttling |
| Pod gone from KSM yet usage retains recent samples | Object deletion/staleness/lifecycle timing |

**Lab B PASSES** when learners explain how datasets **are independent yet complementary**, avoiding substituting one source for another or calling low CPU proof of Pod health.

## 42. Lab C — Comparing `kubectl top`, Requests, and Usage

### Step 1 — Check All Three Data Layers

~~~bash
# READ-ONLY: Metrics API via kubectl, requires Metrics Server.
kubectl top pods -n payments

# READ-ONLY: Pod spec for declared requests/limits.
kubectl get pods -n payments -o json
~~~

In Prometheus:

~~~promql
# cAdvisor/CRI usage - compute rate from Counter:
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace="payments",
    container!="",
    container!="POD"
  }[5m])
)

# Declared request (KSM):
kube_pod_container_resource_requests{
  namespace="payments",
  resource="cpu",
  unit="core"
}
~~~

### Step 2 — Fill the Empirical Table

| Pod | `kubectl top` CPU | Prometheus CPU rate `[5m]` | CPU Request | Reason for Difference |
|---|---|---|---|---|
| Pod A | ... mCPU | ... cores | ... cores | Window/endpoint/provider |
| Pod B | ... mCPU | ... cores | ... cores | ... |

Unit conversions:

~~~text
250 mCPU = 250 millicores = 0.25 cores
1 CPU core = 1000 mCPU
~~~

The two usage numbers naturally differ due to **sampling windows**, query timestamps, providers, cgroup semantics, missing samples, or aggregation—not necessarily a bug. CPU request **is not a live measurement**, so never expect it to equal `kubectl top`.

**Lab C PASSES:** clearly distinguishes Metrics API usage, windowed Prometheus usage, and Kubernetes declared requests without claiming "the Pod uses exactly its request" if numbers happen to match.

## 43. Lab D — Detecting Doubled CPU Sources

**Objective:** prove a single metric name can arrive from two endpoints. Never enable duplicate scraping on production just to test: inspect only if your environment **already** has both sources, or use a sandbox fixture.

~~~promql
# List scrape jobs emitting this metric.
count by (job) (container_cpu_usage_seconds_total)

# Compare totals per job.
sum by (job) (
  rate(container_cpu_usage_seconds_total{
    namespace="payments",
    container!="",
    container!="POD"
  }[5m])
)
~~~

Verify in Targets API whether those jobs hit:

~~~text
.../metrics/cadvisor
.../metrics/resource
~~~

If both jobs carry matching series, test in sandbox:

~~~promql
# Single chosen source (hypothetical job; replace with runtime config).
sum(rate(container_cpu_usage_seconds_total{job="kubelet-cadvisor"}[5m]))

# Query prone to double counting when both sources exist.
sum(rate(container_cpu_usage_seconds_total[5m]))
~~~

**Do not expect an exact factor of 2**: sample differences, labels, resource coverage, and runtime versions vary. The key finding is overlapping sources that unfiltered aggregations double-count. After selecting an authoritative source, update recording rules/Grafana in staging and verify pre/post numbers.

**Lab D PASSES:** identifies overlapping jobs/`metrics_path`s, picks an authoritative policy, and proves the updated query stops double counting.

## 44. Lab E — Inspecting CRI/cAdvisor Provider per Node

### Step 1 — Pick an Authorized Node

~~~bash
kubectl get nodes -o wide

# READ-ONLY, when node proxy permissions are granted.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics"
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics/cadvisor"
~~~

### Step 2 — Query Provider and Labels

~~~promql
# Returns results only if kubelet version exposes this metric.
kubelet_metrics_provider

# Count container metrics carrying a non-empty namespace label.
count by (instance) (
  container_cpu_usage_seconds_total{namespace!=""}
)

# Count total container CPU series per instance.
count by (instance) (
  container_cpu_usage_seconds_total
)
~~~

If `kubelet_metrics_provider` is absent, **do not assume the provider is cAdvisor**; inspect kubelet version, flags, and logs. If the provider is CRI, check runtime version, label coverage, and fallback behavior—especially older CRI-O versions omitting expected labels.

### Step 3 — Self-Assessment

Learners should explain why URL `/metrics/cadvisor` keeps its name even when the provider of **pod/container statistics** switches, and why a label filter can drop series without any scrape failure.

**Lab E PASSES:** provides per-node provider/label evidence rather than guessing from URLs or job names.

## 45. Lab F — Separating KSM Errors from Kubelet Errors by Scenario

**Scenario:** Grafana loses `kube_deployment_status_replicas_available`, while `container_cpu_usage_seconds_total` works fine and the KSM target shows `up=1`.

### Decision Tree

~~~mermaid
flowchart TD
    A["Deployment metric No data"] --> B{"KSM /metrics scrape UP?"}
    B -->|No| C["Service/port/ServiceMonitor/network"]
    B -->|Yes| D{"KSM list/watch errors rising?"}
    D -->|Yes| E["RBAC/API availability/limits"]
    D -->|No| F{"Resource/metric enabled?"}
    F -->|No| G["--resources / --metric allowlist/opt-in"]
    F -->|Yes| H["Metric relabel, KSM version, query labels"]
    C --> I["Verify raw endpoint"]
    E --> I
    G --> I
    H --> I
~~~

Run read-only GETs:

~~~bash
kubectl get deployments -n payments
kubectl get pods -n monitoring

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=kube_state_metrics_list_total'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=kube_deployment_spec_replicas'
~~~

Where permitted in the lab, inspect KSM container args/logs; if access is restricted, record the blocker and collaborate with the cluster owner instead of granting `cluster-admin`.

**Lab F PASSES:** independently diagnoses KSM list/watch, KSM metric filtering, and Prometheus scraping, explaining why healthy cAdvisor metrics do not prove a healthy KSM informer.

## 46. Checking Source Completeness and Staleness

A metric can appear "missing" because **the source stopped emitting**, target scrapes failed, the object was deleted, relabeling dropped it, or PromQL selectors mismatched. Different cases:

| Source | When Data Stops Updating | What to Check |
|---|---|---|
| kubelet `/metrics` | Process down, TLS/RBAC error, or metric lifecycle change | Target health + metric docs |
| cAdvisor/CRI | Kubelet scrape failure, provider/labels change, container restart/delete | `up`, provider, container identity |
| KSM | Object deleted from API, informer lag/error, metric disabled | KSM list/watch, KSM flags, object inventory |
| Metrics Server | Metrics API unavailable, kubelet collection failure | `kubectl top`, `metrics-server` logs |

Example:

~~~promql
# Age of samples currently present in a vector:
time() - timestamp(kube_deployment_status_replicas_available)

# Scrape success for a target job:
up{job="kube-state-metrics"}
~~~

**Pitfall:** `timestamp()` returns timestamps only for series **still present**; once a series goes stale and disappears, the query does not return a row with "infinite age." Detecting missing state requires an **expected object inventory or absence alert** independent of the missing series itself.

When a Pod is deleted, KSM stops exposing that object, while Prometheus retains history per retention. Instant queries and `query_range` behave differently; never assume object deletion erases historical TSDB data.

## 47. Self-Assessment Questions with Answers

**1. What does kubelet `/metrics` primarily report?**

**Answer:** **internal node-agent operations** such as Pod workers, runtime operations, PLEG, and kubelet-related histograms/counters.

**2. What does `/metrics/cadvisor` primarily contain?**

**Answer:** container/node resource statistics such as CPU time, working set, and filesystem; the provider may be cAdvisor or CRI depending on mode/version.

**3. Does kube-state-metrics pull data directly from the container runtime?**

**Answer:** no. It lists/watches **Kubernetes API objects** and exposes metrics derived from spec/status/metadata.

**4. What does `kube_deployment_spec_replicas` reflect?**

**Answer:** desired replicas of a Deployment in the Kubernetes API—not CPU usage or HTTP requests.

**5. What does `kube_deployment_status_replicas_available` equal to 2 when `spec=3` mean?**

**Answer:** Kubernetes reports only 2 available replicas in object status; check readiness/rollout and Pod/container status.

**6. Which metric fits measuring a container using 0.8 CPU cores?**

**Answer:** `rate(container_cpu_usage_seconds_total[5m])` from kubelet cAdvisor/CRI or the corresponding Pod/container CPU metric from `/metrics/resource`.

**7. Why does `container_cpu_usage_seconds_total` require `rate`?**

**Answer:** it is a cumulative Counter in **core-seconds**; `rate` converts it into real-time cores per second.

**8. Is `rate(container_cpu_usage_seconds_total[5m]) = 1.7` invalid?**

**Answer:** no. A container can use multiple CPU cores concurrently; 1.7 cores is completely valid.

**9. Is `container_memory_working_set_bytes` a Counter or a Gauge?**

**Answer:** **Gauge in bytes**, showing current working set; never apply `rate()` as if it were cumulative usage.

**10. Does a 300Mi working set mean Java heap is 300Mi?**

**Answer:** no. It measures cgroup/container memory per provider semantics, distinct from Java heap, RSS, and hard limits.

**11. What does `kube_pod_container_resource_requests{resource="cpu"}` state?**

**Answer:** the **declared CPU request** in the Pod spec, not live CPU usage.

**12. How many cores is a 250m CPU request?**

**Answer:** **0.25 cores**.

**13. CPU usage is 0.75 cores and request is 0.25 cores: what is the usage/request ratio?**

**Answer:** **3.0** (300% of request), which does not by itself prove exceeding a CPU limit or throttling.

**14. According to recent KSM docs, where can more accurate effective Pod requests come from?**

**Answer:** `kube_pod_resource_request` from kube-scheduler `/metrics/resources` when supported by your version; it accounts for Pod-level resources and scheduling semantics.

**15. `kube_pod_status_phase{phase="Pending"}` emits series with values 0 and 1. Is counting Pending Pods via `count(...)` right?**

**Answer:** generally no; you must **filter `== 1`** first before summing or counting active Pending series.

**16. Does Pod phase Running guarantee all containers are Ready?**

**Answer:** no. Phase and readiness are distinct fields/semantics; check KSM readiness metrics.

**17. Which source provides `kube_pod_container_status_restarts_total`?**

**Answer:** kube-state-metrics, from Kubernetes object status; distinct from kubelet runtime operation errors.

**18. Does an increasing container restart Counter prove OOM?**

**Answer:** no. Check termination reasons, Pod events, logs, probes, and memory history.

**19. Does a KSM metric disappearing after Pod deletion mean Prometheus deleted its history immediately?**

**Answer:** no. KSM stops exposing the deleted object while history remains in TSDB per retention.

**20. Does KSM `up=1` guarantee all resources are listing/watching cleanly?**

**Answer:** no. Check `kube_state_metrics_list_total`, `watch_total`, logs, and RBAC.

**21. Why doesn't `kubectl top` always match a 5m Prometheus CPU rate?**

**Answer:** Metrics API/Metrics Server is a separate pipeline with different sampling windows, cadences, sources/providers, and aggregation.

**22. Starting with Metrics Server 0.6.x, where does it primarily pull kubelet resource stats?**

**Answer:** `/metrics/resource` instead of `/stats/summary` per Kubernetes node metrics docs.

**23. What does `/stats/summary` return?**

**Answer:** kubelet JSON summary, not standard Prometheus exposition format for a normal scrape job.

**24. Can you scrape both `/metrics/cadvisor` and `/metrics/resource` and sum `container_cpu_usage_seconds_total`?**

**Answer:** not without filtering; both endpoints can emit that metric name, so summing **double-counts**.

**25. Does URL `/metrics/cadvisor` guarantee container stats are still collected by cAdvisor?**

**Answer:** no; with `PodAndContainerStatsFromCRI`, the CRI runtime can provide pod/container stats on that same URL.

**26. Which metric reveals whether kubelet uses the CRI or cAdvisor provider, when exposed?**

**Answer:** `kubelet_metrics_provider{provider="cri"}` or `{provider="cadvisor"}`.

**27. Why can `namespace,pod`-grouped PromQL lose series after a runtime upgrade even while `up=1`?**

**Answer:** labelsets from CRI providers can differ—for example, older CRI-O versions omitted `namespace`/`pod`/`container` labels.

**28. Should you join KSM and cAdvisor on `instance`?**

**Answer:** no; `instance` holds the scrape target of two completely different endpoints. Use `namespace/pod/container` or valid label mappings.

**29. What does `kube_node_status_allocatable` report?**

**Answer:** allocatable resources on the Node object (KSM), not real-time CPU/memory usage.

**30. Which exporter usually emits `node_cpu_seconds_total`?**

**Answer:** **node-exporter**, not KSM; distinguish it from `node_cpu_usage_seconds_total` on kubelet's resource endpoint.

**31. When KSM emits Pod state yet lacks Deployment state, what should you inspect?**

**Answer:** KSM RBAC list/watch on deployments, resources/allowlist flags, Kubernetes API health, and metric relabeling; HTTP scrape UP is not enough.

**32. Are `label_team` labels in `kube_pod_labels` always exported by default?**

**Answer:** no. Depends on `--metric-labels-allowlist` and KSM policy. Enabling `pods=[*]` risks cardinality/cost blowups.

**33. Which ports usually serve KSM object metrics vs. self-telemetry?**

**Answer:** common defaults are object metrics on `8080/metrics` and telemetry on `8081/metrics`; verify per chart/version.

**34. When API Server Node proxy returns 403, should you open the unauthenticated kubelet port?**

**Answer:** no. Fix auth/RBAC using least privilege and cluster security policy.

**35. Will a `ServiceMonitor` with `port: http` work if the Service port is named `http-metrics`?**

**Answer:** no. `port` must match the target endpoint's **Service port name**; inspect rendered manifests.

**36. A KSM `kube_pod_status_phase` Pending series has value 0. Is the Pod Pending?**

**Answer:** no; a value of 0 on `phase="Pending"` means the Pod is **not** currently in that phase.

**37. Can you assume all KSM metric types are stable across every release?**

**Answer:** no. KSM docs classify metrics as STABLE/EXPERIMENTAL/DEPRECATED; check docs for your exact version.

**38. Why apply `rate` before `sum` on container CPU Counters?**

**Answer:** `rate` handles per-container resets and growth cleanly; summing raw Counter snapshots first skews results when Pods/containers restart.

**39. A Pod shows low CPU, NotReady, and CrashLoopBackOff; which source matters first?**

**Answer:** KSM status/last-termination/restarts alongside Pod events/logs and kubelet runtime metrics; low CPU never proves a Pod is healthy.

**40. What are the three core pillars when monitoring Kubernetes with Prometheus?**

**Answer:** **kubelet operations**, **actual resource usage** (cAdvisor/CRI/resource), and **Kubernetes object desired/observed state** (KSM)—plus application metrics for user-facing SLIs.

## 48. Kubernetes Metrics Acceptance Checklist

| Area | Criterion to Prove |
|---|---|
| **Scope** | Separated questions across node operations, actual usage, and Kubernetes object state? |
| **Versions** | Recorded Kubernetes, kubelet, runtime, KSM, `metrics-server`, and chart versions? |
| **Kubelet metrics** | `/metrics` scraped, providing needed runtime/PLEG/pod-worker metrics? |
| **Container stats** | `/metrics/cadvisor` yields CPU/memory metrics with right provider/labels? |
| **Resource endpoint** | If using `/metrics/resource`, resolved any overlap with `/cadvisor`? |
| **Provider** | Verified `kubelet_metrics_provider`, runtime version, and CRI feature gates where relevant? |
| **KSM** | Object metrics endpoint and telemetry endpoint configured/monitored properly? |
| **Kubelet RBAC** | Kubelet/API Server proxy endpoints enforce auth, CA, and least privilege? |
| **KSM RBAC** | KSM can list/watch required resources; errors/lag monitored? |
| **ServiceMonitor** | Selectors, namespaces, Service labels, and named ports match? |
| **Target health** | Prometheus Targets API, `up`, `lastScrape`/`lastError` checked per source? |
| **Duplicate targets** | No unintended double scraping via duplicate jobs or ServiceMonitors? |
| **CPU** | `rate(container_cpu_usage_seconds_total)` yields CPU cores, never confused with raw Counters? |
| **Memory** | `container_memory_working_set_bytes` treated as Gauge working set, not request? |
| **Requests** | KSM container requests/limits separated from actual usage with normalized core/byte units? |
| **Scheduler** | Used `kube_pod_resource_request` when effective Pod requests are required? |
| **Node state** | KSM capacity/allocatable never mislabeled as "node usage"? |
| **Pod status** | Phase/Ready/Waiting/Restart semantics and one-hot `== 1` understood? |
| **Vector matching** | Joins on `namespace`/`pod`/`container`/`node` preserve cardinality, avoiding bogus `instance` joins? |
| **KSM duplication** | Declared requests not doubled by scraping multiple KSM replicas? |
| **Metrics Server** | `kubectl top` understood as a separate Metrics API pipeline? |
| **Cardinality** | KSM label/annotation allowlists, Pod UID churn, histograms, and parent cgroups controlled? |
| **Security** | Kubelet never unauthenticated, no reckless `cluster-admin`, no sensitive label leaks? |
| **Staleness** | No-data alerts distinguished from 0; object deletion behavior handled? |
| **Dashboards** | Panels state explicit units, sources, and metric types rather than generic "CPU"? |
| **Alerts** | Deployment readiness, container usage, and kubelet operation errors have separate rule scopes? |
| **Canary** | Tested endpoint additions/removals, CRI provider changes, and KSM upgrades in staging? |
| **Rollback** | Defined owner, prior config, window, and abort criteria? |

**Final PASS** is not "all Kubernetes Pods Running," but **each metrics source accurately typed, labeled, safely scraped, and queried without conflating meanings or double counting**.

## 49. Official Documentation References

In practice, prioritize **documentation matching your running versions**, especially because metrics and KSM stability evolve per release:

- [Kubernetes — Observability](https://kubernetes.io/docs/concepts/cluster-administration/observability/): metrics pipeline, kubelet endpoints, and add-ons.
- [Kubernetes — Metrics for System Components](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/): kubelet `/metrics`, `/metrics/cadvisor`, `/metrics/resource`, `/metrics/probes`, RBAC, and lifecycle/stability.
- [Kubernetes — Metrics Reference](https://kubernetes.io/docs/reference/instrumentation/metrics/): names, types, and stability of `kubelet_*`, `container_*`, `pod_*`, `node_*`, and related endpoints.
- [Kubernetes — CRI Pod & Container Metrics](https://kubernetes.io/docs/reference/instrumentation/cri-pod-container-metrics/): `PodAndContainerStatsFromCRI`, `kubelet_metrics_provider`, fallbacks, and CRI-O labels.
- [Kubernetes — Node metrics data](https://kubernetes.io/docs/reference/instrumentation/node-metrics/): Summary API, cAdvisor/CRI, `metrics-server` 0.6.x, and `/metrics/resource`.
- [Kubernetes — Metrics for Object States](https://kubernetes.io/docs/concepts/cluster-administration/kube-state-metrics/): rationale for separating KSM and object-state groups.
- [kube-state-metrics — README](https://github.com/kubernetes/kube-state-metrics/blob/main/README.md): list/watch API, KSM metrics/telemetry endpoints, Metrics Server vs. KSM, sharding, security/permissions, release compatibility.
- [kube-state-metrics — Metric documentation](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/README.md): STABLE/EXPERIMENTAL/DEPRECATED stages and per-resource metric families.
- [kube-state-metrics — Pod metrics](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/metrics/workload/pod-metrics.md): `kube_pod_status_phase`, restarts, readiness, container requests/limits, and scheduler effective Pod request recommendations.
- [kube-state-metrics — Deployment metrics](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/metrics/workload/deployment-metrics.md): desired, available, updated, and observed generation metrics.
- [kube-state-metrics — CLI arguments](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/developer/cli-arguments.md): resource/metric allowlists, opt-in, and label/annotation allowlists.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): Kubernetes discovery, target/metric relabeling, scrape paths, auth/TLS, and rate windows.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `max_over_time`, histogram functions.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on`, `ignoring`, `group_left`, set operator `and`, and aggregations.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): ServiceMonitor/PodMonitor selectors, ports, auth, and sample/relabel config.

**All hostnames, namespaces, metric values, sample outputs, and sandbox URLs in this lesson are illustrative.** Read-only GET/query lab commands may be executed only on systems you are authorized to observe. No changes to Kubernetes RBAC, KSM config, or Prometheus runtime were executed while authoring this lesson.

## 50. Conclusion

To understand Kubernetes metrics accurately, focus on **who knows what**. **Kubelet `/metrics`** measures node-agent behavior: runtime operations, pod workers, PLEG, and processing latencies. **cAdvisor/CRI via kubelet `/metrics/cadvisor`** reports actual container/node CPU time, memory working set, and filesystem usage; **`/metrics/resource`** is an alternate resource-stats path with potential metric overlap. **kube-state-metrics** measures no CPU; it translates **Kubernetes API object spec/status** into metrics such as desired/available replicas, Pod phase, readiness, restarts, and declared requests/limits.

These three sources **complement rather than replace one another**. CPU usage never explains Deployment desired replicas; desired CPU requests are not CPU consumption; Pod Running does not guarantee Ready; KSM `up=1` does not prove informer list/watch health. Meanwhile, `kubectl top` uses Metrics API/Metrics Server, not KSM, and need not match Prometheus windows.

In PromQL, apply `rate` to core-seconds Counters, use Gauge values directly for memory working set, filter one-hot states with `== 1`, and join only on meaningful shared labelsets like `namespace,pod,container`. Avoid double-counting container metrics emitted by both `/metrics/cadvisor` and `/metrics/resource`, protect kubelet endpoints with TLS/RBAC, verify KSM allowlists/telemetry, and check **cAdvisor vs. CRI** providers across Kubernetes/runtime upgrades.

In operations, every dashboard and alert should state **data source, metric type, unit, labels, and state scope**. Verify endpoints with GET, check target health, metric labels, and object inventory before drawing conclusions. Reliable Kubernetes observability clearly separates **what Kubernetes desires, what status it reports, and what workloads actually consume**, combining those signals to pinpoint root causes.
