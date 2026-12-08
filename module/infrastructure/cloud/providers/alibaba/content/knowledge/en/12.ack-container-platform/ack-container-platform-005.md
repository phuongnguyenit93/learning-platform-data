# Node Pools, Instance Types, and Node Distribution Across Availability Zones

## 1. Problem Statement and Learning Objectives

A containerized Spring Boot application may run fine on a single ECS instance, but as traffic grows, a single node becomes a single point of failure for every Pod. If Kubernetes is deployed with all worker nodes sitting in the same **Availability Zone (AZ)**, a failure of that zone can still bring down the service—even when the Deployment declares three or ten replicas.

Alibaba Cloud's **Container Service for Kubernetes (ACK)** organizes worker nodes into **node pools** to configure and govern them as groups: choosing ECS types, billing methods, OS images, vSwitches/AZs, labels, taints, autoscaling capabilities, and operational procedures. Node pool choices directly affect **Pod scheduling, CPU/RAM capacity, IP addresses, performance, cost, and fault tolerance**.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners practice building applications on Alibaba Cloud—from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and events—with a focus on security, scalability, monitoring, and cost control. This lesson in the **ACK Container Platform** chapter focuses on **node pools, instance types, and node distribution across availability zones**, covering the design, governance, and verification of ACK's worker compute layer.

After this lesson, learners can:

- Distinguish **ACK managed control plane**, **ECS worker nodes**, **node pools**, Pods, Deployments, and vSwitches/AZs.
- Design node pools by workload type, **ECS instance family**, CPU architecture, GPU, storage, and networking needs.
- Choose single vs. multiple node pools, **multi-instance-type** configurations, node labels/taints, and autoscaling mechanisms.
- Distinguish **node distribution across AZs** from **Pod distribution across AZs** using `topologySpreadConstraints` and anti-affinity.
- Plan node/pod capacity based on **requests, allocatable, DaemonSet overhead, max Pods, ENIs/IPs**, and quotas.
- Test scale-out, AZ failure simulation, drain/upgrade, observability, and cost optimization.

> **Scope:** Examples use ACK managed clusters running ECS workers. Depending on ACK type (managed, dedicated, Auto Mode, Edge), region, Kubernetes version, and add-ons, option names and governance mechanisms may differ. Check documentation for the **exact cluster type** before production; illustrative resources do not represent live environments.

## 2. Architecture: Control Plane, Worker Nodes, and Node Pools

In Kubernetes, the **control plane** accepts desired state, schedules, and orchestrates the cluster, while **worker nodes** provide CPU, RAM, network, and runtime to run Pods. In an ACK managed cluster, Alibaba Cloud manages the control plane as a service; the customer remains responsible for designing the worker layer, application configuration, access permissions, data, and workload availability.

```mermaid
flowchart TB
    USER["GitOps / kubectl / CI-CD"]
    CONTROL["ACK managed control plane<br/>API Server, scheduler, controllers"]
    subgraph VPC["VPC in a region"]
      subgraph ZA["Availability Zone A"]
        AS["vSwitch A"]
        A1["ECS worker A1"]
        A2["ECS worker A2"]
      end
      subgraph ZB["Availability Zone B"]
        BS["vSwitch B"]
        B1["ECS worker B1"]
      end
      subgraph ZC["Availability Zone C"]
        CS["vSwitch C"]
        C1["ECS worker C1"]
      end
    end
    POOL["Node pool: config & scaling policy"]
    PODS["Workload Pods: order-api"]
    USER --> CONTROL
    CONTROL --> POOL
    POOL --> A1
    POOL --> A2
    POOL --> B1
    POOL --> C1
    AS --> A1
    AS --> A2
    BS --> B1
    CS --> C1
    CONTROL -. "Scheduling" .-> PODS
    PODS -. "Run on eligible nodes" .-> A1
    PODS -.-> B1
    PODS -.-> C1
```

### 2.1. Concepts That Cannot Substitute for One Another

| Concept | What is it? | What does it decide? |
|---|---|---|
| **ACK cluster** | Management boundary for Kubernetes and related infra | API server, network plugin, K8s version, cluster policies |
| **Node pool** | Group of nodes sharing a management config / creation template | Instance types, vSwitches, image, billing, scaling, labels, taints |
| **ECS worker node** | Actual virtual machine registered with Kubernetes | `Allocatable` resources available to run Pods |
| **Availability Zone** | Independent infrastructure domain within a region | Logical physical location and zone-level fault isolation |
| **vSwitch** | VPC subnet bound to **one AZ** | ECS/ENI IPs and node placement zone |
| **Pod** | Execution unit running one or more containers | Consumes requests/limits and network/storage resources |
| **Deployment/StatefulSet** | Controller maintaining desired Pod count/identity | Replicas, updates, application self-healing |
| **Service/Ingress/ALB** | How services are discovered or receive traffic | Routing to Ready Pods |

**A node pool is not a Deployment**, and multiple nodes do not equal multiple replicas. A Deployment with three replicas can have all three Pods placed on a single node by the scheduler if no topology constraints or other conditions exist. And three worker nodes across three AZs still fail to deliver HA if all business Pods are pinned to zone A.

### 2.2. A Node Pool Is a Template for New Nodes

Per ACK documentation, a node pool stores settings such as instance family/type, billing, zones via vSwitches, OS image, labels, taints, disks, networking, and scaling policies. When adding nodes, ACK provisions ECS instances from the template and joins them to the cluster. **Editing a node pool primarily affects subsequently created nodes**, rather than automatically mutating all running ECS instances. Some features allow syncing tags/labels/taints to existing nodes; changing ECS types or OS/disks generally requires a dedicated node replacement or upgrade strategy.

This matters during migrations: changing a node pool's CPU architecture from old to new **does not automatically move Pods or convert the architecture of existing machines**.

## 3. Node Pool Management Modes and When to Use Them

ACK supports node pool management based on features and cluster types; do not conflate all mode names.

| Option | Key point | When to choose | What to verify |
|---|---|---|---|
| **Standard node pool** | Ops team actively configures/adjusts nodes | Have custom ECS management workflows | Schedule updates, repairs, capacity yourself |
| **Managed node pool** | ACK assists automated O&M tasks like upgrades/repairs per options | Want to reduce node maintenance effort | Maintenance windows, disruption, permissions, compatibility |
| **Auto Mode / intelligent-managed node pool** | Higher automation of instance selection, O&M, and elasticity | Workloads fit the service's management model | OS limits, billing, images, networking, supported features |
| **Dedicated GPU/Spot/system pools** | Isolate resources by role | Batch, ML, high-cost workloads, or system add-ons | Taints/tolerations, CPU/GPU separation, spot eviction |

**Auto scaling** and **managed node pool** are **two separate dimensions**: a pool can have automated node O&M without scaling to Pod demand; conversely, an autoscaling pool requires setting min/max bounds, choosing ECS types/AZs, and accepting scale-in impact.

In an **ACK Auto Mode cluster**, the system may provide a **system node pool** dedicated to cluster components, using labels/taints to isolate them from business workloads. Do not blindly assume Auto Mode's system pool names, default taints, or access rules apply to every standard ACK managed cluster; inspect the actual cluster type.

## 4. Choosing ECS Instance Types by Workload

Worker selection is not based on `vCPU` alone. Check memory ratio, CPU architecture, performance baseline, ENI/private IP quotas, storage IOPS, disks, network bandwidth, GPU, and AZ availability.

| Workload group | Characteristics | ECS families to evaluate | Checkpoints |
|---|---|---|---|
| Mixed Spring Boot REST/API | Balanced CPU + RAM | General-purpose family (e.g., region-supported `g` series) | JVM heap, CPU requests, GC, network |
| Event processing, compiling, or encoding | High CPU, high parallelism | Compute-optimized (e.g., `c` series) | vCPU, sustained CPU, CPU architecture |
| In-memory cache, search index | High RAM per vCPU | Memory-optimized (e.g., `r` series) | Memory allocatable, OOM, eviction |
| AI inference/training | GPU/VRAM/compatible CUDA driver | Dedicated GPU instance families | GPU device plugin, images, quotas, GPU taints |
| Heavy I/O logs/scratch | Storage bandwidth/IOPS or local disk | I/O-optimized or local-storage families | Disk lifecycle, data loss on release |
| Time-insensitive batch | Retryable/interruptible | Spot/preemptible compute node pool | Checkpoints, eviction, on-demand fallback |
| Multi-architecture | ARM/AMD64 workloads | Separate pools by `kubernetes.io/arch` | Multi-arch images, native libs, toolchains |

**Do not mix GPU and non-GPU instance types in the same pool** when provisioning nodes for GPU workloads; ACK documentation recommends separating them because the scheduler and autoscaler can miscalculate resources/costs and GPU quotas. Separating pools by architecture or workload also prevents `exec format error` image issues and simplifies driver dependencies.

### 4.1. Single Instance Type or Multiple Choices?

- **Fixed single instance type:** predictable CPU/RAM sizing and tuning, yet scale-out can fail if that type goes out of stock in a zone.
- **Multiple equivalent instance types:** improves provisioning success when one type/zone lacks stock; size and compute resource requests against the weakest type in the list.
- **Instance attribute-based selection** (vCPU count, RAM, family...): where supported, ACK picks types matching criteria; 2026 docs note some modes roll out in phases, requiring account/ticket verification.

A pool can combine multiple ECS types **of the same compatible OS architecture**. Do not mix a 2 vCPU/4 GiB ECS and a 16 vCPU/64 GiB ECS in one list assuming every node fits a 12 GiB Pod. A large Pod will only schedule onto the larger type, forcing the autoscaler to pick accurately or leaving Pods Pending.

### 4.2. OS, Disk, and Image Decisions

- Verify ACK-supported images: Alibaba Cloud Linux, ContainerOS, or compatible distros per cluster type.
- Nodes need a system disk for OS/container runtime and optionally a data disk for image layers, logs, and kubelet temporary data.
- Docker/containerd image caches, `emptyDir`, logs, and layers consume **ephemeral storage**; an ECS with ample CPU/RAM can still hit **DiskPressure** if the disk fills up.
- Never store durable business data solely on `hostPath` or node-local disks if workloads face scale-in/upgrades. Use PVC/EBS CSI, NAS, OSS, or managed databases.
- Mismatched CPU architectures or missing GPU drivers are frequent causes of node join or Pod startup failures.

## 5. Sizing Nodes: Look at `Allocatable`, Not Just Nominal vCPU/RAM

An ECS worker runs kubelet, network agents, container runtime, system daemons, and DaemonSets (monitoring/security/CNI). Therefore, **Kubernetes node Allocatable** is always less than nominal vCPU/RAM.

```text
Capacity:       physical/virtual resources advertised by ECS
Reserved:       portion reserved for OS + kubelet + system agents
Allocatable:    portion Kubernetes can consider for Pods
Requests:       CPU/RAM used by scheduler to place Pods
Actual usage:   real runtime consumption per metrics

Preliminary Pod scheduling condition:
  sum(pod resource requests)
  <= node allocatable - requests of already scheduled Pods
```

In practice, you must also factor in `maxPods`, nodeSelector/affinity/taints, host ports, volumes, topology, available Pod IPs, and quotas. **CPU/Memory limits are not what the scheduler uses to guarantee initial room**; scheduling relies primarily on **requests**, while limits cap runtime consumption.

### 5.1. Capacity Planning Example for order-api

Hypothetical **non-real ECS specs**:

```text
One worker:
  Capacity:      4 vCPU, 16 GiB RAM
  Allocatable:   3.6 vCPU, 14 GiB RAM
  DaemonSets:    0.3 vCPU request, 1 GiB RAM request

Remaining resources for business Pods:
  CPU:           3.3 vCPU
  Memory:       13 GiB

Each Spring Boot Pod:
  request.cpu:   500m
  request.mem:   1 GiB

CPU ceiling: floor(3,300m / 500m) = 6 Pods
RAM ceiling: floor(13 / 1)        = 13 Pods

Max placeable along these two dimensions ≈ 6 Pods/node,
BEFORE considering IPs, maxPods, storage, and AZ distribution.
```

With 12 replicas, simple CPU division requires at least 2 nodes, but **that is not an HA design**: if one node fails, remaining nodes need headroom to absorb rescheduled Pods. Keep **headroom**, multiple nodes/AZs, and failover tests rather than setting tiny `requests` to pack everything onto one machine.

### 5.2. Sizing Java Containers Properly

- Sum **JVM heap + metaspace + direct memory + thread stacks + agents** when setting memory requests/limits; do not size from `-Xmx` alone.
- Too-low CPU requests can cause latency/GC starvation under load; overly tight CPU limits can trigger throttling.
- Configure readiness/liveness/startup probes for warm-up time; slow-starting Java apps enter restart loops if probes are too aggressive.
- HPA CPU utilization calculates against **requests**, so missing requests or missing metrics can prevent policies from working as expected.
- Maintain headroom for rolling upgrades, node drains, node repairs, and AZ outages proportional to service criticality.

## 6. Designing VPC and vSwitches by AZ

A **vSwitch belongs to a single AZ**. An ACK node pool selects one or more existing vSwitches in the cluster VPC; newly created ECS instances land in the AZ matching the vSwitch chosen by the scaling policy. For HA, ACK documentation recommends selecting vSwitches across **at least two AZs**, and Terway network guides recommend considering **three AZs** where the region supports it.

```mermaid
flowchart TB
    REGION["ACK cluster Region"]
    VPC["VPC: 10.40.0.0/16 (illustrative)"]
    A["AZ A<br/>Node vSwitch: 10.40.1.0/24"]
    B["AZ B<br/>Node vSwitch: 10.40.2.0/24"]
    C["AZ C<br/>Node vSwitch: 10.40.3.0/24"]
    PA["Pod vSwitch A if using Terway"]
    PB["Pod vSwitch B if using Terway"]
    PC["Pod vSwitch C if using Terway"]
    NP["ACK multi-AZ node pool"]
    REGION --> VPC
    VPC --> A
    VPC --> B
    VPC --> C
    A --> NP
    B --> NP
    C --> NP
    A --- PA
    B --- PB
    C --- PC
```

**CIDR assumptions in the diagram are illustrative only.** Pod vSwitches must have valid, sufficiently sized ranges in the same AZ as their corresponding nodes when using Terway, while avoiding prohibited overlaps. Service CIDR must not overlap disallowed ranges.

### 6.1. Node IPs and Pod IPs Can Draw from Different Sources

ACK typically uses **Terway** or **Flannel** as its CNI, with different Pod IP allocation mechanisms:

| Network mode | How are Pod IPs assigned? | Limiting factors |
|---|---|---|
| **Terway shared ENI** | Pods use IPs on node ENIs, optionally from separate Pod vSwitches | ENI quota, private IPs/ENI, vSwitch free IPs |
| **Terway exclusive ENI** | Pods get dedicated ENIs per supported configuration | ENI quota, generally lower Pod density |
| **Terway IP prefix mode** | Assigns IPs in prefix blocks to ENIs if supported | Requires node pool/cluster config, contiguous IPs, and matching version |
| **Flannel** | Pod CIDR / overlay networking per cluster config | CIDR, maxPods, and plugin scope |

In **traditional Terway shared ENI**, documentation provides a general formula:

```text
Max pod IP-related count/node
  ≈ (max ENIs of ECS instance type - 1)
     × private IPs per ENI
```

This formula applies **to that specific mode**—do not apply it blindly to exclusive ENI, IP prefix mode, IPv6, or all versions. When CNI runs out of IPs, Pods can stick in `ContainerCreating` despite ample CPU/RAM. When kubelet reaches `maxPods`, Pods can stay Pending despite spare ENIs/IPs. Monitor **ECS instance family ENI quota**, **Pod vSwitch available IPs**, and **node Allocatable** together.

### 6.2. Inspect Subnets Before Choosing Instance Types

A node pool with large instances can still fail scale-out if a vSwitch only has a few IPs left. Across three AZs, each AZ needs enough:

- IPs for ECS nodes, ENIs, Pods, and other infrastructure sharing the vSwitch.
- Quotas for ECS instances, vCPU, ENIs, private IPs, and EIP/NAT if applicable.
- Routes/security groups/NAT and reachability to ACR/OSS/ACK endpoints.
- Real instance type capacity in that AZ; listing several equivalent types reduces stockout failures.

For Terway, **Pod vSwitches must be in the same AZ as the nodes**; adding a vSwitch in another AZ will not fix IP exhaustion on nodes in the affected AZ.

## 7. Three Scaling Policies and Zone Distribution Outcomes

When creating a node pool, ACK documentation describes these scaling policies:

| Scaling policy | How AZ/instance is selected | Strength | Trade-off |
|---|---|---|---|
| **Priority-based** | Prefers vSwitches/AZs in order, falling back to another AZ if high priority fails | Intentional placement near dependencies | Can pile nodes into one AZ, does not auto-balance HA |
| **Cost Optimization** | Prioritizes types with lowest vCPU price; with Spot, prefers Spot and can supplement with on-demand if enabled | Cost savings for elastic workloads | Can skew AZs, subject to spot reclaim and price changes |
| **Distribution Balancing** | Distributes ECS nodes relatively evenly across configured AZs | Good for surviving single-AZ failure | Still subject to stock/quotas and requires rebalancing after skew |

A node pool with **vSwitches in three AZs using Priority-based** does not guarantee all three AZs hold nodes. To optimize node-level HA, pick **Distribution Balancing** or design **separate per-AZ pools** with intentional desired/minimum counts. Even then, **balanced nodes do not guarantee balanced Pods**; pair with Kubernetes scheduling constraints.

### 7.1. One Multi-AZ Pool or One Pool Per Zone?

**One multi-AZ pool:** easier management, fewer templates, can use Distribution Balancing to spread nodes. Suits general-purpose stateless workloads with uniform policies across zones.

**One pool per AZ:** explicit control over node counts/instance families, minimum capacity, and per-zone quotas; useful when guaranteeing per-AZ minimums, using zonal PVCs, differing network configs, or zone-aware autoscaling. Trade-off is more pools, alerts, and operational overhead.

**Multiple pools by workload** is an orthogonal axis to AZ: you can maintain separate system, on-demand API, Spot batch, and GPU pools, each configured as multi-AZ or single-zone as supported.

### 7.2. Hedging ECS Supply

When choosing `Instance Type`, list multiple types with matching vCPU/RAM targets and the same CPU architecture across AZs. If one type lacks stock, the pool can try alternatives per policy. Check **elasticity strength** and live quotas in the ACK console rather than relying on availability observed months ago.

### 7.3. Deployment Sets: Adding Sub-AZ Fault Domains

One AZ spans multiple physical hosts; multiple ECS instances in the same zone could share a host failure. **ECS deployment sets** spread instances across distinct physical hosts when supported. In ACK, support depends on cluster type and configuration rules; in some cases it can only be set at **node pool creation**, not enabled retroactively on an existing pool. Deployment sets do not replace multi-AZ HA, but reduce co-location risk within a zone.

## 8. Node Distribution Differs from Pod Distribution

ACK scaling policy decides **which AZ a new ECS instance spawns in**, whereas the Kubernetes scheduler decides **which node a Pod lands on**. Truly fault-tolerant designs control **both layers**.

```mermaid
flowchart LR
    NP["ACK node pool"]
    POLICY["Distribution Balancing"]
    NA["AZ A: ECS A"]
    NB["AZ B: ECS B"]
    NC["AZ C: ECS C"]
    DEP["Deployment 3 replicas"]
    SCHED["Kubernetes scheduler<br/>topology spread / affinity"]
    PA["Pod A"]
    PB["Pod B"]
    PC["Pod C"]
    NP --> POLICY
    POLICY --> NA
    POLICY --> NB
    POLICY --> NC
    DEP --> SCHED
    SCHED --> PA --> NA
    SCHED --> PB --> NB
    SCHED --> PC --> NC
```

### 8.1. Topology Labels Used by Kubernetes

ACK worker nodes carry standard topology labels:

| Label | Topology domain | Usage |
|---|---|---|
| `kubernetes.io/hostname` | A worker node | Prevent packing replicas onto one node |
| `topology.kubernetes.io/zone` | An Availability Zone | Spread replicas across AZs |
| `topology.kubernetes.io/region` | Region | Identify region; an ACK cluster usually runs within one region |
| `kubernetes.io/arch` | CPU architecture, e.g., `amd64`, `arm64` | Match compatible images/binaries |
| Custom label like `workload=api` | Node pool or workload group | Restrict Pods to the right node type |

Verify **actual** labels using `kubectl get nodes --show-labels` or querying individual labels. Do not assume a custom label edited into an old pool config has synced to existing nodes.

### 8.2. Deployment with Zone and Hostname Topology Spread

The YAML below illustrates a **Spring Boot Deployment** with three replicas and two-tier spread. Image is a placeholder—replace with an approved image from Artifact Registry/ACR or an internal registry:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: order-api
    spec:
      # Assumes the API node pool carries this custom label.
      nodeSelector:
        workload: api
      topologySpreadConstraints:
        # Try to keep Pod skew <= 1 across eligible AZs.
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: order-api
        # Prefer spreading Pods across hosts without hard-blocking scaling.
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: order-api
      containers:
        - name: app
          image: registry.example.com/commerce/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              memory: "2Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 5
          startupProbe:
            httpGet:
              path: /actuator/health
              port: http
            failureThreshold: 30
            periodSeconds: 5
```

**Explanation and limitations:**

- `topologySpreadConstraints` counts replicas matching `app=order-api` across eligible domains; it does not create new ECS instances or vSwitches.
- `DoNotSchedule` prevents skew **among visible AZs**, yet if the third zone lacks nodes, the scheduler cannot invent an eligible zone. To enforce a minimum domain count, look at `minDomains` if your Kubernetes/ACK version supports it; note that doing so can leave Pods **Pending** when an AZ goes down.
- `ScheduleAnyway` is a **soft preference**, letting the scheduler place Pods when even spread is impossible; it does not guarantee hard distribution.
- `nodeSelector: workload=api` requires nodes to actually bear that label. Otherwise, all Pods stay Pending even with idle cluster CPU.
- The readiness endpoint is valid only if Spring Boot includes Actuator and configured probes. Verify real paths and behavior before deploying.
- This YAML omits Secret, Service, HPA, RBAC, or network policies; it is a **scheduling illustration**, not a complete production deployment.

### 8.3. Hard Constraint or Soft Constraint?

| Placement rule | Advantage | Risk |
|---|---|---|
| `DoNotSchedule` with zone spread | Strict skew bound | May keep Pods Pending when zones/capacity run short |
| `ScheduleAnyway` | Prioritizes availability, schedules even missing an AZ | Replicas may pile into one zone during incidents |
| Required node affinity | Enforces specific hardware/AZ/pool | Blocks scale-out during stockouts |
| Preferred node/pod anti-affinity | Encourages spread without hard lock | Does not guarantee topology in every case |
| Per-AZ pools + replica spread | Clear capacity and placement control | Higher cost and management overhead |

For critical services, document the **explicit trade-off**: prioritize keeping two replicas across two AZs if one zone fails, or strictly enforce "one replica per AZ" and accept failing to scale when a zone is lost? No single YAML fits every SLO.

### 8.4. Pod Anti-Affinity Does Not Replace Zone Spread

Example soft anti-affinity to avoid placing two replicas on the same hostname:

```yaml
# Fragment nested under spec.template.spec of a Deployment.
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          topologyKey: kubernetes.io/hostname
          labelSelector:
            matchLabels:
              app: order-api
```

This is an **additive fragment**—do not paste it as a standalone root YAML for `kubectl apply`. Test combining anti-affinity and topology spread in a cluster with enough nodes/AZs to avoid over-constraining Pods into Pending.

## 9. Pod Disruption Budgets and Readiness During Node Operations

**PodDisruptionBudget (PDB)** limits how many Pods may be disrupted by **voluntary disruptions** such as node drains during maintenance. PDB **does not protect against sudden AZ/host outages**, does not create replicas, and does not replace readiness probes.

Example with three replicas, keeping at least two ready during controlled evictions:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api-pdb
  namespace: commerce
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-api
```

If an AZ drops abruptly, PDB cannot save lost Pods; the controller attempts to recreate replacements where capacity exists. During a node drain, PDB can **block eviction** if removing a Pod would drop ready count below two. Some ACK node operations have specific timeouts and fallback behavior when drain fails; check the documentation for the exact ACK operation before maintenance.

**Readiness** controls whether a Pod enters Service endpoints; **liveness** handles hung processes; **startup** gives apps enough boot time. Configure all three distinctly, especially for Spring Boot warm-up and DB connections.

## 10. Node Scaling, HPA, and Autoscaling: Three Control Loops

Scaling mechanisms answer different questions:

| Mechanism | Adjusts | Signal | What it does not do automatically |
|---|---|---|---|
| **HPA** | Replica count of supported Deployment/StatefulSet | CPU, RAM, or custom/external metrics | Does not buy ECS nodes if nodes are full |
| **Node scaling / instant scaling** | ECS worker count in node pool | Pending Pods/capacity and scaler policies | Does not fix bad requests/affinity |
| **VPA** (if installed and suitable) | Recommends/adjusts Pod resources | Resource history | Does not replace HPA by default; check modes and interaction |
| **Manual expected nodes** | Target node count set by operator | Capacity decision | Does not track load if auto scaling is off |

```mermaid
flowchart LR
    TRAF["Traffic increases"]
    HPA["HPA: scales up order-api replicas"]
    PEND["New Pods need room"]
    SCALER["ACK node scaling"]
    ECS["Provisions ECS workers per pool/AZ"]
    SCH["Kubernetes scheduler"]
    READY["Pods Ready serving traffic"]
    TRAF --> HPA --> PEND --> SCALER --> ECS --> SCH --> READY
```

### 10.1. When Can the Scaler Fail to Provision a Node?

- Pods have `nodeSelector`/affinity matching no autoscaling node pool.
- Only one ECS type is configured and **the AZ is out of stock**, or vCPU quota is exhausted.
- vSwitch lacks IPs, Terway lacks Pod IP/ENI quota, or resource pool quota is reached.
- New nodes lack sufficient allocatable memory/CPU, or Pods request GPUs/architectures outside the pool.
- Node pool hit `maxNodes`, auto scaling is disabled, or scaling policy does not match.
- Pods require zonal PVs bound to an AZ other than where nodes are being created.

2026 ACK docs describe **node instant scaling** across many current cluster versions. Verify the scaler type/cluster version and actual selection rules; do not assume "instant" is an SLA guaranteeing nodes in seconds.

### 10.2. HPA Example for order-api

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api-hpa
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
```

This HPA requires a configured **metrics-server/monitoring** and CPU requests on Pods; it does not ensure nodes scale if node scaling is disabled. 65% CPU utilization is a **starting example**—tune against actual Spring Boot latency and QPS.

### 10.3. Manual Scale-In and Node-Local Data Loss

Per ACK guidance on adjusting **Expected Nodes**, reducing node count can trigger **releasing ECS instances** along with attached system/data disks, destroying local data. Some scale-in actions may **proceed to remove a node even if drain fails**; for workloads requiring strict draining, use supported remove-node workflows rather than treating PDB as an absolute barrier.

**Never store critical business data in `hostPath` or `emptyDir` on nodes subject to reclamation.** Use PVCs/managed databases/OSS/NAS and verify StorageClass reclaim policies, volume attachments, and zones.

## 11. Selecting Node Pools by Cost Policy and Reliability

### 11.1. Example Pool Structure

| Node pool | ECS types | Billing | AZ | Scheduling | Purpose |
|---|---|---|---|---|---|
| `api-stable` | Multiple equivalent general-purpose types | Pay-as-you-go or suitable subscription | A/B/C | `workload=api` | Production API requiring high availability |
| `worker-batch` | Compute-optimized | Spot with fallback if needed | A/B/C | `workload=batch`, taint | Retryable ETL/jobs |
| `cache-memory` | Memory-optimized | Stable compute | A/B/C per data requirements | `workload=cache` | High-RAM workloads |
| `gpu-inference` | Compatible GPUs | On-demand or reserved | AZs with GPU stock | `accelerator=gpu`, taint | AI inference |
| `system-reserved` | Per cluster type/managed feature | Cluster-matched | Multi-AZ | System taints | Isolated add-ons |

Pools can be separated by **environment** or resource priority, yet avoid creating dozens of pools differing only in name, which complicates monitoring. Focus on real differences: hardware, billing, AZ, OS, labels/taints, O&M policies, and security.

### 11.2. Spot Pools Need Guardrails

Spot/preemptible ECS instances can be reclaimed and are unsuitable as the sole compute for high-uptime APIs. Consider:

- **On-demand stable baseline** across three AZs for APIs, autoscaling within defined bounds.
- **Spot pool** for Jobs, CronJobs, and background processing with checkpoints/retries; add taints so critical APIs are never scheduled there by mistake.
- **Spot + on-demand fallback** if supported by cluster/node pool features; check ratios and quotas.
- **Pod priority/preemption**, PDBs, graceful termination, and off-node state storage to minimize disruption.

Do not compare vCPU unit price alone: when Spot is reclaimed, batch throughput loss, retries, cache rebuilds, network egress, and downtime risk all carry costs.

### 11.3. Taints and Tolerations for Batch

Suppose the batch pool carries label `workload=batch` and taint `dedicated=batch:NoSchedule`. Batch Pods must include matching selector and toleration:

```yaml
# Pod/Job spec fragment, not a complete resource.
nodeSelector:
  workload: batch
tolerations:
  - key: dedicated
    operator: Equal
    value: batch
    effect: NoSchedule
```

**A toleration does not actively steer Pods into a pool**; it merely permits passing the taint. `nodeSelector`/node affinity binds the Pod to the pool. Avoid adding broad tolerations to all business Pods if isolation is desired.

## 12. Data, Volumes, and Availability Zone Constraints

Stateless applications reschedule onto other nodes more easily than stateful workloads. **PersistentVolumes (PVs) backed by cloud disks** typically have zone constraints; a Pod attached to a disk in AZ A usually cannot attach that disk to a node in AZ B. This directly impacts topology spread, scale-out, and AZ outages.

| Data | Choice | Impact on AZ/HA |
|---|---|---|
| `emptyDir` / image cache | Local ephemeral | Lost when Pod/node is deleted; unsuitable for durable storage |
| `hostPath` | Node directory | Tied to a single node, no automatic HA |
| PVC using ESSD via CSI | Block volume per product conditions | Typically bound to a single AZ and attachment limits |
| NAS | Shared file service within supported scope | Requires network, mount, and performance design |
| OSS | Object API | Fits static assets, backups, logs; not a POSIX filesystem |
| RDS/PolarDB | Managed DB | HA handled by DB service; check zone topology separately |

### 12.1. `WaitForFirstConsumer` When Using PVCs

A StorageClass with `volumeBindingMode: WaitForFirstConsumer` (if supported by the CSI/driver) delays provisioning the PV until the scheduler determines which zone the Pod will run in. This avoids creating a disk in AZ A when the scheduler wants to place the Pod in AZ B.

```yaml
# Config sample for DISCUSSION; adjust provisioner/parameters
# for your actual cluster's ACK CSI version and StorageClass.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-zonal-disk
provisioner: diskplugin.csi.alibabacloud.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
reclaimPolicy: Retain
parameters:
  type: cloud_essd
```

**Do not apply this sample directly** without verifying the cluster's CSI driver and parameters. Volumes remain subject to attach/zone limits, access modes, and reclaim policies; `WaitForFirstConsumer` does not turn ESSD into cross-zone replicated storage.

### 12.2. StatefulSets and AZ Distribution

StatefulSets maintain stable Pod/PVC identities, yet still require dedicated **database replication** and failure handling. Placing three database Pods in three AZs does not mean data replicates correctly or leader election is safe. Use appropriate operators/managed services and monitor quorum, replication lag, and recovery.

## 13. System Resources, Security, and Workload Isolation

A node pool is a convenient operational boundary, **not a hard security boundary by default**. Pods on the same ECS share the kernel and many host resources; node labels guide scheduling without blocking traffic or granting cloud permissions.

### 13.1. Controls That Must Work Together

| Layer | Control | Key reminder |
|---|---|---|
| Cluster API | Kubernetes RBAC, admission, audit | Someone allowed to deploy does not automatically get pool creation rights |
| Alibaba Cloud IAM | Least-privilege RAM for ACK/ECS/VPC/Auto Scaling | Separate cluster admin from app operations |
| Workload identity | RRSA or cluster-supported mechanism | Do not let untrusted Pods inherit broad instance RAM role rights |
| Scheduling | Taints, tolerations, nodeSelector/affinity | Isolates placement; does not replace network or identity |
| Network | Terway NetworkPolicy/SG/PodNetworking per mode | Check NetworkPolicy support per ENI mode |
| Node OS | Patches, ContainerOS, managed upgrades, image hardening | Managed nodes do not automatically make app images secure |
| Secrets | Secret manager, encryption, access controls | Never embed long-lived AccessKeys in YAML |
| Pod security | SecurityContext, non-root, capabilities | Avoid unnecessary privileged containers |
| Supply chain | ACR image signing/scanning, digest pinning | Reduce risk of untrusted images |
| Monitoring | Logs, metrics, events, and audits | Watch for drift, taint/label changes, scaling anomalies |

**Terway note:** certain NetworkPolicy or per-pod SG capabilities depend on shared/exclusive/trunk ENI mode and add-on version; do not assume ECS security groups always block Pod traffic, especially between Pods on the same node.

### 13.2. System Workloads Need Room

DaemonSets for CNI, CSI, log collectors, and security agents run across many nodes. When sizing workers, include **DaemonSet requests** plus OS/kubelet overhead rather than summing business Deployment requests alone. On ACK Auto Mode system node pools, respect service-managed taints/labels rather than overwriting them manually, which can prevent add-ons from scheduling.

## 14. Process for Creating a Multi-AZ Node Pool on ACK

The steps below describe a **design and console workflow**, not a script that runs identically across all clusters. UI differs by ACK type and version; production changes require the right account/region and permissions.

### Step 1 — Define SLO and Failure Domain

Suppose the team targets keeping at least **two Ready replicas when one AZ is lost** for an API. From that SLO follow the requirements:

- Worker nodes in at least three AZs if supported by the region and needed to survive losing one zone while staying spread across two zones.
- **Capacity headroom** in the surviving AZs to absorb recreated Pods.
- Business data not residing solely on node-local disks in one AZ.
- HA-compatible load balancers, readiness probes, databases/OSS, registries, and egress.
- Alert verification and failover drills rather than trusting YAML replica counts alone.

### Step 2 — Prepare Networking

Select the cluster VPC and create/verify worker vSwitches in AZs A/B/C; with Terway, check matching Pod vSwitches and **available IPs per zone**. Verify routes, security groups, NAT/SNAT, DNS, and image pull access to ACR. Exhausted vSwitch IPs will cause ECS provisioning failures or Pods stuck in CNI.

### Step 3 — Choose Substitutable Instance Types

For Spring Boot, evaluate general-purpose ECS types sharing architecture, similar RAM/vCPU ratios, and adequate ENI limits. Pick **multiple eligible types** within the region/AZ instead of relying on a single type. If predictable performance is critical, benchmark CPU/Memory/network rather than comparing price alone.

### Step 4 — Create the Pool

In the ACK console, go to cluster → **Nodes → Node Pools → Create Node Pool**. Review these settings:

| Setting group | Example choice | Risk if missed |
|---|---|---|
| Name/owner/tag | `api-stable`, `env=prod`, team | Unclear ownership or cost attribution |
| Managed features | Managed node pool / auto O&M per support | Unplanned upgrades or repairs |
| Billing | Pay-as-you-go or suitable subscription | Spot reclaimed; unpredictable bill |
| Instance types | 2–4 types with same arch and profile | Stockout, nodes short on RAM/ENI |
| VPC/vSwitch | Cluster VPC, 3 vSwitches across 3 AZs | Nodes pile into one AZ, IP exhaustion |
| Scaling policy | **Distribution Balancing** for even spread | Priority-based concentrates in one zone |
| Scaling mode | Manual or Auto; set min/max if Auto | Pods Pending, disruptive scale-in |
| OS/image | ACK-supported image | Node join failure |
| Disk | System/data disks sized for images/cache/logs | DiskPressure or excess disk fees |
| Labels | `workload=api` | Workloads fail to match nodes |
| Taints | Only when isolation is required | Pods without tolerations stay Pending |
| SSH/access | Restrict public access, controlled auth | Broad attack surface |
| O&M window | Maintenance, upgrades, auto repair | Drains occurring without spare replicas |

### Step 5 — Verify the Pool Is Actually Distributed

Do not stop at seeing the node pool status **Active**. Cross-check:

- Actual node count per **AZ** via ACK console and node labels.
- Actual instance types provisioned by ACK; they may differ from preferred order.
- `Ready`, `Allocatable`, Pod IPs, DiskPressure, MemoryPressure, and DaemonSets.
- Readiness of Application Pods, not just node count.
- Cloud quotas and scale-out capability in each AZ after initial creation.

### Step 6 — Deploy Applications with Topology Rules

Deploy Deployment/Service/Ingress as appropriate, adding `topologySpreadConstraints`, requests, probes, PDB, and HPA. Only testing proves both cluster and workload meet fault-tolerance goals.

## 15. Safely Upgrading, Repairing, and Removing Nodes from a Pool

Long-lived worker nodes eventually need OS CVE patches, kubelet/containerd upgrades, ECS family changes, OS image updates, or replacement when unhealthy. Managed node pools provide upgrade and auto-repair features, though automation scope, concurrency, maintenance windows, and drain handling vary by mode/config.

### 15.1. Pre-Change Procedure

1. **Confirm scope:** which node pool, node count, AZs, instance types, daemonsets, PVCs, and scheduled workloads.
2. **Check capacity:** do remaining AZs/nodes have enough requests, IPs, CPU/RAM, GPUs, and volume attach slots for displaced Pods?
3. **Check PDBs:** `kubectl get pdb -A`; avoid `minAvailable` equal to total replicas, which blocks drains.
4. **Check stateful/local workloads:** `hostPath`, `emptyDir`, caches, file buffers, StatefulSets, PVCs, and CSI zones.
5. **Provision replacement capacity before draining old nodes** when possible. Do not expect changing a node pool's instance type to convert old nodes in-place.
6. **Monitor a canary node:** Node Ready, CNI, CSI, GPU drivers, readiness, p95 latency, network, billing.
7. **Execute rolling node replacement** inside maintenance windows, avoiding removing multiple nodes in the same AZ or across AZs simultaneously.
8. **Post-check:** Ready Pod count, AZ spread, HPA/node scaler, system metrics, and rollback plan.

### 15.2. Cordon and Drain Are Distinct Steps

`kubectl cordon` marks a node unschedulable for new Pods; `kubectl drain` requests evicting movable Pods (respecting PDBs under Kubernetes conditions) for maintenance or node removal.

```bash
# READ-ONLY checks on an appropriately authorized cluster.
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get pdb -A

# Operational sample ONLY for an approved node replacement.
# DO NOT run against production nodes without a change window/rollback plan.
# kubectl cordon <VERIFIED_NODE_NAME>
# kubectl drain <VERIFIED_NODE_NAME> --ignore-daemonsets --timeout=20m
# kubectl uncordon <VERIFIED_NODE_NAME>  # Only if node stays in cluster safely.
```

Drains can stall due to PDBs, local storage Pods, or single-replica workloads; the sample intentionally omits flags that bypass local data protection. Do not run `--force`, `--delete-emptydir-data`, or terminate production ECS instances directly just to force completion without assessing impact. Some ACK scale-in/auto-repair actions have **timeouts and failure handling** differing from standard `kubectl drain`; consult docs for that specific operation.

### 15.3. Auto Repair Is Not Absolute HA

ACK managed node pools can automatically detect/recover unhealthy nodes when enabled. Recovery may restart kubelet or ECS and attempt Pod eviction. With too few replicas or no spare capacity, applications can still suffer downtime. Never treat auto repair as an excuse to skip PDBs, multi-AZ, readiness, or monitoring.

### 15.4. Modifying an Existing Node Pool

Updating image/instance type/system disk/scaling policy on a pool **primarily applies to subsequently created nodes**. To sync labels/taints/tags to existing nodes, use ACK-supported synchronization while checking Pod impact:

- Removing a label required by a Deployment can prevent new Pods from scheduling.
- Adding a new `NoSchedule` taint does not evict running Pods; draining them requires another step.
- Adding `NoExecute` or altering tolerations can trigger unexpected evictions.
- Changing node images/architectures before publishing multi-arch container images causes Pod crashes.

## 16. High Availability Must Be Tested with Realistic Failures

### 16.1. Losing One AZ: What Must Survive?

Suppose three AZs A/B/C each host one API node and one order-api Pod. If zone A fails:

1. Pod A disappears or becomes NotReady; Service should stop routing traffic to unready Pods.
2. Pods B/C continue serving; database, cache, DNS, and load balancer must uphold their own HA.
3. Deployment attempts to recreate the missing Pod; the scheduler looks for eligible nodes in B/C or waits for the node scaler to add nodes.
4. If strict topology spread/PDB/PV constraints are too tight, the replacement Pod may remain Pending; immediate availability comes from the **two surviving Pods**, not the recreated Pod.
5. When zone A recovers, **node/Pod rebalancing** may be needed to restore future fault tolerance; Kubernetes does not necessarily migrate running Pods just to make topology even again.

**PDB does not stop an AZ outage**, and the autoscaler cannot move zonal PVs to another AZ. Verify the SLO "surviving one zone loss with sufficient capacity" by measuring throughput, error rate, and p95/p99 under degraded operation.

### 16.2. N+1 Capacity Math Across AZs

Suppose total application requests consume **60% of available capacity** evenly across three AZs. Losing one AZ leaves **2/3** of capacity, so total requests fall on two zones:

```text
Required load ratio on remaining capacity
  = total workload requests / remaining capacity
  = 0.60 / (2/3)
  = 0.90 = 90%

If pre-incident usage was 75% of total capacity:
  0.75 / (2/3) = 1.125 = 112.5%
  -> the remaining two AZs CANNOT handle the load if traffic stays constant.
```

These are **capacity planning examples**, omitting CPU throttling, memory variance, Pod IPs, scheduling overhead, startup surges, and uneven traffic. Usually extra headroom is needed for bursts, rolling upgrades, and other failure domains. Setting minNodes just enough for steady state without surviving AZ loss is **cost optimization at the expense of HA**—do not claim "it's multi-AZ so it's safe."

### 16.3. Testing Failover Without Data Loss

In a lab or approved change window, simulate node/AZ loss **via controlled capacity reduction**, never by shutting down live AZ infrastructure. Track:

- How many Pods remain Ready in the first 30 seconds and after reconciliation?
- Do `kubectl get endpointslices`/Services stop pointing to unready Pods?
- Does HPA/node scaler provision nodes/Pods in surviving AZs?
- Latency/QPS/error rate and connection resets during the fault?
- Do PVCs, DB, message queues, and network endpoints survive intact?
- Once nodes recover, does distribution return to multi-AZ, or is safe rebalancing required?

Record **measured RTO**, actual errors, and Pod placement before/after. Never declare "HA passed" purely from cluster Ready status.

## 17. Fault Tolerance Under Spot, Maintenance, and Traffic Bursts

ECS shortages in an AZ happen even **without physical outages**: spot reclaims, stockouts, quotas, deployment surges, maintenance, or rapid scaling.

| Event | Impact | Compensating design |
|---|---|---|
| Spot reclaim | Node vanishes, Pods must reschedule | Retryable workloads, on-demand baseline and fallback |
| Instance type out of stock in AZ | Pool fails to scale out as planned | Multiple instance types/AZs, check elasticity strength |
| Pod vSwitch IP exhaustion | Pods stuck `ContainerCreating` or network alloc fails | Reserve CIDR headroom, multiple Pod vSwitches per AZ, monitor IPs |
| ECS/ENI/vCPU quota | Scale requests fail | Capacity reservations/quota planning if needed |
| Overly strict Pod affinity | Pending despite idle nodes | Inspect `describe pod`, adjust policies safely |
| PDB blocks eviction | Node upgrade/repair stalls | Spare replicas, align PDB with SLO |
| Zonal volume attachment | Pod cannot run in another AZ | Data HA/replication, topology-aware PVCs |
| Image pull errors on new nodes | Slow Pod startup, not Ready | ACR endpoints, image caching, registry/network |
| Rapid traffic burst | HPA spawns Pods before nodes are ready | Warm capacity, minNodes, rollout/queue backpressure |

Never assume scale-out is instantaneous. Provisioning ECS, attaching ENIs, pulling images, running init containers, booting JVM, and passing readiness take time; services needing sub-second burst response may require **warm capacity** alongside rate limiting/caching/queues.

## 18. Commands to Inspect Nodes, AZs, and Scheduling in ACK

**Read-only** examples once `kubectl` targets the right cluster/context. Check context first to avoid inspecting or touching production accidentally:

```bash
# Confirm active cluster/context
kubectl config current-context

# Node overview, instance sizes, readiness
kubectl get nodes -o wide
kubectl top nodes

# Inspect zone/region/architecture/workload labels
kubectl get nodes \
  -L topology.kubernetes.io/zone \
  -L topology.kubernetes.io/region \
  -L kubernetes.io/arch \
  -L workload

# Inspect node Allocatable and conditions
kubectl describe node <VERIFIED_NODE_NAME>

# Inspect current Pods and node/AZ placement in lab namespace
kubectl get pods -n commerce -o wide
kubectl get deployment -n commerce
kubectl get pdb -n commerce
kubectl get hpa -n commerce

# Pending Pods: inspect FailedScheduling Events
kubectl describe pod <VERIFIED_POD_NAME> -n commerce

# Inspect namespace events ordered chronologically
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp
```

`kubectl top` requires a working metrics backend. Do not run placeholders `<VERIFIED_NODE_NAME>` and `<VERIFIED_POD_NAME>` literally; substitute real lab objects. Kubernetes does not expose every ECS stockout/Auto Scaling group error, so when scale-out fails, also inspect **ACK node pool events, ECS/VPC quotas, and scaler logs**.

### 18.1. Checking Nodes by Zone

Query a node's zone label directly:

```bash
kubectl get node <VERIFIED_NODE_NAME> \
  -o jsonpath='{.metadata.labels.topology\.kubernetes\.io/zone}'

# Print order-api Pods and their assigned nodes.
kubectl get pods -n commerce \
  -l app=order-api -o wide
```

To report distribution, map each Pod's node name to that node's zone label. Never confuse **nodes per pool** with **Pods per zone**.

## 19. Monitoring Capacity, AZ Balance, and Node Pool Health

Worker monitoring must combine **control plane desired state**, ACK node pools, Kubernetes scheduling, ECS metrics, and networking. Looking only at cluster-wide average CPU misses an AZ out of IPs or an exhausted GPU pool.

| Signal | Source | Action |
|---|---|---|
| Desired/current/Ready node count per pool | ACK console and Kubernetes | Detect missing nodes, stalled scale-out |
| Node count per AZ | Node topology labels + ACK | Detect skew or AZ node loss |
| Ready/Pending/Unschedulable Pods per AZ | Kubernetes metrics/events | Distinguish resource shortage from app bugs |
| CPU/memory requests vs. Allocatable | Kube-state-metrics/Prometheus/Grafana or equivalent | Forecast scheduler headroom |
| Actual CPU/memory, throttling, OOM | Container/node metrics | Tune JVM, requests/limits, ECS sizing |
| `maxPods` and Pod density | Node spec, kubelet/CNI metrics | Detect per-node Pod ceilings |
| ENI/private IPs/vSwitch free IPs | ECS/VPC/Terway metrics | Prevent `ContainerCreating` IP exhaustion |
| ECS quotas and instance stock | Quota Center / ACK scaling events | Keep backup types, zones, and quota headroom |
| DiskPressure/image disk usage | Node conditions / filesystem metrics | Prune images/cache/logs or size disks properly |
| Node NotReady/restarts/reboots | ACK/CloudMonitor/Kubernetes events | Investigate CNI, kubelet, OS, cloud events |
| Scale-out latency / Pod startup latency | ACK events + application metrics | Keep warm capacity for bursts |
| PDB disruptionsAllowed | Kubernetes PDB metrics | Guard maintenance against downtime |
| Application p95/p99, error rate, QPS | ARMS/APM/Ingress/ALB and app logs | Validate SLOs beyond node uptime |
| Cost/usage by pool/AZ/instance family | ECS/ACK/Billing/Tags | Weigh cost against redundancy |

### 19.1. Suggested Alert Thresholds

Thresholds are **examples to tune against baselines and SLOs**:

- **Pod Pending due to Unschedulable > 5 minutes:** check requests, constraints, autoscaler, stock, and IPs.
- **Zero Ready nodes in an AZ** for a three-AZ API pool: alert immediately even if the app is still up.
- **Pod vSwitch low on free IPs** relative to 1-hour scale-out forecast: capacity alert.
- **Node pool desired > current** too long: check ECS quotas/stock/bootstrap.
- **Sustained DiskPressure/MemoryPressure:** alert before Pods are evicted.
- **Sustained node pool AZ skew** after scaling: review Distribution Balancing and rebalance.
- **PDB disruptionsAllowed = 0** close to maintenance: slow rollout or add Pod capacity.
- **Spike in Spot fallback / pay-as-you-go spend:** review replacement policy to avoid budget shock.

Measuring distribution skew:

```text
Suppose API node counts across 3 AZs: A=4, B=4, C=2
  max(count) - min(count) = 4 - 2 = 2 nodes skew

Suppose order-api Pods: A=5, B=4, C=3
  max(pods) - min(pods) = 5 - 3 = 2 Pods skew

These are TWO DIFFERENT metrics.
Good node balance does NOT guarantee good Pod spread.
```

Before concluding a pool is imbalanced, consider intentional per-AZ capacities, heterogeneous instance types, and stockouts. Never "rebalance for neatness" by deleting nodes serving live Pods outside a change window.

## 20. Total Cost of Ownership of Node Pools

ACK node pools provision **real ECS resources** with compute/disk/network fees, alongside ACK cluster management fees per plan, VPC/NAT, load balancers, image registry/transfer, logs, metrics, persistent volumes, and multi-AZ redundancy. Never choose a pool on hourly vCPU unit price alone.

| Component | Cost driver | Controlled optimization |
|---|---|---|
| ECS vCPU/RAM | Instance type and node-hours | Rightsize requests/node capacity |
| System/data disks | Disks on every worker including temporary nodes | Rightsize images/disks, enforce lifecycle |
| Reserved HA capacity | Spare nodes across AZs | Tie headroom to AZ-loss requirements |
| Spot/on-demand | Pricing and mix of node types | Separate Spot batch from API baseline |
| EIP/NAT/transfer | Image pulls, outbound, cross-zone traffic | Use private endpoints and clean networking |
| Pod networking | ENIs/private IPs, vSwitches, quotas, network model | Avoid overprovisioning or IP exhaustion |
| ALB/NLB/Ingress | Public/private traffic entry | Pick right layer and monitor |
| OSS/NAS/ESSD PVCs | Retained data across node replacements | Retention, reclaim policies, backups |
| Logs/metrics/APM | Data ingestion/retention and telemetry | Collect SLO-aligned data, protect privacy |
| Cluster/management service | ACK fee per cluster type/plan | Verify pricing and region |

### 20.1. TCO Example with AZ Redundancy

Suppose each ECS of a given type costs **P USD/hour (hypothetical)** and an API group has:

```text
Option A:
  Single AZ, 4 nodes
  Compute cost ≈ 4 × P × 730 hours/month
  AZ loss -> loses all workers in the group.

Option B:
  Three AZs, 2 nodes per AZ = 6 nodes
  Compute cost ≈ 6 × P × 730 hours/month
  If one AZ fails, 4 nodes remain across two other AZs.

Baseline compute increase: (6 - 4) / 4 = 50%.
Yet the two options do not offer equivalent fault tolerance.
```

This is a simplified compute model, **not Alibaba Cloud pricing**. Add disks, LBs, networking, DR, discounts, subscriptions, and actual autoscaler behavior. Evaluate multi-AZ cost alongside **downtime cost**, not just bill percentage increase.

### 20.2. Avoid Cost Optimizations That Break Availability

- Dropping minNodes to 0 for production APIs risks slow cold starts or zero replicas during stockouts.
- Running latency-sensitive APIs purely on Spot raises preemption risk.
- Picking the smallest ECS purely for low hourly price can yield low ENI quotas/maxPods, increasing total node count and operational cost.
- Packing all workers into the cheapest AZ forfeits promised HA.
- Setting ultra-low requests to pack Pods causes OOM/throttling and worse p99.
- Cleaning up data disks/nodes without checking PV reclaim policies risks data loss or orphaned billing disks.

Sensible optimization **measures real performance**, uses multiple equivalent instance types, preserves multi-AZ on-demand baselines, uses Spot for interruptible work, and sets guardrails against scaling below SLO.

## 21. Runbook for Node Pool and Pod Pending Failures

| Symptom | Likely causes | Priority investigation |
|---|---|---|
| Node pool scale-out fails | ECS type out of stock, vCPU quota, vSwitch IP exhaustion | ACK scaling events → ECS quota/stock → vSwitch |
| Pool Active but zone C has 0 nodes | Priority-based, stockout, or desired count too low | Scaling policy, desired count, zone availability |
| Pod Pending: `Insufficient cpu/memory` | Requests exceed Allocatable or nodes full | `describe pod`, `describe node`, pool sizing |
| Pod Pending: `node(s) didn't match Pod's node affinity/selector` | Label missing/different on pool | Node labels, YAML selector, sync status |
| Pod Pending: `untolerated taint` | Pool taint and Pod toleration mismatch | Node taints, Pod tolerations |
| Pod Pending: `volume node affinity conflict` | Zonal PVC/PV vs. Pod in another AZ | PV zone, StorageClass, scheduler topology |
| Pod stuck `ContainerCreating`, ENI attach error | Terway out of Pod IPs/ENIs/quotas | CNI logs/events, Pod vSwitch free IPs |
| Pod `ImagePullBackOff` | Registry, image arch, auth, NAT/route | Image URL, ACR access, imagePullSecret, node arch |
| `CrashLoopBackOff` | App/probes/startup, secrets/DB | `kubectl logs`, describe, config |
| Node `NotReady` | Kubelet/CNI/container runtime, disk/network | Node events, ACK health, CloudMonitor |
| `DiskPressure` despite low CPU | Image layers, container logs, `emptyDir` | Node filesystem, ephemeral storage requests |
| Autoscaler adds no nodes | Pool max reached, unmatched selector, quota/stock, PV | Auto scaling events + scheduler events |
| Drain blocked by PDB | Not enough ready replicas | `kubectl get pdb`, add capacity/replicas first |
| App runs only in zone A | Pod placement lacks spread, selector pinned to A | Topology labels, constraints, and node coverage |
| Losing one node loses data | Workload used hostPath/emptyDir | Move to PVC/NAS/OSS/appropriate DB |
| Bill stays high after scale-in | Leftover disks, EIPs, volumes, or orphaned resources | Billing/resource inventory, owner tags |

### 21.1. Investigation Order Without Skipping Layers

```mermaid
flowchart TD
    START["Pod Pending / degraded app capacity"]
    EVENT["kubectl describe pod and scheduler events"]
    CONSTRAINT{"Selector/affinity/taint/PVC mismatch?"}
    NODE{"Sufficient node Allocatable left?"}
    SCALE["ACK node pool scaling events"]
    ECS{"ECS type stock/quota and zone?"}
    NET{"Sufficient vSwitch/ENI/Pod IPs?"}
    FIXPOL["Fix scheduling policy/volume safely"]
    CAP["Add nodes or rightsize"]
    FIXNET["Add network capacity or IPs"]
    START --> EVENT --> CONSTRAINT
    CONSTRAINT -- "Yes" --> FIXPOL
    CONSTRAINT -- "No" --> NODE
    NODE -- "Yes" --> EVENT
    NODE -- "No" --> SCALE --> ECS
    ECS -- "Lack stock/quota" --> CAP
    ECS -- "Sufficient" --> NET
    NET -- "No" --> FIXNET
    NET -- "Yes" --> CAP
```

**Never fix issues by randomly deleting Pods repeatedly**: controllers recreate Pods only to hit the exact same constraint. Raising CPU limits or HPA will not help if Pod IPs are exhausted. Adding arbitrary ECS instances when selectors are wrong raises bills without resolving Pending.

## 22. Lab Exercise: Multi-AZ ACK Design for order-api

### 22.1. Context

The commerce app team wants to run Spring Boot `order-api` with **three minimum replicas**, autoscaling up to 12 replicas as CPU rises. The requirement is that after losing one worker or one AZ, the API keeps serving with **at least two Ready replicas** (hypothetical goal), while image-processing batch jobs run on Spot without inflating steady API cost.

Assume a test account with an ACK managed cluster, dedicated VPC, three supported AZs, node pool admin rights, and no real customer data. If the test region only has two AZs, adjust the SLO/architecture and document the limitation rather than pretending three AZs exist.

### 22.2. Proposed Design

```mermaid
flowchart TB
    IN["HTTPS Client"]
    ALB["ALB / ingress"]
    subgraph A["AZ A"]
      AAPI["API node A / order Pod"]
      ABATCH["Batch Spot node A"]
    end
    subgraph B["AZ B"]
      BAPI["API node B / order Pod"]
      BBATCH["Batch Spot node B"]
    end
    subgraph C["AZ C"]
      CAPI["API node C / order Pod"]
      CBATCH["Batch Spot node C"]
    end
    DATA["RDS/DB HA & OSS assets"]
    IN --> ALB
    ALB --> AAPI
    ALB --> BAPI
    ALB --> CAPI
    AAPI --> DATA
    BAPI --> DATA
    CAPI --> DATA
    ABATCH --> DATA
    BBATCH --> DATA
    CBATCH --> DATA
```

This diagram is a **target model**: actual batch Spot node count can be 0 when no jobs run and fluctuates with the autoscaler. DB HA and ALB must be deployed/tested separately; they do not automatically achieve HA merely because workers span three zones.

### 22.3. Implementation Steps

1. **Inspect networking:** record VPC CIDR, node vSwitches across three AZs, Pod vSwitches if using Terway, free IPs, ENI/vCPU/ECS quotas, and paths to registry/OSS.
2. **Design API pool:** pick 2–4 equivalent general-purpose ECS types with the same architecture, auto scaling min/max covering baseline and headroom; Distribution Balancing across A/B/C, label `workload=api`.
3. **Design batch pool:** pick compute-optimized Spot across multiple stocked AZs, auto scale on demand, tag owner/cost, taint `dedicated=batch:NoSchedule`.
4. **Verify workers:** after pool creation, check Node Ready, actual instance types, zone labels, Allocatable, maxPods, DaemonSets, vSwitch IPs, and billing.
5. **Deploy order-api:** create namespace `commerce`, apply the Section 8 Deployment YAML with a real image, suitable requests/probes/namespace, ensuring three Ready replicas.
6. **Create PDB:** `minAvailable: 2` for `app=order-api`; inspect `disruptionsAllowed`.
7. **Enable HPA:** `minReplicas=3`, `maxReplicas=12` on CPU; verify metrics and scale-out provisioning nodes when capacity runs low.
8. **Verify topology:** record node counts per AZ and order-api Pod counts per AZ; evaluate maxSkew and hard/soft constraints.
9. **Simulate losing one worker:** in lab, cordon/drain **one node** within a change window, observing Service endpoints, Ready Pods, p95, and autoscaler. This is **not** a full single-AZ outage simulation.
10. **Simulate losing one AZ via lab capacity policy:** remove a zone from a test pool or cap nodes via approved procedure—never shut down real zone infrastructure. Document Pod placement behavior and recovery.
11. **Run batch Job:** use matching nodeSelector+toleration, confirm Pods do not land on the API pool; test retry/checkpoint behavior on Spot reclaim.
12. **Summarize TCO:** node counts by AZ/type, disks, LB, network, logs, reservations/Spot, compared against a single-AZ design.
13. **Lab cleanup and rollback:** check PVCs/data disks/reclaim policies, delete only created test namespaces/pools, never touch production.

### 22.4. Evidence Submission Table

| Test | Expected | Evidence |
|---|---|---|
| Node pool spread A/B/C | Ready nodes in each target AZ | ACK console + zone labels |
| Multiple instance types | Fallback plan if one type lacks stock | Pool config / elasticity strength |
| Pod spread | 3 order-api replicas distributed appropriately | `kubectl get pods -o wide` and zone mapping |
| PDB | Drains do not exceed voluntary disruption limit | PDB status + safe drain test |
| HPA + node scaling | Scales replicas, adds ECS when needed | Events + HPA/pool metrics |
| IP/ENI | No Pods stuck from IP exhaustion | vSwitch free IPs, CNI events |
| Simulated node failure | API keeps meeting lab target | Readiness, errors, p95, RTO |
| Batch Spot isolation | Batch Pods only enter permitted pool | Node labels/taints, Job events |
| PVC/DB | No data loss on node replacement | Backup/DB test or verification design |
| Cost | TCO covering baseline + failure headroom | Region-based billing estimate |

### 22.5. Result Analysis Questions

If a pool spans three AZs yet all order-api Pods run in A, **which layer is misconfigured**: ACK node placement or Kubernetes Pod scheduling? If Pods stay Pending in C despite C having nodes, in what order do you inspect node selectors, taints, Allocatable, or volume topology? If AZ A fails and the API retains 2 Ready Pods yet cannot scale replacements, did the design meet **continued service** while failing **subsequent fault tolerance**?

## 23. Common Misconceptions

| Statement | Accurate understanding |
|---|---|
| "A node pool is one big ECS machine." | A node pool is a group of nodes sharing a management template; ECS instances are individual VMs. |
| "Having three replicas means running in three AZs." | The scheduler can place all three on one node/zone without placement rules. |
| "Selecting three vSwitches automatically splits nodes evenly across three AZs." | Depends on scaling policy; Priority-based may pile into one AZ. |
| "Balancing nodes automatically balances Pods." | Node distribution and Pod topology scheduling are two distinct layers. |
| "Enabling auto scaling solves every Pending Pod." | Still constrained by selectors, taints, PVs, IPs/ENIs, stock, quotas, and requests. |
| "HPA creates ECS instances automatically." | HPA changes Pod count; node scaling creates workers. |
| "Nominal vCPU/RAM is all available to Pods." | Kubelet/OS/DaemonSets consume resources; check Allocatable and requests. |
| "Enough CPU guarantees scheduling more Pods." | Also bounded by RAM, maxPods, ENIs/IPs, taints, topology, and volumes. |
| "Taints automatically route Pods to the right node." | Tolerations only permit passing taints; selectors/affinity pick the pool. |
| "Pod IPs always come from the node vSwitch." | Terway can use separate Pod vSwitches/ENI modes; inspect CNI config. |
| "Changing instance type in a pool updates all existing nodes." | Changes mostly apply to newly created nodes; node replacement must be planned. |
| "PDB blocks losing an entire AZ." | PDB limits voluntary evictions, not abrupt infrastructure failures. |
| "A successful drain keeps node-local data intact." | hostPath/emptyDir or disks can be lost when nodes are released. |
| "ESSD PVCs attach across any AZ automatically." | Zonal PVs carry node affinity; require CSI topology or data replication. |
| "Spot is cheap so use it for every workload." | Spot can be reclaimed; critical APIs need stable baselines. |
| "Nodes in three AZs make the database HA." | DB replicas, quorum, backups, and routing must be designed separately. |
| "Enabling managed node pools removes the need to test upgrades." | Managed O&M still involves drains, restarts, disruptions, and compatibility risks. |
| "Multi-AZ must minimize cost." | HA requires spare capacity; weigh TCO against downtime risk. |

## 24. Review Questions

1. How does a node pool differ from an ECS worker and a Kubernetes Deployment?
2. Which ACK node pool fields govern ECS types and AZ placement?
3. Why can listing multiple instance types improve scale-out success during AZ stockouts?
4. What distinguish compute-optimized, general-purpose, memory-optimized, and GPU pools?
5. Why is allocatable CPU/RAM lower than nominal vCPU/RAM? How do DaemonSets affect it?
6. A Pod requests 500m CPU and 1Gi memory; what else must be checked beyond CPU/RAM before scheduling?
7. How do Terway shared ENI, exclusive ENI, and Flannel differ in Pod IP allocation?
8. When the vSwitch in zone B runs out of IPs while zone A has plenty, why can nodes/Pods in B still fail?
9. Compare Priority-based, Cost Optimization, and Distribution Balancing.
10. Why is a multi-AZ pool insufficient to ensure a Deployment has Pods in multiple AZs?
11. How do `DoNotSchedule` and `ScheduleAnyway` trade off availability vs. scheduling strictness?
12. Why doesn't PDB `minAvailable: 2` prevent an outage of one AZ?
13. How do HPA and node scaling complement each other as QPS rises?
14. What can happen when manually scaling in an ECS instance holding `hostPath` data?
15. How do taints, tolerations, and nodeSelector work together to isolate a GPU/Spot pool?
16. How does `WaitForFirstConsumer` reduce zonal PV errors and what are its limits?
17. With three AZs at 75% total capacity, is there enough headroom if one AZ fails? Calculate it.
18. How do you investigate a Pending Pod when CPU is free yet `FailedScheduling` reports volume node affinity conflict?
19. When should node pools be split per zone vs. kept as one multi-AZ node pool?
20. Which metrics distinguish **Pod placement HA** from **node count HA**?
21. Why can Spot reclaims hurt RTO even when HPA and PDB are configured properly?
22. Design a canary node replacement runbook checking readiness, zone spread, and rollback.

## 25. Official Reference Documentation

The following Alibaba Cloud documents support cross-checking **2026** ACK mechanisms; final choices must re-verify region, cluster type, Kubernetes version, Terway, ECS types, and pricing/quotas:

- [ACK — Overview of node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-overview/)
- [ACK — Create and manage node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool)
- [ACK — ACK managed cluster configuration parameters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/description-of-configuration-items-for-ack-managed-clusters)
- [ACK — Configure node pools by instance attributes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-a-node-pool-using-the-specified-instance-attributes)
- [ACK — Common node and node pool questions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-management)
- [ACK — Manually scale a node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool)
- [ACK — Node scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/overview-of-node-scaling/)
- [ACK — Cross-zone node scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-auto-scaling-for-cross-zone-deployment)
- [ACK — High availability architecture recommendations](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration)
- [ACK — Use Terway](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-terway)
- [ACK — Adjust available Pods per node](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/adjusting-the-number-of-node-pods)
- [ACK — Manage Pod vSwitches in Terway](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/increase-pod-vswitches-in-a-terway-cluster)
- [ACK — Use deployment sets with node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/best-practices-for-associating-deployment-sets-with-node-pools)
- [ACK — Auto-repair nodes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-repair)
- [ACK — Auto Mode system node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/system-node-pool)
- [ACK — Add existing ECS instances to a node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/add-existing-ecs-instances-to-an-ack-cluster)
- [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — Disruptions and Pod Disruption Budgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — StorageClasses / Volume Binding Modes](https://kubernetes.io/docs/concepts/storage/storage-classes/)

**Version note:** Deployment, PDB, and HPA YAMLs use standard Kubernetes APIs; advanced features such as `minDomains`, per-node-pool Terway management, IP prefix, or Auto Scaling modes depend on Kubernetes/ACK versions. YAML fragments are not standalone resources for `kubectl apply`. Run exercises on a test account before production rollout.

**Conclusion:** A scalable and fault-tolerant ACK architecture does not start by raising replica counts, but by **designing well-resourced node pools, choosing right instance types, spreading workers across AZs, scheduling Pods by topology, keeping headroom, and protecting data during node replacements**. Only by combining proper VPC/vSwitch/Terway networking, HPA with node scaling, PDB/readiness, monitoring, and node/AZ failure drills does an operations team gain solid proof of performance, availability, and total cost.
