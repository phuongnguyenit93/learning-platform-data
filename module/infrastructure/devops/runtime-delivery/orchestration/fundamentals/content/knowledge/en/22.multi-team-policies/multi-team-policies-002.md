# Distinguishing Logical Organizational Boundaries from Actual Security Isolation

In a Kubernetes cluster, multiple teams may deploy applications together while sharing nodes, networking, the control plane, and storage systems. Namespaces help divide resources by team, environment, or application; RBAC, quotas, and policies govern usage rights. However, placing two teams in two different namespaces does not automatically create two independent security zones.

Logical organizational boundaries answer the question: "Which team owns the resource, who manages it, and what budget is allocated to it?" Security boundaries answer the question: "To what extent can one team read data, call workloads, exhaust resources, or impact another team if their account or workload is compromised?"

These two goals are related but not identical. A separate namespace can help manage ownership and quotas, yet without proper RBAC, network policies, admission controls, and node-level restrictions, a tenant can still affect shared resources or another tenant's workloads.

## 1. Logical Boundaries vs. Security Boundaries

**Logical boundaries** organize resources so multiple teams can work in an orderly fashion. For example, the payments team uses the `payments` namespace, the catalog team uses the `catalog` namespace, and each team follows its own quota and labeling conventions.

**Security boundaries** are a set of technical controls that prevent a principal from exceeding granted permissions. Those controls must cover the API, network, workloads, nodes, data, and shared control plane components.

| Question | Logical Boundary | Security Boundary |
| --- | --- | --- |
| Who owns the resource? | Namespace, labels, annotations, naming convention | RBAC and admission policies determine who can view/modify |
| Who can operate on it? | Team ownership conventions | User/group/ServiceAccount and effective API permissions |
| Can teams see each other? | Dashboards, folders, namespace filters | Authorization, Secret access, and API discovery |
| Can workloads call each other? | Service names and namespaces | NetworkPolicy, CNI enforcement, mTLS, and identity |
| Can a team impact shared resources? | Quotas and operational processes | Admission controls, RBAC, resource governance, and node isolation |
| How far does a compromised workload reach? | Cannot be concluded from namespaces alone | Must evaluate the entire trust boundary and failure domain |

A sound multi-team design uses namespaces as the organizational unit, then adds isolation layers matching each team's trust level and risk profile.

## 2. Namespaces Partition Resources, Not Complete Security Boundaries

A namespace serves as a naming and management scope for many Kubernetes resources such as Pods, Deployments, Services, ConfigMaps, Secrets, Roles, and RoleBindings. Two namespaces can contain identically named resources without conflict.

Namespaces are useful for:

- Separating resources by team, application, or environment.
- Attaching quotas and LimitRanges.
- Applying Pod Security Admission per namespace.
- Attaching NetworkPolicies to workloads.
- Assigning permissions via Roles and RoleBindings.
- Filtering dashboards, logs, and costs by ownership.

However, a namespace does not create a separate control plane, a separate kernel, or automatically block traffic between Pods. Multiple namespaces still share:

- The Kubernetes API server and control plane.
- Worker nodes, kernel, container runtime, and kubelet.
- CNI, DNS, ingress/gateway, and network infrastructure.
- Storage backends, CSI controllers, and certain cluster-scoped resources.
- Shared CRDs, operators, admission webhooks, and controllers.

Some resources are cluster-scoped rather than namespaced—for example, Nodes, PersistentVolumes, StorageClasses, ClusterRoles, ClusterRoleBindings, CustomResourceDefinitions, and many cluster-level policies. Permissions to manage them must be tightly controlled separately.

### 2.1. Default Behavior Should Not Be Mistaken for Network Isolation

If a cluster lacks appropriate NetworkPolicies and the CNI does not enforce a different default, Pods can communicate with other Pods according to the cluster's network configuration. Placing two Pods in different namespaces does not automatically block connections.

Similarly, a Service in the `payments` namespace can be called from the `catalog` namespace if networking and the application permit it. The fully qualified DNS name typically follows this format:

~~~text
<service>.<namespace>.svc.cluster.local
~~~

DNS resolves service addresses; it is not an authorization mechanism.

### 2.2. Pod Creation Permissions Can Expose Same-Namespace Secrets

An easily overlooked point: lacking `get secrets` API permission does not mean a user cannot obtain a Secret. If a principal is permitted to create or modify Pods/Deployments in a namespace, they can declare a Pod that mounts a Secret readable by that workload, depending on admission policies and other safeguards.

Therefore, `create`/`patch` workload permissions in a namespace can be equivalent to using the Secrets that Pods are allowed to reference in that namespace. Do not place Secrets from different trust domains in the same namespace expecting that simply removing `get secrets` is sufficient isolation.

Permissions such as `pods/exec`, `pods/attach`, `pods/portforward`, editing ServiceAccounts, or editing RoleBindings must also be treated as permissions capable of impacting a team's data and workloads.

## 3. Choosing a Multi-Tenancy Model by Trust Level

No single model suits every organization. Determine whether teams trust one another, whether they share data, what compliance requirements apply, and what blast radius is acceptable if one tenant is compromised.

| Model | Organization | Advantages | Risks / Limitations |
| --- | --- | --- | --- |
| Multiple teams in one namespace | Teams share resources and permissions in the same namespace | Simple for small teams and tightly coupled apps | Hard to restrict Secrets, Pod creation, quotas, and ownership across trust domains |
| Dedicated namespace per team | Each team has its own namespace and RoleBindings | Easy to allocate quotas, policies, and ownership | Still shares nodes, kernel, control plane, and network infrastructure |
| Dedicated namespace per team and environment | E.g., `payments-dev`, `payments-prod` | Reduces cross-impact between dev/prod; easier to apply distinct policies | Increases namespace count and requires governance automation |
| Dedicated cluster per trust domain | Separates control plane and worker pools | Stronger isolation at the Kubernetes and node layers | Higher cost, operations, upgrade, and observability complexity |
| Dedicated infrastructure / cloud accounts | Separates clusters, networks, identities, and accounts/projects | Stronger administrative boundaries and smaller blast radius | Higher cost and cross-domain operational overhead |

### 3.1. When Is a Dedicated Namespace Usually Sufficient?

Dedicated namespaces may be suitable when:

- Teams belong to the same organization and have comparable trust levels.
- Workloads do not execute arbitrary code from untrusted users.
- Cluster-admin and node-level permissions belong exclusively to the platform team.
- RBAC, network policies, Pod Security Admission, and quotas are centrally enforced.
- Risks of sharing the kernel, control plane, and nodes are accepted.

### 3.2. When Are Separate Clusters or Infrastructure Needed?

Consider separate clusters or separate accounts/infrastructure when:

- Tenants do not trust each other or run customer-supplied workloads.
- Legal, compliance, or data residency requirements mandate clear separation.
- Workloads require privileged containers, kernel modules, host access, or special infrastructure privileges.
- One tenant could severely disrupt another tenant's availability.
- Control plane administration, CRDs, operators, or admission webhooks need strict isolation.
- Higher operational costs are acceptable to reduce the blast radius.

A separate cluster creates a stronger boundary than a namespace, but you must still verify whether cloud accounts, VPCs/VNets, IAM, registries, DNS, storage, and operational accounts remain shared. A "separate cluster" does not automatically mean the entire underlying infrastructure is independent.

## 4. Building Identities and RBAC per Team

Kubernetes authenticates principals via users, groups, ServiceAccounts, or integrated identity providers. RBAC determines which API actions a principal is allowed to perform.

### 4.1. Role and RoleBinding for Namespaced Permissions

A Role defines permissions within a single namespace. A RoleBinding binds a Role or ClusterRole to a user/group/ServiceAccount in that namespace.

Example allowing the catalog team to view and manage Deployments, Pods, and Services in namespace `catalog-dev`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-developer
  namespace: catalog-dev
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-developers
  namespace: catalog-dev
subjects:
  - kind: Group
    name: team-catalog
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-developer
~~~

The group name in the example must match the group supplied by the identity provider or authenticator. You do not create groups merely by naming them in YAML; identities must be configured at the authentication layer.

A RoleBinding restricts namespaced permissions to the declared namespace. Even if it references a ClusterRole, permissions granted via a RoleBinding remain scoped to that namespace for namespaced resources.

### 4.2. ClusterRole and ClusterRoleBinding Must Be Tightly Controlled

A ClusterRole defines permissions applicable to cluster-level resources or reusable across namespaces. A ClusterRoleBinding binds permissions at the cluster scope.

Do not grant `cluster-admin` to developers or routine workloads. Permissions to manage Nodes, Namespaces, ClusterRoles, ClusterRoleBindings, CRDs, admission webhooks, or StorageClasses can affect the entire cluster.

Separate roles clearly:

- Platform administrators manage clusters, nodes, CNI, CSI, CRDs, and cluster-level policies.
- Namespace/team administrators manage workloads and resources within assigned namespaces.
- Developers deploy and inspect application status within their required scope.
- Application ServiceAccounts receive minimal API permissions, or disable automatic token mounting if Kubernetes API access is unnecessary.

### 4.3. Workload Management Permissions Must Be Treated as Sensitive

When granting `create`, `update`, or `patch` on Deployments/Pods, consider that users may be able to:

- Select a different ServiceAccount within the same namespace.
- Mount Secrets or ConfigMaps.
- Run arbitrary images.
- Add volumes, init containers, or sidecars.
- Declare hostPath, hostNetwork, or privileged mode if admission policies allow.
- Execute commands inside Pods via `exec` if permitted.

RBAC controls only API operations and does not fully interpret the security implications of every Pod spec field. Admission policies are required to constrain allowed workload configurations.

### 4.4. Checking Effective Permissions

~~~bash
kubectl auth can-i create deployments \
  --as=alice@example.internal \
  -n catalog-dev

kubectl auth can-i get secrets \
  --as=alice@example.internal \
  -n catalog-dev

kubectl auth can-i create clusterrolebindings \
  --as=alice@example.internal
~~~

Impersonation commands require the caller to have permission to impersonate the target principal. Verify permissions directly with `kubectl auth can-i` and review all RoleBindings/ClusterRoleBindings; never infer effective permissions from a single Role alone.

## 5. Namespace Quotas and Resource Governance

ResourceQuota limits total resources or object counts in a namespace. LimitRange can set default requests/limits and bounds per Pod/container.

Example team namespace quota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: catalog-budget
  namespace: catalog-dev
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
    services: "20"
    persistentvolumeclaims: "10"
~~~

Example LimitRange:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: catalog-container-defaults
  namespace: catalog-dev
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 1Gi
      max:
        cpu: "4"
        memory: 8Gi
~~~

Quotas help prevent one team from exhausting shared capacity. However:

- Quotas are not data confidentiality boundaries.
- Quotas do not guarantee remaining capacity resides on the right node or zone.
- Quotas do not allocate dedicated physical CPUs to a team.
- Quotas do not replace node capacity planning or autoscaling.
- Certain cluster-scoped resources are not constrained by standard namespaced quotas.

Size requests/limits and quotas according to demand, priority levels, and operational headroom. Quotas set too low can block rollouts; quotas set too high can cause teams to contend for node resources.

### 5.1. Limiting Impact from High-Priority Workloads

PriorityClasses and preemption affect which Pods take precedence during resource shortages. Do not allow tenants to create arbitrary high-value PriorityClasses or use privileged classes. The platform team should manage shared classes and admission policies restricting which groups may reference them.

ResourceQuota can use `scopeSelector` with `scopeName: PriorityClass` to cap the number of Pods created with a specific set of PriorityClasses. This controls Pod usage by class; it does not replace controlling who can create PriorityClasses or assign high-priority classes.

Example limiting at most 10 Pods using PriorityClass `team-standard` in a namespace:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: standard-priority-pods
  namespace: catalog-dev
spec:
  hard:
    pods: "10"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values:
          - team-standard
~~~

## 6. NetworkPolicy Establishes Communication Boundaries Between Workloads

NetworkPolicy specifies allowed ingress and egress traffic for selected Pods. Policies take effect only if the cluster's CNI plugin supports and enforces NetworkPolicy.

By default, if no policy isolates a Pod, traffic is typically allowed according to the cluster network model. Once a policy selects a Pod and sets ingress or egress isolation, only flows permitted by rules are accepted in that direction. Multiple allow policies are additive; one allow policy cannot create a deny rule to override another allow policy.

### 6.1. Default Deny for a Namespace

Example isolating ingress and egress for all Pods in namespace `catalog-dev`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: catalog-dev
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

After applying default deny, add rules for DNS, ingress gateways, dependencies, and required monitoring. Forgetting DNS egress can prevent Pods from resolving Service names.

### 6.2. Allowing Traffic Only from the Gateway Namespace

Example allowing Pods labeled `app: catalog-api` to receive traffic from Pods in namespaces labeled `platform.example/role: ingress`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-gateway
  namespace: catalog-dev
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example/role: ingress
      ports:
        - protocol: TCP
          port: 8080
~~~

Namespace labels used in selectors must be managed and protected from modification by the platform team. If tenants can freely apply trusted labels to their own namespaces, they can match selectors unintentionally.

### 6.3. Allowing Egress Only to DNS and the Database

An egress policy can restrict Pods to calling only DNS and designated databases. The following example illustrates UDP/TCP port 53 DNS and database access via Pod selector in namespace `data`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-egress
  namespace: catalog-dev
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: catalog-db
      ports:
        - protocol: TCP
          port: 5432
~~~

This example must be adapted to your actual CNI, DNS deployment, and labels. Placing `podSelector` alongside `namespaceSelector` in a single peer entry combines them with AND logic. Putting `namespaceSelector` and `podSelector` in two separate peer entries results in OR logic and can grant broader access than intended.

### 6.4. Limitations of NetworkPolicy

- Standard NetworkPolicy primarily controls L3/L4 and does not replace HTTP/gRPC authorization.
- NetworkPolicy does not encrypt traffic.
- NetworkPolicy does not authenticate application identity on its own.
- FQDN-based egress policies are not part of the standard NetworkPolicy API; some CNIs provide custom extensions.
- Handling of node traffic, hostNetwork, and certain special traffic types depends on the CNI.
- It has no effect if the CNI does not enforce NetworkPolicy.

For service-to-service identity and encryption, consider mTLS/service mesh or an equivalent mechanism while retaining network policies to restrict reachability.

## 7. Pod Security Admission and Limiting Container Privileges

Pod Security Admission (PSA) enforces Pod Security Standards per namespace at the `privileged`, `baseline`, and `restricted` levels. Modes `enforce`, `audit`, and `warn` can be configured.

Example production namespace enforcing the restricted level:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

In production environments, pin a policy version compatible with the cluster version instead of `latest` if you want predictable behavior across upgrades. Namespace labels directly determine whether Pods pass admission; only platform administrators should have permission to modify these security labels.

The `restricted` level requires controls such as running non-root, disallowing privilege escalation, appropriate seccomp profiles, dropping Linux capabilities, and safe volume/host access settings. Applications must be tested for compatibility before enabling enforce.

### 7.1. Example securityContext

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: example/catalog-api:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

SecurityContext reduces privileges inside containers, but does not replace RBAC or NetworkPolicy. Containers still run on the node's kernel under standard runtimes; kernel/container escape risks remain part of a shared-node threat model.

### 7.2. Configurations Requiring Control

Admission policies should restrict or require approval for:

- `privileged: true`.
- `hostPID`, `hostIPC`, `hostNetwork`.
- `hostPath` and mounting sensitive node paths.
- Adding sensitive Linux capabilities.
- Running as UID 0 or allowing privilege escalation.
- Using images from unknown sources, without digests, or outside an allowlisted registry.
- Assigning privileged ServiceAccounts.
- Attaching platform-reserved RuntimeClasses or PriorityClasses.

PSA enforces a standard set of Pod configurations. Organization-specific rules such as registry allowlists, required labels, allowed ServiceAccounts, or hostPath restrictions may require ValidatingAdmissionPolicy, admission webhooks, or an appropriate policy engine.

## 8. Node Isolation and Runtime Isolation

Namespaces and NetworkPolicies do not create separate kernels. If multiple tenants run on the same node, they still share the kernel, kubelet, container runtime, CPU caches, memory subsystem, and certain host components.

### 8.1. Dedicated Node Pools

For workloads requiring stronger isolation, the platform team can dedicate node pools and use taints/tolerations with node affinity to place workloads on the right pool.

Example tainted node:

~~~bash
kubectl taint nodes worker-secure-01 \
  workload.example.com/team=payments:NoSchedule
~~~

Pods permitted to run on that node need the matching toleration and appropriate node affinity/selector. However, taints/tolerations primarily control scheduling; they are not standalone security boundaries.

If tenants can freely add tolerations, set `nodeName`, select node labels, or create arbitrary workloads, they can bypass partitioning intent. Admission policies and RBAC are needed to restrict platform-controlled scheduling attributes.

### 8.2. Protecting Node Labels

Node labels are used in nodeSelector/affinity and topology rules. For node isolation, labels marking sensitive nodes must be protected from self-modification by kubelets or tenants. Kubernetes provides the Node authorizer and NodeRestriction admission plugin to restrict certain kubelet actions; labels under the `node-restriction.kubernetes.io/` domain can be used in a protection model when the relevant mechanisms are enabled and configured properly.

Do not treat a custom label as proof of security if tenants have permission to change it or can freely create Pods targeting that node.

### 8.3. RuntimeClass and Sandboxed Runtimes

RuntimeClass allows selecting different runtime handlers for Pods. Some platforms support sandboxed runtimes such as gVisor or Kata Containers to increase workload isolation. Availability depends on the runtime, node configuration, and cluster support.

Sandboxed runtimes can mitigate some direct kernel-sharing risks, but do not eliminate all risks related to networking, storage, the control plane, misconfigurations, or administrative privileges. Evaluate compatibility, overhead, and your threat model before adopting them.

## 9. Data, Secrets, and Storage Across Teams

Secrets, ConfigMaps, and PVCs are typically namespace-scoped. However, namespace scope does not automatically guarantee that only the intended team can read their contents.

Required practices:

- Create separate Secrets per application and environment.
- Do not share privileged ServiceAccounts across teams.
- Set `automountServiceAccountToken` to false when workloads do not need the Kubernetes API.
- Restrict `get/list/watch secrets` as well as Pod creation/modification permissions.
- Mount Secrets only into the containers that need them.
- Use an external Secret manager or workload identity where appropriate.
- Encrypt data at rest and manage keys according to platform requirements.
- Use StorageClasses and storage policies aligned with data classification.
- Control snapshot, backup, and restore permissions.

PersistentVolumes are cluster-scoped resources, whereas PersistentVolumeClaims belong to namespaces. Volume access modes are not a complete authorization mechanism. Inspect CSI drivers, backend storage ACLs, encryption, snapshot permissions, and volume attachment behavior.

If multiple teams share a database or bucket, enforce permissions inside the data system itself: database roles/schemas, bucket policies, object prefixes, encryption keys, and auditing. Kubernetes namespaces do not restrict access inside databases or object storage.

## 10. Cluster-Scoped Components Are a Shared Blast Radius

A shared cluster typically has components capable of affecting multiple namespaces:

- CRDs and operators/controllers.
- ClusterRoles and ClusterRoleBindings.
- Admission webhooks and ValidatingAdmissionPolicies.
- CNI, CSI, DNS, and ingress controllers.
- StorageClass, Node, PriorityClass, and RuntimeClass.
- Metrics adapters, autoscalers, and policy controllers.

If one team is allowed to install an operator with broad ClusterRoles or modify admission webhooks, they can affect the entire cluster. Therefore, installing cluster-level extensions and controllers should be managed by the platform team through a review process.

Shared operators require:

- Dedicated ServiceAccounts with least-privilege permissions.
- Appropriate namespaces and node placement.
- Version pinning and an upgrade process.
- Resource requests/limits and quotas.
- Admission policies for custom resources if needed.
- Monitoring, auditing, and a rollback plan.

## 11. A Basic Multi-Team Blueprint

For teams with comparable trust levels sharing a cluster, the following baseline configuration can be applied per namespace:

1. Dedicated namespace per team and environment.
2. Platform-managed ownership labels.
3. Roles/RoleBindings mapped to identity provider groups.
4. Dedicated ServiceAccounts per workload.
5. ResourceQuota and LimitRange.
6. Pod Security Admission at the appropriate level.
7. Default-deny NetworkPolicy followed by explicit allow rules for required flows.
8. Admission controls for registries, host access, ServiceAccounts, and node placement.
9. Secret and storage policies aligned with data classification.
10. Logs, metrics, audits, and chargeback/showback per namespace.

Example organizational structure:

| Namespace | Owner | Environment | Trust Level | Network |
| --- | --- | --- | --- | --- |
| `catalog-dev` | Team Catalog | Development | Internal | Ingress only from dev gateway and dev dependencies |
| `catalog-prod` | Team Catalog | Production | Internal, production data | Only prod gateway and approved dependencies |
| `payments-dev` | Team Payments | Development | Internal | Isolated from production data |
| `payments-prod` | Team Payments | Production | Higher due to transaction data | Only payment flows and essential dependencies |
| `platform-system` | Platform Team | Shared | System | Only platform workloads and management flows |

Do not rely on labels or namespace names as the sole proof of trust. Labels affecting admission, network selectors, and scheduling must be protected via API permissions.

## 12. Shared Cluster or Separate Clusters?

| Criterion | Shared Cluster with Full Policies | Separate Clusters |
| --- | --- | --- |
| Control plane / node cost | Shared, more cost-efficient | Higher due to multiple clusters |
| Governance | Requires strict policies and automation | Each cluster configured separately; standardization still needed |
| Blast radius from node failure | Can affect multiple teams on the same node/zone | Bounded per cluster if nodes/networks are separated |
| Control plane / CRDs | Shared | Separated per cluster |
| Kernel / runtime | Nodes may be shared | Nodes and runtimes can be separated per cluster |
| Upgrades | A single change can affect multiple tenants | Independent upgrade schedules |
| Compliance and data boundaries | Must prove effectiveness of policy layers | Easier to establish stronger boundaries if infrastructure is also separated |
| Operations | Fewer clusters, but complex governance | More clusters to patch, back up, monitor, and manage |

Base the decision on your threat model, compliance requirements, inter-tenant trust, acceptable blast radius, and operational capacity. Do not split clusters solely by team count if teams share the same trust model and the platform lacks capacity to operate many clusters; conversely, do not force all tenants into one cluster if their privileges or risks are incompatible.

## 13. Testing Actual Security Boundaries

A policy is valuable only when tested from the perspective of tenant principals and workloads.

### 13.1. Checking RBAC

~~~bash
kubectl auth can-i list pods -n catalog-dev \
  --as=alice@example.internal

kubectl auth can-i get secrets -n payments-prod \
  --as=alice@example.internal

kubectl auth can-i create pods -n payments-prod \
  --as=alice@example.internal

kubectl auth can-i create clusterroles \
  --as=alice@example.internal
~~~

Verify both direct permissions and permissions inherited through groups, RoleBindings, and ClusterRoleBindings. Separately evaluate workload creation permissions because they may enable using Secrets in the namespace.

### 13.2. Checking Networking

Create test Pods in namespaces A and B and verify:

- Can Pod A reach Service B when no allow policy exists?
- After default deny, does DNS still work?
- Can only explicitly allowed ingress/egress flows connect?
- Is NetworkPolicy genuinely enforced by the CNI?
- Do IPv4/IPv6, hostNetwork, and node-level traffic behave as designed?

Do not merely verify that YAML exists. Use live connection tests and CNI flow logs if available.

### 13.3. Checking Admission and Workload Isolation

Attempt to create lab Pods with:

- `privileged: true`.
- `hostNetwork: true`.
- `hostPath`.
- UID 0 or privilege escalation.
- Disallowed ServiceAccounts.
- Images from outside the registry allowlist.
- Tolerations targeting dedicated node pools.

Confirm the API server rejects or audits/warns according to the chosen policy. If a policy is in warn/audit mode, recognize that Pods can still be created; only `enforce` blocks admission under that rule.

### 13.4. Checking Secret Exposure

In a lab namespace, use a principal permitted to deploy workloads without `get secrets` permission. Verify whether admission controls prevent workloads from referencing unauthorized Secrets. Tests must use dummy Secrets, never real credentials.

## 14. Troubleshooting Multi-Team Incidents

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Team can read Pods in another namespace | Overly broad RoleBinding/ClusterRoleBinding or wrong group membership | `kubectl auth can-i`, review subjects and roleRef |
| Pod can call another team's service | Missing default-deny or CNI not enforcing NetworkPolicy | Inspect policies, CNI, flow logs, and live connectivity |
| Pod fails DNS resolution after default deny | DNS egress not allowed or wrong selector | Check DNS namespace/labels, UDP/TCP 53, and actual resolver |
| Developer cannot read Secret via API, yet Pod retrieves it | Workload creation permission allows mounting same-namespace Secret | Review workload permissions, admission policies, and Secret placement |
| Privileged Pod created in namespace | PSA not enforced or policy labels altered | Inspect namespace labels, admission configuration, and audit logs |
| Tenant Pod runs on dedicated node | Overly permissive tolerations/nodeSelectors or unprotected node labels | Inspect taints, affinity, NodeRestriction, and admission controls |
| One team exhausts cluster CPU/memory | Missing quota/requests/limits or overly generous quota | Inspect ResourceQuota, LimitRange, requests, and node allocatable |
| One team's operator affects multiple namespaces | CRD/controller has cluster-wide permissions | Review ClusterRoles, ServiceAccounts, and reconciliation scope |
| Cross-tenant access to object storage data | Overly broad shared bucket policy/IAM | Check storage/cloud IAM permissions, not just Kubernetes RBAC |

During investigation, distinguish authorization errors (`403`), authentication errors (`401`), network timeouts, DNS failures, and admission rejections. Each requires evidence from API audit logs, CNI, admission controllers, or the corresponding dependency logs.

## 15. Multi-Team Policy Design Process

1. **Classify tenants:** internal teams, customer workloads, dev/test/prod environments, and trust levels.
2. **Map trust boundaries:** identify which data, nodes, networks, control planes, and dependencies are shared.
3. **Choose organizational units:** namespaces by team, environment, or application; separate clusters where stronger boundaries are needed.
4. **Design identities:** map users/groups from IdP; assign dedicated ServiceAccounts per workload.
5. **Design RBAC:** least-privilege Roles/RoleBindings; restrict workload creation, exec, Secrets, and cluster-scoped resources.
6. **Design networking:** default deny, flow-based allow rules, DNS protection, and verified CNI enforcement.
7. **Design workload security:** PSA, securityContext, image policies, and admission controls.
8. **Design node/runtime isolation:** dedicated node pools, protected taints/affinity, or sandboxed runtimes when required by the threat model.
9. **Design resource governance:** ResourceQuota, LimitRange, PriorityClass, and capacity headroom.
10. **Design data protection:** secret managers, storage ACLs, encryption, backups, and auditing per trust domain.
11. **Test boundaries:** verify both permitted access and access that must be blocked.
12. **Monitor drift:** audit changes to RBAC, namespace labels, NetworkPolicy, admission policies, and cluster-scoped resources.
13. **Simulate compromise:** assume one team's ServiceAccount or workload is compromised and measure the blast radius.

## 16. Common Design Mistakes

- **Treating a namespace as a complete security boundary.** Namespaces primarily partition resources and naming scopes; underlying infrastructure layers remain shared.
- **Relying solely on RBAC while ignoring networking.** A Pod unable to call the Kubernetes API can still reach other services over the network without network policies.
- **Removing `get secrets` while allowing arbitrary Pod creation.** Tenants can mount same-namespace Secrets via Pod specs without admission guardrails.
- **Granting developers cluster-admin for fast deployment.** One compromised account can impact the entire cluster.
- **Sharing ServiceAccounts across multiple teams.** Impairs traceability and lets a compromised workload inherit another workload's permissions.
- **Omitting default-deny NetworkPolicy.** Namespaces are separated while network traffic remains open under default cluster networking.
- **Assuming NetworkPolicy works automatically on every CNI.** If the CNI does not support/enforce it, policies do not produce the intended effect.
- **Failing to protect namespace labels.** Tenants can modify selectors used by PSA or NetworkPolicy if granted edit permissions.
- **Using taints as the sole security boundary.** Tenants can declare tolerations or node placement unless blocked by admission controls.
- **Treating quotas as physical CPU isolation.** Quotas cap total requests/objects; they do not create dedicated nodes.
- **Letting tenants install CRDs/operators with cluster-wide permissions.** One controller can affect resources outside its namespace.
- **Neglecting storage/cloud IAM checks.** Kubernetes RBAC does not restrict access inside buckets, databases, or cloud accounts.
- **Verifying policies only by reading YAML.** Policies may not be enforced by CNI/admission, or selectors may fail to match.
- **Sharing a cluster with untrusted workloads without evaluating kernel/runtime boundaries.** Standard containers share the node kernel.

## 17. Practice Exercises

### Exercise 1: Create Two Namespaces for Two Teams

Create `catalog-dev` and `payments-dev`. Apply ownership labels, create separate Roles/RoleBindings, and verify the catalog team cannot read or modify payments resources.

Answer: Which resources are namespaced? Which resources remain cluster-scoped?

### Exercise 2: Detecting Secret Exposure via Pod Creation Permissions

In a lab namespace, create a dummy Secret. Grant a principal permission to create Deployments without `get secrets` permission. Attempt to mount the Secret in a Pod and read the dummy value. Then add an admission policy restricting Secret references and re-test.

Answer: Why is removing `get secrets` insufficient if a principal still has permission to create workloads?

### Exercise 3: Isolating Networking Between Namespaces

Apply default-deny to two namespaces, then allow catalog to call only the required API. Test DNS, the ingress gateway, and cross-namespace connectivity. Verify the CNI enforces the policies.

### Exercise 4: Applying Pod Security Admission

Apply `warn` and `audit` at the restricted level to a lab namespace. Test privileged/hostPath Pods, update the workload to comply, and switch to `enforce` after confirming application compatibility.

### Exercise 5: Testing Node Isolation

In a test cluster, create a dedicated node pool, taint the nodes, and configure Pod affinity/tolerations. Use an admission policy to restrict which tenants can declare the toleration. Verify tenants cannot self-select the privileged node pool.

### Exercise 6: Deciding Between a Shared Cluster and Separate Clusters

Build a threat model for two groups: an internal development team and a tenant running customer-supplied code. Compare dedicated namespaces, dedicated node pools, sandboxed runtimes, and separate clusters/accounts in terms of blast radius, cost, and operational capacity.

## 18. Multi-Team Boundary Assessment Checklist

- [ ] Have trust levels and workload types been identified for every tenant?
- [ ] Are namespaces used clearly for ownership and policy scope?
- [ ] Have cluster-scoped components and the shared control plane been evaluated?
- [ ] Does RBAC use IdP groups and least-privilege Roles/RoleBindings?
- [ ] Have workload creation/modification, exec, Secret, and ServiceAccount permissions been evaluated as sensitive?
- [ ] Do workloads have dedicated ServiceAccounts with token automounting disabled when unnecessary?
- [ ] Are default-deny NetworkPolicies and flow-based allow rules in place?
- [ ] Does the CNI genuinely enforce NetworkPolicy?
- [ ] Are DNS egress and required ingress flows explicitly allowed?
- [ ] Is Pod Security Admission enforcing the appropriate level?
- [ ] Do admission policies restrict privileged mode, host access, images, ServiceAccounts, and node placement?
- [ ] Are namespace labels used by selectors/policies protected?
- [ ] Do ResourceQuota, LimitRange, and PriorityClass prevent one team from exhausting resources?
- [ ] Do node pools/RuntimeClasses provide sufficient isolation for sensitive workloads?
- [ ] Do Secrets, PVCs, databases, and cloud IAM have separate boundaries?
- [ ] Are operators, CRDs, webhooks, and cluster-scoped permissions controlled by the platform team?
- [ ] Have both allowed access and denied access been tested from the tenant's perspective?
- [ ] Is there a runbook for when a team's ServiceAccount or workload is compromised?

Learners master this topic when they can explain why namespaces are useful organizational boundaries rather than complete security boundaries, evaluate the blast radius of a shared cluster, and design appropriate layers of RBAC, NetworkPolicy, admission controls, node/runtime isolation, and storage governance. The goal is enabling each team to deploy independently within its assigned scope without default permissions or network paths to affect other teams.
