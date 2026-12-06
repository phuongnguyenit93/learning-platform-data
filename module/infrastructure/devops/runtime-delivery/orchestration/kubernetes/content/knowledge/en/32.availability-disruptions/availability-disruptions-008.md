# Preventing Overload Through Resource Management, Quotas, and Appropriate Scaling

A Kubernetes service can **still have Pods in the `Running` state yet fail to serve users**: requests queue slowly, error rates climb, CPU gets throttled, containers get OOMKilled, or new replicas fail to launch due to quotas or node shortages. Preventing overload therefore requires combining **resource allocation**, **consumption limits and traffic control**, **scaling on the right signals**, and **headroom for disruptions**.

This lesson belongs to the **Availability and Disruptions** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Within Kubernetes orchestration—across Pods, Deployments, Services, scheduling, and autoscaling—we focus on maintaining desired workload state under fluctuating load, safe rollouts, monitoring to spot overload, and evidence-based remediation. Examples use namespace `shop` and Deployment `orders`; names, images, and resource values must all be tuned to measurements from your real system.

After this lesson, you will be able to:

- Explain the roles of CPU/memory `requests`, `limits`, `LimitRange`, and `ResourceQuota`, and how they affect the scheduler, admission, and kubelet.
- Design HPA around appropriate metrics, calculate target replicas, and budget for quotas, nodes, and startup times.
- Distinguish scaling Pod replicas from scaling node capacity; recognize when autoscaling cannot fix database or dependency bottlenecks.
- Use cluster status and metrics to diagnose CPU throttling, OOMs, `Pending`, `FailedCreate`, missing HPA metrics, or replica caps.
- Preserve availability during traffic spikes, rolling updates, node drains, and emergencies without losing resource control.

## 1. Understanding Forms of Overload

```text
Incoming traffic / queued work increases
                |
                v
      Admission & processing limits
                |
       +--------+---------+
       |                  |
  App capacity        Cluster capacity
  CPU, memory, I/O    CPU, RAM, nodes,
  connections, DB     IPs, quotas, storage
       |                  |
       +--------+---------+
                v
   Latency, errors, timeouts, backlog
```

| Symptom | Possible Interpretation | Additional Evidence Needed |
| --- | --- | --- |
| Sustained high CPU, rising p95 latency | App starved of CPU, throttled, running heavy GC, or expensive work | CPU usage, CPU throttling, profiles, request latency |
| `OOMKilled`, rising restarts | Container exceeded memory limit; possible leak or memory spike | `lastState.terminated.reason`, memory working set, limit, pre-restart logs |
| Pod `Pending` with `Insufficient cpu/memory` | Scheduler found no node satisfying `requests` | Pod events, node allocatable/requested, affinity, taints |
| ReplicaSet `FailedCreate: exceeded quota` | Admission blocked Pod creation due to namespace quota | ReplicaSet events, `ResourceQuota used/hard` |
| HPA holds replicas flat while latency climbs | Metric misses the bottleneck, metrics missing, or config cap | HPA metrics/conditions, CPU, backlog, upstream errors |
| Node `MemoryPressure`, Pod `Evicted` | Node-level resource pressure; eviction is not container-limit OOM | Node conditions, Pod reason, actual node usage |
| Scaling replicas increases DB errors | Bottleneck sits downstream; more replicas add DB connections/queries | Connection pool, DB connections, query latency, queue length |

**Never infer root cause from a single metric.** Low measured Pod CPU can happen because threads are blocked waiting on a database; CPU throttling can cap observed CPU; `Running` reflects Pod phase, not whether the Service meets its SLO.

## 2. `requests`, `limits`, and Schedulability

Inside each container's `resources`:

| Setting | Primary Role | When Missing or Misconfigured |
| --- | --- | --- |
| `requests.cpu` | Used by scheduler for placement; determines CPU share under contention; serves as denominator for HPA CPU utilization | Too low overpacks nodes; missing prevents HPA from computing CPU utilization |
| `limits.cpu` | Caps CPU consumption via runtime quota enforcement | Too low causes CPU throttling and latency spikes even with idle node CPU |
| `requests.memory` | Used by scheduler for memory placement; influences QoS and eviction | Too low overpacks nodes and raises memory-pressure risk |
| `limits.memory` | Hard container memory ceiling enforced via cgroup | Exceeding it risks OOMKilled; HPA does not instantly expand memory |
| `ephemeral-storage` request/limit | Tracks Pod/container scratch space where supported | Logs, `emptyDir`, or temp files can fill node disks and trigger eviction |

CPU is a **compressible, time-shared resource**: too little CPU slows work down; CPU limits induce throttling. Memory generally cannot be reclaimed instantaneously without disrupting processes: exceeding a memory cgroup limit kills the container. `requests` are **inputs to scheduling and resource sharing**, not guarantees that the app will run fast or nodes will never hit pressure.

Container resource configuration example:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: '1'
    memory: 512Mi
```

`250m` means 0.25 CPU, `1` equals one CPU; `Mi` stands for mebibytes. With 3 replicas, total **CPU requests** are `3 × 0.25 = 0.75` CPU and **memory requests** are `3 × 256 Mi = 768 Mi`, excluding sidecars or init containers per Pod effective request/limit rules. The scheduler evaluates effective Pod demands against each node's `allocatable` capacity; raw physical hardware capacity does not equal allocatable capacity because system components reserve a share.

### 2.1. QoS and Resource Pressure

Kubernetes assigns Pods to three QoS classes based on container CPU/memory settings:

| QoS | Typical Condition | Key Implications |
| --- | --- | --- |
| `Guaranteed` | Every container sets CPU request = CPU limit and memory request = memory limit | Stronger protection against certain node-pressure evictions, though still OOM-killable if exceeding memory limit |
| `Burstable` | At least one CPU or memory request/limit set, without meeting `Guaranteed` | Can burst into spare node resources; eviction protection depends on usage vs. requests and priority |
| `BestEffort` | No CPU or memory requests/limits on any container | First exposed when nodes hit resource pressure |

QoS is not a strict, sole eviction ordering in every scenario: kubelet also weighs usage above requests, Pod priority, and pressure type. Never treat QoS as a replacement for capacity planning, readiness, or monitoring.

### 2.2. Choosing Values from Real Data

Measure usage across normal hours, peaks, rolling updates, and abnormal load. Pick CPU requests reflecting steady placement needs; measure throttling to evaluate CPU limits. Size memory requests around working set and stability needs, with memory limits offering valid burst margin while capping runaway leaks. For latency-sensitive services, tight CPU limits can create stalls; removing CPU limits must likewise be weighed against cluster sharing policies and quotas rather than applied blindly.

Distinguish **usage**, **saturation**, and **user impact**: 80% CPU is not inherently bad; p99 latency breaching SLO, growing queues, or rising errors signal the app is falling behind. With autoscaling, check whether the scaling signal leads user errors early enough.

## 3. Bounding Namespace Resources with `LimitRange` and `ResourceQuota`

These two mechanisms carry different responsibilities:

- **`LimitRange`** injects defaults and enforces min/max bounds—and sometimes request-to-limit ratios—on containers or supported objects. It prevents Pods from omitting resource declarations or violating policy.
- **`ResourceQuota`** caps aggregate namespace totals such as CPU/memory requests, CPU/memory limits, Pod counts, or object counts. Admission enforces quotas on creation/updates; **lowering a quota does not kill already-running Pods**.

Example assuming namespace `shop` already exists:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: shop-container-policy
  namespace: shop
spec:
  limits:
    - type: Container
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: '2'
        memory: 2Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: '1'
        memory: 512Mi
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shop-budget
  namespace: shop
spec:
  hard:
    requests.cpu: '6'
    requests.memory: 12Gi
    limits.cpu: '24'
    limits.memory: 24Gi
    pods: '40'
```

`LimitRange` applies defaults at Pod creation time without retroactively mutating existing Pods. Defaults do not fit every app: sidecars, background workers, or Jobs may need tailored profiles. When a namespace enforces CPU/memory quotas, Pods must declare those resources (which `LimitRange` defaults can supply); if both conflict, admission rejects the Pod.

A `requests.cpu: 6` quota is a **namespace-wide pool**, not a per-Pod ceiling. If other workloads already hold 2 CPU requests, `orders` has only 4 CPU requests left. At `250m` per `orders` replica, at most `4 / 0.25 = 16` replicas fit within the requests budget—even if HPA specifies `maxReplicas: 20`. Other quotas (memory, limits, pods) and rollout surge Pods can push the effective limit even lower.

Inspect policies and current usage:

```bash
kubectl -n shop get limitrange,resourcequota
kubectl -n shop describe limitrange shop-container-policy
kubectl -n shop describe resourcequota shop-budget
kubectl -n shop get events --sort-by=.lastTimestamp
```

In `describe resourcequota`, compare `Used` against `Hard` for **every resource type**. `exceeded quota` errors appear in ReplicaSet or controller events: when admission rejects Pod creation, **no new Pod exists** to inspect with `kubectl describe pod`. Check ReplicaSet and namespace events instead. Never raise quotas arbitrarily if nodes lack headroom or other teams must be protected.

## 4. Configuring a Deployment for Load Tolerance and Safe Updates

Example Deployment with explicit CPU/memory requests/limits, three replicas, and probes matching application endpoints. `registry.example.com/orders:v1` is an illustrative image to replace with a real one; `/ready` and `/live` must likewise be implemented by the application.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders
          image: registry.example.com/orders:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: '1'
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

- `readinessProbe` signals when a Pod is ready to **receive new requests** via the Service. Newly added Pods that are not yet ready add zero real serving capacity.
- `startupProbe` gives slow-starting apps time before liveness/readiness checks apply under startup-probe rules.
- `livenessProbe` should only detect unrecoverable hangs or broken states. If liveness fails solely under high load, repeated restarts worsen capacity shortages.
- `maxSurge: 1` allows one extra Pod during rollouts while `maxUnavailable: 0` preserves available replicas during replacement. Reserve **quota and node room for surge Pods**, or rollouts will stall.
- `terminationGracePeriodSeconds` grants time to finish requests; the app must stop accepting work and handle `SIGTERM` cleanly. Verify proxy and endpoint draining in your cluster rather than assuming traffic stops instantaneously.

Availability also depends on spreading replicas across nodes/zones. In multi-node clusters, consider `topologySpreadConstraints` or Pod anti-affinity alongside an appropriate `PodDisruptionBudget`. Overly rigid spread rules can leave Pods `Pending` in small clusters or during zone outages; validate against real topology.

Example PDB for three replicas:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders
```

A PDB throttles **voluntary evictions via the Eviction API**, such as `kubectl drain`. It does not prevent Pods dying from node failures, OOMs, or arbitrary deletions, nor does it **throttle how a Deployment executes rolling updates**, since rollouts follow the Deployment's own strategy. With too few replicas, an overly tight PDB can block node maintenance.

## 5. HPA: Scaling to Pod Demand

**Horizontal Pod Autoscaler (HPA)** adjusts replica counts for workloads exposing the `scale` subresource based on metrics. HPA commonly uses CPU/memory from Metrics Server; custom or external metrics require appropriate adapters and observability pipelines. HPA does not add CPU/RAM to nodes and cannot observe user latency if configured solely with CPU metrics.

For CPU utilization relative to requests, the simplified formula is:

\[
N_{\mathrm{new}} = \left\lceil N_{\mathrm{current}} \times \frac{U_{\mathrm{current}}}{U_{\mathrm{target}}} \right\rceil
\]

For example, with 3 replicas, average CPU utilization at 140% of `requests.cpu`, and a 70% target, ideal scaling calculates `ceil(3 × 140 / 70) = 6` replicas. This calculation is **illustrative**: actual HPA also evaluates tolerance bands, unready Pods, missing metrics, `minReplicas`/`maxReplicas` caps, and scale-up/down policies. `140%` does not mean exceeding the CPU limit; it is the ratio to the **request** of 250m (roughly 350m actual average usage at 140%).

Example HPA for the Deployment above:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders
  minReplicas: 3
  maxReplicas: 20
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
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
```

The `behavior` block illustrates rate-limiting replica changes: allowing relatively fast scale-up while keeping a stabilization window on scale-down to dampen flapping as traffic drops. Tune actual values against Pod startup time, traffic patterns, and cost. When HPA manages `orders`, avoid repeatedly running `kubectl scale deployment/orders ...` or letting another controller fight over replica count; maintain one clear scaling owner.

### 5.1. Prerequisites for HPA to Work

1. A working metrics pipeline with valid object metrics; verify with `kubectl top` and HPA status. `kubectl top` is an instant snapshot, not a substitute for time-series graphs.
2. For CPU utilization, included containers must define `requests.cpu`; missing requests prevent HPA from computing utilization ratios.
3. Metrics must reflect the true constraint. CPU fits genuinely CPU-bound workloads; queue workers typically watch backlog or processing rates; DB-bound APIs should track pools, saturation, latency, and downstream errors.
4. `maxReplicas` must be high enough, and quotas/nodes must accommodate both scale-out and surge; a high max is only a **desired ceiling**, not a guarantee Pods will schedule or turn ready.
5. HPA loops, scheduling, image pulls, startup probes, and readiness all add latency. Brief spikes of a few seconds can hit users before new replicas start serving.

Check status:

```bash
kubectl -n shop get hpa orders-hpa
kubectl -n shop describe hpa orders-hpa
kubectl -n shop top pod --containers
kubectl top nodes
kubectl -n shop get deploy orders
kubectl -n shop get pods -l app=orders -o wide
```

In `describe hpa`, inspect `Metrics`, `Targets`, `Conditions`, `Events`, current replicas, and desired replicas. If metrics show `<unknown>`, check Metrics Server/adapters, resource requests, and metrics pipeline RBAC. If HPA desires more replicas than the Deployment reaches, inspect ReplicaSet admission, `Pending` Pods, node count, and readiness instead of just bumping `maxReplicas`.

### 5.2. Avoid Choosing the Wrong Metric for the Bottleneck

Suppose the DB hits its connection limit and APIs time out while Pod CPU sits at just 30% of requests. A CPU HPA targeting 70% will not scale up, even as users fail. Even if you forced more Pods, extra DB connections and queries could worsen the DB overload. The right fix may be query optimization, concurrency limits, throttling queue inflows, scaling downstream capacity, or scaling on a validated metric after testing impact.

Conversely, if the app suffers CPU throttling from a low `limits.cpu`, observed CPU usage may understate true demand. Tune requests/limits from measurements before or alongside HPA policies; never use autoscalers to paper over broken resource settings.

## 6. VPA, Node Scaling, and Independent Limit Layers

| Mechanism | Adjusts | Helps Solve | Cannot Solve Alone |
| --- | --- | --- | --- |
| HPA | Pod replica count | Horizontal capacity for scalable workloads | Missing nodes, quotas, DB saturation, single requests exceeding one Pod |
| VPA (requires installing component) | Recommends or updates requests/limits | Right-sizing container resources | Instant spikes; updates can disrupt Pods depending on mode/setup |
| Cluster Autoscaler or equivalent node provisioner | Node count/sizes within platform limits | Adds space for unschedulable Pods | Scaling app replicas, namespace quotas, invalid Pod configs |
| Rate limits, queues, backpressure | Accepted or concurrent work | Sheds overload before exhaustion | Creating long-term capacity |

VPA is an add-on, not present by default in every cluster. If VPA mutates CPU/memory requests while HPA scales on **CPU utilization against requests** for the same workload, the two control loops can fight each other. Run VPA in recommendation-only mode for manual tuning, or pair HPA with non-resource metrics and test interactions before automating both.

Node autoscaling reacts mainly when new Pods **cannot be placed on existing nodes** by the scheduler. It depends on node pool caps, instance types, cloud quotas, provisioning lag, IP/pod density, affinity, topology, and taints/tolerations. If a Pod requests 16 CPUs on a pool of 8-CPU allocatable nodes, adding more identical nodes **will not schedule that Pod**; adjust the workload or add an eligible node pool.

Example chain during a traffic spike:

```text
CPU/queue rises -> HPA increases desired replicas
                 |
                 v
         ReplicaSet creates Pods
              /       \
       Admission OK   Quota exceeded -> FailedCreate
            |
            v
       Scheduler places Pods
          /        \
   Resources OK    Insufficient -> Pending
        |                      |
        v                      v
   Pods start         Node autoscaler (if present)
        |                      |
        +-----------+----------+
                    v
          Ready -> serve traffic
```

To weather sharp traffic peaks, maintain **Pod and node headroom**, or protective shedding before autoscaling catches up. HPA is not an instant shock absorber; launching Pods can also trigger image pulls, volume mounts, connection setup, and cache warming.

## 7. Overload Protection at the Application and Edge Layers

Capacity scaling has limits; applications must **reject or defer excess work gracefully** beyond safe operating thresholds.

| Technique | Application | Operational Notes |
| --- | --- | --- |
| Rate limiting | Cap requests by tenant, token, IP, or route at gateway/ingress/app | Define fairness and keys; return `429` and `Retry-After` appropriately |
| Concurrency limits / bulkheads | Cap concurrent requests or DB connections per instance/feature | Stop one slow endpoint from starving all worker pools |
| Queues and backpressure | Producers enqueue into bounded queues; consumers pull at safe rates and scale on backlog | Monitor queue age, ingress/egress rates, DLQs; never allow unbounded queues |
| Timeouts and circuit breakers | Fail fast on stuck dependencies to free threads/sockets | Align timeouts with end-to-end deadlines and controlled recovery |
| Bounded retries | Exponential backoff with jitter for transient faults | Retry only safe/idempotent calls; avoid amplifying load during downstream failure |
| Load shedding | Drop low-priority traffic under saturation to protect core flows | Use clear status codes and metrics; never return `200` for dropped work |

During active overload, a productive sequence is: shed low-value/expensive load → preserve critical requests → relieve the bottleneck → add capacity once verified to increase throughput. Adding API Pods while downstream cannot accept more work only increases timeouts, hung sockets, and retry storms.

**Readiness and liveness must stay true to purpose.** Never turn liveness into a CPU threshold, or you will trigger restart storms. Readiness can flip when a Pod genuinely cannot accept work, yet if every Pod fails readiness simultaneously over one shared dependency, the Service loses all endpoints. Graceful degradation and concurrency caps are more reliable than probe-driven drop-outs.

## 8. Diagnostic Runbook for Four Common Scenarios

First anchor the **cluster context, namespace, timestamp, workload, and image version** experiencing errors. Compare against healthy baselines and recent rollout/scale events. The commands below are read-only:

```bash
kubectl config current-context
kubectl -n shop get deploy,rs,hpa,pods -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop describe resourcequota shop-budget
kubectl -n shop describe hpa orders-hpa
kubectl -n shop top pod --containers
kubectl top nodes
```

### 8.1. CPU Throttling and Rising Latency While Pods Stay Running

Inspect `container_cpu_usage_seconds_total` over time alongside runtime/Prometheus throttling metrics (such as `container_cpu_cfs_throttled_periods_total` and `container_cpu_cfs_periods_total` where exposed). Correlate p95/p99 latency, CPU requests, and CPU limits. If high throttling coincides with degraded latency, optimize code paths, adjust CPU limits/requests carefully, or scale on a demand-reflective metric. Never treat an isolated throttling number without latency context as sole proof.

### 8.2. Container OOMKilled or Pod Evicted

```bash
kubectl -n shop describe pod <pod-name>
kubectl -n shop get pod <pod-name> -o yaml
kubectl -n shop logs <pod-name> -c orders --previous
kubectl describe node <node-name>
```

Read `lastState.terminated.reason`, exit code, `Events`, `memory limits`, memory time series, and node conditions. `OOMKilled` generally points to container cgroup memory caps, whereas `Evicted` generally indicates kubelet reclaiming Pods due to node resource pressure (or other eviction reasons). `--previous` may lack logs if the prior container is gone or pruned. Raising memory limits without hunting memory leaks, unbounded caches, or traffic shifts may only postpone the crash.

### 8.3. HPA Targets 20 Replicas, Only 16 Pods Created

```bash
kubectl -n shop describe hpa orders-hpa
kubectl -n shop get rs -l app=orders
kubectl -n shop describe rs <replicaset-name>
kubectl -n shop describe resourcequota shop-budget
```

If events report `FailedCreate` due to CPU request quota, inspect remaining budget and total desired requests. From Section 3's example, 2 CPU requests used elsewhere out of a 6 CPU quota leave room for 16 `orders` replicas at 250m each. For HPA to reach 20, budget at least **1 additional CPU request** in active allocation plus headroom for rolling updates and other quotas. Raising `maxReplicas` alone will not bypass admission quota.

If events instead show Pods were created yet sit `Pending: Insufficient cpu`, the issue is node capacity/scheduling rather than quota. These two failures happen at **two distinct stages**.

### 8.4. Pods Pending, Autoscaler Fails to Add Nodes

```bash
kubectl -n shop get pods -l app=orders -o wide
kubectl -n shop describe pod <pending-pod-name>
kubectl get nodes -o wide
kubectl describe node <node-name>
```

Read `FailedScheduling` events, compare Pod requests to each node's allocatable capacity, check taints/tolerations, affinity, topology spread, volume zones, and max Pods per node. Then check status/logs of the **specific node autoscaler installed in the cluster** and node pool/cloud limits. Never assume missing CPU is the culprit when Pods are blocked by zone affinity, IP exhaustion, volumes, or specs no node pool supports.

## 9. Planning Capacity and Response Time Ahead

A rough sizing estimate for services with relatively uniform load:

\[
N_{\mathrm{serve}} = \left\lceil \frac{RPS_{\mathrm{peak}}}{RPS_{\mathrm{safePerPod}} \times f_{\mathrm{target}}} \right\rceil
\]

For example, load tests show one Pod handles **250 requests/second** within latency/error SLOs under representative conditions. With a peak of **1,200 requests/second** and targeting **70%** utilization to preserve headroom, estimated serving Pods are `ceil(1200 / (250 × 0.70)) = 7`. To keep serving if one Pod is lost, consider **at least 8 Pods** under that per-Pod assumption, then test real node/zone loss and downstream behavior. This is a guiding estimate, not a throughput guarantee.

At 8 Pods in this example, minimum container requests for `orders` are **2 CPU and 2 GiB memory** (excluding sidecars, DaemonSets, system pods, and surge). However, the scheduler may need extra nodes depending on request fragmentation and topology. With `minReplicas: 3`, if a sudden spike hits from 3 replicas, account for **metric detection + HPA reconcile + scheduling + node provisioning + image pull + startup/readiness**; SLOs may breach before reaching 8 replicas. For predictable peaks and sharp bursts, raise the baseline floor or pre-scale intentionally.

Also audit **shared dependency limits**: databases, caches, message brokers, external API rate limits, storage IOPS, network bandwidth, and max connections. Per-request cost is not constant: payload sizes, cache hit/miss ratios, read/write mixes, and endpoint distributions shift load significantly.

### 9.1. Resource Budget During Rollouts and Recovery

If HPA holds 8 replicas and the Deployment uses `maxSurge: 1`, an update can temporarily require **9 Pods**. At 250m/256Mi each, workload-only surge requests reach **2.25 CPU and 2304 MiB (2.25 GiB)**. Beyond quota, spare node capacity is needed so new Pods become ready before old Pods terminate. With PDBs and cross-node/zone spread, also account for draining or losing a node; 8 desired replicas can temporarily drop to 7 available.

## 10. Testing and Safe Operations

Change verification should tie to **user SLOs**, rather than merely confirming HPA scaled up:

1. **Set criteria:** define acceptable p95/p99 latency, error rates, throughput, backlog limits, DB caps, CPU throttling, memory usage, and recovery times.
2. **Capture baselines:** record requests/limits, quotas, Ready Pod counts, node allocatables, and metrics at normal and peak load.
3. **Controlled load testing:** run ramp-up, spike, soak, and single-replica/node-loss tests in authorized environments; observe both scale-up and scale-down.
4. **Verify control loops:** monitor HPA targets/conditions, desired vs. ready replicas, ReplicaSet events, Pending Pods, node autoscaling, and spike-to-ready time.
5. **Verify safeguards:** trigger rate limits, queues, and concurrency caps deliberately; verify overload responses and confirm client retries do not amplify spikes.
6. **Safe deployment:** commit changes to managed configuration (e.g., GitOps), roll out gradually or via canary when possible, watch SLOs, keep rollback ready, and avoid changing too many variables at once.

Changing quotas, LimitRanges, or HPA in production can impact neighboring workloads in the namespace. Before tightening requests/limits or lowering quotas, account for sidecars, CronJobs, rollout surge, and incident headroom. Never disable health checks, delete PDBs, uncap limits indiscriminately, or expand node pools recklessly just to silence an immediate alert.

### Self-Practice Questions

1. A Deployment has 6 replicas, each requesting 300m CPU with a 600m limit. HPA targets 60% CPU and average utilization is 90%. What is the ideal replica count from the HPA formula? What factors can cause real counts to differ?
2. Namespace quota has 1 CPU request remaining. Each new Pod requests 250m CPU, and a Deployment needs to roll 5 Pods with `maxSurge: 2`. What limits might the rollout hit, and where would you inspect them?
3. When scaling from 4 to 12 replicas causes DB latency to spike sharply, why can raising `maxReplicas` further make things worse? Which mechanisms would you use to measure and protect the bottleneck?
4. Why do `OOMKilled` and `Evicted` require different diagnostic paths even though both leave Pods/containers unable to serve?
5. Does PDB `minAvailable: 2` on a 3-replica Deployment protect during node drains? Does it stop all disruption types and all rolling updates?

**Completion criteria:** workloads carry measured requests/limits, quotas and nodes hold headroom for scaling and rollouts, HPA scales on metrics aligned with real bottlenecks, ingress layers enforce backpressure/rate limiting, and load tests verify SLO compliance during traffic swings and partial capacity loss. Preventing overload in Kubernetes coordinates admission, scheduling, autoscaling, and application self-protection—it cannot be reduced to a single `maxReplicas` setting.
