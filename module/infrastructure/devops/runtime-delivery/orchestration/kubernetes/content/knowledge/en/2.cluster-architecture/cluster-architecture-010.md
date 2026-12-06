# Distinguishing Self-Managed Clusters, Managed Kubernetes, and High-Availability Control Plane Models

> **Module Context:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` focuses on understanding Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—while practicing safe workload deployment, updates, monitoring, and troubleshooting under desired-state principles. In the **Cluster Architecture** chapter, this lesson examines operational responsibility boundaries and *control plane* fault tolerance.

## Learning Objectives

After this lesson, you can:

1. Explain the differences between **self-managed Kubernetes** and **managed Kubernetes services**.
2. Distinguish the **operational model** from **high-availability (HA) architecture**: a self-managed cluster can be HA, and a managed cluster still requires HA design for workloads.
3. Describe the roles of the API server, etcd, scheduler, controller manager, and load balancer; calculate etcd member counts needed for quorum.
4. Analyze failure scenarios involving a node, an availability zone (AZ), the API endpoint, or the state store.
5. Select an appropriate cluster model and outline safe verification, operations, backup, and restore practices.

## 1. Two independent decision axes

Kubernetes consists of a **control plane** (serving API requests, storing state, scheduling, and reconciling desired state) and **worker nodes** (running application Pods). Designing a cluster requires answering two separate questions:

- **Who operates it?** Does your organization install, patch, and upgrade the control plane and etcd itself, or does a service provider manage that layer?
- **What failures can the cluster tolerate?** One machine, one control plane component, an entire AZ, or an entire geographic *region*?

| Operational model | Single control plane | HA control plane |
|---|---|---|
| **Self-managed** | Easy to stand up for learning/testing; an API server or etcd failure can break cluster management. | Organization arranges multiple API servers, etcd quorum, a load-balanced endpoint, and recovery procedures. |
| **Managed** | Control plane HA level and deployment scope depend on provider/tier/region; customers usually do not control internal topology. | Provider maintains control plane HA under service terms; customers remain responsible for node, application, and data availability within their chosen scope. |

**Key takeaway:** *managed* answers **who operates it**, while *HA* answers **how much failure the system tolerates**. Never use the two terms interchangeably. An HA control plane also does **not automatically** make applications HA.

## 2. Components you must understand before comparing

| Component | Role | When it fails |
|---|---|---|
| `kube-apiserver` | API gateway for `kubectl`, kubelets, controllers, and integrations. | Users and controllers may be unable to read/write cluster state; running Pods do not immediately vanish. |
| `etcd` | Consistent key-value store persisting Kubernetes state. | Without quorum, the control plane cannot reliably commit most state writes. |
| `kube-scheduler` | Picks eligible nodes for unassigned Pods. | New Pods can remain `Pending` even while existing Pods keep running. |
| `kube-controller-manager` | Runs reconciliation loops, such as ReplicaSet and Node controllers. | Replica recovery, node-failure reaction, or resource reconciliation can stall or halt. |
| `kubelet` on workers | Maintains Pod/container lifecycles on the node and reports status to the API server. | Workloads on that node may be disrupted; rescheduling onto other nodes depends on the control plane and cluster capacity. |
| CNI, Service forwarding, DNS, CSI | Connects Pods/Services, resolves names, and provides storage. | A healthy control plane does not guarantee app networking, DNS, or data remain healthy. |

Kubernetes operates on **desired state**: you declare, controllers observe, and actual state converges toward intent. If the control plane briefly loses connectivity, running containers **generally** keep executing on healthy workers; however, scheduling new Pods, cross-node self-healing, config changes, and autoscaling tied to the API/controllers can pause. Thus "Pods are still serving requests right now" is not proof of an HA control plane.

## 3. Self-managed Kubernetes clusters

Operations teams install and administer Kubernetes on bare metal, VMs, or cloud infrastructure. Tools like `kubeadm` and automation help deploy it, yet installation tooling does **not** turn a cluster into a managed service.

Typical responsibilities include:

- Designing infrastructure, networking, DNS, TLS certificates, and a stable API endpoint.
- Installing and upgrading `kube-apiserver`, `etcd`, controller manager, scheduler, and kubelet; tracking version compatibility.
- Establishing and monitoring etcd quorum; **taking snapshots, protecting keys/certificates, and rehearsing restores**.
- Provisioning load balancers and health checks for API servers; avoiding making the load balancer a single point of failure.
- Installing, configuring, and patching CNI, DNS, ingress, CSI, observability, RBAC, and security policies.
- Ensuring adequate worker nodes, spare capacity, workload distribution, and 24/7 incident response where production requires it.

**Strengths:** full control over architecture, versions, and components; suitable for on-premises, edge, strict networking/compliance, or deep customization needs. **Trade-offs:** higher staffing effort, upgrade discipline, backup/restore ownership, and on-call burden. Self-management only makes sense with matching operational capability.

A single control-plane node cluster works well for learning or experimentation; never treat it as fault-tolerant for systems needing continuous availability.

## 4. Managed Kubernetes

In services such as **Amazon EKS**, **Google Kubernetes Engine (GKE)**, and **Azure Kubernetes Service (AKS)**, the provider operates parts of Kubernetes infrastructure—typically the control plane and its backing state store. Exact details regarding topology, supported versions, upgrade schedules, HA guarantees, SLAs, pricing, and access controls **vary by service, tier, and region**; always read official documentation for the chosen offering.

### Responsibility boundaries

| Area | Self-managed cluster | Managed service (typical model) |
|---|---|---|
| Control plane / API server | Operations team installs, upgrades, patches, monitors HA. | Provider runs control plane infrastructure; customer configures supported options, access control, and upgrade timing within service limits. |
| etcd, quorum, and control plane state store | Operations team owns HA, snapshots, encryption, and recovery. | Provider manages internally; backup/restore mechanics and customer visibility vary by product. |
| Worker nodes and OS | Operations team manages. | Customer may still manage node pools/VMs; self-managed nodes, managed nodes, or serverless/autopilot modes split duties differently. |
| CNI, ingress, DNS, CSI, networking | Operations team chooses and integrates. | Defaults or supported add-ons exist, yet customers still configure networking, access control, quotas, storage, and customer-managed add-ons. |
| RBAC, service accounts, app configs, Secrets | Operations/app teams own. | Operations/app teams remain responsible for in-cluster configs and permissions; provider covers only layers explicitly stated in the shared-responsibility model. |
| Application availability, business data, deployments/rollbacks | Operations/app teams own. | Operations/app teams **still** own this. |

For example, picking a managed service with a multi-AZ control plane does **not** guarantee a single-replica Deployment survives when the worker node hosting it fails. If a PersistentVolume is pinned to one AZ, data recovery still depends on storage type and CSI topology. Managed services offload control plane operations; they do not replace application-layer fault-tolerant design.

## 5. How does a high-availability control plane work?

An HA architecture eliminates single points of failure along **the path accepting and persisting state changes**. Typically this requires:

1. **Multiple API servers** running across distinct nodes or failure domains. API servers are inherently stateless enough to replicate behind a stable endpoint.
2. **Load balancer / API endpoint** routing requests to healthy API servers; the endpoint, DNS, network, and load balancer themselves must also be HA.
3. **etcd with quorum**, durable storage, reliable peer networking, and tested snapshot/restore plans.
4. **Scheduler and controller manager with leader election** when running multiple replicas, so another replica takes over if the active leader fails.
5. **Independent failure domains**, such as multiple AZs with isolated power, networking, and nodes, plus sufficient headroom to keep running after losing a domain.

### 5.1 Two common topologies in self-managed clusters

| Model | Layout | Advantages | Trade-offs |
|---|---|---|---|
| **Stacked etcd** | Each control-plane node typically hosts a local etcd member; API server and control plane components share the node. | Compact, fewer machines, usually the easiest HA layout to start with `kubeadm`. | Losing one control-plane node loses both an API server **and** an etcd member simultaneously; CPU/I/O contend on the same host. |
| **External etcd** | etcd members run on dedicated machines separated from API server/scheduler/controller nodes. | Isolates etcd lifecycle and resources; lets you tailor operational policies for the state store. | More hosts, networking, certificates, and components to run; requires keeping **both** tiers HA. |

The diagram below illustrates **stacked etcd with three control-plane nodes spread across three AZs**. Links between etcd members denote consensus communication; the diagram is simplified and omits worker nodes, scheduler, controller manager, TLS, and internal load balancer HA mechanics.

```mermaid
flowchart TB
    Client["kubectl / controllers / kubelets"] --> LB["API endpoint + HA load balancer"]
    subgraph AZ1["AZ 1"]
        API1["API server 1"] --> E1[("etcd 1")]
    end
    subgraph AZ2["AZ 2"]
        API2["API server 2"] --> E2[("etcd 2")]
    end
    subgraph AZ3["AZ 3"]
        API3["API server 3"] --> E3[("etcd 3")]
    end
    LB --> API1
    LB --> API2
    LB --> API3
    E1 <--> E2
    E2 <--> E3
    E1 <--> E3
```

In an external etcd topology, `etcd 1/2/3` sit on **three separate machines**; API servers reach the etcd cluster over configured, TLS-secured endpoints. Running three API servers alone is not HA if all three depend on **one** etcd instance, one load balancer, or one power feed.

### 5.2 etcd quorum and fault-tolerance limits

etcd uses Raft consensus. A majority of *voting members* must remain reachable for the cluster to commit changes consistently:

\[
\operatorname{quorum}(n)=\left\lfloor\frac{n}{2}\right\rfloor+1
\]

| Voting members `n` | Quorum | Members that can fail while retaining quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Hence **three members** is the common baseline for basic HA. Growing from one to **two** etcd members yields zero fault tolerance against member loss; growing from three to four does not increase tolerated failures. Five members tolerate two failures at the cost of extra overhead, complexity, and consensus traffic. Never size etcd member counts simply to match API server counts; they address distinct needs.

**Quorum depends on failure domains, not just machine count.** With three members where two sit in the same AZ, losing that AZ leaves only `1/3`, breaking quorum. Placing one member per AZ tolerates losing one AZ as long as the other two communicate. Network partitions splitting the cluster can also break quorum on one side even while machines stay powered on.

**Quorum is not a backup.** It preserves availability while enough healthy members remain; accidental deletions, logical corruption, security incidents, or total cluster loss still require reliable snapshots and tested restore procedures.

### 5.3 Control plane HA vs. workload HA and DR

| Goal | Typical mechanisms | What it does **not** solve yet |
|---|---|---|
| **Control plane HA** | Replicated API servers, load-balanced endpoint, etcd quorum, leader election, multi-domain placement. | Single-replica Pods, insufficient worker capacity, application data loss. |
| **Workload HA** | Multiple replicas, cross-node/AZ spread, Service/Ingress, readiness probes, PodDisruptionBudget, headroom for replacements. | Total etcd state loss or prolonged loss of cluster management. |
| **Data HA** | Storage with replication/recovery matching requirements, data consistency, and compatible topology. | Not necessarily historical backups, recovery from accidental deletion, or cross-region DR. |
| **Disaster recovery (DR)** | Off-domain backups, standby infrastructure, recovery runbooks aligned to RPO/RTO, and periodic drills. | Does not equate to automatic instant failover or zero data loss. |

**RPO** is the acceptable data loss window measured in time; **RTO** is the target time to restore service. A cluster spanning multiple AZs within the **same region** is not equivalent to multi-region DR. In particular, application PVCs must be evaluated against StorageClass zone scope, replication mechanics, and volume re-attach behavior.

## 6. Failure scenario analysis

Assume a self-managed cluster with three control-plane nodes, each hosting an etcd member across three AZs, an HA API endpoint, and worker nodes with sufficient spare capacity.

| Event | What can happen | Conditions to sustain operations |
|---|---|---|
| One API server becomes unresponsive while etcd retains quorum | Load balancer routes connections to healthy API servers. | Proper health checks, healthy endpoint/LB, remaining API servers healthy. |
| Total loss of one control-plane node | Loses one API server and one etcd member; remaining `2/3` etcd members keep quorum. | Remaining two AZs can communicate; LB removes failed node. |
| Loss of one AZ containing one etcd member | Two etcd members remain, control plane can still coordinate. | No shared dependencies trapped in failed AZ; capacity and networking remain in the other two AZs. |
| Network partition among etcd members | Minority side cannot commit writes. | Restore network/quorum per runbook; never "fix" it by initializing an independent new etcd cluster and causing split-brain divergence. |
| Single API load balancer/endpoint fails | Clients cannot reach the API even though control-plane nodes stay healthy. | Endpoint/LB and DNS must be HA with independent monitoring. |
| One worker node fails | Pods on that node are disrupted; controllers can create replacement Pods. | Control plane operational, capacity available on other nodes, data and scheduling rules permit. |
| All workers in one AZ fail | Applications may lose capacity or suffer outage despite healthy control plane. | Replicas spread across AZs, spare capacity, routing, and recoverable storage. |

With managed services, customers typically cannot see control-plane Pods or internal etcd members, so rely on **provider-published health/availability metrics and SLAs** rather than assuming there are strictly three masters or three etcd members.

## 7. Architectural decision examples

### Scenario A — Learning environment, sandbox, or ephemeral CI

A team needs to deploy Pods, Deployments, and Services, experiment with scheduling, and observe desired state. A small self-managed cluster or single-control-plane local cluster suffices to understand mechanics; disruptions are acceptable and test data can be recreated. Never use this topology as proof of production high availability.

### Scenario B — Commercial cloud application with a lean operations team

Requirements include regular deployments, auto-scaling workers/workloads, updates, and application recovery. Managed Kubernetes is often a good fit **provided** shared responsibilities, control plane HA, pricing, network constraints, SLAs, and regions meet requirements. The design still requires multi-AZ node pools, multiple replicas, health probes, headroom, disruption budgets, monitoring, and data backups.

For example, a `checkout` application runs three replicas spread across available AZs. The snippet **illustrates workload scheduling and disruption settings**—it does not configure control plane HA and must be adapted to real node labels, AZ counts, resources, and cluster versions:

```yaml
# Excerpt from spec.template.spec of a Deployment labeled app: checkout
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout

---
# Separate PDB resource for Deployment checkout
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout
```

`topologySpreadConstraints` instructs the scheduler to balance Pods across zone-labeled domains; it does not create nodes or AZs and cannot ensure three domains if the environment lacks them. `PodDisruptionBudget` constrains **voluntary disruptions** like node drains; it **cannot prevent** Pod loss from sudden node or AZ failures. For this design to work, you also need readiness probes, adequate capacity, and verification that the app and volumes operate after losing one AZ.

### Scenario C — On-premises platform or deep control requirements

A platform team has strong expertise in Linux, networking, certificates, etcd, backup/restore, and on-call incident response. They may choose self-managed HA—for instance, **three control-plane nodes across three failure domains**, stacked etcd, and an HA API load balancer, or external etcd when justified by operational/resource isolation needs. The rollout plan must cover quorum loss, certificate recovery, and backup restoration; without those capabilities, "three control-plane nodes" is not enough to claim desired availability.

### Quick selection matrix by constraints

| Question | Leans toward self-managed | Leans toward managed |
|---|---|---|
| Where must infrastructure run? | On-prem/edge or platforms unsupported by managed offerings. | Cloud/regions where managed offerings meet network and compliance needs. |
| Is there a dedicated team for control plane, etcd, and upgrades? | Has capability, runbooks, and drills. | Prefers delegating control plane operations to a provider. |
| How much customization is needed? | Requires deep control over topology or internal flags/components. | Accepts provider-supported APIs and options. |
| Total cost trade-offs? | Accounts for VMs/hardware, LB, storage, engineering time, and on-call. | Accounts for control plane fees, nodes, networking, storage, add-ons, and remaining responsibilities. |
| Recovery and fault-tolerance requirements? | Can design and prove them directly through testing. | Reviews exact provider SLA/HA terms **and** tests workload/data HA independently. |

Never conclude "managed is always cheaper" or "self-managed is always more capable": it depends on scale, staffing, architectural constraints, and RTO/RPO targets.

## 8. Live inspection and safe operations

The commands below only **read state**. Run with an appropriately scoped context and verify `kubectl config current-context` before interacting with important environments:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get --raw='/readyz?verbose'
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get storageclass
```

Interpret outputs accurately within scope:

- `cluster-info` and `/readyz` check the **currently reached** endpoint/API server, yet one passing response **does not prove** there are multiple API servers or an HA load balancer.
- `get nodes` lists Kubernetes nodes exposed through the API; on many managed offerings, control-plane machines **do not appear** in this list. On self-managed clusters, confirming topology also requires checking LB infrastructure, control-plane hosts, and etcd members via administrative tools.
- `get pods -A` shows where Pods were scheduled, yet verifying AZ balance requires comparing node zone labels, replicas, scheduling constraints, and actual application health.
- `get pdb -A` reflects only one piece of voluntary-disruption control; `get storageclass` shows storage class settings without proving data is backed up or recoverable across AZs.

**Production operations checklist:**

1. **API path availability:** stable endpoint, valid TLS, health checks, and an LB without single points of failure; monitor errors, latency, and request success rates.
2. **State health:** in self-managed clusters, monitor etcd members, quorum, size, disk latency, and networking; keep snapshots outside the failure domain and test restores periodically. For managed clusters, align with provider documentation and metrics.
3. **Safe upgrades:** check version compatibility, back up before major changes, and upgrade sequentially per guidance; never take down enough members simultaneously to break etcd quorum.
4. **Application availability:** run multiple replicas across nodes/AZs, configure proper readiness/liveness probes, PDBs for planned maintenance, spare capacity, and verified PVC failover behavior.
5. **Recovery:** define RTO/RPO, on-call ownership, data recovery points, and practice node/AZ loss scenarios in authorized test environments. Never break quorum, power off nodes, or delete resources in production just to "test HA."

## 9. Self-check questions

1. Does a cluster with **three API servers** all pointing to **a single etcd instance** count as a complete HA control plane? Why or why not?
2. etcd has three voting members spread across three AZs. If one AZ fails, how many members remain for quorum? What else could still make the API unreachable?
3. Why can a managed cluster with a healthy control plane still experience an application outage when one worker node fails?
4. How does a PDB help during node drains? Does it protect against sudden AZ failure?
5. With a requirement to survive losing an AZ while meeting strict RPO/RTO targets, what else beyond control plane HA must you verify?

**Answer hints:** (1) No, etcd is a single point of failure. (2) `2/3` remain, preserving quorum, yet the endpoint/LB, network, or capacity can still cause disruption. (3) The app may have only one replica, lack spare worker capacity, or rely on a volume unable to re-attach elsewhere. (4) Constrains *voluntary* disruptions, not sudden hardware/AZ failures. (5) Worker capacity, replica/zone spread, networking/ingress, storage and backups, failover mechanics, restore testing, monitoring, and operations.

## Conclusion

When designing cluster architecture, explicitly document the **responsibility model** (self-managed vs. managed), **control plane fault tolerance** (API endpoint, API servers, etcd quorum, failure domains), and **workload plus data fault tolerance** (replicas, scheduling, networking, storage, backup/DR). Only when all three layers are designed and verified against your RTO/RPO does claiming "high-availability Kubernetes" have real operational meaning for the service you run.
