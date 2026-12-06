# MinReplicas, maxReplicas, Control Loops, and Response Latency

> **Chapter:** Autoscaling  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** `minReplicas`/`maxReplicas` bounds of Horizontal Pod Autoscaler (HPA), controller reconciliation cycles, how desired replicas are calculated, and total latency from when load changes until new Pods serve traffic. Connects with scheduling, metrics, readiness, RBAC, networking, and safe operations.

Kubernetes drives the actual state of a workload toward its **desired state**. With a Deployment, you can declare a fixed number of replicas; with a **Horizontal Pod Autoscaler (HPA)**, the desired replica count is calculated from metrics and configured bounds. HPA updates the `scale` subresource of a Deployment, StatefulSet, or supported workload. The workload controller creates/deletes Pods; the scheduler, kubelet, and CNI/Service complete the remaining steps before Pods actually receive requests.

Three misconceptions commonly cause incidents:

- `minReplicas: 2` **does not mean** two Pods are always `Ready`: this is the **lower bound on the replica count HPA desires**, and it does not guarantee scheduling, probes, or node health.
- `maxReplicas: 8` **does not guarantee** eight Pods will be available when load rises: this is the **upper bound on HPA's decision**, not the actual capacity available.
- A default HPA cycle of around **15 seconds** does not mean new Pods will be serving 15 seconds after load rises: metrics, controllers, scheduling, image pull, startup, and readiness add further latency.

**Autoscaling response latency** must be measured from when load increases until **new capacity becomes usable**, not stopping at the moment `HPA.status.desiredReplicas` increases.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish HPA, Metrics API/metrics-server, Deployment/ReplicaSet, scheduler, kubelet, Service/EndpointSlice, and node autoscalers.
2. Explain `minReplicas`/`maxReplicas`, and understand why desired/current/Ready/Available do not necessarily match.
3. Calculate the recommended replicas from metric and target ratios; apply min/max bounds, tolerance, and behavior policies.
4. Describe the loop: metric sampling → HPA sync → Scale update → Pod scheduling/start → Ready → Service endpoints.
5. Analyze latency contributions from metric sampling, HPA sync, stabilization, rate limits, node provisioning, image pull, startup, and readiness.
6. Understand CPU requests, missing metrics, unready Pods, and uncertainty in HPA recommendations.
7. Write an `autoscaling/v2` HPA with CPU resource metrics and safe `behavior`.
8. Observe `kubectl get/describe hpa`, metrics, Events, conditions, and workload availability.
9. Run a bounded-load CPU lab and verify scale-up/scale-down behavior without modifying cluster-wide controllers.
10. Design min/max bounds and spike/saturation handling procedures based on SLOs, cost, workload dependencies, and rollback.

## 1. Where Does HPA Sit in the Orchestration Chain?

### 1.1. Two Consecutive Control Loops

~~~mermaid
flowchart TD
    LOAD["Traffic increases/decreases"] --> POD["Existing Pods consume CPU / emit metrics"]
    POD --> PIPE["Metrics pipeline\nmetrics-server / custom adapter"]
    PIPE --> HPA["HPA controller\nperiodic reconcile"]
    HPA --> SCALE["Scale subresource\nDeployment replicas"]
    SCALE --> DEP["Deployment / ReplicaSet controller"]
    DEP --> NEW["Pods are created/deleted"]
    NEW --> SCHED["Scheduler finds nodes"]
    SCHED --> KUBE["Kubelet pulls image, startup, probes"]
    KUBE --> EP["Service/EndpointSlice has Ready endpoints"]
    EP --> POD
~~~

**HPA does not directly create Pods, place Pods on nodes, or make an app Ready.** It chooses **desired replicas** and writes via Scale; other components converge next. Furthermore, CPU demand, throughput, and request latency are distinct signals; not every HTTP spike is reflected immediately in CPU metrics.

### 1.2. Who Does What?

| Component | Responsibility | Does Not Automatically Guarantee |
| --- | --- | --- |
| **App Pods** | Serve requests, emit metrics | Autoscaling or SLOs |
| **Metrics API** | Provide CPU/memory or custom/external metrics | Metrics are always complete and fresh |
| **HPA controller** | Compute desired replicas, write Scale | Instant Pod readiness |
| **Deployment/ReplicaSet** | Create/delete Pods according to replicas | Sufficient node capacity |
| **Scheduler** | Select nodes based on requests, affinity, taints, topology, PVCs | Provisioning new nodes |
| **Kubelet/runtime** | Pull images, run containers, run probes | App is warmed up |
| **Service/EndpointSlice** | Route traffic to eligible endpoints | Backend processes business logic properly |
| **Node autoscaler/provisioner** | Add/reclaim nodes based on demand/eligibility | Sufficient capacity within a fixed timeframe |

HPA scales **Pod replicas**, which is distinct from node autoscaling. If HPA asks for 8 but only enough room exists for 4 Pods, the scheduler cannot turn `maxReplicas` into real node resources.

### 1.3. Scale Target and Ownership

~~~yaml
scaleTargetRef:
  apiVersion: apps/v1
  kind: Deployment
  name: checkout-api
~~~

HPA interacts with the workload via the `scale` subresource. The target must exist, be in the **same namespace** as the HPA, and support scaling. Avoid having two HPAs managing the same target; avoid GitOps/Helm periodically forcing `spec.replicas` to a different number than the HPA. When an HPA is present, manage replica ownership clearly in manifests and deployment tools.

### 1.4. Horizontal, Vertical, and Node Scaling

- **HPA:** changes the number of Pods based on metrics.
- **VPA:** manages/recommends resource requests/limits depending on mode and configuration; risks feedback conflicts with HPA if both use CPU/memory utilization.
- **Node autoscaling:** adds/removes nodes so the scheduler has places to schedule Pods, subject to quotas/cloud limits and machine provisioning delays.

HPA does not replace Node Autoscaler, VPA, limits/quotas, NetworkPolicy, or readiness.

## 2. `minReplicas`: Baseline Capacity and Availability

### 2.1. A True Lower Bound

~~~yaml
spec:
  minReplicas: 2
~~~

HPA will normally not choose desired replicas lower than 2. However:

- Only 1/2 Pod might be Ready due to image pull, CrashLoopBackOff, or failed readiness.
- Both Pods might land on the same node/zone; spreading requires topology spread/anti-affinity.
- A dependency such as a database can still be a single point of failure.
- After metrics drop, HPA **will not automatically scale to 0** if min=2.

**A replica lower bound is not equivalent to guaranteeing SLOs or Available Pods.**

### 2.2. How minReplicas Affects Latency When Load Rises

~~~text
T0: only 1 Pod Ready
T1: traffic jumps 5x
T2: new metrics reflect load
T3: HPA recommends additional Pods
T4: Pods are created, scheduled, started
T5: Ready, endpoints updated
~~~

**Between T1 and T5, the existing Pod absorbs the increased load.** A higher minReplicas reduces the risk of latency/errors during spikes, at the trade-off of higher baseline cost. Choose min based on baseline traffic, p95/p99 SLOs, Pod startup time, headroom load, and node failure tolerance—not minimum cost alone.

### 2.3. Choosing 1, 2, or More?

| Min | Benefit | Trade-off |
| --- | --- | --- |
| **1** | Saves resources when idle | Vulnerable to saturation or outage when one Pod restarts |
| **2** | Can provide spare capacity when one Pod fails | Insufficient if both land on the same node/zone |
| **3+** | Increases baseline capacity and spike headroom | Costs more, may not resolve downstream bottlenecks |

To meet HA objectives, combine minReplicas with PodDisruptionBudgets, readiness, node/zone placement, requests, capacity, and dependency reliability.

### 2.4. Default and Scale-to-Zero

If `minReplicas` is omitted, HPA normally defaults to **1**. `minReplicas: 0` **is not a portable CPU HPA configuration**: scale-to-zero support in HPA depends on the `HPAScaleToZero` feature gate and conditions for using Object or External metrics in a given environment, and is not universally enabled; CPU metrics from Pods scaled to 0 cannot emit a signal to scale back up on their own. Event-driven designs such as queue-based autoscaling may require dedicated systems/scalers.

**Do not assume min=0 automatically revives a web API from an incoming request after all Pods have been reclaimed.**

### 2.5. minReplicas and Rolling Updates

HPA min=2 constrains the target's desired replicas, **not ensuring two Pods remain Available throughout a rollout**. A Deployment's `maxSurge` may temporarily create extra Pods, `maxUnavailable` allows some Pods to be unready; quotas and startup also play a role.

## 3. `maxReplicas`: Ceiling on HPA Decisions

### 3.1. Upper Bound

~~~yaml
spec:
  minReplicas: 2
  maxReplicas: 8
~~~

If calculations recommend 12 replicas, HPA **caps it at 8** per configuration. This is a guardrail on the replica count HPA decides, not a guarantee of 8 Ready Pods or that the application can handle every spike.

### 3.2. maxReplicas Too Low or Too High

| Situation | Symptom | Decision to Evaluate |
| --- | --- | --- |
| Traffic needs ~12 Pods, max=4 | CPU remains high, queue grows, HPA hits max bound | Increase max if nodes/quotas/downstream can handle it; optimize app |
| Max=500 for a small workload | Anomalous metrics can request huge Pod counts, spiking nodes/cost | Put guardrails, quotas, rate limits, capacity tests in place |
| Max=8 but nodes fit only 3 | HPA desired may be 8, Pods stay Pending | Check node autoscaler, quotas, affinity, storage, and Events |
| Max=8 during RollingUpdate | Pod objects may temporarily exceed 8 due to `maxSurge` | Distinguish Pod objects from HPA desired |

**maxReplicas does not protect downstream systems by default**: adding 20 frontend Pods can increase concurrent DB connections or requests to partner APIs and worsen system congestion.

### 3.3. Valid Conditions

`maxReplicas` is a required upper bound, normally a positive integer and not less than `minReplicas`. You cannot set `minReplicas: 10`, `maxReplicas: 5` and expect the controller to infer the order automatically.

### 3.4. Desired Is Not Ready

~~~text
HPA desiredReplicas = 8
Deployment spec.replicas = 8
Pod objects = 5 Running + 3 Pending
Deployment availableReplicas = 4
~~~

These quantities describe **different layers**. If Pods are Pending due to nodes, raising `maxReplicas` does not help. Inspect scheduler/ResourceQuota/LimitRange/Node capacity/PVCs/taints and node provisioning.

## 4. Replica Calculation Formula Before Considering Latency

### 4.1. Fundamental Formula

For a metric averaged across the Pods evaluated by HPA, the general formula is:

\[
\text{desiredReplicas}
= \left\lceil
\text{currentReplicas}\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

For example, HPA currently has 3 replicas, average CPU utilization is `80%` against a target of `60%`:

\[
\left\lceil 3\times\frac{80}{60}\right\rceil
= \lceil4\rceil=4.
\]

This is a **preliminary recommendation**, before accounting for tolerance, missing metrics, unready Pods, min/max bounds, `behavior`, and metrics/scale API availability. Real HPA does not simply run one division and create all Pods immediately.

### 4.2. CPU Utilization Is a Percentage of CPU Requests

In Resource CPU HPA with `target.type: Utilization`, `60%` means average CPU usage relative to the **CPU requests of the relevant containers/Pods**, not "60% of total node CPU" or "60% of CPU limits."

Example container:

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
~~~

If the process actually uses `180m CPU` on average, utilization relative to the `100m` request is:

\[
\frac{180m}{100m}\times100\%=180\%.
\]

Exceeding 100% utilization **is not a bug**: request is a scheduling guarantee unit rather than a hard ceiling; the `500m` limit bounds usage relatively through CPU throttling. Consequently, an HPA target of `60%` on too small a request can scale aggressively even when the workload is far from its limit.

### 4.3. CPU Requests Are a Critical Prerequisite

For CPU utilization HPA, appropriate CPU requests are needed on the containers belonging to the measured Pods. If a container lacks a CPU request and utilization cannot be determined, HPA may fail to compute the desired ratio for that metric and report related conditions/Events.

~~~yaml
# Missing requests.cpu can prevent CPU utilization HPA from computing:
containers:
  - name: app
    image: example.invalid/app:1
    resources:
      limits:
        cpu: 500m
~~~

**Do not fix this by raising maxReplicas** when the real fault is missing CPU requests. Inspect the rendered workload manifest, sidecars, version-specific init-container behavior, LimitRange/defaulting, and HPA Events.

### 4.4. Scale-Up Examples

| Current Replicas | Current CPU Metric | Target | Preliminary Formula | Preliminary Result |
| ---: | ---: | ---: | --- | ---: |
| 2 | 120% | 60% | `ceil(2×120/60)` | **4** |
| 3 | 80% | 60% | `ceil(3×80/60)` | **4** |
| 4 | 150% | 60% | `ceil(4×150/60)` | **10** |
| 6 | 90% | 60% | `ceil(6×90/60)` | **9** |
| 5 | 61% | 60% | `ceil(5×61/60)` | **6** before tolerance |

The last example is crucial: raw `ceil` yields 6, but under typical **tolerance** settings, the controller normally **does not scale** because the ratio `61/60 ≈ 1.017` differs by only ~1.7%. Do not predict behavior from `ceil` alone.

### 4.5. Scale-Down Example

Suppose `currentReplicas=8`, CPU utilization `20%`, target `60%`:

\[
\left\lceil8\times\frac{20}{60}\right\rceil
=\left\lceil2.67\right\rceil=3.
\]

HPA may recommend dropping from 8 to 3, but `scaleDown.stabilizationWindowSeconds` and `policies` usually **prevent dropping all the way immediately**. If `minReplicas=4`, the result cannot go below 4 either.

### 4.6. Clamping Within [min, max]

Suppose metrics recommend 12 while min=2 and max=8; the bounded scale target is 8. If the recommendation is 1, the lower bound keeps the target at least 2.

\[
\text{boundedReplicas}
=\min(\text{maxReplicas},
\max(\text{minReplicas},\text{rawRecommendation}))
\]

**This is a conceptual diagram**, not the entire HPA implementation: HPA also handles unready metrics, tolerance, stabilization, rate policies, metric read errors, and special conditions.

### 4.7. Multi-Metric HPA

With multiple metrics (e.g., CPU + memory + custom requests-per-second), HPA computes a replica recommendation for each metric with valid data and normally uses the **largest replica count** to satisfy the metric demanding the most Pods.

~~~text
CPU metric  → 4 replicas
Memory     → 6 replicas
Custom RPS → 5 replicas

Preliminary recommendation = max(4, 6, 5) = 6 replicas
Then apply min/max and behavior.
~~~

If one metric cannot be fetched, the controller may skip scale-down because it cannot be sure whether the failing metric would demand scaling up; in some scenarios **scale-up can still occur** from the remaining valid metrics. Do not assume HPA "stops all scaling whenever one metric fails" or "just takes the max of the two remaining metrics and scales down normally."

## 5. HPA Control Cycle: The System Does Not React Continuously Every Millisecond

### 5.1. Reconciliation Loop

The HPA controller inside `kube-controller-manager` watches/reconciles HPA objects periodically. A common flag is:

~~~text
--horizontal-pod-autoscaler-sync-period=15s
~~~

**15 seconds is a common default**, which can be changed by the cluster operator and does not equal end-to-end latency. The cycle does not guarantee alignment to exact wall-clock ticks, and the Metrics API also has its own sampling interval/latency.

~~~mermaid
sequenceDiagram
    participant A as App Pods
    participant M as Metrics pipeline
    participant H as HPA controller
    participant D as Deployment/ReplicaSet
    participant S as Scheduler/Kubelet
    participant E as EndpointSlice/Service
    A->>M: CPU/load during observation window
    M-->>H: Latest metric snapshot
    H->>H: Reconcile cycle, pick recommendation
    H->>D: Update Scale/replicas
    D->>S: Create new Pods
    S->>S: Schedule, pull image, startup, probes
    S-->>E: Pod becomes Ready
    E-->>A: Traffic distributed to new endpoints
~~~

### 5.2. Phase Mismatch Between Metric Sampling and HPA Sync

Suppose metrics are published every ~15s and HPA checks every ~15s, but their **ticks are not synchronized**. A spike arrives right after a sample:

~~~text
00s: metrics just recorded low load
01s: traffic jumps
15s: HPA reads snapshot that may still be stale
16s: new metrics reflect the higher load
30s: next HPA cycle reads the updated metric
30s+: controller updates replicas, new Pods created
~~~

This is an **illustrative timeline**, not a guaranteed "twice 15 seconds" formula. The pipeline may involve caching, scrape windows, resource metrics API updates at unaligned times, controller queue delays, and retries.

### 5.3. Control-Plane Variables

| Stage | Time/Condition Dependencies | What to Observe |
| --- | --- | --- |
| Metric sampling | Collector scrape/window, adapter/metrics API | Timestamp/value, Metrics API health |
| HPA sync | Controller-manager config and queue/reconcile | `kubectl describe hpa`, Events, conditions |
| Scaling decision | Tolerance, missing metrics, readiness, stabilization | Recommendation, desired replicas |
| Scale API update | API server availability/RBAC/conflicts | HPA `AbleToScale` and Events |
| Deployment reconcile | Controller health/rollout policy | Deployment/ReplicaSet generation/events |
| Pod scheduling | Node capacity, taints, affinity, PVCs | `FailedScheduling`, Pod node assignment |
| Container startup | Image pull, init containers, secrets/configs, CSI | Pod status/Events |
| App readiness | Startup/readiness probes, cold cache, migrations | `Ready`, availableReplicas |
| Service endpoints | EndpointSlice controller/proxy/dataplane propagation | EndpointSlice status, request success |

An HPA that has increased desired replicas while endpoints have not grown yet **is not necessarily an HPA failure**: the workload may simply still be completing downstream steps.

### 5.4. Why Does HPA Not Scale on a Very Short Burst?

If a burst happens and ends between sampling windows, or average metric utilization does not exceed the target for long enough, HPA may **not observe a signal requiring scaling**. That can be normal behavior for a sampled-metric feedback loop. For very sudden traffic, other options include:

- Keeping `minReplicas` high enough to absorb bursts.
- Using queues/buffering and concurrency limits.
- HPA driven by leading indicator metrics such as queue depth or concurrency when the stack supports them.
- Scheduled/pre-scaling around known events.
- Tuning startup, caching, and requests/limits via capacity tests.

**Do not simply shorten the sync period** and expect every spike to be handled: metrics still have lag and Pod startup does not disappear.

## 6. End-to-End Response Latency: From Spike to Ready Capacity

### 6.1. Latency Breakdown

When traffic increases at `T0`, the time `Tready` at which new Pods begin handling requests depends on several stages:

\[
T_{\text{response}}
\approx
T_{\text{sample}}
+T_{\text{reconcile}}
+T_{\text{scale-update}}
+T_{\text{schedule}}
+T_{\text{startup}}
+T_{\text{readiness}}
+T_{\text{endpoint}}
\]

This is an **investigative decomposition model**, not an exact sum for every system: some stages overlap, while retries and rate limits cause loops to repeat. Measure actual timestamps across the request and Pod lifecycle rather than assigning fixed numbers to variables.

### 6.2. Illustrative Timeline Under Rising CPU Load

Assume:

- HPA `minReplicas=2`, `maxReplicas=6`, CPU target 60%.
- Metrics pipeline observes windows, HPA syncs periodically.
- Image is already cached on some nodes, though new Pods still take startup time.
- Cluster currently has spare capacity, requiring no new nodes.

A **hypothetical example, not a Kubernetes SLA**:

| Milestone | Time Since T0 | State |
| --- | ---: | --- |
| T0 | 0s | Traffic jumps sharply; 2 Pods are serving |
| Tmetric | 16s | Metrics reflect high CPU |
| Thpa | 27s | An HPA cycle uses the new metrics, requests 4 replicas |
| Tcreate | 29s | Deployment/ReplicaSet creates 2 new Pods |
| Tschedule | 33s | Scheduler assigns nodes |
| Tstart | 50s | Containers run, app warms up |
| Tready | 67s | Readiness OK; endpoints update |
| Tserve | 69s | New Pods begin receiving requests |

In this example, **HPA decides at 27s, but usable capacity appears around 69s**. End-to-end response latency is about 69s, not 15s.

### 6.3. When the Cluster Has No Free Nodes

Suppose HPA requests 8 Pods, but the scheduler can only place 3. A node autoscaler may have to:

1. Detect Pending Pods and decide more nodes are needed, subject to autoscaling group/node pool configuration.
2. Call the cloud API/provisioner to create machines.
3. Wait for nodes to boot, kubelet to join, and CNI/CSI/DaemonSets to become ready.
4. Have the scheduler place Pods onto the new nodes.
5. Wait for Pods to pull images, mount volumes, start, and become Ready.

Node provisioning can introduce a large and variable delay. If cloud quotas or node pool max limits are reached, Pods can stay Pending indefinitely until configuration or infrastructure changes. **HPA cannot exceed cluster capacity on its own.**

### 6.4. Large Images, Slow Startup, or Overly Strict Probes

A Pod may have running containers yet not be Ready due to:

- Large images/slow registries or image pull secret/registry errors.
- Init containers waiting for migrations/upstream services.
- JVM/Node/Python runtime warm-up, cache loading, JIT, class loading.
- Slow CSI volume mounts, secret/config projection, network bootstrap.
- Startup or readiness probes taking time or being misconfigured.
- App waiting for DB/cache/message queue before it can accept requests.

**Do not make readiness probes overly lenient just to shave seconds off a scaling chart.** If an unready Pod reports Ready, the Service may route traffic prematurely, causing 5xx errors. Conversely, overly strict probes can keep new capacity out of endpoints indefinitely.

### 6.5. When Pods Become Ready but Load on Old Pods Does Not Drop Immediately

Service/EndpointSlice updates and various connections/proxies can introduce lag:

- Long-lived HTTP keep-alive connections remain pinned to earlier endpoints.
- Client-side load balancers cache backend lists.
- Ingress/gateways have their own upstream health/proxy refresh mechanisms.
- Sticky sessions or topology-aware routing distribute load unevenly.
- HPA metrics still reflect windows from before traffic was rebalanced.

Therefore, after Pods become Ready, observe **request distribution, latency, error rate, and queue length**, not Pod count alone.

### 6.6. Replica Growth Rate Does Not Equal Throughput Growth Rate

For example, 4 new Pods start running, but all read the same shared RWX PVC or open concurrent DB connections exceeding limits. `desiredReplicas` and `availableReplicas` may rise while real throughput fails to scale linearly.

During capacity tests, measure:

\[
\text{Scaling efficiency} =
\frac{\text{useful throughput gained}}
{\text{added resources or replicas}}
\]

This metric is a custom analytical definition, not a built-in Kubernetes metric. It helps uncover downstream bottlenecks, lock contention, CPU throttling, or network/storage saturation.

## 7. Tolerance, Missing Metrics, and Unready Pods

### 7.1. Tolerance Prevents Jitter from Small Fluctuations

HPA compares the ratio:

\[
r = \frac{\text{currentMetricValue}}{\text{targetMetricValue}}.
\]

With a common default tolerance around **10%**:

~~~text
r = 1.03  → ~3% deviation, typically does not scale
r = 0.96  → ~4% deviation, typically does not scale
r = 1.50  → ~50% deviation, may scale up
r = 0.70  → ~30% deviation, may scale down
~~~

Tolerance acts as a "deadband" against oscillation from metric noise. Cluster values can be configured by operators, and per-direction tolerance configuration via `behavior` depends on Kubernetes version/features. **Do not assume every cluster uses exactly 10% or has identical version fields.**

### 7.2. Tolerance vs. Stabilization

- **Tolerance:** metric ratio deviates only slightly → may **propose no change**.
- **Stabilization:** recommendations already exist across multiple cycles; uses history to **delay scale-down/scale-up** per policy, preventing flapping.
- **Scaling policies:** cap the **rate of replica change** within a `periodSeconds` window.

These three layers serve different purposes; adding an external tool timeout does not alter these semantics.

### 7.3. Missing Metrics Make the Algorithm Conservative

In any given poll, some Pods may lack CPU metrics because they were just created, the Metrics API lagged, or a sidecar has not reported yet. HPA does not always average the remaining Pods naively and aggressively scale down.

Conservative principles of the algorithm:

- During **scale-down**, Pods missing metrics are assumed conservatively to reduce the risk of scaling down prematurely.
- During **scale-up**, Pods missing metrics and unready Pods can be handled conservatively to avoid over-recommending increases.
- If the adjusted calculation flips the scaling direction or falls within tolerance, HPA may not scale.
- Complete loss of metrics or inability to read target metrics can set `ScalingActive=False` or leave HPA holding replicas steady.

Consequently, `status.currentMetrics` in HPA output and back-of-the-envelope math from a few measured Pods **may not match the final decision exactly** when missing/unready Pods exist.

### 7.4. Startup CPU: Initial Metrics Do Not Reflect Application Traffic Load

An application may consume heavy CPU during startup (JVM warm-up, cache loading, asset compilation) while still unready for traffic. If HPA treats startup CPU as real traffic demand, it could keep adding Pods, triggering a **startup storm**.

HPA includes readiness and CPU initialization handling, typically configured on `kube-controller-manager` via flags such as:

~~~text
--horizontal-pod-autoscaler-initial-readiness-delay
--horizontal-pod-autoscaler-cpu-initialization-period
~~~

Kubernetes commonly documents defaults around **30 seconds** for initial readiness delay and **5 minutes** for CPU initialization period. These are special handling windows in the algorithm, **not "HPA waits a fixed 5 minutes before scaling."** Actual behavior depends on readiness transitions, metric windows, and controller configuration.

To prevent startup CPU from distorting autoscaling:

- Design a `startupProbe` generous enough for slow starts.
- Report `Ready` only when the app can genuinely accept traffic.
- Set CPU requests reflecting steady-state workload appropriately.
- Avoid continual Pod readiness flapping.
- Observe metrics by individual new Pod and startup age.

### 7.5. Memory Metrics Can Cause Slow Scale-Down

Memory utilization behaves differently from CPU: runtime heaps/caches may not drop immediately after traffic subsides. Memory-based HPA sometimes holds replicas high longer than expected, and adding Pods does not necessarily shrink memory usage on existing Pods.

Therefore:

- Choose CPU when workloads are genuinely CPU-bound and correlate with throughput.
- Choose custom/external metrics when queue depth, concurrency, or RPS better reflects capacity.
- If using memory, understand working set, cache/GC behavior, and metric limitations.

**Do not treat CPU utilization as the sole measure of request latency**: I/O-bound applications can suffer high latency even at low CPU.

## 8. Behavior: Stabilization Windows and Scaling Rates

### 8.1. Structure of HPA v2

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-hpa
  namespace: example
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 8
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
      selectPolicy: Max
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

This is a **structural example**: Deployment `checkout-api`/CPU requests do not exist yet and namespace `example` may not exist. Do not apply it to workloads you do not own. The `behavior` fields are supported only in the corresponding HPA API version, here `autoscaling/v2`.

### 8.2. `stabilizationWindowSeconds`

HPA stores/evaluates historical recommendations within the stabilization window. When **scaling down**, the mechanism typically picks the **highest recommendation** within the lookback window to avoid shrinking too early right after a spike. When **scaling up**, stabilization if configured can keep the lowest recommendation in the window to dampen sudden bursts.

~~~text
T0:   HPA recommends 8 Pods (just handled a spike)
T30:  CPU drops, raw recommendation 3 Pods
T60:  CPU remains low, recommendation 3 Pods

scaleDown stabilizationWindowSeconds = 300
→ can still keep the higher Pod count during stabilization,
  not scaling straight down to 3 at T30.
~~~

**The stabilization window is not a fixed 300s sleep for every reduction**: past recommendations plus rate policies, current replicas, and metric inputs shape timing and target counts.

Kubernetes defaults typically use **300 seconds for scale-down stabilization** and **0 seconds for scale-up** unless overridden, depending on controller configuration. This enables **faster scale-up than scale-down**, avoiding oscillation and repeated cold starts.

### 8.3. `policies` Cap the Rate of Change

In the example:

~~~yaml
scaleUp:
  selectPolicy: Max
  policies:
    - type: Pods
      value: 2
      periodSeconds: 60
    - type: Percent
      value: 100
      periodSeconds: 60
~~~

The two policies cap changes at "at most +2 Pods/60s" and "at most +100%/60s." `selectPolicy: Max` selects whichever policy **permits the larger change** among the policies—not applying both and taking the smaller one. With 2 current Pods, both allow adding up to 2; with 5 Pods, Percent allows adding up to 5 so it can scale faster, though **never above maxReplicas**.

Using `selectPolicy: Min` picks the policy that **allows the smaller change**, enforcing a tighter cap on scale-up. The value `Disabled` can disable scaling in one direction where supported by the API/controller, though SLO/cost implications should be reviewed.

### 8.4. Period Is Not the HPA Sync Period

~~~yaml
policies:
  - type: Pods
    value: 1
    periodSeconds: 60
~~~

This bounds **how many replicas may change within the policy period**, **not** that HPA only runs once every 60 seconds. The controller may reconcile many times, while scaling decisions remain constrained by rate limits based on recent scale events.

### 8.5. Stepwise Scale-Down Example

Suppose an app is at 8 replicas, CPU is low, HPA wants to drop to 2, configured with:

~~~yaml
scaleDown:
  stabilizationWindowSeconds: 180
  selectPolicy: Min
  policies:
    - type: Pods
      value: 1
      periodSeconds: 60
~~~

Right after a spike, stabilization may hold 8; afterward downscale may proceed in steps of at most **1 Pod per 60s rate-policy window**, subject to metrics and reconciles. Exact times do not tick on a strict 60s clock, and terminating Pods need graceful shutdown to avoid dropping in-flight requests.

### 8.6. Do Not Optimize Scale-Down by Removing All Stabilization

Setting `scaleDown.stabilizationWindowSeconds: 0` and allowing rapid reductions may save cost under smooth traffic, but introduces risks:

- Traffic oscillating over 30–90s causes Pod churn.
- Every scale-up pays image/startup/warm-up costs again.
- Connections/draining fail to finish in time, increasing 5xx or resets.
- Pods sharing state/caches suffer higher cache misses.
- Node autoscalers get triggered to add/remove nodes repeatedly.

Test with real traffic patterns and SLOs; **faster scale-down does not necessarily cut total cost** if churn increases CPU, network, and storage overhead.

## 9. Observing HPA: Don't Look Only at the REPLICAS Column

### 9.1. Read-Only Commands

~~~bash
kubectl config current-context
kubectl get hpa -A
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get hpa TEN_HPA -o yaml

kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Replace placeholders with namespaces/HPAs/Deployments you are **authorized to view**. Do not apply or modify production HPAs as a lab exercise. If output contains hostnames, app labels, or sensitive metadata, do not share raw dumps outside operational scope.

### 9.2. Useful Status Fields

~~~yaml
status:
  observedGeneration: 5
  lastScaleTime: "2026-11-29T00:00:00Z"
  currentReplicas: 3
  desiredReplicas: 5
  currentMetrics:
    - type: Resource
      resource:
        name: cpu
        current:
          averageUtilization: 110
          averageValue: 110m
  conditions:
    - type: AbleToScale
      status: "True"
      reason: ReadyForNewScale
    - type: ScalingActive
      status: "True"
      reason: ValidMetricFound
    - type: ScalingLimited
      status: "False"
      reason: DesiredWithinRange
~~~

This is a **hypothetical sample** to illustrate fields, not output from a live cluster. Reasons, messages, values, and conditions vary by controller and timing.

| Field | Meaning | Keep in Mind |
| --- | --- | --- |
| `metadata.generation` | Current spec generation | Does not indicate Pods are Ready |
| `status.observedGeneration` | HPA spec generation observed by controller | May lag behind spec |
| `status.currentReplicas` | Replicas HPA reads from target/Scale | Does not mean Available |
| `status.desiredReplicas` | HPA target after algorithm/bounds/behavior at that time | Does not equal Ready endpoints |
| `status.currentMetrics` | Metric values reported by HPA | May not expose missing-metric adjustments |
| `status.lastScaleTime` | Timestamp when a scale change was recorded | Does not measure from spike to Ready |
| `AbleToScale` | Ability to read and scale the target | Target/RBAC/API errors can set False |
| `ScalingActive` | Whether valid metrics exist to make decisions | Unknown/missing metrics can set False |
| `ScalingLimited` | Whether bounded by range/behavior | Check reason/message rather than guessing |

### 9.3. Compare State Across Three Layers

~~~bash
kubectl -n TEN_NAMESPACE get hpa TEN_HPA \
  -o custom-columns=NAME:.metadata.name,MIN:.spec.minReplicas,MAX:.spec.maxReplicas,CURRENT:.status.currentReplicas,DESIRED:.status.desiredReplicas

kubectl -n TEN_NAMESPACE get deploy TEN_DEPLOYMENT \
  -o custom-columns=NAME:.metadata.name,SPEC:.spec.replicas,REPLICAS:.status.replicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas

kubectl -n TEN_NAMESPACE get pods -l app=TEN_LABEL -o wide
~~~

When HPA desired=6 but Deployment available=3, investigate **from the Deployment down to the Pods** (scheduling, image, readiness, rollout), rather than simply lowering the target from 60% to 40%.

### 9.4. `kubectl top` and the Metrics API

~~~bash
kubectl -n TEN_NAMESPACE top pods
kubectl -n TEN_NAMESPACE top pod TEN_POD --containers
kubectl top nodes
~~~

`kubectl top` uses resource metrics from the Metrics API, requiring a running metrics-server/adapter and proper RBAC. If it reports `Metrics API not available`:

- Is the Metrics API registered and healthy?
- Can kubelet metrics be collected?
- Are there TLS/auth/RBAC/network errors?
- Have newly created Pods been running long enough for metrics to appear?
- Is the HPA using the right metric type?

You do not need Secret access or `cluster-admin` to recognize that the metrics API is missing. Escalate to the platform owner if it lies in control-plane scope.

### 9.5. Pod `Ready` and `Available` Differ

Deployment `readyReplicas` counts Pods that are Ready per Pod semantics, whereas `availableReplicas` also accounts for the Deployment's `minReadySeconds` if configured. A newly Ready Pod may not count as Available immediately in workload status.

HPA `currentReplicas` is yet another concept. Therefore, when measuring scaling effectiveness, record **when Pods become Ready, Available, and when real requests begin succeeding**, instead of watching HPA updates alone.

### 9.6. Tie Metrics and Alerts to SLOs

A practical observability set includes:

- HPA current/desired replicas over time.
- HPA pinned at `maxReplicas` for an extended period.
- Abnormal `ScalingActive`/`AbleToScale`/`ScalingLimited` conditions.
- Actual CPU utilization and CPU throttling, memory working set.
- Pod Pending state, readiness transitions, scheduling latency, image pull latency.
- Deployment desired/ready/available replicas.
- HTTP request rate, p95/p99 latency, error rate, saturation, queue depth.
- Node allocatable/capacity, Pending Pods, and node autoscaling activity.

Metrics from kube-state-metrics/controllers/Prometheus are helpful, though **names and labels must be verified against the exact exporter version**. Avoid assuming a given metric or recording rule exists on every cluster.

## 10. Lab: min=2, max=5, 60% CPU HPA, and Bounded Short-Term Load

### 10.1. Lab Goal

The lab creates a minimal Python HTTP server:

- `GET /healthz`: responds quickly so readiness probes are not confused with load.
- `GET /`: returns a plain message.
- `GET /burn`: runs a **time-bounded** CPU loop before returning a response.
- A Deployment starting at 2 Pods and a ClusterIP Service.
- A CPU HPA with `minReplicas=2`, `maxReplicas=5`, target utilization 60%.
- A load-generator Pod **capped at a maximum of 180 seconds**, with no public ingress.

The goal is **not benchmarking, DDoS, or production stress testing**. Everything runs in a dedicated namespace with small CPU limits, without privileged/hostNetwork, without editing `kube-controller-manager` flags, and without installing metrics-server. Do not run the lab on any cluster you are not authorized to use.

### 10.2. Prerequisites

1. An approved practice cluster and dedicated namespace `hpa-limits-lab`.
2. Metrics API/resource metrics **already working**; if not, do the analysis portion and **do not install metrics-server yourself**.
3. Permissions to create Deployments, Services, HPAs, and Pods in the lab namespace, plus read metrics/events as needed.
4. Images `python:3.12-alpine` and `busybox:1.36` permitted by registry/admission policy.
5. CPU/RAM capacity for up to 5 server Pods (each requesting `50m CPU`, limit `200m CPU`) and one loadgen Pod (limit `100m CPU`).
6. No other HPA targeting the same workload, and no GitOps tool overwriting `spec.replicas`.
7. No LoadBalancer/Ingress/public endpoint provisioned; the loadgen Pod sends traffic internally over ClusterIP.

**If any prerequisite is unmet, stop before `kubectl apply`.** You can still read the manifests, calculate the scaling matrix, and run read-only commands on an existing test app.

### 10.3. Preflight

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace hpa-limits-lab
kubectl top nodes

kubectl auth can-i create deployments -n hpa-limits-lab
kubectl auth can-i create services -n hpa-limits-lab
kubectl auth can-i create horizontalpodautoscalers -n hpa-limits-lab
kubectl auth can-i create pods -n hpa-limits-lab
~~~

The namespace may return NotFound if not yet created; running `auth can-i` against a non-existent scope does not replace confirming quotas/admission. If you lack permissions to view nodes/metrics, ask the cluster owner for the needed outputs rather than escalating privileges.

If permitted and the namespace does not exist yet:

~~~bash
kubectl create namespace hpa-limits-lab
kubectl -n hpa-limits-lab get deployments,services,hpa,pods
~~~

**Do not use a namespace owned by someone else** or collide with existing resources. If another name is needed, update all manifests and commands consistently.

### 10.4. Deployment and Service Manifest (No Internet Exposure)

Save as `hpa-base.yaml`. The Python server only returns dummy text and does not persist state or access real data.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cpu-demo
  namespace: hpa-limits-lab
  labels:
    app: cpu-demo
spec:
  replicas: 2
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: cpu-demo
  template:
    metadata:
      labels:
        app: cpu-demo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 15
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: python:3.12-alpine
          imagePullPolicy: IfNotPresent
          command: ["python3", "-u", "-c"]
          args:
            - |
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
              import time

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path.startswith("/burn"):
                          deadline = time.perf_counter() + 0.06
                          result = 0
                          while time.perf_counter() < deadline:
                              result = (result * 1664525 + 1013904223) & 0xffffffff
                          body = b"work-complete\n"
                      elif self.path == "/healthz":
                          body = b"ok\n"
                      else:
                          body = b"cpu-demo\n"
                      self.send_response(200)
                      self.send_header("Content-Type", "text/plain")
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

                  def log_message(self, format, *args):
                      pass

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 50m
              memory: 48Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: cpu-demo
  namespace: hpa-limits-lab
  labels:
    app: cpu-demo
spec:
  type: ClusterIP
  selector:
    app: cpu-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Why set CPU requests=50m and CPU limits=200m?** HPA calculates utilization relative to **requests**; this limit keeps max CPU usage per demo Pod small. A 60% target corresponds to about `30m` average CPU per Pod. Intentional CPU work at `/burn` can prompt HPA to add replicas if the Metrics API is working.

**Important:** Python `ThreadingHTTPServer` illustrates a CPU-bound workload affected by the GIL; throughput/latency is not representative of production services. These Pod/code definitions are strictly for an approved lab; never use them to benchmark clusters.

### 10.5. HPA v2 Manifest

Save as `hpa-cpu.yaml`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: cpu-demo-hpa
  namespace: hpa-limits-lab
  labels:
    app: cpu-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: cpu-demo
  minReplicas: 2
  maxReplicas: 5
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
      selectPolicy: Max
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 120
      selectPolicy: Max
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
~~~

In this lab:

- **Min=2:** keeps at least 2 desired replicas.
- **Max=5:** prevents HPA from requesting more than 5; not a rolling-update Pod cap.
- **Target CPU 60%:** HPA computes metrics against the 50m request, not the 200m CPU limit.
- **Scale-up:** 0-second stabilization and policies allowing gradual growth using `Max`.
- **Scale-down:** reviews 120 seconds of recommendation history and caps reduction to around 1 Pod/60s, making **deliberately slow** scale-down easy to observe.

Configured durations are not exact promises of when Pods become Ready. Metrics/controllers/scheduler may still take longer.

### 10.6. Apply Deployment and Service Before HPA

Only in the approved lab cluster and namespace:

~~~bash
kubectl config current-context
kubectl -n hpa-limits-lab get deployment,service,hpa,pods

kubectl apply -f hpa-base.yaml
kubectl -n hpa-limits-lab rollout status deployment/cpu-demo --timeout=180s
kubectl -n hpa-limits-lab get pods -l app=cpu-demo -o wide
kubectl -n hpa-limits-lab get service cpu-demo

kubectl apply -f hpa-cpu.yaml
kubectl -n hpa-limits-lab describe hpa cpu-demo-hpa
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa
~~~

**Do not generate load before the Deployment has Ready Pods or before Metrics API returns CPU metrics.** Verify:

~~~bash
kubectl -n hpa-limits-lab top pods
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa -o yaml
kubectl -n hpa-limits-lab get events --sort-by=.metadata.creationTimestamp
~~~

Initial expectation:

~~~text
HPA MINPODS = 2
HPA MAXPODS = 5
HPA REPLICAS ≈ 2, once metrics are valid and scaling is not needed
Deployment AVAILABLE = 2, once Pods are Ready/Available
~~~

`kubectl get hpa` may show `<unknown>` under TARGETS while metrics are still warming up; that is not necessarily a permanent error. If it persists, check Metrics API, CPU requests, and HPA Conditions.

### 10.7. Internal HTTP Check Without Creating Public Ingress

You can port-forward the Service to verify the app serves HTTP without creating an external LoadBalancer:

~~~bash
# Run in a separate terminal, targeting only the Service in the lab namespace.
kubectl -n hpa-limits-lab port-forward service/cpu-demo 18080:80
~~~

From another terminal:

~~~bash
curl -i http://127.0.0.1:18080/healthz
curl -i http://127.0.0.1:18080/
~~~

**Do not use port-forward to stress-test HPA**: port-forward takes a different network path than in-cluster Service traffic and does not represent a production load balancer.

### 10.8. Time-Bounded Load Generator Pod

Save as `hpa-loadgen.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: cpu-demo-loadgen
  namespace: hpa-limits-lab
  labels:
    app: cpu-demo-loadgen
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 180
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 5
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: loadgen
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Bounded, in-cluster HPA lab traffic"
          for i in 1 2 3; do
            (
              while true; do
                wget -q -T 3 -O /dev/null \
                  http://cpu-demo:80/burn || true
              done
            ) &
          done
          wait
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Load comes solely from **one Pod running at most three concurrent sequential request loops** against the internal Service `http://cpu-demo:80/burn`. The Pod has an ~**180-second** deadline. Loadgen CPU limit is 100m, server CPU limit is 200m/Pod, and HPA caps desired Pods at 5. These bounds **do not guarantee zero impact on tiny nodes**, so run only on an approved cluster with suitable capacity.

**Do not replace `cpu-demo` with hostnames, IPs, or API endpoints outside the lab.** Do not raise concurrency or duration on shared clusters. If a NetworkPolicy blocks loadgen, investigate namespace policy rules through proper channels rather than disabling network controls arbitrarily.

### 10.9. Observing Scale-Up

Open one terminal watching HPA:

~~~bash
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa -w
~~~

Another terminal:

~~~bash
kubectl -n hpa-limits-lab get pods -l app=cpu-demo -w
~~~

`-w` runs until you stop it with Ctrl+C. Once baseline and Metrics API are ready:

~~~bash
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa
kubectl apply -f hpa-loadgen.yaml
kubectl -n hpa-limits-lab get pod cpu-demo-loadgen
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa
kubectl -n hpa-limits-lab top pods
~~~

Record an observation table:

| Phase | CPU Target/Current | HPA Desired | Deployment Desired/Available | Pod Ready/Pending |
| --- | --- | --- | --- | --- |
| Before load | Target 60%, current likely low | Usually 2 | 2/2 if healthy | 2 Ready |
| After load starts | Current likely > 60% | Possibly 3–5 | May diverge | New Pods initializing |
| Sustained high load | Current may remain high | Max 5 | Available may lag | Check Events |
| After loadgen stops | CPU drops gradually | May stay high | May remain 3–5 | HPA stabilization |
| Longer idle period | CPU low | May return to 2 | 2/2 if healthy | 2 Ready |

**These are expectations, not a test required to pass within 180 seconds.** Due to metric lag, image pulls, small nodes, or network policies, actual results may differ. Record what truly happened rather than modifying the control plane to force an outcome.

### 10.10. Verifying the Source of Scaling

~~~bash
kubectl -n hpa-limits-lab describe hpa cpu-demo-hpa
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa -o yaml
kubectl -n hpa-limits-lab top pods --containers
kubectl -n hpa-limits-lab get deployment cpu-demo -o wide
kubectl -n hpa-limits-lab get pods -l app=cpu-demo -o wide
kubectl -n hpa-limits-lab get events --sort-by=.metadata.creationTimestamp
~~~

Check:

1. **Are metrics valid?** `currentMetrics`/`TARGETS`, `ScalingActive`.
2. **Did desired change?** `status.desiredReplicas`, `lastScaleTime`.
3. **Did the Deployment receive the spec?** `spec.replicas` and controller Events.
4. **When did Pods become Ready?** Conditions, Events, startup, readiness, EndpointSlice.

Metrics exceeding 60% without HPA scaling can be caused by insufficient samples, tolerance, startup handling, pending reconciliation, errors, or behavior policies. **Do not jump to conclusions from a single snapshot.**

### 10.11. Load Stops but Scale-Down Has Not Happened Yet

`activeDeadlineSeconds: 180` terminates loadgen, potentially putting it in `Failed` status with reason `DeadlineExceeded`. **That is intentional deadline termination**, not necessarily a bug.

~~~bash
kubectl -n hpa-limits-lab get pod cpu-demo-loadgen
kubectl -n hpa-limits-lab describe pod cpu-demo-loadgen
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa
kubectl -n hpa-limits-lab top pods
~~~

Why downscale is not immediate:

- CPU samples may still be elevated over the preceding window.
- HPA has `scaleDown.stabilizationWindowSeconds: 120`.
- Rate policy permits removing at most ~1 Pod per 60 seconds.
- If metrics go missing, the controller may hold off on downscaling.
- Controller reconciliation and Pod termination delays remain in effect.

**Do not manually delete server Pods simply because HPA has not dropped back to 2 yet.** Distinguish intentional stabilization from metric failures.

### 10.12. Analyzing Timestamps Yourself

From your recorded snapshots, answer:

1. When did loadgen start and when did CPU metrics cross 60%?
2. How long after metrics rose did HPA `desiredReplicas` change?
3. When were new Pods created/scheduled?
4. How long after creation did new Pods become Ready?
5. Did HPA hit max=5, and how did the app respond?
6. When did load stop, and why did downscale not happen immediately?
7. Can actual p95 latency be measured from `kubectl get hpa` alone?

**SLOs cannot be proved solely from HPA status.** Request metrics/tracing and endpoint update timestamps are required to quantify user experience.

### 10.13. Safe Lab Cleanup

~~~bash
kubectl config current-context
kubectl -n hpa-limits-lab get pods,deployments,services,hpa

# Remove the load-generator Pod first.
kubectl delete -f hpa-loadgen.yaml --ignore-not-found

# Remove HPA so it stops adjusting replicas.
kubectl delete -f hpa-cpu.yaml --ignore-not-found

# Remove the lab Deployment/Service.
kubectl delete -f hpa-base.yaml --ignore-not-found

kubectl -n hpa-limits-lab get pods,deployments,services,hpa
~~~

Delete the `hpa-limits-lab` namespace only if you created it yourself and have verified no one else's resources reside in it. **Do not alter or delete metrics-server, the HPA controller, Node Autoscaler, ClusterRoles, or shared cluster resources** for a lab.

### 10.14. If Metrics API Is Unavailable: Paper Calculation Alternative

No apply needed:

~~~text
Target CPU = 60%
minReplicas = 2
maxReplicas = 5
Current replicas = 2
Current CPU = 120% of request

Raw recommendation = ceil(2 * 120 / 60) = 4
Bounded recommendation = 4
~~~

Next, suppose `currentReplicas=4`, CPU=180%:

~~~text
Raw recommendation = ceil(4 * 180 / 60) = 12
Bounded recommendation = 5
~~~

These calculations assume tolerance, missing metrics, and rate limits do not alter the outcome. **Paper math does not prove HPA is working in a live cluster.**

## 11. Runbook: HPA Not Scaling, Scaling Slowly, or Scaling Without Capacity

### 11.1. End-to-End Diagnostic Flow

~~~mermaid
flowchart TD
    A["App overloaded / HPA unresponsive"] --> B{"Does HPA have valid metrics?"}
    B -->|No| C["Metrics API, adapter, requests, RBAC, conditions"]
    B -->|Yes| D{"Recommendation beyond tolerance & min/max?"}
    D -->|No| E["Target, metric ratio, tolerance, max/min"]
    D -->|Yes| F{"Does behavior allow scaling now?"}
    F -->|No| G["Stabilization window and scaling policies"]
    F -->|Yes| H{"Did HPA desired change?"}
    H -->|No| I["Scale target, AbleToScale, API/RBAC conflict"]
    H -->|Yes| J{"Did Deployment create enough Pods?"}
    J -->|No| K["Quota, rollout controller, admission, HPA/GitOps conflicts"]
    J -->|Yes| L{"Are Pods Scheduled & Ready?"}
    L -->|No| M["FailedScheduling, node autoscaling, image, probes, PVC"]
    L -->|Yes| N{"Did request latency and throughput improve?"}
    N -->|No| O["Service routing, saturation, CPU throttle, DB/network/queue"]
    N -->|Yes| P["Measure time-to-capacity and post-scale SLO"]
~~~

### 11.2. Step 1 — Is HPA Pointing at the Right Scale Target?

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get hpa TEN_HPA -o yaml
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
~~~

Inspect `spec.scaleTargetRef`:

- Do `apiVersion`/`kind`/`name` match a Deployment/StatefulSet supporting Scale?
- Are the HPA and target in the **same namespace**?
- Was the target recently renamed or recreated during a rollout?
- Is another HPA managing the same target, or is Helm/GitOps continually rewriting `spec.replicas`?
- Does `AbleToScale` report errors reading/writing the Scale subresource?

**Do not modify ClusterRoles/controller RBAC yourself** if you see `Forbidden` in production; hand it off to the platform owner.

### 11.3. Step 2 — Are CPU Requests and Metrics Valid?

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE top pods
kubectl -n TEN_NAMESPACE top pod TEN_POD --containers
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
~~~

Look for:

- Any container missing `resources.requests.cpu`?
- Is the HPA target metric `Utilization` or `AverageValue`?
- Against which request is current CPU being calculated?
- Is a sidecar consuming CPU and skewing the application metric?
- Is the Metrics API returning data for newly created Pods?
- Is startup CPU leaving Pods unready and making the algorithm conservative?
- Is a NodeLocal/metrics-server/adapter outage leaving current metrics `unknown`?

**If CPU requests=10m is too tiny**, a 60% HPA target means just 6m CPU; the workload will quickly hit max well before achieving expected throughput. Conversely, overly large requests can keep CPU utilization low even as the request queue backs up.

### 11.4. Step 3 — Are min/max Bounds Constraining It?

~~~bash
kubectl -n TEN_NAMESPACE get hpa TEN_HPA \
  -o custom-columns=MIN:.spec.minReplicas,MAX:.spec.maxReplicas,CURRENT:.status.currentReplicas,DESIRED:.status.desiredReplicas
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
~~~

If desired=max while CPU still exceeds target, you may be hitting the **ceiling**; check the `ScalingLimited` condition and Events to confirm. Do not blindly raise max immediately, as node capacity and downstream dependencies may be hard constraints.

If desired=min despite very low CPU, that may be the **configured floor** working as intended. Do not expect HPA to drop below min just because load temporarily hits 0.

### 11.5. Step 4 — Why Didn't Replicas Change When Paper Math Differs?

Check:

1. Did `ratio` actually clear tolerance?
2. Is the metric sample fresh or delayed/cached?
3. Are there missing metrics or unready Pods?
4. With multiple metrics, is another metric recommending more replicas?
5. Is the scaleDown stabilization window still holding a previous recommendation?
6. Are `policies`/`selectPolicy` capping change within the period?
7. Did the controller hit an error updating the Scale target?

**Example:** current=5, CPU=62%, target=60%, raw ceil gives 6. Yet ratio `62/60≈1.033` likely falls inside a 10% tolerance, so no increase occurs. Nothing is necessarily broken.

### 11.6. Step 5 — Desired Increases but Pods Stay Pending

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
kubectl -n TEN_NAMESPACE describe pod TEN_PENDING_POD
~~~

Common causes:

- Nodes lack allocatable CPU/memory for requests, even if actual CPU usage looks idle.
- Namespace `ResourceQuota` or `LimitRange`.
- Unsatisfiable Pod nodeSelector/required nodeAffinity/topologySpread/anti-affinity.
- Mismatched taints/tolerations.
- Pending PVC, PV node affinity/Multi-Attach for stateful workloads.
- Image pull secrets, Pod Security admission, or registry failures.
- Node autoscaler has not provisioned new nodes yet or hit node pool max/cloud quota.

**Do not slash requests excessively just to force scheduling**: HPA metrics can become skewed, and Pods may suffer OOM or CPU throttling, hurting latency. Tune based on load tests rather than guessing blindly.

### 11.7. Step 6 — Pods Running but Not Ready

Read Pod status and Events:

~~~bash
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE logs TEN_POD --all-containers=true --tail=100
~~~

Do not export logs containing API tokens/PII externally. Check:

- Are startup/readiness probes pointing at the right endpoint with suitable startup windows?
- Are dependencies like DB/Redis/queues reachable?
- Are init containers/migrations waiting?
- Is CPU throttling slowing down startup?
- Are there errors mounting Certificates, Secrets, ConfigMaps, or CSI volumes?
- When readiness reports OK, can the app genuinely serve requests, or is it just an empty health-check stub?

If HPA creates 8 Pods and only 3 become Ready, **raising max from 8 to 12** will usually not fix why Pods fail to become Ready.

### 11.8. Step 7 — Pods Are Ready but SLO Remains Degraded

Correct HPA scaling may **fail to resolve**:

- I/O-bound apps: low CPU while DB/network latency is high.
- DB max connections or lock contention.
- Gateway/Ingress rate limiting, queues, load balancer/session stickiness.
- Shared storage throughput, PVC/RWX lock contention.
- GC pauses, CPU limit throttling, memory pressure.
- Service EndpointSlices lacking new endpoints or uneven load distribution.
- Short traffic bursts arriving ahead of autoscaling and creating a queue backlog.

Inspect p95/p99 latency, queue depth, downstream latency, DB connections, and error rates. Rising HPA `currentReplicas` is a **signal of action taken**, not proof that load has recovered.

### 11.9. Step 8 — HPA Does Not Scale Down

If replica counts remain high after traffic subsides:

- Is `minReplicas` acting as the floor?
- Have CPU/memory metrics actually dropped yet?
- Are metrics complete; are missing metrics making the controller conservative?
- Is a second metric (queue depth/memory) still demanding high replicas?
- How long is `scaleDown.stabilizationWindowSeconds`?
- How many Pods per period do `policies` allow removing?
- Is slow Pod termination/draining causing spec/actual divergence?
- Are GitOps/manual scales/another HPA competing for control?

**Do not force-delete Pods** to lower costs while active requests or stateful transactions are still in flight.

### 11.10. Symptom Reference Table

| Symptom | Likely Causes | Evidence to Inspect |
| --- | --- | --- |
| HPA `TARGETS=<unknown>` | Metrics API missing data, invalid CPU requests | `describe hpa`, metrics-server/adapter health |
| HPA `ScalingActive=False` | Target metrics cannot be computed | Conditions/message |
| HPA `AbleToScale=False` | Cannot read/write Scale target | Target existence, API/RBAC, Events |
| HPA desired stuck at min | Low metrics or no valid signal yet | Min, current metrics, tolerance |
| HPA desired = max, latency rising | HPA ceiling or downstream bottleneck | `ScalingLimited`, app latency, queues, DB |
| HPA desired rises, Pods Pending | Node/quota/topology/storage shortage | Scheduler Events |
| Pods Running, low Ready count | Probes, app startup/dependencies | Pod conditions, logs |
| More Ready Pods yet 5xx rises | Backends not warmed up or dependency saturated | Request logs, downstream metrics |
| HPA oscillates up/down continuously | Metric noise, tight thresholds, tiny stabilization | HPA history, metric plots, behavior |
| CPU utilization >100% | CPU usage exceeds requests | Requests/limits, CPU throttling |
| Does not scale from 0 | CPU HPA lacks scale-from-zero signal or unsupported config | Min/feature/scaler design |
| Very slow scale-down | Stabilization/rate limit/CPU or memory still elevated | HPA behavior, history, metrics |
| Deployment replicas tugged back and forth | GitOps/manual scale/HPA conflict | Managed fields, operator/git state |
| Multi-metric HPA fails to scale down | One metric failing or another metric demands more Pods | `describe hpa`, adapters |
| Load spikes faster than HPA | Metrics sampling + Pod cold-start lag | End-to-end timeline |

### 11.11. Do Not Start a Runbook by Changing Cluster Flags

Flags like `--horizontal-pod-autoscaler-sync-period`, `--horizontal-pod-autoscaler-cpu-initialization-period`, or default stabilization are **shared control-plane configuration**. Changing them cluster-wide impacts every HPA, the metrics pipeline, and API server load.

A safer order:

1. Gather real HPA/Deployment/Pod/metric evidence.
2. Adjust requests, probes, workload metrics, or HPA `behavior` for an **owned application** if needed.
3. Test in staging under controlled traffic.
4. If global controller flags still appear necessary, let the platform team evaluate multi-namespace/HPA impact, change windows, and rollback.

Never log into a control-plane node via CLI to tweak sync period for a single lab.

## 12. HPA in Production: Choosing Metrics, Cost, and Guardrails

### 12.1. CPU Is Not the Right Metric for Every System

For CPU-bound compute APIs, CPU utilization is often helpful. For I/O-bound servers, queue consumers, or web apps waiting on databases, CPU can stay low even as request latency climbs. CPU-based HPA will **fail to respond appropriately** to non-CPU bottlenecks.

| Workload | Potentially Useful Metrics | Caveat |
| --- | --- | --- |
| CPU-bound HTTP service | CPU utilization, CPU throttling | Requests must be sized properly |
| Queue workers | Queue depth/age, lag, throughput | Metric adapter/event scaler must be reliable |
| Concurrency-limited API | In-flight requests/connections | Requires per-replica measurement and balanced traffic |
| Memory-bound service | Memory working set/utilization | Memory rarely drops immediately after load falls |
| Batch processing | Queued work items, age, worker capacity | Do not scale past external rate limits |
| DB-bound Web API | Latency/queue/DB saturation | Adding Pods can overload the DB further |

HPA supports **Resource**, **ContainerResource**, **Pods**, **Object**, or **External** metrics in `autoscaling/v2` depending on cluster support. Metrics beyond CPU/memory require a custom/external metrics API adapter; simply naming a new metric in YAML does not make data appear automatically.

### 12.2. Average RPS Hides Burstiness

Suppose average load is 100 RPS/minute, yet the first 10 seconds receive 500 RPS before dropping near 0. HPA reading averaged CPU/metric windows may miss scaling in time for the burst. Check:

- Burst peak and duration, not minute averages alone.
- Queue buffering and backpressure.
- Baseline replicas sufficient to absorb the tail.
- Autoscaler driven by metrics closer to actual demand with adequate throughput visibility.
- Routing/load balancing behavior once new Pods become Ready.

**MinReplicas and startup optimization are typically the first line of defense for short spikes**, whereas HPA excels on sustained load increases.

### 12.3. Cap Upper Bounds by Downstream Capacity

If each Pod opens 20 DB connections and the DB caps at 200 total connections, `maxReplicas=20` can open up to 400 app connections (not counting sidecars/jobs), **exceeding DB capacity**. Do this instead:

- Bound connection pools per replica.
- Use a connection proxy/pooler when appropriate.
- Set `maxReplicas` from workload capacity tests, DB pool limits, and external API budgets.
- Enforce rate limiting/backpressure for requests beyond capacity.
- Monitor downstream saturation before raising max.

HPA cannot protect the overall system from overload when the weakest dependency cannot scale.

### 12.4. MinReplicas for Availability and Locality

Setting min=3 while the scheduler places all three Pods on the same node may fail node-failure resilience goals. Use:

- Pod topology spread constraints across nodes/zones as appropriate.
- Pod anti-affinity or scheduling policies aligned with availability goals.
- PodDisruptionBudgets to restrict voluntary disruptions.
- Properly tuned readiness/liveness/startup probes.
- Sufficient node capacity, requests/quotas, and database/cache fault tolerance.

**Min replicas is one input to HA design**, not a substitute for topology.

### 12.5. Autoscaling and Stateful Workloads

A StatefulSet can be scaled by HPA if metrics and scale target make sense, yet adding replicas does not automatically scale stateful database throughput. Evaluate:

- Does each replica get its own PVC or share a PVC?
- Can the StorageClass/CSI provision additional volumes fast enough?
- How long does a new replica take to bootstrap/restore/catch up replication?
- Could scale-down break quorum/leader election or lose data?
- Is application-level membership reconfiguration safe?

**Do not scale a database cluster via default CPU HPA** unless the application has safe membership, retention, leader, and quorum automation. HPA does not replace a database operator.

### 12.6. HPA, GitOps, and `spec.replicas` Ownership

A common GitOps pitfall:

~~~text
Git manifest Deployment.spec.replicas = 2
HPA scales Deployment up to 6
GitOps sync resets replicas back to 2
Next HPA cycle scales back up to 6
→ churn, request errors, confusion
~~~

Ownership design:

- HPA owns dynamic replica count via Scale.
- Deployment manifest defines Pod template/strategy/resources; avoid deployment tools continuously forcing a static replica count.
- If your GitOps tool supports ignoring differences or field management, configure it properly for `spec.replicas` with clear ownership policy.
- Version HPA YAML changes (min/max/target) through PRs with review and rollback.
- Ensure no two HPAs share the same target.

Not every GitOps tool conflicts automatically: behavior depends on field management, server-side apply, and diff/sync settings. **Observe actual cluster state** before drawing conclusions.

### 12.7. How Cluster Autoscaler Interacts with HPA

~~~text
CPU ↑ → HPA desired ↑ → Pods Pending due to insufficient CPU
       → node autoscaler may expand node pool
       → Pods scheduled → start/Ready
~~~

Without a node autoscaler, HPA still raises desired and Pods remain Pending. With one:

- A node pool/instance shape compatible with Pod requests must exist.
- Cloud quotas, node pool max bounds, or budget limits may block scaling.
- Taints/affinity/PVC topology may stop Pods from using new nodes.
- DaemonSets/CNI/CSI starting on new nodes also consume resources.
- Node scale-down has its own stabilization logic, independent of HPA scale-down.

Adding nodes will not fix long app startup or database saturation. Keep capacity headroom matching SLOs if node provisioner response is slow.

### 12.8. Setting Meaningful Autoscaling SLOs

An internal SLO might state:

> After sustained load exceeds threshold for at least N seconds under healthy Metrics API and node capacity, the app reaches X% of target Available replicas and p95 latency below Y ms within Z seconds.

Values for N/X/Y/Z **must be established by your team from load-test data**; Kubernetes provides no universal SLO across all apps. Also record:

- Baseline conditions and traffic pattern.
- HPA current/desired timeline.
- Creation/scheduling/Ready/Available timestamps of new Pods.
- Node provisioning lag and resource metric latency.
- Error budget and downstream health.

Some teams choose **scheduled pre-scaling** ahead of campaigns/flash sales instead of waiting for CPU metrics to rise.

## 13. Case Study: HPA Increases Replicas Yet Checkout Still Times Out

### 13.1. Context

A checkout app initially runs two Pods. Container resources:

~~~yaml
resources:
  requests:
    cpu: 150m
    memory: 128Mi
  limits:
    cpu: "1"
    memory: 512Mi
~~~

HPA:

~~~yaml
minReplicas: 2
maxReplicas: 6
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 65
~~~

During a promotional campaign, traffic jumps roughly fivefold. Before the spike, average CPU sat around 30% of requests.

### 13.2. Hypothetical Timeline

| Milestone | Observation | Key Takeaway |
| --- | --- | --- |
| T0 | Traffic spikes sharply | App has no added capacity yet |
| T+10s | CPU on both Pods high, p95 rises | Existing Pods saturating |
| T+25s | Metrics report CPU ~160% of requests | Scaling signal now visible |
| T+40s | HPA desired rises from 2 to 5 | HPA acted, though 5 Pods are not Ready yet |
| T+45s | ReplicaSet creates Pods, two Pending | Current nodes lack capacity |
| T+70s | Node provisioner requests new nodes | Infrastructure begins expanding |
| T+110s | New Pods scheduled | Image pull/startup begins |
| T+150s | Some new Pods become Ready | New capacity arrives partially |
| T+170s | HPA desired reaches 6 (max) | HPA hits upper bound |
| T+200s | p95 stays high, DB connections overloaded | Downstream bottleneck |

These numbers are **purely illustrative of diagnostic reasoning**, not a default Kubernetes timeline.

### 13.3. Incomplete Diagnosis

Proposing "just raise `maxReplicas` from 6 to 30" overlooks:

- HPA scaled desired at T+40, yet node/scheduler/startup took over 100s longer.
- Adding more Pods can lengthen scheduler queues and node costs.
- The database is already overloaded; more Pods open more connections and trigger retry storms.
- Lenient readiness probes let un-warmed Pods take traffic and spike 5xx errors.

### 13.4. Separating Root Causes

~~~text
T0 spike
  │
  ├─ Metric sampling: up to ~T+25
  ├─ HPA reconcile / Scale: up to ~T+40
  ├─ Scheduler / node capacity: up to ~T+110
  ├─ App startup / readiness: up to ~T+150
  └─ DB saturation: persists even after Pods are added
~~~

Five distinct bottlenecks cannot be fixed with one HPA field.

### 13.5. Improvement Plan

**Burst handling:**

- Maintain a reasonable `minReplicas` based on peak load tests; pre-scale ahead of scheduled campaigns.
- Queue/backpressure/rate limits to avoid slamming the DB all at once.
- Track p95/p99 and error budgets during capacity-deficit windows.

**HPA and metrics:**

- Check Metrics API latency and CPU requests; verify no missing metrics.
- Tune `behavior.scaleUp` appropriately so it does not throttle scale-up excessively.
- For I/O-bound workloads, consider custom concurrency/queue metrics where supported by adapters.

**Infrastructure:**

- Reserve node headroom or tune node autoscalers/provisioners for SLO targets.
- Optimize image size, startup, readiness, warm-up, and dependency connections.
- Avoid affinity/topology rules that become unsatisfiable at scale.

**Downstream:**

- Cap connection pools per replica and introduce poolers where appropriate.
- Profile DB queries/locks and tune concurrency.
- Add caching/batching consistent with data freshness rules.
- Put circuit breakers in place to stop cascading failures.

### 13.6. Choosing Max Based on Evidence

Suppose load testing shows:

~~~text
One Pod handles ~80 RPS steadily on the sample workload
DB tolerates ~500 RPS before latency spikes sharply
Normal operating goal is ≤80% of DB capacity
~~~

You cannot simply compute `maxReplicas = ceil(500/80)` and call it done. Factor in request mix, CPU limits/throttling, DB connection pools, concurrency, zone/node failures, traffic burstiness, and Pod time-to-Ready.

**Replica limits must come from capacity tests tied to SLOs and dependencies**, not average RPS division alone.

### 13.7. Post-Fix Validation Criteria

A retest should confirm:

- Timestamps for spike onset, metric update, and HPA desired change.
- New Pod creation, scheduling, Ready state, and traffic serving.
- Whether HPA hits min/max and why.
- Whether Pending Pods or DB saturation remain.
- p95/p99 latency, 5xx, retry rate, throughput, and queue age.
- Stable scale-down without flapping and acceptable cost.

**Successfully increasing replicas alone is not enough to declare autoscaling restored SLOs.**

## 14. Misconceptions to Avoid

**"minReplicas=3 ensures three Pods are always Ready."** False. Min is the lower bound on HPA desired, not a guarantee of scheduling/readiness.

**"maxReplicas=10 means Kubernetes can always provision 10 Pods."** False. Nodes, quotas, storage, and admission still constrain capacity.

**"maxReplicas=10 means Pod objects can never exceed 10."** False. Deployment RollingUpdate may use `maxSurge`.

**"A 15s HPA cycle means spikes recover in 15s."** False. Metrics lag, scheduling, startup, and endpoint propagation all add time.

**"HPA directly creates Pods and provisions nodes."** False. HPA updates Scale; Deployment/ReplicaSet and Node Autoscaler operate at separate layers.

**"CPU target 60% means 60% of CPU limit or whole node."** False. HPA CPU utilization is measured against CPU requests.

**"CPU utilization cannot exceed 100%."** False. CPU usage can exceed requests whenever spare capacity and limits allow.

**"If ceil yields 6, HPA always scales to 6."** False. Tolerance, missing metrics, and behavior can alter the outcome.

**"Without Metrics API, CPU HPA still scales normally."** False. Valid metrics are required.

**"Once metrics update, new Pods are immediately Ready."** False. Scale decisions and capacity readiness occur at separate times.

**"StabilizationWindowSeconds is an exact delay timer per scale action."** False. It evaluates recommendation history, not a simple sleep timer.

**"periodSeconds=60 means HPA only runs once per minute."** False. It caps scaling rate over the window, distinct from the sync period.

**"selectPolicy Max is always better because it is faster."** False. It can drive excessive cost and downstream overload.

**"HPA not scaling down definitely means a bug."** False. It may be at min, within stabilization, missing metrics, or held up by a second metric.

**"Two metrics are averaged to get the replica count."** False. Normally the highest recommendation wins.

**"Deployment Available=3 when HPA desired=8 means HPA miscalculated."** False. Pod creation/scheduling/startup may simply be lagging behind.

**"Scaling replicas increases throughput linearly."** False. CPU throttling, DB locks, shared storage, and networking can bottleneck.

**"Standard CPU HPA scales from 0 just from incoming HTTP requests."** False in standard setups; requires supported scale-from-zero scalers/signals.

**"GitOps and HPA can both enforce replicas without ownership coordination."** False. Conflicts cause continuous scale up/down tug-of-war.

**"Setting max=100 always protects against spikes."** False. It can exhaust budgets, quotas, and DB connection limits.

**"Once a Pod is Ready, traffic balances evenly right away."** False. Endpoint propagation, keep-alive, gateways, and sticky sessions still play a role.

**"Checking `kubectl get hpa` alone suffices to measure time-to-capacity."** False. You need metrics, Scale, Pod scheduling, readiness, and request outcomes.

## 15. Self-Check Exercises with Suggested Answers

### Exercise 1 — minReplicas and Ready

An HPA sets `minReplicas: 3`. Deployment shows 3 desired but only 1 Available. Is Kubernetes violating minReplicas?

**Suggested answer:** Not necessarily. Min=3 bounds **HPA's desired target**, without guaranteeing 3 Ready/Available Pods. Inspect Pod status, scheduler, readiness, container startup, and node capacity.

### Exercise 2 — maxReplicas Clamping Recommendations

HPA currently has 4 replicas, average CPU is 150% of requests, target=60%, min=2, max=6. Calculate the raw recommendation and bounded result.

**Suggested answer:** `ceil(4×150/60)=10`; capped by max to **6**. In practice, tolerance/behavior/metric completeness still affect the final outcome.

### Exercise 3 — minReplicas Clamping Scale-Down

HPA has 6 replicas, CPU=10%, target=60%, min=2, max=10. What is the lowest replica count HPA can request?

**Suggested answer:** Raw `ceil(6×10/60)=1`; min=2 keeps it **no lower than 2**. Stabilization/rate limits may still hold 6 or step down gradually.

### Exercise 4 — CPU Requests and Utilization

A container requests `cpu: 100m`, limit `cpu: 400m`, and actually uses `250m` on average. Roughly what is HPA CPU Utilization?

**Suggested answer:** `250/100×100%=250%`, not 62.5% of the CPU limit. Values above 100% are valid whenever usage exceeds request.

### Exercise 5 — Target and CPU Limit

HPA CPU target is 60%, container request is 50m and limit is 200m. What usage corresponds to 60% of request?

**Suggested answer:** About **30m CPU**, not 120m. This is why requests must be chosen via capacity profiling.

### Exercise 6 — Tolerance

Currently at 5 replicas, CPU=61%, target=60%. Raw ceil yields 6. With roughly 10% tolerance, will HPA normally change to 6?

**Suggested answer:** Usually **no**, because the ratio `61/60≈1.017` is too small a deviation. Exact tolerance depends on cluster config/version.

### Exercise 7 — Slight Downward Ratio

HPA CPU=58%, target=60%, currently 4 replicas. Should it scale down to 3 by default just because the metric is under target?

**Suggested answer:** No. A ~3.3% difference typically sits inside tolerance; stabilization and scaling policies may also hold replicas steady.

### Exercise 8 — Multiple Metrics

HPA CPU recommends 4, memory recommends 7, custom metric recommends 5 replicas. If all three metrics are valid, what is the preliminary recommendation?

**Suggested answer:** **7**, because HPA typically picks the largest recommendation before applying min/max and behavior—not the average 5.33.

### Exercise 9 — One Metric Failing

CPU metric recommends scaling down from 6 to 3, while a custom metric errors out. Will HPA definitely scale down to 3?

**Suggested answer:** No. HPA behaves conservatively when a metric is unavailable, notably skipping scale-down if the failing metric might require more Pods. Check `describe hpa`/conditions.

### Exercise 10 — HPA Sync Is Not an SLO

A cluster uses a 15s HPA sync period, and new Pods take 45s from creation to Ready. Can you commit to absorbing spikes within 15s?

**Suggested answer:** No. Metric sampling, controller phase alignment, Scale updates, scheduling, startup, readiness, endpoints, and node capacity add further delay.

### Exercise 11 — Metric Sampling Phase Mismatch

Metrics scrape roughly every 15s and HPA reconciles roughly every 15s. A spike starts right after a scrape. Could the next HPA cycle still see the old metric?

**Suggested answer:** Yes, because the two schedules are unsynchronized and metrics involve caching/windows. Do not treat `15+15=30` as a hard guarantee either.

### Exercise 12 — periodSeconds vs. Sync Period

Does policy `type: Pods, value: 1, periodSeconds: 60` mean HPA runs only once every 60s?

**Suggested answer:** No. It is a **rate policy** capping replica changes over the period, separate from HPA reconcile frequency.

### Exercise 13 — selectPolicy Max

HPA currently has 4 replicas. ScaleUp sets `Pods: 2/60s` and `Percent: 100/60s` with `selectPolicy: Max`. Which policy permits the higher maximum increase?

**Suggested answer:** `Percent 100%` permits up to ~4 added Pods within the period from 4 replicas, larger than Pods=2. Still, max bounds, stabilization, and prior scale events can constrain the actual change.

### Exercise 14 — selectPolicy Min

With the same two policies from Exercise 13 but `selectPolicy: Min`, what is the maximum increase under the stricter policy?

**Suggested answer:** `Pods=2` per 60s is the more restrictive policy at 4 replicas; that does not mean HPA will automatically add all 2.

### Exercise 15 — Scale-Down Stabilization

CPU just fell, raw recommendation drops from 8 to 3, scaleDown stabilization is 300s. Should you expect an immediate drop to 3?

**Suggested answer:** No. Higher historical recommendations can hold Pod counts across the window. Rate limits and metric refreshes also apply afterward.

### Exercise 16 — ScaleDown Policies

ScaleDown permits reducing by at most 1 Pod/60s, HPA currently holds 6 replicas, and metrics want 2. Can it drop straight 6→2 in one cycle?

**Suggested answer:** Under this enforced policy, **no**; it must step down according to the rate cap alongside stabilization and reconciles.

### Exercise 17 — Hitting Max

`maxReplicas=5`, HPA desired=5, CPU target 60%, actual CPU continuously 180%. What should you inspect before raising max?

**Suggested answer:** Node/quota capacity, CPU throttling, request latency, DB/queue/shared storage bottlenecks, cost, and `ScalingLimited`. If downstream is saturated, more Pods can make things worse.

### Exercise 18 — HPA Desired Differs from Available

HPA desired=8, Deployment spec=8, yet Available=3 and 5 Pods are Pending. Has HPA "failed to scale"?

**Suggested answer:** HPA likely updated Scale properly. The bottleneck lies in scheduling/creation/readiness; inspect Pending Events, quotas, nodes, affinity, PVCs, and node autoscaling.

### Exercise 19 — Surge During Updates

HPA `maxReplicas=8`. During a RollingUpdate, the Deployment uses `maxSurge: 25%`. Could you temporarily observe more than 8 Pod objects?

**Suggested answer:** Yes, because surge belongs to Deployment rollout mechanics; HPA max bounds the desired replica target, not a strict ceiling on transient Pod objects.

### Exercise 20 — Startup CPU and Readiness

A starting JVM consumes very high CPU for 90s before becoming Ready. Should all that CPU be treated as rising production traffic?

**Suggested answer:** No. HPA handles readiness/startup CPU using configured windows; configure proper `startupProbe`/readiness and inspect metrics by Pod age to prevent startup storms.

### Exercise 21 — Memory Not Dropping

Traffic drops, CPU is low, yet memory working set stays high and HPA watches both CPU and memory. Might HPA keep many replicas?

**Suggested answer:** Yes. The memory metric may still demand more Pods; multi-metric HPA chooses the highest recommendation. Understand heap/caching and metric selection.

### Exercise 22 — Metrics API Unavailable

`kubectl top pods` reports Metrics API not available and HPA shows `TARGETS=<unknown>`. Will changing `maxReplicas: 5` to 20 fix this?

**Suggested answer:** No. You must address Metrics API/metrics-server/adapter health, permissions, kubelet scraping, and CPU requests through proper administrative channels.

### Exercise 23 — Sidecar Missing CPU Requests

A Deployment's app container has full CPU requests, while a sidecar omits `requests.cpu`. HPA CPU Utilization behaves unexpectedly. What should you inspect?

**Suggested answer:** Check requests across all containers in the Pod and how Resource CPU HPA evaluates them—do not inspect only the app container. Fix rendered deployment manifests and avoid tiny requests.

### Exercise 24 — No Node Autoscaler Present

HPA increases from 2 to 6, new Pods stay Pending due to insufficient nodes, and the cluster lacks a node autoscaler. Should you shorten HPA sync from 15s→5s?

**Suggested answer:** That will not solve missing nodes. You need capacity planning, valid node provisioning, quotas/node pools, and scheduling fixes; faster HPA sync only submits requests sooner.

### Exercise 25 — GitOps Conflict

GitOps applies `Deployment.spec.replicas=2` on every sync, while HPA wants 6. What happens?

**Suggested answer:** Replicas/Pods get pulled down and pushed back up repeatedly, causing churn. Establish clear ownership over `spec.replicas` so two controllers do not fight continuously.

### Exercise 26 — Scale to Zero

A standard CPU HPA sets min=0 with zero Pods running. Will incoming HTTP traffic to the Service make HPA scale up?

**Suggested answer:** No. Non-existent Pods emit no CPU metrics to trigger scale-up; you need supported scale-from-zero/event metrics/scalers for that cluster.

### Exercise 27 — Choosing Metrics for Queue Consumers

Workers spend most time waiting on I/O with CPU=20% while queue age climbs. Should you rely solely on a 60% CPU HPA target?

**Suggested answer:** Probably not suitable. Queue depth/age or concurrency via an adapter/event-based scaler works better; still cap max according to downstream throughput.

### Exercise 28 — Short Traffic Spikes

Traffic spikes for 5s then drops. HPA does not scale. Is that definitely a bug?

**Suggested answer:** No. The burst may finish before metrics/HPA observe a sustained signal. Use `minReplicas` headroom, queues, rate limits, or pre-scaling if SLOs demand it.

### Exercise 29 — Ready Pods Do Not Guarantee Higher Throughput

A Deployment scales from 2 to 5 Pods and all are Ready, yet p95 latency worsens. Name three possible causes.

**Suggested answer:** DB connection pool/lock saturation, CPU throttling, sticky sessions/endpoint imbalance, cache cold starts, network/storage I/O, or gateway bottlenecks. Measure SLOs and dependencies, not just Pod counts.

### Exercise 30 — End-to-End Latency Accounting

Spike hits at T0; metrics reflect it at T+17s, HPA desired changes at T+32s, Pods created at T+34s, scheduled at T+45s, Ready at T+78s, and real requests reach new Pods at T+82s. Can you report "autoscaling completed in 32s"?

**Suggested answer:** You can report **Scale decision latency** around 32s, whereas **time-to-useful-capacity** is around **82s** in this example. Pick the metric matching your SLO definition.

### Exercise 31 — Pods Stay Elevated After Load Ends

Loadgen stops at minute 3, yet HPA keeps 5 replicas until minute 5 before dropping to 4. Could this be normal?

**Suggested answer:** Yes, due to metric windows, scaleDown stabilization, and rate policies. Inspect HPA behavior, actual `currentMetrics`, and scale events rather than force-deleting Pods.

### Exercise 32 — min/max Bounds and Cost

Operations sets min=1 to save money, yet cold startup takes 90s and one Pod handles only 50 RPS; frequent peaks hit 200 RPS for 20s. Which adjustment should be prioritized first?

**Suggested answer:** Evaluate increasing `minReplicas`/headroom, event-based pre-scaling, queues/backpressure, faster startup, and capacity testing. Simply tuning HPA sync will not absorb a 20s burst.

### Exercise 33 — HPA Status Is Not an SLO

A dashboard shows HPA desired=current=8, `ScalingActive=True`, `ScalingLimited=False`. Can you conclude HTTP 5xx rate is zero?

**Suggested answer:** No. Those statuses only reflect the autoscaler, not correctness, latency, or DB/backend errors. You need request metrics, tracing, and app health checks.

### Exercise 34 — Node Autoscaling and Max Replicas

HPA has max=12, the node pool can add at most two more nodes, and Pod requests do not fit the node shape. Will raising HPA max to 20 make scaling succeed?

**Suggested answer:** No. You must address capacity/node shapes/taints/affinity/requests or architecture so Pods can schedule. Higher max does not conjure compatible nodes.

### Exercise 35 — Who Owns Controller Flags

You want to cut `--horizontal-pod-autoscaler-sync-period` from 15s down to 5s for just one app. Should you edit production `kube-controller-manager` flags?

**Suggested answer:** Not as a first step. That is shared control-plane configuration. First pinpoint metric/startup/scheduler bottlenecks and tune HPA behavior/app settings within your scope; if global changes are truly needed, go through platform review and change control.

## 16. Pre-Production HPA Checklist

### 16.1. Metric and Scale Target Selection

- [ ] Target Deployment/StatefulSet has accurate name, namespace, and Scale subresource support.
- [ ] Only **one HPA** owns the target, with no other controller overwriting replicas continuously.
- [ ] Metrics API/adapter is healthy and has appropriate permissions/capacity.
- [ ] CPU/memory/custom metrics correlate strongly enough with app throughput/latency.
- [ ] CPU utilization relies on **appropriate requests**; sidecars do not omit CPU requests.
- [ ] Metric window, sample age, and missing-metrics behavior are understood.
- [ ] Tested behavior when startup CPU is high while Pods are not yet Ready.
- [ ] Avoid inferring queue depth or DB latency directly from CPU on I/O-bound workloads.
- [ ] With multiple metrics, understand max-recommendation selection and error behavior on scale-down.

### 16.2. Setting minReplicas and maxReplicas

- [ ] `minReplicas` is derived from baseline load, spike duration, cold-start time, and availability SLOs.
- [ ] `minReplicas` is not misinterpreted as guaranteed Ready/Available Pods.
- [ ] Topology spread/anti-affinity, capacity, and PodDisruptionBudgets are configured when HA requires them.
- [ ] `maxReplicas` is grounded in capacity tests, quotas/budgets, and downstream tolerance.
- [ ] `maxReplicas` does not recklessly exceed node pool, StorageClass, or DB connection limits.
- [ ] Alerts exist when HPA stays pinned at max alongside saturation/latency.
- [ ] Understood that `maxSurge` during rolling updates can temporarily push Pod objects past HPA desired.
- [ ] If scale-to-zero is desired, use a supported mechanism rather than merely setting min=0.

### 16.3. Behavior and Expected Latency

- [ ] Distinguished HPA sync period from metric sampling, rate-policy periods, and startup time.
- [ ] `scaleUp` is fast enough for SLOs without overloading DBs/APIs.
- [ ] `scaleDown.stabilizationWindowSeconds` curbs flapping/churn for your traffic shape.
- [ ] `selectPolicy`/`policies` are understood accurately: Max/Min pick among rate policies, not replica bounds.
- [ ] Measured HPA time-to-decision and Pod time-to-Ready separately.
- [ ] Measured actual requests reaching new endpoints, not just HPA desiredReplicas.
- [ ] Put pre-scaling/queues/backpressure in place for spikes shorter than the feedback loop.
- [ ] Avoid altering `kube-controller-manager` global flags without platform review.

### 16.4. Verifying Scheduling and Application Readiness

- [ ] Deployment container CPU/memory requests are backed by load testing.
- [ ] Node pool has headroom or node autoscaler/provisioner latency has been evaluated.
- [ ] No unsatisfiable node affinity/taints/topology constraints block large scale-outs.
- [ ] Image pulls, init containers, CSI mounts, and secrets are verified.
- [ ] `startupProbe`, `readinessProbe`, and graceful termination match real lifecycle timing.
- [ ] Service/EndpointSlice/Ingress routing spreads traffic to newly Ready Pods.
- [ ] App does not overwhelm DB connections, and cache/storage/network do not bottleneck.
- [ ] For stateful workloads, scale-down preserves quorum and protects PVCs/data.

### 16.5. Observability and Rollback

- [ ] Monitor `HPA.status.currentReplicas`, `desiredReplicas`, `currentMetrics`, and conditions.
- [ ] Monitor Deployment `spec.replicas`, `readyReplicas`, and `availableReplicas`.
- [ ] Monitor Pending Pods, restarts, startup/readiness latency, and node capacity.
- [ ] Monitor p95/p99 latency, 4xx/5xx, retries, queue age, and DB saturation.
- [ ] Dashboards/alerts cover Metrics API failures or HPA inability to scale the target.
- [ ] Before/after HPA changes compare both performance and cost.
- [ ] PRs, owners, and rollback procedures cover HPA thresholds and behavior.
- [ ] GitOps and HPA do not fight over replica ownership.
- [ ] Never log metric payloads or app requests containing PII/tokens publicly.

## 17. Summary Table: Understanding Each Time and Count Bound

| Property/Concept | Effect | What **Not** to Infer |
| --- | --- | --- |
| `minReplicas` | Lower bound on HPA desired replicas | Always having min Pods Ready |
| `maxReplicas` | Upper bound on HPA desired replicas | Nodes always suffice or no surge Pods |
| `currentReplicas` | Replicas HPA reads from target | Count of truly Available Pods |
| `desiredReplicas` | HPA target after math/behavior | Throughput has increased |
| `target.averageUtilization` | CPU/memory target relative to eligible requests | % of CPU limit/node |
| **Tolerance** | Avoids scaling on small metric ratio shifts | HPA computes exact ceil and always applies it |
| **HPA sync period** | Controller reconcile cadence | Maximum time from spike to Ready |
| **Metrics sampling/window** | Signal freshness and granularity | Instantaneous metric reflecting every request |
| **Scaling policies** | Caps rate of replica change | Number of times controller runs |
| **Stabilization window** | Selects from historical recommendations to curb flapping | Fixed sleep equal to that many seconds |
| **Startup/readiness** | When a Pod can genuinely take workload | Pod Running means app is serving properly |
| **Node autoscaling** | Supplies capacity for Pending Pods when eligible | Nodes appear instantaneously once HPA asks |
| **Endpoint propagation** | Service/gateway receives new backend state | Old connections rebalance evenly on their own |

### 17.1. Key Formula and Decision Chain

For one valid metric, preliminary recommendation:

\[
r_{\text{raw}}=
\left\lceil r_{\text{current}}\cdot
\frac{m_{\text{current}}}{m_{\text{target}}}\right\rceil.
\]

Afterward, HPA evaluates:

~~~text
Are input metrics valid?
     ↓
Does metric ratio exceed tolerance?
     ↓
Do missing/unready Pods alter calculation direction?
     ↓
If multiple metrics: highest recommendation & failing metrics?
     ↓
Clamp to minReplicas/maxReplicas
     ↓
Stabilization recommendations / scaling rate policies
     ↓
Can Scale target be updated?
     ↓
Deployment creates Pods, Scheduler places on nodes, Kubelet starts containers
     ↓
Pods become Ready and EndpointSlice/Service updates
     ↓
Did real request throughput/latency improve?
~~~

**Do not use a single division to prove HPA will immediately change replicas.**

### 17.2. Time-to-Capacity Measurement Method

Keep a timestamp log for each scale event:

~~~text
T0       = load starts changing
Tmetric  = updated metric reflects load shift
Thpa     = HPA desiredReplicas changes
Tcreated = new Pod created
Tsched   = Pod assigned to node
Tready   = Pod reaches Ready
Tserve   = real requests reach new Pod, SLO stabilizes
~~~

Compute:

\[
\Delta_{\text{decision}}=T_{\text{hpa}}-T_0,
\quad
\Delta_{\text{usable}}=T_{\text{serve}}-T_0.
\]

If `Δdecision` is small while `Δusable` is large, focus on scheduling/startup/readiness/endpoints. If `Δdecision` is large, focus on metric sampling, HPA sync, tolerance, adapters, or the Scale API. If both are small yet SLOs remain poor, investigate downstream capacity, workload saturation, and traffic distribution.

### 17.3. Conclusion

**`minReplicas` and `maxReplicas` are the two bounds on HPA's desired replica decision**, not fixed guarantees on Ready Pods, throughput, or total cost. HPA derives demand from metric ratios and bounds, while tolerance, missing/unready Pods, stabilization windows, and rate policies make real-world behavior much more conservative than instantaneous arithmetic.

**The HPA cycle is only one short segment of total response time.** Between a traffic spike and usable capacity sit metric sampling, reconciles, Scale updates, Deployment/ReplicaSet, scheduling, node provisioning, image pulls, startup/readiness, and endpoint routing. To operate safely, choose min from **headroom/SLO**, max from **capacity/cost/downstream**, behavior from **traffic patterns**, and measure **time-to-useful-capacity** plus request outcomes rather than counting replicas alone.

When applying Kubernetes along desired-state principles, solid autoscaling is coordination among HPA, Metrics API, workload controllers, scheduler, node autoscaler, networking/Service, storage, RBAC, and readiness. When HPA increases replicas properly yet checkout still times out, treat it as a prompt to analyze the **entire orchestration chain** before tweaking thresholds or scaling harder. Understanding min/max bounds, control loops, and response latency lets you design systems that recover cleanly under load while avoiding downstream overload, unsafe changes, and unnecessary cost.
