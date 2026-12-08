# Selecting an ACK Cluster Model by Workload on Alibaba Cloud

## 1. Problem Statement: Not Every Container Application Needs the Same Cluster Type

An enterprise is migrating its Orders platform to Alibaba Cloud. The application suite has three types of workloads: always-on REST APIs with multiple microservices; scheduled report-export tasks with peak hours; and a factory data-collection system that needs to process near devices even when cloud connectivity is interrupted. Choosing a single Kubernetes cluster type for everything may force the enterprise to self-manage too many nodes, fail to meet edge latency requirements, or pay unnecessarily for idle resources.

**Container Service for Kubernetes (ACK)** provides Kubernetes solutions managed by Alibaba Cloud at varying levels. Beyond ACK managed clusters, the ecosystem includes **Container Compute Service (ACS)** for serverless Kubernetes, **ACK Edge** for cloud–edge, and **ACK One** for multi-cluster governance. Some historical models such as ACK Dedicated or ACK Serverless clusters have **restrictions on new creation**; product status must be understood before designing architectures in 2026.

In the **ACK Container Platform** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson guides decision-making based on **workload characteristics**, not on a gut feeling of "which model has the most features." The content connects with ECS, VPC, RAM, OSS, RDS, NAS, networking, security, scaling, observability, and cost across the entire Alibaba Cloud learning path.

### Learning Objectives

Learners can:

1. Distinguish **control plane**, **worker node**, **Pod**, **node pool**, and customer responsibilities in each model.
2. Choose between **ACK managed Pro**, **ACK managed Basic**, **ACK managed Pro Auto Mode**, **ACS cluster**, **ACK Edge**, and **ACK One** based on business requirements.
3. Explain why **ACK Dedicated** and **ACK Serverless** are not the default choices for new cluster creation in 2026.
4. Build a decision matrix across scale, runtime duration, host customization, HA, storage, networking, security, operations team, and cost.
5. Design application ingress via ALB, VPC networking, multi-AZ node pools, autoscaling, and storage.
6. Distinguish the **cluster model** from the **Pod compute model**: ECS nodes, virtual nodes, and serverless compute.
7. Create a lab design, deploy a Kubernetes Deployment, and verify placement rules, capacity, permissions, and rollback.

## 2. Three Decision Layers Before Choosing a Product

Kubernetes has foundational components:

```text
Developer / CI/CD / kubectl
            |
            v
Kubernetes API Server + Scheduler + Controllers + etcd
              (Control plane)
            |
            v
       Worker capacity
  +---------+--------------+
  |                        |
ECS / node pools       Serverless compute
  |                        |
Pods / Services        Pods / Jobs
            |
          VPC / ALB / CSI
            |
      RDS / OSS / NAS / logs
```

**Layer 1 – Who operates the control plane?** With ACK managed, Alibaba Cloud manages the control plane components. With legacy ACK Dedicated, the customer is responsible for the control plane. With ACS, both the control plane and node compute are managed by the serverless service under its own model.

**Layer 2 – Where do Pods run?** An ACK managed Pro cluster can use **ECS node pools**, automatically managed node pools, and scaling capabilities via virtual nodes/serverless compute when supported by the service. This is a **workload compute** choice, not necessarily a new cluster type.

**Layer 3 – Where does the cluster live and what does it serve?** Applications centralized in one Region, factory/edge infrastructure, or multiple clusters across Alibaba Cloud and other clouds lead to ACK managed, ACK Edge, or ACK One.

### 2.1. Terms to Align On

| Term | Meaning in architectural decisions |
| --- | --- |
| **Cluster** | A Kubernetes system with an API and workload orchestration domain |
| **Control plane** | API Server, scheduler, controllers, and etcd state store |
| **Worker node** | Machine running kubelet/container runtime and Pods |
| **Node pool** | Group of nodes sharing the same instance type, OS, vSwitch, autoscaling, and operational policies |
| **Pod** | Deployment unit consisting of one or more containers sharing network/storage per Kubernetes definition |
| **Deployment** | Manages replica count and rolling rollouts of Pods |
| **Job/CronJob** | Finite or scheduled tasks in Kubernetes |
| **Service/Ingress** | Service discovery, routing, and exposing applications externally |
| **HPA/cluster autoscaling** | Scaling Pod count / node capacity according to policies and metrics |
| **ECI/ACS compute** | Container execution capacity without self-operating ECS hosts per service features |

**Note:** The Kubernetes API and add-on ecosystem may be compatible across many cluster types, but **that does not mean every node type, DaemonSet, hostPath, privileged container, or CNI plugin is available across all serverless models**.

## 3. Map of Related Models in 2026

According to Alibaba Cloud documentation updated up to November 2026:

| Model | Short description | Status / primary target |
| --- | --- | --- |
| **ACK managed Basic** | Alibaba Cloud manages control plane; basic tier for small clusters | Dev/test and light workloads, fewer advanced SLA requirements |
| **ACK managed Pro** | Managed control plane with HA, security, scale, and enterprise SLA | **Standard choice for Production** when ECS nodes or full Kubernetes integration are needed |
| **ACK managed Pro – Auto Mode** | Pro cluster enabling automated node lifecycle, node scaling, core add-ons, and policy-based upgrades | Production aiming to reduce node ops, workloads compatible with ContainerOS |
| **Container Compute Service (ACS)** | Serverless Kubernetes: no need to design/operate nodes or control plane | **Choice for new creation** for on-demand Kubernetes workloads and small teams |
| **ACK Serverless cluster (ASK/legacy)** | Kubernetes using serverless capacity, no node management | **New users who have never created ACK Serverless cannot create new clusters since 17/02/2025** |
| **ACK Edge** | Manages cloud nodes and edge/on-prem nodes in a cloud–edge model | Factories, branches, IoT, devices near users, weak networks |
| **ACK One** | Governs/orchestrates multiple existing clusters via registered clusters, Fleet, or workflows | Hybrid cloud, multi-region, multi-cluster; **not a direct replacement for a worker pool** |
| **ACK Dedicated (legacy)** | Customer manages control plane and workers | **New creation stopped since 21/08/2024**, except certain CloudBox cases; maintain/migrate legacy clusters |
| **ACK Lingjun** | Kubernetes on Intelligent Computing LINGJUN infrastructure | Specialized AI/GPU at scale; must evaluate service and Region support |

Two points to avoid confusing:

- **ACK Pro** is an edition of **ACK managed cluster**; **Auto Mode** is a way of managing nodes and components within ACK Pro, not a separate cluster type at the control plane level.
- **ACS cluster** is the serverless Kubernetes product succeeding ACK Serverless for **new cluster creation**; **direct ECI** is a way to run container groups without Kubernetes and should not be called an ACK cluster.

### 3.1. Product Announcements Impacting New Projects

**ACK Dedicated:** Alibaba Cloud announced the discontinuation of creating new Dedicated clusters starting **21/08/2024**, except for CloudBox conditions stated in official documentation. If you have an existing Dedicated cluster, plan maintenance or hot migration to ACK managed Pro; do not choose Dedicated as a standard greenfield option.

**ACK Serverless:** starting **17/02/2025**, accounts that have never created an ACK Serverless cluster cannot use the interface to create a new cluster. Accounts with prior usage history may continue operating and creating within supported quotas. New customers should consider **ACS clusters** or **serverless compute inside ACK managed Pro**.

These are **availability constraints**, not just cost observations. Re-verify product creation eligibility, Region, and announcement docs immediately before starting a project.

## 4. Overall Comparison Table for Architects

| Criterion | ACK managed Basic | ACK managed Pro | ACK Pro Auto Mode | ACS cluster | ACK Edge |
| --- | --- | --- | --- | --- | --- |
| Control plane | Managed by Alibaba Cloud | Managed by Alibaba Cloud | Managed by Alibaba Cloud | Managed by ACS | Cloud-managed plus edge-specific capabilities |
| Worker node operations | Customer manages ECS nodes | Customer manages or uses managed node pool capabilities | Automates node lifecycle per policy | **No ECS node operations** | Cloud nodes/edge nodes by location and policy |
| Control plane SLA/HA | Basic level, not equivalent to Pro | Enterprise/elevated SLA | Based on Pro and Auto Mode | Per ACS product commitment | Per Edge Pro/Basic edition |
| Custom host/DaemonSet | Usable per node and permissions | Usable per node and permissions | DaemonSet supported; immutable host OS has constraints | **Does not support DaemonSet/hostPath/hostNetwork/privileged containers** | Depends on node type, Edge version, and topology |
| Scaling | Pods and ECS nodes per configuration | HPA, node pool autoscaling, and optional serverless extension | Intelligent managed node pool auto-scales | Serverless pod scaling, no node scaling needed | Depends on cloud/edge pools and connectivity |
| Suitable workloads | Labs, small tests | Production microservices, stateful, AI, and general platforms | Standardized Production microservices | Flexible batch/online, minimal node O&M | Low-latency edge, IoT, hybrid factory |
| Primary costs | Cloud resources | Cluster management fee + cloud resources | Pro fee + resources; Auto Mode charges no separate feature fee | Per Pod resources and supporting cloud services | Per Edge edition + node/network/cloud resources |
| Operational complexity | Low–medium | Medium–high | Lower for nodes, still operate app/security | Low at host layer, still govern workloads | High due to distributed infrastructure and edge links |

This is a **design tendency matrix**, not a complete feature table. Pricing, quotas, node families, networking, GPU, security capabilities, and supported regions depend on edition/Region/time.

### 4.1. Why Not Pick One Solution for Every System?

ACK Pro on ECS node pools fits platforms with many services, steady baseline load, and needs for node control or specialized add-ons. ACS fits rapidly changing loads and pay-per-pod preferences, though workloads requiring DaemonSet or hostNetwork may not run the same way. Edge solves **geography/latency/disconnection** requirements—it is not a way to "buy cheaper Kubernetes."

## 5. Decision Tree: Start from the Workload

```mermaid
flowchart TD
    A["Containerized workload"] --> B{"Compute located at factory / edge / on-prem?"}
    B -->|Yes| E{"Need cloud–edge Kubernetes operations and offline autonomy?"}
    E -->|Yes| EDGE["ACK Edge"]
    E -->|No| H["Review on-prem infra; if multiple clusters, use ACK One governance"]
    B -->|No| C{"Need Kubernetes APIs/Service/Deployment/Job?"}
    C -->|No| X["Direct ECI or Function Compute (outside ACK cluster scope)"]
    C -->|Yes| D{"Prefer not to manage worker nodes?"}
    D -->|Yes| ACS["ACS cluster\nor serverless compute in ACK Pro"]
    D -->|No| P{"Does Production need elevated SLA/scale/security?"}
    P -->|Yes| PRO["ACK managed Pro"]
    P -->|No| BASIC["ACK managed Basic for small lab/test"]
    PRO --> AM{"Want automated node management and Auto Mode-compatible apps?"}
    AM -->|Yes| AUTO["ACK Pro + Auto Mode"]
    AM -->|No| NODE["ACK Pro + ECS node pools"]
```

**Read the diagram in order:** determine where the workload runs, whether Kubernetes is needed, and then choose operational responsibility and node characteristics. If the organization needs to aggregate multiple clusters across multiple clouds into one console, consider **ACK One alongside** execution clusters—do not replace ACS/ACK Pro with ACK One expecting it to supply compute automatically.

## 6. When to Choose ACK Managed Pro with ECS Node Pools?

### 6.1. Suitable for Enterprise Application Platforms

An Orders platform has many always-on APIs and workers, requiring service mesh, security tools, deep observability, node pool customization, ECS instance family selection, and multi-AZ deployment. **ACK managed Pro** is suitable when:

- There is an SRE/Platform team managing nodes and networking.
- Baseline load is steady and high enough to utilize ECS node pools well.
- Add-ons, DaemonSets, logging agents, or host features unsupported by serverless Pods are required.
- Specialized GPU/instance types, throughput, and specific placement are needed.
- Security policies and Production SLOs require control plane SLA, cluster scaling, and advanced monitoring.

Alibaba Cloud operates the **control plane**, while the customer remains responsible for **worker nodes/node pools**, OS or node configuration per chosen model, Kubernetes RBAC, workloads, image security, ingress, storage, backups, and RDS.

### 6.2. Example ACK Pro Architecture

```mermaid
flowchart TB
    U["Users"] --> DNS["Alibaba Cloud DNS"]
    DNS --> ALB["ALB Ingress / HTTPS"]
    subgraph R["Region R — ACK managed Pro"]
      CP["Managed control plane"]
      subgraph ZA["AZ A"]
        NA["ECS node pool A"]
        PA["Orders API Pods"]
        NA --> PA
      end
      subgraph ZB["AZ B"]
        NB["ECS node pool B"]
        PB["Orders API Pods"]
        NB --> PB
      end
      CP -. "Kubernetes reconciliation" .-> NA
      CP -. "Kubernetes reconciliation" .-> NB
      ALB --> PA
      ALB --> PB
    end
    PA --> DB["RDS HA / OSS / NAS"]
    PB --> DB
```

The diagram depicts the **target design**. ALB Ingress, Pods across two AZs, network permissions, health checks, database HA, and the ingress controller must actually be deployed; they do not appear automatically just by selecting Pro edition.

### 6.3. Pro Does Not Mean HA for Every Application

A Pro cluster with a control plane SLA can still lose service if all Pods are scheduled into **one AZ**, have too few replicas, depend on a single-AZ database, or run out of subnet IPs. Combine node pools across multiple AZs, Pod topology spread/anti-affinity, PDBs, readiness/liveness probes, autoscaling, and dependency HA.

### 6.4. Considering Reserved Control Plane

ACK managed Pro also offers reserved control plane tiers such as Pro XL/2XL/4XL per documentation. This is an option when predictable API/control plane capacity is needed at large scale, not a resource to buy by default for every microservice. Evaluate node/pod counts, API frequency, and quotas, and test orchestration load before choosing.

## 7. When Is ACK Managed Basic Sufficient?

**ACK managed Basic** is an option for experimentation, education, or small workloads with low requirements for enterprise features and Pro-level commitments. It can be used when a team wants to learn Kubernetes with ECS nodes, deploy a few Deployments, and explore networking/volumes.

**Do not choose Basic for Production with high SLA requirements** just because there is no Pro cluster management fee. According to 2026 ACK classification docs, Basic has smaller scale limits than Pro (e.g., default node limits) and cannot simply raise quotas like Pro in all cases.

If a lab grows into Production, plan a **hot migration Basic → Pro** per supported features, checking versions, add-ons, APIs, and costs before switching. Do not assume changing editions is zero-disruption in every configuration; always follow the migration guide and verify workloads after the change.

## 8. ACK Managed Pro Auto Mode: Less Node Ops, Still Kubernetes-Compatible

**Auto Mode** is a feature **available only on ACK managed Pro**. When enabled, Alibaba Cloud manages the control plane and core components while automating the node pool lifecycle: choosing suitable machine types, scaling out/in, upgrading OS/software, and applying certain patches per policy.

### 8.1. Key Differences

| Aspect | Traditional ACK Pro node pools | ACK Pro Auto Mode |
| --- | --- | --- |
| Instance type selection | Platform team actively picks specific types | System recommends/selects within policy scope, still configurable |
| Node scaling | User designs scaling/autoscaling policies | Intelligent managed pool scales automatically on demand |
| Patch/OS lifecycle | User manages nodes via pool features | ACK manages many OS/node O&M tasks |
| Host filesystem | Per node pool OS and permissions | **ContainerOS immutable root filesystem**, limited customization |
| DaemonSet | Per node capabilities | Auto Mode supports DaemonSets |
| Local persistent data | Still requires careful design | **Do not rely on hostPath or node-local state** as nodes may be replaced |
| Fees | Pro cluster fee + ECS/cloud resources | Pro fee + cloud resources; enabling Auto Mode adds no separate feature fee |

Auto Mode fits standardized microservices, stateless workloads, and teams wanting to reduce patching/rebooting/node management tasks. However, workloads needing kernel module tweaks, SSH access to hosts for config changes, fixed local disks, specialized instance types, or OSes incompatible with ContainerOS must be carefully evaluated before enabling.

### 8.2. Remaining Shared Responsibilities

Alibaba Cloud automating nodes **does not take over writing readiness probes**, designing application retries, backing up databases, configuring RAM/RBAC, or deciding data access permissions. To avoid errors when nodes are drained for maintenance, applications must have multiple replicas, `preStop`, `terminationGracePeriodSeconds`, `PodDisruptionBudget`, and persistent data stored off-node.

An Auto Mode node pool can auto-scale within limits; check **max node thresholds**, ECS quotas, allowed instance types, vSwitch IPs, and cost alerts. Do not treat automation as infinite capacity.

## 9. ACS Cluster: Serverless Kubernetes for New Projects

**Container Compute Service (ACS)** is Alibaba Cloud's Kubernetes-compliant serverless product, introduced as the evolution of ACK Serverless. ACS manages the control plane and Pod compute capacity: users deploy Deployments, Jobs, CronJobs, or StatefulSets per supported features **without creating ECS node pools themselves**.

### 9.1. When Is It Suitable?

- Batch Jobs/ETL/CI with widely fluctuating Pod counts.
- APIs/workers with long low-traffic periods aiming to cut idle capacity and node O&M.
- Small teams wanting `kubectl`, Helm, HPA, PVC, and Service/Ingress without enough staff to operate ECS nodes.
- Stateless workloads or persistent volumes with appropriate, tested storage integrations.

ACS supports **compute classes** and QoS classes for CPU/GPU depending on availability and Region; some GPU capabilities may be in preview/invite-only. Check Pod types, quotas, and pricing before selecting for AI inference or large batch jobs.

### 9.2. Architectural Limitations to Verify

According to 2026 ACS documentation, ACS clusters **do not support**:

- **DaemonSet**.
- `hostPath` and `hostNetwork` in Pod manifests.
- **Privileged containers**.
- **NodePort Services** and session affinity per product limitations.

Therefore, a system requiring agents installed via DaemonSet, arbitrary host filesystem usage, or privileged system access cannot be lifted-and-shifted as-is to ACS. Replace them with sidecars, built-in log collection, CSI volumes, or move that workload onto ACK Pro with ECS node pools when appropriate.

**A cluster without self-managed nodes still requires governance:** RAM/RBAC, NetworkPolicy per supported CNI, OSS/RDS permissions, secrets, container images, requests/limits, Pod health, costs/quotas, logging, and backups remain the user's responsibility.

### 9.3. ACS Cost

ACS uses a pay-for-allocated-Pod-resources model (vCPU, memory, GPU/compute class, and duration) per product policy; there is no **ACS cluster management fee** in 2026 product documentation. Traditional ECS node pools incur node fees from the moment machines run, even when containers do not fully utilize resources.

However, **serverless is not cheaper by default**: with steady baseline loads and well-utilized nodes, ACK Pro + ECS node pools can be cost-effective. You must add ALB/EIP, OSS/NAS, RDS, logs, cross-AZ traffic, and management fees for the respective model.

## 10. ACK Serverless and ACK Dedicated: Managing Existing Systems

### 10.1. Legacy ACK Serverless

ACK Serverless clusters (also seen as ASK in older docs) previously allowed running Kubernetes Pods without self-managing worker nodes. Starting **17/02/2025**, new accounts that have never created ACK Serverless cannot create new clusters; existing users can continue within quotas.

If an organization currently uses it:

1. Check Basic/Pro edition, current workloads, networking, and supported add-ons.
2. Classify Pods incompatible with serverless restrictions (such as DaemonSet, hostPath).
3. Evaluate ACS for building new clusters or ACK Pro with serverless compute/node pools.
4. Plan migration, images/versions, DNS/Ingress, PV data, RAM, and rollback.
5. Do not decommission the old cluster until applications and data run stably at the destination.

### 10.2. Legacy ACK Dedicated

ACK Dedicated requires customers to self-manage the control plane (master/etcd) and worker nodes, consuming more operational effort than ACK managed. **New creation is discontinued under policy after 21/08/2024** except in published cases. For existing Dedicated clusters, check **hot migration to ACK managed Pro**, back up configurations, and evaluate versions, control plane capacity, and applications.

Do not shortlist Dedicated for a greenfield project simply to get high control; check whether those customization needs can be met via ACK Pro node pools, ACS, CloudBox, or supported specialized products.

## 11. ACK Edge: When Workloads Must Operate Near Devices and Factories

**ACK Edge** is managed Kubernetes combining cloud and edge. A cluster has a cloud-hosted control plane connecting **cloud node pools** and **edge node pools** to run workloads at IDCs, gateways, or locations near devices. The main goals are lowering latency, leveraging local data, and keeping edge apps running when cloud links are weak or disconnected.

```mermaid
flowchart LR
    CP["ACK Edge control plane (cloud)"] --> CN["Cloud node pool (ECS)"]
    CP --> EN1["Edge node pool: Factory A"]
    CP --> EN2["Edge node pool: Factory B"]
    EN1 --> IOT1["Sensors / cameras A"]
    EN2 --> IOT2["Sensors / cameras B"]
    CN --> DATA["Cloud analytics / OSS / RDS"]
```

**Suitable examples:**

- Factories needing on-site image analysis for responses within tens of milliseconds.
- Warehouses/retail chains with edge gateways and unstable Internet links.
- Video or IoT systems needing local processing, sending only aggregated data to the cloud.
- Enterprises wanting to manage both edge nodes and cloud nodes through Kubernetes APIs.

### 11.1. Designing Edge Failure Domains

Many edge sites lack uniform network/power quality and hardware standards. You must design for:

- **Edge autonomy:** workloads continue running during temporary loss of control plane connectivity per product capabilities; do not assume all admin operations work offline.
- **Edge unit/node pool:** configure applications and traffic per site; avoid one factory receiving another factory's requests when inter-site links drop.
- **Network modes:** may connect via public/private networks, VPN, or dedicated lines depending on topology; manage certificates and access control.
- **Data reconciliation:** implement local buffering/checkpoints, sync events when cloud reconnects, and handle duplicate events and event ordering.
- **Heterogeneous hardware:** compatible CPU architectures, GPU/drivers, OS, storage, and Kubernetes versions.

Edge docs also distinguish **Pro and Basic** in scale/SLA and features. ACK Edge is not "ACK Pro extended across AZs for free"; Edge has its own constraints on networking, Ingress, autoscaling, and certain security add-ons.

## 12. ACK One: Multi-Cluster and Hybrid Governance, Not a Worker Pool

**Distributed Cloud Container Platform for Kubernetes (ACK One)** manages multiple Kubernetes clusters across Alibaba Cloud, IDCs, and third-party clouds. Primary forms:

| ACK One model | Target | Example |
| --- | --- | --- |
| **Registered clusters** | Attach an existing Kubernetes cluster to ACK governance | Platform team manages on-prem and Alibaba Cloud clusters |
| **Multi-cluster Fleet** | Coordinate app distribution, monitoring, and traffic across clusters | Production running in two Regions, centralized release policy |
| **Distributed Argo workflow clusters** | Run Kubernetes workflows per service capabilities | Data engineering distributes multiple dependent jobs |

For example, an organization already has two ACK Pro clusters in two Regions and one on-prem Kubernetes cluster. To govern apps and policies centrally, **ACK One adds the orchestration layer**, while each cluster remains responsible for its own worker capacity, networking, storage, and workloads.

**Do not misunderstand:** a registered cluster does not mean all ACK features or SLB run on every non-Alibaba Cloud cluster. You must verify agent/network/plugin capabilities and limits of each registered cluster model.

## 13. Choosing Pod-Level Compute in ACK Pro: ECS, Virtual Node, or Hybrid?

The solution can be **a single ACK Pro cluster with multiple resource types**, rather than creating a separate cluster for every workload type.

### 13.1. ECS Node Pool

- Use appropriate ECS instance types: general-purpose, compute-optimized, memory-optimized, GPU depending on Region.
- Supports DaemonSets, host-level tooling, and disk/network features per supported permissions/node configurations.
- Cost-effective for steady loads if bin-packing and autoscaling are optimized.
- Platform team still manages node lifecycle, container runtime, upgrades/patches, and quotas per node pool type.

### 13.2. Serverless/Virtual Compute in ACK Pro

- Can leverage integrated **virtual node** and serverless compute mechanisms per ACK capabilities and version (ECI/ACS compute).
- Fits traffic spikes or Jobs/CI needing burst capacity without keeping ECS nodes scaled out at all times.
- Differences in Pod scheduling, storage, networking, security contexts, pod-to-node interaction, and billing must be checked against the actual adapter/service.
- **Not identical** in all Kubernetes features to ECS worker nodes, especially DaemonSets/hostPath and privileged access.

### 13.3. Hybrid Model Within One Cluster

Example of an e-commerce platform:

```text
ACK managed Pro
   |
   +-- ECS node pool "web-stable" -> Orders API / auth (24/7)
   |
   +-- ECS node pool "data-stateful" -> cache/workers requiring node features
   |
   +-- Serverless virtual capacity -> batch reports / CI burst
```

This topology is **illustrative**; you must verify concurrent support for ECI/ACS virtual compute with your specific cluster and Kubernetes version, quotas, selectors/taints/tolerations, and costs. When a feature is unsupported, run batch on a separate ACS cluster and coordinate via queues/APIs.

## 14. Workload Matrix: Choices for Typical Scenarios

| Workload | Key characteristics | Reasonable starting point | Why |
| --- | --- | --- | --- |
| 24/7 Production REST microservices | Relatively steady traffic, HA/observability needed | ACK managed Pro + ECS node pools | Supports Kubernetes add-ons and optimizes node utilization |
| REST microservices with small ops team | Stateless, standardized, minimal host customization | ACK Pro Auto Mode or ACS | Reduces patching/node O&M |
| Bursty CSV/report batch | Scheduled, no long-lived local state | ACS Jobs/CronJobs or serverless in ACK Pro | Avoids keeping many idle ECS nodes |
| Kubernetes learning lab | Small, low load, no Production SLA needed | ACK managed Basic | Sufficient to learn Service/Deployment/Ingress/PVC with controlled cost |
| Workload needing hostPath/DaemonSet | Host agents, logging/observability, or system integration | ACK Pro with ECS nodes or Auto Mode if compatible | ACS does not support these host-level patterns |
| GPU AI inference/training | GPUs/drivers, large data, specialized scheduling | ACK Pro GPU pools, ACS GPU per support, or ACK Lingjun | Must evaluate GPU instances, data, and quotas |
| Factory IoT with possible disconnects | Low latency, local data, heterogeneous edge nodes | ACK Edge | Edge autonomy and cloud–edge management |
| Multiple multi-Region/cloud clusters | Central policy, fleet rollout, cross-cluster visibility | Appropriate clusters + ACK One | ACK One governs; does not replace execution clusters |
| Ultra-simple app not needing Kubernetes | Single standalone container/process | Direct ECI or Function Compute | Avoids unnecessary Kubernetes cost and complexity |

**Lesson:** the right model is the one that satisfies the **hardest requirement of the workload** at an acceptable total cost and operational burden—not necessarily the model offering the most features.

## 15. Designing Networking and Storage Before Creating a Cluster

The cluster model is only part of the picture; VPC/CNI and storage choices can be hard to change after creation.

### 15.1. VPC, vSwitch, Pod CIDR, and Service CIDR

Example for an ACK Pro cluster in a Region supporting two AZs:

```text
VPC:                    10.42.0.0/16
AZ A - worker vSwitch:  10.42.0.0/24
AZ B - worker vSwitch:  10.42.1.0/24
AZ A - ingress:         10.42.20.0/24
AZ B - ingress:         10.42.21.0/24

Pod network:            per selected CNI and approved CIDR range
Kubernetes Service CIDR: non-overlapping with VPC, on-prem, and Pod CIDR
```

These subnets are examples only. With **Terway** (ENI/VPC networking) vs. **Flannel** (overlay/routing per capability), Pod IP allocation, security policies, IP capacity, and route limits differ. Do not blindly apply one Pod CIDR across every CNI type, and do not let Pod/Service CIDRs overlap with hybrid networks.

**Pre-selection checklist:** Do Pods need VPC IPs or overlay? Will NetworkPolicy or high-throughput workloads be used? How many IPs/ENIs does each node/pod need? Is there CEN/IDC connectivity? CNI, VPC, or Service CIDR can be very difficult to change after cluster creation.

### 15.2. Ingress and DNS

For REST APIs, a common path is `orders.example.com` → DNS → **ALB Ingress** → Kubernetes Service → Pods. Health checks, TLS, certificates, Security Groups, and backend orchestration need separate configuration. For edge, ingress topology can differ because apps need local traffic at each site.

### 15.3. Stateful Workloads

| Need | Common choice | Analysis |
| --- | --- | --- |
| Small app config | ConfigMap/Secret per Kubernetes policy | Secrets must have proper access control and encryption |
| Stateful app needing block disk | EBS/cloud disk via CSI | AZ placement, PVC binding, and snapshots |
| Multiple Pods reading shared files | NAS via CSI | NFS permissions, performance, and data access |
| Images, documents, report outputs | OSS via API/SDK | IAM, lifecycle, and object semantics |
| Transactional database | Appropriate RDS/PolarDB | Decouple DB lifecycle from Pods to reduce burden |

**Do not default to hostPath for critical data.** Nodes can be scaled in or replaced; in ACS/ACK Serverless, hostPath may not even be supported. Use PVCs or durable data services matching RPO/RTO requirements.

## 16. High Availability, Scaling, and Cluster Changes

### 16.1. Do Not Equate Cluster HA with App HA

An ACK Pro cluster with a managed control plane and SLA can still fail to serve requests if there is only one Pod, one AZ, or a single-point-of-failure database. A Production Deployment needs:

- Replicas across **at least two AZs** when workload/Region allows.
- `readinessProbe` so traffic only reaches ready Pods; `livenessProbe` for process states requiring restart.
- `topologySpreadConstraints` or anti-affinity so replicas are not packed onto one node/AZ.
- `PodDisruptionBudget` to protect healthy Pod counts during **voluntary disruption**, not as fault tolerance for every outage.
- Graceful shutdown, `preStop`, connection draining, and application retries.
- Node pools with spare capacity, quotas, and IPs so the scheduler has room to place replacement Pods.
- HA/backups for RDS, OSS/NAS, and other stateful components.

### 16.2. HPA Differs from Cluster Autoscaling

```text
Traffic increases
   |
HPA increases Pod replicas
   |
Pods Pending due to insufficient resources?
   |
Node autoscaling / Auto Mode / ACS capacity provisions more compute
   |
Pods Ready and receiving traffic
```

HPA scales **Pod count**; node autoscaling scales **worker capacity** on clusters with ECS nodes. ACS does not require manual ECS node provisioning, yet still has Pod compute quotas/limits. Design metrics, startup time, quotas, and RDS pressure to avoid "aggressive API scaling exhausting DB connections."

### 16.3. Upgrade Strategy

| Change target | Responsibility in ACK Pro | Responsibility in Auto Mode/ACS |
| --- | --- | --- |
| Kubernetes version / control plane | Alibaba Cloud assists management; user selects window and verifies compatibility | More automated tasks, still need to monitor applications |
| Node OS/worker pool | Team manages upgrades/rolling node replacement | Auto Mode manages many node tasks; ACS has no ECS node pools to manage |
| App image | Application team deploys and rolls back | Application team deploys and rolls back |
| DB schema/volume data | Application/data team | Application/data team |
| Add-on/CNI/Ingress | Check edition, version, changes, and permissions | Some managed add-ons, still shared responsibility |

Do not apply incompatible upgrades to Production without testing in Staging and having a rollback plan. Managed cluster O&M does not mean applications are unaffected when Pods are evicted/drained.

## 17. Security, RBAC, and the Responsibility Model

### 17.1. Separating Cloud Permissions and Kubernetes Permissions

- **RAM** governs which users/roles can create, delete, view, and modify Alibaba Cloud resources such as ACK, ECS, VPC, ALB, and OSS.
- **Kubernetes RBAC** governs who can create Pods, Deployments, Services, and Secrets inside a namespace/cluster.
- **ServiceAccount/Workload Identity** and supported Pod authorization mechanisms let Pods access OSS/RDS/APIs without embedding long-lived AccessKeys.
- **NetworkPolicy, Security Group, and CNI** govern Pod–Pod, Pod–VPC, and VPC–Internet paths per supported features.
- **Image registry/ACR security** protects images, provenance, scanning, and pull permissions.

Creating a managed cluster does not automatically configure least-privilege roles per workload. Separate permissions for Platform/SRE, developers, CI/CD, security audit, and application runtimes.

### 17.2. Scenarios That Must Be Rejected or Re-Evaluated

1. The application requires privileged Pods/hostNetwork, yet the architect selects ACS without checking limitations.
2. Pods read OSS using hardcoded AccessKeys in environment variables or images.
3. Production secrets are placed in plaintext ConfigMaps and shared broadly via RBAC.
4. The Kubernetes API endpoint is exposed to the Internet without ACLs/trusted sources.
5. Every namespace shares a single runtime account with `oss:*` or RDS admin permissions.
6. Audit/logs/alerts are not enabled and no team owns container image updates.

The fix is choosing the right runtime model, enforcing least privilege, securing image sources, and recording administrative activity—not solving issues by granting top-level permissions to every account.

## 18. FinOps: Comparing Total Cost Instead of Cluster Fee

### 18.1. Commonly Overlooked Line Items

| Model | Primary fee | Accompanying fees |
| --- | --- | --- |
| ACK managed Basic | No Basic cluster management fee under current pricing; ECS/cloud resources | ECS nodes, disks, ALB, EIP, traffic, SLS/Prometheus, storage |
| ACK managed Pro | **Cluster management fee** + ECS/cloud resources | Add-ons/monitoring/network/storage, backups, and O&M labor |
| ACK Pro Auto Mode | Pro fee + cloud resources; **no separate Auto Mode activation fee** | Scaled node resources, storage/ALB, and logging |
| ACS cluster | No cluster management fee per current ACS docs; billed for Pod compute | Networking, ALB, NAS/EBS/OSS, logs, volumes/data |
| ACK Edge | Per edition and supporting services | Edge hardware, leased lines/VPN/Internet, local storage, onsite ops |
| ACK One | Many governance features have no standalone fee; underlying clusters/workflows/cloud resources may incur fees | Backups/snapshots, cross-region traffic, monitoring, integrations |

Exact pricing varies by Region, edition, commitment, and time. For ACK Pro, June 2026 docs state an **hourly cluster management fee** alongside other resources; do not use one fixed USD figure across all Regions. For ACS, check compute classes, QoS, and GPU availability. EIP/NAT, cross-zone/inter-region traffic, NAS/OSS, backups, and ACR can make up the bulk of the bill.

### 18.2. Comparing by Load Profile

Suppose workloads consist of:

```text
Orders API: 8 Pods running 24/7, steady baseline load
Reports:    0-100 Jobs appearing a few hours/day
CI tests:   bursty load on every merge
```

Option A: use ACK Pro with ECS node pools for the API, while bursting Jobs via serverless capacity if integrated. Option B: run all Pods on ACS. **You cannot pick the cheaper option by Pod count alone**: measure requests/limits, actual CPU/memory, runtime duration, ECS bin-packing efficiency, startup overhead, storage/network, and operational costs.

Reference infrastructure cost models:

```text
ACK Pro + ECS:
  cluster_management_hours × unit_price
  + sum(ECS_node_hours × instance_price)
  + disks + ALB/EIP + network + logs + data services

ACS:
  sum(Pod_allocated_resources × billable_duration × relevant_unit_prices)
  + ALB/EIP + network + logs + data services

ACK Edge:
  ACK Edge edition fees + edge/cloud compute
  + network links + onsite operations + data services
```

Factor in **operational value**: SRE time patching nodes, incident handling time, DR drills, and security. Use tagging, cost allocation, spend alerts, and measured runtimes to decide.

## 19. Three Reference Architectures for Three Different Needs

### 19.1. Multi-AZ E-Commerce Platform

**Requirements:** REST APIs, authentication, Orders, Payment, multiple always-on microservices, Production SLA, RDS/OSS connectivity.

**Choice:** ACK managed Pro; use multi-AZ ECS node pools when custom instrumentation and high baseline load are needed, or consider Auto Mode if apps are compatible with immutable node hosts. ALB Ingress as HTTPS entry point, RDS HA and OSS/NAS for data.

**Acceptance criteria:** each service has readiness probes, replicas across two AZs, recovery capability when a node fails; RBAC does not grant admin by default; alerts configured for 5xx/p95/RDS connections and backups.

### 19.2. Event-Driven Batch ETL

**Requirements:** Job counts vary from near 0 to hundreds, no host access needed, data resides on OSS.

**Choice:** ACS cluster for Kubernetes Jobs/CronJobs, or serverless compute inside ACK Pro if the platform team already runs a Pro cluster. If Kubernetes is not needed, evaluate direct ECI or Function Compute.

**Acceptance criteria:** Jobs have idempotency/retries, quotas/concurrency limits, CPU/RAM bounds, durable logs, no outputs left in Pod filesystems, and benchmarked cold starts and bills with real data.

### 19.3. Factory with Unstable Network

**Requirements:** gateways ingest sensor data, on-site camera inference, occasional Internet drops, syncing summaries to cloud when network recovers.

**Choice:** ACK Edge with site-specific edge node pools; cloud node pool runs governance/aggregation services. Use local buffers and idempotent sync tooling.

**Acceptance criteria:** edge apps serve during defined disconnect windows, process events without duplication on reconnect, segment network/device responsibilities, alert on site health, and perform safe OTA/image rollouts.

## 20. Lab Exercise: Selecting a Cluster and Deploying Orders API

### 20.1. Scenario

A simulated enterprise has three teams:

- **Team A – Orders:** 6 API replicas running 24/7, requiring HTTPS, DB, and multi-AZ HA.
- **Team B – Reports:** 40–100 scheduled Jobs, each finishing after writing output to OSS.
- **Team C – Factory:** 10 gateways at a factory, must process locally when WAN drops.

A lab account may only allow creating one ACK managed Basic/Pro cluster or one ACS cluster. Without budget/quota, submit the **design document and manifests** without creating billable resources, clearly noting it was not tested on the cloud.

### 20.2. Design Tasks

1. Build a model selection table for A/B/C; explain why A can use ACK Pro, B uses ACS, and C uses ACK Edge.
2. Contrast ACK Pro Auto Mode vs. ACK Pro self-managed ECS nodes for A, especially if DaemonSet/hostPath is present.
3. Note the constraints **ACK Dedicated stopped new creation** and **ACK Serverless blocks new-user creation**; propose ACS as the alternative.
4. Design multi-AZ VPC/vSwitches, Pod/Service networking, ALB Ingress, RAM/RBAC, and RDS/OSS.
5. Build a budget covering cluster fees, node or Pod compute, ALB/EIP, storage, and logs.
6. Describe workload placement, scaling, and when PDBs or durable volumes are needed.
7. Provide a migration/rollback runbook if upgrading from Basic to Pro or migrating from legacy ACK Serverless to ACS.

### 20.3. Deployment YAML for ACK Pro or ACS (Per Support)

Sample Deployment for a simple REST API; container image and parameters are placeholders only, not existing artifacts:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/orders/api:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 20
            periodSeconds: 10
          terminationMessagePolicy: FallbackToLogsOnError
```

This is an **illustrative manifest**, omitting Namespace, Service, TLS, Ingress, real image, and credentials. Namespace `orders` must be created first. Running Pods require a real application image implementing `/ready`, `/health`, port 8080, and configured dependencies. Do not deploy using images from `.invalid` domains.

### 20.4. Service and PDB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

PDB protects healthy Pod counts during **voluntary disruptions** like node drains; it does not keep Pods up when an AZ fails abruptly. For multi-AZ ACK Pro, add `topologySpreadConstraints` to the Pod spec and verify node labels/capacity. For ACS, do not assume ECS-pool-style node/zone scheduling; use ACS-supported scheduling mechanisms.

### 20.5. Post-Deployment Verification Commands

```bash
# Connection must use kubeconfig/RBAC of an authorized lab cluster.
kubectl get nodes -o wide
kubectl get pods -n orders -o wide
kubectl get deploy,svc,pdb -n orders
kubectl describe deployment orders-api -n orders
kubectl get events -n orders --sort-by=.lastTimestamp
kubectl rollout status deployment/orders-api -n orders
```

On ACS, node visibility can differ from self-managed ECS nodes; do not conclude it failed to run simply because you do not see ECS nodes as in ACK Pro. On ACK Pro, combine `kubectl get nodes -L topology.kubernetes.io/zone` with node pool info in the console to verify placement.

### 20.6. Acceptance Matrix

| Test | Check | Expected result |
| --- | --- | --- |
| T01 | Model matrix for A/B/C | Justified by workload and 2026 product creation eligibility |
| T02 | Active cluster | Edition/Region/VPC and costs match design |
| T03 | Orders Deployment | 4 Pods Ready, appropriate logs and health probes |
| T04 | Pod placement check | Correct AZs and scheduling; do not assume automatic multi-AZ replication |
| T05 | Service and ALB Ingress per lab | HTTPS and requests reach healthy backends; do not expose Pods directly |
| T06 | Attempt hostPath/DaemonSet workload on ACS | Document/observe product limitation, select suitable alternative |
| T07 | Replace one Pod in lab | Replica recreated, application still meets criteria |
| T08 | Increase load/replicas | HPA/scaling works within quota; no IP or DB connection exhaustion |
| T09 | Report Job on ACS or equivalent design | Reaches terminal state, OSS output, and logs |
| T10 | Security | Developer user lacks permission to delete Production cluster/secrets |
| T11 | Cost review | Distinguishes cluster fee, ECS node hours, Pod compute, and cloud services |
| T12 | Cleanup/rollback | Delete lab in order, preserve backup data, and control spend |

**Deliverables:** decision table, topology diagram, current product constraints, test manifests, observed outputs, permissions, HA/scaling/rollback plans, and budget. Do not simulate AZ outages or delete real Production clusters; test only within approved lab scope.

## 21. Pre-Creation Checklist for Production Clusters

- [ ] Workload truly needs Kubernetes; otherwise consider direct ECI or Function Compute.
- [ ] Verified 2026 new-creation policies for ACK Dedicated and ACK Serverless.
- [ ] Selected managed Pro/Basic/ACS/Edge based on SLA, HA, workloads, and ops team.
- [ ] If using Auto Mode, verified immutable ContainerOS, DaemonSet, and host customization limits.
- [ ] If using ACS, verified DaemonSet, hostPath/hostNetwork, privileged, NodePort, session affinity, and GPU support.
- [ ] Planned Region, AZs, VPC, vSwitches, Pod/Service CIDR, Terway/Flannel, and IP/ENI quotas.
- [ ] Defined node pool/virtual compute strategy, instance families, storage, and workload placement.
- [ ] Designed RAM, RBAC, network security, workload identity, and registry/image scanning.
- [ ] Tested application ingress via Ingress/ALB, TLS, and health checks.
- [ ] Stored data on RDS/OSS/NAS/EBS per semantics, with backups and RPO/RTO.
- [ ] Provided sufficient capacity for node/AZ failures, readiness, replicas, topology spread, PDBs, and graceful shutdown.
- [ ] Configured monitoring/logs/auditing, SLO alerts, quotas, and budgets.
- [ ] Prepared upgrade/migration/rollback plans and tested compatibility before Production.
- [ ] Distinguished cluster management fees, ECS node/Pod compute fees, and all network/storage/auxiliary charges.

## 22. Official Alibaba Cloud Reference Materials

Official documentation used to review product options and status at the time of writing:

- [ACK — What is Container Service for Kubernetes?](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/what-is-ack) — managed Basic/Pro, legacy Dedicated, workloads, and related services.
- [ACK — ACK clusters comparison](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/ack-cluster-overview/) — cluster editions, scale, hot migration, and Auto Mode.
- [ACK — Product introduction](https://www.alibabacloud.com/help/en/ack/product-overview/product-introduction) — managed/Serverless/Edge/Lingjun catalog.
- [ACK — Auto Mode overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-mode-overview/) — managed nodes, immutable ContainerOS, limits, and shared responsibility.
- [ACK — Create an Auto Mode cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-ack-managed-clusters-in-auto-mode) — creation workflow, VPC, and multi-AZ requirements.
- [ACK — Managed cluster billing](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing) — cluster management fee and cloud resources.
- [ACK — ACK Serverless creation announcement](https://www.alibabacloud.com/help/en/ack/product-overview/product-change-announcement-on-deprecation-of-cluster-creation-interface-for-ack-serverless-clusters) — new account restriction effective 17/02/2025.
- [ACK — What is ACK Serverless](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/product-overview/ask-overview) — legacy service, migration direction, and Pod limitations.
- [ACS — Product overview](https://www.alibabacloud.com/help/en/cs/product-overview/product-introduction) — serverless Kubernetes, compute classes, billing, and limitations.
- [ACK Edge — What is ACK Edge?](https://www.alibabacloud.com/help/en/ack/ack-edge/product-overview/ack-edge-overview) — cloud–edge, offline capabilities, and workloads.
- [ACK Edge — Pro vs Basic](https://www.alibabacloud.com/help/en/ack/ack-edge/user-guide/cluster-management/) — scale, SLA, and features by edition.
- [ACK One — Product overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/product-overview/ack-one-overview) — registered clusters, Fleet, and workflows.
- [ACK — Quotas and limits](https://www.alibabacloud.com/help/en/ack/product-overview/limits) — VPC limits, cluster types, and quotas.

**Implementation note:** Workloads, CIDRs, images, configurations, and budgets in this lesson are illustrative. Product names, cluster creation policies, editions, Kubernetes features, pricing, and supported Regions are subject to change; check your account's documentation/quotas immediately before deployment. **Choosing the right cluster model is the outcome of workload requirements, operational capability, and real-world testing—not merely picking a service name in the Console.**
