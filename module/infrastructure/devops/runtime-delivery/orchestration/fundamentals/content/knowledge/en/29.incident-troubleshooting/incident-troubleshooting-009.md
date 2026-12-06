# Ineffective Autoscaling Due to Missing Metrics or Insufficient Node Capacity

Autoscaling in Kubernetes usually coordinates multiple controllers. The Horizontal Pod Autoscaler (HPA) adjusts replica counts based on metrics; the scheduler selects nodes for Pods; and Cluster Autoscaler or a node provisioning controller adds nodes when Pods cannot be scheduled due to capacity shortages. If metrics are missing or unreliable, HPA cannot compute the right replica count. If HPA scales up replicas yet node pools cannot expand—or Pods cannot fit existing nodes—Pods sit `Pending` and serving capacity fails to grow.

These two scenarios are often lumped together as "autoscaling is broken." Separate clearly between **HPA lacking data to decide**, **HPA capped by configuration**, and **Pods created while the cluster has nowhere to run them**. Increasing `maxReplicas` will not repair a broken Metrics API; installing Metrics Server does not add CPU/memory to nodes; adding nodes also will not help if Pods are constrained to zones, taints, or device types the node pool does not provide.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to trace the chain `metric → HPA → replica → scheduler → node autoscaler`, inspect states and events at each layer, determine whether metrics or capacity are missing, and restore autoscaling while preserving resource limits and workload stability.

## 1. Autoscaling Spans Multiple Layers

A workload may use HPA to scale Pods and Cluster Autoscaler to scale nodes. Those two controllers solve distinct problems:

- **HPA:** updates desired replicas on a workload such as a Deployment or StatefulSet via the scale subresource.
- **Scheduler:** places unscheduled Pods onto nodes satisfying requests, taints, affinity, topology, and other constraints.
- **Cluster Autoscaler (CA):** detects Pods that cannot schedule due to insufficient matching resources and requests additional nodes in an eligible node group.
- **Node provisioning controller:** some platforms use solutions like Karpenter or cloud-native mechanisms to provision nodes on demand; exact behavior depends on configuration and provider.

~~~mermaid
flowchart TD
    A["Traffic / workload demand increases"] --> B["Metrics pipeline"]
    B --> C["HPA reads metrics"]
    C --> D["Computes desired replicas"]
    D --> E["Deployment / StatefulSet creates Pods"]
    E --> F["Scheduler searches for nodes"]
    F --> G{"Pod schedulable?"}
    G -->|"Yes"| H["Pod starts and becomes Ready"]
    G -->|"No"| I["Pod Pending / Unschedulable"]
    I --> J["Cluster Autoscaler / node provisioner"]
    J --> K{"Matching node pool and quota available?"}
    K -->|"Yes"| L["Provisions new node"]
    L --> F
    K -->|"No"| M["Pod remains Pending"]
~~~

HPA does not directly grant more CPU/memory to a Pod, nor does it create nodes. Cluster Autoscaler does not alter a Deployment's replica count simply because CPU usage is high; it generally reacts when the scheduler cannot place Pods. Therefore, diagnostics must examine each layer.

## 2. Classify Symptoms Before Changing Configuration

| Symptom | Potentially failing layer | Evidence to inspect |
|---|---|---|
| HPA displays CPU/Memory as `unknown` | Resource Metrics API or Metrics Server | HPA conditions/events, `kubectl top`, `APIService` |
| HPA reports `FailedGetResourceMetric` | Metric unreadable or required request missing | HPA describe, Metrics API, container requests |
| HPA does not increase replicas despite high metrics | Target/`maxReplicas`/behavior or miscalculated metric | HPA spec/status, current/desired replicas, events |
| HPA scales up replicas, yet Pods stay `Pending` | Scheduler cannot find eligible nodes | Pod events, Node Allocatable, requests, and constraints |
| Pods `Pending`, yet CA does not add nodes | Incompatible node group, max size/quota, or CA error | CA logs/status, node pool limits, `FailedScheduling` |
| New node appears, yet Pods remain `Pending` | New node fails Pod constraints or is NotReady | Node labels/taints/conditions, scheduler events, CNI/CSI |
| Slow scale-up followed by rapid scale-down | Metrics lag, startup/readiness, or scaling behavior | Metric timestamps, HPA behavior, Pod startup, and stabilization |

Do not conclude "HPA is broken" simply because running Pod counts did not increase. HPA may have raised desired replicas while the scheduler cannot place them; conversely, HPA may be unable to compute desired replicas due to missing metrics.

## 3. Where Does HPA Read Metrics From?

The HPA controller runs in the control plane and queries metric APIs based on the configured target types. Common sources:

| Metric type | API typically used | Examples |
|---|---|---|
| Resource metrics | `metrics.k8s.io` | Pod/container CPU and memory usage |
| Custom metrics | `custom.metrics.k8s.io` | Request rate or queue depth attached to Kubernetes Pods/objects |
| External metrics | `external.metrics.k8s.io` | Queue depth or metrics from systems outside the cluster |

Metrics Server typically serves the Resource Metrics API for short-term CPU/memory usage and powers `kubectl top`. It does not supply arbitrary application metrics. Custom/external metrics usually require an adapter, such as Prometheus Adapter or a platform-provided integration.

### 3.1. Resource Metrics and Metrics Server

For HPA using CPU or memory resource metrics, the cluster needs a working Metrics API. Check:

~~~bash
kubectl top nodes
kubectl top pods -n production

kubectl get apiservice v1beta1.metrics.k8s.io
kubectl get deployment metrics-server -n kube-system
kubectl get pods -n kube-system -l k8s-app=metrics-server
kubectl logs deployment/metrics-server -n kube-system
~~~

If `kubectl top` reports the Metrics API is unavailable or returns no metrics, HPA relying on resource metrics will also fail to compute utilization. Verify `APIService` reports `Available=True`, Metrics Server Pods are Ready, Service/endpoints exist, RBAC is intact, and Metrics Server can reach kubelets.

Metrics Server labels and namespaces may differ when installed via Helm or a managed distribution. Use `kubectl get apiservice` and `kubectl get pods -A` to locate the active deployment in your cluster.

### 3.2. Metrics Server Is Not a Historical Time-Series Store

Metrics Server provides near-current resource metrics; it does not replace Prometheus or a time-series database. A single `kubectl top` run does not show CPU spikes from ten minutes earlier, queue depth, or historical request latency.

For trend analysis, store metrics over time and compare them with HPA decisions. For custom/external metrics, verify the adapter returns fresh values with the right units, labels, and namespace scope.

### 3.3. Custom Metrics and External Metrics

HPA queries custom metrics via the Custom Metrics API and external metrics via the External Metrics API. An adapter maps source metrics into the names and labels HPA requests.

Check API discovery:

~~~bash
kubectl get apiservice
kubectl get --raw /apis/custom.metrics.k8s.io/v1beta1
kubectl get --raw /apis/external.metrics.k8s.io/v1beta1
~~~

If the API group is unregistered or its `APIService` is not `Available`, HPA cannot query those metrics. If the API is registered yet returns empty results, inspect adapter logs, queries/config, label mappings, namespaces, and the upstream metric source.

For example, queue depth in a message broker can be exposed as an external metric. HPA scales on that metric only if the adapter serves the exact metric name, selector, and value in the expected API format. Simply installing Prometheus is not enough; an adapter or integration queryable by HPA is required.

## 4. Reading HPA Status and Events

Start with:

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
kubectl get hpa catalog-api -n production -o yaml
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Key details:

- **TARGETS:** current metric value compared to target. `unknown` usually indicates HPA cannot read or compute the metric.
- **MINPODS / MAXPODS:** lower and upper replica bounds.
- **REPLICAS:** current replicas observed by HPA.
- **DESIRED REPLICAS:** replicas HPA is requesting.
- **CURRENT METRICS:** metrics and values HPA used in its latest calculation.
- **CONDITIONS:** conditions indicating whether HPA can scale, has valid metrics, or is capped.

Three conditions to inspect:

| Condition | General meaning | What to check |
|---|---|---|
| `AbleToScale` | Whether HPA can update the scale target and control scaling | Scale subresource, permissions, controller, and last scale time |
| `ScalingActive` | Whether HPA has valid metrics and can compute replica counts | Metrics API, adapter, requests, and metric selectors |
| `ScalingLimited` | Desired replicas are constrained by min/max or scaling policy | `minReplicas`, `maxReplicas`, and `behavior` |

Specific reasons/messages in conditions and events often point to errors like `FailedGetResourceMetric`, `FailedGetPodsMetric`, `FailedGetExternalMetric`, `FailedComputeMetricsReplicas`, or replica caps. Exact reason names can vary by metric type and version; read the actual message rather than matching only one fixed string.

### 4.1. Distinguishing Missing Metrics from Low Metrics

- **`unknown`:** HPA lacks a valid value to display or calculate.
- **`20% / 60%`:** HPA read usage and it is below target; no scale-up needed on that metric.
- **`120% / 60%`:** metric exceeds target; HPA can propose scaling up unless capped or blocked elsewhere.
- **`120% / 60%` while replicas already equal `maxReplicas`:** check `ScalingLimited` and `maxReplicas`.

Do not raise `maxReplicas` while metrics read `unknown`. Restore the metric source first and confirm HPA reads valid values.

## 5. CPU Utilization Requires CPU Requests

When HPA uses `averageUtilization` for CPU, utilization is calculated relative to the CPU requests of the relevant containers. If a container has no CPU request, HPA cannot reliably compute utilization for that metric and may report the metric unavailable.

Example Deployment declaring requests:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:2.4.1
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

If CPU request is 250m and average usage is 200m, CPU utilization is roughly 80%. With a 60% target, HPA can propose adding replicas. CPU request is not CPU limit; containers can use more CPU than their request if nodes have spare capacity and limits allow.

### 5.1. Overly High or Low Requests Both Cause Issues

If requests are set much higher than usage, utilization stays low and HPA fails to scale even as request rate or latency rises. If requests are set too low, utilization spikes quickly and HPA scales prematurely, while the scheduler underestimates real demand and risks overpacking nodes.

Choose requests from representative load testing. Cross-check CPU/memory usage, latency, throughput, throttling, and node contention.

### 5.2. Sidecars Can Skew Pod-Level View

Pods may include both an application container and sidecars like proxies or log agents. Pod-level CPU metrics aggregate across containers; sidecar CPU usage can skew Pod utilization. To scale based on one specific container, Kubernetes supports `ContainerResource` metrics in `autoscaling/v2` on compatible versions.

Example per-container configuration:

~~~yaml
metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: api
      target:
        type: Utilization
        averageUtilization: 65
~~~

Verify cluster/client versions and metric support before using it. If the container is renamed, the HPA target must be updated too; otherwise HPA fails to fetch metrics for the named container.

## 6. How HPA Computes Replicas and Control Bounds

For a single simple metric, HPA estimates the new replica count from the ratio of current metric to target metric, rounded up. Conceptually:

\[
desiredReplicas = \left\lceil currentReplicas \times \frac{currentMetric}{targetMetric} \right\rceil
\]

This is a simplified model; HPA also factors in tolerance, missing metrics, multiple metrics, readiness, stabilization, and scaling policies. When multiple metrics are configured, HPA evaluates each metric and selects the largest valid replica recommendation.

Example with two replicas averaging 120% CPU utilization against a 60% target:

\[
\left\lceil 2 \times \frac{120}{60} \right\rceil = 4
\]

HPA can request four replicas. That alone does not guarantee four Pods will be `Running` or `Ready`; the scheduler and node capacity must still support them.

### 6.1. minReplicas and maxReplicas

HPA clamps replicas within configured bounds. If metrics demand more than `maxReplicas`, HPA stops at the cap and may report `ScalingLimited=True`.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

Never raise `maxReplicas` just to silence an alert. Before increasing it, verify databases, downstream services, namespace quotas, node capacity, and cost bounds. If a dependency handles only 10 concurrent connections, scaling the API to 20 replicas can worsen the outage.

### 6.2. Scaling Behavior and Stabilization

HPA provides `behavior` to tune scale-up/scale-down rates, including stabilization windows and scaling policies. Scale-down is usually damped to avoid thrashing; scale-up can cap how many replicas are added per interval.

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    policies:
      - type: Percent
        value: 100
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Percent
        value: 50
        periodSeconds: 60
~~~

These numbers are illustrative. Tune them around startup times, traffic patterns, and SLOs. If scale-up is too slow, workloads fall behind spikes; if scale-down is too aggressive, Pods are terminated while demand remains elevated. Tolerance and reconcile intervals also affect HPA reaction speed.

### 6.3. Multiple Metrics and Missing Metrics

When HPA uses multiple metrics, one broken metric can constrain replica calculations. The controller handles missing metrics conservatively to prevent scaling down on incomplete data; a remaining valid metric can still trigger scale-up if its recommendation increases replicas. Read conditions and events instead of assuming every metric is active.

Do not mix metrics with incompatible units or meanings without clear targets. Total request rate, per-Pod request rate, and queue depth are three distinct quantities.

## 7. Custom Metrics Must Carry Operational Meaning

CPU does not always reflect load. A worker may wait on a queue with low CPU; an API may bottleneck on a connection pool or database. Custom/external metrics can reflect request rate, queue depth, concurrency, or latency depending on the application.

A Pods-type custom-metric HPA may look like:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: queue-worker
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: queue-worker
  minReplicas: 1
  maxReplicas: 15
  metrics:
    - type: Pods
      pods:
        metric:
          name: messages_in_flight
        target:
          type: AverageValue
          averageValue: "20"
~~~

This assumes the adapter exposes `messages_in_flight` per Pod. Metric names and calculations depend on the adapter. If the actual metric represents cluster-external total queue depth, use `External` or `Object` instead of treating it as a per-Pod metric.

### 7.1. Checking Metric Mapping and Freshness

For custom metrics, verify:

- The metric source has fresh data and current timestamps.
- The adapter scrapes/queries the intended Prometheus or source system.
- Metric name and resource mapping match the HPA selector.
- Namespace and labels in the query do not misfilter.
- Units and aggregations match the target.
- The adapter has permissions to read required resources.
- `APIService` and TLS/RBAC are healthy.

Stale metrics can drive wrong HPA decisions even when the API returns values. Configure alerts for scrape failures, query errors, and metric freshness.

### 7.2. Queue Metrics Should Reflect Worker Throughput

When queue depth grows, HPA can scale workers. However, metrics must relate to processing capacity: queued messages, arrival rate, per-worker processing rate, and processing deadlines. Scaling on queue depth without accounting for concurrency, broker limits, or downstream databases can spawn extra workers without increasing throughput.

KEDA can support event-driven autoscaling and expose metrics to HPA in configured clusters. It does not remove the need for node capacity, quotas, or downstream validation.

## 8. HPA Raised Replicas, Yet Pods Stay Pending

This signals HPA may be working properly while the cluster cannot run additional Pods. Check:

~~~bash
kubectl get deployment catalog-api -n production
kubectl get pods -n production -o wide
kubectl get pods -n production --field-selector=status.phase=Pending
kubectl describe pod <pending-pod> -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

`FailedScheduling` messages usually state the reason:

- `Insufficient cpu` or `Insufficient memory`.
- `Too many pods` on nodes.
- Nodes lack labels matching `nodeSelector`/affinity.
- Pods do not tolerate node taints.
- Pod anti-affinity or topology spread finds no valid placement.
- Unbound PVCs or zone-bound volumes.
- GPUs/extended resources absent from node pools.
- Pod ephemeral-storage requests exceed remaining capacity.

The scheduler evaluates requests against Node Allocatable, not merely current CPU/memory usage. A node with low CPU usage whose summed requests approach allocatable will still reject new Pods.

### 8.1. Requests Determine Pod Placement

Summed requests of scheduled Pods are the scheduler's primary basis for judging capacity. Overly large requests trigger `Insufficient` errors even at low usage. Overly small requests let the scheduler pack too many workloads onto nodes, causing contention under load.

Check Node Allocatable and allocated resources:

~~~bash
kubectl describe node <node-name>
kubectl top nodes
kubectl get pods -A -o wide
~~~

In `kubectl describe node`, `Capacity` and `Allocatable` describe resources advertised by the node; `Allocated resources` reflect declared Pod requests/limits. `kubectl top nodes` displays near-current usage. Never substitute one metric for the other.

### 8.2. Placement Constraints Can Strand Usable Capacity

A cluster may have idle aggregate CPU yet no node satisfying a Pod's constraints. For instance, a Pod requires `zone=zone-a` and a GPU while the GPU pool exists only in `zone-b`, or Pod anti-affinity forces each replica onto a separate node when only one node remains.

Inspect `nodeSelector`, `nodeAffinity`, `podAffinity`, `podAntiAffinity`, `topologySpreadConstraints`, `tolerations`, PVC/PV topology, and extended resources in the Pod spec. Adding nodes only to the matching pool/zone resolves constraint mismatches.

## 9. Cluster Autoscaler Does Not Add Nodes

Cluster Autoscaler watches unschedulable Pods and simulates whether adding a node from a node group enables those Pods to run. If no node group satisfies all constraints, CA cannot scale up usefully.

Common causes:

- Node group has reached `maxSize` or provider limits.
- Insufficient cloud quota, subnet IPs, or instance capacity.
- No node group offers the instance type or resources the Pod needs.
- Pod affinity, `nodeSelector`, or taints match no node group.
- GPUs/extended resources are not configured in node templates.
- Zone-bound PVCs have no node group in the matching zone.
- Cluster Autoscaler is down, lacks cloud permissions, or fails node-group discovery.
- Pods do not qualify as unschedulable under autoscaler criteria.
- New nodes launch, yet bootstrap, CNI, or kubelet never becomes Ready.

### 9.1. Checking Node Pool Limits

Check node and Pod states:

~~~bash
kubectl get nodes -o wide
kubectl get pods -A --field-selector=status.phase=Pending
kubectl describe pod <pending-pod> -n production
kubectl get events -A --sort-by=.lastTimestamp
~~~

Then inspect node group configuration in the cloud/provider or provisioning controller CRDs. Verify min/max size, desired size, quotas, instance families, zones, subnet IPs, and VM creation permissions.

Resource names and log locations depend on CA/Karpenter/managed service implementations. Do not assume every cluster has a Deployment named `cluster-autoscaler`.

### 9.2. Reading Node Autoscaler Logs and Status

For self-managed Cluster Autoscaler, locate its Pod and check logs in its installation namespace:

~~~bash
kubectl get pods -A | findstr autoscaler
kubectl logs -n kube-system deployment/cluster-autoscaler --since=30m
~~~

`findstr` is for PowerShell/Windows; on Linux/macOS use `grep`. If CA runs as a managed control-plane component, inspect logs/metrics through the cloud management console.

Look for messages about node group max size, cloud provider errors, `no expansion options`, `pod didn't trigger scale-up`, or permission errors. Exact wording varies by version.

### 9.3. CA Reacts to Unschedulable Pods, Not Every High-Load Signal

High node CPU with zero Pending Pods will not automatically make CA add nodes. HPA may need to create additional Pods first; the scheduler must mark new Pods unschedulable before CA has a trigger to expand.

If workloads run on existing nodes yet latency is high due to a database or network bottleneck, adding nodes will not fix it. Inspect application metrics and dependencies.

## 10. New Nodes Exist, Yet Pods Still Do Not Run

A newly provisioned node is not automatically ready for workloads. Check:

~~~bash
kubectl get nodes
kubectl describe node <new-node>
kubectl get pods -n kube-system -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

Inspect `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure`, taints, labels, allocatable, and system Pods. A node can remain NotReady due to kubelet, container runtime, CNI, bootstrap, or certificate issues.

A new node pool may also lack essential DaemonSets, GPU device plugins, CSI node plugins, or workload-required labels/taints. If Pods stay `Pending`, re-read `FailedScheduling` after the node joins; the new rejection reason may differ from before.

### 10.1. Max Pods and CNI IP Addresses

Nodes cap Pod counts depending on kubelet, CNI, and provider settings. A node with spare CPU/memory still rejects Pods if it hits its Pod limit or its subnet runs out of IPs.

Check `pods` under Allocatable, CNI/IPAM metrics, subnet IP capacity, and events. Adding nodes helps if the pool can still allocate addresses; if the subnet is exhausted, expand networking or reclaim IPs.

### 10.2. DaemonSets and System Workloads Consume Capacity

When new nodes join, DaemonSets such as CNI, log agents, monitoring agents, and security agents are scheduled onto them. They carry requests and reserve part of allocatable capacity before application Pods land.

Capacity planning must include system Pods, DaemonSets, kube/system reserved, and Pod overhead. Never treat raw VM vCPU counts as available application CPU.

## 11. HPA, VPA, and Node Autoscaling Do Not Replace Each Other

| Mechanism | What does it change? | Typical signals | Limitations |
|---|---|---|---|
| HPA | Pod replica count | CPU/memory, custom, or external metrics | Requires metrics and capacity to run new Pods |
| VPA | CPU/memory requests (and optionally limits per policy) | Historical usage and recommendations | May restart/recreate Pods depending on mode; does not add replicas |
| Cluster Autoscaler | Node count in node groups | Unschedulable Pods and node utilization for scale-down | Constrained by node groups, quotas, zones, instances, and constraints |
| KEDA | Event-driven replica scaling, usually via HPA | Queue/event/custom metrics | Still requires scalers/adapters and node capacity |

Do not let HPA and VPA adjust CPU requests simultaneously without coordination when HPA scales on CPU utilization. Because request is the denominator, altering requests changes utilization percentage even when CPU usage is flat. You can run VPA in recommendation mode or choose a different HPA metric depending on goals.

Node autoscalers do not alter Pod requests/limits. VPA does not add nodes. HPA does not guarantee Pods have anywhere to run.

## 12. Autoscaling Latency

Autoscaling is an asynchronous pipeline. Time from load surge to added serving capacity includes:

1. Application emits metrics.
2. Exporter/adapter scrapes and publishes metrics.
3. HPA controller reads metrics during its reconcile loop.
4. HPA updates desired replicas.
5. Workload controller creates Pods.
6. Scheduler places Pods or marks them unschedulable.
7. Cluster Autoscaler requests node provisioning.
8. Cloud/provider creates VMs and bootstraps nodes.
9. CNI/CSI/DaemonSets become ready.
10. Images pull, containers start, and readiness probes pass.

If you need sub-minute reaction while node provisioning takes minutes, maintain baseline capacity or keep node pools with headroom. Latency-sensitive workloads cannot rely purely on scale-from-zero.

### 12.1. Startup Time Shapes Scaling Effectiveness

Large images, slow init containers, migrations, cache warm-ups, and readiness dependencies delay when new Pods begin serving. HPA may bump desired replicas quickly, yet throughput rises only after Pods become Ready.

Measure time from Pod creation to Ready, image pull duration, and warm-up time. Optimize images, startup, probes, and dependencies; preserve burst headroom if SLOs demand it.

### 12.2. Scale-Down Also Needs Protection

When load drops, HPA scales down replicas per stabilization windows and policies. Pod termination needs graceful shutdown so applications drain in-flight requests/messages. PDBs primarily protect voluntary evictions via the Eviction API; do not assume PDBs stop a Deployment/ReplicaSet from deleting Pods when HPA lowers desired replicas. Overly aggressive scale-down can drop capacity prematurely or interrupt batch work.

## 13. Sequential Diagnostic Runbook

### Step 1: Identify Which Autoscaling Layer Stopped

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
kubectl get deployment catalog-api -n production
kubectl get pods -n production -o wide
~~~

Compare HPA current/desired replicas with the Deployment. If HPA desired did not increase, focus on metrics/targets/behavior. If Deployment desired increased yet Pods stay `Pending`, focus on scheduler and node capacity.

### Step 2: Check Metrics APIs

~~~bash
kubectl top nodes
kubectl top pods -n production
kubectl get apiservice
kubectl get apiservice v1beta1.metrics.k8s.io
~~~

For custom/external metrics, inspect `APIService` and adapter logs. Confirm metrics have fresh timestamps and queries match namespace/Pod selectors.

### Step 3: Check Requests and HPA Targets

~~~bash
kubectl get deployment catalog-api -n production -o yaml
kubectl get hpa catalog-api -n production -o yaml
~~~

Confirm measured containers define requests when using `Utilization`. Check target type, target value, min/max replicas, and container metric names.

### Step 4: Inspect HPA Conditions and Events

Read `AbleToScale`, `ScalingActive`, `ScalingLimited`, `currentMetrics`, and reason/message fields. Determine whether HPA cannot read metrics, cannot update the scale target, or hit configured bounds.

### Step 5: If Desired Replicas Increased, Inspect Pending Pods

~~~bash
kubectl get pods -n production --field-selector=status.phase=Pending
kubectl describe pod <pending-pod> -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Read `FailedScheduling`, requests, taints, affinity, topology, PVCs, GPUs, max Pods, and quotas.

### Step 6: Check Node Capacity and Autoscaler

~~~bash
kubectl get nodes
kubectl describe node <node-name>
kubectl top nodes
~~~

Compare `Allocatable` against `Allocated resources` and usage. Check node pool min/max, cloud quotas, IP capacity, zones, and autoscaler logs/status.

### Step 7: Fix the Proper Layer Safely

- Broken Metrics API: restore Metrics Server or adapter; check `APIService`/RBAC/kubelet reachability.
- Missing/mis-sized requests: update workload template and roll out safely.
- HPA max too low: evaluate dependencies/capacity, then adjust `maxReplicas`.
- Scaling policy too slow: tune `behavior` around SLOs and startup time.
- Node group out of capacity: raise quotas/expand pool or add an appropriate node type.
- Wrong placement constraints: fix selectors/affinity/tolerations/topology to match actual needs.
- Exhausted cloud quota/IPs: resolve quota/subnets; raising `maxSize` alone is insufficient.
- New nodes NotReady: fix bootstrap, CNI/CSI, and system DaemonSets.

### Step 8: Verify the Full Chain

After fixing, verify fresh metrics appear, HPA computes desired replicas, Deployment creates Pods, scheduler places Pods, node autoscaler adds nodes if needed, Pods become Ready, and throughput/error rates recover. Observe scale-down after traffic drops to confirm stability without thrashing.

## 14. Real-World Scenario: HPA Reports Unknown

An API has an HPA targeting 60% CPU, yet `TARGETS` displays `unknown/60%`. The Deployment has two replicas and traffic is rising.

Workflow:

1. Run `kubectl describe hpa` to inspect `ScalingActive` and events.
2. Run `kubectl top pods` to check whether Metrics API returns resource metrics.
3. Inspect `APIService v1beta1.metrics.k8s.io`.
4. Check Metrics Server Pods, logs, RBAC, and kubelet connectivity.
5. Confirm measured containers declare CPU requests.
6. Once Metrics API recovers, wait for a metric/reconcile cycle and verify the HPA target.
7. Monitor desired replicas and Pod readiness.

If `kubectl top` works yet HPA still cannot compute CPU utilization, check per-container CPU requests, target metric type, Pod selectors, and HPA events. Do not reinstall Metrics Server reflexively when the metric source already works.

## 15. Real-World Scenario: HPA Scales Pods Up, Yet All Stay Pending

A Deployment scales from 3 to 10 replicas as CPU crosses target. Seven new Pods remain `Pending`; events report `Insufficient cpu`. The node pool has reached its max size.

This shows HPA completed its replica scaling step. Node capacity is the bottleneck.

Steps:

1. Inspect Pod CPU/memory requests and Node Allocatable.
2. Confirm Pending Pods can actually run on the existing node pool.
3. Check Cluster Autoscaler logs and node group max size.
4. Check cloud quotas, instance availability, and subnet IPs.
5. Expand the node group or add a matching pool after evaluating cost and dependencies.
6. Wait for nodes to become Ready, check CNI/DaemonSets, and verify Pods schedule.
7. Measure throughput and latency once replicas are Ready.

If Pods require GPUs or specific zones, the expanded node pool must provide that exact resource/zone. Adding standard CPU nodes will not help GPU Pods schedule.

## 16. Capacity Planning for Autoscaling

Plan capacity for both baseline minimum replicas and maximum scale-out:

- Total requests at `minReplicas`.
- Total requests at `maxReplicas`.
- Rollout `maxSurge` and terminating Pods still holding resources.
- DaemonSets/system workloads and Pod overhead.
- Headroom for node failure or zone failure.
- Node pool min/max and cloud quota expansion headroom.
- Per-node fit: whether the largest Pod can fit on an eligible node.
- GPU, storage, IP, and volume attachment constraints.
- Node provisioning speed vs. load ramp rate.
- Added load generated against databases, caches, brokers, and downstream services.

For example, an API with `maxReplicas: 20` where each Pod requests 500m CPU and 1Gi memory requires roughly 10 CPUs and 20Gi memory in requests at max scale—before counting system Pods, DaemonSets, rollout surge, and headroom. If the node pool only has 6 unrequested allocatable CPUs left, HPA can create Pods yet the cluster cannot run all 20 replicas.

Do not merely sum aggregate cluster capacity. Verify per-node fit, topology spread, anti-affinity, zones, taints, and devices. Having enough aggregate capacity does not guarantee every Pod has a valid placement slot.

## 17. Observability and Alerting

Monitor these signals:

| Signal | What to detect |
|---|---|
| HPA `ScalingActive=False` | Metric/API unavailable or uncomputable |
| HPA `TARGETS unknown` | Missing, stale, or missing-request metrics |
| HPA `ScalingLimited=True` | Replicas capped by min/max or behavior policies |
| HPA `desired > current` | Controller has not created enough Pods or target has not reconciled |
| Pending Pod age/count | Scheduler cannot find nodes or volumes are unready |
| `FailedScheduling` reasons | Insufficient CPU/memory, taints, affinity, PVCs, max Pods |
| Cluster Autoscaler `no expansion option` | No eligible node group available |
| Node group at max size | Capacity/quota or pool adjustments needed |
| Slow Node Ready | Bootstrap, CNI, CSI, or kubelet failures |
| Metric freshness/query errors | Unreliable metrics pipeline or adapter |
| Request latency/queue depth | Whether autoscaling actually improves serving capacity |

Do not alert solely on CPU. Combine latency, request rate, queue depth, error rate, and Pending Pod counts. Set thresholds aligned with SLOs and workloads; avoid noisy alerts caused by brief metric fluctuations.

## 18. Common Misconceptions

- **HPA creates nodes:** HPA adjusts Pod counts only; node autoscaling is a separate layer.
- **Metrics Server provides all application metrics:** Metrics Server mainly serves near-current CPU/memory resource metrics.
- **`kubectl top` working means all HPA metrics work:** custom/external metrics rely on separate API adapters.
- **CPU usage exceeding request is always an error:** requests govern utilization/scheduling, not hard caps.
- **HPA CPU utilization still works without CPU requests:** utilization requires requests as its denominator.
- **Increasing `maxReplicas` fixes Pending Pods:** the scheduler still needs capacity and matching placement.
- **Low node usage means scheduling capacity exists:** the scheduler counts requests against Allocatable, not just active usage.
- **Cluster Autoscaler adds nodes whenever node CPU is high:** CA typically expands when unschedulable Pods match a node group.
- **Raising node pool `maxSize` always enables scale-out:** cloud quotas, subnet IPs, zones, and instance availability can still block it.
- **Adding any node helps Pending Pods:** nodes must satisfy taints, affinity, GPUs, storage, and topology.
- **Throughput rises the instant HPA scales up:** Pods still have to schedule, pull images, start, and pass readiness.
- **VPA replaces HPA:** VPA adjusts resource sizing; HPA adjusts replica counts.
- **Faster scaling is always better:** adding replicas rapidly can overload databases, brokers, or dependencies.
- **`kubectl top` provides historical data:** time-series monitoring is required to analyze trends and spikes.

## 19. Incident Troubleshooting Checklist

### When HPA Fails to Scale

- [ ] Check HPA target, `minReplicas`, `maxReplicas`, and `behavior`.
- [ ] Read `AbleToScale`, `ScalingActive`, and `ScalingLimited` conditions.
- [ ] Check events and metric error messages.
- [ ] Verify Metrics API/adapter `Available` status.
- [ ] Test `kubectl top` for resource metrics.
- [ ] Verify CPU/memory requests when using `Utilization`.
- [ ] Check metric names, selectors, namespaces, units, and freshness.
- [ ] Confirm HPA targets the right Deployment/StatefulSet.

### When HPA Raised Replicas, Yet Pods Stay Pending

- [ ] Confirm desired replicas increased.
- [ ] Read `FailedScheduling` events.
- [ ] Compare requests against Node Allocatable and allocated resources.
- [ ] Check taints/tolerations, node affinity, and topology spread.
- [ ] Check PVCs/PVs, GPUs, ephemeral storage, max Pods, and quotas.
- [ ] Check whether Cluster Autoscaler/node provisioner recognizes the Pods.
- [ ] Check node pool max size, cloud quotas, instance availability, and IP capacity.
- [ ] Confirm new nodes are Ready and system DaemonSets are running.

### After Recovery

- [ ] Fresh metrics appear and HPA `TARGETS` shows valid values.
- [ ] HPA desired/current replicas converge.
- [ ] New Pods schedule and become Ready.
- [ ] Throughput improves and latency/error rates stay within SLO.
- [ ] Downstream services are not overloaded.
- [ ] Scale-down behavior does not disrupt workloads.
- [ ] Alerts and runbooks reflect the incident findings.

## 20. Self-Check Questions

1. Which three tasks do HPA, the scheduler, and Cluster Autoscaler each handle?
2. Why can HPA display `unknown` even while the Deployment is running?
3. What types of metrics does Metrics Server provide, and what does it not provide?
4. How do the Custom Metrics API and External Metrics API differ?
5. Why does a CPU utilization target require CPU requests?
6. How do overly high or overly low requests affect autoscaling and scheduling?
7. What do the three conditions `AbleToScale`, `ScalingActive`, and `ScalingLimited` indicate?
8. Why can HPA increase desired replicas while Pods remain `Pending`?
9. What conditions must be met for Cluster Autoscaler to add a node?
10. Why does free aggregate cluster CPU not guarantee a Pod can be scheduled?
11. Which components may be missing or failing when a new node stays NotReady?
12. How do HPA, VPA, KEDA, and Cluster Autoscaler differ in purpose?
13. What delays sit between a metric spike and a Pod becoming Ready?
14. Which signals confirm autoscaling actually improved SLOs?

Autoscaling succeeds only when metrics are trustworthy, HPA can calculate desired replicas, the scheduler finds valid placements, and the node autoscaler can supply capacity when required. When HPA does not scale, inspect the Metrics API, adapters, requests, targets, and conditions. When HPA scales replicas yet Pods sit `Pending`, inspect `FailedScheduling`, Node Allocatable, placement constraints, node pool limits, and cloud quotas. Monitor until Pods are Ready and SLOs recover before declaring the incident resolved.
