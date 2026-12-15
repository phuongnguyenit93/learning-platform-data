# RBAC binding

In Kubernetes, Role-Based Access Control (RBAC) decides which actions an identity is allowed to perform on which resources or APIs. Permissions are described using a `Role` or `ClusterRole`, then attached to users, groups, or ServiceAccounts through a `RoleBinding` or `ClusterRoleBinding`. These bindings form a key part of the attack surface because even a minor change in subjects, scope, or attached permissions can expand capabilities to read data, control workloads, or administer the cluster.

An **RBAC binding** is a Kubernetes object linking one or more subjects to a `Role` or `ClusterRole`. The binding determines who receives permissions and the scope within which those permissions apply. `RoleBinding` applies within a single namespace; `ClusterRoleBinding` applies cluster-wide. Evaluating RBAC bindings requires examining permissions inside the role, bound identities, namespaces, indirect capabilities, and privilege escalation paths.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying RBAC bindings answers which identities can read, create, modify, delete, or operate on workloads, secrets, nodes, and the control plane; where those permissions apply; who can grant further permissions; and how changes are controlled. The objective is to align privileges strictly with tasks, reduce blast radius upon credential or workload compromise, and detect bindings exceeding intended scope.

## 1. What components make up Kubernetes RBAC?

Kubernetes RBAC has four core object types:

- **Role:** set of rules permitting actions on resources within a single namespace.
- **ClusterRole:** set of rules capable of describing permissions for namespaced resources, cluster-scoped resources, or non-resource URLs.
- **RoleBinding:** binds a `Role` or `ClusterRole` to subjects within a specific namespace.
- **ClusterRoleBinding:** binds a `ClusterRole` to subjects cluster-wide.

Subjects are typically:

- **User:** human/client identity provided by an external authentication mechanism.
- **Group:** identity group provided by the authenticator.
- **ServiceAccount:** workload identity managed by Kubernetes inside a namespace.

RBAC is an authorization layer. It does not authenticate users itself. The API server first identifies the caller via authentication, then authorization checks privileges against granted rules. A binding does not validate credentials; it only governs what an already authenticated identity may do.

### Permission model

~~~~mermaid
flowchart TD
    S["Subject: User / Group / ServiceAccount"] --> B["RoleBinding or ClusterRoleBinding"]
    B --> R["Role or ClusterRole"]
    R --> P["Rules: API groups, resources, verbs, resourceNames"]
    P --> A["Kubernetes API authorization"]
    A --> O["Allow or deny request"]
    classDef identity fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef policy fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class S identity
    class B,R,P,A,O policy
~~~~

The diagram depicts conceptual relationships. In live systems, one subject can receive permissions from multiple bindings; permissions accumulate additively under an allow model. Always examine all effective bindings, not just one selected `RoleBinding`.

## 2. How do RoleBinding and ClusterRoleBinding differ?

The primary difference is binding scope.

| Object | Referenced role | Subjects receiving access | Effective scope |
|---|---|---|---|
| RoleBinding | `Role` in same namespace or `ClusterRole` | User, Group, ServiceAccount | Namespace containing the `RoleBinding` |
| ClusterRoleBinding | `ClusterRole` | User, Group, ServiceAccount | Cluster-wide per `ClusterRole` rules |

A `RoleBinding` can reference a `ClusterRole`. When it does, the `ClusterRole`'s rules apply within the `RoleBinding`'s namespace for namespaced resources. This is a common pattern to reuse a shared permission set while confining scope to a namespace.

Conversely, a `ClusterRoleBinding` binds a `ClusterRole` cluster-wide. If the `ClusterRole` contains rules on `pods`, `secrets`, or `deployments`, the subject may exercise them in every namespace per those rules. If the `ClusterRole` includes permissions on `nodes` or cluster-scoped resources, those privileges apply to cluster-level resources as well.

### Example Role and RoleBinding in one namespace

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-reader
  namespace: finance
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-binding
  namespace: finance
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: finance
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: report-reader
~~~~

In this example, ServiceAccount `report-worker` receives read access to Pods in namespace `finance`. The binding grants no equivalent permissions in other namespaces.

### Example reusing a ClusterRole scoped by RoleBinding

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: namespace-pod-observer
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: finance-pod-observer
  namespace: finance
subjects:
  - kind: Group
    name: finance-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: namespace-pod-observer
~~~~

The `ClusterRole` defines reusable rules, while the `RoleBinding` confines the group's privileges to namespace `finance`. Remember a subject can still acquire additional privileges from other bindings at namespace or cluster scope.

## 3. Namespaced vs. cluster-scoped resources

Not every Kubernetes resource belongs to a namespace. Resources like `Pod`, `Deployment`, `Secret`, and `ConfigMap` are namespaced; resources like `Node`, `Namespace`, `PersistentVolume`, `CustomResourceDefinition`, and `ClusterRole` are cluster-scoped.

When evaluating permissions, distinguish:

- Rules for namespaced resources bound via `RoleBinding` are restricted to the binding's namespace.
- Rules for namespaced resources bound via `ClusterRoleBinding` apply across all namespaces.
- Permissions on cluster-scoped resources must be defined via `ClusterRole` and an appropriate binding.
- Non-resource URLs (API paths not belonging to standard resources) require dedicated rules.

A `RoleBinding` cannot turn cluster-scoped resource rules into namespace-scoped permissions. Defining a `Role` targeting cluster-scoped resources does not grant valid permissions for those resource types; design with the right role and binding types.

### Questions when reviewing scope

1. In which namespace is the `Role` created?
2. In which namespace does the binding reside?
3. Is `roleRef` a `Role` or a `ClusterRole`?
4. Is the subject a User, Group, or ServiceAccount?
5. Which namespace does the ServiceAccount belong to?
6. Do rules target namespaced or cluster-scoped resources?
7. What other `ClusterRoleBinding` or `RoleBinding` objects grant privileges to the subject?
8. Are there indirect privileges via workload creation, `exec`, or token minting?

Never conclude scope solely from Role or binding names. Always read `metadata.namespace`, `roleRef`, `subjects`, and rule contents.

## 4. Rule structure: API groups, resources, and verbs

An RBAC rule typically specifies three components:

- `apiGroups`: API group containing the resource. The core API group is represented by an empty string.
- `resources`: resources or subresources such as `pods`, `deployments`, `pods/log`, or `pods/exec`.
- `verbs`: actions such as `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, or special verbs.

Example:

~~~~yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~~

The first rule allows reading Deployments in the `apps` API group; the second allows reading Pod logs in the core API group. Reading logs is not the same as `exec` into containers. Separate subresources and actions carefully.

### Common verbs

| Verb | General meaning | Security notes |
|---|---|---|
| `get` | Read one object | Can expose configuration or data |
| `list` | List objects | Can read objects in bulk within scope |
| `watch` | Stream object updates | Can continuously observe new data |
| `create` | Create an object | Depending on resource, can create workloads or grant indirect privileges |
| `update` | Replace/update an object | Can modify configuration or state |
| `patch` | Partially update an object | Can alter sensitive fields |
| `delete` | Delete an object | Can cause outages or data loss |
| `deletecollection` | Delete a set of objects | Broad destructive impact in scope |
| `bind` | Attach a role to a subject | Can grant permissions the caller does not hold |
| `escalate` | Create/edit a role exceeding existing privileges | Privilege escalation path requiring tight control |
| `impersonate` | Act as another user, group, or ServiceAccount | Can exercise privileges of another identity |
| `approve` | Approve certain `CertificateSigningRequest`s | Can affect certificate issuance |
| `use` | Use certain policy resources | Meaning depends on resource/API type |

RBAC verbs are Kubernetes authorization action names and do not always map one-to-one to a single HTTP method. For example, `patch` may correspond to HTTP `PATCH`, yet permission evaluation relies on API resource, subresource, and verb in request authorization attributes.

## 5. What additional capabilities can subresources unlock?

Kubernetes has many subresources with differing privileges and impacts. A role permitting Pod reads has a very different scope than one permitting `pods/exec`.

| Resource/subresource | Purpose | Risks to consider |
|---|---|---|
| `pods/log` | Read container logs | Logs may contain tokens, personal data, or internal details |
| `pods/exec` | Execute commands inside containers | Can interact with processes and data accessible to the container |
| `pods/attach` | Attach to process/container streams | Can observe or interact with running sessions |
| `pods/portforward` | Forward ports to a Pod | Can open paths to internal services or debug endpoints |
| `pods/ephemeralcontainers` | Add ephemeral containers for debugging | Can expand observation or workload interaction |
| `deployments/scale` | Change replica count | Can cause disruption or scale workloads up |
| `serviceaccounts/token` | Mint tokens for a ServiceAccount | Can issue credentials for workload identities |
| `certificatesigningrequests/approval` | Approve certificate requests | Can affect certificate-based identities |
| `nodes/proxy` | Proxy to endpoints on a Node | Can open paths to node APIs or services |

Exact names and behaviors depend on Kubernetes version and enabled APIs. When reviewing, inspect the cluster's actual API resource/subresource list.

## 6. Subject and ServiceAccount bindings

A ServiceAccount represents a workload or process running in the cluster. Each ServiceAccount belongs to one namespace and can be bound to permissions via `RoleBinding` or `ClusterRoleBinding`.

Example ServiceAccount definition:

~~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-worker
  namespace: billing
automountServiceAccountToken: false
~~~~

If a workload does not need to call the Kubernetes API, disable automatic token mounting on the ServiceAccount or Pod per design. If tokens are required, use platform-supported projected short-lived auto-rotating tokens with restricted audience and scope.

### Points to inspect

- Which ServiceAccount is attached to each Deployment, Job, CronJob, StatefulSet, or Pod?
- Do workloads rely on the `default` ServiceAccount?
- Are tokens auto-mounted?
- Do workloads share an overly privileged ServiceAccount?
- Do bindings reference ServiceAccounts from other namespaces?
- Can any ServiceAccount mint tokens for other ServiceAccounts?
- Which cloud APIs or secret stores can workload identities access?
- Do old ServiceAccounts remain after workloads are deleted?

Never share one administrative ServiceAccount across multiple applications. If one workload is compromised, shared credentials expand privilege blast radius and complicate precise revocation.

### Short-lived tokens and workload identity

Modern Kubernetes supports ServiceAccount tokens with expirations and audiences, usually issued via `TokenRequest` or projected service account tokens. Tokens refresh automatically via kubelet and API server mechanisms. Prefer platform-supported mechanisms over storing long-lived tokens in Secrets unless special compatibility demands it.

When workloads access cloud resources, prefer workload identity or federation to exchange Kubernetes tokens for narrowly scoped credentials. Never embed long-lived cloud access keys in images or environments when identity federation is available.

## 7. Bindings for users and groups

User and group identities are usually provided by OIDC, certificates, webhooks, or external authenticators. Kubernetes RBAC references user/group names exactly as sent by the authenticator; it does not create or manage personnel lifecycles itself.

Points to review:

- Do group claims from the identity provider use accurate formats and namespaces?
- Are broad groups like `system:authenticated` or similar given sensitive bindings?
- Are group memberships revoked at the identity provider when personnel depart?
- Are there duplicate usernames, aliases, or differing mappings across environments?
- Are vendors/contractors placed into administrative groups?
- Can nested groups expand privileges unexpectedly?
- Can group sync workflows create wrong bindings or retain stale permissions?

Avoid binding administrative privileges to overly broad groups. When using IdP groups, verify actual token claims and membership revocation processes.

## 8. Broad permissions and wildcards

Wildcards in RBAC can cause privileges to expand automatically whenever new API resources or verbs appear. Example:

~~~~yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
~~~~

This rule grants sweeping access within the binding's scope. When bound via `ClusterRoleBinding`, its impact spans multiple resource types cluster-wide. Avoid wildcards in standard roles; any exception requires documented need, an owner, an expiration, and compensating controls.

### Permission patterns needing close inspection

- `get`, `list`, `watch` on `secrets` across multiple namespaces.
- `create` on `pods`, `deployments`, `jobs`, or `daemonsets`.
- `patch` or `update` on `roles`, `clusterroles`, and bindings.
- `bind`, `escalate`, or `impersonate`.
- `create` on `serviceaccounts/token`.
- `pods/exec`, `pods/attach`, `pods/portforward`.
- `nodes/proxy` or `Node` management rights.
- Reading or modifying admission configurations, webhooks, and policies.
- Modifying CRDs or custom resources backed by privileged controllers.

`list` and `watch` on Secrets can expose Secret contents within granted scope. Never assume only `get` risks data exposure.

## 9. Indirect privileges and privilege escalation paths

Evaluating RBAC cannot stop at verb names. Certain permissions lead to exercising the privileges of other workloads or ServiceAccounts.

### Creating workloads

Someone permitted to create Pods or edit Deployments can pick which ServiceAccount the workload uses in that namespace, mount Secrets or ConfigMaps reachable by Pods, and launch containers with caller-controlled images/commands. Depending on admission policies, runtime settings, and ServiceAccount permissions, this becomes a path to data or APIs beyond the caller's direct privileges.

Consequently, `create pods`, `create deployments`, `patch deployments`, `create jobs`, or editing Pod templates must be evaluated alongside:

- ServiceAccounts the workload can select.
- Secrets/ConfigMaps the workload can reference.
- Admission policies and image policies.
- Runtime privileges, `hostPath`, `hostNetwork`, capabilities, and security context.
- `NetworkPolicy` and egress.
- Node privileges and cloud workload identity.

### Reading Secrets

Secret read access can reveal database credentials, API keys, TLS private keys, or tokens. Reading Secrets in one namespace can unlock external services if those credentials grant off-cluster access.

### Modifying RBAC

Permission to create/modify `Role` or `ClusterRole` does not automatically allow callers to grant themselves arbitrary permissions. Kubernetes enforces privilege-escalation checks: creating/editing roles with permissions the caller lacks is normally blocked unless the caller holds `escalate` on the corresponding role resource. Creating bindings to roles whose permissions the caller does not hold is blocked unless the caller holds appropriate `bind` permissions. Always check these special verbs.

### Impersonation

`impersonate` allows requests to execute as another user, group, or ServiceAccount within granted scope. This is sensitive because audits and authorization reflect the impersonated identity. Grant it only to operational tools or groups with explicit requirements and full monitoring.

### ServiceAccount tokens

Permission to mint tokens for a ServiceAccount creates credentials usable under that identity. Review `create` on `serviceaccounts/token` alongside the target ServiceAccount's permissions, namespace, and audience.

## 10. RBAC is additive with no deny rules

Kubernetes RBAC primarily grants permissions under an additive model: if a request is permitted by any configured authorizer/policy, RBAC has no deny rule to override an allow from another binding. A restrictive `RoleBinding` in a namespace does not erase cluster-wide permissions the subject receives from a `ClusterRoleBinding`.

For example, if a user receives cluster-wide Pod read access via a `ClusterRoleBinding` and narrow Pod read access via a `RoleBinding`, the broader permission remains effective. Deleting or narrowing the local `RoleBinding` does not revoke permissions coming from the other binding.

This makes reviewing all bindings and configured authorizers essential. To restrict privileges, revoke the broad allow source or apply an appropriate policy/admission mechanism; you cannot add a "deny RoleBinding" to block it.

## 11. Default roles and system bindings

Kubernetes creates several default `ClusterRole` and `ClusterRoleBinding` objects, including roles for basic users, controllers, and system components. System resources are often prefixed with `system:`.

Important notes:

- Do not delete or edit default system roles/bindings without understanding dependencies and reconciliation behavior.
- Some default roles are automatically reconciled by the API server on startup to add new rules.
- Roles `view`, `edit`, and `admin` have differing scopes; do not treat role names as complete impact descriptions.
- `cluster-admin` carries sweeping administrative privileges; binding it to users/groups/ServiceAccounts must be strictly controlled.
- Some default bindings target system groups or service accounts in `kube-system`.
- Controller permissions may be needed for cluster operation; distinguish essential system bindings from user-created bindings.

When inventorying, tag creation source (`default/system`, `platform-managed`, `IaC`, or `manual`) and do not automatically assume every binding prefixed `system:` is benign. Reconcile against cluster version and live configuration.

## 12. Aggregated ClusterRoles

Kubernetes supports aggregation rules for `ClusterRole`. A `ClusterRole` can select other `ClusterRole`s via label selector and merge their rules. This is commonly used to extend default roles or provide permissions for extension APIs.

Points to inspect:

- Which `ClusterRole`s define `aggregationRule`?
- Which `ClusterRole`s match the label selector?
- Who can apply labels or edit the selected `ClusterRole`s?
- Can a new `ClusterRole` automatically widen the aggregated role's permissions?
- Do custom controllers or extensions manage aggregation?
- Are label changes audited and reviewed?

An aggregated `ClusterRole` can change effective permissions without directly editing the aggregated role object. Inventory must track both source roles and who can modify labels.

## 13. ServiceAccounts, namespaces, and multi-tenancy

Namespaces organize resources and form part of RBAC scoping, yet namespaces alone do not provide complete isolation.

To isolate tenants or workload groups:

- Use separate namespaces per application or tenant where appropriate.
- Create dedicated ServiceAccounts per workload and task.
- Use `RoleBinding` within a namespace instead of `ClusterRoleBinding` when sufficient.
- Restrict Pod creation or Pod template modification rights.
- Use `NetworkPolicy` to restrict cross-namespace communication.
- Enforce quotas and admission policies for workloads.
- Restrict Secret reads and storage access by namespace/resource.
- Verify cluster-scoped resources and admin rights are not overly shared.

A `RoleBinding` in namespace `team-a` does not limit a ServiceAccount's impact if that same ServiceAccount also holds cluster-wide rights from another binding. Evaluate each identity cluster-wide across all privilege sources.

## 14. How do admission control and RBAC work together?

RBAC answers whether a caller is permitted to invoke an API action. Admission control inspects or rejects the object after authorization and before persistence. The two layers answer different questions.

Example:

- RBAC allows a team to create Deployments in a namespace.
- Admission policy requires images from approved registries, forbids privileged containers, and forbids `hostPath` mounts.
- `NetworkPolicy` limits traffic between Pods.
- Runtime security monitors container behavior.

RBAC does not replace admission policies. When users can create workloads, verify policies block privilege-increasing settings like privileged mode, host namespaces, `hostPath`, or disallowed ServiceAccounts. Conversely, admission policies do not grant API access; RBAC still restricts who can create or modify objects.

## 15. Administrative permissions over RBAC objects

Permissions allowing modifications to RBAC must be treated as sensitive control-plane privileges.

Notable resources and verbs:

- `roles` and `clusterroles`: `create`, `update`, `patch`, `delete`.
- `rolebindings` and `clusterrolebindings`: `create`, `update`, `patch`, `delete`.
- `bind`: attach roles holding privileges beyond the caller's own.
- `escalate`: create or edit roles granting broader rights than the caller holds.
- `impersonate`: act as another user, group, or ServiceAccount.
- `serviceaccounts/token`: mint tokens for a ServiceAccount.
- `certificatesigningrequests`: create, read, approve, or sign per policy.

Never grant wildcard permissions on `rbac.authorization.k8s.io` to ordinary operations groups. Separate read-only observers, namespace binding managers, and cluster-wide RBAC administrators.

### Separation of duties

- Platform team manages shared `ClusterRole` and `ClusterRoleBinding`.
- Application owners manage `Role`/`RoleBinding` in assigned namespaces within policy.
- Security reviewers inspect sensitive privilege changes or scope expansions.
- CI/CD identities apply manifests strictly within designed scope.
- Break-glass identities are protected, monitored, and used only in controlled emergencies.

Exact models vary by organization, yet it must always be explicit who creates roles, who binds roles, and who can grant elevated privileges.

## 16. Discovery and RBAC binding inventory

Do not simply export a raw list of `RoleBinding`s. Build relationships across subjects, bindings, roles, rules, namespaces, and indirect capabilities.

### Discovery sources

- `Role` and `ClusterRole` API objects.
- `RoleBinding` and `ClusterRoleBinding`.
- ServiceAccounts across all namespaces.
- Pod/Deployment/Job/CronJob specs and `serviceAccountName`.
- Identity provider group mappings and authentication configurations.
- Kubernetes audit logs.
- Admission policies and webhooks.
- CRDs/controllers capable of creating or modifying RBAC.
- Git/IaC repositories and deployment pipelines.
- Cloud workload identity/federation configurations.

### Inventory fields to record

| Field | Contents |
|---|---|
| Binding ID | `namespace/name` or cluster-scoped name |
| Binding kind | `RoleBinding` or `ClusterRoleBinding` |
| Namespace | Namespace containing `RoleBinding`; empty for `ClusterRoleBinding` |
| RoleRef kind/name | Referenced `Role` or `ClusterRole` |
| Subjects | User, Group, ServiceAccount, and ServiceAccount namespace |
| Effective rules | API groups, resources, subresources, verbs, `resourceNames` |
| Scope | Namespace, cluster-scoped resource, or non-resource URL |
| Workload association | Pods/Deployments/Jobs using the ServiceAccount |
| Indirect capability | Workload creation, `exec`, tokens, `bind`, `escalate`, `impersonate` |
| Source/owner | IaC, platform controller, system default, or manual |
| Environment/tenant | Cluster, environment, and consuming group |
| Last reviewed | Timestamp and reviewer |
| Evidence | Manifests, API snapshots, audit events, and test results |
| Status | Active, exception, stale, revoked, or under review |

### Reconciling desired state and actual state

- Desired state: reviewed manifests or IaC.
- Actual state: live objects residing in the API server.
- Effective access: privileges an identity actually holds accounting for all bindings and authorizers.

These three views can diverge. A manual binding may be absent from Git; a deleted manifest may remain orphaned in the cluster; a ServiceAccount may inherit extra permissions from another `ClusterRoleBinding`. Inventory must record source and observation time.

## 17. Methodology for assessing effective permissions

Evaluating a subject requires aggregating every `RoleBinding` in relevant namespaces plus all `ClusterRoleBinding`s in the cluster. For workloads, verify the actual ServiceAccount used by Pods, not merely which ServiceAccounts exist.

Steps:

1. Identify the user/group or ServiceAccount identity.
2. Collect all `RoleBinding` and `ClusterRoleBinding` objects referencing the subject or its groups.
3. Resolve `roleRef` to retrieve all rules.
4. Separate namespaced resources, cluster-scoped resources, subresources, and non-resource URLs.
5. Check wildcards and special verbs.
6. Identify indirect privileges via workload `create`/`patch`, `exec`, tokens, or RBAC management.
7. Check admission, network, and runtime policies affecting exploitability of privileges.
8. Compare against business duties and identify unnecessary permissions.
9. Record evidence and recommend tightening.

### Supporting tools

`kubectl auth can-i` can test specific actions:

~~~~bash
kubectl auth can-i list pods -n finance --as=system:serviceaccount:finance:report-worker
kubectl auth can-i get secrets -n finance --as=system:serviceaccount:finance:report-worker
kubectl auth can-i create pods -n finance --as=system:serviceaccount:finance:report-worker
~~~~

The `--as` flag performs an impersonation check. The caller needs permission to impersonate the target identity; do not grant that privilege solely for convenience. In authorized environments, audit tools or manifest analyzers can aggregate permissions without impersonation.

`kubectl auth can-i --list` displays recognized permissions for a context/identity, yet does not replace reading all bindings, inspecting admission policies, and assessing indirect privileges. Run checks against the intended cluster, namespace, and credentials.

## 18. Controlled validation and testing

RBAC testing requires explicit cluster, namespace, identity, and environment scope. Prefer reading configurations, policy-as-code, and staging cluster tests. Never run destructive or privilege escalation actions in production to prove risk.

### Test cases

- Subjects have permissions only in assigned namespaces.
- `RoleBinding` referencing a `ClusterRole` remains confined to the namespace.
- `ClusterRoleBinding` does not grant unnecessarily broad permissions.
- No unexpected bindings exist for `system:authenticated` or broad groups.
- Workload ServiceAccounts hold only needed API permissions.
- Workloads not needing the Kubernetes API do not auto-mount tokens.
- Secret read permissions do not exceed requirements.
- Workload `create`/`patch` rights do not allow selecting privileged ServiceAccounts or violating runtime policies.
- No unnecessary `bind`, `escalate`, or `impersonate` permissions exist.
- No out-of-scope token minting rights exist for ServiceAccounts.
- Wildcards appear only under approved exceptions.
- Default/system bindings align with cluster version and platform baseline.
- Aggregated `ClusterRole`s are not widened by unintended labels.
- Audits record `Role`, `ClusterRole`, and binding changes.

### Completion criteria

- Every binding has an owner, purpose, and scope.
- Subjects are accurately identified and lifecycle-managed.
- `roleRef` points to a valid, reviewed role.
- Effective permissions match business duties.
- Indirect privileges and escalation paths have been evaluated.
- Exceptions carry approvals, expirations, and compensating controls.
- Changes are managed via IaC or audited workflows.

## 19. Common misconfigurations

| Mistake | Risk | Control |
|---|---|---|
| Using `ClusterRoleBinding` instead of `RoleBinding` | Namespaced permissions expand cluster-wide | Constrain with `RoleBinding` when sufficient |
| Binding `cluster-admin` to an app ServiceAccount | Workload gains cluster administration rights | Dedicated ServiceAccount and minimal `Role` |
| Binding overly broad groups | Many identities receive sensitive permissions | Narrow groups and verify IdP claims |
| Wildcards on API groups/resources/verbs | Privileges expand automatically as new APIs appear | Allowlist specific rules |
| Allowing namespace-wide Secret reads | Exposes credentials and sensitive data | Restrict resources/namespaces and avoid `list`/`watch` |
| Allowing unrestricted workload creation | Can leverage accessible ServiceAccounts or data | Narrow RBAC and admission policies |
| Granting broad `pods/exec` or `portforward` | Direct interactive access to workloads | Grant only to needed operators and audit |
| Granting uncontrolled `bind`/`escalate`/`impersonate` | Can widen privileges or assume other identities | Separate duties and enforce special review |
| Sharing one ServiceAccount across workloads | Credential compromise impacts multiple services | One identity per workload/task |
| Storing long-lived tokens in Secrets unnecessarily | Hard to rotate and revoke credentials | Short-lived projected tokens or workload identity |
| Manual bindings outside IaC | Config drift and weak traceability | Drift detection and source of truth |
| Ignoring permissions from other bindings | Underestimates effective privileges | Aggregate all bindings and group memberships |

## 20. Risk prioritization

Prioritize based on scope, permissions, identity, indirect capabilities, and resource criticality.

| Scenario | Potential impact | Priority |
|---|---|---|
| Workload ServiceAccount holds `ClusterRoleBinding` to `cluster-admin` | Workload compromise can impact the entire cluster | Critical |
| Broad group holds Secret read permissions across namespaces | Credential and data exposure | High |
| User holds workload `create` in namespace with privileged ServiceAccount | Can launch workloads assuming high-privilege identity | High |
| Multiple users hold `impersonate` on admin groups | Can exercise another identity's privileges | High |
| Namespace-scoped `RoleBinding` with required Pod read access | Narrower scope and function | Periodic monitoring |
| Role has wildcards but bound only in test namespace | Still risks API-expansion exposure; verify requirement | Medium or high depending on resources |
| Binding lacks owner and clear purpose | Hard to evaluate, revoke, and govern changes | Early review |

Never assess risk solely by rule count or role name. Determine what an identity can do, on which resources, via direct or indirect paths, and the impact if credentials leak.

## 21. Change management and binding lifecycle

RBAC bindings must be managed as critical security configuration. A new binding alters privileges the moment the API server persists the object.

| Stage | Actions required |
|---|---|
| Request | Record subject, resources, actions, namespace, and business purpose |
| Design | Select minimal `Role`/`ClusterRole` and binding scope |
| Review | Resolve effective permissions, wildcards, subresources, and indirect paths |
| Approval | Owner and security/platform reviewer confirm when required |
| Deployment | Apply via GitOps/IaC or audited workflow |
| Verification | Verify effective permissions and workload behavior |
| Periodic review | Reconcile owner, group memberships, and current duties |
| Revocation | Remove obsolete bindings/rights and verify related credentials |

When personnel leave a team, workloads are retired, or projects end, review bindings, ServiceAccounts, tokens, secrets, and group memberships. Deleting one `RoleBinding` does not revoke permissions the subject receives from another binding.

### Drift control

- Store RBAC manifests in a reviewed repository.
- Enable auditing for `create`/`update`/`patch`/`delete` on `Role`, `ClusterRole`, and bindings.
- Reconcile runtime objects against desired state.
- Detect bindings absent from the source of truth.
- Alert on new `ClusterRoleBinding`s or wildcard roles.
- Require expirations for temporary permissions.
- Record rationale, ticket, and approver.

## 22. Applied example: permissions for a report worker

An application in namespace `finance` runs a report-generating worker. The worker needs to read Pod metadata for status checks, but does not need to read Secrets, edit Deployments, or administer the cluster. Initially, the team binds `ClusterRole` `edit` to the worker's ServiceAccount via a `ClusterRoleBinding`.

During review, the team finds current permissions far exceed the task. The worker can create/modify many resource types broadly, increasing the risk of using workloads to access other resources.

The team redesigns:

| Component | Before | After |
|---|---|---|
| Subject | Shared ServiceAccount | Dedicated `report-worker` in `finance` |
| Binding | `ClusterRoleBinding` | `RoleBinding` in `finance` |
| Role | `ClusterRole` `edit` | `Role` reading only needed Pod metadata |
| Secrets | Accessible via broad rights | No Secret read access granted |
| Workload | Shared identity | Dedicated ServiceAccount; token mounted only if needed |
| Change control | Manifest with unclear owner | GitOps review, owner, and auditing |

The team creates a `Role` with only `get`, `list`, and `watch` on Pods in namespace `finance`, attached via a `RoleBinding`. They verify the worker cannot read Secrets, create Pods, or access Pods in other namespaces. If the worker does not need to call the Kubernetes API in normal operation, the team disables token automounting and enables an appropriate identity mechanism only for tasks requiring it.

Staging testing uses a test ServiceAccount and synthetic data. The team checks permissions via `kubectl auth can-i` using a test identity with appropriate impersonation rights, reconciles manifests against live objects, and confirms audit logs record binding changes. The old `ClusterRoleBinding` is removed after verifying no workloads depend on it.

This example illustrates that tightening permissions must start from the actual task, then select the right `Role`, binding scope, and ServiceAccount. Swapping `ClusterRole` `edit` for a smaller `Role` is ineffective if the subject still inherits broad rights from another binding.

## 23. Monitoring metrics

Useful metrics:

- Count of `RoleBinding` and `ClusterRoleBinding` by cluster/namespace.
- Percentage of bindings with an owner and business purpose.
- Count of `ClusterRoleBinding`s attached to application ServiceAccounts.
- Count of subjects holding `cluster-admin` or equivalent privileges.
- Count of bindings with wildcard resources/API groups/verbs.
- Count of subjects permitted to read Secrets, `exec`, `port-forward`, or mint tokens.
- Count of roles/bindings with `bind`, `escalate`, or `impersonate`.
- Percentage of workloads using dedicated ServiceAccounts.
- Percentage of workloads not needing the API with token automount disabled.
- Count of manual bindings outside the source of truth.
- Count of overdue or unreviewed temporary bindings.
- Time to revoke permissions after a workload/user no longer needs them.

Metrics require explicit denominators and scope. For instance, the count of bindings with owners is meaningful only if inventory covers namespaces, cluster-scoped objects, and controller-created bindings.

## 24. Self-check list

Before considering RBAC bindings governed, verify:

1. Have `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding` been inventoried cluster-wide?
2. Does every binding have a clear subject, `roleRef`, namespace, owner, and purpose?
3. Are namespace-scoped `RoleBinding`s and cluster-wide `ClusterRoleBinding`s properly distinguished?
4. Are namespaced resources, cluster-scoped resources, and non-resource URLs separated?
5. Do rules specify exact API groups, resources, subresources, and verbs?
6. Are there any unnecessary wildcards or `get`/`list`/`watch` Secret permissions?
7. Can workload `create`/`patch` permissions leverage sensitive ServiceAccounts or resources?
8. Are there unnecessary `pods/exec`, `attach`, `port-forward`, `bind`, `escalate`, `impersonate`, or `serviceaccounts/token` rights?
9. Are ServiceAccounts dedicated per workload, namespace, and task?
10. Do tokens have appropriate lifetimes, audiences, and mount policies?
11. Have effective permissions accounted for all bindings and group memberships?
12. Are default/system roles and aggregated `ClusterRole`s protected against unintended modification?
13. Do admission policies restrict which workloads subjects may create?
14. Are desired state, actual state, and audit logs reconciled?
15. Do temporary bindings have expirations, reviews, and revocation processes?

If any question cannot be answered, record the subject, binding, `roleRef`, namespace, rules, and the owner responsible for verification. A useful RBAC-binding inventory must show which identity can perform which action on which resource, which binding grants the privilege, what indirect escalation paths exist, and how access is revoked once the task ends.
