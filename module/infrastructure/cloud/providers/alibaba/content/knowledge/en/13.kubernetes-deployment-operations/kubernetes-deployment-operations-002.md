# Namespaces, ResourceQuotas, and Environment Isolation on Alibaba Cloud ACK

## 1. Why Is Environment Isolation Needed in Kubernetes?

An online learning platform deployed on **Alibaba Cloud Container Service for Kubernetes (ACK)** has many components: Spring Boot APIs, frontends, video processing workers, report generation jobs, RDS connections, OSS access, and monitoring tools. Engineering teams typically maintain **development, staging, and production** environments; when sharing a single cluster, a load test or spike in Pod creation in staging can compete with production for CPU, memory, IP addresses, and network infrastructure.

Kubernetes solves **part** of this problem with **Namespaces**, **ResourceQuotas**, and **LimitRanges**:

- **Namespace:** Creates a logical name scope for Kubernetes resources by environment, team, or application.
- **ResourceQuota:** Limits the **total declared resources** and object counts that a namespace can consume.
- **LimitRange:** Defines **defaults and bounds** for individual Containers, Pods, or PersistentVolumeClaims within a namespace.

However, these three tools **do not by themselves establish a strong security boundary** between mutually untrusted teams. For critical production environments, you must add **RAM + Kubernetes RBAC, NetworkPolicy, Pod Security Admission, secret controls, node isolation, storage policies, and observability**; when strict isolation is required, use **separate clusters or Alibaba Cloud accounts**.

This lesson belongs to the **Kubernetes Deployment and Operations** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, connecting knowledge of VPC, ECS, RAM, OSS, databases, containers, serverless, and monitoring to building a secure, scalable, and cost-controlled cloud platform.

### 1.1. Learning Objectives

Learners will be able to:

1. Distinguish between **namespace-scoped** and **cluster-scoped resources**, and understand the limits of Namespaces.
2. Choose an isolation strategy for dev/staging/prod using namespaces, node pools, clusters, or accounts.
3. Configure **ResourceQuota** for CPU, memory, Pods, PVCs, storage, Services, and object counts.
4. Use **LimitRange** to set default requests/limits per Container or constrain PVC sizes.
5. Budget for **rolling updates, HPA, and node autoscaling** without mistaking quotas for physical capacity.
6. Configure **RAM and Kubernetes RBAC** so staging teams cannot modify production Deployments.
7. Test **NetworkPolicy** on ACK Terway shared ENI and understand why Namespaces do not block network traffic by default.
8. Build a Spring Boot lab with positive/negative tests, observe quota errors, and attribute costs using ACK Cost Insights.

## 2. What Does a Namespace Actually Do?

### 2.1. Name Scoping and Resource Ownership

A Kubernetes Namespace is a **logical name scope within a cluster**. Resources with identical names are valid when placed in different namespaces:

~~~text
ACK cluster: learning-platform

Namespace: learning-dev
  Deployment/learning-api
  Service/learning-api
  ConfigMap/api-config
  Secret/api-secret

Namespace: learning-staging
  Deployment/learning-api
  Service/learning-api
  ConfigMap/api-config
  Secret/api-secret

Namespace: learning-prod
  Deployment/learning-api
  Service/learning-api
  ConfigMap/api-config
  Secret/api-secret
~~~

Kubernetes does not treat them as three instances of the same Deployment: each object is an independent resource in its own namespace. A Pod in `learning-staging` cannot directly reference the Secret `api-secret` in `learning-prod` using standard secret volume mounts.

**However**, if a staging Pod has network reachability, it can still call a production Service via its full DNS name. A Namespace **does not block network traffic** between Pods on its own.

### 2.2. Namespaced Resources vs. Cluster-Scoped Resources

| Namespaced resource | Cluster-scoped resource |
| --- | --- |
| Pod, Deployment, ReplicaSet, StatefulSet, DaemonSet, Job, CronJob | Node, Namespace |
| Service, Ingress, NetworkPolicy, EndpointSlice | PersistentVolume (PV), StorageClass |
| ConfigMap, Secret, ServiceAccount | ClusterRole, ClusterRoleBinding |
| Role, RoleBinding | CustomResourceDefinition (CRD), PriorityClass |
| ResourceQuota, LimitRange, PersistentVolumeClaim (PVC) | Various system configs and cluster-scoped CRs depending on CRD |

**Note:** Not every Kubernetes object belongs to a namespace. A ResourceQuota in `learning-staging` **does not limit the number of Nodes** or CRDs across the cluster, because those resources live at a different scope.

Namespaces **cannot be nested**: `learning/prod` does not create a sub-namespace inside `learning`. If an organization needs team and environment hierarchies, use **naming conventions, labels, and governance tooling**.

### 2.3. System Namespaces

Kubernetes/ACK clusters include standard namespaces:

- **default:** Where resources land when creation commands omit a namespace (unless the kubeconfig context sets another default).
- **kube-system:** CoreDNS, network plugins, controllers, and system components; do not deploy arbitrary business workloads here.
- **kube-public:** Information intended for public visibility per Kubernetes conventions.
- **kube-node-lease:** Lease objects used for node heartbeat status.

Do not delete or use system namespaces as quota testbeds. In ACK, the console also enforces restrictions and warnings against deleting built-in namespaces.

### 2.4. Names, Labels, Annotations, and DNS

Namespace names should be short, stable, and follow DNS conventions, such as `learning-dev`, `learning-staging`, and `learning-prod`.

Attach governance labels:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning-staging
  labels:
    app.kubernetes.io/part-of: learning-platform
    environment: staging
    team: learning-services
    cost-center: learning
    pod-security.kubernetes.io/enforce: baseline
~~~

The `pod-security.kubernetes.io/enforce` label represents **Pod Security Admission** on clusters where it is enabled; `baseline` is an illustrative example, **not a mandatory level** for every cluster. If production requires `restricted`, audit all manifests and sidecar plugins to avoid blocking legitimate workloads.

Cross-namespace internal DNS:

~~~text
learning-api.learning-staging.svc.cluster.local
learning-api.learning-prod.svc.cluster.local
~~~

From a Pod in `learning-staging`, the short name `learning-api` typically resolves to the Service in the same namespace. To reach another namespace, use the FQDN `learning-api.learning-prod.svc.cluster.local` or an appropriate qualified form. **Knowing the production DNS name does not mean access is authorized or permitted.**

## 3. Three Levels of Environment Isolation

### 3.1. Same Cluster, Different Namespaces

~~~mermaid
flowchart TB
    CLUSTER["Shared ACK cluster<br/>Control plane + node pools"]
    CLUSTER --> DEV["Namespace learning-dev"]
    CLUSTER --> STG["Namespace learning-staging"]
    CLUSTER --> PROD["Namespace learning-prod"]
    DEV -. "Shares cluster resources" .-> PROD
    STG -. "Shares nodes unless pools separated" .-> PROD
    SHARED["VPC / Nodes / CSI / CNI / Cluster-admin"]
    CLUSTER --> SHARED
~~~

**Pros:** Fewer clusters to operate, better node capacity utilization, and lower management overhead; convenient for small organizations or staging environments needing close parity with production.

**Cons:** Shared control plane and system components; CNI/CSI failures, leaked `cluster-admin` credentials, node saturation, or cluster-wide resource exhaustion can impact multiple namespaces. Namespaces only provide **soft multi-tenancy**.

### 3.2. Same Cluster, Different Namespaces and Node Pools

Place staging and production on separate node pools using **node labels, taints/tolerations, and nodeSelector/affinity**:

~~~text
Node pool: pool-staging -> nodes with label workload-tier=staging
Node pool: pool-prod    -> nodes with label workload-tier=production
~~~

Staging Pods are scheduled onto the staging pool; production Pods onto the production pool according to **scheduling constraints enforced by admission/RBAC**.

This reduces CPU/memory contention on the same node, but **does not isolate the control plane, cluster-wide RBAC, CRDs, network plugins, or admin privileges**. A user allowed to edit Pod labels/tolerations could still bypass placement rules unless enforced by policy.

### 3.3. Dedicated Cluster for Production

When production handles sensitive data, compliance requirements, untrusted tenants, or strict uptime SLAs:

~~~mermaid
flowchart LR
    DEV["ACK dev / staging cluster"] -->|"CI/CD promote immutable image"| PIPE["Artifact / Approval Gate"]
    PIPE --> PROD["ACK production cluster"]
    DEV --> VPCA["VPC dev"]
    PROD --> VPCB["VPC production"]
    PROD --> DATA[("Production RDS / OSS")]
    DEV --> TESTDATA[("Test data (synthetic)")]
~~~

A dedicated cluster establishes a stronger boundary for the admin plane and blast radius. You can go further with **separate RAM accounts/Alibaba Cloud accounts**, separate VPCs, dedicated KMS keys, and IAM boundaries.

Trade-off: higher control plane/node/monitoring costs and additional pipeline and infrastructure overhead. However, this is often the right choice when **you cannot risk an experimental operation breaking production**.

### 3.4. Decision Matrix

| Requirement | Namespaces in Same Cluster | Separate Node Pools in Same Cluster | Separate Cluster |
| --- | --- | --- | --- |
| Separate Deployment/Service names | Yes | Yes | Yes |
| ResourceQuota per environment | Yes | Yes | Yes |
| Restrict actions via RBAC | Yes | Yes | Yes, plus cluster boundary |
| Prevent Pod CPU contention on same node | Not by default | Possible if scheduling is enforced | Yes at node infrastructure level |
| Isolate kube-apiserver/CNI/CSI failures | No | No | Higher degree of independence |
| Isolate cluster-admin and CRDs | No | No | Yes |
| Isolate network and data by default | No | No | Requires separate VPC/SG/IAM setup |
| Operations and infrastructure cost | Typically lower | Medium | Typically higher |

**Separating namespaces does not mean environments are secured like separate cloud accounts.** Choose boundaries based on your threat model and SLOs, not just team count.

## 4. ResourceQuota: Limiting Total Resources in a Namespace

### 4.1. Admission Mechanism

**ResourceQuota** is a namespaced Kubernetes API object whose `spec.hard` defines maximum totals. When a request creates or updates a tracked object, the API server and admission controller compare current usage `status.used` against `status.hard`.

If an operation exceeds the quota, Kubernetes typically rejects it with **HTTP 403 Forbidden** and an **exceeded quota** message.

~~~mermaid
flowchart TD
    USER["Developer creates Pod/Service/PVC"] --> API["Kubernetes API server"]
    API --> AUTH{"Allowed by RBAC?"}
    AUTH -->|"No"| FORBID["403 RBAC Forbidden"]
    AUTH -->|"Yes"| ADMISSION["Admission / ResourceQuota"]
    ADMISSION --> CHECK{"Used + Requested <= Hard?"}
    CHECK -->|"No"| QUOTA["403 exceeded quota"]
    CHECK -->|"Yes"| STORE["Persist resource in API"]
    STORE --> SCHED["Scheduler checks Node allocatable"]
    SCHED --> RUN["Pod can run if Node capacity exists"]
~~~

Simplified diagram. The scheduler and quota operate at **two different layers**: ResourceQuota accepting a Pod **does not guarantee the scheduler will find a node**; quotas cap declared totals, not reserve physical capacity.

### 4.2. Common ResourceQuota Keys

| Key in `spec.hard` | What It Counts/Limits | Notes |
| --- | --- | --- |
| `requests.cpu` | Total CPU requests of counted Pods in the namespace | 1 CPU = 1000m |
| `limits.cpu` | Total CPU limits | Limits do not equal actual CPU consumed |
| `requests.memory` | Total memory requests | Can use `Mi`/`Gi` |
| `limits.memory` | Total memory limits | Exceeding runtime memory limit can trigger OOM |
| `pods` | Number of non-terminal Pods counted | Distinct from Deployment declared `replicas` |
| `persistentvolumeclaims` | Number of PVCs | Does not cap cluster-wide PVs |
| `requests.storage` | Total storage capacity requested by PVCs | Does not equal actual backend storage bytes used |
| `services` | Number of Kubernetes Services | Prevents uncontrolled object proliferation |
| `services.loadbalancers` | Number of LoadBalancer Services | Useful for controlling paid cloud load balancers |
| `services.nodeports` | Number of allocated node ports | Note this counts ports, not simply Services |
| `secrets`, `configmaps` | Object counts | Reduces risk of control plane abuse |
| `count/jobs.batch` | Number of Job objects in the namespace | Prevents CronJobs from spawning too many Jobs |
| `count/deployments.apps` | Number of Deployment objects | Useful for multi-tenant platforms |

**ResourceQuota primarily evaluates declared manifest totals**, not real-time per-second CPU/memory utilization like a rate limiter.

### 4.3. ResourceQuota for Staging

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: staging-quota
  namespace: learning-staging
spec:
  hard:
    requests.cpu: "4"
    limits.cpu: "8"
    requests.memory: 8Gi
    limits.memory: 12Gi
    pods: "25"
    persistentvolumeclaims: "6"
    requests.storage: 60Gi
    services: "10"
    services.loadbalancers: "1"
    secrets: "30"
    configmaps: "30"
    count/jobs.batch: "15"
~~~

This example caps counted total CPU requests at **4 vCPU**, CPU limits at **8 vCPU**, memory requests at **8 GiB**, at most **25 counted Pods**, and at most **60 GiB `requests.storage`** for PVCs. These figures are **exercise limits**, not ACK defaults.

They **do not reserve** 4 vCPU or 8 GiB of physical RAM for staging. When staging Pods are not running, other namespaces can use node CPU depending on the scheduler and workloads.

### 4.4. ResourceQuota for Production

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: learning-prod
spec:
  hard:
    requests.cpu: "10"
    limits.cpu: "20"
    requests.memory: 24Gi
    limits.memory: 36Gi
    pods: "60"
    persistentvolumeclaims: "20"
    requests.storage: 200Gi
    services: "20"
    services.loadbalancers: "3"
    secrets: "100"
    configmaps: "100"
    count/jobs.batch: "40"
~~~

Production has higher limits than staging in this example, but **do not assume** a 10 CPU quota means the cluster always has 10 allocatable CPUs available for production. The scheduler still requires physical nodes, matching taints/tolerations, affinity, network IP quotas, and other constraints.

### 4.5. Quota Exceeded Errors Can Surface at the ReplicaSet Level

Suppose a Deployment requests 20 replicas while quota only allows 10 Pods:

1. The API server can still **accept the Deployment object**.
2. The Deployment controller creates a ReplicaSet.
3. The ReplicaSet attempts to create additional Pods.
4. Admission rejects the Pods that exceed quota.
5. The Deployment exists with fewer replicas than desired, showing **FailedCreate** / **exceeded quota** events.

Therefore, `kubectl apply deployment.yaml` succeeding **does not mean all Pods were created**. Check Deployment conditions, ReplicaSet events, ResourceQuota `used`/`hard`, and Pod status.

### 4.6. Lowering Quota Does Not Kill Running Pods

Upstream Kubernetes notes that lowering a quota **does not automatically evict or reclaim** existing resources. For example, if a namespace currently has 6 cores of CPU requests and an operator lowers `requests.cpu` to 4, existing Pods are not necessarily stopped; however, requests to create new Pods or increase requests will be rejected until usage falls within the limit.

**This is not an eviction tool for reclaiming running CPU.** To reduce load or reclaim resources, actively adjust Deployments/Jobs or use other scheduling and operational policies.

### 4.7. Subtle Quota Limitations

- Quotas **do not automatically scale node pools**, create ENIs/Pod IPs, or raise Alibaba Cloud account disk quotas.
- You can apply **multiple ResourceQuotas** in a namespace; new objects must satisfy every applicable quota.
- You can use **scopes** (`BestEffort`, `NotBestEffort`, `Terminating`, `NotTerminating`) or `scopeSelector` as needed. Avoid creating scopes without verifying aggregation/counting rules.
- Certain API extensions and CRDs support `count/<plural>.<group>` quotas depending on API server capabilities; do not assume every aggregated API is natively quota-enforced.
- ResourceQuota does not by default limit **external log volume**, OSS storage, RAM API permissions, or billing for an EIP created outside Kubernetes.

## 5. LimitRange: Setting Bounds per Container/Pod/PVC

### 5.1. Why ResourceQuota Alone Is Not Enough

Suppose staging has a ResourceQuota of `requests.cpu: "4"`. One developer could create a single Pod with `requests.cpu: "4"`, leaving zero CPU request quota for any other Pod. ResourceQuota limits the aggregate, **it does not stop one container from consuming nearly the entire budget**.

**LimitRange** defines per-object constraints:

- **Minimum** and **maximum** CPU/memory for a Container.
- **Default request** and **default limit** when omitted from manifests.
- `maxLimitRequestRatio` if needed.
- Minimum/maximum storage request per PVC where supported.

### 5.2. Staging LimitRange Example

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: staging-default-limits
  namespace: learning-staging
spec:
  limits:
    - type: Container
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "2"
        memory: 4Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 20Gi
~~~

Explanation:

- Containers omitting a CPU request get a default of **250m**.
- Containers omitting a memory request get a default of **256Mi**.
- If limits are omitted, default limits are **1 CPU core** and **1 GiB** memory.
- Container requests/limits must stay within the namespace min/max bounds.
- PVCs must request between **1 GiB and 20 GiB** under this illustrative policy.

If a Spring Boot application actually needs 768Mi request / 1.5Gi limit, the manifest must declare those values explicitly within allowed bounds; defaults are a **safety net**, not a substitute for capacity testing.

### 5.3. Requests vs. Limits

| Attribute | Meaning | Effect |
| --- | --- | --- |
| `requests.cpu` | CPU used by the scheduler to place Pods | Counts toward `requests.cpu` quota; affects scheduling and autoscaling |
| `limits.cpu` | Ceiling on CPU consumption | CPU may be throttled if exceeded |
| `requests.memory` | Memory used by the scheduler to place Pods | Counts toward `requests.memory` quota |
| `limits.memory` | Cgroup memory ceiling | Exceeding the limit can trigger OOMKilled |
| Actual CPU usage | CPU consumed at measurement time | Not recalculated every second by ResourceQuota |
| Actual RAM usage | Memory currently used by the Pod | Can exceed requests, should not exceed limits |

**Quotas and LimitRanges govern declared requests/limits**, whereas the node scheduler and runtime enforce separate runtime goals.

### 5.4. When Are Requests/Limits Mandatory?

Per ACK and Kubernetes documentation, if a namespace has a CPU/memory quota and a Pod manifest omits the required fields, **admission may reject Pod creation** unless a **LimitRange** or equivalent admission mechanism supplies defaults.

To avoid silent Deployment controller failures:

1. Apply LimitRange in the namespace first.
2. Explicitly declare requests/limits for production workloads.
3. Verify total requests and limits fit within ResourceQuota.
4. Inspect the actual post-admission Pod YAML via `kubectl get pod -o yaml`, not just the source manifest.

### 5.5. LimitRange Does Not Modify Running Pods

LimitRange applies during **admission of newly created or validated modified objects**; it does not retroactively rewrite resource specs on already-running containers. Changing LimitRange defaults will not automatically update requests/limits on previously created Pods.

### 5.6. Interaction Trap Between LimitRange and ResourceQuota

Consider a Deployment with 8 replicas, each Pod having one Container using default requests of **250m CPU, 256Mi memory**:

~~~text
8 Pods × 250m CPU = 2000m = 2 CPU requests
8 Pods × 256Mi = 2048Mi = 2Gi memory requests

8 Pods × 1 CPU limit = 8 CPU limits
8 Pods × 1Gi = 8Gi memory limits
~~~

With the example staging quota from Section 4.3, these 8 Pods **hit the CPU limits ceiling**. A 9th Pod with the same defaults will be rejected for exceeding `limits.cpu=8`, even though `requests.cpu=4` still has headroom.

**Lesson:** When setting defaults, calculate both **limits** and **requests**. Avoid setting CPU limits too low for Java APIs when benchmarks show throttling degrades p99 latency.

## 6. Resource Budgeting Across Multiple Environments

### 6.1. A Hypothetical Cluster

Suppose an ACK cluster has **24 vCPU and 64 GiB allocatable memory** after checking actual Node metrics and reserves; this is an example, not a specific ECS instance family specification.

Illustrative budget:

| Group | Total CPU Requests Quota | Memory Requests Quota | Pods Quota |
| --- | ---: | ---: | ---: |
| learning-prod | 10 CPU | 24 GiB | 60 |
| learning-staging | 4 CPU | 8 GiB | 25 |
| learning-dev | 2 CPU | 4 GiB | 20 |
| Remaining headroom across request quotas | 8 CPU | 28 GiB | Design-dependent |

Total CPU requests quota of 16 cores and memory requests quota of 36 GiB **do not pre-lock** 16 cores/36 GiB for those namespaces. These are simply namespace ceilings. Because CPU/memory limits can exceed requests, the cluster still faces **CPU contention, memory pressure, and scale-out constraints**.

Leave headroom for **kube-system**, DaemonSets, rolling updates, logging/monitoring, and a node/zone failure. Many system reservations are already subtracted from Node allocatable or consume requests; avoid **double-counting reserves** when building detailed capacity sheets.

### 6.2. Calculating Application Requests

Suppose one Spring Boot container requires:

~~~text
CPU request:     500m = 0.5 vCPU
Memory request:  768Mi
CPU limit:       1500m = 1.5 vCPU
Memory limit:    1536Mi = 1.5Gi
Replicas:        4

Total declared requests:
  CPU = 4 × 0.5 = 2 vCPU
  RAM = 4 × 768Mi = 3072Mi = 3Gi

Total declared limits:
  CPU = 4 × 1.5 = 6 vCPU
  RAM = 4 × 1536Mi = 6144Mi = 6Gi
~~~

This is a **declared budget**, not a claim that the app continuously consumes 2 vCPU / 3 GiB. Tune requests using load tests, metrics, GC/heap behavior, and SLO targets.

### 6.3. Rolling Updates Need Quota Headroom for New Pods

With a Deployment of `replicas: 4` and `maxSurge: 25%`, Kubernetes can create **up to 1 additional Pod** during an update before terminating old Pods per strategy.

Surge calculation for the application above:

~~~text
5 Pods:
  requests.cpu = 5 × 0.5 = 2.5 CPU
  requests.memory = 5 × 768Mi = 3840Mi = 3.75Gi
  limits.cpu = 5 × 1.5 = 7.5 CPU
  limits.memory = 5 × 1536Mi = 7680Mi = 7.5Gi
~~~

If production quota is sized tightly for exactly four Pods, rollouts can **stall** because the surge Pod is rejected or the scheduler lacks capacity. Reserve quota and node capacity for `maxSurge`, `maxUnavailable`, other Deployments, and batch jobs.

### 6.4. HPA Cannot Scale Out If Quota Is Exhausted

**Horizontal Pod Autoscaler (HPA)** adjusts replica counts based on metrics. However, HPA neither raises ResourceQuota nor adds physical CPU.

For example, `learning-api` has 4 replicas, HPA max 8, and each Pod requests 500m CPU:

~~~text
Minimum declared CPU requests for 4 Pods = 2 CPU.
Maximum declared CPU requests for 8 Pods = 4 CPU.
During rollout / surge, needs extra Pod quota and requests headroom.
~~~

If other workloads have nearly exhausted the namespace CPU quota, the extra replicas requested by HPA **cannot be created**, even if HPA reports an increased `desiredReplicas`. Inspect HPA, ReplicaSet events, and quotas.

### 6.5. Node Autoscaling Remains a Separate Layer

Even when ResourceQuota has remaining headroom, Pods can stay Pending due to:

- Nodes lacking allocatable CPU/memory.
- Node taints/tolerations, node affinity, or zone constraints.
- Exhausted Pod IPs/vSwitch IPs/ENIs when using Terway.
- Volume node affinity / PVCs failing to bind in a zone.
- Auto Scaling / node pool quotas or ECS instance family stock exhaustion.
- Overly strict Deployment topology spread constraints.

ResourceQuota acts like a **tenant budget**, whereas node pools and cluster autoscaling govern **physical compute capacity**. Both must work together rather than substitute for one another.

## 7. RBAC and RAM: Preventing Staging Teams from Modifying Production

### 7.1. ACK Uses Two Distinct Permission Layers

ACK uses both **Alibaba Cloud Resource Access Management (RAM)** and **Kubernetes Role-Based Access Control (RBAC)**:

- **RAM:** Who can call cloud APIs to manage ACK/ECS/VPC, create clusters, scale node pools, and access cloud services.
- **Kubernetes RBAC:** Who can `get/list/watch/create/update/patch/delete` Deployments, Pods, Services, Secrets, Namespaces, and ResourceQuotas in the Kubernetes API.

Per ACK documentation, RAM users/roles must be granted appropriate permissions at both the **cloud API layer** and the **cluster Kubernetes RBAC layer** for intended operations. Never confuse a role that can view an ACK cluster with permission to edit every Deployment inside it.

### 7.2. Namespaced Role and RoleBinding

Example granting a staging deployment team read and update access on Deployments in `learning-staging`, without access to Secrets or quotas:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: staging-deployer
  namespace: learning-staging
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: staging-deployer-binding
  namespace: learning-staging
subjects:
  - kind: Group
    name: learning-staging-deployers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: staging-deployer
  apiGroup: rbac.authorization.k8s.io
~~~

This is a **Kubernetes RBAC example**; it does not automatically create a RAM group or map user groups in ACK. When managing RAM users/roles through the ACK console, ACK provides its own **custom ClusterRoles and authorization UI**; verify how identities are authenticated and bound in the target cluster.

A RoleBinding in one namespace grants the listed permissions only in that namespace, not in others. However, if a user receives **cluster-admin** through another binding, restrictions in this RoleBinding will not revoke that broader access.

### 7.3. Protecting ResourceQuota from Being Relaxed

If developers can `update` or `delete` their own namespace's ResourceQuota, the quota is no longer a reliable guardrail. Separate roles:

- **Platform admin:** Creates/modifies namespaces, quotas, LimitRanges, and policies.
- **Application deployer:** Deploys approved Deployments/Services/ConfigMaps; cannot modify quotas.
- **Read-only auditor:** Reads resources, policies, and events.
- **CI/CD identity:** Only patches/updates workloads in designated namespaces and scopes.

Consider admission policies/GitOps to prevent out-of-band changes. Also restrict permissions to create Pods with **hostPath, privileged, hostNetwork, or service account tokens** in multi-tenant setups; quotas alone do not prevent privilege escalation.

### 7.4. Checking Permissions with kubectl

From an **already-issued** kubeconfig/identity:

~~~bash
# Check permissions in the target namespace.
kubectl auth can-i get deployments -n learning-staging
kubectl auth can-i patch deployments -n learning-staging

# Expected "no" for an identity scoped only to staging:
kubectl auth can-i patch deployments -n learning-prod
kubectl auth can-i delete resourcequotas -n learning-staging
~~~

Do not rely solely on `kubectl auth can-i --as=...` when testing without impersonation rights; for real verification, test using the **actual staging principal** and verify results from an authoritative source.

### 7.5. ServiceAccount and Workload Identity

Pods use a **Kubernetes ServiceAccount** to interact with the Kubernetes API, which **does not automatically act as a RAM role** authorized to read OSS or Secrets Manager.

On ACK, if an application needs Alibaba Cloud APIs, use **supported workload identity/RAM mechanisms** (such as RRSA with appropriate conditions) scoped to specific buckets/prefixes. Never embed administrative cloud AccessKeys in Secrets across every namespace.

If a service does not need to call the Kubernetes API, consider:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

This field belongs in the **Pod spec**. Do not add it to Pods that require API tokens or token-based workload identity without verifying dependencies, as doing so can break legitimate access.

## 8. NetworkPolicy and Traffic Isolation Between Namespaces

### 8.1. Namespaces Do Not Block Network Traffic

A Pod can resolve and call:

~~~text
learning-api.learning-prod.svc.cluster.local
~~~

from the staging namespace unless blocking policies and network controls exist. Therefore, never treat merely changing namespaces as security isolation for production databases or APIs.

### 8.2. ACK Requirements: Terway vs. Flannel

According to Alibaba Cloud ACK guidance updated in 2026, **Kubernetes NetworkPolicy** can be enforced when using **Terway in shared ENI mode with NetworkPolicy support enabled** on compatible versions/node pools. **Flannel** on ACK does not enforce Kubernetes NetworkPolicy; a NetworkPolicy YAML may be accepted by the API server without actually blocking traffic.

Verify the CNI plugin, mode, version, and perform a **negative test** before claiming staging is network-isolated from production.

### 8.3. Default Deny in the Production Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: learning-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

On a dataplane that **enforces NetworkPolicy**, this policy isolates all Pods in `learning-prod` for both ingress and egress except for flows explicitly permitted by other policies.

**Do not deploy this as-is in production** without allow rules for CoreDNS, ingress/load balancer health checks, RDS, OSS, telemetry, and required dependencies, or the application may lose all connectivity.

### 8.4. Allowing DNS from Production Pods

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: learning-prod
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Verify CoreDNS labels and how the service dataplane handles DNS** in your actual cluster; not all add-ons keep identical labels. DNS may traverse a ClusterIP Service, so test policies using `nslookup` and real connections.

### 8.5. Restricting Ingress by Namespace and Pod

For example, frontend in `learning-prod` has label `app=learning-web`, and backend has label `app=learning-api`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-only-web
  namespace: learning-prod
spec:
  podSelector:
    matchLabels:
      app: learning-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: learning-web
      ports:
        - protocol: TCP
          port: 8080
~~~

This policy allows the frontend in the same namespace to call port 8080. Combined with default deny, traffic from elsewhere is allowed only if another NetworkPolicy permits it. **NetworkPolicy allow rules are additive (union)**; standard NetworkPolicy has no explicit Deny rule.

If ingress arrives via an ALB/Ingress controller, permit the **actual source** along the network path, health checks, and ports—not only frontend Pods. Never add `0.0.0.0/0` as a quick fix without proper analysis.

## 9. Secrets, Storage, and Data Across Environments

### 9.1. Per-Namespace Secrets Do Not Equal Complete Secrecy

Kubernetes Secrets are namespace-scoped for standard API references, but:

- Users with `get` permission on Secrets in a namespace can read Secret data via the Kubernetes API.
- A privileged Pod or node/cluster-admin identity can bypass namespace boundaries.
- Base64-encoded Secrets in manifests **are not securely encrypted**.
- Use cluster encryption at rest, external secret management, or KMS/Secrets Manager integration per requirements.

Never reuse production Secrets in staging; test environments should use **synthetic data**. On Alibaba Cloud, evaluate KMS and Secrets Manager as part of your governance strategy.

### 9.2. PVC, PV, and StorageClass

- **PVCs** are namespaced; ResourceQuota can limit PVC count and total **requests.storage**.
- **PVs** and **StorageClasses** are cluster-scoped; a namespace quota does not stop an admin from creating PVs or StorageClasses.
- With ACK CSI, PVCs may map to **cloud disks or NAS** depending on the StorageClass, incurring cloud charges beyond CPU/memory.
- A PVC quota does not replace **snapshot/backup retention**, encryption, storage class access controls, or storage billing.

For example, `requests.storage: 60Gi` caps total requested PVC capacity checked by the API, **not actual bytes written by users to OSS**.

### 9.3. Environments Must Separate Data and Credentials

| Component | Staging | Production |
| --- | --- | --- |
| RDS | Staging DB / synthetic test data | Dedicated production DB |
| OSS | Test bucket/prefix, restricted permissions | Production bucket/prefix, strict policy |
| RAM/workload identity | Staging permissions only | Production permissions only |
| Ingress/DNS | `staging.example.com` | `app.example.com` |
| KMS/secret store | Staging keys and secrets per policy | Production keys and secrets per policy |
| Logs/traces | Data masking and shorter retention where sensible | Retention/compliance per business policy |
| Backup | Test restores with synthetic data | Formal RPO/RTO and restore drills |

**Different namespaces sharing the same database password** represent weak isolation. If both environments share an IAM role or bucket key, a bug in staging can impact production.

## 10. Hands-On Lab: Separating Staging and Production for Spring Boot

### 10.1. Architecture Goals

This lab uses an authorized **test ACK managed cluster** with appropriate node capacity. Do not touch real production environments.

~~~mermaid
flowchart TB
    DEV["CI/CD and developers"] --> STG["learning-staging Namespace"]
    RELEASE["Release approver"] --> PROD["learning-prod Namespace"]
    STG --> STGPOD["Spring Boot Deployment + Service"]
    PROD --> PRODPOD["Spring Boot Deployment + Service"]
    STG --> STGQUOTA["ResourceQuota + LimitRange"]
    PROD --> PRODQUOTA["ResourceQuota + LimitRange"]
    RBAC["RAM + Kubernetes RBAC"] -. "Authorization" .-> STG
    RBAC -. "Authorization" .-> PROD
    NET["NetworkPolicy / SG / VPC"] -. "Traffic isolation" .-> STG
    NET -. "Traffic isolation" .-> PROD
    PRODPOD --> PRDDB[("RDS / OSS prod")]
    STGPOD --> TESTDB[("RDS / OSS test")]
    OBS["Cost Insights + CloudMonitor"] -. "Observability" .-> STG
    OBS -. "Observability" .-> PROD
~~~

To stay focused on quotas, the application uses a **demo Spring Boot image** without personal data. For real production, use a separate cluster if the threat model demands it.

### 10.2. Step 1 — Create Namespaces

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning-staging
  labels:
    app.kubernetes.io/part-of: learning-platform
    environment: staging
    team: learning-services
    cost-center: learning
---
apiVersion: v1
kind: Namespace
metadata:
  name: learning-prod
  labels:
    app.kubernetes.io/part-of: learning-platform
    environment: production
    team: learning-services
    cost-center: learning
~~~

Save this content in a manifest inside **your own lab repository** when practicing; do not create files outside the current documentation scope. Use explicit namespace flags to avoid deploying to the wrong place:

~~~bash
kubectl apply -f namespaces.yaml
kubectl get namespaces --show-labels
kubectl config current-context
~~~

**Never accidentally set the production context as default.** Always verify the active cluster/context before write operations.

### 10.3. Step 2 — Apply ResourceQuota and LimitRange

Apply the two manifests from Sections **4.3** and **5.2** to `learning-staging`, and the manifest from **4.4** to `learning-prod`. Production should also have its own LimitRange calculated from real application load tests rather than blindly copied from staging.

~~~bash
kubectl apply -f staging-quota.yaml
kubectl apply -f staging-limit-range.yaml
kubectl apply -f prod-quota.yaml

kubectl get resourcequota -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging

kubectl get limitrange -n learning-staging
kubectl describe limitrange staging-default-limits -n learning-staging
~~~

The filenames in these commands are **suggested lab names**, not pre-existing files. Save the corresponding YAML blocks when running the lab.

### 10.4. Step 3 — Deploy the Spring Boot Deployment

Example deployment in **staging** with two replicas; the image is a placeholder to be replaced by a team-owned artifact:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-api
  namespace: learning-staging
  labels:
    app: learning-api
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: learning-api
  template:
    metadata:
      labels:
        app: learning-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: learning-api
          image: registry.example.com/learning/api:1.0.0
          ports:
            - name: http
              containerPort: 8080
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
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 30
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: learning-api
  namespace: learning-staging
spec:
  type: ClusterIP
  selector:
    app: learning-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Notes:**

- This is a **teaching example**; replace the placeholder image and verify Registry credentials, ServiceAccount, network policy, TLS, and security settings.
- Spring Boot Actuator health paths must be enabled for your version; sensitive endpoints must not be exposed publicly.
- `automountServiceAccountToken: false` is appropriate only if this workload does not need a Kubernetes API token or token-based workload identity.
- Under `restricted` Pod Security Admission, add an appropriate `securityContext` and ensure the image supports non-root/container policies.
- Staging quota footprint for these two Pods: `requests.cpu` **500m**, `requests.memory` **1 GiB**, `limits.cpu` **2 cores**, `limits.memory` **2 GiB**.

### 10.5. Step 4 — Verify the Rollout

~~~bash
kubectl apply -f learning-api-staging.yaml
kubectl rollout status deployment/learning-api -n learning-staging
kubectl get deployments,pods,svc -n learning-staging
kubectl describe deployment learning-api -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging
~~~

If the placeholder image was not replaced, the Deployment may enter **ImagePullBackOff**; that is an image error, **not a ResourceQuota error**. To validate the lab, use an image your team actually has permission to pull.

### 10.6. Step 5 — Test Within Quota and Exceeding Quota

In the lab environment, scale replicas within quota:

~~~bash
# Two initial Pods -> expect four Pods if quota and node capacity allow.
kubectl scale deployment learning-api -n learning-staging --replicas=4
kubectl rollout status deployment/learning-api -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging
~~~

Next, create a separate **test Deployment** with **5 replicas**, each Pod requesting **1 vCPU** and limiting **1 vCPU**, memory request 512Mi, limit 1Gi. With staging quota `requests.cpu = 4`, all 5 Pods of that workload cannot be admitted unless other resources are deleted or the quota is raised; this test demonstrates the aggregate cap.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: quota-probe
  namespace: learning-staging
spec:
  replicas: 5
  selector:
    matchLabels:
      app: quota-probe
  template:
    metadata:
      labels:
        app: quota-probe
    spec:
      containers:
        - name: probe
          image: registry.example.com/learning/api:1.0.0
          resources:
            requests:
              cpu: "1"
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Before testing, you can scale `learning-api` back to 2 replicas for repeatability. Note that **staging LimitRange max CPU is 2**, so each probe container using 1 CPU **does not violate LimitRange**; the error must come from aggregate `requests.cpu` or `limits.cpu` in ResourceQuota.

Inspect:

~~~bash
kubectl apply -f quota-probe.yaml
kubectl get deployment quota-probe -n learning-staging
kubectl describe deployment quota-probe -n learning-staging
kubectl get replicasets -n learning-staging
kubectl describe replicaset -n learning-staging <replicaset-name>
kubectl describe resourcequota staging-quota -n learning-staging
kubectl get events -n learning-staging --sort-by=.lastTimestamp
~~~

**Expected:** The Deployment object is created, but some Pods are rejected with `exceeded quota`. Do not wait indefinitely on `kubectl rollout status` when intentionally exceeding quota; inspect events and record the results.

### 10.7. Step 6 — Test LimitRange

Run two separate tests:

1. Create a valid Pod **without declaring resource requests/limits**: after admission, inspect the actual Pod spec to confirm default values were injected; if the namespace is already near quota, the test may be rejected by quota before creation.
2. Create a Pod with a **CPU request or limit above the 2 CPU/Container max**, e.g., a 4 CPU limit: it should be rejected by LimitRange if supported/enabled.

You do not need real student workloads to test bounds; use test images, synthetic data, and authorized environments.

### 10.8. Step 7 — Test Staging/Prod Authorization

- Using an identity granted **staging deploy** rights, run `kubectl auth can-i patch deployments -n learning-staging`: expected result is **yes**.
- With the same identity, try `kubectl auth can-i patch deployments -n learning-prod`: expected **no**.
- Check `delete resourcequotas -n learning-staging`: expected **no**.
- Verify access from a staging Pod to the production API via **NetworkPolicy** and application authentication; on a properly enabled Terway dataplane, staging sources outside allow rules must be blocked.

Never attempt to edit or delete a production Deployment to "test permissions"; use `can-i` and safe negative tests.

### 10.9. Step 8 — Collect Evidence and Clean Up

~~~bash
kubectl get resourcequota,limitrange -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging
kubectl get pods -n learning-staging -o wide
kubectl get events -n learning-staging --sort-by=.lastTimestamp
~~~

Record in your report: quota `Hard` / `Used`, Running/FailedCreate Pod counts, error causes, resources assigned per Pod, RBAC results, network policy logs, and cost estimates.

After the lab ends, delete **only the test resources you created** following standard procedures and the right kubecontext; never delete production or system namespaces.

## 11. Operating Quotas with HPA, CronJobs, and Rolling Updates

### 11.1. HPA and Quotas

Example HPA for staging:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: learning-api
  namespace: learning-staging
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: learning-api
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

HPA needs a working metrics source; when using CPU utilization, containers must define **CPU requests** to compute the ratio. For instance, staging quota `limits.cpu=8` can allow six application Pods if other workloads do not exceed limits, but the quota must still reserve headroom for rollout surge and other Pods.

Inspect:

~~~bash
kubectl get hpa -n learning-staging
kubectl describe hpa learning-api -n learning-staging
kubectl describe quota staging-quota -n learning-staging
kubectl get events -n learning-staging --sort-by=.lastTimestamp
~~~

If `kubectl get hpa` shows high desired replicas while the Deployment has fewer Pods, check **ReplicaSet/Quota** instead of merely adjusting HPA thresholds.

### 11.2. CronJobs Spawning Many Jobs

A CronJob scheduled every minute whose job runs for 10 minutes can accumulate overlapping Job/Pod objects. Combine:

- `concurrencyPolicy: Forbid` or an appropriate policy to prevent overlap.
- `successfulJobsHistoryLimit` / `failedJobsHistoryLimit` and TTL controller where supported.
- `activeDeadlineSeconds` for jobs with a clear time bound.
- `count/jobs.batch` and `pods` quotas to prevent exhausting namespace resources.
- Alerts on backlogs or failed jobs.

If Job/Pod quotas are too tight, urgent event-handling jobs may also be rejected. Quotas must include **burst capacity estimates** and appropriate priorities.

### 11.3. Quotas Blocking Rollouts

When `maxSurge: 1` and quota is already full, a new Deployment revision cannot create the surge Pod. Options:

1. Adjust Pod counts or other workloads to free quota.
2. Increase quota **with approval** after verifying node capacity and budget.
3. Adjust rollout strategy if the availability trade-off is acceptable.
4. Use a new environment/cluster for blue-green if zero downtime is required and production quota is tight.
5. Do not lower `maxUnavailable` or raise `maxSurge` without recalculating quota.

### 11.4. When Quota Is Lowered Below `Used`

Quotas do not immediately terminate existing Pods. If `Used > Hard` after an operator lowers a quota, existing resources can remain running, while new admissions are blocked. Schedule workload reductions or raise the quota to match real capacity rather than assuming the quota engine is "broken."

## 12. Troubleshooting Namespaces and ResourceQuotas

### 12.1. Symptom Matrix

| Symptom | Possible Cause | Inspection |
| --- | --- | --- |
| `Error from server (Forbidden)` on apply | RBAC or ResourceQuota | Read message: `cannot create resource` vs. `exceeded quota` |
| Deployment created, fewer Pods than replicas | ReplicaSet denied by quota, scheduler lacks capacity, image pull | `describe deployment/rs`, events |
| `exceeded quota: staging-quota` | `Used + Requested` exceeds `Hard` | `kubectl describe quota` |
| `must specify limits/requests` | CPU/memory quota requires values, missing LimitRange defaults | Pod resources, LimitRange |
| `maximum cpu usage per Container` | LimitRange max exceeded | `describe limitrange`, resource specs |
| Pod Pending despite remaining quota | Node lacks CPU/RAM, taints, affinity, Pod IP, PVC | `kubectl describe pod`, scheduler events |
| HPA wants to scale up but no new Pods appear | Quota lacks headroom or nodes lack capacity | HPA + ReplicaSet + quotas |
| Spring Boot OOMKilled | Memory limit too low or high heap/native memory | Pod `LastState`, memory usage, JVM |
| Low CPU request, rising p99 | CPU throttling/undersizing/downstream bottleneck | Throttling metrics, load tests, tracing |
| Staging can call production despite separate namespace | Missing or unenforced NetworkPolicy | CNI mode, policies, source tests |
| NetworkPolicy applied but does not block | ACK Flannel/unsupported Terway mode, wrong selectors | CNI, Terway support, logs |
| Dev can view production Secrets | Overly broad RBAC, privileged workload, `cluster-admin` | RoleBindings/ClusterRoleBindings and service accounts |
| Namespace stuck in `Terminating` | Object finalizers/CSI/API service errors | Objects/finalizers; avoid reckless force-delete |
| Cost Insights namespace cost is unexpectedly 0 | Cost Insights disabled, missing CPU requests, data sync lag | Cost Suite config, CPU requests, billing window |
| Storage quota available but PVC Pending | StorageClass/zone/disk quota/KMS or CSI error | PVC events, StorageClass, cloud quota |
| Lowering quota does not reduce cloud bill | ECS nodes are still running | Node pools, billing, autoscaler, and utilization |

### 12.2. Layered Troubleshooting Workflow

1. Confirm **kubecontext, namespace, object kind/name, timestamp**, and the active principal.
2. On `Forbidden`, distinguish **RBAC denial** from **quota admission denial** via the error message.
3. Inspect `kubectl describe resourcequota` and `limitrange`; compare `Hard`/`Used` against manifest requests/limits.
4. For Deployments, check **ReplicaSet events** for `FailedCreate`; do not check Deployment status alone.
5. If a Pod exists and is Pending, investigate **scheduler/Node/ENI/PVC**.
6. If a Pod is Running but the API errors out, inspect readiness, Service endpoints, NetworkPolicy, SGs, RDS/OSS IAM, and Spring Boot logs.
7. Change **one variable at a time** in a test environment and re-measure HPA/rollout/latency/cost.
8. Document the root cause and update manifests/GitOps policies to prevent recurrence.

### 12.3. Safe Inspection Commands

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl get resourcequota,limitrange -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging
kubectl describe limitrange staging-default-limits -n learning-staging
kubectl get deployments,replicasets,pods,hpa -n learning-staging
kubectl get events -n learning-staging --sort-by=.lastTimestamp
kubectl auth can-i patch deployments -n learning-prod
~~~

Never run `kubectl delete namespace` to fix a quota issue, as it deletes all namespaced resources and can cause data loss.

## 13. Observability, FinOps, and Namespace Cost in ACK

### 13.1. ResourceQuota Is Not Your Bill

ResourceQuota caps **resource counts and declared requests/limits**. It does not equate to:

- Actual billed CPU-seconds.
- Monthly ECS node pool charges.
- ALB/SLB, NAS/cloud disk, OSS, NAT, EIP, data transfer, or log fees.
- Automatic cost reductions when a namespace uses less CPU if ECS nodes remain running.

You can have a high quota with low cost when idle, or a low quota with high cloud cost because node pools stay provisioned or PVCs/LBs exist.

### 13.2. ACK Cost Insights

Alibaba Cloud ACK offers **Cost Insights** for breakdown by **cluster, namespace, node pool, and application** when supported and enabled. Per documentation updated **October 13, 2026**, the tool allocates Pod costs using models based on **CPU requests, memory requests, or combined weights**, factoring in the pricing of the node hosting each Pod.

Example:

~~~text
Namespace learning-prod:
  Estimated Pod cost = sum(estimated allocated cost of Pods in namespace)

Allocated cost of a Pod (conceptual):
  (Pod resource request / Node capacity) × Node cost
~~~

This is an **estimation model**. Alibaba Cloud notes that namespace costs are derived from list/original billing prices or allocation formulas and **do not necessarily match the final invoice** due to discounts, savings plans, coupons, and sync timing.

Notably, per ACK documentation, **Pods without a configured CPU Resource Request may be excluded from namespace cost statistics in the default model**. Thus, **LimitRange and explicit requests** improve both scheduling/quotas and FinOps attribution accuracy.

### 13.3. Recommended Dashboards and Alerts

| Metric | Meaning |
| --- | --- |
| `ResourceQuota used/hard` by key | Remaining headroom for new objects |
| Admission rejected / `FailedCreate` events | Signs of quota or policy blocking rollouts |
| HPA desired/current replicas | Replica demand vs. actual outcome |
| Pod Pending/Unschedulable | Node resource or scheduling constraints unmet |
| Namespace CPU/memory requests vs. usage | Assessing over/under-provisioning |
| CPU throttling, OOMKilled | Misconfigured requests/limits |
| PVC requested capacity | Risk of rising cloud disk/NAS costs |
| LoadBalancer services count | Preventing unplanned LB sprawl |
| Namespace/node pool cost estimation | Chargeback/showback and optimization |
| 5xx, p95/p99, queue lag | Business outcome; avoid optimizing quotas into an outage |

Alerts about quotas nearing limits should not trigger blind automatic increases: enforce **budgets, cluster capacity checks, and approval workflows**.

### 13.4. Procedure for Changing Production Quotas

ACK guidance recommends adjusting quotas during **off-peak hours**, reviewing current usage first, leaving headroom for **HPA scale-out**, and monitoring the cluster for **at least 30 minutes** afterward.

Runbook:

1. Record `Used`/`Hard`, resource owners, and justification for change.
2. Estimate maximum Pods (HPA + rollouts + jobs).
3. Cross-check Node allocatable, Pod IP/vSwitch/ENI, PVC/disk quotas, and costs.
4. Assess cross-environment impact and single-node/zone HA.
5. Review and approve changes in GitOps/IaC.
6. Apply during an appropriate maintenance window.
7. Monitor for 30 minutes or longer across workload/scaling cycles.
8. Roll back or adjust if `FailedCreate`, p99 degradation, or unexpected cost spikes appear.

## 14. When Static ResourceQuotas Are Not Enough: Capacity Scheduling

### 14.1. The Fragmented Quota Problem

A staging namespace has `requests.cpu = 4` but only uses 0.5 CPU; production needs 3 extra CPUs during a spike, yet production's quota is full. Cluster compute may be idle, but production is blocked by its own namespace ceiling.

**Standard ResourceQuota** is a **hard per-namespace cap**; it cannot automatically lend "unused quota" from staging to production. Conversely, raising caps across all namespaces risks multiple teams simultaneously creating workloads that exceed physical capacity.

### 14.2. ElasticQuotaTree on Alibaba Cloud

Alibaba Cloud ACK offers **capacity scheduling / ElasticQuotaTree** on supported clusters and add-ons, enabling hierarchical team quota trees and controlled sharing of idle capacity.

Concepts:

- **Quota hierarchy:** Organization → team → namespace group quotas.
- **Minimum/guarantee and maximum:** Defines guaranteed baselines and elastic ceilings.
- **Borrow unused capacity:** Uses another team's idle capacity and reclaims it per policy when needed.
- **Scheduler integration:** Dynamic capacity allocation rules rather than fixed hard caps alone.

Per Alibaba Cloud documentation (June 17, 2026), some use cases require **ACK Managed Pro** and components such as **ack-koordinator/ack-scheduler** under supported conditions.

**Do not treat ElasticQuotaTree as an alias for standard ResourceQuota**: it is an advanced scheduling feature with its own CRDs, controllers, version requirements, and operational overhead. For smaller setups, start with simple ResourceQuota + LimitRange and measure real needs first.

## 15. Promoting and Cleaning Up Environments

### 15.1. A Namespace Is Not an In-Place "Tag"

Most Kubernetes namespaced resources bind their namespace immutably in metadata; you cannot edit `metadata.namespace` on an existing staging Deployment to turn it into prod in place.

Promotion workflow should:

1. Build an **immutable container image** with a verifiable tag/digest.
2. Maintain separate manifests/Kustomize overlays/Helm values per environment.
3. Deploy the same image digest to staging, verifying SLOs and migrations.
4. After approval, deploy the production manifest to the production namespace/cluster.
5. Manage backward-compatible database migrations, secrets, and environment-specific endpoints.
6. Maintain image rollback and data recovery plans.

**Never copy production Secrets or RDS credentials directly into staging.** If near-real data is required, use masking techniques and appropriate access controls.

### 15.2. Deleting a Namespace Is Destructive

Deleting a namespace triggers deletion of all namespaced resources inside it, including Deployments, Pods, Secrets, PVCs, and more. For PVCs, the impact on **PVs/cloud disks** depends on reclaim policies and CSI and can result in data loss.

Never run `kubectl delete namespace learning-prod` casually for cleanup. In labs, delete individual test workloads/quotas, verify targets and ownership. If a namespace gets stuck in `Terminating`, investigate finalizers/CSI rather than force-removing finalizers without understanding the consequences.

### 15.3. Standardizing with GitOps and Policy

- Version-control namespaces, quotas, LimitRanges, RBAC, and NetworkPolicies.
- Pipelines deploy only to designated clusters/namespaces via least-privilege service accounts.
- Pull requests modifying quotas require capacity, SLO, and cost review.
- Admission/policy engines block privileged Pods, invalid namespaces, non-compliant images, or unprotected secrets.
- Track dashboards by team/environment labels, ACK Cost Insights, and cluster audit logs.
- Never apply manual console/CLI "quick fixes" without syncing back to the GitOps source.

## 16. Common Misconceptions

**"Namespaces completely isolate production."** False. They primarily separate resource names and API permissions by scope; the cluster, nodes, CNI, CSI, and network may still be shared.

**"ResourceQuota reserves 4 CPUs exclusively for staging."** False. It is an upper request limit, not reserved physical compute.

**"With ResourceQuota, LimitRange is unnecessary."** False. A single container could consume nearly the entire quota, and omitting default requests/limits can trigger admission rejections.

**"ResourceQuota tracks real-time CPU from Prometheus."** False. Quotas sum declared resource requests/limits and object counts per API semantics, not per-second usage metrics.

**"Lowering a quota automatically deletes excess Pods."** False. Kubernetes does not automatically evict existing resources solely because `Hard` was lowered.

**"Deployment apply succeeded means all replicas are running."** False. The ReplicaSet may fail to create Pods due to quota limits.

**"HPA automatically expands quota when needed."** False. HPA updates desired replicas, which remain subject to namespace quotas and cluster/node capacity.

**"LimitRange immediately updates old Pods."** False. Admission defaults/bounds do not retroactively modify previously created Pods.

**"CPU request 250m means a Pod can never use more than 250m."** False. Request guides scheduling; limit sets the cgroup ceiling.

**"Doubling CPU limit relative to request always makes an API faster."** Not necessarily. JVM GC, CPU throttling, RDS, and concurrency must be benchmarked.

**"NetworkPolicy takes effect just because `kubectl apply` succeeded."** False. The CNI must enforce it—especially verify Terway shared ENI mode on ACK.

**"One namespace can freely use Secrets from another if it knows the name."** False for standard references; however, overly broad Kubernetes/node privileges can bypass isolation.

**"PVC quota limits total bytes stored in OSS."** False. PVCs and OSS are completely different resource types.

**"Namespace cost in Cost Insights matches the exact Alibaba Cloud bill."** False. It is an allocation and estimation model that differs due to discounts, nodes, requests, and data sync timing.

**"A namespace can be renamed like a folder."** Kubernetes does not support renaming Namespaces in place; recreate and redeploy resources via standard workflows.

## 17. Deployment Checklist and Review Questions

### 17.1. Pre-Production Checklist

- [ ] Defined dev/staging/prod boundaries matching the threat model: namespace, node pool, cluster, or account.
- [ ] Namespaces follow naming conventions with environment/team/cost labels and owners.
- [ ] `default` and `kube-system` are not used for new business applications.
- [ ] ResourceQuota caps CPU/memory requests/limits and Pod counts based on capacity testing.
- [ ] Quotas for PVCs/storage, Services/LoadBalancers, Secrets/ConfigMaps/Jobs reflect real requirements.
- [ ] Sensible LimitRange default requests/limits are configured, or every container declares them explicitly.
- [ ] Headroom budgeted for HPA max replicas, rolling update `maxSurge`, and CronJob/job bursts.
- [ ] Node pools, vSwitch/ENI IPs, storage classes, and zone capacities support scale-out requests.
- [ ] RAM + Kubernetes RBAC scoped per environment and team; developers do not hold `cluster-admin` daily.
- [ ] Developers cannot modify/delete ResourceQuota, LimitRange, or network guardrails.
- [ ] ServiceAccounts and workload RAM identities use least privilege; production secrets are never used in staging.
- [ ] NetworkPolicy configured **and enforcement tested** on a supported CNI; namespaces are not treated as network firewalls.
- [ ] Security Groups/VPC, TLS, RDS/OSS access policies, and application-level authorization are in place.
- [ ] Appropriate Pod Security Admission/`securityContext`, restricting `privileged`/`hostPath`/`hostNetwork` as needed.
- [ ] Tested quota-exceeded and LimitRange violations safely with negative tests.
- [ ] Dashboards track ResourceQuota `Used`/`Hard`, HPA, ReplicaSet `FailedCreate`, and Pending Pods.
- [ ] ACK Cost Insights/FinOps enabled where appropriate, annotating namespace costs as estimates.
- [ ] Runbook exists for off-peak quota updates and post-change monitoring.
- [ ] CI/CD/GitOps scopes deployments per cluster/namespace with production approvals.
- [ ] Backups, rollbacks, and isolated test data verified before modifying or deleting namespaces.

### 17.2. Self-Assessment Questions

1. How does a Namespace differ from a Cluster in technical and security boundaries?
2. Name at least three namespaced resources and three cluster-scoped resources.
3. Why can two Deployments share the same name across two namespaces?
4. Why can a staging namespace call a production Service if no NetworkPolicy is present?
5. What does `ResourceQuota spec.hard.requests.cpu` measure? Does it reserve node CPU?
6. How does `limits.memory` in a Pod differ from a memory request?
7. Why is LimitRange still needed when a namespace already has a ResourceQuota?
8. If CPU quota has `Hard = 4` and `Used = 3.5`, can a new Pod requesting 1 CPU be created?
9. Why might a Deployment succeed on apply yet run fewer Pods than `replicas`?
10. Does lowering ResourceQuota below `Used` immediately delete running Pods?
11. Why does a `maxSurge: 1` rollout need extra quota even though declared `replicas` stays constant?
12. Can HPA scale successfully when quota is exhausted?
13. How does ACK distinguish RAM authorization from Kubernetes RBAC authorization?
14. Does NetworkPolicy protect namespaces on ACK clusters using Flannel?
15. Why should `kubectl auth can-i` be verified using the actual principal?
16. Does a PVC quota cap OSS expenses or external log storage volume?
17. What metrics should you inspect when a Pod is Pending even though ResourceQuota has headroom?
18. Why can Cost Insights namespace figures differ from the Alibaba Cloud invoice?
19. When should you provision a dedicated production ACK cluster instead of just a namespace?
20. How would you prove staging cannot modify production and cannot starve production HPA?

**Answer key:** (1) Namespaces provide soft isolation within a cluster; separate clusters isolate control planes/nodes. (2) Deployment/Service/Secret are namespaced; Node/PV/StorageClass are cluster-scoped. (3) Kubernetes scopes object names per namespace. (4) Network traffic is not blocked by default. (5) Sum of CPU requests; does not reserve node capacity. (6) Request drives scheduling; limit sets cgroup enforcement ceiling. (7) Quota caps totals; LimitRange bounds individual objects and supplies defaults. (8) No, exceeds Hard. (9) ReplicaSet Pods can be rejected by quota or scheduler. (10) No. (11) New Pods run concurrently alongside old Pods during rollout. (12) Not if quota admission blocks creation. (13) RAM governs cloud infrastructure APIs; RBAC governs Kubernetes API resources. (14) No, per current ACK NetworkPolicy support. (15) Impersonation/other group memberships can skew conclusions. (16) No. (17) Node CPU/memory, taints, zone, Pod IP, PVC. (18) Estimates use requests/node list prices and may exclude discounts. (19) When stronger blast radius, compliance, and tenant isolation are required. (20) RBAC negative tests, NetworkPolicy negative tests, quota/HPA capacity calculations, and rollout simulations.

## 18. Official Documentation References

ACK capabilities and UI may vary by Kubernetes version, edition, CNI, and region. Relevant official sources:

- [ACK: Manage namespaces and quotas](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/manage-namespaces-and-resource-quotas-1) — creating namespaces via console/kubectl, CPU/memory quotas, and safe quota adjustments; updated August 3, 2026.
- [ACK: Multi-tenancy security](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/multi-tenancy-security) — namespace boundaries, RBAC, network policies, quota/limit ranges, and node/cluster isolation.
- [ACK: Authorization overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/) — RAM and Kubernetes RBAC, role scopes, and ACK permissions.
- [ACK: Best practices for authorization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/best-practices-of-authorization) — role groupings, cluster/namespace permissions.
- [ACK: Use NetworkPolicy](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-network-policies) — Terway networking and policy enforcement.
- [ACK: Cost Insights](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-cost-analysis) — cost dashboards by namespace/node pool/workload; updated October 13, 2026.
- [ACK: Capacity scheduling with ElasticQuotaTree](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-capacity-scheduling/) — dynamic shared quotas and prerequisites.
- [ACK: Cluster quotas/limits](https://www.alibabacloud.com/help/en/ack/product-overview/limits) — cluster quotas and resource/node/network limits.
- [Kubernetes: Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — Namespace scope and limits.
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — compute, storage, object count quotas, admission, and scopes.
- [Kubernetes: Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — defaults and min/max requests/limits for containers/PVCs.
- [Kubernetes: Configure memory and CPU quotas](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/quota-memory-cpu-namespace/) — quota exercises and exceeded-quota examples.

**Conclusion:** **Namespaces organize resources, ResourceQuotas limit declared totals, and LimitRanges constrain individual workloads; no single mechanism creates complete production isolation on its own.** A solid ACK architecture combines RAM/RBAC, CNI-enforced NetworkPolicies, secret and data separation, capacity planning for HPA/rolling updates, monitoring, and ACK Cost Insights. When security or availability risks exceed shared-cluster tolerances, separate clusters or cloud accounts and enforce controlled release pipelines across environments.
