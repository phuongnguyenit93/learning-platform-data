# Managing Cluster-Wide Resources That Namespaces Do Not Cover

Suppose a Kubernetes cluster serves three teams: **checkout**, **analytics**, and **internal-tools**. Each team has its own namespace, a ResourceQuota capping CPU/memory requests, and a LimitRange enforcing sensible container resources. All three teams comply with their quotas. Yet a large batch run can exhaust **allocatable** capacity across every Node, a misconfigured StorageClass can disrupt PersistentVolumeClaims across multiple namespaces, or someone with permission to edit a ClusterRoleBinding can grant cross-namespace privileges.

The issue is not that ResourceQuota stopped working. It is doing its exact job **inside a single namespace**. Kubernetes also contains many objects and boundaries **outside namespace boundaries**, along with shared cloud, network, storage, and security infrastructure. Managing a multi-team cluster safely requires understanding **what namespaces protect, what they do not protect, and which mechanism governs the rest**.

This lesson belongs to the **Isolation and Quotas** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The overarching goal is deploying, updating, observing, and troubleshooting workloads using **desired state** without breaking scheduling, storage, networking, RBAC, or cluster-wide autoscaling.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **namespaced resources** from **cluster-scoped resources** via API discovery, rather than guessing from Kind or YAML filenames.
- Explain why **Namespace**, **Node**, **PersistentVolume**, **StorageClass**, **ClusterRole**, **ClusterRoleBinding**, **CustomResourceDefinition**, and many infrastructure layers fall outside a namespace quota.
- Distinguish **ResourceQuota**, **LimitRange**, **Node Allocatable**, **the scheduler**, **node autoscaling**, **cloud quotas**, and **billing budgets**.
- Recognize when a namespaced resource like a **Service of type LoadBalancer** or a **PersistentVolumeClaim** triggers creation of **cluster-wide or external cloud resources**.
- Distinguish **PersistentVolumeClaim (namespaced)** from **PersistentVolume (cluster-scoped)**, **StorageClass (cluster-scoped)**, and real provider disks.
- Understand that **NetworkPolicy** constrains traffic across selected Pods/namespaces without automatically isolating the entire API or node infrastructure.
- Design **Role/RoleBinding** authorization for namespaced resources and **ClusterRole/ClusterRoleBinding** only when cluster-scoped APIs are truly required.
- Explain why a CRD is cluster-scoped while custom resources defined by that CRD can be **Namespaced or Cluster**.
- Govern shared configurations such as **PriorityClass**, **RuntimeClass**, **IngressClass/GatewayClass**, admission webhooks, and CSI resources.
- Identify risks of **tenant-created workloads** impacting shared infrastructure even when tenants cannot directly modify Nodes or StorageClasses.
- Build a layered governance stack: RBAC, admission policies, quotas, limits, node pools, placement, cloud IAM, cost budgets, and auditing.
- Use **`kubectl api-resources --namespaced=false`**, **`kubectl auth can-i`**, **`kubectl describe quota`**, and **`kubectl describe node`** within proper scope.
- Practice an **observation-first lab**, optionally using a single namespace with a small ResourceQuota, without editing any cluster-scoped resources.
- Troubleshoot Pod Pending, PVC Pending, slow LoadBalancer Services, Forbidden errors, and autoscalers failing to add capacity without blindly loosening quotas.
- Establish checklists and runbooks when organizing multi-tenancy or splitting workloads across namespaces.

## 2. Understanding Namespace Boundaries Through a Diagram

~~~mermaid
flowchart TD
    C["Kubernetes Cluster"] --> N1["Namespace checkout"]
    C --> N2["Namespace analytics"]
    C --> N3["Namespace internal-tools"]
    C --> GLOBAL["Cluster-scoped resources and infrastructure"]
    N1 --> P1["Pods, Deployments, Services, PVCs"]
    N2 --> P2["Pods, Jobs, ConfigMaps, Secrets"]
    N3 --> P3["Pods, Ingresses, NetworkPolicies"]
    GLOBAL --> NODE["Nodes / node pools / Capacity"]
    GLOBAL --> ST["PersistentVolumes / StorageClasses / CSI"]
    GLOBAL --> RBAC["ClusterRoles / ClusterRoleBindings"]
    GLOBAL --> API["CRDs / Admission / PriorityClasses"]
    P1 -. "share" .-> NODE
    P2 -. "share" .-> NODE
    P3 -. "share" .-> NODE
    P1 -. "depend on" .-> ST
    P2 -. "depend on" .-> ST
~~~

A namespace provides a **naming scope** and an attachment point for **namespaced RBAC, ResourceQuotas, LimitRanges, NetworkPolicies**, and administrative workflows. It is **not a mini-cluster with its own dedicated Nodes, `kube-apiserver`, storage backend, and cloud account**.

### 2.1. A Namespace Is Not a Server or Physical Barrier

Two Pods in two different namespaces can:

- Run on the **same Node**.
- Share CNI, kube-proxy/dataplane, and DNS.
- Route through the same Ingress/Gateway controller.
- Use separate PersistentVolumes backed by one storage backend.
- Depend on the same `kube-apiserver` and admission webhooks.
- Trigger scale-up of the same cloud node pool if autoscaling is enabled.

Therefore, **splitting namespaces does not automatically isolate actual CPU usage, Node failures, kernels, networking, storage I/O, or cloud spend**.

### 2.2. API Object Scope Differs from Blast Radius

An object's **scope** answers **“is this object named within a namespace or across the entire cluster?”** **Blast radius** answers **“who can be affected by changing this object?”**

Examples:

- A **LoadBalancer** Service is namespaced, yet can provision a cloud load balancer, public IP, or firewall rules with major cost and network impact.
- A PVC is namespaced, yet can trigger CSI to provision a cluster-scoped PV and cloud disk.
- A Deployment is namespaced, yet raising replicas can cause the node autoscaler to launch additional instances.
- A NetworkPolicy is namespaced, yet a bad egress rule can break DNS, shared databases, or gateways.
- A StorageClass is cluster-scoped; altering the default StorageClass can affect PVCs created afterward across many namespaces.

**Object scope does not guarantee impact stays inside that object's namespace.**

## 3. Looking Up Whether a Resource Is Namespaced

Kubernetes API discovery is far more reliable than guessing from a resource name:

~~~bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources --api-group=storage.k8s.io
kubectl api-resources --api-group=rbac.authorization.k8s.io
~~~

Example common columns:

~~~text
NAME                     APIVERSION                          NAMESPACED   KIND
pods                     v1                                  true         Pod
persistentvolumeclaims   v1                                  true         PersistentVolumeClaim
nodes                    v1                                  false        Node
persistentvolumes        v1                                  false        PersistentVolume
storageclasses           storage.k8s.io/v1                   false        StorageClass
clusterroles             rbac.authorization.k8s.io/v1       false        ClusterRole
~~~

**This is illustrative truncated output**, not live output from a checked cluster. The exact list depends on Kubernetes version and installed CRDs.

### 3.1. Passing `--namespace` Does Not Make a Cluster-Scoped Resource Namespaced

~~~bash
kubectl -n checkout get pods
kubectl get nodes
kubectl get storageclasses
kubectl get clusterroles
~~~

**Pods** are namespaced; **Nodes**, **StorageClasses**, and **ClusterRoles** are not. Even if a `kubectl` version accepts `-n` alongside a cluster-scoped query, it does not change the resource's actual API scope.

Managing cluster-scoped resources requires **cluster-scoped permissions** and approved platform workflows.

### 3.2. Do Not Guess Scope From the API Group

A single API group can contain resources of both scopes:

- The core group **""** contains namespaced **pods**, **services**, **configmaps**, alongside cluster-scoped **nodes**, **persistentvolumes**, and **namespaces**.
- **rbac.authorization.k8s.io** contains namespaced **roles**, **rolebindings**, and cluster-scoped **clusterroles**, **clusterrolebindings**.
- **storage.k8s.io** contains cluster-scoped **storageclasses**, **csidrivers**, **csinodes**, and **volumeattachments**.
- **gateway.networking.k8s.io** contains namespaced **Gateway**/**HTTPRoute** and cluster-scoped **GatewayClass** when those CRDs are installed.
- A CRD defines its own scope: custom resources can be Namespaced or Cluster depending on **`spec.scope`**.

### 3.3. Reference Table: Namespaced vs. Cluster-Scoped

| Domain | Namespaced API Resources | Cluster-Scoped API Resources |
| --- | --- | --- |
| Workload | Pods, Deployments, StatefulSets, DaemonSets, Jobs, CronJobs | Nodes, PriorityClasses, RuntimeClasses |
| Networking | Services, Endpoints/EndpointSlices, Ingresses, NetworkPolicies | IngressClasses; GatewayClasses if Gateway API is installed |
| Storage | PersistentVolumeClaims; VolumeSnapshots if snapshot CRDs are installed | PersistentVolumes, StorageClasses, CSIDrivers, CSINodes, VolumeAttachments; VolumeSnapshotContents and VolumeSnapshotClasses if snapshot CRDs are installed |
| RBAC | Roles, RoleBindings, ServiceAccounts | ClusterRoles, ClusterRoleBindings |
| API extension | Custom resources whose CRD scope is Namespaced | CustomResourceDefinitions; custom resources whose CRD scope is Cluster; APIServices |
| Admission | ResourceQuotas, LimitRanges | ValidatingWebhookConfigurations, MutatingWebhookConfigurations, ValidatingAdmissionPolicies, ValidatingAdmissionPolicyBindings |
| Cluster tenancy | Pods/ConfigMaps/Secrets inside a namespace | Namespace objects, Nodes, cluster-level identity/provider controls |

**Not every resource listed exists in every cluster.** Some are CRDs/extensions or depend on Kubernetes version and platform—especially Gateway API, snapshot APIs, and policy APIs. Verify discovery before writing RBAC or controllers.

## 4. What Does a Namespace-Scoped ResourceQuota Control?

**ResourceQuota** is a **namespaced** object evaluated at admission to cap aggregate object counts or total resource requests/limits **inside that namespace** per its declared `hard` caps.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: checkout
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "20"
    count/configmaps: "30"
    persistentvolumeclaims: "5"
    requests.storage: 100Gi
~~~

**This is an explanatory example, not a manifest to apply to a production `checkout` namespace.** Limits must be chosen based on demand, current usage, and cluster capacity; fields use differing units.

### 4.1. Meaning of Quota Fields

| Hard Key | Common Unit / Meaning |
| --- | --- |
| **requests.cpu** | Total CPU requests declared by Pods/containers per quota accounting |
| **requests.memory** | Total memory requests |
| **limits.cpu** | Total CPU limits |
| **limits.memory** | Total memory limits |
| **pods** | Count of Pods tracked under ResourceQuota |
| **count/configmaps** | Count of ConfigMap objects |
| **count/secrets** | Count of Secret objects |
| **count/deployments.apps** | Count of Deployment objects, if supported by API/quota |
| **services** | Count of Service objects |
| **services.loadbalancers** | Count of LoadBalancer-type Services where supported by quota |
| **services.nodeports** | Count of NodePort Services where supported by quota |
| **persistentvolumeclaims** | Count of PVCs |
| **requests.storage** | Total storage capacity requested by PVCs |
| **requests.ephemeral-storage** | Total ephemeral-storage requests if configured and supported |

CPU/memory quotas track **declared values counted at admission**, not live CPU usage over time. Quotas do not inspect cloud bills to raise or lower `hard` limits automatically.

### 4.2. One Namespace's Quota Does Not Restrict Another Namespace

Suppose:

~~~text
Namespace checkout:       requests.cpu <= 2 CPU
Namespace analytics:      requests.cpu <= 4 CPU
Namespace internal-tools: requests.cpu <= 2 CPU

Hypothetical sum of hard quotas: 8 CPU
Actual cluster allocatable:      6 CPU
~~~

All three namespaces **can stay below their own quotas**, yet when requesting Pods concurrently, the cluster may lack enough node capacity to schedule them all. Quota admission admits valid Pods, while the scheduler evaluates allocatable capacity and constraints on each Node.

Conversely, spare cluster CPU **does not let a namespace exceed its hard quota**: if `checkout` has consumed all `requests.cpu=2`, new Pods can be rejected by quota admission even while nodes sit largely idle.

### 4.3. ResourceQuota Sets No Limits on Nodes or Cloud Instances

A ResourceQuota inside `checkout` cannot control:

- Total Nodes in the cluster.
- Instance shapes/types or Auto Scaling Group sizes.
- Number of Namespaces created in the cluster.
- Cluster-wide ClusterRoles/ClusterRoleBindings.
- Admin- or provisioner-created StorageClasses/PVs at cluster level.
- Aggregate cloud CPU/disk/LB/network spend across namespaces.
- Global API server QPS or cluster etcd capacity.

Cluster-wide capacity and cost guardrails require **node pool limits, cloud quotas/budgets, RBAC/admission, provisioning policies, and platform governance**—not dropping a ResourceQuota into an arbitrary namespace.

### 4.4. Quotas Can Block Pods Even After HPA Raises Replicas

A Deployment/HPA can change **`spec.replicas`** inside the namespace, yet the ReplicaSet creating new Pods must pass quota admission:

~~~text
HPA desired replicas: 10
Namespace pods quota: 5
Pods counted in quota: 5
ReplicaSet tries to create 6th Pod -> admission rejects
Deployment lacks Ready replicas
~~~

Never raise node autoscaling caps to “fix” this error. Inspect **ResourceQuota `used/hard`**, Deployment/ReplicaSet Events, and namespace budget allocation plans.

### 4.5. Count Quotas and Real Resources Can Diverge

**`count/configmaps`** caps the number of ConfigMap objects; it does not enforce an arbitrary byte-size cap across configs. API object size limits and other admission policies apply separately.

Similarly, **`requests.storage`** normally sums PVC requested capacities rather than measuring snapshots, IOPS, throughput, physical overprovisioning, or external provider fees. **Quotas do not replace resource-specific guardrails.**

## 5. LimitRange Serves a Different Purpose Than ResourceQuota

A namespace **`LimitRange`** sets defaults, min/max bounds, or limit-to-request ratios for individual Pods/containers/PVCs across supported resource types. It ensures **each object/container is reasonably shaped**.

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-limits
  namespace: checkout
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      min:
        cpu: 25m
        memory: 32Mi
      max:
        cpu: "1"
        memory: 1Gi
~~~

**Do not apply this sample straight to production**: defaults and min/max must suit your workloads without creating conflicts across requests, limits, and ResourceQuotas.

| Mechanism | Primary Question | Does Not Solve |
| --- | --- | --- |
| **LimitRange** | Is each container/PVC valid within the namespace? | Total cluster capacity, permission to alter Nodes |
| **ResourceQuota** | Have namespace aggregate usage/requested totals breached hard limits? | Cross-namespace bounds, cloud spend |
| **Scheduler** | Can the Pod fit a specific Node per requests/affinity/taints? | Billing and granted ResourceQuota |
| **Kubelet/runtime** | Does the container obey CPU/memory limits at runtime? | Cluster-wide allocation decisions |
| **Node autoscaler** | Can/should additional Nodes launch per policy/provider? | Automatically raising namespace quotas |
| **Cloud quota/budget** | Will the provider supply instances/disks/IPs within spend limits? | Inspecting individual PodSpec details |

### 5.1. When Quota Requires Requests While a Pod Omits Them

When a namespace enforces **`requests.cpu`** or **`requests.memory`** ResourceQuotas, Pods omitting required resource requests can be rejected at admission. **`LimitRange`** can supply default requests/limits earlier in the configured admission chain so workloads pass cleanly.

However:

- Overly high default requests can make Pods hard to schedule and waste capacity.
- Overly low defaults allow dense Pod packing, causing contention and OOMs.
- Quota `used` can change under defaulting policies/Pod specs, so inspect actual post-admission objects.
- LimitRange cannot know how much heap or native memory a given Java app requires.

### 5.2. Never Treat Limits as Node Reservations

The scheduler primarily checks **requests** against node allocatable capacity, whereas CPU/memory limits govern runtime enforcement. A Node with low live CPU usage can still be considered full for new requests by the scheduler.

Example:

~~~text
Node allocatable CPU: 2000m
Existing Pods total CPU requests: 1900m
Actual CPU usage: 250m
New Pod request: 200m
=> Scheduler may report Insufficient cpu, even though top looks low.
~~~

Namespace quotas cannot move reservations to another Node or “share CPU” across nodes.

## 6. Nodes, Capacity, Scheduling, and Autoscaling Are Cluster-Wide Concerns

**Node** is a **cluster-scoped** resource. A Pod from any namespace can be considered by the scheduler for placement onto a Node if scheduling constraints match, unless restricted by isolation/placement policies.

### 6.1. Node Capacity vs. Allocatable

Key quantities:

- **Capacity:** CPU, memory, Pods, and extended resources reported by the Node.
- **Allocatable:** portion available for Pods per kubelet configuration after system/kube reservations, not necessarily the full Capacity.
- **Allocated requests:** requests of Pods already scheduled onto the Node.
- **Actual usage:** live resource consumption at a point in time, available via metrics if deployed.
- **Limits:** per-container runtime ceilings; not a scheduling reservation.

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl top nodes
~~~

**`kubectl top nodes`** requires an active metrics pipeline and RBAC permissions; if the metrics API is absent, command failure does not mean Nodes lack capacity.

### 6.2. Quotas Do Not Guarantee Dedicated Capacity Reservations

Suppose namespace `analytics` holds quota **`requests.cpu: 8`**, while the cluster has only 4 unrequested allocatable CPUs remaining. Quota=8 means **the tenant is permitted to declare up to 8 CPU requests under namespace quota**, not that the platform reserved 8 physical node CPUs for that tenant.

To guarantee capacity, design additional layers:

- Dedicated node pools/node groups or carefully calculated shared headroom.
- `nodeSelector`, affinity, taints/tolerations, and enforcing policies.
- Provider-level resource allocation and billing governance.
- Controlled scheduler priority/preemption strategies.
- PodDisruptionBudgets and topology spread to sustain availability.
- Cost/quotas tied to real physical capacity.

Never tell a tenant they have a “guaranteed 8 CPUs” just because a ResourceQuota YAML says 8.

### 6.3. Node Autoscalers Do Not Obey Namespace Quotas as Cost Budgets

**Cluster Autoscaler** normally resizes configured node groups; **Karpenter** on supported platforms provisions NodeClaims within NodePool/NodeClass constraints. Both react to scheduling demand and infrastructure policies, not by summing ResourceQuota hard limits.

A Pod rejected by quota admission **never becomes a valid Unschedulable Pod** for the autoscaler to provision a Node for. A Pod admitted by quota yet Pending due to CPU shortage can trigger node autoscaling if groups/pools/quotas/offerings permit.

### 6.4. Node Group / NodePool Limits Operate at the Infrastructure Layer

Cluster-wide or per-pool bounds may include:

- Min/max size of node groups or managed node pools.
- CPU/memory/instance-type, zone, and capacity-type bounds in NodePools/providers.
- Cloud VM/vCPU quotas and instance availability.
- Subnet IP capacity and CNI pod IP/`maxPods` limits.
- DaemonSet overhead, `kubeReserved`/`systemReserved`, and disk pressure.
- Storage attach limits, topology, and CNI/CSI readiness.
- Pod resource requests, affinity, and taints.
- Scale-up budgets and approvals.

**No namespace ResourceQuota replaces any of those limits.** Moreover, changing min/max/NodePools affects all tenants, so those controls belong to the platform owner.

### 6.5. Never Use Dangerous Controls to Fix Pending Pods

When Pods are Pending, never:

- Remove Node taints isolating workloads.
- Slash CPU/memory requests without justification.
- Set every Pod to `system-cluster-critical`.
- Raise node pool max size without cost review.
- Delete another namespace's Pods to make room.
- Edit a ClusterRole to gain permission to drain Nodes.
- Change StorageClass or zone blindly to force a PVC mount.

Inspect **`FailedScheduling` Events**, compare Node Allocatable against Pod requirements, and work with the platform owner when the bottleneck is cluster-scoped capacity.

## 7. Storage: PVCs Have Namespaces, While PVs and StorageClasses Do Not

One of the clearest examples of **namespaced requests with cluster-scoped impact** is persistent storage.

~~~mermaid
flowchart LR
    PVC["PVC: checkout/data"] --> SC["StorageClass: fast-ssd"]
    SC --> CSI["CSI provisioner / cloud API"]
    CSI --> DISK["Disk / storage backend"]
    CSI --> PV["PersistentVolume cluster-scoped"]
    PV --> PVC
    PVC --> POD["Pod using PVC"]
~~~

### 7.1. PersistentVolumeClaim Is a Namespaced Request

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: checkout
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 10Gi
~~~

**PVC `checkout/app-data`** is namespaced. `checkout`'s ResourceQuota can cap:

- **`persistentvolumeclaims`**: claim count.
- **`requests.storage`**: total requested storage capacity.
- Supported storage-class-specific quota keys, such as **`fast-ssd.storageclass.storage.k8s.io/requests.storage`** and **`fast-ssd.storageclass.storage.k8s.io/persistentvolumeclaims`**, to track PVCs using that StorageClass separately.

Yet **a PVC does not contain the physical disk itself**, and quota does not guarantee disk/volume creation succeeds.

### 7.2. PersistentVolume Is Cluster-Scoped

Once provisioned/bound, Kubernetes creates a **PV** representing the shared, cluster-managed storage resource. A PV tracks:

- Capacity and `accessModes`.
- StorageClass and driver.
- Reclaim policy.
- Node affinity/topology if present.
- `claimRef` when Bound.
- CSI volume handle and backend integration properties.

**A cluster-scoped PV has no `metadata.namespace`**, even when Bound to a PVC in `checkout`. Do not run **`kubectl -n checkout get pv`** expecting PVs to live inside that namespace.

Read-only inspection commands:

~~~bash
kubectl -n checkout get pvc app-data -o wide
kubectl get pv
kubectl get storageclass
~~~

### 7.3. StorageClass Is a Platform Decision, Not a Harmless Tenant Setting

A **StorageClass** can define:

- CSI provisioner.
- Disk type, encryption, and provider parameters.
- Default **`reclaimPolicy`** for dynamically provisioned PVs.
- **`volumeBindingMode`** such as **`WaitForFirstConsumer`** or **`Immediate`**.
- **`allowVolumeExpansion`**.
- Provider-allowed topologies.

A misconfigured StorageClass or default StorageClass can affect PVCs across **multiple namespaces**, causing wrong disk types/costs, Pending PVCs, storage topology conflicts, or unintended retention.

**Never grant `create/patch StorageClasses` to tenants who only need PVCs.** Let teams choose from platform-approved StorageClasses.

### 7.4. Storage ResourceQuotas Do Not Cap All Storage Bills

Even when a namespace caps **`requests.storage: 100Gi`**, other cost and risk sources remain:

- Snapshot and backup storage size in the backend.
- Provider minimum disk sizes and IOPS/throughput fees.
- Orphaned/retained volumes outside PVC deletion.
- Pre-existing static PVs without PVCs.
- Storage replication and cross-zone/cross-region transfer.
- Cluster-level `VolumeSnapshotContent` or custom storage CRDs.
- Backend quotas per account, project, region, and zone.

**Request quota does not equal a maximum storage bill of 100 GiB.** Track lifecycle and provider costs separately alongside snapshot, reclaim, and orphan-detection policies.

### 7.5. Reclaim Policy: Delete vs. Retain

A PV with **`persistentVolumeReclaimPolicy: Delete`** is typically cleaned up from the storage backend by the controller/driver when its claim is released under system rules; **`Retain`** preserves the PV and backend volume for manual administration.

Never edit reclaim policies or delete PVs/PVCs to “free quota” without understanding the data:

- **Deleting a PVC** can delete the underlying cloud disk under `Delete`.
- **`Retain`** can leave disks and charges active even after namespace quota drops.
- **PVC/PV protection finalizers** exist to prevent accidental data loss during specific lifecycle states.
- **Never force-delete finalizers** just to make an object vanish.
- CSI/PVs may require a storage admin to reclaim volumes safely.

### 7.6. Topology Also Affects Scheduling

A PVC **Bound** to a volume in **`zone-a`** may constrain its Pod to compatible `zone-a` nodes. A NodePool provisioning only in `zone-b` cannot resolve that Pending Pod.

**`WaitForFirstConsumer`** helps select binding topology when the consumer Pod schedules in supported setups, yet **cannot automatically migrate an already-Bound PV to another zone**.

### 7.7. VolumeSnapshots: Distinguish Object Levels

When snapshot CRDs are installed:

- **`VolumeSnapshot`** is namespaced and links to a PVC.
- **`VolumeSnapshotContent`** is normally cluster-scoped, representing snapshot content and backend identity.
- **`VolumeSnapshotClass`** is cluster-scoped, selecting driver and deletion policy.
- Snapshot CRD/CSI implementations carry their own lifecycles, quotas, and policies.

**Do not rely solely on PVC `requests.storage`** to assume snapshots are controlled. Snapshot API quotas, cloud snapshot inventories, and retention/backup governance depend on infrastructure and installed policies.

## 8. Networking: A Namespace Is Not an Automatic Firewall

By default, Kubernetes networking allows Pods to communicate over the network per CNI capabilities unless blocked by network/security policies. **Creating separate namespaces alone does not stop Pod A in `checkout` from calling Pod B in `analytics`.**

### 8.1. NetworkPolicy Is Namespaced and Scoped to Pods

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-ingress
  namespace: checkout
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

This example selects **every Pod in namespace `checkout`** and defines an ingress policy with an empty ingress rules list—acting as default-deny ingress under NetworkPolicy semantics when enforced by the CNI.

**Do not apply to a live service namespace without planning ingress, DNS, and health checks.** It can sever legitimate traffic.

NetworkPolicy:

- Is namespaced.
- Selects Pods inside the policy's namespace.
- Can allow peers via `namespaceSelector`/`podSelector`, CIDR, and ports per syntax.
- Requires an enforcing CNI plugin; creating the object alone does not guarantee dataplane packet filtering.
- Does not directly restrict Kubernetes API permissions or who can modify Nodes/StorageClasses.
- Does not automatically control all `hostNetwork`/node-local paths like normal Pod traffic.

### 8.2. Network Isolation and Admission/RBAC Must Work Together

If users can **create/patch NetworkPolicies** inside a namespace, they can open or block flows under that namespace's policies within provider constraints. If users can edit **Namespace labels** trusted by network policy selectors, they can influence cross-namespace policies.

**Protect labels acting as security boundaries** via RBAC/admission; never trust namespace names or tenant-editable labels as unverified proof.

### 8.3. Services and Ingress/Gateway Can Trigger Cluster-External Effects

A namespaced Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: public-api
  namespace: checkout
spec:
  type: LoadBalancer
  selector:
    app: checkout
  ports:
    - port: 443
      targetPort: 8443
~~~

can trigger a cloud controller to provision a load balancer, public IP, and firewall rules. **This is an illustrative example—do not apply.** LoadBalancer Services require policies governing exposure, annotations, cost, and provider quotas.

ResourceQuota can cap LoadBalancer Service count using **`services.loadbalancers`**, yet:

- Does not verify whether each Service's public/private exposure complies with policy.
- Does not cap cloud LB bandwidth/processing spend or egress.
- Does not replace cloud IAM or firewalls.
- Does not govern TLS, WAF, DNS, or Ingress/Gateway routes.
- Does not guarantee the LB controller is healthy.

### 8.4. Cluster-Level `GatewayClass` / `IngressClass`

**`IngressClass`** and **`GatewayClass`** (if Gateway API is installed) are cluster-scoped, defining controller classes, parameters, or shared infrastructure selection.

A namespaced **`Ingress`/`HTTPRoute`** references or depends on shared classes and controllers. Accordingly:

- Application teams can create routes within granted permissions.
- Platform manages classes, controllers, and cross-namespace `ReferenceGrant`/attachment rules.
- Gateway API cross-namespace routing has explicit permission requirements; never assume routes in any namespace can attach to any Gateway.
- Changing the default `IngressClass`/`GatewayClass` impacts multiple tenants.

**Namespace quotas are not traffic shaping or load-balancer cost caps.** Separate network governance, cloud quotas/budgets, and observability are required.

## 9. Cluster-Scoped RBAC: A Critical Multi-Tenancy Boundary

RBAC operates at two common scope levels:

- **`Role`**: defines namespaced permissions.
- **`RoleBinding`**: binds a Role or ClusterRole to subjects **within the binding's namespace**.
- **`ClusterRole`**: defines reusable rules covering namespaced or cluster-scoped resources.
- **`ClusterRoleBinding`**: binds a ClusterRole **cluster-wide**, granting rights across all applicable scopes.

### 9.1. A RoleBinding Pointing to a ClusterRole Does Not Open the Whole Cluster

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: read-pod-metadata-example
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-pods-checkout
  namespace: checkout
subjects:
  - kind: ServiceAccount
    name: support-bot
    namespace: checkout
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: read-pod-metadata-example
~~~

This binding grants permission over **Pods inside `checkout`** to that ServiceAccount; **it does not grant read access to Pods in `analytics`**.

**This is a conceptual example—do not apply**: it creates a cluster-scoped ClusterRole, which belongs to platform owners. To avoid cluster-scoped changes in labs, use a namespaced Role in your test namespace instead.

### 9.2. A RoleBinding Cannot Grant Cluster-Scoped Node Access

If a ClusterRole specifies **`resources: ["nodes"]`** and is bound only via a RoleBinding in `checkout`, that namespaced binding **does not grant permission to `get nodes`** at cluster scope. Reading Nodes requires cluster-scoped authorization, typically a ClusterRoleBinding.

Never create a RoleBinding expecting to “read a Node in namespace `checkout`”: **Nodes do not belong to `checkout`**.

### 9.3. High-Risk Cluster Privileges to Protect

- **`create/patch nodes`**, **`node/proxy`**, or other node-control rights.
- **`create/update namespaces`**: can alter tenancy and policy selectors.
- **`create/patch clusterroles`**, **`clusterrolebindings`**.
- **`bind`**, **`escalate`**, **`impersonate`** RBAC verbs.
- **`create/patch storageclasses`** or **`persistentvolumes`**.
- **`create/patch validatingwebhookconfigurations`**, **`mutatingwebhookconfigurations`**.
- **`create/patch customresourcedefinitions`** (adds/alters cluster-wide API surface).
- **`create/patch priorityclasses`**, **`runtimeclasses`**.
- **`create/patch nodepools/nodeclaims`** per installed autoscaler/provider.
- Cloud IAM / node-pool API permissions outside Kubernetes RBAC.

A namespace admin should not automatically hold any of these. Moreover, **`create` on Pods, Deployments, Secrets, or ServiceAccounts/tokens within a namespace** is also sensitive—providing indirect paths to data/credentials—and requires least privilege.

### 9.4. Do Not Overuse ClusterRoleBindings

To let a CI pipeline deploy Deployments in `checkout`, a **Role/RoleBinding in `checkout`** normally suffices—never grant a ClusterRoleBinding to patch Deployments across all namespaces.

Controllers that genuinely must watch nodes or all namespaces should be reviewed for:

- Minimal resources and verbs.
- Narrowed target namespaces if scope can be reduced.
- ServiceAccount and token lifecycle.
- Admission/OPA/Kyverno constraints.
- Audit logging and credential rotation.
- Never granting `cluster-admin` simply because a controller lacked one unrelated right.

### 9.5. Namespace Isolation Alone Cannot Constrain Cluster-Scoped RBAC

**Namespaces do not constrain an identity holding a broad ClusterRoleBinding.** Anyone with all-namespace rights can modify multiple namespaces regardless of their individual ResourceQuotas.

Protect every tenant via **cumulative RBAC auditing across all bindings**, admission governance, auditing, and provider controls. Never treat ResourceQuota as an RBAC access control.

## 10. Namespace Itself Is a Cluster-Scoped Resource

**A Namespace object does not sit inside a parent namespace**, so you cannot create a “parent-namespace ResourceQuota” to cap child namespaces like nested folders.

~~~bash
kubectl api-resources --namespaced=false
kubectl auth can-i create namespaces
kubectl auth can-i patch namespaces
kubectl auth can-i delete namespaces
~~~

These **`auth can-i`** commands only check permissions; they do not create, edit, or delete namespaces. Never grant yourself these privileges in a lab.

### 10.1. Why Is `create namespaces` Permission Sensitive?

Someone allowed to create namespaces can:

- Spin up arbitrary new tenancy scopes.
- Bypass ResourceQuotas, LimitRanges, and NetworkPolicies installed only in existing namespaces if policy bootstrapping is not automated.
- Increase API object load, controller watches, admission traffic, and management overhead.
- Create namespaces carrying labels that trigger admission/webhook/network policy matching.
- Launch workloads in new un-governed namespaces if they also hold Pod-creation rights there.

Still, **`create namespace` does not automatically grant permission to create Pods or ClusterRoleBindings** there. RBAC checks apply independently. The danger lies in combined privileges and missing policy bootstrapping.

### 10.2. Use a Namespace Provisioning Workflow Instead of Free-Form Creation

A safe onboarding pattern:

1. Tenant requests a namespace along with purpose, SLO, and budget.
2. Platform verifies owner, isolation needs, and data classification.
3. Controller/GitOps provisions the Namespace.
4. Automatically attaches ResourceQuota, LimitRange, PSA labels, and default NetworkPolicies.
5. Provisions ServiceAccounts, RoleBindings, and image/admission rules.
6. Attaches cost-allocation labels and workload monitoring.
7. Verifies policy compliance and alerts before the tenant deploys workloads.
8. Enforces periodic review and cleanup of unused namespaces and orphaned resources.

This is **automated onboarding**, not creating a bare Namespace and leaving tenants to configure guardrails themselves.

### 10.3. Deleting a Namespace Has a Large Blast Radius

Deleting a namespace triggers deletion of every namespaced resource inside it. This can cause:

- Deletion of Pods, Jobs, and Deployments.
- Loss of Services, Ingresses, and NetworkPolicies.
- Deletion of PVCs and potentially backend disks per reclaim policy.
- GitOps controllers recreating objects or throwing errors.
- Finalizers/CSI holding the Namespace stuck in `Terminating`.

Never run **`kubectl delete namespace production`** to “free quota.” Before deletion, verify backups, storage retention, cross-namespace dependencies, cloud resources, and owner approval.

## 11. CRDs Are Cluster-Scoped, Yet Custom Resources Can Be Namespaced

A **`CustomResourceDefinition` (CRD)** is a **cluster-scoped** API resource because it registers a new API/resource type across the whole cluster. However, **custom resource objects** instantiated from that CRD can have **`Namespaced`** or **`Cluster`** scope.

Abbreviated hypothetical CRD:

~~~yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: workloadpolicies.example.platform.io
spec:
  group: example.platform.io
  scope: Namespaced
  names:
    plural: workloadpolicies
    singular: workloadpolicy
    kind: WorkloadPolicy
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                mode:
                  type: string
~~~

**This is purely illustrative structure**—do not install CRDs in the lab. CRDs alter the cluster-wide API surface and require schema validation, API review, conversion/upgrade planning, and a controller owner.

With **`spec.scope: Namespaced`**, a custom resource instance can live in **`checkout`** and, when supported quota features are configured, be counted by an object-count ResourceQuota in that namespace. Even then, the **CRD definition itself remains outside `checkout`'s ResourceQuota**.

### 11.1. What If the CRD Scope Is Cluster?

For example, an extension's **`NodePool`** or cloud-capacity object can be cluster-scoped per its CRD. It belongs to no namespace, and tenant namespace quotas cannot directly limit how many such objects exist or what they provision.

To verify:

~~~bash
kubectl api-resources --api-group=example.platform.io
kubectl api-resources --namespaced=false
~~~

Substitute the real API group confirmed by your platform rather than guessing from the name **`NodePool`**. CRDs and versions vary and are not preinstalled everywhere.

### 11.2. CRDs Can Expand the Privilege Surface

When an admin installs a CRD:

- The API server exposes new resource groups/plurals and possibly subresources.
- ClusterRoles using **wildcard `apiGroups`/`resources`/`verbs`** can unexpectedly cover the new resource.
- Controllers may watch all namespaces or create additional objects.
- Etcd storage and admission overhead can increase.
- Object-count quotas apply only to configured types/scopes and policies, never replacing extension governance.

**Installing a CRD is a cluster-wide change**, not a namespace tweak. Protect **`create/patch customresourcedefinitions`** permissions.

### 11.3. Quotas on Namespaced Custom Resources

Kubernetes supports **object-count quotas** for namespaced resources, including custom resources, using syntax like:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: custom-object-budget
  namespace: checkout
spec:
  hard:
    count/workloadpolicies.example.platform.io: "10"
~~~

Conditions: CRD **`workloadpolicies.example.platform.io`** must exist as a namespaced resource, and the API server must support count quotas for it. **Do not apply** this snippet before confirming the CRD and how quota tracks `used/hard` on your cluster.

**Object-count quotas do not cap a controller's downstream effects**: one custom resource may instruct a controller to create dozens of Deployments, Nodes, cloud disks, or network resources. Govern **controller contracts**, field-level admission, permissions, resource limits, and provider quotas.

## 12. PriorityClass and Preemption: Shared Scheduling Policy

**`PriorityClass`** is a cluster-scoped resource, even though the Pods referencing it belong to namespaces.

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: batch-low-priority-example
value: 1000
globalDefault: false
description: "Illustrative low priority; do not install on a shared cluster"
~~~

This is an **educational example—do not apply**. PriorityClasses must be platform-managed to avoid disrupting scheduling order and preemption across workloads.

### 12.1. When a Pod Uses a PriorityClass

~~~yaml
spec:
  priorityClassName: batch-low-priority-example
~~~

A Pod references a cluster-defined class. Namespace users do not need **`create PriorityClasses`** to use an existing class, yet they may need policies restricting **who can claim high-priority classes**.

An overly high PriorityClass can **preempt** other workloads' Pods when scheduler support and policies permit. CPU/memory quotas alone do not shield tenants from priority pressure.

### 12.2. Priority-Scoped Quotas Are a Complementary Control

ResourceQuota `scopeSelector` supports specific scope expressions, including filtering by **`PriorityClass`** on supported versions:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: critical-pod-budget
  namespace: checkout
spec:
  hard:
    pods: "3"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values: ["critical-approved"]
~~~

**This is a namespaced quota example with a hypothetical class.** It caps only matching scoped resources inside `checkout`; it does not create the PriorityClass or cap high-priority Pods across all namespaces.

Validity depends on supported resource types, scopes, and Kubernetes version constraints. Verify schemas and scope rules before applying to a live cluster.

### 12.3. Never Let Tenants Create PriorityClasses

A tenant wanting scheduling priority should never be allowed to create **cluster-scoped PriorityClasses** or claim system-critical priority levels. Platform should maintain:

- An allowlist of approved PriorityClasses.
- Admission policies restricting who may reference sensitive classes.
- Quotas/limits on high-priority workloads.
- PDBs and topology/availability planning.
- Audits of PriorityClass and `priorityClassName` changes.

**Priority is a scheduling and preemption tool, not an absolute guarantee a Pod always runs** if the cluster loses all nodes or capacity.

## 13. Admission, RuntimeClass, and Other System Configurations

Many cluster-scoped objects rarely need direct edits by application tenants:

| Resource | Role | Why Platform Governance Is Required |
| --- | --- | --- |
| **RuntimeClass** | Selects container runtime handler / scheduling overhead | Affects isolation assumptions, runtime behavior, and node compatibility |
| **PriorityClass** | Scheduling priority / preemption level | Impacts fairness across namespaces |
| **MutatingWebhookConfiguration** | Registers webhooks that mutate API requests | Can inject sidecars/fields and become a dependency for all API writes |
| **ValidatingWebhookConfiguration** | Registers webhooks that validate requests | Can block Deployments/Pods across many namespaces |
| **ValidatingAdmissionPolicy** | In-process API server CEL policy on supported versions | Cluster-wide policy surface |
| **ValidatingAdmissionPolicyBinding** | Binds policy to target scopes/actions | Can trigger Deny/Warn/Audit across many namespaces |
| **CustomResourceDefinition** | Extends API schema | Adds API resources and affects wildcard RBAC |
| **APIService** | Registers aggregated APIs | Affects API discovery and aggregated endpoints |
| **StorageClass** | Sets storage provisioning parameters | Cost, reclaim, encryption, topology |
| **CSIDriver/CSINode/VolumeAttachment** | CSI registration and attachment mechanics | Storage availability across multiple Nodes |
| **IngressClass/GatewayClass** | Network entry controller classes | Shared exposure and traffic routing |
| **Node/Namespace** | Runtime capacity and tenancy scopes | Scheduling, boundaries, lifecycle |

**Do not use namespace ResourceQuotas to manage these resources directly.** Use RBAC, admission policies, GitOps ownership, and dedicated guardrails.

### 13.1. A Broken Admission Policy Can Cause a Cluster-Wide Outage

Suppose a `ValidatingWebhookConfiguration` matches Pod CREATE across all namespaces with **`failurePolicy: Fail`**, and the webhook Service loses its endpoints. Controllers across the cluster can suddenly be unable to create new Pods—no matter how much namespace quota they have left.

Best practices:

- Narrow rules and selectors.
- Exclude self-owned webhook bootstrap resources per policy.
- Maintain HA backends, TLS cert rotation, and monitoring.
- Run server dry-run and canaries before expanding enforcement.
- Maintain an approved break-glass path.

**Namespace quotas cannot protect a cluster from a deadlocked admission webhook.**

### 13.2. RuntimeClass and Workload Isolation

`RuntimeClass` can route Pods to sandboxed runtimes or compatible node configurations. Yet it is **cluster-scoped**, while Pods reference it by name:

~~~yaml
spec:
  runtimeClassName: sandboxed-example
~~~

This snippet is illustrative and does not guarantee the RuntimeClass exists. RuntimeClass can add scheduling overhead depending on configuration. Never let tenants create/modify RuntimeClasses or assume all runtimes give identical isolation.

### 13.3. Admission Policy Does Not Turn a Cluster-Scoped Resource Into Namespaced

A policy can restrict **who may create a StorageClass** or validate its fields, yet the StorageClass object remains cluster-scoped. Admission is a **control layer**, not a change to Kubernetes API namespace scope.

Likewise, a policy blocking **`create Namespace`** without owner labels does not turn a Namespace into a child of an admin namespace.

## 14. Designing Multi-Layered Multi-Tenancy Instead of Relying Only on Quotas

Think of isolation as concentric defense rings:

~~~mermaid
flowchart TD
    TEAM["Team / Tenant"] --> NS["Namespace + labels + ownership"]
    NS --> RB["RBAC roles/bindings + ServiceAccounts"]
    NS --> Q["ResourceQuota + LimitRange"]
    NS --> PS["Pod Security Admission / Admission policies"]
    NS --> NP["NetworkPolicy + CNI enforcement"]
    RB --> PL["Platform governance"]
    Q --> PL
    PS --> PL
    NP --> PL
    PL --> NODE["Node pools, autoscaler, taints, placement"]
    PL --> STORE["StorageClass/PV/CSI + cost/backup"]
    PL --> NET["Ingress/Gateway/LB/firewall/DNS"]
    PL --> CLOUD["Cloud IAM, quotas, budgets, audit"]
~~~

### 14.1. Namespace Ownership Layer

Every namespace should define:

- Clear owners: team, cost center, environment.
- Platform-controlled labels/annotations whenever used as security boundaries.
- Approved list of workload types.
- Per-team aggregate ResourceQuota.
- LimitRange defaults/min/max.
- Dedicated RBAC and ServiceAccounts.
- Appropriate Pod Security Standards / admission policies.
- Baseline NetworkPolicy with explicit exceptions.
- Retention/lifecycle and cleanup plans.

### 14.2. Platform Shared-Resources Layer

The platform team owns:

- Node pools, capacity distribution, and upgrades.
- Admission webhooks, CRDs/controllers, and API extensions.
- Approved StorageClasses, CSI, and backup/snapshot policies.
- IngressClasses/GatewayClasses and public exposure controls.
- PriorityClasses/RuntimeClasses and scheduling policies.
- DNS/CNI/CSI health, cluster monitoring, and auditing.
- Cloud IAM, resource quotas, and budgets.
- Incident recovery when shared dependencies fail.

**Namespace teams should not need permissions to edit these cluster-wide resources** just to deploy a Java app or Service.

### 14.3. Equal Quotas Do Not Automatically Produce Resource Fairness

A namespace with CPU quota=4 does not guarantee “each tenant gets 4 physical CPUs,” because:

- Scheduling depends on requests, node allocatable, and topology.
- Autoscalers face startup delays and capacity shortages.
- ResourceQuota does not place the entire namespace inside one shared runtime cgroup.
- CPU limits enforce per container; workloads still contend over networking, disk, caches, and kernel memory.
- Pods vary in priority and placement.
- Stateful PVCs/locality can pin workloads onto specific nodes.

Achieving fairness requires **capacity planning, accurate requests, sensible limits, node pools/isolation, priority governance, and SLO monitoring**.

### 14.4. Soft Multi-Tenancy vs. Hard Multi-Tenancy

**Soft multi-tenancy:** moderately trusted teams share a cluster, separated via namespaces with RBAC/quotas/policies and a shared platform operator.

**Hard multi-tenancy:** less trusted tenants requiring stronger isolation. Namespaces alone can fall short against **shared kernel, node privilege, API access, side-channel, and storage/network boundary** threats. As required, evaluate:

- Dedicated node pools combined with sandboxed runtimes.
- Stricter admission restrictions / Policy-as-Code.
- Separate clusters/control planes/cloud accounts when blast radius requires true separation.
- Provider IAM/network separation and data classification.
- Multi-cluster governance and backup/DR.

**Never claim namespaces deliver security isolation equal to a dedicated cluster or VM.**

## 15. Cloud Quotas and Billing: Boundaries Outside the Kubernetes API

Cloud providers enforce quotas per **account, project, region, zone, and resource type**, not per Kubernetes namespace. Examples:

- Total provisionable vCPUs/VMs.
- Instance family quotas and Spot availability.
- Subnet/IP address capacity.
- Disk count/capacity/IOPS limits and snapshot quotas.
- Load balancer / public IP limits.
- Cloud API rate limits.
- IAM policies and billing budget alerts.

**Kubernetes ResourceQuota does not automatically synchronize with these cloud quotas.**

### 15.1. How a Namespace Creates Cloud Resources

~~~mermaid
flowchart LR
    TEN["Tenant creates namespaced resource"] --> KAPI["Kubernetes API + Admission"]
    KAPI --> CONT["Kubernetes Controller/CSI/Cloud Controller"]
    CONT --> CLOUD["Cloud API"]
    CLOUD --> INF["VM/Disk/LoadBalancer/IP"]
    INF --> COST["Billing, quotas, service limits"]
~~~

Examples:

- LoadBalancer Service → cloud load balancer.
- PVC → dynamically provisioned cloud disk.
- Deployment spawning Pending Pods → node autoscaler launches VMs if policy permits.
- Ingress/HTTPRoute → ingress/gateway controller may update a shared load balancer.
- VolumeSnapshot → backend snapshot if snapshot implementation supports it.

**A small namespaced resource can trigger major spend** depending on controller and parameters. Governance must span both **controller permissions** and **cloud account boundaries**.

### 15.2. Cost Attribution Is Not Cost Prevention

Labels like:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/part-of: checkout
    cost-center: checkout-team
~~~

enable cost allocation and reporting, yet **do not cap billing**. Anyone allowed to edit labels can skew chargeback data unless governed.

Coordinate:

- Cloud/provider budgets and alerts.
- Node group / NodePool limits.
- Approved instance classes and storage classes.
- Namespace ResourceQuotas and LimitRanges.
- Admission policies governing LoadBalancer Services, external IPs, PVC sizes, and resource requests/limits.
- Periodic inventories of orphaned resources, snapshots, and PVs.
- Trusted cost-allocation tags/labels.
- Change approvals for raising infrastructure ceilings.

### 15.3. Never Treat a Hard Quota as a Maximum Cloud Bill Commitment

A Pod requesting 500m CPU can trigger provisioning a full new instance carrying full CPU/memory/daemon overhead and minimum billing; a 10Gi PVC request can provision differently priced disk classes; a LoadBalancer Service incurs hourly and traffic fees.

**Hard quotas cap only configured API-accounting dimensions**, not total provider prices. Controlling spend requires cloud billing/budget controls and forecasting across usage, capacity types, and idle infrastructure.

### 15.4. Provider-Specific Cluster-Wide Limits

Managed Kubernetes services often add provider-specific resource limits, project policies, quotas, or namespace controls. **Never assume different clouds/providers share identical APIs or terminology.** Verify with your platform owner and service version rather than copying AWS/GKE/AKS assumptions across providers.

## 16. Lifecycle Governance for Cluster-Scoped Resources

Reading a resource and modifying it are vastly different privilege levels. Cluster-scoped resources generally require a **cluster-wide owner**, change review, and auditing; application teams can receive scoped read visibility without needing `patch`/`delete`.

### 16.1. Ownership Matrix

| Group | Primary Owner | Appropriate Controls |
| --- | --- | --- |
| Nodes and node pools | Platform/infrastructure | IAM, RBAC, taints, autoscaler policies |
| Namespaces | Tenant onboarding/platform | Namespace lifecycle, admission, ownership |
| PVs and StorageClasses | Storage/CSI platform | RBAC, storage class catalog, reclaim policy |
| ClusterRoles/ClusterRoleBindings | Security/platform | Anti-escalation RBAC, auditing |
| CRDs and API extensions | API/operator owner | API lifecycle, schemas, compatibility |
| PriorityClasses/RuntimeClasses | Scheduling/runtime owner | Admission allowlist, quotas, placement |
| IngressClasses/GatewayClasses | Network platform | Gateway controller, network exposure policy |
| Admission registrations | Security/platform | GitOps, webhook HA, rollback |
| Cloud quotas/budgets | Cloud platform/FinOps | Provider quotas, budgets, alerts |

One platform team may hold several of these hats. What matters is defining **who can change**, **who approves**, and **who owns cross-namespace fallout**.

### 16.2. Read Access to Cluster Metadata Still Needs Caution

Node, PV, StorageClass, and ClusterRoleBinding details can expose topology, internal IPs, storage volume IDs, and identities. You do not need to grant **cluster-wide `get/list/watch` on every resource** to someone troubleshooting one Pod. Provide sanitized dashboards or platform-assisted lookups.

### 16.3. Shared-Resource Change Workflow

1. Document the proposed change and impacted namespaces.
2. Review security, network, storage, and cost impacts as appropriate.
3. Test in staging or a canary.
4. Apply via approved GitOps/IaC/controllers.
5. Monitor readiness, SLOs, quotas, and costs.
6. Prepare a rollback and, for stateful resources, data recovery plan.
7. Record the change log and owner.

**Never patch a StorageClass, ClusterRoleBinding, or admission webhook in production to “fix” a single Pending Pod** without identifying root cause and blast radius.

## 17. Observation-First Lab: Namespace Quota Boundaries

The lab has two tiers:

- **Tier A — read-only:** inspect API discovery, RBAC, quotas, and Node/StorageClass metadata if permitted.
- **Tier B — optional:** in a dedicated namespace **`quota-lab-007` pre-created and granted by the platform**, configure a small ResourceQuota/LimitRange and use server-side dry-run to observe allow/deny. A safe Pod may optionally be created if staging capacity and budget permit.

**Never create or modify any cluster-scoped resource** in this lab. Do not alter Nodes, Namespace labels, PVs, StorageClasses, ClusterRoles, PriorityClasses, NodePools, webhook configs, or cloud resources.

### 17.1. Safety Conditions

- **Dev/staging/lab** cluster only, never production.
- Confirmed exact `kubectl` context.
- Namespace **`quota-lab-007`** is pre-provisioned for your learning group and holds no others' workloads.
- No ResourceQuota/LimitRange serving shared systems is overwritten.
- Permission to create/get/delete namespaced quotas, limitranges, and Pods when running Tier B; never escalate RBAC.
- Create no PVCs, LoadBalancers, public Ingresses, real Secrets, or `hostPath` volumes.
- If running a real Pod, BusyBox and Linux nodes are platform-approved.
- No `cluster-admin` needed.
- If any condition is unmet, stop after Tier A or analyze YAML offline without applying.

### 17.2. Step A1 — Verify Context and API Scopes

~~~bash
kubectl config current-context

kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources --api-group=storage.k8s.io
kubectl api-resources --api-group=rbac.authorization.k8s.io
~~~

From discovery output, verify:

~~~text
pods:                       namespaced=true
persistentvolumeclaims:     namespaced=true
resourcequotas:             namespaced=true
nodes:                      namespaced=false
persistentvolumes:          namespaced=false
storageclasses:             namespaced=false
clusterrolebindings:        namespaced=false
~~~

This is expected output, not a live run log. Some extension APIs may be absent on your cluster; never install CRDs for this lab.

### 17.3. Step A2 — Check Permissions Without Exercising Them

~~~bash
kubectl auth can-i list pods -n quota-lab-007
kubectl auth can-i list resourcequotas -n quota-lab-007

kubectl auth can-i list nodes
kubectl auth can-i list persistentvolumes
kubectl auth can-i list storageclasses.storage.k8s.io
kubectl auth can-i create clusterroles.rbac.authorization.k8s.io
kubectl auth can-i create namespaces
~~~

**`kubectl auth can-i`** checks authorization without creating Nodes, Namespaces, or ClusterRoles. On a least-privilege account, cluster-scoped creation checks normally return **no**, though actual output follows your real bindings.

**`get/list/watch` and `create/patch/delete` are separate permissions.** Viewing Nodes does not permit modifying Nodes.

### 17.4. Step A3 — Inspect Namespace Quotas and Capacity If Permitted

~~~bash
kubectl -n quota-lab-007 get resourcequotas,limitranges
kubectl -n quota-lab-007 describe resourcequota
kubectl -n quota-lab-007 get pods,deployments,persistentvolumeclaims

kubectl get nodes -o wide
kubectl get storageclasses
kubectl get persistentvolumes
~~~

Cluster-scoped commands may be rejected by RBAC. Record **lacking read permission** rather than concluding the resource does not exist. Ask the platform team for sanitized capacity info instead of requesting `cluster-admin`.

A namespace showing no quota does not mean the tenant has infinite capacity. It means **no matching ResourceQuota object was visible in that query**, while admission, scheduling, and cloud limits still apply.

**Tier A alters zero objects.**

### 17.5. Step B1 — Preflight Your Dedicated Namespace

~~~bash
kubectl get namespace quota-lab-007 --show-labels
kubectl -n quota-lab-007 get all,resourcequotas,limitranges,configmaps

kubectl auth can-i create resourcequotas -n quota-lab-007
kubectl auth can-i create limitranges -n quota-lab-007
kubectl auth can-i create pods -n quota-lab-007
kubectl auth can-i delete pods -n quota-lab-007
~~~

**Stop** if the namespace is not yours, holds others' workloads, or contains unexplained quotas/LimitRanges. Namespaces often include platform-created ConfigMaps such as **`kube-root-ca.crt`**, so never assume `count/configmaps` starts at 0.

### 17.6. Step B2 — Save `quota-lab.yaml`

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lesson-quota-007
  namespace: quota-lab-007
spec:
  hard:
    pods: "2"
    requests.cpu: 250m
    requests.memory: 256Mi
    limits.cpu: "2"
    limits.memory: 1Gi
    count/configmaps: "10"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: lesson-limits-007
  namespace: quota-lab-007
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 25m
        memory: 32Mi
      default:
        cpu: 100m
        memory: 128Mi
      min:
        cpu: 10m
        memory: 16Mi
      max:
        cpu: "1"
        memory: 512Mi
~~~

This is a **small quota strictly for the learning namespace**, not a production standard.

- Aggregate `requests.cpu` capped at **250m** in the namespace.
- Aggregate `requests.memory` capped at **256Mi**.
- Total CPU/memory limits and Pod/ConfigMap counts capped at `hard` values.
- LimitRange supplies defaults and **container-level** min/max bounds.

**This quota places zero caps on the cluster, Nodes, PVs, StorageClasses, or cloud VMs.**

If permitted:

~~~bash
kubectl apply --dry-run=server -f quota-lab.yaml
kubectl apply -f quota-lab.yaml

kubectl -n quota-lab-007 get resourcequotas,limitranges
kubectl -n quota-lab-007 describe resourcequota lesson-quota-007
kubectl -n quota-lab-007 describe limitrange lesson-limits-007
~~~

If another policy rejects it, capture the exact error and inform the platform owner; never modify cluster-wide admission for a lab.

### 17.7. Step B3 — Pod With Very Small Requests

Save **`quota-safe.yaml`**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: quota-safe-007
  namespace: quota-lab-007
  labels:
    app.kubernetes.io/part-of: quota-training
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
          echo "Safe Pod with small explicit requests"
          while true; do sleep 30; done
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

No PVCs, Secrets, LoadBalancers, external Services, or mounted tokens. Low requests; runs non-root on Linux meeting common restricted baselines.

Run **server-side dry-run** first:

~~~bash
kubectl create --dry-run=server -f quota-safe.yaml
~~~

A passing dry-run confirms current API admission accepts the request; **it does not prove the image will reach Running/Ready or that nodes have capacity**.

### 17.8. Step B4 — Pod Intentionally Exceeding Namespace CPU Quota

Save **`quota-too-large.yaml`**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: quota-too-large-007
  namespace: quota-lab-007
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
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 500m
          memory: 64Mi
        limits:
          cpu: 600m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Never create this Pod for real.** It requests 500m CPU, exceeding the **250m** namespace hard quota. LimitRange per-container max CPU is 1 CPU, so both request and limit **satisfy per-container bounds**, letting us isolate aggregate quota rejection from per-container bounds.

~~~bash
kubectl create --dry-run=server -f quota-too-large.yaml
~~~

Expected when ResourceQuota is active:

~~~text
Error from server (Forbidden):
exceeded quota: lesson-quota-007,
requested: requests.cpu=500m,
used: requests.cpu=...,
limited: requests.cpu=250m
~~~

This is **illustrative**, not live log output; field names and phrasing can differ. Other admission policies may also reject beforehand. If dry-run does not return a quota rejection, inspect the namespace, ResourceQuota status, quota controller, and actual API request; **do not apply for real** to force an error.

### 17.9. Step B5 — Optionally Create the Small Pod and Observe Quota Accounting

Only if staging capacity and cost approvals allow:

~~~bash
kubectl create -f quota-safe.yaml

kubectl -n quota-lab-007 get pod quota-safe-007 -o wide
kubectl -n quota-lab-007 describe pod quota-safe-007
kubectl -n quota-lab-007 describe resourcequota lesson-quota-007
~~~

Notes:

- Passing API admission differs from scheduling success.
- ResourceQuota `status.used` updates asynchronously; re-check if counts do not appear immediately.
- A tiny Pod usually fits onto an existing node without triggering node autoscaling.
- If `ImagePullBackOff` or `FailedScheduling` appears, fix registry/requests/topology rather than weakening security or raising cloud quotas blindly.
- Never create PVs/PVCs/LoadBalancers just to prove ResourceQuota doesn't limit cloud infrastructure.

### 17.10. Step B6 — Scoped Cleanup

~~~bash
kubectl -n quota-lab-007 delete pod \
  quota-safe-007 --ignore-not-found

kubectl -n quota-lab-007 delete resourcequota \
  lesson-quota-007 --ignore-not-found

kubectl -n quota-lab-007 delete limitrange \
  lesson-limits-007 --ignore-not-found
~~~

Do not delete platform-provided namespaces or resources created by others. If using GitOps, remove manifests from the source of truth so controllers do not recreate them after cleanup.

**This exercise never modifies any Nodes, PVs, StorageClasses, ClusterRoles, namespace metadata, or cloud resources.**

### 17.11. Observation Summary

| Observation | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Node `NAMESPACED=false` | Node is a cluster-scoped resource | That the viewer has permission to edit Nodes |
| ResourceQuota lives in `quota-lab-007` | Quota applies only to that namespace | That the whole cluster has a 250m CPU cap |
| Small Pod dry-run passes | Request passes current admission | That a node and image will run cleanly |
| 500m Pod dry-run rejected by quota | Quota caps declared requests | That node CPUs are exhausted |
| Small Pod actually created | Namespace tracks quota accounting | That cloud billing matches CPU requests 1:1 |
| No new PVs/Nodes created | Lab did not provision infrastructure | That the cluster lacks CSI or autoscaling |
| `get storageclass` returns Forbidden | Identity lacks read permission | That no StorageClass exists |
| Cleaned up `quota-lab` objects | Personal objects deleted | That all external storage/cloud resources are gone |

**Separating quota admission from scheduling, runtime, and infrastructure lifecycles is the core outcome of this lab.**

## 18. Case Study: All Three Namespaces Are Below Quota Yet Pods Stay Pending

Suppose a cluster has two Nodes:

~~~text
Node-A allocatable CPU: 2000m
Node-B allocatable CPU: 2000m
Total allocatable CPU:  4000m

Namespace checkout:    quota requests.cpu=2000m, used=1800m
Namespace analytics:   quota requests.cpu=2500m, used=1600m
Namespace tools:       quota requests.cpu=1000m, used=700m

Total namespace-accounted requests: 4100m
~~~

Numbers are a **simplified simulation**. Quota `used` can include unscheduled Pods and does not map 1:1 to per-Node reservations. Use it to see why **namespace quota and node capacity are two separate calculations**.

### 18.1. Staying Under Quota Does Not Guarantee Scheduling

An `analytics` Pod requesting 400m CPU:

- Fits within namespace quota (`1600m + 400m = 2000m <= 2500m`).
- Can be created as a Pod object because ResourceQuota allows it.
- Scheduler checks Nodes; if existing Pods already reserved available CPU or affinity/taints block it, the Pod stays Pending.
- Cluster Autoscaler/Karpenter helps only if compatible node groups/pools and cloud capacity exist within platform limits.

### 18.2. Investigation Method

~~~bash
kubectl -n analytics describe resourcequota
kubectl -n analytics get pods -o wide
kubectl -n analytics describe pod <pending-pod-name>
kubectl get nodes -o wide
kubectl describe node <candidate-node-name>
~~~

Focus on **`FailedScheduling` Events** and Node **Allocated resources**, not just `top` CPU usage.

If the node autoscaler does not launch Nodes, check:

- Group/pool `maxSize` or NodePool limits.
- Cloud vCPU quotas, subnet IPs, and instance offerings.
- `nodeSelector`/affinity/taints/tolerations.
- DaemonSet overhead and `maxPods`.
- PVC topology and CSI attach limits.
- Pod PriorityClass and preemption constraints.

**Never raise namespace quotas when the scheduler reports insufficient Node capacity.** Doing so only creates more Pending Pods.

### 18.3. What If Quota Rejected It?

If the error reads:

~~~text
Error creating: pods "...": exceeded quota ...
~~~

that is **namespace-level admission/accounting**, not `FailedScheduling`. Steps:

1. Check `hard/used` and effective resource requests.
2. Identify obsolete Pods/Jobs still holding quota.
3. Optimize requests using real metrics/load tests, never under-declaring unrealistically.
4. Raise quota via platform approval if capacity and budget exist.
5. Keep HPA `maxReplicas` aligned with hard quotas and planned capacity.

## 19. Case Study: PVC Has Quota Room Yet Stays Pending or Incurs Costs

A team has quota:

~~~yaml
hard:
  persistentvolumeclaims: "8"
  requests.storage: 200Gi
~~~

They create a new 40Gi PVC with 100Gi currently used. Quota has room, yet the PVC stays Pending.

### 19.1. Why Can a PVC Stay Pending?

Causes independent of ResourceQuota:

- StorageClass **`fast-ssd`** does not exist or its provisioner is unhealthy.
- CSI controller lacks cloud IAM permissions or hits API quotas.
- Storage backend lacks disk capacity or IOPS.
- Zone/topology incompatible with the consumer Pod.
- StorageClass uses **`WaitForFirstConsumer`**, so the PVC waits for Pod scheduling by design.
- StorageClass parameters or VolumeBinding policies mismatch.
- Static PV lacks matching `accessModes`/capacity/`storageClassName`.
- Cloud provider quota/snapshot limits reached.

### 19.2. Commands to Inspect the Right Layer

~~~bash
kubectl -n checkout get pvc <pvc-name> -o wide
kubectl -n checkout describe pvc <pvc-name>
kubectl get storageclass <storageclass-name> -o yaml
kubectl get persistentvolume
~~~

If you lack permission to read cluster-scoped StorageClasses/PVs, ask the platform/storage team for analysis. **Never ask for `patch StorageClass` permissions so an app team can alter storage drivers/backends directly.**

### 19.3. Deleting a PVC Can Affect Data

Deleting a PVC after consuming quota can:

- Free `requests.storage` and accounted PVC count.
- When its PV has reclaimPolicy **`Delete`**, trigger backend volume deletion via the controller/CSI.
- When reclaimPolicy is **`Retain`**, leave behind the PV/volume needing manual cleanup while potentially incurring charges.
- Impact backups, snapshots, and replication independently.

Never delete PVCs just to save quota before verifying **what data is still needed**. Stateful operations require backup/restore, ownership, and auditing.

## 20. Case Study: Namespaced Permissions Right, ClusterRoleBinding Wrong

A support team only needs to read Pods in **`checkout`**. Platform accidentally creates:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: broad-pod-reader-example
subjects:
  - kind: ServiceAccount
    name: support-bot
    namespace: checkout
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: broad-pod-reader
~~~

This is an **illustrative binding—do not apply**. If ClusterRole `broad-pod-reader` grants `get/list/watch` on Pods, then **`ClusterRoleBinding` grants access to Pods across every namespace**, not just `checkout`.

### 20.1. ResourceQuota Does Not Narrow Granted Permissions

A `checkout` ResourceQuota capping CPU/PVCs **does nothing to restrict this ClusterRoleBinding**. Fix the **binding scope** under security review.

Usually the right choice is:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-checkout
  namespace: checkout
subjects:
  - kind: ServiceAccount
    name: support-bot
    namespace: checkout
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: broad-pod-reader
~~~

A RoleBinding restricts namespaced permissions to `checkout`. **This does not delete the ClusterRole or convert it into a Role**; it simply binds it within that RoleBinding's namespace.

### 20.2. Check for Other Existing Bindings

RBAC is additive allow: if the identity still holds the **old ClusterRoleBinding**, adding a narrow RoleBinding **does not remove the broad grant**. Revoke/update the broad binding via owner approval.

Audit effective permissions via authorized access reviews rather than reading a single Role:

~~~bash
kubectl auth can-i list pods -n checkout
kubectl auth can-i list pods -n analytics
kubectl auth can-i list nodes
~~~

These commands check your current `kubectl` identity; checking another ServiceAccount requires impersonation permissions or a security admin running `SubjectAccessReview`. Never self-grant impersonation just to test.

### 20.3. Cluster-Scoped RBAC Can Reach Beyond Pod Metadata

Especially dangerous permissions:

- `get/list` Secrets across all namespaces.
- `create/patch` ClusterRoleBindings.
- `bind`/`escalate`/`impersonate`.
- `create` Pods/Deployments across all namespaces.
- Read/write Nodes, StorageClasses, PVs, and admission webhooks.

A combination of these can break tenancy isolation even if every namespace enforces strict quotas.

## 21. Case Study: Namespaced Services Driving New Infrastructure Spend

A tenant has permission to create Services in its namespace. It deploys 12 LoadBalancer Services pointing to the same backend. Each Service is namespaced, yet the provider may create multiple cloud load balancers and public IPs.

### 21.1. Why Doesn't CPU Quota Help?

A ResourceQuota:

~~~yaml
hard:
  requests.cpu: "2"
  pods: "20"
~~~

does not specifically restrict **LoadBalancer Service counts**. If the organization wants count caps, consider:

~~~yaml
hard:
  services.loadbalancers: "2"
  services.nodeports: "4"
  count/services: "10"
~~~

**This is a reference quota fragment**; place it inside a valid namespaced ResourceQuota using API-supported keys. Count quotas **do not replace** cost caps, network policies, service exposure approvals, or provider quotas.

### 21.2. Risks Beyond Spend

- Unapproved public exposure.
- Cloud account/region LB quotas exhausted, affecting other tenants.
- Firewall rules and DNS entries expanding attack surface.
- Ingress/Gateway controller capacity or certificate changes.
- Services stuck Pending external IP due to provider permission/quota errors.

Solutions: approved Ingress/Gateway/shared-LB patterns, admission restrictions on Service types/annotations, appropriate quotas, cloud IAM/network controls, and FinOps monitoring.

### 21.3. Never Delete Only the Cloud LB to Cut the Bill

A controller-managed cloud LB must be cleaned up via its corresponding Kubernetes resource / source of truth. Deleting a cloud LB directly can cause the controller to recreate it or leave Kubernetes and the cloud provider out of sync.

To clean up, coordinate with the app owner, controller/provider owner, and GitOps, verifying DNS, draining, and traffic before tearing down infrastructure.

## 22. Runbook: Namespace Issue or Cluster-Wide Resource Issue?

~~~mermaid
flowchart TD
    A["Workload / API failure"] --> B{"API create returned Forbidden?"}
    B -->|Yes| C{"Quota error or RBAC/admission?"}
    C -->|Quota| D["ResourceQuota hard/used in namespace"]
    C -->|RBAC| E["Identity, RoleBinding/ClusterRoleBinding"]
    C -->|Admission| F["PSA / webhook / policy scope"]
    B -->|No| G{"Does Pod object exist?"}
    G -->|Yes, Pending| H["Scheduler, Node Allocatable, taints, topology"]
    G -->|Yes, Running error| I["Kubelet/CNI/CSI/app readiness"]
    G -->|No| J["Controller Events / Pod FailedCreate"]
    H --> K{"Lacking cluster-scoped capacity?"}
    K -->|Yes| L["NodePool/group, cloud quota, IPs, storage"]
    K -->|No| M["Requests/affinity/PV topology"]
    I --> N["Storage/network/runtime owner"]
~~~

### 22.1. Gather Namespace Evidence First

~~~bash
kubectl config current-context

kubectl -n <namespace> get deployments,pods,services,persistentvolumeclaims -o wide
kubectl -n <namespace> get resourcequotas,limitranges
kubectl -n <namespace> get events --sort-by=.metadata.creationTimestamp
~~~

Record:

- Namespace, owner, labels/env.
- Pod/Deployment/Job and failure timestamp.
- Whether failure occurred at API admission or after Pod creation.
- Quota `hard/used`, workload requests/limits.
- Pod `nodeName`, Phase/Conditions, `FailedScheduling`/`FailedMount` Events.
- PVC/StorageClass, `nodeSelector`/topology.
- Recent changes: charts, quotas, node pools, StorageClasses, webhooks, cloud limits.

### 22.2. When to Escalate at Cluster Level

Escalate when the bottleneck involves:

- Node Allocatable, `NotReady`, or node pressure.
- Node group / NodePool limits reached.
- StorageClass, CSI, provisioner, or `VolumeAttachment`.
- PV reclaim, finalizers, or data integrity.
- CNI/subnet IPs, IngressClass/GatewayClass/shared LB.
- ClusterRoleBindings or admission webhooks.
- Cloud provider quotas, IAM, or billing.
- Control-plane / API Server latency.

Escalate to the platform owner with **evidence** instead of granting yourself broad permissions to fix it.

### 22.3. Escalation Template

~~~text
Cluster / environment:
Namespace / tenant owner:
Affected workload and first error timestamp:
ResourceQuota hard / used:
Pod events / admission message:
Node requests / allocatable evidence:
PVC / StorageClass / PV topology if relevant:
Shared controller or cluster-scoped resource implicated:
Cloud API/quota/cost symptoms (if available):
SLO/user impact:
Actions already performed:
Proposed safe next action and owner:
~~~

Never share private credentials, cloud IAM keys, Secret payloads, or sensitive internal details in unapproved channels.

### 22.4. Never Fix the Wrong Layer

| Symptom | Layer to Inspect | Inappropriate Action |
| --- | --- | --- |
| `exceeded quota: requests.cpu` | Namespace ResourceQuota | Adding Nodes before inspecting quota |
| `FailedScheduling Insufficient cpu` | Scheduler/Nodes/autoscaler | Only raising ResourceQuota |
| `StorageClass not found` | Cluster-scoped StorageClass/catalog | Force-deleting PVC |
| `PVC provisioning failed: cloud quota` | Cloud/CSI provider | Raising namespace CPU quota |
| LB external IP pending | LB controller/provider | Blindly switching Service to NodePort |
| `User cannot list nodes` | Cluster-scoped RBAC | Granting `cluster-admin` just to list Nodes |
| Pods not created due to unavailable webhook | Admission infrastructure | Lowering Pod memory requests |
| ClusterRoleBinding grants overly broad rights | Security/RBAC owner | Adding a narrow RoleBinding while leaving the old one |
| Namespace deletion stuck on finalizer | Resources/CSI/controller lifecycle | Force-removing finalizers without backups |
| NodePool launches nodes in wrong zone | Infrastructure/placement | Hand-editing PV `nodeAffinity` |

## 23. Multi-Namespace Isolation and Quota Implementation Checklist

### 23.1. Cluster Scope and Ownership Survey

- [ ] Listed namespaced and cluster-scoped resources using **`kubectl api-resources`**?
- [ ] Every shared resource has a clear owner, source of truth, and runbook?
- [ ] **`create namespaces`** permission restricted to the proper group?
- [ ] **`patch/delete namespaces`** permissions reviewed and audited?
- [ ] New Namespace onboarding bootstraps quota/limit/security/network defaults?
- [ ] Maintained an approved catalog of StorageClasses, IngressClasses/GatewayClasses, and PriorityClasses?
- [ ] CRDs/APIServices/extensions managed with lifecycle and version plans?
- [ ] ClusterRoles/ClusterRoleBindings audited regularly with no unneeded wildcards?
- [ ] Policies govern admission webhooks and ValidatingAdmissionPolicies?
- [ ] Inventoried shared Nodes, CSI, CNI, and cloud capacity?
- [ ] Cluster-scoped resources have upgrade/rollback plans and blast-radius analysis?

### 23.2. ResourceQuota and LimitRange

- [ ] Every tenant namespace has hard quotas matching actual needs?
- [ ] CPU/memory request quotas derived from workload measurements rather than guesses?
- [ ] LimitRange `defaultRequest`/`default`/min/max compatible with workloads?
- [ ] Requests fit Java heap/native memory and traffic peaks?
- [ ] Object-count quotas set for Pods/ConfigMaps/Secrets/Services where needed?
- [ ] PVC count and `requests.storage` quotas in place?
- [ ] StorageClass-specific PVC quota keys evaluated for multi-tier storage?
- [ ] `services.loadbalancers` and `services.nodeports` restricted per policy?
- [ ] Quotas/admission guardrails cover needed namespaced CRD resources?
- [ ] HPA `maxReplicas`/Job `parallelism` fit aggregate quotas and capacity?
- [ ] Alerts fire when namespace quota `used/hard` nears caps?
- [ ] Runbook distinguishes quota admission denials from `FailedScheduling`?

### 23.3. Cluster-Wide Scheduling and Capacity

- [ ] Metrics cover Node Capacity, Allocatable, Allocated requests, and usage?
- [ ] Headroom reserved for SLO-critical workloads?
- [ ] `nodeSelector`, taints/tolerations, affinity, and topology spread align with node pools?
- [ ] DaemonSet overhead, `maxPods`, and CNI IP capacity accounted for?
- [ ] Node autoscaler group/pool limits, min/max, and cloud quotas verified?
- [ ] ResourceQuotas are never mistaken for physical tenant node reservations?
- [ ] Tenants cannot create or claim overly high PriorityClasses?
- [ ] Preemption/PDB impacts on availability evaluated?
- [ ] Safeguards prevent a single team from creating huge requests driving surprise bills?
- [ ] Node upgrades/drains and zone-failure runbooks exist?
- [ ] Node pools provide security/network isolation matched to tenant trust levels?

### 23.4. Storage, Networking, and External Infrastructure

- [ ] PVCs use approved StorageClasses with proper encryption, topology, and reclaim policies?
- [ ] Audited orphaned PVs/Volumes/Snapshots and backend costs?
- [ ] Backups/restores tested before deleting PVCs/PVs or changing reclaim policies?
- [ ] RWO/RWOP attach/detach and fencing evaluated for stateful workloads?
- [ ] Policies/quotas applied to VolumeSnapshots if extensions are installed?
- [ ] Baseline NetworkPolicies applied and verified enforced by the CNI?
- [ ] Namespace labels used in NetworkPolicy selectors protected?
- [ ] LoadBalancer/NodePort Services restricted per exposure and cost policies?
- [ ] IngressClass/GatewayClass, Gateway routes, and TLS managed by proper owners?
- [ ] Cloud IAM/firewalls, IP quotas, disk quotas, and LB quotas monitored?
- [ ] Billing attributed by namespace/team without confusing labels with spend caps?

### 23.5. Security Governance and Operations

- [ ] Application identities use namespace-scoped RoleBindings wherever sufficient?
- [ ] No broad ClusterRoleBindings created by mistaking namespace admin roles?
- [ ] `bind`/`escalate`/`impersonate` restricted strictly to authorized principals?
- [ ] Audited Pod/Deployment creation rights and indirect Secret-reading paths?
- [ ] Pod Security Admission / admission policies tailored per tenant?
- [ ] Dedicated namespaces isolate system components needing elevated rights?
- [ ] Cluster-scoped permissions reviewed whenever adding CRDs or controllers?
- [ ] Canaries and recovery paths exist for failing admission webhooks?
- [ ] GitOps serves as source of truth for namespaces and policies?
- [ ] Clear ownership documented when multiple namespaces are impacted simultaneously?
- [ ] Cleanup removes only team-owned objects without force-deleting finalizers?
- [ ] Break-glass access requires approval, timeboxes, auditing, and post-incident state restoration?

## 24. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “A namespace is a small private cluster.” | It separates API/tenancy scope while sharing control plane, nodes, and networking |
| “Creating two namespaces isolates networking.” | Requires NetworkPolicy/CNI and proper network boundaries |
| “ResourceQuota can limit Node count.” | Nodes are cluster-scoped and governed separately |
| “An 8-CPU quota guarantees 8 physical CPUs.” | Quota caps only total declared requests inside the namespace |
| “Namespace quota is also a cloud spending limit.” | Requires provider budgets/quotas and cost controls |
| “LimitRange replaces ResourceQuota.” | LimitRange checks/defaults per object; ResourceQuota sums namespace totals |
| “`requests.cpu` equals live CPU usage.” | Requests are scheduler/accounting reservations; usage comes from runtime metrics |
| “Low `kubectl top` CPU means the scheduler must accept new Pods.” | Requests vs. allocatable and constraints govern scheduling |
| “If quota allows a Pod, it will definitely Run.” | Scheduling, image pulls, storage, and runtime follow admission |
| “When HPA raises replicas, quota increases automatically.” | HPA and ResourceQuota are independent |
| “Node autoscaler launches a Node when a Pod is rejected by quota.” | Rejected Pods never exist to become unschedulable signals |
| “One namespace running out of quota means the cluster is out of CPU.” | Cluster may have spare CPU while that namespace hit its hard cap |
| “Every object under a namespace folder is namespaced.” | Scope is defined by the API resource |
| “`kubectl -n checkout get nodes` puts Nodes in `checkout`.” | Nodes are always cluster-scoped |
| “All resources in the core API group are namespaced.” | Nodes, PVs, and Namespaces are in core yet cluster-scoped |
| “PVCs and PVs both live inside a namespace.” | PVCs are namespaced; PVs are cluster-scoped |
| “PVC quota blocks all snapshot/backend bills.” | Snapshots, storage lifecycles, and provider controls are needed |
| “Deleting a PVC is always safe because the PV remains.” | Reclaim `Delete` can erase backend data |
| “`Retain` PV costs nothing once the PVC is deleted.” | Backend disk can persist and keep billing |
| “`WaitForFirstConsumer` moves Bound disks across zones.” | Guides initial topology binding; never migrates already-Bound volumes |
| “StorageClass is a team's private setting.” | StorageClasses are cluster-scoped |
| “Creating a PVC requires permission to edit StorageClasses.” | Normally requires only PVC rights and selecting an approved class |
| “`VolumeSnapshotClass`/`Content` are namespaced.” | Usually cluster-scoped; `VolumeSnapshot` is namespaced |
| “ConfigMap count quota measures total config bytes.” | Count caps object count, not arbitrary byte sums |
| “A LoadBalancer Service in a namespace creates nothing outside the cluster.” | Can provision cloud LBs/IPs and incur charges |
| “`services.loadbalancers` quota caps the LB bill.” | Only caps accounted Service count |
| “Ingress/HTTPRoute are namespaced, so their classes/controllers are too.” | `IngressClass`/`GatewayClass` are cluster-scoped |
| “If a NetworkPolicy exists, the dataplane enforces it.” | The CNI must support enforcement |
| “NetworkPolicy blocks all `hostNetwork` traffic automatically.” | Host/node traffic has CNI/implementation caveats |
| “ResourceQuota stops users from patching ClusterRoles.” | Cluster-level RBAC/admission controls that |
| “A ClusterRole referenced by a RoleBinding always grants cluster-wide access.” | RoleBinding grants namespaced rights only inside that namespace |
| “A RoleBinding grants `get` on cluster-scoped Nodes.” | Cluster-scoped authorization is required |
| “Adding a narrow RoleBinding revokes a broad ClusterRoleBinding.” | RBAC is additive; revoke the broad binding |
| “Namespace admins should edit ClusterRoleBindings themselves.” | Affects multiple tenants and requires security review |
| “A CRD lives in the operator's namespace.” | CRD definitions are cluster-scoped |
| “All custom resources are cluster-scoped.” | CRD `spec.scope` can be `Namespaced` or `Cluster` |
| “Namespace CRD count quota caps how many Nodes a controller creates.” | Accounts only scoped objects, not downstream infrastructure |
| “Wildcard ClusterRoles don't gain rights when a new CRD is installed.” | Wildcards can match newly added API resources |
| “PriorityClass belongs to a namespace.” | PriorityClass is cluster-scoped; Pods merely reference it |
| “High PriorityClass guarantees a Pod always has capacity.” | Scheduling and physical capacity still impose limits |
| “ResourceQuota can cap cluster-wide Namespace count.” | Namespace objects are cluster-scoped; use provisioning governance |
| “`create namespaces` automatically grants Pod permissions inside new namespaces.” | RBAC evaluates each resource/verb separately |
| “Deleting a namespace only frees quota.” | Deletes all workloads, PVCs, and associated data/lifecycle assets |
| “ResourceQuota protects the cluster from fail-closed webhooks.” | Admission infrastructure is a separate dependency |
| “ResourceQuota restricts a broad ClusterRoleBinding.” | Quota is not an access-control mechanism |
| “Cost-allocation labels prevent overspending.” | Labels support attribution; budgets/quotas/provider policies cap spend |
| “`NodePool`/`NodeClaim` exist on every Kubernetes cluster.” | Depend on autoscaler, provider, and extensions |
| “Cloud quotas and Kubernetes ResourceQuotas are the same thing.” | Different API owners, scopes, and units |
| “Separate namespaces suffice for totally untrusted tenants.” | May require dedicated node pools, clusters, or control planes |
| “Lowering requests is guaranteed to lower bills.” | Can cause contention/OOMs while bills still follow instance uptime |
| “Being denied reading StorageClasses means none exist.” | May simply be RBAC |
| “Raising quota fixes every Pending Pod.” | Distinguish quota admission from scheduler/infrastructure issues |
| “Force-deleting a PV finalizer is safe cleanup.” | Risks data loss and breaks CSI lifecycles |

## 25. Self-Check Questions

1. Which boundaries can namespaces help manage, and which resources do they **not** isolate?
2. Which `kubectl` command checks whether a resource is namespaced or cluster-scoped?
3. Why does a **Node** not belong to the namespace of Pods running on it?
4. Why can one Node host Pods from multiple namespaces?
5. How do ResourceQuota and LimitRange differ in purpose, scope, and accounting?
6. Is a CPU requests quota a physical CPU commitment for that namespace? Why or why not?
7. How do Node Capacity, Allocatable, Requests, Limits, and Usage differ?
8. If the sum of CPU quotas across namespaces exceeds cluster allocatable capacity, what can happen?
9. Why can a quota-admitted Pod still hit `FailedScheduling`?
10. Why is a Pod rejected by ResourceQuota not a normal signal for a Node autoscaler to launch a Node?
11. Beyond namespace ResourceQuotas, what controls are needed to bound cloud node scale-up?
12. How does HPA `maxReplicas` relate to resource quotas and node capacity?
13. How can low CPU usage coexist with Pod Pending `Insufficient cpu`?
14. How do PVCs and PVs differ in namespace scope and lifecycle?
15. In what ways can a StorageClass affect multiple namespaces?
16. Why does `requests.storage` quota not equal a cap on cloud disk bills?
17. How does `reclaimPolicy` `Delete`/`Retain` affect data safety when a PVC is deleted?
18. Does `WaitForFirstConsumer` move an already-Bound PV to another zone?
19. What are the scopes of `VolumeSnapshot`, `VolumeSnapshotContent`, and `VolumeSnapshotClass` when extensions are installed?
20. Do separate namespaces automatically block Pod-to-Pod traffic?
21. Under what condition does NetworkPolicy enforce traffic controls on Pods in a namespace?
22. Why must label names and values used in network selectors be protected?
23. Which cloud resources can a LoadBalancer Service trigger?
24. What does `services.loadbalancers` quota accomplish, and what does it leave uncovered?
25. How do `IngressClass` and `GatewayClass` differ in scope from `Ingress`/`HTTPRoute`?
26. How do Role, RoleBinding, ClusterRole, and ClusterRoleBinding differ?
27. Does a RoleBinding referencing a ClusterRole grant Pod permissions cluster-wide?
28. When does reading Nodes require a ClusterRoleBinding?
29. Why doesn't adding a narrow RoleBinding revoke permissions from a broad ClusterRoleBinding?
30. Which privileges allow an identity to modify or bypass multi-tenant boundaries?
31. Why is **`CustomResourceDefinition`** always cluster-scoped while custom resources can be namespaced?
32. How does API discovery verify custom resource scope?
33. Does an object-count quota on a namespaced CRD limit how many cloud instances its controller provisions?
34. What scope is PriorityClass, and what scheduling fairness risks can it introduce?
35. Does a ResourceQuota `PriorityClass` `scopeSelector` automatically create a PriorityClass object?
36. Does a Namespace object reside inside a parent namespace?
37. Why does `create namespaces` permission require a provisioning workflow and policy bootstrap?
38. Does Kubernetes ResourceQuota stop users from deleting a namespace?
39. Can a broken admission webhook block multiple namespaces even when each namespace has quota remaining?
40. At which layers do cloud IAM, vCPU quotas, and subnet IP limits differ from namespace quotas?
41. Why don't `cost-center` labels cap cloud spend automatically?
42. For hard multi-tenancy, why might namespaces fall short and separate clusters be warranted?
43. In the lab, why should test accounts never create or edit StorageClasses or ClusterRoles?
44. Why is a 500m Pod rejected by a 250m quota even when Nodes have free CPU?
45. Does a passing server-side dry-run prove a Pod will become Ready?
46. If `kubectl get pv` returns Forbidden, what is the accurate conclusion?
47. When a PVC stays Pending while namespace quota has room, which sources should you inspect?
48. If one team deploys many LoadBalancer Services, who else can feel the cost or quota impact?
49. When troubleshooting a suspected cluster-scoped incident, what evidence must you gather before escalating?
50. Before modifying a NodePool, StorageClass, ClusterRoleBinding, or admission policy, how should you evaluate blast radius and rollback?

**Key takeaway:** **Namespaces organize and bound namespaced resources, yet do not partition a cluster into independent infrastructures.** **ResourceQuota** and **LimitRange** apply only to their configured scopes and resource accounting; they **do not limit Nodes, PersistentVolumes, StorageClasses, ClusterRoleBindings, CRDs, PriorityClasses, IngressClasses, NodePools, or cloud budgets**. A namespaced Pod, PVC, or Service can still depend on or trigger shared infrastructure; CPU, storage, or object quotas guarantee neither scheduler capacity, data retention, nor maximum cloud bills. Combine **RBAC/admission, namespace onboarding, NetworkPolicy/CNI, StorageClass/CSI lifecycle management, node pool/autoscaling guardrails, provider IAM/quotas/budgets, and monitoring**. During incidents, distinguish **admission quotas**, **scheduler/Node capacity**, **storage/network/controllers**, and **cluster-scoped privileges** before changing policies, preserving your source of truth and containing blast radius across tenants.
