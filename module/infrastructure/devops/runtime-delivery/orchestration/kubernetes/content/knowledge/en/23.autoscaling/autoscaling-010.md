# Node Autoscaling: Cluster Autoscaler or Karpenter by Platform

A Java service uses a **HorizontalPodAutoscaler (HPA)** that scales its Deployment from 3 to 12 replicas under heavy traffic. Yet the cluster has only two worker nodes; the scheduler places four new Pods, while the rest sit in **Pending** with **`FailedScheduling: Insufficient cpu`**. HPA did its job generating Pod demand, while the cluster **lacks node capacity** to satisfy that demand.

**Node autoscaling** addresses the next layer: evaluating unschedulable Pods against platform policies to **add suitable worker nodes**, and as demand drops, **consolidating or removing unneeded nodes** while respecting disruptions, storage, and cost. Two common implementations are **Cluster Autoscaler**, which resizes predefined node groups, and **Karpenter**, which provisions nodes dynamically around Pod requirements—though not every cluster supports or runs them identically.

This lesson belongs to the **Autoscaling** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It connects desired-state principles, scheduling, Pods/Deployments, networking, persistent storage, RBAC, HPA, and safe operations into a unified capacity-planning, observability, and troubleshooting workflow.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **HPA, VPA, and node autoscaling**, without assuming HPA provisions worker VMs itself.
- Trace the path from **Pod Pending/Unschedulable** through scale-up decisions to a new **Ready** node.
- Explain why **resource requests, allocatable capacity, DaemonSet overhead, max-pod limits, taints, affinity, topology, and PV constraints** govern whether the scheduler can use new nodes.
- Describe **Cluster Autoscaler (CA)** mechanics when expanding or shrinking provider-backed **node groups / Auto Scaling Groups / Managed Instance Groups**.
- Describe **Karpenter** entities—**NodePool, provider-specific NodeClass, and NodeClaim**—plus capacity selection, provisioning, consolidation, drift, and version-specific disruption controls.
- Compare both approaches across **node group management, instance-shape flexibility, platform boundaries, security, cost, and operations**.
- Understand **scale-from-zero**, scheduling simulation, machine boot lag, and cases where adding nodes still cannot fix Pending Pods.
- Explain why **PodDisruptionBudgets (PDBs), graceful termination, local storage, PVC topology, and single-writer workloads** constrain scale-down.
- Analyze how **HPA + node autoscaler + Cluster/Service routing** combine to shape latency during traffic spikes.
- Establish guardrails including **minimum capacity, NodePool/node group caps, disruption budgets, quotas, subnet/IP capacity, and cost controls**.
- Inspect authorized resources, events, and logs to verify scale-up/scale-down **without modifying cloud infrastructure on shared clusters**.
- Execute an observation-first lab—optionally bumping replicas slightly inside an approved namespace if an autoscaler exists—and restore clean desired state.
- Build runbooks for Pods Pending due to insufficient resources, new nodes failing Ready, stalled scale-down, and unexpected cost growth.

## 2. Three Autoscaling Layers: HPA, VPA, and Nodes

~~~mermaid
flowchart TD
    MET["CPU / memory / custom metrics / traffic"] --> HPA["HPA decides replicas"]
    HPA --> DEP["Deployment / StatefulSet scale target"]
    DEP --> POD["More Pods created"]
    POD --> SCH["Scheduler seeks eligible nodes"]
    SCH -->|Node has allocatable room| RUN["Pod Running & Ready"]
    SCH -->|No eligible node| PEND["Pod Pending / Unschedulable"]
    PEND --> NA["Node autoscaler evaluates capacity"]
    NA --> CLOUD["Provider / VM / node pool"]
    CLOUD --> READY["New node registers & Ready"]
    READY --> SCH
    VPA["VPA / request tuning"] --> POD
~~~

| Mechanism | What It Changes | Primary Signal | What It Does Not Do Alone |
| --- | --- | --- | --- |
| **HPA** | Replica count on scale-capable workloads | CPU/memory utilization, custom/external metrics per config | Does not create EC2 VMs, GCE VMs, or worker nodes |
| **VPA** | Recommends/adjusts container CPU/memory requests per policy/mode | Usage history and resource telemetry | Does not create nodes; update modes may need restarts or supported in-place resize |
| **Cluster Autoscaler** | Size of compatible node groups | Unschedulable Pods, fit against node templates, scale-down eligibility | Does not edit app code or Pod requests |
| **Karpenter** | Node capacity via provider provisioning objects | Unschedulable Pod demand + NodePool requirements | Does not guarantee identical behavior across all providers/instances/CRDs |
| **Cloud-managed node automation** | Node capacity per cloud platform service | Provider/service specific | Cannot assume it behaves identically to self-managed CA or Karpenter |

**A Pod Pending due to insufficient CPU** does not mean HPA failed. HPA properly increased replicas, and now the node autoscaler decides whether compatible nodes can be added.

### 2.1. Different Questions at Each Control Loop

- **HPA:** How many **Pods** does the app need to handle load?
- **Scheduler:** Does this Pod **fit and satisfy rules** on existing nodes?
- **Node autoscaler:** **Which nodes and how much capacity** should be provisioned within policy bounds so Pods schedule?
- **Kubelet/CSI/CNI:** Is the new node ready for **Pod networking, image pulls, and storage mounts**?
- **Readiness/Service:** Can new Pods actually serve requests yet?

Adding node capacity unlocks scheduling; it is not proof the app is Ready or traffic is balanced properly.

### 2.2. Node Autoscaling Is Not a Node CPU Utilization Alarm

Seeing a node at 95% CPU on a dashboard does not guarantee the node autoscaler adds nodes. Many implementations trigger primarily on **unschedulable Pods** and **resource requests**; if every Pod fits by requests, no new node is triggered despite high runtime CPU.

Conversely, a node showing low runtime CPU yet blocking a Pod asking for 4 cores because no node has 4 cores of **free allocatable CPU** still triggers scale-up demand.

Always inspect **requests and `FailedScheduling` events** rather than looking solely at `kubectl top nodes`.

## 3. Scheduler Evaluates Requests, Allocatable Capacity, and Constraints

Suppose a node has:

~~~text
Capacity:    4 CPU, 8 GiB RAM
Allocatable: 3.7 CPU, 7.2 GiB RAM
Reserved by existing Pod requests: 3.3 CPU, 6.8 GiB RAM
Remaining schedulable by requests: ~0.4 CPU, ~0.4 GiB
~~~

A Pod requesting:

~~~yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

cannot schedule onto this node because **500m > 400m available CPU** and memory requests also exceed remaining headroom. In CPU math, **500m = 0.5 core**. These figures are illustrative; actual allocatable accounting comes from the API and scheduler.

### 3.1. Requests Form the Scheduling Contract

- **`requests.cpu` and `requests.memory`** drive Pod placement.
- **`limits`** constrain runtime execution (throttling/OOM semantics) rather than replacing requests during scheduling.
- If requests are omitted, QoS/policies or LimitRanges may inject defaults—never assume requests equal zero merely from pre-admission YAML.
- **Init containers** and **Pod overhead** contribute to effective resource requests.
- **DaemonSet Pods** occupy capacity on every new node; controllers must include that overhead to predict Pod fit accurately.
- **`kubeReserved`/`systemReserved`**, kubelet/runtime headroom, and max-pod limits make **node allocatable smaller than raw hardware**.
- GPUs, ephemeral storage, extended resources, or strict topology rules can constrain scheduling ahead of CPU/memory.

### 3.2. Adding Nodes Does Not Resolve Every Pending Cause

| Scheduler Blocker | Solved by Adding Nodes? | Condition |
| --- | --- | --- |
| **Insufficient cpu/memory** | Yes | New node/instance provides enough allocatable after DaemonSets and overhead |
| **Too many pods** | Yes | New node supplies spare Pod slots and CNI IPs |
| **Mismatched nodeSelector** | Only if new nodes carry matching labels | Node group/template/NodePool requirements align |
| **Untolerated taint** | Only if new nodes omit that taint or Pod adds a toleration | Never strip security taints carelessly |
| **PV node affinity conflict** | Only if new nodes spin up in allowed PV topology | Zonal/local storage must match |
| **Unsatisfiable Pod affinity/anti-affinity** | Maybe | Depends on existing Pod distribution, labels, and topology |
| **Pending PVC from provisioner/storage quota** | Not by adding compute nodes alone | Requires healthy storage provisioning/backend |
| **`ImagePullBackOff`** | No | Pod already scheduled; fix registry/auth/network |
| **`FailedMount`/CSI attach failure** | Not necessarily | Fix storage plugin, zone alignment, or Multi-Attach |
| **App crashes or fails readiness** | No | Fix app, config, dependencies, or probes |
| **Namespace `ResourceQuota`** | No | API blocks Pod creation outright before scheduling |
| **Pod requests disallowed instance family** | Not until policy permits | Check limits, instance shapes, arch, zones, quotas |
| **No matching cloud capacity available** | Not immediately | Provider stock, quotas, spot/capacity-type constraints |

**Node autoscalers help only when the platform can validly create a compatible node.** Never turn on unbounded scaling to paper over a broken selector or cross-zone PVC.

### 3.3. Inspecting Requests at the Right Layer

~~~bash
kubectl -n staging get pods -o wide
kubectl -n staging describe pod <pending-pod>
kubectl -n staging get pod <pending-pod> -o yaml
kubectl describe node <candidate-node>
kubectl top nodes
kubectl top pods -n staging
~~~

**`kubectl top`** relies on the metrics pipeline (usually metrics-server) for runtime observation, never replacing **Pod requests vs. Node Allocatable**. When `top` shows low CPU while Pods sit Pending on requests, trust scheduling events and request math first.

## 4. Components Involved in Node Autoscaling

New nodes never materialize purely from a Kubernetes Deployment manifest. They require **machine-provisioning integrations**, cloud APIs, identity/quotas/networking, and node bootstrapping.

~~~mermaid
flowchart LR
    P["Pending Pod"] --> C["Node autoscaling controller"]
    C --> POL["Capacity policy / limits"]
    POL --> PROV["Cloud / provider API"]
    PROV --> VM["VM / node instance"]
    VM --> BOOT["Bootstrap: OS, kubelet, CNI, CSI, DaemonSets"]
    BOOT --> NODE["Node object Ready"]
    NODE --> SCH["Scheduler places Pod"]
    SCH --> APP["Image pull + volume + readiness"]
~~~

### 4.1. Multi-Stage Response Latency

From Pod creation until traffic starts flowing:

1. HPA/workload controller creates the Pod.
2. Scheduler evaluates and marks it unschedulable if nothing fits.
3. Autoscaler spots demand and selects target capacity.
4. Cloud provider provisions the VM/instance.
5. Node boots, kubelet registers, and CNI/CSI/DaemonSets become ready.
6. Scheduler binds the Pod onto the new node.
7. Kubelet pulls images, mounts Secrets/ConfigMaps/PVCs, and starts containers.
8. Startup/readiness probes pass.
9. Service EndpointSlices update and dataplane sends traffic.

**Node creation time is only part of time-to-serving.** If sudden bursts cannot wait through cold starts, retain baseline nodes/headroom or pre-warm instead of relying solely on reactive scaling.

### 4.2. When Nodes Provision Yet Pods Still Do Not Run

A new node may join yet fail to become **Ready** or schedule Pods due to:

- Broken bootstrap user data.
- Kubelet unable to authenticate/join the API server.
- CNI unready or out of Pod IPs.
- CSI node plugin not running.
- Missing cloud IAM/instance-profile permissions.
- Node taints/labels differing from scheduler expectations.
- OS/CPU architecture mismatching image/container demands.
- Node disk/memory pressure or hitting Pod limits.

Never mark scaling successful merely when a cloud VM appears. Track **Node Ready**, **Pod scheduled**, **container Running**, and **readiness**.

## 5. Cluster Autoscaler: Resizing Node Groups

**Kubernetes Cluster Autoscaler (CA)** operates over predefined cloud-provider/integrated node groups. CA expands group size when unschedulable Pods **could** fit onto a new node matching that group's template, and shrinks node groups when safe consolidation opportunities arise.

~~~mermaid
flowchart LR
    P["Pending Pod"] --> CA["Cluster Autoscaler"]
    CA --> NG1["Node group A: general-purpose"]
    CA --> NG2["Node group B: memory-optimized"]
    CA --> NG3["Node group C: GPU"]
    NG1 --> N1["Group A template nodes"]
    NG2 --> N2["Group B template nodes"]
    NG3 --> N3["Group C template nodes"]
    N1 --> S["Scheduler"]
    N2 --> S
    N3 --> S
~~~

### 5.1. What Is a Node Group?

Depending on platform, a node group maps to:

- AWS EC2 Auto Scaling Groups or managed node groups.
- GCP Managed Instance Groups or GKE-managed node pools.
- Azure VM Scale Sets / AKS node pools.
- Equivalent provider-specific pools/groups.

Groups typically define:

- **min/max/desired capacity**.
- Instance types or machine templates supported by the group.
- Template labels, taints, and bootstrap configs.
- Region/zone/subnet, OS image, and node IAM/service accounts.
- Cost and provider interruption/capacity-type rules.

CA **cannot invent arbitrary VM shapes** simply because a Pod asks for huge CPU. It selects strictly among **node groups discovered and authorized by integration**.

### 5.2. Scale-Up Cycle on Unschedulable Pods

Typical flow:

1. Scheduler fails to fit a Pod on existing nodes.
2. CA inspects **unschedulable** Pods reported via scheduler/API state.
3. CA simulates whether Pending Pods fit a group's node template given requests and constraints.
4. CA picks an eligible group per policy, bounds, and provider limits.
5. CA bumps the node group's desired capacity.
6. Provider boots the VM; node bootstraps and joins.
7. Scheduler binds the Pod; CA continues reconciling.

**CA never scales up merely because you ran `kubectl scale deployment`** if new Pods already fit existing nodes. Likewise, impossible selectors will not be cured by blindly expanding groups.

### 5.3. Scale-From-Zero

CA can scale certain groups up from **0** when provider integrations expose **template labels, taints, capacity, and topology/instance shapes** needed for simulation. Exact support and setup depend on provider, group type, and platform tags/annotations.

Do not assume every `minSize=0` group wakes up automatically on Pending Pods. Missing template labels for GPU or zonal rules prevent CA from selecting that group.

### 5.4. Expanders and Group Selection

When multiple groups satisfy Pending Pods, CA uses configurable **expanders** and policies to choose among them—exact flag names and behaviors vary by version/deployment.

Typical goals:

- Minimize wasted capacity/cost (`least-waste` / price).
- Respect priority-ordered groups.
- Balance capacity across zones.
- Retain headroom or match specialized workloads.

Never assume CA **automatically buys the cheapest possible instance**. Cloud pricing, Spot vs. On-Demand rules, group design, and quotas require platform architecture.

### 5.5. CA Scale-Down and Node Draining

When demand falls, CA identifies underutilized nodes based on **resource requests and policy**, then attempts evicting movable Pods elsewhere. A node is removed only when key conditions hold:

- Eligible replacement capacity exists for kept Pods.
- PodDisruptionBudgets allow the voluntary evictions.
- System-critical or hard-to-move Pods satisfy policy rules.
- Storage volumes can detach and reattach safely.
- App termination grace periods and node drain windows are respected.
- Cloud group `minSize` and platform limits stay intact.

**Never equate scale-down with simply deleting VMs when CPU looks low.** Desired Pods, active connections, and data integrity must remain intact within policy constraints.

### 5.6. When Does CA Fit Best?

CA fits well when:

- Node groups / managed node pools are already standard operational units.
- Platform teams manage AMI/images, bootstrap, IAM, shapes, and zones per group.
- Provider offers mature native CA integration and group discovery.
- Operators prefer predictable scaling over discrete predefined groups rather than picking from dozens of dynamic instance families.
- Cost tracking, quotas, and alerts align per node group.

Trade-offs include managing many small groups when requirements diverge, less granular shape matching, and slower group-template adjustments as workloads evolve.

## 6. Inspecting CA Safely

Some clusters run CA as a Deployment inside `kube-system`, whereas managed platforms may hide or host node automation externally. **Do not assume a Deployment named `cluster-autoscaler` always exists.**

~~~bash
kubectl -n kube-system get deployments
kubectl get nodes -o wide
kubectl get pods -A --field-selector=status.phase=Pending
~~~

Once the platform team confirms CA runs under Deployment `cluster-autoscaler`:

~~~bash
kubectl -n kube-system get deployment cluster-autoscaler -o yaml
kubectl -n kube-system logs deployment/cluster-autoscaler \
  --since=15m --tail=200
~~~

Reading logs requires `pods/log` RBAC, and verbosity varies across versions. Installations may also publish ConfigMaps or status objects, though never rely on guessed object names blindly.

**Never patch CA Deployment flags, IAM roles, or cloud group min/max settings** simply because you spotted Pending Pods. Follow platform and provider change controls.

## 7. Karpenter: Flexible Node Provisioning Driven by Pod Demand

**Karpenter** centers node provisioning directly around Pending Pod requirements. Rather than resizing static predefined node groups like Cluster Autoscaler, Karpenter selects **specific node shapes/capacities** from a broad set permitted by **`NodePool`** policies and cloud integrations.

~~~mermaid
flowchart LR
    P["Unschedulable Pods"] --> K["Karpenter controller"]
    NP["NodePool: requirements, limits, disruption"] --> K
    NC["NodeClass: cloud subnet, security, image, instance role"] --> K
    K --> CL["NodeClaim: concrete node request"]
    CL --> PROV["Cloud provider launches instance"]
    PROV --> NODE["Node registers + Ready"]
    NODE --> SCH["Scheduler binds Pods"]
~~~

**Karpenter does not mean any cluster can spin up any arbitrary VM shape.** Capabilities depend on **Karpenter version, provider implementation, cloud IAM, CRDs, capacity availability, quotas, and NodePool policies**.

### 7.1. `NodePool`: Boundaries on Provisionable Nodes

A **`NodePool`** defines capacity guardrails:

- Requirements on CPU architecture, OS, instance families/sizes, zones, and capacity types.
- Taints/startup taints and labels stamped on created nodes.
- `nodeClassRef` linking to cloud-provider configuration.
- Aggregate resource limits across the pool.
- Disruption/consolidation policies and replacement budgets.
- Node lifetime limits, termination grace periods, or pool weights depending on version.

**Reference skeleton**—never copy and apply blindly:

~~~yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: general-apps
spec:
  template:
    spec:
      requirements:
        - key: kubernetes.io/arch
          operator: In
          values: ["amd64"]
        - key: kubernetes.io/os
          operator: In
          values: ["linux"]
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: approved-general-class
  limits:
    cpu: "100"
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 5m
~~~

**Important caveats on this example:**

- `karpenter.sh/v1` and these exact fields apply only to compatible Karpenter schemas. **Check installed CRDs and version docs** instead of pasting from memory.
- `group: karpenter.k8s.aws`, `kind: EC2NodeClass` are **AWS-specific** and non-portable to Azure, GCP, or bare metal.
- `approved-general-class` is a placeholder supplied by platform teams with vetted IAM, subnets, and security settings.
- Never apply edits to production NodePools lightly: updating requirements or disruption policies can launch or terminate nodes, creating disruption and cost.
- If your cluster runs an older API version or uses different field names/semantics, match your installed CRDs.

### 7.2. `NodeClass`: Cloud-Provider-Specific Configuration

A **`NodeClass`** defines provider-level node properties. In AWS Karpenter, **`EC2NodeClass`** configures items such as:

- AMI/OS images and update selectors.
- Instance profiles/roles and IAM permissions.
- Subnet and security group selectors.
- Root storage volumes, network interfaces, and tags.
- User data/bootstrap templates per version/provider.
- Node security, patching, and image compliance rules.

**`NodeClass` is neither a core Kubernetes API nor portable across clouds.** Other clouds use distinct resource types or managed node automation.

Never attach overly broad IAM roles, public security groups, or unapproved subnets to a `NodeClass` merely to "help Pods schedule." `NodeClass` shapes node identity and cluster network exposure directly.

### 7.3. `NodeClaim`: Concrete Node Provisioning Requests

Karpenter creates and manages **`NodeClaim`** objects representing individual node requests, constraints, and lifecycles. Depending on version:

- NodeClaims track launch, registration, and initialization conditions.
- Cloud instances and Kubernetes Nodes link via status and labels.
- A NodeClaim can exist while a cloud VM is booting before a Kubernetes Node becomes Ready.
- Conditions expose capacity, quota, or NodeClass errors.

**Normally you never create or edit `NodeClaim` objects manually.** Adjust `NodePool`/`NodeClass` through governance and let the controller reconcile.

### 7.4. When Pods Match Multiple NodePools

If two NodePools satisfy a Pod, Karpenter chooses based on pool weights, constraints, and implementation algorithms. **`NodePool` weight is neither HTTP traffic splitting nor fixed replica ratios.**

~~~text
NodePool A: on-demand, amd64, zone-a/b, higher weight
NodePool B: spot, amd64, zone-a/b, lower weight

Pod requests: 500m CPU, 512Mi, no explicit capacity-type constraint
~~~

Karpenter prioritizes pools/offerings per policy and availability; there is no promise that out of 10 Pods, exactly 9 hit A and 1 hits B. Weights govern **provisioning/scheduling preference**, not request routing.

When workloads strictly require On-Demand, enforce that explicitly via Pod/NodePool constraints rather than relying on weight alone.

### 7.5. Bin Packing and Instance Shape Selection

Karpenter evaluates batches of Pending Pods together to choose efficient instance types fitting requests and overhead, bounded by:

- NodePool requirements.
- Instance types actually available in target zones/capacity types.
- DaemonSet overhead plus kubelet/system reservations.
- Max pods/IPs, CNI limits, CPU/memory, and extended resources.
- NodePool aggregate resource limits.
- Cloud vCPU/GPU quotas, service limits, pricing, and stock.
- `NodeClass` subnet, security group, and AMI compatibility.

**Never promise Karpenter always picks the cheapest instance.** Selection balances constraints, Spot stock, quotas, and startup behavior.

### 7.6. Karpenter Does Not Turn Every Pending Pod Into a Node

A Pod may match zero NodePools if:

- `nodeSelector` requires **`arm64`** while NodePools allow only `amd64`.
- Tolerations fail to cover taints across all pools.
- PV `nodeAffinity` locks a zone excluded from NodePools.
- Pod memory/GPU requests exceed permitted instance shapes.
- Startup taints were not cleared by CNI/CSI DaemonSets.
- NodePool `limits` are exhausted.
- `NodeClass` is unready or fails to resolve subnets/security groups/AMIs.
- Cloud API quotas, permissions, or capacity fail.

Pinpoint the **specific conflict** in Pod Events and NodePool/NodeClaim statuses instead of loosening all rules.

## 8. Karpenter Disruption: Consolidation, Drift, and Expiration

Karpenter does more than provision nodes. In supported releases, the controller proactively replaces or removes nodes under **disruption policies**.

### 8.1. Consolidation

**Consolidation** trims wasted capacity: if Pods across one or more nodes can move onto fewer existing nodes or cheaper/better-fitting shapes while keeping constraints intact, Karpenter may replace or remove nodes.

~~~text
Before:
  node-a: 0.5 CPU requested on a 4-CPU node
  node-b: 0.7 CPU requested on a 4-CPU node

After consolidation (if all constraints permit):
  node-a: 1.2 CPU requested
  node-b: drained and terminated
~~~

This simplified view omits memory, DaemonSets, PDBs, taints, affinities, PVC topology, instance availability, and node lifecycles. **Never assume consolidation always fires** just because CPU requests look low.

### 8.2. Drift

**Drift** occurs when live nodes no longer match updated `NodePool`, `NodeClass`, or AMI policies, prompting supported versions to replace drifted nodes.

For instance, after an AMI security update, rotating older nodes requires accounting for:

- PDBs, graceful termination, and readiness.
- Storage attach/detach and PVC topology.
- Subnet IP headroom and replacement capacity.
- Boot speed, image pulls, and CSI/CNI readiness.
- Disruption budgets and priorities.
- Headroom so all replicas do not rotate concurrently.

**Editing a `NodeClass` is not a Deployment rolling update.** It operates at node level and can move dozens of workloads across nodes.

### 8.3. Expiration

Some Karpenter configs support node lifetimes (e.g., `expireAfter`) to rotate aging nodes proactively.

While great for security hygiene, expiration still introduces **node disruption**. Stateful apps using RWO PVCs or local storage require runbooks, fencing, and careful policy alignment. Distinguish planned voluntary replacement from abrupt interruption behaviors.

**Disruption budgets never protect against node crashes, Spot interruptions, or involuntary hardware loss.**

### 8.4. NodePool Disruption Budgets vs. PodDisruptionBudgets

- **Karpenter NodePool disruption budget:** caps rate/timing of voluntary node disruptions initiated by Karpenter per version/config.
- **PodDisruptionBudget (PDB):** guards minimum Pod availability during eligible voluntary evictions.
- **Deployment `maxUnavailable`:** paces workload rolling updates—not directly a node-termination cap.
- **Storage fencing:** protects single-writer data when an old node has not clearly stopped I/O—PDBs cannot replace fencing.

These layers **coexist with distinct scopes**. Never infer from `minAvailable: 1` on a PDB that node expiration or Spot preemption cannot occur or that data is automatically safe.

### 8.5. `do-not-disrupt` and Cost Trade-Offs

Some versions/controllers support annotations/policies preventing Pod eviction or voluntary node disruption. Overusing them prevents consolidation and pins costs high.

Avoid slapping persistent anti-disruption annotations across workloads out of fear. Instead:

1. Implement clean graceful termination and readiness probes.
2. Configure realistic PDBs with sufficient replicas.
3. Use topology spread / anti-affinity proportionate to HA needs.
4. Restrict disruption strictly on workloads genuinely unable to relocate cleanly.
5. Audit pinned nodes, cost impact, and blocked evictions regularly.

## 9. Cluster Autoscaler vs. Karpenter: Comparison

| Aspect | Cluster Autoscaler | Karpenter |
| --- | --- | --- |
| Scale-up unit | Node group size / desired count | `NodeClaim`/instance matching `NodePool` rules |
| Capacity templates | Predefined node groups | Picks offerings within `NodePool`/provider constraints |
| Infra config source | ASG/MIG/node pools + provider discovery | `NodePool` + provider-specific `NodeClass` |
| Scale-from-zero | Depends on group templates/provider | Can provision from 0 per `NodePool`/`NodeClass` |
| Packing optimization | Group simulation & scale-down rules | Dynamic sizing & consolidation/disruption per version |
| Node lifecycle policy | Node group + CA/provider | `NodePool` disruption, drift, expiration per version |
| Cloud coupling | CA cloud-provider integration | Karpenter provider implementation |
| Observability | CA logs, node groups, Pods, Nodes | `NodePools`, `NodeClaims`, `NodeClasses`, logs/events |
| Min/max guardrails | Group min/max, cluster caps | `NodePool` limits, budgets, capacity constraints |
| Instance diversity | Bounded by predefined groups | Broader across approved offerings |
| Operational overhead | Managing groups and capacity buffers | Managing policies, offerings, churn/disruption |
| Portability | Varies by provider/flags | Varies by provider/CRD/schema/version |
| Needs PDB/storage/network alignment? | Yes | Yes |

**There is no blanket verdict that "Karpenter always beats CA" or "CA is always cheaper."** Choice depends on cloud platform, team maturity, workload heterogeneity, governance, AMI standards, auditing, cost models, and operational capacity.

### 9.1. When CA May Fit Better

- Node groups already standardize AMI/VMSS/MIG lifecycles.
- Workloads use fairly uniform shapes and topologies.
- Teams want explicit group/ASG policies and desired-capacity audits.
- Your cloud provider offers mature, built-in CA support.
- Platform teams prefer avoiding extra CRDs and dynamic offering selection.

### 9.2. When Karpenter May Fit Better

- Diverse CPU/memory/GPU workloads requiring many instance shapes.
- Desire Pod-driven flexible capacity instead of dozens of tiny groups.
- Platform-approved provider implementation exists for your cluster.
- Teams want tighter bin packing/consolidation and actively manage disruption.
- Platform engineers own `NodePools`, `NodeClasses`, cloud IAM, subnets/security, drift, and image lifecycles.

### 9.3. Never Let Two Controllers Fight Over the Same Capacity

A cluster **can** assign CA to one set of node groups and Karpenter to separate `NodePools` with crisp ownership boundaries. Never allow two controllers to manage overlapping capacity targets concurrently:

~~~text
Controller A tries keeping group node count steady
Controller B tries consolidating nodes A still counts as owned
=> risk of churn, surprise spend, unclear desired state
~~~

This illustrates conceptual contention, not guaranteed behavior. Discovery tags, `NodePools`, and node ownership must separate scopes explicitly.

## 10. Choosing by Platform: Cloud and Managed Services

**Node autoscaling ties tightly to how your platform creates and deletes workers.** Before picking tooling, confirm who operates the cluster, which service provisions VMs, and which autoscalers your provider supports.

### 10.1. AWS EKS

EKS architectures commonly evaluate:

- **Cluster Autoscaler** resizing supported Auto Scaling Groups / managed node groups.
- **Karpenter** using the AWS provider with `NodePool` and `EC2NodeClass` provisioning EC2 instances directly.
- Other **managed node provisioning** options offered by AWS if enabled, each with its own owner and lifecycle.

Never assume every EKS cluster runs CA or Karpenter. **EC2 quotas, IAM Roles/Pod Identity, subnets, security groups, EKS VPC CNI IP limits, AMIs, and EBS zonal availability** can all stall scaling.

For example, a Java workload needs CPU nodes, yet the `NodeClass` subnet selector matches a nearly full subnet: Karpenter picks a valid instance type yet cannot attach a usable network interface. **Raising the `NodePool` CPU limit creates zero extra subnet IPs.**

### 10.2. Google GKE

GKE provides managed **cluster/node-pool autoscaling** across Standard and Autopilot modes with distinct operating boundaries.

Never copy AWS **`EC2NodeClass`** manifests onto GKE. Review GKE Standard node-pool autoscaling, Node Auto-Provisioning, or Autopilot capacity models and shared-responsibility boundaries for your exact GKE version.

### 10.3. Azure AKS

AKS supports node-pool autoscaling and **Node Auto Provisioning (NAP)** options (including Karpenter-based implementations depending on capabilities/versions).

Never assume AKS supports `karpenter.k8s.aws/EC2NodeClass` CRDs or matches AWS `NodePool` semantics verbatim. Inspect your actual cluster's **VM Scale Sets, AKS node pools, NAP support, and managed responsibilities**.

### 10.4. On-Premises and Bare Metal

On-premises Kubernetes cannot conjure physical servers through a cloud API unless backed by external provisioning infrastructure.

Common setups include:

- Node pools backed by private virtualization platforms.
- Cloud-provider integrations for OpenStack, VMware, or similar stacks.
- Platform-approved custom Karpenter provider implementations if available.
- Fixed hardware fleets where an "autoscaler" cannot invent physical servers.

**Never expect applying a Cluster Autoscaler YAML onto bare metal to grow physical racks.** An underlying machine provisioner must exist.

### 10.5. Provider-Managed Autoscaling

Where managed Kubernetes services automate nodes internally, app teams typically configure only workload contracts:

- Container requests/limits.
- HPA min/max and scale behavior.
- Policy-compliant `nodeSelector`/tolerations/affinity.
- PDBs, readiness, and graceful shutdown.
- Quotas, instance constraints, and cost budgets.

Never deploy self-managed CA or Karpenter merely because you saw no expected Deployment in `kube-system`; automation may run in the provider control plane.

### 10.6. Initial Decision Guide

| Context | First Option to Evaluate | Final Approver |
| --- | --- | --- |
| EKS with Managed Node Groups / ASGs | Cluster Autoscaler or existing provider-managed option | AWS/platform owner |
| EKS needing diverse EC2 shapes dynamically | AWS-provider Karpenter under policy | AWS/platform owner |
| GKE Standard with node pools | Supported GKE node-pool/cluster autoscaling | GKE platform owner |
| GKE Autopilot | Autopilot managed capacity provisioning | GKE platform owner |
| AKS managed node pools | AKS Cluster Autoscaler / NAP per version support | AKS platform owner |
| On-prem VMs | CA/provider integration or local provisioning automation | Infrastructure owner |
| Fixed bare metal without provisioning | Capacity planning / manual provisioning / supported tooling | Datacenter owner |
| Multi-cloud | Abstracted scheduling policies mapped per provider | Platform architecture team |

**Treat this strictly as a starting map**: cross-check deployment dates, versions, service tiers, feature support, and organizational standards instead of picking controllers by familiarity.

## 11. Karpenter Status and API Compatibility

### 11.1. Inspect CRDs First

**Read-only** checks (expected to fail cleanly if Karpenter is absent):

~~~bash
kubectl api-resources --api-group=karpenter.sh
kubectl get nodepools.karpenter.sh
kubectl get nodeclaims.karpenter.sh
kubectl get nodes -o wide
~~~

On AWS, if provider CRDs exist:

~~~bash
kubectl api-resources --api-group=karpenter.k8s.aws
kubectl get ec2nodeclasses.karpenter.k8s.aws
~~~

If the API server does not recognize those types, **do not install CRDs yourself**. The cluster may run CA, managed scaling, or another provider—verify with the platform team.

### 11.2. Reading `NodePool` and `NodeClaim`

~~~bash
kubectl get nodepool <pool-name> -o yaml
kubectl get nodeclaims.karpenter.sh -o wide
kubectl describe nodepool <pool-name>
kubectl describe nodeclaim <nodeclaim-name>
~~~

Inspect:

- `NodePool` **requirements, limits, and disruption** settings.
- `NodePool` `status.conditions` matching your version.
- `NodeClaim` `status.conditions`, `providerID`/`nodeName`, and reported instance constraints.
- Node labels/taints from the pool and Ready status.
- Events citing capacity/quotas, unready `NodeClass`, missing offerings, or conflicting Pod specs.

Field and condition names evolve across CRD versions. **Never hard-code assumptions about condition names**; check your running cluster's schema and status.

### 11.3. Controller Logs and Read Scope

The Karpenter controller may run in a custom namespace with chart-specific Deployment names:

~~~bash
kubectl get deployments -A
kubectl get pods -A
~~~

Only once the **platform team confirms the exact namespace and Deployment**:

~~~bash
kubectl -n <karpenter-namespace> logs deployment/<karpenter-deployment> \
  --since=15m --tail=200
~~~

Log formats vary across releases. When reporting incidents, share timestamps, Pod UIDs, `NodePool`/`NodeClaim` names, and sanitized provider errors—excluding cloud credentials or sensitive infra identifiers.

## 12. Capacity Planning: Requests, DaemonSet Overhead, and Node Limits

### 12.1. Rough Estimation Formula

Assume a new node offers **allocatable CPU C** after system reservations. DaemonSets request total CPU **D**, and each workload Pod requests CPU **R**.

A rough upper bound looking strictly at CPU:

\[
N_{\mathrm{CPU}} \lesssim \left\lfloor \frac{C-D}{R} \right\rfloor
\]

To schedule successfully, a Pod must fit all dimensions simultaneously:

\[
N \leq \min(N_{\mathrm{CPU}},N_{\mathrm{mem}},N_{\mathrm{pods}},N_{\mathrm{extended}})
\]

alongside **affinity, topology, taints, volumes, host ports, and capacity policies**.

Example:

~~~text
Node allocatable CPU:      3900m
DaemonSet CPU requests:     300m
Workload Pod requests:      600m
CPU bound:                 floor((3900-300)/600) = 6 Pods

Node allocatable memory:   7 GiB
DaemonSet memory requests: 1 GiB
Workload Pod memory:       1.5 GiB
Memory bound:              floor((7-1)/1.5) = 4 Pods

Combined fit: at most ~4 Pods
~~~

This omits topology spread, max-pods caps, ephemeral storage, extended resources, and other overheads. Use it for **capacity reasoning**, not to replace real scheduler simulations.

### 12.2. Both Over-Sized and Under-Sized Requests Hurt

**Requests far higher than usage:**

- Scheduler fits fewer Pods per node.
- Autoscaler provisions extra nodes needlessly.
- Real node utilization stays low while bills climb.
- Consolidation stalls if oversized Pods fail to pack elsewhere.

**Requests far lower than usage:**

- Scheduler packs too many Pods onto nodes based on tiny declared demand.
- Runtime CPU contention and memory OOMs surge.
- Node autoscaler receives no unschedulable signal even under heavy stress.
- Since CPU HPA divides usage by request, tiny requests trigger oversized HPA scale-ups.

Measure real telemetry, align requests with baseline and memory peaks, run load tests, apply VPA carefully, and never slash requests solely to trim node bills.

### 12.3. DaemonSet Overhead Multiplies with Node Count

Each added node typically runs:

- CNI agent.
- CSI node plugin.
- Logging/monitoring agents.
- Security agent.
- `kube-proxy` or equivalent dataplane.
- Architecture-specific DNS/caching agents.

If DaemonSets consume 300m CPU / 400Mi memory per node, **adding 10 nodes does not yield 10x raw hardware for app Pods**. Node autoscalers factor DaemonSet overhead via templates/allocatable tracking, though broken DaemonSet specs or slow bootstraps still starve apps.

### 12.4. Network/IP Capacity Is Frequently Overlooked

When a cloud subnet or CNI runs short of IPs:

- Cloud APIs may still launch the VM/instance.
- Nodes may fail to join or stay unready.
- Pods stall in `ContainerCreating` because CNI fails to allocate Pod IPs.
- CPU/memory graphs show plenty of capacity while Pods lack network interfaces.

Monitor **free subnet IPs, ENI/secondary IP caps, `maxPods`, CNI errors, and IPAM configs** per cloud provider. Never bump `maxPods` past real networking bounds just to fake higher capacity.

### 12.5. Storage Attach Limits and Zonal PVCs

A node autoscaler can launch a node matching CPU/memory yet still fail if:

- The instance type hit its maximum attached volume count.
- The PV exists solely in another availability zone.
- An RWO volume stays attached to a terminating node.
- The CSI node plugin is not ready yet.
- A local PV exists strictly on one specific node.

**Autoscaling neither migrates physical disks nor alters access modes.** Stateful workloads need clean detach/attach sequences, matching topology, and consistent storage designs.

## 13. Autoscaling and Cost: More Than Just Counting Fewer Nodes

Node autoscaling generally improves efficiency, yet overall spend involves multiple levers:

| Cost Factor | Risk | Management Approach |
| --- | --- | --- |
| **Minimum nodes / headroom** | Persistent baseline spend | Size from burst profiles, boot lag, and SLOs |
| **Maximum nodes / `NodePool` limits** | Unchecked ceiling invites runaway spend | Quotas, budget alerts, change approvals |
| **Instance shape** | Oversized wastes idle room; tiny boosts overhead | Benchmark against workload requests |
| **Spot / preemptible** | Lower price but interruptible | Fault-tolerant workloads, PDBs, fallback capacity |
| **On-Demand** | Predictable uptime at higher rate | Reserve for critical workloads per policy |
| **Consolidation** | Saves money yet adds churn/disruption | Disruption budgets, SLOs, graceful termination |
| **Node boot lag** | Cold starts hurt latency | Headroom / pre-warming for peak hours |
| **DaemonSet overhead** | Many tiny nodes multiply system overhead | Optimize agents and node sizes |
| **Image pulls** | Heavy/slow images delay Ready time | Pre-pulling/caching and lean images per policy |
| **Storage / network** | EBS/NFS/egress carry independent bills | Track volumes, snapshots, cross-AZ traffic |
| **LoadBalancers / IPv4** | Fewer nodes rarely shrink LB/IP bills | Track total cost of ownership |
| **Cloud quotas** | Hard limits block scale-up despite budget | Quota monitoring and proactive limit increases |

### 13.1. Spot Interruptions Are Not Scheduled Maintenance

Cloud providers reclaim Spot/preemptible instances on short notice. Neither Karpenter nor CA can guarantee interruption timing or Spot inventory during capacity crunches.

Interruption-resilient workloads need:

- Replicas spread across failure domains with aligned PDBs.
- Idempotent jobs and checkpoints for long-running tasks.
- Graceful termination wired to preemption signals.
- Policy-backed On-Demand fallback capacity where needed.
- Never storing single-writer state on ephemeral local disks without replication/backups.

**Never run critical stateful workloads on Spot purely for lower cost** without designing failover, data safety, and continuity.

### 13.2. Cooldown / Scale-Down Delays

Aggressive scale-down right after a spike causes thrashing:

~~~text
Demand spikes -> launch node -> run Pods
Demand dips briefly -> terminate node
Demand returns -> launch node again
=> cold starts, cost churn, latency spikes, disruption
~~~

Balance **scale-down delays**, consolidation thresholds, HPA stabilization windows, traffic periodicity, and SLOs. Never rely on one knob to fix both HPA and node-autoscaler oscillation.

### 13.3. Scale Bounds Are Not Complete Financial Caps

`NodePool` CPU caps or node-group `maxSize` limit compute growth, yet cloud bills also reflect:

- Varying per-instance pricing.
- Data transfer, disks, snapshots, and load balancers.
- Workloads outside that pool/group.
- Unmanaged nodes outside autoscaled groups.
- Shared cloud infrastructure services.

Pair Kubernetes bounds with **provider cost allocation tags, quotas, budgets, and billing alerts**—never treat `maxSize` as complete financial protection.

## 14. Observation-First Lab: From Pod Requests to Node Capacity

This lab has two tiers:

1. **Read-only observation:** safest on shared clusters, letting you inspect Pending Pods, Node Allocatable, existing controller signals, and scheduling constraints.
2. **Optional tiny Deployment:** run strictly in an authorized namespace with clear quotas and permissions, bumping replicas mildly before scaling back cleanly. On clusters with spare capacity, **no new nodes will spin up—and that is the valid outcome**. The goal is tracing the scheduler/Pod chain, never starving a shared cluster to force node scaling.

**Never install Cluster Autoscaler/Karpenter**, modify node groups/`NodePools`/`NodeClasses`, delete/cordon/drain nodes, edit cloud IAM, or expose LoadBalancers. If you lack workload creation permissions, stay strictly in tier 1 rather than bypassing controls.

### 14.1. Preparation and Safety Checks

Before starting:

- Verify `kubectl` context targets an **approved lab/staging cluster**.
- Ensure permissions to get/list/describe Pods, Nodes, and Events as allowed (some clusters limit node reads via RBAC).
- If running tier 2, verify ownership of namespace **`autoscale-lab`** (or an assigned practice namespace) with quota for several small Pods.
- Confirm Linux nodes and permitted image **`busybox:1.36`**.
- Learn which autoscaler (if any) runs via docs/platform owners—never guess CA or Karpenter blindly.
- Confirm budget/quotas allow the exercise; avoid busy production or public clusters.
- Use non-sensitive dummy data requiring no PVCs, Services, Secrets, or credentials.

**Never create a Pod asking for 100 CPUs or a 1,000-replica Deployment just to watch nodes scale.** That triggers real cloud spend, congestion, and neighbor disruption.

### 14.2. Step 1 — Verify Context, Nodes, and Cluster State

~~~bash
kubectl config current-context

kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/arch
kubectl get pods -A --field-selector=status.phase=Pending
~~~

Note:

- Current node count.
- Ready vs. NotReady nodes.
- Zone, architecture, and pool labels used by the platform.
- Whether Pending Pods are truly **Unschedulable** or stuck on image pulls/mounts.
- Any cluster quotas/constraints to heed upfront.

If RBAC restricts cluster-wide reads, scope to your namespace:

~~~bash
kubectl -n <allowed-namespace> get pods -o wide
kubectl -n <allowed-namespace> get events \
  --sort-by=.metadata.creationTimestamp
~~~

Never request `cluster-admin` solely to inspect nodes; ask platform admins for sanitized capacity summaries if needed.

### 14.3. Step 2 — Inspect a Pod's Resource Requests

Pick a Pending Pod inside an authorized namespace:

~~~bash
kubectl -n <allowed-namespace> describe pod <pending-pod-name>

kubectl -n <allowed-namespace> get pod <pending-pod-name> \
  -o jsonpath='{.spec.containers[*].resources}{"\n"}'
~~~

Examine **Events**:

~~~text
Warning  FailedScheduling
0/3 nodes are available: 3 Insufficient cpu
~~~

This is an **illustrative example**, not live output. Real events may list multiple simultaneous blockers: `Insufficient memory`, untolerated taints, node affinity, or volume node-affinity conflicts.

Inspect further:

- Effective Pod CPU/memory requests (including init containers and overhead).
- `nodeSelector`/required affinities and taints/tolerations.
- PVC/PV topology for stateful apps.
- `PriorityClass` / preemption behavior.
- Max Pods per node / CNI IP ceilings.

**Accurate conclusion:** "Pod cannot schedule because nodes lack requested CPU headroom," rather than "node runtime CPU hit 100%."

### 14.4. Step 3 — Inspect Node Allocatable and Existing Reservations

~~~bash
kubectl describe node <node-name>
kubectl get node <node-name> \
  -o jsonpath='{.status.allocatable.cpu}{" cpu\n"}{.status.allocatable.memory}{" memory\n"}{.status.allocatable.pods}{" pods\n"}'
~~~

Inside **`kubectl describe node`**, inspect:

- **Capacity** vs. **Allocatable**.
- **Non-terminated Pods**.
- **Allocated resources** (requests/limits).
- **Conditions**, Pressures, and Events.
- **Taints** and labels.
- Zone/OS/architecture.

Check runtime metrics if metrics-server permits:

~~~bash
kubectl top nodes
kubectl top pods -n <allowed-namespace>
~~~

**`top` reports runtime usage, while `describe node` reports scheduling reservations.** Both figures often diverge widely.

### 14.5. Step 4 — Identify Autoscaler Type Without Modifying Anything

If platform confirms CA:

~~~bash
kubectl -n kube-system get deployments
~~~

Once the exact CA Deployment name is confirmed:

~~~bash
kubectl -n kube-system logs deployment/<ca-deployment-name> \
  --since=15m --tail=100
~~~

If platform confirms Karpenter:

~~~bash
kubectl api-resources --api-group=karpenter.sh
kubectl get nodepools.karpenter.sh
kubectl get nodeclaims.karpenter.sh
~~~

With cloud-managed node scaling, rely on authorized provider dashboards/events. **Finding no CA/Karpenter Deployment does not mean the cluster cannot scale nodes.**

Look for these outcomes:

- Autoscaler detects unschedulable Pods yet hits **max size/limits/quotas**.
- No node group/`NodePool` satisfies Pod labels/zone constraints.
- Capacity requested yet cloud API reports stockout.
- New nodes show `Creating`/`NotReady` before transitioning Ready.
- Zero Pending Unschedulable Pods exist, so scaling is unnecessary.

### 14.6. Step 5 — Only If Authorized: Create the Lab Namespace

~~~bash
kubectl auth can-i create namespaces
kubectl create namespace autoscale-lab

kubectl auth can-i create deployments -n autoscale-lab
kubectl auth can-i get pods -n autoscale-lab
kubectl auth can-i get events -n autoscale-lab
kubectl -n autoscale-lab get resourcequota,limitrange
~~~

If namespace creation is barred, use your pre-assigned namespace and update `metadata.namespace` plus `-n` flags consistently. Never overwrite an existing `requests-demo` owned by someone else.

If ResourceQuotas or LimitRanges reject the manifest, **stop the lab** or adapt within policy—never alter namespace quotas yourself.

### 14.7. Step 6 — Save `requests-demo.yaml`

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: requests-demo
  namespace: autoscale-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: requests-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: requests-demo
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Waiting with small, explicit resource requests"
              while true; do sleep 30; done
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
~~~

**Why keep the manifest tiny?**

- Uses **`replicas: 1`** and just **50m CPU, 32Mi RAM** per Pod, avoiding capacity pressure.
- Mounts no storage, exposes no Service/NodePort/LB, and needs no Kubernetes API tokens.
- Runs non-root with read-only rootfs and all capabilities dropped.
- Omits readiness probes because this dummy sleeper solely demonstrates **scheduling/resource requests**, not production HTTP serving.
- Targets standard Linux nodes—skip applying onto Windows-only clusters or air-gapped registries blocking `busybox:1.36`.

**Never inflate requests artificially to force `FailedScheduling`.** That wastes money and impacts neighbors.

### 14.8. Step 7 — Dry-Run, Apply, and Log Baseline

~~~bash
kubectl apply --dry-run=server -f requests-demo.yaml
kubectl apply -f requests-demo.yaml

kubectl -n autoscale-lab rollout status \
  deployment/requests-demo --timeout=180s

kubectl -n autoscale-lab get deployments,pods -o wide
kubectl get nodes -o wide
~~~

Record initial node count and Pod placement. If rollout times out:

~~~bash
kubectl -n autoscale-lab describe deployment requests-demo
kubectl -n autoscale-lab get pods -o wide
kubectl -n autoscale-lab get events \
  --sort-by=.metadata.creationTimestamp
~~~

Classify any delay accurately (requests, image pull, admission, quotas, `nodeSelector`) rather than blaming node autoscaling while images are still downloading.

### 14.9. Step 8 — Mild Replica Bump (Optional)

**Run only if your test cluster allows** adding a few tiny Pods within approved budgets:

~~~bash
kubectl -n autoscale-lab scale deployment/requests-demo --replicas=4

kubectl -n autoscale-lab get pods \
  -l 'app.kubernetes.io/name=requests-demo' -o wide

kubectl -n autoscale-lab get events \
  --sort-by=.metadata.creationTimestamp

kubectl get nodes -o wide
~~~

Four Pods request just **200m CPU and 128Mi memory** total before overhead; on clusters with free room, all four schedule immediately and **node count stays unchanged**.

**That is a completely valid lab result.** It demonstrates the scheduler filling existing capacity rather than proving an autoscaler broken. If a Pod happens to stay Pending from tight quotas or capacity, inspect Events and platform telemetry without inflating requests/replicas further.

### 14.10. Step 9 — Trace State Progression Instead of Node Counts Alone

Whenever a Pod actually enters Pending:

~~~text
Pod creation timestamp (metadata.creationTimestamp)
  -> first FailedScheduling event
  -> autoscaler detects demand
  -> provider receives node creation call
  -> Node object appears and turns Ready
  -> Pod receives spec.nodeName
  -> container transitions to Running
~~~

On this tiny lab, **node provisioning steps likely will not fire** because existing nodes fit all Pods immediately. Do not manufacture pressure to force those steps; study the simulated case studies next instead.

If watching live:

~~~bash
kubectl -n autoscale-lab get pods -o wide --watch
~~~

halt with **Ctrl+C**. Never leave watchers running indefinitely, and never mistake stopping `--watch` for deleting the workload.

### 14.11. Step 10 — Return Replicas to 1 and Clean Up

If scaled from 1 to 4:

~~~bash
kubectl -n autoscale-lab scale deployment/requests-demo --replicas=1
kubectl -n autoscale-lab rollout status \
  deployment/requests-demo --timeout=180s

kubectl -n autoscale-lab get deployments,pods -o wide
~~~

Under GitOps, update the **desired replicas** source of truth rather than leaving controllers to drift. For manual labs, clean up:

~~~bash
kubectl -n autoscale-lab delete deployment requests-demo --ignore-not-found
~~~

Delete `autoscale-lab` only if you created it yourself and confirmed it holds nothing else. Never delete, cordon, or drain Nodes; autoscalers manage node lifecycles under platform policies.

## 15. Case Study: HPA Scales Replicas Yet Node Autoscaler Has Not Added Nodes

Suppose a cluster has:

~~~text
Node-a allocatable: 2000m CPU
Node-b allocatable: 2000m CPU
Reserved by requests: nearly 100% on both

Deployment orders-api:
  replicas 3 -> HPA desired replicas 8
  requests per Pod: 500m CPU, 512Mi memory

New Pods:
  5 created
  1 placed into newly freed slot
  4 sit Pending with Insufficient cpu
~~~

### 15.1. Systematic Troubleshooting Sequence

1. HPA successfully raised desired replicas; **never tweak HPA just because Pods sit Pending**.
2. Scheduler marked the remaining Pods unschedulable.
3. Check whether the node autoscaler can match a valid node shape.
4. For CA: Which group template offers 500m+ CPU/memory after overhead and still has room under `maxSize`?
5. For Karpenter: Which `NodePool` allows matching shape/zone/arch/capacity, still has `limits`, and points to a Ready `NodeClass`?
6. For the cloud provider: Are quotas, subnet IPs, instance stock, and API permissions intact?
7. Once nodes launch: Do CNI/CSI/DaemonSets, image pulls, and readiness probes succeed?
8. Track user-facing error rates and latency throughout cold start rather than waiting until Pods are Ready to look.

### 15.2. A Critical Counterexample

If Pending Pods declare:

~~~yaml
nodeSelector:
  kubernetes.io/arch: arm64
~~~

while every node group/`NodePool` permits only **`amd64`**, launching more `amd64` nodes helps nothing. Fix either the **node architecture requirement or pool policy** with proper approvals—never delete the `nodeSelector` if the container image is `arm64`-only.

### 15.3. Zonal PVC Example

If a Pod mounts a PVC Bound in `zone-a` while new `NodePool` nodes can launch only in `zone-b`, the autoscaler cannot simply spin up a `zone-b` node and attach the disk there.

Even though **`ReadWriteOnce` (RWO)** allows sequential attachment across eligible nodes, it neither supports simultaneous multi-node writes nor teleports zonal disks across zones. **`ReadWriteOncePod` (RWOP)** further enforces single-Pod exclusivity during eviction, detachment, and replacement. Never force-delete Pods or force-detach volumes to push node scaling forward without explicit storage-owner fencing verification.

Resolutions must respect **`PV.spec.nodeAffinity` and `StorageClass` topology**, either adding nodes inside `zone-a` or performing proper **data migration/replication** if shifting zones. Neither HPA nor `NodePool` CPU limits move where data physically lives.

## 16. Case Study: Node Count Stays High After a Traffic Spike Ends

After peak traffic passes, HPA shrinks a Deployment from 20 down to 5 replicas, yet node count barely drops.

Likely explanations:

- CA node group hit **`minSize`**.
- Karpenter `NodePool`/`NodeClass` policies enforce **disruption budgets**, `consolidateAfter`/expiration timers, or hold un-evictable workloads.
- DaemonSets/system Pods and spread-out requests prevent consolidating nodes cleanly.
- Strict PDB `minAvailable` values or standalone Pods block voluntary evictions.
- Pods rely on local storage, zonal/RWO PVCs, or strict Pod affinity/topology rules.
- Taints/architectures/shapes prevent remaining Pods from packing onto surviving nodes.
- Workloads retain oversized requests despite low actual usage.
- Managed provider scale-down cooldowns or delays remain active.
- Node annotations/policies explicitly block voluntary disruption.
- Platform intentionally keeps warm headroom ahead of recurring spikes.

**Never "fix" this by deleting Nodes directly with `kubectl delete node` or terminating VMs in the cloud console.** Deleting Node objects bypasses clean draining and CSI detaches, risks data corruption, and often prompts node-group controllers to recreate machines anyway.

### 16.1. Investigation Commands

~~~bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get poddisruptionbudgets -A
kubectl top nodes
~~~

On Karpenter clusters, inspect `NodePool` disruption rules and `NodeClaims`; on CA clusters, inspect group min/max, scale-down logs, and eviction blockers. Collect specific **reasons preventing eviction** rather than guessing from CPU graphs.

### 16.2. PDBs Guard Availability While Potentially Holding Cost

Given a PDB:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
~~~

if the Deployment currently runs **2 Ready Pods**, voluntary evictions get blocked because losing one Pod would violate `minAvailable`. That safeguards SLOs while blocking node consolidation.

**Never delete production PDBs just to cut cloud bills.** Evaluate adding spare replicas for disruption headroom, adjusting placement, speeding startup/readiness, or updating PDB rules with formal approval.

### 16.3. Stateful Write Workloads and Detach/Mount Sequencing

If a node hosts a database backed by an RWO PVC, voluntary scale-down must verify:

- Clean graceful Pod termination.
- Safe volume detachment from the old node.
- Compatible zone and CSI attach slots on the destination node.
- Consistent startup recovery before reporting Ready.
- Zero split-brain writers or forced volume detaches.

**Never let Karpenter consolidation or CA scale-down bypass fencing and data integrity rules.**

## 17. Stage-by-Stage Node Autoscaling Diagnostics

Pending Pods can stem from the scheduler, autoscaler, cloud provider, node bootstrap, or the app itself. Trace layer by layer:

~~~mermaid
flowchart TD
    A["Pod not Ready"] --> B{"Is Pod scheduled to a Node?"}
    B -->|Yes| C["Check kubelet, CNI, CSI, image pull, app readiness"]
    B -->|No| D{"Did Scheduler mark Unschedulable?"}
    D -->|No| E["Check Quota, admission, PVC binding, scheduling queue"]
    D -->|Yes| F{"Is a Node group/NodePool eligible?"}
    F -->|No| G["Requests, arch, taints, affinity, PV topology"]
    F -->|Yes| H{"Is Autoscaler permitted to scale?"}
    H -->|No| I["Max size, NodePool limits, quotas, policies"]
    H -->|Yes| J{"Did Cloud provision succeed?"}
    J -->|No| K["API errors, IAM, subnets, offerings, stock"]
    J -->|Yes| L{"Node Ready & Pod schedulable?"}
    L -->|No| M["Bootstrap, labels, CNI/CSI, Node taints"]
    L -->|Yes| C
~~~

### 17.1. Separating `FailedScheduling` from Runtime Errors

~~~bash
kubectl -n production get pod <pod-name> -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Common patterns:

- **`FailedScheduling / Insufficient cpu/memory`:** scheduler finds no node fitting requests.
- **`FailedScheduling / untolerated taint`:** Pod lacks tolerations for candidate node taints.
- **`FailedScheduling / node affinity or nodeSelector conflict`:** node labels fail to match.
- **`FailedScheduling / volume node affinity conflict`:** PVC/PV topology conflicts.
- **`ImagePullBackOff`/`ErrImagePull`:** Pod already scheduled; fix registry/auth/network instead of node scaling.
- **`FailedMount`:** node/CSI/storage error; extra nodes will not help if disks cannot attach.
- **`CrashLoopBackOff`:** app container fails; more node capacity rarely fixes broken code.
- **Pending Pod without `Unschedulable`:** inspect PVC binding, admission gates, or queues—do not expect the autoscaler to react yet.

### 17.2. Autoscaler Sees No Eligible Fit for Pending Pods

When Pods stay Pending/Unschedulable with zero scaling action:

- Does CA discover the target node groups, or have they hit `maxSize`?
- Does Karpenter have a matching `NodePool` with a Ready `NodeClass`?
- Is PriorityClass preemption active, or does policy filter those Pods?
- Do GPU, arch, hugepages, or ephemeral-storage requests exceed available offerings?
- Are required `nodeAffinity` or hard topology spread rules impossible to meet?
- Does a `zone-a` PVC collide with `zone-b`-only pools?
- Do template labels/taints mismatch actual created nodes?
- Have cluster limits or cloud quotas maxed out?
- Has capacity already launched yet stalled in slow bootstrapping?

**Never lump every failure under "the autoscaler is broken."** Refusing to launch nodes when zero policies permit a valid fit can be the exact intended behavior.

### 17.3. Nodes Created Yet Stuck `NotReady`

~~~bash
kubectl get nodes -o wide
kubectl describe node <new-node-name>
kubectl get pods -A --field-selector=spec.nodeName=<new-node-name>
~~~

Where permitted, check:

- Node Conditions (`Ready`, `NetworkUnavailable`, `DiskPressure`, `MemoryPressure`).
- Kubelet auth/bootstrap and TLS certificates.
- CNI DaemonSet health and IPAM/subnet free IPs.
- CSI node plugin health for stateful workloads.
- Registry/image pull access from the new node.
- Node taints like `node.kubernetes.io/not-ready` or platform startup taints.
- Architecture/OS, labels, and actual allocatable values.
- Whether the live node matches what scheduler/CA/Karpenter templates expected.

Note `kubectl get pods -A --field-selector=spec.nodeName=...` filters Pods per node via the API; ask platform admins if RBAC restricts cluster-wide queries.

### 17.4. Slow Scale-Up Is Not Automatically a Controller Bug

Break down timestamps:

~~~text
T0: Pod goes Pending
T1: Autoscaler decides to provision
T2: Cloud API accepts instance request
T3: VM/instance boots
T4: Kubelet registers Node
T5: Node turns Ready, CNI/CSI DaemonSets finish
T6: Scheduler binds Pod
T7: Image pulls, app starts, readiness passes
~~~

Measure T0→T1 to inspect autoscaler detection/scheduling, T1→T5 to measure infrastructure speed, and T5→T7 to trace workload startup. Multi-gigabyte images or slow Java warm-ups can drag T7 out even when nodes turn Ready swiftly.

**Never tweak scale-up flags blindly when the bottleneck is image pulls or JVM warm-up.**

### 17.5. Classifying Stalled Scale-Down Causes

| Category | Examples | What to Inspect |
| --- | --- | --- |
| Minimum capacity | CA group `minSize`, warm pools | Desired vs. min group sizes |
| Controller policy | Karpenter consolidation delay, disruption budgets | `NodePool` disruption/status |
| PDBs | `minAvailable` blocks Pod eviction | `kubectl get pdb -A`, allowed disruptions |
| Immovable Pods | Local storage, unmanaged Pods, `do-not-disrupt` policies | Pod specs, annotations, `ownerReferences` |
| Scheduling constraints | Remaining nodes fail to fit displaced Pods | Requests, affinity, taints, topology |
| Storage | RWO/zonal PVCs, slow CSI detaches | PV `nodeAffinity`, `VolumeAttachment`, Events |
| System DaemonSets | Overhead and node lifecycle constraints | DaemonSet placement/requests |
| Idle thresholds | High requests despite low runtime CPU | Node allocated resources, Pod requests |
| Recent scale-up | Cooldown or backoff windows | Controller logs and version settings |
| Cloud API errors | Terminate/replace calls rejected | Provider events, quotas, IAM permissions |

Never strip PDBs, node-protection annotations, or PV finalizers by habit—they often protect uptime and data integrity.

## 18. Specific Incident Symptoms and Troubleshooting Actions

| Symptom | Likely Cause | Check / Action |
| --- | --- | --- |
| HPA raises desired replicas yet Pods stay Pending | Missing allocatable capacity or scheduling rules | `describe pod`, Node Allocatable, Pod requests |
| Low `top` node CPU yet scale-up triggers | Large Pod requests or unschedulable constraints | Inspect allocated requests rather than usage alone |
| High `top` node CPU yet no node scale-up | Zero Unschedulable Pods; tiny requests | Check HPA config, requests, and metrics |
| CA ignores eligible node group | Discovery tags/templates/group policies mismatched | CA logs, provider group configs |
| CA group stuck at `maxSize` | Configured min/max bounds hit | Request capacity review; do not patch recklessly |
| Karpenter rejects Pod as incompatible with `NodePool` | Arch, taints, zones, or instance rules mismatch | `NodePool` requirements vs. Pod spec |
| Karpenter `NodeClass` not Ready | Subnet/security/AMI/IAM permissions error | `NodeClass` conditions, provider events |
| `NodePool` limits reached | `cpu`/`memory`/resource cap hit | `NodePool` spec/status, quotas |
| Cloud vCPU quota exhausted | Provider denies instance launches | Cloud quotas/events |
| Spot instances unavailable | Regional/zone/pool stockout | Offerings, policy-backed On-Demand fallback |
| Node appears yet stays `NotReady` | Bootstrap, kubelet, CNI, IAM, disk pressure | `describe node`, platform logs |
| Pods stay Pending after new node turns Ready | Labels/taints/topology fail to match | Scheduler Events vs. node labels |
| Pods stuck `ContainerCreating` | Image pull, CNI IP, or CSI mount failure | Pod Events, DaemonSets, drivers |
| PV volume node affinity conflict | Zonal/local storage pinned elsewhere | PV/node topology, planned migration if needed |
| `Too many Pods` | `maxPods` or CNI IP limit hit | Node `allocatable.pods`, IPAM |
| New node joins yet Service skips traffic | App unready or EndpointSlice un-updated | Readiness, Service selector, EndpointSlice |
| CA scale-down blocked by PDB | Zero allowed disruptions remaining | PDB and replica planning |
| Karpenter consolidation never runs | PDBs, disruption budgets, requests/topology | `NodePool` status, node events |
| Nodes replaced overly often | Drift, expiration, consolidation, Spot churn | Node lifecycle policies, timestamps |
| Repeated scale-ups on bumpy load | HPA flapping, tiny requests, missing cooldowns | HPA stabilization, autoscaler policies |
| Pods OOM right after scale-out | Undersized memory limit/request or leak | Container metrics/logs, request sizing |
| Ingress returns 503 when new nodes turn Ready | Pods unready or routing lag | EndpointSlice/Gateway/Ingress status |
| CA and Karpenter collide | Overlapping capacity ownership | Discovery/groups/`NodePools`, platform design |
| Autoscaler logs 403 from cloud API | Missing IAM/identity permissions | Provider permission logs |
| Subnets out of IPs during launch | Subnet/IPAM/CNI exhaustion | Free IPs, CNI logs |
| GPU Pods Pending | Missing offerings, drivers, or device plugins | GPU types and plugins on pools/groups |
| Scale-down causes outages | Too few replicas, weak PDBs/probes/draining | SLOs, PDBs, grace periods, topology spread |
| Stateful volume stuck attached | Old node halting slowly / CSI Multi-Attach | CSI/storage owner, fencing policies |
| Cluster costs never drop | Min node sizes, PVC/LB spend, blocked consolidation | Billing + policies + scheduler metrics |

### 18.1. Never Use These "Quick Fixes"

- Never bulk-delete **Pending Pods** while Deployments/HPAs immediately recreate them.
- Never remove security **`nodeSelectors`/taints** just to let a Pod run anywhere.
- Never grant **`cluster-admin`/IAM Administrator** to an autoscaler hitting 403s.
- Never bump **max node sizes/`NodePool` limits** blindly without cost/quota checks.
- Never **drain/cordon/delete Nodes** on shared clusters to stage tests.
- Never **force-delete Pods or volume attachments** to force consolidation.
- Never wipe PDBs cluster-wide just to shave compute spend.
- Never fake node labels to pretend a zonal PV exists in another zone.
- Never strip resource requests to cut bills when apps require genuine reservations.
- Never assume a Ready node guarantees images, PVCs, and app readiness work.

## 19. Security, RBAC, and Cloud Permission Boundaries

Node autoscalers manipulate **underlying infrastructure**, carrying much higher blast radius than ordinary workloads.

### 19.1. Separating Privileges Clearly

| Role | Typical Need | Boundary |
| --- | --- | --- |
| Application team | Manage Deployments/Pods, HPAs, read namespace Events/metrics | Zero direct permission to launch cloud VMs |
| Scheduler | Assign Pods to nodes | Never calls cloud APIs to provision VMs |
| CA/Karpenter controller | Read Pods/Nodes and scale authorized capacity | Scoped strictly to designated groups/`NodePools`/resources |
| Cloud node identity | Bootstrap, join cluster, pull images, run CNI/CSI per policy | Never account-wide cloud admin |
| Platform/storage team | Own node pools, IAM, CSI, quotas, PDB exceptions | Enforces review, audit, and incident runbooks |
| Security/FinOps | Enforce quotas, budgets, network/SG guardrails | Keep secrets out of logs and configs |

**Kubernetes RBAC and cloud IAM are separate planes.** A ServiceAccount allowed to `get pods` cannot spin up EC2 instances unless bound to an authorized provider cloud role.

### 19.2. Constraining Autoscaler Privileges

Recommended safeguards:

- Scope cloud IAM actions strictly to controller-owned node groups/instances where supported.
- Use native cloud workload identity instead of long-lived static API keys in Secrets.
- Restrict autoscaler ServiceAccount RBAC to platform-vetted release manifests.
- Separate app-team permissions from permissions modifying `NodeClasses`, `NodePools`, or cloud group min/max.
- Enforce admission policies over allowed instance types, architectures, AMIs/images, tags, and CIDRs.
- Allow only vetted subnets and security groups so nodes never expose unintended public endpoints.
- Maintain audit trails for `NodePool`, `NodeClass`, group, IAM, and instance mutations.

**Never treat `NodePool` YAML as harmless**: editing a `NodeClass` can launch VMs with altered network/security postures and trigger cluster-wide node drift.

### 19.3. Admission and Governance at the Workload Layer

Pod specs directly drive cloud spend. Anyone permitted to launch Deployments with huge requests can pressure node autoscalers into spending money even without group-admin rights.

Guardrails:

- **`ResourceQuota`** capping namespace `requests.cpu`/`memory`, Pods, and PVCs.
- **`LimitRange`** enforcing sensible request/limit bounds.
- Policies governing `nodeSelectors`, tolerations, GPUs, topology, and `PriorityClasses`.
- Risk-bounded HPA `maxReplicas`.
- Admission controls (OPA/Kyverno or platform policies) blocking out-of-policy specs.
- Cost-allocation labels paired with namespace budgets and alerts.

Never lock down an entire shared cluster simply to stop one team overspending—isolate budgets and policies per namespace/tenant.

### 19.4. Taints, Node Labels, and Workload Isolation

Node taints/tolerations and label selectors separate sensitive workloads (GPU, compliance, On-Demand, dedicated pools). Remember:

- A toleration *allows* scheduling on tainted nodes; it does not *force* Pods there.
- `nodeSelectors`/affinities match labels; guard security labels against arbitrary modification.
- A new `NodePool` sharing labels with a weaker security posture breaks isolation boundaries.
- Karpenter/CA must stamp accurate template labels and taints onto provisioned nodes.
- Dedicated pools require aligned admission/RBAC and cloud-level boundaries.

**Never strip isolation taints just to clear Pending Pods.**

### 19.5. Secrets, Logs, and Sensitive Node Metadata

User data, `NodeClass` configs, and autoscaler logs can expose sensitive identifiers, paths, or configs. Keep cloud credentials, kubelet bootstrap tokens, instance profiles, and raw environment dumps out of lessons and support tickets.

Apply audit redaction, short-lived identities, and approved logging pipelines—sharing sanitized error strings and timestamps during escalations.

## 20. Observability and Alerting for Node Autoscaling

Healthy node autoscaling demands visibility across four layers.

### 20.1. Scheduler & Pods

- Counts of **Pending and Unschedulable** Pods by namespace, priority, and blocker.
- Time from Pod creation to Scheduled.
- `FailedScheduling` breakdown: insufficient CPU/memory, taints, affinity, PV topology.
- Requested/allocated CPU, memory, and Pod counts per node.
- HPA desired/current replicas, Ready Pod counts, startup latency.

### 20.2. Autoscaler Controller

- Scale-up decisions plus attempted/succeeded/failed provisions.
- Node group/`NodePool` max bounds and remaining headroom.
- Unschedulable fit failures per group/pool.
- Consolidation candidates and why nodes stayed pinned.
- Controller reconcile errors and cloud API throttling.
- `NodeClaim` or provider launch/terminate states.
- Nodes lingering `Empty`/`Underutilized` without termination.

### 20.3. Infrastructure

- Node provisioning duration, registration lag, and time to Ready.
- Cloud quotas, regional instance stockouts, and provider error codes.
- Subnet free IP counts, CNI IPAM errors, and `maxPods`.
- CSI plugin health, volume attach limits, and zonal PV capacity.
- Image pull speed, registry throughput, and bootstrap errors.
- Node `NotReady` transitions, Spot interruptions, and instance churn counts.

### 20.4. Application & Cost

- Request rates, p95/p99 latency, 5xx errors, and business failures.
- Pod CPU throttling, OOMs, restart counts, and readiness health.
- Spend broken down by node pool, instance family, capacity type, and namespace.
- Idle capacity/headroom cost vs. startup SLO gains.
- Consolidation churn and disruption counts.
- Fixed storage/network/LB bills unaffected by node counts.
- RPO/RTO compliance on stateful services.

### 20.5. Measuring End-to-End SLO Timelines

Never promise "node launches in X seconds" when users still wait for container startup.

Track end-to-end milestones:

~~~text
T_pod_created
T_first_unschedulable
T_autoscaler_request
T_node_registered
T_node_ready
T_pod_scheduled
T_container_started
T_pod_ready
T_first_successful_request
~~~

Comparing spans isolates **scheduler lag, cloud provisioning, kubelet/CNI/CSI init, image pulls, and JVM warm-up**. Expected budgets depend on your platform and workload—never cite a generic SLA across clouds.

### 20.6. Meaningful Alerts

Worthwhile alerts include:

- High counts or prolonged durations of Unschedulable Pods breaching SLOs.
- `NodePool`/group limits maxed out while workloads remain Pending.
- Cloud API errors, quota exhaustion, or low free subnet IPs.
- Newly launched nodes lingering `NotReady`.
- Sudden spikes in node launch/termination churn.
- Prolonged Pod evictions or PDB blocks.
- Multi-Attach storage failures during scale-down failovers.
- Cost spikes or oversized resource requests from a namespace.
- HPA desired rising while Ready replicas fail to follow within expected windows.

**Avoid paging on "a Pod stayed Pending for five seconds"** during normal scale-out cold starts. Tune thresholds to service criticality and baselines.

## 21. Practical Runbook: Traffic Spikes Yet Nodes Are Missing

An on-call runbook should quickly pinpoint **why capacity is unready**, identify the right layer owner, and block risky shortcuts.

### 21.1. Initial Triage Snapshot

Record:

- Cluster/context, namespace, Deployment, and HPA names.
- Spike onset timestamp plus HPA desired/current replicas.
- Pending Pod list, UIDs, timestamps, and `FailedScheduling` reasons.
- Node count, Ready/NotReady state, allocatable capacity, and reservations.
- `StorageClass`/PV zones if PVCs are mounted.
- Active node autoscaler type (CA, Karpenter, or provider-managed).
- Quota/budget bounds and customer SLO impact.
- Recent changes to images, configs, requests, constraints, or groups/`NodePools`.

~~~bash
kubectl config current-context
kubectl -n production get deployments,hpa,pods -o wide
kubectl -n production get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
~~~

If RBAC restricts node or autoscaler log reads, gather namespace data and ask platform engineers—**never escalate application RBAC**.

### 21.2. Distinguish Capacity Shortages from Unschedulable Conflicts

- **`FailedScheduling Insufficient cpu/memory`:** check matching CA groups/Karpenter pools, limits/quotas, and node boot progress.
- **Untolerated taints:** check template labels/taints vs. Pod tolerations without dropping security boundaries.
- **PV `nodeAffinity` conflict:** verify storage topology rather than altering zones forcibly.
- **Pod affinity/anti-affinity:** check whether hard rules are satisfiable across allowed nodes/zones.
- **Pod blocked by `ResourceQuota`:** autoscalers cannot detect Pods that failed admission; handle quotas via governance.
- **Scheduled Pod in `CrashLoopBackOff`:** hand over to app/runtime troubleshooting.

### 21.3. Escalating Cleanly to Platform / Cloud Owners

Supply concise, sanitized context:

~~~text
Environment: staging / production
Affected workload: namespace + Deployment + HPA
First affected time: exact timestamp
Observed scheduler Event: reason + message
Pending Pods count and representative UID
Node group / NodePool candidate:
Current min/max / limits:
PV/zone constraints (if any):
Cloud quota/capacity evidence (if available):
User impact: error rate / latency / unavailable replicas
Changes already performed:
Expected safe next action:
~~~

Never drop cloud credentials, tokens, or private network details into unvetted channels.

### 21.4. Questions Before Altering Capacity Limits

Answer first:

1. Does a valid node shape **actually satisfy all Pod constraints**?
2. Will new nodes land in the right zone/subnet with healthy CNI/CSI?
3. Will raising limits/min/max breach quotas or budgets?
4. Could changes alter intended security isolation?
5. Should warm baseline headroom be maintained rather than only bumping max?
6. Is availability protected while nodes boot and apps warm up?
7. If nodes cannot expand, can rate limits, queueing, load shedding, or release rollbacks mitigate safely?
8. Who owns and approves changes to the group/`NodePool`?

**Raising capacity caps is never the default fix** for a mismatched `nodeSelector`. Execute infrastructure changes cleanly via source-of-truth repos and verify.

### 21.5. Post-Mitigation Verification

Confirm:

- Pending Pods bind onto healthy nodes.
- New nodes report Ready with startup taints cleared.
- CNI/CSI DaemonSets run cleanly.
- App containers start and pass readiness checks.
- Service/EndpointSlices route to new Ready Pods.
- HPA desired/current counts stabilize.
- App latency and error rates return inside SLO.
- Quotas and cost stay within bounds.
- Subsequent scale-down preserves availability.
- Postmortem captures root cause, timestamps, metrics, and rollback paths.

**Success means the app recovers its SLOs**, not merely seeing another `Node` object appear.

## 22. Safe Node Autoscaling Deployment Checklist

### Platform & Ownership

- [ ] Cloud provider, Kubernetes version, provisioning mode, and owners clearly documented.
- [ ] Confirmed whether CA, Karpenter, or provider-managed automation governs target nodes.
- [ ] No overlapping controllers fight over the same capacity pool.
- [ ] Desired state for groups/`NodePools`/`NodeClasses` tracked under source control.
- [ ] Karpenter CRDs/API versions verified for conformance if deployed.
- [ ] Least-privilege cloud IAM and Kubernetes RBAC configured without static keys.
- [ ] Subnets, security groups, AMIs/images, labels/taints, and identities match security baselines.
- [ ] Quotas, max node/pool limits, and billing alerts enabled.
- [ ] Documented change and rollback workflows for instance shapes and capacity types.

### Scheduler & Capacity

- [ ] Pod CPU/memory requests grounded in realistic load tests.
- [ ] LimitRanges/ResourceQuotas block absurd request declarations.
- [ ] DaemonSet overhead, `kubeReserved`/`systemReserved`, and `maxPods` factored into planning.
- [ ] Architecture/OS/GPU, `nodeAffinity`, tolerations, and topology rules match available pools.
- [ ] PV `nodeAffinity` and `StorageClass` topology align with provisionable zones.
- [ ] CNI IPAM/subnet headroom and CSI attach limits verified.
- [ ] HPA `maxReplicas` and node-pool limits designed together rather than in isolation.
- [ ] Headroom sized for traffic spikes and startup lag.
- [ ] Scale-from-zero tested with proper provider/template metadata if relied upon.
- [ ] Workload container images support all architectures permitted in target pools.

### Scale-Down & Disruption

- [ ] PDBs safeguard SLOs without inadvertently blocking every eviction.
- [ ] Apps handle SIGTERM/graceful shutdown, connection draining, and readiness drops.
- [ ] `NodePool` disruption budgets / CA scale-down policies tuned appropriately.
- [ ] Spot/preemptible interruption handling and On-Demand fallbacks planned.
- [ ] Runbooks and fencing protect RWO/RWOP PVCs, local PVs, and single-writer apps.
- [ ] Teams understand Karpenter consolidation does not imply automatic zero-downtime.
- [ ] Consolidation avoids thrashing during peak periods.
- [ ] Failover recovery covers provider stockouts or AZ outages.
- [ ] Replicas, PDBs, and topology spread match desired node/zone fault tolerance.
- [ ] Policies prohibit force-deleting nodes, Pods, or PV finalizers to coerce scale-down.

### Observability & Maintenance

- [ ] Metrics track unschedulable Pods, scheduling latency, and node-Ready latency.
- [ ] CA/Karpenter/provider logs and Events cleanly explain scaling actions.
- [ ] Alerts watch cloud quotas, subnet IPs, attach caps, and bootstrap failures.
- [ ] Alerts fire when HPA desired grows without matching Ready Pods.
- [ ] Dashboards tie scaling directly to app SLOs, latency, 5xx, and saturation.
- [ ] Cost attribution breaks down spend by pool, namespace, instance type, and capacity type.
- [ ] Processes cover AMI/image patching, drift, expiration, and node refreshes.
- [ ] Rollbacks tested for `NodePool` edits that leave Pods unschedulable.
- [ ] Clear incident on-call and escalation paths cover storage, network, and cloud teams.
- [ ] Authorized staging/lab environments exist for testing without touching production.

## 23. Common Misconceptions

| Misconception | Accurate Reality |
| --- | --- |
| "When HPA adds Pods, Kubernetes adds worker nodes automatically." | HPA changes replicas; node automation is a distinct controller/infra layer. |
| "90% node CPU always makes the node autoscaler add nodes." | Triggers rely primarily on Unschedulable Pods failing request/constraint checks. |
| "Any Pending Pod means adding nodes fixes it." | Could be image pull, PVC topology, labels/taints, quotas, or app errors. |
| "CPU limits determine whether Pods fit a node." | Scheduler evaluates resource requests and placement constraints. |
| "Low `kubectl top` CPU proves the scheduler is wrong." | Requests/allocatable reservations differ from runtime usage. |
| "Adding any node resolves `Insufficient cpu`." | New nodes must match requests, taints, architecture, and topology. |
| "CA creates arbitrary VM shapes dynamically." | CA normally resizes predefined node groups/templates. |
| "CA scale-from-zero always works out of the box." | Relies on provider integration and complete template metadata. |
| "Karpenter provisions capacity unconstrained by policy." | Strictly bounded by `NodePools`, `NodeClasses`, quotas, and offerings. |
| "`EC2NodeClass` works across AKS and GKE." | AWS-specific resource; non-portable across clouds. |
| "`NodePool` weight splits traffic 90/10." | Governs provisioning/pool priority, not HTTP routing. |
| "You should create `NodeClaims` manually per Pending Pod." | Controllers manage `NodeClaim` lifecycles automatically. |
| "All Karpenter releases share identical API fields." | Always verify served CRDs, versions, and schemas. |
| "ARM Pods scale cleanly even if pools allow only x86." | Node architecture must match Pod selectors and container images. |
| "`WaitForFirstConsumer` moves zonal PVs across zones dynamically." | It delays initial binding to pick topology—it never migrates data later. |
| "Once a new node is Ready, the app is Ready." | CNI/CSI, image pulls, app startup, and readiness still take time. |
| "Spot nodes are always cheap and guaranteed." | Stock fluctuates and providers reclaim Spot instances anytime. |
| "Disruption budgets prevent all node failures." | They regulate voluntary controller actions, never hardware crashes. |
| "PDBs act as Karpenter's node-deletion budget." | PDBs apply per Pod; `NodePool` budgets govern controller node disruption. |
| "PDB `minAvailable=2` on 2 replicas doesn't affect scale-down." | It blocks voluntary evictions entirely when only 2 Pods exist. |
| "RWO volumes jump zones seamlessly on reschedule." | Bound by backend attach mechanics and `PV.spec.nodeAffinity`. |
| "CA and Karpenter can never share one cluster." | They can coexist when capacity ownership scopes do not overlap. |
| "More autoscalers react faster." | Overlapping ownership creates contention and churn. |
| "`minSize=0` means zero infrastructure cost." | Load balancers, disks, networks, and control planes still incur charges. |
| "HPA `maxReplicas` needs no alignment with node caps." | HPA can ask for more Pods than node ceilings allow. |
| "Scaling replicas in shared production makes a harmless lab." | Triggers real cloud bills and risks neighbor degradation. |
| "Deleting a Kubernetes Node object stops the cloud VM." | Cloud VM lifecycles can decouple, risking orphaned instances or lost data. |
| "`FailedMount` Pods need more compute nodes." | Often caused by CSI/volume topology; extra nodes miss the root cause. |
| "Frequent node rotation always means a Karpenter bug." | Could be drift, expiration, Spot preemption, or consolidation configs. |
| "Optimizing autoscaler spend requires checking only CPU." | Factor in requests, packing, SLOs, preemptions, storage, and networking. |
| "Generous cloud quotas guarantee successful scaling." | Still requires IAM, subnets/IPs, offerings, healthy `NodeClasses`, bootstrap, CNI/CSI. |
| "Nodes stuck `NotReady` for minutes mean scale-up failed to trigger." | Launch may have succeeded while bootstrapping or CNI broke. |
| "Consolidation always removes nodes with zero downtime." | Requires graceful termination, PDBs, spare replicas, and safe state handling. |
| "Node autoscaling gives a single stateful Pod HA." | Requires replication, fencing, backups, and failure-domain distribution. |

## 24. Self-Assessment Questions

1. Which three distinct layers of state do HPA, VPA, and node autoscaling modify?
2. Why does HPA showing `desiredReplicas=10` with only 6 Running Pods not automatically prove an HPA bug?
3. Does the scheduler evaluate CPU **requests** or **runtime usage** when checking Pod fit?
4. How do Node `Capacity` and `Allocatable` differ?
5. Why do DaemonSets shrink usable compute below raw new-node hardware specs?
6. Name at least five causes of Pending Pods that adding worker nodes cannot fix.
7. Which unit does Cluster Autoscaler resize to adjust cluster capacity?
8. How does CA select a node group when Pods specify exact architectures or availability zones?
9. What template metadata does scale-from-zero need to simulate scheduling cleanly?
10. What roles do Karpenter **`NodePool`**, **`NodeClass`**, and **`NodeClaim`** play?
11. Why isn't `EC2NodeClass` portable across every cloud platform?
12. What causes a Karpenter `NodeClaim` to provision while the resulting Node fails to become Ready?
13. Why is `NodePool` weight distinct from HTTP service load balancing across backends?
14. Compare instance-shape selection between CA node groups and Karpenter `NodePools`.
15. What do **`NodePool` limits** and node-group **`maxSize`** guard against, and which cloud costs escape them?
16. If a Pod requires **`arm64`** while `NodePools` permit only **`amd64`**, should the autoscaler launch a node?
17. If a PVC lives strictly in **`zone-a`**, what happens if an autoscaler launches a node in `zone-b`?
18. How do **consolidation**, **drift**, and **expiration** differ in Karpenter?
19. How do Karpenter disruption budgets, PDBs, and Deployment `maxUnavailable` differ in scope?
20. How does a PDB with `minAvailable=2` and exactly two Ready Pods impact scale-down?
21. Why should you never force-detach an RWO volume just to hurry node removal?
22. Why do Spot/preemptible pools require On-Demand fallback and graceful shutdown handling?
23. When a new node reports Ready yet Pods stick in `ContainerCreating`, what should you inspect?
24. HPA desired replicas climb while `kubectl top nodes` stays low—how do you explain this?
25. If a subnet exhausts free IPs, does raising the `NodePool` CPU cap help?
26. Why can `maxPods`/IPAM/CNI cap Pod density before CPU runs out?
27. Can a Pod requesting 1.5Gi memory schedule onto a node with 1Gi allocatable free even if live usage is tiny?
28. When both CA and Karpenter run in one cluster, what ownership boundaries must be verified?
29. Why can node autoscaling never substitute for app readiness probes or Service EndpointSlices?
30. How do node boot latency and Java warm-up combine to impact SLOs?
31. In the lab, why is **4 tiny Pods fitting on existing nodes** a completely valid success case?
32. Why must you never deploy a 1,000-replica load test to "poke the autoscaler" in shared clusters?
33. At which layers do Kubernetes `ResourceQuota` and cloud service quotas operate?
34. List five causes besides CPU usage that keep nodes from scaling down after a spike ends.
35. When Karpenter reports `NodeClass` not Ready, which provider settings must you check?
36. Why shouldn't you blindly copy a Karpenter `NodePool` YAML across clusters running different CRD versions?
37. Outline how to measure elapsed time from `FailedScheduling` to Node Ready to Pod Ready.
38. For an app using one RWO PVC requiring multi-zone HA, what can node autoscaling handle vs. not handle alone?
39. How do inflated resource requests drive cloud compute costs up?
40. Why do overly tiny requests trigger OOMs or CPU throttling without prompting node scaling?
41. When should teams maintain warm minimum capacity instead of relying on scale-from-zero?
42. During a production Pending-Pod incident, what sanitized facts should go to the platform team for fast, safe triage?
43. Why is force-deleting Nodes or `VolumeAttachment` finalizers to test scale-down dangerous?
44. Besides total node count, what metrics evaluate whether a node autoscaler performs well?
45. Before choosing CA, Karpenter, or provider-managed automation, what infrastructure traits must you verify?

**Key takeaway:** **Node autoscaling expands Kubernetes compute when valid Pods fail scheduling due to resource requests or placement constraints; it is not HPA and does not react purely to runtime CPU usage.** **Cluster Autoscaler** resizes predefined **node groups**, while **Karpenter** provisions flexible instances via **`NodePools`, provider-specific `NodeClasses`, and `NodeClaims`**. Neither tool bypasses **requests/allocatable math, taints, affinities, PV topology, subnet IPs, CSI limits, quotas, IAM, disruption safety, or app readiness**. Pick tooling matching your **real platform**, instrument the full chain **Pod Pending → capacity provision → Node Ready → Pod Ready**, govern **cost and disruptions**, and test node changes only in authorized environments.
