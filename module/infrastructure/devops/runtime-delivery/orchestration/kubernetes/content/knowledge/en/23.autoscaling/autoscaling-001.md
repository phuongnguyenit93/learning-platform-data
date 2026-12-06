# Distinguishing Scaling Pod Count, Pod Resources, and Node Count

> **Chapter:** Autoscaling  
> **Context:** Kubernetes operates on desired state: controllers create and maintain Pods, the scheduler decides which node a Pod runs on, kubelet executes containers, and underlying infrastructure provides CPU/RAM/storage/network capacity for nodes. When load shifts, there are at least **three distinct ways to scale**: increasing **Pod replica count**, adjusting **CPU/RAM per Pod**, or increasing **cluster node count**. They solve three separate problems, can complement one another, and do not substitute for each other. Effective autoscaling requires metrics, resource requests, scheduling capacity, application readiness to receive load, and operational guardrails.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **horizontal scaling (Pod scale-out/in)**, **vertical scaling (Pod resource scale-up/down)**, and **cluster/node autoscaling (adding/removing nodes)**.
2. Identify common controllers: **HPA**, **VPA** (add-on if installed), **Cluster Autoscaler**, and node-provisioning/autoscaling implementations such as **Karpenter** or managed platform node autoscaling.
3. Explain when to add more Pods, when to raise CPU/RAM requests/limits, and when new nodes are actually needed.
4. Describe the relationships among the Metrics API, metrics-server, custom/external metrics adapters, HPA, VPA, the scheduler, and node autoscalers.
5. Understand **requests** as scheduling guarantees and **limits** as runtime constraints; compute HPA CPU utilization against requests rather than CPU limits.
6. Use the HPA formula to estimate replicas from target utilization, and distinguish instantaneous metrics from averages, delayed reconciliation, and stabilization.
7. Separate **scaling out Pods** from **new Pods actually getting scheduled and becoming Ready**.
8. Separate **VPA recommendations** from **live resource changes**, and understand Pod recreation vs. in-place resize depending on version/support.
9. Explain why node autoscalers typically react to **Pods that the scheduler cannot place due to insufficient capacity or feasible constraints**, not simply "high node CPU usage."
10. Analyze HPA/VPA conflicts, PodDisruptionBudgets, topology spread, affinity, quotas, nodepool taints, cost, and scheduling bottlenecks.
11. Practice creating a Deployment + `autoscaling/v2` HPA, using `kubectl top`, `describe hpa`, `get events`, and generating bounded load inside a lab namespace.
12. Inspect VPA and node autoscalers **read-only** if add-ons/providers exist, without altering nodepools on shared clusters.
13. Design autoscaling around latency/SLOs, capacity tests, and rollback/monitoring plans rather than a single CPU threshold alone.
14. Diagnose issues such as HPA `<unknown>`, `FailedGetResourceMetric`, Pending Pods, `Insufficient cpu`, VPA repeatedly evicting Pods, and nodepools failing to expand.
15. Choose tailored strategies for stateless apps, stateful workloads, Jobs, message consumers, and slow-starting applications.

---

## 1. Three Scaling Axes: Three Different Questions

Suppose an API service receives more requests than usual. Three distinct responses exist:

| Problem to Solve | Action | What Changes | Mechanism Family |
| --- | --- | --- | --- |
| **One Pod cannot keep up; can multiple parallel copies run?** | Increase `replicas` from 3 to 6 | **Pod count** | Horizontal Pod Autoscaler (HPA), scale controllers |
| **Each Pod lacks CPU/RAM or has misconfigured requests?** | Adjust `requests`/`limits` from 100m/128Mi to 300m/256Mi | **Resources per Pod/container** | Vertical Pod Autoscaler (VPA), resource tuning |
| **Existing nodes lack room to host the Pods that need to run?** | Add one or more VMs/worker nodes | **Node count/shape** | Cluster Autoscaler, node provisioning, managed autoscalers |

Relationship diagram:

```mermaid
flowchart TB
    LOAD["Rising load / backlog / latency"] --> DECIDE{"Where is the bottleneck?"}
    DECIDE -->|"Need more parallel workers"| HPA["HPA: raise Deployment replicas"]
    DECIDE -->|"Each Pod needs more CPU/RAM"| VPA["VPA/rightsizing: change per-container resources"]
    DECIDE -->|"Not enough room to schedule Pods"| NA["Node autoscaler: expand node capacity"]
    HPA --> PODS["New Pods created"]
    VPA --> RES["Pod/container resource requests/limits change per supported mechanism"]
    PODS --> SCHED{"Can scheduler place Pods?"}
    RES --> SCHED
    SCHED -->|"Yes"| READY["Pods start + Ready + serve load"]
    SCHED -->|"No, due to expandable capacity shortage"| NA
    NA --> JOIN["New node joins & becomes Ready"]
    JOIN --> SCHED
```

**No single mechanism is inherently "superior" to the others.** One cluster might run HPA without VPA, or a node autoscaler without HPA; all three can also run together if configured to avoid fighting over control.

### 1.1. Scale Out/In — Changing Replica Count

```text
Deployment web:
  replicas=3
    Pod web-a 100m CPU request, 128Mi memory request
    Pod web-b 100m CPU request, 128Mi memory request
    Pod web-c 100m CPU request, 128Mi memory request

HPA scale out:
  replicas=6
    six Pods, each still requesting 100m CPU, 128Mi memory
```

Increasing replicas does not multiply CPU for **one** Pod. Total app CPU requests climb from 300m to 600m, while **actual CPU used** and throughput still depend on traffic distribution, application parallelism, and node capacity.

### 1.2. Scale Up/Down — Changing Pod Resource Requests

```text
Before:
  Pod web-a: CPU request 100m, memory request 128Mi

After rightsizing:
  Pod web-a: CPU request 300m, memory request 256Mi
```

This often makes new Pods **harder to schedule** onto small nodes, even though Pod count stays constant. VPA can recommend or apply changes per controller and cluster capabilities, or operators adjust manifests manually.

**Do not equate "raising CPU request" with "granting dedicated extra physical CPU"**: a request is a scheduling reservation that influences CPU shares, while a CPU limit (if set) caps maximum execution. Actual CPU received still depends on available node capacity and cgroup scheduling.

### 1.3. Scale Cluster — Changing Node Capacity

```text
Before:
  2 workers, ~2 vCPU allocatable each

After:
  3 workers, ~2 vCPU allocatable each
```

Adding a node neither raises Deployment replicas automatically nor injects extra memory into an already running Pod. It gives the scheduler **more room** to place new or rescheduled Pods.

### 1.4. Scaling Down Also Has Three Axes

- **HPA scale-in:** lowers replicas, terminating unneeded Pods.
- **VPA lowering requests:** Pods may be resized or recreated with smaller reservations; risky if tuned below peaks.
- **Node scale-down:** node autoscalers try to reclaim excess capacity by draining/evicting Pods under policy, bounded by PDBs, scheduling rules, local storage, quotas, and provider behavior.

All three must account for availability, in-flight requests, graceful shutdown windows, data durability, and cost.

---

## 2. Combined Example Before Diving Into Each Controller

Initial system state:

```text
Cluster:
  node-a allocatable CPU = 2 cores
  node-b allocatable CPU = 2 cores

Deployment api:
  replicas = 3
  each Pod CPU request = 500m (0.5 core)
  each Pod memory request = 256Mi
```

Three Pods need total CPU requests of roughly:

\[
3 \times 0.5 = 1.5 \text{ cores}
\]

As traffic climbs, HPA asks for 7 replicas:

\[
7 \times 0.5 = 3.5 \text{ cores}
\]

Looking purely at aggregate CPU requests, 4 allocatable cores across two nodes might look sufficient **if** no other Pods consume requests and constraints allow packing. Yet never conclude all 7 Pods will definitely schedule from addition alone:

- CPU requests from `kube-system`, ingress, logging, and sibling workloads also occupy capacity.
- Memory, max Pod slots, storage, GPUs, topology constraints, and taints/tolerations can block placement.
- Capacity is fragmented **per node**, not one global "cluster CPU pool" the scheduler slices arbitrarily.
- DaemonSets and kube/system reservations reduce usable allocatable room.
- HPA asks for new replicas first before a node autoscaler can react to Pending/unschedulable Pods.

If some new Pods stay Pending with `Insufficient cpu`, a node autoscaler may add a node **provided configuration and a matching node group/template exist**. Even then, new nodes take time to provision, join, pull images, and pass readiness—throughput does not jump instantaneously.

### 2.1. Four Questions Whenever CPU Looks High

1. Is high CPU on the **Pod** or the **node**? Do metrics show usage, request utilization, or quota/throttling?
2. Can more replicas actually process more requests? Is the app stateless and parallelizable?
3. Does node capacity suffice for added replicas? Are existing Pods Pending?
4. If Pods still run short on memory or repeatedly OOM, do we need per-Pod rightsizing rather than more copies?

Never treat `kubectl scale deployment --replicas=20` as a universal answer.

---

## 3. How Does Horizontal Pod Autoscaler (HPA) Adjust Pod Count?

HPA is Kubernetes' standard built-in controller using the **`scale` subresource** on target resources (typically Deployments, StatefulSets, or other scale-enabled workloads) to adjust desired replicas based on metrics.

Typical example:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-hpa
  namespace: app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

When active, HPA updates `Deployment.spec.replicas` via the scale endpoint; the Deployment/ReplicaSet controllers then create or delete Pods to converge on the desired replica count.

**HPA does not edit `resources.requests/limits` on each Pod.** That is its primary distinction from VPA.

### 3.1. Prerequisites for CPU HPA to Work

Minimum requirements:

- HPA controller running in the control plane.
- Resource Metrics API populated appropriately, usually via **`metrics-server`** or another `metrics.k8s.io` provider.
- Target Pod containers declaring suitable **CPU requests** so `% utilization` can be computed for resource metrics.
- Pods in states/readiness eligible for HPA metric evaluation.
- HPA `scaleTargetRef` pointing accurately to the Deployment/scale target.
- `minReplicas <= maxReplicas`, with quotas and admission allowing desired Pod counts.
- Scheduler/nodes capable of hosting new Pods so scale-out delivers actual compute capacity.

HPA can also target `AverageValue` CPU/memory or custom/external metrics, though those metric types require matching adapters and definitions.

### 3.2. Metrics-Server Is Not the Autoscaler

```text
kubelets / cAdvisor metrics
      ↓
metrics-server (aggregates/exposes resource metrics API)
      ↓
HPA controller reads usage
      ↓
HPA updates scale target desired replicas
      ↓
Deployment controller creates Pods
      ↓
Scheduler / kubelet runs Pods
```

`metrics-server` supplies **resource metrics** for consumers like HPA and `kubectl top`. It never creates Pods or nodes itself.

Conversely, a healthy Metrics API does not prove an HPA is configured correctly or that a workload will scale cleanly.

### 3.3. Adding Pods Does Not Make Them Ready Immediately

An HPA might report:

```text
REPLICAS: 8 desired
Deployment: 4/8 available
New Pods: 4 Pending
```

Here HPA did its job updating desired replicas, yet the app still lacks 8 active backends. Inspect Deployment/Pod statuses and scheduler Events to see whether node capacity, image pulls, readiness, quotas, or resource limits are stalling progress.

---

## 4. Core HPA Calculation Formula

For a single suitable metric, HPA uses the conceptual formula:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

This is a **directional baseline** before factoring in tolerance, stabilization, missing metrics, readiness delays, multi-metric rules, and min/max caps.

### 4.1. CPU Utilization Example

Suppose:

```text
Current replicas = 4
Average CPU utilization = 90% of requests
Target CPU utilization = 60%
```

Calculation:

\[
\left\lceil 4 \times \frac{90}{60}\right\rceil
=
\left\lceil 6\right\rceil
=
6
\]

HPA proposes scaling from 4 to 6 replicas, **unless** other rules constrain it.

### 4.2. Why Is CPU Request the Denominator?

Container:

```yaml
resources:
  requests:
    cpu: "200m"
  limits:
    cpu: "500m"
```

If average observed CPU usage is `140m`, utilization against request is:

\[
\frac{140m}{200m} \times 100\% = 70\%
\]

**Do not** divide `140m / 500m = 28%` when reading a CPU HPA utilization target.

Changing request from `200m` to `400m` while usage stays `140m` cuts utilization from 70% to 35%, altering HPA decisions **with zero traffic change**. This explains why HPA and VPA clash easily when targeting CPU concurrently.

### 4.3. Scale-In Example

```text
Current replicas = 8
Average CPU = 25% of requests
Target = 50%
```

Math:

\[
\left\lceil 8 \times \frac{25}{50} \right\rceil = 4
\]

Yet HPA typically applies **scale-down stabilization** and rate-limiting policies per configuration/controller defaults, so it **does not necessarily drop straight from 8 to 4** on a single metric poll.

### 4.4. Tolerance Example

Suppose current utilization is 73% against a 70% target:

\[
\frac{73}{70} \approx 1.043
\]

A small relative deviation often sits inside the controller/cluster tolerance window, resulting in **no scaling action** even though `ceil` yields a different integer.

Never try predicting replica counts **to the second** from a single `kubectl top` line or metric snapshot.

### 4.5. Multi-Metric HPA

An `autoscaling/v2` HPA can declare multiple metrics—such as CPU utilization plus custom requests-per-second. The controller evaluates a replica count for each metric and normally selects the **largest eligible recommendation**, alongside dedicated safety rules when metrics error out during scale-down.

This guards against multiple bottlenecks while risking over-scaling if one metric is noisy. Verify:

- Is the metric a per-Pod average or an object/external total?
- Are units and label dimensions accurate?
- How are missing metrics handled?
- Does one failing metric inhibit scale-down?
- Does load spread evenly across all replicas?
- Does scaling out lower the metric, or choke downstream dependencies?

---

## 5. When Does HPA Fit Well?

Horizontal scaling works best when:

- The application runs **multiple independent replicas**.
- Traffic balances cleanly across a Service/load balancer or queue workers.
- State is not pinned strictly inside one Pod's memory requiring sticky affinity.
- Each replica has sufficient memory/CPU to run reliably.
- Startup and readiness complete quickly relative to load changes.
- Metrics reflect **genuine workload pressure**, not meaningless noise.

Examples:

| Workload | Is HPA Helpful? | Considerations |
| --- | --- | --- |
| Stateless HTTP API | Usually yes | Readiness, DB connection pools, sessions, retries |
| Frontend web renderer | Usually yes | Cache warm-up, high startup CPU |
| Message consumer | Potentially great | Backlog/lag metrics often track load better than CPU |
| Sharded StatefulSet workers | Possible if app supports | Replication membership, data placement, quorum |
| Single-writer database | Rarely suitable via basic HPA | Data consistency, leadership, replication architecture |
| CPU-bound batch Job | Usually Job parallelism / KEDA / specialized controllers | HPA does not replace Job completion semantics |
| GPU model inference | Possible if capacity exists | Model load time, GPU scheduling, request/latency metrics |

**Adding `replicas` never turns a non-scalable database into a horizontally scalable one.** Application architecture must support scale-out.

### 5.1. Readiness Probes Govern When New Replicas Take Traffic

A newly started Pod may be Running while the app inside is still initializing:

```text
Pod Running, Ready=False
Service EndpointSlice: endpoint not yet Ready
```

HPA creating an extra Pod does not mean requests already route to it. Pair it with proper startup/readiness probes, controlled cache warm-up, connection pools, and graceful termination.

### 5.2. Scale-In Must Protect In-Flight Requests

When shrinking Pod counts:

- Pods receive termination signals and a grace period.
- Endpoint/Service dataplanes need time to stop sending fresh traffic.
- Apps must trap `SIGTERM` and drain active requests.
- Abrupt socket closures hurt long-lived gRPC/WebSocket streams especially.
- PDBs and disruption semantics do not block every HPA/Deployment scale-in the same way `kubectl drain` evictions behave.

**Never mistake `maxReplicas`/`minReplicas` for an availability SLA** without readiness, replication, and graceful shutdown.

---

## 6. `autoscaling/v2`: Example HPA with Explicit Behavior

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-hpa
  namespace: app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
```

Breakdown:

- `scaleTargetRef` selects a resource exposing the `scale` subresource.
- `minReplicas: 2` sets the HPA replica floor; it is neither a PDB nor a guarantee of 2 Ready Pods.
- `maxReplicas: 10` caps desired replicas; it never guarantees cluster node capacity.
- `averageUtilization: 70` targets average CPU consumption relative to evaluated Pods' CPU requests.
- `scaleUp` permits rapid growth under chosen rate policies, while `scaleDown` enforces a stabilization lookback and gradual reduction steps.
- `behavior` shapes scaling speed and stability, without altering how CPU metrics are calculated.

### 6.1. `minReplicas` Does Not Mean Default Scale-to-Zero

Classic HPA typically keeps `minReplicas >= 1`; scale-to-zero support requires specific feature gates and object/external metrics depending on Kubernetes version. **Never assume standard CPU resource HPA scales a Deployment from 0 to 1** when zero Pods exist to report CPU.

If a workload needs event-driven scale-from-zero off a queue, evaluate **KEDA** or a suitable event scaler if installed on the cluster, accounting carefully for cold-start SLOs.

### 6.2. Why Not Attach One HPA to Multiple Targets?

Each HPA binds to one concrete `scaleTargetRef`; it does not balance quotas across multiple Deployments. If an API calls a database or feeds queue workers, scaling the API's HPA never scales downstream services automatically.

Coordinate multi-tier workloads using per-workload controllers/metrics and capacity planning so upstream scaling never crushes backend ceilings.

### 6.3. Avoid Competing Writers Over `.spec.replicas`

With an active HPA, a CI/CD or GitOps loop repeatedly applying Deployment YAML containing:

```yaml
spec:
  replicas: 3
```

can tug against an HPA desiring 8 replicas depending on field management and GitOps sync modes. Running manual `kubectl scale --replicas=4` will likewise get overwritten on HPA's next reconcile.

Standardize in GitOps/Helm **who owns the `scale` subresource**; omit static replica enforcement while HPA manages scaling where tooling allows.

---

## 7. Resource Requests and Limits Underpin All Autoscaling

Sample container spec:

```yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

### 7.1. Requests Are Scheduling Guarantees, Not Mandatory Usage Floors

The scheduler compares Pod requests against Node allocatable capacity alongside other placement constraints. A Pod requesting `500m` CPU might **burn only 30m** at runtime; the scheduler still reserves `500m` to guarantee placement room.

Put differently:

```text
Node free actual runtime CPU ≠ Node unallocated requested CPU
```

A node showing low CPU in `kubectl top node` may still reject new Pods if total **allocated requests** approach Node allocatable.

### 7.2. Limits Govern Runtime Execution Differently for CPU vs. Memory

- **CPU limits** generally trigger throttling when processes demand more CPU than their quota allows—rarely killing the container immediately.
- **Memory limits** act as cgroup ceilings; processes exceeding them without reclaimable memory get **`OOMKilled`**, even if scheduling succeeded cleanly.
- Setting requests far below peaks causes premature HPA CPU scale-outs or dense node packing.
- Setting requests far above peaks triggers Pending Pods and inflated node bills despite idle CPUs.
- Overly tight CPU limits spike tail latency via throttling; HPA adding replicas helps if traffic splits across Pods, yet cannot speed up a single CPU-bound request constrained by its per-Pod limit.
- VPA rightsizing can align requests/limits, subject to policy rules and Pod replacement/resize mechanics.

### 7.3. Memory Scaling Differs Fundamentally from CPU Scaling

CPU utilization normally drops quickly when load falls. Memory working sets, caches, memory leaks, and runtime heaps **behave very differently**:

```text
Memory climbs steadily due to a leak
    ↓
Memory-based HPA adds replicas
    ↓
Cluster-wide memory burn climbs even faster
    ↓
Node pressure, OOMs, and evictions continue unabated
```

When a leak or oversized per-Pod allocation is the culprit, fix application memory usage and heap tuning. **Adding replicas never fixes a memory leak.**

### 7.4. Illustrative CPU Utilization Math

| CPU Request / Pod | Actual CPU Usage | Utilization vs. Request |
| --- | --- | --- |
| `100m` | `80m` | 80% |
| `200m` | `80m` | 40% |
| `400m` | `80m` | 20% |
| `250m` | `300m` | 120% |

Usage can exceed requests because requests are **not** CPU caps; execution stays bounded by limits and node capacity. HPA `averageUtilization` can exceed 100% validly.

### 7.5. QoS Classes and Requests/Limits

Kubernetes QoS classes (`Guaranteed`, `Burstable`, `BestEffort`) govern eviction ordering under node pressure and resource protection. However:

- QoS does not decide whether HPA scales.
- CPU-utilization HPA requires valid CPU requests.
- The scheduler packs against numerical requests, not QoS strings.
- VPA adjustments can alter a Pod's QoS class if requests and limits diverge.

Never force every container into `Guaranteed` solely to run HPA.

---

## 8. What Does Vertical Pod Autoscaler (VPA) Do?

**VPA** is an add-on controller in the Kubernetes ecosystem—not a guaranteed built-in controller on every cluster. It inspects historical workload usage to **recommend** or **adjust container CPU/memory requests** (and optionally limits per policy), curbing under- and over-provisioning.

Unlike HPA:

```text
HPA: 3 Pods → 6 Pods, per-Pod resources unchanged
VPA: stays 3 Pods by intent,
     container requests/limits change per recommendation/policy
```

Depending on installation, VPA comprises a recommender, updater, and admission controller.

### 8.1. VPA's Three Functional Components

| Component | Role |
| --- | --- |
| **Recommender** | Computes sizing recommendations from usage history, bounds, and resource signals |
| **Updater** | Decides when live Pod resources drift enough to warrant replacement/resize per update mode/version |
| **Admission controller** | Mutates newly created Pods at API admission with recommended resources per policy |

Typical resource header:

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
```

**Never apply VPA manifests on clusters missing VPA CRDs and controllers**, and do not confuse `autoscaling.k8s.io/v1` VPA with `autoscaling/v2` HPA.

### 8.2. VPA Recommendations Differ from Live Adjustments

A VPA status might display:

```text
lowerBound:    CPU 100m, memory 128Mi
target:        CPU 250m, memory 384Mi
upperBound:    CPU 600m, memory 768Mi
```

Numbers are strictly illustrative. A populated recommendation does not mean running Pods already switched requests/limits. Always inspect **live Pod specs**, controller conditions/events, and `updateMode`.

### 8.3. Update Modes and In-Place Resize Capabilities

Common VPA modes work roughly as follows:

- `Off`: observes and emits recommendations without mutating Pods automatically.
- `Initial`: applies recommendations when new Pods are created, without proactively restarting running Pods.
- `Recreate` (or Pod-replacement flows): evicts/recreates Pods per policy to apply updated resources.
- `Auto`: behavior varies by VPA and Kubernetes version; may prefer in-place resizing where cluster/implementation supports it, or recreate Pods otherwise.

On Kubernetes releases supporting **in-place Pod vertical resizing**, certain changes apply without recreating Pods. Yet **never assume** every VPA release, container policy, OS/driver, or resource supports in-place resizing automatically. Verify feature gates, `resizePolicy`, Pod conditions, admission policies, and VPA release docs.

### 8.4. Risks of VPA Repeatedly Replacing Pods

If load fluctuates sharply and VPA continuously restarts Pods:

- Every replacement pays cold starts, lost caches, and readiness delays.
- Stateful workloads may face storage detaches/data movement.
- PDBs can stall voluntary evictions.
- Latency/503s spike if headroom is tight.
- Enlarged Pod requests may fail scheduling onto small nodes.

Treat VPA as observed, policy-governed rightsizing aligned to change windows—never an invisible "free CPU upgrade switch."

### 8.5. When Is VPA Most Useful?

- CPU/memory usage follows stable or cyclical patterns while current requests are badly mis-sized.
- Workloads struggle to scale horizontally or need larger per-Pod heaps/caches.
- Running the recommender to discover right-sized values prior to updating manifests manually.
- CronJobs, Jobs, or short-lived Pods that spin up frequently and adopt fresh sizing cleanly at creation.
- OOM failures caused by genuinely undersized request/limit budgets once memory leaks are ruled out.

**VPA never fixes leaky code or I/O bottlenecks**, never adds nodes, and never raises storage IOPS or database quotas.

---

## 9. Reference VPA Policy Manifest (For Reference Only)

> **Use only when VPA is installed on the cluster and permitted by policy.** This manifest does not install CRDs or controllers.

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: api-vpa
  namespace: app
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: "*"
        controlledResources:
          - cpu
          - memory
        minAllowed:
          cpu: "100m"
          memory: "128Mi"
        maxAllowed:
          cpu: "2"
          memory: "2Gi"
```

Explanation:

- `targetRef` selects the target workload.
- `updateMode: "Off"` gathers recommendations safely without mutating live resources.
- `containerPolicies[].containerName: "*"` applies policy across matching containers per implementation.
- `controlledResources` scopes CPU/memory; not every resource type is supported by VPA.
- `minAllowed`/`maxAllowed` clamp recommendations; they do not guarantee node capacity.
- Without careful bounds, VPA may recommend sizes exceeding budgets or trigger quota/admission rejections.

**Never flip straight to `"Auto"` in production before verifying your implementation.** In small labs, start in `Off`, study recommendations, and then adopt reviewed updates deliberately.

### 9.1. Metrics Needed by VPA

The VPA recommender evaluates historical consumption via its own algorithms, histograms, and checkpoints. Unlike HPA reacting rapidly to near-real-time targets, VPA rightsizing typically requires longer observation spanning peaks and trends.

If a VPA created 30 seconds ago still shows no recommendation, do not declare it broken immediately. Verify metrics pipelines, observation duration, add-on health, and release docs.

### 9.2. Adjusting Requests Does Not Automatically Keep Limits Valid

Depending on `controlledValues`, policies, and request-to-limit ratios, VPA may update requests alone or requests+limits per supported rules.

Given a container:

```yaml
resources:
  requests:
    memory: 256Mi
  limits:
    memory: 256Mi
```

if VPA tries pushing memory request to 512Mi while the limit remains 256Mi, the resulting spec becomes invalid or gets constrained by policy. Design `controlledValues`, min/max bounds, and memory limits cohesively instead of looking at target requests in isolation.

---

## 10. HPA and VPA Can Fight Over the Same CPU Metric

Suppose:

```text
Deployment replicas=4
Each Pod CPU usage = 150m
Each Pod CPU request = 200m
HPA target CPU utilization = 75%
```

Utilization:

\[
150m / 200m = 75\%
\]

HPA views this as right on target.

VPA recommends raising CPU request to `400m` while usage stays steady:

\[
150m / 400m = 37.5\%
\]

HPA now sees half the target utilization and scales down replicas. Each remaining Pod absorbs more traffic, usage climbs again, and the two controllers **oscillate the workload continuously** unless coordinated.

### 10.1. Pragmatic Coordination Rules

- **Avoid letting CPU-utilization HPA and auto VPA both modify CPU requests on the same workload** without an explicit coordination strategy.
- Option A: Drive HPA via **external/custom metrics** (QPS, queue lag, latency) decoupled from VPA's denominator, while VPA rightsizes bounded CPU/memory.
- Option B: Keep VPA in **`Off`** mode to harvest recommendations, merge reviewed requests via PRs/change windows, and let HPA continue running after retesting.
- Option C: Split resource domains—for example, HPA scales on CPU while VPA manages **memory** only under strict policies—still testing indirect performance interactions.
- Specialized autoscaler integrations exist on select platforms, though never assume every cluster ships them.

### 10.2. Contending on `Deployment.spec.replicas` vs. CPU Requests

HPA writes to the **scale subresource / replica count**.

VPA alters **per-container resources** via admission/updater/in-place mechanisms.

They modify separate fields yet remain tightly coupled through **utilization metric feedback loops** plus shared scheduling, cold-start, and cost impacts. Operating autoscalers means mastering end-to-end dynamics rather than just checking for YAML field collisions.

---

## 11. Which Bottleneck Does a Node Autoscaler Solve?

Node/cluster autoscaling adds or removes **cluster compute capacity** by adjusting worker node counts and types. Common implementations include:

- **Cluster Autoscaler (CA):** inspects unschedulable Pods, evaluates predefined node groups for fit, adds nodes, and scales down underutilized nodes safely.
- **Karpenter:** dynamically provisions nodes directly from Pending Pod needs with custom shape selection and consolidation where installed.
- **Managed node auto-provisioning / cloud autoscaling:** provider-native automation differing from self-managed `kubeadm` setups.

Never lump every setup into a single controller always named `cluster-autoscaler` inside `kube-system`.

### 11.1. The Key Trigger: Unschedulable Pods

Standard progression:

```text
HPA / Deployment / Job creates new Pods
  ↓
Scheduler finds no eligible node
  ↓
Pod stays Pending with FailedScheduling:
  0/N nodes available: Insufficient cpu ...
  ↓
Node autoscaler checks whether a valid node group/template helps
  ↓
Requests cloud/provider to create node
  ↓
Node joins, turns Ready, networking/DaemonSets initialize
  ↓
Scheduler retries, places Pod, container starts
```

**False assumption:** "`kubectl top nodes` > 80% automatically forces Cluster Autoscaler to add nodes."

If every Pod is already scheduled—even at very high actual CPU—an unschedulable-driven CA has no scheduling trigger to scale out. HPA or another controller must request **more Pods**, or new/resized workloads must exhaust allocatable capacity first.

### 11.2. `Pending` Does Not Guarantee Node Autoscaling Fires

Pods may sit Pending due to:

- `Insufficient cpu`/`memory`/`ephemeral-storage` across provisionable node shapes.
- `nodeSelector`/affinity matching zero node groups.
- Taints missing corresponding Pod tolerations.
- Impossible zone/topology/PV `nodeAffinity` rules.
- Quotas, LimitRanges, or admission blocking Pod creation upfront.
- GPUs or extended resources unsupported by any nodepool.
- Nodepools at `maxSize`, exhausted cloud quotas, or cloud API errors.
- Pod requests exceeding the largest permitted instance shape.
- Scheduling blockers unrelated to missing compute nodes.

**A node autoscaler can add useful capacity only when an eligible node shape exists with permissions and cloud quota remaining.**

### 11.3. Scheduler Counts Requests, Not Instantaneous Usage

Example:

```text
node-a allocatable CPU 2000m
already scheduled Pods requested CPU 1900m
actual CPU usage of those Pods: 400m

new Pod CPU request: 500m
```

Runtime CPU is only 400m, yet unallocated requested CPU is just ~100m, leaving the new Pod **`Pending: Insufficient cpu`**.

A node autoscaler can launch a new node for that Pod even while `kubectl top node` looks quiet. That is **correct scheduler accounting behavior**.

### 11.4. Adding Nodes Never Auto-Rebalances Already Running Pods

The scheduler places **unscheduled Pods**; when a fresh node joins, existing running Pods stay put on older nodes.

Rebalancing requires rolling updates, a descheduler, or approved maintenance workflows respecting PDBs, state, and local disks—never kill running Pods just to make utilization charts look neat.

### 11.5. Node Scale-Down Is Complex Because of Disruption

Before safely deleting a node, an autoscaler must evaluate:

- Whether displaced Pods have valid destination capacity.
- PodDisruptionBudgets and voluntary eviction allowances.
- DaemonSets, static mirror Pods, and system-critical Pods.
- Local ephemeral storage and eviction tolerances.
- Affinity, topology spread, taints, and tolerations.
- PVCs, zones, and volume attach/detach mechanics.
- Graceful termination, draining, and availability recovery.
- Provider termination and consolidation policies.

An almost idle node **may still be un-removable** if a single non-movable Pod lives on it.

---

## 12. Coordination Flow: HPA → Scheduler → Node Autoscaler

Realistic sequence:

```mermaid
sequenceDiagram
    participant C as Client load
    participant M as Metrics API
    participant H as HPA
    participant D as Deployment/ReplicaSet
    participant S as Scheduler
    participant N as Node autoscaler
    participant K as New node/kubelet
    C->>M: Load drives CPU usage up
    M-->>H: Resource metrics
    H->>D: Desired replicas 3 → 6
    D->>S: Creates 3 new Pods
    S-->>D: 1 Pod binds, 2 Pods Pending
    S->>N: Unschedulable Pods detected
    N->>K: Provisions compatible node capacity
    K-->>S: Node Ready + allocatable
    S->>K: Binds remaining Pods
    K-->>D: Pods Running + Ready
    D-->>C: More backends serve load
```

Key checkpoints:

1. **HPA picks Pod count**, never launching VMs.
2. **Deployment/ReplicaSet creates Pods**, never selecting cloud instances.
3. **Scheduler** finds nodes fitting requests and constraints.
4. **Node autoscaler** adds nodes only for unschedulable demand matching viable provisions.
5. **Kubelet/CNI/container runtime** finish startup; a Ready node does not immediately make Pods Ready.
6. Services/load balancers route traffic strictly once readiness passes.

### 12.1. Different Latencies Across the Three Loops

| Mechanism | Typical Latency Contributors |
| --- | --- |
| HPA | Metric scrape/window, HPA sync, stabilization, rate policies |
| Deployment | ReplicaSet reconcile, image pulls, startup/readiness probes |
| Scheduler | Fit evaluation and scheduling retry backoff |
| Node autoscaler | Unschedulable detection, cloud VM API provisioning, node boot, CNI/DaemonSet startup |
| VPA | Usage history/recommender, update mode, admission, eviction/resize |
| Application | Cache warm-up, JVM startup, DB pools, load distribution |

Therefore, **never design spike tolerance around spinning up brand-new nodes in seconds**. Use baseline min replicas/headroom, queueing, rate limiting, pre-scaling, or reserved capacity whenever latency SLOs require fast responses.

### 12.2. HPA Scaled Up Yet Node Autoscaler Did Nothing—Why?

- HPA added replicas, and all new Pods already fit onto existing nodes cleanly.
- Pods sit Pending on PVCs, affinity, taints, or quotas that extra nodes cannot fix.
- Node autoscaler is disabled, absent, or missing cloud API rights.
- Node groups hit `maxSize` or cloud quotas/stock ran dry.
- Pod requests exceed or mismatch allowed node shapes.
- Expanders, backoffs, or provisioning policies hold back scaling.
- `Pending` reflects CNI setup or image pulls rather than scheduling.

Never diagnose CA from `kubectl get hpa` alone—inspect **Pod Events plus nodepool states and autoscaler logs**.

---

## 13. Decision Matrix Across All Three Scaling Forms

| Criterion | Scale Pods (HPA) | Scale Pod CPU/RAM (VPA / Rightsizing) | Scale Nodes (CA / Karpenter / Provider) |
| --- | --- | --- | --- |
| Layer changed | Workload replicas | Container resource specs | Cluster infrastructure |
| Primary field/target | Scale target `.spec.replicas` | `resources.requests/limits` | Nodepool / cloud instances |
| Trigger signal | CPU/memory, custom/external metrics | Historical usage / recommendations | Unschedulable Pod demand |
| Boosts parallel app throughput? | Usually yes | Maybe if single Pods were starved | Indirectly once Pods get scheduled |
| Increases Pod count? | **Yes** | Not its primary role | **No** |
| Increases cluster raw CPU? | No | No | **Yes**, when nodes are added |
| Requires `metrics-server`? | Usually for Resource HPA | Depends on recommender/pipeline | Not inherently required |
| Restarts / cold starts? | New Pods start; old Pods terminate on scale-in | May recreate or resize in place per support | New nodes boot; new Pods start |
| Best fit | Stateless / parallelizable concurrency | Per-Pod CPU/RAM sizing | Capacity-starved Pending Pods |
| Cost driver | Higher total Pod requests can prompt node growth | Larger Pods reduce node packing density | Direct VM/instance bills |
| Failure modes | Desired grows yet Pods stay Pending/NotReady | Ineffective resizes, disruptive evictions | Cloud quotas, taints, PDBs, zonal locks |
| Guardrails | min/max replicas, `behavior`, SLOs | `min/maxAllowed`, update modes, PDBs | Nodepool min/max, constraints, consolidation |
| Typical owner | App / platform | App / platform capacity | Platform / cloud infrastructure |

### 13.1. Should All Three Run Together?

Yes, with a coherent design:

```text
HPA: governs concurrency/replicas from primary app load metrics
VPA Off: harvests sizing recommendations for scheduled review & PR updates
Node autoscaler: provisions node capacity whenever scheduler runs short
```

This avoids the instability of CPU-utilization HPA and `VPA Auto` mutating CPU requests simultaneously without coordination.

### 13.2. Adding Replicas Cannot Fix One Pod Exceeding Node Size

Suppose:

```text
Largest permitted node type offers 4Gi allocatable memory per Pod
Workload demands 8Gi memory request for a single Pod
```

Neither HPA bumping replicas nor the node autoscaler adding 4Gi nodes lets that Pod schedule. You must provision larger node shapes or refactor the app's per-Pod memory demand.

---

## 14. Observing Autoscaling Accurately via Kubernetes APIs

Know these inspection commands before starting labs:

```bash
kubectl get hpa -A
kubectl get deployments -A
kubectl get pods -A -o wide
kubectl get nodes -o wide
```

Metrics:

```bash
kubectl top nodes
kubectl top pods -A
```

Specific HPA:

```bash
kubectl -n NAMESPACE describe hpa HPA_NAME
kubectl -n NAMESPACE get hpa HPA_NAME -o yaml
```

Specific Deployment:

```bash
kubectl -n NAMESPACE get deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE describe deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE get pods -l app=YOUR_APP -o wide
```

Scheduling checks:

```bash
kubectl -n NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n NAMESPACE describe pod PENDING_POD_NAME
```

**Note:** `kubectl top` works only when the Metrics API/provider is running and RBAC permits access. Missing metrics indicate an infrastructure prerequisite to resolve beforehand—not an invitation to install `metrics-server` onto production yourself.

### 14.1. HPA Status Is Not Deployment Status

Seeing HPA report:

```text
DESIRED: 6
```

while Deployment reports:

```text
READY: 3/6
```

reflects two separate truths:

- HPA wants 6 Pods.
- Only 3 Pods are Ready.
- The other 3 may be Pending, pulling images, starting up, or failing readiness probes.

To gauge **real serving capacity**, check endpoints, readiness, latency, throughput, and error rates.

### 14.2. Always Read the Reason on `Pending` Pods

```bash
kubectl -n NAMESPACE describe pod POD_NAME
```

Sample output:

```text
Warning  FailedScheduling  ...  0/3 nodes are available: Insufficient cpu.
```

That points toward node capacity/autoscaling. Conversely, `ImagePullBackOff` or `CrashLoopBackOff` will **not** be cured by adding nodes.

### 14.3. When Does HPA Show `<unknown>`?

```text
NAME      REFERENCE          TARGETS        MINPODS   MAXPODS   REPLICAS
api-hpa   Deployment/api     <unknown>/70%  2         10        3
```

`<unknown>` occurs when `metrics-server` is missing/broken, containers omit CPU requests, Pods aren't Ready yet, custom adapters error out, or permissions/timing lag. Check HPA Events and conditions before blaming node shortages when HPA cannot even compute its metric.

## 15. Preparing a Safe HPA Lab Without Touching Cluster Infrastructure

> **Scope:** Dedicated namespace `autoscaling-lab`, one sample Deployment, one ClusterIP Service, one HPA capped at 5 replicas, and one **time-bounded** load Job. No VPA installation, no nodepool edits, no node autoscaler tweaks, and never run on production. If the cluster lacks resource metrics, stop after read-only observation—never install add-ons onto shared clusters.

### 15.1. Environment Requirements

- Isolated test Kubernetes cluster with at least one suitable worker node.
- `kubectl` access with permissions on the lab namespace.
- RBAC rights to create the lab Namespace, Deployment, Service, HPA, Job, and read Pods/Events inside that namespace.
- Cluster support for `autoscaling/v2` HPA.
- Active resource metrics API (typically `metrics-server`).
- Ability to pull `registry.k8s.io/hpa-example` and `busybox:1.36` (or approved internal equivalents).
- Reasonable node headroom (or platform sign-off if observing Pending Pods); **never force costly cloud node provisioning out of budget**.
- Bounded short-lived load Job targeting only the in-namespace ClusterIP Service, never external endpoints or production databases.

`registry.k8s.io/hpa-example` is the classic CPU-burning demo HTTP image from Kubernetes' HPA guide; adapt if registry/security policies require an approved image. **Creating an HPA never guarantees replicas must change**, as real metrics and traffic vary.

### 15.2. Verify Context and RBAC

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client

kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n autoscaling-lab
kubectl auth can-i create services -n autoscaling-lab
kubectl auth can-i create horizontalpodautoscalers.autoscaling -n autoscaling-lab
kubectl auth can-i create jobs.batch -n autoscaling-lab
kubectl auth can-i get pods -n autoscaling-lab
kubectl auth can-i get events -n autoscaling-lab
```

Remember `auth can-i` verifies RBAC only—admission rules, ResourceQuotas, Pod Security, and registry restrictions still apply. If context is not an approved lab or node autoscaling costs are unclear, **do not apply manifests**.

### 15.3. Verify Resource Metrics

```bash
kubectl top nodes
kubectl top pods -A
```

If `kubectl top` fails:

```bash
kubectl get --raw /apis/metrics.k8s.io/v1beta1/nodes
```

`NotFound` or `ServiceUnavailable` suggests the Metrics API isn't registered or its provider is unhealthy (RBAC may block raw queries too). Ask the platform team to inspect `metrics-server` and kubelet connectivity—**never** install `metrics-server` blindly from random Internet YAML.

### 15.4. Verify HPA API Support

```bash
kubectl api-versions | grep '^autoscaling/v2$'

kubectl api-resources | grep -i horizontalpodautoscaler
```

Use `apiVersion: autoscaling/v2` when supported rather than copying deprecated `v1`/`v2beta2` tutorial snippets.

### 15.5. Create the Lab Namespace with Clear Ownership

```bash
kubectl create namespace autoscaling-lab
kubectl get namespace autoscaling-lab
```

If `autoscaling-lab` already exists and you do not own it, do not touch or delete it; pick an authorized lab namespace name and substitute it consistently throughout YAML and commands.

---

## 16. Deployment/Service Manifest with Requests and Readiness

File `hpa-demo-workload.yaml` defines the Deployment and Service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hpa-demo
  namespace: autoscaling-lab
  labels:
    app: hpa-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: hpa-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: hpa-demo
    spec:
      containers:
        - name: web
          image: registry.k8s.io/hpa-example
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "200m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 12
---
apiVersion: v1
kind: Service
metadata:
  name: hpa-demo-svc
  namespace: autoscaling-lab
spec:
  type: ClusterIP
  selector:
    app: hpa-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

### 16.1. Why Is a CPU Request Mandatory Here?

Without a container CPU request, **HPA percentage utilization relative to requests is undefined**, leaving targets `<unknown>` and triggering failed-metric Events/conditions.

Request:

```yaml
requests:
  cpu: "200m"
```

paired with a 50% target means HPA aims for roughly:

\[
200m \times 50\% = 100m \text{ CPU per Pod}
\]

across eligible measured Pods—not 50% of the `500m` CPU limit.

### 16.2. Why Set Memory Request and Limit?

The scheduler needs memory sizing to place Pods safely. PHP/Apache HTTP containers carry memory overhead depending on real traffic. `128Mi`/`256Mi` are **lab placeholders**, not production benchmarks.

If Pods suffer `OOMKilled`, tune per-Pod memory specs from telemetry/logs rather than hoping HPA scale-out cures single-Pod OOMs.

### 16.3. Why Do `maxSurge`/`maxUnavailable` Matter?

Rolling updates temporarily add Pods when updating images or specs. `maxSurge: 1` and `maxUnavailable: 0` control rollout pacing when capacity exists, while HPA scaling out simultaneously raises total requested footprint.

**Never assume `maxSurge: 1` guarantees zero disruption**: new Pods can stall unready, rollouts wait on scarce nodes, and PDBs/dependencies still constrain availability. Deployment rollout rules differ from node-autoscaler scale-down disruptions.

### 16.4. Dry-Run and Apply

```bash
kubectl apply --dry-run=client -f hpa-demo-workload.yaml
kubectl apply --dry-run=server -f hpa-demo-workload.yaml

kubectl apply -f hpa-demo-workload.yaml
```

Wait for readiness:

```bash
kubectl -n autoscaling-lab rollout status deployment/hpa-demo \
  --timeout=180s

kubectl -n autoscaling-lab get deployments,pods,services -o wide

kubectl -n autoscaling-lab get endpointslices \
  -l kubernetes.io/service-name=hpa-demo-svc -o wide
```

If readiness fails, check `describe pod`, logs, and Events before deploying HPA.

### 16.5. Verify Admitted Requests on Live Pods

```bash
kubectl -n autoscaling-lab get deployment hpa-demo \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide
```

Note that mutating admission webhooks can alter resource fields; always read post-admission Pod specs, as those govern scheduling and HPA math.

---

## 17. Create the HPA for the Sample Deployment

File `hpa-demo-autoscaler.yaml`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: hpa-demo
  namespace: autoscaling-lab
  labels:
    app: hpa-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-demo
  minReplicas: 1
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 180
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
```

### 17.1. Why Cap at 5 Pods?

This bounds lab CPU requests predictably:

```text
minReplicas 1:
  total app CPU requests ~200m

maxReplicas 5:
  total app CPU requests ~1000m = 1 core
```

That excludes the load generator, `kube-system`, `metrics-server`, memory, Pod overhead, DaemonSets, and sibling apps. **Do not apply on clusters lacking matching headroom/budget.**

### 17.2. HPA Does Not Alter Per-Pod Memory

Even scaled to 5 Pods, every Pod retains:

```yaml
requests:
  memory: "128Mi"
limits:
  memory: "256Mi"
```

If one incoming request allocates 400Mi RAM, adding replicas never fixes `OOMKilled` on the Pod handling that request—fix app memory design or per-Pod limits.

### 17.3. Apply

```bash
kubectl apply --dry-run=server -f hpa-demo-autoscaler.yaml
kubectl apply -f hpa-demo-autoscaler.yaml

kubectl -n autoscaling-lab get hpa hpa-demo -o wide

kubectl -n autoscaling-lab describe hpa hpa-demo
```

Early on, `TARGETS` may read `<unknown>/50%` while metrics initialize. Wait briefly and check Events/conditions/requests before concluding an error.

### 17.4. Inspect Status Conditions

```bash
kubectl -n autoscaling-lab get hpa hpa-demo -o yaml
```

Inspect:

- `status.currentReplicas` and `desiredReplicas`.
- `status.currentMetrics`.
- `AbleToScale`, `ScalingActive`, and `ScalingLimited` conditions.
- Events citing metric fetches, desired changes, or rate limits.
- Confirmation HPA resolved the target Deployment cleanly.

Note `ScalingLimited=True` may simply indicate HPA hit `minReplicas`, `maxReplicas`, or behavior caps—not that the cluster ran out of CPU.

---

## 18. Generating Short-Term Load with a Bounded Job

> **Run solely in a lab environment.** This Job hits only the **in-namespace ClusterIP Service** for up to ~120 seconds using one tiny Pod—never production. HPA may still stay flat if CPU load stays below target or kubelet/metrics refresh lags.

### 18.1. File `hpa-load-job.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: hpa-load
  namespace: autoscaling-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 0
  activeDeadlineSeconds: 120
  ttlSecondsAfterFinished: 600
  template:
    metadata:
      labels:
        app: hpa-load
    spec:
      restartPolicy: Never
      containers:
        - name: load
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              deadline=$(( $(date +%s) + 90 ))
              count=0
              while [ "$(date +%s)" -lt "$deadline" ]; do
                wget -qO- http://hpa-demo-svc:80/ >/dev/null 2>&1 || true
                count=$((count + 1))
              done
              printf 'requests attempted: %s\n' "$count"
          resources:
            requests:
              cpu: "25m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

**Intentional guardrails:**

- `parallelism: 1`: single generator Pod.
- `activeDeadlineSeconds: 120`: prevents hung loops from running forever.
- In-container loop terminates after ~90 seconds.
- Tight CPU/memory requests/limits on the client Pod.
- `ttlSecondsAfterFinished` enables automatic cleanup where supported.
- Targets strictly the internal lab ClusterIP Service, never the Internet.

Because `wget` uses `|| true`, **a `Completed` Job does not prove every HTTP request succeeded**. Confirm health separately via Pod logs, HPA metrics, and HTTP status checks.

### 18.2. Apply and Watch

```bash
kubectl apply --dry-run=server -f hpa-load-job.yaml
kubectl apply -f hpa-load-job.yaml
```

In a second terminal:

```bash
kubectl -n autoscaling-lab get hpa hpa-demo -w
```

Press `Ctrl+C` to exit watch mode once done observing.

Inspect replicas and Pods:

```bash
kubectl -n autoscaling-lab get deployment hpa-demo

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide

kubectl -n autoscaling-lab top pods -l app=hpa-demo

kubectl -n autoscaling-lab describe hpa hpa-demo
```

### 18.3. Illustrative Snapshot (Not a Guarantee)

Hypothetical output:

```text
NAME       REFERENCE             TARGETS    MINPODS   MAXPODS   REPLICAS
hpa-demo   Deployment/hpa-demo   120%/50%  1         5         3
```

Interpretation:

- Average CPU metric sits at 120% of requests over the observed window.
- Against a 50% target, HPA wants to scale out, governed by `maxReplicas`, `behavior`, and metric timing.
- `REPLICAS` reflects HPA's state snapshot—not proof all 3 Pods are already Ready.

Raw formula with 3 Pods at 120%/50%:

\[
\lceil 3 \times 120/50 \rceil = \lceil 7.2 \rceil = 8
\]

Yet `maxReplicas: 5` and scale-up policies stop desired replicas from **exceeding 5**. Do not expect a single sync cycle to launch 8 Pods.

### 18.4. After Load Stops

Once the Job completes or hits its deadline, CPU utilization typically falls (assuming no background traffic). HPA shrinks replicas **gradually** according to its 180s scale-down stabilization window and 1-Pod/60s reduction policy.

```bash
kubectl -n autoscaling-lab get jobs,pods,hpa

kubectl -n autoscaling-lab logs job/hpa-load
```

If the TTL controller already deleted the Job, Pod logs disappear too—capture telemetry while the Job runs if needed.

### 18.5. If HPA Does Not Scale, It Might Not Be a Bug

Inspect:

1. Does `kubectl top pods -l app=hpa-demo` report CPU consumption?
2. Are app CPU requests configured cleanly?
3. Did CPU usage stay above target long enough during the sampling window?
4. Does `describe hpa` show `FailedGetResourceMetric` or failing conditions?
5. Is HPA pinned at `maxReplicas` or constrained by stabilization/rate policies?
6. Did the load Job schedule cleanly and reach Ready endpoints?
7. Did admission/ResourceQuotas cap Pod creation?
8. Did tight CPU limits or node contention throttle execution?

**Never edit HPA target down to 1% just to "force scaling" on shared clusters.** Keep all scale tests within authorized bounds.

---

## 19. Reading State: HPA Desired vs. Deployment Actual vs. Node Capacity

Observability checklist:

```bash
kubectl -n autoscaling-lab get hpa hpa-demo -o wide

kubectl -n autoscaling-lab get deployment hpa-demo -o wide

kubectl -n autoscaling-lab get replicasets

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide

kubectl -n autoscaling-lab get endpointslices \
  -l kubernetes.io/service-name=hpa-demo-svc -o wide

kubectl get nodes -o wide

kubectl -n autoscaling-lab get events \
  --sort-by=.lastTimestamp
```

Cross-check three questions:

| Signal | Question |
| --- | --- |
| HPA `status.desiredReplicas` | How many Pods does HPA want? |
| Deployment desired/updated/ready/available | How many Pods exist and are actually ready to serve? |
| Node allocatable / scheduler Events | Can new Pods actually fit onto cluster nodes? |

### 19.1. When HPA Scales Up Yet the App Still Lacks Capacity

```text
HPA desired replicas: 5
Deployment available replicas: 2
3 new Pods Pending:
  FailedScheduling: Insufficient cpu
```

HPA raised desired replicas cleanly; now the node autoscaler needs compatible nodepools to supply more nodes. Meanwhile, real throughput still rests mainly on the 2 available Pods.

### 19.2. When Nodes Suffice Yet Errors Continue

```text
HPA desired: 5
All Pods Running
All Pods Ready
HTTP error rate climbs
```

Likely culprits:

- DB connection pool saturation as extra replicas open more pools.
- Backend rate limits or queue congestion.
- Per-Pod CPU throttling.
- Uneven traffic balancing, hot shards, or sticky sessions.
- Memory leaks, GC pauses, or OOMs.
- App passes trivial readiness probes while unhealthy on SLOs.

Autoscaling supplies **compute capacity**—never a substitute for debugging application and downstream bottlenecks.

### 19.3. Why `kubectl top` Alone Cannot Measure Node Capacity

`kubectl top nodes` reads **runtime usage** over a brief window; the scheduler allocates **requested resources per node**.

Inspect reservations on a node (if authorized):

```bash
kubectl describe node NODE_NAME
```

`Allocated resources` sums scheduled Pod requests and limits per API accounting. Note limits can validly be overcommitted above 100% without indicating a fault.

---

## 20. Hands-On Comparison: Manual Replica Scaling vs. Resource Changes

Run this in your lab namespace **only after removing the lab HPA** so HPA does not fight your manual changes.

### 20.1. Remove the Lab HPA Before Manual Testing

```bash
kubectl -n autoscaling-lab delete hpa hpa-demo \
  --ignore-not-found
```

**Delete only the lab HPA you created.** Never delete production HPAs, as that halts live autoscaling under traffic.

### 20.2. Horizontal Manual Scale

```bash
kubectl -n autoscaling-lab scale deployment/hpa-demo --replicas=3

kubectl -n autoscaling-lab rollout status deployment/hpa-demo \
  --timeout=180s

kubectl -n autoscaling-lab get deployment hpa-demo

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide
```

Observed results:

- Deployment targets 3 replicas.
- New Pods keep the exact same container `resources` from the Pod template.
- No nodes are requested directly by this command.
- If nodes lack space, Pods stay Pending—**not an API failure of `kubectl scale`**.

### 20.3. Vertical Manual Adjustment on the Pod Template

**Lab-only** example:

```bash
kubectl -n autoscaling-lab set resources deployment/hpa-demo \
  --containers=web \
  --requests=cpu=300m,memory=192Mi \
  --limits=cpu=600m,memory=384Mi
```

`set resources` patches the **Deployment Pod template**, triggering a standard rolling update so replacement Pods get the updated specs—this is **neither** VPA nor in-place resizing of existing Pods.

Verify:

```bash
kubectl -n autoscaling-lab rollout status deployment/hpa-demo \
  --timeout=180s

kubectl -n autoscaling-lab get deployment hpa-demo \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide
```

### 20.4. Comparing Aggregate Footprint Across Both Changes

Given 3 Pods:

```text
Before vertical adjustment:
  3 × 200m CPU request = 600m
  3 × 128Mi memory request = 384Mi

After:
  3 × 300m CPU request = 900m
  3 × 192Mi memory request = 576Mi
```

Pod count stayed fixed while total requested capacity climbed. Replacement Pods might require more node space during surge rollouts.

### 20.5. Returning the Lab to Source of Truth

To revert requests back to baseline, **do not** run only:

```bash
kubectl scale --replicas=1 ...
```

as that adjusts replicas alone. Re-apply `hpa-demo-workload.yaml` or use `set resources` to reset container resources explicitly.

If continuing with HPA afterward, re-apply `hpa-demo-autoscaler.yaml` **only after** verifying requests/metrics and confirming no pipeline conflicts over replicas.

---

## 21. Observing VPA Safely When Installed

> This section is **optional**. Never install VPA CRDs or controllers without platform approval. The goal is distinguishing recommendations from live Pod changes—never run `Auto`/`Recreate` on labs without a runbook.

### 21.1. Discover APIs

```bash
kubectl api-resources | grep -i verticalpodautoscaler

kubectl get verticalpodautoscalers -A
```

An unknown resource type simply means VPA isn't installed—**not a broken cluster**, and the HPA/node autoscaling parts remain independently valid.

### 21.2. Recommendation-Only VPA `Off` Manifest

File `hpa-demo-vpa-recommendations.yaml`:

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: hpa-demo-vpa
  namespace: autoscaling-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-demo
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: web
        controlledResources:
          - cpu
          - memory
        minAllowed:
          cpu: "50m"
          memory: "64Mi"
        maxAllowed:
          cpu: "1"
          memory: "1Gi"
```

Only when CRDs exist and platform policy permits:

```bash
kubectl apply --dry-run=server \
  -f hpa-demo-vpa-recommendations.yaml

kubectl apply -f hpa-demo-vpa-recommendations.yaml

kubectl -n autoscaling-lab get vpa hpa-demo-vpa

kubectl -n autoscaling-lab describe vpa hpa-demo-vpa
```

Some clusters support the shortname `vpa`; if unavailable, spell out the full kind:

```bash
kubectl -n autoscaling-lab get verticalpodautoscaler hpa-demo-vpa -o yaml
```

### 21.3. Reading Recommendations Accurately

Once enough usage history accrues, fields appear like:

```text
status.recommendation.containerRecommendations:
  containerName: web
  lowerBound: ...
  target: ...
  upperBound: ...
  uncappedTarget: ...
```

Exact field details depend on VPA release. `target.cpu: 300m` is strictly a recommendation. Under `Off`, VPA **never** alters Pod resources automatically—verify by checking live Pod and Deployment specs.

### 21.4. Why Might Recommendations Still Be Missing?

- Recommender has not accumulated sufficient history.
- VPA controller or metrics pipeline is unhealthy.
- Target Deployment doesn't exist or mismatches `targetRef`.
- Missing kubelet/usage metrics.
- Pods unready or too short-lived.
- RBAC/CRD/controller version incompatibilities.
- Recommender needs more observation cycles for confidence.

Never switch to `Auto` hoping to force recommendations faster. Wait and inspect controller docs and metrics.

### 21.5. Cleaning Up the Lab VPA Cleanly

```bash
kubectl -n autoscaling-lab delete verticalpodautoscaler \
  hpa-demo-vpa --ignore-not-found
```

Never delete production VPAs or cluster-wide VPA add-on controllers/CRDs.

---

## 22. Observing Node Autoscaling Without Forcing Scale-Out

Never spin up dozens of oversized Pods on managed clusters just to watch cloud bills grow and nodes boot. Inspect cluster capacity **read-only**, or trace any naturally occurring Pending Pod in your lab.

### 22.1. Inspect Nodes and Reservations

```bash
kubectl get nodes -o wide

kubectl top nodes

kubectl describe node NODE_NAME
```

Replace `NODE_NAME` with an actual node if RBAC allows.

Check:

- `Allocatable` CPU, memory, ephemeral-storage, and max pods.
- `Allocated resources` reserved by scheduled Pods.
- Node conditions (`Ready`, `MemoryPressure`, `DiskPressure`).
- Taints, labels, zones, and nodepool identifiers.
- Whether new nodes actually join during observation.

### 22.2. Inspect Pending Pods

```bash
kubectl -n autoscaling-lab get pods -o wide

kubectl -n autoscaling-lab get events \
  --sort-by=.lastTimestamp
```

For an actual Pending Pod:

```bash
kubectl -n autoscaling-lab describe pod PENDING_POD_NAME
```

Illustrative Event:

```text
0/2 nodes are available: 2 Insufficient cpu.
```

This shows the scheduler lacked a node with enough CPU headroom for the Pod's request. **It does not yet prove the autoscaler will add a node**, since matching nodepools, min/max bounds, cloud quotas, and autoscaler health must all permit it.

### 22.3. Node Autoscalers Expose No Single Standard API

Clusters may expose:

- Cluster Autoscaler Deployments, configs, and logs.
- Managed Kubernetes node-group autoscaling APIs.
- Karpenter `NodePool`/`NodeClaim` CRDs.
- Cloud-provider autoscaling policies and logs.
- Custom platform nodepool resources.

Never assume `kubectl get deployment cluster-autoscaler -n kube-system` exists on every cluster. Karpenter and managed services organize APIs, namespaces, and CRDs differently.

### 22.4. When Is a New Node Truly "Successful"?

Not simply when the cloud console shows a VM running:

```text
Provision request accepted
  ↓
VM/instance boots
  ↓
kubelet joins cluster
  ↓
Node Ready & CNI networking healthy
  ↓
Pod scheduled
  ↓
Image pulled & container started
  ↓
Pod Ready
  ↓
Real application traffic served
```

Application SLOs span the entire chain. A booted VM whose CNI DaemonSet stays unready or whose Pods hit `ImagePullBackOff` still adds zero capacity.

### 22.5. Scale-Down Is Not a Routine Lab Test

Node consolidation and draining evict Pods, wipe `emptyDir`, engage PDBs, and detach PVCs. Reading nodepool policies and watching events suffices for learning—never shrink `minSize` or drain live shared/production nodes just to watch scale-down happen.

---

## 23. How Autoscalers Interact with Quotas and Cluster Policies

### 23.1. Namespace `ResourceQuota`

A namespace quota might cap:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: quota-example
  namespace: app
spec:
  hard:
    pods: "10"
    requests.cpu: "4"
    requests.memory: "8Gi"
```

This is an **illustrative sample**, not something to create for the lab. If HPA wants 12 Pods while quota caps `pods: "10"`, ReplicaSet Pod creation fails admission.

Node autoscalers **cannot expand a namespace `ResourceQuota`** by launching more VMs. Work with the quota owner rather than quietly altering HPA min/max.

### 23.2. `LimitRange` and Admission Mutation

`LimitRange` rules inject default requests/limits or enforce min/max bounds. Pod templates omitting requests may get defaults stamped by admission or rejected outright. Always calculate HPA CPU utilization and scheduling fit from **post-admission live Pods**, not pre-apply local YAML.

If VPA recommends values outside a `LimitRange` or `ResourceQuota`, Pod replacements/resizes will be blocked by policy.

### 23.3. Pod Affinity/Anti-Affinity and Topology Spread

Given a Deployment:

```text
replicas=8
podAntiAffinity required per kubernetes.io/hostname
cluster has only 4 eligible schedulable nodes
```

Eight Pods cannot fit one-per-node across four nodes. A node autoscaler can add more nodes **only if** node groups allow growth; once nodepools hit max=4 or lack matching labels, the extra 4 Pods stay Pending.

Similarly, strict topology spread constraints can block Pods even with plentiful aggregate CPU if spare room sits in the wrong zone/node for skew limits.

### 23.4. Taints, Tolerations, and Node Selectors

If a Pod asks for:

```yaml
nodeSelector:
  workload: gpu
```

while the autoscaler can provision only:

```text
workload=general
```

adding general nodes helps zero. Autoscalers cannot satisfy specialized workload requirements unless compatible node templates exist with matching labels, taints, GPUs, and zones.

Design nodepools and autoscaler policies **before** expecting HPA to scale specialized workloads.

### 23.5. PodDisruptionBudget (PDB)

PDBs bound eligible **voluntary disruptions** submitted via the Eviction API during node drains, scale-downs, and upgrades:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-pdb
  namespace: app
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: api
```

**Never confuse a PDB with HPA `minReplicas`**:

- HPA `minReplicas` sets the desired replica floor when HPA runs.
- A PDB bounds voluntary Eviction-API disruptions, neither guaranteeing zero dropped requests nor protecting against crashes/node loss.
- PDBs do not block ordinary Deployment/HPA scale-in the way `kubectl drain` evictions behave.
- Node-autoscaler scale-down can be blocked by PDBs; verify your controller/provider's exact behavior.

### 23.6. StatefulSet and Volume Topology

If a node autoscaler adds a node in a different availability zone than a zonal PVC, Pods remain Pending due to volume node-affinity or attach constraints.

With StatefulSets, adding replicas also engages:

- `volumeClaimTemplates` and dynamic PVC provisioning.
- Storage capacity and `StorageClass` binding modes.
- Replica identity, quorum, membership, and data replication.
- Ordered startup and readiness checks.
- Backups and disaster recovery.
- PDBs and disruption limits.

Setting `replicas: 5` on a StatefulSet does not automatically make a database scale 5x safely.

---

## 24. Custom/External Metrics and KEDA: When CPU Misses Load

### 24.1. Why CPU Isn't Always the Right Signal

Consider a message consumer:

```text
Queue backlog = 100000 messages
Current consumer CPU = 20%
```

Low CPU often means consumers are blocked waiting on external DBs, networks, I/O, or brokers. As work piles up, CPU HPA **refuses to scale out** even while latency SLAs fail.

Better candidate signals include:

- Queue depth or backlog per worker.
- Kafka consumer lag.
- Requests per second or in-flight concurrent requests.
- Task processing duration.
- Measured saturation/latency signals when stable.
- Custom business work rates.

### 24.2. HPA External Metrics

`autoscaling/v2` supports Resource, Pods, Object, External, and ContainerResource metric types where supported by your cluster. External metrics require an adapter implementing the External Metrics API.

Conceptual example (do not apply directly):

```yaml
metrics:
  - type: External
    external:
      metric:
        name: queue_messages_ready
      target:
        type: AverageValue
        averageValue: "100"
```

This targets roughly **100 queued messages per replica** as exposed by the adapter. Metric names like `queue_messages_ready` are adapter-specific—verify sources, labels, freshness, units, and RBAC.

### 24.3. Event-Driven Scaling with KEDA

KEDA is an optional add-on supporting numerous event sources and managing underlying HPAs automatically, including scale-to-zero triggers when configured.

**Never assume KEDA is pre-installed.** Where present, verify:

- `ScaledObject` ownership over the generated HPA.
- Authentication to event/metric backends.
- Min/max replicas and activation thresholds.
- Polling intervals and cooldown periods.
- Cold-start latency from zero and readiness probes.
- Fallback behavior if metric sources fail.
- At-least-once message delivery idempotency in app code.

Never let KEDA and a separate manual HPA manage the same scale target concurrently.

### 24.4. Queue Backlog Scaling Still Hits Backend Bottlenecks

If workers are rate-limited by a shared DB, scaling from 3 to 30 increases DB pressure and failure rates. Pair backlog scaling with concurrency caps, backpressure, rate limits, exponential retries with jitter, and downstream sizing.

Backlog/latency scaling works only when **each added replica yields genuine throughput progress**.

---

## 25. SLOs, Load Testing, and Response Latency

### 25.1. Tie Metrics Directly to Application Performance

Good autoscaling targets serve clear objectives:

```text
P95 request latency < 300 ms
Error rate < 0.5%
Backlog processing delay < 2 min
CPU utilization avoids sustained throttling
```

These are **illustrative SLOs**, not universal rules. CPU-bound compute APIs often track CPU cleanly, whereas I/O-bound APIs benefit more from concurrency, latency, or queue signals.

### 25.2. Scale-Out Latency Combines Multiple Stages

Conceptual breakdown:

\[
T_{\text{ready-extra-capacity}} =
T_{\text{metrics}} +
T_{\text{HPA}} +
T_{\text{Pod/scheduler}} +
T_{\text{node provisioning if needed}} +
T_{\text{startup/readiness}}
\]

Not every stage runs strictly serially, yet the model captures **total reaction lag**.

If provisioning a VM takes minutes while a burst lasts 15 seconds, a node autoscaler **cannot rescue that burst reactively**. Maintain minimum replicas/pre-warmed nodes, queues, caches, rate limits, or scheduled pre-scaling when SLOs demand instant absorption.

### 25.3. Load Tests Must Have Hard Bounds

Never launch unbounded loops like:

```bash
while true; do curl https://production.example.com; done
```

against production or shared clusters—they trigger runaway autoscaling, surprise cloud bills, rate limits, and outages.

Our lab Job enforces:

```yaml
parallelism: 1
activeDeadlineSeconds: 120
```

paired with HPA `maxReplicas: 5`. Production load tests require change windows, observability, abort thresholds, and SRE/platform coordination.

### 25.4. Immediate Abort Signals During Load Tests

- Climbing error rates or timeouts impacting real users.
- Node `MemoryPressure` or `DiskPressure`.
- HPA pinned at ceiling with mass Pending Pods.
- Cloud quotas near exhaustion or node spend exceeding budget.
- Backend DB, cache, or queue saturation.
- Security/network-policy alerts or Kubernetes API throttling.
- Absence of active monitoring or rollback capability.

Never push load harder hoping "the cluster will heal itself." Autoscaling cannot safeguard arbitrary overload.

## 26. Troubleshooting: Pinpointing the Right Controller and Bottleneck

### 26.1. Symptom Matrix

| Symptom | First Mechanism / Layer to Check | Key Diagnostic Question |
| --- | --- | --- |
| `kubectl get hpa` shows `<unknown>` | HPA → Metrics API | Are `metrics-server`, requests, and Pod readiness healthy? |
| High HPA metric yet desired stays flat | HPA controller / `behavior` | Hit `maxReplicas`, inside tolerance, rate-limited, or missing metric? |
| HPA desired climbs yet Deployment Pods stay low | Deployment / ReplicaSet / API admission | ResourceQuota, `ReplicaFailure`, or image/Pod creation blockers? |
| New Pods `Pending: Insufficient cpu` | Scheduler & node autoscaler | Compatible nodepool, spare quota, and room under `maxSize`? |
| Pods Pending despite low `kubectl top` node CPU | Requests vs. runtime usage | How much node allocatable remains unreserved by requests? |
| Pods Pending due to taints/affinity | Scheduler / nodepool templates | Does autoscaler offer nodes with matching labels/tolerations? |
| Pods `CrashLoopBackOff` after scaling | Application | Bad config, downstream overload, startup bugs, or memory? |
| Pods `OOMKilled` despite HPA scale-out | Per-Pod memory / rightsizing | Are memory limits, heap leaks, or per-request state sized right? |
| High CPU throttling and latency | CPU limits & app | Limits too tight, or can more replicas split load? |
| VPA CRD returns `unknown resource type` | Cluster add-on | Is VPA actually installed and enabled? |
| VPA populates target yet Pods keep old requests | VPA `updateMode` | Set to `Off`/`Initial` or awaiting recreate/rollout? |
| VPA churns Pods continually, hurting availability | VPA updater & constraints | Update frequency, `min/maxAllowed`, PDBs, startup time? |
| Nodepool skips scale-up during high node CPU | Node autoscaler trigger | Are there eligible unschedulable Pending Pods? |
| Nodepool expands yet new Pods stay Pending | Scheduler / CNI / cloud | Node Ready, taints, zones, labels, CNI, or image pulls? |
| Nodepool skips scale-down while idle | Consolidation / draining | PDBs, local storage, min nodes, scheduling fit, cost rules? |
| HPA replicas oscillate wildly | Metric feedback | Metric noise, VPA shifting CPU requests, or weak stabilization? |
| HPA hits max yet latency stays above SLO | App / backend capacity | DB, queue, memory, or node saturation? |
| Adding Pods spikes DB errors | Downstream | Connection pool caps, rate limits, throughput ceiling? |
| Autoscaler works yet cloud bill spikes | Capacity & cost guardrails | Min/max bounds, oversized requests, idle nodes, topology fragmentation? |
| Long Job queues despite low CPU | Wrong scaling metric | Need backlog/lag metrics, KEDA, or External Metrics? |
| Scale-in drops active requests | App graceful termination | `SIGTERM`, connection draining, readiness/termination timing? |

**Never tweak every threshold simultaneously.** State one causal hypothesis, verify telemetry, and prove each change improved throughput, latency, or availability.

### 26.2. Runbook: HPA Lacks Metrics

Inspect:

```bash
kubectl -n autoscaling-lab get hpa hpa-demo -o yaml

kubectl -n autoscaling-lab describe hpa hpa-demo

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide

kubectl -n autoscaling-lab get deployment hpa-demo \
  -o jsonpath='{.spec.template.spec.containers[*].resources}{"\n"}'

kubectl -n autoscaling-lab top pods -l app=hpa-demo

kubectl -n autoscaling-lab get events \
  --sort-by=.lastTimestamp
```

Checklist:

1. Does the HPA live in the same namespace as the target?
2. Does `scaleTargetRef` name the exact existing workload?
3. Does the Deployment have Ready Pods, or are all Pending/Starting?
4. Do all evaluated containers define CPU requests?
5. Is the Metrics API healthy and returning values?
6. Do HPA conditions report `FailedGetResourceMetric`, `FailedComputeMetricsReplicas`, or another error?
7. Does any admission policy or conflict affect the `scale` subresource?
8. Have controller sync and metrics scrape intervals elapsed?

If `metrics-server` is down, **manual approved replica scaling is a temporary mitigation**, never a fix for missing HPA telemetry.

### 26.3. Runbook: HPA Raises Desired Replicas Without Raising Ready Pods

```bash
kubectl -n autoscaling-lab get deployment hpa-demo

kubectl -n autoscaling-lab describe deployment hpa-demo

kubectl -n autoscaling-lab get replicasets

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide

kubectl -n autoscaling-lab get events \
  --sort-by=.lastTimestamp
```

Triage by stage:

- Pod not created: quotas, admission, ReplicaSet failure, controller faults.
- Created yet Pending unscheduled: `FailedScheduling`, node constraints, resource requests.
- Scheduled yet sandbox fails: CNI/IPAM or volume mounts.
- `ContainerCreating`: image pull, volume attach, runtime errors.
- Running yet NotReady: startup/readiness probes, dependencies, app crash.
- Ready yet serving zero traffic: Service selector/EndpointSlices, load balancing, `NetworkPolicy`.

Each layer requires its own fix; never slash CPU targets hoping HPA fixes scheduling.

### 26.4. Runbook: Pods Pending Due to Scheduling

Inspect Pod:

```bash
kubectl -n autoscaling-lab describe pod PENDING_POD_NAME
```

And Nodes:

```bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
```

Verify:

- `requests.cpu`/`memory`/`ephemeral-storage` and extended resources.
- Node `Allocatable` vs. `Allocated resources`.
- Node selectors, required affinity, taints/tolerations, topology spread.
- Volume node affinity and PVC zones.
- Nodepool provider limits, `maxSize`, instance shapes, cloud quotas.
- Autoscaler logs/Events via platform permissions.

If one Pod asks for 8Gi while every permitted pool maxes at 4Gi, **adding more small nodes solves nothing**. Adjust either Pod sizing or allowed instance shapes.

### 26.5. Runbook: VPA Recommendations Not Applied

```bash
kubectl -n autoscaling-lab get verticalpodautoscaler \
  hpa-demo-vpa -o yaml
```

If the API exists, inspect:

- `updatePolicy.updateMode`.
- `status.recommendation`.
- Current live Pod spec resources.
- VPA updater and admission controller health.
- `resourcePolicies` `minAllowed`/`maxAllowed`.
- VPA Events, PDBs, quotas, or admission rejections.
- Whether updates demand Pod recreation or use supported in-place resizing.

Under `Off`, **leaving live Pods untouched is the expected behavior**. Never flip blindly to `Auto` without a runbook.

### 26.6. Runbook: Node Autoscaler Unresponsive

Ask first:

> **Are there genuinely *unschedulable* new Pods that an authorized node shape could fit?**

If no, the node autoscaler likely has no reason to scale out.

If yes:

1. Read `FailedScheduling` reasons.
2. Identify which node group/provisioner offers compatible labels, taints, and resources.
3. Check `maxSize`, cloud quotas, regional VM stock, and IAM permissions.
4. Check storage, zone, and GPU constraints.
5. Inspect autoscaler/provider Events and logs within granted scope.
6. Once new nodes join, check `Ready`, CNI, and DaemonSets.
7. Confirm Pods advance Pending → Running → Ready.
8. Audit cloud spend and provisioned-yet-unused headroom.

**Never assume Cluster Autoscaler reads `%CPU` from `kubectl top node` to scale out nodes.**

---

## 27. Three-Layer Capacity Planning, Cost, and Efficiency

### 27.1. Requests Determine Compute Capacity Footprint

Suppose:

```text
Pods: 20
CPU requests/Pod: 500m
Memory requests/Pod: 512Mi
```

Total workload requests:

\[
20 \times 0.5 = 10 \text{ CPU cores}
\]

\[
20 \times 512\text{Mi} = 10240\text{Mi} = 10\text{Gi}
\]

These are **requests**, not live runtime usage. Sizing real node capacity must also reserve room for system reservations, `kube-system`, DaemonSets, bin-packing fragmentation, `allocatable` vs. raw specs, and rolling-update surge.

### 27.2. HPA Scale-Out Multiplies Total Requested Resources

Scaling from 20 to 40 Pods doubles reservations:

```text
Total CPU requests:    10 cores → 20 cores
Total memory requests: 10Gi     → 20Gi
```

Without spare node headroom, node autoscalers launch new nodes. If the app actually bottlenecks on a DB, extra nodes inflate bills with zero throughput gain.

### 27.3. VPA Rightsizing Cuts Reservation Waste

Suppose 40 Pods each request 500m while profiling/p95 peaks show 200m suffices plus a safety margin:

```text
Before: 40 × 500m = 20 cores requested
After:  40 × 250m = 10 cores requested
```

Choosing 250m instead of exactly 200m retains headroom. This **may** allow node autoscalers to shrink excess compute—though savings aren't automatic if:

- Fragmentation stops Pods consolidating onto fewer nodes.
- Memory or storage bounds dominate placement.
- DaemonSets and topology rules pin nodes alive.
- PDBs or local storage block drains.
- Committed/reserved pricing differs from raw core counts.

### 27.4. Node Costs Move in Step Functions, Not Smooth Linear Curves

Adding 100m CPU request costs zero extra VMs if existing nodes hold spare room. Once the entire pool fills up, one additional Pod forces provisioning a **whole new VM**.

Conversely, trimming requests on one Pod shrinks zero cloud bills unless a full node can drain and terminate. Weigh packing efficiency, minimum pool sizes, billing commitments, and consolidation rules.

### 27.5. Memory Headroom and OOM Protection

Memory demand shifts abruptly and cannot be sized from simple averages. Size limits around JVM heaps, Go GC, native buffers, caches, and batch peaks alongside OOM telemetry.

Pair VPA memory recommendations with OOM rates, p99 memory, node `MemoryPressure`, request/limit policies, and app profiling. Scaling Pod counts via HPA never eliminates single-Pod memory sizing.

### 27.6. Autoscaling with Spot / Preemptible Nodes

Node provisioners can leverage cheaper Spot/preemptible instances per platform policy, carrying higher interruption risk. Workloads running there require:

- Disruption tolerance, graceful shutdown, and realistic PDBs.
- Replicas spread across failure domains.
- Idempotent job retries.
- On-Demand baseline capacity for strict SLOs.
- Clear Pod priorities and preemption rules.

Never leave a scale-critical workload exposed exclusively to a Spot pool that can disappear during urgent load spikes.

---

## 28. Real-World Scenarios: Which Scaling Action Fits?

### 28.1. Scenario A — High-CPU Stateless API with Spare Cluster Room

**Signals:**

```text
API replicas=2
HPA CPU metric ~95% of requests, target 60%
Pods Ready, request latency rising
Nodes have free unallocated request capacity
```

**Right move:** Let HPA add replicas. Verify Service/EndpointSlices, DB capacity, load balancing, and resource limits. Node autoscaling likely isn't needed while existing nodes hold space.

**Wrong move:** Using VPA to bump CPU requests alone without throughput analysis—that lowers percentage utilization artificially without adding parallel request workers.

### 28.2. Scenario B — Single-Pod App Where Each Request Needs Heavy Memory

**Signals:**

```text
Replicas=1
Pod OOMKilled at 256Mi memory limit
Single request needs ~350Mi
Cannot split one request's memory across Pods
```

**Right move:** Rule out leaks vs. real peaks, raise per-Pod memory requests/limits, and ensure nodes fit larger Pods. VPA can inform recommendations; vet restart/resize impacts if automated.

**Wrong move:** Scaling to 10 replicas while leaving the 256Mi memory limit untouched—every replica still OOMs on those requests.

### 28.3. Scenario C — HPA Scales Replicas Yet Pods Sit Pending

**Signals:**

```text
HPA desired=8
Deployment Ready=4
4 Pods Pending: Insufficient cpu
```

**Right move:** Check scheduler requests, node groups, and node autoscaler health. Provisioning nodes helps if valid pools and quotas remain. Right-size requests if inflated specs waste capacity.

**Wrong move:** Bumping HPA `maxReplicas` from 8 to 100 while new Pods cannot even schedule.

### 28.4. Scenario D — Nodes at 90% Runtime CPU Yet Zero Pending Pods

**Signals:**

```text
Node CPU usage ~90%
No unschedulable Pods
All workloads have fixed replicas
```

**Explanation:** Unschedulable-triggered CAs will not add nodes because all Pods already scheduled cleanly.

**Right move:** Evaluate app SLOs and throttling. Add HPA if extra parallel replicas help, tune limits/requests/performance, or leave capacity unchanged if steady load runs fine within SLO.

### 28.5. Scenario E — Low Node CPU Yet Pods Pending on Requests

**Signals:**

```text
Node actual CPU=20%
Node allocated CPU requests=95%
New Pod CPU request=500m
```

**Explanation:** The scheduler reserves requests against `Allocatable`, not instantaneous runtime CPU.

**Right move:** Audit inflated requests with VPA recommendations/profiling, or expand node capacity if requests reflect real peaks. Never ignore scheduler math claiming "the node has 80% CPU idle."

### 28.6. Scenario F — Huge Queue Backlog, Low Consumer CPU

**Signals:**

```text
Queue backlog=200000
Consumer CPU=15%
DB calls hitting rate limits
```

**Right move:** Investigate the DB bottleneck, queue behavior, retries, and concurrency first. CPU HPA won't trigger; use queue-lag/KEDA/External metrics **only after** confirming added consumers actually make progress without crushing the DB.

### 28.7. Scenario G — VPA Causes HPA Oscillation

**Signals:** CPU-utilization HPA paired with `VPA Auto` bumping CPU requests—HPA drops replicas, per-Pod load climbs, VPA adjusts again.

**Right move:** Separate loops—use `VPA Off` recommendations merged via PRs while CPU HPA manages replicas, or drive HPA via external metrics while VPA tunes bounded requests. Never leave competing controllers unowned.

### 28.8. Scenario H — New Node Joins Yet Pods Remain Unready

**Signals:**

```text
Cloud instance provisioned
Node Ready=True
Pod ContainerCreating: mount volume failed
```

**Right move:** Troubleshoot CSI, availability zones, PVCs, and volume attachments. Compute capacity is ready while storage constraints block startup—stop adding compute nodes.

### 28.9. Scenario I — Scale-In Drops Active Requests

**Signals:** Load falls, HPA shrinks rapidly, gRPC streams disconnect abruptly.

**Right move:** Tune `scaleDown` stabilization/rates, `terminationGracePeriodSeconds`, `preStop`/graceful shutdown, readiness/EndpointSlice sync, and client retries. Long-lived connections need draining-aware architecture.

### 28.10. Scenario J — HPA Hits Max Yet Total Latency Keeps Climbing

**Signals:**

```text
HPA replicas=10/10
All Pods Ready
DB p99 latency rising
```

**Right move:** Fix downstream bottlenecks; raising HPA max often worsens DB collapse. Add backpressure, rate limits, caching, or batching—and apply VPA/architectural scaling to the DB if the DB itself is starved.

### 28.11. Scenario K — Nodepool Scale-Down Blocked by PDB

**Signals:** Node sits nearly idle, yet the autoscaler cannot evict its Pod due to a PDB with zero spare replicas.

**Right move:** Never delete PDBs solely to save money. Review min replicas, rollout strategies, placement, and PDB `minAvailable` against availability targets.

### 28.12. Scenario L — Predictable Scheduled Traffic Peaks

**Signals:** Every morning at 09:00 traffic jumps 5x; node provisioning takes minutes, breaching early-peak SLOs.

**Right move:** Pre-warm/schedule capacity ahead of peaks with guardrails, higher `minReplicas`, or node headroom/reservations per platform tools. Let HPA handle variance rather than expecting scale-from-zero VM boots instantaneously.

---

## 29. Calculation Exercises & Self-Check Questions

### Exercise 1 — Classify the Scaling Action

```text
A. Deployment replicas 3 → 8
B. Container CPU request 100m → 300m
C. Nodegroup desired nodes 2 → 4
```

**Answer:** A is horizontal Pod scaling; B is vertical resource adjustment; C is node/cluster scaling.

### Exercise 2 — Basic HPA Math

```text
CurrentReplicas=4
Average CPU utilization=90%
Target utilization=60%
```

**Answer:** \(\lceil 4 \times 90/60 \rceil = 6\) replicas before bounds/behavior rules.

### Exercise 3 — HPA Scale-In

```text
CurrentReplicas=8
Current metric=25%
Target=50%
```

**Answer:** Mathematical result is 4 replicas. Live HPA may delay reduction due to stabilization, tolerance, and rate policies.

### Exercise 4 — CPU Requests vs. Usage

```text
CPU request=200m
CPU limit=800m
CPU usage=140m
```

**Answer:** HPA CPU utilization relative to request is 70%, not 17.5%.

### Exercise 5 — CPU Utilization Above 100%

```text
CPU request=100m
Actual CPU usage=150m
```

**Answer:** 150% of request is completely valid because requests are not CPU caps.

### Exercise 6 — Node Requests vs. Runtime CPU

```text
Node allocatable CPU=2000m
Already allocated CPU requests=1850m
Actual CPU usage=300m
New Pod CPU request=500m
```

**Answer:** Only 150m unallocated request headroom remains, leaving the Pod Pending despite low actual CPU.

### Exercise 7 — HPA Desired vs. Ready

```text
HPA desired=10
Deployment Ready=6
```

**Answer:** You cannot report 10 ready replicas. Inspect Pending/unready Pods, Events, node capacity, and endpoints.

### Exercise 8 — Between HPA and Node Autoscaler, Which Creates Pods?

**Answer:** HPA updates desired replicas; Deployment/ReplicaSet controllers create Pods; node autoscalers provision nodes rather than setting Deployment replicas directly.

### Exercise 9 — Does High Node CPU Always Trigger Node Scaling?

**Answer:** No. Unschedulable-driven CA requires Pending Pods that cannot fit existing nodes yet match a viable node group.

### Exercise 10 — What Is `VPA Off` For?

**Answer:** Observing resource recommendations without automatically altering running Pods' resources.

### Exercise 11 — Does `VPA Auto` Always Resize In Place?

**Answer:** No. Depends on VPA release, Kubernetes feature support, policies, and resource types; often Pods must be recreated.

### Exercise 12 — How Does CPU-Utilization HPA React When VPA Bumps CPU Requests?

**Answer:** At constant CPU usage, utilization % vs. request drops, prompting HPA to reduce replicas and risking feedback oscillation.

### Exercise 13 — Tight CPU Limits Causing Throttling

**Answer:** Profile throttling/app behavior, adjust per-Pod limits/requests sensibly, or scale replicas if work parallelizes; adding nodes alone will not remove per-Pod CPU limits.

### Exercise 14 — One Request Needs 1Gi RAM While Pod Limit Is 512Mi

**Answer:** Adding replicas will not let one Pod serve a 1Gi request; increase per-Pod memory/adjust architecture on compatible nodes.

### Exercise 15 — Does `minReplicas=2` Guarantee 2 Ready Pods?

**Answer:** No. It sets HPA's desired replica floor; Pods can still stay Pending, NotReady, or CrashLooping.

### Exercise 16 — Is KEDA Scale-to-Zero Built Into CPU HPA?

**Answer:** No. KEDA is an event-driven add-on; standard CPU HPA cannot scale up from zero Pods when no Pods emit CPU telemetry.

### Exercise 17 — Deep Queue Backlog, Low CPU

**Answer:** Inspect queue lag/backlog metrics and downstream limits; CPU HPA likely mismatches the real workload bottleneck.

### Exercise 18 — Pods Pending Because of a Zonal PVC

**Answer:** Node autoscaling helps only if compatible nodes spin up inside the PVC's allowed zone and storage attaches cleanly; adding nodes in other zones solves nothing.

### Exercise 19 — Namespace Quota Caps at 5 Pods While HPA Wants 10

**Answer:** HPA raises desired, while ReplicaSet Pod creation fails admission under quota; adding nodes cannot lift namespace quotas.

### Exercise 20 — HPA and Manual `kubectl scale` Running Together

**Answer:** Both write to the same scale target; HPA overwrites manual counts on subsequent syncs. Assign clear single ownership.

### Exercise 21 — Raising Deployment Resource Requests Manually

**Answer:** Patching the Pod template triggers a rolling update to new Pod revisions—potentially surging and going Pending on resources—rather than VPA in-place resizing.

### Exercise 22 — 10 Pods × 250m CPU Requests

**Answer:** 2500m = 2.5 CPU cores requested total, excluding other Pods and node overhead.

### Exercise 23 — 20 Pods × 512Mi Memory Requests

**Answer:** 10240Mi = 10Gi total memory requested.

### Exercise 24 — Does a PDB Replace HPA `minReplicas`?

**Answer:** No. PDBs bound certain voluntary disruptions; HPA sets desired replica floors.

### Exercise 25 — VPA Target Suggests 300m While Pods Keep 100m

**Answer:** Recommendations may be unapplied under `Off`/`Initial`, or blocked by policies/updater/admission/resize limits—not proof VPA broke.

### Exercise 26 — Why Isn't 80% Node CPU Usage Enough to Prove Missing Capacity?

**Answer:** The scheduler tracks per-node requests alongside memory, max pods, taints/affinity, volumes, and system reservations.

### Exercise 27 — Node Autoscaler Adds Nodes Yet Pods Stay Unready

**Answer:** Inspect Node Ready/CNI, Pod scheduling, storage mounts, image pulls, startup, readiness, and Service endpoints—VM boot is only half the path.

### Exercise 28 — HPA Hits Max While DB Starts Rate-Limiting

**Answer:** Bottleneck shifted downstream; raising `maxReplicas` makes pressure worse—add concurrency caps, backpressure, and DB capacity.

### Exercise 29 — Good VPA Memory Recommendations Under Zero-Downtime Needs

**Answer:** Check in-place resize support, PDBs, replica counts, readiness, and controlled rollouts; without safe live resize support, stick to `Off` plus planned rollouts.

### Exercise 30 — Picking Metrics for an HTTP API vs. Queue Worker

**Answer:** HTTP APIs often pair well with CPU, QPS, concurrency, or latency per workload profile; queue workers fit per-worker backlog/lag and throughput—confirm metrics mirror true saturation.

### Exercise 31 — Scale-In Happens Yet Nodes Stay Up

**Answer:** Nodes may host other Pods, hit pool `minSize`, suffer fragmentation, hold zonal PVs, or stay protected by PDBs and consolidation cooldowns.

### Exercise 32 — Guardrails Required for Production Load Tests

**Answer:** Change approvals, capped max replicas/nodepools, request rate and time caps, error budgets, spend ceilings, abort criteria, observability, and rollback plans.

---

## 30. Production Autoscaling Readiness Checklist

### 30.1. Before Configuring HPA / VPA / Node Autoscalers

| Area | Verification |
| --- | --- |
| **SLO targets** | What are the latency, error, and backlog goals? |
| **Workload architecture** | Stateless/parallelizable? Stateful quorum? Side effects? |
| **Metrics** | Resource metrics or custom/external? Freshness, labels, units accurate? |
| **Requests/limits** | CPU/memory/ephemeral specs realistic? |
| **HPA ownership** | Does any pipeline overwrite `.spec.replicas`? |
| **HPA min/max** | Aligned with capacity, spend, and resilience? |
| **HPA behavior** | Scale-up/down rates and stabilization tuned for traffic shapes? |
| **Readiness/startup** | Do new replicas serve cleanly once marked Ready? |
| **Graceful scale-in** | `SIGTERM`, long-lived streams, draining, retries handled? |
| **VPA support** | VPA installed? Update mode and recreate/in-place rules clear? |
| **HPA+VPA compatibility** | Avoiding coupled CPU-request/utilization feedback? |
| **Node autoscaler** | Nodepool shapes, min/max, quotas, IAM, zones, rules ready? |
| **Scheduling** | Selectors/taints, affinity/topology, PVCs, GPUs consistent? |
| **Quotas/PDBs** | Will ResourceQuotas/LimitRanges/PDBs block scaling or drains? |
| **Dependencies** | Can DBs, caches, and brokers absorb peak concurrency? |
| **Cost** | Reservations, cloud quotas, Spot interruptions, budget alerts set? |
| **Observability** | Tracking HPA desired, Ready Pods, Pending reasons, node counts? |
| **Rollback** | Clear owner to kill test load and revert HPA/sizing/node rules? |

### 30.2. Safe Rollout Sequence

```text
1. Record baseline throughput, latency, CPU, memory, and saturation
2. Verify CPU requests/limits and metrics pipelines
3. Test manual scale-out in capacity-backed staging
4. Create HPA with min/max bounds and behavior guardrails
5. Run bounded load tests comparing HPA desired vs. Ready Pods
6. Verify scheduler placement and node autoscaler bounds/quotas
7. Evaluate VPA Off recommendations over representative windows
8. Roll out per-Pod resource changes with reviews and resize plans
9. Test scale-in, graceful shutdown, PDBs, and dependency behavior
10. Set alerts for stuck HPA, Pending Pods, OOMs, saturation, and spend
11. Codify manifests/ownership in GitOps source of truth
12. Document runbooks, on-call ownership, and abort/rollback triggers
```

### 30.3. Signals Worth Alerting On

- HPA `ScalingActive=False` or prolonged missing metrics.
- HPA `desiredReplicas == maxReplicas` while latency/errors/backlog stay elevated.
- Sustained gap between desired and available replicas.
- Pending/`FailedScheduling` Pods exceeding thresholds.
- Nodepools pinned at `maxSize`, provisioning failures, or cloud quota caps.
- `OOMKilled`, severe CPU throttling, restarts, or `MemoryPressure`.
- Stalled Deployment rollouts or failing readiness.
- VPA updater triggering frequent evictions or out-of-policy sizing.
- Node drains/scale-downs blocked indefinitely by PDBs or local storage.
- Abnormal node-count or cloud spend spikes.
- Rising backend DB/broker/queue latency or rate limits during app scale-out.

**A single CPU target never substitutes for an SLO dashboard.** Autoscalers can hit metric targets while users experience severe latency.

---

## 31. Lab Cleanup: Delete Only What You Created

> Check context and namespace before deleting anything. **Never run `kubectl delete ... --all` in shared or production namespaces.** Confirm `autoscaling-lab` is your dedicated lab namespace containing no other users' resources.

### 31.1. Inspect Active Objects

```bash
kubectl config current-context

kubectl -n autoscaling-lab get hpa
kubectl -n autoscaling-lab get deployment,service,job,pods

kubectl -n autoscaling-lab get verticalpodautoscalers
```

If VPA is absent, `get verticalpodautoscalers` fails cleanly—do not modify cluster CRDs just for cleanup.

### 31.2. Delete Load Job First

```bash
kubectl -n autoscaling-lab delete job hpa-load \
  --ignore-not-found
```

Deleting the Job cleans up its managed Pod per Kubernetes cascading rules. Target solely the lab Job name.

### 31.3. Delete Lab HPA or VPA If Present

```bash
kubectl -n autoscaling-lab delete hpa hpa-demo \
  --ignore-not-found
```

Only if VPA exists and you created it:

```bash
kubectl -n autoscaling-lab delete verticalpodautoscaler \
  hpa-demo-vpa --ignore-not-found
```

Skip the VPA command if VPA CRDs are absent—never delete cluster-wide VPA controllers or CRDs.

### 31.4. Delete Lab Deployment and Service

```bash
kubectl -n autoscaling-lab delete deployment hpa-demo \
  --ignore-not-found

kubectl -n autoscaling-lab delete service hpa-demo-svc \
  --ignore-not-found
```

Verify metadata/ownership before deleting if unsure—never remove real app workloads.

### 31.5. Delete Namespace Based on Ownership

Only if you created `autoscaling-lab` yourself and verified nothing else needs preserving:

```bash
kubectl delete namespace autoscaling-lab
```

Remember `kubectl get all` omits resources like Secrets, PVCs, and ConfigMaps; verify on shared clusters before deleting namespaces. Never delete nodepools, as this HPA lab modified no nodepools.

### 31.6. Lab Cleanup Is Not Production Rollback

In production, HPA/VPA/nodepools follow formal source-of-truth ownership:

- Deleting an HPA halts dynamic traffic scaling.
- Scaling a Deployment down does not revert modified Pod resources.
- Deleting a `VPA Auto` leaves existing Pods with previously mutated requests.
- Shrinking nodepools risks data and uptime impacts.
- Cloud autoscalers may reconcile node counts right back per policy.

Handle production rollbacks through reviewed change management and monitoring rather than lab deletion commands.

---

## 32. Summary: Choosing the Right "What to Scale"

### 32.1. Quick-Reference Table

| If You Observe... | First Mechanism to Inspect | What It Does **Not** Do Automatically |
| --- | --- | --- |
| Parallelizable API with high CPU/load per Pod | HPA adding replicas | Does not raise per-Pod CPU/memory requests |
| Single Pod OOMing or mis-sized requests/limits | VPA / per-Pod rightsizing | Does not add nodes or cure memory leaks |
| Pods unschedulable due to expandable capacity shortage | Node autoscaler | Does not raise Deployment replicas |
| High node CPU with zero unschedulable Pods | HPA / app profiling | CA is not forced to add nodes |
| High HPA desired yet few Ready Pods | Scheduler, quotas, startup/health, node autoscaler | HPA does not ensure Pods become Ready |
| Deep queue lag despite low CPU | Custom/external metrics, KEDA if installed | CPU HPA ignores queue backlog by default |
| Scale-out overloads the database | Downstream capacity, rate limits, architecture | Extra app replicas do not scale DB throughput |
| Nodes stay up after HPA scale-in | PDBs, packing, `minSize`, zones, consolidation | HPA never deletes nodes directly |

### 32.2. Decision Workflow

```mermaid
flowchart TD
    START["Workload misses SLO or needs capacity?"] --> A{"Does each Pod have healthy CPU/RAM sizing?"}
    A -->|"No: OOM / throttling / wrong requests"| V["Right-size Pod resources: VPA or manual edit"]
    A -->|"Yes"| B{"Can work parallelize across more replicas?"}
    B -->|"Yes"| H["HPA / event-driven scale"]
    B -->|"No"| ARCH["Optimize app, vertical sizing, sharding, architecture"]
    H --> C{"Do new Pods schedule & pass Ready?"}
    V --> C
    C -->|"No: expandable node shortage"| N["Node autoscaler + nodepool provisioning"]
    C -->|"No: other blocker"| FIX["Debug quotas/affinity/PVC/CNI/image/readiness"]
    C -->|"Yes"| SLO["Re-measure latency, errors, throughput & cost"]
    N --> C
    SLO --> D{"SLOs met & cost acceptable?"}
    D -->|"Yes"| DONE["Maintain monitoring & guardrails"]
    D -->|"No"| START
```

### 32.3. Six Core Principles

1. **HPA changes Pod count, VPA changes per-Pod resource size, and node autoscalers change node capacity.**
2. **CPU-utilization HPA divides by Pod requests**; request sizing is inseparable from HPA design.
3. **Node autoscalers react primarily to unschedulable Pod demand**, not raw runtime CPU percentages alone.
4. **Desired replicas are not Ready replicas**, and Ready replicas do not guarantee SLOs if dependencies bottleneck.
5. **HPA and VPA require metric/ownership coordination**; pairing CPU-utilization HPA with automated CPU-request VPA risks oscillation.
6. **Reliable autoscaling demands app readiness, accurate requests, feasible scheduling constraints, SLO/cost guardrails, and clear rollback plans.**

**Conclusion:** When performance degrades, resist reflexively adding nodes or replicas. Pinpoint the actual constraint: **more parallel workers**, **more CPU/RAM per worker**, or **more cluster nodes to host those workers**. Kubernetes separates those three axes across distinct controllers linked through metrics, the scheduler, and kubelets. Trustworthy autoscaling brings new Pods cleanly to Ready, shields applications and dependencies, balances responsiveness against spend, and measures user outcomes rather than object counts.

### References

- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — HPA mechanics, formulas, readiness, behavior, and metrics.
- [Kubernetes — HPA Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) — Hands-on Deployment/Service and CPU-load walkthrough.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests, limits, scheduling, and resource behavior.
- [Kubernetes — Assign CPU Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/) — CPU requests/limits, throttling, and verification.
- [Kubernetes — Assign Memory Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/) — Memory limits and OOM handling.
- [Kubernetes — Node Autoscaling](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/) — Node capacity and scaling principles.
- [Kubernetes Autoscaler Project](https://github.com/kubernetes/autoscaler) — Cluster Autoscaler, VPA, and release documentation.
- [Vertical Pod Autoscaler](https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler) — VPA components, policies, and recommendations.
- [Kubernetes — Pod Scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) — Scheduler and Pod placement.
- [Kubernetes — Pod Disruption Budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/) — Disruption limits during drains and scale-downs.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — Namespace Pod and resource ceilings.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — Per-Pod/container defaults and bounds.
- [Kubernetes — Metrics APIs](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/) — Resource metrics pipeline.
- [Metrics Server](https://github.com/kubernetes-sigs/metrics-server) — Kubernetes Resource Metrics API implementation.
- [KEDA Documentation](https://keda.sh/docs/) — Event-driven autoscaling add-on documentation.
- [Karpenter Documentation](https://karpenter.sh/docs/) — Node provisioning and consolidation with Karpenter.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Replica counts, rollouts, and Pod availability.
