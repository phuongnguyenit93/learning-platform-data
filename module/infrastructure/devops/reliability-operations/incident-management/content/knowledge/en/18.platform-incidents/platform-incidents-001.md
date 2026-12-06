# Responding to Node, Virtual Machine, or Infrastructure Zone Outages

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish between a **node incident**, **virtual machine (VM)**, **physical host/hypervisor**, **Availability Zone (AZ)/fault domain**, **region**, and **control plane**, avoiding jumping from a single symptom to assuming the entire infrastructure is lost.
- Assess the actual impact of an infrastructure incident using **SLIs, user journeys, data, and redundancy capacity**, rather than relying solely on `NotReady` or `unreachable` states.
- Organize incident response following **Incident Command**, assigning coordinator, technical, data, communications, and provider liaison roles; know when to perform functional or authority escalation.
- Systematically diagnose the difference between a **dead host**, **network partition**, **inaccessible storage**, **kubelet/runtime failure**, **unavailable management/API path**, and **zone outage**.
- Choose safe mitigation steps: limiting blast radius, shifting traffic, restoring capacity, rescheduling workloads, handling stateful workloads, or requesting support from the cloud/platform provider.
- Explain why **quorum, fencing, topology placement, volume locality, DNS, load balancers, and capacity/quota** can cause failover to fail even when healthy hosts remain.
- Verify recovery using service metrics, transaction status, data, backlog, and post-failover behavior; plan a **controlled failback**.
- Write runbooks, conduct failure-domain drills, and run **blameless postmortems**, tying action items to owners and verification evidence.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its content aligns closely with incident management goals from **detection, impact triage, and Incident Command organization to investigation, mitigation, and recovery verification**, along with **emergency communications, blameless postmortems, runbook improvements, and drills**. A node or AZ may be a technical layer, but **the goal of response remains protecting the service and user data**.

> **Principle:** Do not equate "cannot see a machine" with "the machine is definitely dead." In distributed systems, **lost communication and an actually stopped machine can look identical**. Decisions to restart, replace, detach volumes, or transfer the writer role must be based on evidence and mechanisms that prevent **split-brain, duplicate writes, or data loss**.

## 1. Failure Domain Model: Node, VM, Zone, and Region

A **failure domain** is a set of components likely to fail together from a common cause, such as sharing a host, rack, network segment, AZ, or region. Identifying the right scope prevents taking actions larger than necessary.

### 1.1. Common Layers

| Layer | Example Components | Typical Incidents | Possible Blast Radius |
| --- | --- | --- | --- |
| **Process/container** | Payment worker, runtime, container | Crash, OOM, deadlock | One pod/process; can spread if there are no replicas |
| **Node/worker** | Kubernetes worker, bare-metal node | Host unreachable, kubelet stopped, kernel panic | Multiple pods, volumes, or daemons on the same node |
| **VM/instance** | Cloud VM/guest OS | Instance stopped, host failure, guest filesystem read-only | Services running on the VM and dependencies attached to it |
| **Hypervisor/host** | Physical host containing VMs | Power failure, failed host maintenance | Multiple VMs sharing the host |
| **Rack/network segment** | Switch, ToR, subnet, route | Packet loss or collective connectivity loss | Multiple nodes may still be running but isolated |
| **Availability Zone / zone** | Infrastructure group with a separate failure domain within a region | Loss of network, compute, or storage at the AZ level | Multiple nodes/VMs and workloads in the same zone |
| **Region** | Group of multiple zones in a cloud area | Wide-area outage or failure of a region-level service | Multiple AZs; may affect shared control plane |
| **Control plane** | Kubernetes API/etcd, cloud management API | Unable to perform management/scaling operations | Data plane may still serve; changes/recovery are constrained |
| **Shared dependency** | DNS, IAM, KMS, registry, load balancer, monitoring | Failure with symptoms resembling multi-node/multi-AZ loss | Multiple zones and applications even when compute is healthy |

A **zone does not necessarily equal a completely independent physical data center**; definitions and isolation levels depend on the provider. Do not automatically claim that a multi-AZ system equals multi-region or already has disaster recovery capability.

### 1.2. Loss of Communication Differs from Loss of Serving Capability

Separate three observations:

1. **The control plane cannot observe the node:** `kubectl get nodes` shows `NotReady` or `Unknown`.
2. **The application cannot serve traffic:** users/health checks cannot reach the endpoint on the node.
3. **The machine or workload has actually stopped running:** verified by an independent source and appropriate state mechanisms.

These three observations **can be true simultaneously but are not equivalent**. When a node loses connectivity to the API server, application processes may still be running and continuing to write data. Quickly spinning up a second writer without isolating the old writer can lead to split-brain.

### 1.3. Failure Scope Diagram

~~~mermaid
flowchart TD
    U["Users / SLI"] --> LB["DNS, API gateway / Load balancer"]
    LB --> A["AZ A: node, VM, workload"]
    LB --> B["AZ B: node, VM, workload"]
    LB --> C["AZ C: node, VM, workload"]
    A --> D["Data service / quorum / volume"]
    B --> D
    C --> D
    CP["Shared control plane / IAM / DNS"] -. "Control and dependencies" .-> A
    CP -. "Control and dependencies" .-> B
    CP -. "Control and dependencies" .-> C
~~~

This conceptual diagram shows that three AZs are not automatically independent when they share a control plane, IAM, registry, or DNS configuration. An **actual service dependency map** is needed before designing a response.

## 2. Detection Signals and What Must Be Verified

### 2.1. Signal Groups

| Source | Signals | Limitations |
| --- | --- | --- |
| **User-facing SLI** | Error rate, latency, successful transactions, end-to-end synthetics | Confirms impact, but does not identify which node/AZ caused it |
| **Kubernetes** | Node `NotReady`, pod `Pending`, `Unknown`, readiness drop, volume attach events | Control plane or kubelet errors can make status stale/missing |
| **Cloud instance/VM** | Status checks, power state, guest/host health, network interface errors | Management API may lag behind or be experiencing an outage |
| **Network** | Packet loss, route/DNS resolution, per-zone health checks | One vantage point does not represent all zones |
| **Load balancer** | Healthy targets, target failures, traffic by zone/region | LB health checks may differ from user journeys |
| **Storage** | Volume attach/mount errors, read-only filesystem, I/O timeouts | Healthy compute does not guarantee a healthy data path |
| **Cluster data** | Quorum membership, leader election, replication lag, write availability | Cannot assume safe failover from a single observed state |
| **Provider status/support** | Infrastructure impact notices, tickets, remediation updates | Status pages may publish late or omit tenant-specific scope |
| **Recent changes** | Deployment, OS patch, CNI update, route, firewall, autoscaling | Temporal correlation alone does not prove causation |

**Initial signals are for forming hypotheses**, not concluding root cause. Within the first few minutes, simultaneously inspect **customer impact** and **failure-domain evidence**.

### 2.2. What Does a `NotReady` Node Mean?

In Kubernetes, `Ready=False` usually indicates that the node or a component on the node is reporting an unmet condition; `Ready=Unknown` usually indicates that the control plane has not received a status update within the expected time window. This is an **observed state**, not proof of a single root cause.

Possible causes include:

- Kubelet or container runtime stopped working.
- Node is overloaded on CPU/memory/disk, hit OOM, or is under resource pressure.
- CNI, route, firewall, or DNS error; network partition.
- Host/VM stopped running, kernel/OS error.
- API server or the path from the node to the API server is disrupted.
- Cloud provider integration is not updating status properly.
- Storage is hung, making applications unavailable even though the node still responds.

Only recreate a node after assessing **running workloads, volumes, network partitions, cluster quorum, and replacement safety**.

### 2.3. Independent Verification

A hypothesis that "AZ B is down" should be checked across **multiple sources that do not share the exact same dependencies**:

- How many nodes/VMs in AZ B are affected, and are nodes in AZ A/C showing similar symptoms?
- What do external and per-zone synthetic checks show?
- In which AZ are load balancer targets degrading?
- Do network routes, DNS, storage, IAM/KMS, and the control plane share a failure domain?
- Are application SLIs affected by region, endpoint, customer segment, and business flow?
- Has the provider announced an impact, and does the team's **service-level evidence** match?

If strong enough evidence is lacking, explicitly record **"zone outage unverified"** and maintain safe options suited to the level of uncertainty.

## 3. Impact Triage Before Choosing Measures

Losing one node while all replicas are healthy and there is no data risk may just be an operational task. Losing a zone that prevents many customers from transacting may be a Sev1 under policy.

### 3.1. Illustrative Impact Matrix

| Observed State | Impact to Measure | Suggested Response |
| --- | --- | --- |
| One worker node unreachable, service remains healthy | SLIs, singleton workloads, redundancy capacity | Platform triage; ticket/incident per policy and risk |
| Single VM hosting a critical service unresponsive | Customer journeys, RTO, recoverability | Page owner and platform, assess severity immediately |
| Multiple nodes in one AZ lost, traffic has errors but still serves | Error rate, latency, headroom, data | Activate incident coordination and assess traffic shifting |
| AZ lost, widespread production service disruption | Customers, critical services, data, time-to-recover | Incident Command, assign workstreams, communications |
| Control plane impaired while data plane is healthy | Ability to deploy/scale/repair; risk if another node fails | Assess operational risk, avoid declaring user outage if none exists |
| Data quorum lost or risk of two writers | Write capability, consistency, data loss/duplication | Protect data, engage SME owner, block unsafe failover |
| Multiple regions or shared dependency failing simultaneously | Business continuity, DR, RTO/RPO | Activate authority escalation and DR policy if criteria met |

This table is a **learning model**, not a replacement for an organization's severity matrix. Sev1/Sev2 labels must be based on published policy, not merely node loss counts.

### 3.2. Questions That Determine Priority

- Which user journeys are failing to complete? At what rate and in which regions?
- Is data being **written correctly, duplicated, lost, or unverifiable**?
- Is there a risk of cascading failure due to insufficient capacity, quota, or dependencies?
- Is self-healing actually happening, or is it merely assumed?
- Does the system require **decisions outside operational authority**: acceptable data loss, failover cost, feature degradation?
- Without further action within the response window, how will impact escalate?

## 4. Organizing Incident Command Once Thresholds Are Crossed

When impact is significant or multiple teams/dependencies are involved, a coordination role is needed rather than every engineer executing separate actions independently.

### 4.1. Roles

| Role | Primary Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Confirm scope/severity per policy, delegate tasks, maintain single source of truth, update cadence |
| **Technical lead (Platform/SRE)** | Architecture of impact, failure-domain investigation, mitigation options and risks |
| **Workload/service owner** | Verify user impact and functional checks, business errors, application rollback |
| **Data/Storage SME** | Quorum, leader, replication, volumes, data safety, and failover preconditions |
| **Network/LB SME** | Routes, DNS, LB health, traffic shifting, and per-AZ connectivity |
| **Cloud/provider liaison** | Support tickets, provider incident ID, evidence, and updates |
| **Communications lead** | Inform stakeholders/customers based on verified facts |
| **Scribe** | Timeline, decisions, actions, owners, outcomes, and open items |
| **Approver/authority** | Decisions on risk/cost/priority exceeding IC authority per policy |

One person may wear multiple hats in smaller incidents. For a multi-system zone outage, split into workstreams so the technical lead is not simultaneously remediating and updating every stakeholder.

### 4.2. Order of Priorities

1. **Protect data and change safety**: prevent double writers, volume deletion, or uncontrolled rollbacks.
2. **Reduce user impact** via the lowest-risk verified path.
3. **Preserve observability and communications**: dashboards, logs, backup communication channels.
4. **Restore long-term operational capability**: capacity, autoscaling, quorum, storage, owners.
5. **Verify genuine recovery** before closing the incident or returning traffic to the zone.
6. **Prevent responder overload** and plan shift relief if the incident persists.

### 4.3. Distinguishing Escalation Types

- **Notification/no-ACK escalation:** primary does not acknowledge alert → backup/last-resort escalation.
- **Functional escalation:** bring in specialists in cloud networking, storage, Kubernetes, database, or security.
- **Management/authority escalation:** required to approve trade-offs on data loss, cost, resource allocation, or support scope changes.
- **Incident Command:** coordinates the overall incident; does not turn the IC into someone holding all technical and business authority.

## 5. Initial Response Workflow: From Alert to Impact Map

The phases in the table are **organizational examples**, not a universal SLA. Urgency depends on severity and rate of impact.

| Phase | Goal | Output |
| --- | --- | --- |
| **Detection and ACK** | Assign accountable responder, distinguish notification from triage | Alert/incident ID, responder, timestamp |
| **Impact verification** | Understand affected users and data | SLIs, journeys, regions, provisional severity |
| **Failure-domain scoping** | Single node, VM group, network, storage, zone, or shared dependency? | Component map, hypotheses, confidence level |
| **Safety check** | Quorum, writer, volumes, stateful workloads, rollback feasibility | List of safe actions and items needing approval |
| **Mitigation proposal** | Shift load, restore capacity, reroute, or isolate fault | Plan, risks, executor, guardrails |
| **Controlled execution** | One clear operator per change, monitor impact | Change log and before/after metrics |
| **Verification** | Functionality, data, backlog, and stability | Mitigation/recovery evidence |
| **Post-incident** | Planned failback, tickets, RCA, and runbooks | Owners, schedule, and completion criteria |

### 5.1. First-5-Questions Checklist

1. **Which services are failing and what are users experiencing?**
2. **Which failure domain is verified, and from what evidence?**
3. **Are there stateful components, quorum, or hazardous writers involved?**
4. **Do surviving zones have sufficient capacity and permissions to absorb additional load?**
5. **Who is coordinating, who is executing, and who owns verification and updates?**

If questions 2 or 3 cannot be answered yet, prioritize **observation and non-destructive impact reduction** rather than mass node restarts/deletions.

## 6. Read-Mostly Observation Runbook for Kubernetes

This section illustrates **primarily read-only** commands. Syntax, access, and permissions must be verified against the actual environment; do not run on unauthorized clusters. Commands labeled "read-only" do not actively alter workloads, yet accessing logs or metadata must still comply with data security policies.

### 6.1. Inspecting Nodes, Placement, and Workload Status

~~~bash
# Select the right context/cluster before inspecting.
kubectl config current-context

# List nodes, status, and summary info.
kubectl get nodes -o wide

# If permissions allow, inspect node zone labels.
kubectl get nodes -L topology.kubernetes.io/zone

# Node conditions, taints, capacity, related events.
kubectl describe node <node-name>

# Pods on a suspected node.
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# Workloads not Ready or Pending across namespaces.
kubectl get pods -A -o wide

# View events, prioritizing timestamps and affected objects.
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

**Note:** `kubectl get pods -A` can produce a huge output; filter by service/namespace/zone to isolate scope. Kubernetes events may have short retention, and the API server may be impaired; **do not treat the absence of events as proof that everything is normal**.

### 6.2. Inspecting Scheduler, Controllers, and Volumes

~~~bash
# Available replicas and placement distribution.
kubectl get deployments,statefulsets,daemonsets -A -o wide

# Inspect why a pod is unscheduled / not Ready.
kubectl describe pod <pod-name> -n <namespace>

# Inspect PVC/PV and storage classes per available permissions.
kubectl get pvc -A
kubectl get pv
kubectl get storageclass

# Inspect PDBs, if present.
kubectl get pdb -A

# List nodes/zones with resource usage (requires working metrics API).
kubectl top nodes
~~~

A failing `kubectl top` may be due to **metrics-server/metrics API** unavailability and does not prove nodes have zero resource usage. When the control plane is impaired, independent observability sources are required: agent metrics, LBs, synthetic checks, cloud monitoring, or centralized logs.

### 6.3. Interpreting Output Accurately

| Signal | Possibilities to Check | Do Not Immediately Conclude |
| --- | --- | --- |
| `Node NotReady/Unknown` | Kubelet, host, network, API server | "The VM is definitely dead" |
| `Pod Pending` after node loss | Insufficient CPU/memory, topology/anti-affinity, PVC, quota | "Just restart the pod" |
| Long `ContainerCreating` | Image pull, CNI, volume attach/mount | "The application crashed" |
| `CrashLoopBackOff` | Config, dependency, startup, application error | "The node needs to be deleted" |
| `Pod Running` but service 5xx | Readiness, dependency, LB route, application | "The system has recovered" |
| `PVC Pending` or mount error | StorageClass/zone/volume topology, attach controller | "It can attach to any other node" |
| PDB unmet | Eligibility for **voluntary eviction** | "PDB gives absolute protection on node loss" |
| Cluster API timeout | Control plane or network path to API | "Every application in the cluster is dead" |

### 6.4. About PDBs, Taints, and Eviction

- **PodDisruptionBudget (PDB)** mainly governs certain **voluntary disruptions** such as API-initiated evictions; it **does not prevent node hardware failures**.
- The node controller may apply taints when a node becomes unavailable; pod eviction, wait times, and behavior can vary by **Kubernetes version, taints/tolerations, and cluster configuration**.
- Do not assume every pod automatically moves to another node after a fixed timeout. For stateful workloads, volume topology, node affinity, quota, scheduler constraints, or controller behavior may prevent replacement.
- **DaemonSets/static pods**, processes outside Kubernetes, and host-bound services have different lifecycles from standard Deployments.

## 7. Diagnosing Lost or Unavailable Nodes

### 7.1. Separating "Broken Node" from "Unreachable Node"

A node may stop sending heartbeats due to:

- OS/kernel crash, stopped VM, physical host failure.
- Network interface, route, firewall, CNI error, or network partition.
- Kubelet/container runtime failure, full disk, memory pressure.
- API server/control plane not receiving updates while the application still serves traffic.
- DNS or node certificate/authentication issues.
- Hung storage causing cascading failures in kubelet and the container runtime.

**Evidence should be correlated across** cloud VM status, host OS, network telemetry, LB targets, node conditions, storage, and SLIs.

### 7.2. OS/VM Observation Commands (When Authorized)

~~~bash
# Observe from the guest OS if reachable and authorized.
date -Is
uptime
df -h
free -h
ip -brief address
ip route

# Service status and kubelet logs (if systemd and kubelet are present).
systemctl status kubelet --no-pager
journalctl -u kubelet --since "30 minutes ago" --no-pager

# Recent kernel/I/O errors (may require elevated privileges).
journalctl -k --since "30 minutes ago" --no-pager
~~~

These commands are examples for Linux/systemd; other operating systems or infrastructures have equivalent checks. **Do not SSH into a suspected isolated machine to run mutating commands** before evaluating permissions and split-brain risks. If inaccessible, do not retry logins indefinitely; use telemetry and official rescue mechanisms.

### 7.3. Decision Matrix for Next Steps

| Evidence | Next Investigation Direction | Commonly Appropriate Action Once Verified |
| --- | --- | --- |
| One node lost, other nodes healthy, app has replicas | Node/VM health, workload placement | Let controller mechanisms replace workloads where capacity suffices, check LB |
| Multiple nodes in the same subnet lost | Switch, route, firewall, DNS, security controls | Engage network/platform SME; avoid restarting all nodes |
| Node healthy but pod unscheduled | Resources, taints, affinity, quota, PVC | Add valid capacity or fix identified constraints |
| Container running but LB marks unhealthy | Readiness, ports, network policy, app dependencies | Fix serving path and verify user journey |
| Stateful pod stuck on node/volume | Volume attach, fencing, leader/quorum, topology | Use data-specific runbook; do not force-detach arbitrarily |
| API server down while data plane still serves | Control-plane recovery, external monitoring | Preserve serving state, limit changes, escalate incident as needed |

### 7.4. Operations That Must Be Treated as Risky Changes

- `kubectl drain`, `kubectl delete node`, deleting StatefulSet pods.
- Force-deleting pods attached to volumes where a writer might still be running.
- Rebooting VMs/nodes, replacing images, terminating instances, or modifying autoscaling groups.
- Force-detaching/reattaching volumes, deleting PVCs/PVs, or altering reclaim policies.
- Changing cluster membership, manual leader election, or adjusting quorum.
- Cutting traffic or changing DNS broadly.

These operations are **not default diagnostic steps**. Perform them only after verifying the failure mode, with a runbook or policy-compliant approval, an accountable operator, and appropriate observability/rollback capabilities.

## 8. Responding to Unavailable VMs and Host Infrastructure

A VM incident may lie in the **guest OS**, **physical host/hypervisor**, **boot disk**, **network interface**, **storage backend**, or **management platform**.

### 8.1. Layer-by-Layer Inspection

| Layer | Question | Evidence Source |
| --- | --- | --- |
| **Cloud/virtualization control plane** | Is the instance reported running/stopped? Is the API working? | Instance status, audit/change events |
| **Host/system health** | Did the host fail or is it under maintenance? | Provider health, host telemetry, support case |
| **Guest OS** | Are OS boot, kernel, system services, and filesystem normal? | Console/logs/agent per permissions |
| **Network** | Are IP, routes, security groups/firewalls, and load balancer targets connected? | Network flows/health checks, packet loss |
| **Storage** | Can boot/data volumes attach, mount, and perform I/O? | Volume health, controller events, filesystem logs |
| **Application** | Is the service on the VM accepting requests and writing data correctly? | SLIs, synthetics, logs, transaction tests |
| **Replication/cluster** | Are there real standby machines and a safe failover mechanism? | Cluster membership, replication, leader/writer |

### 8.2. When Can Replacing a VM Be Safe?

Replacing an instance is relatively straightforward **when it holds no unique state**, uses managed immutable images/configs, stores data in a system with proper replication, and the load balancer/scheduler knows to drain failed targets.

Conversely, for VMs containing:

- A database primary or writable filesystem.
- Stateful services using fixed IP/host identity.
- Unreplicated local ephemeral data.
- Licenses or secrets bound to machine identity.
- Storage with single-writer requirements.

Follow the **dedicated runbook for state, membership, data, and fencing** before creating or attaching a replacement VM. **Do not assume snapshot backups guarantee recovery of all latest transactions**; check actual RPO.

### 8.3. An Unavailable Management Path Does Not Mean VMs Are Not Serving

When cloud APIs stop responding while the LB still routes requests successfully:

- Prioritize **keeping the data plane stable**.
- Temporarily avoid mutating commands that rely on the control plane until verified.
- Monitor headroom, replicas, and exposure window if another VM fails.
- Engage platform/provider liaison for updates on management-plane outage scope.
- Identify recovery options while APIs are unavailable; do not assume autoscaling works.

This can still be a **management and resilience incident** even when users see no errors yet.

## 9. When an Availability Zone Is Impacted

An **AZ outage** may not be completely "black": compute might still run while zone-level networking, storage, or a managed service fails. Thus the concept of "losing a zone" must specify **which resource types are affected**.

### 9.1. Checking the Deployment Map

| Component | Key Questions |
| --- | --- |
| **Workload replicas** | Are pods/VMs actually spread across AZs or concentrated in one AZ? |
| **Load balancer/ingress** | Are there healthy targets in surviving AZs; can LB/DNS steer traffic? |
| **Auto scaling / scheduler** | Can node groups scale in other AZs, and is quota sufficient? |
| **Capacity headroom** | If one AZ is lost, can surviving zones actually carry the load? |
| **Persistent storage** | What are the zone limits, replication, and attach constraints for volumes? |
| **Database** | What is the quorum/leader/writer state, replica location, and replication lag? |
| **Identity/key management** | Are IAM/KMS dependencies or shared endpoints functioning? |
| **Service discovery/DNS** | Are endpoints, TTLs, caches, and health probes updating properly? |
| **Data residency** | Are there legal/technical restrictions on shifting processing elsewhere? |
| **Provider support** | Is there a confirmed incident, ticket, and update cadence? |

### 9.2. Scope-Based Response Flow

~~~mermaid
flowchart TD
    A["Multiple nodes/VMs in one AZ failing"] --> B["Verify SLIs + per-zone errors"]
    B --> C{"Evidence of shared dependency failure?"}
    C -- "Yes" --> D["Check network, control plane, storage, IAM"]
    C -- "Unclear" --> E["Scope the zone and continue independent verification"]
    D --> E
    E --> F{"Stateless or stateful workload?"}
    F -- "Stateless" --> G["Check capacity, rescheduling, LB traffic"]
    F -- "Stateful" --> H["Check quorum, fencing, volumes, consistency"]
    G --> I["Propose mitigation and guardrails"]
    H --> I
    I --> J["IC/owner approves scope per policy"]
    J --> K["Execute by workstream and monitor SLIs"]
    K --> L["Verify user journeys, data, backlog"]
    L --> M["Maintain or end mitigation; planned failback"]
~~~

You do not need to wait for the provider to declare an "official AZ outage" to act if **impact and evidence are sufficiently clear**, yet do not automatically assume every error inside an AZ shares the same root cause.

### 9.3. One Zone Differs from One Region

In multi-AZ within a single region:

- Spreading nodes can tolerate compute/zone faults.
- Certain **control plane, IAM, DNS, API, registry, or networking** services may still be shared.
- Shifting workloads to another AZ usually stays **within the same region**, provided zone-level storage, quota, and load balancers support it.
- Do not infer automatic compliance with **region-level disaster recovery (DR)** objectives.

Failing over to **another region** introduces questions about **RTO/RPO, replication, DNS, legal/compliance, secrets, configuration, traffic, capacity, and decision authority**. That is a separate decision governed by DR policy, not a default action for a node outage.

## 10. Stateless Workloads: Fast Recovery Without Complacency

**Stateless** workloads can typically be recreated on another node/AZ when:

- Sufficient replicas exist and are truly distributed across failure domains.
- Images/configs/secrets are available and not blocked by an impaired registry/SSO.
- The scheduler has nodes with enough CPU/memory, matching architecture, and compatible taints/tolerations.
- Readiness/health checks reflect genuine serving capability.
- Load balancers remove failed targets and steer traffic appropriately.
- Required session/state data is stored externally outside the pod or loss is acceptable by design.

### 10.1. Why Might Pods Fail to Start in a Healthy Zone?

| Symptom | Possibility | Direction |
| --- | --- | --- |
| `Pending` due to insufficient CPU | Remaining capacity is insufficient | Check autoscale/quota, scale valid nodes, throttle/shed traffic |
| `Pending` due to affinity | Workload is pinned to old node/zone | Evaluate constraints and risks before changing |
| Unable to pull image | Registry or DNS is unavailable | Use prepared image/caching plan; do not bypass auth |
| Pod ready but LB does not route | Endpoint health, ingress, routes, network policies | Inspect traffic chain and end-to-end synthetics |
| Scale does not increase | Cloud API, quota, instance type out of capacity | Use approved alternative capacity or shed load |
| Pod continuously crashes in new zone | Zone-specific config/secrets/dependencies differ | Check logs, env, IAM, data path, and health probes |

### 10.2. Why Simply Increasing Replicas Is Not Enough

Adding replicas within the **same AZ** does not improve AZ fault tolerance. Topology spread constraints, anti-affinity, and multi-AZ deployment strategies can help, but **actual scheduler outcomes** must be verified. A "prefer to spread" rule may fail to guarantee minimum replicas per zone when capacity or other constraints conflict.

**Do not increase replicas unboundedly during a zone loss** without checking CPU, database connections, caches, downstream limits, and quotas: restoring the front-end can turn backend dependencies into the next bottleneck.

## 11. Stateful Workloads: Quorum, Fencing, and Data Safety

This is the area most prone to severe impact. **Stateful** systems include databases, queues, storage systems, consensus clusters, leader/follower setups, and workloads attached to persistent volumes.

### 11.1. Quorum and Placement

For a simple consensus group with **N voting members**, majority quorum is typically:

~~~text
majority_quorum = floor(N / 2) + 1

N = 3 -> requires 2 members able to communicate/reach consensus
N = 5 -> requires 3 members able to communicate/reach consensus
~~~

This is a **majority concept**, not a complete description of every database/storage protocol. Verify **actual voting members, topology, and product-specific behavior**.

**Example A:** Three voting members placed one each in AZ A, B, and C. If B is lost while A and C can communicate, A+C can retain majority (2/3). However, whether the application can continue writing still depends on leader election, replication/data health, and product failover mechanics.

**Example B:** Three voting members, with two in A and one in B. If AZ A is lost, only one member in B remains → insufficient for 2/3. The system spans "two AZs" yet **cannot survive losing the AZ holding the majority**.

**Example C:** Enough pods remain, but a network partition prevents members from **reaching consensus**. `Running` status alone does not prove write availability.

### 11.2. Split-Brain and Fencing

**Split-brain** is a state where two sides of a distributed cluster both believe they hold authority to act as primary/writer, causing conflicts or inconsistency. Hazardous scenario:

1. Primary node loses contact with the control plane yet keeps running and writing to storage.
2. Responders assume the node is dead and force-delete the pod or force-detach the volume.
3. A new instance is launched and also assumes the writer role.
4. Two write paths compete, or data diverges.

**Fencing** is a mechanism ensuring the old node/writer **can no longer write** before allowing a new writer to operate. Mechanisms depend on the technology: strict consensus/lease mechanisms, storage-layer fencing, power fencing, access tokens/epochs, or product procedures. **Do not improvise fencing by guessing IPs or SSHing blindly.**

### 11.3. Volume Locality and Data Zones

Many persistent volumes carry **AZ/topology constraints**. A pod in another AZ may be unable to mount a volume from a failed AZ, even if healthy nodes exist. Know:

- Storage type and replica/backup/snapshot policies.
- PV/PVC node affinity or binding mode.
- Whether volumes allow concurrent attach or only single-writer; multi-attach limits.
- Whether data replicas exist in another zone or require restoration.
- RPO/RTO, replication lag, and latest data state.
- Fencing and write-safety guarantees when the old node has not been confirmed powered off.

**A snapshot is a point-in-time state**, not an automatic guarantee against losing transactions after the snapshot timestamp. Restoring can also overwrite updates, so backup decisions require an authorized owner to assess risk and reconcile data.

### 11.4. Mitigation Options Across Stateful Scenarios

| Scenario | Safety Priority | Do Not Rush |
| --- | --- | --- |
| One follower replica dies, quorum intact | Verify replication, replace member per runbook | Force-remove leader or reset cluster |
| Primary isolated, new leader elected by consensus | Check fencing/epoch and write path | Allow old primary back as writer uncontrolled |
| Quorum lost | Protect state, engage DB owner, follow product recovery procedure | Alter membership/quorum manually to "turn green" |
| Stateful pod waiting on old AZ PVC | Assess storage replication/restore and topology | Force-detach volume while old writer may still run |
| Queue retains backlog after failover | Check acks, idempotency, duplicate/lost messages | Treat `pod Ready` as recovered data |
| Database has large lag | Assess RPO and last committed state | Promote replica just because it responds |
| Control plane lost while data plane still writes | Keep write path safe, monitor independently | Recreate leader/cluster from incomplete information |

## 12. Capacity and Quotas: Can Healthy Zones Really Handle the Load?

Shifting traffic away from a broken AZ can reduce errors immediately, yet can also **overload surviving zones**. Calculate before shifting everything.

### 12.1. Illustrative Capacity Calculation

Suppose a stateless service spans three AZs: A, B, and C. Each AZ steadily serves up to **400 requests/second** at acceptable latency; current traffic is roughly **1,000 requests/second**.

~~~text
Pre-outage capacity = 3 × 400 = 1,200 req/s
Current load        = 1,000 req/s

If AZ B is lost:
A + C capacity      = 2 × 400 = 800 req/s
Capacity shortfall  = 1,000 - 800 = 200 req/s
Relative shortfall  = 200 / 1,000 = 20% of current load
~~~

Shifting all 1,000 req/s to A+C without adding capacity, throttling, or shedding load can degrade the surviving AZs and widen the incident.

**This is an idealized example.** In practice, effective capacity is constrained by CPU, memory, connection pools, DB throughput, network bandwidth, storage IOPS, warm-up, and autoscaling lag. The "400 req/s" threshold must be grounded in **load testing and SLIs**, not vCPU counts alone.

### 12.2. Questions Before Shifting Traffic

- Are targets in surviving AZs **application-healthy**, not merely reachable?
- What is the capacity headroom when combining **current traffic + shifted traffic**?
- Does the autoscaler have permissions and quota to create nodes/VMs; does the instance type have capacity?
- Can downstream databases, caches, queues, LBs, and API limits keep up?
- Are approved **rate limiting, backpressure, queueing, or business-flow prioritization** mechanisms available?
- How do DNS/LBs shift traffic; how are TTLs, session affinity, and open connections affected?
- Does the shift have a **canary/progressive rollout** and rollback criteria?
- If healthy zones overload, is there an acceptable degraded mode or fail-safe?

### 12.3. Cloud Provider Limits

Ability to launch new VMs may be blocked by:

- Account/region/instance-family quotas.
- Instance capacity shortages in the target AZ.
- Control plane API, IAM, KMS, or image registry outages.
- Exhausted IP/subnet allocations, network routes, or load balancer target slots.
- Scaling limits of downstream databases and services.
- Cost/risk exceeding operational authority, requiring proper approval.

**Do not assume autoscaling will save an AZ outage** solely because max replicas are configured high. Practice **AZ loss + load surge + quota limits** and document remaining capacity.

## 13. Choosing Mitigation Strategies by Failure Domain

### 13.1. Strategy Matrix

| Condition | Possible Options | Preconditions | Primary Risks |
| --- | --- | --- | --- |
| Stateless node dead, capacity available | Controller recreates pods/VMs, LB removes failed target | Sufficient quota, topology, images, network | Pressure on healthy zones |
| One AZ impaired, LB still sends traffic to failed targets | Update health/routing or approved traffic shift | Other healthy targets have sufficient capacity | Shifting full load triggers cascade failure |
| Singleton VM with active-passive setup | Failover per service runbook | Old writer fenced, data meets RPO | Split-brain, data loss |
| Node/VM unreachable due to network partition | Check network and independent management paths | Know machine might still be running | Deleting/launching extra instances while old writer lives |
| Stateful replica failed, quorum intact | Recover replica via cluster mechanisms | Membership, replica health, correct storage | Losing quorum from improper actions |
| Quorum lost | Activate data recovery/authority process | Product procedure, data assessment | Data loss or two leaders |
| AZ lost and surviving zones lack capacity | Controlled scaling, load shedding, prioritize critical traffic | Quota, downstream health, approvals | Increased errors from load storm |
| Provider zone affected and management API down | Keep data plane safe, use support channel and prepared fallback | Telemetry outside main API | Changes fail to complete |
| Verified region-level outage | Region DR/failover per policy | RTO/RPO, data, DNS, cost, authority | Data divergence and unprepared traffic shift |

There is no single "restart and everything will be fine" action for all situations. The IC must weigh **time to mitigate, confidence level, reversibility, and data risk**.

### 13.2. Decision Sequence

~~~mermaid
flowchart TD
    A["Node/VM/AZ reported failing"] --> B["Verify user and data impact"]
    B --> C{"Failure domain clear enough?"}
    C -- "No" --> D["Observe multiple sources, avoid state-destroying actions"]
    D --> E["Check lowest-risk options"]
    C -- "Yes" --> E
    E --> F{"Stateful workloads or writer/quorum involved?"}
    F -- "Yes" --> G["Data SME: fencing, quorum, volumes, RPO"]
    F -- "No" --> H["Capacity, topology, LB, autoscaler"]
    G --> I["Propose mitigation + guardrails + permissions"]
    H --> I
    I --> J["IC/authorized lead confirms per policy"]
    J --> K["One operator executes each change"]
    K --> L["Measure SLIs, data, capacity, and new events"]
    L --> M{"Impact reduction target met?"}
    M -- "No" --> N["Stop/safely rollback or switch option"]
    M -- "Yes" --> O["Monitor, verify recovery, plan failback"]
~~~

### 13.3. Controlled Load Shedding Options

When capacity cannot be restored quickly enough, consider options allowed by architecture and approval:

- Temporarily degrade/disable **non-core features** via feature flags.
- Restrict resource-heavy requests; apply fair rate limits.
- Queue background work and drain gradually as headroom recovers.
- Prioritize critical transactions without losing data or leaving half-completed states.
- Apply backpressure to avoid retry storms hitting databases.
- Freeze non-essential rollouts/maintenance during the incident.

Do not use load shedding if it causes **lost orders/unrecorded payments** without idempotency and clear state handling. Evaluate business impact and communications.

## 14. Preventing Cascade Failures and Retry Storms

After a node/AZ fails, traffic concentrating on surviving capacity can trigger:

- Overloaded connection pools; retries multiply real load several times over user requests.
- Increased cache misses as new pods cold start.
- Growing queue lag; workers retrying jobs causing business duplicates.
- Misconfigured circuit breakers; overly long timeouts.
- Autoscaler adding pods while databases/volumes do not scale alongside.
- DNS/LB routing errors causing retry loops through unhealthy targets.
- Multiple teams restarting services simultaneously, reducing capacity further.

### 14.1. Signals to Watch During Mitigation

| Signal | What to Do When Degrading |
| --- | --- |
| User success/latency SLI | Reassess severity, stop/reverse harmful action |
| Request volume and retry rate | Check retry amplification, consider backoff/jitter/idempotency |
| DB connections/CPU/replication | Check downstream saturation, do not scale front-end unboundedly |
| Queue length/age/dead-letter | Assess data/business delay, assign reconciliation owner |
| LB healthy targets by AZ | Detect traffic still hitting broken targets or overloading healthy zones |
| Node/VM headroom | Calculate survivability if another replica/AZ fails |
| New error codes/failure modes | Do not merge everything into the old incident without evidence |
| Alerting/paging health | Ensure new incidents still reach capable responders |

### 14.2. Idempotency Principles

Especially for payments, retried requests after a zone outage may be re-sent when clients or queues **are unsure whether the prior transaction succeeded**. Require:

- Idempotency keys/transaction IDs per application contract.
- Querying business transaction state before re-running non-idempotent operations.
- Distinguishing "request timeout" from "transaction never recorded."
- Reconciling transactions in the affected zone and post-failover.
- Having the business data owner sign off on recovery criteria.

**Restoring HTTP 200 is not enough to prove data accuracy.**

## 15. Provider Channels, Escalations, and Communications

### 15.1. When to Engage the Cloud/Platform Provider?

- Evidence shows multiple instances/AZs impacted by provider host/network/storage issues.
- Cloud APIs, LBs, block storage, or managed services are not working.
- Capacity/quotas or zone failover features are not behaving as documented.
- Need confirmation of outage scope, expected update schedule, or support guidance.
- Need investigation into layers the team cannot inspect, such as hypervisor or backbone.

However, **do not wait for provider replies before reducing impact** if the team has safe measures and proper authority.

### 15.2. Technical Support Request Template

> **[Platform incident – support request]** Since 02:11 ICT, multiple VMs in AZ B of hypothetical region X simultaneously reported abnormal instance/guest/network health; AZ A/C have not shown similar symptoms. The Payment API service is seeing elevated transaction failures and is currently operating under a safe load-shedding plan. Please verify **which services/resources are impacted, scope, update channel, and recommended actions**. We have the list of resource IDs shared via the secure channel, timestamps, and health check evidence. Internal incident: INC-EXAMPLE-201, IC: incident commander role.

Never put tokens, access keys, customer data, or sensitive internal details into unauthorized support channels. A provider ticket **does not replace** an internal incident owner.

### 15.3. Stakeholder Update Template

> **[INC-EXAMPLE-201 | Sev1 per hypothetical policy | 02:20 ICT]** We are responding to an infrastructure incident with evidence affecting multiple nodes in one deployment zone. Users may experience payment errors or elevated latency. Engineering is shifting load within capacity limits and monitoring data consistency; final root cause is not yet confirmed. Next update on the schedule announced by the IC. We will only declare recovery once end-to-end transactions and data metrics meet criteria.

**Do not give unsupported recovery time estimates (ETAs)** merely to relieve pressure. Communications must separate **what is observed**, **what is under investigation**, and **actions underway**.

## 16. Case Study: AZ B Disruption, Payment API Degraded

**Hypothetical training scenario:** Production Payment API runs stateless workloads spread evenly across AZ A/B/C; the database cluster uses **three voting members, one per AZ**. A network/storage incident affects AZ B. Zones A/C remain operational. The team does not initially know whether nodes in B have stopped or are merely isolated.

### 16.1. Hypothetical Timeline

| Time ICT | Observations and Actions | Safe Decisions |
| --- | --- | --- |
| **02:10** | Payment synthetic failures spike; primary paged | Responder ACKs, verifies SLI and incident |
| **02:13** | Multiple AZ B Kubernetes nodes `Unknown/NotReady`; some LB targets unhealthy | Do not conclude B hosts are dead yet |
| **02:15** | IC activated due to broad customer impact; workstreams assigned | Platform, payment, DB, network, communications |
| **02:18** | Cloud/network telemetry shows errors concentrated in AZ B; A/C mostly operational | Scope failure domain with increasing confidence |
| **02:21** | DB team confirms A and C retain 2/3 voting members; writes remain accepted | Do not force-promote writer; monitor quorum/replication |
| **02:24** | LB still routing partial traffic to failing targets in B | Propose controlled traffic shift per health/capacity |
| **02:27** | Platform verifies A/C lack headroom for full load | Apply controlled scaling/load shedding, do not shift 100% blindly |
| **02:33** | Traffic shifts gradually, error rate drops; retry queue grows | Do not declare full recovery yet |
| **02:42** | Database read/write stable; payment API improves; some pods `Pending` due to affinity | Assign placement review after checking workload/volumes |
| **03:05** | End-to-end synthetics and SLIs meet hypothetical mitigation threshold; backlog remains | Mark "mitigated," retain reconciliation and monitoring owners |
| **04:15** | Provider reports AZ B recovering; insufficient stability evidence yet | Do not rush bulk failback |
| **06:30** | Queues and transactions reconciled; metrics meet policy criteria | IC may consider confirming recovery if complete |
| **Next shift** | Evaluate when to bring AZ B back, check capacity and data | Failback as separate change with guardrails and owner |

Timestamps and milestones are **fictional examples**, not real product RTOs or SLAs.

### 16.2. Workstreams

| Workstream | Owner | Tasks to Complete |
| --- | --- | --- |
| **Application** | Payment technical lead | SLIs, routes, feature flags, end-to-end checks, latency |
| **Platform/Kubernetes** | SRE/Platform | Node/AZ health, placement, capacity, autoscaling, images |
| **Data** | DB SME | Quorum/writer/replication, transaction correctness, backlog |
| **Network/LB** | Network SME | LB targets, routes, DNS, per-AZ packet loss |
| **Provider liaison** | Cloud/platform contact | Tickets, scope, updates on AZ B |
| **Incident Command** | IC | Decisions, timeline, update cadence, role assignment, and risks |
| **Business** | Payment/data owner | Transaction reconciliation, duplicate/lost checks, closure criteria |

### 16.3. Branch A: Node B Still Running with Write Access

This case requires extreme caution. Do not force-detach volumes, force-delete pods, or "elect a new leader" without verifying **fencing/lease/quorum mechanisms**. Data owners must evaluate write paths, membership, and conflict risk before altering the cluster.

### 16.4. Branch B: A/C Lack Capacity

The IC must not treat shifting all traffic to A/C as an automatic option. Combine controlled capacity scaling, quota checks, throttling non-core functions per policy, prioritizing essential transaction flows, and monitoring saturation. If significant business trade-offs are required, invoke management/authority escalation.

### 16.5. Branch C: Database Loses Quorum Despite Two Surviving AZs

If two required voting members resided in B or lost communication over a shared network, A/C may **lack valid write authority**. Do not assume "two AZs remaining is enough." Escalate to the DB SME and follow product recovery procedures based on data risk, RPO, and approval authority. Protecting data matters more than turning dashboards green with arbitrary membership commands.

### 16.6. Branch D: AZ B Returns with Stale State

When B recovers, pods, VMs, or data replicas may carry **stale state**. Check rejoin/resync mechanisms, storage fencing, replica lag, data correctness, and traffic-serving preconditions before re-enabling. An AZ showing "healthy" on a status page does not prove all workloads are safe.

## 17. Decision Log, Runbook Template, and Evidence

### 17.1. Sample Decision Log

| Time | What Is Known | Hypothesis / Confidence | Choice | Decision Maker | Executor | Guardrails / Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| 02:18 | Multiple AZ B nodes unresponsive | Zone network/storage issue; root cause unconfirmed | Scope failure domain | IC | Platform | Do not change stateful writer until verified |
| 02:24 | LB routing to failing targets | Health targets not excluding fast enough | Limited traffic shift | IC/owner per authority | Network | Monitor A/C capacity and latency |
| 02:33 | Errors drop, queue rises | Retry backlog from outage | Monitor, reconcile | Technical lead | Data team | Do not close incident while data work remains open |

**Do not erase wrong hypotheses from the timeline**; record which evidence disproved them. This is the foundation of a blameless postmortem.

### 17.2. Self-Contained Runbook Template

~~~markdown
# Platform outage runbook — <service/cluster>

## 1. Symptoms and Scope
- Alert/incident ID, snapshot timestamp:
- User-facing SLIs and impact level:
- Cluster/region/AZ, affected nodes/VMs/hosts:
- Control plane vs data plane signals:
- Confirmed facts and unknowns:

## 2. People and Contacts
- Primary, backup, IC, technical lead:
- Storage/DB, Network, Cloud provider contacts:
- Emergency communication fallback:
- Authorized approver for DR/data-loss risk:

## 3. Safe Observation
- Dashboards/health checks:
- Kubernetes node/pod/PVC events:
- Cloud instances, hypervisors, storage, network:
- Topology placement, LB targets, quotas, headroom:
- Data quorum, writer, replication, fencing:

## 4. Mitigation Options
- Option A: stateless reschedule / node replacement
- Option B: LB traffic shift / capacity adjustment
- Option C: data-specific failover / restore per dedicated runbook
- Triggers, approvals, operators, limits, and rollback for each option:

## 5. Communications and Coordination
- Current severity, IC, incident bridge:
- Update cadence and communications owner:
- Provider ticket and update schedule:
- Open work, risk owners, next review:

## 6. Recovery Criteria
- User SLIs / synthetic transactions:
- Database/queue correctness, backlog:
- Replicas/quorum/volumes and standby capacity:
- Sufficient observation window per policy:
- Who holds authority to declare recovery:

## 7. Failback and Post-Incident
- Criteria for zone/node genuine stability:
- Rejoin/rebuild/resync, data verification:
- Canary/progressive traffic return:
- Coordinator, timing, and rollback:
- Timeline, postmortem, runbook/alert improvements:
~~~

### 17.3. Pseudo-Policy Configuration

~~~yaml
# PSEUDO-POLICY — for learning only, do not deploy directly.
service_id: payment-api-production
platform: kubernetes-and-cloud-vms
support: "24x7"

detection:
  primary: user_journey_sli_and_synthetic
  correlate: [node_health, vm_health, zone_network, storage]
  avoid_inference: "NotReady is not proof of powered-off VM"

incident:
  activate_ic_when: approved_impact_or_complexity_threshold
  maintain_roles: [IC, technical_lead, data_owner, network_owner, comms]
  record_all_changes_and_decisions: true

failure_domain:
  classify: [process, node, vm, host, subnet, zone, region, shared_service]
  verify_from_multiple_sources: true

safety:
  check_data_quorum_and_writer: true
  require_fencing_before_new_writer_when_applicable: true
  do_not_force_detach_or_delete_stateful_resources_by_default: true
  single_accountable_operator_per_change: true
  preserve_backup_and_rollback_plan: true

mitigation:
  stateless:
    check_capacity_quota_topology: true
    verify_load_balancer_route: true
  stateful:
    require_product_specific_recovery_runbook: true
    evaluate_rpo_rto_and_consistency: true
  traffic:
    progressive_shift: true
    stop_on_surviving_zone_saturation: true

recovery:
  verify: [user_sli, end_to_end_transactions, data, backlog, capacity]
  failback_requires_separate_validation: true
  keep_open_work_owner: true
~~~

This illustrative example **does not replace specific runbooks for Kubernetes, cloud providers, storage/database products, or actual approval regulations**.

## 18. Recovery Means More Than Nodes Turning Green

There are three distinct milestones:

1. **Mitigation:** customer impact is reduced by rerouting, adding capacity, or restoring partial functionality.
2. **Recovery:** the service meets stability criteria under policy, including user journeys, data, and non-ignorable risks.
3. **Full restoration/failback:** architecture state and redundancy return to normal design, or a newly approved long-term state.

### 18.1. Layers Requiring Confirmation

| Layer | Questions |
| --- | --- |
| **Compute** | Are nodes/VMs/pods at sufficient count, right versions, and not crashing repeatedly? |
| **Routing** | Have LB/DNS removed failed targets, are healthy targets sufficient, and are routes per policy? |
| **Capacity** | Do CPU/memory/network/storage/headroom suffice to survive one more failure? |
| **Application** | Are synthetics and end-to-end transactions succeeding, meeting latency/SLOs? |
| **Data** | Are quorum, replication, write consistency, transaction IDs, and idempotency intact? |
| **Backlog** | Are queues/dead-letters/retries, stuck jobs, and reconciliation assigned to owners? |
| **Security** | Have temporary permissions, exceptions, tokens/emergency configs been properly managed? |
| **Operational readiness** | Are monitoring, paging, runbooks, emergency channels, and backups still working? |
| **Customer obligations** | Have updates been sent, and affected scope/ongoing risks accurately disclosed? |

### 18.2. Failback Is Its Own Risky Change

When AZ B regains capacity, **there is no need to return traffic immediately** if A/C are serving stably and data is unverified. Failback requires:

1. Verifying network, storage, and cloud API stability over a policy-compliant period.
2. Checking node/VM images, configs, patches, permissions, and security.
3. Ensuring stateful replicas resync/rejoin per runbook, with no conflicting old writer.
4. Checking readiness and running end-to-end tests inside the zone.
5. Shifting traffic gradually/via canary with guardrails.
6. Monitoring SLIs, errors, latency, data, cache warm-up, and saturation across all zones.
7. Keeping rollback/reverse traffic shifting ready with a clear operator.
8. Updating the incident/change timeline, publishing results and open items.

If failback carries more risk than maintaining the temporary state, **separate failback into a controlled post-incident change**, with clear risks, owner, and deadline.

## 19. Testing and Drilling Node/VM/AZ Failures

**Do not disrupt production for drills without explicit approval, blast-radius limits, and clear rollback.** Prioritize tabletop exercises, staging environments with matching topology, controlled failure injection, and stop controls.

### 19.1. Drill and Test Matrix

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| **PI01** | One stateless node lost, service remains healthy | Replicas replaced or routed around failed target, SLIs met |
| **PI02** | Node `NotReady` due to kubelet failure, VM still running | Do not immediately assume dead host; investigate right layer |
| **PI03** | Network partition, old DB primary may still write | No dual writer created; fencing/consensus verified |
| **PI04** | Singleton VM lost | Recovery per state and RPO runbook, no volume deletion |
| **PI05** | One AZ lost with multi-AZ stateless workload | Capacity, LB, and scheduler work; customer SLIs monitored |
| **PI06** | Surviving AZs lack 20% capacity | Detect headroom gap and shed/manage load per policy |
| **PI07** | Quota blocks scale-out | Approved alternative capacity/load-shedding plan exists |
| **PI08** | Pod `Pending` due to zone affinity | Constraint identified; no blind edits |
| **PI09** | Stateful PVC cannot mount in new zone | Volume topology understood, no arbitrary force-detach |
| **PI10** | One follower in 3-member cluster lost | Quorum and write path remain valid; controlled recovery |
| **PI11** | Two voting members in same zone lost | Quorum loss detected, leader not forced manually |
| **PI12** | Control plane down while data plane healthy | Not mistaken for user outage; monitoring and API-outage plan |
| **PI13** | Shared DNS/IAM failure breaks multiple AZs | Shared dependency identified, no mass reboots |
| **PI14** | LB health check green while transactions fail | End-to-end synthetics block false recovery declaration |
| **PI15** | Retry storm during traffic shift | Backoff/backpressure and downstream capacity evaluated |
| **PI16** | New Sev1 arrives during AZ outage | Separate/backup responder receives alert, nothing missed |
| **PI17** | IC/technical lead shift handover mid-incident | Handover/read-back, continuity of decisions and timeline |
| **PI18** | Provider status page not yet updated | Team acts on its own data, certainty level explicitly stated |
| **PI19** | Provider API unavailable when scaling needed | Prepared plan executed or risk escalated |
| **PI20** | Data replica has large lag before promotion | RPO and data correctness reviewed prior to decision |
| **PI21** | AZ returns with stale replica | Rejoin/resync/fencing verified before taking traffic |
| **PI22** | Volume force-detached in simulated scenario | Test catches dual-mount risk, blocks unguarded action |
| **PI23** | Primary alerting/paging also lives in failed AZ | Independent detection and communication channel receives ACK |
| **PI24** | Transaction data risks duplication after retries | Idempotency/reconciliation and data owner involved |
| **PI25** | Traffic shift achieves low errors but saturates surviving zones | Monitored and stopped/reversed per guardrails |
| **PI26** | Multi-zone placement declared but pods pile in one AZ | Placement review catches topology gap |
| **PI27** | Maintenance running when AZ fails | IC coordinates safe freeze/rollback without secondary outage |
| **PI28** | Region impacted, requiring DR to another region | Decision based on RTO/RPO, data, authority, and separate DR tests |
| **PI29** | Incident spans multiple shifts | Responder/IC relief present, backup still catches new alerts |
| **PI30** | SLIs recover while backlog/data unfinished | Do not close without owner; distinguish mitigation and recovery |

### 19.2. Required Drill Evidence

- Scenario ID, service/environment, simulated components, and failure domain.
- **Before/after** states: nodes/VMs, pods, LB, traffic, storage, quorum, SLIs.
- Timestamps with timezone, who ACKed, and who coordinated.
- Hypotheses, eliminated data, and confidence levels.
- Which **test actions were allowed**, executor, guardrails, and stop mechanisms.
- Results for quota/capacity, stateful placement, data, and user journeys.
- PASS/FAIL/BLOCKED outcome, reason, ticket, owner, and retest date.
- Safeguards preventing data loss, secret leakage, and paging the wrong people.

## 20. Metrics for Evaluating Platform Incident Response Quality

| Metric | Purpose | Notes |
| --- | --- | --- |
| **Time to detect impact** | From impact onset to signal detection per definition | Needs independent source if monitoring sits in failed zone |
| **Time to qualified ACK/engage** | Until a responder capable of real triage acknowledges | Do not equate `sent` with ACK |
| **Failure-domain identification time** | Until fault scope is narrow enough for decisions | Do not force premature conclusions |
| **Time to mitigation** | When user errors/impact drop per criteria | Differs from when a node turns Ready |
| **Time to verified recovery** | When application, data, backlog, and risks meet thresholds | Look beyond HTTP success |
| **Unavailable qualified capacity** | Missing compute and qualified responders versus design | Service may run but with reduced redundancy |
| **Quorum/write unavailability** | Duration unable to write safely or lacking quorum | Track data risk; do not "fix" via dual writer |
| **Misplaced replicas** | Replicas violating failure-domain placement | Assess actual topology |
| **Recovery action rollback rate** | Mitigation actions requiring stop/reversal | Review causes/guardrails, never judge individuals |
| **Repeated failure after failback** | Incident recurring upon traffic return | Check health, warm-up, and data |
| **Open-work ownership coverage** | Remaining tasks have owners and deadlines | Avoid post-incident neglect |
| **Drill pass by failure mode** | Pass rate across node/zone/data/comms tests | Report sample count; do not claim "survives every AZ outage" |

**Do not optimize a single metric in isolation.** Fast recovery achieved by bypassing quorum or losing data is a failed outcome. Evaluation must examine **customer impact, data safety, and survivability against the next failure** together.

## 21. Practice Exercise: Choosing a Safe Mitigation Plan

### 21.1. Prompt

A production Checkout API across AZ A/B/C receives **1,000 req/s**; measured stable capacity per AZ is **400 req/s**. Multiple VMs/nodes in AZ B become unresponsive at 08:10 ICT. Additional facts:

- LB still routes part of the traffic to targets in B, and failed transaction rates are rising.
- Some nodes in B show `NotReady`, but it is unknown whether VMs are completely powered off.
- The stateless application can add replicas in A/C if quota and downstream systems allow.
- The database has three voting members, one per AZ; A and C **can see each other**, while B lost connectivity.
- The payment queue has retry requests; transaction reconciliation is not complete.
- Cloud APIs occasionally time out; the team does not yet know if instance quota suffices in A/C.
- The team has an IC, Platform, Database, Payment owner, and provider liaison.

### 21.2. Questions

1. Upon receiving the first alert, what must be verified **before calling it an AZ B outage**?
2. Calculate remaining capacity if only A/C serve traffic and the shortfall relative to 1,000 req/s.
3. If cloud APIs cannot launch new VMs, how else can impact be reduced while avoiding cascades?
4. Can we conclude data is definitely safe just because A/C retain 2/3 voting members?
5. Why shouldn't StatefulSet pods or volumes in B be force-deleted immediately?
6. When should DB SME, network SME, and the provider be escalated?
7. Who has authority to approve accepting data-loss risks or exceeding cost quotas?
8. If HTTP 5xx drops while 3,000 retries remain queued, is that enough to close the incident?
9. When B returns, what must be verified before returning traffic?
10. Write a handover template if the incident extends across a shift change.

### 21.3. Suggested Answers

**1.** Verify user-facing SLIs, VM/cloud API status, LB targets, networking, storage, node conditions, and dependencies. It could be a network partition or shared dependency; do not yet assert hosts are dead.

**2.** A+C have **800 req/s**, leaving a shortfall of **200 req/s**, equivalent to 20% of current load. Perform controlled scaling or load shedding/traffic prioritization so surviving AZs do not overload.

**3.** Evaluate backpressure, rate limiting, queueing, degraded mode for non-core features, retry management, and approved load shedding. Protect payment correctness; never drop requests and mark them succeeded.

**4.** No. Quorum on A+C is a necessary condition for some consensus systems, yet **writer state, replication, last committed records, actual data, leases/fencing, and application consistency** must still be verified per product.

**5.** Nodes in B may still be running; forced operations can cause **dual writers, volume attach errors, or data divergence**. Follow product runbooks and enforce write controls before replacing.

**6.** Engage the DB SME immediately upon any quorum/writer/storage concern; Network SME when LB/route/partition signs appear; provider when resources/management planes are outside local visibility or show AZ-wide evidence. Do not wait for no-ACK timers when expertise is needed.

**7.** Authorized decision-makers per the organization's **decision/authority matrix**, informed by technical assessments from the IC/SMEs; never treat the IC or operator as holding blanket authority to accept any risk.

**8.** Not enough. Assess end-to-end requests, duplicate/lost transactions, queue/backlog, observation window, data owner sign-off, and customer obligations. Mark mitigated first and verify recovery per policy.

**9.** Check compute/network/storage, replica resync/rejoin, fencing, capacity, health checks, data consistency, canary/progressive traffic shifting, and rollback.

**10.** Record incident ID/severity, user impact, SLIs, active AZs, traffic and capacity status, quorum/volumes, actions taken, guardrails, unknowns, incoming IC/technical lead, ACK timestamp, backlog owner, and next update time.

### 21.4. Passing Criteria

Work passes when the learner:

- Distinguishes **actual machine failure** from **loss of visibility/partition**, avoiding premature deletion/replacement.
- Prioritizes **user impact and data safety**.
- Calculates capacity accurately and identifies cascade risk.
- Understands quorum/fencing principles and storage topology dependencies.
- Includes IC, SMEs, ownership, and authorized decisions.
- Verifies recovery for **both application and data**, not merely node Ready state.
- Provides failback/handover plans and test evidence.

## 22. Quick Incident Operations Checklist

### Detection and Scoping

- [ ] Alert/incident ID, timestamp, severity, and responder ACK recorded.
- [ ] User-facing SLIs, synthetics, transactions, and customer impact verified.
- [ ] Map of services, clusters, nodes/VMs, AZs, dependencies, and evidence sources exists.
- [ ] Node outage, network partition, storage, control plane, and shared services separated.
- [ ] `NotReady` or API timeouts not equated with powered-off hosts.

### Safe Decisions

- [ ] Stateless/stateful workloads, quorum, writers, and at-risk data identified.
- [ ] Before force-replacement/reattach, fencing and write authority evaluated.
- [ ] Capacity, quota, LB, DNS, network, and downstream systems in surviving AZs checked.
- [ ] Plan, policy-compliant approver, operator, guardrails, and rollback in place.
- [ ] Multiple components not altered simultaneously in ways that obscure impact.
- [ ] No shared accounts, unauthorized secrets, or data-destructive commands used for "quick recovery."

### Coordination and Communications

- [ ] IC, technical lead, service/data/network owners, and provider liaison assigned.
- [ ] Timeline records facts, hypotheses, actions, executors, and outcomes.
- [ ] No-ACK/functional/management escalations used for their intended purposes.
- [ ] Fallback communication and paging channels remain usable if the zone affects management systems.
- [ ] Update cadence set, communications avoid guessing root cause or ETA.
- [ ] Shift relief and acknowledged handover planned if incident spans shifts.

### Verification and Recovery

- [ ] Load balancer has no failing targets; surviving zone capacity is sufficient and stable.
- [ ] Synthetics/end-to-end checks and SLIs meet recovery criteria over an observation window.
- [ ] Database/queue/replication/quorum and data verified.
- [ ] Backlog, duplicate/lost transactions, and stuck jobs have owners and closure criteria.
- [ ] Failback is a separate planned change with canary and rollback.
- [ ] All open risks/tickets/unknowns have owners and deadlines.
- [ ] Blameless postmortem produces actions fixing topology, capacity, runbooks, alerts, and drills.

## Summary

Responding to an unavailable node, VM, or AZ must begin by **scoping the right failure domain and measuring service impact**, not merely following infrastructure status colors. A `NotReady` node may still be running; an AZ with a few healthy instances may still lack **capacity, networking, storage, or quorum** to serve users. Forced actions on nodes/volumes and writers require strict controls to prevent split-brain and data loss.

A reliable workflow is **detect → ACK → impact triage → Incident Command → multi-source observation → data and survivability checks → guarded mitigation → end-to-end/data verification → planned failback → blameless postmortem**. When operations teams practice node, VM, zone, network partition, and data recovery scenarios, platform incidents are resolved with clear evidence, accountability, and safer recovery.
