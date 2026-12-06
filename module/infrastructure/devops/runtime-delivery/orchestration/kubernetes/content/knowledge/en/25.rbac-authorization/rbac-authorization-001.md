# Role, ClusterRole, RoleBinding, and ClusterRoleBinding

## 1. Why distinguish between "defining permissions" and "granting permissions"?

An application in the `orders` namespace needs to call the Kubernetes API to read the list of its own Pods. The operator wants to grant `get/list/watch pods`, but **not** allow the application to read Secrets, modify Deployments, run commands inside Pods, or see Pods in other namespaces. This is the **Role-Based Access Control (RBAC)** problem: controlling who can perform which operations on which Kubernetes API resources, and at what scope.

Kubernetes has four core RBAC resources that are easily confused because their names look similar:

1. **`Role`:** declares permission rules, bound to **a single namespace**.
2. **`ClusterRole`:** declares permission rules at **cluster-wide scope**; can be used for cluster-scoped resources or reused for namespaced resources.
3. **`RoleBinding`:** attaches a Role **or ClusterRole** to a user/group/ServiceAccount, but for permissions on namespaced resources, it **only takes effect within the RoleBinding's namespace**.
4. **`ClusterRoleBinding`:** attaches a **ClusterRole** to a user/group/ServiceAccount at **cluster-wide** scope corresponding to the granted rules.

**Fundamental distinction:** `Role` and `ClusterRole` **describe rules**; `RoleBinding` and `ClusterRoleBinding` **grant those rules to identities**. Creating a Role alone without a binding grants no permissions to any user. Creating a binding that references the wrong Role also fails to produce the intended permissions.

An easy-to-remember example:

```text
Namespace: orders

ServiceAccount orders/pod-reader
             │ subject
             ▼
RoleBinding orders/read-pods
             │ roleRef
             ▼
Role orders/pods-read-only
             │ rules
             ▼
    get/list/watch core/pods
    ONLY in the orders namespace
```

This lesson belongs to the **RBAC Authorization** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The overall goal is to understand Kubernetes orchestration mechanisms from Pod, Deployment, and Service to networking, storage, scheduling, RBAC, and autoscaling; and to practice deploying, updating, monitoring, and troubleshooting workloads following **desired state** and **safe operations** principles.

### Learning Objectives

After this lesson, you will be able to:

- Accurately explain the scope of the four object types and the difference between role definition and role assignment.
- Choose `RoleBinding → Role`, `RoleBinding → ClusterRole`, or `ClusterRoleBinding → ClusterRole` depending on the requirement.
- Read `rules.apiGroups`, `resources`, `verbs`, `resourceNames`, `nonResourceURLs`, and `subjects`.
- Distinguish `pods` permissions from `pods/log`, `pods/exec`, and `deployments/scale`.
- Detect bindings that unintentionally open cross-namespace or cluster-wide permissions, including bindings through groups.
- Explain that RBAC is an **additive allow** model, with no standard deny rule to override an allow.
- Practice a lab in two namespaces with a Pod-reading ServiceAccount, then optionally test a ClusterRole/ClusterRoleBinding **on an approved dedicated lab cluster**.
- Verify permissions and troubleshoot 403 Forbidden errors without granting yourself `cluster-admin` or exposing ServiceAccount tokens.

## 2. Where does RBAC sit in the API flow?

A client, such as `kubectl` or an application inside a Pod, sends an HTTPS request to `kube-apiserver`. The API server authenticates the credentials and determines the `username` and `groups`, then applies authorization. RBAC is a common authorizer in that process.

```mermaid
flowchart TD
    C["kubectl / Pod / controller"] --> A["kube-apiserver: authentication"]
    A --> I["UserInfo: username, groups, extras"]
    I --> Q{"Authorization"}
    R["Role or ClusterRole: rules"] --> B["RoleBinding / ClusterRoleBinding"]
    B --> Q
    Q -->|"Not allowed"| D["403 Forbidden"]
    Q -->|"Allowed"| AD["Admission if applicable to operation"]
    AD -->|"Object violates policy"| REJ["Rejected by admission"]
    AD -->|"Valid"| API["API processing / persistence"]
    API --> K["Controller reconciliation"]
```

**Authentication is not authorization.** A valid ServiceAccount token helps the API server identify the workload's identity, but it does not automatically grant permission to read Secrets. **Authorization is also not admission:** having permission to create a Pod does not guarantee being allowed to create a privileged Pod in a namespace protected by Pod Security Admission.

RBAC controls **Kubernetes API requests**. It does not directly control user HTTP requests to an application through a Service/Ingress/Gateway, nor does it replace NetworkPolicy, application TLS, or authentication mechanisms inside the backend.

### 2.1. Components of a permission check

When a client calls the API, the authorizer may evaluate:

| Attribute | Example | Effect |
| --- | --- | --- |
| Identity | `system:serviceaccount:orders:pod-reader` | Authenticated subject |
| Groups | `system:serviceaccounts:orders` | Can receive permissions through a binding to the group |
| Verb | `get`, `list`, `watch`, `create`, `patch`... | Action that must be allowed |
| API group | `""` (core), `apps`, `batch` | Avoids confusing Pod with Deployment |
| Resource | `pods`, `secrets`, `deployments` | Resource type |
| Subresource | `pods/log`, `pods/exec`, `deployments/scale` | Requires its own matching rule |
| Namespace | `orders` | Scope when the resource is namespaced |
| Resource name | `api-123` | Can be used to restrict certain operations |
| Non-resource URL | `/healthz`, `/metrics` | A separate permission category from Kubernetes resources |

A RoleBinding for `list pods` in `orders` does not answer "do you have permission to read Pods in `payments`?"; that is a different request because **namespace is an authorization attribute**.

## 3. The four objects and their impact scope

### 3.1. Quick comparison table

| Resource | Is the object itself namespaced? | Contains `rules`? | Contains `subjects` and `roleRef`? | Permission grant scope |
| --- | --- | --- | --- | --- |
| **Role** | **Yes** | **Yes** | No | Namespaced resources within the Role's namespace |
| **ClusterRole** | **No** | **Yes** | No | Definition used for cluster-scoped resources, namespaced resources, or non-resource URLs |
| **RoleBinding** | **Yes** | No | **Yes** | Namespaced permissions within the **binding's namespace** |
| **ClusterRoleBinding** | **No** | No | **Yes** | ClusterRole permissions applied **cluster-wide** according to the rules |

**A ClusterRole does not automatically grant cluster-wide permissions.** What determines the effective scope is the **binding type**. For example, a ClusterRole with a rule to read Pods referenced by a RoleBinding in `orders` still only grants permission to read Pods **in `orders`**.

### 3.2. Matrix of valid relationships

| Binding | Valid `roleRef.kind` | Meaning |
| --- | --- | --- |
| RoleBinding `orders/read-local` | `Role` | Uses a Role belonging to the same `orders` namespace |
| RoleBinding `orders/read-shared` | `ClusterRole` | Uses the ClusterRole's rules but grants permissions for namespaced resources **only in `orders`** |
| ClusterRoleBinding `read-global` | `ClusterRole` | Grants the ClusterRole's rules at cluster-wide scope |
| ClusterRoleBinding | `Role` | **Invalid** |

There is no way for a `RoleBinding` in namespace A to point to a **Role in namespace B**. `roleRef` has no `namespace` field to do that. If you want to reuse rules across multiple namespaces, use a **ClusterRole**, then create a **separate RoleBinding** in each namespace where permissions are needed.

### 3.3. Diagram of the three ways to grant permissions

```mermaid
flowchart LR
    S1["SA orders/reader"] --> RB1["RoleBinding orders/rb1"]
    RB1 --> R1["Role orders/read-pods"]
    S2["SA orders/reader"] --> RB2["RoleBinding payments/rb2"]
    RB2 --> CR1["ClusterRole read-pods-template"]
    S3["SA orders/reader"] --> CRB["ClusterRoleBinding global"]
    CRB --> CR2["ClusterRole read-pods-template"]
    R1 --> O["Pods in orders"]
    CR1 --> P["Pods in payments"]
    CR2 --> ALL["Pods in all namespaces"]
```

The diagram shows **the effect when those resources exist and the authorizer applies properly**. Each branch is a separate option; this is not a recommendation to grant all three bindings to a single real ServiceAccount.

## 4. Role: defining permissions scoped to a single namespace

A `Role` always exists within a single namespace. For example, an application in `orders` only needs to view Pods:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Breakdown:

- `apiGroups: [""]` selects the **core API group** — where Pod, Service, Secret, and ConfigMap live.
- `resources: ["pods"]` targets only Pods, **not all workload types**.
- `verbs: ["get", "list", "watch"]` allows reading a single Pod, listing them, and watching for changes.
- `metadata.namespace: orders` restricts the scope of the Role object.
- Without a RoleBinding yet, **no subject receives permissions** from this resource alone.

### 4.1. A Role can cover multiple API groups/resources

Example of a Role for an operations automation tool that observes Deployments and Services in one namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-read-only
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
```

Distinguish `apiGroups: [""]` from `apiGroups: ["apps"]`. Do not add `secrets` just because they share the core API group: **the API group is not the entire allowed resource scope**.

### 4.2. Log and exec permissions do not come with Pod permissions

Example granting only log viewing:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

`pods/log` is a **subresource** separate from `pods`. To run `kubectl exec`, you need to evaluate permissions on `pods/exec` (usually the `create` verb depending on the protocol/client in use) — that is a sensitive permission because it allows executing code inside a container. Do not add `pods/exec` or `verbs: ["*"]` for someone who only needs to observe logs.

| Purpose | Resource/subresource | Common verb |
| --- | --- | --- |
| `kubectl get pod NAME` | `pods` | `get` |
| `kubectl get pods` | `pods` | `list` |
| `kubectl get pods -w` | `pods` | `list`/`watch` depending on request |
| `kubectl logs POD` | `pods/log` | `get` |
| `kubectl exec POD -- ...` | `pods/exec` | Usually `create`; varies by client/protocol |
| `kubectl port-forward POD` | `pods/portforward` | Subresource permission, usually `create` |
| `kubectl scale deployment NAME` | `deployments/scale` | `get`/`update` or `patch` depending on operation |
| `kubectl delete pod NAME` | `pods` | `delete` |

An HTTP GET does not always correspond to `get` in RBAC: a `GET` on a Pod collection is checked as `list`; `watch` is a separate operation. Read the actual error message when a tool/client uses a different subresource or protocol.

### 4.3. What can `resourceNames` restrict?

A Role can restrict certain actions to named objects:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get", "update", "patch"]
```

This rule is useful for a controller that only needs to read/modify **ConfigMap `app-settings`**. However, there are important limitations:

- `resourceNames` **cannot reliably restrict `create` behavior by name**, because a resource creation request typically does not yet have a resource name as an authorization attribute to match against.
- For `list`/`watch` with `resourceNames`, the client must use a **matching `metadata.name` field selector** so authorization can verify the name; `kubectl get configmaps` without a field selector is not allowed by default.
- `resourceNames` does not make a resource immutable and does not replace admission validation.
- For resources with dynamic names such as Pods generated by a Deployment, hardcoding `resourceNames` may be impractical.

Example request to read a specific ConfigMap:

```bash
kubectl --context LAB_CONTEXT -n orders get configmap app-settings
```

Do not write a Role with `resourceNames: ["*"]` thinking it restricts names; wildcards have a different meaning and should be avoided when not needed.

## 5. ClusterRole: a cluster-scoped rule set that does not grant permissions by itself

`ClusterRole` is a **cluster-scoped** object, so its `metadata` **has no namespace**. It has three common categories of use:

1. Granting permissions on **cluster-scoped resources** such as `nodes`, `namespaces`, `persistentvolumes`, or `clusterroles` when attached by a ClusterRoleBinding.
2. Defining permissions for **namespaced resources** such as `pods`, which can be granted in **one namespace** via a RoleBinding or **every namespace** via a ClusterRoleBinding.
3. Defining permissions for **non-resource URLs** such as `/healthz` or `/metrics` in RBAC when bound appropriately at cluster scope.

### 5.1. Reusable ClusterRole for reading Pods

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: workload-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

This is a **rule definition**, with no subject granted permissions yet. It can be used in two ways:

```text
ClusterRole workload-pod-reader
        ├── RoleBinding in the orders namespace
        │      → get/list/watch Pods ONLY in orders
        ├── RoleBinding in the payments namespace
        │      → get/list/watch Pods ONLY in payments
        └── ClusterRoleBinding
               → get/list/watch Pods in ALL namespaces
```

**Do not create a ClusterRoleBinding just because a service needs the same permissions in two namespaces.** Two namespace-scoped RoleBindings have a smaller blast radius.

### 5.2. ClusterRole for cluster-scoped resources

Example of reading only a specific namespace name:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: inspect-lab-namespace
rules:
  - apiGroups: [""]
    resources: ["namespaces"]
    resourceNames: ["rbac-a-lab"]
    verbs: ["get"]
```

`namespaces` is a cluster-scoped resource, so **a RoleBinding in a namespace cannot grant permission to read a Namespace object** from this ClusterRole in a namespaced way. To actually grant permission for `get namespace/rbac-a-lab`, an appropriate **ClusterRoleBinding** or another organizational authorization mechanism is required.

Because namespace metadata can sometimes reveal architecture/tenant details, only grant `get` for the exact names needed; **do not grant cluster-wide `list namespaces` to every workload by default**.

### 5.3. Non-resource URLs

A ClusterRole can also contain:

```yaml
rules:
  - nonResourceURLs: ["/healthz"]
    verbs: ["get"]
```

This snippet is **only a rules excerpt**, not a standalone manifest. These are permissions for URLs not tied to Kubernetes resources, unlike `resources: ["pods"]`. Non-resource URL permissions operate at cluster scope; **a namespaced RoleBinding is not the way to grant them**. The cluster/API server may have other default discovery/health permissions, which should be verified with the actual authorizer.

### 5.4. ClusterRole aggregation

Kubernetes supports **ClusterRole aggregation** via `aggregationRule`: a controller can merge rules from ClusterRoles whose labels match a selector into an aggregated ClusterRole. Several default user-facing roles such as `admin`, `edit`, and `view` are extended using aggregation in typical systems.

Structural example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: illustrative-aggregated-observer
aggregationRule:
  clusterRoleSelectors:
    - matchLabels:
        rbac.example.test/aggregate-to-observer: "true"
rules: []
```

This is an **illustrative template; do not apply it to a real cluster**. The aggregation controller manages the rules of an aggregated role. **Do not arbitrarily add `rbac.authorization.k8s.io/aggregate-to-edit/view/admin` labels** to a ClusterRole with sensitive permissions: doing so can unexpectedly escalate the default permissions of many subjects.

### 5.5. Default ClusterRoles and auto-reconciliation

Kubernetes typically creates several default ClusterRoles/ClusterRoleBindings, such as for discovery or system controllers, and has a mechanism to auto-populate/reconcile default permissions in certain cases. ClusterRoles prefixed with `system:` typically serve the control plane.

**Do not modify or delete system roles/bindings** to run a lab or "clean up" RBAC. Such changes can break the scheduler, kubelet, controllers, or API discovery; some permissions are also auto-reconciled when `kube-apiserver` starts. For default roles like `view`/`edit`, inspect their actual rules on your cluster version before binding them — they may be broader than your workload needs.

## 6. RoleBinding: granting a Role or ClusterRole within a single namespace

### 6.1. Binding a Role to a ServiceAccount in the same namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

Reading each part:

- `metadata.namespace: orders`: **where the namespaced permissions are granted**.
- `subjects[]`: the human or workload receiving the permissions. A ServiceAccount is identified by **name and namespace**.
- `roleRef.kind: Role` and `roleRef.name: pod-observer`: a Role in the **same `orders` namespace**.
- `roleRef.apiGroup: rbac.authorization.k8s.io`: API group of the RBAC role reference.

The RoleBinding example does not automatically create the `pod-reader` ServiceAccount or the `pod-observer` Role if they do not exist yet. Related resources must be created/verified with proper permissions, namespace, and lifecycle.

### 6.2. Binding a ClusterRole in a namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: shared-reader-for-payments
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: workload-pod-reader
```

This is a valid pattern: **a RoleBinding in `payments`** references a **cluster-scoped ClusterRole**, while the subject is a **ServiceAccount located in `orders`**. The effect of the namespaced permissions in the ClusterRole applies **only within the `payments` namespace**.

This does not move the ServiceAccount to another namespace or automatically grant permission to create new Pods. It only allows API requests that satisfy the ClusterRole's rules and the RoleBinding's scope.

### 6.3. Subjects can be User, Group, or ServiceAccount

Example of a RoleBinding with user/group identities provided by an external authentication system:

```yaml
subjects:
  - kind: User
    name: alice@example.test
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: team-observers
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
```

This is only an **illustrative `subjects` snippet**. User/group names must **exactly match the identity that `kube-apiserver` receives from the authenticator**, not necessarily an alias in kubeconfig. Kubernetes does not have a standard `User` resource for creating users like ServiceAccounts.

For a ServiceAccount subject, `apiGroup` can be omitted/left unset per the API; for User/Group, use `rbac.authorization.k8s.io`. A wrong `kind`, namespace, or group name can cause a binding to exist yet **have no effect on the intended identity**.

### 6.4. `roleRef` is immutable after binding creation

An important operational point: the `roleRef` of a RoleBinding/ClusterRoleBinding **cannot be changed directly** after creation. If a binding initially points to `Role/pod-observer` and you want to switch it to `ClusterRole/workload-pod-reader`, the API will typically reject updating this field.

You must review and **delete/recreate the binding properly** under change control if you genuinely want to change `roleRef`; doing so can cause a brief permission interruption. `subjects` can be edited with appropriate RBAC permissions, though changing subjects can also grant or revoke permissions for other identities. Do not experiment with changing `roleRef` on production RBAC without a plan.

## 7. ClusterRoleBinding: cluster-wide permissions and blast radius risk

`ClusterRoleBinding` is a cluster-scoped resource. It references a **ClusterRole** and grants permissions according to the ClusterRole's rules across **all applicable namespaces**, as well as for cluster-scoped resources or non-resource URLs covered by the rules.

Example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: all-namespaces-pod-reader
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: workload-pod-reader
```

**DO NOT apply this example in a multi-namespace or production environment just for learning.** If ClusterRole `workload-pod-reader` allows `get/list/watch pods`, this ClusterRoleBinding grants ServiceAccount `orders/pod-reader` the ability to observe Pods **in every namespace**, potentially exposing workload metadata/topology and sensitive information in Pod specs.

### 7.1. With the same ClusterRole, how much can two bindings differ in permissions?

| Configuration | `list pods` request in `orders` | In `payments` | In another new namespace |
| --- | --- | --- | --- |
| RoleBinding in `orders` → pod reader ClusterRole | **Allowed** | Not by this binding | Not by this binding |
| Two RoleBindings in `orders` and `payments` → same ClusterRole | **Allowed** | **Allowed** | Not by these two bindings |
| ClusterRoleBinding → same ClusterRole | **Allowed** | **Allowed** | **Allowed** |

These rows assume **no other binding/authorizer** grants additional permissions and that subject/roleRef are valid. The table illustrates the effect of **the bindings under consideration**, not a guarantee of the outcome for the entire cluster.

### 7.2. When is a ClusterRoleBinding needed?

Only consider it when a component has a legitimate, verified need for **cluster-wide permissions**, for example:

- A controller observing namespaced resources across **all namespaces**, while still restricting verbs/resources.
- A component that needs to read **cluster-scoped** resources such as `nodes` or specific Namespace names.
- API discovery/health mechanisms or infrastructure operators with approved non-resource URL permissions.

There must be an owner, restricted verbs/resources, auditing, credential rotation procedures, periodic reviews, and revocation capability. **Avoid binding broad groups** such as `system:authenticated` or `system:serviceaccounts` to a ClusterRole with sensitive permissions.

### 7.3. Do not confuse ClusterRoleBinding with Kubernetes admin permissions

A ClusterRoleBinding does not always mean `cluster-admin`. The **actual permission level** is the rule set of the referenced ClusterRole. A ClusterRoleBinding that only grants `get namespaces` for two lab `resourceNames` is **far narrower** than a ClusterRoleBinding pointing to `cluster-admin`.

Conversely, a RoleBinding in a single namespace pointing to the `edit` ClusterRole can still be very powerful within that namespace. **Scope and rules must be inspected together**; never infer severity from the resource kind name alone.

## 8. RBAC rules: allow-only, additive, wildcards, subresources, and privileges

### 8.1. RBAC has no deny rules to override allow

Standard Kubernetes RBAC is a **set of allow rules**. If a ServiceAccount receives `get pods` from binding A and `list secrets` from binding B, binding C with an empty Role or a ConfigMap-read-only Role **cannot revoke** the `list secrets` permission.

Simple model:

\[
\text{Effective RBAC permissions}
=\bigcup_{\text{matching binding}}\text{rules of the referenced role}.
\]

Cluster-wide authorization results may also be affected by other configured authorizers. Do not assume an RBAC deny policy exists just because `kubectl auth can-i` returns `no`.

### 8.2. Wildcards are an expanding attack surface

Compare:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

with:

```yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

The second pattern expands dramatically, covering resources/subresources the design team may not have enumerated or new resource types introduced after installing CRDs. **Do not use wildcards to fix a specific 403 error.** Read the exact missing `verb`, `apiGroup`, and `resource`, then grant only what is needed.

### 8.3. Secret and workload permissions are sensitive permissions

`get/list/watch secrets` grants access to Secret data that may contain credentials. Base64 in `Secret.data` **is not security encryption**.

In addition, permissions to **create/modify Pods or Deployments** can allow someone to run a process using a ServiceAccount or mount Secrets in the same namespace, leading to indirect access to sensitive data. Therefore, verifying that a subject lacks `get secrets` is **not enough** to conclude it cannot obtain sensitive data by another path.

`pods/exec`, `pods/attach`, and `pods/portforward` also need separate review because they can grant access to running processes and networks.

### 8.4. `bind`, `escalate`, and preventing self-escalation

Kubernetes RBAC includes checks designed to restrict **privilege escalation** via creating/modifying Roles or bindings:

- When creating/modifying a Role/ClusterRole with rules exceeding the permissions the actor currently holds, the actor is normally blocked unless conditions are met and they hold the appropriate `escalate` permission.
- When creating a binding to a role the actor is not permitted to grant, they must normally satisfy existing permission checks or hold the `bind` permission on that role.

The **`bind` and `escalate`** verbs are very sensitive; they are **not** routine debugging permissions. Someone with `create rolebindings` **is not automatically allowed to bind `cluster-admin` to themselves**. Conversely, overly broad `bind` can create serious privilege-escalation paths.

Therefore, assign RBAC management permissions with role separation, manage changes via GitOps/review, and do not arbitrarily create RoleBindings to high-privilege roles when only Pod read access is needed.

### 8.5. `impersonate` is also a special permission

`kubectl --as=USER` or `--as-group=GROUP` sends an **impersonation** request to the API server. The current identity must be **allowed to impersonate** that subject/group. Do not grant yourself broad `impersonate users/groups/serviceaccounts` permissions for a lab.

`kubectl auth can-i --as=...` can be useful for administrators already granted impersonation, but it is **not a credential-free way to check ServiceAccount permissions** for regular users. The lab below uses a **real Pod** running under the target ServiceAccount.

### 8.6. Commonly missed permissions during troubleshooting

| Purpose | Resource and API group | Notes |
| --- | --- | --- |
| View Pod | Core `pods` | `get`/`list` |
| View logs | Core `pods/log` | Separate `get` |
| Run exec | Core `pods/exec` | Usually `create`, very sensitive |
| View Events | Core `events` or `events.k8s.io` group | Check actual cluster version/API group |
| Observe Deployment | `apps/deployments` | Not in the core group |
| Scale Deployment | `apps/deployments/scale` | Separate subresource |
| Read Secret | Core `secrets` | Requires data exposure review |
| View Node | Core `nodes` | Cluster-scoped, grant via appropriate ClusterRoleBinding |
| View ConfigMap | Core `configmaps` | `resourceNames` can restrict `get` |
| Access CRD | The custom resource's own group | Role rules must specify the exact API group/plural resource |

Use only the permissions needed for the operational task. **There is no default reason to grant `*` when only a single subresource is denied.**

## 9. How to choose among the four resources for each scenario

### 9.1. Decision matrix

| Need | Rule definition | How to grant | Reason |
| --- | --- | --- | --- |
| App Pod only reads Pods in `orders` | Role in `orders` | RoleBinding in `orders` | Narrowest by namespace |
| Multiple teams share the same read-only permission set, each in its own namespace | Shared ClusterRole | RoleBinding **per namespace** | Reuses rules without opening the whole cluster |
| ServiceAccount A needs to read Pods in namespace B | Role in B or shared ClusterRole | RoleBinding in **B**, subject SA in **A** | The binding's namespace determines scope |
| Controller genuinely needs to list Pods in **all namespaces** | ClusterRole | ClusterRoleBinding | This is a broad cross-namespace permission; requires review |
| Component needs `get nodes` | ClusterRole | ClusterRoleBinding | `nodes` is cluster-scoped |
| User needs to read logs in one namespace | Role or ClusterRole | RoleBinding in that namespace | Grant `pods/log` specifically, do not grant `exec` |
| Team wants to "deny" someone bound to a broad role | Do not create a deny Role | **Revoke/edit the existing allow binding** | RBAC does not support priority-based deny |
| Auto-created Pod is rejected by PSA | Not solved by RBAC | Fix the Pod/admission policy appropriately | Authorization and admission are different |

### 9.2. One binding can grant permissions to multiple subjects

RoleBinding example:

```yaml
subjects:
  - kind: Group
    name: team-orders-observers
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: pod-reader
    namespace: orders
```

Both the group and the ServiceAccount can receive the **same rule set** through that binding. If one subject no longer needs permissions, update/delete the appropriate binding and check **other bindings that might also grant similar permissions**.

### 9.3. Why must default groups be governed?

A ServiceAccount typically belongs to groups such as `system:serviceaccounts` and `system:serviceaccounts:<namespace>`; an authenticated user typically belongs to `system:authenticated` under standard mechanisms. Binding a broad-privilege ClusterRole to these groups can **grant permissions to many workloads/users**, not just a single service.

For shared clusters, prefer specific subject bindings, narrow namespaces, namespaced RoleBindings, and audit checks. Inspect existing bindings before assuming a newly created ServiceAccount has no permissions at all.

## 10. Lab Part A: Role + RoleBinding in isolated namespaces

### 10.1. Objectives and safety boundaries

We create **two namespaces**: `rbac-a-lab` and `rbac-b-lab`. A ServiceAccount `rbac-a-lab/pod-reader` is granted `get/list/watch pods` **only in A**. A Python Pod uses a projected ServiceAccount token to send API requests over HTTPS **verifying the CA** and logs only the **HTTP status**, without logging tokens or response bodies.

**Initial verification test set:**

| Request from Pod `pod-reader` | Expected result |
| --- | --- |
| `list pods` in `rbac-a-lab` | **200** |
| `list pods` in `rbac-b-lab` | **403** |
| `list secrets` in `rbac-a-lab` | **403** |
| `get namespace/rbac-a-lab` | **403** |
| `list namespaces` cluster-wide | **403** |

These expected 403 results assume **no other binding/authorizer** grants broad permissions to the new ServiceAccount. If an unexpected 200 occurs, do not print the response body; investigate default bindings/cluster policies before considering the lab a PASS.

**Execute only on an authorized lab cluster.** Namespaces `rbac-a-lab` and `rbac-b-lab` must be newly created for this lab; if they already belong to someone else, pick new names and update manifests, URLs, and commands consistently. Do not run this lab in production or use production ServiceAccounts.

### 10.2. Preflight

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace rbac-a-lab
kubectl --context LAB_CONTEXT get namespace rbac-b-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

`LAB_CONTEXT` is a placeholder that must be replaced with the real context. `NotFound` from the two `get namespace` commands is normal if they do not exist yet.

Minimum operator permissions for the lab typically include creating namespaces and ServiceAccounts, Roles, RoleBindings, and Pods within the lab scope. Running `auth can-i` after creating the namespaces helps verify these permissions. **Do not grant `cluster-admin` just to test authorization**, or modify system ClusterRoles/ClusterRoleBindings.

### 10.3. Minimal manifest with real testing

Save as `rbac-basic-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: rbac-a-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Namespace
metadata:
  name: rbac-b-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-reader
  namespace: rbac-a-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: local-pod-reader
  namespace: rbac-a-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: grant-local-pod-reader
  namespace: rbac-a-lab
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: rbac-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: local-pod-reader
---
apiVersion: v1
kind: Pod
metadata:
  name: rbac-api-probe
  namespace: rbac-a-lab
  labels:
    app: rbac-api-probe
spec:
  serviceAccountName: pod-reader
  automountServiceAccountToken: true
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: python:3.12-alpine
      command: ["python", "-u", "-c"]
      args:
        - |
          import ssl
          import time
          from pathlib import Path
          from urllib import request, error

          api = "https://kubernetes.default.svc"
          root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
          ctx = ssl.create_default_context(cafile=str(root / "ca.crt"))
          paths = [
              ("pods-A", "/api/v1/namespaces/rbac-a-lab/pods"),
              ("pods-B", "/api/v1/namespaces/rbac-b-lab/pods"),
              ("secrets-A", "/api/v1/namespaces/rbac-a-lab/secrets"),
              ("namespace-A", "/api/v1/namespaces/rbac-a-lab"),
              ("namespaces-list", "/api/v1/namespaces"),
          ]
          while True:
              token = (root / "token").read_text(encoding="utf-8").strip()
              for label, path in paths:
                  req = request.Request(
                      api + path,
                      headers={"Authorization": "Bearer " + token},
                      method="GET",
                  )
                  try:
                      with request.urlopen(req, context=ctx, timeout=5) as resp:
                          print(label + ": HTTP " + str(resp.status), flush=True)
                  except error.HTTPError as exc:
                      print(label + ": HTTP " + str(exc.code), flush=True)
                  except Exception as exc:
                      print(label + ": transport/TLS " +
                            type(exc).__name__, flush=True)
              print("---", flush=True)
              time.sleep(20)
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 150m
          memory: 160Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Security design of the lab:**

- The ServiceAccount does not automount tokens by default; **only the probe Pod** enables automount because it needs to call the Kubernetes API.
- The token is re-read from the projected volume on every loop to align with token rotation; **it is never printed**, and no Secret body is ever written to logs.
- `ssl.create_default_context(cafile=...)` verifies the API server certificate rather than disabling TLS verification.
- The Pod runs non-root, drops all capabilities, uses `seccompProfile: RuntimeDefault`, and has a read-only root filesystem. It has small CPU/memory requests/limits and creates no NodePort/LoadBalancer/Ingress.
- Python only issues HTTP GET requests and **never logs or displays the response body**, even if a request is unexpectedly allowed.
- If the cluster has a NetworkPolicy blocking egress to `kubernetes.default.svc`/DNS, a transport error will occur instead of 403; verify the network path rather than loosening RBAC to fix a network error.

### 10.4. Apply and observe

```bash
kubectl --context LAB_CONTEXT apply -f rbac-basic-lab.yaml
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  describe role local-pod-reader
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  describe rolebinding grant-local-pod-reader
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  wait --for=condition=Ready pod/rbac-api-probe --timeout=180s
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  logs pod/rbac-api-probe -c probe --tail=30
```

Expected log output for one cycle:

```text
pods-A: HTTP 200
pods-B: HTTP 403
secrets-A: HTTP 403
namespace-A: HTTP 403
namespaces-list: HTTP 403
---
```

**Explanation:** The RoleBinding in A grants the ServiceAccount `list pods` permission in A, so the API returns 200. Even though the probe Pod is running in A, sending a request to B is **a different authorization check** and is denied without a binding in B.

If the Pod returns 403 when calling `pods-A`, inspect the token/RoleBinding/subject and authorizers. If the Pod returns 200 when calling `secrets-A`, **stop and investigate** because Secret read permission is outside the design. Never use response bodies for testing purposes.

## 11. Lab Part B: using a ClusterRole via RoleBinding without opening the entire cluster

This part is **optional**; run it only on an **isolated test cluster where you are allowed to create ClusterRoles**, not on a shared cluster. It illustrates the case where a ClusterRole holds common rules, while the **RoleBinding sets the scope**.

### 11.1. Additional manifest

Save as `rbac-reuse-clusterrole-lab.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: rbac-lab-shared-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: rbac-lab-b-pod-reader
  namespace: rbac-b-lab
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: rbac-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: rbac-lab-shared-pod-reader
```

Once ClusterRole creation permission is verified on an isolated lab cluster only:

```bash
kubectl --context LAB_CONTEXT apply -f rbac-reuse-clusterrole-lab.yaml
kubectl --context LAB_CONTEXT get clusterrole rbac-lab-shared-pod-reader -o yaml
kubectl --context LAB_CONTEXT -n rbac-b-lab \
  describe rolebinding rbac-lab-b-pod-reader
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  logs pod/rbac-api-probe -c probe --tail=30
```

Expected results after the next Python probe loop runs:

| Request | Before RoleBinding in B | After RoleBinding in B |
| --- | --- | --- |
| `pods-A` | 200 | **200** |
| `pods-B` | 403 | **200** |
| `secrets-A` | 403 | **403** |
| `namespace-A` | 403 | **403** |
| `namespaces-list` | 403 | **403** |

Key takeaway: **the ClusterRole is cluster-scoped, but the RoleBinding grants Pod permissions only in B**. A ClusterRoleBinding is not needed to let a ServiceAccount read Pods in **two specific namespaces**: you can place a RoleBinding in each namespace.

If namespace B has its own admission policy, reading the Pod API collection is still an authorization check and does not automatically bypass admission or NetworkPolicy.

### 11.2. Why not take a "quick shortcut" with ClusterRoleBinding?

If you replace RoleBinding B with a ClusterRoleBinding pointing to `rbac-lab-shared-pod-reader`, ServiceAccount A could gain `list pods` **across the entire cluster**, not just in B. On a multi-tenant cluster, this could expose metadata in unrelated namespaces. **Do not use broad permission grants as a quick fix for a 403.**

## 12. Lab Part C: narrow ClusterRoleBinding for a cluster-scoped resource

Run this part only if you are on an **isolated, disposable lab cluster**, have permission to create/delete ClusterRoles and ClusterRoleBindings, and the administrator allows testing cluster-scoped permissions. Do not apply this manifest on a production cluster or shared cluster.

### 12.1. Manifest restricting `get` to exactly two Namespaces

Save as `rbac-clusterrolebinding-lab.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: rbac-lab-namespaces-get
rules:
  - apiGroups: [""]
    resources: ["namespaces"]
    resourceNames: ["rbac-a-lab", "rbac-b-lab"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: rbac-lab-namespaces-get-binding
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: rbac-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: rbac-lab-namespaces-get
```

**Limitations of the manifest:**

- The ClusterRole specifies `resourceNames` for only the two lab Namespaces and only the `get` verb.
- The ClusterRoleBinding targets **one specific ServiceAccount**, without binding a cluster-wide group.
- Because `namespaces` is a cluster-scoped resource, granting this permission via a ClusterRoleBinding is appropriate.
- No `list namespaces`, no `get secrets`, and no permission to create/modify Namespaces.

Apply **only in an isolated lab cluster**:

```bash
kubectl --context LAB_CONTEXT apply -f rbac-clusterrolebinding-lab.yaml
kubectl --context LAB_CONTEXT get clusterrole rbac-lab-namespaces-get -o yaml
kubectl --context LAB_CONTEXT get clusterrolebinding \
  rbac-lab-namespaces-get-binding -o yaml
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  logs pod/rbac-api-probe -c probe --tail=30
```

Expected results after the next probe cycle:

```text
pods-A: HTTP 200
pods-B: HTTP 200
secrets-A: HTTP 403
namespace-A: HTTP 200
namespaces-list: HTTP 403
```

`namespace-A=200` proves the ClusterRoleBinding allows `get` on the specific name. `namespaces-list=403` proves **`get` does not replace `list`**, and `resourceNames` does not implicitly grant the ability to list all namespaces. If you skipped Part B, `pods-B` will remain 403; that is unrelated to the ClusterRoleBinding in Part C.

**Do not use `kubectl --as` to simulate** a ServiceAccount when lacking impersonation permissions. Results from a real probe Pod carrying the ServiceAccount show the effective result after the token is authenticated, RBAC is evaluated, and other authorizers do not grant unexpected access.

### 12.2. Summary table across the three phases

| API request from SA A | Phase A: RoleBinding A | Phase B: add RoleBinding B → ClusterRole | Phase C: add narrow ClusterRoleBinding |
| --- | --- | --- | --- |
| `list pods` A | 200 | 200 | 200 |
| `list pods` B | 403 | 200 | 200 |
| `list secrets` A | 403 | 403 | 403 |
| `get namespace` A | 403 | 403 | 200 |
| `list namespaces` | 403 | 403 | 403 |

These results assume no other lab bindings exist and that the API server implements RBAC/ServiceAccount under common configurations; because cluster policies may vary, **actual test results must be cross-checked against existing bindings**.

## 13. Controlled cleanup

### 13.1. Revoke cluster-scoped permissions **first**

If you executed Part C, **only on an isolated lab cluster and only if the exact resources were created by you**:

```bash
kubectl --context LAB_CONTEXT get clusterrolebinding \
  rbac-lab-namespaces-get-binding -o yaml
kubectl --context LAB_CONTEXT delete clusterrolebinding \
  rbac-lab-namespaces-get-binding
kubectl --context LAB_CONTEXT delete clusterrole rbac-lab-namespaces-get
```

If you executed Part B:

```bash
kubectl --context LAB_CONTEXT -n rbac-b-lab \
  delete rolebinding rbac-lab-b-pod-reader
kubectl --context LAB_CONTEXT delete clusterrole rbac-lab-shared-pod-reader
```

**Do not delete roles/clusterroles with similar names** or resources not created by the lab; verify exact names, owner/change records, and scope. Deleting a ClusterRole can affect other RoleBindings/ClusterRoleBindings referencing it; in an isolated lab, make sure it is not reused by another workload.

### 13.2. Delete the namespaces and namespaced resources

Only delete the two namespaces `rbac-a-lab` and `rbac-b-lab` if **they were created specifically for this lesson and contain no resources belonging to anyone else**:

```bash
kubectl --context LAB_CONTEXT get namespaces rbac-a-lab rbac-b-lab
kubectl --context LAB_CONTEXT -n rbac-a-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT -n rbac-b-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT delete namespaces \
  rbac-a-lab rbac-b-lab --wait=false
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/rbac-a-lab --timeout=180s
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/rbac-b-lab --timeout=180s
```

If using shared namespaces, **do not delete the Namespaces**. Only delete the lab Pod `rbac-api-probe`, RoleBinding `grant-local-pod-reader`, Role `local-pod-reader`, and ServiceAccount `pod-reader`, along with any RoleBindings you created in Part B, after verification.

### 13.3. Verify no unintended permissions remain

If you created the ClusterRoleBinding, verify it has been deleted:

```bash
kubectl --context LAB_CONTEXT get clusterrolebinding \
  rbac-lab-namespaces-get-binding
kubectl --context LAB_CONTEXT get clusterrole rbac-lab-namespaces-get
```

`NotFound` is the expected result after cleanup. **Do not delete system ClusterRoleBindings** or a binding managed by someone else to "improve security" without approval; that is a separate change requiring its own owner and change control.

## 14. Runbook: analyzing 403 errors and unexpected permissions

### 14.1. Read the exact resource, verb, and namespace

Example error:

```text
Error from server (Forbidden): pods is forbidden:
User "system:serviceaccount:orders:pod-reader"
cannot list resource "pods" in API group "" in the namespace "payments"
```

Minimum details to record:

- **Identity**: `system:serviceaccount:orders:pod-reader`.
- **Verb**: `list`.
- **API group/resource**: core `pods`.
- **Request namespace**: `payments`.
- **Scope to grant if business-justified**: a RoleBinding in `payments` pointing to a Role in `payments` or an appropriate ClusterRole.

**Do not modify a RoleBinding in `orders` expecting it to grant permissions in `payments`.** And do not jump straight to a ClusterRoleBinding if permissions are only needed in one more namespace.

### 14.2. Low-impact inspection commands

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  get roles,rolebindings
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  describe rolebinding LAB_ROLEBINDING
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  describe role LAB_ROLE
kubectl --context LAB_CONTEXT get clusterroles
kubectl --context LAB_CONTEXT get clusterrolebindings
kubectl --context LAB_CONTEXT auth can-i list pods -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i get pods/log -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i list secrets -n LAB_NAMESPACE
```

**Note:** `auth can-i` commands check the credentials **in the current kubeconfig**, not automatically the permissions of the ServiceAccount you are debugging. To evaluate an SA, you can use a real workload or impersonation **when authorized**. Do not create long-lived bearer tokens or paste tokens into tickets for testing.

When investigating an unexpected permission, list all RoleBindings/ClusterRoleBindings referencing the **user, group, or ServiceAccount**, not just bindings with names similar to the workload. A subject may receive permissions via a default group or custom group.

### 14.3. Layered diagnosis

| Symptom | Possible cause | Next step |
| --- | --- | --- |
| `401 Unauthorized` / token invalid | Authentication, token expiry/audience/issuer, or TLS | Check kubeconfig/ServiceAccount token projection; do not loosen RBAC |
| `403 cannot list pods` | No binding matching verb/namespace/resource | Read exact error, Role/Binding, and the subject's groups |
| `403 get pods/log` even though `get pods` works | Missing `pods/log` subresource | Grant exact `get pods/log` if operationally required |
| Binding exists but still 403 | Wrong subject namespace, wrong `roleRef`, wrong verb/API group, binding in different namespace | Cross-check all four components and `UserInfo` |
| `kubectl auth can-i` returns `yes` but Pod gets 403 | Checking a **different** credential or different scope | Compare kubeconfig vs. Pod ServiceAccount and namespace |
| New SA can read Secrets even though Role only has `pods` | Another binding via SA/group or another authorizer | Audit and check all effective role bindings; do not print Secrets |
| `create rolebinding` is forbidden despite `create` verb | Escalation check/`bind` policy or other authz | Check role-granting permissions; do not grant broad `bind` |
| `update clusterrole` is denied | Attempting to grant rules above caller's permissions; `escalate` checks | Review authorization workflow; do not self-escalate |
| `kubectl --as` gets 403 | Missing `impersonate` permission | Do not grant `impersonate` just to debug |
| Pod creation allowed but PSA rejects `privileged` | Admission, not RBAC | Fix Pod spec and policy through proper workflow |
| Reading Pod succeeds but app returns HTTP 503 | Data plane/Service/Pod Ready, not Kubernetes API RBAC | Check EndpointSlices, readiness, networking |
| ClusterRoleBinding deleted yet permission remains | Another binding/authorizer or cache/propagation | List bindings and check audit logs; wait for convergence |

### 14.4. Do not diagnose by resource name alone

A `ClusterRole` named `read-only` can still contain `get secrets` or `create pods/exec`. A Role named `admin` might only have `get configmaps`. **Names are not proof of permissions** — only the `rules` and effective bindings determine permissions.

Inspect:

```bash
kubectl --context LAB_CONTEXT get clusterrole LAB_CLUSTERROLE -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  get rolebinding LAB_ROLEBINDING -o yaml
```

Do not paste full output from a production cluster containing sensitive namespaces/subjects into public channels. Limit details to what is necessary in a controlled ticket.

## 15. Designing RBAC with the principle of least privilege

### 15.1. Start from operational actions

Instead of starting with "this service needs admin permissions", list the API requests it actually sends:

```text
Workload: pod-status-observer
Identity: ServiceAccount monitoring/pod-observer
Needed:
  - list/watch core/pods in the orders namespace
  - get core/pods in certain cases
Not needed:
  - get/list secrets
  - create pods/exec
  - patch deployments
  - create rolebindings
  - access every namespace
```

Then choose:

1. `Role` if permissions belong strictly to one namespace.
2. `ClusterRole` if rules need to be reused or target cluster-scoped resources.
3. `RoleBinding` for each authorized namespace.
4. Only use `ClusterRoleBinding` when cluster-wide or cluster-scoped permissions are truly required.

### 15.2. Separate read, operational, and administrative permissions

Example role-separation model:

- **Observer:** `get/list/watch` Pod, Deployment, Service, and Events; no Secret/exec by default.
- **Deployer:** create/modify Deployment/Service/ConfigMap in owned namespaces; still requires review for Secret, ServiceAccount, and Pod permissions.
- **Troubleshooter:** may need `pods/log` and `pods/exec` for a narrow scope; requires audit and access expiration.
- **RBAC administrator:** changes Roles/Bindings under change control; `bind/escalate/impersonate` must be specially governed.
- **Cluster platform controller:** only has a ClusterRoleBinding for resources/verbs genuinely required at cluster level.

The roles above are an **organizational model**, not default Kubernetes Role names present on every cluster.

### 15.3. ServiceAccount tokens and impact when stolen

A ServiceAccount typically represents a workload identity with a username like `system:serviceaccount:<namespace>:<name>`. An exposed token allows anyone holding it to use the ServiceAccount's effective permissions within the limits of the credential and related controls.

Reduce risk by:

- Using dedicated ServiceAccounts per workload/functional group where appropriate.
- Setting `automountServiceAccountToken: false` if the Pod does not need the Kubernetes API.
- Using projected/bound tokens with appropriate expiration/audience; never store static tokens in Git.
- Avoiding unnecessary ClusterRoleBindings and wildcards.
- Controlling permissions to create/modify Pods, `serviceAccountName` selection, and Secret mounting capabilities.
- Using admission, Pod Security, NetworkPolicy, auditing, and data protection as complementary layers.

**RBAC cannot replace application authentication** or guarantee that an already-running Pod will not be exploited. It restricts what a credential can request from the Kubernetes API.

### 15.4. GitOps, review, and rollback

Manage Roles/Bindings as version-controlled YAML:

1. Review changes to `rules`, `subjects`, `roleRef`, and namespace/cluster scope.
2. Use meaningful resource names, owners, and descriptions of the permission purpose.
3. Test RBAC with both positive and negative tests in lab/staging environments.
4. Monitor audit logs: who created/modified a binding, which subject was granted access, and are there any unexpected grants?
5. Minimize `roleRef` changes since the field is immutable; have a delete/recreate plan with an acceptable interruption window.
6. When revoking permissions, find **every binding** granting that permission; do not just delete a single "low-privilege" Role.
7. Be vigilant when the cluster updates CRDs and aggregated ClusterRoles: permissions can expand with new resources/rules if wildcards or aggregation are used.

### 15.5. RBAC does not replace admission and data-plane policies

| Security question | Primary mechanism |
| --- | --- |
| Is the User/ServiceAccount allowed to `list secrets`? | Authentication + Kubernetes API authorization (RBAC/authorizer) |
| Is the Pod allowed to run `privileged`? | Pod Security Admission/validating policies/webhooks |
| Can Pod A connect to Pod B over TCP/8080? | NetworkPolicy and CNI dataplane if supported |
| Is the HTTP user allowed to pay for an order? | Application or API gateway authentication/authorization |
| Are Secrets encrypted when stored in etcd? | Encryption at rest and secret management |
| Who granted a ClusterRoleBinding? | Kubernetes audit and change management process |

A 403 error from the Kubernetes API is a different question from an HTTP 403 from an application. Do not change a RoleBinding to "fix" a `403` returned by an API gateway's JWT/authorization check.

## 16. Self-check questions and summary

1. **What scope does a `Role` have?** Namespaced; rules apply to namespaced permissions within the Role's namespace when granted by an appropriate binding.
2. **Does a `ClusterRole` mean everyone has cluster-wide permissions?** No. It only defines rules; a binding must grant it to subjects.
3. **Which role types can a `RoleBinding` point to?** `Role` or `ClusterRole`.
4. **Can a `ClusterRoleBinding` point to a `Role`?** No; it can only point to a `ClusterRole`.
5. **Where does a RoleBinding in namespace B binding a Pod-reading ClusterRole grant permissions?** For namespaced Pods, only in B.
6. **Can a RoleBinding in B have a ServiceAccount subject located in namespace A?** Yes; the subject specifies the exact namespace/name.
7. **Can a RoleBinding in A point to a Role located in namespace B?** No; a referenced `Role` must be in the same namespace as the RoleBinding.
8. **To read Pods in two specific namespaces, is a ClusterRoleBinding strictly required?** No; use a RoleBinding in each namespace, optionally reusing a single ClusterRole.
9. **To `get nodes` (cluster-scoped), which binding is normally used?** A ClusterRoleBinding to a ClusterRole with the matching rule.
10. **When does a ClusterRoleBinding easily cause over-permissioning?** When it grants broad namespaced permissions across all namespaces or binds large groups/wildcard roles.
11. **Does a Role not referenced by any RoleBinding grant permissions by itself?** No.
12. **What is `apiGroups: [""]`?** The core API group, e.g., Pods, Services, ConfigMaps, Secrets.
13. **Are `pods` and `pods/log` the same permission?** No; subresources require separate rules.
14. **Does `get pods` automatically allow `kubectl exec`?** No; `pods/exec` is separate from `pods`.
15. **Is `verbs: ["*"]` appropriate by default for an observer?** No; it excessively broadens permissions.
16. **Can you create a "deny secrets" Role to override an existing `list secrets` binding?** No; standard Kubernetes RBAC is allow-only and additive.
17. **How does `resourceNames` restrict `list`/`watch`?** It requires a request with a matching `metadata.name` field selector; it does not allow listing the entire collection by default.
18. **Can `resourceNames` reliably restrict the name created by the `create` verb?** No; appropriate admission/policies are required.
19. **Can a RoleBinding's `roleRef` be patched from Role to ClusterRole?** No; the field is immutable and requires planned deletion/recreation.
20. **Why must a ServiceAccount subject specify a namespace?** Because ServiceAccounts are namespaced identities; identical names in different namespaces are distinct identities.
21. **If a Pod with SA A can read Pods in A but gets 403 in B, is RoleBinding A broken?** No; this is the intended scope. Add a RoleBinding in B if legitimately required.
22. **An SA has a Pod-reading Role yet can still read Secrets: what should you investigate?** Another binding via user/group/SA or another authorizer, without printing the Secret body.
23. **Does having `create rolebindings` allow binding `cluster-admin` to yourself?** Not by default; RBAC has anti-escalation checks, and the `bind` permission is special.
24. **Should `escalate` and `impersonate` verbs be granted broadly for debugging?** No; both can create major privilege risks.
25. **How can `ClusterRole` aggregation alter permissions?** The aggregation controller combines rules from ClusterRoles with matching labels; mislabeling can unintentionally broaden permissions.
26. **In Lab Part C, does a ClusterRoleBinding for `get namespaces` on two names grant `list namespaces`?** No; the `get` verb and narrow `resourceNames` do not mean `list`.
27. **Whose permissions does `kubectl auth can-i` check?** Normally the current kubeconfig credentials; it does not automatically check another ServiceAccount without valid impersonation.
28. **RBAC allows creating a Pod, but PodSecurity blocks `privileged`: which layer do you fix?** Admission/Pod spec, not by adding more RBAC.
29. **Why avoid granting broad `get/list secrets` to a controller that only needs ConfigMaps?** Secrets contain sensitive credentials; follow least privilege.
30. **How do you prove a binding is safe?** Inspect rules/scope/subjects, review other bindings, test both allowed and denied requests, and check audit logs.

### Checklist before merging an RBAC change

| Question | Criteria to verify |
| --- | --- |
| **Which workload/user needs permissions?** | Real authenticated username/group/ServiceAccount, exact namespace |
| **Which exact verbs?** | `get`, `list`, `watch`, `create`, `patch`, `update`... clearly distinguished |
| **Which API group/resource/subresource?** | Do not confuse `pods` with `pods/log`/`pods/exec`, or core with `apps` |
| **Role or ClusterRole?** | Role if local; ClusterRole if reusable, cluster-scoped, or non-resource |
| **RoleBinding or ClusterRoleBinding?** | Prefer RoleBinding when only specific namespaces are needed |
| **Are subject and roleRef accurate?** | `kind`, `name`, `namespace`, API group, target `roleRef` exists |
| **Any wildcard or sensitive permissions?** | `secrets`, `pods/exec`, `bind`, `escalate`, `impersonate`, `*` reviewed |
| **Do other bindings grant permissions?** | Audit RoleBindings/ClusterRoleBindings across SA/user/groups |
| **Are other namespaces/tenants affected?** | Check blast radius of ClusterRoleBindings and aggregated roles |
| **Are there negative tests?** | `list secrets`/`pods-B` denied as intended, without reading response bodies |
| **Does it change immutable `roleRef`?** | Delete/recreate/rollback plan instead of patching a forbidden field |
| **Are audit and source-of-truth in place?** | GitOps review, owner/change ticket, audit, and revocation plan |

### Key Takeaways

- **`Role` and `ClusterRole` define permissions; `RoleBinding` and `ClusterRoleBinding` grant permissions to identities.**
- **RoleBinding determines the namespace scope** of namespaced permissions even when referencing a ClusterRole; **ClusterRoleBinding extends the effect of rules cluster-wide**.
- **ClusterRoles can be reused by RoleBindings**, so a ClusterRoleBinding is not needed just to read Pods in two namespaces.
- **A ServiceAccount subject has its own namespace, independent of the binding's namespace**; both values must be read carefully.
- **RBAC is allow-only and additive**; to revoke permissions you must address the allowing binding/rules, as you cannot write a deny Role.
- **Subresources and verbs matter**: `pods/log`, `pods/exec`, and `deployments/scale` are not automatically inherited from read/modify permissions on the parent resource.
- **`resourceNames`, `roleRef`, `bind`, `escalate`, and `impersonate` carry special limitations/risks** that must be understood before granting.
- **API permissions do not equal network or admission permissions**; apply least privilege, auditing, and ServiceAccount token protection.
- **Only use ClusterRoleBindings in a dedicated lab with explicit authorization**; do not modify system roles/bindings or grant `cluster-admin` just to quickly test a lesson.

When designing RBAC for Kubernetes, start with three questions: **"Who is the subject?", "Which verbs/resources are needed?", and "In which namespace must the permissions take effect?"**. From there, choose the right **Role/ClusterRole to define** and **RoleBinding/ClusterRoleBinding to grant**, then verify with both operations that should be allowed and operations that must be denied. This approach keeps authorization boundaries clear, reduces blast radius, and helps deploy, monitor, and troubleshoot workloads safely.
