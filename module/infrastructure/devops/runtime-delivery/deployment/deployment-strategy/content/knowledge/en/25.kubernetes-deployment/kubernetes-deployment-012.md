# Coordinating HPA, the Scheduler, and Cluster Capacity During Rollouts

In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, safe rollouts on Kubernetes depend simultaneously on how many Pods need to run, whether Pods can be placed onto nodes, and actual cluster capacity. Horizontal Pod Autoscaler (HPA) can scale desired replicas up or down with load; the Deployment controller creates surge Pods and replaces old Pods per its rollout strategy; the scheduler decides whether suitable nodes exist for new Pods; and Cluster Autoscaler or an equivalent node provisioner can add capacity when the cluster runs short of resources.

Configuring HPA and Rolling Update separately without calculating total resources can cause HPA to add Pods right as the rollout needs surge Pods. New Pods turn Pending due to missing CPU, memory, quota, or matching topology. Conversely, scaling replicas down too aggressively mid-rollout can starve the service of capacity or concentrate traffic onto remaining Pods. Therefore, establish a capacity budget for peak load plus rollout, understand each controller's role, align scaling thresholds with rollout batches, and track scheduling/availability status throughout the release.

This lesson helps learners calculate required capacity when HPA scales concurrently with rollouts, understand how the scheduler relies on resource requests and node constraints, set accurate expectations for Cluster Autoscaler, design HPA behavior alongside Deployment strategies, troubleshoot Pending/Unschedulable Pods, prevent scale-down capacity shortages, and apply these principles to Recreate, Rolling Update, Blue-Green, and Canary.

## 1. Four Components and Their Responsibilities

| Component | Responsibility | Cannot resolve on its own |
|---|---|---|
| HPA | Adjusts desired workload replicas based on CPU, memory, custom, or external metrics | Does not create nodes, guarantee Pod scheduling, or control traffic weights directly |
| Deployment controller | Creates/manages ReplicaSets and swaps Pods per Recreate or RollingUpdate; enforces `maxSurge` and `maxUnavailable` | Does not add CPU/memory to the cluster or evaluate business quality |
| `kube-scheduler` | Selects suitable nodes for unscheduled Pods based on requests and constraints | Cannot fix impossible resource requests, affinities, quotas, or invalid Pod configs |
| Cluster Autoscaler / node provisioner | Adds nodes for unschedulable Pods matching node group/provisioning policies; may scale down idle nodes | Cannot fix unsatisfiable constraints, cannot supply instant capacity, and does not replace HPA |

These components operate independently yet act on the same workload. HPA updates desired replicas; Deployment translates desired replicas into Pods; the scheduler finds places for Pods; the node autoscaler reacts when Pods cannot schedule due to expandable capacity shortages.

```mermaid
flowchart TD
    A[Metrics: CPU / memory / custom] --> B[HPA computes desired replicas]
    B --> C[Deployment controller]
    C --> D[ReplicaSet creates or deletes Pods]
    D --> E{kube-scheduler finds node?}
    E -->|Matching node found| F[Pod bound and starts]
    E -->|No matching node| G[Pod Pending / Unschedulable]
    G --> H[Cluster Autoscaler / node provisioner]
    H --> I[New node provisioned and Ready]
    I --> E
    F --> J[Startup / Readiness / Available]
    J --> K[Deployment continues rollout]
```

## 2. How Does HPA Change Replicas?

HPA watches metrics and updates the target's desired replica count via the scale subresource. For a utilization-based metric, the intuitive formula commonly used is:

\[
desiredReplicas=\left\lceil currentReplicas\times\frac{currentMetric}{targetMetric}\right\rceil
\]

For example, if a Deployment currently runs 4 Pods, average CPU utilization is 90%, and target is 60%:

\[
\left\lceil4\times\frac{90}{60}\right\rceil=6
\]

HPA may propose 6 replicas, clamped by `minReplicas` and `maxReplicas`, after applying smoothing rules and rate-limiting policies. This is an analytical model to understand behavior; actual output also depends on metric availability, unready Pods, missing metrics, tolerance, and `behavior`.

### 2.1. HPA and CPU Utilization

HPA calculates CPU utilization relative to container CPU `requests`, not CPU `limits` or total node CPU. If a container requests 500m CPU and uses 300m on average, utilization is 60%.

Consequently, `resources.requests.cpu` affects two systems simultaneously:

- The scheduler uses requests to decide whether a Pod fits on a node.
- HPA uses requests as the denominator for CPU utilization targets.

If requests are set too low, Pods pack too densely onto nodes and percentage utilization spikes quickly, prompting HPA to scale aggressively when the cluster is already tight on capacity. If requests are set too high, the scheduler struggles to place Pods and percentage utilization appears lower than relative load, causing HPA to scale less than expected.

With resource utilization metrics, relevant containers must define requests so HPA can compute utilization. If a container lacks requests, metrics may not compute as intended. Declare requests for application containers and sidecars; if targeting only one container, consider container-specific resource metrics supported by your cluster's HPA API version.

### 2.2. HPA with Multiple Metrics

HPA can evaluate multiple metrics, such as CPU and queue depth. The controller computes proposed replicas per metric and typically selects the highest valid proposal to satisfy the metric demanding the most replicas.

Example:

- CPU proposes 8 replicas.
- Queue depth proposes 12 replicas.
- HPA chooses 12 replicas as target, subject to min/max and `behavior`.

Custom/external metrics require working adapters and APIs. If a metric cannot be retrieved, HPA cannot scale on that metric; never assume a failing metric evaluates as 0.

When HPA uses multiple metrics and one fails, the controller can still scale up if another valid metric demands more replicas; however, a failing metric can block scale-down decisions because the controller lacks complete data to ensure scaling down is safe. If all required metrics are unavailable, HPA cannot make reliable scaling decisions. Watch HPA's `ScalingActive` condition and Events to distinguish missing metric data from genuinely low load.

### 2.3. HPA Does Not Know the Full Release Capacity Budget

HPA focuses on replicas needed for current metrics. Meanwhile, the Deployment controller may need additional surge Pods to swap old Pods. Hence, HPA's `maxReplicas` is not the maximum Pod count across every moment of a rollout.

For example, HPA targets 20 replicas and Deployment allows `maxSurge: 25%`. During rollout, the Deployment may need up to roughly 5 extra surge Pods beyond desired replicas. Capacity planning must include that surge, not just `maxReplicas: 20`.

## 3. Deployment Rolling Update and HPA Running Concurrently

A Deployment's `spec.replicas` specifies desired replicas. HPA updates this field as load shifts. The Deployment controller then distributes replicas between the old and new ReplicaSets while obeying `maxSurge` and `maxUnavailable`.

During a rollout:

- HPA scaling out can increase target replicas.
- Deployment creates new Pods for the new revision while retaining old Pods within rollout limits.
- `maxSurge` allows total Pods to exceed target replicas during replacement.
- `maxUnavailable` bounds non-Available replicas per strategy.
- HPA scaling down can lower target replicas when metrics drop; Deployment must adjust ReplicaSets accordingly.

This creates several scenarios to plan for:

1. Load spikes mid-rollout: HPA wants extra replicas for traffic while Deployment needs surge to swap versions.
2. New Pods Pending: HPA raised desired replicas, yet the scheduler finds no fitting nodes.
3. New Pods boot slowly: surge Pods consume request capacity while remaining unready; rollout waits on readiness.
4. Load drops mid-rollout: HPA scales down; if too abrupt, remaining healthy Pods fall below desired operational headroom.
5. Mixed-version metrics: HPA aggregates utilization across old and new Pods even if the new version uses significantly different CPU.

### 3.1. HPA and Mixed-Version Metrics

A Deployment's selector typically matches Pods in both old and new ReplicaSets. Deployment-level HPA metrics therefore blend both cohorts. If the new version uses twice the CPU, aggregate metrics rise and trigger HPA scaling; if a small canary cohort behaves abnormally, aggregate averages can mask the anomaly.

HPA handles capacity scaling; rollout analysis needs metrics separated by version—such as request count, CPU, latency, and error rate labeled by `version`. Never use aggregate HPA metrics in place of release analysis.

### 3.2. HPA and GitOps

If GitOps continuously reconciles a hardcoded `spec.replicas` in manifests while HPA manages scaling, the two controllers overwrite each other. Explicitly designate HPA as the owner of replica counts and configure GitOps to ignore or skip enforcing the `replicas` field per your tool's mechanisms.

Keep min/max and metric configs as the source of truth in HPA manifests; avoid committing runtime replica counts every time HPA scales. When reviewing Git diffs, distinguish autoscaling config changes from observed replica counts.

## 4. Scheduler Places Pods Based on Requests and Constraints

The scheduler does not look only at current node CPU/memory usage. When evaluating a new Pod, it verifies whether a node has enough allocatable capacity for requests and satisfies all placement constraints.

Key factors:

- **CPU/memory requests:** logical reservations used for scheduling and capacity packing.
- **Node allocatable:** node capacity available to workloads after system/kubelet reservations.
- **`ResourceQuota`/`LimitRange`:** caps total Pods or requests/limits within a namespace.
- **Node selectors/required node affinity:** restricts Pods to matching node groups.
- **Taints/tolerations:** tainted nodes accept only Pods carrying matching tolerations.
- **Topology spread/anti-affinity:** spreads Pods across zones/nodes or prevents co-locating replicas on one node.
- **PersistentVolumes:** topology, access mode, and storage attachment constraints.
- **Host ports/extended resources:** ports, GPUs, or special resources restricting eligible nodes.
- **Pod count limits:** a node can hit its max-Pods ceiling despite having free CPU/memory.

After filtering eligible nodes, the scheduler scores them using scoring plugins and selects the optimal node per configuration. If zero nodes pass filtering, the Pod remains Pending/Unschedulable.

### 4.1. Requests and Limits Differ

| Attribute | Primary role | Impact on rollout |
|---|---|---|
| CPU request | Logical CPU reservation for scheduler; denominator for HPA CPU utilization | Too high can leave Pods Pending; too low overpacks nodes and distorts HPA reactions |
| Memory request | Logical memory reservation for scheduler; denominator for HPA memory utilization | Lower than real usage raises node pressure/OOM risk; too high reduces Pod density |
| CPU limit | Runtime CPU cap; can trigger throttling | Too low slows startup/readiness and raises latency even when Pods schedule fine |
| Memory limit | Runtime memory cap; exceeding triggers OOMKilled | Pod crashes/restarts destabilize rollouts |

The scheduler places Pods by requests rather than guaranteeing runtime never hits limits. Capacity planning therefore uses requests to verify schedulability while checking actual usage and limits to prevent contention/throttling/OOMs.

## 5. Calculating the Capacity Envelope for HPA and Rollouts

Never budget resources solely for normal replica counts. Plan for HPA scaling to its maximum simultaneously with Deployment surge.

### 5.1. Estimating Peak Pod Count

Given HPA `maxReplicas = H` and `maxSurge = S`:

- If `maxSurge` is an integer, max surge equals the configured Pod count.
- If `maxSurge` is a percentage, Kubernetes rounds up against target replicas.
- Preliminary capacity envelope for one Deployment:

\[
N_{peak}\approx H+S
\]

This is a conservative workload-level planning formula; inspect controller behavior and secondary caps. Because HPA can raise desired replicas mid-rollout, use `maxReplicas` for peak planning rather than the starting replica count alone.

### 5.2. Estimating CPU and Memory Requests

If all Pods share identical requests:

\[
CPU_{peak}=N_{peak}\times CPU_{request\ per\ Pod}
\]

\[
Memory_{peak}=N_{peak}\times Memory_{request\ per\ Pod}
\]

If old and new Pods have different requests, compute per-revision counts separately. When exact split distribution is unknown, apply the larger request across the entire peak for safety margin.

Example:

- HPA min 4, max 20 replicas.
- Deployment `maxSurge: 25%`, roughly 5 surge Pods when target is 20.
- New Pods request 700m CPU and 768Mi memory.
- Capacity envelope is roughly 25 Pods.

Then:

\[
CPU_{peak}=25\times0.7=17.5\ CPU
\]

\[
Memory_{peak}=25\times768Mi=19200Mi\approx18.75Gi
\]

That covers `checkout-api` workload requests alone. Add sidecars if not already included in Pod request totals, plus other workloads, DaemonSets, system reservations, and operational headroom. Also check per-node/zone distribution; 20 free cluster CPUs do not guarantee a node exists to fit a 700m Pod.

### 5.3. Calculate Capacity per Node and Zone

Total cluster resources are necessary but insufficient. The scheduler must find a node satisfying every constraint. For example, zone A has 4 free CPUs while the Pod needs a PVC attachable only in zone B; the cluster still fails to schedule the Pod.

Verify:

- Remaining allocatable CPU/memory on each node.
- Already-allocated requests from existing Pods and DaemonSets.
- Whether node pools match required instance types, zones, GPUs, or storage topology.
- Whether topology spread and anti-affinity narrow valid placements.
- Namespace quotas and per-node Pod limits.
- Combined capacity when multiple services roll out concurrently.

Never use aggregate `kubectl top nodes` as the sole calculation. `kubectl top` reflects live usage, whereas the scheduler operates primarily on requests and constraints.

## 6. Cluster Autoscaler and Node Provisioning Latency

Cluster Autoscaler typically detects unschedulable Pods and evaluates whether adding nodes in an eligible node group enables scheduling. If so, it requests VMs from the cloud provider; nodes must then be created, booted, registered into the cluster, and transition to Ready before Pods schedule.

This sequence introduces latency:

1. Pod is created and the scheduler finds no matching node.
2. Cluster Autoscaler observes the unschedulable Pod.
3. Autoscaler selects a node group satisfying the Pod's constraints.
4. Cloud provider provisions the VM/node.
5. Node bootstraps, starts agents/CNI, and registers with the cluster.
6. Node turns Ready; scheduler retries binding the Pod.
7. Pod pulls image, runs init containers, and starts the app.

During this wait, Pods remain Pending and rollout progress pauses. Never assume an autoscaler adds nodes instantaneously when HPA increments replicas.

### 6.1. When the Autoscaler Cannot Help

A node autoscaler may fail to scale when:

- All matching node groups have hit maximum size.
- Cloud quotas or capacity providers cannot fulfill the instance request.
- No node type satisfies the Pod's CPU/memory/GPU or extended resources.
- Pods are blocked by unsatisfiable PVC zones, affinities, taints/tolerations, or host ports.
- Namespace quotas or Pod limits block the workload even if nodes could be added.
- A single Pod requests more resources than any provisionable node type offers.

Read Pod Events and autoscaler logs to separate "out of nodes" from "no node satisfies constraints." Increasing max node count cannot fix broken affinities or mismatched PVCs.

### 6.2. Node Scale-Down During Rollouts

Autoscalers can also remove underutilized nodes. However, draining nodes interacts with PodDisruptionBudgets, local storage, system Pods, non-evictable workloads, and other constraints. Node scale-down may be delayed.

PDB protects certain voluntary disruptions via the eviction API; it does not replace Deployment's `maxUnavailable` and does not ensure in-flight requests finish. Deployment strategy governs Pod replacement during rollouts; PDB matters primarily for eviction operations like node drains.

## 7. Designing HPA `behavior` to Avoid Rollout Oscillation

HPA supports `behavior` to regulate scale-up/scale-down rates and stabilization windows. This helps under fluctuating traffic or during rollouts.

- Scaling up too slowly can fail to supply capacity during traffic surges.
- Scaling up too fast can flood Pending Pods and strain clusters/dependencies.
- Scaling down too fast mid-rollout can strip capacity or destabilize replacement batches.
- Scale-down stabilization windows prevent overreacting to brief traffic dips.

Example HPA targeting 65% CPU utilization, scaling up at most 4 Pods or 100% of replicas every 60 seconds (picking whichever allows more), and waiting 5 minutes to smooth scale-downs:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 4
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
```

This is an example, not a universal profile. `selectPolicy: Max` for scale-up picks the larger allowance among policies; `Min` for scale-down enforces the stricter reduction cap. Validate against real traffic and cluster capacity limits.

### 7.1. Scale-Down Stabilization and Rollouts

When traffic dips right after a peak, HPA may propose fewer replicas. Scale-down stabilization retains the higher proposal over the window to avoid scaling down prematurely. This helps preserve capacity while a rollout is still swapping Pods.

However, stabilization does not replace capacity planning. If `minReplicas` is too low, the service can still starve on sudden traffic spikes; if `maxReplicas` exceeds cluster limits, HPA simply creates Pending Pods without adding throughput.

### 7.2. Scaling on Queue Depth or Request Concurrency

For workers, CPU does not always reflect backlog. Consumers waiting on I/O may show low CPU while queue depth climbs. External/custom metrics like queue length, oldest message age, or in-flight requests may fit better.

When scaling workers by queue:

- Pick metrics tied directly to throughput and processing latency.
- Cap `maxReplicas` within broker, database, and downstream limits.
- Configure scale-down stabilization to avoid thrashing workers on fluctuating backlogs.
- Ensure graceful shutdown/draining so workers do not drop in-flight messages.
- Budget surge Pods when rolling out workers concurrently with HPA scale-out.

## 8. Coordinating `maxSurge`, `maxUnavailable`, and HPA

`maxSurge` and `maxUnavailable` determine how Deployment swaps Pods during Rolling Updates. They do not cap overall autoscaling.

| Configuration | Behavior | Capacity impact |
|---|---|---|
| `maxSurge: 25%`, `maxUnavailable: 0` | Creates new Pods before scaling down old Pods | Needs extra headroom; prioritizes preserving Available count |
| `maxSurge: 0`, `maxUnavailable: 25%` | Must scale down old Pods before creating new ones | Needs less surge capacity, but lowers capacity temporarily |
| Large surge | Faster swap if cluster has resources | Can spawn many Pending Pods or resource pressure |
| Small surge | Lowers peak resource demand | Slower rollout, especially with slow startups |
| Large unavailable | Allows removing many old Pods early | Raises capacity shortfall risk if HPA cannot scale fast enough |

With HPA, use `maxReplicas` to plan peak capacity. For example, HPA max 20 with 25% surge requires budgeting around 25 Pods. With `maxUnavailable: 0`, capacity must exist to add new Pods before scaling down old ones.

### 8.1. Do Not Crank Surge Just for "Faster Rollouts"

High surge speeds up rollouts while creating simultaneous spikes in CPU, memory, image registry pulls, database connections, and startup dependency load. If every new Pod opens a connection pool concurrently, databases can overload even when nodes have ample CPU/memory.

Evaluate all of:

- Node capacity and Pod density.
- Image pull bandwidth/caches.
- Database/broker connection limits.
- External API rate limits.
- Startup duration and readiness.
- PodDisruptionBudgets and topology resilience.

## 9. PodDisruptionBudget, Rollouts, and Node Drains

PodDisruptionBudget (PDB) defines minimum/maximum disruption bounds for voluntary evictions handled through the eviction API. PDB helps when Cluster Autoscaler or operators drain nodes, yet does not replace Deployment rollout strategies.

PDB does not directly restrict the Deployment controller from removing old Pods during its own Rolling Update; that is governed by Deployment's `maxUnavailable`. PDB primarily protects voluntary eviction operations such as node drains. Therefore, never use PDB in place of `maxUnavailable`, and never assume PDB stops a rollout from replacing Pods.

Example:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: checkout-api
```

With 4 Pods, `minAvailable: 3` allows at most one voluntary disruption at a time if conditions permit. Once HPA scales down to 3 Pods, this PDB can block node drains because zero spare Pods remain for eviction.

Never set a PDB so tight that it conflicts with HPA `minReplicas` and node drain needs. PDB does not create capacity; if every Pod sits at its minimum floor, Cluster Autoscaler may be unable to scale down nodes.

## 10. Example Deployment Manifest Coordinated with HPA

Deployments should declare accurate requests, calculated Rolling Update surge, and probes reflecting real readiness. HPA manages replica counts under its own policy.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  # HPA manages replica count; prevent GitOps from overwriting scale continuously.
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2.4.1
          resources:
            requests:
              cpu: 700m
              memory: 768Mi
            limits:
              cpu: "2"
              memory: 1Gi
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

This manifest illustrates coordinating requests, topology spread, surge, and health checks. The earlier HPA targets this same Deployment. In GitOps setups, configure controllers not to continuously overwrite HPA-managed `spec.replicas`; exact configuration depends on your GitOps tool.

## 11. Handling Pending Pods During a Rollout

When new Pods turn Pending, inspect Events before editing HPA or raising deadlines.

```bash
kubectl get hpa checkout-api
kubectl describe hpa checkout-api
kubectl get deployment checkout-api -o wide
kubectl describe deployment checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl describe pod <pending-pod-name>
kubectl get events --sort-by=.lastTimestamp
kubectl top nodes
kubectl top pods -l app=checkout-api
```

`kubectl top` shows current live usage, whereas the scheduler acts on requests and constraints. Combine both to diagnose whether capacity is genuinely exhausted or requests/constraints are misconfigured.

| Symptom/Event | Common cause | Remediation |
|---|---|---|
| `Insufficient cpu` | Nodes lack allocatable CPU for requests | Check requests, node capacity, surge, and node autoscaler |
| `Insufficient memory` | Insufficient allocatable memory or oversized request | Check memory requests, node types, and memory pressure |
| `Too many pods` | Node reached max Pod count | Add suitable nodes or adjust Pod density design |
| `node(s) didn't match Pod's node affinity/selector` | Selector/affinity matches no nodes | Fix constraints or provision matching node pool |
| `untolerated taint` | Pod lacks needed toleration | Verify taint/toleration; never strip taints arbitrarily |
| PVC topology/volume conflict | Volume cannot attach on selected node/zone | Check `StorageClass`, PV topology, and zone placement |
| `ResourceQuota` exceeded | Namespace hit quota | Adjust quota per policy or shrink resource envelope |
| Node autoscaler max size reached | Node group hit upper limit | Expand node group/quota or lower peak demand |

### 11.1. Diagnostic Sequence

1. Check HPA desired replicas, current replicas, and metric status.
2. Check Deployment desired/updated/available replicas and `maxSurge`.
3. Inspect Pod Events to see which scheduler filter failed.
4. Compare Pod requests against remaining allocatable capacity on eligible nodes.
5. Check whether the node autoscaler noticed unschedulable Pods and why it can or cannot scale.
6. Check quotas, topology, PVCs, taints/affinities, and cloud limits.
7. Choose a fix: add capacity, correct requests/constraints, lower surge, or reschedule the rollout window.
8. Resume rollout only when new Pods schedule, turn Ready, and capacity suffices for traffic.

Never raise `maxReplicas` when Pods are Pending due to missing nodes; that only creates more Pending Pods. Never cut requests just to slip past the scheduler unless verified that the app still has enough CPU/memory under live traffic.

## 12. Aligning Rollouts with Load and Capacity

Before rolling out, determine whether the workload is at normal load or near HPA max. Under high load, HPA may scale out just as rollout requires surge. Options include:

- **Roll out off-peak:** reduces the chance of concurrent HPA scaling and gives node autoscalers time to provision capacity.
- **Controlled pre-scaling:** expand node pools/capacity prior to rollout, then confirm nodes are Ready with sufficient allocatable resources.
- **Batch limiting:** lower surge or use cohort-based progressive delivery to limit concurrent booting Pods.
- **Temporary scale-down hold:** configure HPA `behavior`/stabilization to avoid dropping replicas on brief metric dips.
- **Downstream protection:** shield databases, brokers, and external APIs from connection storms caused by many new Pods booting together.

Do not arbitrarily disable HPA during rollouts. If capacity must be pinned for a special operation, document owner, duration, replica count, guardrails, and an explicit re-enable step; otherwise the service risks losing autoscaling post-release.

## 13. Impact Across Recreate, Rolling Update, Blue-Green, and Canary

HPA and capacity planning must adapt to how each strategy creates workloads:

| Strategy | Capacity demand | Coordinating HPA/scheduler |
|---|---|---|
| Recreate | Generally does not run full old/new Pods concurrently, yet needs capacity to reboot within downtime SLOs | HPA may still adjust desired replicas; manage scaling while old Pods hit 0 and new Pods boot |
| Rolling Update | Needs capacity for target replicas plus surge Pods; old/new coexist | Compute peak from HPA `maxReplicas` and `maxSurge`; readiness and scheduler capacity govern batch speed |
| Blue-Green | May need nearly two full workload fleets concurrently plus active autoscaling headroom | Budget capacity for both Blue and Green; prevent two HPAs from breaching quotas/node limits; verify routes/capacity before cutover |
| Canary | Needs capacity for stable and candidate simultaneously; candidate replicas may scale with traffic or dedicated metrics | Can use separate HPA for canary or workload-based scaling; include candidate surge and track metrics by version/cohort |

With Blue-Green, if both Blue and Green have HPA max 20, the cluster may need capacity for nearly 40 Pods plus surge and other workloads. With Canary, do not derive canary Pod counts solely from traffic percentage; request rates, session affinity, and per-version resource profiles may differ.

### 13.1. Separate HPAs for Stable and Canary

When stable and canary are separate Deployments, each can have its own HPA. Set `maxReplicas` so combined capacity never exceeds cluster and downstream budgets.

Example:

- Stable HPA: min 6, max 24.
- Canary HPA: min 1, max 4.
- Canary rollout permits 1 surge Pod.
- Capacity planning must budget for 24 stable + 4 canary + 1 surge, not merely 5% of stable Pods.

If using a single shared Deployment for stable/candidate during Rolling Update, one HPA manages shared replica counts without distinguishing traffic weights. Progressive delivery routing/controllers handle request distribution.

## 14. Practical Example: HPA Scale-Out During Rolling Update

Suppose `checkout-api` has:

- HPA min 4, max 20, CPU target 65%.
- Deployment Rolling Update `maxSurge: 25%`, `maxUnavailable: 0`.
- Pod requests 700m CPU and 768Mi memory.
- Rising traffic causes HPA to propose 16 replicas as a rollout begins.
- Current node pool only holds request capacity for 18 `checkout-api` Pods.

**Step 1 — Calculate peak.** At 16 replicas, 25% surge equals 4 Pods. The workload can need around 20 Pods during rollout. Current capacity covers only 18 Pods, risking at least two Pending Pods.

**Step 2 — Observe HPA and Deployment.** `kubectl get hpa` shows desired replicas at 16; Deployment has 16 desired while ReplicaSets hold old and new Pods. `kubectl describe pod` shows surge Pods Pending with `Insufficient cpu`.

**Step 3 — Check autoscaler.** The node autoscaler sees unschedulable Pods, yet the node group is near max size. The team checks cloud quotas and matching node types rather than merely raising HPA `maxReplicas`.

**Step 4 — Choose remediation.** Expand the node pool, pick a suitable node type, or reduce surge within allowed availability bounds. Because `maxUnavailable: 0`, lowering surge slows the rollout while keeping old Pods serving.

**Step 5 — Monitor progress.** Once new nodes turn Ready, the scheduler binds Pending Pods; Pods pull images, start up, and pass readiness. Deployment continues replacing old Pods. HPA keeps adjusting replicas if load shifts.

**Step 6 — Verify.** Check available replicas, CPU/memory pressure, request latency, 5xx rates, database connections, and observed traffic by version. Proceed to subsequent batches only while capacity and health remain stable.

## 15. Anti-Patterns to Avoid

- **Budgeting only HPA `maxReplicas`:** forgetting surge, sidecars, DaemonSets, and system reservations.
- **Using `kubectl top` as sole capacity planner:** low live usage does not mean nodes have room for requests.
- **Setting CPU requests too low:** scheduler overpacks nodes and HPA utilization swings abnormally.
- **Setting requests too high:** Pods sit Pending even when node usage looks low.
- **Raising HPA max to fix Pending Pods:** creates even more Pending Pods without adding nodes.
- **Increasing `maxSurge` without checking downstreams:** triggers connection storms or image pull bursts.
- **Scaling down too aggressively:** drops capacity before the rollout stabilizes.
- **Overly tight PDBs:** blocks node drains when HPA `minReplicas` leaves zero spare Pods.
- **HPA and GitOps fighting over `replicas`:** causes drift/reconciliation loops.
- **Evaluating Canary via aggregate HPA metrics:** candidate regressions get masked by stable traffic.
- **Assuming Cluster Autoscaler is instant:** Pods stay Pending throughout VM provisioning and node bootstrap.

## 16. Checklist for Coordinating HPA, Scheduler, and Cluster Capacity

### Before Rollout

- [ ] Identify HPA min/max, metrics, targets, and scale-up/scale-down `behavior`.
- [ ] Identify Deployment replicas, `maxSurge`, `maxUnavailable`, and startup/readiness durations.
- [ ] Calculate peak Pod count from HPA max plus surge.
- [ ] Calculate CPU/memory requests per version; add sidecars and overhead.
- [ ] Check allocatable capacity per node/zone, quotas, Pod limits, affinities, taints, and PVC topology.
- [ ] Verify node autoscaler max size, cloud quotas, node types, and provisioning times.
- [ ] Align PDB with HPA `minReplicas` and node drain needs.
- [ ] Confirm GitOps does not overwrite HPA-managed replica counts.

### During Rollout

- [ ] Watch HPA current/desired replicas and metric statuses.
- [ ] Watch Deployment desired/updated/ready/available replicas.
- [ ] Watch Pending Pods, scheduler Events, and node autoscaler logs.
- [ ] Monitor CPU/memory pressure, throttling, OOMs, and connection pools.
- [ ] Adjust surge/batches based on remaining capacity and availability SLOs.
- [ ] Prevent scale-downs from pushing capacity below live traffic demand.
- [ ] Monitor error rates, latency, and business metrics by version/region.

### After Rollout

- [ ] Confirm all new Pods are Available and live traffic shifted properly.
- [ ] Verify HPA is not pegged at `maxReplicas` or oscillating continuously.
- [ ] Verify node autoscaler does not scale down required headroom prematurely.
- [ ] Reclaim temporary capacity per plan and observe service health post-scale-down.
- [ ] Update capacity baselines and rollout budgets for the next release.

Coordinating HPA, the scheduler, and cluster capacity is a continuous capacity-management problem across the entire rollout. Use HPA to adjust replicas to load, Deployment to govern version replacement, the scheduler to confirm node placement, and node autoscalers to expand capacity where permitted. Calculate peak from `maxReplicas` plus surge, verify requests per node/zone, and account for node provisioning latency—ensuring rollouts are never blindsided by Pending Pods or scale-down capacity gaps.
