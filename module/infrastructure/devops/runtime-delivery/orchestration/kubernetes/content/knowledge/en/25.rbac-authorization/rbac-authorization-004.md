# Granting Permissions to a User, Group, or ServiceAccount

> **Chapter:** RBAC Authorization  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** Use `RoleBinding` and `ClusterRoleBinding` to assign permissions in a `Role` or `ClusterRole` to a **User**, **Group**, or **ServiceAccount**. Distinguish identities, namespace/cluster scope, additive rules, `kubectl auth can-i` testing, and security boundaries in Kubernetes operations.

Kubernetes supports deploying, updating, scheduling, networking, storage, monitoring, and autoscaling workloads according to **desired state**. However, not every user or every Pod should be allowed to create Deployments, read Secrets, modify Services, or adjust HPA. **Role-Based Access Control (RBAC)** controls **which principal** can perform **which actions** on **which resources**, within **which scope**.

Core points:

- **Role/ClusterRole describes permissions** such as `get`, `list`, `watch`, `create`, `update`, or `delete` on resource types.
- **RoleBinding/ClusterRoleBinding connects permissions to principals** listed in `subjects`.
- A subject can be a **User**, **Group**, or **ServiceAccount**. User/Group are typically identities from an authentication system (X.509 client certificates, OIDC/IdP, webhooks...); **Kubernetes has no standard User/Group API object to create via RBAC YAML**. A ServiceAccount is a namespaced Kubernetes API resource, typically representing the identity of workload Pods.
- **RoleBinding grants permissions within the namespace where the binding exists**, even when `roleRef` points to a ClusterRole. **ClusterRoleBinding is cluster-scoped**, capable of granting permissions across all namespaces or on cluster-scoped resources per the ClusterRole's rules.
- Multiple bindings **add permissions together**; standard Kubernetes RBAC **has no priority-based deny rule to override an allow**.

**Do not just ask "what role does this person have?".** Ask clearly: what identity does the API server actually authenticate, which groups do they belong to, which bindings reference that subject, what rules does `roleRef` define, and are permissions granted in a namespace or cluster-wide?

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authentication**, **authorization (RBAC)**, and **admission**, understanding that RBAC-granted permissions do not guarantee the final operation succeeds.
2. Write a `Role` restricting resources and verbs, then assign it via `RoleBinding` to a User, Group, or ServiceAccount.
3. Understand `kind`, `name`, `namespace`, and `apiGroup` in `subjects`; recognize that User/Group names are supplied by the authentication provider, not created from YAML.
4. Distinguish `RoleBinding` and `ClusterRoleBinding`, including when a RoleBinding references a `ClusterRole` to grant permissions in only one namespace.
5. Know that a ServiceAccount is identified as `system:serviceaccount:<namespace>:<name>` and normally belongs to the corresponding ServiceAccount groups.
6. Read API groups, resources, subresources, verbs, `resourceNames`, and non-resource URLs accurately in Role/ClusterRole rules.
7. Analyze the **additive** nature of multiple bindings, risks of overly broad permissions, and how to change permissions without editing workloads.
8. Use `kubectl auth whoami`, `kubectl auth can-i`, `kubectl describe rolebinding`, and effective-access review APIs when authorized.
9. Practice with a ServiceAccount in a dedicated namespace: listing Pods is allowed, listing Secrets is denied, then adding a second binding opens ConfigMap reads.
10. Build checklists for least privilege, owner/IdP group management, ServiceAccount tokens, impersonation permissions, anti-privilege-escalation controls, and a runbook for explaining `Forbidden` errors.

## 1. Where does RBAC sit in the Kubernetes request flow?

### 1.1. Three checkpoints

A request sent to the Kubernetes API server typically passes through:

~~~mermaid
flowchart LR
    CLIENT["kubectl / Pod / Controller"] --> AUTHN["Authentication\nWho is calling?"]
    AUTHN --> AUTHZ["Authorization\nWhat is allowed?"]
    AUTHZ --> ADMISSION["Admission\nAccepted by policy?"]
    ADMISSION --> API["API Execution\nETCD / Controllers"]
    AUTHN -->|Unauthenticated| UNAUTH["401 or auth error"]
    AUTHZ -->|Not allowed| FORBIDDEN["403 Forbidden"]
    ADMISSION -->|Violates policy| REJECTED["Request rejected"]
~~~

1. **Authentication:** The API server determines which user/service account the request belongs to and any associated groups/extra claims. Sources can be client certificates, tokens, authentication webhooks, or OIDC integrations per cluster configuration.
2. **Authorization:** One or more authorizers (RBAC, Node, Webhook...) decide whether the request is permitted. **RBAC** is the primary mechanism covered in this lesson.
3. **Admission:** Even if authorization permits creating a Pod, Pod Security, ValidatingAdmissionPolicy, admission webhooks, ResourceQuota, and other policies can still reject the manifest.

**RBAC answers permissions on the Kubernetes API, not all permissions inside an application.** Allowing `get pods` does not automatically grant permission to send HTTP `GET /admin` to a Pod's web API; the application must implement its own authentication/authorization.

### 1.2. Subject, action, object, and scope

Example requirement:

> "Allow group `team-dev` to view Pods and Pod logs in namespace `checkout-staging`, without modifying Deployments or reading Secrets."

We break it down into:

~~~text
WHO?    Group "team-dev"
WHAT?   verbs: get, list, watch
ON?     resources: pods, pods/log
WHERE?  namespace "checkout-staging"
HOW?    Role + RoleBinding in checkout-staging
~~~

For an application Pod:

~~~text
WHO?    ServiceAccount "report-reader" in namespace "reports"
WHAT?   verbs: get, list
ON?     resources: configmaps
WHERE?  namespace "reports"
HOW?    Role + RoleBinding in reports
~~~

Design YAML from these four questions. Do not grant `cluster-admin` to "try making it work" before verifying what permissions are actually needed.

### 1.3. RBAC governs API verbs, not all protocols

In Kubernetes, running `kubectl get pods` makes an HTTP request to the API server. The authorizer evaluates:

- **RBAC Verb:** `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, `deletecollection`, `impersonate`, `bind`, `escalate`... depending on the resource.
- **API group:** e.g., `""` (core API) for Pods/Services/Secrets/ConfigMaps; `apps` for Deployments; `batch` for Jobs; `autoscaling` for HPA; `rbac.authorization.k8s.io` for Roles/Bindings.
- **Resource/subresource:** `pods`, `pods/log`, `pods/exec`, `deployments/scale`, `pods/portforward`.
- **Namespace:** where the namespaced resource request belongs.
- **Resource name:** only when the rule applies `resourceNames` appropriately.

`kubectl exec` uses the `pods/exec` API subresource and normally requires `create` on that subresource; **`get pods` permission does not mean permission to exec into containers**. Reading logs normally requires `get` on `pods/log`; it differs from exec or reading Secrets.

### 1.4. RBAC is not NetworkPolicy

| RBAC | NetworkPolicy |
| --- | --- |
| Controls requests to the Kubernetes API | Controls Pod network connections on the datapath when supported by CNI |
| E.g., `create deployments`, `get pods/log` | E.g., frontend→API TCP/8080 |
| Subjects are Users, Groups, ServiceAccounts | Peers via Pod/Namespace selectors, IPBlock |
| RoleBinding/ClusterRoleBinding determines scope | Namespaced NetworkPolicy resource, selects Pods |
| Does not replace app authentication or network encryption | Does not replace the API authorizer |

A Pod may **lack permission to read Secrets via the Kubernetes API** yet still send HTTP requests to an allowed Service over the network. Conversely, a Pod may have `get services` in RBAC while NetworkPolicy blocks connections to the backend Pod. These are **two independent and complementary protection layers**.

## 2. The four RBAC objects and scope rules

### 2.1. Key roles table

| Kubernetes resource | Scope of the object itself | Contents | Effective permissions |
| --- | --- | --- | --- |
| **Role** | Namespaced | Set of `rules` for API resources in a namespace | Granted to no one until bound |
| **ClusterRole** | Cluster-scoped | Set of `rules` for namespaced/cluster resources or non-resource URLs | Granted to no one until bound |
| **RoleBinding** | Namespaced | `subjects` + `roleRef` (Role or ClusterRole) | Grants permissions **within the binding's namespace** |
| **ClusterRoleBinding** | Cluster-scoped | `subjects` + `roleRef` (ClusterRole) | Grants permissions at **cluster scope** per rules |

**A Role does not grant permissions by itself** simply by existing. The Binding is the bridge between permissions and identity; RoleBinding and ClusterRoleBinding **have different scopes**.

### 2.2. Namespace and cluster diagram

~~~mermaid
flowchart TD
    USER["User, Group, or ServiceAccount"] --> RB["RoleBinding\nnamespace dev"]
    RB --> ROLE["Role or ClusterRole"]
    RB --> NS["Permissions on resources in namespace dev"]
    USER --> CRB["ClusterRoleBinding\ncluster-scoped"]
    CRB --> CR["ClusterRole"]
    CRB --> ALL["Permissions on resources per ClusterRole scope\npossibly multiple namespaces / cluster"]
~~~

Example:

~~~text
RoleBinding "pod-readers" in namespace staging:
  roleRef = ClusterRole "view"
  subject = Group "dev-readers"

→ Group dev-readers is granted the corresponding permissions in staging.
→ Not automatically granted those permissions in production.
~~~

Conversely:

~~~text
ClusterRoleBinding "pod-readers-global":
  roleRef = ClusterRole "view"
  subject = Group "dev-readers"

→ Namespaced permissions in the ClusterRole take effect broadly across
  every namespace, and the ClusterRole scope may also include cluster resources.
~~~

**Just one word "Cluster" in Binding can dramatically expand the permission surface.**

### 2.3. Simple Role: read Pods only

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: checkout-staging
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

This Role defines permission to get/list/watch Pods belonging to the `checkout-staging` namespace. It is **not yet assigned to any User/Group/ServiceAccount**. It does not include `pods/log`, `pods/exec`, `secrets`, `deployments`, or `pods/portforward`.

### 2.4. RoleBinding connects a Role to one or more subjects

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-to-developers
  namespace: checkout-staging
subjects:
  - kind: Group
    name: team-dev
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Here:

- `metadata.namespace` defines the **permission scope** of the RoleBinding.
- `subjects[0].kind: Group` states the permissions apply to the authenticated group named `team-dev`.
- `roleRef.kind: Role` + `name: pod-reader` references a Role **in the same namespace**.
- `roleRef` points to the **rule set**, not to a User/Group object.

If `team-dev` is not the actual group name attached to users by the API server, the RoleBinding can exist validly yet **grant no one the expected permissions**.

### 2.5. ClusterRoleBinding references only ClusterRole

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: platform-auditors-view
subjects:
  - kind: Group
    name: platform-auditors
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
~~~

**Example for analysis; do not apply as-is.** ClusterRoleBinding makes the `view` ClusterRole permissions effective **cluster-wide** for the group. The exact contents of ClusterRole `view` can vary by cluster configuration and aggregated ClusterRoles; check actual rules before deciding.

You cannot configure `ClusterRoleBinding.roleRef.kind: Role` to directly grant a namespaced Role to the whole cluster. To grant permissions in a single namespace, choose RoleBinding.

### 2.6. RoleBinding can reuse a ClusterRole

Example custom ClusterRole:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: pod-observer-shared
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]
~~~

And RoleBinding in `team-a`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: use-shared-observer
  namespace: team-a
subjects:
  - kind: Group
    name: observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: pod-observer-shared
  apiGroup: rbac.authorization.k8s.io
~~~

**ClusterRole defines rules as a cluster-level object**, yet RoleBinding **confines usage of those rules to the `team-a` namespace**. To give group `observers` access in `team-b`, create a corresponding RoleBinding in `team-b` (with owner/approval). This lets you reuse policy without granting a cluster-wide ClusterRoleBinding.

### 2.7. Cluster-scoped resources are not made namespaced by RoleBinding

For example, a ClusterRole with `resources: ["nodes"]` or `resources: ["namespaces"]`. These resources are **cluster-scoped**. A RoleBinding in namespace `team-a` **does not grant** cluster-scoped `get nodes` the way it grants namespaced `get pods`. Granting permissions on cluster resources requires an appropriate ClusterRoleBinding and strict security review.

## 3. Three subject types: User, Group, ServiceAccount

### 3.1. Comparison table

| Subject kind | Where does the identity come from? | Is there a standard Kubernetes `kind: ...` object to create? | Fields in `subjects` |
| --- | --- | --- | --- |
| **User** | Client certificates, OIDC/IdP, or auth webhook | **No standard RBAC User API object** | `kind: User`, `name`, `apiGroup: rbac.authorization.k8s.io` |
| **Group** | Membership/claims from the authentication system | **No standard RBAC Group API object** | `kind: Group`, `name`, `apiGroup: rbac.authorization.k8s.io` |
| **ServiceAccount** | Namespaced Kubernetes `ServiceAccount`, typically used by Pods | **Yes**: `apiVersion: v1; kind: ServiceAccount` | `kind: ServiceAccount`, `name`, `namespace`; no `apiGroup` needed (core group) |

**User/Group are not objects you create with `kubectl create user` and make appear in the API server under standard RBAC.** Granting User/Group permissions merely links the identity name; identity authentication belongs to the authn/IdP setup.

### 3.2. User: name must match exactly

Example:

~~~yaml
subjects:
  - kind: User
    name: dev.user@example.com
    apiGroup: rbac.authorization.k8s.io
~~~

This is an **illustrative User name**, not an email automatically verified by Kubernetes. One cluster might use username `dev.user@example.com`, while another uses a stable ID `oidc:1234abcd` or an OIDC prefix; the actual name must be confirmed with the authenticator.

**Do not treat an email address in YAML as proof that the email owner will log in with that name.** If IdP mapping uses a different username, the binding will not match.

### 3.3. Group: membership comes from authentication

~~~yaml
subjects:
  - kind: Group
    name: team-payments-readers
    apiGroup: rbac.authorization.k8s.io
~~~

Kubernetes uses the **group names passed to the API server by the authenticator**. Groups can come from OIDC claims, client certificate organization (as configured), authentication webhooks, or platform mappings. A membership change in the IdP can alter a user's Kubernetes **permissions without any change to RBAC YAML**.

Grant permissions to Groups when multiple personnel share the same function (developers, on-call, auditors), so onboarding/offboarding is managed by the IdP. For short-lived/sensitive permissions, maintain approval workflows, auditing, and time-bounded access.

### 3.4. ServiceAccount: workload identity

Example creating a ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: reports
~~~

The username identity is typically:

~~~text
system:serviceaccount:reports:report-reader
~~~

Typical groups a ServiceAccount is recognized in:

~~~text
system:serviceaccounts
system:serviceaccounts:reports
system:authenticated
~~~

These are system groups with special meaning; do not reuse `system:*` prefixes for arbitrary user groups. A binding to `system:serviceaccounts` can affect **many ServiceAccounts across many namespaces**.

### 3.5. User and Group can both match one request

An authenticated request has:

~~~text
Username = dev.user@example.com
Groups   = ["team-dev", "system:authenticated"]
~~~

If RoleBinding A grants `get pods` to that User and RoleBinding B grants `list configmaps` to Group `team-dev`, the user **has both permissions** within the scopes granted by the bindings. A single RoleBinding holding everything is not required; permissions are **additive**.

### 3.6. Subject does not "point to" a User/Group namespace resource

In `subjects`:

~~~yaml
- kind: User
  name: dev.user@example.com
  apiGroup: rbac.authorization.k8s.io
~~~

There is no `namespace` for User and Group in standard RBAC semantics. Those identities exist at the authentication layer, not as namespaced User/Group API objects.

Meanwhile:

~~~yaml
- kind: ServiceAccount
  name: report-reader
  namespace: reports
~~~

The `namespace` field identifies **which ServiceAccount** is selected. It **does not have to equal the RoleBinding's namespace**; understand cross-namespace cases so you do not grant permissions by mistake.

## 4. Granting permissions to a User: individual rights and namespace limits

### 4.1. Example: one person reading Pods and logs in staging

Requirement: User `dev.user@example.com` can view Pods, list Pods, watch status, and read logs in the `checkout-staging` namespace, while **having no permission to exec, modify Deployments, or read Secrets** from these rules.

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-log-reader
  namespace: checkout-staging
rules:
  - apiGroups: [""]
    resources:
      - pods
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources:
      - pods/log
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-log-reader-user
  namespace: checkout-staging
subjects:
  - kind: User
    name: dev.user@example.com
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-log-reader
~~~

The policy is **not verified for a real User** merely by writing an email name. The platform/IdP owner must confirm `dev.user@example.com` is the username the API server receives, and the namespace must already exist. **Do not apply illustrative examples for real people outside the approval workflow.**

### 4.2. Analyzing each kubectl command

In the exact namespace and assuming the User has no other bindings:

| Action | Required API permission | Expected from the Role above |
| --- | --- | --- |
| `kubectl -n checkout-staging get pods` | `list pods` | Granted |
| `kubectl -n checkout-staging get pod my-pod` | `get pods` | Granted |
| `kubectl -n checkout-staging logs my-pod` | `get pods/log`; in practice the client may query Pod metadata | Related permissions granted |
| `kubectl -n checkout-staging exec my-pod -- sh` | `create pods/exec` (typically) | **Not granted** |
| `kubectl -n checkout-staging get secrets` | `list secrets` | **Not granted** |
| `kubectl -n checkout-staging scale deployment/api --replicas=5` | `update deployments/scale` | **Not granted** |
| `kubectl -n checkout-production get pods` | `list pods` in production | **Not granted by this binding** |

**The "Not granted" column does not necessarily mean the request is strictly denied** if the User has another RoleBinding/ClusterRoleBinding, another authorizer, or additional group permissions. You must consider **total effective permissions**.

### 4.3. When should permissions be assigned directly to a User?

Direct User assignment fits special cases such as short-lived audit accounts with stable usernames, though it is usually hard to manage at organizational scale:

- When someone changes email/username, old bindings stop matching or stale permissions get left behind.
- Onboarding/offboarding requires updating many bindings.
- Ad-hoc individual permissions do not reflect functional roles and are hard to audit holistically.
- There is a risk of mistyping and granting access to a similar-looking identity.

**Prefer Groups with controlled IdP membership workflows** for general permissions, and only use direct User bindings with a clear reason, owner, and end date.

### 4.4. Username is an exact string, not a pattern

`subjects[].name` for Users does not automatically support wildcards:

~~~yaml
subjects:
  - kind: User
    name: dev-*
    apiGroup: rbac.authorization.k8s.io
~~~

Do not interpret `dev-*` as matching every user starting with `dev-`; the API matches **specific subject names** per its semantics and does not expand wildcards for usernames. To grant permissions to a group of people, use a **Group supplied by the authenticator**.

## 5. Granting permissions to a Group: simplifying personnel administration

### 5.1. A group viewing workloads in staging

Suppose the organization's IdP supplies a real group named `team-checkout-observers`. We create a Role in the namespace and a RoleBinding:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-observer
  namespace: checkout-staging
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-observer-group
  namespace: checkout-staging
subjects:
  - kind: Group
    name: team-checkout-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-observer
~~~

All users **assigned that group by the authenticator** will receive these permissions in `checkout-staging`. People outside the group are not granted access by this binding. If `checkout-prod` needs a different policy, it must have an intentional binding there.

### 5.2. Why should Groups be managed outside RBAC?

RBAC YAML only states:

~~~text
Group "team-checkout-observers" → Role "checkout-observer"
~~~

It **does not specify who can be added to or removed from the group**. IdP, SSO, and security governance must handle:

1. Authenticating users and managing membership.
2. Approval permissions to join/leave groups and revoking access upon departure.
3. Mapping token/certificate claims into Kubernetes groups.
4. Token group refresh intervals and when re-login is needed.
5. Auditing access and membership changes.

A newly added group member may need to **obtain fresh credentials/tokens** for group claims to update depending on the authentication system. Do not conclude a RoleBinding is broken just because updating the group in the IdP has not yet reflected in an old token.

### 5.3. Be especially cautious with system groups

There are groups named `system:authenticated`, `system:unauthenticated`, `system:serviceaccounts`, and `system:serviceaccounts:<namespace>`.

**Do not create sensitive bindings for `system:authenticated`** just because "we only have internal staff". This group can encompass a large number of authenticated principals, including ServiceAccounts inside the cluster.

**Do not assign `cluster-admin` to `system:serviceaccounts` or `system:authenticated`** to "fix permissions" — that can open the entire cluster to nearly all workloads/clients.

Privileged groups like `system:masters` have special semantics in some configurations and must never be used as arbitrary user groups. System group names must be understood according to Kubernetes policies and the cluster's authn setup.

### 5.4. Permissions from multiple groups add up

A User belongs to groups `team-checkout-observers` and `oncall-checkout`. If the first group can read Pods and the second can `patch deployments` in the same namespace, the User can perform **both** actions; there is no precedence logic where the "observer" group vetoes the "oncall" group.

~~~text
Group observer  → allow get/list/watch Pods
Group oncall    → allow patch Deployments
User belongs to both
→ total permissions are the union of the grants
~~~

This is why broad group memberships, cross-org groups, and groups with `cluster-admin` must be audited even when a particular RoleBinding looks very narrow.

### 5.5. Group patterns by function and environment

| Functional group | Reasonable scope | Sample permissions |
| --- | --- | --- |
| `team-checkout-viewers` | Staging namespace | Get/list/watch workloads and Pod logs |
| `team-checkout-deployers` | Staging or owner-approved namespace | Patch/update select workloads per workflow |
| `team-checkout-oncall` | Production, time-limited/approved | Observe and perform controlled remediation |
| `platform-auditors` | Namespaces requiring audit | Read-only specific data, avoiding Secrets unless needed |
| `platform-cluster-admins` | Cluster-wide with special approval | Infrastructure administration, strong credential protection |

The table shows **illustrative design patterns**, not pre-existing permissions. Even `read-only` on Secrets remains a sensitive permission because it can read credentials.

## 6. Granting permissions to a ServiceAccount: identity for Pods

### 6.1. A ServiceAccount is not a human user

`ServiceAccount` is a Kubernetes identity created/placed in a namespace. It is suited for:

- Controllers/operators needing to watch Kubernetes objects.
- CI runners or Jobs granted precise permissions for a namespace.
- Applications needing to read a specific ConfigMap/Lease via the API.
- Monitoring agents needing to observe approved resources.

**Many applications do not need to call the Kubernetes API** and do not need a ServiceAccount token mounted. Do not grant API permissions just because a Pod runs on Kubernetes.

### 6.2. Create a dedicated ServiceAccount instead of using `default`

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-controller
  namespace: billing
  labels:
    app.kubernetes.io/name: invoice-controller
~~~

Each namespace normally has a ServiceAccount named `default`. Pods that do not specify `serviceAccountName` typically run as `default`. Using dedicated ServiceAccounts helps:

- Separate permissions by workload.
- Avoid granting overly broad permissions to every Pod using the `default` SA.
- Easily identify owners and trace audits.
- Easily revoke or change a single application's bindings.

Creating an SA alone grants no permission to read Secrets or modify Deployments. Permissions come from RoleBindings/ClusterRoleBindings and other authorizers.

### 6.3. RoleBinding for a ServiceAccount in the same namespace

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: invoice-job-reader
  namespace: billing
rules:
  - apiGroups: ["batch"]
    resources: ["jobs"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: invoice-controller-jobs
  namespace: billing
subjects:
  - kind: ServiceAccount
    name: invoice-controller
    namespace: billing
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: invoice-job-reader
~~~

**`subjects[].namespace` is where the ServiceAccount exists**; the RoleBinding's `metadata.namespace` is where permissions are granted. In this example both values are `billing`.

### 6.4. Attaching a ServiceAccount to a Pod

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: invoice-worker
  namespace: billing
spec:
  serviceAccountName: invoice-controller
  automountServiceAccountToken: true
  containers:
    - name: worker
      image: example.invalid/invoice-worker:1.0
      command: ["/app/worker"]
~~~

The example above **only illustrates fields**; the image is a placeholder and lacks security/resource settings; do not apply directly. When the Pod runs, the API identity represented by the ServiceAccount token is typically:

~~~text
system:serviceaccount:billing:invoice-controller
~~~

If you bind a RoleBinding to an SA while the Pod uses `serviceAccountName: default`, the Pod **does not receive the permissions of SA `invoice-controller`**. Always check the actual Pod spec rather than guessing from the Deployment name.

### 6.5. ServiceAccount tokens: short-lived and scope-limited

On modern Kubernetes, ServiceAccount tokens are issued via the **TokenRequest API** and typically mounted as a **projected volume** with managed lifecycle/rotation. Avoid the legacy pattern of creating indefinite token Secrets for every Pod. A token is a **sensitive credential**:

- Never print tokens to logs, terminal recordings, artifacts, or Git commits.
- Never put tokens in ConfigMaps/apps just for convenience.
- Never grant broad ClusterRoleBindings to a ServiceAccount token held by an Internet-facing application.
- If the app does not need the Kubernetes API, set `automountServiceAccountToken: false` on the Pod/SA per policy.
- Use appropriate audience/expiration via TokenRequest when API access is needed, and follow OIDC/platform token management.
- Have a plan to revoke/replace ServiceAccount bindings if a workload is compromised.

**`automountServiceAccountToken: false` does not strip the ServiceAccount's RBAC identity**; it only prevents auto-mounting the default token into the Pod in that case. Without appropriate credentials, the workload cannot authenticate API requests as that ServiceAccount through the default path.

### 6.6. Sharing a ServiceAccount across multiple Pods creates shared permissions

If all 10 Pods of a Deployment share `serviceAccountName: invoice-controller`, all share the same identity for API access and receive the total granted permissions via its bindings. RBAC has no default rule like "Pod named A gets permission, Pod named B does not" by Pod name.

If two workloads need different permissions:

~~~text
invoice-api      → ServiceAccount invoice-api      → RoleBinding to read ConfigMaps
invoice-job      → ServiceAccount invoice-job      → RoleBinding to create a Job type
invoice-migrator → ServiceAccount invoice-migrator → limited migration permissions
~~~

Separating SAs reduces blast radius. However, you must also control **who has permission to create Pods using a powerful ServiceAccount**: merely having permission to create workloads in a namespace can sometimes suffice to indirectly use that SA's token.

### 6.7. ServiceAccount does not mean it needs to read Secrets

An application calling the API does not necessarily need:

~~~yaml
resources: ["secrets"]
verbs: ["get", "list"]
~~~

Kubernetes provides ways to supply authorized Secrets into Pods as volumes or environment variables; `get/list secrets` via the API grants ability to read **a wide range of sensitive data** in the namespace. Unless the app genuinely needs to programmatically read Secrets through the Kubernetes API, **do not add this permission to the ServiceAccount**.

## 7. A RoleBinding's namespace scope does not depend on the ServiceAccount's namespace

### 7.1. Intentional cross-namespace example

A report-reading Pod in the `reports` namespace needs to read a ConfigMap stored in the `shared-config` namespace. Under Kubernetes RBAC, you can grant permissions **only inside `shared-config`** to the Pod's ServiceAccount in `reports`.

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: shared-report-config-reader
  namespace: shared-config
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get"]
    resourceNames: ["report-settings"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-reports-to-read-settings
  namespace: shared-config
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: reports
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: shared-report-config-reader
~~~

Read it as:

~~~text
Source ServiceAccount:
  namespace = reports
  name      = report-reader

RoleBinding holding permissions:
  namespace = shared-config

Referenced Role:
  namespace = shared-config

Granted permission:
  get ConfigMap "report-settings" in shared-config
~~~

This **does not let a Pod mount a PVC or ServiceAccount from another namespace**. This is permission to **call the Kubernetes API** for a namespaced ConfigMap in the target namespace. The Pod must have credentials, DNS/network path to the API server, and send the API request targeting the right namespace.

### 7.2. Easy mistake: binding namespace vs. subject namespace

Opposite of intent if written as:

~~~yaml
metadata:
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: shared-config
~~~

With the snippet above, the RoleBinding sits in `reports` and selects **a ServiceAccount belonging to `shared-config`**. It **does not** grant access into `shared-config` for SA `reports/report-reader`. A single mistake swapping the two namespaces can grant permissions to the **wrong workload**.

### 7.3. RoleBinding cannot reference a Role in another namespace

`Role` is namespaced. In a RoleBinding, `roleRef.kind: Role` points to a Role **in the same namespace as the RoleBinding**; there is no `roleRef.namespace` field to reference a Role elsewhere.

To share rules across multiple namespaces:

1. Create a **ClusterRole** with the right rules (assigned to no one yet).
2. Create a **RoleBinding** in each namespace needing access, with `roleRef` pointing to that ClusterRole.
3. Review impact if the ClusterRole is modified, because all bindings referencing the same ClusterRole may be affected together.

### 7.4. One RoleBinding can have multiple subjects

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: namespace-observers
  namespace: checkout-staging
subjects:
  - kind: Group
    name: team-checkout-observers
    apiGroup: rbac.authorization.k8s.io
  - kind: User
    name: qa.lead@example.com
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: observer-bot
    namespace: checkout-staging
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-observer
~~~

All listed subjects receive the **same set of permissions** in the `checkout-staging` namespace. The `subjects` list is an **OR of eligible principals**, not requiring a single request to simultaneously be that User, Group, and ServiceAccount.

### 7.5. One ServiceAccount can be granted permissions in multiple namespaces

Example:

~~~text
RoleBinding ns-a/observer → SA monitoring/metrics-reader → read pods in ns-a
RoleBinding ns-b/observer → SA monitoring/metrics-reader → read pods in ns-b
RoleBinding ns-c/observer → SA monitoring/metrics-reader → read pods in ns-c
~~~

This model fits a controller that needs restricted observation across multiple namespaces. However, each target namespace must be approved by its owner, and permission to create RoleBindings in that namespace must be controlled.

**Do not use a ClusterRoleBinding as an unconditional shortcut** if a controller only needs three namespaces. An equivalent ClusterRoleBinding can open permissions across **all current and future namespaces**, exceeding the intended scope.

## 8. Reading Role rules accurately: API group, resources, verbs, and subresources

### 8.1. Core API group is the empty string

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch"]
~~~

`apiGroups: [""]` denotes the **core API group**. Resources like Pods, Secrets, Services, ConfigMaps, and Namespaces belong to the core API; they do not use a group name `"core"` in RBAC manifests.

### 8.2. Different API groups

~~~yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "statefulsets", "daemonsets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["batch"]
    resources: ["jobs", "cronjobs"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["autoscaling"]
    resources: ["horizontalpodautoscalers"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["networking.k8s.io"]
    resources: ["networkpolicies", "ingresses"]
    verbs: ["get", "list", "watch"]
~~~

`kubectl api-resources` helps look up **resource name, API group, and whether it is namespaced** on the cluster within allowed permissions:

~~~bash
kubectl api-resources
kubectl api-resources --namespaced=true
kubectl api-resources --api-group=apps
kubectl explain role.rules
~~~

**Do not guess the API group from kubectl command names.** For instance, `kubectl scale deployment` involves the `deployments/scale` subresource in the `apps` API group, not just the `horizontalpodautoscalers` resource.

### 8.3. Verbs to distinguish

| Verb | General meaning | Example operation |
| --- | --- | --- |
| `get` | Read one object by name | `kubectl get pod foo` |
| `list` | List multiple objects | `kubectl get pods` |
| `watch` | Stream changes | `kubectl get pods -w` |
| `create` | Create an object/subresource | `kubectl create job`, `pods/exec` via API |
| `update` | Update object via PUT or matching subresource | Change Scale target |
| `patch` | Partially modify an object | `kubectl patch deployment` |
| `delete` | Delete one object | `kubectl delete pod foo` |
| `deletecollection` | Delete a collection of objects | DeleteCollection API per API/server |

`watch` does not implicitly include `list`; `get` does not implicitly include `list`. **Do not set `verbs: ["*"]`** if a workload only needs a few observation operations.

### 8.4. Subresources are separate permissions

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

is not equal to:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods/exec"]
    verbs: ["create"]
~~~

`get pods/log` serves for reading logs, whereas `pods/exec` can allow running commands **inside the container**. A Pod may hold tokens, Secret volumes, filesystems, or sensitive network connections; `exec` carries far greater security impact than viewing metadata.

Similarly:

- `pods/portforward` allows opening connections to ports inside a Pod via the API; depending on client/protocol this may involve `create` on the subresource or another method. Do not think of it as just Pod read access.
- `deployments/scale` is separate from `deployments`; scale permissions can alter application capacity, cost, and traffic.
- `pods/status` and `deployments/status` are subresources typically updated by controllers; do not conflate them with modifying the entire object.
- `serviceaccounts/token` relates to TokenRequest; **create permission here can mint credentials for a ServiceAccount** and must be tightly restricted.

### 8.5. Viewing Secrets is a sensitive permission

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
~~~

This permission can allow reading **Secret data** in the namespace, potentially containing passwords, API keys, TLS private keys, or credentials. Secret data in base64 is not encryption that keeps secrets from an authorized reader.

**"Read-only Role" does not mean safe if it allows reading Secrets.** Inspect built-in/aggregated ClusterRoles for `secrets` or sensitive subresources before binding them.

### 8.6. Restricting by resourceNames

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get", "update", "patch"]
~~~

The rule only allows a specific ConfigMap named `app-settings` for the matching verbs. However, there are limitations:

- `create` is not normally restricted by `resourceNames` because the resource name is not yet fixed at the authorization stage; **do not expect `resourceNames` to restrict `create`**.
- `list`/`watch` with `resourceNames` requires the request to include a matching `metadata.name` field selector per Kubernetes semantics; `kubectl get configmaps` does not automatically become a single-object listing.
- `deletecollection` is not a mechanism for restricting individual deletions via `resourceNames`.
- Someone with `create` permission on a resource type is not automatically blocked by a `resourceNames` rule on another verb.

Example to explicitly test one resource:

~~~bash
kubectl -n checkout-staging get configmap app-settings
kubectl -n checkout-staging get configmaps \
  --field-selector metadata.name=app-settings
~~~

The commands are only meaningful when the right Role/Binding and ConfigMap exist; results still depend on the caller's actual permissions. **Do not treat `resourceNames` as a general sandbox blocking all API variants from acting on other resources.**

### 8.7. Wildcard `*` and future resources

~~~yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
~~~

This rule set is very broad, potentially covering new API resources introduced when the cluster installs CRDs in the future as well as many sensitive subresources. Use only in specially approved administrative policies, **not for application development convenience**.

Even single-axis wildcards on resources or verbs carry expansion risk when the platform upgrades Kubernetes versions or installs CRDs; prefer **explicit enumeration**.

### 8.8. Non-resource URLs

Some API endpoints are not namespaced resources, such as `/healthz`, `/readyz`, or discovery path `/version` (depending on configuration and other permissions). Permissions for them use `nonResourceURLs` inside a **ClusterRole**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: custom-api-health-reader
rules:
  - nonResourceURLs: ["/healthz"]
    verbs: ["get"]
~~~

Non-resource URL permissions are cluster-scoped; use an appropriate **ClusterRoleBinding** when genuinely needed. A RoleBinding in a namespace does not grant cluster-wide non-resource URL permissions. Health endpoints may have other API server access mechanisms; verify real needs rather than opening them publicly.

### 8.9. API permission does not mean direct network connectivity

A controller with `list pods` whose NetworkPolicy blocks the Pod from reaching the API server will encounter a network error, **not necessarily an RBAC Forbidden**. Conversely, allowing TCP/443 to the API server while missing a RoleBinding results in a 403 at API authorization.

This distinction matters when troubleshooting ServiceAccounts in workloads with default-deny egress.

## 9. Additive RBAC permissions and practical limits

### 9.1. Multiple RoleBindings are a union of permissions

Suppose ServiceAccount `reports/report-reader` has:

~~~text
Binding A in reports:
  Role pods-read      → get/list/watch pods

Binding B in reports:
  Role configmap-read → get/list configmaps

Binding C in reports:
  Role job-create     → create jobs
~~~

Total permissions in the `reports` namespace:

~~~text
{get/list/watch pods}
UNION {get/list configmaps}
UNION {create jobs}
~~~

Standard Kubernetes RBAC does not allow a new RoleBinding with `deny secrets` to override an older binding granting `get secrets`. If a broad binding poses risk, **revoke/edit the permission source**, rather than adding a role named `deny-all` expecting priority.

### 9.2. Group and User bindings also add up

A user may simultaneously receive:

- Direct username bindings.
- Bindings via one or more groups in their authenticated identity.
- ClusterRoleBindings applying cluster-wide.
- Permissions from other authorizers if enabled on the cluster.

When a user has unexpected permissions, inspect **all matching grants** and actual group mappings, not just one RoleBinding bearing the user's name.

### 9.3. RoleBinding to built-in ClusterRoles

Default ClusterRoles like `view`, `edit`, `admin`, and `cluster-admin` exist in many clusters. The rules of default/aggregated ClusterRoles can be updated or extended by aggregation.

Consequences:

- **RoleBinding → ClusterRole `view`** typically grants read-only access to many namespaced resources, though actual rules must be checked, especially for sensitive resources.
- **RoleBinding → ClusterRole `admin` or `edit`** can be broader than many realize, including ability to affect workloads with sensitive permissions.
- **ClusterRoleBinding → `cluster-admin`** carries very broad permissions; do not use for routine debugging.

Do not assume a role name denotes an immutable policy across clusters. **Inspect `kubectl get clusterrole <name> -o yaml` within allowed read permissions** and check aggregated CRD impact.

### 9.4. A broad binding can mask every narrow binding

For example, a group already has a ClusterRoleBinding for reading Pods cluster-wide. You then delete a Pod-reading RoleBinding in `dev`. The user can still read Pods in `dev` because **the broad ClusterRoleBinding remains in effect**.

Similarly, if a RoleBinding only grants `get pods` yet a user can still `delete pods`, they may be receiving delete permission from another group. **Deleting one grant does not guarantee effective revocation if overlapping grants remain.**

### 9.5. RBAC allow does not override other policies

The RBAC authorizer is an allow-rule model and provides no deny precedence. However, the Kubernetes API server can use **multiple authorizers and admission policies**. A request allowed by RBAC can still fail because:

- RBAC is not the only authorizer, or another policy mechanism exists per cluster configuration.
- Admission webhook / Pod Security / ValidatingAdmissionPolicy rejects the manifest.
- Namespace quota or LimitRange.
- API validation, object immutability, resourceVersion conflicts.
- Lack of network reachability or valid token.

Therefore, **"RBAC says yes" does not mean every API action succeeds.** Read the error's reason/message.

## 10. Privilege-escalation paths to control

### 10.1. Granting Roles/Bindings is not a risk-free operation

Suppose someone is only allowed to create RoleBindings, without permission to read Secrets. If they could freely create a binding to a Secret-reading ClusterRole, they could **grant themselves permissions**. Kubernetes includes anti-privilege-escalation checks when creating/updating Roles/ClusterRoles and RoleBindings/ClusterRoleBindings.

Under standard behavior:

- When creating/updating a Role or ClusterRole, the API server normally checks whether the actor already holds the permissions defined in the rules, or holds the special `escalate` permission appropriately.
- When creating/updating a binding to a Role/ClusterRole, the API server checks whether the actor already holds all permissions of the bound role in the matching scope, or holds the `bind` permission on that role.
- These checks aim to prevent a principal with only RBAC-object-editing permissions from **granting themselves privileges they do not already own**.

**Do not treat these checks as the sole shield:** administrators or users with `bind`, `escalate`, `impersonate`, permission to create Pods using powerful ServiceAccounts, or webhook-editing permissions may have other escalation paths. RBAC must be reviewed by the **practical capabilities** of all grants.

### 10.2. `bind`, `escalate`, and `impersonate`

| Special verb | Related resource | Risk |
| --- | --- | --- |
| `bind` | Roles/ClusterRoles | Allows creating a binding referencing a role with permissions the creator lacks, if bind scope suffices |
| `escalate` | Roles/ClusterRoles | Can create/update rules expanding beyond current permissions |
| `impersonate` | Users/Groups/ServiceAccounts or matching identity fields | Can send API requests bearing another principal's identity within allowed bounds |

Do not grant these verbs to ordinary ServiceAccounts for "self-managing roles". They **undermine least privilege** if used broadly.

### 10.3. Permission to create Pods can indirectly exploit a powerful ServiceAccount

A critical point:

> Within a namespace, if a user can create Pods and choose `serviceAccountName` as a powerful ServiceAccount, they may be able to run workloads with that SA's credentials, even without being directly granted the SA's permissions.

Dangerous example:

~~~text
User "developer":
  create Pods in namespace team-a

ServiceAccount "ops-admin":
  ClusterRoleBinding to broad administrative permissions

Developer creates a Pod using serviceAccountName=ops-admin
→ The Pod can receive mounted credentials and call the API with broad permissions.
~~~

**Therefore, protecting ServiceAccounts is not achieved merely by locking RoleBinding edits.** You must control permissions to create Pods/Deployments/Jobs, admission policies for ServiceAccount usage, image trust, token mounts, and isolate powerful workloads into namespaces/tenancies with appropriate boundaries.

### 10.4. `pods/exec` and `pods/portforward` permissions are also sensitive

`exec` can help read filesystems containing mounted Secrets/tokens or act inside Pods with special network access. `portforward` can open paths to internal admin ports. These permissions differ markedly from `get pods`, even though teams sometimes lump them under "Pod observation permissions".

Best practices:

- Only grant `get pods/log` for normal log needs.
- Grant `pods/exec` to on-call with approval/audit in appropriate environments.
- Do not grant `pods/portforward` to all users if sensitive admin endpoints exist.
- Restrict Pod labels/owners, ServiceAccount permissions, and network egress.
- Record operations via appropriate audit/tracing without exposing Secret contents in logs.

### 10.5. `secrets`, `serviceaccounts/token`, and impersonation permissions

`get/list secrets` can expose credentials. `create serviceaccounts/token` can allow minting ServiceAccount tokens within granted scope, subject to API admission and requester policies. `create pods` combined with ServiceAccount selection can provide a path to use another identity.

Thus, a Role without wildcards **can still be very powerful** if granted the wrong resource/subresource. Every rule requires security-impact review, not just counting verbs.

### 10.6. `roleRef` is immutable after binding creation

`roleRef` on a RoleBinding/ClusterRoleBinding **cannot be modified directly like a normal field** under Kubernetes API semantics. To switch a binding to another role, the standard approach is to **delete and recreate the binding** (or use a controlled reconciler) with an appropriate transition/review window.

Example:

~~~text
RoleBinding subject = Group team-dev
roleRef = Role pod-reader

Want to change roleRef → Role deployment-editor
→ plan a binding replacement, do not hot-patch roleRef.
~~~

**Do not rush deletion/recreation in production** because it can create a permission outage or temporarily expose unintended access. In GitOps, manage changes via PR, rendered YAML inspection, and a rollback plan.

### 10.7. Changing a Role's rules changes permissions for every binding

Suppose Role `shared-viewer` is referenced by five RoleBindings. Adding `get secrets` to `shared-viewer` can open Secret read access to **every subject** across all five bindings in the relevant namespace.

To open a permission for just one group, you should normally create a separate narrow Role and bind only that group rather than adding sensitive permissions to a shared Role.

### 10.8. ClusterRole aggregation can expand permissions

ClusterRoles can be **aggregated via `aggregationRule`** based on labels on other ClusterRoles. A built-in/aggregated ClusterRole can change rules when components/CRDs add ClusterRoles with matching labels.

This is especially important for RoleBindings referencing built-in `view`/`edit`/`admin` ClusterRoles. Review:

~~~bash
kubectl get clusterrole view -o yaml
kubectl get clusterrole edit -o yaml
kubectl get clusterrole admin -o yaml
~~~

Run only when you have read access and need to inspect. **Do not edit system ClusterRoles** to fix permissions for a small application; create a minimal custom Role/ClusterRole for the requirement.

## 11. Verifying identity and permissions with kubectl

### 11.1. Check current context first

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
~~~

**Do not share kubeconfig contents containing client credentials or exec auth tokens externally.** `kubectl config view --minify` is useful to see the active context/namespace, yet output must still be handled safely.

Mistaking a staging context for production can cause **operations against the wrong cluster**, even when RBAC allows them. All change commands in labs must verify context, namespace, and owner.

### 11.2. `kubectl auth whoami`

If supported by client/server versions:

~~~bash
kubectl auth whoami
~~~

This command can show the username and groups recognized by the API server for the current request, subject to permissions and auth plugins. Illustrative example:

~~~text
ATTRIBUTE   VALUE
Username    dev.user@example.com
Groups      [team-checkout-observers system:authenticated]
~~~

**Do not guess groups solely from an IdP dashboard if the token/kubeconfig sent to the API server uses different claims.** Identifying exact username/groups explains why a RoleBinding matches or fails to match.

### 11.3. `kubectl auth can-i` for yourself

Check commands **do not perform actual create/delete operations**; they only query the authorizer:

~~~bash
kubectl auth can-i get pods -n checkout-staging
kubectl auth can-i list pods -n checkout-staging
kubectl auth can-i get pods/log -n checkout-staging
kubectl auth can-i create pods/exec -n checkout-staging
kubectl auth can-i get secrets -n checkout-staging
kubectl auth can-i patch deployments -n checkout-staging
kubectl auth can-i update deployments/scale -n checkout-staging
kubectl auth can-i get nodes
~~~

Results are typically `yes` or `no`. When requests involve special authorizers/admission, **`can-i` may not predict the full final outcome of a real request**: for instance, admission/quota can block it even when authorization returns `yes`.

### 11.4. `kubectl auth can-i --list`

~~~bash
kubectl auth can-i --list -n checkout-staging
~~~

The command can summarize permissions in the namespace via `SelfSubjectRulesReview`, helping spot wildcards or broad resource privileges. However, the output **may be incomplete/not fully represented** with certain authorizers or complex permissions, and does not replace checking explicit actions.

**Do not use `can-i --list` and conclude a user cannot do anything unlisted** when the cluster has non-RBAC authorizers or special impersonation permissions.

### 11.5. Be careful with `--as` and `--as-group`

Example:

~~~bash
# Run only if the operator IS PERMITTED to impersonate this user.
kubectl auth can-i get pods -n checkout-staging \
  --as=dev.user@example.com

# Run only if permitted to impersonate both the identity and matching group.
kubectl auth can-i get pods -n checkout-staging \
  --as=dev.user@example.com \
  --as-group=team-checkout-observers
~~~

**`--as` is not "check someone else's permissions for free".** It requires the caller to hold appropriate `impersonate` permissions; if missing, the result is normally `Forbidden` due to lacking impersonation, **not proof that the target User lacks `get pods`**.

For a ServiceAccount:

~~~bash
# ALSO requires impersonate permission; not runnable by default for regular users.
kubectl auth can-i list pods -n reports \
  --as=system:serviceaccount:reports:report-reader
~~~

Do not grant broad `impersonate` just for lab convenience. The hands-on lab below uses **a Pod with its own ServiceAccount token in a lab namespace** to test the API under the real identity without needing personal impersonation rights.

### 11.6. Reading RoleBindings, ClusterRoleBindings, and rules

~~~bash
kubectl -n checkout-staging get roles,rolebindings
kubectl -n checkout-staging describe rolebinding checkout-observer-group
kubectl -n checkout-staging get role checkout-observer -o yaml
kubectl -n checkout-staging get rolebinding checkout-observer-group -o yaml

# Cluster-scoped only when read permission is granted:
kubectl get clusterrolebindings
kubectl get clusterroles
~~~

If you lack permission to list ClusterRoleBindings, **do not assume no binding grants cluster-wide permissions**. Ask the platform/security owner to run the query with appropriate privileges and provide an approved summary.

### 11.7. Distinguish `whoami` from `can-i`

~~~text
kubectl auth whoami
  → WHO am I authenticated as? Which groups do I belong to?

kubectl auth can-i get pods -n staging
  → Is a GET Pod request in namespace staging authorized?

kubectl get pods -n staging
  → Real API action; also subject to network/admission/API availability/semantics.
~~~

**To diagnose accurately, you need real identity, permissions at the right scope, and the actual request error.**

## 12. Controlled lab: granting permissions to a ServiceAccount, verifying 200 and 403

### 12.1. Objectives and safety boundaries

In a **dedicated test namespace** `rbac-subjects-lab`, you will:

1. Create ServiceAccount `api-observer`.
2. Create Role `pod-observer` allowing `get/list/watch pods` and `get pods/log`.
3. Create RoleBinding `pod-observer-to-sa` pointing to the ServiceAccount.
4. Create Pod `authz-client` using that ServiceAccount, with **a projected token mounted solely for the lab**.
5. From the Pod, call the API server over HTTPS: verify **list Pods** is allowed while **list Secrets** and **list ConfigMaps** are not granted.
6. Create a second Role/RoleBinding allowing reading ConfigMaps; demonstrate **additive permissions** without editing the old Role.
7. Verify Secrets remain ungranted, then clean up only the lab resources.

**The lab does not need `cluster-admin`, does not create ClusterRoleBindings, and does not require impersonation.** However, to `kubectl exec` into the lab Pod, the operator themselves must have `create pods/exec` in the namespace. If not, **skip the exec step** and have an authorized platform reviewer verify; do not grant yourself extra permissions.

Do not run on production or shared namespaces. Do not read any Secret data; only ask the API to list Secrets and **observe only the HTTP status** to distinguish permissions, without printing payloads/credentials. Do not create long-lived ServiceAccount token Secrets.

### 12.2. Read-only preflight

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace rbac-subjects-lab

# Permissions needed in the lab namespace, depending on cluster policy.
kubectl auth can-i create serviceaccounts -n rbac-subjects-lab
kubectl auth can-i create roles -n rbac-subjects-lab
kubectl auth can-i create rolebindings -n rbac-subjects-lab
kubectl auth can-i create pods -n rbac-subjects-lab
kubectl auth can-i create pods/exec -n rbac-subjects-lab
~~~

`get namespace` may return `NotFound` if not yet created. Running `auth can-i` on a non-existent namespace only queries the authorizer; it does not guarantee namespace creation, quota/admission, or image pull will succeed.

Only when permitted and the namespace is not owned by someone else:

~~~bash
kubectl create namespace rbac-subjects-lab
kubectl -n rbac-subjects-lab get roles,rolebindings,serviceaccounts,pods
~~~

If the namespace already exists, **verify ownership first** or pick a different lab namespace and update manifests/commands consistently. Do not apply conflicting names to resources managed by another team.

### 12.3. ServiceAccount, Role, and RoleBinding manifest

Save as `rbac-base.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-observer
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-to-sa
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: rbac-subjects-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
~~~

**Permission analysis:**

~~~text
WHO:   system:serviceaccount:rbac-subjects-lab:api-observer
WHAT:  get/list/watch Pods; get pods/log
WHERE: rbac-subjects-lab
NOT:   list Secrets, list ConfigMaps, create pods/exec, edit Deployment
~~~

**NOT** above means **those permissions are not granted by this binding**; other bindings/global authorizers must still be checked if the cluster configures broad permissions for ServiceAccounts.

### 12.4. Verification Pod using temporary ServiceAccount token

Save as `rbac-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: authz-client
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
    role: authz-client
spec:
  serviceAccountName: api-observer
  # Intentionally enabled in the lab to call the Kubernetes API as the real identity.
  automountServiceAccountToken: true
  restartPolicy: Never
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.11.1
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

This Pod includes protections:

- Runs non-root, non-privileged, with no hostPath/hostNetwork.
- Small CPU/memory requests/limits, creates no public Service.
- Only keeps a temporary test Pod; does not write tokens to other files.
- Uses the Kubernetes projected ServiceAccount token and CA bundle per Pod mechanism.
- Sends the token over HTTPS only to the **Kubernetes API Service itself**, not outside the cluster.

This is an **intentional exception** to the usual recommendation `automountServiceAccountToken: false`. Delete the Pod after the lab; workloads not calling the Kubernetes API should not enable token mounting just by copying examples.

### 12.5. Apply and verify identity in Pod spec

~~~bash
kubectl config current-context
kubectl -n rbac-subjects-lab get serviceaccounts,roles,rolebindings,pods

kubectl apply -f rbac-base.yaml
kubectl apply -f rbac-client.yaml

kubectl -n rbac-subjects-lab get serviceaccount api-observer
kubectl -n rbac-subjects-lab describe rolebinding pod-observer-to-sa
kubectl -n rbac-subjects-lab get pod authz-client -o wide
kubectl -n rbac-subjects-lab wait pod/authz-client \
  --for=condition=Ready --timeout=120s

# Confirm SA name without needing to retrieve the token.
kubectl -n rbac-subjects-lab get pod authz-client \
  -o jsonpath='{.spec.serviceAccountName}'
~~~

Expected `jsonpath` output is `api-observer`. If the Pod is Pending/ImagePullBackOff/Forbidden due to admission, inspect Events/quota/image policy; **do not change bindings to `cluster-admin`**.

### 12.6. Safely call the API server: print only HTTP status

**Prerequisite:** the operator has `create pods/exec` in the lab namespace. The command below **does not print the token and does not print response contents**. The Pod reads its token and CA bundle from the default volume, then queries three internal API URLs over HTTPS:

~~~bash
kubectl -n rbac-subjects-lab exec authz-client -c client -- \
  sh -c '
    set -eu
    SA=/var/run/secrets/kubernetes.io/serviceaccount
    API=https://kubernetes.default.svc
    request_status() {
      curl --silent --show-error \
        --cacert "$SA/ca.crt" \
        --header "Authorization: Bearer $(cat "$SA/token")" \
        --output /dev/null \
        --write-out "%{http_code}\n" \
        "$API$1"
    }
    echo "GET Pod list:"
    request_status /api/v1/namespaces/rbac-subjects-lab/pods
    echo "GET ConfigMap list:"
    request_status /api/v1/namespaces/rbac-subjects-lab/configmaps
    echo "GET Secret list:"
    request_status /api/v1/namespaces/rbac-subjects-lab/secrets
  '
~~~

**Expected if the cluster has no other broad grants:**

~~~text
GET Pod list:
200
GET ConfigMap list:
403
GET Secret list:
403
~~~

Meaning:

- `200`: API server accepted the identity and granted `list pods` in the namespace.
- `403`: request was authenticated, yet **not permitted to list** the corresponding resource per the authorizer; this is the expected least-privilege result in the lab.
- `401`: token/audience/expiration or authentication failed.
- `000` or curl error: problem with DNS, TLS, network, Service endpoint, or token file; cannot draw conclusions about RBAC.

**Note on tokens in processes:** the `curl` command constructs a header from the token while running; it does not print to stdout, though credentials could briefly appear in process arguments/diagnostics. Use only in a single-purpose demo Pod, never in production workloads. Real applications should use an **in-cluster Kubernetes client library** to manage tokens and TLS safely rather than assembling shell headers in jobs.

**If Secret list returns 200 despite the Role not granting it**, another RoleBinding/ClusterRoleBinding or authorizer in the cluster may be granting permissions to ServiceAccounts/system groups. Do not delete those bindings without verifying ownership; this signals a need for security review.

### 12.7. Create a second Role and RoleBinding to observe additive permissions

Save as `rbac-extra-configmap.yaml`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: configmap-reader-to-sa
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: rbac-subjects-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: configmap-reader
~~~

Apply in the approved lab:

~~~bash
kubectl apply -f rbac-extra-configmap.yaml
kubectl -n rbac-subjects-lab get rolebindings
kubectl -n rbac-subjects-lab describe rolebinding configmap-reader-to-sa
~~~

Re-run the exact API check from step 12.6. Expected:

~~~text
GET Pod list:       200
GET ConfigMap list: 200
GET Secret list:    403
~~~

Analysis:

~~~text
RoleBinding pod-observer-to-sa:
  {get/list/watch pods; get pods/log}

RoleBinding configmap-reader-to-sa:
  {get/list configmaps}

ServiceAccount api-observer permissions:
  union of the two sets above, in namespace rbac-subjects-lab

Neither binding adds list secrets.
~~~

**You do not need to restart the Pod** for the new RBAC rules to take effect in authorization; policy changes are used by the API server when handling subsequent requests after update. Still, there may be propagation/cache delays in authorizers/IdP or clients; send a fresh request and record the test timestamp.

### 12.8. Revoke the added permission while keeping the original permission

Delete only the binding **created by the lab**:

~~~bash
kubectl -n rbac-subjects-lab delete rolebinding configmap-reader-to-sa
~~~

Once the permission change takes effect, the ConfigMaps list check should return to **403** if no other grants remain. Pod list remains **200** because RoleBinding `pod-observer-to-sa` still exists.

**Do not delete the primary Role to "make everything deny" before checking other bindings**; deleting one binding does not revoke permissions granted by another binding.

### 12.9. Comparing User and Group equivalents without impersonate

In the lab namespace, examine three `subjects` options:

~~~yaml
# Option A: User (do not apply without knowing the real username).
subjects:
  - kind: User
    name: analyst@example.com
    apiGroup: rbac.authorization.k8s.io
~~~

~~~yaml
# Option B: Group (do not apply before verifying the real IdP group).
subjects:
  - kind: Group
    name: team-analysts
    apiGroup: rbac.authorization.k8s.io
~~~

~~~yaml
# Option C: ServiceAccount (practiced above).
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: rbac-subjects-lab
~~~

**Same `roleRef`, yet received by different identities.** RBAC does not automatically create a User/Group when applying a new RoleBinding, whereas a ServiceAccount needs the API resource to exist for Pods to use that identity.

### 12.10. Clean up the lab and verify

~~~bash
kubectl config current-context
kubectl -n rbac-subjects-lab get pods,serviceaccounts,roles,rolebindings

# Remove the Pod first so the lab token is no longer in use.
kubectl delete -f rbac-client.yaml --ignore-not-found

# If the ConfigMaps Role/Binding still exists, remove that exact lab file.
kubectl delete -f rbac-extra-configmap.yaml --ignore-not-found

# Remove the base Role/RoleBinding/ServiceAccount.
kubectl delete -f rbac-base.yaml --ignore-not-found

kubectl -n rbac-subjects-lab get pods,serviceaccounts,roles,rolebindings
~~~

The namespace typically still has the `default` ServiceAccount and system roles/bindings installed by admission/platform; **do not delete those**. Only delete the `rbac-subjects-lab` namespace if you created it yourself, confirmed it holds no resources belonging to others, and are permitted to delete namespaces.

### 12.11. When the lab does not allow `exec` or API egress

If you lack `pods/exec` permission, **do not grant it to yourself** and do not use impersonation to bypass permissions:

- You can still read the `Role`, `RoleBinding`, and draw up the expected permission matrix.
- An owner with permission to run `auth can-i --as=system:serviceaccount:...` can execute the check when approved.
- If the platform provides a sandbox/test harness running SelfSubjectAccessReview with a dedicated ServiceAccount, follow internal guidelines.
- If a network policy blocks egress from the Pod to the Kubernetes API, report **BLOCKER: API server unreachable** rather than concluding the RoleBinding is wrong.

The lab has met its theoretical goal as soon as you know **the granting principles and permission union**; lacking cluster privileges to execute is not a reason to widen RBAC beyond approved bounds.

## 13. Designing RBAC with the least-privilege principle

### 13.1. Start from the use case, not from the strongest role

Instead of:

~~~text
App gets Forbidden
→ bind cluster-admin
→ app works
→ leave it forever
~~~

Do this:

~~~text
App gets Forbidden
→ identify actual username/group/SA
→ identify exact verb + resource + apiGroup + namespace
→ create or update a narrow Role/RoleBinding with approval
→ verify the required action works
→ verify sensitive actions outside scope remain denied
→ store manifest and owner in GitOps
~~~

**Narrow permissions and negative testing** are just as important as testing required permissions.

### 13.2. Separate identities by environment

Example:

~~~text
checkout-staging:
  SA checkout-api-staging
  Group checkout-developers

checkout-production:
  SA checkout-api-prod
  Group checkout-oncall
~~~

Do not use the same ServiceAccount with an overly broad ClusterRoleBinding for both environments just because the app name matches. Separating namespaces and RBAC bindings by trust boundary reduces the risk of a staging token exposing production.

Note that **ServiceAccount identity includes namespace and name**, so `system:serviceaccount:checkout-staging:checkout-api` differs from `system:serviceaccount:checkout-production:checkout-api` despite sharing a local name.

### 13.3. Role for an application needing only one API resource type

A controller that only needs to read Leases to observe leader status:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: leader-lease-reader
  namespace: controllers
rules:
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["get", "list", "watch"]
~~~

If the controller genuinely needs to update a `Lease` for leader election, add `create`/`update`/`patch` per the actual API operations and proper design review. **Do not grant write permissions upfront** before verifying how the library uses Leases.

### 13.4. Separate log viewing from exec

Log-reading Role:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

No `pods/exec` or `pods/portforward`. This is a good pattern for someone who only needs to diagnose logs. For on-call requiring exec, create a separate role/binding with clear scope, permission review, and audit logging rather than bundling exec into every observation role.

### 13.5. "ClusterRole template + RoleBinding per namespace" model

When an organization has many namespaces:

~~~text
ClusterRole "workload-metadata-reader"
  get/list/watch Pods, Deployments, Services (no Secrets)

RoleBinding in team-a
  group team-a-viewers → ClusterRole workload-metadata-reader

RoleBinding in team-b
  group team-b-viewers → ClusterRole workload-metadata-reader
~~~

The benefit is standardized rules while namespaces grant them only to approved subjects. However, **ClusterRole is a shared object**: editing the ClusterRole's rules can simultaneously change permissions for all bindings pointing to it. Assign an owner and cluster-scale change review process.

### 13.6. CI/CD permissions

CI/CD needs to deploy applications without automatically needing `cluster-admin`. A solid design should:

- Use short-lived workload identity/tokens if supported by integrations, avoiding long-lived kubeconfigs with broad permissions.
- Separate CI deployment for staging and production.
- Grant in the target namespace only the verbs/resources actually needed by manifests/rendered templates.
- Restrict permission to modify RBAC/ServiceAccounts/Secrets/NetworkPolicy if the pipeline is not authorized for them.
- Audit the actor, workflow run, commit SHA, and approval.
- Check whether Helm/operators create **cluster-scoped resources**; such impacts require a separate workflow.
- Prevent the pipeline from editing RoleBindings to grant itself admin privileges.

**Caution:** `create/patch deployments` permissions can indirectly run containers with existing ServiceAccounts in the namespace. Even if the Role does not list `secrets`, workload creation capability can open data access paths without appropriate admission and isolation.

### 13.7. Permissions for monitoring

Monitoring typically needs:

- Reading discovery or resource metadata of appropriate Pods/Services/EndpointSlices.
- Reading metrics from network-allowed endpoints.
- Possibly reading `pods/log` if actually collecting logs via the API.

Do not automatically grant:

- `get/list/watch secrets`.
- `pods/exec`.
- `create/patch/delete deployments`.
- `create serviceaccounts/token`.
- `*` resources/verbs across all API groups.

If monitoring collects metrics from all namespaces, a **read-only ClusterRoleBinding** may fit some architectures, though you must first review rules and narrower options (RoleBindings in selected namespaces, tenant-scoped ServiceMonitor discovery).

### 13.8. ServiceAccount permissions and Pod Security

Organizations should combine:

1. **RBAC:** who can perform Kubernetes API operations.
2. **Pod Security/admission:** which securityContext/capabilities/host access Pods may run with, and which ServiceAccounts may be used per policy.
3. **NetworkPolicy:** which API server/network targets Pods can reach when supported by CNI.
4. **Secrets management:** how credentials are issued/rotated/used.
5. **Audit:** sensitive API requests are properly recorded.

One layer does not replace another. **A narrow RBAC binding will not save a cluster if a Pod still has hostPath/privileged and a broadly privileged token.** Conversely, a Pod blocked by NetworkPolicy does not mean its token is revoked if stolen.

### 13.9. Permission inventory per workload

An operations table:

| Workload/subject | Identity | Scope | Minimal rules | Owner |
| --- | --- | --- | --- | --- |
| `checkout-api` | SA `checkout/api` | `checkout` | No API needed, or only a specific ConfigMap | Checkout team |
| `invoice-controller` | SA `billing/invoice-controller` | `billing` | Get/list/watch Jobs | Billing team |
| `log-viewer` | Group `dev-observers` | `staging` | Get Pods and `pods/log` | Platform |
| `metrics-agent` | SA `observability/agent` | Approved namespaces | Read-only discovery | Observability |
| `cluster-operator` | Protected admin group | Cluster | Administration per approval | Platform/security |

This is a sample table, **not a pre-existing permission list**. During audits, compare desired policies in GitOps against live cluster bindings and IdP group memberships; document expiring exceptions.

### 13.10. Avoiding "permission drift" over time

Permission drift can arise from:

- Another RoleBinding created during an emergency and never deleted.
- A User switching teams while retaining Group membership.
- An aggregated ClusterRole gaining new rules when a new CRD is installed.
- One ServiceAccount shared across multiple workloads.
- An OIDC group name changing case/prefix, causing old bindings to mismatch or match wrongly.
- A newly created Namespace where a broad ClusterRoleBinding automatically takes effect.
- A controller/Helm chart auto-generating broad RBAC on every upgrade.

Remedies: periodic inventories, policy-as-code, auditing binding changes, owners/TTLs for emergency access, least-privilege reviews, and testing permissions from real identities.

## 14. Runbook: User/Group/ServiceAccount gets Forbidden

### 14.1. Distinguish 401, 403, and admission errors

| Error | Suspected layer | What to inspect |
| --- | --- | --- |
| `401 Unauthorized` or token invalid/expired | Authentication | Credentials, token audience/expiration, OIDC mapping |
| `403 Forbidden`: "User ... cannot list resource ..." | Authorization | Username/groups, binding, `roleRef`, rules, namespace |
| `Forbidden` from Pod Security/admission webhook | Admission | Pod security settings, policy, owner approval |
| `connection refused`/timeout reaching API server | Network/API availability | DNS, CNI, NetworkPolicy, endpoint, TLS, `kube-apiserver` health |
| `resource not found` | API/resource/namespace | Exact name, `apiGroup`, resource existence, API discovery |
| `roleRef cannot be changed` | Binding validation | RoleBinding/ClusterRoleBinding `roleRef` is immutable |
| `attempting to grant RBAC permissions not currently held` | RBAC escalation protection | Actor permissions, `bind`/`escalate`; requires owner approval |

A **Forbidden** error message can come from an admission policy rather than RBAC alone; read the **full reason/message**, rather than applying a single runbook blindly to every case.

### 14.2. Step 1 — Record the exact denied request

Hypothetical example:

~~~text
Error from server (Forbidden):
pods is forbidden: User "system:serviceaccount:billing:invoice-controller"
cannot list resource "pods" in API group "" in the namespace "billing"
~~~

Extract:

~~~text
WHO:         system:serviceaccount:billing:invoice-controller
VERB:        list
RESOURCE:    pods
API GROUP:   "" (core)
NAMESPACE:   billing
~~~

Then check whether that Pod genuinely needs `list pods`. If it only needs to monitor a specific Job, you can design narrower permissions instead of granting `list` on all Pods.

### 14.3. Step 2 — Verify the real identity

If checking user permissions:

~~~bash
kubectl config current-context
kubectl auth whoami
~~~

If checking a ServiceAccount:

~~~bash
kubectl -n billing get pod TEN_POD \
  -o jsonpath='{.spec.serviceAccountName}'
kubectl -n billing get serviceaccount invoice-controller
~~~

The `serviceAccountName` field must match the bound SA name; if the Pod uses `default`, a binding granted to `invoice-controller` is irrelevant.

If the user uses OIDC, check the actual group claims arriving at the API server via an authorized tool, rather than relying on an internal group name in another document.

### 14.4. Step 3 — Verify the RoleBinding's namespace

~~~bash
kubectl -n billing get rolebindings
kubectl -n billing get rolebinding TEN_BINDING -o yaml
kubectl -n billing describe rolebinding TEN_BINDING
~~~

Check:

- Is the RoleBinding's `metadata.namespace` really **billing**?
- Is `subjects[].kind` the right User/Group/ServiceAccount?
- Does `subjects[].name` match the real identity name?
- For a ServiceAccount, does `subjects[].namespace` match **the SA's namespace**?
- Does `roleRef.kind` point to Role or ClusterRole, and does `roleRef.name` exist?

**Wrong RoleBinding namespace is a very common error:** a RoleBinding in `reports` does not grant `list Pods` in `billing`, even if the ServiceAccount subject has namespace `billing`.

### 14.5. Step 4 — Verify Role/ClusterRole rules

~~~bash
kubectl -n billing get role TEN_ROLE -o yaml
kubectl get clusterrole TEN_CLUSTERROLE -o yaml
~~~

Which command to run depends on `roleRef.kind` and the user's read RBAC. Check:

~~~text
Does apiGroups contain the right group?
Does resources contain the right resource/subresource?
Do verbs include the right list/get/watch/create/patch?
Is resourceNames restricting names?
Are the rules in the actual Role/ClusterRole referenced by the binding?
~~~

If `get pods` was granted while the command requires `list pods`, add `list` when genuinely needed. Do not combine into `verbs: ["*"]` just to reduce edits.

### 14.6. Step 5 — Check `can-i` at the right scope

For the current identity itself:

~~~bash
kubectl auth can-i list pods -n billing
kubectl auth can-i get pods/log -n billing
kubectl auth can-i get secrets -n billing
~~~

For a ServiceAccount, if the user **is not permitted to impersonate**, do not run `--as` as a default check. Use a sandbox Pod with the real SA as in Section 12's lab, or ask an owner with impersonate permission to verify via an approved tool.

### 14.7. Step 6 — Find all overlapping grants

If a request is **unexpectedly allowed**, check:

- RoleBindings in the namespace.
- ClusterRoleBindings applicable to the User/Groups/ServiceAccount.
- Multiple groups the user belongs to, including `system:authenticated` or system groups.
- Bindings for `system:serviceaccounts` or `system:serviceaccounts:<namespace>`.
- Roles or ClusterRoles recently modified/aggregated.
- Admission/authorization stacks outside standard RBAC.

A self-named binding `default-deny-role` does not override a ClusterRoleBinding `allow-global`. **RBAC has no deny precedence between RoleBindings.**

### 14.8. Step 7 — Case where RoleBinding was just created yet still 403

Possible reasons:

1. User/Group name does not match authentication.
2. RoleBinding is in the wrong namespace.
3. `roleRef` points to a non-existent Role or one lacking matching rules.
4. Wrong `apiGroups`; e.g., using core group `""` when the object is `apps/deployments`.
5. Missing subresource such as `pods/log` or `deployments/scale`.
6. Only `get` granted when the actual operation is `list`.
7. `resourceNames` restricts names and the request does not match.
8. Another admission/authorizer denies it.
9. The API request is sent using credentials different from the expected Pod/ServiceAccount.
10. Token/group membership has not been refreshed or authn mapping differs.

Do not solve it with a `cluster-admin` ClusterRoleBinding. Fix **the exact wrong point** in identity, binding, or rules.

### 14.9. Step 8 — Read audit logs, while protecting sensitive data

Kubernetes audit logs (if enabled and authorized) usually help identify:

- `user.username`, `user.groups`.
- Verb/resource/subresource/namespace/name of the API request.
- `responseStatus` and reason.
- Timestamp and UserAgent/request context.

Only platform/security owners should access the corresponding audit logs. **Do not dump audit logs containing tokens/Secrets/PII into lab write-ups.** Redact sensitive info when sending to support teams.

### 14.10. Documenting a permission grant decision

Template usable in a PR:

~~~text
WHO:
  Kind: ServiceAccount
  Identity: system:serviceaccount:billing:invoice-controller

PURPOSE:
  Controller only needs to observe Job status for business updates.

GRANT:
  namespace: billing
  apiGroup: batch
  resources: jobs
  verbs: get,list,watch

OUT OF SCOPE:
  secrets read, pods/exec, delete jobs, cluster-scoped resources

VALIDATION:
  positive: list jobs = allowed
  negative: list secrets = denied

OWNER/APPROVAL:
  Billing team and platform security review
~~~

Permissions must fit the function and be revocable when the workload no longer needs them.

## 15. Case study: a ClusterRoleBinding accidentally opens cluster-wide access

### 15.1. Context

A development team builds `release-observer` in the `observability` namespace to view Pod health in **two authorized namespaces**:

~~~text
Application:
  ServiceAccount = observability/release-observer

Requirement:
  list/watch Pods in namespace checkout-staging
  list/watch Pods in namespace inventory-staging

Not needed:
  get/list/watch Pods in any other namespace
  read Secrets
  exec into Pods
  update Deployments
  create ClusterRoleBinding
~~~

The team creates a reusable ClusterRole:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: release-pod-observer
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

The ClusterRole **does not yet grant permissions** to the ServiceAccount. Scope is determined by **the binding type**.

### 15.2. Mistake in a PR

An engineer uses a ClusterRoleBinding to avoid creating two RoleBindings:

~~~yaml
# WRONG-SCOPE SAMPLE — DO NOT APPLY.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: release-pod-observer-global
subjects:
  - kind: ServiceAccount
    name: release-observer
    namespace: observability
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: release-pod-observer
~~~

Result: this ServiceAccount gets `get/list/watch Pods` in **every namespace** per the ClusterRoleBinding, not just the two staging namespaces. It can read Pod metadata in production, platform systems, or newly created namespaces later, unless another authorization layer enforces a separate constraint.

**Exact same ClusterRole** yet **different binding type** creates an enormous difference in scope.

### 15.3. Fix with two namespaced RoleBindings

Create RoleBinding in `checkout-staging`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: release-observer-checkout
  namespace: checkout-staging
subjects:
  - kind: ServiceAccount
    name: release-observer
    namespace: observability
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: release-pod-observer
~~~

Create another RoleBinding in `inventory-staging`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: release-observer-inventory
  namespace: inventory-staging
subjects:
  - kind: ServiceAccount
    name: release-observer
    namespace: observability
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: release-pod-observer
~~~

**Same reusable ClusterRole**, yet each RoleBinding grants permissions only within the namespace containing the binding. `subjects[].namespace: observability` selects the SA in its source namespace without pulling the whole `observability` namespace into the data access scope.

### 15.4. Do not "fix by adding two RoleBindings" while keeping the old ClusterRoleBinding

If the broad ClusterRoleBinding remains:

~~~text
ClusterRoleBinding global:
  release-observer → list Pods in all namespaces

RoleBinding checkout-staging:
  release-observer → list Pods in checkout-staging

RoleBinding inventory-staging:
  release-observer → list Pods in inventory-staging

PERMISSION UNION = still lists Pods in all namespaces
~~~

Narrow RoleBindings **do not override** a broad ClusterRoleBinding. To narrow effective permissions, you must revoke the source grant from the broad ClusterRoleBinding per owner/approval workflow and verify no other binding grants equivalent permissions.

### 15.5. Safe remediation plan

1. Confirm all RoleBindings/ClusterRoleBindings applying to `release-observer` and system groups.
2. Confirm the authorized business scope: `checkout-staging`, `inventory-staging`.
3. Create the two namespaced RoleBindings as above via GitOps, verifying the exact ClusterRole rules.
4. Positive test: verify the ServiceAccount can still `list pods` in both namespaces.
5. Coordinate with the platform owner to **remove the global ClusterRoleBinding** after the narrow replacement works.
6. Negative test: verify the ServiceAccount **cannot** list Pods in out-of-scope namespaces (barring other grants).
7. Review audit logs to check if any out-of-scope access occurred while the broad permission existed.
8. Add policy-as-code blocking ClusterRoleBindings to regular application ServiceAccounts unless reviewed.

**Do not delete global bindings in production without confirming ownership**; it can cause outages for other workloads. Narrow permissions via controlled changes, prepare rollback, and verify effective access.

### 15.6. Lesson from the case study

The mistake was not the `get/list/watch` verbs (though they can still expose sensitive metadata), but the **ClusterRoleBinding scope**. A ClusterRole can be attached via RoleBindings only in needed namespaces, so "reusing a role" **does not mean granting cluster-wide permissions**.

When assigning permissions to a user, group, or ServiceAccount, **the Binding type is a security decision on par with the Role's rules**.

## 16. Misconceptions about assigning RBAC permissions

**"Creating a Role grants permissions to the User."** False. A RoleBinding/ClusterRoleBinding matching identity and scope is required.

**"RoleBinding and ClusterRoleBinding only differ in object name."** False. One is namespace-scoped, the other is cluster-scoped.

**"ClusterRoles can only be granted via ClusterRoleBinding."** False. A RoleBinding can reference a ClusterRole to grant namespaced permissions within that exact namespace.

**"A RoleBinding in namespace A can point to a Role in namespace B."** False under standard Kubernetes RBAC. `roleRef` points to a Role in the same namespace or a global ClusterRole.

**"`subjects[].namespace` determines where permissions take effect."** False for SAs. The RoleBinding's `metadata.namespace` determines permission scope; subject namespace selects the SA identity.

**"User/Group are Kubernetes objects that must be created first."** False. User/Group names come from the authenticator; Kubernetes RBAC has no general User/Group resource to create.

**"An email name in `subjects` means Kubernetes verifies that email."** False. It is merely a username string matched against the authenticated identity.

**"Group roles are a membership list written in YAML."** False. Group membership is managed by the IdP/authn.

**"A User only gets permissions from bindings explicitly naming that User."** False. Users also receive permissions via groups and applicable ClusterRoleBindings.

**"Multiple RoleBindings have deny/allow priority."** False. Standard RBAC adds allow permissions together, with no deny rules in Roles to override them.

**"If there is no binding in namespace A, the user definitely has no permissions there."** Not necessarily. A broad ClusterRoleBinding or another authorizer may exist.

**"ServiceAccount is a user account for password login."** False. It is an identity for workloads/APIs, typically via projected tokens.

**"A Pod can use any ServiceAccount in the cluster via `serviceAccountName`."** False. A Pod's `serviceAccountName` normally references a ServiceAccount in the **same namespace**.

**"Creating a ServiceAccount named `observer` makes Pods use it automatically."** False. Pods must specify `serviceAccountName: observer`; if omitted, they normally use `default`.

**"A ServiceAccount that doesn't need the API should still auto-mount a token."** False. Disable mounting when unneeded to reduce credential exposure surface.

**"ServiceAccount tokens aren't sensitive because they're internal to Kubernetes."** False. They are credentials to call the API under the SA's RBAC.

**"Having `get pods` grants exec into Pods."** False. `pods/exec` is a separate subresource with its own permissions.

**"Reading logs and reading Secrets are both read-only, so they're equally safe."** False. Secret data holds sensitive credentials; Pod logs can also contain sensitive data.

**"`get pods` is enough for `kubectl get pods` to list the whole namespace."** False. `get` on one object differs from `list` on a collection.

**"`resourceNames` restricts creating any resource in a namespace."** False. `create` has semantics where the name is not fixed that way and is not restricted accordingly.

**"`apiGroups: ['core']` is right for Pods."** False. The core API group is the empty string `""`.

**"ClusterRoleBinding can `roleRef` a namespaced Role."** False. ClusterRoleBinding references a ClusterRole.

**"Changing `roleRef` with `kubectl patch` is a normal operation."** False. `roleRef` is immutable in bindings; plan a binding replacement to change it.

**"A Role with wildcard rules only affects existing resources."** Unsafe. Wildcards can encompass additional APIs/CRDs as the cluster grows.

**"`kubectl auth can-i --as` requires no permissions."** False. Impersonation requires appropriate permission; lacking it can cause the check itself to return Forbidden.

**"`kubectl auth can-i` returning `yes` guarantees the API request will succeed."** False. Admission/quota/validation/network and timing can still cause the request to fail.

**"A RoleBinding giving a ServiceAccount from namespace A permissions in namespace B lets the Pod mount B's PVCs."** False. API permissions and cross-namespace PVC mounting are two separate mechanisms.

**"Assigning `cluster-admin` to fix Forbidden is a quick debug trick you can forget later."** False. It grants severe privileges and destroys least-privilege verification.

**"Someone who can create Pods without `get Secrets` definitely cannot touch Secrets."** Insufficient. Permissions to create workloads/mount Secrets/use powerful ServiceAccounts can be an indirect path; admission and tenancy isolation are required.

**"Reduce permissions by adding a Role named `deny`."** False. RBAC only adds allow rules; broad grants must be revoked at the source.

**"Group membership changed in the IdP appears in old tokens immediately."** Not necessarily. Token claims, lifetime/refresh, and mappings must be considered.

**"Deleting one RoleBinding revokes all permissions."** Not necessarily. Other bindings and ClusterRoleBindings may still grant permissions.

## 17. Self-check exercises and suggested answers

### Exercise 1 — Who, what permission, where?

A requirement says: "Allow QA to view Pod logs in the `shop-staging` namespace." What facts must you determine before writing YAML?

**Suggested answer:** Subject (User or Group QA; exact username/group from authenticator), verbs and resources (`get pods/log`, possibly `get pods` depending on client), namespace `shop-staging`, Role/RoleBinding owner, and existing permissions.

### Exercise 2 — Role without binding

You create Role `pod-reader` with the right rules in namespace `team-a`, yet the User still gets Forbidden when listing Pods. Why might that happen?

**Suggested answer:** No RoleBinding/ClusterRoleBinding grants those rules to the matching identity/group yet; check identity, RoleBinding namespace, `roleRef`, and existing grants.

### Exercise 3 — Distinguishing RoleBinding and ClusterRoleBinding

Group `dev-readers` only needs to read Pods in `staging`. Which binding type should you choose to avoid opening permissions in every namespace?

**Suggested answer:** **RoleBinding in `staging`**, referencing a local Role or reusable ClusterRole. A cluster-wide ClusterRoleBinding is unnecessary.

### Exercise 4 — ClusterRole via RoleBinding

ClusterRole `workload-viewer` has `get/list/watch pods`. A RoleBinding in `team-a` points to that ClusterRole. Can the subject group list Pods in `team-b` via this binding?

**Suggested answer:** No. The RoleBinding still only grants permissions **in the `team-a` namespace**; another binding in `team-b` or another broad grant would be needed.

### Exercise 5 — ClusterRoleBinding to Role

Is a manifest with `ClusterRoleBinding.roleRef.kind: Role` valid to grant namespace `team-a`'s Role across all namespaces?

**Suggested answer:** No under standard RBAC API. ClusterRoleBinding references a **ClusterRole**, not a namespaced Role.

### Exercise 6 — User is not an API object

You add subject `kind: User, name: alice@example.com`. Do you need to run `kubectl create user alice` first?

**Suggested answer:** No standard RBAC User API object like that exists. The username must match the identity passed to the API server by the authenticator.

### Exercise 7 — Group is not a list in YAML

A RoleBinding targets group `data-analysts`. Who decides whether Bob belongs to that group?

**Suggested answer:** IdP/SSO/authentication mapping and token claims, not the RoleBinding YAML. The security/IdP owner manages membership.

### Exercise 8 — Wrong username

The IdP sends username `oidc:alice-123` while the RoleBinding writes `alice@example.com`. Can the user get Forbidden?

**Suggested answer:** Yes. RBAC matches the exact subject name; verify the actual username (e.g., `kubectl auth whoami` if supported).

### Exercise 9 — Multiple groups add up

A user belongs to group A (read Pods) and group B (patch Deployments) in the same namespace. Binding A is read-only; can the user patch Deployments?

**Suggested answer:** Likely yes, via permissions from group B. RBAC grants **add up**; group A does not veto group B.

### Exercise 10 — Complete ServiceAccount subject

A RoleBinding in namespace `shared-data` wants to grant `get configmaps` to SA `worker` in namespace `jobs`. Fill in the RoleBinding's namespace and the subject's namespace.

**Suggested answer:** `metadata.namespace: shared-data`, `subjects[].namespace: jobs`, `subjects[].name: worker`.

### Exercise 11 — Wrong ServiceAccount namespace

A RoleBinding in `reports` lists SA name `reader`, namespace `report` (missing the `s`), while the Pod uses SA `reports/reader`. What happens?

**Suggested answer:** The subject does not match the actual identity; the binding grants no permissions to SA `reports/reader`. Fix the YAML under control with the exact SA namespace.

### Exercise 12 — Role in another namespace

A RoleBinding in `team-b` wants to use Role `reader` created in `team-a`. Can you write `roleRef.namespace: team-a`?

**Suggested answer:** No. `roleRef` targets a Role in the same namespace as the binding. To share rules, create a ClusterRole and a RoleBinding in each namespace.

### Exercise 13 — RoleBinding with multiple subjects

A RoleBinding has subjects User Alice, Group QA, and SA bot. Must a request match all three simultaneously to receive permissions?

**Suggested answer:** No. Each matching subject independently receives the permissions of `roleRef`; they are treated as **OR** across subjects.

### Exercise 14 — Core API group

A Role wants `get pods`. Should `apiGroups` be `["core"]` or `[""]`?

**Suggested answer:** `[""]` is the core API group. `"core"` is not the standard group for Pods.

### Exercise 15 — Deployment API group

A Role wants `list deployments`. What `apiGroups` and `resources` are required?

**Suggested answer:** `apiGroups: ["apps"]`, `resources: ["deployments"]`, `verbs: ["list"]` (optionally adding get/watch as needed).

### Exercise 16 — get vs. list

A user has `get pods` yet `kubectl get pods` still returns Forbidden. Why?

**Suggested answer:** Listing the whole namespace requires `list pods`, which differs from `get` on a named Pod. Check the actual API operation.

### Exercise 17 — Pod logs vs. Pod exec

An application needs to read Pod logs, yet the Role only has `get pods`. Which resource/verb should be added?

**Suggested answer:** `get pods/log` (and needed Pod metadata permissions per client); **do not** add `pods/exec` or wildcards.

### Exercise 18 — Dangerous exec permission

A user only needs to view Pod status; a colleague suggests `create pods/exec` to make debugging easier. Why shouldn't you?

**Suggested answer:** Exec can run commands inside the container, accessing mounted Secrets/tokens/files/network. Grant only narrow permissions like `get/list pods`; exec requires separate approval/auditing.

### Exercise 19 — ResourceName and list

A Role has `resourceNames: ["config-a"]` and `get/list` verbs on ConfigMaps. Is `kubectl get configmaps` without a selector automatically allowed?

**Suggested answer:** Not by default. `list/watch` with `resourceNames` requires a matching `metadata.name` field selector; fetching a single object by name can use `get configmap config-a`.

### Exercise 20 — resourceNames and create

You want to allow a user to create only ConfigMap `config-a` using a Role with `resourceNames: ["config-a"]`, `verbs: ["create"]`. Is this a reliable way to restrict `create`?

**Suggested answer:** No. `create` is not constrained by `resourceNames` in the expected manner. Admission controls or another design are needed; do not rely on that rule as a security boundary.

### Exercise 21 — Read-only Secret permission

Why should `get/list secrets` not be in a default Pod observation Role?

**Suggested answer:** Secrets can hold API keys/passwords/private keys; read permission accesses sensitive credentials. Grant only for real use cases with approval.

### Exercise 22 — Default ServiceAccount

A Deployment's Pod omits `serviceAccountName`. You assign a RoleBinding to SA `app-reader`, yet the app still gets Forbidden. Why?

**Suggested answer:** Pods normally use the `default` ServiceAccount if unspecified; set `serviceAccountName: app-reader` on the Pod and verify the actual template.

### Exercise 23 — No automount

A Pod uses `serviceAccountName: app-reader` with `automountServiceAccountToken: false`, and code tries to read the default token path. What happens?

**Suggested answer:** The token is not auto-mounted; the code has no credentials at that path and cannot authenticate as the SA that way. The RBAC binding still exists; an approved credential mechanism is needed if the app truly needs the API.

### Exercise 24 — ServiceAccount group

What is the impact scope of binding to Group `system:serviceaccounts`?

**Suggested answer:** It can affect **all ServiceAccounts** in the cluster within the binding scope. Very broad; do not assign sensitive permissions to this group.

### Exercise 25 — system:authenticated

A ClusterRoleBinding grants `list secrets` to Group `system:authenticated`. Is it safe because every request is authenticated?

**Suggested answer:** No. The group covers many identities, including workloads; granting cluster-wide Secret reads is a severe risk. Revoke it per owner/security change process.

### Exercise 26 — Role-adding permission

A user has `create rolebindings` but lacks Secret read permissions. They try to bind a Secret-reading ClusterRole to themselves. Does the API server enforce escalation controls?

**Suggested answer:** There are binding/escalation checks and the special `bind` permission to prevent granting unheld permissions. However, perform a comprehensive review of rights and other escape paths.

### Exercise 27 — Impersonation

`kubectl auth can-i get pods --as=system:serviceaccount:ns:bot` returns Forbidden. Can you conclude `bot` lacks `get pods`?

**Suggested answer:** No. The checker may **lack permission to impersonate `bot`**, so the check request itself was denied. Check the detailed error or ask an authorized owner.

### Exercise 28 — Changing roleRef

You want to switch a RoleBinding from Role `viewer` to `editor` via `kubectl patch rolebinding ... roleRef`. What must you remember?

**Suggested answer:** `roleRef` is immutable. Plan a binding replacement (delete/recreate or suitable reconciler) with approval and permission-window management.

### Exercise 29 — Deleted grant yet access remains

A user can still `list pods` despite deleting the `dev-reader` group's RoleBinding. Name two remaining sources of permissions.

**Suggested answer:** Another UserBinding, another GroupBinding, a cluster-wide ClusterRoleBinding, or another authorizer granting allow. Inventory total effective permissions.

### Exercise 30 — Cluster-scoped Nodes

A RoleBinding in `team-a` references a ClusterRole containing `get nodes`. Does that RoleBinding alone grant cluster-scoped `get node`?

**Suggested answer:** No. A namespaced RoleBinding does not make cluster resources like Nodes namespaced; a valid ClusterRoleBinding under governance is needed.

### Exercise 31 — New CRD and wildcards

A ClusterRole has `apiGroups: ["*"], resources: ["*"], verbs: ["*"]`. When a new CRD is installed, can permissions expand?

**Suggested answer:** Yes. Wildcards can apply to new resources; that is one reason to avoid wildcards when aiming for least privilege.

### Exercise 32 — Granting permissions to a Pod from another namespace

An SA `monitoring/scraper` needs to read Pods in `payments` but not in `inventory`. Should you use RoleBinding or ClusterRoleBinding?

**Suggested answer:** RoleBinding in **`payments`**, subject pointing to SA `monitoring/scraper`, `roleRef` to a local Role or reusable ClusterRole. Do not grant globally across all namespaces.

### Exercise 33 — API returns 401 vs. 403

A Pod calls the API server with an expired token and receives 401. Does adding a RoleBinding address the root cause?

**Suggested answer:** No. This is an authentication/token error; check token audience/expiration/mount/refresh. RBAC operates once the identity is authenticated.

### Exercise 34 — `can-i yes` yet create Pod is rejected

`kubectl auth can-i create pods -n staging` returns `yes`, yet `kubectl apply` of the Pod is rejected by Pod Security admission due to a privileged container. Is there a contradiction?

**Suggested answer:** No. RBAC authorization grants the API verb; admission still inspects Pod policy and can reject it.

### Exercise 35 — Comprehensive scenario analysis

A ServiceAccount `observability/metrics-agent` has grants:

~~~text
RoleBinding in staging → ClusterRole workload-reader
  get/list/watch pods

RoleBinding in production → Role metrics-only
  get pods/log

Old ClusterRoleBinding → ClusterRole global-reader
  list pods
~~~

Can the agent list Pods in `production`? Does deleting the `staging` RoleBinding revoke the ability to list `production` Pods?

**Suggested answer:** The `global-reader` ClusterRoleBinding grants `list pods` cluster-wide, so it **can list `production` Pods** under standard RBAC; deleting the `staging` RoleBinding **does not revoke** that global permission. Address the broad grant with its owner and verify remaining grants.

## 18. Operations checklist and summary

### 18.1. Before granting permissions

- [ ] Identify the **real API request**: verb, `apiGroup`, resource/subresource, namespace, `resourceName` if any.
- [ ] Identify the real identity: User, Group, or ServiceAccount; do not guess from Pod name/email.
- [ ] For User/Group, confirm username and group claims supplied by the authenticator/IdP.
- [ ] For ServiceAccount, confirm namespace, name, and `Pod.spec.serviceAccountName`.
- [ ] Determine whether a **RoleBinding** suffices for a namespace or a **ClusterRoleBinding** is genuinely required.
- [ ] Avoid `ClusterRoleBinding` when permissions are only needed in a few namespaces.
- [ ] Distinguish the binding's `metadata.namespace` from the ServiceAccount's `subjects[].namespace`.
- [ ] Use `Role`/`ClusterRole` with minimal rules; do not add wildcards just to clear Forbidden.
- [ ] Check sensitive permissions: Secrets, ServiceAccount tokens, `pods/exec`, `pods/portforward`, `deployments/scale`, RBAC `bind`/`escalate`/`impersonate`.
- [ ] Check workload creation permissions (Pod/Deployment) that could lead to using a powerful ServiceAccount.
- [ ] Inventory existing bindings/grants to avoid expanding permissions unnecessarily.
- [ ] Record owner, approval, purpose, and expiration for temporary permissions.

### 18.2. When writing manifests

- [ ] `apiVersion: rbac.authorization.k8s.io/v1` for Role/ClusterRole/RoleBinding/ClusterRoleBinding.
- [ ] `rules[].apiGroups` accurate; core API uses `[""]`.
- [ ] `rules[].resources` states exact API resource/subresource names; avoid confusing `pods` with `pods/log` or `pods/exec`.
- [ ] `rules[].verbs` matches operations: `get` differs from `list`/`watch`; `update` differs from `patch`.
- [ ] Use `resourceNames` when possible and understand restrictions with `create`/`list`/`watch`.
- [ ] RoleBinding points to a Role in the same namespace or a global ClusterRole; ClusterRoleBinding points to a ClusterRole.
- [ ] User/Group subjects use `apiGroup: rbac.authorization.k8s.io`, matching authn identity names.
- [ ] ServiceAccount subjects have `kind: ServiceAccount`, exact `name` and `namespace`.
- [ ] Do not manually create `kind: User` or `kind: Group` YAML as Kubernetes resources unless the system has a dedicated CRD.
- [ ] Do not edit `roleRef` directly to switch roles; plan a binding replacement.
- [ ] Inspect rendered Helm/Kustomize manifests, especially wildcards and ClusterRoleBindings.
- [ ] Never place tokens/credentials in Git, ConfigMaps, logs, or artifacts.

### 18.3. When granting to a ServiceAccount used in Pods

- [ ] Only create a dedicated ServiceAccount when the workload needs its own identity/permissions.
- [ ] Confirm the actual Pod uses the intended `serviceAccountName`, not accidentally `default`.
- [ ] Disable `automountServiceAccountToken` if the workload does not need the Kubernetes API.
- [ ] If a token is needed, use projected tokens/TokenRequest with suitable lifecycle/rotation.
- [ ] Do not use long-lived ServiceAccount token Secrets as the default solution.
- [ ] Restrict controller permissions to exact needed verbs/resources/namespaces.
- [ ] Pair with admission to protect powerful ServiceAccounts from unauthorized workloads.
- [ ] Review NetworkPolicies allowing API egress when the workload needs it; distinguish network errors from Forbidden.
- [ ] Maintain an audit/incident runbook if a token or Pod is compromised.

### 18.4. When encountering Forbidden

- [ ] Determine whether it is a 401 authentication error, 403 authorization error, or another admission/validation error.
- [ ] Use `kubectl config current-context` to avoid diagnosing the wrong cluster.
- [ ] Use `kubectl auth whoami` when supported to confirm current username/groups.
- [ ] Use `kubectl auth can-i <verb> <resource> -n <ns>` for your own identity.
- [ ] Do not use `--as`/`--as-group` unless authorized to impersonate.
- [ ] Inspect RoleBinding namespace/subjects/`roleRef` and Role rules.
- [ ] Verify `apiGroups`, `resources`/subresources, `verbs`, and `resourceNames`.
- [ ] For a ServiceAccount, verify a valid mounted token and exact SA in the Pod spec.
- [ ] If a request is blocked, **do not grant `cluster-admin`** as a quick fix.
- [ ] If a request is unexpectedly allowed, locate all overlapping GroupBindings/ClusterRoleBindings.
- [ ] Check audit logs via authorized privileges; never expose data/Secrets.
- [ ] After fixing, test both **valid actions** and **sensitive disallowed actions**.

### 18.5. When moving to GitOps/production

- [ ] Role/Binding manifests are managed under a source of truth and owner.
- [ ] Any change to a shared `ClusterRole` is reviewed for impact across all bindings.
- [ ] ClusterRole aggregation and new CRDs are accounted for in wildcard/built-in roles.
- [ ] Strategy exists for updating bindings given immutable `roleRef`, avoiding unexpected outages.
- [ ] Emergency privileges have time limits/owners and are reviewed post-incident.
- [ ] Group membership is governed by the IdP with offboarding/audits.
- [ ] Inspect cross-namespace grants, especially for central ServiceAccounts.
- [ ] Do not create ClusterRoleBindings instead of multiple RoleBindings just for convenience.
- [ ] Do not give CI/CD `bind`, `escalate`, or `impersonate` without a justified use case and review.
- [ ] RBAC, admission/Pod Security, NetworkPolicy, secret management, and auditing combine into defense-in-depth.

### 18.6. Quick reference table

| Question | Short answer |
| --- | --- |
| **Who is assigned permissions?** | Subject `User`, `Group`, or `ServiceAccount` |
| **Where are User/Group created?** | Identities from authentication/IdP; **no standard RBAC User/Group API object** |
| **Does an SA have a namespace?** | Yes, username form `system:serviceaccount:ns:name` |
| **Where do permissions live?** | `Role.rules` or `ClusterRole.rules` |
| **What connects permissions to a subject?** | `RoleBinding` or `ClusterRoleBinding` |
| **Where does a RoleBinding grant access?** | The namespace in the RoleBinding's `metadata.namespace` |
| **What does Subject SA namespace indicate?** | The namespace where the **ServiceAccount** exists |
| **Can a RoleBinding reference a ClusterRole?** | **Yes**, yet permissions remain namespaced |
| **Can a ClusterRoleBinding reference a Role?** | **No**, it references a ClusterRole |
| **How do multiple bindings combine?** | Union of allow permissions; no standard deny precedence |
| **Does `get pods` include `list pods`?** | No |
| **Does `get pods` include exec/logs?** | No; separate subresources |
| **Is `get secrets` sensitive?** | Yes, can read credentials |
| **Can `can-i --as` be used freely?** | No, requires `impersonate` permission |
| **Can `roleRef` be edited directly?** | Immutable; requires controlled binding replacement |
| **Granting permission = API call guaranteed to succeed?** | No; authn, admission, validation, quota, network still apply |

### 18.7. Five-question verification mindset

For every request needing permissions, ask in order:

1. **Who is sending the request?** Real username, groups, and the Pod's ServiceAccount.
2. **What is the actual request?** Verb, API group, resource/subresource, namespace, resource name.
3. **Which permissions are defined?** Read rules; do not guess from names like `viewer`/`editor`.
4. **Which binding grants them and at what scope?** RoleBinding or ClusterRoleBinding, exact subject and `roleRef`; check overlapping grants too.
5. **Do other layers apply?** Authentication, admission, NetworkPolicy, tokens, quota, API availability, audit, and ownership.

### 18.8. Conclusion

**Assigning permissions in Kubernetes RBAC means connecting three components: identity (`User`/`Group`/`ServiceAccount`), permission set (`Role`/`ClusterRole`), and enforcement scope (`RoleBinding`/`ClusterRoleBinding`).** User/Group typically come from external authentication platforms; ServiceAccount is a namespaced Kubernetes resource usually representing Pods. Mistaking subject name, API group, subresource, or binding namespace can cause permissions **not to work**, while mistaking RoleBinding for ClusterRoleBinding can open **cluster-wide** permissions unintentionally.

Standard RBAC **adds allow permissions together**; it has no deny rule to override a broad grant. Securing the system requires managing User/Group memberships, designing dedicated ServiceAccounts, assigning exact verbs/resources, controlling `bind`/`escalate`/`impersonate`, avoiding indiscriminate `secrets`/`pods/exec` or wildcards, and testing both required permissions and actions that must be denied.

Across Kubernetes deployment, updates, scheduling, autoscaling, and troubleshooting workflows, RBAC does not stand alone: API permissions work alongside **authentication, admission, NetworkPolicy, Secret management, CSI/storage, Service routing, and auditing**. A good policy lets workloads and operations teams perform **the right job in the right namespace**, while reducing blast radius if an account or Pod is compromised. That is the foundation of operating a cluster by desired state **and the principle of least privilege**.
