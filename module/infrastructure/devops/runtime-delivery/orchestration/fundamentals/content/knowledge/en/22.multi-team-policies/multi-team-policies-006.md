# Defining Labels, Ownership, Budgets, and Operational Responsibilities

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, a single Kubernetes cluster may serve multiple development, operations, and product teams. If each team invents its own resource naming, grants its own permissions, and consumes resources without limits, the cluster quickly becomes unmanageable: nobody knows who owns which workload, who handles incidents, which team is consuming CPU/memory/storage, or which changes are permitted in each namespace.

Multi-team policies establish a shared operational contract. Labels and annotations identify workloads; ownership assigns accountable parties; ResourceQuotas and budgets control consumption; RBAC and admission policies constrain actions; NetworkPolicies establish communication boundaries; and self-service workflows let teams deploy quickly within agreed guardrails.

## 1. Goals of Multi-Team Governance

A solid multi-team model should achieve these goals:

- **Identification:** know which product, service, environment, and team owns every resource.
- **Accountability:** define owners, support channels, on-call rotations, and approvers for risky changes.
- **Resource fairness:** give each team appropriate quotas and bounds so one workload cannot starve the cluster.
- **Isolation:** restrict cross-team access across APIs, networking, Secrets, and data.
- **Self-service:** enable teams to create and update workloads from standard templates without cluster-wide admin rights.
- **Auditability:** trace who changed a resource, what changed, and which system it belongs to.
- **Cost transparency:** attribute compute, storage, and network costs to the proper team or service.

Policies must be consistent while still allowing controlled exceptions. System workloads or services with special requirements may need permissions different from standard apps; exceptions must carry an owner, justification, scope, and expiration.

## 2. Namespaces as the Unit of Team Workload Organization

Namespaces divide API resources into manageable scopes. Namespaces can be created per team, product, environment, or business domain. The choice depends on scale and desired isolation.

| Model | Example | Advantages | Considerations |
|---|---|---|---|
| By team | team-payments, team-catalog | Permissions and quotas map directly to teams | One team may own apps with different criticality levels |
| By application | payments-api, payments-worker | Tight ownership and policies per service | Increases namespace count |
| By environment | payments-dev, payments-prod | Separates permissions and risk between dev/prod | Requires metadata to identify owning team |
| Combined team and environment | payments-dev, payments-prod | Easy to set environment-specific guardrails and approvals | Requires clear naming conventions |

No single namespace layout fits every organization. Avoid creating namespaces purely for naming organization without matching permissions, quotas, ownership, and policies.

Kubernetes namespaces are not complete kernel security boundaries. Pods in two namespaces can still run on the same node, share a kernel, and communicate over the network if policies allow. Multi-tenancy requires combining RBAC, Pod Security Admission, NetworkPolicy, quotas, node placement, and control plane hardening.

## 3. Labeling Conventions for Resource Identification

Labels are key/value pairs attached to Kubernetes objects. They support selectors, queries, grouping, controller routing, and operational reporting. Apply a standard label set to Namespaces, Deployments, StatefulSets, Jobs, Services, and Pod templates.

Recommended Kubernetes standard labels for applications:

| Label | Meaning |
|---|---|
| app.kubernetes.io/name | Application name |
| app.kubernetes.io/instance | Specific application instance |
| app.kubernetes.io/component | Component such as api, worker, database |
| app.kubernetes.io/part-of | Larger system or product |
| app.kubernetes.io/managed-by | Management tool such as Helm or Argo CD |
| app.kubernetes.io/version | Application version |

Organizations can add custom labels prefixed with a domain they control, for example:

| Internal Label | Example Value | Purpose |
|---|---|---|
| platform.example.com/team | payments | Owning team |
| platform.example.com/cost-center | cc-1042 | Cost center |
| platform.example.com/environment | production | Environment |
| platform.example.com/criticality | tier-1 | Criticality level |
| platform.example.com/data-classification | confidential | Data classification |
| platform.example.com/service-tier | gold | Service tier |
| platform.example.com/lifecycle | active | Lifecycle state |

The prefix example.com is an illustrative domain; organizations must replace it with a domain they control. Keys and values must obey Kubernetes label syntax rules. Never place passwords, tokens, personal emails, or sensitive data into labels because labels are readable via the API and widely ingested into reporting systems.

## 4. Labels and Annotations Serve Different Roles

Labels are used for identification and selectors. Annotations store supplementary metadata that does not need to select objects.

| Information | Place In | Rationale |
|---|---|---|
| Team owner | Label | Enables querying and grouping workloads by team |
| Cost center | Label | Supports cost allocation |
| Environment | Label | Distinguishes dev/staging/production |
| Application version | Label | Filters Pods by version |
| Runbook URL | Annotation | Operational metadata for humans |
| Change ticket/reference | Annotation | Links to change history |
| Contact route or escalation policy | Annotation | Support details can be lengthy and need no selector |
| Deployment description | Annotation | Supplementary context for humans and tools |

Do not use annotations instead of ownership labels when reporting or policy selectors are required. Conversely, do not stuff long text, URLs, or highly volatile values into labels.

## 5. Propagating Metadata Consistently from Namespace to Pods

Namespace metadata identifies management scope, yet many cost and observability tools allocate usage using Pod labels. Therefore, apply labels on Pod templates as well, not only on Namespaces.

Example Deployment:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-prod
  labels:
    app.kubernetes.io/name: payments
    app.kubernetes.io/instance: payments-prod
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: checkout
    app.kubernetes.io/managed-by: helm
    app.kubernetes.io/version: "2.8.1"
    platform.example.com/team: payments
    platform.example.com/cost-center: cc-1042
    platform.example.com/environment: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
        app.kubernetes.io/instance: payments-prod
        app.kubernetes.io/component: api
        app.kubernetes.io/part-of: checkout
        app.kubernetes.io/version: "2.8.1"
        platform.example.com/team: payments
        platform.example.com/cost-center: cc-1042
        platform.example.com/environment: production
    spec:
      containers:
        - name: api
          image: ghcr.io/example/payments-api:2.8.1
~~~~

The Deployment selector must match the labels on the Pod template. Ownership and cost labels must remain consistent across Namespace, workload, and Pod so reporting tools do not misclassify or omit usage.

Avoid using continuously changing values such as request IDs, timestamps, or full commit hashes as Pod labels; high-cardinality values belong in annotations, logs, or traces.

## 6. Defining Clear Ownership

Every Namespace and workload must have an accountable owner. Ownership should not rely solely on an individual's name because personnel change, take leave, or transfer teams. Use a team name or service owner group as the primary identifier, then link it to on-call schedules and support channels in organizational systems.

An ownership metadata set may include:

- Team owner: technically responsible team.
- Service owner: service or product the workload supports.
- Cost center: financially accountable unit.
- On-call route: channel or schedule receiving alerts.
- Runbook: incident handling guide.
- Environment: dev, staging, or production.
- Criticality/SLO tier: importance level and service commitments.
- Data classification: type of data processed by the workload.

Example annotations on a Namespace:

~~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-prod
  labels:
    platform.example.com/team: payments
    platform.example.com/cost-center: cc-1042
    platform.example.com/environment: production
    platform.example.com/criticality: tier-1
  annotations:
    platform.example.com/runbook: https://runbooks.example.com/payments
    platform.example.com/on-call-route: payments-primary
    platform.example.com/service-catalog-id: svc-payments
~~~~

URLs and IDs are illustrative. Ownership records must be validated against the organization's real service catalog and on-call system.

## 7. Ownership Across the Full Lifecycle

Owners carry responsibilities from workload creation through retirement:

1. Register the service, team owner, and cost center.
2. Select the environment, criticality tier, and data classification.
3. Estimate CPU, memory, storage, and network needs.
4. Configure health checks, SLOs, dashboards, and alerts.
5. Maintain images, dependencies, Secrets, and patches.
6. Respond to alerts, investigate incidents, and update runbooks.
7. Periodically review quotas, costs, and access permissions.
8. Decommission workloads, revoke access, and clean up resources at end of life.

A namespace lacking an owner or runbook is an operational risk. The platform team should have a process to detect missing metadata, notify owners, and escalate if not updated within a deadline.

## 8. Dividing Responsibilities Between Platform Team and Application Teams

| Activity | Platform Team | Application Team |
|---|---|---|
| Cluster installation and upgrades | Primary owner | Coordinates testing |
| Namespace templates and guardrails | Designs and maintains | Complies and proposes improvements |
| Foundational RBAC and admission | Establishes mechanisms | Manages permissions within assigned scope |
| Application images and configuration | Provides standards | Accountable |
| Resource requests/limits | Sets policies, advises | Benchmarks load and declares appropriate values |
| SLOs and application alerts | Provides observability platform | Defines and handles on-call response |
| Underlying nodes, networking, and storage | Owns foundational infrastructure | Submits requirements and coordinates |
| Application incidents | Supports cluster/platform | Responsible for service recovery |
| Cost | Provides allocation data | Monitors and optimizes workloads |
| Service retirement | Provides workflow | Confirms data, owner, and resources to reclaim |

Security, FinOps, and service owners may be distinct roles. Document explicitly who approves exceptions, who holds budgets, and who owns data risk. Responsibilities must never fall into gaps between teams.

## 9. RBAC Limits Permissions per Namespace

RBAC defines who can perform which actions on Kubernetes resources. In a multi-team model, scope permissions to namespaces using Roles and RoleBindings whenever possible; grant ClusterRoles/ClusterRoleBindings only for tasks genuinely requiring cluster scope.

Example Role allowing team members to view Deployments, Pods, Services, and logs in a namespace:

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: payments-observer
  namespace: payments-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "services", "events", "pods/log"]
    verbs: ["get", "list", "watch"]
~~~~

RoleBinding binding the Role to an identity group:

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-observer-binding
  namespace: payments-prod
subjects:
  - kind: Group
    name: team-payments
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: payments-observer
  apiGroup: rbac.authorization.k8s.io
~~~~

The Group name must match the identity supplied by the authentication/identity provider. RBAC governs API authorization only; it does not replace NetworkPolicy or database access controls.

Do not grant Secret reads, Role/RoleBinding creation, or Namespace modification to every developer unnecessarily. Pod creation permissions can also indirectly enable using ServiceAccounts or mounting Secrets within the namespace; review permissions based on the actual capabilities granted to workload creators.

## 10. Deployment Permissions and Operational Permissions Differ

A single team may need several distinct permission tiers:

- Developer: view logs, status, and events; deploy via pipelines.
- Release operator: update Deployments or trigger rollouts per procedure.
- On-call engineer: scale, rollback, or restart workloads under approved conditions.
- Namespace administrator: manage selected namespace resources within approved scope.
- Platform administrator: manage nodes, cluster-wide resources, and foundational policies.

Do not give every team member namespace admin permissions by default. Separate routine permissions from break-glass access using IdP groups, distinct Roles/RoleBindings, temporary access, and auditing.

Break-glass access is emergency access requiring an expiration, justification, approver, and audit logging. After an incident, temporary privileges must be revoked and actions reviewed.

## 11. ResourceQuota as a Namespace Resource Budget

ResourceQuota limits total requested resources or object counts inside a Namespace. It controls consumption and prevents one team from spawning excessive workloads.

Example quota for a production namespace:

~~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: payments-budget
  namespace: payments-prod
spec:
  hard:
    requests.cpu: "20"
    limits.cpu: "40"
    requests.memory: 40Gi
    limits.memory: 80Gi
    pods: "100"
    services: "30"
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
    services.loadbalancers: "2"
~~~~

This quota limits total CPU/memory requests and limits, Pod counts, Service counts, PVCs, storage requests, and LoadBalancer Services. Numbers are illustrative; size them based on cluster capacity, criticality, growth, and cost.

ResourceQuota does not reserve node capacity for a team and does not guarantee Pods will schedule successfully. It only caps accounted usage within the namespace. The scheduler still must find nodes with sufficient resources satisfying topology, affinity, taints, and storage constraints.

When a quota hits its limit, the API may reject creating or updating resources. Operators should check quota usage and events instead of repeatedly raising replicas or re-applying manifests.

## 12. LimitRange Sets Per-Container Defaults and Bounds

LimitRange sets default requests/limits and min/max bounds for containers or Pods. It keeps new workloads from omitting resource specifications.

~~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: payments-defaults
  namespace: payments-prod
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "4"
        memory: 8Gi
~~~~

LimitRange does not replace benchmarking. Default requests/limits are starting baselines; application teams still must measure load and tune values. Understand how admission applies defaults and validation when requests/limits are invalid.

When ResourceQuota enforces requests/limits, Pods may need resource declarations to be accepted. Combining LimitRange and ResourceQuota prevents unconfigured Pods and prevents a single container from requesting excessive resources.

## 13. Budgets Are More Than CPU and Memory

A team can consume little CPU yet still drive high costs from storage, networking, or cloud services. Budgets should account for:

- CPU/memory requests and actual usage.
- Node pools or accelerators such as GPUs.
- Persistent volumes, snapshots, and backups.
- LoadBalancers, public IPs, and gateways.
- Network egress and cross-region/cross-zone traffic.
- Log ingestion, metric cardinality, and trace retention.
- Managed databases, message brokers, and external cloud services.
- Idle capacity costs needed for availability or autoscaling.

ResourceQuota governs only resources supported by Kubernetes. It does not directly cap cloud bills, egress charges, managed services, or observability costs. Combine billing data, cost allocation, and budget alerts.

## 14. Showback and Chargeback

**Showback** provides cost reports to each team so they understand the resources they consume. **Chargeback** bills costs back to the team's budget or account according to financial rules.

For accurate allocation:

1. Standardize team, service, environment, and cost-center labels.
2. Attach labels to both Namespaces and Pod templates.
3. Sync metadata with cloud billing and cost tools.
4. Define how shared node costs and idle capacity are split.
5. Attribute storage, network, load balancers, and observability by owner.
6. Report daily/monthly and compare against budgets.
7. Group unowned resources into an unallocated bucket to require metadata remediation.

Shared node costs are typically allocated by requests, actual usage, runtime duration, or a hybrid model. Publish the methodology so teams understand why costs are attributed as shown. Never equate total CPU usage with total workload cost.

## 15. Budgets and Capacity Planning

Namespace quotas must align with overall cluster and node pool capacity. If total allocated quotas exceed physical capacity, quotas do not create extra hardware; multiple teams can hit Pending states simultaneously under high load.

When allocating budgets:

- Reserve capacity for system workloads, DaemonSets, and supporting control-plane add-ons.
- Keep headroom for rollout surges, node maintenance, and failure domains.
- Separate dev/test quotas from production quotas.
- Define minimum quotas and approval thresholds for increases.
- Track requests vs. actual usage to detect over-requesting or under-requesting.
- Account for HPA maxReplicas and Cluster Autoscaler node group limits.
- Set separate quotas for GPUs, storage classes, or specialized resources when needed.

Quotas are usage guardrails, whereas capacity planning ensures nodes and dependencies can handle the workload. Both must be checked.

## 16. Pod Security Policies by Environment

Pod Security Admission can enforce Pod Security Standards per Namespace. For general applications, Restricted is a strong target when images and workloads are compatible.

~~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/enforce-version: v1.30
~~~~

The version in the example must match a policy version supported by the cluster. Before enforcing, use audit/warn to identify incompatible workloads. Namespaces running node agents or system workloads may need different profiles, but never lower policy for an entire team because of one special workload; isolate namespaces and scope exceptions tightly.

Pod Security Admission validates Pod configurations against standards. It does not replace RBAC, image scanning, secret management, NetworkPolicy, or data controls.

## 17. NetworkPolicy Establishes Communication Boundaries

By default, without NetworkPolicies selecting Pods, many CNIs allow Pods to communicate freely across the cluster network. NetworkPolicy restricts ingress/egress by Pod, Namespace, and CIDR when supported by the CNI.

One approach starts with default deny for sensitive workloads:

~~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: payments-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~~

Then create policies for required flows such as gateway ingress, DNS egress, and database connections. Illustrative example allowing traffic from the gateway namespace to the API:

~~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-edge-to-payments
  namespace: payments-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/component: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
      ports:
        - protocol: TCP
          port: 8080
~~~~

NetworkPolicy takes effect when the deployed CNI supports NetworkPolicy. Policies only permit network paths; they do not replace application authentication or TLS. Verify Namespace labels, Pod selectors, and actual traffic paths; a misconfigured policy can block health checks or legitimate traffic.

## 18. Protecting Secrets and Data Across Teams

Namespaces do not automatically prevent other cluster users from reading Secrets. RBAC governs who can call the API to view Secrets; Pod creation permissions can create indirect exposure if users can mount Secrets they are not allowed to read directly.

Governance rules:

- Do not grant list/get Secrets to all developers by default.
- Isolate ServiceAccounts per workload and mount only necessary Secrets.
- Never store plaintext Secrets in Git or container images.
- Use encryption at rest and integrate external Secret managers where appropriate.
- Restrict Pod/Deployment creation permissions in namespaces holding sensitive data.
- Classify data and define which namespaces/teams are authorized to process it.
- Audit Secret reads and permission changes.

When two teams share a Secret or database, prefer issuing separate per-service credentials rather than sharing one broad credential across multiple namespaces.

## 19. Admission Policies to Enforce Conventions

Written conventions are reliable only when automatically validated. Admission policies can require:

- Namespaces must carry team, cost-center, and environment labels.
- Deployments/StatefulSets/Jobs must carry owner labels on Pod templates.
- Containers must declare CPU/memory requests and limits.
- No privileged containers or hostPath outside an approved list.
- Images must originate from trusted registries with compliant tags/digests.
- No hostNetwork/hostPID/hostIPC without approval.
- Pods must carry baseline securityContexts.
- LoadBalancer Services or large PVCs require appropriate quotas/approvals.

Use Pod Security Admission for Pod Security Standards, ValidatingAdmissionPolicy for native rules, or policy-as-code engines such as Kyverno/Gatekeeper depending on the platform. Distinguish validate from mutate policies: validate rejects non-compliant resources; mutate can inject labels/defaults but must avoid masking misconfigurations.

Roll out in phases:

1. Audit to surface existing violations.
2. Warn so teams see warnings during deployments.
3. Update templates and pipelines.
4. Enforce with a clear scope.
5. Track exceptions, false positives, and update policies carefully.

## 20. Self-Service Namespaces from Standard Templates

The platform team can provide a namespace request workflow. Users specify team, service, environment, cost center, criticality, and resource needs. The system provisions the namespace with:

- Ownership labels and runbook annotations.
- ResourceQuota and LimitRange.
- RoleBindings for the corresponding team group.
- Pod Security Admission labels.
- Baseline NetworkPolicies.
- Default ServiceAccounts or instructions for creating dedicated ones.
- Dashboards, alerts, and cost allocation metadata.
- Policies validating Pod templates and images.

This enables application teams to deploy independently in prepared namespaces without cluster-admin privileges. Self-service workflows require input validation and auditing—not just unchecked namespace-creation scripts.

## 21. GitOps and the Policy Source of Truth

With GitOps, namespaces, quotas, RBAC, NetworkPolicies, and workload manifests are managed as versioned code. This supports code review, versioning, rollbacks, and auditing.

Separate cleanly:

- Platform baseline: shared policies, admission rules, node pools, and cluster configuration.
- Team configuration: namespace labels, quotas, RoleBindings, and NetworkPolicies.
- Application configuration: Deployments, Services, HPAs, PDBs, and Secret references.

Repository or directory write access must align with ownership. One team must not edit another team's quotas, RoleBindings, or policies. Production changes require review proportional to risk.

Avoid having two controllers manage the same spec field. For instance, if HPA manages replica count, configure GitOps not to overwrite `spec.replicas` with a static number.

## 22. Process for Requesting Quota Increases or Exceptions

When a team needs to exceed its budget, the request should provide:

- Namespace, service, and owner.
- Current quota and requested increase.
- Usage/peak data and justification for the increase.
- Duration the increase is needed.
- Impact on node pools, storage, and dependencies.
- Cost forecast and cost center.
- Scale-down plan or review date.

Platform/FinOps evaluate capacity and cost; application owners confirm demand; security reviews if an exception widens privileges or data scope. Temporary quotas should carry an expiration date and automated review reminders.

Do not grant indefinite exceptions or use quota increases to mask memory leaks, over-requesting, or broken scaling. Distinguish justified capacity growth from root-cause fixes.

## 23. Responsibilities During Incidents

A clear responsibility matrix prevents finger-pointing between teams:

| Incident | Primary Owner | Coordinating Teams |
|---|---|---|
| Pod crash due to application bug | Application team | Platform if runtime/node-related |
| Pod Pending due to namespace quota | Application owner and platform via quota workflow | FinOps/capacity |
| Node NotReady or runtime failure | Platform/SRE | Application team confirms impact |
| NetworkPolicy blocking traffic | Policy owner and platform/network | Application team supplies required flows |
| Expired Secret or invalid credentials | Credential/service owner | Security/platform if shared system |
| Unexpected billing spike | Cost center owner and FinOps | Application team, platform |
| Credential leak or unauthorized access | Security incident lead | Platform and application owner |

During an incident, designate an incident commander, technical investigator, status communicator, and approver for risky actions. Runbooks should cover rollbacks, traffic isolation, credential revocation, and preserving evidence when needed.

## 24. Compliance Reporting and Metadata Quality

Produce periodic reports tracking:

- Namespaces missing team owners or cost centers.
- Workloads missing required labels.
- Deployments omitting requests/limits.
- Namespaces exceeding or frequently hitting quotas.
- Workloads running privileged or using hostPath.
- Overly broad ServiceAccount permissions.
- Namespaces missing baseline NetworkPolicies.
- Unowned Secrets or PVCs.
- Workloads lacking runbooks or on-call routes.
- Idle or unused resources.

Compliance metrics must tie to owners and remediation deadlines. A dashboard listing violations without accountable owners will not improve governance.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Namespace without an owner | Unclear who fixes issues or pays costs | Mandate owner team and cost center |
| Labeling only the Namespace | Cost tools cannot attribute Pods | Propagate labels to workloads and Pod templates |
| Using labels for authorization | Users can alter metadata themselves | Enforce via RBAC/admission and identity |
| Granting cluster-admin to teams | One team can impact the entire cluster | Use namespace-scoped Roles/RoleBindings |
| Missing ResourceQuota | One team can over-consume resources | Implement quotas and capacity reviews |
| Quota without LimitRange | Pods may lack requests/limits | Set resource defaults and validation |
| Treating quota as dedicated capacity | Pods still stay Pending under node shortages | Capacity planning and node pool headroom |
| Missing NetworkPolicy | Workloads communicate broadly | Default deny with flow-based allow rules |
| Treating Namespace as a complete security boundary | Underestimates shared kernel/node risk | Combine PSA, RBAC, network, and node isolation |
| Indefinite exceptions | Elevated permissions persist forever | Require owner, reason, expiry, and review |
| Failing to allocate shared infrastructure costs | Teams misunderstand true costs | Publish showback/chargeback methodology |

## 26. Checklist for Onboarding a Team Namespace

- Does the namespace follow naming and environment conventions?
- Are team owner, service owner, and cost center confirmed?
- Are standard labels and runbook/on-call annotations present?
- Do workloads and Pod templates have consistent metadata?
- Does RBAC grant only necessary permissions in the namespace?
- Are deployment, observation, and break-glass permissions separated?
- Does ResourceQuota cover CPU, memory, Pods, PVCs, storage, and controlled services?
- Does LimitRange set reasonable default/min/max bounds?
- Is headroom reserved for rollouts, autoscaling, and node failures?
- Does Pod Security Admission fit the workloads?
- Do NetworkPolicies permit only intended flows and is CNI enforcement verified?
- Do ServiceAccounts and Secret access follow least privilege?
- Are dashboards, alerts, SLOs, and runbooks in place?
- Does cost allocation cover compute, storage, network, and shared infrastructure?
- Are workflows ready for quota increases, exceptions, and resource reclamation?
- Is an owner assigned to review metadata and policies periodically?

## 27. Key Points to Master

- Namespaces organize workloads and scope RBAC/quotas, but do not create complete kernel boundaries on their own.
- Labels support selectors, reporting, and cost allocation; annotations hold supplementary operational metadata.
- Ownership must tie to teams/services, on-call rotations, runbooks, cost centers, and workload lifecycles.
- The platform team owns guardrails and foundational infrastructure; application teams own applications, SLOs, resource sizing, and incident response.
- RBAC should be scoped by namespace and role; never grant cluster-admin by default.
- ResourceQuota caps aggregate namespace resources/objects without reserving node capacity.
- LimitRange sets per-container default/min/max bounds and helps standardize requests/limits.
- Budgets must cover compute, storage, network, accelerators, observability, and shared infrastructure.
- Showback brings cost transparency; chargeback assigns costs to owner budgets.
- Pod Security Admission, NetworkPolicy, and admission policies turn conventions into verifiable guardrails.
- Self-service and GitOps enable teams to deploy independently within agreed policies.
- Exceptions require an owner, justification, scope, expiration, and review process.

Standardizing labels, ownership, budgets, and operational responsibilities allows multiple teams to share a cluster with clear boundaries, transparent costs, and consistent guardrails while preserving self-service within assigned scopes.
