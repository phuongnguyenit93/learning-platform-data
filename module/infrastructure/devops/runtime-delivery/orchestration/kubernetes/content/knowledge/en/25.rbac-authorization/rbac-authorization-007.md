# Designing Least Privilege and Avoiding Broad Wildcards

A Kubernetes operations team wants to give an application permission to read Pod status to display on a dashboard. To "avoid missing permissions during deployment", an engineer creates a `ClusterRole` with `apiGroups: ["*"]`, `resources: ["*"]`, and `verbs: ["*"]`, then binds it to the dashboard's ServiceAccount. The dashboard works, yet that ServiceAccount can read Secrets, modify workloads, affect CRDs, and touch new resources added to the cluster later. A very narrow requirement — reading Pod information — has been turned into near-administrative privileges.

**Role-Based Access Control (RBAC)** in Kubernetes is the **authorization** mechanism that decides whether an authenticated identity is allowed to perform a **verb** on a **resource/subresource**, within a given **scope**. Kubernetes RBAC is fundamentally based on **additive allow rules**; it has no explicit `deny` rule to narrow permissions already granted by another Binding.

Therefore, designing **least privilege** is not just writing a YAML file with few lines. You must know the **actual caller**, actual API operations, namespace and target resources, other RoleBindings/ClusterRoleBindings, indirect privilege escalation paths, and how permissions can expand when the cluster installs new APIs/CRDs.

This lesson belongs to the **RBAC Authorization** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. The module aims at deploying and operating Kubernetes from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling according to **desired state**, change control, and safe troubleshooting. The direct topic here is **"Designing Least Privilege and Avoiding Broad Wildcards"**.

**After this lesson, you will be able to:**

1. Explain where RBAC sits after authentication and before admission in API request processing.
2. Distinguish `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding`, including a ClusterRole bound in a single namespace.
3. Read `apiGroups`, `resources`, subresources, `verbs`, `resourceNames`, and `nonResourceURLs` accurately.
4. Understand why the `"*"` wildcard poses risks for **future APIs added later**, not just current resources.
5. Classify sensitive permissions such as `secrets`, `pods/exec`, `pods/ephemeralcontainers`, `serviceaccounts/token`, workload creation, `bind`, `escalate`, `impersonate`, and ClusterRoleBindings.
6. Design narrow-privilege ServiceAccounts, separate identities per workload, and auto-mount tokens only when truly needed.
7. Use `kubectl auth whoami`, `kubectl auth can-i`, `SelfSubjectAccessReview`, and RBAC object inspection safely.
8. Write a sample permission set for read-only Pods/Pod logs in one namespace without accidentally granting Secret reads or Deployment edits.
9. Practice in a dedicated namespace, run positive/negative checks if granted valid impersonation permission, and perform controlled cleanup.
10. Bring RBAC into code review/GitOps, auditing, temporary grant lifecycles, and permission drift evaluation.

> **Core principle:** **Permissions must stem from verified API needs, restrict resource/verb/scope/identity, and be tested for cases that must be denied.** Never use wildcards to fix missing-permission errors, and never use ClusterRoleBinding instead of RoleBinding just because "it runs easily".

## 1. Authentication, authorization, and admission are three distinct things

~~~mermaid
flowchart LR
    C["kubectl / Pod / Controller"] --> TLS["HTTPS + API server verification"]
    TLS --> AN["Authentication: user, groups, ServiceAccount"]
    AN --> AZ["Authorization: RBAC and other modes"]
    AZ --> AD["Admission: policy, mutation, validation"]
    AD --> OP["API operation / reconciliation"]
    AN -.->|"Wrong token/cert"| E401["401 Unauthorized"]
    AZ -.->|"Missing permission"| E403["403 Forbidden"]
    AD -.->|"Admission violation"| DENY["Admission denied"]
~~~

A request with a valid ServiceAccount token can be identified by the API server as:

~~~text
username: system:serviceaccount:team-a:pod-viewer
groups:
  - system:serviceaccounts
  - system:serviceaccounts:team-a
  - system:authenticated
~~~

**Authentication** answers "who is calling?". **Authorization** answers "is this identity allowed to `get pods` in namespace `team-a`?". Admission can reject Pod creation due to Pod Security Admission, quotas, or validating webhooks **after authorization allows it**.

Example:

~~~text
401 Unauthorized:
  The API server did not successfully authenticate the credentials.

403 Forbidden:
  The API server knows the user, yet they lack the required permission.

Admission denied:
  The user may have create permission, yet the object violates policy.
~~~

Kubernetes can configure **multiple authorization modes**, not just RBAC (such as Node authorizer or webhooks). RBAC is the focus of this lesson; **a correctly written RoleBinding does not override** restrictions coming from other modes, admission, or cloud IAM.

### 1.1. RBAC allows; it has no explicit deny rules

For the RBAC part, an identity's permissions are the **union of allow rules** applied by RoleBindings/ClusterRoleBindings:

~~~text
Identity S
  ├─ RoleBinding A → get/list pods
  ├─ RoleBinding B → get pods/log
  └─ ClusterRoleBinding C → list deployments in all namespaces
       ↓
  Effective permissions include all three allow sets.
~~~

There is no priority ordering such as:

~~~text
Rule #1: deny secrets
Rule #2: allow *
=> deny secrets wins
~~~

This **is not** the Kubernetes RBAC model. If another Binding grants `get secrets`, creating a new Role without Secrets **does not revoke the old permission**. You must locate and adjust the exact source of the broad grant, whether a ClusterRoleBinding, group membership, or aggregated ClusterRole.

### 1.2. "No RBAC allow" is not necessarily the final result on every cluster

When the RBAC authorizer does not allow a request, other enabled authorization modes may have their own logic depending on configuration/sequence; therefore, cluster audits must understand the effective authorization chain. In typical clusters, missing RBAC permissions result in Forbidden; however, **do not conclude from a single Role alone** that a caller definitely lacks all permissions.

## 2. The four RBAC API objects and their scope of effect

| Resource | Object scope | Contains rules or references? | Purpose |
| --- | --- | --- | --- |
| **Role** | Namespace | `rules[]` | Grants permissions on resources in one namespace |
| **ClusterRole** | Cluster | `rules[]` or `aggregationRule` | Permissions for cluster-scoped resources, non-resource URLs, or reuse in namespaces |
| **RoleBinding** | Namespace | `subjects[]` + `roleRef` | Grants a Role or ClusterRole **within the binding's namespace** |
| **ClusterRoleBinding** | Cluster | `subjects[]` + `roleRef` to ClusterRole | Grants ClusterRole permissions **cluster-wide** matching resource scope |

### 2.1. A Role to view Pods in one namespace

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

This Role **grants no permissions to any identity yet** until an appropriate RoleBinding exists. `apiGroups: [""]` means the **core API group**, where `pods`, `services`, `secrets`, and `configmaps` reside; it is not a wildcard.

### 2.2. RoleBinding attaches permissions to a ServiceAccount

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-dashboard-read-pods
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: dashboard-reader
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
~~~

Meaning: ServiceAccount `dashboard-reader` in namespace `team-a` receives the rules of Role `pod-observer` **in the RoleBinding's namespace, `team-a`**. The RoleBinding **does not create the ServiceAccount**; the ServiceAccount object must be managed separately.

### 2.3. Binding a ClusterRole to a namespace via RoleBinding

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-a-readonly
  namespace: team-a
subjects:
  - kind: Group
    name: idp:team-a-readers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: approved-pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

With a **RoleBinding** pointing to a ClusterRole, permissions **on namespaced resources** of the ClusterRole take effect only in **namespace `team-a`**. This lets you reuse a ClusterRole template across multiple namespaces without granting cluster-wide privileges.

A RoleBinding **does not turn permissions on cluster-scoped resources** like `nodes` into "nodes in a namespace", because nodes are not namespaced. Nor should RoleBindings be used to grant cluster-wide non-resource URL access. Those permissions normally require a ClusterRoleBinding and separate approval workflow.

### 2.4. ClusterRoleBinding has a much broader scope

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: global-pod-observer
subjects:
  - kind: Group
    name: idp:platform-auditors
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: approved-pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Assuming the ClusterRole only grants `get/list/watch pods`, this binding grants permission to **read Pods in all namespaces** to the group. Cluster-wide scope can be appropriate for platform observability, yet **is not appropriate by default for a single team's dashboard**. Across many namespaces, user info, logs, and workload topology can be sensitive.

### 2.5. Inspect scope by rules, not by object name

Role names like `read-only`, `developer`, or `monitoring` **are not a security guarantee**. A ClusterRole named `read-only` could still contain `secrets` or `pods/exec` if the author added the wrong rules. Inspect **`rules[]` of the referenced role**, as well as ClusterRole aggregation and other Bindings applying to the identity.

## 3. PolicyRule structure: apiGroups, resources, verbs, resourceNames

An example rule:

~~~yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
~~~

It allows reading Deployments within the Role/Binding scope; it does not allow editing Deployments or reading Secrets. A permission is a combination of:

~~~text
identity + verb + API group + resource[/subresource]
         + scope (namespace / cluster) + resourceName (if any)
~~~

### 3.1. apiGroups: empty string differs from asterisk

| apiGroups | Applies to |
| --- | --- |
| `[""]` | Core group, e.g., Pods, Services, Secrets, ConfigMaps |
| `["apps"]` | Deployments, StatefulSets, DaemonSets, ReplicaSets |
| `["batch"]` | Jobs, CronJobs |
| `["networking.k8s.io"]` | NetworkPolicies, Ingress, etc. |
| `["rbac.authorization.k8s.io"]` | Roles, RoleBindings, ClusterRoles, ClusterRoleBindings |
| `["example.com"]` | CRDs belonging to API group `example.com` if installed |
| `["*"]` | **All API groups**, including groups/CRDs added in the future |

If you only need to read Deployments, declare `apiGroups: ["apps"]` instead of `["*"]`. Important distinction: `[""]` does not mean "blank means everything".

### 3.2. resources and subresources are distinct permissions

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

`pods` and `pods/log` are checked separately. Having `get pods` **does not mean** having log-reading permission. Reading logs can expose credentials, customer data, or request bodies logged by the app, so do not automatically grant `pods/log` to every team member.

Some subresources and their consequences:

| Resource/subresource | Verb typically needed | Consequence |
| --- | --- | --- |
| `pods` | `get/list/watch` | View Pod spec, status, and metadata |
| `pods/log` | `get` | Read application logs, which may contain sensitive data |
| `pods/exec` | Usually `create`; some clients/transports also use `get` | Execute commands inside a running container |
| `pods/attach` | Per client/protocol usually `create` or `get` | Attach to container process/streams |
| `pods/portforward` | Depends on client/protocol | Open port-forward tunnel to workload |
| `pods/ephemeralcontainers` | `update/patch` | Add ephemeral debug container to a Pod |
| `deployments/scale` | `get/update/patch` per operation | Read/change replica count, e.g., HPA |
| `deployments/status` | `get/update/patch` when controller updates status | Not synonymous with editing the full Deployment spec |
| `serviceaccounts/token` | `create` | Request TokenRequest for ServiceAccount; very sensitive |
| `certificatesigningrequests/approval` | Per API and verb used | Approve CSRs, potentially affecting certificate issuance |

**Streaming connection verbs** can vary across Kubernetes/client versions and transport mechanisms (POST/GET, WebSocket/SPDY). When granting `pods/exec`, check actual API requirements and **do not grant both `get/create pods/exec` by default** when only one verified path is needed.

### 3.3. verbs are specific operations

Common RBAC verbs:

~~~text
get, list, watch
create, update, patch, delete, deletecollection
~~~

`get` on one object is not `list` across a namespace; `watch` can stream continuous updates. `patch` and `update` can alter configurations or open privileged behaviors. `deletecollection` can delete many objects and warrants dedicated review.

`kubectl edit` typically relies on `get` followed by `update` or `patch` depending on operation/client. `kubectl apply` may need `get/create/patch` or other verbs depending on mode; **use audit/actual API requests as the basis** rather than granting `verbs: ["*"]` so every CLI command runs.

### 3.4. resourceNames can restrict known objects

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
~~~

This rule only grants `get` on ConfigMap named `app-settings`, not reading all ConfigMaps. `resourceNames` is a useful tool when object names are known upfront and broad listing should not be granted.

However, understand its **limitations**:

- `create` typically **cannot be restricted by `resourceNames`** to mean "only create name X", because authorization can occur before the object name is resolved. `deletecollection` is also not constrained by `resourceNames`.
- `list/watch` with `resourceNames` is valid only when the request has a matching **`metadata.name` field selector**. Otherwise it may be rejected; do not expect `kubectl get configmaps` to list all objects and return just one.
- `resourceNames` does not filter **labels**, does not filter Secret/ConfigMap contents, and is not row-level authorization.
- An object can be deleted and recreated with the same name over its lifecycle; name-based decisions do not pin a single object UID forever.

Example listing a specific name (if permissions and API operation match):

~~~bash
kubectl -n team-a get configmaps \
  --field-selector=metadata.name=app-settings
~~~

Do not grant `list` automatically just to `get` one ConfigMap. If the app only needs ConfigMap contents, consider mounting the ConfigMap rather than giving the Pod Kubernetes API call permissions.

### 3.5. nonResourceURLs is for API endpoints that are not Kubernetes resources

Example of a **ClusterRole** allowing reading a non-resource health endpoint:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: api-health-read
rules:
  - nonResourceURLs: ["/healthz"]
    verbs: ["get"]
~~~

Non-resource URLs like `/healthz`, `/livez`, `/readyz` belong to API endpoint access; depending on version/configuration some endpoints may already allow anonymous access or follow different policies. Do not use wildcard `nonResourceURLs: ["*"]` just so a health check command works.

`nonResourceURLs` supports certain patterns with a trailing `*` in the path, yet it does not replace resource rule schemas; inspect the exact path and place it in a ClusterRole when needed, with an approved ClusterRoleBinding.

## 4. Wildcards: short in YAML yet broad over time

This is an **intentionally dangerous example; do not apply**:

~~~yaml
# ANTI-PATTERN — DO NOT USE ON A REAL CLUSTER.
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
~~~

It can grant full privileges across many API resources within the Role/Binding scope, subject to other authorization constraints. Even when attached via a RoleBinding to one namespace, it significantly widens access to namespaced resources in that namespace and any custom resources added later.

### 4.1. Wildcards have three independent axes

~~~yaml
# Even a single wildcard axis warrants careful review:
apiGroups: ["*"]             # all API groups
resources: ["pods"]          # only Pods (across any API group having this resource)
verbs: ["get", "list"]       # only get/list
~~~

~~~yaml
apiGroups: [""]
resources: ["*"]            # all resources and subresources matching policy semantics
verbs: ["get"]
~~~

~~~yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["*"]                # includes create/update/patch/delete...
~~~

**Risk scales combinatorially**; a wildcard on API group does not immediately equal `cluster-admin` if resources/verbs are narrow, yet it blurs boundaries and can unexpectedly grant permissions if a new API introduces a resource with the same name. `resources: ["*"]` can cover subresources as well, making it much harder to prove no escalation paths exist.

### 4.2. New CRDs can automatically widen old permissions

Suppose an application team's ClusterRole declares:

~~~yaml
apiGroups: ["*"]
resources: ["*"]
verbs: ["get", "list", "watch"]
~~~

Today, the team sees it can only read existing resources. Six months later, the platform installs CRD `credentials.security.example.io` or a CRD containing connection strings, keys, or sensitive configs. Because of the wildcard, the role automatically gains read access to the **new** resource without editing YAML or triggering another review.

**Privilege creep over time** is the primary reason to avoid `"*"` even for read-only verbs. Kubernetes CRD objects do not have to be named `secrets` to hold sensitive data in `spec` or `status`.

### 4.3. Wildcards are not a version-compatibility strategy

"We don't know what new resources will exist tomorrow, so grant `"*"` to avoid editing later" shifts operational inconvenience into security risk. The right approach:

1. Inventory actual API requests via approved workloads/tests/audits.
2. List exact `apiGroups`/`resources`/`subresources`/`verbs`.
3. When adding features or upgrading API versions, review the RBAC diff.
4. Use permission tests to catch newly introduced unapproved access.
5. If a specialized system controller genuinely requires a wildcard, document its threat model, owner, scope, expiry, and extra guardrails.

### 4.4. Read permissions can be sensitive

`get/list/watch` is not harmless by default:

- `get secrets` returns Secret data via the Kubernetes API (`data` is usually base64-encoded, not end-to-end encrypted for the caller).
- `get pods/log` can read bearer tokens, emails, or sensitive query payloads if the app logs poorly.
- `list pods` can disclose image names, command-line arguments, inline environment variables not moved to Secrets, network endpoints, and topology.
- `list customresources` can expose infrastructure info/passwords if CRD schemas or controllers store them carelessly.
- `watch` continuously streams metadata/config/data changes within the granted scope.

A role named `view` does not mean every data type is safe to read; classify data exposure before approving permissions.

## 5. RoleBinding does not replace cluster permissions; ClusterRole does not grant permissions by itself

Three cases to distinguish:

~~~text
Role [team-a] + RoleBinding [team-a]
  → grants resources in team-a.

ClusterRole [cluster] + RoleBinding [team-a]
  → grants namespaced resources in team-a.

ClusterRole [cluster] + ClusterRoleBinding [cluster]
  → grants cluster-wide (covering all namespaces if resource is namespaced).
~~~

If you use a ClusterRole because you want to **reuse rules** across multiple namespaces, **you do not automatically need a ClusterRoleBinding**. One ClusterRole can be bound by separate RoleBindings in `team-a` and `team-b`, each reviewed by its owner.

### 5.1. Avoid broad groups

A RoleBinding:

~~~yaml
subjects:
  - kind: Group
    name: system:authenticated
    apiGroup: rbac.authorization.k8s.io
~~~

can affect **every authenticated caller** (including users and ServiceAccounts within scope). Use only when intentionally accepting that scope; never use `system:authenticated` to "temporarily let everyone view team data".

With an IdP, verify actual group mappings, username/group prefixes, group membership edit permissions, and offboarding processes. **A Group in a RoleBinding does not create users, groups, or authenticate tokens.**

### 5.2. Read cross-namespace subjects carefully

A RoleBinding in `team-a` can specify a subject ServiceAccount `automation-runner` in namespace `ops`. Once that ServiceAccount authenticates, the Binding can grant permissions **in `team-a`**:

~~~yaml
metadata:
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: automation-runner
    namespace: ops
roleRef:
  kind: Role
  name: pod-observer
  apiGroup: rbac.authorization.k8s.io
~~~

This differs from moving the ServiceAccount into `team-a`. **The grant's scope** comes from the RoleBinding's namespace; **the subject's identity** comes from `namespace`/`name` in `subjects`. A namespace typo here can grant permissions to an unintended workload.

### 5.3. RoleRef is not a field you edit frequently

A Binding's `roleRef` is **immutable** under the Kubernetes API. To switch which Role a Binding points to, you normally must create a new Binding or delete/recreate it under a controlled process. Never patch a production RoleBinding haphazardly expecting a controller to update `roleRef`.

## 6. Sensitive permissions: `verbs: ["*"]` is not the only danger

RBAC designers must evaluate **operational consequences**, not just count verbs. A seemingly narrow `create` or `patch` permission can become an indirect path to reading credentials or altering workloads.

### 6.1. Reading Secrets is sensitive data access

~~~yaml
# ANTI-PATTERN for a dashboard that only needs to view Pods — DO NOT APPLY.
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
~~~

`get secrets` reads a Secret's contents, where `data` is normally base64-encoded in the Kubernetes API. **Base64 is not encryption.** `list` or `watch` can expose many Secrets across the namespace; this permission is usually far more sensitive than `get pods`.

To reduce risk:

- App only needs a Secret at runtime? Prefer controlled Secret mounts / CSI secret stores / injection rather than granting API-wide Secret listing.
- Only needs one specific Secret via API? If truly required, consider `resourceNames` with `get`, never broad `list`/`watch`.
- Protect read paths with RBAC, admission/service identity, Secret encryption at rest, rotation, and auditing.
- Never print decoded Secrets or ServiceAccount tokens to terminals/tickets to "test" authorization.

### 6.2. Pod creation permission can lead to indirect Secret reads

**Warning:** standard Kubernetes RBAC **does not separately check the caller's `get secrets` permission when a Pod mounts a Secret in the same namespace**. Someone with Pod creation permission can create a Pod referencing an existing Secret, then read that Secret data from inside the container if the Pod is allowed to run and no other guardrails block it.

~~~mermaid
flowchart TD
    USER["Caller with create pods"] --> POD["Creates Pod mounting Secret"]
    POD --> K["Kubelet fetches/mounts Secret for Pod"]
    K --> DATA["Process inside Pod can read secret material"]
    NOTE["Caller does not need direct get secrets"] -.-> POD
~~~

This means:

- A Role granting `create pods` **is not equivalent** to a Pod-read-only Role.
- `create deployments`/`create jobs`/`patch deployments` can also create/modify Pod templates running as a ServiceAccount or mounting Secrets, subject to admission and related permissions.
- `PodSecurityAdmission` blocks certain dangerous container settings, yet **is not a complete standard mechanism for restricting which ServiceAccount or Secret a Pod may use**. Strong trust boundaries require dedicated admission policies/tenant isolation.
- If a namespace hosts multiple teams with differing trust levels, sharing a namespace does not provide strong RBAC/Secrets isolation. Use appropriate namespace and policy boundaries.

**Do not practice Secret-reading-via-Pod techniques** on real data. This is a threat-model warning so reviewers recognize indirect API bypasses, not an action to test on production.

### 6.3. Workload creation can use a more privileged ServiceAccount than the caller

An actor allowed to create/modify Pod workloads can specify `spec.serviceAccountName` pointing to a stronger ServiceAccount in the namespace. Basic Kubernetes RBAC does not force the user to already possess all permissions of the ServiceAccount the Pod will run as. Once allowed to run, the Pod can receive that ServiceAccount's credentials per configuration and call the API as the workload identity.

~~~text
Caller: only allowed create deployments in namespace
   ↓
Deployment Pod template: serviceAccountName=privileged-operator
   ↓
Pod receives/reads credentials per matching config
   ↓
Process can call Kubernetes API with operator permissions
~~~

**Risk:** workload creation/editing permissions in a namespace holding high-privilege ServiceAccounts can become an escalation path. Control **who can create Pods/Deployments**, namespace boundaries, ServiceAccount usage via suitable admission policies, restrict ServiceAccount privileges, and disable automatic token mounting when the API is unneeded.

### 6.4. pods/exec, attach, portforward, and ephemeralcontainers

Do not grant `pods/exec` just because a dashboard wants to "view Pod info". This permission can allow running commands inside containers, reading mounted files/Secret material, calling internal APIs, or affecting application data if the process user has access. `pods/attach` and `pods/portforward` also open interactive channels to workloads.

`pods/ephemeralcontainers` lets users add debugging containers to a Pod via subresource; this is not `pods/log`. Debug privileges, target process namespaces, and security contexts can significantly expand impact. Such permissions should have separate owners, time limits, audits, and admission controls.

### 6.5. serviceaccounts/token is very sensitive

`serviceaccounts/token` is a ServiceAccount subresource, normally used with verb `create` for **TokenRequest**. Granting permission to mint tokens for another ServiceAccount can let callers obtain credentials acting as that identity, subject to scope and request constraints.

~~~yaml
# ANTI-PATTERN — DO NOT use for a Pod-reading account:
rules:
  - apiGroups: [""]
    resources: ["serviceaccounts/token"]
    verbs: ["create"]
~~~

Do not grant `serviceaccounts/token` just because a client needs `get serviceaccounts` metadata. If a workflow needs to mint tokens, restrict target subjects, scope, lifetime/audience, and design security boundaries across API + admission; a broad RBAC rule can become a credential-minting capability across many ServiceAccounts.

### 6.6. Webhook/admission and CRD edit permissions can break policy guardrails

An actor allowed to edit `validatingwebhookconfigurations`, `mutatingwebhookconfigurations`, CRDs, policy CRDs, or namespace labels can alter enforcement across the entire cluster or admission rules. These resources belong to separate API groups and can be exposed by wildcards. A few lines of `patch`/`update` can have **cluster-wide** impact.

In particular, modifying `networkpolicies`, Pod Security labels, or security policy custom resources can loosen network/Pod boundaries even though the RBAC rule names only a single object type. During review, evaluate **permission to alter guardrails** separately from permission to use resources protected by those guardrails.

## 7. RBAC escalation verbs: bind, escalate, impersonate

Kubernetes includes mechanisms **blocking privilege escalation via RBAC role/binding management** in many cases:

- Someone creating/modifying a Role/ClusterRole must normally already hold every permission they attempt to grant (at the matching scope), unless granted the special `escalate` permission.
- Someone creating/modifying a RoleBinding/ClusterRoleBinding must normally hold permissions matching what is being bound, unless granted `bind` on the target role.
- Impersonating users/groups/ServiceAccounts requires `impersonate` permission on the controlled API/subjects.

These are **important protections**, yet they do not eliminate indirect escalation paths via Pod creation, Secret access, or controllers. Never cite the existence of RBAC escalation checks as an excuse to hand out `create pods` or `update deployments` loosely.

### 7.1. escalate: create or modify roles granting higher privileges

~~~yaml
# ANTI-PATTERN — sensitive permission, DO NOT grant to app users:
rules:
  - apiGroups: ["rbac.authorization.k8s.io"]
    resources: ["clusterroles"]
    verbs: ["escalate"]
~~~

`escalate` bypasses checks forbidding callers from granting permissions they do not yet hold when managing roles. Do not confuse `escalate` with `update`: RBAC treats this as a special privilege requiring thorough review and granted only for specific platform control-plane needs.

### 7.2. bind: attach a high-privilege role to subjects

~~~yaml
# SAMPLE ILLUSTRATING SENSITIVE AUTHORIZATION MECHANISM — DO NOT APPLY.
rules:
  - apiGroups: ["rbac.authorization.k8s.io"]
    resources: ["clusterroles"]
    resourceNames: ["approved-specific-role"]
    verbs: ["bind"]
~~~

Even `bind` restricted to one specific role requires reviewing who can create bindings and at what scope. `bind` does not create a RoleBinding by itself; yet combined with binding creation rights, an actor can grant the target role without first holding all of its permissions under standard checks.

### 7.3. impersonate: run requests as another identity

~~~bash
# ONLY WHEN granted impersonate permission and approved:
kubectl auth can-i list pods -n team-a \
  --as=system:serviceaccount:team-a:pod-observer
~~~

Impersonation is valuable for auditing yet can escalate privileges if applied too broadly. Use `resourceNames` or appropriate scope constraints to impersonate only approved identities; restrict permissions over groups, user extra fields, UIDs, and ServiceAccounts per API capabilities.

Technical nuance: when using `--as=<username>`, you may **not automatically receive the full group membership** of that identity unless you also pass groups and hold matching impersonate permissions. Therefore, negative/positive tests must account for whether Bindings apply by **User**, **Group**, or direct **ServiceAccount**, rather than treating every `--as` result as a perfect proxy for real requests.

### 7.4. Other sensitive paths

Permissions to approve CSRs (e.g., `certificatesigningrequests/approval` and corresponding signer rules), edit controller configs, or mint ServiceAccount tokens can open new identities. You do not need `verbs: ["*"]` to be dangerous: **a single specific verb on one sensitive resource** can cause massive impact.

In GitOps reviews, classify permissions into categories: **read-only metadata**, **read potentially sensitive data**, **modify workload**, **execute/debug**, **manage identity/tokens**, **grant permissions**, and **manage cluster guardrails**. Approval rigor should scale with actual capability, not rule line count.

## 8. Default roles and aggregated ClusterRoles: review inherited permissions too

Kubernetes typically provides user-facing ClusterRoles like `view`, `edit`, `admin`, and `cluster-admin`, though their live scope depends on version, cluster add-ons, and **aggregation**. Do not judge by name alone and assume `view` is harmless or `edit` equals "only edit Deployments".

### 8.1. view, edit, admin are not equivalent

Typically:

- `view` targets reading many namespaced resources; by default it disallows reading Secrets in standard Kubernetes designs because Secrets can hold credentials.
- `edit` allows modifying many resources and can impact Secrets/workloads/ServiceAccount usage, so it is **not suitable by default for a developer who only needs to deploy an image**.
- `admin` adds ability to manage many namespaced roles/bindings within RBAC policy constraints.
- `cluster-admin` is broad across the cluster and must be governed as a very high privilege.

**Inspect actual rules**:

~~~bash
kubectl get clusterrole view -o yaml
kubectl get clusterrole edit -o yaml
kubectl get clusterrole admin -o yaml
kubectl get clusterrole cluster-admin -o yaml
~~~

These commands may be denied by RBAC; if unprivileged, request a **credential-free** excerpt or permission review output from the platform team. Do not request `cluster-admin` just to audit itself.

### 8.2. Aggregated ClusterRoles change effective rules automatically

Kubernetes supports `ClusterRole.aggregationRule`: a controller aggregates rules from ClusterRoles carrying matching labels. An add-on or CRD installer can create a role labeled:

~~~yaml
# Example aggregation LABEL; NOT a RoleBinding.
metadata:
  labels:
    rbac.authorization.k8s.io/aggregate-to-view: "true"
~~~

When aggregated into user-facing `view`, permissions expand with the selected rules. Thus, permissions a group receives via `view` **can change after installing an add-on**, even though neither the RoleBinding nor the ClusterRole name changed.

### 8.3. Do not manually edit rules of an aggregated ClusterRole

For a ClusterRole with `aggregationRule`, effective rules are controller-managed; editing `rules[]` directly can be overwritten or conflict with the desired-state source. To alter aggregated permissions, check the source roles/labels and add-on owner, making changes through a planned process.

During audits:

~~~bash
kubectl get clusterrole view -o yaml
kubectl get clusterroles --show-labels
~~~

Look for roles carrying `rbac.authorization.k8s.io/aggregate-to-view`, `aggregate-to-edit`, or `aggregate-to-admin` and inspect the **added permissions**. Never delete an add-on's role in production simply because a rule looks broad.

### 8.4. Default roles can be reconciled by the API server

Certain default Kubernetes-managed ClusterRoles/ClusterRoleBindings may be **auto-reconciled** on API server startup, depending on annotations and version. Manually editing or deleting system roles can be reverted or break controllers. Create your own RBAC objects with clear owners instead of editing `system:...` roles directly to "trim permissions".

## 9. Least-privilege design starts from actual API operations

Do not start with `ClusterRole edit` and narrow down later when something goes wrong. Start with the model:

~~~text
Who?             ServiceAccount dashboard-reader
What?            List Pods, read details of one Pod
Where?           Namespace team-a
API group?       Core (empty string)
Resource?        pods
Verbs?           get, list
Not needed?      secrets, pods/log, pods/exec, deployments/patch, cluster-scoped
Lifecycle?       Dashboard runs continuously; short-lived projected credentials
Owner?           Dashboard operations team
Validation?      2 positive tests + negative tests
~~~

### 9.1. Break down business actions into specific verbs

| Need | apiGroup | resource | Minimal verbs typically needed |
| --- | --- | --- | --- |
| Read status of a named Pod | `""` | `pods` | `get` |
| List Pods in namespace | `""` | `pods` | `list` |
| Watch continuous Pod changes | `""` | `pods` | `watch`, often paired with `list` |
| View logs of one Pod | `""` | `pods/log` | `get` |
| View Deployment | `apps` | `deployments` | `get/list` as needed |
| Adjust replica count via Scale | `apps` | `deployments/scale` | `get/update` or `patch` per API calls |
| Read a named ConfigMap | `""` | `configmaps` + `resourceNames` | `get` |
| Update a ConfigMap | `""` | `configmaps` + `resourceNames` | `get/update` or `patch` depending on client |
| Run `kubectl exec` | `""` | `pods/exec` | Usually `create`, plus `get` depending on transport |
| Grant RBAC permissions to a team | `rbac.authorization.k8s.io` | `rolebindings` | `create` and scope-appropriate escalation checks |
| Read cluster Nodes | `""` | `nodes` | `get/list` via appropriate ClusterRoleBinding |

Every action must be justified by a required operation; never grant `list/watch/patch/delete` altogether simply because the client uses `kubectl`.

### 9.2. Separate read-only monitoring from debugging and deployment

~~~mermaid
flowchart TB
    TEAM["Operations team"] --> VIEW["Observation identity: get/list/watch pods"]
    TEAM --> DEBUG["Controlled debug identity: get pods/log, exec if approved"]
    TEAM --> DEPLOY["CI/CD identity: create/patch workloads per pipeline"]
    TEAM --> ADMIN["Break-glass: time-bounded, audited grant"]
~~~

Do not use one `team-operator` kubeconfig/ServiceAccount holding every privilege for metrics dashboards, debug terminals, release pipelines, and incident admin. **Separating identities** shrinks the blast radius when one workload's token leaks and clarifies audit accountability.

### 9.3. Permissions that RBAC alone cannot restrict sufficiently

RBAC restricts by verbs/resources/namespaces/resourceNames, **with no standard fields to**:

- Allow `create Pod` only if the image comes from registry X.
- Allow `patch Deployment` only if `serviceAccountName` is unchanged.
- Allow `create Pod` only when Secret Y is not mounted.
- Allow `update ConfigMap` only for one specific key inside `data`.
- Allow `create Service` only for type `ClusterIP`, not `LoadBalancer`.
- Allow workloads to run only without `hostNetwork`/privileged or `hostPath`.
- Allow reading only a subset of fields on an object authorized for `get`.

Such requirements need **admission controls** (Pod Security Admission, ValidatingAdmissionPolicy, admission webhooks/Gatekeeper/Kyverno per platform), namespace isolation, workload identity, Secret management, and related system policies. RBAC must stay narrow, yet **RBAC alone is not a field-level policy engine**.

### 9.4. Privileged accounts must have expiration and auditing

When an engineer needs CRD-editing or `pods/exec` permissions to handle an incident, do not add those permissions permanently to their everyday Role. Proper workflows use temporary roles, dedicated identities, time-bound approvals, tickets, audits, and post-incident revocation. Standard Kubernetes RBAC **has no expiration field on RoleBinding**; JIT/time-bound enforcement must be implemented by external IAM/workflows/operators.

## 10. Designing ServiceAccounts and workload boundaries

### 10.1. One ServiceAccount per trust/permission boundary

If a single namespace contains:

~~~text
frontend  → only needs to call HTTP backend, NO Kubernetes API needed
observer  → needs list/watch Pods
deployer  → needs to create/update Deployments in a specific scope
~~~

do not run all three under the `default` ServiceAccount with broad RBAC. Design:

- `frontend-sa` with zero API permissions and `automountServiceAccountToken: false` if no token is needed.
- `observer-sa` with only `get/list/watch pods`.
- `deployer-sa` with exact release pipeline permissions, never reused as the app runtime identity.

### 10.2. Disable token auto-mount when workloads do not call the API

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: frontend-sa
  namespace: team-a
automountServiceAccountToken: false
~~~

A Pod can also set:

~~~yaml
spec:
  serviceAccountName: frontend-sa
  automountServiceAccountToken: false
~~~

This limits API credentials from being placed into containers by default when the app does not need them. **It does not alter ServiceAccount authorization**: if another Pod uses that identity and obtains credentials through an allowed source, RBAC/authorizers still govern its permissions. If an app genuinely needs the API, use projected short-lived ServiceAccount tokens and a client library that refreshes properly.

### 10.3. Do not grant overly broad `system:serviceaccounts` group access

A RoleBinding:

~~~yaml
# ANTI-PATTERN requiring strict review.
subjects:
  - kind: Group
    name: system:serviceaccounts
    apiGroup: rbac.authorization.k8s.io
~~~

can grant permissions to **ServiceAccounts across all namespaces** within the binding scope. `system:serviceaccounts:team-a` is narrower by namespace, yet still covers every ServiceAccount in `team-a`. If only one Pod needs permissions, bind the **specific ServiceAccount name** instead of the whole group.

### 10.4. Combine namespace isolation with workload creation permissions

Namespaces are an important authorization unit, yet **are not an absolute security VM**. If multiple tenants with different trust levels share a namespace, an actor with `create pods` can affect another tenant's Secrets/workloads as analyzed in Section 6.

In multi-tenant clusters:

1. Separate namespaces by team/trust boundary.
2. Restrict who can create/modify workloads in namespaces holding sensitive Secrets and privileged ServiceAccounts.
3. Use dedicated ServiceAccounts and least-privilege RBAC.
4. Enforce admission policies for Pod security, image provenance, and allowed ServiceAccounts/Secrets as needed.
5. Use NetworkPolicy to limit lateral movement; remember NetworkPolicy **neither encrypts data nor enforces Kubernetes RBAC**.
6. Protect namespace labels used by security policies so tenants cannot alter labels to gain trust.

### 10.5. Relationship with Secrets, imagePullSecrets, and cloud IAM

A Pod may need `imagePullSecrets` to pull images, or CSI secrets to mount storage. Kubernetes RBAC does not automatically grant containers `get secrets` merely because kubelet fetches secrets for the Pod. Conversely, a workload with a federated cloud IAM identity can access cloud APIs even without a corresponding Kubernetes RoleBinding.

Distinguish:

| Permission | Mechanism |
| --- | --- |
| Workload calls Kubernetes API `list pods` | Kubernetes RBAC |
| Kubelet pulls image from private registry | Image pull auth/credential provider + cluster policy |
| Pod calls S3/object store/cloud database | Cloud IAM/workload identity |
| Client in namespace A connects to Pod B:8080 | NetworkPolicy/CNI, when enforced |
| User calls HTTP API `POST /refund` | App authentication + authorization |
| Container runs privileged or hostPath | Pod security admission and runtime/node policy |

Never use a broad IAM binding in place of a narrow RoleBinding, and never use a RoleBinding to grant access to an object store governed by cloud IAM.

## 11. RBAC is auditable, yet never rely on Role names

### 11.1. Start with the actual identity

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i list pods -n team-a
kubectl auth can-i get secrets -n team-a
kubectl auth can-i create pods -n team-a
~~~

`kubectl auth whoami` uses SelfSubjectReview on supported clusters; if unsupported by API/version/permissions, it may error without implying invalid credentials. `can-i` uses an authorization review to ask whether the **current** caller can perform a specific operation.

Do not infer identity from `kubeconfig.users[].name`: that is a local alias; the API server receives user/groups from authenticated credentials. For example, a user alias named `read-only` might actually carry an admin certificate if kubeconfig is misconfigured.

### 11.2. Query permissions by namespace, resource, subresource

~~~bash
# Can a Pod be read?
kubectl auth can-i get pods -n team-a

# Can logs be read?
kubectl auth can-i get pods --subresource=log -n team-a

# Can exec run? Common illustrative verb is create.
kubectl auth can-i create pods --subresource=exec -n team-a

# Can Deployment be scaled?
kubectl auth can-i patch deployments --subresource=scale -n team-a

# Can cluster-scoped Nodes be viewed?
kubectl auth can-i list nodes
~~~

`--subresource` availability depends on `kubectl` version; shorthand like `pods/log` or `deployments/scale` is equivalent in many clients:

~~~bash
kubectl auth can-i get pods/log -n team-a
kubectl auth can-i patch deployments/scale -n team-a
~~~

If a client version lacks the illustrative syntax, consult `kubectl auth can-i --help` and version-appropriate API docs instead of assuming wildcard permissions.

### 11.3. `can-i --list` is helpful yet not absolute security proof

~~~bash
kubectl auth can-i --list -n team-a
~~~

The command lists permissions the authorization review can describe for the current identity; it is useful for initial audits. However:

- It may not capture the full logic of **webhooks/external authorization** or runtime conditions.
- It does not guarantee admission will accept an object even if authorization permits it.
- It does not reveal indirect paths like creating Pods mounting Secrets or using strong ServiceAccounts.
- It does not verify network/cloud IAM/application permissions.

Evaluating least privilege requires combining **actual permission tests**, RBAC object reviews, threat modeling, and admission/cluster policies.

### 11.4. Read all permission sources

~~~bash
kubectl -n team-a get roles,rolebindings
kubectl -n team-a describe rolebinding <BINDING_NAME>
kubectl -n team-a get role <ROLE_NAME> -o yaml
kubectl get clusterroles
kubectl get clusterrolebindings
~~~

Cluster-scoped commands may require extra permissions; do not request `cluster-admin` just to run them. Platform owners can supply an **authorized RBAC report** showing bindings touching an identity, aggregated roles, subject groups, and cluster-level grants.

### 11.5. Check subjects beyond just the ServiceAccount name

A ServiceAccount can be granted permissions via:

~~~text
RoleBinding directly to ServiceAccount
RoleBinding to Group=system:serviceaccounts:<namespace>
RoleBinding to Group=system:serviceaccounts
RoleBinding to Group=system:authenticated
ClusterRoleBinding directly or via those groups
~~~

Do not just grep for `serviceAccount.name` in YAML and assume no permissions exist. Effective permissions can stem from **default groups**, IdP groups, or ClusterRoleBindings outside the namespace.

## 12. GitOps and the RBAC review workflow

### 12.1. RBAC is code requiring diffs, owners, and approvals

Every Role/Binding change should answer:

- **Actor:** which subject, which namespace, who owns the identity?
- **Action:** which verb, on which resource/subresource, which API group?
- **Scope:** RoleBinding or ClusterRoleBinding, namespace or cluster-wide?
- **Data:** does it read Secrets/logs or sensitive metadata?
- **Escalation:** are `create pods`, `pods/exec`, `serviceaccounts/token`, `bind`, `escalate`, or `impersonate` included?
- **Wildcard:** are there wildcards in API groups, resources, verbs, or non-resource URLs?
- **Existing grants:** do other RoleBindings/ClusterRoleBindings already grant broader permissions?
- **Lifecycle:** is the permission indefinite or temporary and revocable?
- **Verification:** what are the specific positive/negative access tests?

### 12.2. Recommended lint/review rules

| Finding in PR | Review action |
| --- | --- |
| `verbs: ["*"]` | Require splitting into explicit operations; exceptions only with justification |
| `resources: ["*"]` | List resources/subresources actually needed |
| `apiGroups: ["*"]` | List groups explicitly, especially due to CRD future drift |
| `nonResourceURLs: ["*"]` | Restrict to exact required API paths |
| New ClusterRoleBinding | Verify cluster-wide scope, owner, and data exposure |
| Subject is `system:authenticated` | Assess impact across all identities |
| `get/list secrets` | Assess credential access; replace with narrow get/mount if suitable |
| `pods/exec` or `pods/ephemeralcontainers` | Separate debug/escalation approval |
| `create/patch deployments/pods` | Inspect ServiceAccount selection, Secret mounts, and admission |
| `bind/escalate/impersonate` | Explicit security/platform approval and audit |
| `serviceaccounts/token` | Assess credential-minting risk |
| Aggregation labels `aggregate-to-*` | Check impact on default `view/edit/admin` |
| `roleRef` changed | Check immutable behavior; roll out new binding/cleanup per plan |

### 12.3. Write test cases in both directions

For `pod-metadata-reader`:

~~~text
ALLOW:
  get pods in lab namespace
  list pods in lab namespace

DENY:
  get/list secrets in lab namespace
  create/patch/delete pods in lab namespace
  create pods/exec or patch pods/ephemeralcontainers
  get/list pods in another namespace
  list cluster-scoped nodes
  create serviceaccounts/token
  bind/escalate/impersonate
~~~

In clusters with existing global grants, a negative test might pass unexpectedly even if the lab Role does not grant the permission. When that happens, **locate the extra grant** rather than dismissing the test or broadening the narrow Role. Authority tests must reflect the **effective identity** in the target cluster.

### 12.4. Prevent GitOps from restoring dangerous permissions

If RBAC is managed by Argo CD/Flux/Helm or an operator, patching a RoleBinding directly can be reverted by the controller. When revoking permissions, update the **desired-state source**, plan sync/prune, and verify ownership; if emergency revocation is required, coordinate with platform/security to pause sync or update the source in parallel.

Never run broad ClusterRoleBinding deletions in production to "reset permissions": it can sever access for cluster-orchestrating controllers.

## 13. Lab: creating a least-privilege Role and testing real allow/deny

The lab runs **only inside namespace `rbac-least-priv-lab`** on a test cluster. It grants ServiceAccount `pod-metadata-reader` exactly two verbs `get`/`list` on `pods` in the namespace; **no wildcards**, no ClusterRoleBinding, and no `get secrets` or `pods/exec`.

Notably, the client Pod runs a short program that **only prints HTTP status codes** when calling the Kubernetes API with its projected ServiceAccount token; **it never prints the token or JSON response bodies**, even if an API unexpectedly returns 200. That demonstrates live enforcement without requiring learners to hold `impersonate` permissions.

### 13.1. Pre-lab prerequisites

- Use only an approved test cluster/namespace; hold permission to create Namespace, ServiceAccount, Role, RoleBinding, and Pods within lab scope.
- Service `kubernetes.default.svc` is reachable from Pods; API server has valid server certificate/CA.
- Cluster allows Pods to use default projected ServiceAccount tokens and an approved container image containing Python 3.
- Namespace has no unexpected policy or admission blocking Pods from reaching the API server; if blocked, **do not disable organizational policies**.
- Sufficient resources for two small Pods; no production Secrets/data in the lab namespace.

Check context:

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl get nodes
~~~

If you lack permission to create namespaces, ask the platform team for a dedicated namespace. Do not use a shared admin kubeconfig or `--as=system:masters` to bypass permissions.

### 13.2. Create namespace

~~~bash
kubectl create namespace rbac-least-priv-lab
kubectl get namespace rbac-least-priv-lab
~~~

If the namespace already exists and holds someone else's resources, **do not apply or delete**. Choose a new test namespace per procedure and update all references below.

### 13.3. Narrow ServiceAccount, Role, and RoleBinding manifest

Save `rbac-policy-lab.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-metadata-reader
  namespace: rbac-least-priv-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: only-read-pods
  namespace: rbac-least-priv-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-metadata-reader-to-only-read-pods
  namespace: rbac-least-priv-lab
subjects:
  - kind: ServiceAccount
    name: pod-metadata-reader
    namespace: rbac-least-priv-lab
roleRef:
  kind: Role
  name: only-read-pods
  apiGroup: rbac.authorization.k8s.io
~~~

Read the manifest line by line:

- The ServiceAccount lives in the lab namespace; automatic API token mounting is off by default.
- The Role has only **core API group `""`, resource `pods`, and verbs `get/list`**.
- The RoleBinding references one **specific** ServiceAccount, not `system:authenticated` or all ServiceAccounts.
- No `secrets`, `pods/log`, `pods/exec`, `deployments`, `roles`, `serviceaccounts/token`, `"*"`, or ClusterRoleBinding rules exist.

~~~bash
kubectl apply -f rbac-policy-lab.yaml
kubectl -n rbac-least-priv-lab get serviceaccounts,roles,rolebindings
kubectl -n rbac-least-priv-lab get role only-read-pods -o yaml
kubectl -n rbac-least-priv-lab get rolebinding \
  pod-metadata-reader-to-only-read-pods -o yaml
~~~

### 13.4. Pod not needing the Kubernetes API: do not auto-mount token

Save `no-api.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-api-token
  namespace: rbac-least-priv-lab
spec:
  serviceAccountName: pod-metadata-reader
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl apply -f no-api.yaml
kubectl -n rbac-least-priv-lab wait \
  --for=condition=Ready pod/no-api-token --timeout=180s
kubectl -n rbac-least-priv-lab exec no-api-token -- \
  sh -c 'if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then echo "unexpected automatic token"; else echo "automatic token absent"; fi'
~~~

Expected `automatic token absent`. If admission/sidecars inject another credential source or cluster policy differs, inspect PodSpec volumes and consult the platform team. **Do not equate not mounting a token with the ServiceAccount lacking RBAC grants**: the grant still exists; only the credential was not auto-placed in this container.

### 13.5. Real test client using projected token without printing token

To test RBAC from the ServiceAccount itself, create a Pod running a small Python script that only sends **GET** requests to the Kubernetes API and only prints **HTTP status codes**. This is a **read-only** check that creates/deletes no resources and prints no response bodies. The script reads the token from the file **into process memory**, never passing the token as a shell argument, command-line option, or log.

Save `rbac-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rbac-client
  namespace: rbac-least-priv-lab
spec:
  restartPolicy: Never
  serviceAccountName: pod-metadata-reader
  # This Pod ACTUALLY needs the Kubernetes API, so it overrides the SA default.
  automountServiceAccountToken: true
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: docker.io/library/python:3.12-alpine
      imagePullPolicy: IfNotPresent
      command: ["python", "-c"]
      args:
        - |
          import ssl
          import sys
          import urllib.error
          import urllib.request

          root = "/var/run/secrets/kubernetes.io/serviceaccount"
          with open(root + "/token", encoding="utf-8") as stream:
              token = stream.read().strip()
          with open(root + "/namespace", encoding="utf-8") as stream:
              namespace = stream.read().strip()
          tls = ssl.create_default_context(cafile=root + "/ca.crt")
          base = "https://kubernetes.default.svc"
          # Do not pick up HTTP(S)_PROXY from environment for API tokens.
          opener = urllib.request.build_opener(
              urllib.request.ProxyHandler({}),
              urllib.request.HTTPSHandler(context=tls),
          )

          def status(path):
              request = urllib.request.Request(
                  base + path,
                  headers={"Authorization": "Bearer " + token},
                  method="GET",
              )
              try:
                  with opener.open(request, timeout=8) as response:
                      return response.status
              except urllib.error.HTTPError as err:
                  return err.code

          tests = [
              ("/api/v1/namespaces/" + namespace + "/pods", 200),
              ("/api/v1/namespaces/" + namespace + "/secrets", 403),
              ("/api/v1/nodes", 403),
          ]
          passed = True
          for path, expected in tests:
              actual = status(path)
              print("GET", path, "-> HTTP", actual,
                    "(expected", expected, ")")
              if actual != expected:
                  passed = False
          sys.exit(0 if passed else 1)
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Why not print the token?** A bearer token can be reused by anyone who obtains it. The script prints only paths and HTTP codes of the three requests and never reads/prints response bodies. In an appropriate image/Pod runtime, TLS verifies the certificate using `ca.crt` projected by Kubernetes. The HTTP client also disables environment proxy usage so the bearer token is never accidentally sent through a proxy. The script never bypasses TLS or disables certificate verification.

**Why set `automountServiceAccountToken: true`?** The ServiceAccount disables auto-mounting by default in the lab, yet **Pod `rbac-client` needs the API**, so it overrides it in PodSpec. This is an intentional credential usage example; it still grants no extra API permissions beyond the existing RoleBinding.

**Environment note:** the Python image may be blocked by policy or too heavy for a tiny node; in enterprise environments use an approved mirrored image pinned by digest. Clusters with proxies/NetworkPolicies blocking access to `kubernetes.default.svc` may report connection/TLS errors, not RBAC denials. If the host does not support auto-injected ServiceAccount root CA/namespace per configuration, verify admission/projected volumes first; do not open networks or disable TLS just to make the lab run.

### 13.6. Apply the test Pod and view results

~~~bash
kubectl apply -f rbac-client.yaml
kubectl -n rbac-least-priv-lab get pod rbac-client -w
~~~

The test Pod calls the API and reaches **Completed** if all three statuses match; with `restartPolicy: Never`, it does not loop indefinitely. Stop `get -w` with Ctrl+C once the Pod completes. View logs:

~~~bash
kubectl -n rbac-least-priv-lab logs pod/rbac-client
kubectl -n rbac-least-priv-lab describe pod rbac-client
~~~

Expected **if no grants outside the lab apply**:

~~~text
GET /api/v1/namespaces/rbac-least-priv-lab/pods -> HTTP 200 (expected 200)
GET /api/v1/namespaces/rbac-least-priv-lab/secrets -> HTTP 403 (expected 403)
GET /api/v1/nodes -> HTTP 403 (expected 403)
~~~

- `200` for Pods: ServiceAccount token authenticated, RBAC allows `list pods`.
- `403` for Secrets: token is valid yet Role lacks `list secrets` permission.
- `403` for Nodes: namespaced Role does not grant cluster-scoped `list nodes`.

If all three return `401`, check token projection, issuer/audience, and `kube-apiserver` authentication. If they return timeout/TLS errors, check network/CA paths. If Secrets or Nodes return `200` unexpectedly, **stop the lab and inspect all ClusterRoleBindings/groups/authorizers**: another permission source exists outside the lab Role. Never treat an unexpected result as "no problem" just because your own Role has few verbs.

### 13.7. Optional: test with impersonation when already authorized

An administrator permitted to use impersonation can check the same identity **without manually creating tokens**:

~~~bash
# Use ONLY if the caller is approved with impersonate permission.
kubectl auth can-i list pods -n rbac-least-priv-lab \
  --as=system:serviceaccount:rbac-least-priv-lab:pod-metadata-reader

kubectl auth can-i list secrets -n rbac-least-priv-lab \
  --as=system:serviceaccount:rbac-least-priv-lab:pod-metadata-reader
~~~

Expected `yes` then `no` in a clean lab environment. Users lacking impersonation permission will hit Forbidden at the impersonate step itself. That is proper protection; **you do not need to request impersonate permission to finish the lab** because Section 13.5 tests from inside the Pod.

### 13.8. Extending requirements without wildcards

Suppose the dashboard later needs to **read logs of a Pod**: do not modify the existing Role to `resources: ["*"]`. Assess log sensitivity; if the owner approves, create a separate Role and appropriate Binding:

~~~yaml
# SUPPLEMENTARY POLICY EXAMPLE, not granted to the lab by default.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: optional-pod-log-reader
  namespace: rbac-least-priv-lab
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Only once log reading is approved, create a dedicated RoleBinding for the identity needing read access. Keeping them separate helps audits trace **log permissions to a distinct purpose**, rather than letting Pod observation permissions creep upward permanently.

### 13.9. Clean up the lab namespace

~~~bash
kubectl -n rbac-least-priv-lab get pods,serviceaccounts,roles,rolebindings
kubectl delete namespace rbac-least-priv-lab
~~~

**Only delete if you created the namespace for this lesson and it holds no one else's data/workloads.** Deleting the namespace removes all namespaced objects inside it; it leaves ClusterRoles/ClusterRoleBindings untouched because the lab created none. A leaked token requires a revocation/expiry/audit process and must never be considered completely revoked just because the Pod or namespace disappeared.

## 14. Troubleshooting: identifying missing permissions vs. overly broad permissions

A `Forbidden` message is a cue to read the exact **verb, resource, API group, subresource, namespace, and user**. Never open `verbs: ["*"]` to "test quickly" in production.

### 14.1. Start from the API server message

Example:

~~~text
Error from server (Forbidden): pods is forbidden:
User "system:serviceaccount:payments:metrics-reader"
cannot list resource "pods" in API group ""
in the namespace "payments"
~~~

Break down:

| Fact | Value | Next question |
| --- | --- | --- |
| User | `system:serviceaccount:payments:metrics-reader` | Is the Pod using the right ServiceAccount? |
| Verb | `list` | Does the app truly need `list` or just `get` on one Pod? |
| Resource | `pods` | Was `pods/log` or `deployments` confused? |
| API group | `""` | Does the Role write `[""]` for core group? |
| Namespace | `payments` | Is the RoleBinding in the right namespace? |
| Result | Forbidden | Authn succeeded; check authorization grants |

If the error is `Unauthorized`, first check token/certificate/issuer/audience/expiry or kubeconfig; RBAC cannot turn invalid credentials into an authenticated identity.

### 14.2. Cause table

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| `kubectl get pods` Forbidden | Missing `list pods` in matching namespace | Check current user/groups, Role/Binding, namespace |
| `get pod x` works yet `get pods` fails | Has `get` without `list` | Grant `list` if aggregation is truly needed; do not open `*` |
| `get pods` works yet `logs` Forbidden | Missing `get pods/log` | Review log data; create a separate rule if approved |
| `kubectl exec` Forbidden | Missing `pods/exec` per transport verb | Check actual API verb; grant time-bound debug if needed |
| `kubectl rollout`/`scale` fails | Missing required `deployments`/`deployments/scale` verbs | Use the dedicated subresource if workflow only scales |
| `RoleBinding` exists yet caller still Forbidden | Wrong subject namespace/name, wrong `roleRef`, role missing | Compare real identity, subject, `roleRef`, rules |
| ClusterRole + RoleBinding does not grant `list nodes` | Node is cluster-scoped | If truly needed, use an approved ClusterRoleBinding |
| `roleRef cannot be changed` | `roleRef` is immutable | Replace Binding via approved create/delete workflow |
| Cannot create/edit Role with new rules | Escalation protection checking role manager's permissions | Apply via platform owner; do not grant yourself `escalate` |
| Cannot create RoleBinding to strong role | Bind protection or missing binding creation permission | Review real permissions; `bind` only for approved principals |
| `--as=...` Forbidden | Caller lacks impersonate permission | Do not request broad impersonate to test; use in-Pod lab |
| SA has narrow Role yet `get secrets` still succeeds | Another ClusterRoleBinding/group grant or other authorizer | Inventory effective permissions and revoke broad grant |
| User can read new CRD without Binding change | Wildcard role or aggregation auto-expanded | Check API group/resource wildcards and aggregation labels |
| `can-i --list` does not explain all access | Authorization webhook/admission/indirect capability | Combine audit, effective tests, and API chain review |
| `get secrets` denied yet actor reads Secret via Pod | Actor can create/patch Pods/workloads and mount Secrets | Review indirect privilege, namespace/admission boundaries |
| App Pod calling K8s API gets 401 | Missing projected token, wrong audience, or expired | Check ServiceAccount projection/refresh/authn; do not rush to grant RBAC |
| Pod has token yet app does not need K8s API | Unnecessary auto-mounted token | Set `automountServiceAccountToken: false` and narrow permissions |
| CI/CD apply keeps restoring old Role | GitOps/Helm/operator owns RBAC | Edit source-of-truth; check reconcile/rollback |
| Former employee still has access | Group/Token/Binding not revoked, credentials still valid | IAM offboarding, mappings, RoleBindings, token revocation, and audit |
| Group `system:authenticated` bound broadly | RoleBinding/ClusterRoleBinding targeting default group | Narrow subject to real identities and inspect blast radius |

### 14.3. Namespace investigation template

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i list pods -n <NAMESPACE>
kubectl auth can-i get secrets -n <NAMESPACE>
kubectl -n <NAMESPACE> get roles,rolebindings
kubectl -n <NAMESPACE> get serviceaccounts
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

`get events` can help when workload creation is rejected by admission/quota; RBAC denials for a caller are more likely recorded in audit logs than Kubernetes Events. Do not assume "no Event" means "no authorization error".

### 14.4. Inspect ClusterRoleBindings with owner; do not delete arbitrarily

If `can-i` reports **more permissions than the lab Role**:

1. Find ClusterRoleBindings attached directly to the username/ServiceAccount or the identity's groups.
2. Find RoleBindings in the same namespace and broad subject groups.
3. If a binding points to a ClusterRole, read live rules and `aggregationRule` if present.
4. Check non-RBAC authorizer modes and provider-managed grants if the cluster uses them.
5. Produce a permission provenance report: **permission X comes from Binding Y / Role Z**, its owner, and justification.
6. Propose revocation/scoping after assessing workload impact; never delete system resources randomly.

### 14.5. Do not treat every `403` as RBAC

Some `403`s come from admission webhooks, API proxies, cloud IAM, or other application endpoints. Rely on the **URL called and full error message**:

- `Forbidden: User "..." cannot ... resource ...`: typically from authorization.
- `admission webhook ... denied the request`: admission policy after authorization.
- `AccessDenied` from object storage: cloud IAM, not Kubernetes RBAC.
- HTTP 403 from an API behind Ingress: application/Gateway auth, not `kube-apiserver`.

Do not handle application errors by granting `cluster-admin` to a ServiceAccount: that introduces new risk without fixing the root cause.

## 15. Case Study 1 — Dashboard granted wildcard later reads a CRD containing credentials

**Context:** A team developing a dashboard initially only read Pods. To avoid updating Roles on every release, they created a ClusterRole:

~~~yaml
# RISKY CONFIGURATION, DO NOT APPLY.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: dashboard-unrestricted-reader
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["get", "list", "watch"]
~~~

This ClusterRole was bound cluster-wide. Later, the platform added CRD `DatabaseConnection` in API group `database.example.io`. The custom resource held a connection URL and a sensitive configuration field. Because of the wildcard, the dashboard ServiceAccount automatically gained read access to the CRD **without the RBAC manifest ever being edited**.

### Assessment

The mistake lay in assuming "read permissions are safe" and "wildcards only cover existing resources". If a CRD stores sensitive data, `get`/`list` permissions suffice to leak it.

Alternative design:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: dashboard-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

If the dashboard serves only `team-a`, use a **RoleBinding in `team-a`** pointing to this ClusterRole instead of a ClusterRoleBinding. If multi-namespace access is needed, grant it per approved namespace or design a platform read-only audit identity with explicit scope.

**Lesson:** wildcards on read roles create **future privilege creep**; review whenever the API/CRD ecosystem changes.

## 16. Case Study 2 — Deployment permission mistaken for "cannot read Secrets"

**Context:** A developer lacked `get secrets` yet was permitted `create deployments` and `create pods` in the same namespace as a database-operating ServiceAccount. The team believed Secrets were safe because `kubectl get secrets` by the developer returned Forbidden.

### Risk path

Permission to create Pods or edit Pod templates can result in a Pod created with Secret mounts or using a high-privilege ServiceAccount if admission does not restrict it. The developer can interact with the created Pod through paths permitted by other permissions or cause the workload to actively transmit data to an external destination.

**You do not need to attempt retrieving real Secrets** to confirm the risk model; RBAC/Pod security principles show that lacking `get secrets` is not a complete boundary if the same identity holds workload-creation permissions.

### Appropriate design

- Place sensitive Secrets/ServiceAccounts in namespaces/trust boundaries not shared with untrusted workload creators.
- Restrict deployment permissions in production namespaces to reviewed, owned CI/CD identities.
- Use admission policies to enforce allowed ServiceAccounts, Secret mounts, and image/privilege constraints as required.
- Use short-lived tokens, Workload Identity, and minimal RBAC for runtime ServiceAccounts.
- Review deployment permissions alongside `pods/exec`, `serviceaccounts/token`, and mutating webhook edit rights.

**Lesson:** least privilege must assess **indirect permissions**, not just the question "do they have `get secrets`?".

## 17. Case Study 3 — A RoleBinding grants exact permissions, yet `kubectl auth can-i` returns extra permissions

**Context:** A Role for `list pods` in namespace `reports` was bound to ServiceAccount `reports-observer`. A reviewer wrote a negative test `can-i list secrets --as=...` and saw `yes`.

The team initially suspected the new Role was wrong, yet the Role only contained:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
~~~

### Investigation

When auditing ClusterRoleBindings, the platform team found an old ClusterRoleBinding granting broad permissions to the `system:serviceaccounts` group. Once authenticated, the ServiceAccount belonged to that group and inherited permissions from the out-of-namespace Binding. The new Role did not cause `list secrets`, yet **had no way to deny** permissions from the old Binding.

### Lesson

- The **union** of all allow grants determines permissions.
- When testing with `--as`, ensure matching groups and valid impersonate permissions are handled properly; in complex cases, use an in-Pod test with the ServiceAccount's own credentials as in the lab.
- Revoke permissions at the exact **broad grant source** with its owner, rather than modifying the narrow Role into something else.
- Periodically review permissions, especially when system groups/IdP memberships or aggregated roles change.

## 18. Case Study 4 — Developer allowed to edit Roles is blocked by escalation protection

**Context:** A user had permission to create RoleBindings and update Roles in a lab namespace. They tried adding a `get secrets` rule to a Role, yet the API server rejected it because the caller lacked those permissions.

### Analysis

Kubernetes includes mechanisms preventing someone from granting themselves stronger permissions than they hold via creating/modifying Roles or Bindings, unless holding special grants like `escalate`/`bind`. This is proper protective behavior.

**Proper handling:**

1. Verify whether `get secrets` is genuinely needed; many apps only need mounted Secrets, not API list/get.
2. If needed, have the security/platform owner review object/verb scope and choose an appropriate Role or `resourceNames` if possible.
3. Evaluate who has Role/Binding editing rights and other workload creation rights, not just direct rules.
4. Never grant wildcard `escalate` or `bind` just to bypass the error.

**Lesson:** an `attempting to grant RBAC permissions not currently held` error does not mean Kubernetes "is broken". It usually signals **exceeding granting authority** and requires approval from someone authorized.

## 19. Case Study 5 — CI/CD only needs to update an image yet receives permission to edit all Secrets

**Context:** A deployment pipeline only needed to update `spec.template.spec.containers[].image` on Deployment `orders-api`. The granted Role was:

~~~yaml
# ANTI-PATTERN — should not be granted to a single-purpose pipeline.
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["create", "update", "patch", "delete"]
~~~

With wildcards, the pipeline could modify/delete many other namespaced resources, affecting Secrets/ConfigMaps/ServiceAccounts/NetworkPolicies and custom resources. Even with only `patch deployments`, **RBAC does not restrict patching solely to the image field**.

### Alternative design

If the pipeline only modifies an existing Deployment via the patch API:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: patch-orders-deployment
  namespace: orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch"]
~~~

**Limitation of this pattern:** someone with `patch` on Deployment `orders-api` can still patch **many fields** of the Deployment, not just the image. If policy requires "only update image X", you need **admission policies, CI signing/provenance, field restrictions in the release workflow**, or dedicated GitOps patch reviews.

Additional guardrails:

- Use a dedicated pipeline identity, short-lived tokens, and release approvals.
- Never run pipelines with a runtime ServiceAccount holding data-read permissions.
- Enforce allowed images, ServiceAccount names, and volumes via admission.
- Audit release diffs and periodically review per-workload permissions.

**Lesson:** least privilege in RBAC restricts resource/verb/name, **not individual fields modified inside an object**.

## 20. Runbook for implementing and maintaining least-privilege RBAC

### Step 1 — Identify the actor and trust boundary

Is the caller a human user via IdP, a Pod's ServiceAccount, a deploy pipeline, a controller/operator, or a node? Verify the real identity via authentication/`whoami`, not context names. Identify namespaces, app groups, data, privileged ServiceAccounts, and involved controllers.

### Step 2 — Gather API needs from real workflows

Read feature requirements and API calls via approved tests/audits. Map actor → verb → API group → resource/subresource → namespace/object name. Distinguish `get` one object from `list/watch`, `pods` from `pods/log`, `deployments` from `deployments/scale`. Never start with `verbs: ["*"]`.

### Step 3 — Choose the narrowest scope

If the actor only needs resources in namespace `orders`, create `Role` + `RoleBinding` in `orders`. If multiple namespaces share rules, you can use a `ClusterRole` template **bound via RoleBindings** in approved namespaces. Only use ClusterRoleBinding when permissions are **truly needed at cluster scope** and reviewed.

### Step 4 — Separate permissions by action and sensitivity

Keep read-only metadata, logs, exec/debug, deployment mutations, secret reads, identity/token management, and cluster guardrails as independent groupings. Do not give a dashboard CI/CD permissions; do not give an app runtime permission to alter RoleBindings.

### Step 5 — Remove wildcards and inspect subresources

Review every `apiGroups`, `resources`, and `verbs`. Especially avoid `["*"]` on axes that can auto-expand with new CRDs. Specify `resourceNames` when objects have fixed names and the API verb can be safely constrained. Inspect `nonResourceURLs` separately if present.

### Step 6 — Evaluate indirect escalation

Check whether the actor has:

~~~text
get/list/watch secrets
create/patch pods or deployments/jobs
pods/exec, pods/attach, pods/portforward
pods/ephemeralcontainers
serviceaccounts/token
create/update roles, rolebindings, clusterroles, clusterrolebindings
bind, escalate, impersonate
modify admission/CRD/namespace security labels
~~~

Do not treat the absence of `get secrets` as sufficient if the actor can create Pods mounting Secrets or use a high-privilege ServiceAccount.

### Step 7 — Review all grants and groups

Inspect all RoleBindings/ClusterRoleBindings applying directly and via groups. Check `system:authenticated`, `system:serviceaccounts`, IdP groups, aggregated roles, and default role updates. If the cluster uses authorization webhooks/managed IAM, verify related grant sources too.

### Step 8 — Create manifests with clear owners and GitOps sources

Each Role/Binding needs a clear functional name, right scope, owner, review, justification, and test cases. Store under GitOps with code review, avoiding unintended direct patches that controllers later revert.

### Step 9 — Test both allowed and forbidden actions

Positive test: required feature operations succeed. Negative test: Secrets, exec, mutations, cluster nodes, token minting, and role management must be denied if unneeded. If using impersonation, hold valid permission and match groups; otherwise use a test Pod with the ServiceAccount's own credentials following the **never print tokens** lab pattern.

### Step 10 — Roll out by namespace/canary

Deploy changes in staging/canary, monitor Forbidden/error rates, controller readiness, audit logs, and application SLOs. When **narrowing an old grant**, check consumers and impact on controllers/operators using that ServiceAccount. Never delete all ClusterRoleBindings as a rollback method.

### Step 11 — Manage special privileges with expiration

Debug/impersonate/bind/escalate/admin privileges require approvals, sessions/audits, and expiration via external IAM/workflows. RBAC objects have no standard TTL field; if using automation to revoke, verify the automation actually ran.

### Step 12 — Periodically assess drift

Schedule reviews upon new CRDs, add-on upgrades, team permission changes, departures, unused ServiceAccounts, stale RoleBindings, default/aggregated ClusterRole updates, or cluster upgrades. Few lines of permissions today can become broader six months later if wildcards/aggregation went unchecked.

### 20.1. Observable metrics

| Signal | Question |
| --- | --- |
| Count of Role/ClusterRole rules with `*` | How many grants can expand automatically over time? |
| Count of ClusterRoleBindings to broad groups | Are there unnecessary cluster-wide permissions? |
| `get/list secrets` permissions by actor | Who can read sensitive resources? |
| `create/patch pods/deployments` permissions | Who can run workloads under strong SAs? |
| `bind/escalate/impersonate` permissions | Who can grant or assume identities? |
| Unowned RoleBindings | Are grants lingering after projects/offboarding? |
| Workload API 403 rate | Is a needed permission missing, or is the client using the wrong identity? |
| Audits of Role/Binding modifications | Who just altered a permission boundary? |
| Token/ServiceAccount usage | Which workloads still carry API tokens without calling the API? |
| Workload admission denials | Are actors trying to create Pods violating security policies? |

Do not judge "good RBAC" simply by the absence of `403`s. An over-permissioned cluster can have nearly **zero Forbidden errors** because everything is permitted — that is not proof of least privilege.

## 21. Self-check questions

**1. Does Kubernetes RBAC have a `deny` rule to override another RoleBinding?**  
No. RBAC provides additive allow permissions; to revoke, modify the corresponding grant source.

**2. How does a `Role` differ from a `ClusterRole`?**  
A Role is namespaced and holds rules used in a namespace; a ClusterRole is cluster-scoped and can target cluster resources or be reused via RoleBindings in a namespace.

**3. Does a ClusterRole bound by a RoleBinding in `team-a` grant `list Pods` in all namespaces?**  
No. For namespaced resources, permissions apply only within the RoleBinding's namespace `team-a`.

**4. What is the effect of using a ClusterRoleBinding for a group to read Pods?**  
If the ClusterRole grants `list pods`, the group has matching access across all namespaces (subject to other restrictions in the authorization chain).

**5. Does `apiGroups: [""]` mean all API groups?**  
No. `""` is the core API group; wildcard `"*"` means all API groups.

**6. Why is `verbs: ["*"]` dangerous?**  
It can cover update/patch/delete/create and sensitive verbs on selected resources, not just reads.

**7. Is a Role with `apiGroups:["*"], resources:["*"], verbs:["get","list"]` safe because it is read-only?**  
Not by default. It can read Secrets, logs/custom resources, and CRDs added later.

**8. Does `get pods` automatically grant `get pods/log`?**  
No. The `pods/log` subresource is a separate permission.

**9. Why is `pods/exec` sensitive?**  
It can execute commands inside containers, impact runtime, and read mounted credentials/data per process permissions.

**10. Can `create pods` pose a Secret-reading risk even without `get secrets`?**  
Yes. A Pod creator can configure a Pod to mount a Secret in the same namespace under the Kubernetes model, barring additional guardrails.

**11. Can a caller create a Pod running with a stronger ServiceAccount than themselves?**  
Possibly, if they have workload creation/editing rights and no admission/policy restricts ServiceAccount usage; requires a dedicated threat model.

**12. What must be noted about `serviceaccounts/token`?**  
The `create` verb on this subresource can issue a TokenRequest to obtain credentials for a ServiceAccount, which is very sensitive.

**13. Are `bind` and `escalate` the same as `create rolebindings`?**  
No. They are special privileges related to bypassing escalation/binding checks and must be evaluated separately.

**14. What can broadly granted `impersonate` lead to?**  
Callers can request execution under another identity, opening escalation paths if impersonating privileged users/groups.

**15. Is a RoleBinding listing only ServiceAccount name without namespace always right?**  
A ServiceAccount subject requires the exact namespace; entering the wrong namespace can target the wrong SA or fail to match the intended identity.

**16. Can `resourceNames` restrict all `create` operations by object name?**  
No. `create` and `deletecollection` are not restricted by `resourceNames` as a standard name barrier.

**17. What must be noted when combining `list/watch` with `resourceNames`?**  
The request must carry a matching `metadata.name` field selector; otherwise RBAC may deny it.

**18. Which ConfigMap can a Role with `get configmaps` and `resourceNames:["app-settings"]` read?**  
Only `app-settings` if the API request matches and no other grants exist; it does not allow listing the whole namespace.

**19. Does the default `view` ClusterRole always keep the exact same permissions after installing a new CRD?**  
No. Aggregated ClusterRoles can receive new rules from roles carrying aggregation labels.

**20. Why should you not manually edit `rules[]` of a ClusterRole with `aggregationRule`?**  
The controller can manage/overwrite effective rules; edit the exact aggregate sources/labels with their owner.

**21. Does `kubectl auth can-i --list` prove all privilege escalation paths are blocked?**  
No. It does not adequately capture indirect capabilities like Pod creation, admission policies, or other authorizers.

**22. Does `kubectl auth whoami` show the user name in kubeconfig or the identity received by the API server?**  
Per the SelfSubjectReview API when supported, it shows the identity authenticated by the API server; local aliases in kubeconfig do not have to match.

**23. Can `403 Forbidden` be treated as a reason to automatically add `verbs:["*"]`?**  
No. Identify the verb/resource/subresource/API group and real identity, then grant only the required permission after review.

**24. Does RBAC restrict someone to changing only the image field of a Deployment?**  
Not at standard field level. `patch deployments` can edit other fields; admission/release workflow restrictions are needed.

**25. In security terms, do `get secrets` and `get pods` have the same sensitivity?**  
No. Secret data usually holds credentials; however, Pod specs/logs can still contain sensitive info and require review.

**26. Are creating a ServiceAccount and a Role enough to grant permissions?**  
Not yet. A matching RoleBinding/ClusterRoleBinding pointing to the Role/ClusterRole and subject is required.

**27. Why disable `automountServiceAccountToken` when an app does not call the Kubernetes API?**  
To avoid unnecessarily placing bearer credentials in containers, shrinking blast radius if the app is compromised.

**28. A RoleBinding was deleted yet the SA still gets `can-i list secrets=yes`: why might that happen?**  
Another grant source exists, such as a ClusterRoleBinding to the SA or default/IdP groups, or another authorizer.

**29. Why does changing a RoleBinding's `roleRef` require a plan?**  
`roleRef` is immutable; the Binding normally must be replaced via create/delete through an approved workflow.

**30. Does RBAC grant database access via cloud IAM or HTTP business endpoint permissions?**  
No. Those belong to cloud IAM/application authorization, which are separate layers.

**31. Should group `system:authenticated` be used for reading namespace Secrets?**  
No. It can encompass all authenticated identities and leak credentials.

**32. When `can-i` returns `no` for a Pod SA, should you immediately delete the Pod and retry?**  
Not by default. Check RBAC bindings/identity/token/audience; Pod recreation will not fix a wrong authorization rule.

## 22. End-of-lesson checklist and references

| Review question | Desired outcome |
| --- | --- |
| Which identity actually calls the API? | Verified username/groups/ServiceAccount |
| Does the workload need a Kubernetes API token? | If not, automount false |
| Where do permissions come from? | Role/ClusterRole + binding + all other grants |
| Which namespace? | RoleBinding in the exact data namespace |
| Are cluster-wide permissions needed? | ClusterRoleBinding only for genuinely required functions |
| Are API groups explicit? | List groups explicitly; use `""` for core |
| Are resources/subresources specific? | Do not default to `resources:["*"]` |
| Are verbs minimal? | Do not default to `verbs:["*"]` |
| Is `resourceNames` used where appropriate? | Only with supported verbs/rules |
| Any implicit wildcards after upgrades/CRDs? | Audit roles + aggregates after cluster changes |
| Reading sensitive Secrets/logs/CRDs? | Data classification, separate permission approval |
| Creating/editing Pods or Deployments? | Assess Secret mounts and ServiceAccount indirect escalation |
| Any `pods/exec`/debug subresources? | Temporary permissions, approval/audit |
| Any `serviceaccounts/token`? | Only actors with approved TokenRequest needs |
| Any `bind/escalate/impersonate`? | Platform/security review and narrow scope |
| Any overly broad subject groups? | Avoid `system:authenticated`/`system:serviceaccounts` unless needed |
| Any duplicate or stale Roles/Bindings? | Assign owners; delete after review/impact check |
| GitOps reconciliation in place? | Edit source-of-truth so controller does not overwrite |
| Allow tests present? | Required features continue working |
| Deny tests present? | Secret/exec/mutate/cluster actions denied when unneeded |
| Related admission/network/cloud policies? | Defense-in-depth verified separately |
| Credential rotation/offboarding process? | Short-lived tokens, owners, and formal revocation |
| Permission drift alerting? | Audits after CRD/add-on installs and on schedule |

Official documentation for verifying against **your cluster's Kubernetes version, authentication/authorization modes, and add-ons**:

- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/ClusterRoles/Bindings, rules, wildcards, aggregated roles, privilege escalation prevention.
- [Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — authorization modes and API request decisions.
- [Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — identities of users/groups/ServiceAccounts.
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identities, projected tokens, and access permissions.
- [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — automount and token projection.
- [Using Authorization (kubectl auth can-i)](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — checking effective permissions and impersonation.
- [API Access Control](https://kubernetes.io/docs/concepts/security/controlling-access/) — authentication, authorization, and admission.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Pod security limits distinct from RBAC.
- [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — object field/policy constraints when RBAC is insufficient.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — network segmentation, not a replacement for Kubernetes RBAC.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — tracking API request identity, verb, and authorization outcomes.
- [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — API groups/CRDs and why wildcard roles can expand over time.

**Conclusion:** Kubernetes RBAC has no deny rules to offset overly broad permissions. Designing **least privilege** must start from **identity, verb, API group, resource/subresource, scope, and real operational needs**, then inspect **all Bindings** and **indirect escalation** paths via Pods, Secrets, ServiceAccounts, token minting, debugging, and RBAC management. `apiGroups: ["*"]`, `resources: ["*"]`, and `verbs: ["*"]` can open unintended permissions **in the future when new CRDs appear**. Prefer namespaced RoleBindings, task-separated ServiceAccounts, short-lived credentials, appropriate admission/network guardrails, allow/deny testing, and continuous auditing. When expanding permissions is necessary, **add the exact missing permission after review** instead of switching to wildcards to make errors disappear.
