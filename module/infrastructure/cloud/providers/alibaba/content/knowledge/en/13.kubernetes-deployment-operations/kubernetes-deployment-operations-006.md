# HPA and On-Demand Node Pool Scaling

## 1. The Problem: Traffic Spikes Yet the Cluster Does Not Gain Compute Capacity Automatically

An e-commerce system on **Alibaba Cloud** runs a Spring Boot API in **Container Service for Kubernetes (ACK)**. Normally, three `shop-api` Pods handle steady load. During a flash promotion, request volume jumps sixfold: CPU climbs, p95 latency breaches its target, and users see 503 errors. Operators want Kubernetes to scale out Pods automatically, provision additional ECS worker nodes when existing capacity fills up, and safely scale back down after peak hours.

There are two separate scaling loops:

- **Horizontal Pod Autoscaler (HPA):** Increases or decreases a workload's **replicas** based on CPU, memory, or application metrics.
- **ACK node scaling:** Adds or removes **worker nodes** in auto-scaling-enabled **node pools** when Pods cannot schedule onto current capacity or when underutilized nodes qualify for reclamation.

**Merely enabling HPA does not automatically provision extra ECS instances.** Without spare *allocatable* CPU/memory, ENI/Pod IPs, or matching nodes, new Pods added by HPA stay **Pending**. Conversely, adding a new node does not raise replica counts; if the workload stays at three Pods, those three Pods do not split across the new node on their own.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners deploy and operate applications across RAM, VPC, ECS, OSS, databases, containers, serverless, events, monitoring, security, scaling, and cost control. This lesson in the **Kubernetes Deployment and Operations** chapter shows how to coordinate application-level autoscaling with ACK node resource scaling.

**Learning objectives:**

1. Distinguish HPA, VPA, CronHPA, Cluster Autoscaler, and node instant scaling.
2. Explain the metrics pipeline, **resource requests**, the HPA formula, min/max bounds, and `behavior`.
3. Author a Deployment, Service, `autoscaling/v2` HPA, and PodDisruptionBudget (PDB) verifiable via `kubectl`.
4. Enable node pool scaling in ACK and choose appropriately between **node auto scaling** and **node instant scaling (ACK GOATScaler)**.
5. Trace the end-to-end chain: **HPA → Pending/Unschedulable Pod → node pool scale-out → Pod Ready → ALB/Service receives traffic**.
6. Size node capacity from **allocatable**, DaemonSet overhead, requests, AZs, ENI/Pod IPs, quotas, and instance stock limits.
7. Design **readiness, graceful termination, PDBs, topology spreading, and cooldown/stabilization** to prevent flapping and dropped requests.
8. Diagnose HPA `unknown`, missing metrics, scheduler Pending, failed scale-out, blocked scale-in, and runaway costs.

**Scope:** Focuses on **ACK Managed Clusters** and HTTP Deployment workloads. CPU values, timings, thresholds, node counts, and costs are **illustrative figures**, not benchmarks or SLAs. Verify feature support against your actual ACK/Kubernetes version, Region, and node pools.

## 2. How Do the Two Autoscaling Layers Work Together?

~~~mermaid
flowchart TB
    USER["Traffic spike from users"] --> APP["Service / ALB → shop-api Pods"]
    APP --> MET["Metrics: CPU, memory, RPS, latency"]
    MET --> HPA["HPA controller"]
    HPA --> DEP["Deployment.spec.replicas increases"]
    DEP --> SCHED["Kubernetes Scheduler"]
    SCHED --> FIT{"Nodes satisfy requests, affinity, IPs?"}
    FIT -->|Yes| READY["Pod Scheduled → Ready"]
    FIT -->|No| PENDING["Pod Pending / Unschedulable"]
    PENDING --> SCALER["ACK node autoscaler or GOATScaler"]
    SCALER --> POOL["Auto node pool + ECS/ESS"]
    POOL --> NEW["Worker Node Ready"]
    NEW --> SCHED
    READY --> APP
    MET -. "Load drops" .-> DOWN["HPA reduces replicas"]
    DOWN --> EVICT["Idle/underutilized node, drainable"]
    EVICT --> SCALER
~~~

### 2.1. Division of Responsibilities

| Component | Controls | Typical Signals | Does Not Do |
| --- | --- | --- | --- |
| **Deployment/ReplicaSet** | Actual Pod count matching `replicas` | Desired value in `spec.replicas` | Measure load to decide scaling |
| **HPA** | Replica count of Deployment/StatefulSet via `scale` subresource | CPU, memory, custom/external metrics | Create ECS worker nodes |
| **Scheduler** | Binds Pods to eligible nodes | `requests`, `affinity`, taints, topology, volumes | Increase replica count |
| **ACK node auto scaling / Cluster Autoscaler** | Worker node count in Auto pools | Unschedulable Pods, **requested** utilization, drainability | Scale solely because real ECS CPU hits 90% |
| **ACK node instant scaling / GOATScaler** | Worker node count in Auto pools, event-driven | Unschedulable Pods, resource simulation/inventory | Run concurrently alongside Cluster Autoscaler |
| **ESS (Auto Scaling)** | Underlying ECS lifecycle driven by ACK node scaling | ACK-managed scaling groups/configs | Should not be manually edited bypassing ACK |
| **Service/ALB Ingress** | Routes requests to Ready Pods | Service endpoints and target health | Guarantee RDS capacity as Pods increase |

**Understand node scale-out triggers accurately:** Kubernetes-style node autoscalers watch **Pods that are unschedulable due to insufficient resources or node constraints**, then simulate which pool can fit them. They do **not** scale merely on raw ECS CPU utilization like traditional VM scaling rules.

### 2.2. Latency Across the Two Layers Differs

HPA can bump `replicas` from 3 to 6 fairly quickly, yet if nodes are lacking, provisioning adds ECS creation, OS boot, kubelet join, image pulls, init containers, app startup, and readiness time. Thus:

~~~text
End-to-end reaction time ≈
    metric update / HPA decision delay
  + scheduler placement attempt
  + node scaling duration if capacity is lacking
  + ECS boot, image pull, and Pod startup
  + readiness / traffic warming
~~~

HPA does not guarantee **instantaneous** capacity. Workloads facing abrupt spikes may need higher baseline replicas, scheduled pre-scaling, queue buffering, or traffic shedding.

## 3. Scaling Options in ACK in 2026

ACK separates **workload scaling** from **compute resource scaling**. Alibaba Cloud documentation updated September 2026 lists these options:

| Need | Tool | Notes |
| --- | --- | --- |
| Scale Pods when CPU/RPS rises | **HPA** | Suited to fluctuating online services |
| Pre-scale Pods before fixed schedules | **CronHPA** | Can pair with HPA via ACK-supported patterns; avoid two controllers fighting over `replicas` |
| Right-size CPU/memory requests | **VPA** | Adjusts requests/limits per support/mode; avoid fighting HPA on the same metric |
| Add ECS when Pods are unschedulable | **Node auto scaling** | **`cluster-autoscaler`** component, periodic evaluation |
| Event-driven, large-scale ECS provisioning | **Node instant scaling** | **`ack-goatscaler` / ACK GOATScaler**, optimized scheduling-driven provisioning |
| Temporary manual node increase or baseline change | **Manual node pool scaling** | Not load-driven automation |
| Run Pods without waiting for ECS nodes | **ECI / virtual nodes** (if supported) | Distinct from ECS node pools with separate limits and billing |

**Important update:** **Node instant scaling is not simply a rebrand of Cluster Autoscaler.** The two options use different components, have distinct constraints, and handle scaling differently. ACK allows **only one** node scaling solution active per cluster; never run `cluster-autoscaler` and ACK GOATScaler together.

In ACK, when configuring a node pool with **Scaling Mode = Auto**, clusters running Kubernetes 1.24+ may default to node instant scaling per 2026 console workflows, while older clusters may use node auto scaling. **Inspect the active Node Scaling Plan**, rather than guessing which add-on is running from the pool's Auto label alone.

### 3.1. Choosing Cluster Autoscaler vs. GOATScaler

| Criterion | Node Auto Scaling | Node Instant Scaling |
| --- | --- | --- |
| Component | `cluster-autoscaler` | ACK GOATScaler |
| Mechanism | Periodic cluster state scan | Event-driven on scheduling failures with provisioning optimization |
| Scope | Pools with Auto enabled | Pools with Auto enabled |
| Best fit | Small/medium clusters needing broad compatibility without extreme burst speed | Multi-pool/large clusters scaling frequently where provisioning speed/stock handling matters |
| Scale-in | Evaluates reclaimable requested resources and safe eviction | Evaluates thresholds, delays, and eviction rules per GOATScaler |
| Specific limits | Certain scheduler/PV/extended-resource constraints | Requires Kubernetes ≥ 1.24; different features, modes, and scale-in policies |

Speed figures like "45 seconds" in documentation are **reference figures from specific product tests**, not guaranteed creation times across every Region, instance family, or workload. Large images, ENI/IP shortages, or ECS stock limits can delay or block provisioning.

## 4. HPA as a Kubernetes Control Loop

HPA monitors metrics for a scalable workload, calculates **desired replicas**, and patches the `scale` subresource of the Deployment or StatefulSet. The Deployment/ReplicaSet controller then creates or deletes Pods.

~~~mermaid
sequenceDiagram
    participant APP as shop-api Pods
    participant MET as metrics-server / metrics adapter
    participant HPA as HPA controller
    participant API as Kubernetes API Server
    participant DEP as Deployment controller
    APP->>MET: Container resource metrics (via pipeline)
    HPA->>MET: Fetch CPU/memory or custom metrics
    MET-->>HPA: Metric samples
    HPA->>HPA: Compute desiredReplicas, apply policies & bounds
    HPA->>API: Update scale subresource
    API->>DEP: Replica target changes
    DEP->>APP: Scale Pods out or in
~~~

For HPA to function:

1. The target is a **scalable workload** (e.g., Deployment) with running Pods and valid resource requests for `Utilization` metrics.
2. The **Resource Metrics API** (`metrics.k8s.io`) works; ACK provides a compatible collector (such as `metrics-server` depending on version/config).
3. For **custom/external metrics**, deploy a **metrics adapter** exposing the Kubernetes Metrics API—for instance, Prometheus Adapter wired to Alibaba Cloud Managed Service for Prometheus.
4. RBAC allows the controller to read metrics and update scale; **never** attach a second HPA to the same target.
5. Capacity foundations exist: Pod `requests`, `maxReplicas`, node pools, and downstream backend limits are planned.

### 4.1. How `requests` Differ from `limits`

~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

- **CPU request `250m`:** Used by the scheduler to reserve roughly **0.25 vCPU**; HPA CPU `averageUtilization` computes **actual CPU usage / CPU request**.
- **CPU limit `1`:** Caps container usage at 1 vCPU via cgroup enforcement; exceeding it triggers CPU throttling. HPA does not use CPU limit as its denominator for `averageUtilization`.
- **Memory request `512Mi`:** Used by the scheduler during placement; exceeding a 1 GiB memory limit risks `OOMKilled`.
- **Omitting requests** for a `Utilization`-scaled resource prevents HPA from computing percentages on affected containers/Pods. For multi-container Pods, check requests on every container.
- **Too-low requests** inflate HPA utilization and let the scheduler overpack nodes; **too-high requests** cause Pending Pods and can trigger unnecessary ECS scale-outs.

Pods with sidecars or service mesh agents sum requests across all containers (and factor in init containers per Kubernetes rules), not just the main Spring Boot container.

## 5. HPA Formula and Calculation Example

Conceptually, Kubernetes computes:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

It then applies tolerance bands, `minReplicas`/`maxReplicas` clamps, rate-limiting policies, readiness handling, and stabilization windows. **This is a high-level formula**; the real controller handles missing metrics, unready Pods, multiple metrics, and version-specific nuances.

**CPU example:**

- Workload has **4 replicas**.
- Each Pod requests **250m** CPU.
- Average CPU usage is **180m/Pod**.
- Current utilization relative to request is \(180/250 = 72\%\).
- HPA target `averageUtilization: 60`.

Then:

\[
\left\lceil 4\times\frac{72}{60}\right\rceil
=\left\lceil 4.8\right\rceil = 5\text{ Pods}.
\]

HPA proposes **5 Pods**, subject to `behavior`, `maxReplicas`, and metric readiness rules.

| Case (current replicas = 4) | Actual Utilization | Target | Formula Desired | Notes |
| --- | ---: | ---: | ---: | --- |
| Steady CPU | 58% | 60% | 4 | Within default tolerance band, typically unchanged |
| High CPU | 90% | 60% | 6 | Scales out unless capped by max |
| Very high CPU | 180% | 60% | 12 | May be capped by max or rate policy |
| Low CPU | 24% | 60% | 2 | Scale-in waits for stabilization window |
| Missing CPU metrics | `unknown` | 60% | Unknown | Investigate Metrics API / requests |

**Note that HPA does not natively scale on HTTP request counts.** To scale by **requests/second**, **queue length**, active connections, or latency, expose appropriate custom/external metrics and an adapter; nonlinear metrics like p95 latency require careful testing for stable control loops.

### 5.1. Multiple Metrics in One HPA

Suppose an HPA tracks both CPU and memory:

- CPU recommends 6 replicas.
- Memory recommends 8 replicas.
- HPA picks **8** (the maximum) when both metrics are valid.
- If one metric errors while the other proposes **scaling down**, Kubernetes typically **skips scaling down** to avoid dropping capacity blindly; scaling up may still proceed in certain cases.

**Memory is often a poor HPA signal for Java apps.** The JVM retains heap and caches, rarely releasing memory promptly when RPS drops—preventing HPA from scaling back in after traffic subsides. Evaluate CPU, request rate, queue depth, and concurrency per app profile.

## 6. HPA `behavior`: Preventing Thrashing

HPA can oscillate when metrics spike and drop rapidly. In `autoscaling/v2`, `behavior` configures:

- **`scaleUp.stabilizationWindowSeconds`:** Window to look back at past recommendations before scaling up (default typically 0 in Kubernetes).
- **`scaleDown.stabilizationWindowSeconds`:** Holds recent recommendations to avoid premature scale-in (default typically **300 seconds**).
- **`policies`:** Caps scale rate by fixed Pod count or percentage per period.
- **`selectPolicy`:** Chooses the policy permitting the largest change (`Max`), smallest change (`Min`), or disables scaling (`Disabled`).

Example (illustrative policy for an HTTP API):

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    selectPolicy: Max
    policies:
      - type: Pods
        value: 3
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

Here, scale-up picks the faster policy while scale-down picks the **more conservative** one. Do not treat these values as optimal for every workload; apps with short requests, heavy caches, or deep queues need tailored policies.

### 6.1. Should You Set `minReplicas: 1`?

One Pod works for labs, yet it is a **single point of failure** in production. Size `minReplicas` to SLOs, AZ counts, and readiness behavior. For example, a service needing two-AZ HA might start at **3 replicas** to retain capacity during single-Pod maintenance—still verifying topology and backend HA.

Standard CPU-based HPA **does not scale to 0**. For scale-to-zero workloads, evaluate event-driven frameworks like KEDA, Knative, or serverless options supported by ACK rather than setting `minReplicas: 0` on a CPU HPA.

## 7. Sample Deployment: Safe Requests, Readiness, and Termination

Example `shop-api` running on ACK with artifacts pushed by CI/CD to **Container Registry (ACR)**. The image below is a **placeholder**; substitute a real image exposing `/actuator/health/readiness` and `/actuator/health/liveness`.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop
  labels:
    app: shop-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: shop-api
      containers:
        - name: shop-api
          image: registry.example.com/shop/shop-api:2026.11.1
          ports:
            - containerPort: 8080
              name: http
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 20
            periodSeconds: 10
            timeoutSeconds: 3
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            failureThreshold: 30
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: shop-api
  namespace: shop
spec:
  selector:
    app: shop-api
  type: ClusterIP
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Design notes:**

- `requests` feed both the **scheduler** and HPA CPU utilization—never omit them.
- `replicas: 3` is the **initial baseline**; once HPA is active, HPA owns `scale`, so configure GitOps not to overwrite `spec.replicas` back to 3.
- `readinessProbe` admits Pods into Service endpoints only once ready; never substitute liveness for readiness.
- `startupProbe` shields slow Java startups from premature liveness restarts.
- `maxSurge: 1` spawns an extra Pod during rollouts; budget node capacity and Pod IPs.
- `topologySpreadConstraints` with `ScheduleAnyway` **prefers** cross-AZ distribution without hard blocking. For strict HA, adjust rules carefully after testing Pending and autoscaler impacts.
- A 45-second `terminationGracePeriodSeconds` is only an upper ceiling; the app must also trap **SIGTERM**, stop taking new requests, and complete in-flight work.

For Spring Boot Actuator, enable probes and secure endpoints per version. Example `application.yml`:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Verify endpoints actually return `200` when Ready. Never expose dependency internals, secrets, or stack traces in public health responses.

## 8. `autoscaling/v2` HPA YAML for Deployment

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: shop-api-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: shop-api
  minReplicas: 3
  maxReplicas: 15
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
          value: 3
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
        - type: Percent
          value: 25
          periodSeconds: 60
      selectPolicy: Min
~~~

**Never** attach two HPAs to the same `shop-api` Deployment, as they will overwrite each other's replica counts. Likewise, if CI/CD or Argo CD continuously reconciles `Deployment.spec.replicas`, it will race with HPA; define a single **source of truth** and ignore `replicas` drift in GitOps when HPA owns scaling.

### 8.1. Inspecting HPA Status

~~~bash
kubectl -n shop get hpa
kubectl -n shop describe hpa shop-api-hpa
kubectl -n shop get deploy shop-api -o wide
kubectl -n shop get pods -l app=shop-api -o wide
kubectl -n shop top pods
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

If `TARGETS` displays `<unknown>/60%`, inspect **Conditions/Events** on the HPA rather than raising `maxReplicas`. Common causes include broken metrics-server, missing CPU requests, unready Pods, or an unregistered metrics API.

## 9. Custom Metrics: CPU Is Not Always the Best Signal

An API can bottleneck on **databases, queues, external APIs, I/O, or connection pools** while CPU stays at 20%. CPU-based HPA will not scale out even as p95 latency spikes.

| Workload | Candidate Metrics | Risk If Mischosen |
| --- | --- | --- |
| CPU-bound Web/API | CPU utilization / per-pod RPS | High RPS of cheap requests misses DB bottlenecks |
| Concurrency-limited API | Active requests/pod or in-flight count | Long-lived open connections may show low CPU |
| Queue worker | Queue backlog, message age, consumer lag | Over-scaling workers can overwhelm downstream DB/APIs |
| Cache-heavy Java service | CPU/RPS/p95; memory for alerts/rightsizing | Retained memory blocks scale-in after peak |
| GPU inference | GPU metrics via supported adapter | Ignoring GPU memory/queues picks wrong instances |
| Event-driven, mostly idle | Event/queue-based scaling | CPU HPA cannot scale to zero as expected |

With **Alibaba Cloud Managed Service for Prometheus**, Prometheus Adapter can expose `custom.metrics.k8s.io` or `external.metrics.k8s.io` to HPA once deployed and mapped. Below is a **conceptual configuration** for Pod metric `http_requests_per_second`; your real adapter must expose that exact metric name:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: shop-api-rps-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: shop-api
  minReplicas: 3
  maxReplicas: 15
  metrics:
    - type: Pods
      pods:
        metric:
          name: http_requests_per_second
        target:
          type: AverageValue
          averageValue: "100"
~~~

**This replaces the CPU HPA**, rather than running concurrently with `shop-api-hpa` from Section 8. Without an active adapter, this HPA cannot fetch metrics; HPA YAML alone does not create metric endpoints.

### 9.1. HPA + CronHPA + VPA

ACK supports **CronHPA** for scheduled pre-scaling and provides official integration patterns with HPA. Never run two independent controllers **competing to write `replicas`** without using the supported combined mode. Similarly, never let **VPA auto-adjust CPU requests** while HPA **scales on CPU utilization**, since HPA's denominator would keep shifting; prefer VPA recommendation-only mode or orthogonal metrics.

## 10. HPA Does Not Replace Node Pool Capacity

Suppose `shop-api` runs **3 Pods**, each requesting 500m CPU and 1 GiB memory. High CPU causes HPA to target **12 Pods**. The scheduler attempts to place 9 new Pods:

~~~mermaid
flowchart TB
    H["HPA: desiredReplicas 3 → 12"] --> D["Deployment creates 9 new Pods"]
    D --> S{"Existing nodes have allocatable & match constraints?"}
    S -->|Yes| R["Pods Scheduled/Ready"]
    S -->|No| P["Pod Pending: FailedScheduling"]
    P --> A["ACK node scaling inspects unschedulable Pods"]
    A --> POOL{"Eligible Auto pool + min/max + quota/stock/IP?"}
    POOL -->|Yes| N["ESS provisions ECS node, kubelet joins"]
    N --> R
    POOL -->|No| F["Prolonged Pending, fix capacity/scheduling"]
~~~

**Enabling node scaling does not add a node every time HPA adds a Pod.** If existing nodes fit the new Pods, no new node is created. Provisioning triggers only when the scheduler flags **Unschedulable** for reasons the autoscaler can resolve.

### 10.1. When Pending Does Not Trigger Node Creation

- The Pod is waiting on a missing PVC, Secret, or ConfigMap; **new nodes won't help**.
- `nodeSelector` asks for GPU nodes while the Auto pool only provides CPU nodes.
- A Pod requests 12 vCPU when the pool's largest instance type is 8 vCPU before system reserves.
- Taints/tolerations, topology/affinity, or AZ-bound PVs cannot be satisfied by any Auto pool.
- Instance, vCPU, ENI/IP/vSwitch quotas, ECS stock, or RAM service role permissions block node creation.
- The node pool has reached **maximum nodes**.

**Rule of thumb:** Scale Pods for workload demand; scale **nodes for scheduling feasibility**. When Pods go Pending, inspect scheduler Events before assuming ECS is out of capacity.

## 11. ACK Node Pools: Configuring Min/Max and ECS Sources

A **node pool** groups worker nodes sharing ECS/OS/runtime/vSwitch specs, labels/taints, and lifecycle settings. Auto scaling applies only to pools set to **Scaling Mode = Auto**. One pool can serve as a baseline for system workloads, while others scale dynamically for apps or GPUs.

| Node Pool Attribute | Lab Example | Question to Answer |
| --- | --- | --- |
| Scaling Mode | `Auto` | Is the cluster-level node scaling component enabled? |
| Min nodes | `2` | Enough baseline capacity for HA and system Pods? |
| Max nodes | `8` | Covers peak load while capping costs? |
| Instance types | Multiple comparable types | Is there a fallback if one instance family lacks stock? |
| vSwitches/AZs | Two or three AZs | Are spare IPs available in each AZ? |
| Image/OS | ACK-supported OS | Does it boot, join quickly, and include patches? |
| Storage | System/data disks for nodes | Is ephemeral data safe to lose on scale-in? |
| Labels | `workload=web`, `pool=general` | Which workloads may schedule here? |
| Taints | Set only when isolating workloads | Do target Pods carry matching tolerations? |
| Billing | Pay-as-you-go for elastic capacity | Are Spot VMs / interruption risks acceptable? |
| RAM role/SG | ACK-compliant role and networking | Permissions for ESS/ECS, NAT/ACR, CNI? |

**Min/Max belong to the node pool** (and multiple pools can exist); **HPA Min/Max govern workload Pod counts**. Never set `nodePool.maxNodes=15` blindly just because `HPA maxReplicas=15`, since one node can host multiple Pods alongside DaemonSet overhead.

### 11.1. Two Node Scaling Options on ACK

1. **Node auto scaling:** Choose **Node Scaling Plan: Auto Scaling**; ACK runs `cluster-autoscaler` and uses ESS to provision ECS instances for unschedulable Pods.
2. **Node instant scaling:** Choose **Node Scaling Plan: Instant Scaling**; ACK uses **GOATScaler**, accelerating multi-pool/large-scale scaling and tracking ECS inventory.

ACK Managed Clusters and ACK Dedicated Clusters have different **RAM authorization** requirements. Complete the console prechecks and grant the proper service roles—never grant `AdministratorAccess` to the whole team just to unblock a scaler.

### 11.2. Never Modify ACK-Managed ESS Groups Manually

ACK orchestrates **Elastic Compute Service (ECS)** and **Auto Scaling (ESS)** to add and remove workers. Manual edits inside ESS, ECS tags, or scaling groups outside ACK cause **configuration drift**. Manage scaling through **ACK Node Pools**, keep declarative IaC consistent, and audit change events when troubleshooting.

### 11.3. Do Node Pool Edits Apply Retroactively?

Per node pool management docs, certain configuration updates (instance types, system disks, OS images, vSwitches) primarily apply to **newly created nodes** rather than retrofitting running nodes. To upgrade OS images or swap instance specs on existing nodes, use controlled node pool upgrade/replacement workflows with drains, PDBs, and SLO monitoring.

## 12. Enabling Node Autoscaling in the ACK Console

General workflow on an **ACK Managed Cluster** (menu labels may vary slightly by edition/version):

1. Open **ACK → Clusters → select cluster → Nodes → Node Pools**.
2. Under **Node Scaling**, click **Enable** (or Edit if active). Activate **ESS/Auto Scaling** and complete prechecks if prompted.
3. Complete the required **RAM service-role authorization**.
4. Select **Node Scaling Plan = Auto Scaling** (`cluster-autoscaler`) **or** **Instant Scaling** (ACK GOATScaler)—never both.
5. Configure scale-in policies, thresholds/trigger delays, and advanced options; review warnings about local node data loss on scale-in.
6. Create or edit a node pool: set **Scaling Mode = Auto**, configure **min/max nodes**, instance types, multi-AZ vSwitches, OS image, disk, SGs, labels/taints, and billing mode.
7. Ensure Pending Pods' requests, affinities, and volumes match **at least one Auto pool** below its max node limit.
8. Verify the `cluster-autoscaler` or `ack-goatscaler` add-on is healthy, collect metrics/logs, and test in a sandbox.

**Billing note:** Auto pools can **release pay-as-you-go ECS instances** on scale-in. Subscription instances may simply be removed from the cluster without refund/release per product behavior, so never assume "scale-in = zero charges." For new nodes, also factor in system/data disks, EIP/NAT, logging, network traffic, and quotas.

## 13. Capacity Planning from `allocatable`, Not Raw vCPU

Suppose an ECS worker has **4 vCPU / 8 GiB RAM**, from which kubelet/system daemons and ACK networking reserve a slice. Illustratively, the node retains:

~~~text
Node capacity (raw spec):
  cpu=4000m, memory=8192Mi

Node allocatable (assumed after reserves):
  cpu=3500m, memory=7168Mi

DaemonSet/system Pod requests (assumed):
  cpu=300m, memory=768Mi

Remaining capacity for application Pods:
  cpu=3200m, memory=6400Mi
~~~

If each `shop-api` Pod requests **500m CPU and 1,024Mi memory**, ignoring Pod IP/ENI limits and extra overhead, Pods per node:

\[
\min\left(
\left\lfloor\frac{3200}{500}\right\rfloor,
\left\lfloor\frac{6400}{1024}\right\rfloor
\right)
=\min(6,6)=6\text{ Pods}.
\]

If HPA needs **18 replicas**, requests alone require **at least 3 nodes** of this size. Yet **3 nodes do not provide HA** if one node fails: budget N+1 headroom or AZ redundancy, plus DaemonSets/kubelet, system Pods, max-pods-per-node, networking, and other workloads.

### 13.1. AZ Outage Scenario

Suppose 12 Pods are split evenly across 2 AZs, 2 nodes per AZ:

- If AZ-A goes down, AZ-A's Pods must reschedule onto AZ-B.
- AZ-B needs **enough node IPs/ENIs/Pod IPs** and schedulable capacity to absorb replacement replicas.
- A pool max of 8 nodes **total** does not mean AZ-B can grow to 8 nodes if its vSwitch lacks IPs or ECS stock runs out.
- Pods bound to **zonal Cloud Disk PVCs** cannot move to another AZ even when CPU is plentiful.

If your SLO forbids degradation during an AZ loss, size surviving-AZ capacity **before the outage**, rather than waiting for the autoscaler to boot ECS instances after disaster strikes.

### 13.2. Cost and Packing Ratios

With tiny Pods, **kube-system/DaemonSet overhead** consumes a large share of very small nodes. With huge Pods, Pods-per-node drops and scale-in gets blocked because remaining nodes lack contiguous space for evicted Pods. Choose instance families using benchmarks for latency, memory, ENI limits, and networking—not just hourly vCPU price.

## 14. Scheduling Policies Directly Impact Node Autoscaling

Node autoscalers only provision capacity that the scheduler **can actually use**. Thus, `requests`, affinity, taints, zones, and volumes are integral to scaling design.

| Mechanism | Effect | Failure Mode When Misconfigured |
| --- | --- | --- |
| `nodeSelector` | Restricts Pods to nodes with matching label | No Auto pool carries that label → Pending |
| `nodeAffinity` | Targets instance/pool/zone | Overly narrow rules leave scaler with no eligible pool |
| `taints/tolerations` | Isolates GPU/critical/system pools | Pod lacks toleration; scaled nodes remain unusable |
| `topologySpreadConstraints` | Spreads Pods across nodes/AZs | Hard `DoNotSchedule` causes Pending when an AZ lacks stock |
| `podAntiAffinity` | Separates replicas | Required anti-affinity exceeds available nodes or AZs |
| PVC/CSI topology | Binds volumes to AZ/disk type | New nodes in another AZ cannot attach volume |
| Priority/Preemption | Favors critical workloads | Evicts lower-priority workloads, causing churn |
| Namespace quota | Caps namespace CPU/memory/Pods | Adding nodes never bypasses namespace quota |

### 14.1. "Oversized" Pod Case

A Pod requesting 8 vCPU / 32 GiB **cannot** schedule onto a pool of 4 vCPU / 8 GiB ECS instances, even with `maxNodes: 100`. Node autoscalers cannot merge two small nodes into one big slot. Choose a **larger instance family**, fix inflated requests, or split work into smaller Pods if supported.

### 14.2. Do Not Overuse Hard Topology Constraints

`whenUnsatisfiable: DoNotSchedule` enforces strict AZ dispersion yet leaves Pods Pending whenever one AZ cannot supply ECS instances. For strict environments, provision node pools, vSwitches, and stock checks in every AZ and test failover. In educational labs, `ScheduleAnyway` demonstrates scheduler behavior with lower deadlock risk.

## 15. Safe Scale-In: More Than Just Dropping Pods and Releasing ECS

Scale-out mainly involves provisioning latency. **Scale-in** risks dropping live requests, severing long connections, interrupting background tasks, or wiping local disk data. Safe scale-in coordinates **HPA, Kubernetes eviction, graceful app shutdown, and ACK node scaling**.

~~~mermaid
sequenceDiagram
    participant H as HPA
    participant D as Deployment
    participant S as Kubernetes Service / Ingress
    participant P as App Pod
    participant N as ACK Node Scaler
    participant E as ECS worker
    H->>D: Lower desired replicas (after stabilization)
    D->>P: Pod enters Terminating, sends SIGTERM
    P->>P: Stop new work, finish in-flight requests
    S->>S: Endpoint becomes NotReady, stops new traffic on sync
    D->>P: Force stop if termination grace expires
    N->>N: Underutilized node, simulate eviction/rescheduling
    N->>E: Cordon/Drain per ACK workflow
    N->>E: Release node if eligible
~~~

**Actual ordering is not strictly lockstep as drawn.** ACK's scaler and the Deployment controller run independently, Service endpoints update asynchronously, and apps must manage their own shutdown. `terminationGracePeriodSeconds` does not guarantee every request completes if clients, proxies, or nodes enforce shorter timeouts.

### 15.1. What Must a Server Prepare for Scale-In?

1. Expose a **readiness endpoint** that pulls the Pod out of load balancing during shutdown.
2. Handle **SIGTERM**: reject new jobs, drain in-flight requests, close connection pools, and flush logs within budget.
3. For HTTP keep-alive, WebSockets, SSE, and gRPC streams: support **reconnects and resume/idempotency**, as connections cannot stay pinned forever when nodes release.
4. Set `terminationGracePeriodSeconds` to match request durations and use `preStop` deliberately rather than adding arbitrary `sleep` blindly.
5. Never keep sessions, partial uploads, or queue state solely in RAM/`hostPath` on ephemeral nodes.
6. Track drain durations and error rates before and after scale-in events.

### 15.2. What Does PDB Protect?

A **PodDisruptionBudget (PDB)** caps how many Pods can be disrupted concurrently during **voluntary disruptions** through the Eviction API, such as compliant node drains.

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: shop-api-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: shop-api
~~~

With HPA `minReplicas: 3`, PDB `minAvailable: 2` lets voluntary maintenance disrupt Pods only as long as at least two healthy Pods remain.

**However, PDB has limits:**

- PDB **does not stop sudden Pod losses** from ECS failures, AZ outages, or OOM kills.
- PDB **does not directly throttle Deployment rolling updates** the way it throttles evictions; Deployments use `maxUnavailable`.
- PDB can **block node scale-in** if evicting a Pod would breach the budget. That may be the **intended behavior** to protect availability, not a broken autoscaler.
- Setting `minAvailable` equal to minimum replicas can block drains indefinitely; leave headroom or plan maintenance windows.

### 15.3. Caution with Local Data

ACK warns that scaled-in nodes may be released, wiping **hostPath, ephemeral filesystems, and local disks**. For an e-commerce app:

| Data Type | Where to Store | Scale-In Consideration |
| --- | --- | --- |
| Login sessions | Redis/session store or controlled stateless tokens | Independent of any single Pod |
| Orders | RDS with backups/PITR | Never store solely on local volumes |
| Uploaded images/files | OSS or NAS/PV as required | Partial uploads must support resume |
| Job/queue state | Message queue + idempotency | Interrupted workers can safely retry |
| Logs | SLS / centralized logging | Flush promptly before termination |
| Caches | Redis or rebuildable cache | Local only if loss is acceptable |

StatefulSets/PVCs may have AZ affinity and attach limits; never assume a new node in another AZ can reattach an existing volume. Design storage architecture and backups separately for critical state.

## 16. Scale-In Differences Between Cluster Autoscaler and GOATScaler

The two ACK solutions use **different parameters and annotations**. Never copy `cluster-autoscaler` annotations from a blog post and expect GOATScaler to honor them.

| Scenario | Node Auto Scaling (Cluster Autoscaler) | Node Instant Scaling (GOATScaler) |
| --- | --- | --- |
| Identify removable nodes | Evaluates request utilization and eviction/rescheduling feasibility | Evaluates thresholds, trigger delays, and eviction constraints |
| Block scale-in on a node | `cluster-autoscaler.kubernetes.io/scale-down-disabled: "true"` per docs | `goatscaler.io/scale-down-disabled: "true"` |
| Prevent Pod eviction | `cluster-autoscaler.kubernetes.io/safe-to-evict: "false"` under supported conditions | `goatscaler.io/safe-to-evict: "false"` |
| PDBs and `kube-system` | Can block scale-in | Can block scale-in |
| Newly added nodes | Protected by cooldown/scale-down-unneeded windows per config | GOATScaler docs specify protection windows for new nodes |
| Force node removal | Avoid copying tutorials without assessment | Offers taint-based force-delete, **unsuitable for normal labs** due to data loss risk |

Treat annotations as **intentional safeguards**, not something to sprinkle everywhere and block cost savings permanently. With GOATScaler, on an authorized node:

~~~bash
# READ-ONLY inspection of annotations in an authorized sandbox/admin environment.
kubectl describe node <node-name>

# GOATScaler node protection example; use only with approval:
# kubectl annotate node <node-name> goatscaler.io/scale-down-disabled=true
~~~

If unsure which scaler your cluster runs, check the **Node Scaling Plan / active add-ons in the ACK console**. Never apply bulk annotations without confirming the active add-on.

## 17. SLOs and Capacity Buffers: Scaling Only Helps If It Arrives in Time

HPA scales Pods in response to **observed metrics**, whereas users expect capacity ready the moment traffic spikes. To cut reaction lag:

- Keep **baseline Pods** and a slice of **spare node headroom** for minor bursts.
- For scheduled sales, use **scheduled pre-scaling / CronHPA or pre-expand node pools before peak** via supported mechanisms.
- Speed up **image pulls** with slim images, same-Region ACR registries, caches, and reliable egress.
- Trim Spring Boot startup latency via lean initialization, accurate readiness, and controlled DB migrations.
- Tune Pod `requests` from load tests: inflated requests cause unnecessary Pending Pods, while undersized requests cause overcommit.
- Scale ALB/Ingress, RDS, Redis, and queues alongside Pods; adding Pods alone does not safely raise DB connection capacity.

### 17.1. Baseline Sizing Example

Assumptions:

- Peak reaches **1,000 requests/second** within seconds.
- Each Pod sustains **100 requests/second** within benchmarked p95/5xx SLOs.
- Provisioning a new node plus Pod Ready takes **60–180 seconds** per internal measurements.

Keeping only 3 baseline Pods yields ~300 RPS initially; before new nodes join, the app saturates. For a scheduled flash sale, **pre-scale the baseline to at least 10 Pods** plus headroom instead of waiting on reactive HPA. Treat these figures as a thinking exercise, not universal Spring Boot or ACK benchmarks.

### 17.2. HPA Using CPU Requests Does Not Directly Reflect RPS

If an endpoint waits 300 ms on RDS while burning only 5 ms of CPU, surging concurrency spikes latency while CPU stays low. Conversely, a CPU-bound encryption job spikes CPU with modest user traffic. Match HPA metrics to the **true bottleneck** and evaluate against SLOs/error budgets.

## 18. Cloud Resource Risks When ACK Provisions Nodes

Node autoscaling is triggered by the scheduler, yet ultimately **provisions real ECS VMs**. The following cloud limits cannot be solved by tweaking HPA:

| Infrastructure Layer | When Exhausted | Prevention |
| --- | --- | --- |
| **VPC/vSwitch IPs** | New ECS/ENIs fail IP allocation | Size per AZ with headroom for rollouts and failover |
| **Terway Pod vSwitch IPs** | Node boots, yet CNI fails Pod IP assignment | Size Pod vSwitches generously; add IP pools per workflow |
| **ENIs/private IPs per ECS** | Pods lack IPs despite spare node CPU | Choose instance families/modes with adequate ENI density |
| **ECS instance stock** | ESS cannot launch the chosen instance type | Configure multiple equivalent instance types across AZs |
| **vCPU/ECS quotas** | Scale-out hits account limits | Check Quota Center and request increases ahead of peaks |
| **RAM service role** | Scaler lacks permission to launch nodes | Grant proper managed roles and audit regularly |
| **ACR/registry/NAT** | ECS joins cluster, yet Pods hit `ImagePullBackOff` | Private registry endpoints, NAT, image pull secrets |
| **CSI/ESSD AZ limits** | Stateful Pods/PVCs fail attachment | Align zone/disk topology |
| **RDS/Redis/service quotas** | Extra Pods exhaust downstream connections | Connection pooling, rate limits, circuit breakers |
| **Load balancer/Ingress** | Pods Ready, yet clients time out | Verify Service endpoints, ALB listeners/backends, and routes |

### 18.1. Per-AZ Checking Rule

Never use aggregate free VPC IPs to assume both AZs have room. If Terway's Pod vSwitch in AZ-A runs out of IPs, Pods in AZ-A fail even while AZ-B has plenty. A PVC bound to an AZ-A cloud disk cannot move arbitrarily to AZ-B just to use spare CPU.

### 18.2. Private Networks and Image Sources

Private nodes and Pods typically reach ACR, OSS, SLS, and approved APIs via private endpoints or **NAT Gateway/EIP**. With Terway, SNAT may need to cover both **node vSwitches and Pod vSwitches**; with Flannel, mainly node vSwitches depending on datapath. Whenever adding new subnets, update routes, security groups, and SNAT rules accordingly so new Pods do not lose external access.

## 19. Metrics, Logs, and Pre-Scaling Verification Commands

### 19.1. Checking the Kubernetes Resource Metrics API

~~~bash
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl top nodes
kubectl top pods -A

# When metrics are unavailable:
kubectl describe apiservice v1beta1.metrics.k8s.io
kubectl -n kube-system get pods -o wide
~~~

If the APIService shows `Available=False` or `kubectl top` errors out, inspect ACK's metrics component, certificates/connectivity/RBAC, and logs. Never tweak HPA `averageUtilization` to compensate for broken metrics.

### 19.2. Observing HPA and Scheduler

~~~bash
kubectl -n shop get hpa shop-api-hpa -w
kubectl -n shop describe hpa shop-api-hpa
kubectl -n shop get deploy shop-api
kubectl -n shop get pods -l app=shop-api -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl describe node <node-name>
kubectl get nodes -L topology.kubernetes.io/zone -o wide
~~~

Replace `<node-name>` and namespace with live values. These commands are read-only and safe for authorized observation.

### 19.3. Reading Events at the Right Layer

| Event/Condition | Initial Interpretation | Next Investigation |
| --- | --- | --- |
| HPA `AbleToScale=True`, `ScalingActive=True` | Able to adjust replicas with valid metrics | Compare current/target/desired and `behavior` |
| HPA `FailedGetResourceMetric` | Failed fetching resource metrics or missing requests | Metrics API, Pod resources, readiness |
| HPA `ScalingActive=False` | HPA cannot compute metrics or scale | `kubectl describe hpa` |
| Pod `FailedScheduling` | Scheduler cannot place Pod | `Insufficient cpu/memory`, taints/affinity/PVC |
| Pod `FailedCreatePodSandBox` | Sandbox/CNI setup failure | Terway/Flannel, Pod IPs, ENIs, node networking |
| Pod `ImagePullBackOff` | Registry/auth/egress failure | ACR credentials, NAT, image reference |
| Node provisioning failed | Scaler/ESS failed to launch node | Quotas, stock, IPs, permissions, max nodes |
| PDB eviction rejected | Drain would drop Ready Pods below budget | PDB, app replicas, scheduling headroom |

**Do not equate `Pending` with a working node autoscaler.** Only Pending Pods solvable by adding a supported pool's node trigger provisioning.

## 20. Lab A: Observing HPA Adjust Replicas

**Scope:** Approved **sandbox/staging** cluster with permission to create namespaces and Deployments and a working Resource Metrics API. This guide supplies manifests and commands only; it does not create cloud resources automatically.

### 20.1. Lab Objectives

- Deploy a simple HTTP Deployment.
- Configure `requests.cpu` and a 50% CPU HPA target.
- Apply **small, bounded** load to observe replica changes.
- Inspect `kubectl get/describe hpa` and understand non-scaling cases.

To avoid building a custom Java image, the lab uses Kubernetes' `registry.k8s.io/hpa-example` image. **If your Region cannot pull that image**, stage an approved copy in ACR/private mirror or substitute an equivalent demo app. Never disable registry controls or open public networks recklessly.

### 20.2. Lab Manifest

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ack-scale-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: php-apache
  namespace: ack-scale-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: php-apache
  template:
    metadata:
      labels:
        app: php-apache
    spec:
      containers:
        - name: php-apache
          image: registry.k8s.io/hpa-example
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: php-apache
  namespace: ack-scale-lab
spec:
  type: ClusterIP
  selector:
    app: php-apache
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: php-apache
  namespace: ack-scale-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: php-apache
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 120
~~~

These requests/limits and `scaleDown` settings are chosen **for learning**, not as ideal production defaults.

### 20.3. Deploy and Observe

~~~bash
# Assumes the learner saved the manifest above to ack-scale-lab.yaml.
kubectl apply -f ack-scale-lab.yaml

kubectl -n ack-scale-lab rollout status deployment/php-apache
kubectl -n ack-scale-lab get pods -o wide
kubectl -n ack-scale-lab get svc
kubectl -n ack-scale-lab get hpa
kubectl -n ack-scale-lab describe hpa php-apache
kubectl -n ack-scale-lab top pods
~~~

If HPA shows `TARGETS <unknown>/50%`, inspect Events, requests, and the Resource Metrics API. Do not generate load until the demo endpoint is Ready.

### 20.4. Generate Bounded Load

Once confirmed in the sandbox, run **a single Pod** sending light traffic, stopping automatically after at most **600 requests**:

~~~bash
# Use ONLY in an approved ACK lab; never run against public/prod endpoints.
kubectl -n ack-scale-lab run load-generator \
  --image=busybox:1.36 --restart=Never --rm -it -- \
  /bin/sh -c 'i=0; while [ "$i" -lt 600 ]; do wget -q -O- http://php-apache/ > /dev/null; i=$((i+1)); sleep 0.2; done'
~~~

This command sends at most ~**5 requests/second** for roughly **2 minutes** plus request latency—it is not a performance benchmark tool. HPA **might not scale** if CPU stays below target; that is not an error. You may tune parameters **within the approved sandbox** to study behavior, but keep time/rate bounds and stay within budget.

Watch from another terminal:

~~~bash
kubectl -n ack-scale-lab get hpa php-apache -w
kubectl -n ack-scale-lab get pods -o wide
kubectl -n ack-scale-lab describe hpa php-apache
~~~

**Verification expectation:** If CPU rises past target, HPA adjusts replicas between 2 and 6; after load stops, it waits out the stabilization window before scaling in. If light load triggers no change, document environmental conditions and observed metrics—**never falsely report that scaling occurred**.

### 20.5. Clean Up the Lab

~~~bash
# Delete ONLY the lab namespace you created after verifying no shared workloads exist.
kubectl delete namespace ack-scale-lab
~~~

Verify demo Deployments/Pods are gone, node pools return to expected counts after delay, and no stray billed resources remain.

## 21. Lab B: When HPA Adds Pods and ACK Must Provision Worker Nodes

**Goal:** Understand the scheduler/node-scaling boundary without using runaway CPU load to force new nodes. Requires an **Auto node pool** configured in ACK with an approved budget. Never run in production.

### 21.1. Prepare the Node Pool

1. Enable a node scaling solution from the ACK console (`cluster-autoscaler` or GOATScaler).
2. Create node pool `web-elastic-lab` with **min=1, max=3** for a small sandbox (illustrative example, subject to capacity/quotas).
3. Select pay-as-you-go ECS, two vSwitches/AZs if supported, with enough node IPs, Pod IPs, and quotas.
4. Pick an instance type whose **allocatable** fits at least one demo Pod after overhead.
5. Inspect node scaling logs and verify ESS permissions before testing.

### 21.2. A Capacity-Probing Workload

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: capacity-probe
  namespace: ack-scale-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: capacity-probe
  template:
    metadata:
      labels:
        app: capacity-probe
    spec:
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          resources:
            requests:
              cpu: 500m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

In a small sandbox pool, increase replicas **in bounded steps**, e.g., to 4 and then 8. **Do not** attach an HPA to `capacity-probe` so manual scaling does not race with HPA.

~~~bash
kubectl apply -f capacity-probe.yaml
kubectl -n ack-scale-lab get pods -l app=capacity-probe -o wide

# Only after confirming budget, max nodes, permissions, and recovery ability:
kubectl -n ack-scale-lab scale deployment/capacity-probe --replicas=8

kubectl -n ack-scale-lab get pods -l app=capacity-probe -o wide
kubectl -n ack-scale-lab get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

**8 replicas are not guaranteed to trigger node scale-out**: if the cluster already has free room, all 8 may run immediately. If Pods go Pending due to insufficient node request capacity, inspect ACK scaling activity to see if the scaler matched an eligible pool. If Pending stems from image pull, PVC, quota, or an oversized Pod, the autoscaler will not add nodes.

### 21.3. Observing Scale-In After the Lab

Scale `capacity-probe` back down to 2 and watch whether the node autoscaler identifies idle nodes and drains them:

~~~bash
kubectl -n ack-scale-lab scale deployment/capacity-probe --replicas=2
kubectl -n ack-scale-lab get pods -l app=capacity-probe -o wide
kubectl get nodes -o wide
~~~

Nodes **do not vanish immediately** due to scale-in delays, PDBs, system Pods, local storage, `minNodes`, or GOATScaler protections. Never disable safety mechanisms just to force a demo script to finish faster.

### 21.4. Clean Up the Environment

Delete the demo Deployment and verify node pool counts, min/max settings, logs, and billing. Only delete the namespace shared with Lab A after confirming **no other user's workloads remain**:

~~~bash
kubectl -n ack-scale-lab delete deployment capacity-probe
kubectl -n ack-scale-lab get all
~~~

## 22. End-to-End HPA and Node Scaling Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| H01 | CPU HPA with valid requests and metrics | HPA shows valid current/target values |
| H02 | Sustained CPU spike | Replicas increase without exceeding `maxReplicas` |
| H03 | CPU drops | Replicas shrink per stabilization/rate policies, never below `minReplicas` |
| H04 | Missing CPU requests | HPA fails utilization math; manifest must be fixed |
| H05 | Metrics API outage | HPA reports `unknown`/failed metric; alerts fire and fallback capacity holds |
| H06 | Two HPAs on one target | Misconfiguration flagged; retain only one HPA |
| H07 | HPA adds Pods while nodes have room | Pods scheduled; **no** extra ECS launched |
| N01 | HPA adds Pods and nodes lack allocatable | Pods Pending/Unschedulable; node scaler evaluates Auto pool |
| N02 | Auto pool has headroom, IPs, stock | New node joins; Pods become Running/Ready |
| N03 | Pool hits `maxNodes` | Cannot scale past max; capacity exhaustion alert fires |
| N04 | Single Pod request exceeds pool node size | No futile multi-node scaling for an unplaceable Pod |
| N05 | PVC bound to incompatible AZ | Pending with no eligible node; fix topology |
| N06 | One AZ exhausts Terway Pod vSwitch IPs | CNI IP allocation fails; per-AZ IP alert fires |
| N07 | RAM role / scaler component failure | Node provisioning fails with logged errors/alerts |
| D01 | Load falls, replicas drop | Workloads consolidate and node scale-in is evaluated |
| D02 | PDB blocks further eviction | Node scale-in deferred; SLO stays protected |
| D03 | Node scaled in with local `hostPath` Pod | Verify data is disposable or externalized |
| D04 | Rollout runs during autoscaling | New Pods Ready before old Pods removed; SLO maintained |
| C01 | HPA overloads backend RDS | DB saturation detected rather than blindly adding Pods |
| C02 | Peak window ends | Capacity/cost returns to baseline per policy with no orphan ECS |

**Acceptance criteria:** Reports must capture **timestamps, current/desired replicas, Pending reasons, nodes per pool/AZ, Pod health, latency/error rates, and ESS/GOATScaler activity**—not merely a screenshot of `kubectl get hpa`.

## 23. Runbook: When HPA or the Node Pool "Refuses to Scale"

### 23.1. HPA Does Not Increase Replicas

1. Run `kubectl get hpa` and `kubectl describe hpa`; check if `TARGETS` is numeric or `unknown`.
2. Verify `scaleTargetRef` points to the right Deployment/namespace with no duplicate HPA.
3. Check metrics-server/adapter, Resource Metrics API, Prometheus mappings, and RBAC.
4. Confirm **CPU/memory requests** are set on all containers used in the metric; avoid zero/missing requests.
5. Compare current vs. target, **tolerance**, min/max bounds, and rate/stabilization windows.
6. Check for unready Pods or missing samples; HPA acts conservatively to avoid false scaling.
7. Measure real CPU/RPS/latency. If CPU is low while DB is bottlenecked, change the metric or fix downstream instead of lowering CPU targets endlessly.

### 23.2. HPA Scaled Replicas, Yet Pods Are Pending

1. Run `kubectl describe pod` to read exact `FailedScheduling`, `Insufficient cpu/memory`, affinity/taints/PVC messages.
2. Check node `Allocatable` and `Allocated resources` in `kubectl describe node`.
3. Compare Pod requests against the smallest and largest instance types allowed in Auto node pools.
4. Confirm the pool uses **Scaling Mode Auto** and cluster-level node scaling is enabled.
5. Check pool min/max, vSwitches/AZs, RAM roles, ECS quotas/stock, IPs/ENIs, and scaling activities.
6. For GOATScaler, inspect `ProvisionNode`/`ProvisionNodeFailed` events and add-on logs; for Cluster Autoscaler, check its logs.
7. If nodes exist yet Pods stay unready, check `ImagePullBackOff`, CNI, and startup/readiness—it is **no longer a missing-node issue**.

### 23.3. Nodes Do Not Scale In After Load Drops

1. Verify HPA actually lowered replicas; check if `minReplicas`, memory metrics, or scale-down stabilization keep Pods high.
2. Check node pool `minNodes`, scale-in thresholds/delays, and empty-node-only policies.
3. Check PDBs, `kube-system` Pods, DaemonSets, local storage, `safe-to-evict`, and node-protection annotations.
4. Check `nodeAffinity`, zone-bound PVCs, and whether **all remaining Pods fit** onto fewer nodes.
5. Verify whether the pool uses **subscription ECS** or billing modes that do not release nodes as expected.
6. Never force-delete nodes without a draining/backup plan; place data integrity and SLOs **ahead** of cost savings.

## 24. Observability, Alerting, and Efficiency Limits

An autoscaling operations dashboard should span **four layers**:

| Layer | Metrics/Signals | When to Alert |
| --- | --- | --- |
| **User/SLO** | RPS, p95/p99 latency, HTTP 5xx, success rate | SLO breached even if CPU looks normal |
| **Application/HPA** | HPA desired/current, CPU utilization vs. target, `ScalingActive`, restarts/OOM, Ready Pods | Prolonged `unknown`, `desired=max`, Pod failures |
| **Scheduler/Node** | Pending/Unschedulable Pods, node allocatable, resource requests, per-AZ capacity, PDB blocks | Prolonged Pending or scaler not adding nodes |
| **Cloud/ESS** | Node pool current/min/max, failed scaling activities, ECS quota/stock, ENI/Pod IPs, NAT/EIP | Failed scale-out, low IP headroom, abnormal cost spikes |

On ACK, combine **CloudMonitor**, **Managed Service for Prometheus**, **SLS/Log Center**, Kubernetes events, and **ActionTrail** for config changes. During investigations, record `clusterId`, namespace, workload, `nodePoolId`, AZ, UTC timestamp, and request correlation IDs to link app metrics with infrastructure events.

### 24.1. Recommended Alerts

- HPA `desiredReplicas` hits `maxReplicas` while p95/5xx still breach SLO.
- HPA metrics stay `unknown` or `ScalingActive=False`.
- Pods remain Pending/Unschedulable past threshold.
- Node auto scaling provisioning fails due to stock/quota/IPs or IAM roles.
- VPC node vSwitch or Terway Pod vSwitch free IPs drop below peak headroom.
- Node pool repeatedly hits `maxNodes`.
- `OOMKilled`, `CrashLoopBackOff`, `ImagePullBackOff`, or readiness failures spike during scaling events.
- ECS, NAT, ALB, and log spend exceeds budget or fails to drop post-peak.

### 24.2. Metrics Never to Optimize in Isolation

Never optimize solely for "average CPU near 100%"—you eliminate spike buffer. Never optimize solely for "minimum node count"—one overloaded node breaks service reliability. Never optimize solely for "fastest HPA scale-up" if image pulls and backend DB saturation prevent Pods from becoming Ready.

Measure **latency, error rate, time-to-ready, time-to-scale-out, and cost-per-request** together.

## 25. Cost: Fewer Pods from HPA Does Not Automatically Shrink the Bill

Suppose a cluster runs 10 ECS workers in a fixed pool. HPA scales down from 40 to 12 Pods; if the node pool is **Manual** or the scaler cannot drain/remove nodes, **all 10 ECS instances remain billed**. HPA frees allocatable CPU/RAM, yet compute spend drops only when surplus ECS instances are actually released per policy.

Simplified cost model:

~~~text
Monthly total ≈
    Σ(ECS node instance-hours × price)
  + ECS disks / snapshots
  + ACK cluster management fee (if applicable to edition)
  + ALB / NLB / CLB + EIP / Internet traffic
  + NAT Gateway / bandwidth / cross-zone transfer
  + RDS / Redis / OSS / ACR
  + CloudMonitor / Managed Service for Prometheus / SLS logs
  + operational overhead
~~~

| Decision | Benefit | What to Monitor |
| --- | --- | --- |
| Appropriate HPA min | Cuts Pods during low load | Never drop below HA baseline |
| Auto node pools | Releases idle ECS instances | PDBs, scale-in delays, billing/local disk data |
| Multiple ECS instance types/AZs | Lowers out-of-stock risk | Stability, capacity, and real pricing |
| Slim images, fast startup | Cuts scale-out lag | App readiness, image/version testing |
| Scheduled pre-scaling | Absorbs predictable spikes | Extra billed idle window |
| Spot ECS for interruption-tolerant work | Potential cost savings | Reclamations; maintain fallback capacity |
| Externalize sessions/storage | Safe scale-in | RDS/Redis/OSS also incur costs |
| Tune log retention | Lowers SLS bill | Preserve audit/traceability requirements |

**No single min/max setup fits every workload.** Choose according to SLOs, expected peaks, failover needs, regional pricing, and product billing rules. Node instant scaling can reduce fragmentation, yet it remains subject to ECS stock and quotas.

## 26. Case Study: Spring Boot Flash Sale on ACK

**Assumed scenario:** A Vietnamese storefront normally serves 200 RPS and runs a two-hour flash sale at 1,200 RPS. `shop-api` is a Java/Spring Boot Deployment behind ALB Ingress, with RDS for orders, Redis for sessions/cache, OSS for images, and ACR for container images. Workload assumptions:

- One Pod steadily serves **120 RPS** within p95 per assumed load tests.
- One Pod requests **500m CPU and 1 GiB memory**.
- New Pod time-to-Ready once scheduled is **25 seconds** (assumed).
- Each 4 vCPU / 8 GiB node holds **6 Pod slots** after system reserves as in Section 13.
- The cluster spans **2 AZs** and must survive a single node loss.

### 26.1. Calculating Pods

\[
\text{Pods at peak} \approx
\left\lceil \frac{1200}{120}\right\rceil
=10\text{ Pods}.
\]

Add a **30%** margin for variance and deployments:

\[
N_{\text{planned}}=\lceil10\times1.30\rceil=13\text{ Pods}.
\]

Setting `HPA minReplicas=3, maxReplicas=15` is a reasonable starting test configuration, yet it **will not survive** an instant jump from 3 to 13 before new Pods become Ready. Ahead of the flash sale, pre-scale the baseline to **13 Pods** on schedule, then return control to normal HPA afterward.

### 26.2. Calculating Nodes

At **6 Pods/node** (assumed):

\[
\text{Nodes required for 13 Pods} =
\left\lceil \frac{13}{6} \right\rceil = 3\text{ nodes}.
\]

Three nodes cover **resource requests**, yet may lack **HA/AZ failover** headroom. If one node dies, two remaining nodes offer only 12 slots (< 13). Maintain **N+1 capacity** or accept node-boot delay; one design keeps **4 nodes at peak** spread across AZs. Surviving a full AZ failure requires sizing surviving-AZ nodes separately.

### 26.3. Recommended Configuration to Test

1. General pay-as-you-go node pool `min=2`, `max=8`, across two AZs with adequate IPs/ENIs and multiple equivalent ECS types.
2. CPU HPA `target=60%`, `min=3`, `max=15`, scale-down stabilization 300s; switch to RPS metrics if benchmarks show CPU misses bottlenecks.
3. `readiness`, `startupProbe`, graceful `SIGTERM`, PDB `minAvailable=2`, and two-AZ topology spread.
4. Keep Redis/RDS/OSS external; cap RDS connection pools so Pod scale-out does not overload the DB.
5. Before the flash sale: pre-warm capacity, inspect ACK scaling activities and Pending Pods rather than waiting for minute-one scale-out.
6. After the sale: disable pre-scale overrides, let HPA scale in Pods, monitor node drain/scale-in, and verify billing.
7. Logs and metrics: HPA/Pods/node pools, ALB 5xx, p95, queue lag, RDS saturation, and SLS.

### 26.4. Failure Modes for This Model

| Scenario | Consequence | Mitigation |
| --- | --- | --- |
| Node pool hits `maxNodes` | 13 Pods may go Pending if slots run out | Verify math and raise max ahead of peak |
| One Terway Pod vSwitch runs out of IPs | Pods get no IP despite free CPU | Expand Pod IP pools per AZ; monitor IP headroom |
| CPU `requests` set too high | Scheduler thinks capacity is full | Benchmark/right-size and validate rollouts |
| RDS `max_connections` exceeded | More Pods accelerate failures | Bound pools, watch RDS metrics, add backpressure |
| Memory-only HPA on JVM | Keeps excess Pods post-peak | Use CPU/RPS + resource right-sizing |
| Overly strict PDB | Blocks node scale-in | Align PDB with replica count; never force-delete |
| HPA running alongside GitOps overriding replicas | Oscillates even under flat traffic | Establish clear `scale` ownership |
| One AZ fails while surviving AZ lacks IPs | Fails to recover within SLO | Pre-reserve AZ headroom and run failover drills |

**Passing outcome:** Under controlled testing, p95 latency and success rates stay within SLO, Pods reach Ready cleanly, node pools stay within quotas, replicas scale back down smoothly after peak, and zero data is lost on node release.

## 27. Common Mistakes

| Mistake | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| "High ECS CPU means ACK will definitely add nodes." | Node scaling watches Unschedulable Pods | HPA creates Pod demand; node scaler adds capacity when needed |
| "Enabling HPA automatically creates ECS." | HPA only edits replica counts | Enable and configure Auto node pools / ACK node scaling |
| "Enabling node scaling gives the app more replicas." | New nodes only provide scheduling space | Configure HPA or manual replica targets |
| Omitting CPU requests | HPA cannot compute CPU utilization | Declare realistic requests on every container |
| Using CPU limits as HPA's denominator | HPA uses CPU requests | Read and size against requests |
| Two controllers targeting one HPA workload | Race over `spec.replicas` | Single HPA per target and clean GitOps ownership |
| `minReplicas: 1` for HA APIs | Single Pod is a SPOF | Size baseline to SLO/AZ/PDB needs |
| Memory-only HPA for cache-heavy JVMs | Memory rarely drops after traffic fades | Measure CPU/RPS/concurrency signals |
| Treating every Pending Pod as missing nodes | Could be PVC/taints/quota/image/secret | Inspect Events and scheduler messages |
| Setting node pool min/max equal to HPA replicas | Pod-to-node packing is not 1:1 | Compute from allocatable/requests/overhead/ENIs |
| High `maxNodes` with tiny Pod vSwitch | Pods run out of IPs | Audit IPs/ENIs per AZ |
| Running `cluster-autoscaler` and GOATScaler together | Unsupported on ACK | Choose one Node Scaling Plan |
| Scaling in by deleting ECS manually | Risks losing data/logs/Pods | Use ACK node pools + drains/PDBs |
| Expecting PDB to survive AZ outages | PDB does not block involuntary disruptions | Use multi-AZ HA, replicas, and capacity |
| Storing sessions in `hostPath` | Scale-in node release wipes data | Use Redis/OSS/RDS or proper stateful design |
| Assuming fewer Pods automatically lowers ECS bill | Nodes stay billed if pool is Manual or drain blocks | Watch scaling activities, node count, and billing |
| Huge container images with instant scale targets | Slow pulls and boots delay Ready | Use ACR, slim images, and capacity buffers |
| Running unbounded load tests in production | Causes outages and surprise bills | Use rate-limited labs and budgets |

## 28. Self-Check Questions

**1. How do HPA and ACK node auto scaling differ?** HPA scales workload replicas from metrics; ACK node scalers add/remove ECS worker nodes based on scheduling demand and scale-in rules.

**2. When HPA asks for 10 Pods and existing nodes have room, must ACK create a node?** No; the scheduler places new Pods on existing nodes.

**3. Is a 60% CPU HPA target calculated against CPU request or CPU limit?** Against CPU **request**, not limit.

**4. Why might `kubectl get hpa` show `unknown`?** Possible metrics-server/API failure, missing requests, or missing Pod metrics; check HPA Conditions/Events.

**5. Why can Pods go Pending after HPA scales up?** Nodes lack allocatable capacity, or affinity/taints/PVC/IP/quota/stock rules block scheduling.

**6. When HPA scales Pods down, does the node pool shrink immediately?** No. Scale-in obeys stabilization delays, `minNodes`, PDBs, scheduling constraints, and drain checks.

**7. Can Cluster Autoscaler and GOATScaler run simultaneously?** No; per ACK docs, only one node scaling component can be active per cluster.

**8. Does a PDB protect against sudden AZ loss?** No; PDB primarily governs voluntary disruptions/evictions.

**9. Should you bump `maxReplicas` to 100 to fix an RDS bottleneck?** No; adding Pods can worsen DB connection saturation.

**10. Why calculate from Node allocatable instead of raw 4 vCPU / 8 GiB?** The OS, kubelet, networking, and system Pods reserve a portion of raw capacity.

**11. Does adding a new ECS worker automatically increase Pod replicas?** No. Workload controllers/HPA manage replica counts.

**12. Does CPU-based HPA scale to 0 on zero traffic?** Not in basic HPA configurations; use dedicated event-driven/scale-to-zero tools if needed.

**13. Why can't an 8-vCPU Pod run across two 4-vCPU nodes?** The scheduler places **one Pod onto one node**; resources cannot be pooled across nodes for a single Pod.

**14. What happens to `hostPath` files when a node is released?** Local data can be lost; externalize or back up data per policy.

**15. When should you pre-scale instead of relying purely on HPA?** When traffic spikes follow known schedules and Pod/node provisioning takes longer than SLOs allow.

## 29. Official Documentation References

Verify features against your **ACK edition, Kubernetes version, node pool mode, Region**, and update date. Never assume a sample scale-out time, instance cap, or price applies identically to every cluster:

1. [Alibaba Cloud ACK – Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) – distinguishes workload scaling and compute scaling, HPA, CronHPA, and node scaling.
2. [Alibaba Cloud ACK – Using Horizontal Pod Autoscaling (HPA)](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/horizontal-pod-autoscaling) – requests, min/max replicas, CPU/memory, and console.
3. [Alibaba Cloud ACK – Node scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/overview-of-node-scaling/) – unschedulable Pods, node auto scaling, GOATScaler, selection criteria.
4. [Alibaba Cloud ACK – Enable node autoscaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-of-nodes) – configuring Cluster Autoscaler, Auto pools, service roles.
5. [Alibaba Cloud ACK – Enable node instant scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-node-instant-scaling) – GOATScaler, Node Scaling Plan, scale-in settings, and events.
6. [Alibaba Cloud ACK – Node auto scaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-auto-scaling) – scheduling constraints, routes/instances, scale-in, Pod requests, and PDBs.
7. [Alibaba Cloud ACK – Node instant scaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-instant-scaling) – GOATScaler limits, annotations, and blocked scale-in.
8. [Alibaba Cloud ACK – Create and manage node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool) – Auto/Manual Scaling Mode, min/max nodes, vSwitches, config rollouts.
9. [Alibaba Cloud ACK – Manually scale node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool) – Expected Nodes and ECS/disk effects on scale-in.
10. [Alibaba Cloud ACK – Workload auto scaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-workload-auto-scaling) – HPA `unknown` errors and scaling behavior.
11. [Alibaba Cloud ACK – HPA using GPU metrics](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-auto-scaling-based-on-gpu-metrics-1) – Prometheus Adapter, Custom Metrics API, and GPUs.
12. [Kubernetes – Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) – algorithm, CPU requests, tolerance, multiple metrics, `behavior`/stabilization.
13. [Kubernetes – Horizontal Pod Autoscaling walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) – `hpa-example` and inspection commands.
14. [Kubernetes – Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) – PDBs, eviction, voluntary/involuntary disruptions.
15. [Kubernetes – Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) – requests, limits, capacity/allocatable, OOM/throttling.
16. [Kubernetes – Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) – node selectors, node affinity, anti-affinity, topology.

**Summary:** A safe ACK scaling strategy relies on **two coordinated control loops**: HPA selects the **Pod** count needed for traffic, while ACK node scaling supplies **ECS worker node** capacity so the scheduler can place those Pods. Real-world effectiveness depends on **accurate metrics, calibrated resource requests, Auto node pools with enough min/max and ECS stock, per-AZ VPC/ENI/Pod IPs, readiness, PDB/drains, downstream data capacity, SLO monitoring, and cost controls**. Never declare "autoscaling works" solely from an increased replica count; verify Pods become Ready, users are served cleanly, and the cluster shrinks safely once load subsides.
