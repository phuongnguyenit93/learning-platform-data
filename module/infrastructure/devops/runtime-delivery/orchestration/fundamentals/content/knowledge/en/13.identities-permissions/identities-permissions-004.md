# Applying Least Privilege for Deployment, Observability, and Operations

In a Kubernetes cluster, multiple teams interact with workloads: pipelines release applications, engineers monitor service health, on-call responders handle incidents, and administrators maintain nodes. If everyone shares an account with `cluster-admin` permissions, a single mistake or leaked credential can impact the entire cluster.

The principle of **least privilege** requires each identity to receive only the exact permissions needed for its task, in the right namespace, and for the necessary duration. Deployment, observability, and operational permissions must be separated; permission to read logs does not imply permission to run commands inside containers, and permission to update a Deployment does not imply permission to administer nodes.

## 1. Identities and Permissions in Kubernetes

Kubernetes authenticates a request first, then decides whether that identity is allowed to perform the action on the resource.

| Concept | Role | Example |
| --- | --- | --- |
| Authentication | Identifies who the request is from | OIDC user, client certificate, ServiceAccount token |
| Authorization | Decides what the identity is allowed to do | RBAC allows `get` Deployment in the `commerce` namespace |
| Admission control | Validates or mutates the object after authentication and authorization, before persistence | Rejects a Pod running privileged or mounting an unauthorized host filesystem |
| Audit | Records who sent which request and the outcome | Audit event for a `patch` Deployment operation or Secret read |

Kubernetes does not have a `User` API object for managing regular user accounts. User identities typically come from an authentication mechanism configured on the API server, such as OIDC or client certificates. Groups can be supplied by the identity provider in authentication metadata. ServiceAccounts are identities managed by Kubernetes, typically intended for Pods or automation.

**RBAC (Role-Based Access Control)** binds permissions to users, groups, or ServiceAccounts via RoleBindings or ClusterRoleBindings. RBAC answers "who can call which API on which resource"; it does not restrict every field in a Pod spec on its own and does not replace NetworkPolicy or admission policies.

## 2. Role, ClusterRole, and Bindings

Kubernetes RBAC has four primary objects:

| Object | Scope and Purpose |
| --- | --- |
| `Role` | Defines permissions on namespaced resources within a single namespace |
| `ClusterRole` | Defines permissions that can apply cluster-wide or be reused within a namespace via a RoleBinding |
| `RoleBinding` | Attaches a Role or ClusterRole to subjects within a single namespace; if referencing a ClusterRole, permissions still apply only in the binding's namespace for namespaced resources |
| `ClusterRoleBinding` | Attaches a ClusterRole to subjects cluster-wide for the declared permissions |

An RBAC rule typically consists of:

- `apiGroups`: API group, e.g., `""` for the core API, `apps`, `batch`, `networking.k8s.io`.
- `resources`: Resource type, e.g., `deployments`, `pods`, `secrets`, `pods/log`.
- `verbs`: API action, e.g., `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`.
- `resourceNames`: Restricts certain operations to resources with specific names when supported by the API and verb.

Verbs do not map one-to-one with CLI commands. For instance, `kubectl get pods` generally requires `list`, while inspecting a specific Pod requires `get`. Watching continuous changes requires `watch`. Updating objects may use `patch` or `update` depending on the client.

### Namespaced vs. Cluster-Scoped Scope

Deployment, Pod, Service, Secret, ConfigMap, Job, and RoleBinding are namespaced resources. Node, Namespace, PersistentVolume, StorageClass, and ClusterRoleBinding are cluster-scoped resources.

A RoleBinding in the `commerce` namespace does not grant permissions to manipulate Nodes or PersistentVolumes. Granting permissions on cluster-scoped resources requires a ClusterRoleBinding or an API-appropriate mechanism. This is one reason to use RoleBindings when tasks only need to operate within one namespace.

### Avoiding Wildcards and Overly Broad Permissions

Rules like `resources: ["*"]` and `verbs: ["*"]` are hard to control. When new APIs are installed or new resources appear, wildcards automatically expand permission scope. Explicitly list the required API groups, resources, and verbs.

Be especially cautious with `secrets`, `pods/exec`, `pods/attach`, `pods/portforward`, `nodes/proxy`, `impersonate`, `bind`, and `escalate`. These permissions can open paths to reading secrets, controlling processes, or escalating permissions beyond the initial task.

## 3. Separating Three Task Groups

A practical model divides identities across three functions:

| Role | Task | Typically Needed Permissions | Permissions to Keep Separate |
| --- | --- | --- | --- |
| Deployer | Create and update application workloads | Read and update Deployments; read ReplicaSet, Pod, and Event status to monitor rollouts | Read Secrets, exec into Pods, modify Nodes, grant Roles/RoleBindings |
| Observer | Monitor status, logs, metrics, and events | `get`/`list`/`watch` on workloads, Pods, Services, Events; read `pods/log` if needed; read metrics API | Modify/delete workloads, read Secrets, exec into containers |
| Operator | Perform approved operational actions | Only specific actions such as scale, rollout restart, eviction, or procedural node maintenance | `cluster-admin`, reading arbitrary Secrets, arbitrary RBAC changes |

One person may wear multiple hats, yet should receive permissions via distinct groups or identities so sensitive actions can be granted temporarily and audited. For example, an on-call engineer may always have observer permissions while receiving node maintenance permissions only during a maintenance window.

## 4. Example: Deployment Permissions in a Single Namespace

The deployment pipeline for the `orders` application in the `commerce` namespace needs to update the Deployment and observe rollout status. It does not need to modify Nodes, read Secrets, or administer RBAC.

Example Role and RoleBinding attached to a group provided by the identity provider:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-deployer
  namespace: commerce
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-deployer-binding
  namespace: commerce
subjects:
  - kind: Group
    name: platform-orders-deployers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-deployer
```

The group name must match the exact group claim received by the API server from the identity provider. Do not invent an arbitrary group name expecting Kubernetes to synchronize users automatically.

This Role allows creating or modifying Deployments in the namespace. This permission has substantial impact: someone able to modify the Pod template can alter images, commands, volume mounts, or the ServiceAccount used by Pods. Therefore, even a narrow Role must be paired with namespace isolation, admission policies, and image/template review processes. RBAC cannot on its own restrict a deployer to changing only the `image` field.

If the pipeline only updates an existing Deployment, remove `create`; if it only deploys a fixed set of workload names and the API/client supports `resourceNames` for those actions, consider restricting by name. Note that `resourceNames` cannot be applied to all object creation actions, and `list`/`watch` only work with `resourceNames` when the request supplies a matching field selector.

## 5. Example: Observability Permissions Without Mutation

An observer needs to view Deployments, Pods, Services, Events, and logs to assess application health. Reading logs uses the `pods/log` subresource and does not require `pods/exec`.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-observer
  namespace: commerce
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "services", "events", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-observer-binding
  namespace: commerce
subjects:
  - kind: Group
    name: platform-orders-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-observer
```

If observers need `kubectl top pods`, add read permissions for `pods` in the `metrics.k8s.io` API group (and metrics-server must be installed and running). If node metrics are needed, `nodes` in the `metrics.k8s.io` API group is a cluster-scoped resource, requiring a separate ClusterRole and ClusterRoleBinding; a namespaced RoleBinding will not grant it. Permission to read node metrics does not imply permission to modify Nodes in the core API group.

Logs can contain sensitive data such as tokens, emails, user information, or request payloads. Therefore, `pods/log` read access must be treated as data access, not a harmless permission. Control application logging and restrict observers to the exact namespace.

Never grant `pods/exec` simply to let users "check logs." Exec allows running commands inside the container and can access files, credentials, or data the application is permitted to read.

## 6. Operational Permissions: Scale, Restart, and Maintenance

"Operations" encompasses many actions with different risk levels. Separate each operation into specific permissions rather than granting a broad administrative role.

| Operation | Typically Involved API/Resource | Notes |
| --- | --- | --- |
| Scale Deployment | `deployments/scale` in `apps` API group | Can alter load, cost, and replica count |
| Restart rollout | `patch` Deployment | Typically updates a Pod template annotation to trigger a rollout |
| View rollout | `get`/`list`/`watch` Deployment and ReplicaSet | Does not require workload modification permissions |
| Delete Pod for troubleshooting | `delete` Pod | Controller may recreate a replacement Pod; understand impact on stateful workloads |
| Drain node | Read Pods/PDBs, call `pods/eviction`, cordon/uncordon via Node | Requires cluster-scoped permissions and must respect PodDisruptionBudgets |
| Modify RBAC | Create/modify Role, RoleBinding, or ClusterRoleBinding | Restricted to designated identity governance teams |

### Separating Scale Permissions

If an operator should only be allowed to scale a Deployment, permissions can be scoped to the `deployments/scale` subresource. Example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-scaler
  namespace: commerce
rules:
  - apiGroups: ["apps"]
    resources: ["deployments/scale"]
    verbs: ["get", "update", "patch"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders"]
    verbs: ["get"]
```

The `scale` subresource narrows the operation target better than permission to patch the entire Deployment, though client behavior and API versions must be tested. If a user can patch the entire Deployment, they can modify many Pod template fields beyond replica count.

### Node Maintenance Is a Cluster-Level Permission

Nodes are cluster-scoped resources. Cordon/uncordon typically updates scheduling fields on the Node; draining requires listing Pods on the node and issuing eviction requests to respect PDBs. A ClusterRole for node maintenance may need `get`/`list`/`watch`/`patch` on `nodes`, read permissions on Pods/PDBs, and `create` on `pods/eviction` according to specific procedures.

Do not bundle these permissions into deployer or observer Roles. Draining a node can disrupt multiple workloads, and `patch` on Nodes can affect the entire cluster. Maintenance procedures must verify remaining capacity, PDBs, DaemonSets, Pod local storage, and completion time before execution.

## 7. ServiceAccounts for Workloads and Automation

Pods can run under a ServiceAccount. If unspecified, Pods use the namespace's `default` ServiceAccount. Create dedicated ServiceAccounts for workloads or controllers with explicit API needs, rather than sharing the default account.

Example creating a ServiceAccount for an application that does not need to call the Kubernetes API:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: commerce
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      containers:
        - name: orders
          image: example.com/commerce/orders:1.0
```

If a workload needs to call the Kubernetes API, grant a Role/RoleBinding with only the required resources and verbs. Use projected ServiceAccount tokens with appropriate lifetimes and audiences; kubelet manages renewal of projected tokens. Avoid creating long-lived tokens in Secrets or sharing tokens across multiple applications.

An external pipeline can use OIDC federation or short-lived platform-issued identities. If the pipeline runs inside the cluster, use a dedicated ServiceAccount and restrict permissions by namespace. Never embed admin kubeconfigs or ServiceAccount tokens inside images.

## 8. Privilege Escalation Risks via Deployment Permissions

Permissions to create Pods or update Pod templates can be more powerful than they appear. Someone with permission to create workloads in a namespace can configure a Pod to:

- Run under another higher-privileged ServiceAccount in the same namespace.
- Mount Secrets that the Pod spec is able to reference.
- Use `hostPath`, host namespaces, or privileged containers if admission policies permit.
- Run arbitrary images or commands to read data accessible to the Pod.
- Exploit access to nodes or other workloads through insecure configurations.

Therefore, restricting RBAC permissions to `deployments` alone is insufficient if deployers can arbitrarily craft Pod templates. Defense layers must work together:

1. **Namespace boundary:** Separate environments and application teams; do not place high-privileged workloads in namespaces where multiple teams can create Pods.
2. **Dedicated ServiceAccounts:** Do not attach administrative permissions to application runtime ServiceAccounts; disable token automounting when API access is unnecessary.
3. **Pod Security Admission:** Enforce the `restricted` level or appropriate profile to block privileged containers, host namespaces, and dangerous settings.
4. **Admission policy:** Use ValidatingAdmissionPolicy or policy engines like Gatekeeper/Kyverno to restrict registries, images, ServiceAccounts, volumes, `hostPath`, capabilities, and Pod spec fields per organizational standards.
5. **Secret isolation:** Do not place sensitive Secrets in namespaces where untrusted deployers can create arbitrary Pods; limit Secret read permissions and protect nodes.
6. **Image governance:** Use trusted registries, image digests, or image signing/verification workflows; verify software supply chain provenance.

RBAC decides who can create or update objects; admission policies inspect what object content is permitted to run. Both layers complement each other.

## 9. Separating Permissions by Namespace and Environment

Namespaces help organize resources and apply scoped RoleBindings. A `commerce` release team does not need permission to update `payments` or `production` if their task is limited to the staging environment.

A separation model can look like this:

| Namespace | Deployer | Observer | Operator |
| --- | --- | --- | --- |
| `commerce-dev` | Update dev workloads | Read dev workloads and logs | Scale/restart per dev procedures |
| `commerce-staging` | Update staging workloads | Read staging workloads and logs | Approved staging operations |
| `commerce-prod` | Dedicated production pipeline or approved release group | Read status/logs per permissions | Time-bound production operations |

Do not bind the same broad group across all namespaces when responsibilities differ. Production permissions should have clear approval workflows, time limits, and auditing.

Namespaces are not an absolute isolation boundary. Anyone able to create Pods in a namespace can access resources in that namespace via the Pod spec if proper admission controls are absent. Cluster-scoped components, nodes, and networks can also create cross-namespace access paths.

## 10. Log Reading, Exec, and Sensitive Data Permissions

Operations that appear similar carry very different impact levels:

| Permission | Capability | Sensitivity Level |
| --- | --- | --- |
| `get`/`list`/`watch` `pods` | View metadata, status, and certain Pod spec fields | Can expose images, referenced Secret names, nodes, labels, and operational info |
| `get` `pods/log` | Read container logs | Can expose user data, tokens, or payloads if applications log improperly |
| `create` `pods/exec` | Run commands inside container | Can read filesystem, process environment, and credentials accessible to the container |
| `create` `pods/portforward` | Create port-forwarding tunnel to Pod | Can access internal endpoints without passing through normal entrypoints |
| `get`/`list`/`watch` `secrets` | Read Secret data | Directly exposes credentials, private keys, or tokens |
| `patch` `nodes` | Modify Node configuration | Can affect scheduling and cluster-wide state |

Only grant `exec` or `port-forward` when the task genuinely requires it and can be audited. For debugging, prefer time-bound break-glass procedures with justification, approver, and session recording. Never grant read access to all Secrets just to troubleshoot a single application bug.

## 11. Checking Permissions Before Granting

`kubectl auth can-i` verifies whether an identity is allowed to perform a specific action. Examples:

```bash
# Check permission to update Deployments in a namespace
kubectl auth can-i patch deployments.apps -n commerce \
  --as=alice@example.com

# Check permission to read a Secret
kubectl auth can-i get secret/orders-db-credentials -n commerce \
  --as=system:serviceaccount:commerce:orders-runtime

# Check exec permission
kubectl auth can-i create pods/exec -n commerce \
  --as=alice@example.com

# List effective permissions of the current identity in a namespace
kubectl auth can-i --list -n commerce
```

Impersonation via `--as` only works when the caller has permission to impersonate that identity. Do not grant broad `impersonate` permissions to ordinary users because it can allow them to inspect or exercise others' permissions.

After modifying RoleBindings, test both allowed actions and actions that must be denied. For example, a deployer can patch Deployments in `commerce`, but must be denied when reading Secrets, execing into Pods, or patching Nodes. Negative permission testing helps detect over-provisioning.

## 12. Auditing, Reviewing, and Emergency Access

RBAC requires regular review because permissions accumulate over time via multiple RoleBindings and group memberships. A governance process should include:

- **Inventory:** Catalog Roles, ClusterRoles, RoleBindings, ClusterRoleBindings, and ServiceAccounts holding sensitive permissions.
- **Periodic review:** Confirm users, groups, and workloads still need granted permissions; remove unused bindings.
- **Audit policy:** Log sensitive operations such as reading Secrets, exec, RBAC changes, patching Nodes, and modifying production workloads.
- **Credential hygiene:** Use short-lived tokens, revoke old credentials, and never share kubeconfigs.
- **Break-glass:** Separately protected emergency accounts used only when needed, with approval and post-incident review.
- **Separation of duties:** Permission approvers should not simply approve permissions for themselves; build pipelines should not implicitly hold production permissions.

Audit logs should contain enough information to trace user/group, verb, resource, namespace, timestamp, and outcome. Avoid logging Secret data or sensitive payloads. Protect audit logs from modification or deletion by the very identities being monitored.

## 13. Diagnosing RBAC Errors

When the API returns `Forbidden`, check the actual identity, namespace, API group, resource, subresource, and verb. A valid Role paired with a RoleBinding in the wrong namespace or a mismatched subject will not grant the expected access.

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Pipeline cannot patch Deployment | Missing `patch` verb, wrong API group, or RoleBinding group mismatch | `kubectl auth can-i patch deployments.apps -n commerce --as=<identity>` |
| Observer can view Pods but not read logs | Missing permission on `pods/log` subresource | Check `resources: ["pods/log"]`, verb `get` rule |
| User can view logs but exec is denied | No `create` permission on `pods/exec` | Often the intended observer behavior; grant only if operationally needed |
| ServiceAccount cannot read a Secret | Wrong namespace, RoleBinding, or `resourceNames`; missing `get` | Check ServiceAccount subject and `kubectl auth can-i` |
| RoleBinding referencing ClusterRole still cannot edit Nodes | RoleBinding only scopes namespaced permissions; Node is cluster-scoped | Use a separate ClusterRole/ClusterRoleBinding workflow if truly needed |
| Pod created but runs with unexpected ServiceAccount | Deployer can alter Pod template or admission does not restrict it | Check `serviceAccountName`, RoleBindings, and admission policies |
| User has broader permissions than expected | Broad group membership, wildcards, leftover bindings, or ClusterRoleBinding | Inventory bindings, group claims, and `kubectl auth can-i --list` |

Review commands:

```bash
kubectl get roles,rolebindings -n commerce
kubectl get clusterroles,clusterrolebindings
kubectl describe role orders-deployer -n commerce
kubectl describe rolebinding orders-deployer-binding -n commerce
kubectl auth can-i --list -n commerce
```

When reviewing, inspect both permissions inherited from ClusterRoleBindings and group claims issued by the identity provider. Reading only Roles within a namespace is insufficient to know a user's full effective permissions.

## 14. Common Misconceptions

- **A RoleBinding referencing a ClusterRole grants cluster-wide permissions:** False. A RoleBinding applies namespaced permissions within the binding's namespace for namespaced resources.
- **Observers only need `get pods` to read logs:** False. Logs are the `pods/log` subresource and require their own permission.
- **Reading logs and exec are the same permission:** False. Exec allows running commands inside containers and carries much higher risk.
- **A deployer only has `patch` Deployment permission so they cannot do anything else:** False. They can change the Pod template, ServiceAccount, volumes, or images if admission policies do not restrict them.
- **Namespaces are automatically security boundaries:** False. Pods can access resources within the namespace according to permitted configurations and permissions; nodes and cluster-scoped access still require protection.
- **The `default` ServiceAccount is fine for every Pod:** False. Use dedicated identities and disable token mounting if the workload does not need the API.
- **Wildcards can be used to simplify RBAC:** Unsafe, because permissions automatically expand when new APIs appear.
- **Granting temporary `cluster-admin` is quick and harmless:** False. That permission can modify any resource and read sensitive data across the cluster.
- **RBAC replaces admission policies:** False. RBAC decides who can send requests; admission inspects what object contents are permitted to be persisted and run.

## Self-Check

**Scenario 1:** A pipeline only deploys the `orders` application in the `commerce` namespace. Which permissions should it have to update the Deployment and monitor rollout? Which permissions should not be granted?

**Scenario 2:** An engineer needs to view Pod status and read logs to investigate errors, without running commands inside containers. Identify the appropriate resources, subresources, and verbs.

**Scenario 3:** A deployer has permission to patch Deployments. Why can this permission still lead to accessing Secrets or higher-privileged ServiceAccounts? What additional defense layers should be applied?

**Scenario 4:** An operator needs to drain a node. Why should this permission not be granted via a namespaced Role, and what resource scopes need to be considered?

**Scenario 5:** `kubectl auth can-i get secrets -n commerce` returns `yes`. What does that mean, and why is it necessary to also check permissions by resource name, group membership, and bindings?

Suggested answers:

1. Grant `get`/`list`/`watch`/`create`/`update`/`patch` on Deployments if the pipeline needs to create and update; read permissions on ReplicaSets, Pods, and Events to monitor rollout. Do not grant reading Secrets, exec, modifying Nodes, altering RBAC, or `cluster-admin` unless specifically justified.
2. Grant `get`/`list`/`watch` on Pods and observed workloads; grant `get` on `pods/log`. Do not grant `create` on `pods/exec`, `pods/attach`, or `pods/portforward`.
3. Patching the Pod template can arbitrarily change the ServiceAccount, Secret mounts, or container settings. Separate namespaces, use low-privilege runtime ServiceAccounts, Pod Security Admission, admission policies restricting images/volumes/serviceAccounts, and Secret controls.
4. Nodes are cluster-scoped resources. Draining typically requires reading Nodes/Pods/PDBs, updating Nodes to cordon, and calling `pods/eviction`; these permissions affect multiple namespaces, so they must use a narrow ClusterRole, an approval workflow, and auditing.
5. The active identity is permitted to read Secrets in the namespace per authorization evaluation. Determine whether the permission comes from a RoleBinding or ClusterRoleBinding, which groups are assigned, and how it can be narrowed by `resourceNames`/namespace. If the workload does not need to read Secrets, remove that permission.

Least privilege is the practice of dividing permissions by specific task and scope. Deployers modify workloads, observers read status and logs, operators perform approved operational actions, and ServiceAccounts are dedicated per workload. RBAC must be paired with admission policies, namespace boundaries, auditing, and periodic reviews so permissions granted to one group do not become an out-of-scope access path.
