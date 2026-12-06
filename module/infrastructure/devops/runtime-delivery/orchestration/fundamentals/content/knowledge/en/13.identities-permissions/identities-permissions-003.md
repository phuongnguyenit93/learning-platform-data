# Granting Permissions by Action, Resource Type, and Scope

## Why Is a Clear Permission Model Necessary?

In a Kubernetes cluster, many groups and components interact with the API simultaneously: administrators manage nodes, pipelines deploy workloads, controllers watch resources, applications read configuration, and operations engineers view logs. If every identity holds broad permissions, a misconfiguration or leaked credential can impact the entire cluster. Conversely, if permissions are too narrow or granted at the wrong scope, pipelines and workloads cannot carry out their tasks.

Kubernetes uses Role-Based Access Control (RBAC) to determine which actions an identity may perform on which resource types and within what scope. An RBAC rule typically combines:

- **Subject:** The user, group, or ServiceAccount receiving permissions.
- **Verb:** The allowed action such as `get`, `list`, `watch`, `create`, `update`, `patch`, or `delete`.
- **API group and resource:** The type of object the action applies to, such as `deployments` in API group `apps`.
- **Scope:** A specific namespace or cluster-wide, determined by the binding type.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, RBAC is the foundation for granting least-privilege permissions to pipelines, workloads, and operators. The goal is to accurately describe the work required, restrict permissions by resource and scope, and verify them with API authorization checks before deployment.

## 1. Authentication, Authorization, and Admission Are Three Distinct Steps

When a client sends a request to the Kubernetes API server, distinguish three questions:

| Mechanism | Question | Example |
|---|---|---|
| Authentication | Who is the client? | Verifying a certificate, bearer token, or identity from a provider |
| Authorization | Is that identity allowed to perform this action? | Does the ServiceAccount have permission to patch Deployments in the `store` namespace? |
| Admission control | Does the authenticated and authorized request meet policies to be accepted? | Does the Pod violate Pod Security or ResourceQuota? |

RBAC is an authorization mechanism. It does not authenticate passwords, issue tokens, or replace admission policies. A request may authenticate successfully yet be rejected due to missing RBAC; it may also pass RBAC yet be rejected by an admission webhook or policy.

High-level flow:

~~~mermaid
flowchart TD
    C[Client sends request] --> A[Authentication: identify caller]
    A --> B{Valid identity?}
    B -- No --> X[401 Unauthorized]
    B -- Yes --> R[Authorization: RBAC and authorizers]
    R --> D{Allowed?}
    D -- No --> F[403 Forbidden]
    D -- Yes --> M[Admission control]
    M --> Q{Accepted by policy?}
    Q -- No --> N[Request rejected]
    Q -- Yes --> P[API server processes and persists changes]
~~~

When diagnosing errors, read the status code and message. `401` usually indicates an authentication problem; `403` usually indicates the identity was recognized but lacks permissions or was denied by an authorization policy. Admission rejections typically return details about the policy, quota, or webhook.

## 2. Subject: Granting Permissions to the Right Identity

RBAC binds permissions to subjects. Kubernetes supports three primary subject kinds:

| Subject kind | Meaning | Example |
|---|---|---|
| User | A user or user identity provided by an authenticator | `dev-thao` or an identity from OIDC |
| Group | A group of users provided by an authenticator | `platform-operators` |
| ServiceAccount | Identity for processes running inside the cluster | `system:serviceaccount:store:catalog` |

Kubernetes does not have namespaced `User` or `Group` objects analogous to ServiceAccount. User/group identities are typically supplied by certificates, OIDC, or an integrated authentication system. RBAC only uses the username and groups attached to the request by the authenticator.

A ServiceAccount is a namespaced Kubernetes object. Each Pod can declare `serviceAccountName` to run under the corresponding identity. If unspecified, Pods typically use the namespace's `default` ServiceAccount. Do not default to using `default` for every application when permissions must be separated by workload.

Example creating a dedicated ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: store
automountServiceAccountToken: false
~~~

Set `automountServiceAccountToken` to `false` when the application does not need to call the Kubernetes API. If a workload needs to authenticate with the API server or an external system via workload identity, configure an appropriate token/identity mechanism rather than disabling it mechanically.

In modern Kubernetes clusters, ServiceAccount tokens are typically issued as short-lived projected tokens and can be renewed by kubelet. A token is a credential: anyone holding the token can perform actions permitted by RBAC. Never put tokens into Git, images, logs, or share them across unrelated workloads.

## 3. Verb: Defining Allowed Actions

Verbs describe the actions a subject is permitted to perform on a resource. Common verbs:

| Verb | Meaning | Operational Example |
|---|---|---|
| get | Read a specific object | View details of a single Deployment |
| list | List objects | List Pods in a namespace |
| watch | Watch continuous changes | Controller observing Pod changes |
| create | Create a new object | Create a Job or ConfigMap |
| update | Overwrite/update an object via update operation | Replace an entire object |
| patch | Partially update an object | Change Deployment image or annotation |
| delete | Delete a single object | Delete a Pod |
| deletecollection | Delete a collection of objects if supported by API/resource | Delete multiple objects by collection |

Not every API resource supports every verb. Grant only the actions that the tool or controller actually uses. For example, a pipeline that only updates a Deployment image may need `get` and `patch` on `deployments` along with permissions to observe rollout status; it does not necessarily need permission to delete all Pods or create Secrets.

### Read Permissions Can Also Expose Data

`get`, `list`, and `watch` are all read permissions. For Secrets, granting `list` or `watch` can expose many secrets in the namespace, not just a single value the application needs. Restrict scope using `resourceNames` where appropriate and avoid granting `list`/`watch` on Secrets if the workload does not need them.

`get`/`list`/`watch` on Pods can also expose sensitive information such as environment variables in the Pod spec, images, volume mounts, referenced Secret names, and application topology. Read permissions are not always harmless.

### Special Verbs

RBAC can also govern special actions such as `bind`, `escalate`, and `impersonate`:

- **bind:** Allows creating a RoleBinding or ClusterRoleBinding referencing a role the identity would not normally have permission to grant.
- **escalate:** Allows creating or modifying a Role/ClusterRole with permissions exceeding the identity's current permissions.
- **impersonate:** Allows sending requests under another user, group, or ServiceAccount identity.

These permissions can lead to privilege escalation. Grant them only to trusted administrative groups and carefully inspect the corresponding resource and name scope.

## 4. API Group and Resource: Which Object Types Do Permissions Apply To?

Each Kubernetes API resource belongs to an API group/version. In RBAC, `apiGroups` declares the API group; `resources` declares the resource name. API versions are generally not specified in the `apiGroups` field of a rule.

Examples:

| Object | apiGroups | resources |
|---|---|---|
| Pod, Service, Secret, ConfigMap | empty string: core API group | `pods`, `services`, `secrets`, `configmaps` |
| Deployment, ReplicaSet, StatefulSet, DaemonSet | `apps` | `deployments`, `replicasets`, `statefulsets`, `daemonsets` |
| Job, CronJob | `batch` | `jobs`, `cronjobs` |
| Role, RoleBinding | `rbac.authorization.k8s.io` | `roles`, `rolebindings` |
| Ingress | `networking.k8s.io` | `ingresses` |
| PersistentVolumeClaim | empty string | `persistentvolumeclaims` |
| PersistentVolume, StorageClass | `storage.k8s.io` | `persistentvolumes`, `storageclasses` |

The core API group is represented by an empty string, not the word `core`. For example, permission to read Pods uses `apiGroups: [""]`, `resources: ["pods"]`.

Resource names use lowercase plural forms. Do not use Kind names like `Pod` or `Deployment` in the `resources` field.

## 5. Subresources: Restricting Permissions to Specialized Operations

Some resources have subresources to separate access to specific functionality. In RBAC, a subresource is written with a slash after the resource name.

| Resource/Subresource | Purpose |
|---|---|
| `pods/log` | Read container logs in a Pod |
| `pods/exec` | Open a command execution session inside a container |
| `pods/attach` | Attach an interactive session to a container process |
| `pods/portforward` | Forward ports to a Pod |
| `deployments/scale` | Read or modify the scale subresource of a Deployment |
| `deployments/status` | Access the status portion of a Deployment as allowed by API |
| `pods/status` | Access the status portion of a Pod |

For example, `get pods` permission does not automatically grant permission to read logs via `pods/log` or open a shell via `pods/exec`. If support personnel only need to view logs, grant `get` on `pods` and `get` on `pods/log` as needed; do not grant `pods/exec` if entering the container is unnecessary.

`exec` permissions are particularly sensitive because a user can run commands inside the container, read mounted files, and access credentials used by the application. Treat `pods/exec`, `pods/attach`, and port-forward as high-impact operational permissions.

## 6. Role and ClusterRole: Describing Permission Sets

Roles and ClusterRoles hold RBAC rules. They describe permissions but do not grant them to anyone on their own; a binding is required to attach a role to a subject.

### Role: Permissions Within One Namespace

A Role is a namespaced object. Rules in a Role apply to namespaced resources within the namespace containing that Role. Example:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-observer
  namespace: store
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

This Role allows reading Deployments, ReplicaSets, Pods, and logs in the `store` namespace. It does not allow creating, modifying, or deleting workloads.

### ClusterRole: Permission Sets Usable at Cluster or Namespace Scope

A ClusterRole is a cluster-level object, not belonging to any namespace. It can describe permissions on:

- Namespaced resources in one or more namespaces when bound via a RoleBinding.
- Namespaced resources across the entire cluster when bound via a ClusterRoleBinding.
- Cluster-scoped resources such as `nodes`, `persistentvolumes`, or `namespaces` when bound via a ClusterRoleBinding.
- API server non-resource URLs such as `/healthz` or `/metrics` depending on configuration and needs.

ClusterRoles are convenient for reusing the same permission set across multiple namespaces. However, creating a ClusterRole does not automatically make its permissions active cluster-wide; the actual scope depends on the binding type.

### Non-Resource URLs

Some API server endpoints are not Kubernetes resources, such as `/healthz` or `/version`. Rules for non-resource URLs use the `nonResourceURLs` field and corresponding HTTP verbs such as `get`. Such rules are normally placed only in a ClusterRole and only take effect via a ClusterRoleBinding per API rules.

## 7. RoleBinding and ClusterRoleBinding: Determining Permission Scope

Bindings associate subjects with a Role or ClusterRole:

| Binding | Referenced Role | Permission Scope |
|---|---|---|
| RoleBinding | Role in the same namespace | Namespaced resources in the binding's namespace |
| RoleBinding | ClusterRole | Namespaced permissions within the binding's namespace |
| ClusterRoleBinding | ClusterRole | ClusterRole permissions cluster-wide, including declared cluster-scoped resources |

A RoleBinding can reference a ClusterRole to reuse rules while still restricting permissions to the binding's namespace. For example, the same `viewer` ClusterRole can be bound to different groups in `dev` and `staging` namespaces without granting corresponding access in the `production` namespace.

A RoleBinding does not convert permissions on cluster-scoped resources into namespace-only permissions. Reading `nodes` or `persistentvolumes` normally requires a ClusterRoleBinding with a ClusterRole containing the corresponding rules.

### Example RoleBinding for a ServiceAccount

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-observer-binding
  namespace: store
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: store
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-observer
~~~

This binding attaches the `catalog-observer` Role to the `catalog-reader` ServiceAccount in the `store` namespace. A RoleBinding can reference a Role in the same namespace or a ClusterRole. `roleRef` is immutable after creation; to change the referenced role, delete and recreate the binding under controlled procedures.

### Example ClusterRoleBinding

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: platform-readonly-binding
subjects:
  - kind: Group
    name: platform-readonly
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
~~~

This example uses the built-in `view` ClusterRole to grant cluster-wide read access to the `platform-readonly` group. Inspect the contents of built-in cluster roles and organizational policies before using them. Built-in roles such as `view`, `edit`, and `admin` have different permission scopes; do not assume a role's name fully describes all of its permissions.

## 8. Restricting Permissions with `resourceNames`

The `resourceNames` field can restrict a rule to one or more specific object names for supported verbs. For example, a workload that only needs to read the `catalog-settings` ConfigMap:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-catalog-settings
  namespace: store
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["catalog-settings"]
    verbs: ["get"]
~~~

This rule only allows `get` on the ConfigMap named `catalog-settings` in the `store` namespace. `resourceNames` is not a label-filtering mechanism and does not replace namespace scope.

There is an important limitation: `create` permissions cannot be restricted by `resourceNames` in the same way because the object name is inside the request body and authorization cannot use that rule to restrict newly created names. For `list`/`watch`, using `resourceNames` typically requires the client to send a matching `metadata.name` field selector; if the client does not send a matching selector, the request can be rejected. Test the behavior of actual tools.

## 9. Designing Permissions Around Real Tasks

Before writing a Role, describe the task by answering these questions:

1. Which identity performs the action: operator, pipeline, or ServiceAccount?
2. Which actions does the identity need: read, create, update, scale, delete, or view logs?
3. Which resources and subresources do the actions apply to?
4. Are the resources in a specific namespace or cluster-wide?
5. Can permissions be restricted using `resourceNames`?
6. How long are the permissions needed, and who is responsible for revoking them?

Examples of common requirements:

| Role | Typical Minimum Permissions Needed | Scope Considerations |
|---|---|---|
| Application status viewer | `get`/`list`/`watch` on deployments, replicasets, pods, and services | Application namespace |
| Support log viewer | `get` on pods and `get` on `pods/log` | Assigned namespace |
| Image-updating pipeline | `get` and `patch` on deployments; read rollout status if needed by the tool | Deployment namespace |
| Autoscaler or controller | Permissions on the resources and subresources managed by the controller | Per controller documentation; avoid arbitrary broad grants |
| Config-reading workload | Often no API RBAC needed if ConfigMap/Secret is mounted or injected via Pod spec | Grant API permissions only when the app actually reads the API |
| Node administrator | Permissions on `nodes` and related cluster-scoped resources | Cluster; dedicated admin group only |

Do not copy the permissions of one controller or tool to every workload. Each component may require a different set of APIs. Base permissions on actual operations, documentation for the deployed version, and audit logs when available.

## 10. Full Example: Pipeline Only Updates a Deployment

Suppose a pipeline needs to update the image of the `catalog` Deployment in the `store` namespace and monitor the rollout. The pipeline does not need to create Secrets, delete Pods, or administer nodes.

Create the ServiceAccount and Role:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-deployer
  namespace: store
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-deployer
  namespace: store
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "watch", "patch"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-deployer
  namespace: store
subjects:
  - kind: ServiceAccount
    name: catalog-deployer
    namespace: store
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-deployer
~~~

This Role permits reading and patching Deployments, as well as reading ReplicaSets and Pods to monitor rollout progress. Depending on how the pipeline deploys and the `kubectl` version, read permissions on additional resources might be needed; verify using authorization commands and request logs. If the pipeline runs `rollout status`, appropriate `get`/`list`/`watch` permissions must be granted for the resources the client queries.

If the pipeline only updates a single Deployment with a fixed name, `patch`/`get` on the Deployment can be restricted with `resourceNames`. However, `list`/`watch` commands or rollout tools may query differently; test thoroughly before applying name restrictions.

The ServiceAccount above illustrates an in-cluster identity. For pipelines running outside the cluster, use short-lived authentication mechanisms or appropriate workload identity integration rather than storing long-lived tokens in CI variables or repositories. The `automountServiceAccountToken` field only applies to Pods using the ServiceAccount; it does not configure credentials for external pipelines.

## 11. Verifying Permissions Before Deployment

Do not simply read YAML and conclude permissions are correct. Use the authorization API to check the actual identity:

~~~bash
# Check if a ServiceAccount can patch Deployments
kubectl auth can-i patch deployments.apps -n store --as=system:serviceaccount:store:catalog-deployer

# Check if it can delete Pods
kubectl auth can-i delete pods -n store --as=system:serviceaccount:store:catalog-deployer

# Check if it can read Secrets
kubectl auth can-i get secrets -n store --as=system:serviceaccount:store:catalog-deployer

# List the permissions of the identity in the current context
kubectl auth can-i --list -n store --as=system:serviceaccount:store:catalog-deployer
~~~

Based on the example Role, patching Deployments is expected to return `yes`; deleting Pods and reading Secrets are expected to return `no`. The `--as` flag uses impersonation, so the runner must have permission to impersonate the target subject. If impersonation is denied, that does not prove the target ServiceAccount lacks permissions; distinguish the tester's permissions from the target identity's permissions.

Inspect Roles and bindings:

~~~bash
kubectl get roles,rolebindings -n store
kubectl describe role catalog-deployer -n store
kubectl describe rolebinding catalog-deployer -n store
kubectl get clusterroles,clusterrolebindings
~~~

After granting permissions, test the exact operations in a test environment using the identity the workload/pipeline will use. Authorization reviews should include indirect permissions, such as creating Pods that can mount Secrets or `exec` permissions into containers.

## 12. RBAC Is Additive: There Are No Deny Rules

Kubernetes RBAC grants permissions via allow rules. Rules from multiple RoleBindings and ClusterRoleBindings are summed together. RBAC has no deny rules for one RoleBinding to revoke permissions granted by another binding.

For example, if a ServiceAccount is bound to a Pod read-only Role and also bound via a ClusterRoleBinding granting cluster-wide `edit`, the read-only Role does not reduce the `edit` permissions. Effective permissions are the union of all allow rules.

When reducing permissions:

- Find all RoleBindings and ClusterRoleBindings applying to the identity or group.
- Remove overly broad or no-longer-needed bindings.
- Check groups provided by the authenticator, as a user may receive permissions through multiple groups.
- Check permissions inherited through ServiceAccounts or linked identities.
- Re-verify using `kubectl auth can-i` after changes.

Do not create a restrictive Role assuming it can override broad permissions from another binding.

## 13. High-Risk Permissions for Privilege Escalation

Certain permissions can lead to access beyond the original task scope:

| Permission | Risk |
|---|---|
| `create` pods or deployments | Can create workloads that mount Secrets or use a higher-privileged ServiceAccount in the namespace |
| `update`/`patch` pods or workloads | Can change image, command, volume, ServiceAccount, or config to execute unintended behavior |
| `get`/`list`/`watch` secrets | Reads secret contents in the namespace |
| `create`/`update` secrets | Injects new credentials into the cluster or alters authentication details |
| `pods/exec` | Runs commands inside a container, reads files, and accesses resources visible to the container |
| `create` rolebindings or clusterrolebindings | Can bind existing roles to other identities |
| `bind` or `escalate` | Can grant roles exceeding current permissions or create higher-privileged roles |
| `impersonate` users/groups/serviceaccounts | Sends requests under another identity |
| Permissions on `nodes`, CSRs, or certificate-related resources | Can impact node identity or cluster security boundaries depending on specific permissions |

In particular, permission to create a Pod in a namespace can indirectly grant access to Secrets that Pods are allowed to reference. Therefore, risk cannot be evaluated solely by checking whether an identity has `get secrets` permission.

## 14. Namespace Scope and Administrative Boundaries

RoleBindings are the standard way to grant permissions to a team within a namespace. This supports separation of responsibilities by team or application. However, a namespace is not a complete security boundary if the same identity holds cluster-wide permissions or permission to create highly privileged workloads.

Principles:

- Separate namespaces by application, environment, or administrative domain where appropriate.
- Grant RoleBindings in the target namespace rather than ClusterRoleBindings when cluster-wide permissions are not required.
- Use ClusterRoleBindings only for tasks that truly need cluster scope.
- Do not share the `default` ServiceAccount among workloads with different trust levels.
- Combine RBAC with Pod Security, NetworkPolicy, admission policies, and Secret management.
- Restrict permissions to create privileged Pods, `hostPath`, `hostNetwork`, or high-privileged ServiceAccounts.

When a user needs to operate across multiple namespaces, you can create a single ClusterRole containing namespaced permissions and use separate RoleBindings in each namespace. This reuses rules while keeping the permission grant scope clear.

## 15. Monitoring, Auditing, and Revoking Permissions

RBAC permissions need periodic review because workloads, pipelines, and operations teams change over time. A governance process can include:

1. Record the owner and purpose of every ServiceAccount, Role, ClusterRole, and binding.
2. Store RBAC manifests in Git to review changes and track history.
3. Use audit logs to detect denied requests, anomalous Secret reads, or sensitive operations.
4. Review `get`/`list`/`watch` Secrets, `pods/exec`, Pod creation, `bind`, `escalate`, and `impersonate` permissions.
5. Revoke RoleBindings or ClusterRoleBindings when workloads, pipelines, or personnel no longer need access.
6. Rotate or revoke credentials if a token or identity shows signs of compromise.
7. Re-verify effective permissions after every change.

Audit policies should be configured to record sufficient metadata for sensitive requests while avoiding logging bodies containing secret data unless necessary. Audit logs themselves are sensitive data and require appropriate read permissions, retention periods, and protection.

## 16. Diagnosing Authorization Errors

When a `kubectl` or controller operation is denied, identify the identity, verb, resource, namespace, and object name in the request:

~~~bash
# Check current identity per kubeconfig
kubectl auth whoami

# Check permission to read Deployments in a namespace
kubectl auth can-i get deployments.apps -n store

# Check permission to patch Deployments
kubectl auth can-i patch deployments.apps -n store

# Check permission to view logs
kubectl auth can-i get pods/log -n store

# Check permission to exec into a Pod
kubectl auth can-i create pods/exec -n store

# View bindings in namespace and cluster
kubectl get rolebindings -n store
kubectl get clusterrolebindings
~~~

Common indicators:

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `401 Unauthorized` | Token, certificate, or identity invalid/expired | Check authentication provider and credentials |
| `403 Forbidden` | Valid identity, but no rule matching verb/resource/scope | Check subject, Role, binding, namespace, and API group |
| `can-i` returns `no` | Effective permissions do not include the queried action | Identify the missing rule and grant least privilege |
| `can-i` with `--as` denied | Tester lacks `impersonate` permission | Distinguish impersonation permission from target subject's permissions |
| Can `get` Pod but cannot view logs | Missing permission on `pods/log` | Add subresource rule if required by the task |
| Role exists but still `Forbidden` | Role not bound, or binding in wrong namespace/wrong subject | Check RoleBinding/ClusterRoleBinding and ServiceAccount name |
| Has permission in namespace A but not B | RoleBinding only applies in namespace A | Create binding in namespace B if approved |
| Broader permissions than expected | Another binding or group adds permissions | Audit all bindings applicable to the identity |

When a controller encounters `Forbidden` errors, check the controller logs to see the exact API request that was denied. Never grant `cluster-admin` just to silence controller errors; add only the exact resource, verb, subresource, and scope the controller requires.

## 17. Pre-Grant Checklist

- Identify the specific subject and its authentication source.
- List the exact API group, resource, and subresource.
- Grant only the verbs required by actual operations.
- Choose Role/RoleBinding for a namespace whenever possible.
- Use ClusterRoleBinding only when cluster scope is needed.
- Use `resourceNames` where appropriate and test how the client sends requests.
- Restrict Secret read access, `pods/exec`, workload creation, and RBAC modification permissions.
- Check indirect permissions via Pod creation or ServiceAccount selection.
- Test with `kubectl auth can-i` and actual operations in a test environment.
- Record owner, purpose, duration, and revocation procedure.

## 18. Self-Check

1. Does a Role automatically grant permissions to a ServiceAccount? **No.** A RoleBinding or ClusterRoleBinding is required to attach the subject to the Role.
2. Does a RoleBinding referencing a ClusterRole grant cluster-wide permissions? **No.** It limits namespaced permissions to the binding's namespace.
3. Does `get pods` permission automatically include `pods/log` and `pods/exec`? **No.** Subresources require separate rules.
4. Does RBAC have deny rules to block permissions granted by another binding? **No.** Allow rules are additive; you must remove broad bindings.
5. Why can `create` Pod permission be sensitive even without `get` Secret permission? **Because a new Pod can be configured to mount Secrets or run under a higher-privileged ServiceAccount in the namespace.**
6. When should ClusterRoleBinding be used? **When a subject genuinely needs cluster-wide permissions, such as reading nodes or managing cluster-scoped resources.**
7. Does a denied `can-i --as` prove the target ServiceAccount lacks permissions? **No.** The tester may lack `impersonate` permission; separate the two identities during diagnosis.

Accurate RBAC permission assignment requires combining subject, verb, API group/resource/subresource, and scope. A Role describes a namespaced permission set; a ClusterRole can be reused across multiple namespaces or granted cluster-wide through the appropriate binding. Bindings combine additively, so you must audit all permission paths and verify effective permissions via the authorization API. Granting the minimum permissions needed for the task reduces the impact when credentials leak or a workload is compromised.
