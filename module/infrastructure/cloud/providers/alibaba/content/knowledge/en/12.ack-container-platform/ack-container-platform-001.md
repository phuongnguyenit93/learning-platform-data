# ACK Architecture and Control Plane Management Responsibilities on Alibaba Cloud

When deploying 20 containerized services with Kubernetes, the operations team must maintain a place to receive deployment commands, store desired state, place Pods onto nodes, and recover Pods when failures occur. That place is the **Kubernetes control plane**. Self-building a Kubernetes cluster means operating these components yourself. **Container Service for Kubernetes (ACK)** provides a **managed control plane** option so application teams can focus more on workloads and actual compute resources.

This lesson belongs to the **ACK Container Platform** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners will connect Kubernetes architecture with ECS, VPC, RAM, OSS, RDS, load balancing, logging, security, scaling, and cost control when building Alibaba Cloud systems. The goal is not only to be able to create a cluster, but to know **what Alibaba Cloud is responsible for**, **what the customer must administer**, and **what happens when a part of the architecture fails**.

> **Scope:** primarily examines **ACK Managed Pro/Basic** and ECS workers; mentions ACK Auto Mode, ACS, ECI, and ACK Dedicated to clarify responsibility boundaries. Technical information is based on Alibaba Cloud documentation published up to November 2026. CIDR values, namespaces, resource names, and cluster sizes in examples are hypothetical; region, Kubernetes version, edition, quotas, and features must be verified before use.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify the two planes of Kubernetes: **control plane** and **data/worker plane**, along with the Alibaba Cloud services surrounding the cluster.
2. Accurately describe the roles of **kube-apiserver, etcd, kube-scheduler, kube-controller-manager, and cloud-controller-manager**.
3. Explain the flow **kubectl apply → API Server → etcd/controller → scheduler → kubelet → Pod Ready** without confusing desired state with observed state.
4. Distinguish between **ACK Managed Pro, Managed Basic, ACK Dedicated, and ACK Auto Mode**, as well as their relationship with ECI/ACS.
5. Build a shared responsibility matrix between Alibaba Cloud and the customer for control plane, worker nodes, CNI/CSI, data, RBAC, certificates, backups, and upgrades.
6. Set up API Server connectivity and **RAM + Kubernetes RBAC + ServiceAccount** permissions following the principle of least privilege.
7. Design multi-zone availability, inspect the control plane and data plane, and understand SLA scope and limitations of the managed mechanism.
8. Plan testing, upgrades, monitoring, application backups, incident analysis, and cluster cost estimation.

## 2. What Problem Does ACK Managed Solve?

Kubernetes needs a **control system** to receive user requests, store state, and execute reconciliation loops. The servers running actual applications are only one part of the system.

In **ACK Managed**, Alibaba Cloud deploys, monitors, and maintains the **control plane**. The customer builds/configures the cluster, selects **worker capacity**, deploys Pods, and is responsible for applications, data, access permissions, network policies, and related resources. ACK Managed does not mean that all nodes, applications, and data are maintained by the provider for free.

### 2.1 Reference Architecture

~~~mermaid
flowchart TB
    ADMIN["Platform team: kubectl, GitOps, ACK Console"] --> APICLB["ACK API Server endpoint: Private CLB"]
    subgraph CP["CONTROL PLANE — ACK Managed"]
      APICLB --> API["kube-apiserver: REST/API gateway"]
      API <--> ETCD[("etcd: desired/observed cluster state")]
      SCHED["kube-scheduler"] <--> API
      CM["kube-controller-manager"] <--> API
      CCM["cloud-controller-manager"] <--> API
    end
    subgraph DP["DATA PLANE — worker resources in VPC"]
      subgraph ZA["Zone A"]
        KA["ECS Node A: kubelet + containerd"]
        PA["orders-api Pod A"]
        KA --> PA
      end
      subgraph ZB["Zone B"]
        KB["ECS Node B: kubelet + containerd"]
        PB["orders-api Pod B"]
        KB --> PB
      end
      CNI["CNI / kube-proxy / networking"]
      CSI["CSI / persistent volumes"]
      DNS["CoreDNS"]
    end
    API <-- "HTTPS: watch/status/update" --> KA
    API <-- "HTTPS: watch/status/update" --> KB
    CCM --> CLOUD["Alibaba Cloud ECS/VPC/SLB cloud APIs"]
    USER["Client"] --> ALB["ALB / Ingress"]
    ALB --> PA
    ALB --> PB
    PA --> RDS["RDS / Redis / OSS"]
    PB --> RDS
~~~

This is a **logical diagram**, not an exact packet-level network diagram. Control plane components run inside infrastructure managed by ACK; whereas components such as **CoreDNS, CNI, CSI, and Ingress controller** may run as add-ons/Pods related to the data plane and carry their own operational responsibilities. The fact that they are installed automatically **does not mean they share the same responsibility boundary as etcd or kube-apiserver**.

### 2.2 How Do the Control Plane and Data Plane Differ?

| Aspect | Control plane | Data/worker plane |
| --- | --- | --- |
| Responsibility | Receive, authenticate, store state, orchestrate, and make decisions | Run containers, receive traffic, mount storage, call dependencies |
| Typical components | API Server, etcd, scheduler, controller-manager, CCM | ECS worker, kubelet, containerd, CNI, kube-proxy, Pods |
| What traffic does it receive? | kubectl commands, API watch, controller reconciliation | HTTP/RPC, queue jobs, traffic to RDS/OSS |
| Management in ACK Managed | ACK operates the core components | Customer manages workloads/node pools, partially automated |
| When disconnected | Cannot create/modify/schedule resources normally | Running Pods **may** continue serving, depending on network, nodes, and dependencies |
| Monitoring | API latency/5xx, etcd, scheduler, controller queue | Node Ready, Pod Ready, restart/OOM, p95 HTTP, storage/egress |

**A common misconception:** if the API Server becomes temporarily unreachable, already running Pods **do not all shut down immediately**. The Kubernetes data plane may continue serving traffic on healthy nodes, but **new deployments, scheduler-driven scaling, endpoint updates, and control operations** may be disrupted. Do not assume backwards that the service is guaranteed to operate normally throughout a control plane outage; that also depends on DNS/Ingress/controllers, nodes, and the application.

## 3. Core Components of the Control Plane

### 3.1 kube-apiserver: The Gateway to Kubernetes

**kube-apiserver** provides the Kubernetes REST API for kubectl, CI/CD, controllers, kubelet, and operators. It is where:

- Request **authentication** is verified.
- **Authorization** is checked via RBAC and configured mechanisms.
- **Admission control**, schema checks, validation, and admission webhooks are executed.
- Kubernetes resources are stored/read through the etcd storage layer.
- Watch/list mechanisms are provided for controllers and kubelet to track changes.

A successful **kubectl apply** request means the API has **accepted/updated the desired object**; it does not mean the Pod has started or the application is Ready. High API latency can slow down controller responses, affecting deployments, HPA, and status-tracking components.

**In ACK Managed:** Alibaba Cloud operates, hardens, monitors, and upgrades the API Server replicas. Users control **who is allowed to call the API**, where the endpoint is exposed, RBAC, admission webhooks, and the payload/request rate of their own applications.

### 3.2 etcd: The Consistent State Store of the Cluster

**etcd** is a distributed key-value store that holds Kubernetes state data: Deployments, Pods, Services, Secrets as object configurations, node metadata, and metadata of extended resources. etcd does not store entire container images or file contents on PVC/RDS.

- When a user updates a Deployment, the API Server writes the desired state into etcd.
- Controllers read the changes and reconcile observed state toward desired state.
- Insufficient storage or high latency in etcd affects API responsiveness and orchestration speed.
- Secrets are Kubernetes resources that can be stored in etcd; users must configure permissions and encryption/secret management mechanisms as required—**do not assume managed etcd means every Secret is already sufficiently protected**.

**In ACK Managed:** Alibaba Cloud operates etcd, its replicas, and control plane infrastructure recovery according to the service tier. **Customers must still back up Kubernetes application manifests, business configurations, and data on PVC/RDS/OSS.** There is no direct access to managed etcd like SSHing into a self-built cluster.

### 3.3 kube-scheduler: Selecting Nodes for New Pods

The scheduler watches **unassigned Pods**, evaluates available resources, requests/limits, topology, taints/tolerations, affinity/anti-affinity, and other scheduling policies, and then makes a **binding decision assigning the Pod to a node**.

For example, if a Pod needs **2 vCPU/4 GiB** but only nodes with 1 vCPU available remain, the Pod may stay **Pending**, even though the cluster still has many nodes in Ready state. The scheduler does not create compute resources out of thin air; an appropriate **node autoscaler** or **ECI/ACS virtual capacity** must be in place to fulfill demand.

**In ACK Managed:** ACK operates the core scheduler. Users define **requests/limits, placement rules, autoscaling policies, quotas, and node pool configurations**. If a user writes node affinity targeting only a single out-of-stock zone, that is a workload configuration issue and will not be solved merely by having a managed control plane.

### 3.4 kube-controller-manager: The Reconciliation Loop

Controller-manager houses Kubernetes controllers that monitor state and fix discrepancies:

~~~text
Deployment spec: replicas = 3
Observed state:   2 Pods Ready
Controller:       creates/orchestrates the missing Pod
Scheduler:        selects a node with remaining capacity
Kubelet:          starts the container on that node
Observed state:   reaches 3 Pods Ready if image, network, and app are healthy
~~~

Controllers do not guarantee sufficient compute, do not automatically fix image pull errors, and do not recreate lost RDS data. If a Pod crashes repeatedly, the controller may keep replacing/restarting it; that is a **signal requiring investigation**, not a sign of successful HA.

### 3.5 cloud-controller-manager (CCM): Bridge to Cloud Resources

CCM and cloud integration components enable Kubernetes to interact with Alibaba Cloud resources, depending on configuration:

- Identifying nodes and cloud topology information.
- Assisting in handling certain cloud load balancers/Services and their lifecycles.
- Synchronizing cloud routes/networks or metadata according to the active integration.
- Interacting with service permissions and cloud APIs.

**Do not directly modify CLB/ECS/VPC resources managed by ACK** just because they appear in the ECS/SLB console: changes made outside ACK can cause **configuration drift**, break the API Server, Pod networking, or cloud controller, and be overwritten by the reconciler. When modifications are needed, use the **ACK console/OpenAPI, Kubernetes resources, or procedures supported by ACK documentation**.

### 3.6 Admission Webhooks: Extending the Control Plane with Risk

Mutating/Validating admission webhooks may be deployed by customers themselves to enforce image policies, labels, quotas, security settings, etc. They sit on the **API request processing path**, not merely as an isolated application:

- If a webhook loses connectivity and **failurePolicy=Fail**, requests matching the rule may be rejected.
- If **failurePolicy=Ignore**, availability increases, but some policy checks may be bypassed.
- An overly slow webhook increases API Server latency, affecting rollouts and controllers.

For production webhooks, there must be replicas/health/timeouts, minimal match scope, policy testing, and a rollback plan. Alibaba Cloud managing the API Server **is not responsible for fixing webhook logic written by the customer**.

## 4. What Happens When Deploying a Deployment?

~~~mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer / CI
    participant API as ACK kube-apiserver
    participant DB as Managed etcd
    participant C as Deployment controller
    participant S as kube-scheduler
    participant K as kubelet on ECS node
    participant A as Application readiness
    Dev->>API: kubectl apply -f deployment.yaml
    API->>API: AuthN + RBAC + admission
    API->>DB: Store desired state
    API-->>Dev: Resource accepted
    C->>API: Watch Deployment state
    C->>API: Create ReplicaSet / Pod objects
    S->>API: Watch unscheduled Pods
    S->>API: Bind Pod to node
    K->>API: Watch assigned Pods
    K->>K: Pull image, mount volumes, start container
    K->>API: Report Pod status
    A-->>K: Readiness probe succeeds
    K->>API: Pod Ready
~~~

Three takeaways emerge from the sequence above:

1. **API request accepted ≠ Pod Running ≠ Pod Ready ≠ user transaction succeeds.**
2. ACK is responsible for the **health of the control system**, whereas the customer is responsible for **images, registry credentials, requests/limits, health checks, app logs, DNS, and service connectivity**.
3. If a Kubernetes resource is misconfigured (wrong label selector, quota, image, or Pod security rule), the managed control plane continues operating properly, yet the application may **fail to deploy**.

### A Read-Only Command Set to Observe This Flow

~~~bash
# Only run on an authorized cluster; does not modify resources.
kubectl version --client
kubectl config current-context
kubectl get nodes -o wide
kubectl get deployments -A
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get --raw='/readyz?verbose'
~~~

The last command calls the API Server's **readyz** endpoint, requires appropriate connectivity/authorization permissions, and may yield different output when cluster access is restricted. Always check **current-context** before using kubectl; sending a command to production by mistake is a serious operational error.

## 5. Cluster Types and Control Plane Boundaries

| Option | Who operates the control plane? | Who operates workers/nodes? | Suitable for |
| --- | --- | --- | --- |
| **ACK Managed Basic** | Alibaba Cloud | Customer with ECS node pools; managed nodes option available | Learning, testing, small workloads; limits/SLA per edition |
| **ACK Managed Pro** | Alibaba Cloud, with advanced features and SLA | Customer or managed node pools by choice | Production, multiple applications, security/HA control requirements |
| **ACK Managed Pro XL/2XL/4XL** | Alibaba Cloud, with **reserved/preset control plane capacity** | Same as Managed Pro | Large-scale clusters, pre-provisioned API throughput and scheduling |
| **ACK Auto Mode** | Alibaba Cloud automates many control plane operations and add-ons | Alibaba Cloud automates node lifecycle per configuration; customer still manages workloads | Reducing cluster/node operations while still using Kubernetes APIs |
| **ACK Dedicated (legacy)** | **Customer** manages master nodes, API Server, etcd, scheduler | Customer | Legacy clusters; **no longer generally available for new creation since 21/08/2024**, except CloudBox exceptions |
| **ECI/ACS serverless compute** | Not an independent ACK control plane in all integration modes | Alibaba Cloud manages underlying Pod compute | Running Pods without self-operating ECS workers |

### 5.1 Managed Pro vs. Basic

**Both use a managed control plane.** The differences lie in features, scale limits, performance reservation capabilities, security, SLA, and pricing. **Pro** targets production; **Basic** suits learning and small scale when Pro commitments are not needed. Do not claim Basic always has the same SLA, API throughput specs, or every feature of Pro.

**ACK Pro preset control plane** offers Pro XL/2XL/4XL tiers to **reserve resources** for API concurrency and scheduling rate according to the package. It does not automatically increase the number of Pods serving application requests if worker capacity, readiness, or RDS remains bottlenecked.

### 5.2 Auto Mode Is Deeper Management, Not Zero Customer Responsibility

According to ACK Auto Mode documentation published in 2026, this mode automates **a large portion of node lifecycle, add-ons, control-plane upgrades, and scaling capabilities** according to configuration. However, customers still decide **VPC/network planning, RAM/RBAC, workload manifests, replica counts, PDBs, graceful shutdown, data, image security, and SLOs**. When choosing Auto Mode, check feature compatibility, region availability, and mode pricing.

### 5.3 ACK Dedicated and Other Products

- ACK Dedicated requires direct master/etcd administration; only consider it when maintaining legacy clusters. **Do not recommend creating new ones outside product-supported exception scenarios.**
- **Legacy ACK Serverless clusters** are no longer available for new users to create as of **17/02/2025** per product announcement; evaluate **ACS** or ACK Managed combined with serverless compute for new projects.
- **ACK Edge** has distinct node and connectivity conditions; do not apply all cloud cluster network/HA rules blindly without reading the Edge guide.

## 6. Shared Responsibility Matrix: Who Must Actually Do What?

| Item | Alibaba Cloud in ACK Managed | Customer / Platform Team |
| --- | --- | --- |
| Control plane infrastructure | Provision/maintain compute, storage, networking for API Server/etcd/controllers | Select edition/SLA, configure cluster, monitor service level |
| API Server, scheduler, controller-manager, etcd | Deploy, harden, monitor, lifecycle, patches, and core certificates | Do not directly modify runtime components; use supported APIs/configs |
| Control plane availability | Multi-replica and deployed across available zones | Choose region/edition; manage API load, webhooks, and automation causing overload |
| Control-plane upgrades | Provide workflows, prechecks, and execute upgrades per plan | Schedule, fix deprecated APIs, decide upgrade timing, test workloads |
| Worker ECS nodes | Provide ECS service and node pool tooling | Choose type/image/zone, quotas, network, OS/kubelet lifecycle per node-pool mode |
| Managed node pool | Automate OS/kubelet patching per supported configuration | Configure policies, images, maintenance, inspect rollouts; custom OS images require manual patch management |
| CNI, CSI, CoreDNS, Ingress, and add-ons | Provide versions/integrations per product; support O&M for applicable managed add-ons | Enable/disable, configure, size, network/storage policies, versions, and health |
| RBAC, kubeconfig, ServiceAccount, RAM | Provide authN/authZ mechanisms and revocation tools | Grant least-privilege permissions, rotate/revoke credentials, review namespaces and audit |
| Container images and supply chain | ACR/registry/tooling per selected product | Scan images, sign/pin digests, check dependencies, secrets, and image pull permissions |
| Workload, readiness, HPA, PDB | Provide Kubernetes APIs | Author manifests and configurations, min replicas, graceful shutdown, autoscaling |
| Application data | RDS/OSS/NAS/cloud disk per respective service SLA | Schema, consistency, backup, retention, restore, RPO/RTO |
| Observability/audit | ACK integrates SLS/Managed Prometheus/CloudMonitor | Enable services, retention, alerts, incident response, and cost control |
| Multi-region DR | Provide VPC/CEN/DNS/LB and required services | Design replication, failover, recovery tests, and data residency |

**The responsibility model is layered**, not split evenly down the middle. ACK managing infrastructure components does not replace an **application SRE**, IAM administrator, or DBA.

### 6.1 Does a Managed Node Pool Replace OS Responsibility?

With **managed node pools**, Alibaba Cloud can automate OS vulnerability patching and kubelet upgrades according to a **user-selected policy**, integrated with Security Center. However:

- Node-pool policies do not guarantee that every maintenance window will have zero impact on applications.
- Applications need **multiple replicas, PDBs, drain/terminationGracePeriod, and readiness/liveness probes** to withstand node replacement/patching.
- **Custom OS images** may require users to patch the OS themselves; do not assume the managed package handles all software you install.
- Operators must still monitor patch failures, version skew, node Ready status, disk pressure, and cloud quotas.

## 7. High Availability: Control Plane HA Is Not Application HA

### 7.1 Control Plane Layout in ACK Managed

Alibaba Cloud HA architecture documentation states that managed core components have **at least two API Server replicas and three etcd replicas**. In regions supporting multiple zones, they are arranged **multi-AZ**; in single-zone locations, the system relies on separate nodes/replicas. ACK is responsible for health monitoring and operational mechanisms of these replicas.

This increases fault tolerance of the **Kubernetes API**, but does not mean:

- Every kubectl request will never time out or be rate-limited.
- A cluster/region can never suffer a widespread outage.
- Pods on ECS in a **single zone** will continue serving when that zone fails.
- Data backends such as RDS/OSS/Redis share the same replicas and recovery policy.

### 7.2 The Data Plane Must Be Designed Independently

For the orders-api application:

~~~mermaid
flowchart TB
  USER["Client"] --> LB["ALB"]
  subgraph VPC["VPC in a region"]
    subgraph AZ1["Zone A"]
      A["ECS Node A"] --> PA["orders-api Pod A"]
    end
    subgraph AZ2["Zone B"]
      B["ECS Node B"] --> PB["orders-api Pod B"]
    end
  end
  LB --> PA
  LB --> PB
  PA --> DB["RDS High Availability"]
  PB --> DB
  CP["ACK Managed control plane: multi-replica"] -. "Desired state / scheduling" .-> A
  CP -. "Desired state / scheduling" .-> B
~~~

Requirements that workloads must meet:

1. **ReplicaCount ≥ 2** for components requiring HA, distributed across nodes/zones via topology spread or pod anti-affinity.
2. **PodDisruptionBudget (PDB)** to limit the number of replicas disrupted simultaneously during voluntary drains/upgrades; PDB does not prevent all unexpected outages.
3. **Readiness probe** reflecting true serving capability; **liveness probe** used to recover hung processes, avoiding overly aggressive settings that cause continuous restarts.
4. **Graceful shutdown** to finish in-flight requests/commit offsets and drain connections.
5. **Cluster autoscaler/virtual nodes** configured with sufficient capacity; HPA increases replicas, yet Pods remain Pending if no node has enough CPU/RAM.
6. **Database/storage HA and backups** matching RPO/RTO; node HA does not replace data HA.

### 7.3 Failure Scenarios and Consequences

| Incident | Control plane | Pods/traffic | Handling approach |
| --- | --- | --- | --- |
| One API Server replica fails | ACK self-heals per HA design | Usually does not stop entire workload; may cause API latency | Monitor API errors/health |
| API Server endpoint unreachable | kubectl, controllers/scheduler may be disrupted | Some existing Pods may continue running | Check CLB, DNS, ACL, VPC, auth |
| One worker ECS is lost | Control plane remains healthy | Pods on that node are lost; controllers reschedule if capacity exists | Node pool + zone spread + replicas |
| Misconfigured VPC/vSwitch route | API/node connectivity affected | Pod network, image pull, RDS may fail | Check SG/route/CNI/PrivateZone |
| RDS outage | Control plane may be completely healthy | API returns errors if essential dependency is unavailable | Database HA/DR, app retry/circuit breaker |
| Admission webhook failure | API requests to create/modify resources may be denied/timed out | Existing Pods may continue | Webhook HA, timeout, failure policy |
| Region outage | Control/data planes in the same region may be unavailable | Service down without DR | Multi-region replication, GTM/DNS failover, backup/restore |

## 8. Connecting to the API Server: Private CLB, Public Endpoint, and DNS

### 8.1 Private API Endpoint

When creating an ACK Managed cluster, the service creates a **private-facing Classic Load Balancer (CLB)** for the **Kubernetes API Server**. Kubelet, kube-proxy, and tools inside the VPC connect to the appropriate API Server address/endpoint. This is the **Kubernetes management gateway**, not an ALB serving application HTTP traffic.

**Do not delete, stop, or alter the listener of the CLB used for the API Server via the ECS/SLB console**: this is a component used by ACK, and deleting it improperly can render the cluster inaccessible and very difficult to recover. ACK documentation explicitly warns against directly modifying managed cloud resources without a supported procedure.

### 8.2 Public API Endpoint

When kubectl access from the Internet is required, a **public API endpoint** can be enabled via an EIP bound to the API Server's CLB, if allowed by the cluster/region. Constraints:

- Prefer **private access** via VPN/Express Connect/controlled bastion instead of exposing the API publicly.
- If public access is enabled, restrict **source IPs**, require appropriate credentials, and enable auditing.
- The API Server uses **port 6443** in ACK documentation.
- **Important:** public and private endpoints share the **same CLB**; ACLs configured on the listener can apply **simultaneously to both paths**, and two independent ACLs cannot be set on the same CLB under this mechanism.
- An ACL whitelist containing only a personal laptop's IP while omitting node IPs/CIDRs can inadvertently **block internal kubelet/kube-proxy**, turning nodes **NotReady**.

Do not apply security/ACL rules based solely on testing kubectl from your laptop without verifying the nodes' control path.

### 8.3 API Server Hostname and PrivateZone

According to 2026 product announcements, new ACK Managed Basic/Pro clusters from **11/2024** and Kubernetes **1.20+** use a domain name for **node → API Server** connections rather than relying solely on a static IP. Domain format:

~~~text
apiserver.<cluster-id>.<region-id>.cs.aliyuncs.com
~~~

ACK resolves this name internally via **PrivateZone** inside the VPC. If customizing ECS worker DNS through DHCP option sets or custom DNS, you must **forward/resolve** the domain above via the internal DNS specified in the documentation; otherwise nodes may lose connection to the control plane.

**Practical tip:** when a batch of nodes suddenly turns NotReady after DNS changes, check **name resolution from the nodes** before restarting the whole cluster. Do not attempt to change the ACK-assigned API Server hostname.

## 9. Authentication and Authorization: RAM, RBAC, ServiceAccount

ACK has **at least two authorization layers** to distinguish:

1. **Alibaba Cloud RAM**: who is allowed to manage cluster resources via the ACK console/OpenAPI and related cloud resources.
2. **Kubernetes RBAC**: which users/service accounts are allowed to read, create, modify, or delete resources inside a cluster or namespace.

Someone with RAM permission to view a cluster **does not automatically have permission to modify every Deployment** unless RBAC grants it. Conversely, an exposed kubeconfig with overly broad RBAC can remain dangerous even if the original owner no longer uses the RAM account.

### 9.1 Operational Permissions by Role

| Persona | Recommended RAM permissions | Recommended Kubernetes RBAC |
| --- | --- | --- |
| Platform administrator | Administer ACK clusters/node pools within needed scope | cluster-admin or narrowly scoped operational permissions, audited |
| Developer team A | View cluster / required access permissions | CRUD Deployment/Pod/ConfigMap in **namespace team-a**, no cluster admin grant |
| CI/CD deployer | Access only specific clusters per pipeline | Apply/rollout in target namespace, cannot modify ClusterRoleBinding |
| Auditor/Security | Read configuration, audit logs | get/list/watch appropriate resources, avoid reading Secrets unless necessary |
| Application Pod | Workload runtime identity | Very narrow ServiceAccount; Cloud APIs via appropriate RRSA/STS |

**RBAC does not have Deny rules like RAM policies**: Roles/ClusterRoles mainly list Allowed permissions; anything not granted is denied. Prefer **Role/RoleBinding** within a namespace whenever possible, and avoid **ClusterRoleBinding to cluster-admin** out of convenience.

### 9.2 Example Kubernetes Role and RoleBinding

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-maintainer
  namespace: team-a
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-maintainer-binding
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: deployer
    namespace: team-a
roleRef:
  kind: Role
  name: deployment-maintainer
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deployer
  namespace: team-a
~~~

This manifest illustrates **pure Kubernetes RBAC** and grants permissions only to **ServiceAccount deployer**; it **does not directly grant permissions to a RAM user**. Mapping RAM users/roles to Kubernetes identities requires using the supported ACK **Authorizations** mechanism. Likewise, do not attach the deployer ServiceAccount to every application Pod; workload runtimes should use a separate ServiceAccount with fewer privileges.

### 9.3 Kubeconfig Is a Sensitive Credential

- A **kubeconfig** file contains endpoints, certificates/tokens, or authentication credentials; do not commit it to Git, CI logs, or send it over chat.
- Revoke credentials immediately upon suspected exposure; scope permissions by namespace/service ownership.
- **Deleting a RAM user/role does not automatically revoke all permissions in old kubeconfigs** according to ACK documentation. During offboarding, you must **revoke kubeconfigs and clean up related RBAC bindings** per procedure.
- A Kubernetes ServiceAccount token and a RAM STS role for a Pod are two different identity types. If a Pod needs OSS/RDS/Alibaba Cloud APIs, consider **RRSA/workload identity** per product support, and avoid embedding long-lived AccessKeys in ConfigMaps/Secrets or images.

### 9.4 Admission + Namespace Quotas

Customers should configure **ResourceQuota, LimitRange, Pod security/admission policies, and namespace separation** to prevent one team from exhausting capacity. These operate at the Kubernetes API/control plane layer, yet **Alibaba Cloud does not automatically design them correctly for your application**. Organization-authored admission webhooks require HA and testing because webhook failures can block requests.

## 10. Preparing to Create a Secure ACK Managed Cluster

### 10.1 Pre-Creation Planning

| Decision | Illustrative example | Rationale |
| --- | --- | --- |
| Region | Singapore (ap-southeast-1) | Data residency, latency, pricing, supported zones |
| Edition | ACK Managed Pro | Production requires SLA and observability/control-plane capacity |
| Kubernetes version | Version currently supported by ACK | CNI/CSI/Helm, API compatibility, security patches |
| VPC | 10.40.0.0/16 | Network boundary, connectivity to RDS/OSS/private endpoints |
| vSwitch | Zone A 10.40.1.0/24; Zone B 10.40.2.0/24 | Worker HA, sufficient IPs for ENIs/Pods |
| CNI | Terway or Flannel as needed | Pod IPAM, NetworkPolicy, performance/operations |
| Service CIDR / Pod CIDR | Ranges separate from VPC/on-prem | Avoid overlap and route blackholes |
| API endpoint | Private; public disabled if unnecessary | Reduce attack surface |
| Node pool | At least two zones, suitable instance types | Availability and capacity |
| RAM roles/RBAC | Separate platform, developer, CI/CD permissions | Least privilege |
| Add-ons | CoreDNS, ingress, CSI, logging, CNI | Foundation for real applications |
| Backup & observability | SLS, Prometheus, RDS/OSS backup | Monitoring/restore, drift detection |
| Cost tags | project=orders, env=lab/prod, owner=platform | Cost allocation, inventory |

Note: with **Terway**, Pod IPs may consume VPC/vSwitch address space depending on mode; with **Flannel** and other CNIs, IP/route allocation differs. Do not provision overly small vSwitches if the team plans to run many Pods/ENIs; verify CIDRs across connected hybrid environments as well.

### 10.2 Conceptual Provisioning Workflow

1. Prepare VPC, multi-zone vSwitches, security groups, NAT/egress as required, and RAM service-linked roles.
2. In **ACK Console → Clusters → Create Cluster**, select **ACK Managed** and a supported edition/version.
3. Choose VPC/vSwitches, CNI, Service CIDR, API Server endpoint, and security options.
4. Create node pools or select managed nodes as needed; choose image, instance types, labels/taints, and zone distribution.
5. Enable required add-ons; verify they are healthy and able to pull images.
6. Configure RAM/RBAC and appropriate kubeconfigs; verify the API Server private endpoint and auditing.
7. Deploy a stateless lab workload and verify Pod Ready/Service/Ingress from both zones.
8. Confirm CloudMonitor/Prometheus/SLS, cost tags, and backup policies before production.

**Do not treat clicking Create successfully as production ready.** A cluster with a healthy control plane can still lack worker capacity, suffer CNI failures, lack NAT for image pulls, or have RDS block Pod connections.

### 10.3 Example Stateless Deployment with Probes

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: team-a
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/orders/api:1.8.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 20
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: team-a
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
~~~

**Warning:** `registry.example.com` is a placeholder; the manifest above requires the **team-a namespace**, real image/credentials, node capacity, and readiness paths implemented by the application. **PDB minAvailable=2** helps limit voluntary disruptions when three Pods are healthy, but **does not protect** against simultaneous failure of two nodes, node preemption, or a zone outage. To distribute across zones, add **topologySpreadConstraints/anti-affinity** using real zone topology labels.

## 11. Upgrading the Control Plane and Worker Nodes

Kubernetes has a version lifecycle and deprecated APIs. Even though Alibaba Cloud **executes** the control plane upgrade in ACK Managed, customers must still prepare and decide upgrade timing based on application readiness.

### 11.1 Proper Workflow

1. Verify the current Kubernetes version, end-of-support date, and **upgrade targets** provided by ACK.
2. Run the **ACK upgrade precheck**: deprecated APIs, component compatibility, cloud resources, node OS/runtime, storage/network.
3. Back up **application configurations and persistent data**; export manifests/GitOps state and test restores against RPO/RTO requirements.
4. Check availability: Pod replicas, PDBs, autoscaling headroom, zones, ALB backend health, SLS/Prometheus.
5. **Upgrade the control plane via supported ACK console/OpenAPI**; monitor events and API latency.
6. **Upgrade node pools** in batches, draining/pausing per policy and verifying applications after each wave.
7. Confirm controller/CSI/CNI/CoreDNS/Ingress compatibility; measure end-to-end SLOs and fix workloads using incompatible APIs.

### 11.2 Distinguishing Control Plane and Node Upgrade Behavior

| Task | Alibaba Cloud | User |
| --- | --- | --- |
| Upgrading kube-apiserver, scheduler, etcd components | Executes per ACK workflow | Choose/schedule window, run precheck, monitor API impact |
| Upgrading kubelet/container runtime | Supported via ACK tooling/managed node pools | Choose policy, monitor drain/replacement, handle custom images |
| Deprecated Kubernetes APIs | Warns via precheck/docs | **Fix manifests, Helm charts, operators, admission webhooks** |
| Ensuring Pods tolerate node drain | Does not fix apps automatically | Replicas, readiness, PDBs, lifecycle hooks, graceful shutdown |
| Application data backup | ACK/Cloud Backup/OSS tools may assist | Decide which data to back up, retention, restore tests |
| Kubernetes version rollback | **Not guaranteed by default** | Build contingency/cluster migration/DR plan before upgrading |

**Version skew policy updated as of 07/07/2026:** for ACK Managed clusters on **Kubernetes 1.30 or later**, documentation allows the **control plane to be up to two minor versions ahead of the lowest kubelet** during upgrades under supported conditions; node pools can upgrade directly to the control plane version. Do not mechanically apply this rule to older Kubernetes versions or other editions. Always follow current ACK upgrade targets and prechecks.

**Risk of modifying control plane parameters:** Pro edition offers an interface to configure certain kube-apiserver/scheduler/controller parameters. Misconfiguration can **restart the control plane** and cause API downtime. Do not attempt to directly access/patch control plane manifests or alter IaaS parameters outside the supported ACK interface.

## 12. Monitoring Control Plane, Data Plane, and Application

### 12.1 Three Layers of Telemetry

| Layer | Metrics & signals | Reference tools/data |
| --- | --- | --- |
| **Control plane** | API latency, request rate, 4xx/5xx, etcd health/size/latency, scheduler throughput, controller queue | ACK Managed Pro control-plane dashboards, Managed Service for Prometheus, SLS |
| **Data plane** | Node Ready/NotReady, CPU/memory/disk pressure, kubelet, CNI, CoreDNS, CSI, image pulls | CloudMonitor, ack-node-problem-detector, Kubernetes events, Prometheus |
| **Application** | Pod Ready, restarts/OOMKilled, HTTP 5xx, p95/p99, queue backlog, DB errors | ALB metrics, SLS application logs, tracing/APM, synthetic probes |

**Do not treat a single metric as proof of a healthy cluster**: API Server 200 while Pods are in CrashLoopBackOff is still an outage; Running Pods with a broken CoreDNS may fail to reach RDS; a healthy ALB with a broken database can make every request return 500.

### 12.2 Cluster Auditing

ACK provides **API Server audit logs**, which can be sent to **Simple Log Service (SLS)**:

- Who created/deleted a Deployment, RoleBinding, Secret, or changed permissions.
- Which commands/objects were denied or caused admission errors.
- Anomalous API requests and trails during configuration change incidents.

SLS incurs **data ingestion and retention costs**. When enabling auditing, filter sensitive fields, restrict log read permissions, choose retention periods, and alert on risky actions such as **creating a cluster-admin ClusterRoleBinding**, deleting namespaces, or disabling auditing.

**ActionTrail** records Alibaba Cloud control plane operations (ACK/OpenAPI, RAM, ECS/SLB) while **Kubernetes API audit** records requests to kube-apiserver; these are **two different audit sources** used together to determine who changed configurations.

### 12.3 Read-Only Diagnostic Commands Without Modifying the Cluster

~~~bash
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get deploy -A
kubectl get pdb -A
kubectl get --raw='/readyz'
kubectl get --raw='/livez'
~~~

These commands are read-only and require appropriate kubeconfig/RBAC. In production, avoid running **kubectl get --all-namespaces -o yaml** in a shared terminal as it may expose sensitive configuration details.

## 13. Typical Incidents and Layered Investigation

| Symptom | Suspected layer | Check first |
| --- | --- | --- |
| Cluster-wide kubectl timeout | API endpoint/CLB/route/DNS/control plane | Private endpoint, CLB/ACL, VPC, API health, ACK status |
| Laptop cannot connect, nodes still Ready | Public endpoint, EIP, IP whitelist, kubeconfig | Private/public connectivity, port 6443, and ACL |
| Nodes suddenly NotReady en masse after DNS change | Node → API Server FQDN resolution | PrivateZone, node DNS/DHCP, correct cluster VPC |
| kubectl 403 Forbidden | Kubernetes RBAC or RAM access chain | Caller identity, kubectl auth can-i, Authorizations |
| kubectl apply succeeds but Pod Pending | Scheduler/requests/taints/quota/stock | kubectl describe pod, node allocatable, node autoscaler |
| Pod Running but Service returns no response | App readiness, labels, endpoints, CNI, SG | Pod Ready, Service selector, logs, NetworkPolicy |
| Deployment rollout stuck | ImagePullBackOff, CrashLoopBackOff, quota, PDB | Events, image registry permissions, readiness |
| HPA scales replicas but no capacity | Worker pool/ECI/ACS resource limits | Pending reasons, vSwitch IPs, ECS stock, quotas |
| Upgrade precheck fails | Deprecated API, component, OS/runtime | Detailed ACK precheck and manifest remediation plan |
| Control plane healthy but all user APIs fail | RDS/OSS/ALB/network/app | Application/ALB metrics, dependency health, DB connections |
| No audit logs in SLS | Auditing not enabled/quota/retention | ACK auditing, SLS project/logstore, and permissions |
| Costs keep rising after scaling workloads to 0 | Cluster Pro management fee, ECS nodes, CLB/NAT/EIP/disks | Product-by-product bills, cluster lifecycle, and node pools |

**Investigation path:** identify **Region/ClusterId/edition** → **ACK cluster status** → **API Server reachability and auth** → **nodes/CNI/CSI/CoreDNS** → **Pod readiness and workload errors** → **cloud resources and cost**. Do not run commands to delete/restart ACK-managed CLBs/ECSs before understanding the root cause.

## 14. Backup, Restore, and DR: Managed etcd Does Not Replace Application Backups

Distinguish between **etcd/control plane HA** and **recovering Kubernetes workloads and data**:

| Data type | Where it resides | Backup plan owner |
| --- | --- | --- |
| Kubernetes API objects | Managed etcd (per ACK Managed) | Alibaba Cloud operates etcd infrastructure; customer maintains reproducible manifests/GitOps state |
| Kubernetes Secrets | Kubernetes API/etcd or secret integration | Customer controls permissions, encryption policy, credential lifecycle |
| PersistentVolume | Cloud disk/NAS/CSI depending on configuration | Customer configures snapshots/backups and tests restores |
| Business database | RDS/PolarDB or self-managed DB | DBA/application owner chooses HA/backups and consistency |
| Container images | Alibaba Cloud Container Registry (ACR) or other registry | Application team preserves versions/digests and image permissions |
| Application configuration | Git/Helm/ConfigMap/Secret store | Platform/application owner manages versioning and recovery |
| Audit logs | SLS/ActionTrail | Security/Platform owner configures retention and access |

ACK provides the **migrate-controller/application backup** tooling and can integrate with cloud disk snapshots/Cloud Backup. However, **application backup has limitations**, such as resources being deleted during backup or incompatible CSI plugins. Check conditions and **rehearse restoring into another cluster** rather than trusting that etcd having multiple replicas is enough.

**Multi-region Disaster Recovery** is an independent design: provision a cluster in a second region, replicate application data, synchronize manifests/secrets per policy, choose network/DNS failover (such as Global Traffic Manager), define RPO/RTO, and conduct regional failover drills.

## 15. ACK Costs: A Managed Control Plane Can Still Incur Fees

### 15.1 Components to Account For

| Item | ACK Managed Pro | ACK Managed Basic |
| --- | --- | --- |
| **Cluster management fee** | **Yes**, billed hourly by edition, including Pro XL tiers when selected | **No management fee** under current billing |
| **Worker ECS compute** | Separate ECS + disk charges | Separate ECS + disk charges |
| **API Server CLB** | Separate cloud resource charges | Separate cloud resource charges |
| **Public API EIP/NAT** | Per provisioned/used resources | Same |
| **Application ALB/CLB/NLB** | Per product and traffic | Same |
| **CNI/VPC egress, storage, backup** | May incur NAT, EIP, cloud disk, NAS, OSS fees | Same |
| **SLS/Prometheus/APM/ACR** | Depends on enabled services, retention, and usage | Same |

**ACK Managed control plane does not mean free.** With Pro, the customer pays a **cluster management fee**, whereas the managed master infrastructure is not billed as self-operated customer master ECS instances. In the legacy Dedicated model, master nodes are customer ECS instances and incur compute charges.

### 15.2 Estimation Formula

~~~text
TCO_ACK_30_days =
    Cluster_management_fee_per_hour × billable_hours
  + Sum(ECS_worker_instance_hourly_price × worker_hours)
  + Cloud_disk_snapshot_NAS_OSS
  + API_Server_CLB_EIP_NAT
  + ALB_and_public_network
  + SLS_Prometheus_ACR_and_monitoring
  + Managed_database_and_other_dependencies

Do not estimate cost by merely multiplying Pod count by ECS price.
~~~

**Purely hypothetical example**, 30 days = 720 hours, a Pro cluster with a management fee of **0.08 USD/hour**, three ECS workers at **0.10 USD/hour/worker**:

~~~text
Management: 720 × 0.08 = 57.60 USD/month
ECS workers: 3 × 720 × 0.10 = 216.00 USD/month
Total of those two items = 273.60 USD/month
Excludes CLB, disks, NAT, ALB, Internet egress, SLS, and other products.
~~~

**Do not treat illustrative USD figures as current pricing.** Use the **Alibaba Cloud Pricing Calculator**, **Cost Insights**, and the **Expenses and Costs** console to verify exact edition, region, worker type, and billing method. After stopping/deleting workloads, remaining worker nodes, CLB, NAT, EIPs, logs, or disks **can still incur charges**. Deleting a cluster requires checking auxiliary resources and data to retain.

## 16. Lab Exercise: Defining Management Boundaries for orders-api

**Lab context:** the team builds an orders-api system on Alibaba Cloud Singapore with ACK Managed Pro, two vSwitches across two zones, a public ALB, managed RDS, OSS for files, and three stateless Pods.

### 16.1 Tasks

1. Draw a diagram containing **kube-apiserver, etcd, scheduler, controller-manager, CCM, API CLB**, two ECS nodes, kubelet/containerd, CNI, CoreDNS, CSI, ALB, and RDS/OSS.
2. Build an assignment table across **Alibaba Cloud / Platform / Developer / Security / DBA** for any 10 components; clearly state who modifies parameters and who has log read permissions.
3. Explain why **kubectl apply succeeds** while two Pods can remain **Pending** due to insufficient node CPU.
4. Describe what happens when the **API Server temporarily loses connectivity**: what can keep running, and what becomes hard to update? Do not answer "the cluster definitely stops."
5. Propose a configuration for **private API endpoint**, namespace-scoped RAM/RBAC, kubeconfig rotation, and auditing to avoid opening public 6443 to all IPs.
6. Choose appropriate PDB/replicas/topology so that when one ECS node undergoes maintenance, the API keeps serving.
7. Plan a **control-plane upgrade + node-pool upgrade** including precheck, rollback/DR plan, and deprecated API checks.
8. Design a dashboard covering **API 5xx/p99, etcd latency, Pending Pods, Node Ready, ALB 5xx, RDS connections, SLS audit, and hourly cost**.
9. Design backup/restore for **manifests + RDS data + PVCs if any**, and test recovery in another environment.
10. Calculate an illustrative TCO per Section 15; explain why a **managed control plane** does not eliminate ALB/NAT/ECS/disk charges.

### 16.2 Read-Only Verification

A lab team with appropriate permissions can run:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get ns
kubectl get pods -n team-a -o wide
kubectl get deploy -n team-a
kubectl get events -n team-a --sort-by=.metadata.creationTimestamp
kubectl get pdb -n team-a
kubectl auth can-i list pods -n team-a
kubectl auth can-i create clusterrolebindings
~~~

The **kubectl auth can-i** checks only evaluate permissions of the **current identity** without modifying the cluster. These commands are not enough to confirm Internet traffic or backup recovery works; add **application probes**, auditing, and lab drills. Do not run **drain/delete node, delete namespace, or modify CLB** without explicit approval.

### 16.3 Suggested Answers

- **ACK Managed handles the control plane**, while the customer handles workloads and most node/network/security decisions; managed node pools only automate configured portions.
- **API Server** authenticates/authorizes and accepts resources; **etcd** stores state, **scheduler** selects nodes, and **kubelet** starts containers. API acceptance does not guarantee Pods are Ready.
- **Control plane HA** uses managed replicas, whereas **application HA** requires multiple Pods/nodes/zones, readiness/PDB, load balancing, and healthy data backends.
- **RAM + RBAC** are two layers; ServiceAccounts are granted per-workload permissions. Exposed kubeconfigs must be revoked, not just by deleting the RAM user.
- **API Server CLB** is not the application ALB; incorrect ACL changes can block both private and public endpoints.
- **Cluster upgrades** must go through ACK with prechecks and controlled node upgrade steps. Deprecated APIs in manifests/webhooks must be remediated by the development team.
- **Managed etcd does not back up invoice data in RDS/PVCs**; application/data backups, RPO/RTO, and restore drills are still required.

## 17. Thinking Traps to Avoid

| Misconception | Reality |
| --- | --- |
| "Managed means Alibaba Cloud fixes every failing Pod." | The customer is responsible for images, configs, readiness, and application logic |
| "Control plane and worker nodes are the same layer." | API/etcd/scheduler manage state; workers run containers |
| "ACK Managed makes all of Kubernetes free." | Pro has a cluster management fee, and both Basic/Pro incur cloud resource charges |
| "Deleting the API Server CLB is fine because ACK will recreate it." | Documentation warns you can lose the API Server and face difficult/impossible recovery |
| "Kubernetes HPA creates nodes automatically." | HPA scales Pods; node pools/virtual capacity must supply compute |
| "If the API Server is private, all application data is private." | Ingress, Services, RDS/OSS, and worker egress have their own networks/permissions |
| "A Running Pod proves the application is healthy." | Requires readiness probes, application metrics, and synthetic transactions |
| "3 etcd replicas serve as application data backup." | etcd HA protects cluster state, not PVC/RDS/OSS backups |
| "Deleting a RAM user revokes old kubeconfigs." | Kubeconfigs must be revoked and RBAC bindings cleaned up |
| "Pro Auto Mode means no SRE is needed." | Customers still manage workloads, networking, IAM, DR, and incident response |
| "Upgrading the control plane automatically fixes deprecated charts." | Application teams must check API compatibility and rollouts |

## 18. Official Alibaba Cloud Documentation

The following pages are appropriate reference sources for this lesson, based on documentation published up to November 2026. Before production, verify edition, Kubernetes version, region, quotas, upgrade schedule, and current pricing:

- [ACK — What is Container Service for Kubernetes?](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/what-is-ack) — ACK Managed architecture, control plane components, Pro/Basic/Dedicated.
- [ACK — Compare cluster types](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/ack-cluster-overview/) — managed/dedicated, SLA, reserved control plane.
- [ACK — Shared responsibility model](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/shared-responsibility-model) — infrastructure, nodes, applications, supply-chain, and kubeconfig.
- [ACK — High availability architecture](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration) — API Server/etcd replicas and data-plane HA.
- [ACK — Security architecture overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/security-system-overview) — TLS/certificates, RBAC, and runtime security.
- [ACK — Configure API Server access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-network-acls-for-the-api-server-of-an-ack-cluster) — private CLB, public EIP, port 6443, and shared ACL.
- [ACK — API Server node connection by domain name](https://www.alibabacloud.com/help/en/ack/product-overview/announcement-of-link-switching-for-node-access-to-the-control-plane-in-ack-managed-clusters) — PrivateZone and node DNS requirements.
- [ACK — Grant RAM/RBAC permissions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles) — two-layer authentication/authorization.
- [ACK — Revoke kubeconfig](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/revoke-a-kubeconfig-credential) — offboarding, handling exposed credentials.
- [ACK — Upgrade clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/) — precheck, control plane/node pools.
- [ACK — Version-skew update 2026](https://www.alibabacloud.com/help/en/ack/product-overview/product-announcement-announcement-changes-on-optimization-of-ack-cluster-upgrade-strategy) — rules effective 07/07/2026.
- [ACK — Best practices for container observability](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/observability-best-practices) — control/data/application metrics and Prometheus/SLS.
- [ACK — Cluster audit logs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/work-with-cluster-auditing) — API audit and log storage costs.
- [ACK — Back up and restore applications](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster) — app resources/PVC backup.
- [ACK — Billing for ACK managed clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing) — Pro management fee and cloud resources.
- [ACK — ACK Pro reserved control plane](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/ack-pro-provisioned-control-plane) — Pro XL/2XL/4XL.
- [ACK — Auto Mode overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-mode-overview/) — node and control plane automation under the new model.
