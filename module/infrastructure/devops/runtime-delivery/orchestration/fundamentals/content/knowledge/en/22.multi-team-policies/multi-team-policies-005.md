# Applying Workload Admission Rules Before Allowing Execution

## 1. Why Validate Workloads Before Creating Pods?

In a shared Kubernetes cluster, multiple teams deploy applications with varying requirements for security, resources, networking, images, and operational privileges. If every team chooses configurations freely without shared rules, the cluster can quickly accumulate privileged Pods, images from unknown sources, missing resource requests, overly broad Secret access, or workloads exhausting another team's resources.

Admission control is the layer that inspects requests to the Kubernetes API after the sender has been authenticated and authorized, but before the object is persisted. This layer enables the cluster to enforce consistent admission rules: valid requests are accepted, while violating requests are warned or rejected.

Within container orchestration, admission policies are part of the workload lifecycle. A Deployment may be created successfully, yet the Pods spawned by its controller still pass through admission. Policies must therefore inspect the right object types at the right stage.

Goals of multi-team policies:

- Apply a consistent security and operational baseline across the cluster.
- Grant each team suitable namespaces, quotas, identities, and deployment permissions.
- Validate images, security contexts, metadata, and resources before Pods run.
- Prevent one team from exhausting resources or escalating privileges across teams.
- Provide controlled exceptions for infrastructure workloads or special needs.
- Help teams understand rejection reasons and fix manifests themselves.

Admission does not replace RBAC, ResourceQuota, NetworkPolicy, or runtime security. These mechanisms answer different questions and must be combined.

## 2. Policy Layers in a Multi-Team Cluster

An operable model divides policies into layers:

| Layer | Question to Answer | Typical Mechanisms |
|---|---|---|
| Cluster baseline | What minimum rules apply to all workloads? | Pod Security Admission, ValidatingAdmissionPolicy, policy engines |
| Namespace/team | Which team owns the namespace and how many resources can it use? | Namespace labels, RBAC, ResourceQuota, LimitRange |
| Workload | Is the Pod safely configured and declaring resources properly? | securityContext, image policy, admission validation |
| Network | Which components is the workload allowed to talk to? | NetworkPolicy, service mesh policies if present |
| Identity | Which APIs or credentials can the process/Pod access? | ServiceAccount, RBAC, Secret policies |
| Node/runtime | Which host resources or node pools can the workload use? | Pod security, taints/tolerations, node affinity, runtime policies |
| Exception | Who approves exceptions, why, and for how long? | Approval workflow, labels, policy parameters, audit |

The baseline should be centrally managed by the platform team. Application teams may add policies for their own domain within assigned boundaries, provided they do not weaken the cluster baseline.

Namespaces are useful administrative boundaries for RBAC, quotas, and certain policies. However, namespaces do not form complete security boundaries on their own. API permissions, network isolation, secret access, node/runtime controls, and deployment processes must be combined.

## 3. Where Does Admission Fit in the Request Lifecycle?

When a client sends a create or update request, the API server processes it in stages. The overall flow looks like this:

```mermaid
flowchart TD
    C[kubectl / CI / Controller] --> A[Authentication]
    A --> Z[Authorization: RBAC]
    Z --> M[Mutating admission]
    M --> D[Schema validation]
    D --> V[Validating admission]
    V -->|Accepted| S[Persist object]
    V -->|Rejected| R[Return admission error]
    S --> W[Controllers reconcile]
    W --> P[Create Pod request]
    P --> PM[Pod admission checks]
    PM -->|Accepted| K[Scheduler and kubelet]
    PM -->|Rejected| E[Pod creation denied]
```

Admission occurs after authentication/authorization and before the object is persisted. Requests can be rejected by schema validation, built-in admission controllers, ValidatingAdmissionPolicy, or webhooks.

Key takeaway for controller-managed workloads:

- A user creates a Deployment, StatefulSet, or Job; the API server accepts that workload object.
- The controller watches the object and sends separate requests to create Pods.
- Those Pod requests pass through admission.
- Pod-level policies can reject Pods even though the Deployment was persisted successfully.
- When Pods are rejected, the controller keeps retrying reconciliation; inspect workload events and admission messages to locate the cause.

Therefore, Pod-level policies are critical to catch Pods spawned by Deployments, StatefulSets, DaemonSets, Jobs, or other controllers. Checking only Deployment objects can leave other Pod creation paths uncovered.

## 4. How Do Mutating and Validating Admission Differ?

Kubernetes has two main admission webhook phases.

### Mutating Admission

Mutating webhooks can modify an object before validation completes. Examples:

- Adding default labels such as team or environment.
- Injecting namespace-specific imagePullSecrets.
- Populating default security context fields.
- Adding required sidecars or volumes.
- Normalizing annotations per platform conventions.

Mutations should be deterministic and idempotent: passing the same object through multiple evaluations should not produce repeated edits or conflicts. When multiple webhooks modify the same field, ordering and reinvocation policies affect the final result.

Avoid silently granting broad permissions or altering workload images without clear documentation. Deployers need visibility into how the final object was transformed.

### Validating Admission

Validating webhooks or ValidatingAdmissionPolicies only inspect objects and accept or reject them. They suit mandatory checks:

- Allowing images only from approved registries.
- Requiring owner/team labels.
- Disallowing privileged containers.
- Enforcing standard resource requests/limits.
- Blocking hostPath or host namespaces in application namespaces.
- Enforcing ServiceAccount naming conventions.

Validation should return clear error messages telling teams which field to fix and why.

| Criterion | Mutating | Validating |
|---|---|---|
| Can modify object? | Yes | No |
| Purpose | Set defaults, standardize | Inspect and enforce conditions |
| Risks | Unexpected changes, mutation conflicts | False rejection of valid requests |
| Testing approach | Compare objects before/after mutation | Positive and negative tests |
| Example | Add default labels | Reject images outside allowed registries |

A common workflow uses mutation to supply safe, predictable defaults, followed by validation to ensure the resulting object complies with policy.

## 5. Designing Baselines and Team-Specific Policies

Avoid building completely separate policy sets per team when core requirements are identical. Doing so multiplies rules, complicates updates, and creates gaps from configuration drift.

A practical structure:

1. **Cluster baseline:** minimum security requirements, allowed image registries, resource declarations, and blocking host access outside exceptions.
2. **Namespace profile:** each namespace carries owner/team, environment, quota, default limits, and the appropriate Pod Security level.
3. **Workload profile:** applications select predefined profiles such as web, worker, batch, or stateful maintained by the platform team.
4. **Team-specific policy:** add only necessary domain constraints, such as requiring a data-classification label on certain services.
5. **Exceptions:** applied strictly to approved workloads with owner, justification, scope, and expiration.

Example namespace labels:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-payments
  labels:
    platform.example.com/team: payments
    platform.example.com/environment: production
    platform.example.com/cost-center: fin-042
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Team/environment/cost-center labels follow organizational conventions and require standardized names and values at the platform level. Pod Security Admission labels are standard Kubernetes labels.

Do not allow teams to self-label namespaces to elevate exception levels. Creating namespaces and editing security labels should belong to controlled platform/admin roles.

## 6. Pod Security Standards and Pod Security Admission

Pod Security Standards (PSS) define three profiles:

- **Privileged:** nearly unrestricted, intended for separately managed workloads requiring special privileges.
- **Baseline:** prevents common known privilege escalations.
- **Restricted:** stricter profile enforcing controls such as non-root execution, seccomp, dropping capabilities, and disallowing privilege escalation.

Pod Security Admission (PSA) enforces these profiles per namespace via three modes:

| Mode | Behavior |
|---|---|
| `enforce` | Rejects non-compliant Pods |
| `audit` | Records violations in audit events/annotations via the API server mechanism |
| `warn` | Returns warnings to the client creating or updating the Pod |

Example application team namespace:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-orders
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.32
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.32
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.32
```

Replace the version in the example with the Kubernetes version your cluster targets. Without pinning, profiles track the cluster default; pinning reduces unexpected behavior shifts during upgrades.

Roll out in stages:

1. Enable `warn` and `audit` first to discover violating workloads.
2. Fix images, securityContext, volumes, and host access.
3. Test updated workloads in staging namespaces.
4. Enable `enforce` namespace by namespace once violations are resolved.
5. Monitor rejected Pods and prepare a bounded exception workflow.

PSS does not cover every organizational rule. Policies for registries, owner labels, resource budgets, image digests, or workload tiers may require ValidatingAdmissionPolicy or a policy engine.

## 7. Using ValidatingAdmissionPolicy for Organizational Rules

ValidatingAdmissionPolicy (VAP) declares validation logic using CEL (Common Expression Language) directly inside the Kubernetes API. It fits straightforward rules without running a separate webhook service.

Example: allow container images only from an approved internal registry. The policy below checks both main containers and init containers on Pods:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: approved-image-registry
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "object.spec.containers.all(c, c.image.startsWith('registry.example.com/'))"
      message: "Container image must come from registry.example.com"
    - expression: "!has(object.spec.initContainers) || object.spec.initContainers.all(c, c.image.startsWith('registry.example.com/'))"
      message: "Init container image must come from registry.example.com"
```

The policy only defines the condition. A binding is needed to specify the scope and action on validation failure:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: approved-image-registry-production
spec:
  policyName: approved-image-registry
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        platform.example.com/environment: production
```

Initially, the binding uses `Warn` and `Audit` for observation. After external-registry images are remediated, change validation actions to `Deny` for enforcement. Verify API versions and cluster schemas before applying bindings.

VAP must be supported by the cluster's Kubernetes version. Check API resources and policy/binding status before integrating into deployment pipelines.

### Examples of Rules Expressible with CEL

- Requiring team or owner labels.
- Allowing only approved registries/domains.
- Requiring CPU and memory requests/limits.
- Disallowing privileged containers.
- Prohibiting hostPath in application namespaces.
- Requiring images by digest or immutable tag conventions.
- Allowing only ServiceAccounts belonging to the team's namespace.

For repeated container fields such as containers, initContainers, and ephemeralContainers, decide explicitly which ones the policy covers. The example above checks containers and initContainers on Pod requests; if ephemeral containers must also be controlled, add rules for the appropriate subresource.

## 8. When Are Admission Webhooks or Policy Engines Needed?

VAP/CEL works well for simple checks, whereas some policies need external data or richer logic:

- Verifying image signatures and provenance attestations.
- Checking CVEs against thresholds and approved exceptions.
- Validating tickets or metadata against governance systems.
- Applying structured multi-rule reusable policies.
- Complex mutations or generating auxiliary resources.

You can use validating/mutating admission webhooks or policy engines such as Kyverno or Gatekeeper if operated by your cluster.

When running webhooks, evaluate:

- **failurePolicy:** `Fail` rejects requests if the webhook errors or times out; `Ignore` lets requests proceed on certain webhook failures. Choose according to policy criticality and availability risk.
- **timeoutSeconds:** keep short and within API server latency budgets.
- **namespaceSelector/objectSelector:** scope narrowly to avoid inadvertently blocking kube-system or platform components.
- **sideEffects:** declare accurately so the API server knows whether the webhook has external effects, especially during dry-run.
- **TLS and service availability:** manage certificates, endpoints, replicas, PodDisruptionBudgets, and webhook monitoring.
- **idempotency:** mutations must run repeatedly without introducing drifting changes.
- **version compatibility:** test webhook and policy upgrades against active API versions.

Webhooks can become a cluster-wide single point of failure. A slow or unreachable webhook with `failurePolicy: Fail` can cause unrelated requests to fail. Conversely, `Ignore` can let non-compliant workloads pass during webhook outages. Weigh this security-versus-availability trade-off explicitly.

## 9. Team Permissions with RBAC

Admission decides whether an object satisfies policy. RBAC decides which identity can submit requests. Both layers work together.

Each team should have dedicated ServiceAccounts or user groups authorized only within assigned namespaces. Never grant cluster-admin to application development teams.

Example Role allowing a development team to manage Deployments, Services, and ConfigMaps in a namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: app-deployer
  namespace: team-orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-developers
  namespace: team-orders
subjects:
  - kind: Group
    name: team-orders-developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: app-deployer
  apiGroup: rbac.authorization.k8s.io
```

This Role does not grant Secret read access or unrestricted Pod creation. Actual required permissions depend on deployment workflows, controllers, and CI/CD tools. Grant Secret access selectively when needed and scope by resource name/namespace; avoid granting list across all Secrets when an app needs only specific ones.

Tightly control who can:

- Create or modify Namespaces.
- Edit PSA labels and policy scopes.
- Create/edit Roles, RoleBindings, and ClusterRoleBindings.
- Create ServiceAccounts or bind permissions to ServiceAccounts.
- Modify admission policies, webhooks, and bindings.
- Use pods/exec, pods/attach, pods/portforward, or ephemeral containers.

If a team can edit policies or bindings covering its own namespace, it can disable guardrails. Policy management permissions belong to dedicated platform/security roles.

## 10. Quotas and LimitRanges Prevent Resource Monopolization

Admission policies can verify that Pods declare resource requests/limits. ResourceQuota and LimitRange enforce resource budgets per namespace.

### ResourceQuota

ResourceQuota caps aggregate resources a namespace can request or create:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-orders-budget
  namespace: team-orders
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    requests.storage: 200Gi
    persistentvolumeclaims: "10"
    pods: "60"
```

Once quota is exhausted, Pod or PVC creation requests can be rejected. This protects other teams' budgets, though dashboards and alerts are needed so teams see remaining headroom.

When a quota tracks requests/limits, workloads must declare matching fields. Without requests or limits, requests may be rejected because the quota cannot compute usage.

### LimitRange

LimitRange sets defaults or minimum/maximum bounds per container/Pod in a namespace:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: team-orders-defaults
  namespace: team-orders
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 512Mi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "4"
        memory: 8Gi
```

LimitRange populates default requests/limits if omitted by workloads. Defaults do not replace teams understanding how much capacity their workloads actually need. Too-low values cause throttling/OOMs; too-high values hurt scheduling and waste capacity.

ResourceQuota manages aggregate namespace budgets; LimitRange manages defaults and bounds per container or Pod. The two complement each other.

## 11. NetworkPolicy and Secret Policies in Multi-Team Environments

Namespaces and RBAC do not automatically stop team A's Pods from sending traffic to team B's Pods. If the CNI supports NetworkPolicy, implement default-deny and open only required flows.

Example default-deny ingress and egress for Pods in a namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Then add rules for DNS, ingress from gateways, or required service-to-service communication. NetworkPolicies are additive: traffic is permitted if at least one selecting policy allows the flow. An overly broad allow policy can undermine default-deny intent.

Restrict Secrets by namespace and identity:

- Prevent teams from reading Secrets in other namespaces.
- Mount Secrets only into the containers that use them.
- Avoid embedding secrets in environment variables, logs, or images.
- Disable ServiceAccount token automounting if workloads do not call the Kubernetes API.
- Use an external secret manager when the platform provides one.
- Encrypt Secrets at rest in the control plane per cluster config and restrict etcd admin access.
- Audit Secret read operations and impersonation permissions.

Admission can require data classification labels or disallow unsafe mount patterns, while actual Secret read rights still depend on RBAC and secret distribution mechanisms.

## 12. Validating Images and Software Supply Chains

A workload with a compliant securityContext can still be unsafe if its image originates from an untrusted source. Admission policies should define:

- Which registries are permitted.
- Which repositories are approved for production.
- Whether digest pinning is mandatory.
- Vulnerability scanning workflows and CVE thresholds.
- How image signatures and provenance are verified.
- How imagePullSecrets and credentials are managed.
- Procedures for handling revoked or compromised images.

Do not rely solely on registry prefix checks when rules require verified signatures, digests, or provenance. Prefix validation checks only the declared image path; it does not prove the image was scanned or produced by a trusted builder.

For advanced policies, admission webhooks/policy engines can verify signatures and attestations before admitting Pods. Design caching and timeouts so verification does not make the API server brittle against high-latency external services.

## 13. Ordering Mutation, Defaulting, and Validation Clearly

A multi-team policy pipeline typically follows clear stages:

1. Identify namespace/team from platform-managed metadata.
2. Populate predictable defaults such as labels or resource defaults.
3. Validate images, securityContext, resource declarations, and ServiceAccounts.
4. Check namespace quotas, Pod Security, and built-in admission rules.
5. Accept or reject the request.
6. Record audits/metrics for team and platform visibility.

Do not use mutation to mask severe violations. For example, silently rewriting `privileged: true` to `false` can break workloads or hide dangerous configurations from teams. For critical security fields, clear validation failures and actionable errors are usually better.

When running multiple policy engines, map policy owners and execution order. Avoid having two webhooks mutate images or securityContexts in conflicting ways.

## 14. Dry-Run, Warn, and Audit Before Enforcing

New policies can impact running production workloads. Evaluate impact before enabling rejections.

Safe rollout workflow:

- Create policies in dev/staging environments first.
- Use dry-run if the webhook/policy supports it with proper side-effect declarations.
- Use PSA warn/audit or VAP `Warn`/`Audit` validationActions during observation.
- Aggregate violations by namespace, team, and workload.
- Notify owners and set remediation deadlines.
- Test representative manifests: Deployments, StatefulSets, Jobs, CronJobs, DaemonSets, and standalone Pods.
- Switch to Deny/Enforce gradually by namespace group.
- Monitor denied requests, webhook errors/latency, and reconciliation failures after enabling enforce.

Dry-run does not guarantee every webhook is safe to dry-run. Webhooks must declare appropriate sideEffects and support dry-run; otherwise, the API server may reject dry-run requests.

Auditing reveals violations but does not automatically fix existing workloads. Once a new policy takes effect, running Pods are typically neither deleted nor re-evaluated merely because policy changed. A separate rollout or remediation workflow is needed to bring existing workloads into compliance.

## 15. Managing Exceptions Without Creating Permanent Gaps

Some workloads require legitimate exceptions: CNI/CSI agents, device plugins, monitoring agents, or legacy applications not yet ready for non-root.

Every exception needs:

- An accountable owner.
- Technical and functional justification for why standard configuration cannot work.
- Specific target resources and namespaces.
- Exact scope of expanded privileges.
- Compensating controls such as dedicated node pools, network restrictions, image pinning, and auditing.
- An approver.
- An expiration date or review milestone.
- An exit plan to retire the exception.

Avoid generic labels like `skip-policy=true` if any team can add them freely. If a policy uses an exception selector, permission to set that label must stay with the platform/security team and be audited.

With webhooks, avoid excluding an entire namespace just because one workload needs an exception. Use narrow selectors by namespace, ServiceAccount, or workload identity if supported, while verifying no alternate object creation path bypasses policy.

## 16. Monitoring Admission Policy Effectiveness

Effective policies are observable:

| Metric | Meaning |
|---|---|
| Admission request latency | Overhead added to API requests by policies |
| Webhook timeouts/errors | Availability of admission dependencies |
| Denied request count | Requests blocked by policy |
| Warning/audit violation count | Extent of non-compliant workloads |
| Violations by team/namespace | Teams needing remediation support |
| Quota utilization | Consumption of namespace budgets |
| Pod creation failures | Policy impact on controller reconciliation |
| Exception count/age | Active exceptions and how long they have persisted |

Distinguish policy rejections from schema, quota, RBAC, or scheduler errors. A Pod stuck Pending due to node capacity is not an admission denial; a Pod rejected at admission may never create a Pod object for the scheduler to see.

Error messages should include the policy name, violating field, and remediation guidance. Never include secrets, tokens, or sensitive data in admission responses.

## 17. Procedure When a Workload Is Rejected

When a Deployment has no Ready Pods, look beyond the Deployment status. Trace objects and events:

1. Check whether the Deployment/StatefulSet/Job was accepted by the API server.
2. Inspect ReplicaSet or controller events to see if Pod creation requests were rejected.
3. Read the admission message to identify policy name, field, and rule.
4. Inspect namespace labels and policy bindings selecting that namespace.
5. Check Pod Security warnings/denials, VAPs, webhooks, and ResourceQuotas.
6. Fix the manifest or request an exception per workflow if genuinely justified.
7. Re-apply and confirm Pod creation.
8. Check the scheduler, kubelet, and readiness after admission; passing admission does not guarantee a Pod runs successfully.

Helpful commands:

```bash
# Inspect workloads and ReplicaSets
kubectl get deployment,replicaset -n team-orders

# Inspect Pods and status
kubectl get pods -n team-orders -o wide

# Inspect recent events
kubectl get events -n team-orders --sort-by=.lastTimestamp

# Inspect Deployment details
kubectl describe deployment orders-api -n team-orders

# Check quotas and LimitRange
kubectl describe resourcequota -n team-orders
kubectl get limitrange -n team-orders -o yaml

# Check namespace labels
kubectl get namespace team-orders --show-labels

# Inspect admission policies and bindings if supported by the API
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

`kubectl get validatingadmissionpolicies` works only when the API server supports those resources. If unavailable, check your cluster version and enabled admission features; do not assume every cluster runs the same policy engine.

## 18. Practice Scenario: Team Deploys a Privileged Pod

Team analytics deploys a Deployment in namespace `team-analytics`. The container requests `privileged: true`, uses an image from a public registry, and omits CPU/memory requests. The namespace enforces PSA Restricted, ResourceQuota, and an internal-registry-only policy.

Expected outcomes:

1. Pod creation requests are rejected by Pod Security Admission for violating Restricted.
2. The registry policy may reject images outside approved registries.
3. ResourceQuota may reject Pods if requests are missing or fail current quota checks.
4. The Deployment object may still exist, while its ReplicaSet fails to create Pods.
5. The controller keeps reconciling and logs Pod creation failure events.

Remediation steps:

1. Verify whether the application truly needs privileged access.
2. If it only needs to read data or write temporary files, adjust the image and securityContext to least privilege.
3. Move the image to an approved registry, pinning a digest if required by policy.
4. Declare requests/limits based on workload measurements.
5. If a special requirement genuinely demands host privileges, submit an exception with owner, justification, node scope, and expiration.
6. Re-apply and confirm admission passes, Pods schedule, and readiness succeeds.

Never grant exceptions solely to silence admission errors. Functional necessity and compensating controls must be proven.

## 19. Multi-Team Policy Design Checklist

Before rolling policies into production, verify:

- Namespaces are provisioned and managed by platform workflows.
- Team owner, environment, and cost-center labels follow shared standards.
- RBAC restricts teams to managing resources inside assigned namespaces.
- Teams lack permission to edit PSA labels, admission policies, or bindings.
- PSA profiles fit workload types.
- Registry/image/signature policies emit clear error messages.
- ResourceQuota and LimitRange budgets are realistic.
- NetworkPolicies include default-deny and flow-based allow rules.
- ServiceAccounts and Secret access are scoped down.
- Host access, privileged mode, and capabilities are controlled.
- Mutating webhooks are idempotent and add no unintended permissions.
- Validating policies have tests for both valid and violating requests.
- Webhooks have deliberate timeouts, TLS, replicas, monitoring, and failurePolicies.
- Policies roll out via warn/audit before enabling deny/enforce.
- Exceptions include owner, approval, scope, and expiry.
- Runbooks exist for rejected Pods and policy rollbacks.

## 20. Operational Principles

- Manage baselines centrally while enabling team self-service within namespace boundaries.
- Enforce policies on the right resources and at the right admission stage.
- Use mutation for safe defaults and validation for mandatory requirements.
- Combine PSA, VAP/webhooks, RBAC, quotas, LimitRanges, and NetworkPolicies.
- Validate Pods created by controllers, not just Deployment templates.
- Use warn/audit and dry-run before enabling deny/enforce.
- Never allow teams to modify policies or self-grant exceptions.
- Keep webhooks simple, fast, available, and configured with clear failure policies.
- Monitor denied requests, webhook latency, quota usage, and policy violations.
- Provide actionable error messages so teams can fix manifests independently.
- Periodically retire expired exceptions and obsolete policies.

## 21. Self-Check

1. Where does admission control sit in the Kubernetes request lifecycle?
2. Why can a Deployment be created successfully while its Pods fail to be created?
3. How do mutating admission and validating admission differ?
4. Why must mutations be idempotent?
5. What profiles does Pod Security Standards define, and what modes does PSA support?
6. What types of rules are well suited to VAP/CEL?
7. Why should an image registry policy also check init containers?
8. What two different questions do RBAC and admission answer?
9. How does ResourceQuota differ from LimitRange?
10. Why is a namespace not a complete security boundary on its own?
11. How do `failurePolicy: Fail` and `Ignore` affect availability and enforcement?
12. Why start with warn/audit before enforcing?
13. When are admission webhooks or policy engines needed instead of VAP alone?
14. What information and bounds should an exception policy include?
15. Does passing admission guarantee a Pod will run and become Ready?

**Suggested Answers:**

1. Admission occurs after authentication/authorization and before the object is persisted by the API server.
2. A Deployment is a separate object; its controller sends Pod creation requests afterward. Those Pod requests go through admission and can be rejected.
3. Mutating webhooks can modify objects; validating webhooks/policies only inspect and accept or reject.
4. An object may go through multiple mutation rounds or resubmissions. Non-idempotent mutations can cause repeated patches, conflicts, or unpredictable results.
5. PSS defines Privileged, Baseline, and Restricted. PSA modes are enforce, audit, and warn.
6. VAP/CEL fits validations based on object contents such as labels, image registries, securityContext, and resource fields.
7. Init containers also run inside Pods and pull/execute their own images; omitting them creates a bypass around image policies.
8. RBAC determines who may submit a request; admission determines whether the submitted object complies with rules.
9. ResourceQuota caps aggregate resources/objects in a namespace; LimitRange sets defaults and min/max bounds per container or Pod.
10. Namespaces do not automatically restrict networking, node access, secret exposure, or cluster-wide permissions; RBAC, NetworkPolicy, and runtime policies are also needed.
11. Fail rejects requests on webhook errors, increasing strictness while risking API workflow disruption. Ignore lets requests proceed during certain webhook errors, favoring availability while risking policy bypass.
12. Warn/audit uncovers violating workloads so they can be fixed before the policy begins blocking deployments.
13. When signature/provenance verification, external data lookups, complex logic, or specialized mutations are required.
14. Owner, justification, resource/namespace scope, expanded privileges, compensating controls, approver, and expiration.
15. No. Admission only accepts the object. The scheduler must still find a node, kubelet/runtime must start containers, and readiness probes must pass.
