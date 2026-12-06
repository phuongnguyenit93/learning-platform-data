# Separation of Responsibilities Between Infrastructure Provisioning and Application Orchestration

## Why Is Separation of Responsibilities Necessary?

An application running on Kubernetes depends on multiple layers: cloud networking, subnets, firewalls, the cluster control plane, node pools, the container network interface (CNI), storage drivers, DNS, ingress, identity, registries, and finally workloads such as Deployment, Service, Job, or CronJob. These layers are typically created and operated by different tools, controllers, and responsible teams.

Without a clear separation of responsibilities, a single resource can be managed by multiple systems simultaneously. For example, Terraform might create a Deployment while a GitOps controller also applies a manifest for that same Deployment; or an application team might modify a node pool directly while the platform team manages node pools using Infrastructure as Code (IaC). The result can be configurations continuously overwriting each other, hard-to-explain drift, unintended deletions, or incidents where ownership is difficult to determine.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, understanding the boundary between infrastructure provisioning and application orchestration is essential for deploying workloads through a repeatable process. Infrastructure provides the runtime environment and compute capacity; Kubernetes orchestrates the desired state of the application within that environment. The two layers need to interact through a clear handoff contract covering endpoints, identity, networking, storage, policies, and readiness states.

## 1. Three Common Layers of Responsibility

The workflow can be divided into three coordinating layers:

1. **Infrastructure provisioning:** creating the cloud or datacenter resources required for the cluster and foundational dependencies.
2. **Cluster platform operations:** installing, configuring, and maintaining shared components within Kubernetes.
3. **Application orchestration:** declaring and maintaining workloads, network policies, configurations, access permissions, and serving behavior for each application.

~~~mermaid
flowchart TB
    I[Infrastructure provisioning<br/>VPC, network, cluster, node pools, IAM, disks]
    P[Cluster platform<br/>CNI, CSI, DNS, ingress, metrics, policy, GitOps]
    A[Application orchestration<br/>Namespace, Deployment, Service, Job, HPA]
    U[Users and dependent systems]
    I -->|Cluster and infrastructure contract| P
    P -->|Platform services and workload contract| A
    A --> U
~~~

This is a common division of responsibilities, not a mandatory organizational structure. A small organization may assign multiple layers to the same team; what matters is that ownership, change permissions, and handoff interfaces remain clear.

## 2. What Is Infrastructure Provisioning Responsible For?

Infrastructure provisioning creates and manages the resources underneath Kubernetes. Depending on the environment, the scope may include:

- VPCs/VNets, subnets, route tables, NAT gateways, firewall rules, and foundational load balancers.
- Managed Kubernetes control planes or self-managed control plane server clusters.
- Node pools, instance groups, machine sets, autoscaling groups, and machine types.
- IAM roles, cloud identities, OIDC providers, KMS keys, and permissions for nodes/control plane.
- Registries, object storage, disks, file shares, and cloud services consumed by workloads.
- DNS zones, certificate integration, private endpoints, and connectivity to external systems.
- Quotas, budgets, tagging, and account- or subscription-level policies.

IaC tools such as Terraform or OpenTofu describe infrastructure resources in configurations that can be reviewed, applied, and state-tracked. A provisioning pipeline typically includes plan, review, apply, and output verification steps. IaC helps reproduce environments and detect discrepancies between declared configurations and actual resources.

### Infrastructure Provides Capacity, Not Application Business Logic

A node pool can specify machine types, minimum/maximum node counts, CPU architectures, or availability zones. Infrastructure should not decide whether an API needs three replicas or how many messages per minute a worker should process. Those requirements belong to Kubernetes workload and autoscaling configurations, even though they may indirectly affect node capacity demand.

Examples:

| Requirement | Typically Responsible Layer |
|---|---|
| Create a dedicated subnet for the cluster | Infrastructure |
| Create a managed Kubernetes cluster | Infrastructure |
| Create a GPU node pool | Infrastructure/platform |
| Install CNI and configure Pod networking | Platform |
| Create a StorageClass using a CSI driver | Platform |
| Create a namespace for an application | Platform or application team depending on governance model |
| Declare a three-replica Deployment | Application orchestration |
| Configure HPA based on CPU or queue depth | Application orchestration |
| Declare application Service and NetworkPolicy | Application orchestration |

Some cloud providers bundle multiple steps into a managed cluster service. Even when the provider automates part of the setup, it is still necessary to know which resources belong to the cloud provider, which parts belong to the platform team, and which parts are owned by the application.

## 3. What Is the Cluster Platform Responsible For?

After a cluster is created, platform components enable Kubernetes to run workloads:

- **CNI:** assigns Pod network addresses and enforces connectivity between Pods, nodes, or external networks depending on the implementation.
- **CoreDNS or equivalent DNS:** resolves Service names and domain names according to cluster configuration.
- **CSI driver:** integrates storage backends with PersistentVolumes and PersistentVolumeClaims.
- **Ingress controller/Gateway:** receives and routes external traffic to Services.
- **Metrics pipeline:** collects shared resource metrics and telemetry.
- **Admission and policy:** validates or mutates objects before they are persisted in the API server.
- **GitOps controller:** synchronizes manifests from approved configuration sources.
- **Certificate and identity integration:** provides mechanisms to issue, rotate, and verify identities/certificates.

These components are typically shared, cluster-scoped, or affect multiple namespaces. Therefore, the platform team usually manages their versions, configuration, capacity, upgrades, and compatibility.

Applications consume platform services through interfaces such as StorageClass, IngressClass, GatewayClass, ServiceAccount, namespace labels, admission policies, or telemetry collector endpoints. Applications do not need to install their own CNI or CSI driver per Deployment.

## 4. What Is Application Orchestration Responsible For?

The application layer declares the desired state of workloads via the Kubernetes API:

- Deployment, StatefulSet, DaemonSet, Job, and CronJob.
- Pod template, container image, command, environment, and resource requests/limits.
- Replica counts, rollout strategies, probes, and termination grace periods.
- Service, Ingress/Gateway routes, and discovery configurations.
- ConfigMaps, Secret references, and volume claims.
- HPA, PDB, affinity, topology spread, tolerations, and priority.
- NetworkPolicy and ServiceAccount/RBAC within granted boundaries.

Kubernetes controllers continuously compare actual state with desired state. If a Deployment requests three replicas but only two Pods are Ready, the Deployment/ReplicaSet controller creates or replaces Pods to move toward the target. This is the reconciliation loop of the orchestration layer.

The application team must define how the workload operates: which image runs, which configurations are referenced, how many replicas are needed, what defines Ready, where traffic flows, and how in-flight requests are handled during shutdown.

## 5. Ownership Matrix and Change Permissions

An ownership matrix prevents two systems from managing the same resource simultaneously:

| Resource | Typical Owner | Interface for the Next Layer |
|---|---|---|
| VPC, subnets, routes, base firewalls | Infrastructure team | Network ID, CIDR, routes, and security contract |
| Kubernetes cluster and node pools | Infrastructure/platform | Cluster endpoint, version, node capacity |
| IAM/OIDC/KMS for the cluster | Infrastructure/security | Roles, issuer, trust policy, and identity contract |
| CNI, CSI, DNS, ingress controller | Platform team | Network, StorageClass, DNS, and ingress class |
| Namespaces, quotas, baseline policies | Platform team or delegated owner | Provisioned namespace and quota |
| Deployment, Service, Job, HPA | Application team/GitOps | Workload status and service endpoint |
| ConfigMap/Secret reference | Application owner; secret values may be managed by security/secret platform | Version or secret reference |
| Managed database service | Database/platform team | Endpoint, identity, schema contract |
| Database schema and migrations | Application/data owner | Migration version and compatibility contract |

The matrix must be backed by actual access permissions. If an application team is allowed to edit namespace labels used by policies, they could accidentally or intentionally alter network boundaries. If an application pipeline has cluster-admin privileges, a manifest error could impact the entire cluster. Grant least-privilege permissions scoped to the required namespaces and resources.

### A Resource Should Have Only One Primary Source of Management

A Kubernetes object should not be continuously reconciled by Terraform, a Helm release, and a GitOps controller at the same time without a clear ownership design. Terraform can be used to install the GitOps controller or create cluster bootstrap resources, then hand workload namespaces over to GitOps. After handoff, avoid leaving Terraform managing the same Deployment that GitOps reconciles.

Similarly, do not let two GitOps controllers watch manifest paths containing the same objects without an explicit ownership boundary. Multiple tools can coexist in a cluster, but their resource scopes must remain separate.

## 6. Handoff Contract Between Infrastructure and Applications

After provisioning infrastructure, the pipeline should output the details needed by platform and application workflows. This forms the contract between layers.

Example handoff information:

| Information | Purpose | Requirements |
|---|---|---|
| Cluster name/context and API endpoint | Connect to the right cluster | Distinguish environments and restrict permissions |
| CA/certificate trust | Verify the API server | Secure distribution and rotation management |
| Kubernetes version | Select compatible APIs and charts | Track support lifecycle |
| OIDC issuer/workload identity | Bind ServiceAccounts to cloud identities | Trust policy restricted by namespace and subject |
| Node pool labels/taints/capacity | Workload scheduling | Contract on node types and availability |
| StorageClass | Request volumes | Describe performance, topology, reclaim, and expansion |
| IngressClass/GatewayClass | Expose services | Define DNS, certificate, and routing owner |
| DNS zone/domain | Create application endpoints | Naming conventions and update permissions |
| Registry endpoint/pull permission | Pull images | Least-privilege pull access and image control |
| Metrics/log/trace endpoint | Export telemetry | Protocol, port, auth, and retention |

Do not pass broadly privileged kubeconfigs, private keys, cloud secrets, or long-lived tokens as ordinary outputs. Pipelines should use workload identity or short-lived credentials and distribute secrets through controlled channels.

### Example Non-Secret Infrastructure Output

~~~yaml
platformContract:
  environment: staging
  cluster:
    name: orchestration-staging
    apiEndpoint: https://api.staging.example.internal
    kubernetesVersion: "1.31"
    oidcIssuer: https://issuer.example.internal/cluster/staging
  networking:
    podCidr: 10.80.0.0/16
    serviceCidr: 10.96.0.0/16
    ingressClass: public-nginx
  storage:
    defaultStorageClass: fast-rwo
  telemetry:
    otlpGrpcEndpoint: otel-collector.observability.svc:4317
~~~

This is an illustrative contract. Actual values depend on the cluster and provider. The contract can be stored in pipeline artifacts, a parameter store, or a controlled configuration repository. Do not write credentials into this file.

## 7. Cluster Provisioning and Platform Bootstrap Workflow

A workflow is typically divided into stages with clear completion conditions:

1. **Provision network:** create VPC/VNet, subnets, routes, firewalls, and private connectivity.
2. **Provision identity:** create roles, policies, OIDC trust, and required permissions for the control plane/nodes.
3. **Provision cluster:** create the control plane, node pools, API endpoint, and cluster identity.
4. **Wait for cluster API:** verify that the API server is reachable and bootstrap identity works.
5. **Install/verify CNI:** install or verify the network plugin per cluster procedure; wait for nodes and Pod networking to reach the required state.
6. **Install/verify storage:** install or verify the CSI driver, StorageClass, and volume provisioning/mounting capability.
7. **Install shared services:** DNS, ingress/gateway, metrics, certificate, and policy controllers.
8. **Bootstrap delivery:** install the GitOps controller or connect the deployment pipeline.
9. **Create tenant boundary:** create namespaces, quotas, baseline RBAC, and NetworkPolicies.
10. **Deploy and verify application:** apply workload manifests and monitor readiness, Service endpoints, health, dependencies, and telemetry.

~~~mermaid
flowchart TD
    N[Network and identity] --> C[Create cluster and node pools]
    C --> R[Verify API and bootstrap identity]
    R --> F[Install or verify CNI]
    F --> N[Verify nodes and Pod networking]
    N --> S[Install or verify CSI and shared services]
    S --> G[Bootstrap GitOps or delivery pipeline]
    G --> T[Create namespaces and tenant policies]
    T --> A[Deploy application workloads]
    A --> V[Verify health, routes and telemetry]
~~~

Order matters because many resources depend on one another. On some managed clusters, CNI is pre-installed or bootstrapped alongside nodes; on self-managed clusters, nodes may not become Ready until CNI is configured. Therefore, the first gate verifies the API and bootstrap permissions, then installs/verifies CNI before requiring nodes and Pod networking to be Ready. PVCs require CSI and a StorageClass; custom resources require their CRDs to be installed first; the GitOps controller requires the cluster API and access to configuration sources.

## 8. Readiness Gates Between Stages

A pipeline should not merely check that an apply command returns exit code 0. Each stage needs a readiness gate confirming the conditions that subsequent stages depend on.

| Gate | Example Verification Condition | If Not Met |
|---|---|---|
| Network ready | Routes, firewalls, and private endpoints are correct | Halt cluster creation or connectivity |
| Cluster API ready | API server responds and authentication succeeds | Bounded retry, inspect control plane |
| CNI ready | Pod network works across nodes | Do not deploy network-dependent workloads |
| Node ready | Nodes are Ready with correct allocatable capacity and taints after CNI setup | Check bootstrap, IAM, CNI, and capacity |
| CSI ready | Driver is healthy; StorageClass and test PVC work | Halt workloads requiring persistent storage |
| DNS ready | Pods resolve Service names and required domains | Check CoreDNS, upstream DNS, and policies |
| Ingress ready | Controller/Gateway accepts routes and issues certificates | Do not advertise application endpoints yet |
| GitOps ready | Controller syncs sources and reports healthy status | Do not hand over workload ownership |
| Application ready | Replicas are available, endpoints are correct, and smoke tests pass | Hold rollout incomplete, investigate errors |

Readiness gates need timeouts and actionable error details. Infinite retries can mask configuration failures; skipping gates can cause platform-layer failures to surface as application errors.

## 9. Integrating Infrastructure as Code with GitOps

IaC and GitOps share the goal of declarative state management, yet typically manage different resource layers:

- IaC manages cloud/datacenter resources and may manage certain required bootstrap resources.
- A GitOps controller watches a configuration repository or artifact and reconciles Kubernetes resources into the cluster.
- Helm/Kustomize render or package Kubernetes manifests; they do not replace a GitOps controller on their own.
- CI pipelines build, test, scan, and publish images/artifacts; CD/GitOps brings approved versions into environments.

A common workflow:

1. The IaC pipeline creates or updates the cluster and outputs the platform contract.
2. The bootstrap pipeline connects to the cluster and installs the GitOps controller.
3. The GitOps controller watches the platform repository to install CNI/CSI or shared services if they were not installed in an earlier stage.
4. The platform repository creates namespaces, quotas, baseline policies, and shared interfaces.
5. The application repository declares the application's Deployment, Service, ConfigMap references, HPA, and NetworkPolicy.
6. The GitOps controller reconciles application resources; the pipeline checks sync/health status and runs smoke tests.

GitOps is not strictly required for every environment. A CD pipeline can apply manifests directly. Whichever approach is chosen, there must be a defined source of truth, an audit trail, access control, and a rollback mechanism.

### Example Repository Boundaries

| Repository | Contents | Owner |
|---|---|---|
| infrastructure-live | Network, cluster, node pools, IAM, storage backends | Infrastructure |
| cluster-platform | CNI/CSI, DNS, ingress, metrics, policies, GitOps bootstrap | Platform |
| application-catalog | Deployment, Service, HPA, PDB, app NetworkPolicy | Application team |
| application-config | Environment-specific Kustomize overlays or Helm values | Application/platform per governance |

Repository names are illustrative. An organization may combine them into a monorepo, while still separating directories, write permissions, and pipelines by ownership.

## 10. Synchronizing Changes by Dependency

Infrastructure changes can affect workloads even when application manifests do not change. Examples:

- Changing a node pool can cause Pods to be rescheduled onto different nodes.
- Changing CIDRs or CNI can affect Pod IPs and network policies.
- Changing a StorageClass or CSI driver can affect volume provisioning/mounting.
- Changing the OIDC issuer or IAM trust policy can break workload identity permissions.
- Changing an ingress controller or load balancer can alter traffic paths.
- Upgrading the Kubernetes version can break deprecated APIs or change admission behavior.

Before making changes, identify dependencies, ordering, and blast radius. Some changes may require migration or dual-running rather than immediate replacement.

### Changing the Cluster Version

A cluster upgrade workflow typically requires:

1. Checking the target Kubernetes version and deprecated/removed APIs.
2. Checking compatibility of CNI, CSI, ingress, admission, metrics, and GitOps controllers.
3. Verifying compatible node images/runtimes and add-ons.
4. Upgrading the control plane per the provider or cluster lifecycle tool procedure.
5. Upgrading node pools with an appropriate strategy, draining and replacing nodes safely.
6. Monitoring Pod disruption, PDBs, volume attachments, and request errors.
7. Running smoke tests and checking APIs and workloads after the upgrade.

Do not upgrade the control plane and all add-ons/nodes simultaneously without a compatibility plan. Separating stages helps pinpoint the failing layer and reduces rollback scope.

## 11. HPA and Cluster Autoscaler Belong to Different Layers

Autoscaling clearly illustrates coordination between applications and infrastructure:

- **HPA** adjusts workload replica counts based on metrics.
- **Scheduler** finds suitable nodes for new Pods.
- **Cluster Autoscaler or a node provisioning controller** can add nodes when Pods cannot be scheduled due to insufficient capacity and a matching node group exists.
- **Infrastructure provider** provisions new VMs or nodes as requested by the node provisioning layer.

~~~mermaid
flowchart TD
    L[Application load or queue backlog] --> H[HPA changes desired Pod replicas]
    H --> S[Scheduler places Pods]
    S -->|Capacity available| P[Pods start and become Ready]
    S -->|No suitable capacity| N[Node autoscaler/provisioner]
    N --> I[Infrastructure creates node capacity]
    I --> S
~~~

HPA does not create VMs or scale node pools directly. Cluster Autoscaler does not decide how many replicas an application needs based on request rate; it reacts to unschedulable Pods and node group constraints. A node provisioning controller may use Pod requirements to select machine types, yet still operates at the capacity layer.

If HPA scales up while the node pool has already reached its maximum, Pods may remain Pending. If new nodes take a long time to bootstrap, capacity arrives late. When designing autoscaling, configure appropriate replica limits, node capacity, cloud quotas, startup times, and warm capacity.

## 12. Networking and Storage: Interfaces Between Platform and Workloads

Applications should consume networking and storage through interfaces published by the platform:

| Interface | Platform Responsibility | Application Declaration |
|---|---|---|
| Service networking | CNI, Service dataplane, and DNS | Service, port, selector |
| Ingress/Gateway | Controller, load balancer, certificate integration | Ingress/Gateway route and hostname |
| Persistent storage | CSI driver, StorageClass, backend policy | PVC, access mode, size, and volume mount |
| Network isolation | CNI policy enforcement and baseline | NetworkPolicy for application flows |
| External egress | NAT, firewall, proxy, or egress gateway | Required dependencies and ports |

Applications should not create cloud firewall rules or edit route tables per Pod when the platform provides an interface. Conversely, the platform should not need to know every internal business endpoint of an application; the application team must declare required dependencies and flows via the contract.

### Example PVC Consuming a StorageClass

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: catalog-data
  namespace: catalog
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-rwo
  resources:
    requests:
      storage: 20Gi
~~~

This manifest requests a 20 GiB volume through the `fast-rwo` StorageClass. The platform team is responsible for providing the appropriate StorageClass and CSI driver; the application team declares the capacity and how the workload uses the claim. Reclaim policy, snapshots, encryption, topology, and backups should be agreed upon in the storage contract.

## 13. Identity and Permissions Across Layers

At least three types of identity should be distinguished:

- **Human/operator identity:** users or pipelines authorized to create clusters, modify infrastructure, or deploy workloads.
- **Kubernetes ServiceAccount:** the Pod's identity when calling the Kubernetes API or integrating with workload identity.
- **Cloud workload identity:** the identity a Pod uses to access cloud services such as object storage, databases, or secret managers.

Do not place cloud administrator credentials inside application containers. Grant infrastructure permissions to the infrastructure pipeline, namespace/resource-scoped Kubernetes permissions to the application pipeline, and least-privilege cloud permissions to ServiceAccounts that need external service access.

Example ServiceAccount bound to a workload:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: analytics
automountServiceAccountToken: false
~~~

This example disables automatic mounting of the Kubernetes API token for Pods using the ServiceAccount when the workload does not need to call the Kubernetes API. If cloud workload identity is needed, how annotations/labels or projected tokens are attached depends on the provider and integration; do not copy a cloud-specific configuration across every cluster blindly.

Kubernetes RBAC and cloud IAM are two separate permission layers. A ServiceAccount with Kubernetes RBAC permission to read Pods does not automatically gain permission to read a cloud bucket; similarly, an IAM policy allowing bucket reads does not grant permission to view Kubernetes Secrets.

## 14. Managing Configuration and Secrets Through Pipelines

The infrastructure pipeline typically creates identities, secret managers, KMS keys, and service endpoints. The application pipeline references required configurations using ConfigMaps, Secrets, or external secret integrations.

Principles:

- Never pass secrets through pipeline logs, command lines, or unprotected artifacts.
- Use secret managers and workload identity whenever possible to avoid static credentials.
- Separate non-sensitive configuration from secret values.
- Version ConfigMap/Secret references when reproducible rollbacks are needed.
- Define the owner of credential rotation and when workloads reload them.
- Do not let both IaC and GitOps overwrite the same Secret object without a clear ownership design.

When rotating credentials, verify the sequence: create the new version, grant workload access, update the reference, verify the application works with it, and only then revoke the old version. For databases, account for old and new application versions running concurrently during a rolling update.

## 15. Separating CI, CD, and GitOps

CI and CD generally serve different goals:

- **CI:** builds, tests, scans, generates SBOMs, signs images, and publishes immutable artifacts.
- **CD:** selects approved artifacts, renders manifests, deploys, and verifies outcomes.
- **GitOps reconciliation:** continuously compares cluster state against the configuration source and corrects drift per policy.
- **Infrastructure pipeline:** modifies cloud/cluster resources via IaC plan/apply and manages state.

A workflow can use image digests to ensure staging and production run the exact same image content. Manifests are updated via pull request or release commit; the GitOps controller reconciles only after the change is merged/approved.

Do not let CI build an image and push a mutable tag assuming every cluster will pull identical content. Store the digest, source commit, build ID, and release metadata to link artifacts to each deployment.

### Example End-to-End Workflow

~~~text
Source commit
    |
    v
CI: test -> build -> scan -> sign -> publish image digest
    |
    v
Update application deployment config
    |
    v
Review and approve release change
    |
    v
GitOps/CD applies Kubernetes manifests
    |
    v
Kubernetes controllers reconcile workload
    |
    v
Readiness, smoke test, metrics and rollout verification
~~~

Infrastructure changes have a separate pipeline with plan/review/apply and readiness gates. If a release requires both infrastructure and application changes, the release pipeline must coordinate dependencies between both pipelines and record results at each step.

## 16. Drift and Handling Layer Discrepancies

Drift occurs when actual state diverges from managed configuration. Drift can arise across multiple layers:

| Layer | Drift Example | Detection Method |
|---|---|---|
| Cloud infrastructure | Firewall rule modified outside IaC | IaC plan, cloud config audit |
| Cluster | Node pool or cluster setting differs from desired state | Provider API, Cluster API, or IaC plan |
| Platform add-on | CNI/CSI version changed manually | GitOps sync status, chart/version inventory |
| Application | Replica count or image modified via `kubectl edit` | GitOps diff, rollout history, admission/audit logs |
| Identity | IAM trust policy or RBAC permissions widened | IAM review, Kubernetes audit logs |

If GitOps automatically corrects drift, that is expected reconciliation behavior when Git is the source of truth. If a manual change was an emergency fix, update the declarative source once stabilized so the controller does not revert the system to the old configuration.

Do not run concurrent applies from multiple pipelines against the same IaC state or the same Kubernetes object ownership. Use state locking, concurrency controls, and resource partitioning to prevent competing changes.

## 17. Failure Domains and Layer-Appropriate Rollback

When a release fails, identify the failing layer before rolling back:

- Image, configuration, or application behavior failure: roll back the application manifest/image revision.
- Platform add-on failure: roll back the chart/version or add-on configuration per platform procedure.
- Cluster/node pool failure: restore node capacity or use cluster lifecycle procedures.
- Cloud network/IAM/storage failure: roll back or fix IaC according to state and dependencies.
- Database schema/data failure: use a migration strategy, backups, or forward-fix; rolling back a Deployment does not automatically reverse data changes.

Rolling back one layer can make another layer incompatible. For example, rolling back a CNI version may be incompatible with a newer Kubernetes version; rolling back an application may be incompatible with an already-migrated database schema. Maintain a compatibility matrix and recovery order.

### Distinguishing Application Rollback from Infrastructure Rollback

| Action | Scope | Primary Risk |
|---|---|---|
| Rollback Deployment revision | Pod template and ReplicaSet | Incompatible configuration/DB schema |
| Revert GitOps commit | Kubernetes manifests managed by GitOps | Controller reconciles multiple resources back |
| Rollback Helm release | Release resources managed by Helm | CRDs or hooks may not automatically reverse |
| Revert IaC change | Cloud resources in state | Changes may be destructive or irreversible |
| Replace node pool | Capacity and node lifecycle | Pod disruption, volume detach/attach, and scheduling |

Do not use `terraform destroy` as a way to roll back an application release. IaC destroy can delete shared resources or persistent data. Review plans and dependencies before any potentially destructive change.

## 18. Upgrading and Tearing Down Environments in Dependency Order

Creating an environment moves from infrastructure up to applications. Decommissioning an environment typically moves in reverse order:

1. Stop scheduled creation of new workloads and public traffic.
2. Complete or gracefully stop Jobs/workers and background workloads.
3. Remove application resources managed by GitOps/CD.
4. Confirm retained data is backed up/exported; determine PVC and database retention.
5. Remove platform add-ons and shared services in dependency order.
6. Delete node pools and the cluster.
7. Delete network/storage/identity resources only when no consumers remain.

Actual ordering depends on managed services and retention policies. Resources such as snapshots, databases, or buckets may need to be retained after the cluster is deleted. Do not let cluster cleanup automatically delete business data without checking ownership and retention rules.

## 19. Coordination Process for Cross-Layer Changes

A cross-layer change should have a change record containing:

- Goal and rationale for the change.
- Which layer owns each resource and who is responsible.
- Pre/post dependencies and affected contracts.
- Deployment plan, readiness gates, and observation window.
- Rollback or forward-fix procedures for each layer.
- Data requiring backup and success verification criteria.

Example of adding a GPU node pool:

1. Infrastructure provisions the node pool, IAM, and appropriate quotas.
2. Platform configures labels/taints, autoscaler, and verifies nodes are Ready.
3. The application team declares `nodeSelector`/affinity, tolerations, and resource requests for the GPU workload.
4. The scheduler places Pods onto matching nodes.
5. Metrics confirm GPU utilization and workload throughput.
6. If scheduling fails, inspect node labels/taints, device plugins, quotas, and Pod requests at the appropriate layer.

Example of adding a managed database:

1. Infrastructure/database platform creates network connectivity, endpoint, identity, and backup policy.
2. Security/platform provisions workload identity and secret reference.
3. The application team updates connection config, TLS, timeouts, and migrations.
4. NetworkPolicy/egress gateway permits the required flow.
5. Smoke tests verify connectivity and permissions.
6. Metrics/traces/logs verify query latency and error rates.

## 20. End-to-End Workflow Observability

To investigate a cross-layer release, maintain a consistent correlation ID or release ID across pipelines, IaC plans, Git commits, image digests, GitOps syncs, and Kubernetes workloads.

Record:

- Infrastructure run ID and IaC commit.
- Cluster name, Kubernetes version, and node pool revision.
- Platform add-on versions and GitOps commit.
- Application release ID, image digest, and manifest revision.
- Deployment revision, rollout status, and smoke test results.
- Metrics/logs/traces within the deployment window.

If a new node fails to join the cluster, check infrastructure provisioning logs, cloud IAM, bootstrap output, and kubelet/node Events. If a Pod is Pending due to no matching nodes, check scheduler Events, Pod requests, node labels/taints, and autoscaler logs. If a Pod is running but cannot reach the database, check Service/DNS, NetworkPolicy, egress routes, IAM/credentials, and request traces.

## 21. Common Integration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Both Terraform and GitOps manage the same Deployment | Two controllers overwrite state | Assign a single owner and separate resource scopes |
| Application pipeline uses cluster-admin | A broken manifest can impact the entire cluster | Least-privilege RBAC per namespace and resource |
| Deploying apps before CNI/CSI/DNS are ready | Pending Pods, mount failures, or broken Service DNS | Use platform readiness gates |
| HPA scales Pods up when node pool is out of capacity | Pods stay Pending despite higher desired replicas | Coordinate HPA, node autoscaler, and quotas |
| Node pool changes without matching workload tolerations/selectors | Pods fail to schedule on new nodes | Maintain label/taint contracts and test scheduling |
| Uncoordinated IAM/secret rotation | Workloads lose access or dependency calls fail | Versioned rotation process with overlap |
| GitOps source does not pin image digests | Environments may run different image contents | Publish and deploy immutable artifacts |
| Deleting cluster before removing workload/data dependencies | Data loss or orphaned resources failing cleanup | Teardown in dependency order |
| Not recording release metadata | Difficult to correlate pipelines with cluster state | Attach release IDs and store artifact/commit/digest |
| Concurrent pipeline retries against the same state | Race conditions and competing changes | State locking and concurrency controls |

## 22. Workflow Design Checklist

Before putting an integrated workflow into production use, verify:

- Each cloud resource and Kubernetes resource has a single owner.
- IaC state is locked during apply and has a backup/recovery plan.
- The cluster contract publishes endpoints, versions, identities, and platform interfaces.
- CNI, CSI, DNS, ingress, and metrics have readiness gates.
- Application pipelines have least-privilege access and target the correct cluster/namespace.
- GitOps/CD uses reviewed configuration sources and has a drift-handling policy.
- Images are pinned by digest or immutable artifact versions.
- HPA and node autoscalers have clear capacity limits.
- Secrets/identities are scoped per workload and have a rotation procedure.
- Rollback procedures are defined separately for app, platform, and infrastructure layers.
- Teardown retains required data and handles PVCs/databases per retention policy.
- Release IDs link IaC, platform, application, and observability data.

## 23. Self-Check

1. What is infrastructure provisioning responsible for? **Provisioning networks, clusters, node capacity, IAM, and foundational resources needed to give workloads a runtime environment.**
2. What is Kubernetes orchestration responsible for? **Maintaining desired workload state such as replicas, rollouts, Services, Jobs, HPAs, and policies within assigned boundaries.**
3. What role does the platform layer play? **Providing CNI, CSI, DNS, ingress, metrics, policies, and shared interfaces for applications.**
4. Why should Terraform and GitOps not manage the same Deployment? **Both systems can reconcile and overwrite each other's state; a single primary management source is needed.**
5. Does HPA create additional VMs? **No. HPA adjusts replicas; the scheduler places Pods, and a node autoscaler/provisioner can add node capacity.**
6. What should an infrastructure handoff contract contain? **Cluster endpoint/version, identity issuer, node labels/capacity, StorageClass, ingress class, DNS, and telemetry interfaces; no long-lived credentials.**
7. Why are readiness gates needed after cluster creation? **To verify that the API, nodes, CNI, CSI, DNS, and shared services are functional before deploying dependent workloads.**
8. Does rolling back a Deployment reverse database migrations? **No. Database schemas/data require separate migration and recovery strategies.**
9. When deleting an environment, why must workloads be removed before the cluster? **To stop traffic/jobs, preserve data, and delete resources in dependency order before losing the Kubernetes control plane.**

Clear separation of responsibilities allows each layer to evolve at its own pace while coordinating through explicit contracts. Infrastructure supplies resources and capacity; the platform provides shared cluster services; application orchestration declares and maintains workloads. Define owners for every resource, place readiness gates between stages, scope IaC and GitOps appropriately, synchronize changes by dependency, and prepare layer-specific rollbacks. With an end-to-end release ID, operations teams can trace changes from pipelines all the way to the live state of clusters and applications.
