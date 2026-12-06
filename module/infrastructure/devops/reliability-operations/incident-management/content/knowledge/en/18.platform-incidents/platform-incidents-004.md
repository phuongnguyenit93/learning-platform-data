# Identifying Quota Limits, API Rate Limits, and Cluster Resource Exhaustion

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish **quota** (authorized resource budget), **rate limit/throttling** (API call rate caps), **capacity exhaustion** (depleted physical/logical resources), and **scheduling constraints** (inability to place workloads even when resources exist elsewhere).
- Pinpoint error origins across **Kubernetes admission, scheduler, kubelet, CNI, CSI, autoscalers, cloud APIs, gateways, or dependent services**, rather than guessing solely from HTTP 403/429/503 or `Pod Pending`.
- Read `ResourceQuota`, `LimitRange`, `requests/limits`, `node allocatable`, `FailedScheduling`, `FailedCreate`, `HPA`, PVCs, Pod/IP limits, and signs of CPU, RAM, disk, or cloud quota exhaustion accurately.
- Interpret **HTTP 429 Too Many Requests**, `Retry-After`, window/concurrency limits, API Priority and Fairness (APF), retry/backoff/jitter, and retry storm risks.
- Calculate headroom, remaining quota, survivability upon node/AZ loss, and capacity fragmentation risks using explicit unit-based examples.
- Diagnose multi-layer failure chains such as **HPA wants to scale → quota blocks Pods → autoscaler lacks nodes → cloud API throttles → user errors spike**.
- Choose **low-destruction, guarded** mitigations: load shedding, business-flow prioritization, backpressure, valid resource config adjustments, authorized capacity/quota expansion, data protection, and retry controls.
- Organize **Incident Command**, perform functional/authority escalation, handle emergency communications, verify recovery, and run blameless postmortems.
- Write runbooks, pseudo-policies, and drill scenarios to prevent recurring resource-limit incidents.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capability from **detection, impact triage, and Incident Command to investigation, mitigation, and recovery verification**, combined with **emergency communications, blameless postmortems, runbook improvements, and response drills**. For capacity/quota incidents, red infrastructure gauges are triggers for investigation; **user impact and data correctness** still determine urgency.

> **Principle:** Having sufficient quota **does not guarantee** machines or IP addresses exist to allocate. Low current CPU usage **does not guarantee** the scheduler can place more Pods. HTTP 429 **does not by itself prove** the application is overloaded; it may come from a cloud API, API server, or gateway enforcing limits. Find **the actual binding constraint** before choosing to raise quotas, scale, or retry.

## 1. Four Commonly Confused Limit Types

### 1.1. Quota: Permission to Consume Resources

**Quota** is an administrative cap applied to a scope such as a namespace, cloud account, project, region, or resource type. Examples:

- A namespace may only request total `requests.cpu` up to a set threshold.
- A namespace may only hold up to a certain number of Pods, PVCs, or LoadBalancer Services.
- A cloud account caps vCPUs by instance family, number of LBs, public IPs, or storage capacity.
- A SaaS service enforces object counts or storage limits under a plan.

When quota is exceeded, **creating or scaling resources** may be rejected even though nodes or underlying systems still have physical capacity. Remaining quota also does not mean valid placement locations retain enough physical capacity.

### 1.2. API Rate Limits: Rate and Fairness

**Rate limits** govern request rate, concurrency, or traffic volume within a time window; they can vary by account, API, token, method, region, or priority level.

Examples:

- A provider limits how often VMs can be launched or LBs updated per interval.
- The Kubernetes API server applies load controls; APF may queue or reject requests under certain conditions.
- An application gateway returns HTTP 429 to protect backends or enforce customer contracts.
- A third-party vendor limits total requests/minute and concurrent connections.

**Retrying faster does not increase limits**—in fact, it can prolong incidents and trigger load storms.

### 1.3. Capacity Exhaustion: Actual Resources Depleted

This occurs when physical or logical resources **can no longer satisfy demand** where needed, for example:

- Nodes have no allocatable CPU/memory left matching requests.
- Physical RAM hits pressure, triggering process OOMs or Pod evictions.
- Nodes exhaust ephemeral storage, inodes, PIDs, file descriptors, or sockets.
- Subnets/CNI run out of IP addresses for Pods.
- Storage backends hit IOPS, throughput, volume-attachment, or latency limits.
- An AZ/instance family runs out of inventory even when the account retains quota.
- Database connection pools/queue brokers exhaust capacity for incoming requests.

### 1.4. Placement/Constraints: Resources Exist Yet Cannot Be Used

A Pod can stay `Pending` even when total cluster CPU looks ample because:

- Remaining capacity sits on nodes in the **wrong zone**.
- `nodeSelector`, taints/tolerations, anti-affinity, or topology spread block placement.
- A PersistentVolume carries node affinity/zone locality.
- Nodes have RAM left while per-node CPU is fragmented, leaving no single node big enough for one large Pod.
- Specialized ResourceClasses, GPUs, architectures, or runtime capabilities are missing.

**Free CPU across a whole cluster cannot be automatically summed to fit a Pod requiring contiguous CPU on one node.**

### 1.5. Quick Distinction Table

| Limit Type | Indicative Signals | Core Questions | Typical Owners Needed |
| --- | --- | --- | --- |
| **ResourceQuota/admission** | `exceeded quota`, `FailedCreate` | What quota scope, `used`/`hard`, and which object was rejected? | Namespace/service owner + Platform |
| **Cloud service quota** | Provider rejects instance/LB/IP creation | Which account/region/family limit was hit? | Cloud/Platform + authorized approver |
| **API throttling** | HTTP 429, `Retry-After`, SDK `Throttling` | Who emitted it, what limit key, are retries amplifying? | API owner/Platform/Provider |
| **Scheduler capacity** | `FailedScheduling: Insufficient cpu/memory` | Which nodes fit requests, is capacity fragmented? | Platform/SRE |
| **Node runtime pressure** | `OOMKilled`, `Evicted`, `DiskPressure` | Have usage and node conditions crossed safe thresholds? | Platform + workload owner |
| **Network/IP** | Pod sandbox/CNI failures, IP exhaustion | Which pool/subnet/ENI/CNI allocation ran dry? | Network/Platform/Cloud |
| **Storage** | Attach/mount errors, I/O latency, PVC Pending | Is volume count, zone, IOPS, or quota binding? | Storage/DB + Platform |
| **Placement constraints** | Affinity/taint/PVC mismatch | Why is existing capacity invalid for the Pod? | Platform + service/data owner |

## 2. Resource Scaling Lifecycle Map

An application capacity expansion request can traverse multiple independent systems, each carrying its own limits.

~~~mermaid
flowchart TD
    U["User load rises / SLI degrades"] --> H["HPA / service owner requests more replicas"]
    H --> R{"Admission and namespace ResourceQuota"}
    R -- "Blocked by quota" --> X["FailedCreate / exceeded quota"]
    R -- "Allowed" --> S{"Scheduler finds suitable node?"}
    S -- "No" --> C["FailedScheduling / Pod Pending"]
    C --> A["Node autoscaler / operator requests node"]
    A --> Q{"Cloud quota + API rate limit + AZ capacity"}
    Q -- "Quota / 429 / out of capacity" --> B["Unable to create node"]
    Q -- "Success" --> N["New node / CNI IP / CSI volume"]
    N --> S
    S -- "Yes" --> P["Pod runs and reaches readiness"]
    P --> E["Service / EndpointSlice / LB routes traffic"]
    E --> V["Verify user SLIs, downstream, data"]
    X -. "Must address true limit" .-> R
    B -. "Needs quota, cooldown, capacity alternative" .-> Q
~~~

This diagram is **conceptual**; not every cluster uses HPA or a node autoscaler. Cloud controllers/APIs may provision nodes differently, and API throttling can happen at **any control step**.

### 2.1. Three Questions to Find the Bottleneck

1. **Is the desired object allowed to be created?** If not, check admission/`ResourceQuota`, policies, RBAC, provider quotas.
2. **Was the object created yet unable to run?** If so, check scheduler, node capacity, CNI, CSI, images, runtime.
3. **Is the workload running yet customers still fail?** If so, check readiness, Service/LB, saturation, databases/queues, and data-plane API rate limits.

Separate **where symptoms appear** from **the first constraint blocking progress**. For instance, a Pod Pending due to quota may, once quota is raised, switch to failing for missing IPs; that does not mean the quota fix was wrong—it revealed a second constraint.

## 3. Impact Triage and Activating Incident Command

A quota nearing its threshold in staging may be a capacity-planning ticket. A cloud quota blocking scale while production Checkout API loses transactions may require Sev1 under approved severity matrices.

### 3.1. Determine Impact Instead of Looking Only at Quota Percentage

- Which customer flows are affected: login, checkout, queue processing, data writes?
- Are success-rate, latency, and correctness SLIs degrading?
- Are requests **intentionally throttled** to protect the service, or are real transactions failing?
- How much time remains before complete capacity exhaustion based on grounded trends?
- Does the cluster still hold **N-1 redundancy** or survive the next AZ loss?
- Do stateful workloads face risks of **losing quorum, failing writes, or duplicating transactions**?
- Is API throttling blocking **emergency recovery**, resource creation, LB updates, or observability?
- Without immediate action, will impact escalate faster than normal remediation time?

### 3.2. Illustrative Response Levels

| Condition | Policy-Aligned Response Direction | Notes |
| --- | --- | --- |
| Namespace reaches 80% quota, slow growth, zero service impact | Capacity ticket with owner/deadline | Do not wake on-call unnecessarily without near-term risk |
| Deployment cannot create new Pods while traffic still has headroom | Platform + service owner triage | Check redundancy risks and release progress |
| HPA fails to scale, checkout SLIs drop sharply | Incident, possibly Sev1 if criteria met | Mitigate impact in parallel with resolving quota |
| Provider API 429 blocks creating recovery VMs | Platform/cloud escalation, IC if impact substantial | Retry per policy, prepare fallback options |
| Pod IPs exhausted in AZ serving critical traffic | Multi-team incident | Engage Network/CNI, quota, and subnet owners |
| Storage exhausts write capacity, risk of corrupt/duplicate data | Critical incident due to data impact | Engage DB/Storage SME; avoid state-breaking commands |

These are **teaching examples**, not a specific company's severity matrix.

### 3.3. Roles to Assign

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Classify impact, divide work, announce decisions/owners, maintain timeline and communications |
| **Technical lead / SRE** | Identify bottlenecks, weigh options and change risks |
| **Service owner** | User-facing SLIs, business journeys, degraded mode, retries/idempotency |
| **Kubernetes/Platform SME** | Quotas/LimitRanges, scheduler, HPA, autoscaler, node pressure, topology |
| **Cloud provider liaison** | Service quotas, API rate limits, region/AZ capacity, support requests |
| **Network/CNI SME** | Subnet IPs, Pod address allocation, LB/DNS, and routes |
| **Storage/Database SME** | PVCs, CSI, volumes/IOPS, quorum, and transaction correctness |
| **Communications lead** | Stakeholder/customer updates separating knowns and unknowns |
| **Authority/manager** | Budget decisions, quota increases, priority shifts, or business trade-offs beyond operational authority |
| **Scribe** | Evidence, state changes, operators, impacts, and open items |

The IC does not automatically hold authority to **expand cloud budgets, bypass security limits, or accept data loss**. When decisions exceed operational authority, invoke management/authority escalation alongside functional escalation.

## 4. Diagnosing by Error Origin

Common status codes carry **different meanings depending on origin**. Acting correctly requires knowing **which API/endpoint emitted the error** and whether the call was provisioning resources or serving customers.

### 4.1. Signals and Verification Table

| Signal | Potential Sources | What to Read | Do Not Infer |
| --- | --- | --- | --- |
| **HTTP 429** | Gateway, cloud API, Kubernetes API server, vendor | Response headers/body, endpoint, API method, identity, rate policy | Every 429 means the app is overloaded |
| **HTTP 403** | RBAC/IAM, admission, quota, or policy | Detailed message/code, audit logs, `used`/`hard` if relevant | Every 403 is quota |
| **HTTP 503** | App, gateway, LB, provider | Status emitter, healthy backends, SLIs/downstream | CPU is always the cause |
| **Timeout** | Network, API queue, DB, app, provider | Connect/read timeouts, traces, server latency, and retries | "Increasing timeout" definitely fixes it |
| **Too many requests** | Rate limiter or concurrent request cap | Caller, window/threshold, and retry/backoff | Should immediately retry endlessly |
| **Exceeded quota** | Kubernetes admission or cloud service quota | Resource type, scope, account/namespace | Increasing quota provides physical capacity |
| **Insufficient cpu/memory** | Scheduler | Requests and per-node allocatable | Namespace quota was exceeded |
| **FailedCreate** | ReplicaSet/Job/controller when object creation is rejected | Controller events, admission error | App Pod crashed |
| **Pod Pending** | Scheduler/PVC and placement | Pod conditions/events, quota, CSI | Scheduler is broken |
| **OOMKilled / Evicted** | Container/node memory/disk/PID pressure | Pod last state, node pressure, usage | Must scale replicas at all costs |
| **IP allocation failed** | CNI/subnet/network controller | Pod sandbox events, CNI logs, subnet/IP metrics | Cluster has CPU so Pods must schedule |
| **Volume attach limit** | CSI/node/cloud block storage | CSI events, attachment count, PV zone | `PVC Bound` means mount works |

### 4.2. Never Read HTTP Codes Without Messages

A `Forbidden` error may be an **RBAC denial**. Kubernetes quotas can also cause create requests to fail as forbidden with an `exceeded quota` message. Decisions differ completely:

- **RBAC:** grant valid permissions to the right principal; do not touch quotas.
- **ResourceQuota:** analyze `used`/`hard` and namespace owners.
- **Admission policy:** policy engine/security policy blocks configuration; never bypass just to move faster.
- **API 429:** throttle requests and check limits/recovery mechanics; do not raise CPU quotas from misreading the name.

Record **request IDs, resource/object, namespace, principal, timestamp, error code, and storable message details**; protect tokens and sensitive data.

## 5. First-10-Minutes Workflow: Safe and Evidence-Rich

The intervals below are a **practice framework**, not a universal SLA.

| Illustrative Window | Questions | Output |
| --- | --- | --- |
| **0–2 min** | Who ACKed, how are customer SLIs/data affected? | Incident ID, provisional severity, coordinator |
| **2–4 min** | Do errors come from admission, scheduler, kubelet, network, storage, or cloud API? | Error source and top candidate hypotheses |
| **4–6 min** | Which quotas have `used/hard` near ceiling, how are requests/allocatable, nodes/IPs/PVCs? | Bottleneck/recoverability map |
| **6–8 min** | Any recent changes, how much is HPA/autoscaler trying to grow? | Timeline and testable cause |
| **8–10 min** | How to reduce impact without causing a secondary outage? Who approves? | Plan, owner, guardrails, update cadence |

During a Sev1, workstreams run in parallel and the IC selects safe actions early; **do not wait a full 10 minutes** to mitigate if valid steps are already clear.

### 5.1. Pre-Command Checklist

- Confirm exact **cluster/context, namespace, account/region/AZ, and service**.
- Check permissions; never borrow another person's account or token.
- Separate **read commands** from state-changing commands.
- Never paste secrets, account numbers, or customer data into broad-access chats.
- Record snapshots and timestamps before scaling/tuning/rerouting.
- Never break healthy serving workloads merely to test a hypothesis.

## 6. Kubernetes `ResourceQuota`: Namespace Usage and Limits

`ResourceQuota` governs total resources/objects a namespace may consume across configured resource types. It is typically enforced at admission when creating/updating objects via the API.

### 6.1. Read-Only Checks

~~~bash
# Confirm cluster before inspecting.
kubectl config current-context

# Read existing ResourceQuotas in namespace.
kubectl get resourcequota -n <namespace>
kubectl describe resourcequota -n <namespace>

# View detailed config if authorized.
kubectl get resourcequota -n <namespace> -o yaml

# Cross-check workloads and controller events.
kubectl get deployments,replicasets,pods -n <namespace> -o wide
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

`kubectl get` and `describe` are read queries; RBAC read access is still required. Output from `-o yaml` can contain internal annotations/metadata—share only via approved channels.

### 6.2. Meaning of `hard` and `used`

- **Hard:** configured cap for a resource/object type.
- **Used:** amount currently accounted against the quota mechanism.
- **Remaining:** `hard - used` **per quota unit**, which does not automatically translate into runnable Pods.
- Quotas can target `requests.cpu`, `requests.memory`, `limits.cpu`, `persistentvolumeclaims`, `pods`, `services.loadbalancers`, and other items per cluster/API config.

`ResourceQuota` does not measure instantaneous CPU usage to enforce `requests.cpu`. Two Pods each using 5% CPU still consume their declared request budget.

### 6.3. Quota Example from Simulated Output

~~~text
Namespace: payments
ResourceQuota: compute-budget

Resource           Used       Hard
requests.cpu       7         8
requests.memory    14Gi      16Gi
pods               18        20
~~~

Suppose each new Pod requests `500m CPU` and `512Mi memory`:

- Remaining CPU quota: `8 - 7 = 1 CPU` → max **two 500m Pods** by CPU quota alone.
- Remaining memory quota: `16Gi - 14Gi = 2Gi` → max **four 512Mi Pods** by memory quota alone.
- Remaining Pod-count quota: `20 - 18 = 2 Pods` → max **two Pods** by object count alone.
- Combined limit at the **quota layer**: at most **two Pods** assuming all else stays unchanged.

**You still cannot conclude two Pods will run.** Scheduler, node allocatable, zone affinity, CNI IPs, CSI volumes, admission policies, and image pulls can still block them.

### 6.4. `ResourceQuota` Differs from `LimitRange`

| Mechanism | Scope | Effect |
| --- | --- | --- |
| **ResourceQuota** | Total namespace budget across resources/objects | Admission can reject objects/updates pushing totals over quota |
| **LimitRange** | Min/max/default/ratio rules for requests/limits on containers, Pods, or PVCs | May inject defaults or reject out-of-bounds requests |
| **Resource request** | Declared demand of a Pod/container | Used for scheduling and quota/resource accounting |
| **Resource limit** | Runtime CPU/memory/other cap | CPU throttling, OOMs, and runtime risk |
| **Node allocatable** | Node resources available for Pod allocation | Evaluated by scheduler when placing workloads |

### 6.5. Frequently Misread Errors

- `exceeded quota` in **ReplicaSet** events explains **failure to create Pods**, unlike already-created Pods sitting `Pending` in the scheduler.
- If a quota requires explicit requests/limits and a Pod omits them without LimitRange defaults, admission can reject creation.
- Old Pods not yet terminated/removed from quota accounting can hold budget during rollout surges.
- When multiple namespaces share a cluster, one namespace having remaining quota **does not prove the cluster has free CPU**.
- Hitting object/request quota ceilings does not prove a service is failing; inspect user impact and redundancy.

## 7. `LimitRange`, `requests/limits`, and Scheduling Impact

### 7.1. Observation Commands

~~~bash
kubectl get limitrange -n <namespace>
kubectl describe limitrange -n <namespace>

kubectl describe pod <pod-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>

kubectl get resourcequota -n <namespace>
kubectl describe resourcequota -n <namespace>
~~~

### 7.2. Why Do Requests Matter?

The scheduler compares `requests` against `allocatable` node resources and placement constraints. Current CPU utilization is not proof a new Pod fits.

Example:

- A node has `allocatable.cpu = 4`.
- Total CPU requests of existing Pods equal `3.5 CPU`.
- `0.5 CPU` remains by requests; a Pod requesting `1 CPU` cannot be placed here even if `kubectl top` shows low actual CPU usage.

That is the difference between **committed capacity** and **consumed capacity**. Arbitrarily lowering requests just to squeeze Pods past the scheduler can oversubscribe nodes, causing latency or OOMs under peak load.

### 7.3. Memory Requests and Memory Limits

- **Memory requests** drive scheduling and QoS/eviction behavior per config.
- **Memory limits** can cause containers to be OOM-killed when exceeded.
- Node `MemoryPressure` can trigger kubelet evictions beyond single-container OOMs.
- Low average memory usage does not guarantee peaks, caches, heaps, or batch loads are safe.

Never raise memory limits or lower requests blindly because of "Pod Pending"; examine **node allocatable, peak usage, and application requirements**.

## 8. Node CPU/RAM Exhaustion and Resource Fragmentation

### 8.1. Sources to Cross-Check

~~~bash
# Status, allocatable, taints, and allocated requests.
kubectl get nodes -o wide
kubectl describe node <node-name>

# Usage metrics if Metrics API works.
kubectl top nodes
kubectl top pods -n <namespace>

# Pod placement on a specific node.
kubectl get pods -A -o wide \
  --field-selector spec.nodeName=<node-name>
~~~

`kubectl top` depends on the Metrics API. If it errors, never assume nodes are "healthy because no metrics"; use alternate agent/provider telemetry where available.

### 8.2. Per-Node Capacity Differs from Cluster-Wide Capacity

Suppose three nodes A/B/C each have `500m CPU` and `1Gi memory` remaining by requests. A new Pod requests `1 CPU` and `512Mi`.

~~~text
Total remaining CPU across 3 nodes = 0.5 + 0.5 + 0.5 = 1.5 CPU
CPU needed by new Pod              = 1.0 CPU

Cluster total looks enough, yet:
  A has only 0.5
  B has only 0.5
  C has only 0.5

=> No single node satisfies the 1 CPU request.
~~~

This is **resource fragmentation**; the scheduler cannot pool CPU across multiple nodes for one standard Pod. Adding a suitable node or optimizing packing/requests per policy can solve it; raising namespace quota **does not create a new node**.

### 8.3. Resources Worth Tracking

| Resource | Exhaustion Symptoms | Impact |
| --- | --- | --- |
| **CPU** | Throttling, latency, scheduler `Insufficient cpu` | Slow requests, unschedulable Pods |
| **Memory** | `OOMKilled`, `MemoryPressure`, evictions | Crashes/restarts, fewer serving Pods |
| **Ephemeral storage** | `DiskPressure`, `Evicted`, full filesystems | Logs/cache/tmp writes fail, Pods evicted |
| **PID/processes** | `PIDPressure`, unable to fork/spawn processes | Pods/apps fail to start/fork |
| **File descriptors/sockets** | `too many open files`, connect failures | Apps/gateways fail to open connections |
| **Conntrack/NAT** | Connection drops, timeouts under peak | Can look like network or app bugs |
| **Pod slots/node** | Node reaches max allowed Pods | Scheduler cannot place Pods even with free CPU/RAM |
| **GPU/extended resources** | Missing specialized hardware/architecture | Specialized workloads stay Pending |

Not all of these are captured by one metric or `kubectl top`. Observability is needed across OS, runtime, cloud, and application layers.

## 9. Pod Density, CNI, Subnets, and IP Exhaustion

A Pod needs compute resources, yet also depends on **network sandbox creation and IP address allocation**.

### 9.1. Separating Three IP/Pod Limits

1. **Node Pod capacity:** configured/supported max Pod count per node, not just CPU.
2. **CNI allocation:** number of addresses or interfaces the plugin can assign per design.
3. **Subnet/overlay address pool:** usable IPs left in the corresponding range/subnet.

A node with idle CPU/memory still cannot run more Pods once Pod slots or CNI/IP pools are exhausted. Exact usable IPs and per-NIC/instance limits depend on **provider, CNI mode, underlay/overlay networking, and cluster configuration**—no single number applies universally.

### 9.2. Typical Signals

| Symptom | Layer to Inspect | Key Distinction |
| --- | --- | --- |
| `FailedScheduling: Too many pods` | Scheduler/node pod capacity | Pod unscheduled because node hit Pod cap |
| `FailedCreatePodSandBox` | Kubelet/CNI/runtime | Pod scheduled to node yet network sandbox failed |
| Cannot allocate IP to Pod | CNI, subnet, IPAM, cloud network | Free CPU does not help if IP pool is dry |
| Only one AZ fails Pod creation | Per-zone subnet or node group | Do not generalize to cluster-wide failure |
| Missing LB target registration | Controller/network/LB quota | Ready Pod does not guarantee traffic path |
| Burst of Pods temporarily exhausts IPs | Rollout surge/scale burst | Check surge headroom and IP release lag |

### 9.3. Evidence-Backed Diagnosis

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>

kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>

# Pod events usually record sandbox/CNI errors when they occur.
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

Cross-check **CNI logs/metrics, subnet free addresses, ENI/IPAM allocations, and cloud service quotas** within Platform/Network access boundaries. Never expand CIDRs or swap CNIs mid-incident on a hunch about missing IPs: such edits affect cluster-wide routing and policies.

## 10. Exhausting Ephemeral Storage, Inodes, PIDs, and OS Resources

**DiskPressure** may appear when a node runs short of ephemeral storage or crosses eviction thresholds per configuration; exact causes require inspecting node conditions and metrics.

### 10.1. Symptoms and Diagnosis

- Pods `Evicted` due to insufficient `ephemeral-storage`.
- Containers unable to write logs, tmp, or cache; read-only filesystems.
- Image garbage collection failing to reclaim enough space.
- `PIDPressure` blocking new process/container creation.
- `too many open files` or socket exhaustion from applications.
- Log storms during an incident filling disks even faster.
- Runtime storage filling up even though application PersistentVolumes have space.

### 10.2. OS/Linux Observation Commands When Authorized

~~~bash
# Observe only on authorized hosts/VMs.
date -Is
uptime
df -h
df -i
free -h
uptime

# Subject to runtime/systemd and access permissions.
journalctl -k --since "30 minutes ago" --no-pager
systemctl status kubelet --no-pager
~~~

`df -h` measures block space, while `df -i` measures inodes. Either can exhaust independently. Never ad-hoc delete logs, images, volumes, or runtime directories; you risk erasing incident evidence or breaking running containers.

### 10.3. Guardrails for Protection

- Identify **the path/owner driving rising usage**, distinguishing temporary files from critical data.
- Curb excessive log churn via approved configs where reasonable, yet **never delete incident evidence**.
- Rely on log retention/rotation, image GC, and node maintenance per runbooks.
- If replacing nodes, verify stateful volumes/leaders and surviving-zone capacity.
- Configure leading alerts based on resource depletion rate and lead time to act, not arbitrary percentage thresholds alone.

## 11. PVCs, CSI, Volume Count, and Throughput/IOPS Limits

Storage carries separate **provisioning quotas**, **attached-volume limits**, **topology**, and **I/O capacity**. None substitutes for another.

### 11.1. Layers to Separate

| Layer | Example Limit | Symptom |
| --- | --- | --- |
| **Namespace PVC quota** | PVC count or total `requests.storage` | New PVC creation rejected by admission |
| **StorageClass/provisioner** | Volume type, binding mode, backend quota | PVC Pending, provisioning failed |
| **PV topology** | Volume pinned to specific AZ/node | Pod fails to schedule/mount where capacity exists |
| **Volume attach limit** | Node/VM or provider cap on disk count | AttachVolume error, Pod stuck |
| **Storage IOPS/throughput** | Read/write/latency ceilings | DB latency, slow fsync, queue backlog |
| **Filesystem** | Space/inode exhaustion or read-only | Process cannot write despite Running Pod |
| **Distributed storage quorum** | Insufficient voting members or replicas | Write path unavailable, consistency risk |

### 11.2. Inspection Commands

~~~bash
kubectl get pvc -A
kubectl get pv
kubectl get storageclass

kubectl describe pvc <pvc-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>

kubectl get statefulsets -n <namespace> -o wide
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

`PVC Bound` only proves the claim bound to a PV; it does not prove working I/O or committed transactions. For volumes on isolated nodes, never `force-detach` or `force-delete` before assessing **fencing, writer/quorum, and consistency**.

### 11.3. Larger Disks Do Not Guarantee Higher Throughput

Volume types may cap IOPS/throughput independently of capacity. Expanding from 100 GiB to 200 GiB **does not automatically double throughput**; it depends on service tier and provider configuration. Check I/O latency, throttling, queue depth, provisioned throughput limits, and application behavior.

## 12. Cloud Limits: Quotas, APIs, and Regional Capacity

### 12.1. Common Cloud Limits

- vCPU/instance counts by family, region, or account tier.
- Node/VM, node pool, autoscaling group, or resource group counts.
- Public IPs, network interfaces, subnet addresses, route/NAT resources.
- Load balancers/listeners/target groups and targets per group.
- Block volumes, snapshots, provisioned IOPS, or storage service capacity.
- Managed database/queue request rates or connection caps.
- Cloud API operation limits; request/burst rates and concurrency caps.
- Resource counts per project/tenant, budget/cost guardrails.
- Actual per-AZ/instance-type inventory the provider can allocate.

**Limit scope matters greatly:** the same quota name can apply per **account, region, project, resource family, or API operation**. Never extrapolate from one region to another without checking provider policy.

### 12.2. Remaining Quota Does Not Mean Available Inventory

Example:

- An account retains **20 vCPUs** under quota.
- Yet AZ A has zero inventory left for the required instance type, or its subnet lacks free IPs.
- The node autoscaler calls the cloud API to launch a VM and gets **insufficient capacity**, not exceeded vCPU quota.

Raising vCPU quota will not create physical hardware in an exhausted AZ or satisfy instance-type constraints. You may need **a different instance type, another zone, pre-reserved capacity**, or controlled load shedding, provided architecture and data allow.

### 12.3. When to Request a Quota Increase?

Requesting higher quota makes sense when:

1. Quota is verified as the actual bottleneck via error codes and usage.
2. Underlying physical capacity, subnets, networking, and downstream systems suffice.
3. Cost, budget limits, permissions, and security are approved.
4. Expected lead time is factored in, with a fallback if the provider cannot fulfill fast.
5. After the increase, valid resource creation and SLIs are tested.

Never assume providers process quota increases **instantaneously**. During Sev1, run approved load-shedding/alternate-capacity mitigations in parallel.

## 13. API Rate Limits and HTTP 429: Reading the Real Cause

### 13.1. Who Can Return 429?

| Emitter | Target | Handling Direction |
| --- | --- | --- |
| **Public API Gateway** | Client/tenant exceeding rate policy | Customer and API owner check request rate, contract, `Retry-After` |
| **Application** | User, endpoint, tenant, concurrency limit | Backpressure, load prioritization, fairness check |
| **Cloud Management API** | VM/LB/network creation calls throttled | Reduce concurrency, retry per SDK/provider guidance, alternate plan |
| **Kubernetes API server** | Requests rejected when fairness/queues saturate | Inspect APF, request sources, controllers, reduce loop/API pressure |
| **Third-party/vendor API** | Exceeded external service contract limits | Bound retries, cache/batch where appropriate, contact vendor |
| **Service mesh/proxy** | Rate limiting at service network layer | Identify proxy emitting code, policy, and matching quota |

**429 is a response status, not sole proof of a throughput cap.** Some SDKs/providers use proprietary error codes for throttling; some backends return 503 or time out under overload. Read response bodies, request IDs, headers, and provider docs/contracts.

### 13.2. `Retry-After` and Window Limits

HTTP `Retry-After`, when present, may express:

- **Delay in seconds** (delay-seconds).
- **An HTTP-date timestamp** after which the client may retry.

Never assume every `Retry-After` is in milliseconds. And **not every HTTP 429 includes the header**. When absent, apply a defined **bounded backoff policy** for the client/API rather than retrying immediately in a tight loop.

### 13.3. Rate, Burst, and Concurrency

An API may simultaneously enforce:

- **Average rate** in requests/minute.
- **Burst** over short intervals or token buckets.
- **Concurrent requests** or open/in-flight connections.
- **Priority tiers** for certain operation types.
- **Per-tenant/token limits** alongside org-wide caps.

Thus a client sending 1,000 requests in a single second can be rejected even if its per-minute total sits below quota, depending on limiter mechanics. Never design retries around "we still have per-minute quota left" without knowing limiter behavior.

## 14. Kubernetes API Priority and Fairness (APF)

In supported versions/configurations, the Kubernetes API server provides **API Priority and Fairness** to classify and manage requests under control-plane load. Under pressure, requests may be **queued** or **rejected**, sometimes returning HTTP 429.

### 14.1. Signals Commonly Observed

- Rising Kubernetes API request latency, multiple clients timing out.
- Controllers, CI/CD pipelines, or agents continuously calling `list/watch`, `get`, or resource updates.
- `kubectl` queries lagging even while the existing data plane keeps serving.
- Events/metrics showing APF queueing, rejected requests, or rising concurrency.
- Retry loops from operators/automation amplifying load.
- Resetting `watch` connections causing clients to reconnect en masse.
- Overloaded API server/etcd/storage backend or missing quota/IOPS.

**Exact metric names and ability to read flow schemas/priority levels** depend on Kubernetes version, RBAC, and monitoring setup; never assume every cluster exposes identical metrics.

### 14.2. Read-Only Checks When Authorized

~~~bash
kubectl config current-context

# Check API responsiveness via read-only endpoint, if permitted.
kubectl get --raw /readyz

# Read APF resources if supported and authorized.
kubectl get flowschemas
kubectl get prioritylevelconfigurations

# Check for unusual controllers/Pods
# or continuous Pod creation events.
kubectl get deployments -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

If `/readyz` fails, inspect HTTP status, permissions, network path to the API server, and health endpoints; a single query error does not prove Pods/data plane stopped. Never force edits to APF policies mid-Sev1 without understanding blast radius: you risk starving critical control loops.

### 14.3. Safe Ways to Reduce API Load

- Identify the **caller/controller generating excessive requests** via API audits/metrics rather than guessing by Pod name.
- Fix unbounded reconcile/retry loops with the owner.
- Use recommended watches/caches/paginated lists instead of tight polling.
- Reduce concurrency and apply bounded backoff/jitter with retry budgets.
- Prioritize incident-critical requests under **approved policy** rather than self-elevating privileges or starving system flows.
- If control-plane capacity/storage exhaustion is suspected, engage Platform SME; scale control-plane resources only per architecture/provider rules and valid authority.

## 15. Retries, Exponential Backoff, and Idempotency

A classic mistake when throttled is **immediate mass retries**. If 500 clients all receive 429 and retry after exactly one second, they generate a brand-new traffic spike.

### 15.1. Client Design Principles

1. Identify **retryable errors** from API documentation.
2. Honor `Retry-After` when present and valid.
3. Otherwise apply **exponential backoff with jitter**, bounded by time/attempt limits.
4. Use **retry budgets** so a single fault never multiplies into a flood of requests.
5. Cap concurrency and apply queues/backpressure.
6. Distinguish non-retryable errors like bad permissions, fixed quota limits, or validation errors.
7. Avoid retrying **non-idempotent** operations without duplicate-prevention keys/state checks.
8. Enforce overall end-to-end timeouts and fail cleanly when needed.

### 15.2. Illustrative Pseudocode

~~~text
function call_with_bounded_retry(operation, idempotency_key):
    max_attempts = value_from_approved_policy

    for attempt in 1..max_attempts:
        response = operation.execute(idempotency_key)

        if response.success:
            return response

        if not response.retryable:
            return classified_error(response)

        delay = parse_valid_retry_after(response.headers)
        if delay is absent:
            delay = capped_exponential_backoff_with_jitter(attempt)

        if retry_deadline_or_budget_would_be_exceeded(delay):
            return retry_budget_exhausted

        wait(delay)

    return retry_budget_exhausted
~~~

This is educational pseudocode, **not for direct deployment**. Production clients must handle cancellation, context deadlines, concurrent request budgets, observability, and API-specific idempotency semantics.

### 15.3. Why Retries Can Corrupt Data

A timed-out payment request may have **committed at the backend** even though the client never received a response. Re-sending a non-idempotent payment operation can create **duplicate transactions**. On VM/LB provisioning APIs, blind retries can spawn duplicate resources if operations lack idempotency tokens. Always:

- Use idempotency keys/client tokens per provider contract.
- Query operation state before unsafe retries.
- Log request/operation IDs for reconciliation.
- Never treat `HTTP timeout` as proof an operation never ran.

## 16. Quantitative Examples: API Limits, Quotas, and Headroom

### 16.1. Namespace Quota

A namespace has:

~~~text
requests.cpu hard = 8 CPU
requests.cpu used = 7 CPU

Each Pod needs = 0.5 CPU

Remaining CPU budget = 8 - 7 = 1 CPU
=> max 1 / 0.5 = 2 new Pods per CPU quota
~~~

If HPA wants **four new Pods**, two can be blocked at admission by quota even when the cluster has ample CPU. Conversely, if namespace quota rises to 10 CPU while no node has `0.5 CPU` left by requests, all four Pods may sit `Pending`.

### 16.2. Surviving Capacity After Losing an AZ

Suppose three AZs each steadily process **350 requests/second** within acceptable latency/SLOs; current traffic is **900 requests/second**.

~~~text
Pre-incident capacity = 3 × 350 = 1,050 req/s
Current traffic       = 900 req/s

If one AZ is lost:
Remaining capacity    = 2 × 350 = 700 req/s
Shortfall             = 900 - 700 = 200 req/s
Shortfall ratio       = 200 / 900 ≈ 22.2%
~~~

Shifting all 900 req/s onto two AZs without adding capacity or controlled throttling elevates cascade failure risk. Numbers are **idealized examples**, ignoring CPU pools, databases, cache warm-up, networking, retries, and scaling quotas.

### 16.3. API Rate Limit

A hypothetical provider limits **600 requests/minute** at the observed scope; controllers suddenly send **1,200 requests/minute**.

~~~text
Offered load       = 1,200 requests/minute
Configured limit   = 600 requests/minute
Offered / limit    = 2.0x

You cannot conclude exactly 600 remaining requests will succeed,
because limiters also enforce bursts, concurrency, priorities, and request mixes.
~~~

If throttled requests retry immediately, offered load climbs **above 1,200/minute**. Proper mitigation identifies callers, request types, caps concurrency, curbs polling/retries, and uses backoff. **Never scale up controller replicas endlessly** to "beat a rate limit."

### 16.4. Sample Combined Metrics

| Metric | Hypothetical Value | Interpretation |
| --- | ---: | --- |
| HPA desired replicas | 18 | Controller goal, not Running Pods |
| Deployment available replicas | 10 | Condition-level readiness, not SLIs |
| Remaining namespace CPU quota | 1 CPU | Admission allows at most two 500m Pods in example |
| Remaining scheduler node CPU by requests | 1.5 CPU total yet fragmented | May fail to schedule a Pod requesting 1 CPU |
| Subnet free Pod IPs | 0 in AZ B | Blocks CNI in AZ B despite available nodes |
| Cloud VM free quota | 20 vCPU | Does not guarantee AZ B holds the instance type |
| Cloud API 429 | 30% in measurement window | Retries/throttling requiring analysis |
| User checkout success | 78% | Business impact setting incident severity |

These combined figures form a **reasoning exercise**, not telemetry from any real system.

## 17. Diagnosing the HPA → Scheduler → Autoscaler → Cloud API Chain

### 17.1. A Multi-Layer Story

During peak hours:

1. Checkout API sees rising traffic; latency and 5xx worsen.
2. HPA proposes scaling up replicas.
3. Deployment/ReplicaSet tries creating new Pods, yet **ResourceQuota** rejects some as `requests.cpu` nears exhaustion.
4. Created Pods sit **Pending** because nodes lack matching requests or topology.
5. The node autoscaler requests new VMs, yet the cloud API returns **429** or reports insufficient **instance quota/capacity**.
6. User load concentrates on older Pods; retries saturate databases/connections.
7. The cluster shows disparate errors: `FailedCreate`, `FailedScheduling`, `Throttling`, 5xx. No single "restart" button cures all of them.

### 17.2. Pinpointing Each True Bottleneck

| Event | Evidence | Bottleneck | Action Needed |
| --- | --- | --- | --- |
| HPA raises desired | HPA status/events | Scale demand | Verify HPA targets and user impact |
| ReplicaSet fails to create Pods | `FailedCreate exceeded quota` | Admission quota | Review `used/hard`, owner, and increase authority |
| Created Pods sit Pending | `FailedScheduling` | Scheduling/capacity | Check node allocatable/topology/quota/volumes |
| Autoscaler requests nodes | Autoscaler logs/metrics | Infrastructure demand | Check node pools, subnets, instance types |
| Provider returns 429 | API response/request ID | Management API rate limit | Backoff, concurrency limits, provider ticket |
| Provider returns quota exceeded | Service quota scope | Resource allocation limit | Authorized quota increase or alternative plan |
| Pods Running yet API still 5xx | SLIs/traces/DB metrics | Data plane/downstream | Inspect routes, readiness, saturation |
| HTTP 429 to customers | Gateway/app responses | Contract rate limit or overload protection | Analyze origin and business impact |

### 17.3. In What Order to Fix?

There is no rigid sequential order in Sev1; teams act in parallel. Yet the IC must preserve a **safe logical priority**:

1. **Reduce customer impact** via approved measures, e.g., shedding/backpressure on deferrable tasks.
2. **Protect healthy replicas/zones**, avoiding new rollouts or drains.
3. **Restore Pod creation capability** when quota truly binds, after checking underlying capacity.
4. **Restore nodes/IPs/volumes** per failure domain and cloud resource limits.
5. **Curb API/retry storms** so the control plane does not choke further.
6. **Verify SLIs, data, backlog, and redundancy** before restoring full traffic or declaring recovery.

## 18. Combined Read-Only Investigation Runbook

The commands below require valid environments and permissions. `<namespace>` and `<pod-name>` are placeholders; substitute verified real names. Do not treat these as automated remediation scripts.

### 18.1. Verify Context and Quotas

~~~bash
kubectl config current-context

kubectl get resourcequota -n <namespace>
kubectl describe resourcequota -n <namespace>

kubectl get limitrange -n <namespace>
kubectl describe limitrange -n <namespace>

kubectl get deployments,replicasets,pods -n <namespace> -o wide
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

### 18.2. Verify Controllers and HPA

~~~bash
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>

kubectl describe deployment <deployment-name> -n <namespace>
kubectl get replicasets -n <namespace> -o wide

kubectl describe pod <pod-name> -n <namespace>
~~~

Separate **HPA wanting more replicas** from **ReplicaSet creating Pods** and **scheduler binding Pods to nodes**. An HPA showing `desiredReplicas=18` does not mean 18 Pods exist.

### 18.3. Verify Nodes, Placement, and Metrics

~~~bash
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

kubectl describe node <node-name>

kubectl get pods -A -o wide \
  --field-selector spec.nodeName=<node-name>

# When Metrics API is available:
kubectl top nodes
kubectl top pods -n <namespace>
~~~

Read `FailedScheduling` events, resource requests, taints, node selectors, affinity, topology, and PVCs. Never rely on `kubectl top` as the sole source for scheduling checks.

### 18.4. Verify Storage, Services, and User Path

~~~bash
kubectl get pvc -n <namespace>
kubectl get pv
kubectl get storageclass

kubectl get services -n <namespace>
kubectl get endpointslices -n <namespace>

# If Ingress is used per cluster design.
kubectl get ingress -n <namespace>
~~~

Also check provider/API quotas, IPAM/subnets, CSI/backend health, LBs, DNS, request tracing, and SLIs from approved observability systems. **No single `kubectl` command** displays full quotas and inventory across all cloud providers.

### 18.5. Commands Excluded from Read-Only Observation

Commands like `kubectl scale`, `kubectl patch/edit`, `kubectl rollout undo`, `kubectl delete`, `kubectl drain`, modifying cloud quotas, editing subnets/CNI, or force-detaching volumes **mutate system state**. Execute them only with appropriate **runbooks, permissions, approvers, operators, guardrails, and rollbacks**.

## 19. Mitigation Decision Matrix by Bottleneck

| Verified Bottleneck | Candidate Solutions | Mandatory Guardrails |
| --- | --- | --- |
| **Namespace quota exhausted** | Reclaim unneeded resources or apply valid quota increase | Do not delete active workloads/data; check cluster capacity and owner |
| **Misconfigured LimitRange** | Adjust requests/limits/defaults after review | Check QoS, OOMs, compatibility, and sibling workloads |
| **Node CPU/memory requests full** | Add nodes or optimize placement/requests using evidence | Quotas, AZs, blast radius, real saturation |
| **Runtime CPU throttling** | Optimize concurrency, CPU limits/requests, or scale appropriately | Avoid saturating downstream |
| **Node memory/disk pressure** | Shed load, reschedule, recover node safely | Never delete important data or force-move stateful workloads |
| **IP/Subnet/CNI exhausted** | Add network/zone capacity or approved alternate topology | CIDR overlap, routes, security policies, IP capacity |
| **Volume attach/IOPS limits** | Adjust storage class/volume topology or scale I/O validly | Quorum, fencing, data RPO, no force-detach |
| **Cloud vCPU quota** | Request increase or use approved instance family/region | Cost, IAM, real capacity, and downtime |
| **Cloud AZ out of capacity** | Shift to other AZ/type or throttle load, per architecture | Data locality, latency, cross-AZ traffic, RPO |
| **Provider API throttled** | Bounded retry, backoff/jitter, cut concurrency/loops | Do not stall incident-critical ops with blind changes |
| **Kubernetes API overload/APF reject** | Find load-generating client, fix polling, prioritize per policy | Avoid starving controller/health-critical traffic |
| **App/gateway 429** | Clarify rate contracts, caching, queueing/backpressure, customer policy | Do not blindly drop auth/rate protections |
| **Database connection cap** | Trim connections/retries, tune pools, scale per runbook | Transaction correctness and downstream IOPS |
| **Too many simultaneous incidents** | Mobilize backups/SMEs, split workstreams and shift relief | Cover new critical alerts; avoid overloading one responder |

### 19.1. Especially Easy Mistakes to Make

- Raising namespace `ResourceQuota` when node pools lack IPs or CPU.
- Slashing CPU requests so Pods schedule, only to trigger CPU throttling/latency at peak.
- Raising `limits.memory` without checking node memory pressure.
- Scaling apps 3x when the database connection pool is already maxed out.
- Hammering cloud APIs after HTTP 429.
- Allowing unbounded retries on non-idempotent payments.
- Deleting stateful Pods/PVCs to free up "pod-count quota."
- Shifting 100% traffic to a surviving AZ lacking headroom.
- Disabling rate limiters or APF globally for immediate throughput.
- Deleting logs/events or destroying evidence just to "reduce disk usage."

## 20. Pseudo-Configuration and Guardrails

The following is **pseudo-YAML for training purposes**, not deployable syntax for Kubernetes, Alertmanager, cloud platforms, or gateways.

~~~yaml
# PSEUDO-POLICY ONLY — DO NOT apply directly to production.
service_id: checkout-api-production
module: DEVOPS_INCIDENT_MANAGEMENT
support: "24x7"

detection:
  user_sli: [transaction_success, p95_latency, correctness]
  platform_signals:
    - namespace_resourcequota_used_hard
    - controller_failedcreate_and_admission_reject
    - pod_failedscheduling_by_reason
    - node_allocatable_requests_and_runtime_pressure
    - pod_ip_pool_and_node_pod_limit
    - pvc_and_volume_attach_health
    - hpa_desired_vs_available_replicas
    - cloud_quota_vs_zone_capacity
    - cloud_and_kubernetes_api_429_and_latency
  distinguish_source_of_http_error: true

escalation:
  route_to_qualified_primary_and_backup: true
  no_ack_follows_approved_timer: true
  functional_routes: [platform, cloud, network, storage, service_owner]
  authority_approval_for: [quota_expansion_cost, dr_risk, data_loss_tradeoff]
  activate_incident_command_by_impact: true

diagnostics:
  confirm_cluster_namespace_account_region: true
  prefer_read_only_evidence: true
  use_time_zoned_event_and_request_ids: true
  record_conflicting_hypotheses: true

mitigation:
  bounded_retry_and_jitter: true
  preserve_idempotency_for_mutating_operations: true
  avoid_uncontrolled_mass_scale_or_restart: true
  verify_capacity_in_surviving_zones: true
  protect_quorum_fencing_and_volume_writer: true
  require_operator_approval_stop_condition_rollback: true

recovery:
  verify_user_transaction_and_data_correctness: true
  verify_replica_capacity_and_critical_alerting: true
  reconcile_open_queue_and_cloud_operations: true
  require_owner_for_followup: true
~~~

### 20.1. Conceptual Decision Logic

~~~text
if customer_impact_is_significant:
    activate incident coordination per severity policy

identify rejected_or_stalled_step:
    admission? -> inspect quota, LimitRange, RBAC, policy
    scheduler? -> inspect per-node requests, affinity, topology, PVC
    runtime? -> inspect memory/disk/PID, CNI, CSI, logs
    cloud provisioning? -> inspect quota, rate limit, AZ capacity
    data plane? -> inspect LB, application, DB, retries, SLI

for each candidate mitigation:
    confirm owner, authority, blast radius, guardrail and rollback
    verify no stateful writer or data correctness hazard
    record baseline and perform scoped change if authorized
    observe user SLI and downstream effects

before declaring recovered:
    verify end-to-end journey, data, backlog, redundancy and capacity
    preserve owners for remaining work
~~~

This pseudocode does not replace **product runbooks, severity policies, or change governance processes**.

## 21. Case Study: Checkout API Peak Load, Multiple Limits Triggering Together

**Hypothetical scenario:** Production Checkout API serves across three AZs. During a traffic surge, HPA increases `desiredReplicas` to absorb load. The Kubernetes cluster and cloud provider enforce separate quotas/resource pools. All timestamps, names, and figures are **fictional for teaching**.

### 21.1. Timeline

| Time ICT | Observed Event | Assessment and Handling |
| --- | --- | --- |
| **14:05** | Checkout success drops, latency rises | Page primary, verify customer impact and severity |
| **14:07** | HPA wants to scale from 10 to 18 replicas | Scale demand recognized by controller; does not prove capacity exists |
| **14:09** | ReplicaSet event `FailedCreate: exceeded quota requests.cpu` | Platform checks namespace quota and owner |
| **14:11** | Some created Pods sit Pending with `Insufficient cpu` | Scheduler lacks matching requests/placement on valid nodes |
| **14:13** | Node autoscaler tries creating new VMs in AZ B | Check node pools, subnets, quotas, AZ capacity |
| **14:15** | Cloud API returns multiple HTTP 429s on resource creation | Reduce loops/concurrency, apply bounded SDK retries; do not assume cloud vCPU quota |
| **14:18** | AZ B subnet nearly out of IPs; CNI fails IP allocation for some Pods | Engage Network/Platform, inspect IPAM |
| **14:21** | IC assigns workstreams: Platform, Cloud, Network, Service/Data | Single source of truth, impact-driven decisions |
| **14:25** | App retries on checkout timeouts drive up DB connections | Service/Data owner prepares backpressure and idempotency |
| **14:30** | Shed non-essential traffic/workloads per policy for temporary relief | Monitor SLIs, queues, transaction correctness |
| **14:38** | Quota adjusted per approval; nodes/capacity added in valid zones | Do not treat quota increase as solving everything |
| **14:45** | Replicas gain capacity across layers; SLIs improve | Mitigated, keep monitoring data/backlog |
| **15:15** | Transactions, queues, and capacity meet hypothetical criteria | IC reviews recovery per policy |
| **Post-incident** | Review quotas, HPA, IPAM, API retries, and runbooks | Action items with owners, deadlines, and drills |

### 21.2. Independent Bottlenecks

1. **ResourceQuota:** prevents creating enough new objects.
2. **Node allocatable:** created Pods lack suitable nodes.
3. **IPAM/subnet:** newly provisioned nodes still cannot assign IPs to Pods.
4. **Cloud API rate:** capacity expansion calls get throttled/delayed.
5. **Downstream DB:** app retries spike connection demand.

Raising quota alone **without addressing IP/CNI or rate limits** still leaves new Pods unready. Cutting retries alone without restoring capacity still leaves checkout latency high.

### 21.3. Workstream Matrix

| Workstream | Owner | Evidence to Report Back to IC |
| --- | --- | --- |
| **User impact / application** | Checkout owner | SLIs, transaction success, retries, business risk |
| **Kubernetes quota/scheduler** | Platform SRE | `used/hard`, `FailedCreate`, `FailedScheduling`, placement |
| **Cloud capacity/API** | Cloud liaison | Provider error codes, quota scope, rates, AZ alternatives |
| **Network/IPAM** | Network SME | Free subnet IPs, CNI errors, IP allocations, routes |
| **Database/queue** | Data SME | Connection pools, I/O, queues, idempotency, duplicates |
| **Command/communications** | IC + comms | Decisions, timeline, stakeholder updates, post-shift owners |

### 21.4. Branch A: 429 Comes from Public API Gateway

If HTTP 429 is a **rate-limit response returned to customers**, do not assume the cloud management API is throttled. Inspect per-tenant rate policies, request IDs, business impact, and throttling controls. Gateway throttling adjustments must protect **fairness and downstream systems**, not globally disable protection.

### 21.5. Branch B: Cloud Quota Remains Yet AZ Runs Out of Capacity

If the API returns `insufficient capacity` in AZ B, raising service quota may **fail to launch instances**. The team may propose node groups in AZ A/C or equivalent instance types **only if** subnets, storage locality, data residency, saturation, and costs allow.

### 21.6. Branch C: HPA Metrics Look Bad While Scaling Helps Little

Adding HPA replicas may not solve bottlenecks in databases, connection pools, or storage IOPS. If every new Pod opens more DB connections, **scaling out worsens downstream health**. Measure p95 latency, DB errors, and throughput before/after, opting for concurrency limits/query tuning when appropriate.

### 21.7. Branch D: Quotas and Capacity Recover While Data Remains Wrong

Some clients retried payment calls after timeouts. Restored HTTP success **does not prove** zero duplicate transactions or intact queue state. The Data owner must verify idempotency keys, transaction statuses, and backlog before the IC declares full recovery.

## 22. Communications, Escalation, and Shift Handover During Prolonged Incidents

### 22.1. Internal Notification Template

> **[INC-EXAMPLE-420 | Checkout API impact | 14:22 ICT]** Checkout success rate is below expected thresholds. The team has verified Pod creation is capped by namespace quota; simultaneously, the scheduler lacks capacity on eligible nodes and cloud APIs are returning 429s. We have not confirmed a single shared root cause. IC has assigned Platform to check quota/scheduling, Cloud to check APIs and capacity, Network to check IPAM, and Service/Data to monitor transactions and retries. Guarded load-relief options are under evaluation. Next update at the IC's announced checkpoint.

### 22.2. Quota/Cost Approval Request Template

> **[Authority escalation request]** Checkout API has verified customer impact; namespace `payments` is currently at 7/8 CPU quota and HPA requires additional replicas. Proposing a bounded quota increase **provided** node/IP/downstream capacity and budget/permissions permit. Expected benefit: allows controller to create Pods; **does not guarantee** scheduler or cloud will provision nodes. Risk: higher cost/saturation, requiring a review checkpoint and rollback/change plan. Proposer: technical lead; decision: authorized approver per policy.

### 22.3. Shift Handover Template

Incoming shift needs:

- Incident ID, severity, impact onset, and current SLI status.
- Verified limits: quota `used/hard`, nodes/requests, IPAM, cloud API 429s, and storage.
- **Unverified hypotheses** and next discriminating tests.
- Approved/executed changes, operators, guardrails, and stop conditions.
- Retry status, queues/backlog, transaction correctness.
- Primary/backup for new alerts and owners for each workstream.
- Provider/support cases, quota approval checkpoints, and next update time.
- Incoming owner performs **read-back/ACK of duties** before outgoing responder steps down cleanly.

Never transfer IC or technical lead automatically just because the primary on-call rotation changes. Both roles require explicit handover and acknowledgment.

## 23. Sample Runbook: Quotas, API Rates, and Capacity Exhaustion

~~~markdown
# Capacity and quota incident runbook — <service/environment>

## A. Incident and Impact
- Alert/incident ID, severity, start/snapshot timestamp:
- User-facing SLIs, traffic, failing journeys, data risk:
- IC, technical lead, primary/backup, communication channels:
- Verified facts and unknowns:

## B. Context and Event Sources
- Cluster/context/namespace, account/region/AZ:
- Controllers, workloads, rollouts/HPA:
- Request/operation IDs, API error codes/bodies:
- Change timeline and traffic rate/burst:

## C. Namespace Admission Checks
- ResourceQuota: name, hard/used per resource:
- LimitRange: defaults/min/max/ratios:
- ReplicaSet/Deployment FailedCreate events:
- RBAC/other admission if quota is not the cause:

## D. Scheduler/Runtime Checks
- Desired vs created vs scheduled vs ready replicas:
- FailedScheduling reasons, node allocatable/requests:
- Taints/affinity/topology, quotas/PVCs:
- Node CPU/memory/disk/PID pressure, Pod slots:
- CNI IPAM/subnets, CSI volumes/attach/IOPS:

## E. Cloud/API Checks
- Service quotas by account, region, family:
- Actual AZ capacity, subnet/LB/storage limits:
- Provider API 429/Throttling, Retry-After, SDK policies:
- Kubernetes API/APF and top request callers:
- Distinguish 403 IAM, admission quota, 429, and 503:

## F. Mitigation Decisions
- Candidate options, user impact, and risks:
- Capacity/DB/queue/idempotency guardrails:
- Approval/authority and operator per change:
- Stop conditions, rollback, communication cadence:

## G. Recovery Verification
- HPA desired, Pods scheduled/ready, endpoints/LB:
- User SLIs, synthetics, transaction correctness:
- Retries, dead-letters, backlog, replication, capacity:
- Quota headroom, API rejections, N-1 redundancy:
- Open work, owners, deadlines, and failback:

## H. Post-Incident Review
- Failure modes / source evidence / contributing factors:
- Alert/runbook/quota/autoscaling improvements:
- Drill IDs, owners, retest, and review date:
~~~

### 23.1. Stop Conditions During Mitigations

Organizations should predefine triggers:

- SLIs or downstream systems degrade significantly after scaling/traffic shift.
- Data risk, duplicate transactions, or quorum loss appears.
- Surviving nodes/zones exceed capacity/IOPS or connection pools.
- Cloud operations remain in unknown state, risking duplicate resource creation.
- Cost/quotas exceed authority or violate security policies.
- Operator loses permissions or lacks sufficient observability to stay in control.

When a stop trigger fires, **halt/roll back per runbook** and update the IC; never keep pushing resources because "it is almost done."

## 24. Drill Matrix and Limit-Discrimination Tests

Conduct drills in **staging/sandbox, tabletop, or approved environments**—never spin up unbudgeted cloud resources or overload production clusters just to test.

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| **QT01** | Namespace exceeds `requests.cpu` quota on rollout | Correctly reads `FailedCreate` and `used/hard`, not confused with `FailedScheduling` |
| **QT02** | `pods` object quota full | Recognizes Pods cannot be created despite free node CPU |
| **QT03** | `LimitRange` injects default request exceeding quota | Reads post-admission values and understands effect |
| **QT04** | Pod creation returns 403 due to RBAC | Does not raise quota; escalates permissions properly |
| **QT05** | Resource rejected by admission policy | Does not disable policy to bypass guardrails |
| **QT06** | Scheduler `Insufficient cpu` | Separates requests/allocatable from utilization |
| **QT07** | Total free CPU looks ample yet fragmented across nodes | Computes that no single node fits |
| **QT08** | Hard node affinity has no valid nodes | Identifies constraint, avoids blindly raising quota |
| **QT09** | Pod has PVC in unavailable AZ | Detects volume topology, avoids force-detach |
| **QT10** | Node hits max Pods | Reads pod-slot limit instead of CPU |
| **QT11** | CNI cannot allocate IP to new Pod | Verifies IPAM/subnets per AZ |
| **QT12** | Node `MemoryPressure` and `OOMKilled` | Separates node pressure from per-container limits |
| **QT13** | Node `DiskPressure` from ephemeral storage | Does not mistakenly delete PVs/evidence logs |
| **QT14** | Inodes exhausted while `df -h` shows space | Checks `df -i` and cleanup policy |
| **QT15** | CSI attach limit reached | Identifies volume count/driver cap |
| **QT16** | PVC Bound yet I/O throttled | Checks storage latency/IOPS, does not equate Bound with healthy |
| **QT17** | Cloud vCPU quota exceeded | Identifies account/region/family, gets approval to increase |
| **QT18** | Provider quota remains yet AZ lacks VM inventory | Does not confuse quota with available inventory |
| **QT19** | Cloud API returns HTTP 429 | Verifies caller/Retry-After, bounded retry with jitter |
| **QT20** | Cloud API returns 403 IAM | Does not conclude throttling or quota |
| **QT21** | Immediate retries worsen 429s | Retry budget/backpressure prevents amplification |
| **QT22** | `Retry-After` uses HTTP-date | Client parses format accurately instead of treating as milliseconds |
| **QT23** | `Retry-After` omitted | Bounded backoff policy operates without spamming |
| **QT24** | K8s API 429 due to APF/control-plane pressure | Distinguished from business API 429 |
| **QT25** | Operator polls K8s API continuously | Identifies caller, fixes loop, and verifies |
| **QT26** | HPA desired climbs while ReplicaSet `FailedCreate` | Does not equate desired with actual Pods |
| **QT27** | New Pods Pending after quota fixed because nodes ran out | Finds next bottleneck rather than declaring premature recovery |
| **QT28** | Autoscaler fails to create nodes due to subnet IP exhaustion | Inspects CNI/cloud network/capacity |
| **QT29** | Losing one AZ overloads surviving zones | Computes N-1 headroom and sheds load with guardrails |
| **QT30** | Adding app Pods saturates database connections | Watches downstream and halts scaling if worsening |
| **QT31** | Client retries payment after committed timeout | Idempotency and reconciliation prevent duplicate transactions |
| **QT32** | Cloud create-VM times out yet operation succeeded | Checks operation ID, avoids creating duplicate VMs |
| **QT33** | Quota raised yet cluster SLIs stay bad | Inspects scheduler/network/data plane, avoids premature closure |
| **QT34** | Two simultaneous Sev1s while primary busy | Backup picks up new alert, IC balances load |
| **QT35** | Incident spans across shift change | Handover of quotas/operations/tickets with ACK, maintains coverage |
| **QT36** | In-cluster monitoring runs out of capacity | Uses synthetics outside failure domain |
| **QT37** | API route returns 429 due to per-tenant policy | Does not globally disable abuse protection |
| **QT38** | Resource alert at 90% with days of runway | Routes to ticket/channel matching impact and trend |
| **QT39** | HTTP 5xx drops while retry queue remains unreconciled | Marks mitigated only; recovery awaits data reconciliation |
| **QT40** | Rollback/change worsens SLIs | Guardrails halt action, record timeline, and review |

### 24.1. Items to Preserve from Drills

- Scenario, environment, scope, and **no-harm-to-production** rules.
- Timestamps, alert/incident IDs, caller/operation IDs (with sensitive data masked).
- Quota, scheduler, node, IP, storage, and cloud API evidence.
- Source emitting HTTP 429/403/503; request method, response, and retry policy.
- Alert responder, IC, workstream owners, and approver roles.
- Hypotheses, control checks, actions, and guardrails.
- Before/after SLI/data/backlog measurements.
- PASS/FAIL/BLOCKED outcome, fix ticket, owner, and retest timing.

## 25. Monitoring Metrics and Leading Alerts

### 25.1. Balanced Metric Set

| Metric | Purpose | Limitations |
| --- | --- | --- |
| **Quota used/hard by resource** | Spot namespaces/objects nearing limits | High % does not automatically justify off-hours paging |
| **FailedCreate/quota rejection rate** | Spot admission rejections | Must distinguish quota from RBAC/policies |
| **FailedScheduling by reason** | Spot missing CPU/memory/placement | Pod Pending can have other causes |
| **Node allocatable - requested** | Assess workload placement room | Cluster totals mask fragmentation |
| **Node memory/disk/PID pressure** | Catch evictions/OOMs | Do not measure CPU alone |
| **Free Pod slots/IPs by AZ** | Prevent network capacity exhaustion | Needs provider/CNI-specific telemetry |
| **PVC/volume attach/IOPS headroom** | Prevent data/mount failures | PV Bound does not reflect I/O |
| **HPA desired vs available** | Spot incomplete scaling | Desired does not equal healthy traffic |
| **Autoscaler unschedulable/scale failures** | Diagnose node provisioning | Check quotas, subnets, and APIs together |
| **Cloud service quota remaining** | Plan resource creation headroom | Quota does not equal AZ inventory |
| **API 429 by caller/operation** | Spot throttling and retry amplification | Gateway 429 differs from provider 429 |
| **APF request queue/rejections** | Assess control-plane overload | Metric names/permissions vary by version |
| **Retry amplification / in-flight requests** | Detect self-inflicted load storms | Needs request IDs/idempotency |
| **N-1 service capacity** | Survivability if one node/AZ fails | Must validate real downstream limits |
| **User success/latency/correctness** | Measure ultimate impact | Never replace with quota % |
| **Time to mitigation/recovery** | Measure incident response effectiveness | Separate impact reduction from data verification |

### 25.2. Alerts Should Reflect Time Remaining Before Exhaustion

A resource at 85% growing 1% per month is totally different from one growing 10% per hour. Evaluate:

- Growth rate over an appropriate window.
- Percentage and **remaining absolute units**.
- Lead time required to request quotas, spin up nodes, expand subnets, or refactor architecture.
- Support hours and blast-radius escalation risk if an AZ/node fails.
- User impact and data risk.

Do not page 24×7 simply because a quota crossed an arbitrary percentage, yet do not wait until capacity hits zero when quota approvals take time.

### 25.3. Illustrative Leading-Alert Formulas

~~~text
quota_remaining = quota_hard - quota_used

estimated_time_to_exhaustion =
    remaining / observed_positive_growth_rate

Use only when:
  - rate > 0 measured over a valid window,
  - quota scope and units align consistently,
  - growth-rate assumptions are reasonable.

N-1 effective capacity =
    total_effective_capacity - capacity_of_selected_failure_domain

N-1 headroom =
    N-1 effective capacity - current_or_forecast_load
~~~

These are **operational estimates**, not future guarantees. During releases or traffic spikes, growth is non-linear; plan for peak scenarios and alert on **practical lead time to act**.

## 26. Blameless Postmortems and Improvement Actions

### 26.1. How Should the Causal Chain Be Reconstructed?

Example:

~~~mermaid
flowchart LR
    A["Traffic spike / behavior shift"] --> B["HPA wants more Pods"]
    B --> C["Namespace quota near ceiling"]
    C --> D["Some Pods fail creation"]
    D --> E["Remaining nodes overload"]
    E --> F["User SLIs and retries worsen"]
    F --> G["Cloud/API calls and DB load rise"]
    G --> E
    H["Missing rehearsal/quota headroom"] -. "Amplifying condition" .-> C
    I["Unbudgeted retries"] -. "Amplifying condition" .-> G
~~~

A good postmortem never writes "engineer forgot to raise quota." Instead ask:

1. Why were quota limits invisible before traffic climbed?
2. Were there **time-to-exhaustion** alerts or health checks for cloud quotas/IP pools?
3. Did capacity models test peak traffic plus losing an AZ?
4. On what basis were quotas/requests set, and were there owners and review schedules?
5. Did provider API retries have backoff/jitter, idempotency, and request budgets?
6. Did runbooks clearly separate `FailedCreate`, `FailedScheduling`, and 429?
7. Were safe load-shedding controls and reconciliation for timed-out transactions in place?
8. Were primary/backup/SMEs routed accurately with permissions and rest?
9. Which actions reduced impact or added risk, and why did those decisions make sense then?
10. How can these failure modes be automatically tested before peaks/releases?

### 26.2. Verifiable Improvement Actions

| Finding | Action | Verification Test |
| --- | --- | --- |
| Quota near ceiling without visibility | Dashboard/alerts on quota used/hard and capacity reviews | QT01 + time-to-exhaustion test |
| Rollout surge needs Pods without headroom | Check quota + scheduler capacity pre-deploy | QT15/insufficient-capacity rollout |
| CNI runs out of IPs in just one AZ | Report free IPs by subnet/zone, verify node-group scaling | QT11/QT28 |
| Provider API hits retry loops | Backoff/jitter + retry budget + idempotency | QT19–QT23/QT32 |
| HPA scaling saturates DB | Review pools/limits, run end-to-end load tests | QT30 |
| Quota increase approvals too slow | Standardize authority escalation and capacity buffers | Sev1 quota-request tabletop |
| Disparate alerts obscure root cause | Correlate HPA, ReplicaSet, scheduler, and cloud events | QT26–QT27 |
| No one tracking timeout reconciliation | Assign data owner, idempotency/queue reconciliation runbook | QT31/QT39 |

## 27. Synthesis Practice Exercise: Finding Primary and Secondary Bottlenecks

### 27.1. Hypothetical Data

Production Checkout API hits peak traffic. These metrics are captured simultaneously:

| Field | Value |
| --- | --- |
| HPA desired replicas | 18 |
| Deployment available replicas | 10 |
| Namespace CPU quota | `used 7 / hard 8 CPU` |
| Pod request | `500m CPU, 512Mi RAM` |
| Namespace `pods` quota | `used 18 / hard 20` |
| New Pods Pending | 3 Pods with `FailedScheduling: Insufficient cpu` |
| ReplicaSet FailedCreate | Events reporting `exceeded quota` |
| AZ B Pod IP pool | 0 IPs remaining |
| Cloud VM quota | 20 vCPUs remaining allowed |
| Cloud API | HTTP 429 on several VM-creation calls |
| Backend DB | Connection pool near limit; retries rising |
| User-facing SLI | Checkout success 78%; retried transactions need reconciliation |

### 27.2. Questions

1. How many new Pods can be created at most by **CPU quota**, changing no other objects?
2. How many new Pods can be created at most by **pods object quota**?
3. From those two quotas, can we conclude that many new Pods will **definitely run**?
4. Why are `FailedCreate` and `FailedScheduling` not the exact same fault?
5. If namespace CPU quota is increased yet Pods stay Pending, which layer do you inspect?
6. Why does IP exhaustion in AZ B stop Pods from running despite nodes and CPU?
7. Does having 20 vCPUs of cloud quota mean 20 vCPUs can immediately be launched in AZ B?
8. How should cloud API HTTP 429s be handled differently from Checkout gateway HTTP 429s?
9. Why might scaling from 10 to 18 Pods make the database **worse**?
10. Propose three guarded ways to reduce impact.
11. Who holds authority to raise quotas/cloud spend, and who tracks transaction data?
12. Once checkout success recovers, what must be verified before declaring recovered?
13. Write a stakeholder update clearly separating knowns from unknowns.
14. If an independent Sev1 occurs while the primary is engaged, who receives the alert?
15. Propose at least four test cases to reduce recurrence.

### 27.3. Suggested Solution Guide

**Q1:** Remaining CPU quota is 1 CPU; each Pod requests 0.5 CPU → **at most 2 Pods** by CPU quota.

**Q2:** `20 - 18 = 2 Pods` by object quota.

**Q3:** No. At most **two Pods pass admission** under these two caps assuming nothing else changes; those Pods can still be blocked by scheduler/CNI/CSI/images/readiness.

**Q4:** `FailedCreate` is admission rejecting object creation, whereas `FailedScheduling` means Pods exist yet cannot find an eligible node.

**Q5:** Inspect per-node allocatable vs requests, node pressure, taints/affinity/topology, other quotas, storage/PVCs, IPAM, and autoscaler.

**Q6:** Pods require network sandboxes/IPs via CNI; exhausted IP pools or per-node IP caps block startup despite free CPU. Read CNI events and per-AZ subnet telemetry.

**Q7:** No. Quota is authorization to consume; the AZ may lack instance inventory, subnets/IPs, or cloud APIs may be rate-limited.

**Q8:** Identify the endpoint and caller. Cloud management 429s affect provisioning and need bounded retries/concurrency per provider; Checkout gateway 429s affect customers and fairness contracts, requiring traffic/app policy checks.

**Q9:** Each replica may open DB connection pools and increase retries/concurrency; if the DB is already saturated, scaling the front-end worsens I/O and contention.

**Q10:** Shed non-core load per policy, enforce backpressure/retry budgets, steer nodes/traffic to zones with capacity, raise quota with proper approval once verified. Every step must protect idempotency, data, and SLIs.

**Q11:** Authorized cost/quota governance approver; IC coordinates, technical lead designs options; Data/Payment owner verifies transactions and backlog.

**Q12:** Success/latency SLIs, end-to-end synthetics, retry idempotency, duplicate/lost transactions, queues, redundancy capacity, routing, and in-flight cloud operations. Open items need owners.

**Q13:** "Checkout API is experiencing lower-than-expected success rates. We verified Pod creation/placement constraints and namespace quota limits; we are concurrently checking IPAM, cloud APIs, and the database. We have not confirmed a single common cause. The team is applying controlled impact-reduction measures; next update per IC schedule."

**Q14:** Backup or additional responder per on-call/escalation tree ACKs the new stream; IC allocates resources without suppressing new critical alerts.

**Q15:** Select QT01/02/06/11/17/19/26/30/31/39 or equivalent: must cover **admission, scheduling, IP/API rates, and data**.

### 27.4. Passing Criteria

- Distinguishes **granted quota, API rate, and actual capacity**.
- Calculates unit limits accurately without inferring Running Pods from quota.
- Separates `FailedCreate` and `FailedScheduling`.
- Identifies per-AZ/network/storage limits and secondary bottlenecks.
- Provides mitigations with operators, authority, guardrails, and rollbacks.
- Avoids unbounded retries or breaking idempotency/data.
- Maintains IC/escalation/backups and verifies user recovery.

## 28. On-Call Operations Checklist for Quota/API/Capacity Incidents

### Identifying and Locating the Fault

- [ ] Alert/incident ID, ACK responder, severity, and snapshot timestamp recorded.
- [ ] SLIs, user journeys, data, and blast radius verified.
- [ ] Exact cluster/context, namespace, cloud account/project, and region/AZ confirmed.
- [ ] Confirmed **origin** of 403/429/503/timeouts and request IDs.
- [ ] Separated quota admission, scheduler, node pressure, IPs, storage, and cloud APIs.
- [ ] Checked `ResourceQuota used/hard` and `LimitRange` without confusing quota with utilization.
- [ ] Compared HPA desired, ReplicaSet `FailedCreate`, Pending Pods, and available replicas.
- [ ] Collected per-node requests, allocatable, and placement/fragmentation constraints.
- [ ] Checked Pod slots, IP/CNI, PVC/CSI, disk/PIDs, and zone capacity.
- [ ] Checked both cloud quotas **and** actual AZ provisioning capability.
- [ ] Analyzed `Retry-After`, rate/burst/concurrency, and retry amplification.

### Coordination and Safety

- [ ] IC, service owner, Platform/Cloud/Network/Storage SMEs hold clear roles when impact warrants.
- [ ] Quota/cost/risk decisions beyond operational authority routed to proper approvers.
- [ ] No uncontrolled quota hikes or scaling before inspecting downstream capacity.
- [ ] Retries/backoff/jitter are budgeted; mutating operations enforce idempotency.
- [ ] Requests, security limits, or global rate limiters never lowered/disabled blindly.
- [ ] Stateful Pods/volumes never force-deleted just to "free quota."
- [ ] Every change has one operator, approval, guardrails, stop conditions, and rollback.
- [ ] Avoid paging excessive people on duplicate alerts while keeping Sev1 and no-ACK paths intact.
- [ ] If spanning shifts, handover/read-back and relief follow policy.

### Recovery Verification and Improvement

- [ ] Pods pass admission, scheduling, networking/volumes, Readiness, **and** routing properly.
- [ ] SLIs, synthetics, latency, and transaction correctness meet criteria.
- [ ] Databases/queues/backlog and duplicate/lost retries reconciled.
- [ ] Headroom across quotas, nodes, IPs, storage, and API rates suffices for next failure.
- [ ] No cloud operations remain in unknown success/failure state.
- [ ] Authorized lead confirms recovery; open items have owners/deadlines.
- [ ] Leading/forecast alerts, quota-exhaustion tests, and runbooks updated.
- [ ] Postmortem documents systemic conditions and lessons without blaming individuals.

## Summary

Quota limits, API rate limits, and cluster resource exhaustion are **three related yet distinct problem classes**. Quota sets how much a scope is authorized to consume; API rate limiting caps call rate or concurrency; real capacity depends on individual nodes, AZs, subnets, networks, storage, and backends. A workload can pass through sequential bottlenecks from **admission → scheduler → CNI/CSI → cloud API → data plane**.

Reliable response is **measure impact → find true error source and binding limit → check data/authority/headroom → coordinate via Incident Command → mitigate with guardrails and safe retries → verify SLIs, transactions, backlog, and redundancy → update runbooks and blameless postmortems**. By practicing full-quota, API 429, scheduler-capacity, and IP/volume-exhaustion scenarios, operations teams pinpoint bottlenecks faster without worsening incidents through wrong-layer scaling or retries.
