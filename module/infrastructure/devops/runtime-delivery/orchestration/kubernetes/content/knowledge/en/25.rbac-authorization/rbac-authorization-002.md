# Distinguishing Namespace-Level Permissions from Cluster-Wide Permissions

## 1. The problem: does a ClusterRole necessarily mean cluster-wide permissions?

An application team wants to let a Pod observe the status of Deployments and Pods in the `payments` namespace, without seeing workloads in `finance` or cluster-level resources like Nodes. Someone suggests: "Just use `ClusterRole/view`; only write a `RoleBinding` in the `payments` namespace." Another objects: "If it's a ClusterRole, it will definitely see the whole cluster."

That objection is **incorrect**. In Kubernetes RBAC, two independent decisions must be distinguished:

1. **Role or ClusterRole**: **where** the set of rules about resources and actions is defined.
2. **RoleBinding or ClusterRoleBinding**: **at what scope** the permissions are granted and to which subject.

A **RoleBinding in a namespace** can point to a **ClusterRole**, yet it only grants permissions applicable **within the RoleBinding's namespace**. Conversely, a **ClusterRoleBinding** pointing to a ClusterRole can grant permissions on namespaced resources **in every namespace** as well as **cluster-scoped** resources, according to the actual rules in the ClusterRole.

Without understanding this difference, you can easily grant overly broad permissions to an application's ServiceAccount by mistake, or fail to see why `kubectl get pods -n payments` works while `kubectl get pods -A` returns `Forbidden`.

This lesson belongs to the **RBAC Authorization** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects to Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, monitoring, and safe workload deployment/troubleshooting practices following desired-state principles.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the four objects **Role, ClusterRole, RoleBinding, ClusterRoleBinding** and the scope boundaries of each.
2. Identify **namespaced** and **cluster-scoped** resources; avoid confusing the `Namespace` object with resources **inside** a namespace.
3. Explain why `RoleBinding → ClusterRole` does not automatically grant cluster-wide permissions.
4. Understand the difference between namespace-scoped `get/list/watch`, `kubectl get ... -A`, and cluster-scoped API queries.
5. Read `subjects`, `roleRef`, `apiGroups`, `resources`, `verbs`, `resourceNames`, and subresources.
6. Verify RBAC with `kubectl auth can-i` without confusing operator permissions with ServiceAccount permissions.
7. Design least-privilege permissions when an application needs to view Pods/ConfigMaps in one or more namespaces.
8. Practice granting permissions via a RoleBinding in one namespace, comparing HTTP 200/403 in another namespace and cluster-level APIs.
9. Use the built-in `view` ClusterRole through a **RoleBinding**, identifying its true scope without creating a ClusterRoleBinding.
10. Analyze over-permissioning mistakes, indirect privilege escalation paths, auditing, and rollback procedures.

> **Safety boundaries:** Do not modify `ClusterRoleBinding` or system roles on a shared cluster. Do not grant `cluster-admin`, do not assign `secrets` permissions to test apps, and do not use impersonation unless granted permission. The lab creates resources only in two dedicated namespaces: `rbac-scope-lab` and `rbac-scope-peer`. If you lack permission to create namespaces/RoleBindings, only do the YAML reading and analysis lab, **never use production as a testbed**.

## 2. Authentication – Authorization Flow in the Kubernetes API

### 2.1. Identity is different from authorization

When `kubectl` or a Pod calls the Kubernetes API:

```mermaid
flowchart LR
    CLIENT["User / ServiceAccount"] --> AUTHN["Authentication: identify principal"]
    AUTHN --> AUTHZ["Authorization: RBAC / webhook / other mechanism"]
    AUTHZ --> ADM["Admission: validation/mutation if applicable"]
    ADM --> API["API operation"]
    AUTHN -. "no valid credentials" .-> E401["401 Unauthorized"]
    AUTHZ -. "no permission" .-> E403["403 Forbidden"]
```

- **Authentication** answers: who is making the request? For example, `system:serviceaccount:rbac-scope-lab:reader`.
- **Authorization** answers: is that principal allowed to perform `get` on a `configmap` in `rbac-scope-lab` or `list` all `pods` across the cluster?
- **Admission** may further inspect a write request that passed authorization, such as Pod security, policy, quota, or validation.
- **RBAC** is not an application HTTP access policy, firewall, cloud IAM, or Kubernetes NetworkPolicy.

Within RBAC, **without an allow rule**, permission is not granted. Standard Kubernetes RBAC is **allow-only**, with no "high-priority deny rule" in a Role to negate a permission bound elsewhere.

### 2.2. How does RBAC see a "request"?

You can visualize a request being evaluated by its components:

```text
Principal:   system:serviceaccount:rbac-scope-lab:reader
API group:   ""                        (core API)
Resource:    configmaps
Subresource: if any, e.g., pods/log
Verb:        get
Namespace:   rbac-scope-lab
Name:        lab-config

Result:      allow / deny, considering the union of all effective grants
```

A similar request with `Namespace: rbac-scope-peer` changed is **a different request**. Having `get configmaps` permission in namespace A does not automatically grant `get configmaps` in namespace B.

### 2.3. Permissions are the union of allow rules

Suppose an SA is granted:

- RoleBinding A in `payments` for `get pods`.
- RoleBinding B in `payments` for `get configmaps`.
- ClusterRoleBinding C for `list namespaces`.

The SA is allowed the **union** of actions from A, B, and C within their respective scopes. There is no "deny pods" rule to override `get pods` granted by Binding A.

Therefore, when investigating why an "SA has unexpected permissions", you must check **all effective bindings**, including group-based bindings and ClusterRoleBindings, not just a single RoleBinding in the application manifest.

## 3. Namespaced and cluster-scoped resources

### 3.1. Namespaced resources

Common **namespaced** resources:

| API resource | Example | How to query |
| --- | --- | --- |
| `pods` | Application Pod | `kubectl get pods -n payments` |
| `deployments.apps` | Deployment | `kubectl get deployment -n payments` |
| `services` | ClusterIP Service | `kubectl get service -n payments` |
| `configmaps` | ConfigMap | `kubectl get configmap -n payments` |
| `secrets` | Secret | `kubectl get secret -n payments` |
| `jobs.batch` / `cronjobs.batch` | Batch workloads | `kubectl get jobs -n payments` |
| `horizontalpodautoscalers.autoscaling` | HPA | `kubectl get hpa -n payments` |
| `persistentvolumeclaims` | PVC | `kubectl get pvc -n payments` |
| `roles.rbac.authorization.k8s.io` | Role | `kubectl get roles -n payments` |
| `rolebindings.rbac.authorization.k8s.io` | RoleBinding | `kubectl get rolebindings -n payments` |
| `serviceaccounts` | ServiceAccount | `kubectl get sa -n payments` |

A namespaced resource belongs to **a specific namespace**. Objects like RoleBindings are also namespaced; they do not "jump" to another namespace just because `subjects` points to a ServiceAccount from another namespace.

### 3.2. Cluster-scoped resources

Common **cluster-scoped** resources:

| API resource | Why does it need cluster-level permissions? |
| --- | --- |
| `namespaces` | The Namespace object does not sit inside any namespace |
| `nodes` | Nodes belong to the entire cluster |
| `persistentvolumes` | PVs do not live inside a PVC's namespace even when bound by a claim |
| `storageclasses.storage.k8s.io` | Shared StorageClasses |
| `clusterroles.rbac.authorization.k8s.io` | Cluster-level RBAC rule definitions |
| `clusterrolebindings.rbac.authorization.k8s.io` | Cluster-level bindings |
| `customresourcedefinitions.apiextensions.k8s.io` | CRDs defining cluster APIs |
| `apiservices.apiregistration.k8s.io` | APIService registrations |
| `priorityclasses.scheduling.k8s.io` | Shared PriorityClasses |
| `csidrivers.storage.k8s.io` | CSI drivers recognized at cluster scope |

**Common point of confusion:** `Namespace` is a **cluster-scoped** resource; the Pods/ConfigMaps/RoleBindings **inside** a namespace are namespaced resources. `kubectl get namespace payments` does not require the same permissions as `kubectl get pods -n payments`.

### 3.3. Look up scope instead of guessing names

On a cluster allowing API discovery:

```bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources -o wide
```

The command shows whether a resource is namespaced, its kind/API group, and supported verbs depending on API discovery. For CustomResources, scope is defined by the CRD and cannot simply be guessed from the name. If full discovery access is unavailable, ask the platform team or consult the approved API schema.

### 3.4. Resource name and API group must match

In RBAC, `resources` normally uses the **plural API resource name**, such as `pods`, `deployments`, `persistentvolumeclaims`; `apiGroups` must specify the exact group:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods", "configmaps"]
    verbs: ["get", "list"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list"]
```

The core group uses `""`. Do not write `apiGroups: ["v1"]` for Pods because `v1` is the **API version**, not the group.

## 4. The four RBAC objects and their practical roles

### 4.1. Key comparison table

| Object | Scope of the object itself | Function | What **cannot** be inferred |
| --- | --- | --- | --- |
| `Role` | One namespace | Defines allow rules used for a namespace | Cannot be used with a RoleBinding to grant permissions for cluster-scoped Nodes |
| `ClusterRole` | Cluster | Defines reusable allow rules; can cover namespaced/cluster-scoped/non-resource URLs | **Does not automatically grant** permissions to any principal |
| `RoleBinding` | One namespace | Attaches a Role or ClusterRole to subjects, effective on namespaced resources in the **binding's namespace** | Does not grant permissions in other namespaces or on cluster-level resources |
| `ClusterRoleBinding` | Cluster | Attaches a **ClusterRole** to subjects at cluster scope | Grants no permissions if the ClusterRole rules do not allow them |

Role and ClusterRole only **describe permissions**. Actual permissions are granted through a **Binding**.

### 4.2. Effective permissions diagram

```mermaid
flowchart TD
    SA["ServiceAccount: team-a/reader"]
    RB["RoleBinding: team-a"]
    ROLE["Role: team-a/one-configmap"]
    CR["ClusterRole: view"]
    CB["ClusterRoleBinding"]
    CROLE["ClusterRole: nodes-readonly"]
    SA --> RB
    RB --> ROLE
    RB -. "can point instead of Role" .-> CR
    SA -. "if assigned" .-> CB
    CB --> CROLE
    RB --> NSEFF["Namespaced resource permissions: team-a only"]
    CB --> CLEFF["Permissions per ClusterRole: cluster-level"]
```

In the lab, we will create one RoleBinding to a custom Role and one RoleBinding to the built-in `view` ClusterRole to observe the difference; **we will not create a ClusterRoleBinding**.

### 4.3. Role for read-only ConfigMap access

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-lab-config
  namespace: rbac-scope-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-config"]
    verbs: ["get"]
```

This is an allow rule restricted to the ConfigMap **named `lab-config`** in the `rbac-scope-lab` namespace when bound by a RoleBinding there. Defining the Role **is not enough**; a Binding to a specific subject is required.

### 4.4. Pod-reading ClusterRole reused across multiple namespaces

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: sample-read-pods
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

This manifest is for reading only; **do not apply it in the lab** because it is a cluster-level resource. A ClusterRole can be reused by RoleBindings across multiple namespaces:

- `RoleBinding` in `payments` → Pod read permissions in `payments`.
- **Another** RoleBinding in `finance` → Pod read permissions in `finance`.
- `ClusterRoleBinding` → Pod read permissions at cluster scope, following the rules above.

Without any binding, the ClusterRole remains an ungranted definition.

## 5. RoleBinding to Role: permissions within the exact namespace

### 5.1. ServiceAccount and RoleBinding example

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: rbac-scope-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-config-reader
  namespace: rbac-scope-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: rbac-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-lab-config
```

In this example:

- Subject is SA `rbac-scope-lab/config-reader`.
- `roleRef.kind: Role` references a Role **in the same namespace as the RoleBinding**.
- The RoleBinding grants the corresponding permissions **within `rbac-scope-lab`**.
- Does not grant GET on a same-named ConfigMap in `rbac-scope-peer`.
- Does not grant permission to read cluster-level `namespaces` or `nodes` resources.

### 5.2. Why might a RoleBinding not reside in the subject's namespace?

A RoleBinding is a namespaced object, so its scope is determined by `metadata.namespace`. The ServiceAccount subject can be in another namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-remote-reader
  namespace: finance
subjects:
  - kind: ServiceAccount
    name: reports-reader
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: finance-report-read
```

The example above **is not used for the lab**; the `finance-report-read` Role must exist in the `finance` namespace. If applied, the Role's permissions are granted **in `finance`** to the SA **located in `payments`**. This is a cross-namespace **authorization** pattern that can be valid, but requires careful data/tenant review.

**Do not confuse** this with `Pod.spec.serviceAccountName`: a Pod in `payments` cannot specify an SA by another namespace's name to run under a `finance` SA.

### 5.3. Creating a Role without a Binding

A Role without a corresponding RoleBinding/ClusterRoleBinding does not grant permissions to any SA. Therefore, when the API returns 403, check simultaneously:

1. Does the Role have the right rules?
2. Does the RoleBinding exist in the **target namespace**?
3. Does `subjects` point to the right SA/user/group?
4. Does `roleRef` point to the right Role?
5. Are other rules or authorization plugins affecting the outcome?

## 6. RoleBinding to ClusterRole still **only takes effect in the binding's namespace**

### 6.1. Common manifest

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: namespace-viewer
  namespace: rbac-scope-lab
subjects:
  - kind: ServiceAccount
    name: namespace-viewer
    namespace: rbac-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
```

Here `roleRef.kind: ClusterRole` only means the Binding references a rule set with a **cluster-level** definition scope. Because the object is a **RoleBinding** in `rbac-scope-lab`, permissions on **namespaced resources** remain confined to that namespace.

Example with the default `ClusterRole/view`:

| Request | Expected result for SA `namespace-viewer` with only the binding above | Explanation |
| --- | --- | --- |
| `list pods -n rbac-scope-lab` | **Allowed** | `view` includes Pod viewing and the Binding is in this namespace |
| `get configmaps -n rbac-scope-lab` | **Allowed** | `view` typically includes ConfigMap viewing |
| `list pods -n rbac-scope-peer` | **Forbidden** | No RoleBinding in the peer namespace |
| `list pods -A` | **Forbidden** | Pod list query is at **cluster scope**; a RoleBinding is insufficient |
| `list namespaces` | **Forbidden** | `namespaces` resource is cluster-scoped |
| `get secrets -n rbac-scope-lab` | **Forbidden** | Default `view` **does not** allow reading Secrets |

These values assume the cluster uses standard RBAC, built-in `view` has not been extended, and the subject receives no other grants. If results differ, check **effective permissions** rather than immediately concluding Kubernetes is violating scope.

### 6.2. RoleBinding does not grant a ClusterRole's cluster-scoped rules

Suppose a ClusterRole has both:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list"]
```

When a RoleBinding in `payments` points to this ClusterRole:

- `get/list pods` permission can be granted in `payments`.
- `get/list nodes` permission **is not granted via that RoleBinding** because Node is cluster-scoped.

This is the key difference: **a ClusterRole containing cluster-scoped rules does not turn a RoleBinding into a ClusterRoleBinding**.

### 6.3. Reusing a ClusterRole across multiple namespaces

An organization has a shared ClusterRole `read-workload-status` and creates:

```text
ClusterRole read-workload-status
  ├─ RoleBinding in namespace payments -> SA payments/monitor
  ├─ RoleBinding in namespace finance  -> SA finance/auditor
  └─ RoleBinding in namespace search   -> SA search/operator
```

Three Bindings allow **reusing the same definition** without granting cluster-wide access. You do not need to duplicate identical Roles in each namespace.

However, when the shared ClusterRole changes to add verbs/resources, **every namespace binding it** may gain those new permissions. Therefore, changes to a shared ClusterRole also require change review and an inventory of affected bindings.

## 7. ClusterRoleBinding to ClusterRole: can grant cluster-wide permissions

### 7.1. Node read-only example (do not apply)

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: fleet-node-reader
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: fleet-node-reader-binding
subjects:
  - kind: ServiceAccount
    name: inventory
    namespace: platform
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: fleet-node-reader
```

This is a **permission analysis sample; do not run in the lab** because creating ClusterRole/ClusterRoleBinding is a cluster-level change. If granted, SA `platform/inventory` can read Nodes across the entire cluster per the rule.

A ClusterRoleBinding **cannot be used to point to a namespaced Role**. Its `roleRef.kind` must be `ClusterRole`.

### 7.2. ClusterRoleBinding does not automatically include `cluster-admin`

A ClusterRoleBinding to `fleet-node-reader` above only grants `get/list/watch nodes`. It **does not** grant deleting Pods or reading all Secrets because the ClusterRole does not contain those rules.

The scale of permissions depends on the **rule set**, not just the Binding type. However, because of its cluster-wide scope, a seemingly read-only grant can still expose topology, node addresses, labels, and metadata that require control.

### 7.3. ClusterRoleBinding for namespaced resources also opens every namespace

If a ClusterRole only has `get/list pods`, a ClusterRoleBinding to that ClusterRole can grant the SA:

```text
get/list pods in namespace payments
get/list pods in namespace finance
get/list pods in namespace search
list pods across all namespaces (/api/v1/pods)
```

A RoleBinding to the **same ClusterRole** only grants access in the namespace containing the RoleBinding. Therefore, when granting permissions to manage a single app, choosing RoleBinding is the less-privileged design.

### 7.4. Can grant broad permissions to a group without listing each ServiceAccount

A ClusterRoleBinding with `subjects: [{kind: Group, name: system:serviceaccounts}]` affects the group encompassing **all ServiceAccounts in the cluster**. This is a very broad grant even without listing individual Pods.

Another example is `system:authenticated`, which includes many authenticated principals. Do not attach sensitive data permissions to these groups; audit every ClusterRoleBinding and group meaning before making changes.

## 8. Structure of RBAC rules and easily overlooked details

### 8.1. `apiGroups`

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list"]
  - apiGroups: ["apps"]
    resources: ["deployments", "statefulsets"]
    verbs: ["get", "list"]
  - apiGroups: ["batch"]
    resources: ["jobs", "cronjobs"]
    verbs: ["get", "list"]
  - apiGroups: ["autoscaling"]
    resources: ["horizontalpodautoscalers"]
    verbs: ["get", "list"]
```

This is a `rules` snippet. Do not write `apiGroups: ["v1"]` to read Pods. For CRDs, use the actual group and resource returned by API discovery.

### 8.2. `verbs` are API operations, not kubectl subcommand names

| Verb | Typical effect | Notes |
| --- | --- | --- |
| `get` | Read **one** object by name | Does not automatically grant `list` |
| `list` | List objects in scope | Does not automatically grant `watch` |
| `watch` | Watch changes via API | Can provide continuous information |
| `create` | Create an object | Can be dangerous for Pod/RoleBinding/TokenRequest |
| `update` | Replace an object or subresource via HTTP PUT | Needs exact subresource permission if the request uses it |
| `patch` | Partially modify an object | `kubectl rollout restart` typically needs `patch` on Deployment |
| `delete` | Delete one object | Does not automatically grant `deletecollection` |
| `deletecollection` | Delete a collection of objects via API | Dangerous if scope/selector is wrong |

In practice, one `kubectl` command may need multiple permissions: e.g., `kubectl apply` creates or patches/updates; `kubectl logs` needs `get pods/log` rather than just `get pods`; `kubectl exec` uses the `pods/exec` subresource with a verb depending on client/protocol, usually requiring `create`.

### 8.3. Subresources are separate permissions

```yaml
# Excerpt in Role.rules, e.g., only allowing reading Pod logs
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

`get pods` does not automatically grant `get pods/log`; similarly `pods/exec`, `pods/portforward`, `deployments/scale`, and `deployments/status` are subresources that may require separate verbs.

**Caution:** `pods/exec` or `pods/portforward` permissions can create an access path to data/credentials inside a workload, going beyond the safe level of an "observation" permission. Do not add them just because developers want convenient debugging.

### 8.4. `resourceNames` and verb limitations

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-config"]
    verbs: ["get"]
```

This permission restricts `get` to the exact ConfigMap name. For `list/watch`, `resourceNames` enforcement requires the request to use a compatible `metadata.name` field selector; therefore, **do not** assume regular `list` works just because the Role has `resourceNames`. The lab uses `get` to keep things simple and clear.

For `create`, the server does not yet know the object name in a compatible way before authorization, so `resourceNames` is not a general tool for restricting `create` by name. Use admission policies or another design to restrict `create` if needed.

### 8.5. Non-resource URLs

A ClusterRole can grant permissions for non-resource URLs via `nonResourceURLs`, such as API status endpoints:

```yaml
# Excerpt of ClusterRole.rules, do not apply
rules:
  - nonResourceURLs:
      - /healthz
      - /readyz
    verbs: ["get"]
```

These are permissions in **non-resource request scope**, not tied to a namespace. A namespaced RoleBinding does not grant non-resource URL permissions the way a ClusterRoleBinding does. Some discovery/health endpoints may already have default permissions granted by Kubernetes to principals or groups per cluster configuration; check actual effective permissions.

## 9. `kubectl get -n` and `-A` are two different authorization scopes

### 9.1. API URLs clarify scope

```text
GET /api/v1/namespaces/payments/pods
    -> list pods in the payments namespace

GET /api/v1/namespaces/finance/pods
    -> list pods in the finance namespace

GET /api/v1/pods
    -> list pods at cluster scope (all namespaces)

GET /api/v1/namespaces
    -> list Namespace objects, which are themselves cluster-scoped

GET /api/v1/nodes
    -> list Node objects, cluster-scoped
```

If an SA has a RoleBinding granting `list pods` in `payments`:

- `kubectl get pods -n payments` can succeed.
- `kubectl get pods -n finance` can return `Forbidden`.
- `kubectl get pods -A` can return `Forbidden` because it is a **cluster-wide query**, not the client stitching together per-namespace list commands.
- `kubectl get namespaces` can return `Forbidden` because it requires permissions on the `namespaces` resource.

Even if an SA has RoleBindings in **multiple** namespaces, it still does not necessarily have permission for a cluster-scoped `list pods` request. It can list each namespace it was granted and aggregate on the **client**, which is different from `get pods -A` permission.

### 9.2. Command-to-permission mapping table

| Command | Primary resource and verb | Scope |
| --- | --- | --- |
| `kubectl get pod x -n payments` | `get pods` | `payments` |
| `kubectl get pods -n payments` | `list pods` | `payments` |
| `kubectl get pods -A` | `list pods` | Cluster scope |
| `kubectl get namespace payments` | `get namespaces` | Cluster scope |
| `kubectl get nodes` | `list nodes` | Cluster scope |
| `kubectl get pvc -n payments` | `list persistentvolumeclaims` | `payments` |
| `kubectl get pv` | `list persistentvolumes` | Cluster scope |
| `kubectl logs pod/x -n payments` | `get pods/log` (may need Pod metadata depending on client) | `payments` |
| `kubectl rollout restart deployment/x -n payments` | `patch deployments` | `payments` |
| `kubectl scale deployment/x -n payments` | `update deployments/scale` or equivalent per API/client | `payments` |

Some commands require additional discovery/get permissions that vary across client/server versions. When encountering `Forbidden`, read the **resource, subresource, verb, and namespace in the actual error** instead of guessing from command wording.

### 9.3. kubeconfig default namespace does not change RBAC

`kubectl config set-context --current --namespace=payments` only changes the **default namespace the client sends in requests**. It **does not** grant any extra permissions.

Similarly, `kubectl -n finance ...` only changes where the API request is directed. If the principal has no Binding in `finance`, changing the `-n` flag will not bypass authorization.

## 10. ServiceAccount, User, Group, and RoleBinding subjects

### 10.1. Subject types

```yaml
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: rbac-scope-lab
  - kind: User
    name: team.lead@example.invalid
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: project-observers
    apiGroup: rbac.authorization.k8s.io
```

This is a **sample snippet**, not meant to be applied. A ServiceAccount subject requires the exact namespace; User/Group are identities supplied by the authentication system, **not Kubernetes User/Group resources you can create directly with `kubectl create user`**.

### 10.2. ServiceAccount identity

An SA `config-reader` in `rbac-scope-lab` is identified as:

```text
system:serviceaccount:rbac-scope-lab:config-reader
```

Groups may include:

```text
system:serviceaccounts
system:serviceaccounts:rbac-scope-lab
system:authenticated
```

Binding to `system:serviceaccounts` can affect far more identities than binding to a single specific SA. It is especially dangerous when placed in a ClusterRoleBinding with a ClusterRole having broad rules.

### 10.3. The namespace in `subjects` does not determine scope

With RoleBinding:

```yaml
metadata:
  namespace: finance
subjects:
  - kind: ServiceAccount
    name: importer
    namespace: payments
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
```

The `view` permissions on namespaced resources (if granted) are in **`finance`**, even though the subject lives in `payments`. Do not invert this logic when auditing access.

### 10.4. Authentication and RBAC authorization do not replace each other

A valid SA token lacking permissions → typically HTTP 403. Missing/expired/wrong-audience token → may be HTTP 401. API timeout or TLS error → check network/CA rather than concluding the Role is wrong.

A valid token for a low-privilege SA cannot turn itself into `cluster-admin` simply by setting `namespace=default` or changing a Host header. However, permissions to create Pods/exec or manage a powerful ServiceAccount can be an indirect privilege-escalation path requiring review beyond ordinary "list/get read" access.

## 11. Built-in ClusterRoles and limitations when using `view`, `edit`, `admin`

### 11.1. Standard roles

| Common ClusterRole | General purpose | Warning |
| --- | --- | --- |
| `view` | View many namespaced resources; normally lacks permission to read Secrets or modify workloads | Scope depends on Binding; can be extended via aggregation |
| `edit` | Modify many namespaced resources | Can read Secrets and modify Pods; very broad for an application |
| `admin` | Manage many namespaced resources and certain RBAC permissions within a namespace | Not synonymous with `cluster-admin`; still subject to escalation checks |
| `cluster-admin` | Very broad permissions across resources/non-resource URLs | Do not use for ordinary applications or labs |

Default ClusterRoles are **real rule sets that must be inspected on the specific cluster**. Kubernetes/administrators may extend them via CRDs and aggregation; do not assume this table is an immutable contract across all versions.

### 11.2. RoleBinding to `view` is suitable for namespace observation

For a team that only needs to view workloads in `payments`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-observers
  namespace: payments
subjects:
  - kind: Group
    name: payments-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
```

This binding does not grant permission to read Pods in `finance` or list Nodes just because the ClusterRole is named `view`. Still, `view` is usually broader than needed for **an application that only reads a ConfigMap by name**, so apps should use a narrow Role.

### 11.3. Aggregated ClusterRoles can change

A ClusterRole with `aggregationRule` can aggregate rules from other ClusterRoles by labels. System `view`/`edit`/`admin` can be extended to view an operator's CustomResources.

Consequences:

- A RoleBinding to `view` can gain new permissions to view namespaced CRDs as the cluster changes.
- Reviews must examine the **currently aggregated rules**, not just an original manifest.
- Do not directly edit the built-in `view` ClusterRole to "fix permissions" in one namespace; it affects every binding using that role.

### 11.4. Why not grant `edit` for debugging?

`edit` can typically modify Pods/Deployments, read Secrets under default rules, and create paths to leverage credentials of ServiceAccounts in the namespace. Even when attached only via a RoleBinding, it carries significant security risk **within that namespace**.

If a user needs logs, grant `get pods/log`; if they need `get pods`, grant exact get/list as needed. `edit` is not a "lightweight debug" role.

## 12. Verifying permissions with `kubectl auth can-i`

### 12.1. Distinguish the current principal

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s auth can-i get pods -n rbac-scope-lab
kubectl --context=kind-lab-k8s auth can-i list pods -n rbac-scope-lab
kubectl --context=kind-lab-k8s auth can-i list nodes
kubectl --context=kind-lab-k8s auth can-i list pods --all-namespaces
```

**Without `--as`**, these commands check the permissions of the **user/credential currently active in kubeconfig**. If that user is an admin, every command may return `yes` even if the Pod's ServiceAccount has zero permissions.

### 12.2. Impersonation when the user is granted permission

Someone with appropriate `impersonate` permissions can ask the API to check as another principal:

```bash
# Run only if your organization has granted the corresponding impersonate permission.
kubectl --context=kind-lab-k8s auth can-i get \
  configmap/lab-config -n rbac-scope-lab \
  --as=system:serviceaccount:rbac-scope-lab:config-reader

kubectl --context=kind-lab-k8s auth can-i get \
  configmap/peer-config -n rbac-scope-peer \
  --as=system:serviceaccount:rbac-scope-lab:config-reader

kubectl --context=kind-lab-k8s auth can-i list nodes \
  --as=system:serviceaccount:rbac-scope-lab:config-reader
```

If `Forbidden` occurs due to missing impersonation, **do not grant yourself impersonate/cluster-admin**. Distinguish between the checker **not being allowed to impersonate** and the authorization outcome of the target subject.

### 12.3. Nuance: groups during impersonation

When using `--as=system:serviceaccount:...`, the real SA's **groups** may not automatically be included in the impersonated request identically to when the SA token authenticates. If permissions are granted through `system:serviceaccounts:<namespace>` or `system:authenticated`, the result may differ from a Pod using a real token.

Simulating groups accurately may require the corresponding `--as-group` **and permission to impersonate those groups as well**, which not everyone is allowed to do. Therefore, testing with a **token in a real lab Pod** can yield authentication/authorization evidence closer to reality without requiring broad impersonation privileges.

### 12.4. `auth can-i --list` has limitations

`kubectl auth can-i --list -n payments` can provide a list of effective permissions via `SubjectAccessReview`/`SelfSubjectRulesReview`, but it is not a complete guarantee in every authorization system, especially when rules depend on external conditions.

Do not screenshot a `can-i --list` table and declare every action guaranteed allowed; for sensitive access, test the specific request with exact verb/resource/name/namespace and audit bindings.

## 13. Lab A — Classifying existing resources and bindings (read-only)

Lab A **does not create or delete resources**. Use an authorized dev/lab cluster and replace the `kind-lab-k8s` context with your real context.

### 13.1. Preflight

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s api-resources --namespaced=true
kubectl --context=kind-lab-k8s api-resources --namespaced=false
```

Pick two namespaced resources such as `pods`, `configmaps` and two cluster-scoped resources such as `nodes`, `namespaces`. Write down the corresponding API URLs or commands.

### 13.2. Read an authorized RoleBinding

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE get rolebindings
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get rolebinding BINDING_NAME -o yaml
```

Replace `APP_NAMESPACE` and `BINDING_NAME` with real data. Answer:

1. **Which namespace** does the Binding belong to?
2. Does `subjects` contain User, Group, or ServiceAccount?
3. Is `roleRef.kind` Role or ClusterRole?
4. If ClusterRole, does the Binding grant rights outside the namespace?
5. Which rules does the Role/ClusterRole actually contain? Are `pods/log` or `secrets` included?

Do not edit another team's Binding yourself if you discover overly broad permissions; report to the owner/platform per procedure.

### 13.3. Read a ClusterRoleBinding if granted permission

```bash
kubectl --context=kind-lab-k8s get clusterrolebindings
kubectl --context=kind-lab-k8s \
  get clusterrolebinding APPROVED_BINDING -o yaml
```

If RBAC does not allow cluster-wide reading, stop this section. A user may have permission to read RoleBindings in a namespace without being allowed to list ClusterRoleBindings — that is **an exact demonstration of scope**.

### 13.4. Analysis table

| Object inspected | Namespace | `roleRef.kind` | Subject | Rights scope per Binding |
| --- | --- | --- | --- | --- |
| RoleBinding A | `payments` | Role | SA A | `payments` |
| RoleBinding B | `payments` | ClusterRole | Group B | `payments` (for namespaced resources) |
| ClusterRoleBinding C | No namespace | ClusterRole | SA C | Cluster per rules |
| ClusterRole D | No namespace | Not applicable | Unbound | **No rights by itself** |

**Lab A is complete** when you can explain why a RoleBinding referencing a ClusterRole does not turn into cluster-wide permissions.

## 14. Lab B — Two namespaces, one ServiceAccount, and verifying HTTP 200/403

Lab B creates controlled resources only inside `rbac-scope-lab` and `rbac-scope-peer`. It does not create ClusterRoles/ClusterRoleBindings, does not use sensitive Secrets, and requires no permissions to modify Nodes or production namespaces.

### 14.1. Safety prerequisites

- A **dev/lab** cluster whose API server is reachable from Pods, with working CNI/DNS.
- Permission to create **two dedicated namespaces** and ServiceAccount, Role/RoleBinding, ConfigMap, and Pod objects within the lab namespaces.
- Ability to pull `python:3.12-alpine`; enough quota for one small Pod.
- No broad policies granting `default`/all SAs overly wide permissions, or you know how to interpret unexpected results.
- Do not use these namespaces if they already exist and have another owner.

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i create namespaces
kubectl --context=kind-lab-k8s get namespace rbac-scope-lab
kubectl --context=kind-lab-k8s get namespace rbac-scope-peer
```

Both `get namespace` commands are expected to return `NotFound` **before creation**; if a name already exists, **stop and verify ownership**. `NotFound` is not an unsafe error in this preflight.

### 14.2. Create namespaces

```bash
kubectl --context=kind-lab-k8s create namespace rbac-scope-lab
kubectl --context=kind-lab-k8s create namespace rbac-scope-peer
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  auth can-i create roles.rbac.authorization.k8s.io
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  auth can-i create rolebindings.rbac.authorization.k8s.io
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  auth can-i create serviceaccounts
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  auth can-i create pods
```

If you lack permission to operate, do not try to escalate permissions; continue only with the reading lab. The `rbac-scope-peer` namespace is used **as a cross-namespace control**, with no RoleBinding granted to the reader.

### 14.3. ConfigMaps in both namespaces

Save `rbac-scope-configmaps.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-config
  namespace: rbac-scope-lab
data:
  mode: "safe-read"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: peer-config
  namespace: rbac-scope-peer
data:
  mode: "peer-should-not-be-readable"
```

The ConfigMaps contain only dummy data and no sensitive information. Creating them gives the test **two real objects** rather than pointing to non-existent objects.

### 14.4. Create SA, Role, and RoleBinding

Save `rbac-scope-reader.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: rbac-scope-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-lab-config
  namespace: rbac-scope-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-config-reader
  namespace: rbac-scope-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: rbac-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-lab-config
```

Apply with server dry-run first:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-configmaps.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-configmaps.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-reader.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-reader.yaml

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get serviceaccount config-reader
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get role read-lab-config -o yaml
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get rolebinding bind-config-reader -o yaml
```

If RoleBinding creation is rejected by Kubernetes due to **RBAC privilege escalation prevention**, do not bypass it with `cluster-admin`; check your own permissions and organizational policy. Someone permitted to create RoleBindings cannot automatically bind **any** permission they do not already hold.

### 14.5. An API-checking script that never prints tokens

Save `rbac-scope-check-script.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rbac-scope-check-script
  namespace: rbac-scope-lab
data:
  check.py: |
    import os
    import ssl
    import sys
    from pathlib import Path
    from urllib.error import HTTPError
    from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

    root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
    token = (root / "token").read_text(encoding="utf-8").strip()
    tls_context = ssl.create_default_context(cafile=str(root / "ca.crt"))
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=tls_context))
    base = "https://kubernetes.default.svc"
    mode = os.environ["CHECK_MODE"]

    own_config = "/api/v1/namespaces/rbac-scope-lab/configmaps/lab-config"
    peer_config = "/api/v1/namespaces/rbac-scope-peer/configmaps/peer-config"
    own_pods = "/api/v1/namespaces/rbac-scope-lab/pods"
    peer_pods = "/api/v1/namespaces/rbac-scope-peer/pods"
    all_namespaces = "/api/v1/namespaces"
    all_pods = "/api/v1/pods"
    own_secrets = "/api/v1/namespaces/rbac-scope-lab/secrets"

    tests = {
        "reader": [
            ("own configured ConfigMap", own_config, 200),
            ("peer ConfigMap", peer_config, 403),
            ("list own Pods", own_pods, 403),
            ("list Namespaces", all_namespaces, 403),
        ],
        "default": [
            ("own configured ConfigMap", own_config, 403),
            ("peer ConfigMap", peer_config, 403),
            ("list Namespaces", all_namespaces, 403),
        ],
        "viewer": [
            ("list own Pods", own_pods, 200),
            ("list peer Pods", peer_pods, 403),
            ("list all Pods", all_pods, 403),
            ("list Namespaces", all_namespaces, 403),
            ("list own Secrets", own_secrets, 403),
        ],
    }

    if mode not in tests:
        print("Unknown test mode")
        sys.exit(2)

    passed = True
    for label, path, expected in tests[mode]:
        request = Request(base + path, headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        })
        try:
            with opener.open(request, timeout=10) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        except Exception as error:
            print("Transport/client error:", type(error).__name__)
            sys.exit(2)
        print(label + ": HTTP " + str(status)
              + " (expected " + str(expected) + ")")
        if status != expected:
            passed = False
    print("RBAC_SCOPE_TEST=" + ("PASS" if passed else "FAIL"))
    sys.exit(0 if passed else 1)
```

The script reads the token **only in container memory** and calls the API server over HTTPS with the mounted CA; it never prints the token, Authorization header, Pod/Secret lists, or ConfigMap content. `ProxyHandler({})` avoids routing internal API requests through environment HTTP proxies.

**Note:** HTTP 403 is meaningful when the Pod actually runs and token/HTTPS work. If all tests return 401/timeout, the cause may be token audience, DNS, API Service, or NetworkPolicy; the result **does not yet** prove RBAC scope.

### 14.6. Two Pods using the reader and default ServiceAccounts

Save `rbac-scope-test-pods.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reader-check
  namespace: rbac-scope-lab
  labels:
    lesson: rbac-scope
    identity: reader
spec:
  serviceAccountName: config-reader
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: checker
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: CHECK_MODE
          value: "reader"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: code
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: code
      configMap:
        name: rbac-scope-check-script
---
apiVersion: v1
kind: Pod
metadata:
  name: default-check
  namespace: rbac-scope-lab
  labels:
    lesson: rbac-scope
    identity: default
spec:
  # No serviceAccountName declared -> uses the namespace's default SA.
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: checker
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: CHECK_MODE
          value: "default"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: code
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: code
      configMap:
        name: rbac-scope-check-script
```

Apply:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-check-script.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-check-script.yaml

kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-test-pods.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-test-pods.yaml

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pods -o wide
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod reader-check \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod default-check \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Wait for both Pods to reach `Succeeded` or `Failed` and read logs; if stuck in `Pending`/`ContainerCreating`, inspect Pod Events/image pull rather than blaming RBAC:

```bash
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod reader-check default-check

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  logs pod/reader-check -c checker
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  logs pod/default-check -c checker

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod reader-check \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod default-check \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

### 14.7. Expected results and how to conclude

| Test from Pod | `reader-check` | `default-check` | Meaning |
| --- | --- | --- | --- |
| GET `lab-config` in `rbac-scope-lab` | **200** | **403** | Only reader has the name-specific namespaced grant |
| GET `peer-config` in `rbac-scope-peer` | **403** | **403** | No Binding in the peer namespace |
| LIST Pods in `rbac-scope-lab` | **403** | Not tested | Reader is only allowed to GET one ConfigMap |
| LIST Namespace objects | **403** | **403** | This is a cluster-scoped resource |
| Script exit code | `0` if all match expected | `0` if all match expected | Each Pod verifies its own identity |

If `reader-check` gets HTTP 200 in peer, inspect other RoleBindings/ClusterRoleBindings, SA groups, or authorization plugins. If `default-check` gets HTTP 200 on its own config, the namespace is not "clean" per the lab's assumption — investigate permissions, **do not** treat a mismatch with theory as an RBAC bug itself.

**Evidence to record:** Pod `serviceAccountName`, Role/RoleBinding YAML, request path/verb, HTTP status, and exit code. Do not save tokens.

## 15. Lab C — RoleBinding to ClusterRole `view` still has no cluster-wide permissions

Lab C is performed **after Lab B** in `rbac-scope-lab`. It **does not modify ClusterRole `view`** and does not create a ClusterRoleBinding; it only creates a **namespaced** SA and RoleBinding.

### 15.1. Inspect built-in `view` first

If granted permission to read ClusterRoles:

```bash
kubectl --context=kind-lab-k8s get clusterrole view -o yaml
```

Verify that `view` grants `list pods` on namespaced resources while **not granting `list secrets`**, and understand that the role can be extended by the aggregation controller. If the cluster has customized `view` too broadly or does not allow inspection, **skip Lab C**; do not use a built-in role without evaluating it first.

### 15.2. Create SA and RoleBinding referencing `view`

Save `rbac-scope-viewer.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: namespace-viewer
  namespace: rbac-scope-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-namespace-viewer
  namespace: rbac-scope-lab
subjects:
  - kind: ServiceAccount
    name: namespace-viewer
    namespace: rbac-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
```

**Key point to observe:** `roleRef.kind: ClusterRole`, yet the `kind` of the granting resource is `RoleBinding`. Therefore, the privilege scope remains the Binding's namespace. If Kubernetes blocks the user from binding a ClusterRole whose permissions they do not fully hold (privilege escalation prevention), stop; do not escalate permissions to force the lab to pass.

### 15.3. Create the test Pod using the same script

Save `rbac-scope-viewer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: viewer-check
  namespace: rbac-scope-lab
  labels:
    lesson: rbac-scope
    identity: viewer
spec:
  serviceAccountName: namespace-viewer
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: checker
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: CHECK_MODE
          value: "viewer"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: code
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: code
      configMap:
        name: rbac-scope-check-script
```

Apply once prior checks pass:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-viewer.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-viewer.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f rbac-scope-viewer-pod.yaml
kubectl --context=kind-lab-k8s apply \
  -f rbac-scope-viewer-pod.yaml

kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pod viewer-check -o wide
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  logs pod/viewer-check -c checker
```

Read the logs after the Pod finishes running; if there are no logs yet or the Pod is Pending, check `describe pod`.

### 15.4. Expected results

```text
list own Pods: HTTP 200 (expected 200)
list peer Pods: HTTP 403 (expected 403)
list all Pods: HTTP 403 (expected 403)
list Namespaces: HTTP 403 (expected 403)
list own Secrets: HTTP 403 (expected 403)
RBAC_SCOPE_TEST=PASS
```

Interpretation table:

| What is verified | Actual permission grant |
| --- | --- |
| LIST Pods in the Binding's namespace | `view` via RoleBinding grants namespaced permissions there |
| LIST Pods in another namespace | Not granted |
| LIST Pods across the whole cluster | Not granted by a RoleBinding alone |
| LIST Namespace objects | Cluster-scoped, not granted by a RoleBinding alone |
| LIST Secrets even in the Binding's namespace | Default `view` does not grant reading Secrets |

**Do not use the success of `list own pods` as proof that `viewer` has cluster-wide permissions.** The negative controls against peer and cluster scope are the focus of Lab C.

## 16. Troubleshooting RBAC by scope and preventing privilege escalation

### 16.1. `Forbidden` errors contain vital information

An illustrative API error:

```text
pods is forbidden:
User "system:serviceaccount:payments:reader"
cannot list resource "pods" in API group ""
in the namespace "finance"
```

Read in order:

1. Which principal is the authenticated **User**?
2. Is the `verb` `list` or `get`?
3. What are the resource and API group?
4. Is the target namespace `finance` or a cluster-scoped permission?
5. Where is the Binding granting permissions to that principal located?
6. Does the rule match the resource/subresource/verb?

Do not fix this by creating a `cluster-admin` ClusterRoleBinding. It may simply be missing a RoleBinding in the `finance` namespace if the application is **actually** approved to view that data.

### 16.2. Scenario table

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| `get pods -n payments` OK, `-n finance` 403 | Binding is only in `payments` | Verify requirement; if needed, create a separate Binding in `finance` |
| `get pods -n payments` OK, `get pods -A` 403 | Cluster-wide list is not granted by a RoleBinding | Query each allowed namespace or request reviewed cluster-wide permission |
| `get namespace payments` 403 | `namespaces` is cluster-scoped | Needs a ClusterRoleBinding with matching rule if truly required |
| `get pv` 403, `get pvc -n payments` OK | PV is cluster-scoped, PVC is namespaced | Distinguish API scope and grant matching permissions |
| Role has right rule yet Pod gets 403 | Missing/wrong RoleBinding subject/wrong namespace | Check RoleBinding metadata/`roleRef` |
| RoleBinding to `view` yet `get secrets` 403 | Default `view` does not allow Secrets | Do not open Secrets if the app only needs observation |
| `get pods` OK yet `kubectl logs` 403 | Missing `get pods/log` | Grant the exact subresource needed |
| `kubectl exec` 403 | Missing `pods/exec` with matching verb | Review risk; do not grant casually |
| `kubectl rollout restart` 403 | Missing `patch deployments` | Consider release operator permissions, not app runtime |
| `kubectl scale` 403 | Missing appropriate `deployments/scale` permission | Grant to appropriate HPA/controller/release principal |
| `get nodes` 403 despite RoleBinding to ClusterRole | Node is cluster-scoped | RoleBinding does not grant cluster-scoped permissions |
| `get secrets` unexpectedly 200 | Another binding, group, or customized role | Audit effective grants, prefer narrowing |
| `auth can-i` says yes, Pod gets 403 | Checking human kubeconfig principal | Impersonate when permitted or test inside a Pod |
| `auth can-i --as` differs from real Pod | Different groups/impersonation or token context | Check group grants and actual token authn |
| Creating RoleBinding gets 403 | Privilege escalation prevention / `bind` permissions | Review RBAC granting workflow; do not bypass |
| Deleted RoleBinding yet SA retains permissions | Another RoleBinding/ClusterRoleBinding exists | Inventory all grants and groups |
| Pod token gets HTTP 401 | Authentication/audience/rotation | Do not jump to blaming RBAC |
| API timeout/TLS failed | DNS, NetworkPolicy, CA, or API server | Isolate network/TLS first |
| Accessing CRD gets 403 | API group/resource differs from core | Check `kubectl api-resources` and rule group |

### 16.3. `escalate`, `bind`, and anti-self-escalation controls

Kubernetes validates creating/modifying Roles/ClusterRoles and creating Bindings to prevent users from granting themselves permissions beyond what they currently hold unless permitted via `escalate` or `bind` mechanisms.

For example, having `create rolebindings` permission **does not automatically** allow binding `cluster-admin` to yourself. Likewise, having `update roles` does not automatically allow adding verbs you do not hold.

However, **these checks should not be treated as the sole defense**. Permissions to create/modify Pods/Deployments, use a powerful ServiceAccount, view Secrets, or exec into a container holding a token can create indirect privilege-escalation paths. RBAC design must consider **workload abuse potential**, not just creating RoleBindings.

### 16.4. `roleRef` in a Binding cannot be changed arbitrarily

In Kubernetes, a RoleBinding/ClusterRoleBinding's `roleRef` is **immutable**. Switching a Binding from Role A to Role B normally requires deleting and recreating the Binding under a change process, or creating a new controlled Binding.

Do not patch `roleRef` in production expecting it to succeed in one go. Replacing a Binding can interrupt permissions for multiple clients; inventory principals, plan application, monitor, and prepare rollback.

### 16.5. Non-resource URLs and API discovery

A principal may be allowed to query certain API discovery endpoints or `/healthz` due to system ClusterRoleBindings. That **does not** mean the principal can read Nodes/Secrets. When auditing `kubectl get --raw`, distinguish non-resource URLs from resource requests like `/api/v1/namespaces/...`.

## 17. Least-privilege design and RBAC governance

### 17.1. Workflow from business requirement to grant

A pre-grant runbook:

1. Record the **principal**: exact User/Group/ServiceAccount, and the SA's namespace if applicable.
2. List the **API actions actually needed**: group, resource, subresource, verb, name.
3. Determine **resource scope** via API discovery: namespaced or cluster-scoped?
4. If only one namespace is needed, prefer **Role + RoleBinding** or a **reviewed ClusterRole + RoleBinding**.
5. If multiple specific namespaces are needed, consider **separate RoleBindings in each namespace**.
6. Only use **ClusterRoleBinding** if cluster-scoped resources or across-all-namespaces operations are genuinely required.
7. Avoid `verbs: ["*"]`, `resources: ["*"]`, Secrets access, `pods/exec`, or role mutation unless clearly justified.
8. Verify rights via `can-i` with the right principal when authorized, then with a real request from a Pod/test identity.
9. Audit additional Group/ClusterRoleBindings and look for unintended permissions.
10. Roll out via GitOps/change review; monitor for `403`, incidents, owners, and rollback.

### 17.2. When one application needs two namespaces

If a collector only needs to view Pods in `payments` and `finance`, there are two common approaches:

- **One ClusterRole** with `get/list/watch pods`, and **two RoleBindings** in `payments` and `finance` pointing to the same source SA.
- Two equivalent Roles, one in each namespace with its corresponding RoleBinding.

A ClusterRoleBinding is not required. Granting a ClusterRoleBinding opens permissions across **every namespace** if the role has `list pods`, exceeding the two-namespace requirement.

### 17.3. When cluster-level resources are truly needed

A platform operator needing to view Node/StorageClass status may require a ClusterRole and **ClusterRoleBinding** with corresponding read-only rules. Separate responsibilities:

- App SA reading its own ConfigMap: namespaced RoleBinding.
- Platform monitor reading Nodes: read-only Node ClusterRoleBinding.
- Controller creating/modifying cluster-scoped resources: write ClusterRoleBinding is very sensitive, requiring hardening and dedicated review.

Do not grant cluster-wide permissions to an application Pod simply because it runs in the `kube-system` namespace; that namespace **does not automatically give a principal `cluster-admin` privileges**.

### 17.4. Risks of wildcards and wildcard subresources

```yaml
# Anti-pattern: do not apply
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

This rule is extremely broad and can expand in the future as new CRDs/APIs are installed. Do not use it as a temporary fix for a `Forbidden` error.

Even `resources: ["pods/*"]` or `pods/exec` carries far greater risk than `get pods`. Specify exact subresource names and only the verbs the business logic truly needs.

### 17.5. Auditing and detecting scope violations

A safety check system should alert on:

- New ClusterRoleBindings for `system:serviceaccounts`, `system:authenticated`, or `cluster-admin`.
- RoleBindings pointing to broad ClusterRoles like `edit`/`admin` for app SAs outside expected owners.
- Additions of `secrets`, `pods/exec`, `serviceaccounts/token`, `roles/clusterroles`, or wildcard verbs.
- Changes to aggregated ClusterRoles giving existing RoleBindings new rights.
- New permissions extending beyond the namespaces a workload actually needs.
- Anomalous API audit calls for `list secrets`, `get nodes`, or `list pods -A` from an app SA.

RBAC auditing must accompany SA inventory, Pod templates, admission, token rotation, and NetworkPolicy. RBAC does not stop an application from calling external HTTP services.

## 18. Lab cleanup and self-assessment exercises

### 18.1. Cleanup by ownership

Before deleting resources:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n rbac-scope-lab \
  get pods,serviceaccounts,configmaps,roles,rolebindings
kubectl --context=kind-lab-k8s -n rbac-scope-peer \
  get configmaps,pods,roles,rolebindings
kubectl --context=kind-lab-k8s get namespace rbac-scope-lab
kubectl --context=kind-lab-k8s get namespace rbac-scope-peer
```

**Only if both namespaces were created exclusively for this lesson, contain no one else's data/workloads, and you have deletion permission**:

```bash
kubectl --context=kind-lab-k8s delete namespace rbac-scope-lab
kubectl --context=kind-lab-k8s delete namespace rbac-scope-peer
```

Deleting a namespace deletes **every namespaced resource** inside it, not just the objects created for the lesson. If any namespace is shared, **do not delete that namespace**; only delete owner-verified resources with a specific plan. Never delete ClusterRole `view`, ClusterRoleBindings, system RBAC, or the `default` SA.

### 18.2. Exercise 1 — Choosing the Binding type

App `payments/reader` needs `list pods` in `payments`, without needing other namespaces. Should you use a RoleBinding or ClusterRoleBinding? Can ClusterRole `view` be reused, and what is the risk of broader permissions than intended?

### 18.3. Exercise 2 — ClusterRole is not automatically a cluster-wide grant

A ClusterRole has the rule `list pods`. Team A creates a RoleBinding in `search` pointing to that ClusterRole. Team B claims the SA will read every namespace. Explain the misconception using the Role/Binding model and an example API URL.

### 18.4. Exercise 3 — Resource scope

In the list `pods`, `deployments.apps`, `persistentvolumes`, `persistentvolumeclaims`, `nodes`, `namespaces`, `storageclasses`, and `roles`, classify each as namespaced or cluster-scoped. Why does `kubectl get ns payments` require different permissions from `kubectl get pods -n payments`?

### 18.5. Exercise 4 — `-n` vs. `-A`

An SA has `list pods` in `payments` and `finance` via two RoleBindings. Both `kubectl get pods -n payments` and `-n finance` succeed. Will `kubectl get pods -A` definitely succeed? State the difference between a cluster-wide request and client-side per-namespace aggregation.

### 18.6. Exercise 5 — Cross-namespace subject

An SA `payments/reports-reader` is referenced by a RoleBinding in `finance` pointing to ClusterRole `view`. Which namespace do the granted permissions apply to? Does a Pod in `payments` need to change `serviceAccountName` to `finance`?

### 18.7. Exercise 6 — Log reading permissions

A Role has `get pods`, yet `kubectl logs` returns 403. Which subresource and verb are needed? Is `pods/exec` a safe alternative just for reading logs?

### 18.8. Exercise 7 — Permissions on Secrets

An application team wants to use built-in `edit` "to modify deployments and view logs." Analyze the risks regarding Secrets permissions, Pod modification, and ServiceAccount tokens. Design a minimal replacement Role for the tasks they actually need.

### 18.9. Exercise 8 — Confusing User and ServiceAccount

`kubectl auth can-i get secrets -n payments` returns `yes` with the admin's kubeconfig, yet Pod `payments/api` gets 403. Why is there no contradiction? What requirements and group caveats apply when using impersonation?

### 18.10. Exercise 9 — RoleBinding to a ClusterRole with Nodes rule

A ClusterRole has `list pods` and `list nodes`. A RoleBinding in `apps` points to it. For an SA with only that Binding, which requests can be allowed? Why can a RoleBinding not be used to grant `list nodes`?

### 18.11. Exercise 10 — Managing two namespaces

A monitor only needs `get/list pods` in `payments` and `fraud`, and must not read other namespaces. Propose a reusable ClusterRole and two RoleBindings instead of a ClusterRoleBinding. How would you run a negative test in a third namespace?

### 18.12. Exercise 11 — Privilege escalation

A developer has `create rolebindings` in a namespace but does not hold `cluster-admin`. They attempt to bind ClusterRole `cluster-admin` to their SA and are denied. Explain the `bind`/`escalate` mechanism conceptually and the indirect escalation risks via `pods/exec`/Secrets.

### 18.13. Exercise 12 — GET permission by name

A Role has `resourceNames: ["lab-config"]` and `verbs: ["get"]`. Predict permissions for GET `lab-config`, GET `other-config`, LIST ConfigMaps, WATCH ConfigMaps, and GET `lab-config` in another namespace. Which verbs cannot be inferred from `get`?

### 18.14. Exercise 13 — Auditing broad RoleBindings

A ClusterRoleBinding points to `system:serviceaccounts`, and the role has `get/list secrets`. Analyze affected subjects, data at risk, how to inventory permissions, and a safe narrowing plan that does not disrupt legitimate controllers.

### 18.15. Exercise 14 — Designing a production runbook

The `inventory` application reports `Forbidden` on `list pods -A` after the team only granted a RoleBinding to `view` in the `inventory` namespace. Write a runbook covering context, SA identity, API scope, Role/ClusterRole/Binding, actual requirements, `auth can-i`, positive/negative tests, monitoring, and rollback. Do not propose a `cluster-admin` ClusterRoleBinding.

## 19. Summary and references

- **Role** is a rule set in a single namespace; **ClusterRole** is a cluster-defined rule set that can describe namespaced/cluster-scoped/non-resource URL permissions.
- **RoleBinding** grants permissions for namespaced resources **within the Binding's namespace**, whether `roleRef` is a Role or a ClusterRole.
- **ClusterRoleBinding** grants permissions per the ClusterRole at cluster scope, which can cover all namespaces and cluster-scoped resources.
- **A ClusterRole does not grant permissions by itself.** There must be a Binding to a subject; the Binding type determines the grant scope.
- **`pods`, `configmaps`, `deployments`, and `PVC` are typically namespaced; `nodes`, `namespaces`, `PV`, and `StorageClass` are cluster-scoped.** Use API discovery to verify specific resources.
- **`kubectl get pods -n A` is not the same as `kubectl get pods -A`.** A RoleBinding in A does not grant cluster-wide Pod listing.
- **`get` does not imply `list/watch`; `pods/log`, `pods/exec`, and `deployments/scale` are subresources** that may require separate verbs.
- **`view`/`edit`/`admin` are built-in ClusterRoles**, but scope still depends on the Binding; `view` does not read Secrets by default, and `edit` is usually broader than application needs.
- **RBAC is allow-only and additive.** Unexpected permissions may come from another RoleBinding, a ClusterRoleBinding via SA/group, or built-in permissions.
- **`auth can-i` without `--as` checks the current kubeconfig's permissions.** Impersonation requires its own permission and must consider group context; test Pods using real tokens provide complementary value.
- **Do not grant `cluster-admin` to fix a Forbidden error.** Analyze principal, verb, resource, namespace, and required grant; consider privilege-escalation protections.
- **Safe operations:** use dedicated lab namespaces, do not modify cluster-level RBAC, verify allow/deny at the right scope, make changes through the source of truth, and clean up by ownership.

### Official Documentation

- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/)
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Organizing Cluster Access Using kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/)
- [Kubernetes — API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)
- [Kubernetes — Impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation)
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)
