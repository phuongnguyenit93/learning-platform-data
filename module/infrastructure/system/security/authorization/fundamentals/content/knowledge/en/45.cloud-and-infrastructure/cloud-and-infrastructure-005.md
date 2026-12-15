# Kubernetes RBAC — Authorizing Access to Resources in Kubernetes

> **Chapter:** Cloud and Infrastructure  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — mastering authorization fundamentals by **subject, action, resource, and context**; distinguishing authentication from authorization decisions; practicing RBAC, object-level and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

Kubernetes manages workloads, configurations, and infrastructure resources through the Kubernetes API server. Someone may be able to log in to a cluster yet not be permitted to read Secrets, modify Deployments, or run commands inside containers. **Kubernetes RBAC (Role-Based Access Control)** is a role-based authorization mechanism: rules describe permitted actions on API resources, and bindings attach roles to users, groups, or ServiceAccounts.

Example: a deployment team only needs to view Deployment status in the `payments` namespace. Granting `cluster-admin` so they can run `kubectl get deployments` gives them far broader permissions, such as reading Secrets, creating Pods, altering RBAC, or affecting other namespaces. A Role granting only `get`, `list`, and `watch` on `deployments` in `payments` is far more appropriate.

This lesson explains how to read and design RBAC, understand namespace/cluster scopes, authorize ServiceAccounts, identify privilege escalation paths, and test effective permissions via the Kubernetes API.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish authentication, authorization, and admission control in the Kubernetes API server request lifecycle.
2. Explain the structure of an RBAC rule: `apiGroups`, `resources`, `verbs`, `resourceNames`, and non-resource URLs.
3. Distinguish `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding`.
4. Design least-privilege permissions for users, groups, and ServiceAccounts tailored to namespace and task.
5. Identify risks from wildcards, reading Secrets, creating Pods, `pods/exec`, impersonation, `bind`, `escalate`, and `cluster-admin`.
6. Check effective permissions, detect over-privilege, and establish RBAC review, audit, revocation, and testing processes.

## 2. How Does Kubernetes Handle Authentication and Authorization?

When a client sends a request to the Kubernetes API server, the system must determine **who is calling** and **whether the request is permitted**. At a high level:

```text
kubectl / controller / application
        |
        v
Kubernetes API Server
        |
        +--> Authentication
        |      Verify credentials and establish user identity
        |
        +--> Authorization
        |      RBAC / Node / Webhook / other authorizers
        |
        +--> Admission Control
        |      Validate or mutate request as appropriate
        |
        v
Persistence / API response
```

- **Authentication:** verifies credentials and produces subject identity details such as username, UID, groups, and extra attributes. For instance, a ServiceAccount is identified by namespace and name.
- **Authorization:** decides whether the subject is allowed to perform the verb on the resource or API endpoint within the request scope. RBAC is a common authorizer.
- **Admission control:** validates or mutates a request after authorization passes but before persistence. Admission can check object contents, image registries, security contexts, or deployment policies.

The three stages have distinct roles. A Pod rejected by an admission policy does not mean RBAC is misconfigured; conversely, RBAC permitting Pod creation does not mean the object satisfies admission policies.

### 2.1. RBAC Is Authorization, Not Authentication

A kubeconfig may authenticate successfully via client certificate, token, or another credential mechanism. The API server then extracts the user identity and evaluates configured authorizers. **Holding valid credentials does not mean holding cluster admin rights.**

Example:

- User `alice` authenticates successfully.
- Alice belongs to group `team-readers`.
- A RoleBinding binds `team-readers` to Role `deployment-reader` in namespace `payments`.
- Alice can read Deployments in `payments`, but cannot implicitly read Secrets or manipulate Deployments in namespace `finance`.

### 2.2. RBAC and the Subject–Action–Resource–Context Model

| Authorization Component | In Kubernetes | Example |
|---|---|---|
| **Subject** | User, group, or ServiceAccount | `system:serviceaccount:payments:reporter` |
| **Action** | API verb | `get`, `list`, `watch`, `patch` |
| **Resource** | API resource and subresource | `deployments`, `pods/log`, `pods/exec` |
| **Context/scope** | API group, namespace, resource name, and authorizer-supported request attributes | RoleBinding scoped to `payments` |

Kubernetes RBAC focuses on subject, verb, API group, resource, and binding scope. An RBAC rule **is not a general-purpose ABAC policy**: it cannot natively express arbitrary conditions like "only from corporate IP," "only within 5 minutes of MFA," or "only when a ticket is approved." Such requirements must be handled at the appropriate layer such as identity/gateway, admission policies, or securely designed and operated webhook authorizers.

## 3. Structure of an RBAC Rule

A Kubernetes RBAC rule typically uses these fields:

```yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
```

- `apiGroups`: the API group containing the resource. The core API group is written as an empty string `""`, not `"core"`.
- `resources`: resource names, optionally including subresources formatted as `resource/subresource`.
- `verbs`: permitted API actions.
- `resourceNames`: optional, restricts certain operations to specific resource names.
- `nonResourceURLs`: used for non-resource endpoints, typically appearing in ClusterRoles, such as certain API health/metrics paths if configured authorizers allow.

### 3.1. API Groups and Resources

| Resource | API Group | Resource Name |
|---|---|---|
| Pods, Services, Secrets, ConfigMaps | `""` | `pods`, `services`, `secrets`, `configmaps` |
| Deployments, ReplicaSets | `apps` | `deployments`, `replicasets` |
| Jobs, CronJobs | `batch` | `jobs`, `cronjobs` |
| Ingresses | `networking.k8s.io` | `ingresses` |
| Roles, RoleBindings | `rbac.authorization.k8s.io` | `roles`, `rolebindings` |
| Custom resources | API group declared by CRD | E.g., `widgets.example.com` as group, `widgets` as resource |

Resource names are generally plural and lowercase. Check API discovery or the specific cluster's API documentation when using CRDs and custom API versions; never guess the group from the kind name.

### 3.2. Verbs

Common verbs include:

| Verb | General Meaning | Operation Example |
|---|---|---|
| `get` | Read one resource by name | `kubectl get deployment web` |
| `list` | List a collection | `kubectl get deployments` |
| `watch` | Stream changes | Controller watching Pods |
| `create` | Create a resource | Creating a Deployment or Pod |
| `update` | Replace/update resource per API | `kubectl replace` |
| `patch` | Partially update | `kubectl patch deployment` |
| `delete` | Delete a resource | `kubectl delete pod` |
| `deletecollection` | Delete a collection if endpoint supports | Deleting multiple resources |
| `bind` | Attach role/clusterrole to subjects under relevant RBAC conditions | Creating RoleBinding |
| `escalate` | Create/edit roles with permissions exceeding current ones under special conditions | Elevating privileges via Role |
| `impersonate` | Act as another user/group/ServiceAccount or certain identity attributes | Calling API with another identity |

`bind`, `escalate`, and `impersonate` are sensitive permissions requiring thorough review. Never grant them as a convenience alongside ordinary read/deploy access.

**Note:** `get`, `list`, and `watch` on a resource often allow reading that resource's sensitive data. For instance, reading a Secret reads Secret contents, not just its name. Therefore, never grant read permissions on `secrets` unless genuinely required by the task.

### 3.3. Subresources

Some API operations are represented via subresources:

| Resource/Subresource | Meaning/Risk |
|---|---|
| `pods/log` | Reads container logs; logs may contain sensitive data |
| `pods/exec` | Executes commands inside containers; can access data and workload credentials |
| `pods/attach` | Attaches to a container process |
| `pods/portforward` | Creates forwarding tunnels to Pod ports |
| `deployments/scale` | Modifies replica counts |
| `deployments/status` | Accesses/updates status depending on verb and API |
| `certificatesigningrequests/approval` | Approves certificate signing requests, carrying high-privilege impact |

Do not confuse `pods` with `pods/exec`: permission to read Pods does not automatically permit running commands inside containers. However, permission to create Pods or modify workloads can create an **indirect path** to data and credentials, requiring evaluation under the threat model.

### 3.4. `resourceNames` Has Limitations

Example rule restricting read access to one ConfigMap named `app-config`:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-config"]
    verbs: ["get"]
```

Keep in mind:

- `resourceNames` restricts by resource name, not by arbitrary owner, label, field, or tenant logic.
- For `list` and `watch`, clients must send an appropriate field selector on `metadata.name` for a `resourceNames` rule to match; an unqualified collection list may not work as expected.
- `create` cannot be restricted by `resourceNames` in the same way because the object name is not in the create request URL at authorization time.
- Resource names are not globally unique IDs across all APIs; consider namespace and resource type.

Verify with real requests or `kubectl auth can-i`, rather than just reading YAML and assuming the rule behaves as expected.

### 3.5. RBAC Rules Are Additive

RBAC rules are **allow rules** and are additive: if any rule matches the subject, verb, resource, and scope, the RBAC authorizer returns allow. If no rule matches, the RBAC authorizer does not grant permission for the request; it does not create an explicit deny rule. Hence, adding a Role containing only allowed permissions cannot "override" a broad ClusterRoleBinding granted earlier.

To revoke permissions, locate and edit/delete the binding or rule that granted them, then re-verify effective permissions. If the API server configures multiple authorizers, the overall outcome depends on the authorizer chain and each authorizer's allow/deny/no-opinion response; do not infer that a narrow RBAC rule negates permission granted by another authorizer.

## 4. Role and ClusterRole

Kubernetes has two primary role types:

- **Role:** defines rules within one namespace. It grants no permissions outside that namespace.
- **ClusterRole:** defines rules at cluster scope; may include namespaced or cluster-scoped resources depending on how it is bound.

A Role is merely a **set of rules**. It grants permissions to no one until attached via a binding.

### 4.1. Role for a Deployment-Reading Team

Example for a team that only needs to observe Deployments in namespace `payments`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-reader
  namespace: payments
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
```

This Role does not allow editing Deployments, reading Secrets, or accessing other namespaces. If the team needs to inspect Pods to check status, add only the specific required resources/verbs after evaluation; never add `resources: ["*"]` and `verbs: ["*"]` just to silence command errors.

### 4.2. ClusterRole for Reading Selected Namespaced Resources

A ClusterRole can define a reusable permission set:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: workload-observer
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

When attached via a **RoleBinding** in a namespace, permissions on namespaced resources apply only within that namespace. When attached via a **ClusterRoleBinding**, permissions on namespaced resources apply across all namespaces. The exact same ClusterRole thus yields vastly different scopes depending on the binding.

### 4.3. Cluster-Scoped Permissions

Some resources such as `nodes`, `persistentvolumes`, or `clusterroles` are cluster-scoped. A namespaced Role cannot grant permissions on these resources. To assign appropriate access, you need a ClusterRole and a correspondingly scoped binding.

Even when a RoleBinding references a ClusterRole, it only grants permissions on **namespaced resources** within the RoleBinding's namespace; it grants no permissions on cluster-scoped resources like `nodes`. Cluster-scoped resources require a cluster-scoped binding and cluster-wide impact review.

Never switch to ClusterRoleBinding simply because RoleBinding "didn't work." First determine whether the resource is namespaced or cluster-scoped and what scope the user truly needs.

## 5. RoleBinding and ClusterRoleBinding

A binding attaches a Role/ClusterRole to one or more subjects.

| Binding | Can Reference | Permission Scope |
|---|---|---|
| **RoleBinding** | Role in same namespace or ClusterRole | Permissions scoped to RoleBinding's namespace for namespaced resources |
| **ClusterRoleBinding** | ClusterRole | Applies cluster-wide per the ClusterRole rules |

### 5.1. Binding a Role to a Group

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-readers
  namespace: payments
subjects:
  - kind: Group
    name: team-readers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
```

Group `team-readers` must match the group identity actually provided by the authentication layer. A group name in a RoleBinding does not create a group or verify membership. If the IdP changes group mappings while Kubernetes receives legacy groups, effective permissions may differ from expectations.

### 5.2. Using a ClusterRole Constrained by a RoleBinding

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observers-in-payments
  namespace: payments
subjects:
  - kind: Group
    name: platform-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: workload-observer
  apiGroup: rbac.authorization.k8s.io
```

This is a useful pattern to reuse a rule set while granting it within a specific namespace scope. Creating a ClusterRoleBinding for the same group would grant permissions on deployments, replicasets, and pods broadly across the cluster.

### 5.3. Cluster-Wide Bindings Require Clear Justification

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: cluster-observers
subjects:
  - kind: Group
    name: cluster-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: workload-observer
  apiGroup: rbac.authorization.k8s.io
```

This manifest illustrates structure only. Before applying, confirm the actual group, cluster-wide observation scope, and what data `get/list/watch` exposes. Permission to read Pods across all namespaces can expose environment variables, command arguments, images, volume mounts, or sensitive metadata depending on workloads.

## 6. ServiceAccount and Workload Identity

A **ServiceAccount** is an identity for processes running inside Pods or workloads that need to call the Kubernetes API. It is not a human user account. A ServiceAccount can be granted its own RoleBinding per namespace and responsibility.

Example creating a ServiceAccount for a controller that only observes Deployments in namespace `payments`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deployment-reporter
  namespace: payments
automountServiceAccountToken: false
```

If the workload genuinely needs to call the Kubernetes API, Pod configuration can enable appropriate token mounting or select automount settings as needed. Disabling automount on the ServiceAccount reduces credential exposure; it does not mean the workload automatically obtains other credentials.

RoleBinding granting permissions:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: reporter-can-read-deployments
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: deployment-reporter
    namespace: payments
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
```

In practice, a ServiceAccount subject has a username formatted as:

```text
system:serviceaccount:<namespace>:<serviceaccount-name>
```

Default groups may include `system:serviceaccounts`, `system:serviceaccounts:<namespace>`, and `system:authenticated` depending on the identity. Exercise caution when binding broad groups: granting permissions to all ServiceAccounts can include unintended workloads.

### 6.1. ServiceAccount Tokens

Modern Kubernetes typically uses projected, bound ServiceAccount tokens with appropriate expiration and audience instead of relying on auto-generated long-lived Secret tokens as in older versions. Use cluster-supported token mechanisms; never copy tokens into images, Git, logs, or ConfigMaps.

Principles:

- Mount tokens only into Pods that genuinely need to call the API server.
- Set audience and expiration per usage flow.
- Do not share one privileged ServiceAccount across unrelated workloads.
- Separate ServiceAccounts by namespace and responsibility.
- Never grant `get/list` on Secrets to "fetch tokens"; manage credentials through proper mechanisms.
- When a workload is compromised, treat its ServiceAccount's RBAC permissions as part of the blast radius.

### 6.2. The `default` ServiceAccount Is Not a Harmless Shared Account

Every namespace has a `default` ServiceAccount. Pods that do not specify a ServiceAccount usually run as this identity. If `default` is bound to broad permissions, any workload inadvertently using it inherits those permissions.

Inspect the actual ServiceAccount in Pod specs, related bindings, and token mounts. Creating dedicated ServiceAccounts per application/controller reduces blast radius and simplifies auditing.

## 7. RBAC Permissions Prone to Privilege Escalation

RBAC can let a subject manipulate workloads and **indirectly** attain higher permissions, even without holding `cluster-admin` directly.

| Permission | Why Sensitive |
|---|---|
| `get/list/watch secrets` | Reads credentials, tokens, keys, and sensitive configs |
| `create pods` | Can create workloads with unauthorized ServiceAccounts, volumes, or configs if lacking other controls |
| `update/patch deployments` | Can change image, command, volumes, ServiceAccount, or workload config |
| `pods/exec` | Runs commands inside containers, accessing data/credentials reachable by the container |
| `create rolebindings` | Can bind roles already permitted to bind, subject to RBAC constraints |
| `bind` | Permits binding a role/clusterrole under corresponding privileged conditions |
| `escalate` | Permits creating/modifying roles with permissions exceeding current ones |
| `impersonate` | Can call the API under another user/group/service account identity |
| `create serviceaccounts/token` | Requests tokens for a ServiceAccount if API and policies allow |
| `approve certificatesigningrequests` | Can issue/approve credentials with broad impact |
| `cluster-admin` | Nearly full cluster admin rights, capable of bypassing most RBAC boundaries |

### 7.1. Creating Pods Can Open Paths to ServiceAccount Permissions

A subject permitted to create Pods in a namespace can attempt to specify another ServiceAccount in the Pod spec. If that ServiceAccount holds high privileges, the new workload may receive its token and exercise its permissions, depending on token config, admission, and additional controls. Thus, **the `create pods` permission is not merely creating a harmless object**.

To reduce risk:

- Restrict who can create/modify workloads in sensitive namespaces.
- Use admission policies to restrict ServiceAccounts, host namespaces, privileged containers, `hostPath`, capabilities, image provenance, and dangerous fields as required.
- Disable token automounting on workloads that do not need the Kubernetes API.
- Avoid shared privileged ServiceAccounts.
- Control `patch/update` permissions on Deployments, DaemonSets, StatefulSets, and Jobs.
- Check indirect Pod creation paths through controllers, not only the `pods` endpoint.

### 7.2. Reading Secrets and Executing Inside Containers

`get` on a Secret can read credential contents. `pods/exec` can allow interacting with a workload that has access to Secrets or service credentials, even when the caller lacks direct Secret API read access. Log-reading permissions can also leak tokens or sensitive info if applications log them.

Do not treat these permissions as "read-only so low risk." Evaluate the **actual data and impact** enabled by the permission.

### 7.3. `bind`, `escalate`, and `impersonate`

- `bind` relates to attaching Roles/ClusterRoles. Kubernetes enforces escalation-prevention checks in many cases; `bind` can allow bypassing that check within the granted scope.
- `escalate` relates to creating/editing Roles or ClusterRoles containing permissions the caller does not hold; this is an especially dangerous permission.
- `impersonate` enables sending requests under another identity. If a subject can impersonate a user in an admin group, they inherit that identity's permissions during authorization.

Grant these permissions only to tightly controlled administrative workflows with review and audit. Never use them to "fix kubectl apply forbidden errors."

## 8. Wildcards, Aggregation, and Default Roles

### 8.1. Wildcards

Example:

```yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

Wildcards can cover resources, API groups, or verbs added in the future. When a cluster installs new CRDs or API extensions, a wildcard rule can expand permissions in ways the original author never anticipated.

Principles:

- Enumerate specific API groups, resources, and verbs.
- Avoid `resources: ["*"]` and `verbs: ["*"]` for application service accounts.
- Do not grant `apiGroups: ["*"]` if only `apps` or `batch` is needed.
- Review wildcards as special permission decisions with an owner and justification.
- Re-verify effective permissions after installing CRDs or upgrading the cluster.

### 8.2. ClusterRole Aggregation

Some ClusterRoles aggregate rules from other ClusterRoles using label selectors and the `aggregationRule` field. This is useful for extending built-in roles, yet labels on source roles can alter the aggregated permissions.

When reviewing aggregation:

- Identify which roles are selected by the selector.
- Check who can create/edit ClusterRoles and their corresponding labels.
- Monitor effective permissions after the aggregation controller updates.
- Do not assume an aggregated role keeps only its initial permissions.
- Re-test after installing extensions or changing labels.

### 8.3. Default Roles and Auto-Reconciliation

Kubernetes provides default ClusterRoles/ClusterRoleBindings, including system roles like `cluster-admin`, `admin`, `edit`, `view`, and roles for system components. Certain default RBAC objects are automatically reconciled (auto-reconciliation) by the API server on startup.

Do not arbitrarily modify or delete system roles to reduce permissions without understanding restoration behavior. Create custom roles tailored to organizational needs, review actual bindings, and verify effective permissions. The `view` role must also be understood in terms of readable data; never assume all view permissions are harmless.

## 9. RBAC Does Not Replace Other Protection Layers

Kubernetes RBAC decides **who can invoke which actions on API resources**, but does not address every security property of an object.

| Requirement | Appropriate Control Layer |
|---|---|
| Which user/group/ServiceAccount may call which API | Authentication + RBAC/authorizer |
| Pods may only use images from trusted registries | Admission policy / image verification |
| Containers do not run privileged | Pod Security Admission or equivalent policy |
| Workloads cannot use specific `hostPath` mounts | Admission policy |
| CPU/memory limits | ResourceQuota and LimitRange |
| Networking between Pods | NetworkPolicy and supporting CNI |
| Secrets encrypted at rest | Encryption at rest and key management |
| Conditions by time, IP, MFA, or ticket | Identity/gateway, webhook authorizer, or suitable policy layer |
| Object permissions inside an app running in cluster | Application authorization, not just Kubernetes RBAC |

### 9.1. Namespaces Are Not Automatically Complete Security Boundaries

Namespaces help organize and isolate many namespaced resources. Yet they do not replace controls over nodes, networking, storage, cluster-scoped resources, or the ability to create privileged workloads. If two teams are mutually untrusted at a high risk level, evaluate Pod isolation, node boundaries, network policies, storage, and cluster configuration; do not rely solely on RoleBindings.

### 9.2. Kubernetes Permissions vs. Application Permissions

A user with `get pods` does not gain permission to read business data inside the application; conversely, an application user may view orders without having access to the Kubernetes API. The two permission domains may relate, yet must be managed separately.

## 10. Least-Privilege RBAC Design Process

A practical design process:

1. **Define the task:** describe specific duties such as viewing Deployments, observing Pods, deploying releases, handling logs, or operating nodes. Avoid starting with "this team needs admin."
2. **Enumerate API resources and verbs:** use audit/API discovery and observe real commands to identify needed requests. A rollout status check does not inherently require update permissions on every resource.
3. **Choose scope:** Role + RoleBinding for one namespace; ClusterRole + RoleBinding to reuse rules per namespace; ClusterRole + ClusterRoleBinding only when cluster-wide or cluster-scoped access is genuinely needed.
4. **Separate identities:** use groups for human teams and dedicated ServiceAccounts per workload/controller. Avoid granting permissions to broad groups without approved justification.
5. **Write explicit manifests:** specify API groups, resources, verbs, and `resourceNames` where appropriate. Avoid wildcards and Secret read access unless required by the task.
6. **Verify effective access:** use `kubectl auth can-i`, inspect bindings, and use SubjectAccessReview/SelfSubjectAccessReview in the appropriate context. Verify both allow and deny.
7. **Review escalation paths:** check abilities to create Pods using strong ServiceAccounts, modify workloads, read Secrets, exec into containers, create bindings, impersonate, or edit policies.
8. **Monitor and revoke:** audit Role/ClusterRole/Binding changes, review subjects and unneeded permissions, delete stale bindings, and verify workloads post-revocation.

## 11. Verifying Permissions with `kubectl` and the Kubernetes API

### 11.1. `kubectl auth can-i`

Example checking whether the current user can read Deployments in namespace `payments`:

```bash
kubectl auth can-i get deployments.apps -n payments
kubectl auth can-i patch deployments.apps -n payments
kubectl auth can-i get secrets -n payments
kubectl auth can-i get pods --all-namespaces
```

You can check another subject via impersonation if the caller **already holds suitable impersonate permissions** and the environment allows:

```bash
kubectl auth can-i get deployments.apps -n payments \
  --as=alice \
  --as-group=team-readers

kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n payments \
  --as=alice \
  --as-group=team-readers
```

Never grant `impersonate` just so arbitrary users can run these commands. In CI, use a managed test identity with constrained impersonation permissions if truly needed. Never run tests under `cluster-admin` and assume ordinary users have equivalent permissions.

### 11.2. Inspecting Permission Lists

```bash
kubectl auth can-i --list -n payments
kubectl get role,rolebinding -n payments
kubectl get clusterrole,clusterrolebinding
kubectl get serviceaccounts -n payments
```

`kubectl auth can-i --list` is a useful view of permissions, yet results may depend on authorizers and cluster version/configuration query behavior. Never treat it as a complete substitute for auditing and policy analysis.

### 11.3. SubjectAccessReview and SelfSubjectAccessReview

The Kubernetes API provides access review resources:

- **SelfSubjectAccessReview:** the caller asks about permissions of the current request itself.
- **SubjectAccessReview:** evaluates permissions of a specified subject; creating this review requires appropriate permissions.
- **LocalSubjectAccessReview:** evaluates a subject within a specific namespace.

These APIs are helpful for admin tools or controllers needing to query the authorizer. Results reflect only the configured authorizer's decision at evaluation time; they do not check business logic or field-level policies inside applications.

## 12. Kubernetes RBAC Testing Matrix

Test suites should include both **positive controls** and negative tests. Denying a user from creating Pods does not prove the system restricts reading Secrets or impersonation.

Assume namespace `payments` has group `team-readers`, ServiceAccount `deployment-reporter`, and user `alice`.

| Test Case | Request | Expectation |
|---|---|---|
| Read Deployment in granted namespace | `get deployments -n payments` | Allow |
| Read Deployment outside namespace | `get deployments -n finance` | Deny if RoleBinding is only in payments |
| Edit Deployment | `patch deployments -n payments` | Deny for reader |
| Read Secret | `get secrets -n payments` | Deny unless granted |
| View Pod logs | `get pods/log -n payments` | Deny without subresource permission |
| Exec into Pod | `create pods/exec -n payments` | Deny unless granted |
| List Pods cluster-wide | `list pods --all-namespaces` | Deny with namespaced binding |
| Create RoleBinding | `create rolebindings -n payments` | Deny for reader |
| Bind privilege-escalating role | `bind` privileged role | Deny unless granted and RBAC conditions met |
| Create privilege-escalating role | `escalate` | Deny without special permission |
| Impersonate admin | `impersonate users/groups` | Deny unless granted |
| ServiceAccount reads Deployment | Request from reporter SA | Allow in granted namespace |
| ServiceAccount reads Secret | Request from reporter SA | Deny |
| ServiceAccount calls other namespace | Request in finance | Deny |
| Wildcard after adding CRD | New API resource | No unexpected permissions if rules are explicit |
| Revoke RoleBinding | Repeat request after deleting binding | Deny after change takes effect |
| Default SA | Pod without specified SA | Inherits no special permissions |
| RoleBinding to ClusterRole | Same ClusterRole, namespace payments | Scoped only to namespace for namespaced resources |
| ClusterRoleBinding | Same ClusterRole, cluster-wide binding | Exact reviewed scope, no accidental expansion |

### 12.1. Testing with a ServiceAccount

Example using `kubectl auth can-i` for a ServiceAccount:

```bash
kubectl auth can-i get deployments.apps \
  --as=system:serviceaccount:payments:deployment-reporter \
  -n payments

kubectl auth can-i get secrets \
  --as=system:serviceaccount:payments:deployment-reporter \
  -n payments

kubectl auth can-i list pods \
  --as=system:serviceaccount:payments:deployment-reporter \
  --all-namespaces
```

Impersonation commands only succeed if the caller has permission to impersonate that identity. They check authorization, and do not create or issue tokens for the ServiceAccount.

### 12.2. Testing Actual Behavior

`can-i` tests an authorization decision for one request shape, yet does not prove the full application/controller uses the right identity or lacks alternate paths. Run integration tests under the workload's real kubeconfig/ServiceAccount in a test namespace:

- Controller reads Deployments successfully.
- Controller is denied when reading Secrets or out-of-scope namespaces.
- Workloads not needing the API have no mounted tokens.
- No Pods or RoleBindings are created when requests are denied.
- Audit logs record RBAC changes and sensitive requests.
- After revoking a binding, the controller no longer retains old permissions beyond defined consistency bounds.

## 13. Auditing, Policy Review, and Permission Lifecycle Management

Kubernetes audit logging records requests to the API server per configured audit policy. For RBAC, watch for actions such as:

- Creating/modifying/deleting Roles and ClusterRoles.
- Creating/modifying/deleting RoleBindings and ClusterRoleBindings.
- Changing ServiceAccounts, token requests, and workload configurations.
- Reading Secrets, exec/attach/port-forward, and sensitive subresources.
- Using impersonation and certificate approval operations.
- Changing namespaces, admission policies, or CRDs that alter the permission surface.

A useful audit event should identify user/group/ServiceAccount, verb, resource/subresource, namespace, object name, response code, timestamp, and request source per log config. Avoid putting Secret contents or credentials into logs; select appropriate audit levels since logging request bodies of sensitive resources can itself create leaks.

### 13.1. Periodic Permission Reviews

A practical checklist:

1. Which subjects are bound to `cluster-admin` or equivalent roles?
2. Are any RoleBindings referencing a ClusterRole created in too many namespaces?
3. Are there unowned wildcards, `bind`, `escalate`, `impersonate`, Secret read permissions, or `pods/exec`?
4. Which ServiceAccounts have no active workloads yet still hold bindings?
5. Are broad groups like `system:authenticated` or all ServiceAccounts granted sensitive permissions?
6. Do custom roles have excess permissions compared to actual tasks?
7. Are default ServiceAccounts or token automounting expanding the blast radius?
8. Have new roles/CRDs/admission policies altered effective permissions?
9. Are revoked permissions reflected across relevant workloads, controllers, and credentials?

### 13.2. RBAC Changes Need Code-Style Review

Storing manifests in Git and reviewing diffs helps trace who altered permissions. An RBAC pull request should specify:

- Business task requiring the permissions.
- Subject/group/ServiceAccount receiving permissions.
- API groups, resources, verbs, and namespaces.
- Justification for each sensitive permission.
- Expected denied permissions and `kubectl auth can-i` results.
- Escalation assessment via Pods, Secrets, exec, bindings, and impersonation.
- Approvers, rollout plan, and rollback plan.

Do not review YAML in isolation: **a new binding can turn an existing ClusterRole into broad permissions for a new group**. Inspect both the rules and every subject attached to them.

## 14. Common Misconfigurations

| Mistake | Impact | Fix |
|---|---|---|
| Using `ClusterRoleBinding` instead of `RoleBinding` | Opens namespaced permissions cluster-wide | Use RoleBinding if only one namespace is needed |
| Granting `cluster-admin` to run one command | Overly broad privileges | Create minimal Role/ClusterRole |
| Wildcard resources/verbs | Permissions auto-expand as new APIs appear | Enumerate explicitly |
| Binding permissions to `system:authenticated` | Every authenticated identity receives permission | Bind specific groups/users/service accounts |
| Giving all ServiceAccounts Secret read access | Leaks credentials across many workloads | Separate ServiceAccounts and least privilege |
| Granting Pod creation without admission controls | Workloads can be used to reach other credentials/permissions | Restrict workloads and admission |
| Broad `pods/exec` permissions | Shell and data access inside containers | Grant by task, namespace, and audit |
| Arbitrarily granting `bind`/`escalate`/`impersonate` | Self-escalation or impersonation | Controlled privileged processes |
| Assuming RoleBinding restricts cluster-scoped resources | Misunderstood permission scope | Check scope of resource and binding |
| Assuming `resourceNames` restricts `create` | Rule does not behave as expected | Understand verb and API request limits |
| Reading manifests only without checking effective permissions | Misses group mappings and other bindings | Test `can-i`, audits, and integration |
| Using default SA for all workloads | Increases blast radius | Create dedicated ServiceAccounts |
| Ignoring indirect permissions via workloads | Escalation via tokens/Secrets/mounts | Threat-model Pod and controller paths |

## 15. Practice Lab: Designing RBAC for a Reporting App

**Scenario:** a cluster has namespaces `payments` and `finance`. A reporting application runs with ServiceAccount `deployment-reporter` in `payments` and only needs to watch Deployments and Pods to display status. Operations teams need to view logs of certain Pods under a separate process. Application tenant admins are not Kubernetes cluster admins.

**Requirements:**

1. Create a dedicated ServiceAccount for the reporter and a Role/RoleBinding allowing only `get/list/watch` on Deployments in `payments`.
2. Decide whether Pod read access is needed; if so, explain what metadata can be exposed and how to narrow scope.
3. Write `can-i` tests proving the reporter reads Deployments in `payments` yet cannot edit Deployments, read Secrets, exec into Pods, or access namespace `finance`.
4. Propose a separate role for operations teams to view `pods/log`, granted only for the required namespace and group.
5. Analyze why `create pods`, `patch deployments`, `get secrets`, `bind`, `escalate`, and `impersonate` can lead to escalation.
6. Audit ClusterRoleBindings and broad groups; describe how to detect unused ServiceAccounts that still hold permissions.
7. Describe admission controls to prevent the reporter workload from using privileged ServiceAccounts or running privileged containers unless approved.
8. Create an audit/review plan for changes to Roles, ClusterRoles, RoleBindings, and ClusterRoleBindings.
9. Define how to revoke bindings, verify new permissions, and confirm tokens/workloads no longer use lost permissions.

**Completion criteria:** reporter performs its exact task in namespace `payments`; cannot read Secrets, modify workloads, execute commands inside Pods, or access namespace `finance`. Every additional permission has an owner, justification, allow/deny tests, and auditing.

## 16. Principles to Remember

1. **Authentication verifies identity; Kubernetes RBAC decides permissions on API resources and verbs.**
2. **Roles define rules, bindings attach rules to subjects**; RoleBindings limit to namespace scope, whereas ClusterRoleBindings can open cluster-wide access.
3. **Least privilege must specify exact API groups, resources, subresources, and verbs**; avoid wildcards and `cluster-admin` unless the task requires them.
4. **ServiceAccounts are workload identities**; separate by application/task, restrict token mounting, and avoid granting excess permissions to the `default` account.
5. **Permissions to create/modify workloads, read Secrets, exec, bind, escalate, and impersonate can create privilege escalation paths**, requiring separate threat modeling and testing.
6. **RBAC does not replace admission, NetworkPolicy, Pod security, or application business authorization**; each layer enforces a different boundary.
7. **Verify effective permissions using `can-i`, review APIs, integration tests, and audits**, not just reading YAML; review and revoke bindings across the workload lifecycle.
