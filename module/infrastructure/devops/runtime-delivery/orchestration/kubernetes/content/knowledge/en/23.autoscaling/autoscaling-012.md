# Verifying Load-Based Scaling and Balancing Reliability with Cost in Kubernetes

## Learning Objectives

**Autoscaling** is not simply watching Pod counts climb when requests increase. A system scales effectively only when it **upholds reliability goals under real load**, avoids runaway expansion, reclaims resources once load subsides, and keeps cost growth proportional to value. Evaluating it requires looking simultaneously at **load, latency, errors, replica count, node provisioning capability, CPU/memory usage, startup time, and budget**.

This lesson belongs to the **Autoscaling** chapter of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. It connects Pods, Deployments, Services, networking, scheduling, resource requests/limits, HPA, and **desired-state** operations: the controller decides desired replicas, while the scheduler, kubelet, and dataplane must bring those replicas to genuine readiness.

After this lesson, you will be able to:

1. Distinguish **HPA**, **Vertical Pod Autoscaler (VPA)**, **node autoscalers**, and event-driven tools like KEDA without treating them as the same kind of control.
2. Explain HPA's replica recommendation formula, metric sources, the role of CPU requests, `minReplicas`/`maxReplicas`, stabilization windows, and scaling policies.
3. Formulate a **testable hypothesis**: under a given load, HPA adds replicas, keeps errors/latency within SLOs, and reclaims resources once load falls.
4. Design load tests across baseline → ramp-up → burst → steady → ramp-down → recovery phases with clear guardrails and rollback.
5. Inspect `HPA.status`/conditions, Deployment rollouts, Pod readiness, Events, `kubectl top`, EndpointSlices, and node health to separate **having scaled** from **serving well**.
6. Evaluate trade-offs among minimum replicas, burst responsiveness, spread/HA, resource requests, node pool bounds, and cost.
7. Practice in a lab namespace: Deployment with resource requests, `autoscaling/v2` HPA, a time-bounded load Job, measuring outcomes and cleaning up safely.
8. Build a runbook to diagnose an HPA not scaling, Pending Pods, insufficient node capacity, oscillation, slow scale-down, and high latency despite increased replicas.

## 1. Defining Success: Scaling to Protect User Experience, Not Just Pod Counts

### 1.1. Four Signals to Monitor Together

| Perspective | Practical Metrics | Decision Question |
|---|---|---|
| **Demand** | RPS, request concurrency, queue depth, job lag, bytes/s | How much work is arriving? Is it sudden or predictable? |
| **Reliability** | Success rate, 5xx/timeouts, p95/p99 latency, queue age, availability | Are users receiving accurate responses within SLO? |
| **Capacity** | Ready replicas, CPU/memory per Pod, node allocatable, scheduling delay | Are there enough healthy backends and room to add more? |
| **Cost** | Pod resource requests, node-hours, LB/network/storage, idle capacity | Is the reliability gain worth the added spend? |

A Deployment rising from 2 to 8 replicas while 6 Pods sit `Pending` because nodes lack CPU **adds no matching processing capacity**. Conversely, CPU metrics falling after adding Pods while HTTP 5xx errors climb due to an overloaded database is not success either.

### 1.2. Autoscaling Is a Chain of Control Loops

~~~mermaid
flowchart LR
    Load["Client / queue load"]
    Pod["Serving Pods"]
    Metric["Metrics API / adapter<br/>CPU, memory, custom, external"]
    HPA["HorizontalPodAutoscaler"]
    Deploy["Deployment / scale subresource"]
    Schedule["Scheduler"]
    Node["Node capacity / node autoscaler"]
    Ready["Readiness + EndpointSlice"]
    Load --> Pod
    Pod -.->|"measures usage"| Metric
    Metric --> HPA
    HPA -->|"desired replicas"| Deploy
    Deploy -->|"creates Pods"| Schedule
    Schedule -->|"selects node"| Node
    Node -->|"Pods run"| Ready
    Ready -->|"backends serve"| Load
~~~

This is a logical flow: the autoscaler does not send requests directly to Pods or turn a Pending Pod Ready on its own. Every replica change must traverse the scheduler, node resources, image pulls, startup, readiness, network policies, and Service routing.

### 1.3. Horizontal, Vertical, and Node Scaling

**Horizontal scaling:** adds/removes Pod replicas (e.g., 2 → 4). Fits services capable of running concurrent instances with proper request, partition, or queue distribution.

**Vertical scaling:** adjusts CPU/memory requests/limits per Pod/container so each instance has different capacity, though it may trigger Pod restarts/recreation or depend on cluster in-place resize support. It does not automatically add parallel backends.

**Node scaling:** adds/removes machines/nodes to provide space for Pods. It can follow HPA when Pods become unschedulable, though machine provisioning delays and infrastructure quotas differ from Deployment replica changes.

### 1.4. Acceptance Criteria Must Measure End-to-End Behavior

A meaningful verification test states:

~~~text
Hypothesis:
  When RPS reaches the defined test level,
  HPA increases replicas within the expected response window;
  at least N Pods are Ready and Service has endpoints;
  p95 latency and error rate remain within SLO bounds;
  after load subsides, replicas shrink without sustained oscillation.

Constraints:
  minReplicas, maxReplicas, CPU requests/limits, and node pool cap.
  Must not corrupt data or disrupt shared namespaces/clusters.

Measurements required:
  load start time, metric timestamps, desired/current/ready replicas,
  Pod scheduling/ready lag, p95/p99, 5xx, node count, and associated cost.
~~~

Values for `N` and SLO bounds must come from the real application. A test proving only that `kubectl get hpa` shows a higher number **does not** prove SLO compliance.

## 2. Autoscaling Mechanisms and Each Controller's Responsibility

| Mechanism | Target Modified | Common Signals | Prerequisites | Limits / Risks |
|---|---|---|---|---|
| **HPA** | `scale` of Deployment/StatefulSet or resource with scale subresource | CPU/memory, custom metrics, external metrics | Metrics API/adapter, scalable workload, suitable resource requests for CPU utilization | Does not add nodes; delayed by metrics/readiness, bounded by min/max. |
| **VPA** | CPU/memory requests/limits per mode and version | Historical/configured container usage | VPA components/CRDs installed, workload policy | May restart/evict Pods; alters denominator of HPA CPU utilization. |
| **Cluster Autoscaler** | Node group size | Unschedulable Pending Pods and scale-down opportunities | Node groups/cloud provider integration, quotas, accurate requests/constraints | Node scale-up takes time; PDB/affinity/volumes can block scale-down. |
| **Karpenter** or equivalent node provisioner | Creates/consolidates/replaces nodes per constraints | Unschedulable Pods and consolidation policies | Controller/NodePool/NodeClass, cloud support, policy | Not installed by default; consolidation/termination must protect SLOs. |
| **KEDA** or event-driven autoscaler | Often generates/manages HPA from events/queues/external signals | Queue lag, message count, stream offsets, jobs | KEDA installed, matching ScaledObject/auth/metric adapter | Scale-to-zero/activation has cold-start lag, secret access, metric freshness caveats. |

Never assume every cluster runs VPA, KEDA, Karpenter, Cluster Autoscaler, or a custom metrics adapter. **The HPA API is built into Kubernetes**, yet CPU/memory metrics require a **resource metrics pipeline** (usually Metrics Server). Without a metric source, the HPA object can exist without making valid scaling decisions.

### 2.1. Avoiding Competing Updates to the Same Target

While HPA manages `Deployment.spec.replicas` via the scale subresource, running `kubectl scale` or having a GitOps controller continually apply a fixed `spec.replicas` causes a "tug-of-war." Never tweak replicas manually to "fix" HPA before identifying the authoritative controller.

Similarly, letting VPA automatically alter CPU requests while HPA scales on **CPU utilization % of requests** makes the two loops interfere. Certain combinations are engineered to work together, yet require **non-conflicting HPA metrics** plus compatible VPA modes and versions—never simply turn both on and hope for stability.

### 2.2. Reaction Latency Chain

When traffic climbs:

~~~text
Load rises
 -> metrics are scraped/collected and appear in Metrics API
 -> HPA controller computes desired replicas on sync cycle
 -> Deployment controller creates new Pods
 -> Scheduler picks nodes / node autoscaler provisions nodes if short
 -> Image pull, init containers, startup & readiness probes
 -> EndpointSlice and Service dataplane expose Ready backends
 -> Traffic balances across instances, latency/errors may drop
~~~

If each stage takes several seconds or longer, sudden bursts can **overload the system during the scale-up window**. HPA reacts after observing signals, so latency-sensitive services need baseline capacity, warm capacity, or proper forecasting/queue buffering.

## 3. How HPA Determines Replica Counts

### 3.1. Fundamental Formula

For a single straightforward metric, HPA generally uses the ratio:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

**Illustrative** example: 3 replicas, current CPU utilization 80% vs. 60% target:

\[
\left\lceil 3\times\frac{80}{60}\right\rceil = 4
\]

This is conceptual arithmetic, **not a guarantee HPA always scales straight to 4**: HPA also accounts for tolerance, missing metrics, unready Pods, min/max bounds, behavior policies, stabilization, and additional metrics.

### 3.2. `averageUtilization` Measures a Ratio Against CPU Requests

For resource CPU metrics:

~~~yaml
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 60
~~~

Utilization is calculated from **CPU usage relative to CPU requests** of eligible containers/Pods under HPA semantics—not "60% of total physical node CPU."

Example:

| CPU Request per Pod | Measured CPU Usage | Approximate CPU Utilization |
|---|---|---|
| 100m | 60m | 60% |
| 100m | 90m | 90% |
| 500m | 90m | 18% |

Changing requests without altering the workload shifts the utilization percentage sharply and leads to different desired replica counts. If Pods omit CPU requests on evaluated containers, resource-utilization HPA cannot compute the metric properly; always set complete, realistic requests.

In multi-container Pods, sidecars affect total Pod CPU calculations. In some cases `ContainerResource` metrics can target a specific container if supported by the HPA version and metrics pipeline, though container names must stay standardized and Pod template changes tested.

### 3.3. `minReplicas` and `maxReplicas` Are the First Guardrails

~~~yaml
spec:
  minReplicas: 2
  maxReplicas: 8
~~~

`minReplicas` preserves baseline capacity; `maxReplicas` caps HPA recommendations. In standard APIs/clusters, HPA scale-to-zero **is not the default**: `minReplicas` is normally at least 1, while zero-scaling relies on feature support, metric types, and dedicated autoscalers. Never generalize a KEDA scale-to-zero example to mean standard CPU HPA always scales down to 0.

An 8-replica cap is a **ceiling on HPA-recommended Pods**, not a strict cap on total cost: node autoscaling, image pulls, network traffic, storage, and cloud services carry their own costs. Conversely, HPA may ask for 8 while nodes fit only 4, leaving 4 Pods Pending.

### 3.4. Metrics Server and Metric Freshness

~~~bash
kubectl top pods -n TEN_NAMESPACE
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
~~~

If `kubectl top` reports Metrics API not available or HPA shows `<unknown>`:

- Verify whether Metrics Server/metrics API is operated in the cluster.
- Work with platform admins to check RBAC, kubelet connectivity/TLS, and metrics pipeline health.
- Check that the workload has Ready Pods running long enough and valid CPU requests.
- Custom/external metrics require dedicated adapters; Metrics Server **does not** natively supply queue depth or HTTP RPS.

Metrics Server serves **short-term resource metrics for autoscaling**; it does not replace historical SLO observability stacks like Prometheus/Grafana, tracing, or logging. A reading from `kubectl top` is not equivalent to a p99 latency dashboard.

### 3.5. Missing Metrics, Readiness, and Scaling Impact

HPA does not blindly trust every Pod's numbers:

- Unready or freshly started Pods are handled conservatively when evaluating CPU utilization across initialization windows.
- Pods missing metrics are not assumed to consume 0 CPU; HPA adjusts differently depending on whether scale-up or scale-down is being considered, avoiding rash moves.
- With **multiple metrics**, HPA normally adopts the largest recommended replica count; if one metric fails while others recommend reducing replicas, HPA may **skip scale-down** for safety.
- When the current/target ratio lies near 1 inside **tolerance** (commonly ~10% by default, though configurable per cluster/controller version), HPA may leave replicas unchanged.

Never grab a 1-second CPU snapshot, do manual arithmetic, and declare the controller "wrong." Check **metric timestamps, Pod readiness, HPA conditions, min/max, and policies**.

### 3.6. HPA Conditions to Watch

| Condition | Question | Example Abnormal Causes |
|---|---|---|
| `AbleToScale` | Can the controller fetch info and adjust the scale target? | Target Deployment missing, lacks scale subresource, or backoff active. |
| `ScalingActive` | Are valid metrics available to calculate scaling? | Metrics Server down, missing CPU requests, adapter returning no metrics. |
| `ScalingLimited` | Are replicas constrained by min/max/policies? | Hit `maxReplicas` while load remains elevated. |

`kubectl describe hpa` also records Events such as `FailedGetResourceMetric`, `FailedComputeMetricsReplicas`, or `SuccessfulRescale`, depending on failure mode and version. When metrics show `<unknown>`, read the **actual message and reason** instead of blindly raising `maxReplicas`.

## 4. Tuning Expansion Speed: React Fast Without Oscillating

### 4.1. Why Stabilization and Policies Matter

If CPU utilization alternates 50% → 90% → 40% over short intervals, an unrestricted HPA can continually scale up and down. Every cycle triggers Pod creation/deletion, image pulls, JIT warm-up, database connections, EndpointSlice updates, and potentially node scaling—causing **churn cost** and unstable latency.

Kubernetes `autoscaling/v2` provides `behavior` to bound replica change rates:

~~~yaml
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

This snippet is **for illustration**, not a universal production recommendation. With `scaleUp.selectPolicy: Max`, HPA picks the policy allowing the largest change among configured policies; `scaleDown.selectPolicy: Min` chooses the more conservative limit. Check exact rounding behavior and replica counts in your cluster.

### 4.2. Stabilization vs. Hard Cooldowns

- `scaleUp.stabilizationWindowSeconds` looks back at recent recommendations, preventing immediate scale-up on brief spikes if set above 0.
- `scaleDown.stabilizationWindowSeconds` evaluates historical recommendations to avoid shrinking immediately once load dips; default is typically ~300 seconds in standard HPA behavior.
- `policies` constrain **the rate of replica change over a time window**, without changing metric thresholds.
- `minReplicas` and `maxReplicas` still apply.

**Do not** assume "load drops at 10:00 means Pod count drops at exactly 10:05": metric freshness, readiness, recommendations inside the window, policies, and node autoscalers all add variability.

### 4.3. Matching Response to Workload Profile

| Workload | Scale-Up Priority | Scale-Down Priority | Why |
|---|---|---|---|
| Bursty API with tight latency SLO | Keep warm min replicas, react quickly within safe ceiling | Slower, avoid flapping | Cold starts and latency spikes while waiting for new Pods. |
| Durable-queue batch worker | Scale on queue lag/backlog when nodes allow | Shrink after queue drains and work completes safely | No need to hold idle replicas if jobs resume/retry cleanly. |
| Stateful database | Avoid treating replica count like stateless scaling | Very conservative around quorum/replication | Extra replicas can raise replication overhead without boosting write throughput. |
| Cron workload with predictable bursts | Pre-scale on schedule **where supported** | Reduce after window and verify | Reactive metric HPA may lag behind sudden scheduled load. |
| Service behind slow backend | Measure downstream saturation before scaling | Avoid expanding Pods into a request flood | Scaling upstream can crash the bottlenecked backend faster. |

## 5. Reliability While Autoscaling: From Pod Ready to SLO

### 5.1. Prerequisites Before Adding Replicas Helps

- **Stateless workload or clean partitioning/state sharing**: concurrent replicas do not contend on a single file or lock.
- Service selectors, Pod labels, `containerPort`/`targetPort`, and EndpointSlices match properly.
- Readiness probes report Ready only when the app can truly serve requests (not merely when the process starts).
- Startup/liveness probes do not kill Pods during valid warm-up.
- CPU/memory requests reflect true load, and limits do not trigger excessive CPU throttling or OOMs.
- Traffic/queue load distributes evenly; sticky sessions or hot partitions can overload one Pod while average Deployment CPU looks low.
- Databases, caches, message brokers, third-party quotas, and connection pools tolerate higher total concurrency.
- Node groups have quotas/capacity, and storage/image registries/networks can scale out cleanly.

**Adding Pods never fixes bottlenecks outside the Pod.** For instance, if a database allows 100 connections and each Pod opens a 20-connection pool, scaling from 4 to 8 Pods can exhaust connections even though app CPU looks lighter.

### 5.2. Distinguishing Replica Counts Across Layers

| Field / Metric | Practical Meaning |
|---|---|
| `HPA.status.desiredReplicas` | Replicas HPA wants at the time status was reconciled. |
| `HPA.status.currentReplicas` | Current replicas HPA observes via the scale target. |
| `Deployment.spec.replicas` | Deployment desired state set by user/HPA/another controller. |
| `Deployment.status.replicas` | Total Pods managed by Deployment per status (does not imply Ready). |
| `Deployment.status.readyReplicas` | Ready Pods, not yet capturing full end-to-end health/SLO. |
| `Deployment.status.availableReplicas` | Available Pods meeting readiness and `minReadySeconds`. |
| EndpointSlice ready endpoints | Backends Service dataplane can generally select for serving. |
| Client p95/p99 and errors | Real user experience signal; the ultimate acceptance criterion. |

Watching only `HPA.status.desiredReplicas` rise misses `Pending` Pods, `ImagePullBackOff`, readiness failures, missing endpoints, and ingress/gateway errors.

### 5.3. Availability, Topology, and Minimum Capacity

A single replica may look cheap at idle yet handles node failures or rolling updates poorly. For HA applications, you can design:

~~~yaml
spec:
  replicas: 2
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
~~~

This **Deployment excerpt** illustrates spreading replicas across nodes using soft `ScheduleAnyway` preferences. It **does not** guarantee distinct nodes when node counts are small or tighter constraints dominate. Switching to `DoNotSchedule` enforces hard spread, which can leave Pods Pending and trigger node autoscalers where configured.

For critical services:

- Base `minReplicas` on HA, baseline traffic, and startup time—do not drop to 1 just to trim bills.
- Balance Pod anti-affinity/topology spread and multi-zone placement against node capacity, cross-zone cost, and failure domains.
- **PodDisruptionBudget** protects certain **voluntary** disruptions through the eviction API; it cannot prevent node failures, Pod crashes, or arbitrary deletions.
- Coordinate `maxSurge` and rollout availability with HPA so rolling updates under load do not create runaway Pods.

### 5.4. Cold Starts, JVMs, and CPU Autoscaling

With JVM services or large images, new Pods spend substantial time:

1. Scheduling (or waiting for a node autoscaler).
2. Pulling images.
3. Running init containers.
4. Booting JVM/JIT/class loading, loading configs/Secrets, warming caches, opening DB pools.
5. Passing startup/readiness probes and entering EndpointSlices.

HPA may raise replicas after CPU spikes while new Pods remain unready, making **time from scale decision to Ready** an essential metric to track independently. Under sharp bursts, queues/buffers, pre-warming, min capacity, and traffic forecasting often outperform simply lowering the CPU target.

### 5.5. Good CPU Does Not Guarantee Good Latency

Examples:

- I/O-bound app: CPU sits at 20%, yet requests stall waiting on a database; CPU HPA never scales.
- Memory-bound app: CPU is low while heap nears OOM; CPU scaling does not help, and memory autoscaling may not reclaim held heap quickly.
- Hot partition: one Pod runs at 100% CPU while three sit idle → average CPU stays below target.
- External API rate limits: adding Pods pushes total traffic past partner quotas, raising 429 errors.
- TLS handshake/ingress bottleneck: backend Pods are healthy while edge limits produce 503s/latency.

To protect SLOs, pick metrics **correlated with true saturation and work** (e.g., in-flight requests, queue lag, latency-aware custom metrics), backed by verified adapters and design—never assume "60% CPU utilization" fits every service.

## 6. Cost: Saving at the Node and Resource Usage Level, Not Just Pod Count

### 6.1. A Broad Enough Cost Model

A practical expression:

\[
C_{\text{total}} =
C_{\text{nodes}} +
C_{\text{storage}} +
C_{\text{network}} +
C_{\text{LB}} +
C_{\text{observability}} +
C_{\text{managed services}} +
C_{\text{other}}
\]

Where compute node cost can be modeled hourly:

\[
C_{\text{nodes}}=\sum_{i=1}^{n}
\left(\text{node-hours}_i \times \text{unit-price}_i\right)
\]

**Pod replica count does not directly equal node cost.** If 4 small Pods share two already-paid nodes, adding 1 more Pod may add zero to the node bill. Conversely, a Pod with huge resource requests or hard topology spread can force a brand-new node online.

### 6.2. Requests Drive Both Scheduling and Cost

Suppose an app uses 100m CPU in practice yet requests `1000m`. The scheduler reserves capacity matching the request, pushing Pods into Pending sooner and prompting the node autoscaler to add nodes despite low actual CPU use.

If requests are too low:

- Pods pack too densely, triggering contention, CPU throttling, or memory pressure.
- HPA reports "inflated" average CPU utilization relative to the tiny request and over-scales replicas.
- Node scaling lags because the scheduler sees tiny requests while the workload suffers at peak usage.

Always **right-size requests/limits from load data and usage percentiles**, rather than picking arbitrary tidy numbers in YAML.

### 6.3. Trading Baseline Capacity Against Burst Resilience

| Design Choice | Cost Benefit | Reliability Risk |
|---|---|---|
| `minReplicas: 1` | Minimizes idle running Pods | Loses redundancy; initial burst requests may stall. |
| `minReplicas: 2` or higher | Consumes baseline resources | Provides spare capacity, warm backends, safer rolling updates. |
| Lower CPU target | Scales out sooner with headroom | Typically runs more replicas/requests, potentially raising node cost. |
| Higher CPU target | Extracts more work per existing Pod | Greater latency risk before autoscaler reacts. |
| Long scale-down stabilization | Less flapping, keeps warm Pods | Retains extra capacity after load falls. |
| Very fast scale-down | Trims idle quickly | High churn, restarts/connection drains, oscillation risk. |
| Hard zone spread | Stronger failure-domain isolation across zones | May force nodes across zones and hurt bin packing. |
| Aggressive node consolidation | Cuts idle node-hours | Pod evictions/relocations can disrupt apps if PDB/drain/storage are weak. |

No single configuration is simultaneously "cheapest and most reliable" for all workloads. Define **SLOs and error budgets first**, then optimize spend within those boundaries.

### 6.4. Comparing Static vs. Autoscaled Capacity Over Time

A conceptual comparison **without assuming specific cloud pricing**:

~~~text
STATIC approach:
  node count sized for peak traffic all day
  node-hours = peak_nodes × hours_per_day

AUTOSCALING approach:
  node-hours = baseline_nodes × hours_per_day
             + extra_nodes_during_peak × peak_hours
             + overhead_for_warmup/drain/fragmentation

Decision rule:
  savings = static_cost - autoscaling_cost - extra_operational_cost
  accept when savings > organizational threshold
  AND error rate/latency/availability still meet SLO
~~~

Real billing calculations require actual invoice data, instance types/pricing, reserved/spot policies, LB/storage/data-transfer charges, minimum node pool sizes, real utilization, node provisioning delays, and scale-down hold times. Looking solely at average replica counts is never enough.

### 6.5. Hidden Costs of Autoscaling

Autoscaling can also increase:

- Database, Redis, Kafka, and external API connection counts, potentially forcing higher backend tiers.
- Image pulls and registry egress if many Pods cold-start together.
- Log, metric, and trace ingestion volume across more replicas and requests.
- Node churn, Pod disruptions, and cross-zone data transfer fees.
- Cache misses and warm-up CPU burned after scale-down.
- Engineering overhead maintaining adapters/controllers, tuning alerts, and investigating incidents.

An aggressive scale-down policy that causes 5xx errors or expensive cache rebuilds may **fail** to lower true business cost.

## 7. Designing Controlled Load Tests

### 7.1. Load Test vs. Stress Test vs. Chaos Test

| Test Type | Objective | Safety Guardrails |
|---|---|---|
| **Load test** | Verify operation under planned load and SLOs | Uses agreed target traffic and fixed duration. |
| **Stress test** | Find saturation/failure point and recovery | Run only in isolated staging/clusters with quotas and kill switch. |
| **Soak test** | Observe stability across hours of steady load | Requires node-hour budget and clean backend data management. |
| **Chaos/failure injection** | Test node loss, Pod termination, metric outages | Designated owner, isolation, runbook, zero real-user impact. |

The lab in Section 9 is merely a **bounded sample load test** to observe HPA—**not** a maximum cluster throughput stress test.

### 7.2. Variables to Hold Constant or Record

- Kubernetes version, node count/types, CNI/dataplane, StorageClass, autoscaler controllers.
- Container image digest/version, CPU/memory requests/limits, min/max replicas.
- HPA metrics, targets, behavior, metric collection intervals.
- Readiness/startup/liveness probes, rollout strategy, Service/Ingress/Gateway path.
- Backend dependencies, dataset, connection pools, cache warm/cold state.
- Generator location, concurrency, target RPS, duration, request mix, payload size.
- Telemetry collecting p95/p99, errors, accepted throughput, resource usage, node-hours.

If you test two configurations while simultaneously changing node types, CPU requests, database tiers, and HPA targets, you cannot tell which change helped SLOs or cut costs.

### 7.3. Phased Scenario

~~~mermaid
flowchart LR
    A["Baseline<br/>low load"]
    B["Ramp-up<br/>controlled increase"]
    C["Burst<br/>short peak"]
    D["Steady<br/>sustained hold"]
    E["Ramp-down<br/>back to baseline"]
    F["Recovery<br/>observe scale-down"]
    A --> B --> C --> D --> E --> F
~~~

Record exact start/end timestamps for every phase rather than capturing only final snapshots. During burst, new Pods may still be unready; during recovery, HPA may retain replicas due to `scaleDown.stabilizationWindowSeconds`.

### 7.4. Pass/Fail Criteria

| Verification Check | Pass Condition (Fill with Real SLOs) | When Failing |
|---|---|---|
| HPA receives metrics | `ScalingActive=True` and metrics not `<unknown>` | Inspect Metrics API, requests, adapters. |
| Scale-out | Desired/current rise under sufficient sustained load | Check target, tolerance, max, metric window. |
| Pod Ready | Ready replicas catch up to desired within budget | Scheduler/nodes/image pull/probes/resources. |
| SLO | p95/p99/error rate stay within bounds on real requests | Analyze bottlenecks; tuning HPA alone may not fix it. |
| Node scaling | If node capacity exceeded, nodes provision in time | Node group min/max, quotas, taints/affinity, provisioning. |
| Scale-down | No flapping, no connection-drain/availability violations | Behavior policies, PDB, cooldown, cache warm-up. |
| Cost | Node-hours and supporting services stay within budget | Right-size requests and scale limits vs. baseline. |

**Never invent SLO pass thresholds after viewing results** just to call a test successful. Latency, error budgets, and target traffic rates must be locked down beforehand with the service owner.

## 8. Sample Lab Cluster Architecture

### 8.1. Components and Risk Profile

In namespace `autoscaling-lab`:

1. A simple `php-apache` Deployment using the official Kubernetes HPA walkthrough image.
2. A `ClusterIP Service` so a client Job calls the workload internally.
3. An `autoscaling/v2` CPU `HorizontalPodAutoscaler` with `minReplicas: 1` and `maxReplicas: 4`.
4. A deadline-bounded `Job` with capped client Pod parallelism running short-lived requests before exiting.
5. Metrics Server and cluster autoscaling **only if already present**—never install or modify cluster-wide controllers yourself.

~~~mermaid
flowchart LR
    Job["Job load-client<br/>expires after bounded time"]
    Svc["Service php-apache<br/>ClusterIP:80"]
    App["Deployment php-apache<br/>1–4 replicas"]
    HPA["HPA autoscaling/v2<br/>CPU target"]
    MS["Metrics Server"]
    CA["Node autoscaler (if present)"]
    Nodes["Nodes"]
    Job --> Svc --> App
    App -.-> MS --> HPA
    HPA -->|"scale"| App
    App --> Nodes
    Nodes -.->|"capacity when Pod Pending"| CA
~~~

**Do not run this on production or shared clusters** without explicit load-test approval. Even with `maxReplicas=4`, generated traffic can impact nodes, Metrics Server, networking, and neighboring workloads. Run only inside an isolated practice cluster with CPU/memory quotas and bounded duration.

### 8.2. Prerequisites

- `kubectl` configured for the right kubeconfig/context with permissions in the lab namespace for Deployments/Services/Jobs/HPAs.
- A working **resource metrics API** in the cluster; without it, you can still practice manifests, though CPU HPA cannot be verified end-to-end.
- Sufficient capacity for workload Pods and client Jobs; mini clusters might **lack** a node autoscaler.
- Read access to metrics/Pods/Events within granted scope without modifying RBAC or Pod Security.
- Ability to pull `registry.k8s.io/hpa-example`. This demo image illustrates HPA and **is not a production security-hardened template**.
- No real user traffic, production databases, or sensitive data in the lab namespace.

### 8.3. Baseline Measurements Before Taking Action

Keep a baseline log:

| Indicator | Before Load | Under Load | After Load |
|---|---|---|---|
| `HPA current/desired replicas` | ... | ... | ... |
| Deployment `readyReplicas` | ... | ... | ... |
| CPU per Pod and target | ... | ... | ... |
| Pod Pending/Ready timestamps | ... | ... | ... |
| Ready nodes (if readable) | ... | ... | ... |
| Job requests succeeded/failed | ... | ... | ... |
| Client p95/p99, 5xx (if load tool supports) | ... | ... | ... |
| Total duration nodes/Pods stayed elevated | ... | ... | ... |

`kubectl top` does not report HTTP latency percentiles. With BusyBox in this lab, we collect **raw succeeded/failed request counts** and HPA transitions; for real SLO validation, use a load generator with latency histograms/time series alongside ingress/app/backend telemetry.

## 9. Safe Hands-On Lab: HPA Scales Up Under Load and Recovers

### Step 1 — Confirm Context, Permissions, and Metrics Pipeline

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

# If permitted to view APIServices:
kubectl get apiservice v1beta1.metrics.k8s.io
~~~

Proceed only on an **isolated lab cluster** with permission:

~~~bash
kubectl create namespace autoscaling-lab
kubectl auth can-i create deployments.apps -n autoscaling-lab
kubectl auth can-i create services -n autoscaling-lab
kubectl auth can-i create horizontalpodautoscalers.autoscaling -n autoscaling-lab
kubectl auth can-i create jobs.batch -n autoscaling-lab
kubectl -n autoscaling-lab get resourcequota,limitrange
~~~

If you cannot create namespaces, use your assigned lab namespace and **update the namespace across all manifests/commands/FQDNs**. If the metrics API is unavailable, **do not install Metrics Server or alter kubelet TLS on a shared cluster**. Ask platform admins, or mark that prerequisite unmet.

### Step 2 — Internal Deployment and Service

Save as `workload.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: php-apache
  namespace: autoscaling-lab
  labels:
    app: php-apache
spec:
  replicas: 1
  selector:
    matchLabels:
      app: php-apache
  template:
    metadata:
      labels:
        app: php-apache
    spec:
      automountServiceAccountToken: false
      containers:
        - name: php-apache
          image: registry.k8s.io/hpa-example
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
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: php-apache
  namespace: autoscaling-lab
spec:
  type: ClusterIP
  selector:
    app: php-apache
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Why this image?** `registry.k8s.io/hpa-example` is the PHP/Apache image used in the official Kubernetes HPA walkthrough, burning CPU when serving requests so resource CPU metrics change noticeably without writing a custom app.

Do not mistake this demo image for production-hardened workloads: clusters enforcing Pod Security Restricted, image signing/admission, or registry allowlists may **reject** it. If rejected, stop the lab or substitute a platform-approved internal image (with compatible port/probes); **never weaken security policies** just to run a demo.

CPU/memory limits help bound demo Pod footprint, though overall impact still depends on nodes and quotas—inspect lab capacity first.

### Step 3 — CPU HPA

Save as `hpa.yaml`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: php-apache
  namespace: autoscaling-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: php-apache
  minReplicas: 1
  maxReplicas: 4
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
    scaleDown:
      stabilizationWindowSeconds: 180
      selectPolicy: Min
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
~~~

Explanation:

- `scaleTargetRef` points to the **existing Deployment** exposing the scale subresource.
- `averageUtilization: 60` is measured relative to CPU requests, **not** 60% of node CPU.
- `minReplicas: 1` fits a lab; HA services generally require higher baseline replicas.
- `maxReplicas: 4` keeps the experiment bounded; it does not guarantee all 4 are Ready if nodes lack capacity.
- `scaleUp` permits adding at most 2 Pods per 60s policy window, still subject to the metric formula and max bound.
- `scaleDown` keeps recommendations for a 180-second window and steps down by at most 1 Pod per 60s policy, making recovery easy to observe.

Policies here do not shorten **metric collection intervals**, image pull times, or node provisioning delays.

### Step 4 — Dry-Run, Create Workload, and Wait for Readiness

~~~bash
kubectl apply --dry-run=server -f workload.yaml
kubectl apply --dry-run=server -f hpa.yaml

kubectl diff -f workload.yaml
kubectl apply -f workload.yaml
kubectl apply -f hpa.yaml

kubectl -n autoscaling-lab rollout status \
  deployment/php-apache --timeout=180s
kubectl -n autoscaling-lab get deployments,services,hpa
kubectl -n autoscaling-lab get pods -o wide
kubectl -n autoscaling-lab get endpointslices \
  -l kubernetes.io/service-name=php-apache
~~~

`kubectl diff` may exit with code `1` when differences exist, which is not necessarily an error. Although clusters using `WaitForFirstConsumer` wait to provision PVCs, this manifest uses no PVCs so no storage provisioning step occurs; if Pods stay Pending, check the scheduler, registry, and quotas.

**GitOps note:** `workload.yaml` includes `spec.replicas: 1` for initial creation. Once HPA manages the workload, avoid repeatedly re-applying manifests with a static replica count; production pipelines should prevent another controller from continually overwriting HPA's `spec.replicas`.

### Step 5 — Verify CPU Metrics Before Generating Load

~~~bash
kubectl -n autoscaling-lab top pods
kubectl -n autoscaling-lab get hpa php-apache
kubectl -n autoscaling-lab describe hpa php-apache
kubectl -n autoscaling-lab get deployment php-apache \
  -o jsonpath='{.status.readyReplicas}{"\n"}'
~~~

Right after creation, the metric may temporarily show `<unknown>` while Metrics Server gathers initial samples. Wait for metrics to appear before drawing conclusions. If `<unknown>` persists, document it and follow the runbook in Section 11—**never push heavy load while blind**.

### Step 6 — Create a Deadline-Bounded Load Job with Capped Concurrency

Save as `load-job.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: php-apache-load
  namespace: autoscaling-lab
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 150
  ttlSecondsAfterFinished: 600
  parallelism: 2
  completions: 2
  template:
    metadata:
      labels:
        app: php-apache-load
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: client
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -u
              end=$(( $(date +%s) + 120 ))
              ok=0
              failed=0
              while [ "$(date +%s)" -lt "$end" ]; do
                if wget -q -T 3 -O /dev/null \
                    http://php-apache.autoscaling-lab.svc.cluster.local/; then
                  ok=$((ok + 1))
                else
                  failed=$((failed + 1))
                  sleep 1
                fi
              done
              echo "successful=$ok failed=$failed"
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 150m
              memory: 64Mi
~~~

Safety features:

- The Job **calls only the ClusterIP in the lab namespace**, never external or production endpoints.
- At most **2 client Pods** and **2 completions**, each sending requests for roughly 120 seconds.
- `activeDeadlineSeconds: 150` caps runtime at the Job level even if Pods stall; `backoffLimit: 0` prevents endless retries.
- `ttlSecondsAfterFinished` requests automatic cleanup after completion; since TTL controllers may not run or delete immediately on all clusters, perform explicit cleanup too.
- Generator CPU/memory limits bound cluster impact, yet **do not guarantee enough load to trigger HPA** given node contention and metric windows.
- Never increase client count, RPS, `maxReplicas`, and CPU limits simultaneously without an approved test plan.

### Step 7 — Run Load and Watch in Separate Terminals

Only after verifying context/namespace isolation and active metrics:

~~~bash
kubectl apply --dry-run=server -f load-job.yaml
kubectl apply -f load-job.yaml
kubectl -n autoscaling-lab get jobs,pods -o wide
~~~

In the HPA-watching terminal:

~~~bash
kubectl -n autoscaling-lab get hpa php-apache --watch
~~~

In another terminal, take repeated snapshots:

~~~bash
kubectl -n autoscaling-lab top pods
kubectl -n autoscaling-lab get deployment php-apache
kubectl -n autoscaling-lab get pods -l app=php-apache -o wide
kubectl -n autoscaling-lab describe hpa php-apache
~~~

Once the Job finishes or hits its deadline:

~~~bash
kubectl -n autoscaling-lab get job php-apache-load
kubectl -n autoscaling-lab logs \
  -l batch.kubernetes.io/job-name=php-apache-load \
  --all-containers=true --prefix=true --max-log-requests=2
kubectl -n autoscaling-lab get events --sort-by=.lastTimestamp
~~~

The logs command uses a label selector across both client Pods. Once the TTL controller deletes a finished Job, Pod logs may vanish too, so collect logs/metrics during the test window per cluster observability policy.

**Expected evidence if CPU load is high enough and metrics refresh in time:**

- Target CPU utilization exceeds 60% in one or more intervals.
- HPA `desiredReplicas` climbs from 1, possibly reaching 2–4 depending on load and policies.
- Deployment creates extra Pods; `readyReplicas` rises as Pods pass readiness.
- Once the Job stops, CPU falls; HPA will not shrink immediately because of `scaleDown.stabilizationWindowSeconds: 180` and the 1-Pod/60s reduction cap.

**There is no guarantee HPA must reach 4 replicas.** If the run is too short, CPU stays low, or metric sampling misses the peak, scaling may not trigger. Record the honest test result rather than ramping load on unauthorized environments.

### Step 8 — Separate Replica State from Node Capacity

~~~bash
kubectl -n autoscaling-lab get hpa php-apache -o yaml
kubectl -n autoscaling-lab get deployment php-apache -o yaml
kubectl -n autoscaling-lab get pods -l app=php-apache -o wide
kubectl -n autoscaling-lab get events --sort-by=.lastTimestamp

# If authorized to inspect nodes:
kubectl get nodes
kubectl top nodes
~~~

Diagnosis guide:

| Observation | Initial Conclusion |
|---|---|
| HPA desired rises, Pod Ready rises | Workload-level scale-out succeeded. |
| HPA desired rises, Pods stay Pending | Check `FailedScheduling`/quotas/node provisioning—do not blame HPA formula first. |
| Pods Running but not Ready | Startup/readiness/probes/backend not ready to serve. |
| Enough Ready Pods yet Job requests fail | Check Service/EndpointSlices, networking, and app errors. |
| Node count unchanged on minikube/kind | Likely no node autoscaler; HPA scales only within available capacity. |
| Node count rises after a few minutes | Node provisioning active; measure lag and node-hour cost. |

### Step 9 — Watch Scale-Down Without Jumping to Conclusions

Once the Job stops generating load, keep watching HPA/Deployment through the stabilization period:

~~~bash
kubectl -n autoscaling-lab get hpa php-apache
kubectl -n autoscaling-lab get deployment php-apache
kubectl -n autoscaling-lab get pods -l app=php-apache
~~~

HPA may hold the higher replica count for a while. If replicas do not drop:

- Check that the Job actually finished/stopped.
- Check whether current CPU still sits above target or metrics are missing.
- Could another metric in the HPA still demand high replicas? (This lab uses only CPU.)
- Are scale-down stabilization, recommendation history, or policy caps holding it?
- Were `minReplicas`, GitOps, or the scale target modified externally?

**Do not force-delete Pods to "prove scale-down."** Deleting a Pod triggers the Deployment to recreate it to match desired replicas—that is not HPA scaling down.

### Step 10 — Clean Up and Record Cost Results

Verify context and namespace:

~~~bash
kubectl config current-context
kubectl -n autoscaling-lab get deployment,service,hpa,job,pod
~~~

Only if `autoscaling-lab` is your own dedicated namespace containing no other users' workloads or data:

~~~bash
kubectl delete namespace autoscaling-lab
~~~

Never delete `metrics-server`, node autoscalers, StorageClasses, node pools, or shared cluster-scoped resources. In a shared training namespace, delete only the specific Deployment/Service/HPA/Job you created per policy rather than wiping the whole namespace.

**Results table:**

| Phase | CPU Target/Current | Desired/Ready Replicas | Errors/RPS | Nodes Ready | Notes |
|---|---|---|---|---|---|
| Baseline | ... | ... | ... | ... | Were metrics stable? |
| While Job active | ... | ... | ... | ... | When did HPA rescale? |
| After new Pods Ready | ... | ... | ... | ... | Lag from scale decision to Ready? |
| After Job stops | ... | ... | ... | ... | Did CPU drop? |
| After stabilization | ... | ... | ... | ... | Did scale-down stay stable? |

This lab verifies **only one narrow slice of CPU HPA on a demo workload**. Proving production SLOs and cost efficiency requires histogram-capable traffic generators, real node-hour/billing data, repeated trials, failure tests, and clean comparison baselines.

## 10. Evaluating Results: Did Scaling Truly Improve Reliability?

### 10.1. Measure Response Time Across Every Stage

Define milestones:

~~~text
t0 = traffic begins rising
t1 = CPU/queue metrics begin reflecting load
t2 = HPA status desiredReplicas increases
t3 = ReplicaSet/Deployment creates new Pods
t4 = new Pods are scheduled
t5 = Pods pass startup/readiness probes and become Ready
t6 = EndpointSlice lists Ready backends and requests reach new Pods
t7 = latency/errors return within SLO bounds
~~~

We can derive:

\[
T_{\text{response}} = t_7 - t_0
\]

\[
T_{\text{pod-ready}} = t_5 - t_2
\]

There is no single "standard Kubernetes benchmark" for these two durations: they depend on your app, node autoscaler, network, images, dependencies, and observation intervals. What matters is whether they **fit inside your SLOs and realistic burst tolerance**.

If `t2` is early yet `t5` is late, prioritize **startup, image size, node capacity, init containers, secrets, and probes**. If `t5` is early yet `t7` does not improve, inspect **load balancing, hot partitions, databases, queues, proxies, or app code**.

### 10.2. Aligning Metrics with Business Requirements

| Operational Goal | Suggested Scaling Metric | Outcome Validation Metric |
|---|---|---|
| CPU-bound HTTP API | CPU utilization, in-flight requests (with adapter) | p95/p99, 5xx, throughput, backend saturation. |
| Queue worker | Queue length, age of oldest message, lag (via event/custom metric) | End-to-end processing latency, retries, dead-letter count. |
| Batch processing | Job backlog or task concurrency | Time-to-complete, cost per completed task, error/duplicate rate. |
| Streaming/gRPC | In-flight streams, connection load, custom saturation metric | Stream resets, latency, connection drain, memory. |
| Cache service | Requests, hit/miss, workload resource usage | Cache hit ratio, tail latency, origin overload. |
| Database read replicas | Query load and replication lag (via proper controller) | Read latency, replica lag, consistency, write-leader health. |

Not all of these metrics are supplied natively by the HPA API. **Custom/external metrics require dedicated adapters/controllers** along with authentication, freshness checks, monitoring, and safeguards against metric manipulation.

### 10.3. P95/P99 Can Worsen Even as Average CPU Drops

An example:

~~~text
Before scaling:
  Average CPU 90%, p99 latency 450 ms, error rate 1%

After scaling:
  Average CPU 45%, p99 latency 520 ms, error rate 2%
~~~

Illustrative numbers. HPA succeeded in lowering average CPU, yet **user experience degraded**. Possible reasons:

- New Pods opened extra connection pools, exhausting database connections.
- Cold caches caused extra origin database queries.
- Sticky sessions or skew kept routing most traffic to one Pod.
- Unmonitored throttling or queueing at LB/Ingress/sidecar proxies.
- Average CPU masked one hot Pod while several Pods remained unready.

Acceptance criteria must prioritize **latency, error budgets, and functional correctness**, never declaring victory from CPU metrics alone.

### 10.4. Verifying Scale-Down Does Not Drop Work

For stateless web apps, Pod termination during HPA scale-down must let in-flight requests finish within an adequate grace period; Service/Ingress readiness removal and connection draining must align.

For queue workers, take extra care never to terminate a Pod mid-message without acknowledgement/retry semantics. Check:

- SIGTERM handling and `terminationGracePeriodSeconds`.
- Readiness flipping off at drain start so no new work is accepted during shutdown.
- Queue visibility timeouts, ack/nack semantics, retry budgets, and idempotency.
- `preStop` hooks are best-effort and are not guaranteed to execute on sudden node loss.
- PDBs bound certain voluntary disruptions, **never** replacing proper app shutdown logic.

Holding Pods slightly longer on scale-down uses slightly more compute, yet often saves **far more** than incident costs, retries, and corrupted state.

### 10.5. Tracking Node Cost Impact Over Time

Collect:

- Node counts and node-hours **before, during, and after peaks**.
- Total requested resources scheduled vs. actual usage.
- Node provisioning, draining, and consolidation times.
- Duration Pods stayed unscheduled, pending reasons, and node overprovisioning.
- Incremental LB, egress, storage, and observability spend from higher traffic/Pods.

Many clusters enforce fixed minimum node counts, so HPA dropping from 4 Pods to 1 **does not cut the node bill immediately**. When a node autoscaler tries to remove nodes, PDBs, topology rules, local storage, volume attachments, and termination grace periods can keep nodes running longer.

### 10.6. Configuration Decision Matrix

| Configuration Change | When Appropriate | What Must Be Re-Measured |
|---|---|---|
| Raise `minReplicas` | Warm capacity/HA critical, long cold starts | Idle node-hours, availability, rollout success. |
| Lower CPU target | Need earlier scale-out before CPU saturation | p99 latency, replica/node-hours, flapping. |
| Raise `maxReplicas` | Proven need for higher throughput and downstream tolerates it | Node quotas, DB connections, API limits, total cost. |
| Longer scale-down stabilization | Back-to-back bursts, expensive startups, churn | Added Pod hold cost, draining, burst recovery. |
| Right-size CPU requests | Requests far too high or low compared to usage | Bin packing, scheduling, CPU throttling, HPA ratio. |
| Enable node autoscaler / tune node pool | Pods Pending on node shortage and infra scaling allowed | Provisioning lag, quotas, spread, consolidation, cost. |
| Switch CPU to queue/custom metric | CPU poorly correlated with workload saturation | Metric freshness, adapter reliability, queue age/SLO. |

Test each change individually or in controlled experiments; never alter every parameter at once to "optimize fast."

## 11. Runbook: HPA Not Scaling, Scaling Too Slowly, or Cost Spiking Unexpectedly

### 11.1. Layered Troubleshooting Flow

~~~mermaid
flowchart TD
    A["High latency/5xx or abnormal HPA"]
    B{"Metrics API and<br/>HPA ScalingActive?"}
    C["Metrics Server / adapter,<br/>CPU requests / freshness"]
    D{"Do desired replicas<br/>increase properly under load?"}
    E["Inspect target, tolerance,<br/>min/max, behavior, metrics"]
    F{"Are new Pods<br/>getting scheduled?"}
    G["FailedScheduling Events,<br/>requests, quota, node autoscaler"]
    H{"Are Pods Ready?"}
    I["Image pull, startup,<br/>readiness, limits, dependencies"]
    J{"Did Service/client SLO<br/>improve?"}
    K["Check LB/EndpointSlice,<br/>DB, queues, downstream, skew"]
    L["Compare SLO and cost,<br/>update baseline"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"No"| I
    H -->|"Yes"| J
    J -->|"No"| K
    J -->|"Yes"| L
~~~

Trace from **metric source** → **HPA desired** → **Pod scheduling/readiness** → **successful requests**. Never start by raising `maxReplicas` or lowering CPU targets when the root cause is the database or node quotas.

### 11.2. Read-Only API Commands

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get hpa TEN_HPA -o yaml

kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE top pods
~~~

If authorized:

~~~bash
kubectl get nodes
kubectl top nodes
kubectl describe node TEN_NODE
kubectl get apiservice v1beta1.metrics.k8s.io
~~~

Read only within your RBAC scope; if node autoscaler or `kube-system` Metrics Server logs are needed, ask platform/SRE rather than granting yourself extra access.

### 11.3. Common Failure Modes

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| HPA target `<unknown>` | Metrics API missing data / Pod lacks samples / adapter error | `kubectl top`, HPA Events, CPU requests, metric freshness. |
| `FailedGetResourceMetric` | Metrics Server failure or missing container CPU request | Inspect requests on all evaluated containers, Metrics API, namespace. |
| HPA `ScalingActive=False` | Metrics invalid or unreachable | HPA reason/message, Metrics Server/adapter health. |
| CPU climbs yet replicas hold steady | Inside tolerance, insufficient time window, at `maxReplicas`, low mean | Per-Pod CPU, target, min/max, behavior, HPA status. |
| HPA desired grows yet Deployment lags | Wrong scale target, reconciliation conflict, GitOps pinning `replicas` | `scaleTargetRef`, Deployment Events, field managers, audit logs. |
| Deployment creates Pods but `Pending` | Short on CPU/memory/nodes, quota, affinity/taints, topology | `FailedScheduling` Events, requests, node pool quotas. |
| Node autoscaler stops adding nodes | Node group cap/quota, shape mismatch, taint/affinity/PV constraints | Platform provisioner logs, unschedulable reasons, scaling caps. |
| Pods Running yet unready | Slow startup, failing probes, dependency or image config errors | `describe pod`, logs, init/readiness, resource throttling. |
| HPA at max, 5xx still rising | Max too low or downstream bottleneck | Traffic/SLO, backend saturation, node budget—don't just bump max. |
| HPA swings up and down continually | Noisy metrics, aggressive scaleDown, unstable CPU target | `behavior`/stabilization, metric sampling, cache warm-up. |
| Slow scale-down | Stabilization, multi-metric constraint, missing samples, background load | HPA conditions/policies, running Jobs, queue lag. |
| Nodes fail to shrink when Pods drop | No node autoscaler or scale-down blocked | Node pool min size, PDB, local storage, affinity, utilization. |
| Low CPU yet high latency | I/O/DB/network bottleneck, hot partitions | p99, queues, DB connections, individual Pod metrics. |
| OOMKilled after scale-out | Wrong memory budget/requests or cache/connection pools | Container memory usage, `lastState`, limits, image/app behavior. |
| Requests inflate node cost | Overly conservative requests, poor bin packing | Right-sizing, requests vs. usage percentiles, topology constraints. |
| Erratic metrics alongside VPA | VPA alters CPU requests, shifting HPA % denominator | VPA mode/updates, before/after requests, HPA metric type. |
| Load test hits production | Wrong kubeconfig context or unscoped Service URL | **Stop test immediately** per incident runbook; verify source and impact. |

### 11.4. When Metrics Server Goes Down

An HPA relying on CPU/memory resource metrics cannot receive updated recommendations. Prepare by having:

1. Baseline `minReplicas` high enough to keep the service running short-term.
2. Alerts when `ScalingActive=False` or `<unknown>` persists.
3. HA/supported Metrics Server configuration and verified kubelet connectivity/auth.
4. An **owner-approved manual mitigation** runbook (e.g., temporary capacity bump) if SLOs degrade—noting HPA/GitOps may override manual changes.
5. Capacity and cost visibility during metrics outages rather than treating HPA as your sole monitoring tool.

Never "quick-fix" metrics issues by disabling kubelet certificate verification in production, as that weakens metrics-pipeline security.

### 11.5. Checking CPU Throttling and Overly Tight Limits

Suppose a Pod sets CPU request 200m and CPU limit 250m, while spike demand needs 500m. Even as HPA adds replicas, each Pod gets throttled frequently and tail latency rises.

Investigation steps:

- Raw CPU usage metrics (not utilization % alone).
- Container/cgroup CPU throttling metrics from monitoring.
- Requests/limits relative to process concurrency and startup time.
- True CPU-bound execution vs. downstream waits.
- HPA behavior and minimum capacity.

Setting tiny CPU limits to "save resources" often causes severe tail latency and unnecessary Pod/node expansion. Yet do not blindly strip all limits if cluster ResourceQuota/LimitRange rules mandate them—evaluate policies alongside measurements.

### 11.6. Downscaling Under Long-Running Jobs or Missing Metrics

When HPA uses multiple metrics (CPU + queue lag), low CPU does not mean HPA should scale down: queue lag may still demand high replicas. When any metric errors out, HPA may skip **downscale** recommendations from other metrics to avoid under-provisioning.

Troubleshooting steps:

~~~bash
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get hpa TEN_HPA -o yaml
kubectl -n TEN_NAMESPACE get jobs,pods
~~~

Inspect `status.currentMetrics`, `status.conditions`, target/adapter errors, and workload logs. Never delete Jobs processing real data to force downscaling, and never drop `minReplicas` below HA needs.

### 11.7. Diagnosing Costs Not Returning to Baseline

| What You See | Possible Explanation |
|---|---|
| HPA shrank replicas yet node count stayed unchanged | Node pool min size; no autoscaler; consolidation blocked; resource fragmentation. |
| Nodes shrink slowly | Drain grace period, PDB, volume detaches, node termination policies, cloud cooldown. |
| Replicas low yet bill stays high | Reserved/committed capacity, fixed LB/storage/network or control-plane costs. |
| Replicas increased without adding nodes | Spare allocatable capacity on existing nodes—often **good** for cost. |
| Nodes spiked for just a few Pods | Huge requests, hard spread/affinity, or poorly matched instance shapes. |

Scaling efficiency must be evaluated on **actual node-hours, chargeback, and billing**, not Pod count alone.

## 12. Decision Scenarios: Balancing Reliability and Cost

### 12.1. Scenario A — API with 5-Minute Bursts at the Top of the Hour

An app stays mostly quiet, then receives heavy traffic for a few minutes each hour. CPU HPA targets 70% with `minReplicas: 1`, a heavy image, and slow cold start. By the time CPU climbs enough for HPA to react, p99 latency has already breached SLO.

**Options to evaluate:**

1. Keep higher `minReplicas` or maintain warm Pods across predictable windows.
2. Optimize startup speed: smaller image, slim init containers, JVM warm-up, cache and DB pool initialization.
3. Tune HPA target/behavior to react earlier, though avoid tuning CPU target alone if CPU misses latency correlation.
4. Add queueing/buffering if async processing fits business semantics.
5. Verify node autoscaler headroom, quotas, and node spin-up speed before bursts hit.

**Costs to compare:** extra time holding warm Pods/nodes vs. latency, error, and cache-miss impact. For predictable spikes, scheduled pre-scaling can cost less than holding peak capacity all day, though it adds operational complexity over pure CPU HPA.

### 12.2. Scenario B — HPA Scales Replicas While the Database Bottlenecks

Traffic pushes app Pods from 2 to 6. Each Pod opens 30 database connections. The database caps connections closely, so timeouts spike.

**Never fix this by bumping `maxReplicas` to 20.** Instead inspect:

- Per-Pod connection pools and total connection counts.
- Query latency, locks, transactions, and DB CPU/I/O.
- Load shedding, backpressure, and timeout budgets.
- Caching, rate limiting, or queue buffering.
- Read/write splitting or DB scaling where architecture allows.

App autoscaling helps only when the bottleneck lies in **app Pod compute capacity**. Once the bottleneck shifts downstream to the DB, more Pods worsen SLOs and inflate costs.

### 12.3. Scenario C — HPA Wants 10 Pods While Nodes Fit Only 6

HPA desired=10, Deployment creates the Pods, yet four stay Pending with `Insufficient cpu`. The node autoscaler hit its node group cap, or node shapes fail to fit requests.

Steps to resolve:

1. Read `kubectl describe pod` and scheduler Events; never blame physical node CPU shortages when inflated **requests** cause it.
2. Check node pool quotas, instance shapes, taints, affinity, topology spread, and PV/node affinity.
3. Right-size requests from real telemetry if oversized, without cutting blindly just to pack Pods tighter.
4. Raise node group caps/quotas **with budget and approval** if extra capacity is warranted.
5. If latency remains high waiting for new nodes, add warm headroom/buffering and log node provisioning lag.

**Takeaway:** HPA incrementing `spec.replicas` does not directly provision nodes. The node autoscaler is a separate control loop subject to cloud quotas and policies.

### 12.4. Scenario D — Scale-Down Saves Nodes Yet Disrupts Traffic

Post-peak, HPA shrinks replicas and the node autoscaler plans to drain a node. Pods still holding long requests or open streams lack aligned PDB and termination settings.

Mitigations:

- Tune grace periods, readiness draining, and app SIGTERM handling.
- Review which voluntary evictions PDBs protect and whether they stall node consolidation.
- Measure stream resets, retries/duplicates, and drain duration.
- Aggressive scale-down should follow—not precede—SLO verification.

Saved node-hours rarely offset dropped sessions, rolled-back transactions, or recurring incidents.

### 12.5. Scenario E — Queue Worker Must Clear Backlog Without Wasting Nodes

A worker drains a durable queue; CPU stays low waiting on I/O while backlog grows. CPU HPA fails to add workers.

Consider external queue-lag/message-count metrics or KEDA if installed. Before deploying:

- Measure throughput per worker and maximum worker count downstream can bear.
- Define activation thresholds, cooldowns, and scale-to-zero behavior matching acceptable lag.
- Ensure retries, idempotency, and broker visibility timeouts work cleanly.
- Bound costs with max replicas, node pool caps, and backpressure.
- Measure p95/p99 queue age, processed messages, and failed/dead-letter counts—not CPU alone.

CPU HPA, event-driven autoscaling, and Job concurrency have **distinct semantics**; never manually treat a Job like a Deployment when its controller manages `parallelism` and `completions`.

### 12.6. Scenario F — Pods Scale Down While the Bill Stays Flat

HPA drops from 6 to 2 replicas, yet minimum node pool size stays 3 nodes and consolidation conditions are unmet. CPU usage drops while node-hours stay unchanged.

Evaluation path:

- Distinguish saving **idle CPU/memory** from saving **actual node spend**.
- Review requests and bin packing; spread Pods may block node removal.
- Inspect hard topology rules, PDBs, local volumes, and critical workloads blocking drains.
- Weigh baseline node pool spend against availability SLAs.
- Shrink minimum node pool sizes only after HA/failure-domain analysis, never solely from a low CPU graph.

## 13. Pre-Production Verification Checklist

### 13.1. Workload Structure and Metrics

- [ ] Verified the workload can scale horizontally without breaking state or transactions.
- [ ] CPU/memory `Resource requests` exist for relevant containers, derived from real load.
- [ ] Confirmed presence, versions, and health ownership of `Metrics Server`, custom adapters, or KEDA.
- [ ] HPA `scaleTargetRef` points to the exact scale-capable workload without competing replica controllers.
- [ ] Chosen metric correlates with real bottlenecks and SLOs, not just convenient CPU readings.
- [ ] Metric timestamps and alerts exist for `ScalingActive=False` and `<unknown>` targets.
- [ ] Readiness/startup/liveness probes match app lifecycle without causing restart loops under load.
- [ ] Service/EndpointSlice/Ingress/Gateway routes traffic strictly to Ready Pods, not merely Running ones.

### 13.2. Capacity Bounds and HA

- [ ] `minReplicas` accounts for availability/failure domains and cold-start budgets, not minimum Pod count alone.
- [ ] `maxReplicas` reflects downstream capacity, node quotas, connection pools, and budget limits.
- [ ] Scale-up behavior meets SLO responsiveness; scale-down behavior avoids flapping/disruption.
- [ ] Node capacity or node autoscalers are configured with matching node groups, min/max, taints, affinity, and topology.
- [ ] Plan exists for Pending Pods if node autoscalers fail or hit quotas.
- [ ] Suitable PDBs, termination grace, and connection draining handle voluntary evictions and long connections.
- [ ] Accounted for CPU throttling, memory OOMs, and cold-start/warm-up penalties.
- [ ] Databases, brokers, caches, and external APIs handle maximum Pod concurrency and rate limits.

### 13.3. Testing and Observability

- [ ] Baseline p95/p99, error rate, RPS, node-hours, and Ready replicas recorded beforehand.
- [ ] Load generator runs only in authorized environments with dedicated namespace, deadline, concurrency cap, and kill switch.
- [ ] Tested baseline, ramp-up, burst, steady, ramp-down, and recovery phases as planned.
- [ ] Measured HPA desired → Pod scheduled → Ready → EndpointSlice → SLO recovery end-to-end.
- [ ] Tested failure modes (unavailable metrics, node caps, unready apps, downstream bottlenecks) in staging where permitted.
- [ ] Dashboards separate Pod CPU usage, request utilization, node usage, throttling, and metric freshness.
- [ ] Test payloads exclude sensitive data and never strike unintended production endpoints.
- [ ] Rollback plan exists in manifests/GitOps to halt tests if SLOs or budgets breach.

### 13.4. Budget and Operations

- [ ] Compared static vs. dynamic costs using **real node-hours**, not replica count alone.
- [ ] Requests allow efficient scheduler bin packing while retaining headroom.
- [ ] Cost guardrails exist: namespace quotas, `maxReplicas`, node pool caps/budget alerts.
- [ ] Clear owners exist for HPA settings, node autoscalers, metrics adapters, and backend dependencies.
- [ ] Clear rollback responsibility and test stop controls—never force-delete production Pods.
- [ ] Runbooks exist for Metrics Server/adapter outages and HPA hitting max.
- [ ] Regular reviews track changing RPS profiles, resource footprints, and cloud pricing.

## 14. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "Adding HPA makes Kubernetes add nodes automatically." | HPA changes replicas; node autoscaling is a separate controller/infra layer. |
| "More replicas always improve SLOs." | Pods may stay Pending/unready or the bottleneck may sit in the DB/network. |
| "60% CPU target means 60% of node CPU." | Resource HPA CPU utilization usually divides usage by workload CPU requests. |
| "HPA not scaling immediately when CPU crosses threshold is a bug." | Metric sampling, tolerance, readiness, policies, and stabilization all introduce delay. |
| "`maxReplicas: 10` guarantees 10 Ready Pods." | Scheduler, node capacity, image pulls, readiness, and quotas still govern actual count. |
| "`minReplicas: 1` is always cheapest and safe enough." | It forfeits HA, raises cold-start/incident costs, and may not lower the node bill. |
| "Lower Pod count equals lower node spend." | Node pool minimums, consolidation rules, and fixed costs may stay unchanged. |
| "HPA reads any metric without an adapter." | Resource CPU/memory require a metrics pipeline; custom/external metrics require adapters. |
| "`kubectl top` shows p99 latency." | Metrics Server provides resource telemetry, not SLO request monitoring. |
| "Low CPU proves the app isn't saturated." | I/O, DB locks, queues, or hot partitions can bottleneck at low CPU. |
| "Tiny requests save money with no downside." | Leads to dense packing, throttling/evictions, and distorted HPA ratios. |
| "Inflated requests make HPA safer." | Oversized requests hurt bin packing and inflate node bills. |
| "ScaleDown to minReplicas must happen immediately after load ends." | Stabilization, missing metrics, and rate policies intentionally hold Pods longer. |
| "CPU/memory autoscaling solves cold starts." | HPA reacts after metrics; node, image, and JVM warm-up latency remains. |
| "Running auto VPA and CPU HPA together is always optimal." | VPA modifies requests, interacting directly with HPA CPU utilization calculations. |
| "PDBs prevent every kind of Pod loss." | PDBs govern certain voluntary evictions; they cannot block node failures. |
| "HPA scales any Job via `scaleTargetRef` just like a Deployment." | Jobs manage `parallelism`/`completions` separately and require fitting autoscaling designs. |
| "A passing burst test proves production cost." | You must measure node-hours/billing, real peak durations, and secondary spend. |
| "Hitting the CPU target means acceptance tests passed." | Validate latency/errors, throughput, and business correctness. |
| "A capped `maxReplicas` load test cannot harm the cluster." | Load generators still consume CPU/network and can stress shared backends. |
| "Force-deleting Pending Pods helps HPA scale better." | Controllers recreate Pending Pods as long as scheduling blockers remain. |
| "HPA can scale infinitely during emergencies." | `maxReplicas`, quotas, node pool caps, and cloud limits always apply. |

## 15. Self-Check Questions

1. Why is an increase in replica count insufficient to prove a system scaled successfully?
2. Which field does HPA modify on a Deployment, and which infrastructure component does a node autoscaler change?
3. With `currentReplicas=3`, average CPU utilization `80%`, and target `60%`, how many replicas does the basic formula suggest? Why can live HPA differ?
4. How does a `100m` CPU request with `80m` usage differ from a `400m` request with `80m` usage for HPA utilization?
5. Why can overly large requests drive node costs up even when actual CPU usage is low?
6. When an HPA target reports `<unknown>`, how do you inspect Metrics Server, Pod requests, and HPA Events?
7. What categories of issues do `AbleToScale`, `ScalingActive`, and `ScalingLimited` represent?
8. What phenomenon does `scaleDown.stabilizationWindowSeconds` address, and what is its cost trade-off?
9. Why might keeping `minReplicas: 2` remain necessary even if one Pod handles baseline traffic?
10. If HPA desired=8 while `readyReplicas=3`, which layers do you inspect and how do you triage the cause?
11. The node autoscaler fails to add nodes despite Pending Pods. What constraints or quotas could be blocking it?
12. HPA adds replicas yet p99 latency worsens. Which bottlenecks outside the app Pod should you inspect?
13. When should you prefer queue lag/event-driven metrics over CPU utilization?
14. Why can scaling down queue workers drop or duplicate messages without graceful shutdown and idempotency?
15. What feedback loop occurs when running auto VPA alongside CPU-utilization HPA?
16. Why is `kubectl top pods` insufficient to accept an HTTP API's SLOs?
17. Which timestamps would you log to measure time from HPA desired increase to Pod Ready and to SLO recovery?
18. Why is a load Job with a deadline, concurrency cap, and dedicated namespace safer than an unbounded load loop?
19. When HPA scales down to 1 Pod while node count stays unchanged, is the cloud bill guaranteed to drop?
20. Aside from node-hours, which cost items increase as replicas grow?
21. If scale-up is fast yet new Pods stall unready pulling large images, where must you optimize?
22. Does a PDB stop Pods from being lost during a node failure? Why or why not?
23. What reliability risks arise when shrinking scale-down stabilization to reclaim idle nodes faster?
24. For strict-SLA services with predictable bursts, when does pre-warming outperform CPU-only HPA?
25. Design a pass/fail table combining SLOs and cost to compare two HPA targets; which variables must stay fixed for a fair comparison?

## 16. References and Version Boundaries

Official Kubernetes documentation to cross-check against your live cluster version:

1. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): formulas, tolerance, metrics, behavior, and conditions.
2. [Kubernetes — HorizontalPodAutoscaler walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/): `php-apache` example, Metrics Server, and test load.
3. [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/): Metrics Server, CPU/memory sources, and `kubectl top`.
4. [Kubernetes — Configure a HorizontalPodAutoscaler](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): `autoscaling/v2` configuration and scaling behavior.
5. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, scheduling, throttling/OOM.
6. [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/): resource thresholds and Pod eviction.
7. [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): replica distribution and failure-domain reliability.
8. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): PodDisruptionBudgets and voluntary/involuntary disruptions.
9. [Kubernetes — Cluster Autoscaler](https://github.com/kubernetes/autoscaler/tree/master/cluster-autoscaler): node group scaling, provider integration, and limits.
10. [Kubernetes SIG Autoscaling — Vertical Pod Autoscaler](https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler): permissions and request adjustment behavior.
11. [KEDA — Autoscaling concepts](https://keda.sh/docs/latest/concepts/): event-driven metrics, triggers, and scale-to-zero when KEDA is installed.

**Scope:** Examples focus on `autoscaling/v2` HPA and typical Linux workloads. Default tolerance, HPA controller flags, metric intervals, VPA in-place resize support, KEDA, node provisioners, node pool budgets, and metric features can vary across **Kubernetes versions, cloud providers, and installed controllers**. Never apply demo settings directly to production; verify API resources and documentation matching your installed controller version before making changes.

**Key takeaway:** Autoscaling pays off when **load rises → Ready replicas rise → SLOs hold → total cost stays within budget**, and as load falls the system shrinks stably without losing work. HPA adjusts only **desired Pod counts**; Metrics Server/adapters supply signals, the scheduler/node autoscaler supplies capacity, and the application governs whether extra Pods yield higher throughput. Always verify **CPU requests, metric-to-Ready lag, p95/p99, errors, node-hours, and backend limits**, never equating replica count with reliability or cost savings.
