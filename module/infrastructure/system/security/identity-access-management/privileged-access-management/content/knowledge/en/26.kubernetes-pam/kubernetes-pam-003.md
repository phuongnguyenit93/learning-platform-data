# Kubernetes RBAC

## 1. RBAC in privileged access management

Kubernetes RBAC is a role-based authorization mechanism for requests to the Kubernetes API. It describes which identities are allowed to perform which actions on which resource types, within the appropriate scope.

In PAM, RBAC is an important part of translating business requests into concrete executable permissions. For example, an on-call engineer needs to view application status in a namespace; that engineer does not necessarily need permission to open a shell in a container, read Secrets, or administer the entire cluster.

A good permission grant must answer:

- Which principal is granted permissions?
- Which cluster is being operated on?
- In which namespace or across the entire cluster do the permissions take effect?
- Which resources, subresources, and verbs are allowed?
- Are there other paths that give the principal additional permissions?
- How long do the permissions exist and who is accountable for revoking them?
- How is activity linked to the requester and approval?

RBAC does not replace all of PAM. Identity authentication, credential management, approvals, time limits, auditing, and verification of permission termination are still required.

### Learning objectives

After this lesson, learners can:

1. Distinguish Role, ClusterRole, RoleBinding, and ClusterRoleBinding.
2. Read a rule by API group, resource, subresource, verb, and object name.
3. Design narrow permissions for operators and service accounts.
4. Identify paths to privilege via workloads and RBAC administration.
5. Implement a JIT workflow with appropriate readback, auditing, and revocation.

## 2. Where does RBAC sit in the request-processing flow?

A simplified flow:

```mermaid
flowchart LR
    C["Client sends request"] --> A["Authenticate identity"]
    A --> Z["Evaluate authorization"]
    Z --> M["Admission when applicable"]
    M --> R["Process resource"]
```

Authentication tells which identity the request belongs to. Authorization evaluates whether that identity is allowed to perform the requested action. Admission can check or process conditions related to object contents in applicable requests.

For example, being allowed to create a Pod does not mean a Pod with any configuration will be accepted. An admission control may reject a privileged configuration.

Conversely, admission allowing a Pod configuration does not itself grant Pod-creation permission to the caller. The two layers solve different questions. [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

### 2.1. RBAC is not where user identities are stored

In typical configurations, usernames and groups come from the authentication mechanism used by the cluster. Declaring a User subject in a binding does not create a new login account.

Subject names must match the identity the API server actually recognizes. A name on an SSO screen or a kubeconfig profile name is not guaranteed to be the username in Kubernetes.

For managed clusters, there may also be provider mapping or authorization layers. Inventory the cluster's actual model before concluding all permissions come from RBAC. [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/).

### 2.2. Do not infer permissions from the currently selected namespace

The namespace in a context only helps tools determine a default target for certain operations. Callers can request another namespace if they know its name.

Boundaries must be enforced by permissions and relevant controls on the server, not by setting a default namespace in kubeconfig.

## 3. Four foundational objects

| Object | Existence scope | Function |
|---|---|---|
| Role | One namespace | Groups rules for namespaced resources |
| ClusterRole | Cluster-level | Defines reusable rules or cluster-scoped permissions |
| RoleBinding | One namespace | Binds a same-namespace Role or ClusterRole to subjects within namespace scope |
| ClusterRoleBinding | Cluster-level | Binds a ClusterRole to subjects at cluster scope |

A role defines permissions; a binding determines who receives those permissions. Creating a role does not automatically grant permissions to a user.

### 3.1. Role

A Role is a namespaced object. If a Role resides in the `checkout` namespace, it is not a way to grant administrative permissions in another namespace or on Nodes.

Multiple Roles with the same name can exist in different namespaces. Therefore, a Role name must be read together with its namespace and cluster. [Kubernetes API — Role](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-v1/).

### 3.2. ClusterRole

A ClusterRole has no namespace. It can define permissions for cluster-scoped resources, or serve as a reusable namespaced permission set.

The ClusterRole name does not reveal actual permissions. A ClusterRole named `observer` must still have its rules section read; do not trust names to classify risk. [Kubernetes API — ClusterRole](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-v1/).

### 3.3. RoleBinding

A RoleBinding references a Role in the same namespace or a ClusterRole. When referencing a ClusterRole, the binding only grants the applicable permissions within the RoleBinding's namespace; it does not turn cluster-scoped rules into namespaced permissions.

For example, using a RoleBinding in `checkout` to reference a Pod-reading ClusterRole does not let the subject read Pods in every namespace.

The `roleRef` field is immutable. When changing the referenced role, an appropriate binding-replacement workflow is required; do not edit this field directly like an ordinary configuration. [Kubernetes API — RoleBinding](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/).

### 3.4. ClusterRoleBinding

A ClusterRoleBinding references a ClusterRole. For namespaced rules inside a ClusterRole, the grant has cluster-wide scope, not just the namespace of a service account mentioned in subjects.

The namespace of a ServiceAccount subject identifies the service account, not a scope limit on the ClusterRoleBinding.

This does not mean every ClusterRoleBinding is cluster-admin; the permission set still depends on the referenced ClusterRole. [Kubernetes API — ClusterRoleBinding](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-binding-v1/).

### 3.5. Relationship between subject, binding, and role

```mermaid
flowchart LR
    U["User, Group, or ServiceAccount"] --> B["Binding"]
    B --> R["Role or ClusterRole"]
    R --> V["Resources and subresources"]
    R --> A["Verbs"]
    B --> S["Granted scope"]
```

When reviewing, read both ends: the binding and the role. Reading only the role misses who is granted access; reading only the binding misses the permission contents.

## 4. How to read an RBAC rule

An illustrative namespaced rule:

```yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get", "list", "watch"]
```

Read along three dimensions:

- API group: the API group of the resource.
- Resource: the API name of the resource.
- Verb: the logical operation checked.

### 4.1. API group

The core API group is represented by the empty string `""`, not the word `core`.

Common examples:

| Resource type | API group |
|---|---|
| Pod, Service, Secret, ConfigMap | `""` |
| Deployment, ReplicaSet, StatefulSet | `apps` |
| Job, CronJob | `batch` |
| Role, RoleBinding, ClusterRole, ClusterRoleBinding | `rbac.authorization.k8s.io` |

The API version in a resource manifest and the apiGroups value in a rule are two different pieces of information. Rules use the group, so do not write `apps/v1` into the apiGroups field.

### 4.2. Resource and subresource

Resource names are usually plural according to the API, such as `pods` or `deployments`.

A subresource is represented with a slash:

- `pods/log`: accessing Pod logs.
- `pods/exec`: establishing an exec connection.
- `deployments/scale`: operating through the scale subresource.

Permissions on the parent resource should not be assumed to automatically grant every subresource. Declare the exact requests that clients actually send.

### 4.3. Verb

Verbs such as `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, and `deletecollection` are distinct permissions.

Specifically:

- `get` on an object differs from `list` on a collection of objects.
- `watch` can observe changes over time.
- `update` is not automatically synonymous with `patch`.
- A UI operation or kubectl command may call multiple APIs.
- How a client opens a connection subresource can affect which verb is checked.

Do not grant all verbs just to avoid analyzing auxiliary APIs.

### 4.4. resourceNames and name-based limits

Certain requests can be restricted to specific object names using `resourceNames`.

For example: an operator only needs to read one specified ConfigMap, not list all ConfigMaps.

RBAC does not provide a general label selector to say "allowed on any Pod with label team=A." Restricting by object content or fields requires another appropriate mechanism.

For `list` or `watch` restricted by name, clients need to send a corresponding name field selector. Do not use resourceNames as a way to restrict names for top-level `create` or `deletecollection`; distinguish that from create on a subresource. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 5. Additive permissions and limits of narrow Roles

### 5.1. There are no deny rules in RBAC

RBAC rules are allow rules. A Role that lacks Secret-reading permission does not revoke Secret-reading permission already granted via another binding.

Within RBAC, a request is allowed when there is a matching grant path from the subject or groups to an allow rule. There is no precedence where "a local Role beats a broad ClusterRole."

If the cluster also uses other authorizers, the final result must be evaluated according to the actual authorization configuration. Do not treat a single RBAC review as the entire access decision. [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

### 5.2. Example of unexpected permissions

Lan receives a RoleBinding to `checkout-observer`, which only allows viewing status. However, Lan also belongs to a group bound to broad administrative permissions.

Adding the observation RoleBinding does not make the group's permissions disappear. If testing shows Lan can still open exec, inspect other grant paths before concluding the observation Role itself granted exec.

When verifying least privilege, test the principal's actual permissions together with active groups.

### 5.3. Permissions can change when a role is modified

A binding does not contain a fixed copy of rules. If the referenced Role or ClusterRole changes, the permissions of bound subjects can change accordingly.

Therefore, whoever can edit shared roles is part of the privileged administration path. An unchanged RoleBinding can still lead to broader permissions after the role is modified.

### 5.4. Aggregated ClusterRole

A ClusterRole can use aggregation to collect rules from ClusterRoles selected by labels. For this role type, check both the selector and the contributing roles.

Do not only look at the rules contents at one point in time. Changing contributing roles or labels can alter the permission set. Rules managed by the aggregation controller should also not be manually edited as an independent configuration source. [Kubernetes API — ClusterRole aggregation](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-v1/).

## 6. Example: application observation permissions by namespace

Suppose a test cluster already has the `checkout` namespace. The team needs to observe Pods and Deployments when troubleshooting incidents.

The manifests in this lesson are learning materials for an authorized environment. No commands were run against a cluster while authoring this lesson.

### 6.1. Observation Role

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-observer
  namespace: checkout
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]

  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
```

This Role does not declare permissions to read Secrets, read logs, exec, or modify workloads.

However, permission to read Pod or Deployment objects can still expose information that the creator placed into configuration, such as inline environment values. Therefore, "cannot read Secret objects" does not mean all readable data is non-sensitive.

Evaluate the contents of the resources the job is permitted to view.

### 6.2. RoleBinding to an authenticated group

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-observers
  namespace: checkout
subjects:
  - kind: Group
    name: pam:checkout-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: checkout-observer
  apiGroup: rbac.authorization.k8s.io
```

The group in the example must exist in the identity context the cluster receives. The manifest does not create the group in the IdP.

If permissions are managed via group membership, you need to know who can add members and how membership updates are reflected in active credentials.

### 6.3. Reading logs is a separately granted need

If the job requires logs, a narrow Role can be evaluated and granted separately:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-log-reader
  namespace: checkout
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

This Role also needs an appropriate binding to take effect.

Logs can contain tokens, user data, or internal information. Do not automatically view log-reading permission as safe merely because it does not allow modifying Pods.

Do not add `pods/exec` to this role for troubleshooting convenience. Exec is an execution capability in the workload environment and must be evaluated separately.

## 7. Example: service account with permission to read one ConfigMap

Workload `config-checker` in namespace `ops-tools` needs to read one ConfigMap named `runtime-public-config` belonging to namespace `checkout`.

### 7.1. ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-checker
  namespace: ops-tools
automountServiceAccountToken: false
```

A ServiceAccount is a namespaced identity. The same name in another namespace is a different identity.

In the example, disabling automatic token mounting is an explicit choice; the workload needs an appropriate mechanism to issue and present credentials to call the API. Creating a ServiceAccount does not automatically provide full workload configuration or tokens to the application. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

### 7.2. Role in the namespace containing the resource

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: runtime-config-reader
  namespace: checkout
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["runtime-public-config"]
    verbs: ["get"]
```

Here `list` is not granted because the workload already knows the name to read.

### 7.3. Binding to a service account in another namespace

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-checker-read-runtime-config
  namespace: checkout
subjects:
  - kind: ServiceAccount
    name: config-checker
    namespace: ops-tools
roleRef:
  kind: Role
  name: runtime-config-reader
  apiGroup: rbac.authorization.k8s.io
```

Distinguish the two namespaces:

- `metadata.namespace: checkout` is where the permissions are granted and where the Role resides.
- `subjects[].namespace: ops-tools` identifies the service account receiving the permissions.

Do not require a ClusterRoleBinding merely because the subject is in another namespace. Choose scope based on the accessible resources, not the client's location.

### 7.4. Kubernetes identity and cloud identity

If the workload also receives permissions on cloud APIs, that is an authorization domain requiring separate inventory.

A ConfigMap-reading Role does not automatically grant permission to read cloud object storage or vaults. Conversely, a cloud identity binding can create capabilities outside Kubernetes that reading RBAC alone will miss.

Keep clear the relationships among the workload, the Kubernetes ServiceAccount, and principals in external systems.

## 8. Permissions to evaluate as privileged

### 8.1. Secrets are not only sensitive under the get verb

`list` or `watch` permissions on Secrets can also expose contents. Do not classify them as pure metadata-reading permissions.

Similarly, do not resolve overly broad permissions by telling users not to pass YAML output flags. If API permissions allow returning the data, CLI formatting creates no boundary.

### 8.2. Creating or modifying workloads

The ability to create Pods or modify workloads can create paths to data and identities available in the namespace, depending on enforced controls.

For example, when the design allows choosing a stronger service account or mounting sensitive data, a principal without direct read permissions can still access them through a workload.

Control both workload contents and permitted identities, not just the resource list in a role.

### 8.3. Exec, attach, port-forward, and auxiliary admin paths

Connection subresources or APIs can allow interacting with workloads or internal networks.

These permissions must be evaluated by real impact, including process identity, mounted data, and reachable services. Do not look solely at verb names to conclude "this is a read permission."

### 8.4. Managing roles and bindings

Kubernetes has checks preventing creating or binding permissions exceeding existing privileges during RBAC management operations. Special verbs such as `escalate` and `bind` can open the ability to bypass corresponding checks.

Therefore, having permission to create RoleBindings does not automatically mean being able to bind any role. At the same time, granting RBAC administration permissions together with those special verbs must be treated as a privilege path.

### 8.5. Impersonation and token creation

Impersonation permissions or permissions to create tokens for service accounts can lead to using another identity's privileges.

These permissions must be tied to specific targets and clear tasks. Do not grant them broadly just to make permission testing convenient.

Official documentation lists risk areas such as Secrets, workloads, `bind`, `escalate`, impersonation, and TokenRequest. Practical analysis must examine permission combinations and additional controls in the cluster. [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

## 9. RBAC cannot restrict all change contents by itself

### 9.1. Patching a Deployment is broader than changing one field

A task needing only to change replica counts should not automatically map to patching the entire Deployment.

If granting patch on the parent resource, examine other fields the principal can change. To allow operating only via the scale subresource, you can design a rule for that exact subresource and target name.

Example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-api-scaler
  namespace: checkout
rules:
  - apiGroups: ["apps"]
    resources: ["deployments/scale"]
    resourceNames: ["checkout-api"]
    verbs: ["get", "patch", "update"]
```

This example sets no limit on replica counts. If policy only permits a range of values, a content-checking layer or workflow must enforce that limit.

Specific clients may need additional auxiliary read APIs. Verify instead of opening edit permissions on the entire Deployment.

### 9.2. Do not use resourceNames to restrict fields

Restricting the name `checkout-api` only selects the object; it cannot restrict image, service account, or other configuration fields if edit permissions on the parent resource were granted.

Resource name, resource content, and operation type are different dimensions.

### 9.3. Namespaces are one part of separation

Namespaces help scope many resources and permissions. They do not by themselves provide full network, node, data, or identity isolation.

When a namespace holds multiple workloads with different trust levels, workload-editing permissions in the namespace must be evaluated carefully.

Tenancy design must coordinate multiple appropriate controls rather than treating a namespaced RoleBinding as proof of complete isolation.

## 10. Verifying permissions with kubectl auth can-i

The commands below are lab verification examples. The `pam-lab` context, namespace, and identities must be properly prepared by the environment administrator.

### 10.1. Checking with the granted user's credential

```bash
kubectl --context=pam-lab auth can-i get pods --namespace=checkout

kubectl --context=pam-lab auth can-i get pods --subresource=log --namespace=checkout

kubectl --context=pam-lab auth can-i create pods --subresource=exec --namespace=checkout

kubectl --context=pam-lab auth can-i patch deployments.apps --namespace=checkout

kubectl --context=pam-lab auth can-i get secrets --namespace=checkout
```

For a principal receiving only the observation Role in section 6 and having no other grant paths, the expectation is reading Pods is allowed, while log, exec, Deployment patch, and reading Secrets are not granted.

If results differ, inspect the principal, groups, and other bindings.

### 10.2. Checking the right resource and namespace

Verifying `get pods` in `checkout` does not prove that permission exists in another namespace.

Checking `patch deployments` also does not replace checking `deployments/scale`. Describe the exact API operation the tool performs.

### 10.3. Impersonation during checks

`--as` or `--as-group` options require appropriate impersonation permissions. When checking under a simulated identity, supply the username and groups reflecting the exact context being evaluated.

A check with only username while omitting groups does not fully simulate the real user. Do not grant broad impersonation just so someone can check their own permissions. [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

### 10.4. can-i is not an entire workflow test

A `yes` result speaks to the corresponding authorization check. It does not prove:

- Admission will accept the object contents.
- The object exists or is in a state allowing the operation.
- The tool does not call additional APIs.
- The runtime configuration has no errors.
- The caller lacks excess permissions via another path.

Combine permission checks with a low-impact representative operation and state readback when appropriate.

## 11. Designing JIT for Kubernetes permissions

RBAC describes permissions, yet standard RoleBindings do not automatically acquire a PAM session expiration simply by adding an annotation.

A component that actually manages activation and revocation is needed, such as a controller or broker designed for that task.

### 11.1. JIT requests must have concrete scope

```yaml
request_reference: PAM-K8S-DEMO-203
requester_reference: oidc:engineer-lan

target:
  cluster_reference: production-cluster-demo
  namespace: checkout

capability:
  role_reference: checkout-observer
  role_kind: Role
  allowed_task: inspect-checkout-deployment

approval_reference: APPROVAL-DEMO-813

window:
  not_before: "2030-06-18T02:00:00Z"
  expires_at: "2030-06-18T02:20:00Z"

ownership:
  controller_reference: pam-access-controller-demo
  grant_reference: GRANT-DEMO-341
```

This schema is illustrative governance data, not a Kubernetes RBAC object.

### 11.2. Controller-managed bindings

The controller can create a dedicated RoleBinding for the grant:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pam-observer-grant-341
  namespace: checkout
  labels:
    pam.example.net/managed-by: access-controller
  annotations:
    pam.example.net/grant-reference: GRANT-DEMO-341
    pam.example.net/expires-at: "2030-06-18T02:20:00Z"
subjects:
  - kind: User
    name: oidc:engineer-lan
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: checkout-observer
  apiGroup: rbac.authorization.k8s.io
```

Annotations in the example are only metadata. The API server does not automatically delete or disable the binding at that timestamp. The controller must enforce the lifecycle and detect revocation failures.

The annotation domain is an example, not referring to a real PAM product.

### 11.3. The controller is also a privileged principal

Restrict the controller by manageable scope, allowed role kinds, and permitted recipient subjects.

If the controller has permission to create any ClusterRoleBinding or edit arbitrary roles, that is an administrative path requiring separate protection.

Approval must bind requester, cluster, namespace, role, and duration. Changing a field in a way that expands permissions must be re-evaluated.

### 11.4. Managing ownership and concurrent changes

Temporary bindings should have clear identifiers and link to the grant. When revoking, the controller must verify the exact object it manages, including UID or appropriate conditional mechanisms if used by the design.

Do not delete a shared binding merely because one person inside it expired. Editing shared subjects must also avoid overwriting another task's changes.

An operationally safe design needs defined behavior when the controller restarts, loses connectivity, or reprocesses the same grant.

## 12. Permission expiration, credentials, and active connections

### 12.1. Deleting a binding differs from disabling an identity

Deleting a RoleBinding removes one grant path. The principal may still authenticate successfully and retain permissions from other bindings or groups.

Therefore, revocation verification must check the ability to perform target operations, not just check that the binding disappeared.

### 12.2. Other permission paths still need review

A person may still hold:

- Other RoleBindings in the same namespace.
- ClusterRoleBindings granting broad permissions.
- Groups granting permissions through the authentication source.
- Permissions from another cluster authorization mechanism.
- Other credentials or identities with the same capability.

Do not conclude "fully revoked" after deleting a single object.

### 12.3. Open connections must be handled separately

An active watch, exec, or open connection should not be assumed to close immediately when a binding is deleted.

The PAM workflow must define how those connections are managed and verify behavior for the version, client, and access path in use.

Similarly, workloads or jobs created prior to revocation may continue running. Ending API calling privileges does not automatically revert all created objects and impacts.

### 12.4. Identities belonging to system:masters are a special case

Do not design routine JIT by adding people to `system:masters`. This is a special-privilege group that bypasses ordinary authorization checks; merely deleting bindings is not an equivalent revocation.

Designs must clearly understand credential sources and authentication mechanisms when dealing with this group. [Kubernetes — Authorization and system:masters](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

### 12.5. GitOps can recreate permissions

If a binding was deleted from the cluster while remaining in desired state, another controller can recreate it.

Revocation must coordinate with the proper configuration source. Do not treat temporary non-existence of the object as proof the permission lifecycle was durably handled.

## 13. Auditing and evidence for RBAC permissions

### 13.1. Changes to observe

You may need to monitor:

- Creating, modifying, or deleting Roles and ClusterRoles.
- Creating, modifying, or deleting bindings.
- Changing subjects or rule contents.
- Changing roles or labels affecting aggregation.
- Requests to sensitive subresources.
- Using impersonation or creating tokens within governable scope.

These events must link to the appropriate request and actor.

### 13.2. Do not record only terminal commands

Users can call APIs via SDKs or other tools. Terminal recording does not replace API server auditing.

Audit policy decides the level and kinds of events stored. Request or response contents can contain sensitive data, especially for Secrets and credentials, so do not log every payload merely to increase evidence.

Exec audits should also not be treated as a full log of every command and data item in an interactive stream. If that capability is needed, an appropriate session-recording mechanism must exist and be verified separately. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

### 13.3. Illustrative normalized event

```yaml
evidence_reference: K8S-EVIDENCE-DEMO-108
source_reference: kube-apiserver-audit-demo
source_event_reference: AUDIT-EVENT-DEMO-902

actor:
  username: oidc:engineer-lan
  attribution_source: authenticated-request

request:
  cluster_reference: production-cluster-demo
  namespace: checkout
  api_group: ""
  resource: pods
  subresource: log
  verb: get
  resource_name: checkout-api-demo

result:
  response_code: 200

correlation:
  pam_grant_reference: GRANT-DEMO-341
  grant_link_method: trusted-identity-and-time-correlation
```

This is an illustrative normalized schema, not a promise that native audit events automatically carry a PAM grant field.

If linking relies solely on identity and time window, explicitly record the limitation. Two sessions with the same identity in the same interval can make attribution less certain.

### 13.4. Retain pre-change and post-change state

For an RBAC change, you need to know:

- Which object changed.
- What subjects and rules it previously had.
- Whether the new contents match the approved version.
- Who performed it and under which identity.
- Which principals are affected.
- Readback and permission-test results after the change.

Do not place credentials or Secret data into reports just to prove a read operation succeeded.

## 14. Operational workflow for an RBAC change

### Step 1: Identify the exact target

Record the cluster, namespace, principal, and task. Do not just rely on a familiar context name without identifying the real cluster.

### Step 2: Read the permission baseline

Read roles, bindings, and related group or broad-permission paths. Identify who manages those objects.

Do not edit default roles or system configurations just because their names resemble the needed role.

### Step 3: Draft the narrow permission grant

Select resources, subresources, and verbs by task. Evaluate data permissions and indirect paths via workloads.

Avoid wildcards because APIs may add new resources or capabilities. For shared roles, analyze all bound subjects before editing.

### Step 4: Approve the exact contents

Bind the change to role, scope, subjects, and duration. Approvers must see the impact, not just a description like "grant incident-response access."

### Step 5: Apply via a managed path

Use an identity authorized to manage RBAC and retain evidence. If concurrent changes exist, do not blindly overwrite an old baseline.

### Step 6: Read back and test both allow and deny directions

Verify needed operations succeed and out-of-scope operations are blocked.

Writing a syntactically valid manifest does not prove effective permissions match intent.

### Step 7: Revoke and reconcile

End the grant, handle the exact binding managed by the grant, and check other grant paths and related connections.

If new workloads, credentials, or permissions were created, reconcile them against approved contents.

## 15. Verification matrix for an observation session

Suppose Lan is only granted the observation Role in `checkout`, has not received the log-reading role, and has no other permission paths.

| Test | Expectation | What to verify |
|---|---|---|
| Get Pod in checkout | Allowed | Correct principal and namespace |
| List Deployment in checkout | Allowed | API group apps rule is effective |
| Get Pod in another namespace | Not granted by this grant | No other broad binding paths exist |
| Get Secret in checkout | Not granted | Do not use a privileged credential to test instead |
| Get pods/log | Not granted | Log permissions managed separately |
| Create pods/exec connection | Not granted | Check correct subresource and client |
| Patch parent Deployment | Not granted | Do not confuse with read or scale permissions |
| Create new RoleBinding | Not granted | Observer does not manage privilege granting |
| After grant is revoked | No remaining permissions from temporary binding | Check actual execution capability |
| Connections opened before revocation | Follows verified behavior and session controls | Do not assume immediate closure |

"Not granted" here refers to the illustrative grant. If the principal has other permissions, evaluate and handle them to meet least-privilege goals.

Test in an authorized environment with appropriate data. Do not read real Secrets or open production shells just to prove a permission exists.

## 16. Common design mistakes

### 16.1. Binding cluster-admin to avoid errors

This hides true permission needs and makes any application error carry a larger blast radius.

Analyze the missing API request instead of turning a namespaced task into cluster administration.

### 16.2. Trusting view, edit, or internal role names

Role names do not substitute for rule contents, aggregation, and bindings. A role can be altered or expanded by current management mechanisms.

### 16.3. Treating workload-editing permissions as harmless deployment access

Changing images, service accounts, volumes, or configuration can create paths to privileges and data.

Coordinate permission limits with content controls and namespace trust boundaries.

### 16.4. Adding an expires-at annotation and treating it as a TTL

Without an enforcing controller, the binding remains an ordinary binding.

Detect controller failures, overdue grants where bindings remain, and bindings recreated by another source.

### 16.5. Checking only manifests instead of user permissions

A syntactically valid manifest can still pick the wrong subject, wrong namespace, or add permissions on top of an existing broad binding.

### 16.6. Revoking without reconciling impact

Deleting a binding does not revert created workloads, read data, or other established permissions.

Ending permissions must cover changes spawned during the session.

## 17. Analysis exercise

A group receives a RoleBinding in namespace `checkout` to a role named `deployment-helper`.

The role allows creating Pods and editing Deployments. The group does not have get Secret permissions. In the same namespace, there is a service account for a controller with broader permissions. The system only uses an expiration annotation on the binding, without a revocation controller.

An administrator concludes the group is safe because permissions are only in the namespace, do not read Secrets, and have an expiration.

Analyze:

1. Which conclusions are unproven?
2. Which paths can Pod-creation or workload-editing permissions open?
3. Can the absence of get Secret be relied upon to conclude secret data is inaccessible?
4. Does an expiration annotation make the binding stop taking effect?
5. What must be checked before switching the role to observation-only?
6. If the binding is revoked, which components still require reconciliation?

### Analysis guidance

Namespace scope does not automatically limit all impacts of workload contents. Examine the ability to select service accounts, mount data, and which admission controls are enforced.

Lacking get Secret is insufficient to rule out access paths through workloads. Evaluate permission combinations and real objects in the namespace.

Annotations are only metadata without a lifecycle-enforcing component. A grant-management mechanism and API-server revocation evidence are needed.

Switching to an observation role requires checking bound subjects using the role, other bindings on the group, and actual permissions after the change. If the role is shared, do not edit it while ignoring other legitimate tasks.

After revocation, review spawned workloads, credentials, connections, and permissions. Also verify configuration sources do not recreate the binding.

## 18. Key points to remember

Kubernetes RBAC connects subjects to rules through bindings. To understand effective permissions, read the exact principal, group, cluster, namespace, role, and other grant paths.

A RoleBinding can use a ClusterRole while maintaining namespaced scope. A ClusterRoleBinding has broader scope, yet specific permissions are still defined by the ClusterRole.

RBAC is additive and has no deny rules. New narrow permissions do not automatically revoke old broad permissions.

In PAM, RBAC must accompany authentication, appropriate credentials, approvals, JIT, auditing, and readback. An isolated annotation, role name, or `can-i` result does not replace evidence that permissions were granted and terminated within exact scope.
