# Reusing a ClusterRole via RoleBindings in Kubernetes Namespaces

## Learning Objectives

Kubernetes uses **Role-Based Access Control (RBAC)** to determine what an identity can do with API resources. A common requirement is using the same **standard permission set** for multiple application teams while maintaining namespace boundaries. Instead of duplicating many identical `Role` objects, you can define one **shared `ClusterRole`** and attach it to specific namespaces via **separate `RoleBinding` objects**.

Key point: **a `ClusterRole` does not mean permissions granted across the whole cluster.** It is a **rule set** that exists at cluster-wide scope; actual effective scope depends on the **binding type**. A `RoleBinding` referencing a ClusterRole only grants the applicable permissions on **namespaced resources within the RoleBinding's namespace**. Only a `ClusterRoleBinding` grants cluster-wide permissions per the ClusterRole's rules, including cluster-scoped resources when allowed by the rules.

This lesson belongs to the **RBAC Authorization** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. Its content connects to Pods, Deployments, Services, API resources, ServiceAccounts, scheduling, storage, workload rollouts, and operating a cluster according to **desired state, the principle of least privilege, and safe change monitoring**.

After this lesson, you will be able to:

1. Distinguish `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding` in terms of existence scope and granted permission scope.
2. Use **one ClusterRole** through **multiple RoleBindings across different namespaces**, without duplicating rule sets.
3. Explain why a RoleBinding referencing a ClusterRole **does not grant** permission to read `nodes`/`namespaces` or modify cluster-scoped resources.
4. Write `roleRef` with the right `apiGroup`/`kind`/`name` and declare `subjects` for `ServiceAccount`/`User`/`Group` in the right context.
5. Read and verify RBAC with `kubectl auth can-i`, including limits of impersonation testing and other permission sources.
6. Understand the risks of shared ClusterRoles: **changing rules affects multiple namespaces**, additive permissions, role aggregation, built-in roles, and privilege escalation.
7. Practice in lab namespaces using the built-in `view` ClusterRole: grant read permissions to each ServiceAccount and test **namespace scope** without creating a ClusterRoleBinding.
8. Diagnose `Forbidden` errors, missing subresource permissions, wrong `apiGroup`/`resource`, wrong identity or namespace, and plan RBAC changes with auditing/rollback.

## 1. The four RBAC resources and the meaning of "scope"

### 1.1. Rules, subjects, and bindings

RBAC answers an API request through these components:

- **Subject / identity:** who is sending the request? An authenticated User, Group, or ServiceAccount.
- **Rule:** `verbs` such as `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`; applied to `resources` and `apiGroups`, sometimes restricted by `resourceNames`.
- **Role / ClusterRole:** resource **containing a set of rules**; by itself it **does not assign** permissions to any person or service account.
- **RoleBinding / ClusterRoleBinding:** resource **connecting subjects to a Role or ClusterRole**, thereby determining the scope at which permissions apply.

~~~mermaid
flowchart LR
    SA["ServiceAccount<br/>apps-a/report-reader"]
    RB["RoleBinding<br/>namespace apps-a"]
    CR["ClusterRole<br/>report-observer<br/>(shared definition)"]
    PodA["Pods in apps-a"]
    RB2["RoleBinding<br/>namespace apps-b"]
    SA2["ServiceAccount<br/>apps-b/report-reader"]
    PodB["Pods in apps-b"]
    SA --> RB --> CR
    RB -.->|"grants permissions in apps-a"| PodA
    SA2 --> RB2 --> CR
    RB2 -.->|"grants permissions in apps-b"| PodB
~~~

The arrows indicate configuration/permission-granting relationships, not direct request flow from the ClusterRole to Pods.

### 1.2. Standard scope matrix

| Resource | Where does it exist? | References | Permission scope granted by binding |
|---|---|---|---|
| `Role` | **One namespace** | Referenced by a `RoleBinding` in the same namespace | That corresponding namespace. |
| `ClusterRole` | **Cluster-scoped** | Referenced by a `RoleBinding` or `ClusterRoleBinding` | Depends on **binding type**, not decided by the ClusterRole itself. |
| `RoleBinding` | **One namespace** | `Role` in the same namespace **or** `ClusterRole` | Only namespaced resources in the **RoleBinding's namespace**. |
| `ClusterRoleBinding` | **Cluster-scoped** | `ClusterRole` | Permissions per ClusterRole across the entire cluster; cluster-scoped resources are also covered if matching rules exist. |

Important point: even if a `ClusterRole` contains `get pods` and `get nodes`, binding it only via a `RoleBinding` in namespace `apps-a` can grant the subject `get pods` **in `apps-a`** yet **does not grant `get nodes` from that RoleBinding**.

**Do not** infer the converse that the subject definitely lacks `get nodes` permission: it could receive that permission from **another binding**, from another authorization mechanism, or from baseline cluster permissions. RBAC grants permissions in an **additive** manner, with no separate "deny" rule to subtract granted permissions.

### 1.3. Visualizing how a request is evaluated

~~~mermaid
flowchart TD
    R["API request<br/>subject / verb / resource / namespace"]
    Auth["Authentication<br/>identify User/Groups"]
    NZ{"Request to a<br/>namespaced resource?"}
    RB["RoleBindings in<br/>request namespace"]
    CRB["Applicable<br/>ClusterRoleBindings"]
    Rules["Match rules from<br/>Roles/ClusterRoles"]
    Allow{"Valid allow<br/>rule exists?"}
    Done["Authorized"]
    No["Not allowed by RBAC"]
    R --> Auth --> NZ
    NZ -->|"Yes"| RB --> Rules
    NZ -->|"No"| CRB --> Rules
    NZ -->|"Yes"| CRB
    Rules --> Allow
    Allow -->|"Yes"| Done
    Allow -->|"No"| No
~~~

The diagram focuses on the **RBAC authorizer**. A cluster may configure additional authorizers (e.g., Node/Webhook), and after authorization a request also passes through **admission** (when applicable). Therefore, a `Forbidden` error can come from missing RBAC or another policy layer; `auth can-i` succeeding also does not guarantee the request passes admission.

## 2. Why reuse a ClusterRole via RoleBindings?

### 2.1. The Role duplication problem

Suppose an organization has 30 application-team namespaces. Every namespace needs permission to read Pods, Services, and Deployments for observation, while **not modifying workloads or reading Secrets**.

If every namespace has a copy/pasted `Role`:

- Rules easily **drift apart**: some have `pods/log`, others omit it; some accidentally add `secrets`.
- When policy changes, many YAML files must be updated; some can be missed, creating drift.
- Auditing/evaluation is hard because 30 rule copies have different histories.

With one shared `ClusterRole`:

1. Platform/Security manages **one rule set** with owner, review, and versioning.
2. Each namespace has its own **RoleBinding** choosing **which subjects** receive that permission set.
3. Namespaces without that RoleBinding receive no permissions from the shared ClusterRole.
4. Updating the ClusterRole keeps policy logic consistent, though it also has a **large blast radius** if edited wrongly.

### 2.2. Reuse does not mean sharing all permissions

~~~text
ClusterRole: app-observer
  get/list/watch pods
  get pods/log
  get/list/watch services
  get/list/watch deployments.apps

Namespace team-a:
  RoleBinding: app-observer-for-a
  Subject: ServiceAccount team-a/reader
  Scope: team-a only

Namespace team-b:
  RoleBinding: app-observer-for-b
  Subject: ServiceAccount team-b/reader
  Scope: team-b only

Namespace team-c:
  No such RoleBinding created
  No permissions granted from ClusterRole app-observer
~~~

This combines **policy reuse** with **namespace-boundary authorization**. If a service account `team-a/reader` is added to the RoleBinding in `team-b`, it can receive permissions in `team-b` **because the RoleBinding resides in `team-b`**; the subject's identity residing in `team-a` does not automatically limit the grant scope.

### 2.3. When to use Role instead of ClusterRole?

Choose a dedicated `Role` if rules fit only one namespace or you want **each namespace to change independently**, unaffected when a central rule set changes.

Choose `ClusterRole + RoleBinding` when you need a **standardized** rule set reused across multiple namespaces, owned by platform governance with version/impact control processes.

Choose `ClusterRoleBinding` only when the subject **genuinely needs cluster-wide permissions** (such as a controller managing nodes/CRDs or viewing resources across namespaces under an approved design). Do not choose it just because the target object is a ClusterRole.

## 3. How to write a reusable ClusterRole: right API group and right verb

### 3.1. ClusterRole specifies rules, not a namespace

Example of a **ClusterRole managed by a platform admin**, serving namespace observation permissions:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: app-observer-example
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets", "statefulsets"]
    verbs: ["get", "list", "watch"]
~~~

This is an **illustrative manifest of a platform-owned policy**, **not a lab file asking app teams to create one themselves**. A ClusterRole is cluster-scoped: create it only with proper permissions and change review. The name `app-observer-example` avoids the `system:*` prefix so it is not confused with system roles.

Explanation:

- The API group for `pods`, `services`, `endpoints` is the empty string `""` (core API group).
- The API group for `deployments`, `replicasets`, `statefulsets` is `"apps"`.
- Reading Pod logs requires permission on the **`pods/log` subresource**, not necessarily just `get pods`.
- There are no `create`, `patch`, `update`, or `delete` verbs, so these rules only allow reading the explicitly named resources.
- No `secrets`, `configmaps`, `roles`, `rolebindings`, `nodes`, or `namespaces` are in the rule set.
- Do not use `resources: ["*"]`, `verbs: ["*"]`; wildcards are hard to evaluate when the API introduces new resources.

**Note:** log-reading permissions can still expose tokens, personal data, or sensitive information if the application writes them to logs. "Read-only" **does not mean** "zero security risk". If policy forbids reading logs, remove the `pods/log` rule.

### 3.2. Commonly confused verbs and subresources

| Rule/action | Permission to evaluate | Why is it easy to confuse? |
|---|---|---|
| `kubectl get pod NAME` | `get` on `pods` | Does not need `list` if only reading a specific name, per API request. |
| `kubectl get pods` | `list` on `pods` | Having `get` does not mean having `list`. |
| `kubectl get pods --watch` | `watch`, and possibly `list` depending on command/client flow | Some watch clients perform an initial `list`. |
| `kubectl logs POD` | `get` on `pods/log` | `pods/log` is a separate subresource. |
| `kubectl exec POD -- ...` | `create` on `pods/exec` (plus other verbs depending on client/protocol) | Granting exec allows executing commands inside containers, which is sensitive. |
| `kubectl port-forward POD ...` | Usually requires `create` on `pods/portforward` | Can reach unexposed internal services; requires careful consideration. |
| `kubectl scale deployment` | `update` on `deployments/scale` and other permissions depending on client | Not just `patch deployment`; affects workload/cost. |
| `kubectl rollout restart deployment` | Usually `patch` on `deployments` | A write operation that can replace Pods. |
| `kubectl get secrets` | `list` on `secrets` | Secrets hold sensitive data, separate from reading Pods. |
| `kubectl get nodes` | `get`/`list` on **cluster-scoped** `nodes` | A namespaced RoleBinding does not grant this from a ClusterRole. |

**Do not** grant `pods/exec` or `pods/portforward` just so users can inspect status. Use read-only endpoints, restricted logs, metrics, or a separately approved debugging workflow.

### 3.3. Resource names and granular restrictions

An RBAC rule can specify `resourceNames` to restrict certain verbs to named resources:

~~~yaml
# Rule excerpt, not a complete ClusterRole
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["app-public-config"]
verbs: ["get", "update"]
~~~

Notes:

- For `list`/`watch` restricted by `resourceNames`, the client usually must use an appropriate `metadata.name` field selector; listing all resources will not be allowed automatically.
- `create` cannot be directly restricted via `resourceNames` because the new object's name may not yet be finalized under admission flows.
- `resourceNames` does not restrict keys/data inside the resource; with `update`, the subject can still replace the entire contents of that resource.
- RBAC does not support arbitrary per-field/label constraints or business-logic conditions; those require another admission/policy mechanism.

For this lesson, favor small `resource + verb` rules and avoid overcomplicating basic permissions with name-restriction examples.

## 4. RoleBinding pointing to a ClusterRole: this is where scope is set

### 4.1. RoleBinding manifest in a namespace

Suppose ClusterRole `app-observer-example` has been created and verified by the platform admin. An application in namespace `team-a` has ServiceAccount `report-reader`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-observe
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: app-observer-example
~~~

Key fields:

| Field | Meaning | Common mistake |
|---|---|---|
| `metadata.namespace` | **Namespace where permissions are granted** | Thinking the subject's namespace decides where permissions apply. |
| `subjects[].kind` | `ServiceAccount`, `User`, or `Group` | Mixing up identity kinds, especially User vs. ServiceAccount. |
| `subjects[].name` | Exact identity name of that kind | Typo in SA name makes the binding valid yet unattached to the intended subject. |
| `subjects[].namespace` | For ServiceAccount: namespace holding the **subject** | Omitting or mistaking the SA's namespace across multiple namespaces. |
| `roleRef.apiGroup` | Always `rbac.authorization.k8s.io` in standard bindings | Wrong `apiGroup` fails validation. |
| `roleRef.kind` | `ClusterRole` in this example | Setting `Role` looks for a Role in the same namespace, not a ClusterRole. |
| `roleRef.name` | Name of the referenced ClusterRole | Wrong name or missing object prevents rules from applying to the subject as expected. |

### 4.2. Same ClusterRole, adding a RoleBinding in another namespace

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-observe
  namespace: team-b
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-b
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: app-observer-example
~~~

**Reusability:** two RoleBindings can share the same name in two namespaces without **conflicting**, because RoleBinding is a namespaced resource. They reference **the exact same cluster-scoped ClusterRole**, yet grant permissions to **two different subjects** in **two different namespaces**.

### 4.3. Comparison with ClusterRoleBinding

~~~yaml
# WARNING — illustrative object NOT to be used in the lab
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: risky-global-observer-example
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: app-observer-example
~~~

This manifest can grant observation permissions per the ClusterRole **across the entire cluster** to ServiceAccount `team-a/report-reader`, rather than only in namespace `team-a`. **Do not apply it** just to "reuse" policy.

Even if a ClusterRole contains only namespaced resources, a ClusterRoleBinding still grants permissions on those resources **in every namespace**, exceeding intended boundaries.

### 4.4. Permissions on cluster-scoped resources

Suppose a ClusterRole also includes:

~~~yaml
# Excerpt for explanation, not a recommended policy
- apiGroups: [""]
  resources: ["nodes", "namespaces", "persistentvolumes"]
  verbs: ["get", "list"]
~~~

When these cluster-scoped rules sit inside a ClusterRole:

- A `RoleBinding` in `team-a` **grants no permission** to view `nodes`/`namespaces`/`persistentvolumes` from those rules.
- A `ClusterRoleBinding` can grant those permissions cluster-wide, per the rules and bound identities.
- `nonResourceURLs` such as `/healthz` are also cluster-wide scope via ClusterRoleBinding, not converted to namespaced permissions by a RoleBinding.

This is why to enforce a policy of "can only view Pods in the namespace", you must **verify the binding type**, not just check the ClusterRole name.

## 5. RoleBinding namespace differs from subject namespace

### 5.1. Normal case: subject and binding in the same namespace

If ServiceAccount `team-a/report-reader` is bound via a RoleBinding in `team-a`, it receives rule permissions on namespaced resources **within `team-a`**. That is the common configuration because it is simple, matches ownership boundaries, and is easy to audit.

### 5.2. Cross-namespace ServiceAccount subject is still valid

A RoleBinding in `team-b` **can** reference a ServiceAccount in `team-a`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: external-reader
  namespace: team-b
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: app-observer-example
~~~

In that case, identity `system:serviceaccount:team-a:report-reader` is granted permissions by this RoleBinding **in `team-b`**, not in `team-a`. It does not need to be recreated in `team-b` to become a subject.

**This is a technical capability, not a default recommendation.** Cross-namespace bindings make permissions harder to track and can blur team boundaries. Require approval from the target `team-b` namespace owner, document justification, expiration, and audit it.

### 5.3. Do not confuse ServiceAccount with User or Group

~~~yaml
# Illustrative subject forms; do not combine all of them into production bindings arbitrarily.
subjects:
  - kind: ServiceAccount
    name: deploy-bot
    namespace: team-a
  - kind: User
    name: alice@example.test
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: app-observers
    apiGroup: rbac.authorization.k8s.io
~~~

- `ServiceAccount` is a Kubernetes-managed identity within a namespace, commonly formatted as `system:serviceaccount:<namespace>:<name>` when authenticated.
- `User` and `Group` names are determined by the authentication system/identity provider; Kubernetes RBAC **does not create** a user just because you wrote their name in a binding.
- For `User`/`Group`, use `apiGroup: rbac.authorization.k8s.io`; for `ServiceAccount`, specify `namespace` and SA name. Always specify the SA namespace explicitly to avoid misinterpretation.
- Special group `system:serviceaccounts` covers many ServiceAccounts; `system:serviceaccounts:<namespace>` scopes to identities of that namespace. Binding overly broad groups can grant permissions to newly created unreviewed workloads.

Do not use cluster-wide `system:authenticated` or `system:serviceaccounts` subjects just "so everyone can view", unless that is genuinely a thoroughly vetted policy decision.

### 5.4. ServiceAccount is an identity, not a credential to share

You do not need to extract a ServiceAccount's secret token and send it to a tester to verify RBAC. Permission assignment is expressed by RoleBindings; credentials must remain protected.

If a Pod does not need Kubernetes API access, configure:

~~~yaml
spec:
  serviceAccountName: report-reader
  automountServiceAccountToken: false
~~~

This avoids auto-mounting a token into the Pod, though it also means the workload cannot use an in-cluster API client relying on a mounted token by default. When a workload needs the API, design ServiceAccount/TokenRequest/mount/rotation for real needs and **never record tokens in logs or lab docs**.

A Pod receives the identity corresponding to its `serviceAccountName` for requests authenticated with that SA's token; it **does not** receive permissions just because the Pod shares a name or label with a RoleBinding.

## 6. Multiple RoleBindings and the additive permissions principle

### 6.1. RBAC allows if at least one matching rule exists

An identity can simultaneously be bound to:

~~~text
ServiceAccount team-a/report-reader
  RoleBinding 1 -> ClusterRole app-observer-example  (read pods/deployments)
  RoleBinding 2 -> Role config-editor               (update a configmap)
  RoleBinding 3 -> ClusterRole team-maintainer       (patch deployments)
~~~

Effective permissions are the **union of rules granted** across matching RoleBindings/ClusterRoleBindings. A read-only RoleBinding **cannot negate** write permissions granted by another binding. RBAC has no `deny` rule to "subtract permissions".

Therefore, if `kubectl auth can-i delete pods` returns `yes` even though the `view` RoleBinding lacks delete permission, look for **another binding** (or another authorizer) rather than concluding RBAC ignored the `view` RoleBinding.

### 6.2. An identity can receive permissions through multiple groups

A User can belong to groups supplied by an identity provider; a ServiceAccount belongs to appropriate system groups. A RoleBinding targeting a Group instead of a User name can grant permissions to **every member of the group**, and changing membership in the identity provider changes permissions without editing RBAC YAML.

Audit questions should include:

- Is the subject a User, Group, or ServiceAccount?
- If a Group, where is membership managed?
- Are there matching RoleBindings in other namespaces or cluster-wide ClusterRoleBindings?
- Are there permissions from default user-facing roles or aggregated ClusterRoles?
- Does any controller/operator auto-create or reconcile RBAC changes?

### 6.3. Permissions that can indirectly lead to privilege escalation

A subject with `create pods` or `patch deployments` in a namespace can launch workloads running under a **more privileged** ServiceAccount, mount Secrets, alter container commands, or run untrusted code if admission policies do not restrict it. Workload-modifying permissions are sensitive, not just "YAML editing permissions".

Similarly:

- `get/list/watch secrets` can read sensitive credentials.
- `pods/exec` can access filesystems, environment variables, and service identities inside containers.
- `create rolebindings` or `update roles` has built-in anti-escalation checks, yet still requires strict limits.
- `impersonate` for Users/Groups/ServiceAccounts lets callers test/act as other identities when granted; very sensitive.

**Do not grant wildcards or built-in `edit`/`admin` to machines that only need observation.** Inspect role rules on the actual cluster because built-in roles can be extended or changed based on installed resources/extensions.

## 7. Built-in ClusterRoles and role aggregation

### 7.1. `view`, `edit`, and `admin` are common roles, not immutable contracts

Kubernetes provides user-facing ClusterRoles such as `view`, `edit`, and `admin`. In typical clusters:

- `view` allows reading most namespaced resources, while **intentionally omitting Secret read permissions** in default configuration.
- `edit` allows modifying many namespaced resources and can create indirect access to Secrets or running Pods as ServiceAccounts; avoid granting just for convenience.
- `admin` allows administering many namespaced objects and has scoped capabilities over roles/bindings subject to anti-privilege-escalation checks.

**Important:** actual permissions of built-in roles must be checked on the **specific cluster**, because Kubernetes has aggregated ClusterRoles and API extensions/controllers can add rules. Do not rely on general descriptions here to claim `view` is identical across every version.

~~~bash
# Read-only; requires ClusterRole read permission
kubectl get clusterrole view -o yaml
kubectl get clusterrole edit -o yaml
kubectl get clusterrole admin -o yaml
~~~

For the lab in Section 10, use the **built-in `view` ClusterRole** to avoid requiring learners to create cluster-scoped ClusterRoles; inspect actual rules and obtain platform approval before binding.

### 7.2. Aggregated ClusterRoles can change central policies

A ClusterRole can have an `aggregationRule`, allowing a controller to aggregate rules from other ClusterRoles with matching labels. Conceptual example:

~~~yaml
# ILLUSTRATIVE ONLY; DO NOT create on a shared cluster.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: example-aggregated-observer
aggregationRule:
  clusterRoleSelectors:
    - matchLabels:
        rbac.example.test/aggregate-to-observer: "true"
rules: []
~~~

When a role is managed by the aggregation controller, its rules can be recomputed from the selected roles; hand-editing `rules` is not a durable way to change an aggregated ClusterRole.

Built-in user-facing ClusterRoles have aggregation labels widely used so controllers/CRDs can intentionally extend permissions. However, if a role receives the wrong aggregate label, it can **broaden `view`/`edit`/`admin` permissions across many namespaces** via existing bindings.

**Guardrail:** do not add `rbac.authorization.k8s.io/aggregate-to-view`, `aggregate-to-edit`, or `aggregate-to-admin` labels to unvetted roles. That is a wide-impact change, not a trick to make custom resources show up in `kubectl get`.

### 7.3. Changing a shared ClusterRole changes policy across many namespaces

Suppose ClusterRole `app-observer-example` is referenced by 30 RoleBindings. When adding the rule:

~~~yaml
# ANTI-PATTERN — DO NOT deploy for "troubleshooting convenience"
- apiGroups: [""]
  resources: ["secrets"]
  verbs: ["get", "list", "watch"]
~~~

**Every subject bound across all 30 namespaces** can gain the new permissions in their respective namespaces once controllers/authorizers update state. Thus, changing rules of a shared ClusterRole requires an impact assessment listing all bindings, security review, and possibly versioning the role per release.

Do not assume "the RoleBinding didn't change so permissions didn't change"; **the referenced object is also part of the policy**.

## 8. Safety mechanisms when creating or changing RBAC

### 8.1. `roleRef` is immutable

Kubernetes does not allow modifying `roleRef` fields on a RoleBinding/ClusterRoleBinding after creation. For example, switching from `view` to `edit` by simply using `kubectl apply` to edit `roleRef.name` in an existing RoleBinding will be rejected.

Plan to **delete/recreate the binding** or create a new binding after checking permissions/scope; for real workloads, that is an authorization change capable of interrupting or broadening permissions during handover. Execute via GitOps/change control with proper review and rollback; never delete production RoleBindings to experiment.

### 8.2. Not everyone allowed to create RoleBindings can grant arbitrary permissions

Kubernetes RBAC has **privilege escalation** protections:

- When creating or updating a `Role`/`ClusterRole`, the actor must normally **already possess** the permissions being placed into the role at the right scope, or hold the appropriate `escalate` permission.
- When creating/updating a binding, the actor must normally possess the permissions being granted via that role at the right scope, or hold `bind` permission on the referenced role.
- These rules protect against "having `create RoleBinding` permission and binding `cluster-admin` to yourself".

`bind`, `escalate`, and `impersonate` are **very sensitive** permissions. Do not propose adding them casually to work around `Forbidden` errors.

### 8.3. RBAC does not replace authentication and admission

A workflow typically goes through:

~~~mermaid
flowchart LR
    Client["kubectl / application"]
    AuthN["Authentication<br/>User/ServiceAccount"]
    AuthZ["Authorization<br/>RBAC + configured authorizers"]
    Admit["Admission<br/>policies / webhooks"]
    API["API resource updated"]
    Client --> AuthN --> AuthZ --> Admit --> API
~~~

For example, `kubectl auth can-i create pods` may return `yes`, yet `kubectl apply` is still blocked by Pod Security Admission because of a privileged container. Distinguish **"allowed to create a Pod"** from **"Pod spec accepted by admission"**.

### 8.4. Do not confuse reading summary info with actual action capability

Operations like `kubectl auth can-i --list` list inferred permissions, yet may **not completely reflect rules based on complex authorizer contexts or `resourceNames`**, and cannot replace testing specific API requests.

Check by exact `verb/resource/namespace` tuple and match against planned operations. A read-only workflow may still need two separate verbs (`list` and `watch`), or `pods/log`, depending on the tool.

## 9. Process for designing a shared ClusterRole in an organization

### 9.1. Start from requirements, not from `cluster-admin`

A development team wants to view Pod status, read logs, and see which revision a Deployment is currently on. Do not start with a `ClusterRoleBinding` attaching `cluster-admin` just because it is fast.

Build a requirements table:

| Actual action | API group / resource / verb | Namespace needed | Required? |
|---|---|---|---|
| View Pod info | `""` / `pods` / `get,list,watch` | App namespace | Yes |
| Read application logs | `""` / `pods/log` / `get` | App namespace | Per security policy |
| View Service | `""` / `services` / `get,list,watch` | App namespace | Yes |
| View Deployment/ReplicaSet | `apps` / `deployments,replicasets` / `get,list,watch` | App namespace | Yes |
| View Secret | `""` / `secrets` / `get,list` | Not needed | **Do not grant** |
| Exec into container | `""` / `pods/exec` / `create` | Not needed | **Do not grant** |
| Scale Deployment | `apps` / `deployments/scale` / `update,patch` | Not needed | **Do not grant** |
| View all nodes | `""` / `nodes` / `get,list` | Cluster-scoped, outside needs | **Do not grant** |

Verify whether users actually need `watch`; if tooling only calls `get`/`list`, trim unused verbs. Do not use `apiGroups: ["*"]` to "avoid forgetting a CRD".

### 9.2. Assign policy owners

| Component | Reasonable owner | Change scope |
|---|---|---|
| ClusterRole `app-observer` | Platform/Security | Shared rules; every bound namespace can be affected. |
| RoleBinding in `team-a` | Namespace owner with platform | Which subjects have permissions in `team-a`. |
| ServiceAccount `team-a/report-reader` | Application team, per policy | Workload identity, Pod usage, and token lifecycle. |
| Impersonation / audit / admission | Cluster administrator/Security | Ensuring policy-compliant evaluation and audit trails. |

This separates **policy definition** from **policy assignment**. If your organization uses GitOps/Helm/operators, establish a single source of truth for the ClusterRole and an appropriate source for RoleBindings; avoid two controllers fighting over RBAC edits.

### 9.3. Reuse with a versioned change mechanism

Suppose one team needs to add `jobs.batch` read access, while other namespaces have not confirmed needing it:

- Review upgrading ClusterRole `app-observer`, listing all referencing RoleBindings and assessing blast radius.
- Or create a new versioned/purpose-specific ClusterRole `app-observer-v2` and intentionally migrate a canary namespace using a **new RoleBinding**.
- When changing `roleRef`, remember the field is immutable; do not try patching an existing binding directly.
- Delete old roles/bindings only after verifying no workloads still depend on them and owners approve.

If using aggregated ClusterRoles, know where contributor roles can change. Do not assume locking the ClusterRole YAML file locks effective permissions.

### 9.4. Preview and plan rollouts

For owner-managed RBAC files:

~~~bash
# Inspect before changing permissions; do not modify running records.
kubectl config current-context
kubectl get clusterrole app-observer-example -o yaml
kubectl -n TEN_NAMESPACE get rolebinding report-reader-observe -o yaml

# Use only once manifests are accurate and test permissions exist.
kubectl apply --dry-run=server -f binding.yaml
kubectl diff -f binding.yaml
~~~

`kubectl diff` may exit with code 1 when differences are detected. `--dry-run=server` verifies schema/admission and the active identity's authorization to perform the apply, **not that the subject will only have the permissions you think after binding**. Check other bindings and effective permissions as well.

## 10. Safe lab: one `view` ClusterRole, two RoleBindings in two namespaces

### 10.1. Purpose and safety prerequisites

The lab creates:

- Namespace `rbac-reuse-lab-a` with ServiceAccount `observer` and RoleBinding `observer-view`.
- Namespace `rbac-reuse-lab-b` with a **different** ServiceAccount `observer` and a RoleBinding also named `observer-view`.
- Both RoleBindings reference the **built-in `view` ClusterRole** in the cluster.

The lab **does not** create/modify ClusterRoles, ClusterRoleBindings, `cluster-admin`, user credentials, or ServiceAccount tokens. No Pods need to be deployed, no API-calling apps need to run, and storage or public Services are untouched.

**Prerequisites:** test cluster, permission to create lab namespaces, admin-permitted RoleBinding policy, and ClusterRole `view` rules verified for purpose. If you lack permission to bind `view`, that is a normal security boundary; **do not add `bind`/`escalate`/`impersonate` to bypass it**.

### Step 1 — Confirm context and current permission level

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

# If permitted to read cluster-scoped ClusterRoles:
kubectl get clusterrole view -o yaml
~~~

Inspect `view`'s `rules` on the live cluster. Built-in `view` typically allows reading Pods, Services, and Deployments while not granting Secret reads. However, role aggregation and cluster customization can change rules; if `view` grants permissions violating lab policy, **stop and request a platform-provided read-only ClusterRole** instead of binding blindly.

Create namespaces only when on the right lab cluster context and permitted:

~~~bash
kubectl create namespace rbac-reuse-lab-a
kubectl create namespace rbac-reuse-lab-b
~~~

If you lack permission to create namespaces, use one or two **pre-assigned** lab namespaces and update namespace names across all manifests/commands; do not create bindings in production/shared namespaces without owner approval.

### Step 2 — Create a ServiceAccount in each namespace

Save as `subjects.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer
  namespace: rbac-reuse-lab-a
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer
  namespace: rbac-reuse-lab-b
automountServiceAccountToken: false
~~~

The two ServiceAccounts share `metadata.name` yet belong to **different namespaces**, so they are two distinct identities:

~~~text
system:serviceaccount:rbac-reuse-lab-a:observer
system:serviceaccount:rbac-reuse-lab-b:observer
~~~

The lab creates no Pods and needs no API tokens. `automountServiceAccountToken: false` reduces automatic credential mounting when Pods use this ServiceAccount; it does not invalidate the RoleBinding for authorization.

Before applying:

~~~bash
kubectl auth can-i create serviceaccounts -n rbac-reuse-lab-a
kubectl auth can-i create serviceaccounts -n rbac-reuse-lab-b
kubectl apply --dry-run=server -f subjects.yaml
kubectl apply -f subjects.yaml
kubectl -n rbac-reuse-lab-a get serviceaccount observer
kubectl -n rbac-reuse-lab-b get serviceaccount observer
~~~

### Step 3 — Create two RoleBindings pointing to `view`

Save as `bindings.yaml`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer-view
  namespace: rbac-reuse-lab-a
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: rbac-reuse-lab-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer-view
  namespace: rbac-reuse-lab-b
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: rbac-reuse-lab-b
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
~~~

Read carefully:

1. **ClusterRole `view` exists only once** at cluster scope; the lab creates no duplicate.
2. `RoleBinding/observer-view` in A and B share the same name yet belong to two namespaces, so there is no object collision.
3. `subjects[].namespace` is A and B respectively to reference the **exact ServiceAccount**.
4. Each RoleBinding's `metadata.namespace` determines the **permission scope**, not `roleRef` or the SA's name.

Verify the **lab operator's** permissions:

~~~bash
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n rbac-reuse-lab-a
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n rbac-reuse-lab-b
kubectl apply --dry-run=server -f bindings.yaml
~~~

Even if `can-i create rolebindings` returns `yes`, server dry-run or apply can still be rejected if the user **lacks permission to grant `view`'s rule set or the required `bind` permission**. This is intentional anti-privilege-escalation policy.

Only when the platform permits RoleBinding `view` in both namespaces:

~~~bash
kubectl apply -f bindings.yaml
kubectl -n rbac-reuse-lab-a get rolebinding observer-view -o yaml
kubectl -n rbac-reuse-lab-b get rolebinding observer-view -o yaml
~~~

Do not create a ClusterRoleBinding just to test effectiveness. This lab targets **namespace-restricted** permissions.

### Step 4 — Verify identities and scope from YAML

~~~bash
kubectl -n rbac-reuse-lab-a describe rolebinding observer-view
kubectl -n rbac-reuse-lab-b describe rolebinding observer-view
kubectl get clusterrole view -o name
~~~

Expected:

~~~text
RoleBinding namespace A:
  roleRef: ClusterRole/view
  subjects: ServiceAccount rbac-reuse-lab-a/observer

RoleBinding namespace B:
  roleRef: ClusterRole/view
  subjects: ServiceAccount rbac-reuse-lab-b/observer

ClusterRole:
  clusterrole.rbac.authorization.k8s.io/view
~~~

This verifies **binding structure**. It does not replace per-verb/resource authorization checks or auditing additive permissions.

### Step 5 — Check permissions via impersonation if permitted

`kubectl auth can-i --as=...` lets you simulate an identity when the operator holds the corresponding **impersonate permission**. Not every user is permitted to use `--as` by default; if you hit `Forbidden` during impersonation, **do not grant yourself extra permissions**. Ask platform/SRE to run `SubjectAccessReview` through an approved channel.

~~~bash
# Run ONLY if the user is permitted to impersonate lab identities.
kubectl auth can-i list pods \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i list pods \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-b

kubectl auth can-i list pods \
  --as=system:serviceaccount:rbac-reuse-lab-b:observer \
  -n rbac-reuse-lab-b

kubectl auth can-i list pods \
  --as=system:serviceaccount:rbac-reuse-lab-b:observer \
  -n rbac-reuse-lab-a
~~~

In a lab cluster with no other bindings and proper identity/group simulation, expected results:

| Identity | Query namespace | `list pods` | Explanation |
|---|---|---|---|
| `lab-a:observer` | `rbac-reuse-lab-a` | **yes** | Bound to `view` in A. |
| `lab-a:observer` | `rbac-reuse-lab-b` | **no** | No RoleBinding in B for SA A. |
| `lab-b:observer` | `rbac-reuse-lab-b` | **yes** | Bound to `view` in B. |
| `lab-b:observer` | `rbac-reuse-lab-a` | **no** | No RoleBinding in A for SA B. |

**This is the expectation in an isolated environment with verified baseline permissions, not a guarantee for every cluster.** If you get `yes` in the opposite namespace, investigate other bindings/group permissions rather than assuming this RoleBinding leaked permissions. If you get an `error` due to missing impersonation permission, distinguish the **tester's** error from the **tested ServiceAccount's** permissions.

### Step 6 — Verify read permissions and sensitive permissions

If permitted to impersonate:

~~~bash
# In SA A's namespace:
kubectl auth can-i get pods \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i list deployments.apps \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

# Permissions NOT intended by the lab:
kubectl auth can-i list secrets \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i delete pods \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i get nodes \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer
~~~

Default `view` permissions **usually** allow reading Pods/Deployments and disallow reading Secrets, deleting Pods, or viewing nodes; however, final outcomes depend on `view`'s rules and **other bindings/authorizers**. In differently configured environments, use the result to analyze policy rather than immediately altering permissions.

Important point: `kubectl auth can-i get nodes` must be run **without `-n`**, because Node is a cluster-scoped resource. A namespaced RoleBinding grants no node permissions even with `roleRef` pointing to a ClusterRole.

### Step 7 — Check subresource-dependent permissions

With custom ClusterRole `app-observer-example`, a user can have `get pods/log` without `pods/exec`. Built-in `view` also normally allows reading logs without exec; verify explicitly with:

~~~bash
# If kubectl version supports --subresource:
kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i create pods --subresource=exec \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a
~~~

**Run only with impersonation permission.** If your `kubectl` version does not support `--subresource`, check `kubectl auth can-i --help` for your version and use an equivalent SubresourceAccessReview method provided by the platform. Do not run `kubectl exec` on a real Pod to test a high-risk permission.

### Step 8 — Properly scoped cleanup

~~~bash
kubectl config current-context
kubectl -n rbac-reuse-lab-a get serviceaccount,rolebinding
kubectl -n rbac-reuse-lab-b get serviceaccount,rolebinding
~~~

Only if **both namespaces** were created by you exclusively for this lab and contain no one else's workloads/data:

~~~bash
kubectl delete namespace rbac-reuse-lab-a
kubectl delete namespace rbac-reuse-lab-b
~~~

If using **shared** lab namespaces, delete only the exact RoleBinding and `observer` ServiceAccount you created (after verifying ownership), and **do not delete the namespaces**. Never delete or modify ClusterRole `view`, because it is a **cluster-scoped resource used by many other workloads**.

### 10.2. Lab acceptance criteria

| Check | Passes when |
|---|---|
| Two separate namespaces | Exact A/B exist within granted scope. |
| Two ServiceAccounts | Same name `observer` yet different namespaces. |
| Two RoleBindings | Each binding sits in one namespace and points to `ClusterRole/view`. |
| Reused ClusterRole | No duplicate of `view`, no ClusterRoleBinding created. |
| Permission in subject's namespace | `list pods` allowed per actual `view` policy. |
| No leakage to other namespace | Denied when no other permission source exists. |
| Sensitive permissions | No `delete pods`, `list secrets`, or `get nodes` from the lab setup. |
| Lab cleanup | Only lab-owned resources deleted; ClusterRole `view` remains intact. |

**Do not consider the lab successful merely because `kubectl apply` returned Created/Configured.** Prove the chain **identity → RoleBinding namespace → ClusterRole rules → specific request**, and investigate other permission sources if results deviate from expectations.

## 11. Runbook: API reports `Forbidden` even though RoleBinding was created

### 11.1. Read the error message by identity, verb, resource, and namespace

Example error:

~~~text
Error from server (Forbidden):
pods is forbidden:
User "system:serviceaccount:team-a:report-reader"
cannot list resource "pods" in API group ""
in the namespace "team-b"
~~~

The error tells you:

1. **Authenticated identity** is ServiceAccount `team-a/report-reader`.
2. Action is `list`, not `get`.
3. Resource is `pods` in core API group `""`.
4. Queried namespace is `team-b`.

If the RoleBinding exists only in `team-a`, the error in `team-b` is **correct behavior** per scope. Do not create a cluster-wide ClusterRoleBinding to "fix" an unpermitted request.

### 11.2. Diagnostic decision tree

~~~mermaid
flowchart TD
    A["API returns Forbidden"]
    B{"Identity in error<br/>matches expected SA/User/Group?"}
    C["Check kubeconfig,<br/>serviceAccountName, token/audience"]
    D{"Request namespace<br/>matches expected target?"}
    E["Check -n, context,<br/>metadata.namespace"]
    F{"RoleBinding in that namespace<br/>has the right subject?"}
    G["Check subjects, roleRef,<br/>role exists"]
    H{"ClusterRole has rule<br/>group/resource/verb?"}
    I["Check API group,<br/>subresource, and verbs"]
    J{"Does subject have<br/>access via another binding?"}
    K["Check additive permissions,<br/>aggregation, authorizers"]
    L["Check admission/API<br/>if auth already allowed"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"No"| I
    H -->|"Yes"| J
    J -->|"Yes/No"| K --> L
~~~

Not every `Forbidden` is caused by a missing RoleBinding: commands can be rejected by **RBAC escalation guards, impersonation, admission policies, or other authorizers**, depending on where it fails.

### 11.3. Read commands to inspect RoleBinding and ClusterRole

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get rolebinding
kubectl -n TEN_NAMESPACE describe rolebinding TEN_BINDING
kubectl -n TEN_NAMESPACE get rolebinding TEN_BINDING -o yaml

# ClusterRole is cluster-scoped; do not pass -n to select a separate copy.
kubectl get clusterrole TEN_CLUSTERROLE -o yaml
~~~

Cross-check:

- `metadata.namespace` of the **RoleBinding** against the request's actual namespace.
- `subjects[]` against the real User/Group/ServiceAccount listed in `Forbidden`.
- `subjects[].namespace` of ServiceAccount: matches where the **identity was created**.
- `roleRef.kind: ClusterRole`, exact `roleRef.name`, and ClusterRole exists.
- `rules[].apiGroups`, `rules[].resources`, and `verbs` match the API request.
- If `resourceNames` restricts names, does the request use an allowed name or field selector?

Do not start with `kubectl get clusterrolebinding` across the entire cluster if you lack permission. If cluster-wide permission visibility is needed, ask the platform team to provide a policy-compliant inventory/audit report.

### 11.4. Common error table

| Symptom | Possible cause | How to verify and resolve |
|---|---|---|
| `cannot list pods` | Role has `get` without `list`; wrong namespace/binding | Check verb and `metadata.namespace`; add `list` only if truly needed. |
| `cannot get pods/log` | Role has `get pods` but lacks `get pods/log` | Add subresource rule to ClusterRole **after security review** or use another logs mechanism. |
| `cannot get deployments.apps` | Role specifies `apiGroups: [""]` instead of `"apps"` | Match exact API group; do not open wildcards. |
| `cannot create pods` | `view` Role has no create permission | Correct behavior if the subject should only observe. |
| `cannot list secrets` | Default `view` does not read Secrets | Do not grant Secret read unless justified, approved, and data-protected. |
| `cannot get nodes` | Node is cluster-scoped; RoleBinding grants no cluster-wide permissions | Do not switch to ClusterRoleBinding unless cluster-wide permissions are needed. |
| SA A cannot read namespace B | RoleBinding exists only in A | If legitimately needed in B, B's owner approves a separate binding in B. |
| Binding has matching SA name yet no effect | Wrong `subjects[].namespace` or Pod uses a different SA | Check Pod's actual `serviceAccountName` and `subjects`. |
| `roleRef: Role` when only a ClusterRole exists | Binding looks for a non-existent namespaced Role | Fix design with a new binding pointing to the right ClusterRole; `roleRef` is immutable. |
| Error updating `roleRef` | `roleRef` cannot be changed after creation | Plan binding recreation, audit, and avoid permission gaps. |
| Binding creator denied despite `can-i create` being `yes` | RBAC privilege escalation guard disallows binding role's permissions | Have an owner with valid permissions apply it; do not add `bind` yourself. |
| `--as` returns `Forbidden` | Tester lacks matching `impersonate` permission | Do not treat it as the subject's permissions; request an authorized assessment. |
| `can-i yes` yet apply rejected | Admission policy or schema/quota/state constraint outside authorization | Read Error/Events/admission reason; do not broaden RBAC baselessly. |
| User has higher permissions than expected | Another binding, Group, ClusterRoleBinding, aggregated roles, another authorizer | Gather audit logs and inventory permission sources. |
| Rules changed without RoleBinding change | Shared ClusterRole edited or aggregation controller updated | Check revision and source-of-truth of the ClusterRole. |
| Job/Pod still denied by API despite RoleBinding | Missing/different SA token, app uses different kubeconfig, wrong metric/resource | Check actual identity in the error and API calling requirements. |

### 11.5. Do not confuse `get`, `list`, and `watch`

Some tools need `list` for an initial snapshot and then `watch` for events. Granting only `get` lets by-name reads succeed while controller watches get `Forbidden`. Conversely, do not automatically grant every verb just because a list failed.

Appropriate workflow:

1. Obtain the exact API request from logs/audit/errors.
2. Compare against existing rules.
3. Determine whether the actual operation needs that verb.
4. If needed, add the **exact verb/resource/subresource** per policy.
5. Test in a canary namespace before expanding scope.

### 11.6. Do not use `cluster-admin` to debug a Pod-reading error

Common risky actions:

~~~bash
# ANTI-PATTERN — DO NOT RUN:
kubectl create clusterrolebinding quick-fix \
  --clusterrole=cluster-admin \
  --serviceaccount=team-a:report-reader
~~~

This command hands cluster-wide superuser privileges to an SA that may be running workloads with its token mounted in Pods, expanding an incident's scope from reading Pods to full infrastructure control. If you already have a policy-compliant namespaced RoleBinding, fix the exact missing namespace/subject/rule.

## 12. Practical scenarios: one shared policy, multiple independent teams

### 12.1. Platform team provides a standard observation policy

Platform defines `ClusterRole/team-observer` with rules to read Pods, Services, and Deployments, omitting `secrets`, `pods/exec`, `create`, and `delete`. Application namespaces choose specific subjects and create RoleBindings via GitOps.

Benefits:

- Policy is reviewed once and has a changelog.
- Standardized role names simplify auditing.
- New namespaces can be onboarded without duplicating rule sets.
- No ClusterRoleBinding is needed if apps only observe their own namespace.

Trade-offs:

- Editing the central ClusterRole affects every bound namespace.
- If team A needs a specialized permission, adding it directly to the shared role unnecessarily expands permissions for B/C.
- Maintain separate profiles/versions or a narrow supplementary Role/ClusterRole when needs diverge.

### 12.2. Multi-namespace controller needing access to two namespaces, not the whole cluster

A controller running in namespace `operations` with SA `operations/reconciler` needs to **read** Pods in `team-a` and `team-b` without accessing `team-c`. A suitable design:

1. ClusterRole `namespace-pod-reader` containing read-only namespaced rules.
2. RoleBinding in `team-a` binding SA `operations/reconciler` to the ClusterRole.
3. RoleBinding in `team-b` binding the **same SA** to the ClusterRole.
4. No RoleBinding in `team-c`, and no ClusterRoleBinding.

This uses controlled **cross-namespace subjects**. The controller's application logic must also **only list/watch namespaces A/B**, avoiding repeated cluster-wide requests that trigger `Forbidden`.

If the controller runs `list pods --all-namespaces`, that is a **cluster-wide** request; two namespaced RoleBindings **do not** grant permission to list all namespaces at once. Either adjust the controller's client/API calls to list each namespace individually, or make an independent, vetted cluster-wide authorization decision.

### 12.3. A team newly needs to read a custom resource

Suppose an app uses CRD `widgets.example.io` in its namespace. The older observation ClusterRole does not automatically cover the new resource type unless the policy adds a matching rule or aggregation includes it.

A narrow rule:

~~~yaml
# Excerpt in a platform-managed ClusterRole.
- apiGroups: ["example.io"]
  resources: ["widgets"]
  verbs: ["get", "list", "watch"]
~~~

Verify whether the `widgets` CRD is **namespaced** or **cluster-scoped**. If cluster-scoped, a namespaced RoleBinding will not grant access to it from this rule. Do not use `apiGroups: ["*"]` because future CRDs could unintentionally expand scope.

### 12.4. GitOps deploying the same policy to 40 namespaces

GitOps templates can generate RoleBindings with identical `roleRef` yet distinct `metadata.namespace` and `subjects[].namespace`. Pay close attention to:

- Not binding the wrong subject when using template variables.
- Not implicitly inheriting a namespace from kubeconfig context if manifests specify namespaces explicitly.
- Not accidentally emitting a `ClusterRoleBinding` when a namespace string is empty.
- Not deleting a shared ClusterRole owned by a Helm release in namespace A when uninstalling A.
- Separating ownership of the cluster-scoped ClusterRole from RoleBindings managed by application teams.

A good pipeline includes YAML schema checks, server-side dry-run in staging, and post-apply permission verification via authorized assessments.

### 12.5. Revoking permissions in one namespace

If team `team-b` no longer needs `report-reader` permissions:

- Confirm whether workloads/users still use the corresponding SA and RoleBinding.
- Delete or update the **RoleBinding in `team-b`** per procedure; do not edit the shared ClusterRole just to revoke one place.
- Record the audit change and check whether other RoleBindings/ClusterRoleBindings grant the same permissions to the subject.
- Remaining tokens/credentials require separate management if an identity was compromised; deleting a binding does not revoke tokens in all situations.

This is a major advantage of namespaced RoleBindings: you can **revoke a grant in one namespace** without disrupting shared policy across other namespaces.

## 13. Change control and auditing when sharing a ClusterRole

### 13.1. Process for changing rules without breaking multiple namespaces

A small edit to a shared ClusterRole, such as adding `watch secrets` or `patch deployments`, can impact dozens of workloads. Before changing policy:

1. Identify **which ClusterRole** is referenced by RoleBindings/ClusterRoleBindings and who owns it.
2. Read current `rules` from both the cluster and the GitOps source of truth; check `aggregationRule` if present.
3. List all **subjects, namespaces, and groups** affected if rules change.
4. Check whether the change introduces Secret access, exec, port-forward, token requests, workload mutation, or cluster-level access.
5. Decide whether to **split out a new role** instead of expanding the shared role.
6. Use staging/canary namespaces, dry-run, and authorization checks with approved accounts/assessments.
7. Roll out during a change window, monitoring audit logs and application impacts.
8. Define rollback for rules, bindings, and identities, including when sensitive data may have been exposed (rolling back YAML does not un-read data).

**Note:** RBAC permission changes can take effect very quickly after an object is updated, and cache/controller synchronization is asynchronous. Do not treat an RBAC change like a Pod rollout that "gradually moves replica by replica"; calculate policy impact across every referencing binding.

### 13.2. Role versioning and phased namespace migration

For multi-tenant organizations, a risk-reducing approach:

~~~text
Phase 1:
  ClusterRole team-observer-v1 -> RoleBindings in A, B, C

Phase 2:
  ClusterRole team-observer-v2 (security reviewed)
  New RoleBinding only in A -> v2
  Test namespace A, audit and application confirmation

Phase 3:
  Migrate B, then C with owner approval
  Remove unneeded v1 grants after verification
~~~

**Caution:** if RoleBindings to `v1` and `v2` exist simultaneously for the same subject, permissions are the **union of both roles** during the overlap period. A more restrictive new RoleBinding cannot "revoke" broad permissions from the old binding until the old binding is removed. Design cutover ordering based on whether the **new grant expands or narrows**, and evaluate overlap duration.

### 13.3. Distinguishing source-of-truth from observed state

When permissions do not match expectations, check:

- Which `ClusterRole` and `RoleBinding` are declared in GitOps/Helm manifests?
- Which objects and revisions are stored by the API server?
- Are admission/GitOps/operators continuously reconciling and reverting manual edits?
- Does the ClusterRole have an `aggregationRule`/labels pulling in unexpected rules?
- Are subjects receiving permissions from other Groups/ClusterRoleBindings?
- What namespace/verb/subresource do audit logs show for the actual request?

Do not read one manifest file in a repository and assume you know cluster permissions; actual permissions are the **union of bindings and authorizers at request time**.

### 13.4. Assessing risks when automating RBAC

A Helm chart might create both a cluster-scoped `ClusterRole` and a namespaced RoleBinding. When installing the same chart across multiple namespaces:

- ClusterRole names may collide between releases.
- Uninstalling in one namespace might attempt to delete a cluster-scoped resource still used by other releases.
- Rules changed during one tenant's upgrade can affect another tenant.
- A buggy template might emit a `ClusterRoleBinding` instead of a `RoleBinding`.

Governance recommendation: shared ClusterRoles should have **clear platform-team ownership/lifecycle**, rather than letting multiple app charts arbitrarily overwrite the same cluster-scoped ClusterRole. App charts should normally create only approved RoleBindings within their own namespaces.

## 14. Design and safe operations checklist

### When choosing the RBAC type

- [ ] Determined whether the requirement is **namespaced** or **cluster-wide** against real API resources.
- [ ] Selected `ClusterRole + RoleBinding` when **reusing a rule set** while granting permissions per namespace.
- [ ] Used `ClusterRoleBinding` only when cluster-wide need is confirmed, security-reviewed, and audited.
- [ ] Avoided confusing a cluster-scoped ClusterRole with permissions already granted to a subject.
- [ ] Identified owners of the shared ClusterRole and each namespace's RoleBinding.
- [ ] Understood that editing a shared ClusterRole affects all bound namespaces.

### When writing manifests

- [ ] `RoleBinding.metadata.namespace` is the namespace where **permissions are granted**, not copied blindly from the subject's namespace.
- [ ] `roleRef.apiGroup` is `rbac.authorization.k8s.io`, `kind: ClusterRole`, and `name` is exact.
- [ ] For ServiceAccounts, `subjects[].namespace` and `subjects[].name` match the exact identity.
- [ ] For Users/Groups, `apiGroup` and names match the identity provider.
- [ ] `apiGroups` are exact: core `""`, `apps`, `batch`, or the real CRD API group.
- [ ] `resources` includes required subresources like `pods/log` if justified; `pods/exec` is not granted by default.
- [ ] `verbs` is the minimal required set; `*` is not used without approval.
- [ ] No `secrets`, `serviceaccounts/token`, `bind`, `escalate`, or `impersonate` added arbitrarily.
- [ ] Considered `resourceNames`/field-selector constraints when rules require them.
- [ ] Avoided patching immutable `roleRef`; planned a safe binding transition.

### When testing

- [ ] Read the live ClusterRole and current RoleBindings from the right cluster/context.
- [ ] Tested both **allowed verbs** and **disallowed verbs** per intended policy.
- [ ] Tested both `namespace A` and `namespace B` to confirm true boundaries.
- [ ] If using `--as`, tester holds valid impersonate permissions and accurately evaluates group/context.
- [ ] Did not share ServiceAccount tokens for testing when an authorized evaluation method exists.
- [ ] When `can-i` results differed from expectations, checked **other bindings, groups, aggregation, and authorizers**.
- [ ] Distinguished authorization errors from authentication/admission errors.
- [ ] Did not rely on a RoleBinding hoping to grant cluster-scoped `nodes`/`namespaces` permissions.

### When deploying and maintaining

- [ ] Change review, approver, and rollback exist for shared ClusterRole edits.
- [ ] Listed all referencing RoleBindings before modifying a central role.
- [ ] Monitoring in place for permission drift and sensitive API audit requests.
- [ ] GitOps/Helm/operator ownership verified for roles and bindings.
- [ ] When a namespace or workload is decommissioned, cleaned up its **exact RoleBinding**.
- [ ] Did not delete a shared ClusterRole simply because one namespace was retired.
- [ ] Did not bind overly broad Groups or over-privileged ClusterRoleBindings just to fix `Forbidden`.

## 15. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "A ClusterRole always grants cluster-wide permissions." | ClusterRole is a rule set; a **RoleBinding** only grants namespaced permissions in its own namespace. |
| "To use a ClusterRole you must create a ClusterRoleBinding." | A RoleBinding can set `roleRef.kind: ClusterRole`. |
| "A RoleBinding cannot reference a ClusterRole." | That is the standard mechanism to reuse policy per namespace. |
| "The ServiceAccount's namespace determines permission scope." | **The RoleBinding's namespace** determines where permissions apply; the SA can live in another namespace. |
| "A RoleBinding in A grants access to all namespaces because `roleRef` is ClusterRole." | No; it only grants namespaced permissions in A. |
| "A RoleBinding can grant `get nodes` because the ClusterRole has a `nodes` rule." | No; Node is cluster-scoped. |
| "If there is no RoleBinding in A, the subject definitely has no permissions in A." | There may be a ClusterRoleBinding, Group grants, or another authorizer. |
| "A `view` RoleBinding overrides write permissions from another binding." | RBAC is additive; there is no deny to subtract permissions. |
| "`get pods` is enough to read logs/exec." | `pods/log` and `pods/exec` are subresources with separate rules. |
| "`get` implies `list` and `watch`." | Verbs are independent; inspect the exact API request. |
| "Any YAML role with an empty `apiGroup` applies to Deployments." | Deployments belong to `apps`, not core group `""`. |
| "A User in `subjects` is automatically created by Kubernetes." | Users/Groups come from authentication/identity providers, not RBAC User resources. |
| "If you can create a RoleBinding, you can definitely bind `cluster-admin`." | Kubernetes enforces anti-privilege-escalation checks and `bind` permissions. |
| "Having `create rolebindings` means having `impersonate`." | Those are separate permissions; impersonation must be granted explicitly. |
| "`kubectl auth can-i --as` returning Forbidden means the SA lacks permission." | The **tester** may lack `impersonate` permission. |
| "`roleRef` can be edited directly via `kubectl apply`." | `roleRef` is immutable; a binding recreation workflow is required. |
| "`view` is an immutable rule set across every Kubernetes version." | Built-in roles can be updated/aggregated; inspect live rules. |
| "Adding an `aggregate-to-view` label is harmless." | It can expand `view` permissions in every bound namespace. |
| "Changing a ClusterRole only affects the namespace where the file is deployed." | Every RoleBinding/ClusterRoleBinding referencing that role can be affected. |
| "Read-only RBAC cannot expose sensitive information." | Logs, configs, and some CRDs can still contain sensitive data. |
| "`can-i yes` means the API server will definitely accept the request." | Admission/validation and resource state can still reject it. |
| "Deleting a RoleBinding in B deletes all permissions of SA B." | The subject may retain permissions through other bindings/groups. |

## 16. Self-check questions

1. Why can a `ClusterRole` be used with both `RoleBinding` and `ClusterRoleBinding`?
2. If a ClusterRole has `list pods`, where does a RoleBinding in namespace `team-a` grant that permission?
3. If a ClusterRole has `get nodes`, can a RoleBinding in namespace `team-a` grant that permission? Why?
4. Two namespaces `team-a` and `team-b` want to share the same Deployment-reading policy. How many ClusterRoles and how many RoleBindings are needed?
5. How does `RoleBinding.metadata.namespace` differ from a ServiceAccount's `subjects[].namespace`?
6. A RoleBinding in `team-b` references ServiceAccount `team-a/bot`. In which namespace is `bot` granted permissions?
7. When should you use a namespaced Role instead of a shared ClusterRole?
8. Are `get pods` and `get pods/log` the same permission?
9. What API group and verb does a request to `list deployments.apps` require?
10. Why does a RoleBinding in A not grant `kubectl get pods -A` to a subject?
11. If a subject has two RoleBindings, one read-only and one patch, how are effective permissions calculated?
12. If the cluster has a ClusterRoleBinding granting permissions to a Group the subject belongs to, is a namespaced RoleBinding enough to cap all of the subject's permissions?
13. Why can `kubectl auth can-i --as` be denied even when the impersonated ServiceAccount actually has permission to view Pods?
14. Do you need to hand a ServiceAccount token to learners just to test RBAC? What safer alternative exists?
15. If a RoleBinding exists yet references `kind: Role` when only a ClusterRole exists, what is the result?
16. Why does `roleRef` immutability require change control when switching from `view` to `edit`?
17. How does Kubernetes prevent self-granting higher permissions when creating Roles/RoleBindings? How do `bind` and `escalate` relate?
18. Why is granting `pods/exec` or `secrets` to a machine that only needs to view Pods risky?
19. If a shared ClusterRole has 40 RoleBindings and `list secrets` is added to it, what is the blast radius?
20. How can role aggregation alter `view` permissions even when RoleBindings do not change?
21. How do you distinguish a `Forbidden` error caused by wrong namespace from one caused by missing the `list` verb?
22. Why should a controller needing to read namespaces A/B not send `list pods --all-namespaces` by default?
23. For custom resource `widgets.example.io`, what factors must be checked before adding rules to a ClusterRole?
24. Why does `can-i yes` not prove a resource will pass Pod Security Admission?
25. When revoking permissions in namespace B, why address the RoleBinding in B instead of deleting the shared ClusterRole?

## 17. References and what to verify per cluster

Official Kubernetes sources provide RBAC semantics and management guidance:

1. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding`, subjects, verbs, scope, escalation, and role aggregation.
2. [Kubernetes — Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authentication/authorization, authorizers, and API access decisions.
3. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName`, tokens, and automount behavior.
4. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identities and credential lifecycle.
5. [Kubernetes — Role Based Access Control Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): least privilege, escalation, and avoiding unnecessary ClusterRoleBindings.
6. [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): SelfSubjectAccessReview/SubjectAccessReview, verb/resource/subresource, and authorized impersonation.
7. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): distinguishing authorization from admission when creating Pods.
8. [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): observing identity, API verb, resource, namespace, and request decisions.

**Version scope:** the `rbac.authorization.k8s.io/v1` APIs are stable, yet built-in `view`/`edit`/`admin` rules, role aggregation, API groups/CRDs, `kubectl` flags, and active authorizers/admission sets can vary across clusters. All patterns here must therefore be cross-checked against **live permissions, namespaces, and active policies** before creating RoleBindings. The lab only aims to demonstrate **reusing a ClusterRole via namespaced RoleBindings**, without opening cluster-wide access or altering organizational security policies.

**Key takeaway:** A `ClusterRole` is a **reusable rule set** that does not decide permission scope by itself. **Whichever namespace a RoleBinding resides in is the only namespace where applicable namespaced permissions are granted**, even when `roleRef` points to a cluster-scoped ClusterRole. When sharing the same policy across multiple namespaces, create **separate RoleBindings per namespace and subject**, verify each `verb/resource/namespace`, and uphold least privilege. Never switch to a ClusterRoleBinding just to fix `Forbidden`; find the exact identity, namespace, rule, binding, and additive permission sources before modifying RBAC.
