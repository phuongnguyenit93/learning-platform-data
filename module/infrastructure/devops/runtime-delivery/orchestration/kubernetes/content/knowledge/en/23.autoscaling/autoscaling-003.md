# Resource Metrics API and the Role of Metrics Server as an Add-on

> **Chapter: Autoscaling.** This lesson belongs to the module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads on a cluster based on **desired state** and safe operational principles. This lesson focuses on the **Resource Metrics API** (`metrics.k8s.io`) and **Metrics Server**: where CPU/RAM data comes from, why Metrics Server is an **add-on that must be deployed or provided by the platform**, and how that data feeds into **Horizontal Pod Autoscaler (HPA)** decisions.

## Learning Objectives

After this lesson, you will be able to:

1. Correctly explain the roles of Metrics Server, kubelet, Kubernetes API aggregation, and the `metrics.k8s.io` API group.
2. Distinguish **the Metrics API providing data** from **the HPA controller deciding replica changes** and the scheduler placing Pods onto nodes.
3. Read output from `kubectl top nodes/pods` and the `metrics.k8s.io/v1beta1` API endpoint; distinguish CPU in cores/millicores from memory in bytes/MiB.
4. Understand CPU **utilization relative to `requests.cpu`** and the HPA formula when using `averageUtilization`; avoid confusing CPU request, limit, and usage.
5. Distinguish **Resource metrics** from the **Custom Metrics API**, **External Metrics API**, Prometheus, and long-term observability systems.
6. Recognize why a missing Metrics Server or unhealthy APIService causes `kubectl top` to fail and prevents HPA resource metrics from computing utilization.
7. Deploy, on a **lab cluster that already has Metrics Server**, a Deployment/Service and an `autoscaling/v2` HPA using a CPU resource metric; verify and clean up resources properly.
8. Diagnose the data path from kubelet to Metrics Server, APIService to API server, RBAC to client, and HPA events/conditions—while avoiding unsafe workarounds such as disabling TLS verification.

## 1. The autoscaling problem requires a metrics source

For example, Deployment `api-web` has three replicas. When traffic increases, each Pod uses more CPU and the system needs to increase replicas to share the load. HPA needs **actual Pod CPU measurements**, along with CPU request information, to compare against a target threshold.

There are three separate questions:

- **Who provides Pod CPU/RAM measurements?** → kubelet records usage; Metrics Server collects and publishes the **Resource Metrics API**.
- **Who decides to scale up/down?** → The **Horizontal Pod Autoscaler controller** running in the control plane (usually inside `kube-controller-manager`), which calculates desired replicas from metrics and HPA policies.
- **Who creates/runs new Pods and places them onto nodes?** → HPA updates `scale` on the Deployment or supported workload; Deployment/ReplicaSet creates Pods; the scheduler picks nodes; **Cluster Autoscaler/node provisioner**, if present, handles adding nodes.

**Key point:** Metrics Server **is not HPA**, not a controller that changes `replicas`, not the scheduler, and does not add nodes itself. It supplies resource usage data to components that consume it.

```mermaid
flowchart LR
    K["Kubelet on each node<br/>CPU/memory stats"] -->|"scrapes via secure API"| MS["Metrics Server<br/>in-cluster add-on"]
    MS -->|"metrics.k8s.io API<br/>via API aggregation"| API["Kubernetes API server"]
    API --> TOP["kubectl top"]
    API --> HPA["HPA controller"]
    HPA -->|"updates Scale subresource"| DEP["Deployment / StatefulSet<br/>desired replicas"]
    DEP --> RS["Controller creates/deletes Pods"]
    RS --> SCH["Scheduler places Pods on nodes"]
```

The diagram shows the **control and observation data flow**, not the application HTTP request flow. HPA relies on near-real-time data, but measuring → fetching metrics → adjusting replicas → creating Pods → Pods Ready are all **asynchronous** steps.

### 1.1 Why not read CPU directly from the Pod object?

A Pod object normally contains:

- `spec.containers[].resources.requests/limits`: **budget declarations**, not current CPU/RAM usage.
- `status.phase`, `containerStatuses`, and readiness: lifecycle state, not current CPU consumption rate.
- `metadata.labels` and `ownerReferences`: workload identity.
- Node placement: which node the Pod is running on.

A Pod with `limits.cpu: 500m` does not mean it **is currently using 500m**. The Resource Metrics API provides **observed usage** so `kubectl top` and HPA know how much resource a workload is actually consuming.

## 2. What is the Resource Metrics API?

The Resource Metrics API typically uses the API group:

```text
metrics.k8s.io
```

In many current Kubernetes clusters, the served version is:

```text
metrics.k8s.io/v1beta1
```

Commonly published resources:

- **`NodeMetrics`**: CPU/RAM usage per node.
- **`PodMetrics`**: CPU/RAM usage per container in a Pod, with Pod/timestamp/window metadata.

This API is **separate** from `v1/Pod`, `v1/Node`, and `autoscaling/v2/HorizontalPodAutoscaler`. Here, `v1beta1` is the version of the **resource metrics endpoint**—it does **not** mean your HPA manifest should use `v1beta1`.

### 2.1 Two sample data structures

**PodMetrics** (illustrative only, not live cluster data):

```yaml
apiVersion: metrics.k8s.io/v1beta1
kind: PodMetrics
metadata:
  name: api-web-abc123
  namespace: metrics-hpa-lab
timestamp: "2026-11-29T02:00:00Z"
window: 15s
containers:
  - name: web
    usage:
      cpu: 125m
      memory: 82Mi
```

**NodeMetrics** (illustrative only):

```yaml
apiVersion: metrics.k8s.io/v1beta1
kind: NodeMetrics
metadata:
  name: worker-a
timestamp: "2026-11-29T02:00:00Z"
window: 15s
usage:
  cpu: 1250m
  memory: 6144Mi
```

Explanation:

| Field | Meaning | What not to infer |
|---|---|---|
| `timestamp` | Timestamp of the resource usage observation. | Data is updated instantaneously to the millisecond. |
| `window` | Time window used to interpret CPU consumption rate. | A single sample is enough to determine long-term trends. |
| `usage.cpu` | CPU usage expressed as CPU quantity (cores/millicores), typically the **average consumption rate** over the measurement window. | Percentage of CPU limit or CPU request used. |
| `usage.memory` | Memory usage metric, typically **working set** according to the metrics pipeline. | Total bytes of all files, pure RSS, application heap, or memory limit. |
| `containers[]` | CPU/RAM per container in a Pod. | Only application containers; sidecars can be included in total metrics. |

**Do not copy example timestamps/values to reason about a real cluster**. Window size, freshness, cgroup data, and how the pipeline accounts for memory depend on the environment and version.

### 2.2 CPU: cores, millicores, and percentages

Equivalent notations:

- `1000m` CPU ≈ **1 CPU core**.
- `250m` CPU ≈ **0.25 CPU core**.
- `50m` CPU ≈ **0.05 CPU core**.

**CPU usage** (e.g., `150m`) is an operational observation. **CPU request** (e.g., `200m`) is a parameter for scheduling and, in HPA CPU utilization, the **denominator**. **CPU limit** (e.g., `500m`) is the execution/throttling boundary if configured; it is not the denominator of HPA `averageUtilization`.

Example:

```text
Pod configured:
  requests.cpu = 200m
  limits.cpu   = 500m

Observed by Metrics Server:
  usage.cpu    = 150m

HPA CPU utilization relative to request:
  150m / 200m × 100% = 75%

Not:
  150m / 500m × 100% = 30%
```

If HPA targets 60% CPU utilization, an observed 75% suggests scaling up replicas, subject to the Pods evaluated, tolerance, missing metrics, and stabilization rules.

### 2.3 Memory: do not treat it like CPU

Memory is not a "consumption rate" like CPU. Metrics usually reflect **working set memory** at the observation point and cannot directly tell you:

- how much memory can be reclaimed;
- how many objects the Java heap currently holds;
- whether the application is about to OOM;
- whether the container has enough RAM for sudden traffic spikes.

HPA can also scale on memory usage, but **increasing replicas does not necessarily reduce memory per Pod** if the app maintains fixed caches/heaps or has a memory leak. CPU is an easier signal when starting to learn HPA, whereas memory requires workload-specific profiling.

### 2.4 Metrics not included in the standard Resource Metrics API

The Resource Metrics API serves **CPU and memory** for basic autoscaling. It does **not** natively provide:

- RPS/QPS, queue length, HTTP latency, error rates;
- open connection counts, Kafka consumer lag, DB pool wait times;
- disk I/O utilization, filesystem capacity, network throughput;
- multi-day metric history, histograms, distributed tracing;
- business metrics such as orders per second;
- log retention, alerting, and SLO reporting.

For those needs, use a monitoring/telemetry system and custom/external metrics adapters if HPA needs to scale on other signals.

## 3. How does Metrics Server work?

**Metrics Server** is a *cluster add-on* deployed separately or provided by a managed Kubernetes provider. It implements the Resource Metrics API for the cluster, collecting CPU/RAM from kubelets and serving it via the **Kubernetes API aggregation** layer.

### 3.1 Actual data path

```mermaid
sequenceDiagram
    participant L as Kubelet on node
    participant M as Metrics Server
    participant A as API server + aggregator
    participant U as kubectl top
    participant H as HPA controller
    M->>L: HTTPS fetch resource metrics
    L-->>M: Pod, container, node CPU/memory stats
    U->>A: GET metrics.k8s.io/v1beta1
    A->>M: Proxy request to APIService backend
    M-->>A: NodeMetrics/PodMetrics
    A-->>U: Display CPU/RAM table
    H->>A: Read Pod resource metrics
    A->>M: API aggregation request
    M-->>A: Latest available metrics
    H->>H: Compute desired replicas
    H->>A: Update Scale subresource
```

**No step in this diagram has Metrics Server calling the Deployment API directly to increase replicas**. It is primarily a **short-term metrics collector and server**, while the HPA controller holds the autoscaling logic.

### 3.2 Kubelet is a critical data source

Kubelet on each node holds container/Pod resource usage via container runtime/kernel stats mechanisms. Metrics Server typically queries kubelet's resource metrics endpoint, such as `/metrics/resource` on supported versions; older deployments/versions may use another path such as the Summary API.

Assumptions to verify:

1. Metrics Server can **reach kubelet over the network** on each node, typically via HTTPS port 10250 depending on configuration.
2. Metrics Server has valid authentication/authorization to read kubelet resource metrics.
3. Kubelet has a **serving certificate** matching the node identity/address Metrics Server uses.
4. Metrics Server resolves the correct **node address** (`InternalIP`/`Hostname` or another type configured and supported by the node).
5. Network infrastructure (CNI, firewalls, routing, node policies) allows traffic from Metrics Server to kubelet.
6. Kubelet/runtime actually exposes CPU/RAM metrics for the workloads being measured.

If only some nodes fail to provide metrics, HPA may lack data for Pods on those nodes; do not assume `Metrics Server Deployment Running` means **every node has metrics**.

### 3.3 API aggregation and APIService

The Resource Metrics API is typically registered with the API server via an **APIService**:

```text
v1beta1.metrics.k8s.io
```

The API server receives requests at:

```text
/apis/metrics.k8s.io/v1beta1/...
```

The aggregation layer forwards requests to the corresponding Metrics Server backend. Actual components include:

- An APIService declaring the group/version and backend Service;
- The Metrics Server Service/endpoints per chart or managed provider;
- Metrics Server Pod(s) or an equivalent controller;
- TLS between API aggregation and the extension API server, depending on configuration;
- Proper Kubernetes API authentication/authorization.

**An existing APIService is not enough**: it can show `Available=False` if the Service has no Ready endpoints, networking is unreachable, TLS/CA bundles are wrong, or Metrics Server is unresponsive.

```bash
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl describe apiservice v1beta1.metrics.k8s.io
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
```

These read-only commands require appropriate permissions. If the APIService has a different name or version, inspect API discovery first and cross-check how your provider deploys it.

### 3.4 Metrics Server is not pre-installed in every Kubernetes cluster

- Some clusters include Metrics Server out of the box as an add-on.
- Some clusters require **installing Metrics Server** using a platform-approved method before CPU/RAM HPA works.
- Some cloud providers offer their own metrics pipeline/extension API; verify the actual endpoints.
- Declaring `kind: HorizontalPodAutoscaler` does not automatically install Metrics Server.
- Having `kubectl` or `kube-controller-manager` does not guarantee the Resource Metrics API is operational.

**Do not blindly install a YAML URL found on the Internet into production** without checking Kubernetes version, requirements, TLS, Pod Security, quotas, networking, and cluster admin permissions.

## 4. How does Metrics Server differ from Prometheus, adapters, and monitoring?

This is where many operations teams get confused.

| Component / API | Primary data | What it is used for | What it should not be treated as |
|---|---|---|---|
| **Metrics Server** | Near-current Pod and node CPU/RAM. | `kubectl top`, CPU/RAM HPA, related autoscaling consumers. | Long-term historical storage or full alerting system. |
| **Resource Metrics API** `metrics.k8s.io` | `NodeMetrics`, `PodMetrics` CPU/RAM. | Standard interface for reading resource usage. | The HPA API or a source for all business metrics. |
| **HPA controller** | Reads resource/custom/external metrics per config. | Computes desired replicas and updates scale targets. | A metrics collector or node autoscaler. |
| **Prometheus / OpenTelemetry metrics backend** | CPU/RAM, application, infrastructure time series, histograms per pipeline. | Dashboards, alerts, SLOs, trend analysis, capacity planning. | Automatically serving `metrics.k8s.io` just by being installed. |
| **Custom Metrics API** `custom.metrics.k8s.io` | Metrics scoped to Kubernetes objects or Pods supplied by an adapter. | HPA on request rate or custom object-bound metrics, if adapter supports them. | A replacement for the default Resource Metrics API. |
| **External Metrics API** `external.metrics.k8s.io` | Metrics outside Kubernetes objects, e.g., queue backlog exposed by an adapter. | HPA on external signals provided by an adapter. | Implemented by Metrics Server by default. |
| **Metrics adapter / event-driven scaler** | Translates data from Prometheus, queues, cloud monitoring, or providers. | Exposes custom/external metrics to HPA or drives system-specific autoscaling. | A mandatory core component in every cluster. |

### 4.1 If we have Prometheus, do we not need Metrics Server?

**You cannot assume that.** Prometheus scraping metrics does not mean HPA can read from `metrics.k8s.io`. For HPA to use standard Resource metrics, the cluster needs a **Resource Metrics API served with valid data**. A provider or setup might use another implementation instead of Metrics Server to serve that API, but a standalone Prometheus server does not serve the Resource Metrics API by default.

Conversely, having Metrics Server running **cannot replace** Prometheus/telemetry for:

- 30-day CPU charts;
- alerts when p95 latency rises;
- memory leak analysis and historical OOMs;
- tiered latency, error budgets, and SLOs;
- queue depth or business metrics.

### 4.2 Do KEDA or adapters replace Metrics Server?

Event-driven systems (like KEDA when installed) typically work with **external/custom metrics** or custom scaling mechanisms, whereas CPU/RAM HPA needs a Resource Metrics API source.

Do not install another scaler to "fix" `kubectl top` errors if Metrics Server is simply missing; identify which API the controller or command is calling. Many clusters run **Metrics Server + Prometheus + adapters** together without overlapping roles.

## 5. How does HPA derive CPU utilization?

For an `autoscaling/v2` HPA using `type: Resource`, `name: cpu`, and `target.type: Utilization`:

- HPA fetches current CPU usage from the Resource Metrics API.
- It reads the **CPU requests** of the containers in the Pod to compute utilization.
- The controller compares current utilization against the target value.
- Recommended replicas are derived from the demand ratio, then bounded by min/max, tolerance, stabilization, rate policies, Pod readiness/missing metrics, and other rules.

### 5.1 Basic formula

```text
desiredReplicas = ceil(
  currentReplicas * currentMetricValue / desiredMetricValue
)
```

This is the **baseline target formula** and does not represent every detail of the HPA algorithm. For CPU utilization, `currentMetricValue` and `desiredMetricValue` are the respective percentages.

Suppose:

- HPA has **3 replicas**.
- Each Pod has a total CPU request of **200m**.
- Current average CPU usage per Pod is **150m**.
- HPA sets `averageUtilization: 60`.

When all Pods have the same CPU request and valid metrics:

```text
current utilization = 150m / 200m × 100% = 75%
desired utilization = 60%

desiredReplicas = ceil(3 × 75 / 60)
                = ceil(3.75)
                = 4
```

Thus HPA may recommend **4 replicas**, subject to `minReplicas`/`maxReplicas`, tolerance, scale-up/down policies, and other signals. There is no guarantee replicas change the instant a single CPU sample increases.

### 5.2 What happens when CPU requests are missing?

With CPU `averageUtilization`, container CPU requests must be set to calculate utilization ratios. If a container lacks a request and admission does not apply a suitable default, HPA may **fail to compute CPU utilization** for that Pod/metric and report a metric error. Sidecars added by an injector are a frequent culprit.

Example **insufficient** for CPU utilization HPA to work reliably:

```yaml
containers:
  - name: web
    image: nginx:1.27
    # Missing resources.requests.cpu
```

Example with request/limit:

```yaml
containers:
  - name: web
    image: nginx:1.27
    resources:
      requests:
        cpu: 200m
        memory: 128Mi
      limits:
        cpu: 500m
        memory: 256Mi
```

**Request is not actual CPU usage.** Setting requests too low can make CPU utilization report 200% even when absolute usage is small, causing unexpected scaling. Setting requests too high can make it harder for the scheduler to place new Pods and make HPA sluggish to react. Request sizing requires empirical measurement and application criteria.

### 5.3 How does HPA read metrics for multi-container Pods?

Pod-level Resource metrics aggregate container usage, and CPU utilization relates to the **requests of the relevant containers**. If a sidecar consumes significant CPU, total Pod metrics can rise even when the web app has little load.

On supported Kubernetes/HPA versions, you can consider **ContainerResource** metrics to target a specific container; however, feature support and schema must be verified on the cluster. Never assume all CPU HPAs ignore proxy sidecars.

**Why this matters:** after adding a service mesh sidecar, Pod CPU may increase and trigger HPA earlier while app RPS remains unchanged. Pick metrics matching the bottleneck and evaluate sidecar requests.

### 5.4 HPA does not scale from a single data point

Kubernetes HPA also applies:

- **Tolerance:** ignores small deviations from target per controller/version settings.
- **Scale-down stabilization:** replica reductions may be delayed to avoid flapping when metrics just dropped.
- **Rate limits/behavior:** caps scale-up/scale-down speed via `behavior.scaleUp/scaleDown`.
- **Missing metrics/unready Pods:** the controller computes conservatively to prevent unsafe scaling, especially during CPU startup and for fresh metrics.
- **Multiple metrics:** computes a replica recommendation per metric and chooses the appropriate value (typically the maximum); an error fetching one metric can block scale-down even when another metric is valid.
- **No node capacity:** HPA can still raise desired replicas while new Pods remain **Pending** due to insufficient CPU/RAM or scheduling constraints.

**Therefore, `kubectl top` showing high CPU does not guarantee HPA will add replicas on the next poll.** Inspect HPA spec/status/conditions/events and Pod/Deployment state.

## 6. HPA manifest using the Resource Metrics API

Below is an `autoscaling/v2` HPA example scaling Deployment `web` on CPU:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-cpu-hpa
  namespace: metrics-hpa-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
```

Explanation:

| Field | Role |
|---|---|
| `scaleTargetRef` | The workload with a `scale` subresource managed by HPA; here Deployment `web`. |
| `minReplicas` | Minimum replica count. |
| `maxReplicas` | Maximum count; caps HPA's scale-up requests, not absolute cluster capacity. |
| `metrics[].type: Resource` | Uses Resource metrics (CPU/memory). |
| `resource.name: cpu` | Selects the CPU metric from the resource metrics pipeline. |
| `target.averageUtilization: 60` | Target CPU usage equal to 60% of CPU **requests**, not 60% of CPU limits. |
| `behavior.scaleUp` | Caps replica scale-up rate per declared policy. |
| `behavior.scaleDown` | Stabilizes and caps replica scale-down rate to prevent oscillation. |

**Do not manually edit `Deployment.spec.replicas` continuously while HPA manages the same workload.** Two desired-state sources will fight over scale control; manage changes via your GitOps/Helm workflow and HPA policy. When disabling HPA, follow a runbook with rollback and clear replica targets.

### 6.1 Can a memory metric be added?

Yes, for example a second entry in `spec.metrics`:

```yaml
- type: Resource
  resource:
    name: memory
    target:
      type: Utilization
      averageUtilization: 75
```

However, choosing a memory target requires understanding the `requests.memory` denominator, working set behavior, and workload characteristics. A memory leak can cause HPA to keep adding replicas without **fixing the leak**. Do not combine CPU+memory arbitrarily just to "scale more accurately"; HPA evaluates multiple signals and may scale based on whichever metric recommends more replicas.

### 6.2 New Pods and missing measurements

When a Deployment scales up:

1. ReplicaSet creates a new Pod; the Pod may be `Pending`/`ContainerCreating`.
2. Scheduler places the Pod onto a node.
3. Kubelet begins tracking container CPU/memory.
4. Metrics Server collects metrics on its scrape interval.
5. HPA receives metrics via the Resource Metrics API in a subsequent loop.
6. Readiness/startup and metric calculation rules may temporarily exclude or adjust certain Pods as unstabilized.

Thus, right after workload startup or scaling, `kubectl top pod` may temporarily report "metrics not available" even though the Pod status is Running. That **does not by itself prove Metrics Server is completely broken**.

## 7. Lab: checking the Resource Metrics pipeline and CPU HPA

> **Safety boundary:** practice in a dedicated lab namespace `metrics-hpa-lab`. API read steps can be run on clusters where you have permissions; creating Deployments/HPAs requires confirming your context and permissions. This lesson **does not install Metrics Server**. If the cluster lacks the Resource Metrics API, stop at the diagnostic section and ask the platform team to install/restore the add-on via their process. Do not run load tests that incur cost or pressure production nodes.

### 7.1 Step 1 — Verify Resource Metrics API readiness

Read-only commands:

```bash
kubectl config current-context
kubectl version
kubectl api-resources --api-group=metrics.k8s.io
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl describe apiservice v1beta1.metrics.k8s.io

kubectl top nodes
kubectl top pods -A
```

The `-A` commands require cluster-wide permissions; if not granted, check only authorized namespaces:

```bash
kubectl top pods -n default
kubectl auth can-i list pods.metrics.k8s.io -n default
```

**Expected when the pipeline is healthy:** the Resource Metrics API is served, the APIService shows `Available=True` under normal conditions, and `kubectl top` returns CPU/RAM for most nodes/Pods after sufficient observation time. Empty `kubectl top` output for a newly created Pod is not itself a critical error.

**If `kubectl top` fails:** check whether the error is `403 Forbidden` (RBAC), `404 NotFound` (missing API), `ServiceUnavailable` (APIService/backend), timeout, or missing metrics for a specific Pod. Never conclude node CPU infrastructure is broken based on one failed `kubectl top` command.

### 7.2 Step 2 — Inspect the raw Resource Metrics API

If the APIService serves `v1beta1` and you have permission:

```bash
# List published resource kinds:
kubectl get --raw "/apis/metrics.k8s.io/v1beta1"

# NodeMetrics for all nodes; requires appropriate permissions:
kubectl get --raw "/apis/metrics.k8s.io/v1beta1/nodes"

# PodMetrics in an authorized namespace, once Pods exist:
kubectl get --raw "/apis/metrics.k8s.io/v1beta1/namespaces/metrics-hpa-lab/pods"
```

The lab namespace PodMetrics endpoint **will not have meaningful data** before the lab creates Pods. The JSON response may be an empty list or an error if the namespace does not exist yet; do not treat that as proof that Metrics Server is absent.

When reading the response, focus on:

- `kind: PodMetricsList` or `NodeMetricsList`;
- `items[].timestamp` and `window`;
- `containers[].usage.cpu/memory` or NodeMetrics `usage`;
- Pod/node names and namespaces;
- data age, and whether the Pod still exists and is Running/Ready.

Do not paste raw cluster JSON into public tickets if metadata/namespaces contain sensitive internal details.

### 7.3 Step 3 — Create an isolated namespace (when permitted)

```bash
kubectl get namespace metrics-hpa-lab
kubectl get resourcequota,limitrange -n metrics-hpa-lab

# WRITE COMMAND, only if the lab namespace does not exist and you are authorized:
kubectl create namespace metrics-hpa-lab
```

If the namespace does not exist yet, `get resourcequota,limitrange` will report NotFound; rerun after creating the namespace. Never run create commands on a production cluster without approval.

### 7.4 Step 4 — Deployment and Service with explicit CPU requests

Save `metrics-hpa-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: metrics-hpa-lab
  labels:
    app.kubernetes.io/name: metrics-hpa-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: metrics-hpa-web
  template:
    metadata:
      labels:
        app: metrics-hpa-web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 200m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: metrics-hpa-lab
spec:
  type: ClusterIP
  selector:
    app: metrics-hpa-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Nginx is a simple web example and **is not guaranteed to generate enough CPU load by itself to trigger scale-up**. This lesson mainly verifies **the metrics pipeline and HPA resource metrics**, without requiring artificial CPU stress. Production requires digest-pinned/approved images, `runAsNonRoot`/Pod Security/registry policy compliance; if a restricted lab cluster rejects default Nginx, substitute an approved web image and adjust ports/probes. Do not lower security policies just to run a demo.

**Requests/limits explanation:** each Pod requests 200m CPU and 128Mi memory; the scheduler uses requests to place Pods. HPA computes CPU utilization relative to the CPU request. The 500m CPU limit is a runtime ceiling, not the denominator.

### 7.5 Step 5 — Dry-run and deploy the web app

```bash
kubectl apply --dry-run=server -f metrics-hpa-web.yaml
kubectl diff -f metrics-hpa-web.yaml

# WRITE COMMAND in lab only:
kubectl apply -f metrics-hpa-web.yaml
kubectl rollout status deployment/web -n metrics-hpa-lab --timeout=180s

# Observe:
kubectl get deployment,replicasets,pods,svc -n metrics-hpa-lab -o wide
kubectl get pods -n metrics-hpa-lab -l app=metrics-hpa-web \
  -o wide --show-labels
```

Wait for Pods to become Running and Ready, then read Metrics Server after a collection cycle:

```bash
kubectl top pods -n metrics-hpa-lab
kubectl top pod -n metrics-hpa-lab --containers
kubectl get --raw "/apis/metrics.k8s.io/v1beta1/namespaces/metrics-hpa-lab/pods"
```

**Expected:** PodMetrics exist for the web Pods and `kubectl top` shows CPU/RAM. If metrics are missing immediately after deploy, recheck after a few scrape cycles; do not treat one empty sample right at startup as definitive proof of a broken pipeline.

### 7.6 Step 6 — Create the CPU HPA

Save the HPA manifest from section 6 as `metrics-hpa-cpu.yaml`, keeping `namespace: metrics-hpa-lab` and `scaleTargetRef.name: web`, then run:

```bash
kubectl apply --dry-run=server -f metrics-hpa-cpu.yaml
kubectl diff -f metrics-hpa-cpu.yaml

# WRITE COMMAND on lab cluster:
kubectl apply -f metrics-hpa-cpu.yaml

# Observe HPA:
kubectl get hpa -n metrics-hpa-lab
kubectl describe hpa web-cpu-hpa -n metrics-hpa-lab
kubectl get hpa web-cpu-hpa -n metrics-hpa-lab -o yaml
kubectl get deployment web -n metrics-hpa-lab \
  -o jsonpath='{.spec.replicas}{"\n"}'
```

In a low-load web environment, HPA may stay at the **minimum 2 replicas**. That is **expected** when CPU utilization is low. Do not overload a shared/production cluster or conclude HPA "is not working" simply because `CURRENT/TARGET` is below threshold.

If Metrics Server lacks data yet or Pods are newly created, HPA may temporarily show `<unknown>/60%` or a condition stating resource metrics could not be fetched. Inspect `describe hpa` and the Resource Metrics API rather than randomly changing targets.

### 7.7 Step 7 — Compare requests, observed usage, and HPA target

Read the CPU request spec:

```bash
kubectl get deployment web -n metrics-hpa-lab \
  -o jsonpath='{.spec.template.spec.containers[0].resources.requests.cpu}{"\n"}'

kubectl top pods -n metrics-hpa-lab
kubectl get hpa web-cpu-hpa -n metrics-hpa-lab -o yaml
```

Do a hand calculation for one Pod using the collected CPU data (for example, if `kubectl top` reports `120m` and request is `200m`, utilization is about **60%**). Across multiple Pods with identical CPU requests, divide total CPU usage by total CPU requests of Pods with valid metrics to estimate percentage utilization.

**Do not expect a single `kubectl top` calculation to match HPA status identically:** measurement timing, metric windows, unready Pods, missing metrics, conservative controller math, and HPA sync timing can differ.

### 7.8 Step 8 — Safe cleanup

Verify you only own the lab resources:

```bash
# WRITE COMMANDS: delete HPA first to stop controlling replicas.
kubectl delete hpa web-cpu-hpa -n metrics-hpa-lab --ignore-not-found

# Delete lab workloads; do not delete Metrics Server or APIService.
kubectl delete deployment web -n metrics-hpa-lab --ignore-not-found
kubectl delete service web -n metrics-hpa-lab --ignore-not-found
```

Do not delete shared namespaces, APIServices, kubelets, or the Metrics Server Deployment. If HPA/Deployment are managed by GitOps, remove them from the source manifests via your workflow so the controller does not recreate them.

## 8. Diagnosing why `kubectl top` is not working

The best approach is to **follow the data path** instead of restarting the control plane.

### 8.1 Case 1 — Resource Metrics API does not exist

Symptoms:

```text
error: Metrics API not available
the server could not find the requested resource
no matches for resource ... in metrics.k8s.io
```

Checks:

```bash
kubectl api-resources --api-group=metrics.k8s.io
kubectl get apiservice v1beta1.metrics.k8s.io
```

If the API group/APIService is absent, the cluster may **not have Metrics Server** or an equivalent provider deployed. This is a **missing environment prerequisite**, not a bug in your application Deployment.

**Action:** contact/deploy the add-on using the platform-approved procedure compatible with Kubernetes version, CNI, RBAC, and security policy. Do not swap an HPA resource metric for a "guessed" threshold to hide missing data.

### 8.2 Case 2 — APIService exists but `Available=False`

Symptoms:

```text
apiservice/v1beta1.metrics.k8s.io   Available=False
kubectl top ... ServiceUnavailable
```

Checks:

```bash
kubectl describe apiservice v1beta1.metrics.k8s.io
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
```

Read `status.conditions[].reason/message`. Possible causes:

- The APIService's backend Service does not exist or has no Ready endpoints.
- The Metrics Server Pod is NotReady/CrashLooping or Unschedulable.
- The API server cannot reach Metrics Server endpoints due to routing/NetworkPolicy/firewall.
- Mismatched API aggregation TLS, certificate/CA bundle, or auth settings.
- Backend overloaded/timing out or API version incompatibility.

**Do not edit `APIService.spec.caBundle` or set `insecureSkipTLSVerify: true` as a production trick** to force `Available=True` while skipping server verification. Find the root cause and configure certificates/trust properly.

### 8.3 Case 3 — APIService is available, but kubelet metrics are missing

Situations:

- `kubectl top nodes` is missing some nodes.
- Pods on a specific node have no metrics.
- Metrics Server logs report kubelet timeout, connection refused, x509, or auth errors.
- Node is Ready, yet the kubelet metrics endpoint is unreachable from Metrics Server.

Inspect node/Pod status and add-on logs where permitted:

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
```

If you know the **actual Metrics Server namespace/name** and have permission:

```bash
# Example only when the add-on has a Deployment named metrics-server in kube-system.
kubectl get deployment metrics-server -n kube-system
kubectl get pods -n kube-system -l k8s-app=metrics-server -o wide
kubectl logs deployment/metrics-server -n kube-system --tail=100
```

Not every cluster uses these exact names/labels/namespaces. In managed providers, Metrics Server may be hidden or operated outside your RBAC scope.

**Distinguish these errors:**

| Log/error | Primary suspect |
|---|---|
| `x509: certificate signed by unknown authority` | Metrics Server does not trust the kubelet serving certificate/CA. |
| `x509: certificate is valid for ..., not ...` | Kubelet serving certificate SAN does not match the address Metrics Server uses. |
| `context deadline exceeded` / timeout | Routing/firewall/network issue or kubelet slow/unresponsive. |
| `connection refused` | Kubelet port/endpoint not listening or network reset. |
| `401 Unauthorized` | Wrong authentication to kubelet or invalid token. |
| `403 Forbidden` | Kubelet authz/RBAC does not allow reading metrics. |
| Missing metrics for a new Pod | No fresh sample yet, Pod just starting, or node stats not updated yet. |

### 8.4 Case 4 — `kubectl top` gets 403 while HPA still receives metrics

This **can happen**: the `kubectl` user lacks `get/list` permissions on `NodeMetrics`/`PodMetrics`, while the HPA controller holds the required permissions.

Check the current account's permissions:

```bash
kubectl auth can-i list pods.metrics.k8s.io -n metrics-hpa-lab
kubectl auth can-i get nodes.metrics.k8s.io
kubectl auth can-i list nodes.metrics.k8s.io
```

**Do not** request `cluster-admin` just to run `kubectl top`. Following least privilege, namespace-scoped metric read access can be granted if organizational policy permits.

### 8.5 Case 5 — `kubectl top` has data, yet HPA shows `<unknown>`

Check:

1. Does HPA `scaleTargetRef` point to the right Deployment?
2. Is `spec.metrics[].resource.name` set to `cpu` or `memory`?
3. For `target.type: Utilization`, do the containers have valid CPU/memory requests?
4. Does HPA's target selector resolve to the Pods managed by the Deployment?
5. Are Pods newly created/unready, do they have init containers/sidecars, or are metrics missing?
6. Is any API permission or admission rule blocking the HPA controller from reading metrics or scaling the target?
7. Does `kubectl describe hpa` report `FailedGetResourceMetric`, `FailedComputeMetricsReplicas`, or another condition?

`kubectl top pods` showing a few Pods does not prove **all Pods required by HPA** have metrics; and existing `PodMetrics` does not prove CPU requests are valid for calculating utilization.

## 9. HPA conditions and Events: read the cause instead of guessing

Important HPA status fields:

- `status.currentMetrics`: metrics computed by the controller in recent reconcile cycles.
- `status.currentReplicas`: current replicas observed by the controller.
- `status.desiredReplicas`: replica count desired by HPA from the latest calculation.
- `status.conditions`: conditions such as `AbleToScale`, `ScalingActive`, `ScalingLimited`.
- `spec.behavior`, `minReplicas`/`maxReplicas`: bounds and stabilization.
- Events: reasons when metrics cannot be retrieved or computed.

Read commands:

```bash
kubectl describe hpa web-cpu-hpa -n metrics-hpa-lab
kubectl get hpa web-cpu-hpa -n metrics-hpa-lab -o yaml
kubectl get deployment web -n metrics-hpa-lab -o yaml
kubectl get events -n metrics-hpa-lab \
  --sort-by=.metadata.creationTimestamp
```

### 9.1 Understanding HPA conditions accurately

| Condition / symptom | Initial interpretation | Next check |
|---|---|---|
| `ScalingActive=True` | HPA can compute scale from valid metrics in this context. | `currentMetrics` and min/max bounds. |
| `ScalingActive=False` | Cannot compute requested scale (metric unavailable/invalid...). | Reason/message and Resource Metrics API. |
| `AbleToScale=False` | HPA cannot read/update target scale or hit another limit. | `scaleTargetRef`, permissions, and target controller. |
| `ScalingLimited=True` | Scale is constrained by min/max or behavior. | Desired count, HPA bounds, and policies. |
| `<unknown>/60%` | No CPU utilization value displayed by HPA at that moment. | Requests, metrics, and Pod readiness. |
| Desired > current but Pods Pending | HPA raised desired replicas, yet node/volume/quota/scheduling is insufficient. | Deployment/ReplicaSet/Pod events, scheduler, and node autoscaling. |
| High current CPU yet replicas stay flat | Tolerance, stabilization, scaling policies, `maxReplicas`, or missing metrics. | HPA conditions, behavior, and metric timing. |
| Low current CPU yet no scale-down | `minReplicas`, stabilization window, metric fetch error, or unready Pods. | HPA rules/events and workload readiness. |

Do not treat every `ScalingActive=False` as "Metrics Server is not installed." It could simply be one Pod missing `requests.cpu` or a wrong `scaleTargetRef`.

### 9.2 Resource request is the utilization denominator

Example table when **two Pods share the same request config**:

| CPU usage / Pod | CPU request / Pod | HPA CPU utilization | Compared to 60% target |
|---:|---:|---:|---|
| 20m | 200m | 10% | Below target. |
| 100m | 200m | 50% | Below target. |
| 120m | 200m | 60% | At target. |
| 160m | 200m | 80% | Above target. |
| 240m | 200m | 120% | Exceeds request, not necessarily exceeding 500m limit. |

**Utilization can exceed 100%** because CPU usage can exceed request; that does not automatically mean the container will OOM or violate a CPU limit. CPU limits, when set, cap CPU speed through runtime/kernel throttling.

### 9.3 Why increasing Pods with HPA does not fix every failure

If HPA scales from 2 to 5 yet all new Pods stay Pending due to insufficient CPU or nodes, throughput does not increase. If the app is bottlenecked by a database or a rate-limited external API, adding Pods can increase contention instead of improving latency.

A sound strategy requires:

- a scaling signal aligned with the bottleneck;
- accurate CPU/memory requests and readiness probes;
- adequate node capacity, storage, and networking;
- min/max bounds and behavior avoiding oscillation;
- independent SLOs, alerts, and monitoring to verify effectiveness.

Metrics Server is **one input source**, not an automated application optimizer.

## 10. Security, availability, and operational requirements for Metrics Server

### 10.1 Do not "fix TLS" by disabling verification

A common issue when deploying Metrics Server on self-managed clusters is x509 errors verifying kubelet. Some lab guides pass the flag:

```text
--kubelet-insecure-tls
```

This flag skips verifying kubelet's serving certificate. **Do not treat it as a production solution**. It raises the risk of connecting to spoofed/MITM endpoints or trusting the wrong server, and masks certificate operational issues.

Safer approach:

1. Identify which node address type Metrics Server uses to reach kubelet.
2. Provision valid kubelet serving certificates (SAN containing the right address/name, trusted CA).
3. Verify CSR approval, rotation, and CA distribution per your infrastructure.
4. Confirm RBAC/authn/authz and network reachability to kubelet.
5. Re-test APIService and Resource Metrics API once configuration is fixed.
6. Record TLS configuration in GitOps/cluster bootstrap workflows.

Do not disable APIService TLS verification with `insecureSkipTLSVerify` by default. The two TLS hops—**API server ↔ Metrics Server** and **Metrics Server ↔ kubelet**—are separate connections; certificate errors can occur on either or both paths.

### 10.2 Networking and access control

Paths involved:

- Kubernetes API aggregation ↔ Metrics Server serving endpoint;
- Metrics Server ↔ each node's kubelet;
- HPA controller ↔ API server to read metrics and update scale;
- `kubectl top` users ↔ API server with read permissions on resource metrics.

Failures can stem from NetworkPolicies, node firewalls, cloud security groups, service routing, kubelet listeners, or aggregated API registration. **Never open all ports or `0.0.0.0/0`** to test.

Metrics endpoints can expose workload names, namespaces, and resource usage scale. Grant user RBAC strictly according to scope of responsibility.

### 10.3 Sampling frequency and metric freshness

Metrics Server samples periodically to provide **near-current data**, not one sample per application HTTP request. Sampling intervals are configurable (typically on the order of tens of seconds); HPA also runs its own reconcile period.

Consequences:

- CPU spikes lasting a few hundred milliseconds may not be fully captured.
- Metrics for brand-new Pods may not exist yet.
- Two consecutive `kubectl top` runs may report different values.
- Scale-up and Pod Ready take time.
- When metrics are stale or missing, HPA may not scale as expected.

**Do not write an SLO requiring HPA to scale in exactly one second** just because Metrics Server is present. HPA is not a circuit breaker for instantaneous spikes; use capacity buffers, queues/backpressure, request limiting, and proper workload sizing.

### 10.4 Add-on availability

If Metrics Server is disrupted:

- Application Pods **do not stop simply because Metrics Server goes down**.
- CPU/memory HPA cannot compute new utilization; existing replicas generally keep running.
- `kubectl top` returns errors or missing data.
- Once the API recovers, HPA resumes computing in subsequent cycles.

Platform teams should run the add-on according to version/provider guidance, with HA/replicas if appropriate, plus monitoring/alerts for APIService availability, error rates, scrape latency, and kubelet dependencies. Some HA designs require corresponding API aggregation routing/Service configuration; **do not simply bump replicas and assume HA is automatic**.

## 11. Comparing HPA, VPA, and node autoscaling

| Feature | What changes? | Data/conditions | What is Metrics Server in this relationship? |
|---|---|---|---|
| **HPA** | **Replica count** of a Deployment/StatefulSet or supported scale target. | CPU/RAM Resource metrics or custom/external metrics. | Common source for CPU/RAM HPA. |
| **VPA** | Container/Pod **requests/limits** or resource recommendations depending on mode and version. | Usage history, recommender/updater, and VPA policies. | VPA uses its own metrics pipeline depending on installation; do not equate it completely with HPA. |
| **Cluster Autoscaler / node provisioner** | **Node count/configuration**. | Pending Pods, capacity/node pools, cloud provider, and constraints. | Does not directly consume `kubectl top` like CPU HPA; scheduling demand is the primary signal. |

For instance, HPA raises desired replicas from 3 to 5, but two new Pods sit Pending because nodes lack CPU requests. With a properly configured node autoscaler, it may add nodes if a matching node group is available—subject to quotas, topology, taints, cost, and other constraints—**which Metrics Server does not perform itself**.

**HPA and VPA can conflict** if both optimize CPU/memory in incompatible configurations: VPA changes requests, shifting HPA's CPU utilization denominator. Design clear ownership and check version/integration behavior rather than enabling everything blindly.

## 12. End-to-end data path diagnostic matrix

| Symptom | Suspected layer | Priority command / check |
|---|---|---|
| `kubectl top` reports `Metrics API not available` | Resource Metrics API/APIService missing or unserved. | `kubectl api-resources --api-group=metrics.k8s.io`, `get apiservice`. |
| APIService `Available=False` | Aggregation/backend Service/TLS/networking. | `describe apiservice`, add-on Pod/Service/endpoints. |
| Metrics Server Running but logs kubelet x509 errors | Serving cert/CA/SAN or node address preference. | Read logs, node addresses/certs per permissions; never bypass TLS. |
| Some nodes lack metrics | Kubelet or Metrics Server → node path. | Compare node IPs/status, scrape errors, firewall/10250. |
| `kubectl top pods -A` returns Forbidden | User RBAC, not necessarily broken metrics. | `kubectl auth can-i ...` on relevant namespace. |
| New Pod running without PodMetrics | No sample yet / starting up / Pod not yet scraped. | Check timestamps, readiness, recheck after a few cycles. |
| HPA `<unknown>/60%` while `top` shows some Pods | Missing CPU request, missing metric for target Pods, or wrong HPA target/selector. | `describe hpa`, Pod resource requests, PodMetrics. |
| HPA reports `FailedGetResourceMetric` | API missing data / stale metrics / RBAC / new Pods. | HPA events, APIService, corresponding PodMetrics. |
| High HPA CPU usage yet replicas do not increase | Tolerance, `maxReplicas`, behavior, missing metrics, or sync delay. | HPA spec/status/conditions, min/max/behavior. |
| HPA desired rises yet insufficient Ready Pods | Scheduler/node capacity, images, quotas, storage, readiness. | Deployment/ReplicaSet/Pod events, node requests. |
| High memory metrics with low CPU | Cache/heap/working set, leaks, memory pressure. | App profiling, cgroup metrics; do not use CPU HPA to fix memory. |
| Prometheus works while `kubectl top` fails | Prometheus does not automatically serve `metrics.k8s.io`. | Separate APIService / Metrics Server. |
| Custom metric HPA fails while `kubectl top` works | Separate custom/external metrics adapter/API. | `custom.metrics.k8s.io` / `external.metrics.k8s.io` and adapter. |
| Metrics Server restarts repeatedly | Image/version, RBAC, resource requests/limits, kubelet TLS, admission. | Add-on Deployment events/logs, compatibility matrix. |
| Memory metrics differ from app dashboard | Working set vs heap/RSS/cgroup, different sampling. | Compare metric definitions and timestamps/windows. |

### 12.1 Step-by-step read-only runbook

```bash
# 1. Correct cluster and API group?
kubectl config current-context
kubectl api-resources --api-group=metrics.k8s.io

# 2. Is the Aggregated API healthy?
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl describe apiservice v1beta1.metrics.k8s.io

# 3. Is node/Pod data appearing?
kubectl top nodes
kubectl top pods -n metrics-hpa-lab

# 4. Raw PodMetrics and timestamp/window?
kubectl get --raw \
  "/apis/metrics.k8s.io/v1beta1/namespaces/metrics-hpa-lab/pods"

# 5. Does HPA read and apply metrics?
kubectl describe hpa web-cpu-hpa -n metrics-hpa-lab
kubectl get hpa web-cpu-hpa -n metrics-hpa-lab -o yaml

# 6. Does the workload have CPU requests and Ready Pods?
kubectl get deploy web -n metrics-hpa-lab -o yaml
kubectl get pods -n metrics-hpa-lab -o wide
kubectl get events -n metrics-hpa-lab \
  --sort-by=.metadata.creationTimestamp
```

Commands using `metrics-hpa-lab` are lab examples; in real environments replace with an **authorized read-only namespace**. If the APIService is not installed, do not run raw API calls repeatedly to "force metrics"; fix the missing prerequisite first.

### 12.2 Diagnostic flowchart

```mermaid
flowchart TD
    A["kubectl top / HPA missing CPU metrics"] --> B{"Is metrics.k8s.io API served?"}
    B -->|"No"| C["Check Metrics Server add-on / provider"]
    B -->|"Yes"| D{"Is APIService Available?"}
    D -->|"No"| E["Backend Service/Pod, aggregation TLS, network"]
    D -->|"Yes"| F{"Do raw PodMetrics have fresh samples?"}
    F -->|"No"| G["Kubelet scrape, TLS, node address, startup"]
    F -->|"Yes"| H{"Only kubectl failing?"}
    H -->|"Yes, 403"| I["Check user RBAC"]
    H -->|"No, HPA still unknown"| J["Check requests, scaleTargetRef, HPA conditions"]
    J --> K{"HPA desired rises but Pods not Ready?"}
    K -->|"Yes"| L["Scheduler, node capacity, readiness, and app"]
    K -->|"No"| M["Check target, behavior, stabilization"]
```

### 12.3 Distinguishing three types of "no data"

1. **No API:** API discovery does not list `metrics.k8s.io`, APIService is missing or unserved.
2. **API exists, no samples:** Metrics Server/backend is running, but kubelet/Pods lack valid/fresh data.
3. **Metrics exist, HPA cannot compute utilization:** invalid CPU/memory requests, wrong HPA scale target, Pod readiness, missing metrics, or HPA logic.

Each situation requires a different fix. Adding a CPU request to a Deployment manifest fixes case (3), **not** a kubelet x509 error in case (2).

## 13. Operational pitfalls and how to avoid them

### 13.1 "Having Metrics Server means autoscaling runs automatically"

**False.** You must create an HPA, choose a target metric, set min/max, and ensure a Scale subresource and valid requests. Once HPA exists, the add-on only supplies metrics. If HPA scales up without available nodes, Pods stay Pending.

### 13.2 "CPU reaching 100% means the CPU limit is exhausted"

Incorrect for HPA `averageUtilization`. The denominator is **request**. For instance, 200m usage on a 100m request is 200% utilization even if the limit is 500m.

### 13.3 "Metrics Server is a lightweight Prometheus enough for alerts/SLOs"

No. Metrics Server serves **near-current measurements** for autoscaling and `kubectl top`, not a time-series database. Use an appropriate monitoring pipeline for history, alerting, capacity, and incident investigation.

### 13.4 "Every `top` error means Metrics Server is dead"

No. A user may lack RBAC, a namespace may have no Pods measured long enough, the APIService may be `Available=False`, kubelet certs may be mismatched, or a Pod may have just been created. Read the actual error.

### 13.5 "Disabling kubelet TLS verification is a valid production fix"

Disabling TLS verification hides certificate/identity issues and introduces security risks. Properly fix kubelet serving certificates, CA trust, node address configuration, and networking.

### 13.6 "HPA always scales immediately as soon as CPU jumps"

No. HPA needs fresh metric samples, reconcile cycles, tolerance, and behavior evaluation. Pod creation, scheduling, image pulls, and readiness take additional time. Measure **end-to-end time to capacity**, not just HPA `desiredReplicas`.

### 13.7 "Increasing HPA `maxReplicas` automatically creates more nodes"

No. `maxReplicas` only caps desired replicas; node autoscaling/provisioning, quotas, and scheduling constraints are separate mechanisms.

### 13.8 "Two `kubectl top` runs must return the exact same numbers"

No. CPU is a windowed rate; memory usage and update timestamps vary. Dashboards, kubelet, and Prometheus can use different metric definitions. Compare using **matching definitions and timestamps**.

## 14. Controlled production rollout guidelines

### 14.1 Before relying on HPA Resource metrics

- Confirm the Resource Metrics API works across all nodes/pools where the workload runs.
- Confirm Metrics Server is **owned and maintained by the platform team** with a compatible version, valid TLS/RBAC, and observability.
- Choose resource metrics based on **real bottlenecks**; CPU utilization fits when CPU drives throughput.
- Determine CPU/memory requests via load testing and real operational data.
- Size `minReplicas` with enough headroom to absorb spikes while HPA reacts.
- Choose `maxReplicas` based on node capacity, dependencies, quotas, and cost.
- Configure `behavior` to avoid flapping without throttling scale-up too slowly for SLOs.
- Test HPA in staging/canary under bounded load without overloading external dependencies.
- Monitor **metric availability, desired/current/ready replicas, Pending Pods, 5xx, latency, and saturation**.
- Verify fallback/rollback when Metrics Server is unavailable; do not expect HPA to remain stable under every sensor outage.

### 14.2 SLOs and cost

If a workload must respond to traffic surges within seconds, periodic CPU HPA alone is usually insufficient. Use capacity buffers, queues, admission controls, caching, scheduled pre-scaling, or suitable external metrics depending on architecture.

Setting HPA `maxReplicas` too high can inflate costs or overload databases; setting it too low can cause high latency. Metrics Server does not evaluate your budget or dependencies—the application and platform teams must set appropriate guardrails and observability.

### 14.3 GitOps: three distinct desired states

In Helm/Argo CD/Flux setups:

- **Git** holds the HPA and Deployment resource requests/limits.
- **HPA** manages workload `scale` in the cluster from metrics.
- **Deployment controller** maintains actual replicas against current desired state.

Do not let GitOps continually force `Deployment.spec.replicas` back to a static number against HPA. Configure replica field management per your GitOps/controller best practices and align on desired-state ownership.

When Metrics Server or APIService fails, **do not fake metrics in user-facing manifests**. Fix the data path properly and preserve change history.

## 15. Scenario exercises

### Scenario A — HPA Unknown right after creating a Deployment

A Deployment has 2 newly created Running Pods, and the Resource Metrics API is active. `kubectl get hpa` shows `<unknown>/60%` briefly.

**Question:** Should you immediately increase `maxReplicas` or reinstall Metrics Server?

**Hint:** Not yet. Check CPU requests, Pod age/readiness, `kubectl top pods` after a scrape cycle, HPA conditions, and APIService. New Pods may simply lack valid samples yet.

### Scenario B — CPU request 100m, usage 250m, limit 500m

HPA targets `averageUtilization: 70`. A Pod is using 250m CPU.

**Question:** What is current utilization, and why is 500m not the denominator?

**Hint:** `250/100×100% = 250%`; HPA CPU utilization divides by **request**, while limit is a separate runtime guardrail.

### Scenario C — Prometheus exists without a Resource Metrics API

The cluster has CPU/RAM dashboards in Prometheus, yet `kubectl top nodes` reports metrics API unavailable and CPU HPA cannot compute.

**Question:** Why is having data in Prometheus insufficient?

**Hint:** A provider must serve `metrics.k8s.io`; Prometheus server does not implement Resource Metrics API aggregation by default. Check Metrics Server/add-ons.

### Scenario D — APIService Available=False while Metrics Server Pod is Running

Metrics Server Deployment is Running, yet APIService reports backend unavailable. Someone suggests `insecureSkipTLSVerify: true`.

**Question:** Why is this a risky solution, and how should you investigate?

**Hint:** There may be Service endpoints/routing/TLS issues between the aggregator and the extension API server. Check APIService reason/message, endpoints, logs, and certificate chains; never skip TLS verification to mask symptoms.

### Scenario E — One node lacks metrics

Pods on Node A have PodMetrics; Pods on Node B do not, even though Node B's kubelet is Ready.

**Question:** Which components should be inspected?

**Hint:** Metrics Server → Node B kubelet on the chosen address/port, serving cert SAN/CA, authz, firewall, kubelet stats, and metric timestamps. Node Ready does not guarantee the metrics endpoint is reachable.

### Scenario F — HPA desired is 8, but only 3 Pods are Running

CPU HPA recommended scaling up and Deployment desired replicas increased. Five new Pods are Pending with `Insufficient cpu`.

**Question:** Is Metrics Server the component that needs changing to fix this?

**Hint:** No. HPA already updated desired replicas. Address scheduler/node capacity, node autoscaler/quotas/requests, and application readiness.

### Scenario G — HPA scales continuously after adding a sidecar

Before adding a sidecar, Pod CPU metrics reflected mostly the app; after adding a proxy sidecar, utilization frequently exceeds target even at the same RPS.

**Question:** What should be evaluated before raising `maxReplicas`?

**Hint:** Total CPU usage and per-container requests, `ContainerResource` metrics if supported, sidecar CPU efficiency, the true bottleneck, and the appropriate autoscaling metric.

### Scenario H — HPA scales down while the workload remains slow

CPU usage is low and HPA reduces replicas, yet p95 latency stays high due to DB connection pool waiting.

**Question:** Why did CPU metrics fail to reflect the issue?

**Hint:** The bottleneck is not CPU. Check DB pools/queue depth, request latency, custom/external metrics adapters, and workload profiling; Metrics Server does not provide app-level metrics.

### Scenario I — User gets 403 while the controller still scales

A developer running `kubectl top pods -n team-a` receives `Forbidden`, while team-a's HPA displays CPU and updates replicas.

**Question:** Is this a contradiction?

**Hint:** No. User RBAC differs from HPA/controller permissions; grant least-privilege namespace read access to `pods.metrics.k8s.io` if needed and approved.

### Scenario J — Metrics Server goes down during high traffic

HPA stops updating desired replicas due to missing metrics, while existing Pods continue serving traffic.

**Question:** What resilience strategies are needed beyond restarting the add-on?

**Hint:** `minReplicas`/headroom, APIService alerts, controlled manual break-glass scaling, independent dashboards, node capacity, and rollbacks; never use Metrics Server as a single circuit breaker.

## 16. Self-check questions

1. Is Metrics Server a built-in core component of every Kubernetes cluster?
2. Which parts are handled by kubelet, Metrics Server, API aggregation, and the HPA controller?
3. What are the common API group and version of the Resource Metrics API?
4. What two common resource types are exposed under `metrics.k8s.io`?
5. Where do `kubectl top nodes` and `kubectl top pods` pull their data from?
6. How many cores is `250m` CPU?
7. In HPA CPU `averageUtilization`, is request or limit the denominator?
8. When CPU usage=150m and CPU request=200m, what is utilization?
9. Can CPU utilization exceed 100%? Why?
10. Why can a Pod with a CPU limit but no CPU request prevent HPA utilization calculation?
11. Does Metrics Server change `Deployment.spec.replicas` itself?
12. Which component updates the Deployment's scale target?
13. Which component places new Pods onto nodes?
14. Is node autoscaling the same as HPA?
15. Why is `kubectl top` not a historical/SLO dashboard?
16. Are the Custom Metrics API and External Metrics API served by Metrics Server by default?
17. Does installing Prometheus guarantee `metrics.k8s.io` works?
18. What does `APIService.status.conditions[].Available=False` indicate?
19. When PodMetrics are missing for a new Pod, what should you check?
20. What are the two distinct TLS connections in the metrics pipeline?
21. Why should `--kubelet-insecure-tls` not be used as a production fix?
22. When `kubectl top` returns 403, can HPA still operate?
23. Does HPA `ScalingActive=False` always mean Metrics Server is not installed?
24. Why can an overly low CPU request cause abnormal scaling?
25. Does HPA increasing desired replicas guarantee Ready Pods increase immediately?
26. With 3 replicas, 75% CPU utilization, and a 60% target, what does the basic formula recommend for desired replicas?
27. How does a sidecar proxy affect Pod-level HPA Resource metrics?
28. Why is memory working set not equal to application heap?
29. When `kubectl top` has data yet HPA still shows unknown, what should you inspect?
30. Should you delete the APIService or Metrics Server when cleaning up an HPA lab?
31. Why does a Metrics Server failure not stop all application Pods?
32. What is the difference between Resource metrics, custom metrics, and external metrics?
33. When is CPU not the best autoscaling metric?
34. Why can insufficient node capacity not be fixed simply by raising `maxReplicas`?
35. Which signals should be monitored when running HPA in production?

**Short answers:** (1) No, it is an installed add-on/provider. (2) Kubelet measures, Metrics Server collects/serves, API aggregation exposes the API, and HPA computes and updates scale. (3) `metrics.k8s.io/v1beta1` is common. (4) `NodeMetrics`, `PodMetrics`. (5) Resource Metrics API. (6) 0.25 cores. (7) CPU request. (8) 75%. (9) Yes, because usage can exceed request. (10) Missing denominator. (11) No. (12) HPA controller. (13) Scheduler. (14) No; HPA changes Pod replicas while node autoscalers add/remove nodes. (15) It provides near-current snapshots without long-term history. (16) Not by default. (17) No. (18) Aggregated API backend/TLS/routing issue. (19) Startup time, kubelet metrics, API availability, Pod readiness. (20) Aggregator → Metrics Server and Metrics Server → kubelet. (21) Skips certificate/identity verification. (22) Yes, different RBAC. (23) No, could be requests, scale target, or metric errors. (24) Utilization relative to request is inflated. (25) No, scheduler/image/readiness remain. (26) `ceil(3×75/60)=4`. (27) Adds to Pod CPU usage and requests, altering utilization. (28) It is a memory metric with accounting/caches beyond heap. (29) Requests, HPA conditions/targets, samples/Pod readiness. (30) No. (31) Running app Pods are independent of autoscaling metrics. (32) Container/node CPU/RAM; Kubernetes object-scoped metrics; external system metrics. (33) When bottlenecks are queues, DB, I/O, or non-CPU latency. (34) Node capacity is a separate layer. (35) API availability, HPA desired/current/ready, Pending, latency/errors, resource usage, cost, and SLOs.

## Official References

- [Kubernetes: Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/) — CPU/RAM metrics path from kubelet to Resource Metrics API.
- [Kubernetes: Metrics for Kubernetes System Components](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/) — metrics context and cluster component observability.
- [Kubernetes: Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — formulas, resource metrics, missing metrics, behavior, and HPA controller.
- [Kubernetes: Horizontal Pod Autoscaler Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) — HPA practice and CPU request requirements.
- [Kubernetes: Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests/limits, cgroup accounting, and metric semantics.
- [Kubernetes: API Aggregation Layer](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/) — APIService and API extension path.
- [Kubernetes Metrics Server](https://github.com/kubernetes-sigs/metrics-server) — add-on, architecture, version requirements, kubelet TLS, and deployment.
- [Kubernetes: Custom Metrics API](https://github.com/kubernetes/metrics) — metrics API model, custom/external metrics, and extensions.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — authorization when reading API resources/metrics.
- [Kubernetes: Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — node placement, CPU/memory requests, and Pod Pending causes.

## Conclusion

**The Resource Metrics API (`metrics.k8s.io`) is the interface providing observed CPU/RAM; Metrics Server is the standard add-on collecting metrics from kubelets and serving this API through Kubernetes API aggregation.** Metrics Server **does not autoscale by itself**: the HPA controller computes desired replicas from resource/custom/external metrics and updates the scale target, while Deployment/ReplicaSet/scheduler create and place Pods. For CPU utilization, **the denominator is the CPU request, not the CPU limit**; `kubectl top` provides near-current measurements rather than replacing Prometheus/historical monitoring. When HPA displays `<unknown>` or `kubectl top` errors, inspect in order: **API group/APIService → Metrics Server backend → kubelet/TLS/network → RBAC/PodMetrics → requests and HPA conditions → scheduler/node capacity**—without reinstalling indiscriminately or bypassing TLS verification. Only by understanding the data path and the add-on's limits can autoscaling remain reliable, safe, and aligned with desired state.
