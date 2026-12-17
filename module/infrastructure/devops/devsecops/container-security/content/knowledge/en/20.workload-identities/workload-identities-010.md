# Auditing Effective Permissions and Detecting Excess Privileges

A Pod running non-root, using a signed image, mounting no Docker socket, and served solely over HTTPS can still initiate a severe incident if its ServiceAccount holds overly broad permissions. For example, an API needing only to read a single ConfigMap gets bound to `edit` or `cluster-admin`; upon an application RCE, an attacker can use the Pod's own legitimate identity to read Secrets, spin up new workloads, or modify configurations within those granted rights.

Consequently, reviewing a single `Role` file in isolation is insufficient. You must determine **the request's true identity, every grant applying to that identity, resource scope, the authorization chain, and indirect paths turning seemingly harmless permissions into control over other workloads**. This is the subject of **"Auditing Effective Permissions and Detecting Excess Privileges"**, in the **Workload Identities** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module.

This module builds container security thinking across build, distribution, and workload runtime—from image design, vulnerability scanning, and SBOMs to registry security; learners practice limiting Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. Within this context, Kubernetes permissions define part of the blast radius after a container compromise. The goal is not merely "a Role that looks small," but that **every workload can perform strictly the actions it needs, on exact resources, in exact scopes, backed by repeatable verification evidence**.

> **Core Principle:** Effective permissions are the outcome of **identity + all grants + scope + authorizer chain + related admission/policy controls**. RBAC grants are additive; one narrow Role does not cancel broad rights granted through another binding. Verify against the exact identity and specific action, never inferring from a Role's name or from the permissions of the human running `kubectl`.

Cluster, namespace, ServiceAccount, workload, and image names in this lesson are illustrative. Never run permission-altering commands in production just to complete labs. Exercises use authorized sandbox namespaces, prioritizing read-only inspection, `kubectl auth can-i`, dry-runs, and policy reviews; never grant `cluster-admin`, impersonate out-of-scope identities, read Secret contents, or attempt privilege escalation on live clusters.

## Learning Objectives

After this lesson, learners can:

1. Distinguish authentication, authorization, admission, and application-level authorization.
2. Identify the exact username, groups, and ServiceAccount identity of a request.
3. Compute effective RBAC permissions from Roles, ClusterRoles, RoleBindings, ClusterRoleBindings, group grants, and aggregated roles.
4. Analyze namespace/cluster scopes, API groups, resources, subresources, verbs, `resourceNames`, and non-resource URLs.
5. Detect wildcard grants, broad built-in roles, `system:` grants, and group-inherited permissions.
6. Identify indirect privilege escalation paths via `create pods`, modifying workload templates, mounting Secrets, selecting ServiceAccounts, `exec`, `bind`, `escalate`, `impersonate`, and node access.
7. Use `kubectl auth can-i` and authorization reviews for exact subjects and verbs/resources/namespaces without touching sensitive data.
8. Understand limitations of `SelfSubjectRulesReview`, `SubjectAccessReview`, RBAC inspection, and non-RBAC authorizers.
9. Design workflows for inventory, policy-as-code, admission controls, auditing, and drift detection to uncover excess privileges.
10. Complete safe labs, write effective-permission reports, remediate findings, and build production checklists.

## 1. What Are Effective Permissions?

### 1.1. Cannot Be Evaluated from a Single Role

Suppose ServiceAccount `orders-reader` has the following Role:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-settings"]
    verbs: ["get"]
~~~

This Role describes only one grant: reading ConfigMap `orders-settings` in namespace `payments` when bound appropriately. Yet the same ServiceAccount may also hold:

- Another `RoleBinding` granting `edit` in the namespace.
- A `ClusterRoleBinding` granting cluster-wide permissions.
- Permissions via group `system:serviceaccounts:payments`.
- Additional permissions from another control-plane authorizer.
- Indirect capabilities because an actor can create Pods using a stronger ServiceAccount.

Thus, **a narrow Role does not mean a narrow principal**.

### 1.2. Practical Definition

For a given request, determine at minimum:

| Component | Question |
| --- | --- |
| Identity | Which username/groups did the request authenticate as? |
| API action | What is the verb: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`...? |
| Target | Which API group, resource/subresource, object name, and namespace? |
| RBAC grants | Which Role/ClusterRole rules apply across all matching bindings? |
| Other authorizers | Do Node, webhook, or other authorizers participate? |
| Admission | Once authorized, can admission reject or mutate the object? |
| Application policy | Does the app/broker enforce separate tenant, role, or business permissions? |

**Effective permissions** answer a concrete tuple, e.g., "Can `system:serviceaccount:payments:orders-reader` `get` ConfigMap `orders-settings` in `payments`?". No single numeric "permission level" accurately summarizes all possible actions.

### 1.3. Granted Permissions Differ from Observed Usage

A ServiceAccount may be permitted to `list secrets` even though the application has never invoked it. Both facts matter:

- **Granted capability:** what the identity *could* do if its credentials were exercised.
- **Observed behavior:** what audit logs/telemetry show the workload *actually* did over an observation window.
- **Required capability:** what the application *needs* to function properly.

Least privilege shrinks granted capabilities down toward required capabilities while tracking observed behavior. Never treat "never seen in logs" as absolute proof a permission is unneeded; it could belong to rare tasks, failovers, or periodic jobs outside the observation window.

### 1.4. Effective Permissions Can Change Without Restarting Pods

Adding a new `RoleBinding` to a running ServiceAccount can expand API permissions immediately as the authorizer picks up the updated state—no image rebuild or Deployment rollout required. Conversely, changing `serviceAccountName` in a Pod template normally triggers new Pods via rollout. Reviews must therefore monitor **RBAC objects and workload templates** independently.

## 2. Authentication, Authorization, and Admission Are Three Distinct Layers

### 2.1. Which Layers Does a Request Traverse?

~~~mermaid
flowchart TD
  C["Client / Pod / controller"]
  TLS["TLS endpoint"]
  AUTHN["Authentication: determine username and groups"]
  AUTHZ["Authorization: RBAC / Node / Webhook / ABAC"]
  ADMIT["Admission: validate or mutate object if request in scope"]
  API["API operation / persistence"]
  DENY["401 / 403 / admission rejection"]
  C --> TLS --> AUTHN --> AUTHZ
  AUTHN -->|invalid credential| DENY
  AUTHZ -->|unauthorized| DENY
  AUTHZ -->|authorized| ADMIT
  ADMIT -->|rejected by policy| DENY
  ADMIT -->|accepted| API
~~~

Simplified diagram; exact ordering and components depend on request type, API server settings, and extensions. Key takeaways:

- **Authentication** identifies who the caller is; it grants zero resource permissions.
- **Authorization** decides whether the caller may perform the specific action.
- **Admission** validates/mutates API objects within admission scope; it neither replaces authorization checks nor runs on all request types.
- **Application authorization** may check tenant/role/action after requests clear the Kubernetes API or hit another service.

### 2.2. 401, 403, and Admission Rejections

| Outcome | Typical interpretation | Direction to inspect |
| --- | --- | --- |
| `401 Unauthorized` | Missing, wrong, expired, or unaccepted credential | Authentication method, token/cert, issuer, audience, expiry |
| `403 Forbidden` | Identity recognized yet authorization denied, or policy returned forbidden | Username/groups, verb/resource/scope, authorizer, and audit |
| Admission rejection | Authorization passed yet object failed policy validation | Admission webhook/policy, Pod Security, field violations |
| `404 NotFound` | Object/API path absent or hidden per endpoint behavior | API group/version/path, namespace, object name |

Never "fix 403" by granting `cluster-admin`. Never disable admission policies simply because an object failed validation. Identify the exact **request tuple and policy** first before making changes.

### 2.3. Admission Does Not Make a Broad Role Narrow

Suppose a Role allows `create pods` in a namespace while Pod Security Admission blocks `privileged: true`. Admission stops a privileged Pod, yet the Role still lets the caller create other Pods in the namespace—which may select other ServiceAccounts, mount Secrets, or attach volumes unless dedicated policies forbid them. Audit both RBAC capabilities and admission guardrails.

### 2.4. Application Roles Do Not Map Automatically to Kubernetes RBAC

An `admin` role in a web application, Kubernetes ClusterRole `admin`, and cloud IAM `AdministratorAccess` are three completely separate concepts. Never equate identical role names with identical permissions. An app may manage tenants in a database while **needing zero permission to modify Kubernetes Deployments**.

## 3. Identifying Exact Identities: Users, Groups, and ServiceAccounts

### 3.1. Kubernetes Authorizers Evaluate Username and Groups

Post-authentication, the request context carries a username, groups, and optional extra attributes. RBAC can bind:

- `kind: User`: username provided by the authenticator.
- `kind: Group`: group memberships from the authenticator.
- `kind: ServiceAccount`: a specific SA identified by namespace and name.

For an SA, the username typically follows:

~~~text
system:serviceaccount:<namespace>:<service-account-name>
~~~

Example:

~~~text
system:serviceaccount:payments:orders-reader
~~~

Never guess groups solely from a username; inspect the authenticator/cluster identity mapping and audit evidence.

### 3.2. Special ServiceAccount Groups

Common built-in group names:

| Group | Scope |
| --- | --- |
| `system:serviceaccounts` | ServiceAccounts across the cluster |
| `system:serviceaccounts:<namespace>` | ServiceAccounts in that specific namespace |
| `system:authenticated` | Authenticated identities, depending on authenticator |

Bindings targeting `system:serviceaccounts` or `system:authenticated` can open very broad access. A RoleBinding inside a namespace grants only namespaced rights within that binding's namespace, yet a group subject still extends those rights to every SA in that namespace. A ClusterRoleBinding targeting a broad group can span the entire cluster.

### 3.3. Remember OIDC/IdP Groups

Operators often map from OIDC groups such as `platform-admins`, `developers`, or `read-only-auditors`. If a group holds `edit` across multiple namespaces, adding a new user to that group in the IdP grants those rights with zero edits to Kubernetes RBAC objects. Therefore:

- Review IdP group memberships and sync mechanisms.
- Verify username/group claim mappings, prefixes, and case sensitivity.
- Monitor group membership changes in the IdP.
- Never grant cluster-wide rights to a group merely because its name includes "developer" or "operator."

### 3.4. `system:masters` and Privileged Groups

`system:masters` is a special super-privileged Kubernetes group capable of bypassing standard authorization checks depending on control-plane configuration. Never assign it to ordinary humans or workloads; guard credentials in this group like break-glass superuser credentials. Standard `kubectl auth can-i` reviews do not substitute for auditing how credentials carrying privileged groups are distributed.

### 3.5. Impersonation Permissions Alter the Evaluated Identity

When authorized to impersonate a user, group, or ServiceAccount, a caller can issue requests acting as that target identity. `impersonate` is highly sensitive:

- Can impersonate `users`, `groups`, `serviceaccounts`, and certain extra attributes.
- Scope can be narrowed via `resourceNames` in matching rules.
- Broad grants over `system:masters` or admin groups can obscure audit attribution if uncontrolled.
- Audits must capture both the original identity (impersonator) and target identity per audit fields.

### 3.6. Pod Creator Permissions Are Part of Workload Identity Review

A developer lacking direct `get secrets` still has an indirect path if allowed to create arbitrary Pods in a namespace holding Secrets or strong ServiceAccounts. Always check **who can create/modify Pods, Deployments, Jobs, CronJobs, StatefulSets, and RoleBindings**, not just the current SA's permissions.

## 4. The RBAC Model: Rules, Roles, and Bindings

### 4.1. A Rule Describes a Set of Actions

A rule contains:

- `apiGroups`: API group; core API uses empty string `""`.
- `resources`: resources or subresources, e.g., `pods`, `pods/log`.
- `verbs`: actions like `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`.
- `resourceNames` (optional): restricts certain operations to specific object names.
- `nonResourceURLs` (in ClusterRoles): API paths outside Kubernetes resource objects.

Example:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-settings"]
    verbs: ["get"]
~~~

This rule does not mean "read anything named settings"; it grants `get` strictly on one resource type in one API group within the binding's scope.

### 4.2. Role and ClusterRole

| Object | Definition scope | Notes |
| --- | --- | --- |
| `Role` | Namespaced | Rules apply inside the Role's namespace when bound by a RoleBinding |
| `ClusterRole` | Cluster-level object | Can define cluster-scoped rights or reusable namespaced rights |

A ClusterRole bound via a RoleBinding applies strictly to namespaced resources inside that RoleBinding's namespace. Bound via a ClusterRoleBinding, rights apply across the rules' cluster-wide scope. **Read both the role kind and the binding kind**; `ClusterRole` alone does not tell you final scope.

### 4.3. RoleBinding and ClusterRoleBinding

| Binding | Subject | Grant scope |
| --- | --- | --- |
| `RoleBinding` referencing `Role` | User/Group/ServiceAccount | Resources in the RoleBinding's namespace |
| `RoleBinding` referencing `ClusterRole` | User/Group/ServiceAccount | Namespaced resources in the RoleBinding's namespace matching referenced rules |
| `ClusterRoleBinding` referencing `ClusterRole` | User/Group/ServiceAccount | Cluster-wide scope of the ClusterRole rules |

A RoleBinding's ServiceAccount subject must specify its namespace. A binding can list multiple subjects, each receiving its grants. One subject can also receive permissions across multiple bindings.

### 4.4. RBAC Grants Are Additive, With No Deny Rules to Subtract Rights

Standard Kubernetes RBAC expresses only allow rules; **there is no deny rule allowing a narrow RoleBinding to override a broad RoleBinding**. If a user holds:

- RoleBinding A granting `get configmaps`.
- RoleBinding B granting `edit`.
- ClusterRoleBinding C granting `view` cluster-wide.

effective rights equal the union of all grants applied by the authorizer. To remove excess rights, delete or narrow the source grant rather than trying to create a "deny secrets" Role.

### 4.5. RoleBindings Do Not Follow Name-Based Inheritance

Kubernetes RBAC does not infer that `admin` includes `view` because of its name. Built-in roles and aggregated ClusterRoles hold concrete rules inside API objects/controllers; a subject's rights derive strictly from active bindings. Never rely on role names instead of reading `rules` and `roleRef`.

## 5. Scope Analysis: Namespace vs. Cluster

### 5.1. Namespaced Resources

Pods, ConfigMaps, Secrets, Deployments, Jobs, Services, PVCs, and many other resources are namespaced. A RoleBinding in `payments` grants namespaced permissions strictly within `payments`, even when referencing a ClusterRole.

### 5.2. Cluster-Scoped Resources

Nodes, Namespaces, PersistentVolumes, StorageClasses, CustomResourceDefinitions, and many others are cluster-scoped. A namespaced Role cannot grant effective access to cluster-scoped resources as if they lived in a namespace. Cluster-scoped permissions generally require a ClusterRole bound via a ClusterRoleBinding.

### 5.3. Namespace Scope Is Not a Complete Tenant Boundary

A narrow RoleBinding in namespace `team-a` does not automatically stop a principal from:

- Creating Pods selecting a stronger ServiceAccount in the same namespace.
- Reading Secrets by mounting them into workloads if permitted to create Pods without blocking admission.
- Using `pods/exec` against other Pods if granted subresource rights.
- Reaching the node/host via privileged Pods or `hostPath` unless blocked by Pod Security/admission.
- Modifying RoleBindings or workload templates if granted matching permissions.

Multi-tenant clusters require combining namespace isolation, Pod Security Admission, NetworkPolicy/CNI, quotas, storage isolation, admission policies, node separation, and RBAC.

### 5.4. Cross-Namespace Grants

A ClusterRoleBinding can grant permissions across namespaced resources in every namespace. A RoleBinding stays limited to its own namespace, yet replicating bindings across many namespaces still produces wide aggregate access. Inventories should track **principal × namespace × resource × verb**, not merely count Roles.

## 6. Verbs, Resources, Subresources, and Non-Resource URLs

### 6.1. Never Equate `get`, `list`, and `watch`

| Verb | Practical meaning |
| --- | --- |
| `get` | Read a single object by name |
| `list` | Read an entire collection, typically returning many objects |
| `watch` | Continuously stream changes to a collection/resource |
| `create` | Create an object or invoke an operation mapped to `create` |
| `update` | Replace an object per API semantics |
| `patch` | Partially update an object |
| `delete` | Delete an object |
| `deletecollection` | Delete a collection where supported by API/resource |

`list`/`watch` can expose far more objects than `get` on one object, and `watch` yields a live stream of metadata/data updates. Grant strictly the verbs an app needs—never `*` for convenience.

### 6.2. Subresources Are Distinct Permission Surfaces

Examples:

| Resource/subresource | Risk to inspect |
| --- | --- |
| `pods/log` | Can expose logs, including credentials if app logs improperly |
| `pods/exec` | Enables running processes/shells inside containers per request semantics |
| `pods/attach` | Connects to running process streams |
| `pods/portforward` | Opens network forwarding to Pod ports |
| `pods/proxy`, `services/proxy` | Proxies traffic to workloads/services |
| `nodes/proxy` | Can reach kubelet/node endpoints; highly sensitive |
| `serviceaccounts/token` | Invokes TokenRequest to mint tokens per policy/audience |
| `certificatesigningrequests/approval` | Approves CSRs, affecting identity/certificate lifecycles |

Exact verbs depend on HTTP/API methods and resources; reviews must inspect both `resources` and subresources rather than assuming `get pods` grants `pods/exec`.

### 6.3. Non-Resource URLs

The Kubernetes API also serves endpoints that are not resource objects, such as certain discovery/health paths. A ClusterRole can specify `nonResourceURLs` with verbs like `get`. This is separate from `resources: ["pods"]`. Wildcard rules like `/*` require careful review and should not be granted to ordinary apps.

### 6.4. `resourceNames` Is Useful Yet Bounded

`resourceNames` can restrict certain operations to named objects. However:

- `get`, `update`, `patch`, and `delete` can be scoped by name.
- `list`/`watch` with `resourceNames` normally requires clients to pass field selector `metadata.name=<name>` for authorization.
- `create` generally cannot be restricted by resource name using `resourceNames`, because the name is not evaluated identically during creation authorization.
- Some subresources/operations follow distinct semantics.

Never treat `resourceNames` as complete tenant isolation. Always test against the exact request patterns your client sends.

## 7. Wildcards and Built-In Roles: Frequently Overlooked Grants

### 7.1. Wildcards Expand Automatically With Future APIs

~~~yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
~~~

This rule is sweeping because it grants every verb on every resource across every API group within binding scope. When clusters install new CRDs or operators, wildcards automatically extend to new resource types the Role author never anticipated. Wildcards therefore carry **future expansion risk**, beyond today's resources.

Wildcards in individual fields also require scrutiny:

- `apiGroups: ["*"]`: spans multiple API groups.
- `resources: ["*"]`: spans resources and subresources per RBAC semantics.
- `verbs: ["*"]`: includes rare or newly introduced actions.
- `nonResourceURLs: ["*"]` or `["/*"]`: opens API paths outside resource objects.

If a controller legitimately needs broad access in one API group, consider listing explicit resources/verbs, splitting Roles, and setting review dates. Wildcard exceptions need an owner, justification, blast-radius assessment, and review expiry.

### 7.2. Common Built-In ClusterRoles

| Role | Purpose / characteristics | Risk if misgranted |
| --- | --- | --- |
| `cluster-admin` | Sweeping administrative privileges; reserved for cluster admins/break-glass per policy | Compromise can impact the entire cluster |
| `admin` | Administers most namespaced resources when bound via RoleBinding | Can manage workloads/RoleBindings and create indirect paths |
| `edit` | Reads/modifies many namespaced resources, including accessing Secrets and running Pods under namespace SAs | Usually far too broad for an app reading one config |
| `view` | Read-only across most namespaced resources, typically excluding Secrets and some sensitive rights | Still exposes metadata/configs; not automatically safe for every SA |

Built-in roles are **standard permission sets that can evolve across Kubernetes versions and aggregation**. Inspect live rules in the cluster. Never assign `view` to every workload merely because it lacks write verbs; metadata and ConfigMaps can still hold sensitive information.

### 7.3. Built-In `edit` Role and Indirect Access Paths

`edit` is not merely "reading and editing harmless objects." Inside a namespace, managing workloads and accessing Secrets lets an actor:

- Alter Deployments/Jobs to execute attacker-controlled code.
- Launch Pods referencing other ServiceAccounts in the namespace.
- Mount Secrets into Pods unless blocked by admission.
- Read/modify data in numerous namespaced resources.

Binding `edit` to a CI runner, bot, or application controller can thus enable privilege escalation even if `get secrets` is not obvious in a narrower Role the reviewer inspected.

### 7.4. Built-In `view` Does Not Prove "Zero Sensitive Data"

A `view` grant reads Pods, Deployments, ConfigMaps, and metadata. ConfigMaps might mistakenly store passwords/tokens; Pod specs expose env references, image paths, volume names, and topology. Reviews must examine data classification, logging, and workload metadata rather than trusting a built-in role label.

### 7.5. Never Edit Built-In `system:` Roles Directly

Many ClusterRoles/Bindings prefixed with `system:` are created by Kubernetes and may **auto-reconcile** on API server restarts. Direct edits risk being overwritten or breaking control-plane operations. Create dedicated custom Roles/ClusterRoles and owned bindings; never alter `system:node`, `system:discovery`, or system roles just to "test" permissions.

## 8. Aggregated ClusterRoles and Label-Inherited Permissions

### 8.1. Aggregation Combines Rules

A ClusterRole can define an `aggregationRule` selecting other ClusterRoles by labels. The ClusterRole aggregation controller merges their rules into the target role's `rules`. For example, a UI role can pull rules from custom roles carrying a designated label.

~~~yaml
# Illustrative structural example; never apply to shared clusters.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: team-observer
aggregationRule:
  clusterRoleSelectors:
    - matchLabels:
        rbac.example.test/aggregate-to-observer: "true"
rules: []
~~~

Any ClusterRole bearing the matching label contributes rules. When reviewing permissions, inspect:

1. `aggregationRule` of the target role.
2. Labels on all matching ClusterRoles.
3. Current aggregated `rules`.
4. Controllers/actors permitted to create or patch ClusterRoles/labels.

### 8.2. Label Mutation Can Alter Permissions

If an actor can patch ClusterRole labels, they can cause a new role to aggregate into an already broadly bound role. Effective permissions expand **via label selection**, even though no binding subject changed. Protecting labels and ClusterRole admin rights is part of RBAC review.

### 8.3. Built-In Aggregation Labels

Kubernetes defines standard labels aggregating custom rules into built-in roles like `view`, `edit`, or `admin`. Add `rbac.authorization.k8s.io/aggregate-to-view: "true"` only when fully clear who holds that role and what data becomes readable. A custom CRD holding credentials/tenant data aggregated into `view` can expose that data to a broad viewer audience.

### 8.4. Verifying Aggregation

~~~sh
# Read cluster roles only; requires list/get clusterroles permissions.
kubectl get clusterroles
kubectl get clusterrole team-observer -o yaml
kubectl get clusterroles --show-labels
~~~

Never rely solely on Git files if operators or administrators create ClusterRoles directly on the cluster. Compare desired vs. actual state and inspect reconciled `rules`.

## 9. Authorization Modes Beyond RBAC

### 9.1. Authorization Chains Can Include Multiple Authorizers

The Kubernetes API server can enable multiple authorizers, such as:

- **Node authorizer:** checks kubelet/node identity permissions on resources tied to scheduled Pods/nodes.
- **RBAC authorizer:** evaluates Role/ClusterRole bindings.
- **Webhook authorizer:** delegates authorization checks to an external policy service.
- **ABAC authorizer:** attribute-based policies in older or specialized clusters.
- Additional mechanisms/authorizers depending on version and distribution.

Ordering and combination semantics depend on API server configuration. An authorizer returns `Allow`, `Deny`, or `NoOpinion`; understand how your cluster merges them. Never assume RBAC is the sole authority if webhooks, ABAC, or the Node authorizer are active.

### 9.2. What Does `kubectl auth can-i` Check?

`kubectl auth can-i` submits a **SelfSubjectAccessReview** asking the authorizer whether the current identity may perform a specific request tuple. Adding `--as` requests impersonation; if permitted, it evaluates the impersonated identity. It is great for targeted queries, though it does not always enumerate every conceivable capability.

### 9.3. `SelfSubjectRulesReview` May Be Incomplete

`kubectl auth can-i --list` uses `SelfSubjectRulesReview` to enumerate rules in a namespace. Responses can return `incomplete` or `evaluationError` when an authorizer cannot enumerate full rules—some authorizers evaluate requests dynamically without listing rules like RBAC. Therefore:

- Query `can-i` for specific sensitive actions individually.
- Inspect `incomplete`/`evaluationError` flags rather than ignoring them.
- Inspect RBAC objects and external policy sources directly.
- Never treat an empty list or missing rules as absolute proof of zero permissions.

### 9.4. `SubjectAccessReview` and Review Creation Rights

`SubjectAccessReview` lets a service or administrator ask the API server whether a specific subject is authorized. It suits external authorization integrations, yet callers need permission to create reviews and must protect requests/responses. For checking your own current rights, `SelfSubjectAccessReview` fits better. Never grant `create subjectaccessreviews` to every app Pod just for self-auditing.

### 9.5. Admission Policy Is Not an Authorizer

ValidatingAdmissionPolicy, admission webhooks, and Pod Security Admission check objects during admission. A policy can block a `privileged` Pod even when RBAC allows `create pods`, without removing the underlying Role grant. Reviews must document:

- RBAC authorization result.
- Triggered admission policies/webhooks.
- Policy mode: `audit`, `warn`, or `enforce`.
- Namespace/selector/exception coverage.
- Who can modify or disable the policy.

### 9.6. Node Authorizer and Kubelet Access

The Node authorizer serves kubelet identities, not application Pods requesting `nodes/proxy`. Read/edit rights on Nodes, proxying to kubelet, or accessing node filesystems can bypass namespace boundaries. Audit `nodes/proxy`, `nodes/stats`, `nodes/log`, `nodes/metrics`, `nodes/spec`, and version-specific subresources/endpoints. Never grant node proxy access to workloads absent an approved platform use case.

## 10. Indirect Privilege Escalation Paths to Detect

### 10.1. `create pods` Can Mean Using Another Identity

An actor able to create arbitrary Pods in a namespace can pick a higher-privilege ServiceAccount via `spec.serviceAccountName` unless restricted by admission. This renders "no `get secrets`" insufficient to guard Secrets. Evaluate Pod Security, allowed SA lists, Secret mounts, volume sources, host namespaces, and image trust.

### 10.2. Modifying Workload Templates Can Swap Code Under an Existing SA

`patch`/`update` on Deployments, StatefulSets, DaemonSets, Jobs, or CronJobs lets callers alter images, commands, volumes, or SA selections. If the workload runs a strong SA, the actor can swap code executing inside the same trust boundary. Review `patch`/`update` on controllers as code-execution rights, not harmless metadata edits.

### 10.3. Direct Secret Reads vs. Indirect Secret Mounts

`get/list/watch secrets` is a sensitive direct right. Yet someone able to create Pods in a namespace can mount Secrets into a Pod and read them in-process unless blocked by admission and policies. Therefore:

- Do not stop at asking `can-i get secrets?`.
- Also check `can-i create pods`, workload patches, and `pods/exec`.
- Enforce admission controls over Secret references and ServiceAccount selection.
- Segment namespaces by trust boundary and never share Secrets across tenants.

### 10.4. `pods/exec`, `pods/attach`, `pods/portforward`

These permissions allow interacting with running workloads:

- `pods/exec`: access process/container contexts, files, and credentials readable by the process.
- `pods/attach`: connect to process streams.
- `pods/portforward`: tunnel network connections to Pod service ports.

Never grant these to app runtimes for "easy debugging." Restrict to time-bounded break-glass workflows with auditing, approvals, and policy-compliant session recording.

### 10.5. `bind` and `escalate`

RBAC defines special verbs:

- `bind`: permits binding a Role/ClusterRole that the caller lacks sufficient permissions to bind under anti-escalation rules.
- `escalate`: permits creating/updating a Role/ClusterRole with permissions exceeding the caller's own rights.

`bind`/`escalate` should belong strictly to platform administrators and specialized controllers. Audit every grant containing these verbs alongside target `roleRef`, resource names, and scope.

### 10.6. `impersonate`

`impersonate` on users/groups/ServiceAccounts lets callers submit API requests under another identity. If a subject can impersonate a privileged principal, it assumes that principal's rights during impersonated calls. Scope `resourceNames`/namespaces/subjects tightly, verify auditing of original callers, and never grant impersonation to app SAs.

### 10.7. TokenRequest: `serviceaccounts/token`

Permission to create tokens via `serviceaccounts/token` lets callers mint tokens for ServiceAccounts within scope, carrying requested audiences and expiries per API policy. This is credential-issuance capability, not "reading SA metadata." Verify exact SA names, namespaces, audiences, and caller rights; never grant broadly to controllers that do not mint tokens.

### 10.8. CSR Approval and Certificate Identities

Permission to approve CertificateSigningRequests affects client certificate issuance. Signed certificates can map to usernames/groups per authenticator/subject configuration. Audit `certificatesigningrequests/approval`, `signerName`, usages, and approver policies. Never bind CSR approval to ordinary workloads.

### 10.9. Node/Host Paths and Workload Execution

Combining Pod creation with privileged Pods, `hostPath`, `hostPID`/`hostNetwork`, `nodes/proxy`, or runtime sockets opens paths to the host node. Admission controls and Pod Security Standards mitigate many configs, yet require checking enforcement and exemptions. Never assume namespace boundaries protect nodes when Pod specs allow host mounts.

### 10.10. Summary of Escalation Paths

| Initial permission | Risk path | Primary control |
| --- | --- | --- |
| `create pods` | Pick SA/Secret/volume in namespace | Admission SA allowlist, namespace isolation, Pod Security |
| `patch deployments` | Alter workload image/command/SA | GitOps controls, approvals, image verification |
| `get secrets` | Read credentials directly | Withhold unless needed; Secret separation/audits |
| `pods/exec` | Read files/tokens or control app processes | Break-glass, short-lived access, audits |
| `pods/portforward` | Tunnel into internal service endpoints | Restrict RBAC, approvals, audits |
| `bind`/`escalate` | Create privileged bindings/Roles | Restrict to platform security admins |
| `impersonate` | Call APIs as stronger principals | Scope subjects, audit origin/target |
| `serviceaccounts/token` | Mint tokens for SAs | Scope audience/SA, least privilege |
| CSR approval | Mint certificate identities | Signer/usage policies, approval workflow |
| `nodes/proxy` | Reach kubelet/node APIs | Withhold from apps, harden nodes |

## 11. Effective Permission Review Workflow

### 11.1. Start from the Workload and Required Behavior

Never start by picking a built-in role and trying to justify it. Start from the application:

1. Workload name, namespace, owner, image digest, and environment.
2. Which ServiceAccount does the Pod/Deployment/Job actually use?
3. Does the workload genuinely call the Kubernetes API?
4. If yes, which exact request tuples does it emit across normal flows, scheduled jobs, and failovers?
5. Which resources hold sensitive data or impact cluster state?
6. Who can create/modify workloads running under that SA?
7. Which permissions are granted directly, via groups, or via other bindings?

Gather evidence from audit logs, app client configs, and code reviews. Never extract tokens just to "see who it is"; Pod specs, SA objects, and API audit identities normally identify the principal cleanly.

### 11.2. Inventory by Subject and Binding

| Field | Example |
| --- | --- |
| Subject kind/name/namespace | ServiceAccount / `orders-reader` / `payments` |
| Username/groups | `system:serviceaccount:payments:orders-reader` and matching groups |
| Binding | `payments-read-config`, `platform-observer` |
| Role reference | Role or ClusterRole |
| Scope | Namespace `payments` or cluster-wide |
| Rules | API groups, resources, subresources, verbs, `resourceNames` |
| Grant source | Direct SA, namespace group, IdP group, ClusterRoleBinding |
| Owner | Team / platform controller |
| Last review / expiry | Date and cadence |
| Required? | Required / unused / unknown |

One subject may appear in multiple bindings. One group grant may affect many subjects. One ClusterRole may aggregate others. Resolve **every relationship**, not just a Role matching the SA's name.

### 11.3. Eight-Step Process

~~~text
1. Resolve actual identity:
   Pod -> serviceAccountName -> namespace -> authenticated username/groups

2. Inventory direct and group grants:
   RoleBindings + ClusterRoleBindings + subjects

3. Resolve referenced roles:
   Role + ClusterRole rules + aggregation selectors + labels

4. Resolve request surface:
   apiGroup/resource/subresource/verb/namespace/name/nonResourceURL

5. Inspect other authorization sources:
   Node, webhook, ABAC, custom policy, authenticator group mapping

6. Identify indirect privilege paths:
   pod/workload create or patch, exec, secrets, bind/escalate/impersonate,
   token request, CSR approval, nodes/proxy, cloud federation

7. Validate targeted permissions:
   can-i / review API / audit evidence / approved runtime tests

8. Compare required vs granted vs observed:
   remove unnecessary grants with owner, canary, rollback and retest
~~~

### 11.4. Severity Classification

| Severity | Example | Remediation direction |
| --- | --- | --- |
| Critical | App SA holds `cluster-admin`; untrusted tenant impersonates admin; unrestricted `bind`/`escalate` | Incident / urgent privilege reduction |
| High | SA broadly reads/lists Secrets; can create Pods with privileged SA; `nodes/proxy` | Restrict immediately under change control |
| Medium | Wildcard resources/verbs in namespace; broad `exec`/`portforward`; large group grants | Schedule narrowing and monitoring |
| Low / Informational | Broad metadata reads; unused role grants pending full observation window | Confirm owner/retention, verify need |

Severity must reflect **impact, exposure, subject trust, scope, and data sensitivity**—not merely rule counts.

## 12. Using `kubectl` for Safe Inspection

### 12.1. Inventory Namespaced RBAC

~~~sh
# Strictly inside namespaces you are authorized to review.
kubectl -n payments get serviceaccounts
kubectl -n payments get roles
kubectl -n payments get rolebindings
kubectl -n payments get rolebindings -o wide
~~~

### 12.2. Inventory Cluster-Scoped Bindings and Roles

~~~sh
# Requires read rights on cluster-scoped RBAC objects.
kubectl get clusterroles
kubectl get clusterrolebindings
kubectl get clusterrolebindings -o wide
~~~

Never dump all objects in production if outputs contain out-of-scope internal metadata. Filter to exact namespaces/subjects and store evidence in access-controlled repositories.

### 12.3. Read Exact `roleRef` and `subject`

~~~sh
kubectl -n payments get rolebinding payments-read-config -o yaml
kubectl get clusterrolebinding platform-observer -o yaml
kubectl get clusterrole read-configmaps -o yaml
~~~

Inspect:

- Subject `kind`, `name`, `namespace`.
- `roleRef.kind`, `roleRef.name`, `roleRef.apiGroup`.
- Namespace of the RoleBinding.
- Role/ClusterRole `rules`.
- ClusterRole label selectors/`aggregationRule`.
- `resourceNames`, wildcards, and subresources.

### 12.4. Test Exact User/SA Permissions

With approved impersonation permissions:

~~~sh
kubectl auth can-i get configmaps \
  --resource-name=orders-settings \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i list secrets \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i create pods \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i patch deployments.apps \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader
~~~

These queries neither read ConfigMap/Secret contents nor create Pods. If impersonation is denied, record `UNKNOWN: reviewer cannot impersonate` rather than requesting cluster-wide rights to bypass it.

### 12.5. Test Subresources

~~~sh
kubectl auth can-i get pods/log \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i create pods/exec \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i create pods/portforward \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader
~~~

These commands illustrate resource/subresource tuples; exact API method/verb mapping should be verified per operation and client. Never open live shells, port-forwards, or read live logs just to verify a permission when `can-i` answers the authorization question.

### 12.6. `--list` Helps Yet Is Not Complete Proof

~~~sh
kubectl auth can-i --list \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader
~~~

Inspect warnings, `incomplete`, and evaluation errors carefully. `SelfSubjectRulesReview` may fail to enumerate grants from non-RBAC authorizers, and results still require checking group memberships, impersonation, and effective cluster scope. `--list` never replaces targeted checks for `get secrets`, `create pods`, `bind`, `impersonate`, or subresources.

### 12.7. Never Substitute Your Own `kubectl auth can-i` for the Workload's

~~~sh
# Checks the current kubectl context identity, NOT the Pod's SA by default.
kubectl auth can-i --list -n payments
~~~

Document who ran the command, the kubeconfig context, cluster, and timestamp. If a reviewer runs with an admin kubeconfig, their permissions do not represent the workload.

### 12.8. Commands to Avoid in Routine Reviews

~~~text
ANTI-PATTERN:
  kubectl get secrets -A -o yaml
  kubectl get secret <name> -o jsonpath='{.data.token}'
  kubectl create token <privileged-serviceaccount>
  kubectl exec <production-pod> -- cat /var/run/secrets/...
  kubectl auth can-i --as=system:masters ...
~~~

These commands read or mint credentials, leak data, or emulate superuser identities. Permission reviews can rely on metadata, manifests, targeted authorization checks, and audit evidence without touching real secrets.

## 13. `SubjectAccessReview` and API-Based Permission Checking

### 13.1. Three Common Review APIs

| API | Question |
| --- | --- |
| `SelfSubjectAccessReview` | Can I (the current request identity) perform this action? |
| `SelfSubjectRulesReview` | Which rules can be enumerated for me in this namespace? |
| `SubjectAccessReview` | Can a specific subject perform this action? |

`kubectl auth can-i` wraps targeted authorization checks cleanly via CLI; `--list` calls rules review. These APIs query the cluster's authorizers, though callers and permissions to invoke them differ.

### 13.2. When to Use `SubjectAccessReview`

A policy service or platform controller may need to check another subject's permissions. It submits a `SubjectAccessReview` containing user/groups and resource attributes. This API requires permission to create reviews, and responses carry `allowed`/`denied`/`reason`/`evaluationError` per API semantics. Never grant `create SAR` to every app runtime just for self-checks.

### 13.3. `allowed`, `denied`, and `evaluationError`

- `allowed: true`: the authorizer permits the request per evaluation.
- `denied: true`: the authorizer explicitly denies it.
- `evaluationError`: an error occurred during evaluation; never treat as simple deny or pass without understanding the response.
- If neither allow nor deny is conclusively asserted, investigate the reason and active authorizers.

Review tooling should fail closed on sensitive operations when results are `UNKNOWN` or incomplete, without misinterpreting infrastructure errors as "the principal definitely lacks permissions."

### 13.4. `SelfSubjectRulesReview` Is Not a Complete Inventory for All Authorizers

An authorizer may evaluate individual requests dynamically without enumerating all rules. In that case `SelfSubjectRulesReview` marks itself incomplete. Treat it as an **inventory hint**, not the sole authority. Still inspect RBAC objects, IdP groups, external webhook policies, and targeted `can-i` queries.

### 13.5. Impersonation Requires Governance

`--as` performs genuine API impersonation, not a harmless local simulation. Only explicitly authorized staff may use it. Follow these rules:

- Use test identities inside sandbox namespaces.
- Restrict who can impersonate and within what scope.
- Log origin and target in audits.
- Never impersonate `system:masters` or admin principals in labs.
- Never use impersonation to perform destructive changes.

## 14. Reading Audit Logs to Spot Excess Privileges

### 14.1. Audit Logs Reveal Observed Behavior

Kubernetes audit logs help identify:

- User/ServiceAccount username and groups.
- Verb, API group, resource/subresource, namespace, and object name.
- Request URI, source IP, user agent, and timestamp.
- Stage/result/status code per audit policy.
- Request/response metadata or bodies depending on audit level.

Not all clusters enable identical audit verbosity. Audit policies may record only `Metadata`, `Request`, or `RequestResponse`; never assume full bodies are present. Avoid writing Secrets or raw credentials into audit storage.

### 14.2. Spotting Excess Rights from Logs

Suppose a workload needs only to read a ConfigMap, yet 30 days of audits show:

- Frequent `get configmaps`: observed need confirmed.
- Zero `list secrets`: likely excess grant, yet confirm code paths and failover behavior.
- Unused `create pods`: high-risk grant needing investigation.
- `patch deployments` from a runtime SA: verify controller design.

**Unobserved ≠ unneeded.** Cross-check application code, release history, scheduled batch windows, disaster recovery drills, and owner confirmation before pruning.

### 14.3. Detecting Anomalies

Patterns warranting inspection:

- An SA calling API resources never previously used by that workload.
- `list`/`watch` across all Secrets/Pods/ConfigMaps when only `get` on one object is needed.
- API calls originating from unusual source IPs, nodes, or regions.
- A Pod SA starting to `create pods`, `patch rolebindings`, or `impersonate`.
- RoleBindings/ClusterRoleBindings modified outside GitOps deployment windows.
- An SA suddenly making many new API calls right after an image digest change.
- One token/SA used across multiple workloads or unexpected sources.

Correlate audits with Pod UID, image digest, namespace, node, deployment revision, and incident timelines.

### 14.4. Audit Policy Trade-Offs

Too low an audit level misses evidence; `RequestResponse` on every request inflates storage, costs, and data-leak risk. Tailor levels by sensitivity:

- `Metadata` for standard inventory and attribution.
- Request/response bodies only for justified cases with proper redaction.
- Exclude/omit sensitive endpoints/objects via documented policies without blinding security monitoring.
- Protect audit backends with IAM/RBAC, encryption, retention, and immutability.

## 15. Effective Permission Matrix: Required, Granted, Observed

### 15.1. A Useful Review Matrix

| Subject | Namespace | Resource / action | Required | Granted | Observed | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| `orders-reader` | `payments` | `get configmaps/orders-settings` | Yes | Yes | Yes | Keep |
| `orders-reader` | `payments` | `list secrets` | No | Yes | No | Remove after owner confirmation |
| `orders-reader` | `payments` | `create pods` | No | Yes via `edit` | No | High-priority removal |
| `orders-reader` | cluster | `nodes/proxy` | No | No | No | No grant |
| `payments-operator` | `payments` | `patch deployments` | Yes | Yes | Yes | Keep with audit |

`Required` comes from application owner/design, `Granted` from effective authorization, and `Observed` from audits/telemetry over a sufficient window. Decisions are keep, narrow, remove, exception, or unknown.

### 15.2. Rating Excess Privilege Severity

Do not just count verbs. Weigh:

- Data sensitivity: Secrets, customer data, keys, control-plane configs.
- Scope: single object, single namespace, or cluster-wide.
- Mutability: read, write, delete, execute, impersonate, mint credentials.
- Reachability: does the Pod have network paths/API endpoints and credentials?
- Indirect paths: creating Pods, exec, mounting volumes, updating workloads.
- Exposure: public app, internal service, untrusted CI, multi-tenant.
- Duration: static/legacy tokens, short-lived tokens, group memberships.
- Detection/revocation: audit coverage, alerts, response time.

Cluster-wide `get` on ConfigMaps can pose less risk than `create pods` inside a namespace holding privileged SAs; base severity on real impact.

### 15.3. Handling Grants With Unclear Need

When a grant shows no observed use:

1. Mark `UNKNOWN` instead of deleting immediately.
2. Identify the owner and associated feature.
3. Extend observation across batch, failover, and release cycles.
4. Inspect code/client API calls and runbooks.
5. Test tightening in sandbox/canary.
6. Keep a rollback plan ready and monitor 401/403 rates and SLOs.
7. Remove only after owner approval and evidence.

## 16. Drift Detection and Governance

### 16.1. Changes to Track

- Role/ClusterRole `rules`, labels, and `aggregationRule`.
- RoleBinding/ClusterRoleBinding `subjects`, `roleRef`, and namespaces.
- ServiceAccount/Pod `serviceAccountName` and automount settings.
- Deployment/Job/StatefulSet/DaemonSet Pod templates.
- Namespace labels, OIDC group mappings, and external identity provider updates.
- Admission policies, webhook configurations, and exemptions.
- Cloud workload identity annotations and trust policies.
- API server authorizer modes/configurations.

### 16.2. Desired State vs. Actual State

A GitOps repo may describe a narrow Role while manual edits or legacy controllers leave extra bindings live in the cluster. Conversely, controllers can aggregate rules into a ClusterRole after a new custom role appears. Always compare:

1. Git / desired manifests.
2. Live API objects post-admission/controllers.
3. Effective `can-i` results for sensitive actions.
4. Audit events recording who changed what and when.
5. IdP/cloud identity mappings outside the Kubernetes API.

### 16.3. What Should Policy-as-Code Flag?

CI/admission can flag:

- `verbs: ["*"]`, `resources: ["*"]`, `apiGroups: ["*"]`.
- `cluster-admin` bindings on app ServiceAccounts.
- `system:serviceaccounts`/`system:authenticated` bound to sensitive rights.
- `get/list/watch secrets` without an owned exception.
- `bind`, `escalate`, `impersonate`, `serviceaccounts/token`, CSR approval.
- `nodes/proxy`, `pods/exec`, `pods/portforward`.
- Pod creators allowed to select privileged SAs or mount sensitive Secrets.
- ClusterRole aggregation labels added outside policy.
- Manual edits to built-in/system roles.

Manifest linters lack visibility into IdP groups, webhook authorizers, live cluster bindings, and cloud IAM. Runtime reconciliation and periodic access reviews remain mandatory.

### 16.4. Permission Review Pseudocode

~~~text
for each workload:
  resolve actual serviceAccountName and namespace
  resolve authenticated username and groups
  gather all RoleBindings and ClusterRoleBindings matching subject/groups
  resolve each roleRef to Role/ClusterRole rules
  include ClusterRole aggregation and selected labels
  include external authorizer / IdP / cloud trust context

  for each required API operation:
    evaluate identity + verb + apiGroup + resource/subresource
      + namespace + name/nonResourceURL
    compare can-i / authorization review result
    compare with application required behavior and audit observations

  enumerate escalation paths:
    pod/workload create or patch, exec, secrets, bind, escalate,
    impersonate, token request, CSR, nodes/proxy

  mark every grant:
    REQUIRED / EXCESS / EXCEPTION / UNKNOWN
  require owner + expiry for every exception
  emit findings with evidence and remediation proposal
~~~

### 16.5. Never Blindly Delete All Wildcards or Built-In Bindings

System controllers may genuinely require broad permissions. Deleting unfamiliar bindings can crash cluster, network, or storage controllers. Roll out policy in phases:

1. Audit / report.
2. Owner review.
3. Warning and remediation window.
4. Enforce for workload tiers with clear baselines.
5. Exceptions with scopes, owners, expiries, and monitoring.

## 17. Incident Response When Excess Effective Permissions Are Found

### 17.1. Trigger Signals

- Workload SA holds `cluster-admin` or unapproved wildcard grants.
- Untrusted actor can create Pods referencing a privileged ServiceAccount.
- Runtime app SA unusually reads/lists Secrets or patches RoleBindings.
- `bind`, `escalate`, `impersonate`, or `nodes/proxy` appears on unapproved principals.
- ClusterRole aggregation labels changed and widened a role.
- Audits show an SA/token calling APIs from an unexpected Pod, image, or source.
- Cloud workload identity principal holds IAM permissions exceeding its use case.

### 17.2. Phase 1 — Verify and Preserve Evidence

1. Record cluster, namespace, username/groups, Pod UID, SA, image digest, and timestamps.
2. Snapshot involved Roles/ClusterRoles/Bindings through controlled audit channels.
3. Identify exact request tuples and allowed/denied outcomes.
4. Check IdP group memberships, external authorizers, and cloud trust policies.
5. Identify who can create/patch workloads or choose privileged SAs.
6. Correlate audit events with releases, runtime alerts, and source IPs.
7. Protect evidence; never print raw tokens or inspect Secret values unless required for incident scoping.

### 17.3. Phase 2 — Controlled Privilege Reduction

| Finding | Containment to consider |
| --- | --- |
| App SA bound to `cluster-admin` | Remove over-broad grant under change/incident approval; provision minimal Role if needed |
| Overly broad group grant | Narrow IdP group/binding; verify remaining users |
| `create pods` for untrusted tenant | Temporarily restrict workload creation; enforce allowed SA/admission |
| Over-broad `pods/exec`/portforward | Restrict break-glass grants; review sessions/audits |
| `bind`/`escalate`/`impersonate` | Remove unauthorized rights; audit prior Role/Binding edits |
| `get/list secrets` | Narrow access; rotate accessed credentials if evidence indicates exposure |
| Over-broad cloud role | Narrow IAM trust/actions; revoke downstream sessions where supported |
| Aggregation label drift | Identify contributing ClusterRole; revert labels/rules per owner |

Never mass-delete system roles or built-in bindings. Before changing production, identify dependent controllers, prepare canary/rollback, and secure approvals.

### 17.4. Phase 3 — Determine Whether Permissions Were Used

- Audit records: API actions, objects, status codes, identities, sources.
- Secrets/data: which credentials may have been read; rotate/revoke per impact.
- Workloads: new Pods/Jobs, image swaps, command/volume/SA changes.
- RBAC: RoleBinding/ClusterRoleBinding edits, aggregation label changes.
- Identity: impersonation, token requests, CSR approvals.
- Node: kubelet/node proxies, privileged Pods, `hostPath`/runtime sockets.
- Cloud: IAM role assumptions, token exchanges, data accesses.

Distinguish **excess grant existed**, **actor could use it**, **request attempted**, **request succeeded**, and **asset accessed**.

### 17.5. Phase 4 — Recovery and Recurrence Prevention

1. Build minimal Roles/Bindings from required operations.
2. Assign dedicated ServiceAccounts per workload and disable auto-mount where unneeded.
3. Prevent Pod creators from choosing privileged SAs via admission/namespace controls.
4. Protect RBAC edits and aggregation labels via GitOps/approvals.
5. Add targeted `can-i` tests and CI policy checks.
6. Enable audits/alerts on high-risk verbs and resource mutations.
7. Inspect image provenance, RCE root causes, secrets, and downstream cloud identities.
8. Canary roll out, verify positive/negative permissions, and validate application SLOs.

### 17.6. Incident Closure Criteria

Close once grant source, scope, actual usage, and data impact are established; excess permissions are pruned; valid actions work; forbidden actions deny; audits/alerts cover the surface; exception owners/expiries are recorded; and the RCA captures corrective actions. If audit evidence is missing, document the gap explicitly rather than asserting "not abused."

## 18. Lab A — Inventorying RBAC in a Sandbox Namespace

### 18.1. Objective and Scope

Learners map a ServiceAccount and every visible grant in sandbox namespace `rbac-lab`. The lab performs read-only API reads only. Never create/edit RoleBindings, read Secret data, invoke `exec`, or impersonate out-of-scope identities.

### 18.2. Inventory Commands

~~~sh
# Sandbox namespace with authorized read access.
kubectl -n rbac-lab get serviceaccounts
kubectl -n rbac-lab get roles
kubectl -n rbac-lab get rolebindings
kubectl -n rbac-lab get rolebindings -o yaml

# Cluster-level RBAC inventory ONLY when granted read rights.
kubectl get clusterroles
kubectl get clusterrolebindings
~~~

### 18.3. Worksheet Tables

For each RoleBinding, complete:

| Binding | Subject kind/name/namespace | RoleRef kind/name | Binding namespace |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

Then resolve rules of each Role/ClusterRole:

| Subject | API group | Resource/subresource | Verbs | Names | Scope |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

If lacking rights to read cluster-wide bindings, mark that portion `UNKNOWN`; never infer from namespace RoleBindings that an SA has zero ClusterRoleBindings.

### 18.4. Questions

1. How many direct bindings does the SA have?
2. Do any group grants encompass the SA?
3. Does any RoleBinding reference a ClusterRole?
4. Are there wildcards, Secret reads, workload create/patch rights, or sensitive subresources?
5. Do any aggregated ClusterRoles contribute rules?
6. Have non-RBAC authorizers and group memberships been checked?

### 18.5. PASS Criteria

The inventory table explicitly identifies checked grant sources and unreadable areas. No tokens or Secret contents are accessed. PASS applies strictly to the namespace scope unless cluster-wide bindings were also verified.

## 19. Lab B — Verifying Targeted Permissions with `kubectl auth can-i`

### 19.1. Objective

For ServiceAccount `orders-reader`, verify one permitted action and confirm sensitive actions are denied without creating or reading real data. Requires namespace `rbac-lab`, ServiceAccount `orders-reader`, and Role/RoleBinding pre-created by the instructor/platform.

### 19.2. Action Matrix

| Request | Expected by design |
| --- | --- |
| `get configmaps/orders-settings` in `rbac-lab` | Allow |
| `get configmaps/other-settings` in `rbac-lab` | Deny |
| `list secrets` in `rbac-lab` | Deny |
| `create pods` in `rbac-lab` | Deny |
| `patch deployments.apps` in `rbac-lab` | Deny |
| `get nodes` at cluster scope | Deny |

Expected outcomes hold only without extra grants and under standard authorizer behavior.

### 19.3. Checking with `can-i`

~~~sh
kubectl auth can-i get configmaps \
  --resource-name=orders-settings \
  -n rbac-lab \
  --as=system:serviceaccount:rbac-lab:orders-reader

kubectl auth can-i get configmaps \
  --resource-name=other-settings \
  -n rbac-lab \
  --as=system:serviceaccount:rbac-lab:orders-reader

kubectl auth can-i list secrets \
  -n rbac-lab \
  --as=system:serviceaccount:rbac-lab:orders-reader

kubectl auth can-i create pods \
  -n rbac-lab \
  --as=system:serviceaccount:rbac-lab:orders-reader
~~~

If `--as` is denied, never request extra impersonation rights outside lab scope. Ask an authorized reviewer to execute it or switch to manifest analysis and record runtime tests as `UNKNOWN`.

### 19.4. Interpreting Results Accurately

- `yes`: authorizer permits the queried tuple at test time.
- `no`: request is not permitted per authorization review.
- Impersonation error: reviewer lacks permission to check under that identity; no conclusion yet about the SA.
- API/timeout/evaluation error: `UNKNOWN`; retry per procedure and inspect authorizers.

### 19.5. PASS Criteria

Positive and negative tests recorded for exact namespaces/resources/verbs with cluster, context, reviewer, and timestamp documented. Never read Secret data or execute live actions just to "prove" `can-i` meant `yes`.

## 20. Lab C — Tabletop: Detecting Escalation via Workload Creation

### 20.1. Hypothetical Context

Namespace `team-a` contains:

- ServiceAccount `report-viewer` bound to a ConfigMap-reading Role.
- ServiceAccount `release-operator` granted permission to update Deployments and read certain Secrets for platform duties.
- Developer group holding `create pods` and `patch deployments` in the namespace.
- Pod Security Admission set to `warn` instead of `enforce` for this namespace.

No exploit commands appear in this lab; this is a permission graph for analysis.

### 20.2. Tasks

1. Developers lack `get secrets`; could a Secret-reading path still exist?
2. Can developers create a Pod specifying `serviceAccountName: release-operator`?
3. Can they patch a Deployment using `release-operator` to swap its image/command?
4. Does `warn` admission block dangerous Pod configs?
5. Which evidence sources confirm this path?
6. Which controls should be applied across RBAC, admission, and namespaces?

### 20.3. Analysis Guidance

Pod creation / Deployment patching can let actors consume a ServiceAccount or replace code running under it unless constrained by policies. `get secrets=no` does not prove Secrets cannot be mounted into workloads. `warn` only emits warnings rather than enforcing blocks. Inspect Pod templates, allowed SA policies, Secret volume refs, workload controllers, namespace trust boundaries, and audits.

### 20.4. Remediation Plan

- Move platform operators into dedicated namespaces; never share high-privilege SAs with tenants.
- Restrict who can patch Deployments/Jobs and select ServiceAccounts.
- Enforce Pod Security and admission policies on SA/Secret references.
- Keep `report-viewer` on a minimal Role; remove unneeded workload mutation rights.
- Protect CI/CD pipelines, image digests, and release-operator approvals.
- Monitor RoleBindings, Deployment templates, and Pod creation events.

### 20.5. Rubric

| Criterion | Points |
| --- | ---: |
| Identify indirect rights via Pod/workload creation | 3 |
| Distinguish `warn` from `enforce` | 2 |
| Specify evidence and scope | 2 |
| Propose controls across RBAC/admission/namespaces | 3 |
| **Total** | **10** |

## 21. Lab D — Reviewing an RBAC Change and Audit Trail

### 21.1. Context

A GitOps PR changes `orders-reader`'s RoleBinding from `read-configmaps` to ClusterRole `edit` in namespace `payments`. Simultaneously, audit logs record a direct out-of-pipeline change on the cluster.

### 21.2. PR Review Tasks

- Diff `roleRef.kind`, `roleRef.name`, and subjects before/after.
- Resolve ClusterRole `edit` rules on the active cluster version.
- Verify RoleBinding namespace scope without confusing it with a ClusterRoleBinding.
- Check other bindings and group grants for `orders-reader`.
- Determine whether the app needs to read Secrets, edit workloads, or create Pods.
- Inspect audit events: modifier identity, timestamp, source, object UID, and response.
- Check drift: where do live cluster objects diverge from Git desired state?

### 21.3. Decision Template

~~~text
RBAC CHANGE REVIEW
Subject:
Old binding and role:
New binding and role:
Binding namespace:
New verbs/resources/subresources:
Secrets/workload mutation rights:
Other effective grants:
Observed workload requirements:
Audit actor and change source:
Admission/namespace guardrails:
Decision: APPROVE / REJECT / NEEDS_CHANGES / UNKNOWN
Owner and expiry:
Rollback:
~~~

### 21.4. PASS

Reviewer identifies exact effective permission changes, out-of-PR grant sources, and audit attribution. Never apply the PR to production in this lab. If cluster objects are unreadable, mark `UNKNOWN` and assign an owner.

## 22. Common Misconceptions When Reviewing Kubernetes Permissions

| Misconception | Correct understanding |
| --- | --- |
| "One narrow Role means the ServiceAccount has narrow permissions." | Grants across all bindings, groups, and authorizers are additive. |
| "RBAC has deny rules overriding other grants." | RBAC is allow-only; remove the source grant to reduce permissions. |
| "Role names `view`/`edit`/`admin` state exact permissions." | Inspect actual rules per version and aggregation. |
| "A RoleBinding referencing a ClusterRole grants cluster-wide." | RoleBindings stay scoped to namespaced resources inside their namespace. |
| "ClusterRoles only govern cluster-scoped resources." | ClusterRoles can also define namespaced rules reused via RoleBindings. |
| "`get pods` implies `pods/exec`." | Subresources require separate rules. |
| "`get` and `list` are both harmless reads." | `list`/`watch` can expose entire collections and continuous streams. |
| "`resourceNames` restricts `create` too." | `create` normally cannot be constrained by name that way; verb semantics differ. |
| "`system:serviceaccounts` is one SA." | It is a group encompassing all ServiceAccounts. |
| "`system:authenticated` is safe for sensitive bindings." | It covers a wide set of authenticated identities. |
| "`system:masters` is just a normal group." | Super-privileged group; protect like break-glass superuser creds. |
| "`kubectl auth can-i --list` lists every right from every authorizer." | `SelfSubjectRulesReview` can be incomplete and omit external grants. |
| "Empty output proves zero permissions." | Inspect evaluation errors, authorizer support, and external policies. |
| "An admin's `can-i` tells you the Pod's permissions." | No; check the exact identity or authorized impersonation. |
| "Impersonation is a harmless local simulation." | It executes real impersonated API requests requiring RBAC permission. |
| "Pod Security Admission replaces RBAC." | Admission validates objects; RBAC still grants create/modify capability. |
| "No `get secrets` means Secrets cannot be mounted." | Pod creation/workload mutation opens indirect paths. |
| "`create pods` is low-risk because it just creates an object." | Can pick SAs, Secrets, volumes, and runtime contexts if policy allows. |
| "Patching a Deployment only changes metadata." | Can swap images, commands, SAs, volumes, and running code. |
| "`edit` is safe for apps because it cannot touch ClusterRoles." | It reads Secrets and creates Pods under namespace SAs. |
| "`view` exposes no sensitive data." | Metadata, ConfigMaps, and Pod specs can hold sensitive info. |
| "ClusterRoleBinding and RoleBinding share scope." | ClusterRoleBinding spans cluster-wide; RoleBinding spans only its namespace. |
| "Built-in `system:` roles can be freely edited." | Auto-reconciliation may revert edits or break control-plane functions. |
| "ClusterRole aggregation is just metadata." | Labels pull extra rules into bound roles. |
| "Wildcards only cover current APIs." | They automatically expand to future CRDs and API groups. |
| "Webhook authorizers do not matter if RBAC YAML is narrow." | Authorization chains combine authorizers; inspect API server flags. |
| "Admission enforce deletes the RBAC grant." | Admission rejects objects; the RBAC grant remains intact. |
| "Zero audit activity proves the subject lacks permissions." | Only proves none were observed within that window and audit coverage. |
| "Deleting a RoleBinding immediately is always safe." | Controllers/workloads may depend on it; coordinate owners, canary, and rollback. |
| "`bind`/`escalate` are ordinary update verbs." | They are privilege-escalation verbs inside RBAC safeguards. |
| "`impersonate` is just for debugging." | Lets callers exercise other principals' privileges. |
| "`serviceaccounts/token` only reads SA metadata." | It mints ServiceAccount credentials. |
| "CSR approval is routine certificate handling." | Issues client certificates/identities; constrain signers/usages. |
| "Namespaces are absolute tenant boundaries." | Pod creation, `hostPath`, privileged Pods, and cross-namespace grants break them. |
| "If a workload needs no API token, RBAC needs no review." | Pod creators and others can still select the SA or abuse indirect grants. |
| "Cloud IAM and Kubernetes RBAC are one permission system." | Federation maintains separate trust mappings, IAM policies, and lifecycles. |
| "One `can-i no` proves zero escalation paths." | Checks only one tuple; still check Pod creation, groups, other bindings, and external policies. |
| "A small permission count means a small blast radius." | One `create pods` right can outweigh dozens of metadata read rights. |
| "Installing a CRD needs no permission re-review." | Wildcards/aggregation can silently expand effective rights. |

## 23. Review Questions and Suggested Answers

**1. What are effective permissions?**  
The authorization decision for a specific identity and request tuple after evaluating all relevant grants, scopes, and the active authorizer chain.

**2. Why does a narrow Role not prove an SA has narrow permissions?**  
The SA may receive additional permissions via other RoleBindings, ClusterRoleBindings, groups, aggregated roles, or non-RBAC authorizers.

**3. How does authentication differ from authorization?**  
Authentication identifies the caller; authorization decides which actions that caller may perform.

**4. How does admission differ from authorization?**  
Authorization allows/denies requests; admission validates or mutates objects within admission scope.

**5. Are RBAC grants additive?**  
Yes. RBAC has no deny rule allowing a narrow grant to override a broader grant.

**6. Does a RoleBinding referencing a ClusterRole grant cluster-wide?**  
No; it grants namespaced rights strictly inside that RoleBinding's namespace per the referenced rules.

**7. How does a ClusterRoleBinding differ?**  
It applies ClusterRole grants cluster-wide across namespaces and cluster-scoped resources.

**8. How do `get`, `list`, and `watch` differ?**  
`get` reads one named object; `list` reads a collection; `watch` streams ongoing changes. `list`/`watch` typically expose broader data.

**9. Does `get pods` automatically grant `pods/exec`?**  
No. Subresources require explicit rules with matching verbs.

**10. Can `resourceNames` restrict all `create` operations?**  
No. `create` generally cannot be restricted by resource name during authorization the way `get`/`update`/`delete` can.

**11. Why are wildcards dangerous?**  
They open multiple resources/verbs/API groups and silently expand whenever new CRDs appear.

**12. Can `edit` create indirect Secret-access paths?**  
Yes, via managing workloads and launching Pods referencing namespace ServiceAccounts and mounts per policy.

**13. Does `view` guarantee no sensitive data leaks?**  
No. Metadata, Pod specs, and ConfigMaps can contain sensitive details.

**14. What is `system:serviceaccounts`?**  
The group containing ServiceAccounts cluster-wide; binding it grants broad access.

**15. How should `system:masters` be handled?**  
Protect strictly as a break-glass superuser group; never bind to ordinary apps or human users.

**16. What does `kubectl auth can-i` do?**  
Sends a `SelfSubjectAccessReview` asking the authorizer about a specific action for the current or impersonated identity.

**17. Is `kubectl auth can-i --list` sufficient for an audit?**  
No; `SelfSubjectRulesReview` can be incomplete and omit non-RBAC authorizers.

**18. Does `--as` require permissions?**  
Yes. The caller needs impersonation rights; impersonation failures do not prove the target lacks permissions.

**19. When is `SubjectAccessReview` used?**  
When a service/admin queries authorization for another subject; callers need review-creation rights and must protect responses.

**20. What can `create pods` do beyond creating an object?**  
Allow selecting SAs, mounting Secrets/volumes, and executing code under another trust context unless constrained by admission.

**21. Why is `patch Deployment` sensitive?**  
It can alter images, commands, SAs, and volumes—changing both executed code and runtime identity.

**22. What is `bind`?**  
A special verb allowing callers to bind Roles/ClusterRoles when lacking sufficient direct permissions under anti-escalation checks.

**23. What is `escalate`?**  
Allows creating/updating Roles/ClusterRoles with permissions exceeding the caller's own rights within RBAC escalation controls.

**24. Why is `impersonate` dangerous?**  
Allows executing API requests under another user/group/SA identity; requires tight scoping and origin/target auditing.

**25. What capability does `serviceaccounts/token` represent?**  
Permission to mint TokenRequest tokens for a ServiceAccount—credential issuance.

**26. Why is CSR approval sensitive?**  
It can issue client identity certificates; verify `signerName`, usages, and approver policies.

**27. What is ClusterRole aggregation?**  
A controller selecting ClusterRoles by label and merging their rules into a target ClusterRole.

**28. Why can editing a ClusterRole label alter permissions?**  
Adding a label can pull that role's rules into an aggregated role bound widely to subjects.

**29. Why never edit built-in `system:` roles directly?**  
They can auto-reconcile, reverting changes or disrupting control-plane components.

**30. Who is the Node authorizer meant for?**  
Kubelet/node identities, not application Pods.

**31. What risk does `nodes/proxy` pose?**  
Can open direct access to kubelet/node APIs; withhold from ordinary apps.

**32. What do audit logs reveal?**  
Observed API activity: identity, verb, resource, namespace, object, source, timestamp, and decision per audit policy.

**33. Is zero observed usage enough to delete a permission?**  
No. Check code paths, batch/failover windows, owner confirmation, and canary tests.

**34. Why inspect IdP group memberships?**  
Group grants can bestow permissions without modifying Kubernetes RoleBindings.

**35. How does admission `warn` differ from `enforce`?**  
`warn` only warns; `enforce` rejects non-compliant objects. Verify active modes and exemptions.

**36. Can a Pod with no mounted SA token still pose an SA privilege risk?**  
Actors able to create other Pods using that SA can still launch new workloads under it; check workload creation and admission.

**37. Are cloud IAM permissions reflected in Kubernetes RBAC?**  
No. Workload identity federation and cloud IAM policies are separate trust/authorization layers.

**38. When excess privileges exist, what is the right fix?**  
Identify the source binding/group/authorizer and remove or narrow that grant; never create a "deny" Role.

**39. When should a review return `UNKNOWN`?**  
When lacking rights to inspect cluster bindings, IdP groups, external authorizers, audit coverage, or impersonation to test target identities.

**40. What closes a finding?**  
Effective rights narrowed, positive/negative checks verified, workload healthy, and evidence recorded for audits, owners, exceptions, and monitoring.

## 24. Production Checklist: Reviewing Effective Permissions

### 24.1. Identity and Scope

- [ ] Identified exact cluster, namespace, workload, owner, image digest, and effective ServiceAccount.
- [ ] Identified username/groups from authenticators, not guessed solely from SA names.
- [ ] Inspected IdP group memberships, group mappings, and relevant `system:` groups.
- [ ] Inventoried all RoleBindings/ClusterRoleBindings matching the subject or its groups.
- [ ] Resolved actual `roleRef` targets and Role/ClusterRole rules.
- [ ] Checked binding namespaces, cluster scopes, and cross-namespace grants.
- [ ] Checked ClusterRole `aggregationRule`, labels, and contributor roles.
- [ ] Checked built-in roles by exact cluster version rather than trusting `view`/`edit`/`admin` names.
- [ ] Checked `system:masters` and system-role exceptions under break-glass policy.
- [ ] Checked external authorizers, ABAC, webhooks, and the full authorization chain.

### 24.2. Rules and Sensitive Actions

- [ ] No unnecessary `*` wildcards in `apiGroups`/`resources`/`verbs`/`nonResourceURLs`.
- [ ] `get`, `list`, and `watch` separated properly by data scope and API behavior.
- [ ] Subresources `pods/log`, `pods/exec`, `pods/attach`, `pods/portforward`, and `nodes/proxy` reviewed.
- [ ] `resourceNames` applied accurately without misinterpreting `create`/`list`/`watch` semantics.
- [ ] `get/list/watch secrets` granted only with documented business need and matching data classification.
- [ ] `create pods` and workload controller `patch`/`update` evaluated as code-execution rights.
- [ ] `bind`, `escalate`, `impersonate`, `serviceaccounts/token`, and CSR approvals strictly restricted.
- [ ] No workload ServiceAccount bound to `cluster-admin` outside controlled exceptions.
- [ ] Permissions to create Roles/RoleBindings and ClusterRoles/ClusterRoleBindings guarded.
- [ ] Built-in `system:` roles never modified directly.

### 24.3. Escalation and Guardrails

- [ ] Checked which actors can create/edit Pods, Deployments, Jobs, CronJobs, StatefulSets, and DaemonSets.
- [ ] Checked ability to choose different ServiceAccounts and mount Secrets/volumes.
- [ ] Pod Security Admission verified at intended mode; `warn`/`audit` never mistaken for `enforce`.
- [ ] Admission policies block `privileged`/`hostPath`/host namespaces and restrict allowed ServiceAccounts.
- [ ] Namespace/tenant boundaries pair with NetworkPolicy, quotas, storage, and node isolation.
- [ ] Runtime SAs hold no unneeded `exec`/`portforward` permissions.
- [ ] Cloud workload identity annotations, trusts, and IAM grants reviewed separately.
- [ ] Registry pull/push credentials kept separate from Kubernetes API permissions.

### 24.4. Validation and Auditing

- [ ] `kubectl auth can-i` run for the exact identity and request tuple, using authorized impersonation where needed.
- [ ] `--list`/`SelfSubjectRulesReview` `incomplete`/`evaluationError` flags reviewed.
- [ ] Positive tests verify permitted actions and negative tests verify forbidden actions.
- [ ] Reviewers never read Secret values or raw tokens during permission audits.
- [ ] Audit policy captures sufficient metadata to correlate identity, action, source, and time.
- [ ] Logs/traces redact credentials with controlled retention and access.
- [ ] Desired Git state reconciled against live cluster objects.
- [ ] IdP/cloud mappings and webhook authorizer policies have documented owners and evidence.
- [ ] Drift alerts active on Role/Binding/label/Pod template/SA changes.
- [ ] Unchecked areas never reported as PASS; `UNKNOWN` carries an owner and deadline.

### 24.5. Remediation and Governance

- [ ] Every grant has an owner and purpose; exceptions have expiries.
- [ ] Excess permissions narrowed directly at the source binding, group, or authorizer.
- [ ] Canary/rollback plans approved prior to production edits.
- [ ] Workload SLOs and controller functions verified post-narrowing.
- [ ] RBAC checks added to CI and policy-as-code.
- [ ] Periodic reviews scheduled and triggered whenever CRDs/operators/API groups are added.
- [ ] Incident runbooks cover RBAC reduction, Pod-creator containment, and downstream cloud identities.
- [ ] RCAs record which permissions existed, who granted them, who used them, and any evidence gaps.

### 24.6. Review Record Template

~~~text
EFFECTIVE PERMISSION REVIEW
Review ID / UTC timestamp:
Cluster / version / API server authorizer modes:
Namespace / workload / owner / image digest:

IDENTITY
  Pod serviceAccountName:
  Authenticated username:
  Groups / IdP source:
  Identity evidence:

GRANTS
  Matching RoleBindings:
  Matching ClusterRoleBindings:
  Referenced Roles/ClusterRoles:
  Aggregated roles and labels:
  Group grants:
  External authorizers / webhook policies:

REQUEST SURFACE
  API groups:
  Resources/subresources:
  Verbs:
  Namespace/object names:
  Non-resource URLs:
  Sensitive actions:

INDIRECT ESCALATION
  create/patch workload permissions:
  Secret mount paths:
  ServiceAccount selection:
  pods/exec / portforward:
  bind / escalate / impersonate:
  token request / CSR / nodes/proxy:
  cloud workload identity:

VALIDATION
  can-i positive tests:
  can-i negative tests:
  impersonation authorized?:
  SelfSubjectRulesReview incomplete?:
  Audit evidence and time window:
  Desired vs actual drift:

ASSESSMENT
  Required grants:
  Excess grants:
  Exceptions and expiry:
  Unknowns and owners:
  PASS / FAIL / UNKNOWN:

REMEDIATION
  Change / owner / approver:
  Canary and rollback:
  Re-test / SLO evidence:
  Next review date:
~~~

Never record tokens, Secret values, or user data inside this form. Link to evidence stored in access-controlled repositories.

### 24.7. Review Results Must Stay Scoped

- **PASS:** identity, grants, scope, and authorizer chain fully checked within scope; positive/negative tests pass; exceptions owned.
- **FAIL:** excess permissions or policy-violating escalation paths exist; remediation required.
- **UNKNOWN:** lacking rights to inspect cluster bindings, IdP groups, external authorizers, audit coverage, or impersonation. Assign owner/deadline and temporary mitigations.

Never claim "cluster-wide least privilege" after auditing one namespace. State exact cluster, namespace, subject, request tuples, time window, and data sources.

## 25. Official References

The sources below link to upstream Kubernetes documentation for verifying semantics. When reviewing production, select pages matching your exact cluster distribution rather than assuming all versions share identical defaults or feature flags.

| Source | Content |
| --- | --- |
| [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) | Roles, ClusterRoles, bindings, rules, default roles, and aggregation |
| [Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) | Authorization modes, authorizer decisions, and request attributes |
| [Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) | Users, groups, ServiceAccounts, and authentication |
| [Checking API Access](https://kubernetes.io/docs/reference/access-authn-authz/authorization/#checking-api-access) | `SelfSubjectAccessReview`, `SelfSubjectRulesReview`, and `kubectl auth can-i` |
| [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) | Least privilege, workload creation, and privilege escalation risks |
| [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) | ServiceAccount identities and token usage |
| [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Admission guardrails complementing RBAC |
| [Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit policies, levels, and event evidence |

### 25.1. Version-Specific Items to Confirm

- Built-in `view`, `edit`, `admin`, and `system:` rules may change across releases/distributions.
- Aggregated ClusterRoles can absorb rules via labels and controllers.
- API groups/subresources change when CRDs/operators are installed.
- API server authorizer modes, ordering, and configuration differ across clusters.
- OIDC group claims/prefixes and webhook authorizers depend on custom setup.
- Pod Security Admission labels, modes, and exemptions vary across namespaces.
- Certain API review responses cannot enumerate all grants.
- Cloud federation/identity integrations follow provider-specific semantics.

### 25.2. How to Cite Evidence Internally

Record document title, version, cluster build, API object UID/`resourceVersion`, Git commit, or audit event IDs. Never merely write "per Kubernetes docs" without citing the **specific rule** and version checked. For custom authorizers, record policy revision and owner.

## 26. Conclusion: Review Permissions by Actual Action, Not Role Labels

Auditing effective permissions begins with **exact identity and request tuples**, then merges all relevant Role/ClusterRole rules, RoleBindings/ClusterRoleBindings, group memberships, aggregation labels, and authorizers. RBAC grants are additive; `view`, `edit`, `admin`, and `cluster-admin` are merely names for rule sets, not safety guarantees. Permissions such as `create pods`, modifying workload templates, `pods/exec`, reading Secrets, `bind`, `escalate`, `impersonate`, TokenRequest, CSR approval, and `nodes/proxy` create indirect escalation paths, especially in multi-tenant namespaces.

`kubectl auth can-i` excels at verifying **a specific action** under an exact identity; `--list`/`SelfSubjectRulesReview` aids inventorying yet can return incomplete when authorizers cannot enumerate rules. Combine API objects, IdP groups, external authorization policies, audit logs, live workload templates, and cloud identities. Comparing **required, granted, and observed** lets you safely prune excess permissions without breaking rare workflows or failovers.

In DevSecOps container security, Linux process least privilege must pair with Kubernetes identity least privilege. A non-root container can still wield an over-privileged token; a signed image can still run under an over-privileged ServiceAccount; NetworkPolicy does not replace RBAC, and admission does not erase granted capabilities. Review regularly, protect workload create/edit and RBAC admin paths, detect drift, canary permission reductions, and preserve audit evidence.

The ultimate goal is that **every workload can do strictly what it needs, strictly where it needs it; every sensitive permission has an owner, justification, evidence, and lifecycle**—so a compromised container cannot easily become control over a namespace, cluster, or cloud.
