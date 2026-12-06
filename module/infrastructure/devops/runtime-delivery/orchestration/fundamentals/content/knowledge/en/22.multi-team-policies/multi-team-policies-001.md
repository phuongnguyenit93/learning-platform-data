# Separating Resources by Team, Project, and Environment

## Why Are Multi-Team Policies Needed?

A Kubernetes cluster can serve multiple teams deploying different products simultaneously. The commerce team has the store's API and database; the analytics team runs data processing pipelines; the platform team operates ingress, monitoring, and shared services. Each team has its own release cadence, resource requirements, data sensitivity level, and operational permissions.

If all workloads share a single namespace and the same permission set, teams can easily view or modify each other's resources. One team might accidentally delete another team's Deployment, a dev application could access production services, or a batch job could consume all CPU and memory and starve critical services. Without conventions for labels, quotas, and ownership, cost allocation and incident investigation also become difficult.

Kubernetes provides mechanisms to organize a cluster across multiple tenants:

- **Namespace** groups resources by team, project, or environment.
- **ResourceQuota** limits total resources and object counts within a namespace.
- **LimitRange** sets default values and resource limits per container or Pod.
- **RBAC** defines which user groups and ServiceAccounts are allowed to act on which resources.
- **NetworkPolicy** controls network traffic between Pods and namespaces if the CNI supports enforcement.
- **Pod Security Admission** enforces protection levels for Pods in a namespace.
- **Node pools, taints, affinity, and storage policies** help separate workloads by capability and trust level.

These mechanisms work together to establish a controllable multi-team operating model. A namespace is an organizational boundary and the scope for many Kubernetes policies, but it is not a complete security boundary on its own. For untrusted workloads or strict compliance requirements, dedicated nodes or clusters along with infrastructure-level protections may be required.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to design how to partition resources by team, project, and environment, grant least-privilege permissions, cap consumption, and control cross-tenant communication while maintaining cluster operability.

## Choosing a Namespace Partitioning Model

A namespace provides a naming scope for many namespaced resources such as Deployment, Pod, Service, ConfigMap, Secret, Job, Role, and RoleBinding. Resources like Node, Namespace, PersistentVolume, and StorageClass are cluster-scoped and do not reside inside a namespace.

A common pattern is creating namespaces by team, project, and environment. For example:

| Namespace | Team | Project | Environment |
| --- | --- | --- | --- |
| commerce-dev | commerce | commerce-platform | dev |
| commerce-staging | commerce | commerce-platform | staging |
| commerce-prod | commerce | commerce-platform | prod |
| analytics-dev | analytics | data-pipeline | dev |
| analytics-prod | analytics | data-pipeline | prod |
| platform-system | platform | shared-services | system |

Naming should be consistent, concise, and easy to use in operational commands. Namespace names must follow Kubernetes DNS label rules; do not include usernames or sensitive information in the name.

### Choosing Boundaries Based on Operational Needs

There are several ways to organize namespaces:

- **One namespace per team:** simple, but difficult to separate permissions and quotas across multiple projects or environments belonging to the same team.
- **One namespace per project:** suitable when a project has multiple workloads sharing a lifecycle; requires additional conventions to distinguish environments.
- **One namespace per project and environment:** establishes clearer boundaries for dev, staging, and production, making it easier to apply different permissions, quotas, and policies.
- **Shared namespace for platform services:** dedicated to ingress controllers, monitoring, logging, DNS, and operators; only the platform team is allowed to modify it.

No single namespace structure fits every organization. Choose based on ownership boundaries, access permissions, quotas, networking, data, and release workflows. If two teams have vastly different trust levels or compliance requirements, sharing a cluster may not be appropriate.

### Namespaces Do Not Provide Complete Isolation on Their Own

Namespaces help scope names and many API objects. RBAC can restrict users by namespace; ResourceQuota can limit resources; NetworkPolicy can control network flows. However:

- Some resources are cluster-scoped, such as Node, PersistentVolume, StorageClass, ClusterRole, and ClusterRoleBinding.
- Pods in different namespaces can still communicate over the network without blocking policies and a CNI that enforces NetworkPolicy.
- Overly broad, privileged Pods or Pods with node access can bypass intended tenant boundaries.
- Secrets are separated by namespace only at the API level; RBAC, encryption at rest, backups, and control plane access controls are still required.
- Sharing nodes, kernels, container runtimes, and the control plane still introduces certain cross-tenant risks.

Therefore, treat namespaces as the first administrative partitioning layer. For untrusted tenants, workloads executing arbitrary code, or data requiring high isolation, consider sandboxed runtimes, dedicated node pools, or separate clusters.

## Standardizing Metadata for Team, Project, and Environment

Labels help search, select workloads, apply policies, and allocate costs. Each namespace should have a standard set of labels to identify its owner and intended purpose.

Example:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce-prod
  labels:
    platform.example.com/team: commerce
    platform.example.com/project: commerce-platform
    platform.example.com/environment: prod
    platform.example.com/cost-center: cc-042
    platform.example.com/data-classification: confidential
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn-version: latest
~~~

The labels above are examples for a fictional organization. The domain prefix must be replaced with a domain owned by the organization. Team, project, and environment labels should use a standardized value dictionary; do not let each team invent variants like prod, production, live, and prd.

Labels are metadata, not an authorization mechanism. Someone with permission to modify a Namespace can change its labels; therefore, do not rely solely on user-editable labels to make sensitive access decisions. Restrict Namespace modification permissions and use admission policies to validate required labels.

Similar conventions can be applied to Pod templates and key resources so monitoring, cost reporting, and inventory systems can aggregate data consistently. Annotations are suitable for descriptive information not used as selectors, such as runbook URLs or ticket IDs.

### Labeling Workloads

Example Deployment with team, project, and environment labels in the Pod template:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce-prod
  labels:
    platform.example.com/team: commerce
    platform.example.com/project: commerce-platform
    platform.example.com/environment: prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        platform.example.com/team: commerce
        platform.example.com/project: commerce-platform
        platform.example.com/environment: prod
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/order-api:v3.2.0
~~~

Labels in Deployment metadata and labels in the Pod template serve different purposes. A Deployment's selector must stably match Pod labels; do not arbitrarily change the selector after creating a Deployment because the selector field is immutable. Team/project/environment labels add filtering and reporting capabilities and should not replace application labels used to select Pods.

## Limiting Consumption with ResourceQuota

ResourceQuota limits total resource usage or object counts within a namespace. When new requests cause the total to exceed the quota, the API server can reject creating or updating the relevant resources.

Quotas can apply to:

- Total CPU requests and limits.
- Total memory requests and limits.
- Counts of Pods, Deployments, Jobs, PVCs, Services, or other objects.
- Total requested storage capacity.
- Certain extended resources or scoped quotas.

Example quota for the commerce production namespace:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: commerce-prod-budget
  namespace: commerce-prod
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "60"
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
    services.loadbalancers: "2"
~~~

This quota limits total CPU requests to 20 cores, memory requests to 40 GiB, CPU limits to 40 cores, memory limits to 80 GiB, and a maximum of 60 Pods, 20 PVCs, 500 GiB of requested storage, and 2 LoadBalancer Services in the namespace.

A quota is an aggregate namespace limit and does not automatically divide resources fairly among Deployments or team members. If one application consumes the entire quota, another application in the same namespace may be unable to create additional Pods or PVCs. Therefore, finer-grained namespaces or internal policies may be needed to allocate budgets across projects.

### ResourceQuota and Requests/Limits

CPU and memory quotas are typically based on the total requests and limits declared in Pods. Requests influence scheduling and how Kubernetes accounts for requested resources; limits set the maximum container-level usage enforced by the runtime.

When a quota enforces limits.cpu or limits.memory, a Pod may be rejected if its containers omit the corresponding limit and no LimitRange populates a default value. When a quota enforces requests, workloads must declare requests or receive an appropriate default request.

Do not size quotas solely from average utilization. Base them on node capacity, peak demand, headroom, autoscaling replica counts, and resources reserved for platform systems. The sum of quotas across namespaces can exceed actual cluster capacity; a quota is an administrative cap, not a guarantee of always-available resources.

### Limiting Object Counts

Object quotas prevent a tenant from creating too many control resources or storage objects. For example, limiting Deployment, Job, and Service counts reduces the risk of a buggy pipeline creating thousands of objects.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: commerce-object-counts
  namespace: commerce-dev
spec:
  hard:
    count/deployments.apps: "30"
    count/jobs.batch: "100"
    count/cronjobs.batch: "20"
    services: "40"
    configmaps: "100"
    secrets: "100"
~~~

Object quotas should be chosen according to how workloads behave. Per-run Jobs can accumulate quickly without TTL cleanup. Combine quotas with cleanup policies and external log retention.

## Using LimitRange to Set Per-Container Defaults and Bounds

ResourceQuota controls namespace totals. LimitRange sets default values, minimums, and maximums per container or Pod by resource type.

Example:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-resources
  namespace: commerce-dev
spec:
  limits:
    - type: Container
      default:
        cpu: "1"
        memory: 1Gi
      defaultRequest:
        cpu: 200m
        memory: 256Mi
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "2"
        memory: 2Gi
~~~

In this example, a container without declared limits receives defaults of 1 CPU and 1 GiB memory; the default request is 200 millicores and 256 MiB. Every container must stay within the configured minimum and maximum bounds.

LimitRange ensures new workloads have requests/limits even when development teams forget to declare them. However, default values do not fit every application. Data-heavy containers, JVMs, or proxy sidecars may need distinct profiles. Publish resource profiles by workload type and monitor throttling rates, OOMKilled events, and actual usage to tune them.

When LimitRange and ResourceQuota are applied together, verify consistency. For example, if a quota caps total CPU requests while defaultRequest is set too high, a team may be able to create fewer Pods than expected.

## Granting Team Permissions with RBAC

RBAC controls who can perform which actions on Kubernetes resources. In a multi-team model, map groups from the identity provider or organizational identity system into RoleBindings in the corresponding namespaces.

- **Role** defines permissions within a single namespace.
- **RoleBinding** binds a Role or ClusterRole to a user, group, or ServiceAccount within that namespace.
- **ClusterRole** defines cluster-scoped permissions or a reusable set of resource permissions.
- **ClusterRoleBinding** grants permissions across the entire cluster.

A development team typically needs to manage Deployments, Jobs, Services, and ConfigMaps in its owned namespace. They may need to read Pods and logs for diagnostics. Permissions to read Secrets, create RoleBindings, edit NetworkPolicies, or delete Namespaces should be granted separately according to responsibility.

Example Role for the commerce development team:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: commerce-developer
  namespace: commerce-dev
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "configmaps", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["create", "update", "patch", "delete"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["batch"]
    resources: ["jobs", "cronjobs"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: commerce-developers
  namespace: commerce-dev
subjects:
  - kind: Group
    name: team-commerce
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: commerce-developer
  apiGroup: rbac.authorization.k8s.io
~~~

The RoleBinding grants permissions only to group team-commerce in the commerce-dev namespace. The same Role design can be used in other namespaces via separate RoleBindings, but dev permissions should not be automatically bound to staging or production if responsibilities differ.

The example above does not grant permissions to read Secrets, modify RBAC, create privileged Pods, manipulate Nodes, or manage Namespaces. Those permissions must be evaluated separately. Permission to create Pods or workloads can also indirectly allow using a ServiceAccount or mounting Secrets within the namespace; evaluate the risks of these permissions rather than looking solely at the resource list allowed by the Role.

### Human Identities and Workload Identities

Separate operator identities from application ServiceAccounts:

- Users authenticate via OIDC or the organization's identity mechanism and are mapped to Groups.
- CI/CD pipelines use dedicated ServiceAccounts or workload identities with permission to deploy only into assigned namespaces.
- Operators use dedicated ServiceAccounts with the permissions required for the custom resources and resources they manage.
- Applications receive Kubernetes API access only when genuinely needed.

Do not use a single cluster-admin ServiceAccount for all pipelines. If a pipeline token is leaked, the blast radius becomes huge. Prefer short-lived tokens, appropriate audiences, and least-privilege permissions.

### Checking Permissions Before Operating

Use kubectl auth can-i to check the current identity's permissions:

~~~bash
kubectl auth can-i create deployments -n commerce-dev
kubectl auth can-i delete pods -n commerce-prod
kubectl auth can-i get secrets -n commerce-dev
kubectl auth can-i --list -n commerce-dev
~~~

Results depend on the active context and identity. Check permissions granted through both RoleBindings and ClusterRoleBindings. If a user holds permissions from multiple bindings, effective permissions are the union of all granted rules; a RoleBinding scopes that specific binding but cannot revoke broader permissions granted elsewhere.

## Controlling Cross-Team Communication with NetworkPolicy

By default, Pods can communicate over the cluster network according to CNI and Service configuration. Separate namespaces do not automatically block cross-namespace traffic. NetworkPolicy defines allowed ingress and egress for a selected group of Pods.

NetworkPolicy takes effect only if the cluster's network plugin/CNI supports enforcement. A manifest accepted by the API server does not guarantee traffic is blocked if the CNI does not implement this feature.

### Starting with a Default-Deny Policy

Example in namespace commerce-prod blocking ingress and egress for all Pods before adding specific allow rules:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: commerce-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

After applying default deny, add policies allowing DNS, ingress from trusted gateways, and egress to required dependencies. Forgetting DNS rules can prevent Pods from resolving Service names. Forgetting database egress can cause application timeouts even when the database is healthy.

### Allowing DNS to CoreDNS

Example allowing Pods in namespace commerce-prod to send DNS queries to DNS Pods in kube-system:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: commerce-prod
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

The label k8s-app=kube-dns is common but not universal across all distributions. Check the actual DNS Pod labels in your cluster and adjust the selector accordingly. Some clusters use NodeLocal DNSCache or a different DNS architecture; in that case, the egress policy must allow the exact DNS destination used by Pods.

### Allowing Only the API to Access the Database

Suppose the database runs in namespace data with Pod label app=postgres, and the API has label app=order-api in namespace commerce-prod. First, namespace data also needs ingress isolation so the allowlist genuinely restricts connection sources:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: data-default-deny-ingress
  namespace: data
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

A NetworkPolicy in namespace data then allows only the selected API Pods to access the PostgreSQL port:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-commerce-api-to-postgres
  namespace: data
spec:
  podSelector:
    matchLabels:
      app: postgres
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example.com/team: commerce
              platform.example.com/environment: prod
          podSelector:
            matchLabels:
              app: order-api
      ports:
        - protocol: TCP
          port: 5432
~~~

Within a single peer entry, namespaceSelector and podSelector combined together are evaluated with AND logic: the Pod must reside in a namespace matching the labels and the Pod itself must have the label app=order-api. The data namespace should also follow the organization's labeling convention. Other workloads are not allowed to reach the database through this rule unless another NetworkPolicy permits it.

NetworkPolicies are additive: if multiple policies select the same Pod, allowed traffic is the union of the respective ingress or egress rules. One policy cannot override an allow rule in another policy with an explicit deny rule. Therefore, inspect all policies applying to a Pod when designing rules, not just a single file.

When namespace commerce-prod enables default-deny egress, the API Pods also need an egress rule allowing connections to PostgreSQL. Network flows must be allowed on both the sending and receiving sides:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-order-api-to-postgres
  namespace: commerce-prod
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
~~~

## Protecting Pods by Environment

Pod Security Admission provides three primary modes to enforce Pod Security Standards at the namespace level:

- **enforce:** rejects Pods that do not meet the policy level.
- **audit:** records violations in audit events/logs according to configuration.
- **warn:** returns warnings to the user creating or updating a Pod.

Standard levels include privileged, baseline, and restricted. Production environments typically aim for restricted if workloads are compatible. You can start with audit and warn, remediate violating workloads, and then enable enforce to avoid unexpected rollout failures.

The sample namespace in the labeling section uses enforce=restricted and audit/warn=restricted. Policy version labels should be pinned to a tested Kubernetes version or set to latest when the organization explicitly accepts changes across cluster upgrades. When upgrading Kubernetes, re-evaluate whether workloads still meet the standard.

Pod Security Admission controls Pod configuration against security standards, but does not replace RBAC, NetworkPolicy, image scanning, secret management, or node hardening. Exceptions for system workloads should be confined to dedicated namespaces with an approval workflow.

## Separating Nodes and Storage for Specialized Workloads

Some workloads require different hardware or isolation levels: GPUs, sensitive data, special licenses, high I/O, or execution on controlled nodes. Dedicated node pools, labels, taints, tolerations, node affinity, and storage policies can be used.

### Dedicated Node Pools

Example of a node dedicated to payment workloads labeled in a protected domain and tainted by the infrastructure team:

~~~bash
kubectl label node worker-pay-01 platform.example.com.node-restriction.kubernetes.io/pool=payments
kubectl taint node worker-pay-01 dedicated=payments:NoSchedule
~~~

Pods requiring this node pool must include a matching nodeSelector or node affinity along with the corresponding toleration:

~~~yaml
spec:
  nodeSelector:
    platform.example.com.node-restriction.kubernetes.io/pool: payments
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
~~~

Taints prevent the scheduler from placing Pods without matching tolerations onto the node; tolerations allow matching Pods to run there. NodeSelector requires the Pod to select nodes with the matching label. A toleration alone does not force a Pod onto a dedicated node.

Node labels used for isolation must be protected from self-modification by kubelets or tenants. For high security requirements, enable the Node authorizer and the NodeRestriction admission plugin, use labels under the node-restriction.kubernetes.io domain as shown, and allow only the platform team to modify Nodes. Taints and labels are scheduling signals and do not replace kernel isolation or separate infrastructure.

### Storage by Tenant and Environment

PVC is a namespaced resource; PersistentVolume and StorageClass are cluster-scoped. Creating a PVC in a separate namespace does not automatically ensure the backend volume is isolated in permissions, encryption, or performance.

When designing multi-team storage, agree on:

- Which StorageClasses are permitted in dev, staging, and production.
- Maximum capacity, PVC count quotas, and total requested storage.
- Access modes and topologies suited to the workload.
- Reclaim policies when a PVC is deleted.
- Data encryption, backend access permissions, and cloud account separation.
- Snapshots, backups, retention, and copy storage locations.
- Volume expansion procedures and attach/mount troubleshooting.

ResourceQuota can limit PVC counts and total requests.storage per namespace. StorageClass names can reflect profiles such as standard, fast-ssd, or encrypted, but a class name alone does not prove the backend meets requirements; the platform team must publish and test actual characteristics.

## Baseline Template for a New Namespace

A namespace for a team/project/environment typically needs a consistent set of foundational resources:

1. Namespace with team, project, environment, cost center, and data classification labels.
2. ResourceQuota for CPU, memory, Pods, PVCs, storage, and object counts.
3. LimitRange setting default and min/max requests/limits.
4. Role and RoleBinding for the team's group.
5. Dedicated ServiceAccounts for pipelines and workloads that need API calls.
6. Default-deny NetworkPolicy and intentional allow rules.
7. Environment-appropriate Pod Security Admission labels.
8. Published StorageClasses and backup rules for the tenant.
9. Resource monitoring, logs, alerts, and cost allocation.
10. Owner, contact, and runbook for incident response.

Do not let each team create production namespaces using cluster-admin permissions. The platform team can provision namespaces via GitOps or a policy-checked self-service workflow. Standard templates ensure every tenant receives the same baseline and reduce configuration drift.

## Example Policies by Environment

| Component | Dev | Staging | Production |
| --- | --- | --- | --- |
| Deployment permissions | Team members and dev pipelines | Team/release pipelines | Release pipelines; controlled emergency access |
| ResourceQuota | Sized for experimentation, clear bounds | Close to production config with separate budget | Based on capacity, SLOs, and headroom |
| NetworkPolicy | Restricted cross-namespace, allow dev dependencies | Mirrors production | Default deny, allowlist for required flows |
| Pod Security | Baseline or Restricted by workload | Restricted as target | Restricted with approved exceptions |
| Secrets | Test data, no production credentials | Dedicated credentials | Production secrets via secret manager and rotation |
| Node placement | Shared node pools with quotas | Node pools suitable for testing | Dedicated pools if trust or performance requires |
| Storage | Recreated/ephemeral data | Snapshots/backups for testing purposes | Encryption, backups, restore drills, and defined retention |
| Policy changes | Flexible within team scope | Reviewed | Approved, audited, with rollback plan |

Do not copy production data into dev just to generate test data. When realistic data is needed, use sanitized or anonymized data in accordance with organizational data policies.

## Managing Policies with GitOps and Admission Control

Foundational resources such as Namespace, ResourceQuota, LimitRange, RoleBinding, NetworkPolicy, and Pod Security labels should be managed from a central repository or policy system. Every change needs an owner, review, and traceable history.

Admission control prevents misconfigurations before objects are persisted:

- Require team, project, and environment labels on namespaces.
- Reject production workloads missing requests/limits.
- Block privileged containers, hostPath, or hostNetwork without an approved exception.
- Restrict image registries to an allowlist.
- Prevent teams from creating ClusterRoleBindings or modifying out-of-scope Namespaces.
- Require dedicated ServiceAccounts for workloads accessing the API.

Policies can be implemented using Pod Security Admission, ValidatingAdmissionPolicy, or tools like Kyverno/Gatekeeper depending on the cluster. Policies should go through an audit/warn phase, staging validation, and a time-bound exception process. Enabling a new policy directly in enforce mode can unexpectedly block rollouts for existing applications.

GitOps must also separate permissions: teams can modify manifests in owned namespaces; the platform repository holds shared baselines and policies. Do not grant cluster-wide policy modification permissions to teams that only need to deploy applications.

## Monitoring Resource Fairness and Cost Allocation

Multi-team governance does not end at rejecting over-quota requests. The platform team must monitor actual consumption and cluster capacity:

- CPU requests vs. CPU usage, throttling, and node busyness.
- Memory requests vs. usage, OOMKilled events, and memory pressure.
- Pending Pod counts, restarts, quota rejections, and scheduling latency.
- PVC capacity, growth rate, IOPS, and throughput.
- Cross-namespace network traffic and egress volume.
- Costs by team, project, environment, and cost center.

Labels tie resources to owners and cost centers, but chargeback/showback systems must collect metrics and actual costs from nodes, storage, load balancers, and shared services. Agree on how shared infrastructure costs are allocated so total tenant costs are neither under-counted nor double-counted.

When a team repeatedly hits its quota, analyze whether it stems from legitimate growth, inflated requests, leaked Pods, or an unsuitable initial quota. Increasing quota is only one option after evaluating capacity and impact on other tenants.

## Troubleshooting Multi-Team Policy Issues

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Pod rejected on creation | ResourceQuota or LimitRange not satisfied | Describe namespace, quota, limitrange, and events |
| Pod Pending despite remaining quota | Insufficient node capacity, taint/affinity, or unbound PVC | Describe Pod, scheduler events, nodes, and PVCs |
| User receives Forbidden | Missing Role/RoleBinding or cluster-scope restriction | Check context, auth can-i, RoleBindings, and ClusterRoleBindings |
| Pod cannot reach database | Missing NetworkPolicy egress/ingress rule, DNS, or CNI not enforcing | Check policies in both namespaces, EndpointSlices, and CNI |
| Production workload rejected by admission | Pod fails Pod Security or custom policy | Read warnings/audits, securityContext, and policy violations |
| Team sees or edits out-of-scope resources | Overly broad RoleBinding or unexpected ClusterRoleBinding | Audit effective permissions and audit logs |
| Costs cannot be attributed to an owner | Missing or incorrect labels | Inspect namespace/workload labels and cost reporting rules |
| PVC provisioned with wrong profile | Uncontrolled StorageClass or PVC creation permissions | Inspect PVC, StorageClass, quota, and backend policy |

Commonly used commands:

~~~bash
# View namespaces and labels
kubectl get namespaces --show-labels
kubectl describe namespace commerce-prod

# Check quotas and limits
kubectl get resourcequota,limitrange -n commerce-prod
kubectl describe resourcequota -n commerce-prod

# Check effective RBAC
kubectl auth can-i create deployments -n commerce-dev
kubectl auth can-i get secrets -n commerce-prod
kubectl get rolebindings -n commerce-prod

# Check NetworkPolicies
kubectl get networkpolicy -A
kubectl describe networkpolicy -n commerce-prod

# Check scheduling and storage
kubectl get pods -n commerce-prod -o wide
kubectl describe pod <pod-name> -n commerce-prod
kubectl get pvc -n commerce-prod
kubectl get storageclass
~~~

When checking another user's permissions, use their identity or authorized impersonation; auth can-i checks the current identity by default. Never use admin privileges to conclude that a team's permissions are configured properly.

## New Team Onboarding Checklist

1. Identify the team owner, project owner, environment, and cost center.
2. Select namespaces along project and environment boundaries.
3. Apply standard labels and restrict metadata edit permissions.
4. Set ResourceQuota based on capacity and approved budget.
5. Create LimitRange with defaults matching the team's workloads.
6. Map identity provider Groups into RoleBindings in the right namespaces.
7. Provision dedicated ServiceAccounts for pipelines and API-calling applications.
8. Apply default-deny NetworkPolicy and open required traffic flows.
9. Enable Pod Security Admission at the appropriate level and document exceptions.
10. Select StorageClasses, backups, retention, and restore procedures.
11. Configure node placement if workloads have specialized requirements.
12. Enable monitoring, logging, alerts, cost reporting, and runbooks.
13. Test permissions, quotas, networking, and admission on a sample workload before handoff.
14. Confirm change processes, escalation paths, and access revocation when members leave the team.

## Operational Principles

- Partition namespaces along ownership, project, and operational environment boundaries.
- Treat namespaces as an administrative partitioning layer, not the sole security boundary.
- Standardize labels to trace owner, environment, data classification, and cost; do not substitute labels for RBAC.
- Use ResourceQuota to cap total resources and objects; use LimitRange to set defaults and min/max bounds.
- Grant permissions via Groups, Roles, and RoleBindings following least privilege.
- Separate identities for humans, pipelines, operators, and workloads.
- Apply NetworkPolicy intentionally and verify CNI enforcement.
- Use Pod Security Admission alongside admission policies to prevent risky configurations.
- Separate nodes or clusters when trust levels, compliance, or risk demand stronger isolation.
- Manage baselines via GitOps, audit changes, and maintain an exception process.
- Monitor utilization and resource fairness to adjust quotas based on data.

A well-run multi-team cluster requires clear ownership boundaries, least-privilege access, resource budgets, network policies, and consistent security standards. Namespaces organize workloads; quotas and LimitRanges control consumption; RBAC governs API actions; NetworkPolicies restrict communication; Pod Security Admission and node/storage policies add defense-in-depth layers. When these policies are standardized and managed with proper controls, multiple teams can share a Kubernetes platform while preserving autonomy, traceability, and safe operations.
