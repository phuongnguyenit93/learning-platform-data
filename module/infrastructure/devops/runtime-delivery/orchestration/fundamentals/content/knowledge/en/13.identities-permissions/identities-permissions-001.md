# Distinguishing Operator, Automation System, and Workload Identities

In a Kubernetes cluster, multiple principals simultaneously send requests to the API and consume resources: operations engineers running `kubectl`, CI/CD pipelines releasing new versions, controllers watching cluster state, and Pods needing to call the Kubernetes API or external services. If all of them share a single administrative account, it becomes very difficult to determine who made a change, restrict permissions appropriately, and revoke access when a component no longer needs it.

Therefore, it is necessary to clearly distinguish **operator identities**, **automation system identities**, and **workload identities**. Each type represents a different principal with its own lifecycle and permission requirements. Kubernetes authenticates the principal via the API server, then applies an authorization mechanism such as RBAC to decide whether the principal is allowed to perform an action on a resource.

In the **DevOps Orchestration Fundamentals** module, learners need to understand how a cluster manages workloads, rollouts, self-healing, and access control. This lesson focuses on identifying the principal sending a request, distinguishing Kubernetes identities from OS or cloud identities, and designing access permissions according to the principle of least privilege.

## Learning Objectives

After this lesson, learners can:

- Distinguish the identities of humans, automation systems, and applications running inside Pods.
- Explain how Kubernetes authenticates users and ServiceAccounts.
- Distinguish authentication from authorization and the role of RBAC.
- Choose an appropriate permission scope for operators, pipelines, and workloads.
- Use ServiceAccount, Role, ClusterRole, and bindings in a deployment example.
- Inspect effective identity and permissions, and detect overly broad permission configurations.

## 1. Three Groups of Principals in a Cluster

A cluster can serve multiple groups of principals. Before creating a Role or issuing credentials, identify exactly which principal needs to call the API, from where, and what operations it needs to perform.

### Operator Identity

This is the identity of a real person such as a platform engineer, SRE, cluster administrator, or developer allowed to view workload status. The identity typically comes from an enterprise identity system or an identity provider supporting OIDC, client certificates, or an integrated authentication mechanism.

A person can belong to multiple groups such as `platform-admins`, `developers`, or `read-only-operators`. Groups help manage permissions by job role rather than assigning permissions individually to each person. When personnel change teams or leave the organization, permissions can be adjusted in the central identity system.

Example needs:

- A developer only views Pods, logs, and Deployments in their team's namespace.
- An on-call operator can view resources and perform controlled recovery actions.
- A cluster administrator manages nodes, namespaces, RBAC, and cluster-wide configuration.

You should not share a single administrative kubeconfig across an entire team. Shared credentials destroy accountability, complicate rotation, and cause revoking one individual's access to affect everyone else.

### Automation System Identity

This is the identity of a software component that performs actions on behalf of humans or on a schedule, such as:

- A CI/CD pipeline creating or updating a Deployment.
- A GitOps controller syncing manifests from Git.
- An operator watching custom resources and managing applications.
- A backup tool reading PVC state or creating snapshots.
- An automation job checking cluster status and sending results to a management system.

Automation systems can run inside or outside the cluster. External pipelines typically authenticate using OIDC federation, certificates, or credentials issued by the CI platform. In-cluster controllers typically use a ServiceAccount. Each pipeline or controller should be given a dedicated identity scoped strictly to its task.

Do not let an application deployment pipeline use the `cluster-admin` account simply because initial setup is convenient. If a pipeline only updates a Deployment in the `shop` namespace, its permissions should be restricted to that resource and namespace. Permissions to read Secrets, create RoleBindings, or modify cluster-wide resources should only be granted when the workflow genuinely requires them and under proper controls.

### Workload Identity

This is the identity used by an application or process running inside a Pod when accessing resources. In Kubernetes, the standard identity for a workload calling the Kubernetes API is a **ServiceAccount**.

Examples:

- A controller needs to read Pods and create ConfigMaps in a namespace.
- An application needs to read information from the Kubernetes API for service discovery.
- A Pod needs to fetch credentials from a cloud secret manager or access object storage using workload identity.

Not every workload needs to call the Kubernetes API. A web server that only receives HTTP requests might not need a ServiceAccount token. If API access is not needed, disable automatic token mounting to reduce available credentials inside the container.

## 2. Kubernetes Identity Differs from OS and Cloud Identity

A Pod can involve multiple distinct identity layers:

| Identity Layer | Who/What It Represents | Examples |
|---|---|---|
| Kubernetes API identity | Principal calling the API server | User/group from OIDC, ServiceAccount |
| Linux process identity | User/group running the process inside the container | UID 10001, GID 10001 |
| Node identity | Machine or node participating in the cluster | Node credential, kubelet identity |
| Cloud workload identity | Workload accessing cloud provider APIs | Federated identity bound to a ServiceAccount |
| Application identity | Identity at the business or service layer | OAuth client, mTLS certificate, API principal |

These layers can be linked, but they are not automatically identical. `runAsUser: 10001` in a Pod security context only sets the UID of the process inside the container; it does not grant Kubernetes API permissions to that UID. Similarly, a ServiceAccount allowing a Pod to authenticate with the API server does not mean the process inside the container runs as a Linux user of the same name.

A Pod can use a ServiceAccount to call the Kubernetes API, use workload identity to access cloud object storage, and run its process under a non-root UID. Three mechanisms address three different security boundaries.

## 3. Authentication and Authorization Are Two Separate Steps

When a client sends a request to the Kubernetes API server, the cluster must answer two questions:

1. **Authentication:** Which identity is the request coming from?
2. **Authorization:** Is that identity allowed to perform this action on that resource?

Successful authentication does not mean the request is allowed. A developer may log in validly yet lack permission to delete a Pod in the production namespace. Conversely, a RoleBinding may declare appropriate permissions, yet a client still cannot use them if its credentials fail authentication.

```mermaid
flowchart TD
    A[Client sends request to API server] --> B[Authentication]
    B --> C{Identity determined?}
    C -->|No| D[Reject: Unauthorized]
    C -->|Yes| E[Authorization]
    E --> F{Authorized to perform action?}
    F -->|No| G[Reject: Forbidden]
    F -->|Yes| H[Admission and validation]
    H --> I[Execute operation if valid]
```

After authorization, the request can also pass through admission control, validation, and other API processing steps. Therefore, having RBAC permission does not guarantee every request will be accepted; policies or validation can still reject it.

## 4. How Does Kubernetes Represent Different Types of Identities?

### User and Group

Kubernetes does not provide `User` or `Group` API resources for creating users the way Pods or ServiceAccounts are created. User identities are typically supplied by an authenticator configured on the API server or by the cluster provider.

After authentication, the API server receives details such as username and group membership. The authorizer uses that information to evaluate permissions. For example, an identity with username `linh@example.com` and group `developers` can be bound via a RoleBinding to a read-only Role in the `shop` namespace.

Because Users/Groups typically reside in an external system, adding or removing personnel should be managed in the identity provider. Kubernetes RBAC references the corresponding username or group; it does not replace enterprise account lifecycle workflows.

### ServiceAccount

A ServiceAccount is a namespaced API resource used to provide an identity for processes running in a Pod or in-cluster automation. Every namespace has a pre-created ServiceAccount named `default`. If a Pod does not specify `spec.serviceAccountName`, it typically uses the `default` ServiceAccount of that namespace.

A dedicated ServiceAccount can be created:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: shop
automountServiceAccountToken: false
```

Then attached to a Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-sync
  namespace: shop
spec:
  serviceAccountName: catalog-reader
  automountServiceAccountToken: false
  containers:
    - name: sync
      image: registry.example.com/shop/catalog-sync:1.0.0
      command: ["./sync"]
```

This example intentionally disables automatic token mounting. If the application needs to call the Kubernetes API, it can be re-enabled on the Pod or ServiceAccount, or a projected ServiceAccount token with an appropriate audience and expiration can be used. If the API is not called, keeping the token unmounted reduces unnecessary credentials in the container.

### ServiceAccount Tokens

Modern Kubernetes versions use the TokenRequest API and projected volumes to issue ServiceAccount tokens with appropriate lifetimes, audiences, and bindings. Kubelet can rotate projected tokens as they approach expiration. This approach is safer than creating long-lived tokens stored in Secrets for permanent use.

You should not create `kubernetes.io/service-account-token` Secrets by default for every ServiceAccount. Long-lived tokens can persist long after workloads or maintainers change. Only use them when specific compatibility requirements exist and a plan for protection, rotation, and revocation is in place.

## 5. RBAC: Role-Based Access Control

Role-Based Access Control (RBAC) is the standard authorization mechanism in Kubernetes. RBAC describes permissions via rules, then associates rules with Users, Groups, or ServiceAccounts using bindings.

Core components:

- **Role:** A set of permissions within a single namespace.
- **ClusterRole:** A set of permissions applicable cluster-wide or referenced from a RoleBinding within a namespace.
- **RoleBinding:** Binds a Role or ClusterRole to subjects within a single namespace.
- **ClusterRoleBinding:** Binds a ClusterRole to subjects cluster-wide.

RBAC is primarily an additive model: a subject can receive permissions from multiple bindings, and those permissions are combined. Kubernetes RBAC has no deny rules to override permissions granted by another binding. Therefore, reducing permissions requires reviewing all relevant bindings, not just adding a new Role.

### Example: Developer with Read-Only Workload Access in a Namespace

The following Role allows reading Pods, Deployments, ReplicaSets, and viewing Pod logs in the `shop` namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-viewer
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
```

RoleBinding attaching the Role to the `developers` group:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: developers-view-workloads
  namespace: shop
subjects:
  - kind: Group
    name: developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: workload-viewer
  apiGroup: rbac.authorization.k8s.io
```

Members authenticated by the identity provider who receive the `developers` group can view the declared resources in the `shop` namespace. This binding does not automatically grant equivalent permissions in other namespaces.

### Example: Pipeline Only Updates a Deployment in One Namespace

Create a ServiceAccount for the pipeline in the `shop` namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-deployer
  namespace: shop
automountServiceAccountToken: false
```

Role limiting permissions to managing Deployments:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-updater
  namespace: shop
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
```

RoleBinding attaching permissions to the ServiceAccount:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-pipeline-deployer
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-deployer
    namespace: shop
roleRef:
  kind: Role
  name: deployment-updater
  apiGroup: rbac.authorization.k8s.io
```

The pipeline needs a secure way to authenticate to obtain this ServiceAccount identity. If the pipeline runs outside the cluster, do not copy a long-lived token into CI variables. OIDC federation or a platform-supported short-lived credential mechanism can be used to exchange for a token with an appropriate audience. If the pipeline runs inside the cluster, the Pod can use the ServiceAccount directly and mount the token only when API calls are actually needed.

The Role in this example assumes the Deployment already exists and the pipeline only updates its version or configuration. The Role does not grant permissions to create new Deployments, read Secrets, modify Services, create RoleBindings, or alter cluster-wide resources. If the workflow needs to create Deployments, add the `create` verb after clearly confirming the requirement; do not add broad permissions out of habit.

The ServiceAccount in this example sets `automountServiceAccountToken: false` so tokens are not mounted into Pods by default. If the pipeline runs as an in-cluster Pod and needs to call the Kubernetes API using this ServiceAccount, that Pod must explicitly enable token mounting, such as setting `spec.automountServiceAccountToken: true`, or declare an appropriate projected token. If the pipeline runs outside the cluster, use federation/short-lived tokens instead of storing long-lived tokens.

## 6. Namespace-Scoped vs. Cluster-Wide Permissions

The scope of the binding determines the scope over which permissions apply:

| Binding | Referenced Role | Permission Scope |
|---|---|---|
| RoleBinding | Role | The namespace containing the RoleBinding |
| RoleBinding | ClusterRole | The namespace containing the RoleBinding, for rules applicable to namespaced resources |
| ClusterRoleBinding | ClusterRole | Cluster-wide, including permissions on cluster-scoped and namespaced resources per the rules |

For example, a `ClusterRole` containing Pod read permissions can be referenced by a RoleBinding in the `shop` namespace, ensuring Pod read permissions take effect only in that namespace. If a ClusterRoleBinding is used for the same ClusterRole, permissions apply across all namespaces.

Some resources are cluster-scoped, such as Node, PersistentVolume, Namespace, and ClusterRole. A namespaced Role cannot grant access to cluster-scoped resources. Granting permissions on those resources requires a ClusterRole and an appropriate binding.

Start with namespace scope. Only use ClusterRoleBinding when the task truly requires cluster-wide management, such as a controller that needs to watch Nodes or an operator managing resources across multiple namespaces.

## 7. Workload Identity Accessing External Services

ServiceAccount tokens can be used to authenticate with the Kubernetes API. However, if an application needs to access cloud object storage, a messaging service, or a secret manager, do not default to using node permissions or baking static access keys into images.

Many platforms support **workload identity federation**: the workload presents an authenticated Kubernetes identity, typically based on a ServiceAccount token with an appropriate audience; the cloud identity provider verifies the token and issues short-lived credentials for a cloud principal. Exact configuration depends on the provider and cluster.

High-level flow:

```mermaid
sequenceDiagram
    participant W as Workload Pod
    participant K as Kubernetes API / Token issuer
    participant I as Cloud identity provider
    participant R as Cloud resource
    W->>K: Receive projected ServiceAccount token
    W->>I: Present token with appropriate audience
    I->>I: Verify issuer, subject, and claims
    I-->>W: Issue short-lived credential
    W->>R: Call API using cloud identity
    R-->>W: Return result per IAM policy
```

The key point is that Kubernetes permissions and cloud permissions are two separate authorization layers:

- RBAC decides whether a Pod can call the Kubernetes API to read Pods, Secrets, or update resources.
- Cloud IAM/policies decide whether a workload can read a bucket, write objects, or access cloud services.

A Pod may have zero permissions to read any Kubernetes resource yet still have permission to write to a specific bucket via cloud workload identity. Conversely, permission to read Pods in the cluster does not automatically grant bucket access.

## 8. The Principle of Least Privilege

Least privilege means each principal has only the exact permissions needed to complete its task, within the right scope and timeframe.

Practical principles:

- **Separate identities by task:** Each pipeline, controller, and critical workload should have its own ServiceAccount or principal.
- **Avoid default administrative privileges:** Avoid `cluster-admin` for pipelines or applications without clear justification.
- **Restrict to namespaces:** Use Roles and RoleBindings whenever possible; grant ClusterRoleBindings only for cluster-wide tasks.
- **Choose exact verbs:** `get` is not the same as `list` or `watch`; `patch`/`update` can alter configurations; `delete` requires separate scrutiny.
- **Restrict Secrets:** Read access to Secrets can expose credentials for many workloads in a namespace; do not bundle it arbitrarily with Pod viewing permissions.
- **Use short-lived credentials:** Prefer OIDC, TokenRequest, and federation over long-lived static tokens or keys.
- **Disable unnecessary tokens:** Set `automountServiceAccountToken: false` for Pods that do not call the Kubernetes API.
- **Review and revoke:** Delete bindings, revoke credentials, or disable principals when a task ends.
- **Log and audit:** Use audit logs, GitOps/CI history, and identity logs to trace changes.

Be especially cautious with `create` permissions on Pods or workload controllers. A principal could create a Pod running under a higher-privileged ServiceAccount if policies do not restrict ServiceAccount assignment. Similarly, permission to create or modify RoleBindings can lead to privilege escalation. Permissions on `serviceaccounts`, `secrets`, `pods`, workload controllers, and RBAC resources should be reviewed as a related set.

## 9. Inspecting Effective Identity and Permissions

Do not infer permissions solely from a Role name or manifest contents. Check the identity the API server actually receives and query the authorization engine for specific actions.

Useful commands:

```bash
kubectl auth whoami
kubectl auth can-i get pods -n shop
kubectl auth can-i patch deployments.apps -n shop
kubectl auth can-i get secrets -n shop
kubectl get role,rolebinding -n shop
kubectl get clusterrole,clusterrolebinding
```

`kubectl auth whoami` displays identity information for the current client if supported by the cluster/client version. `kubectl auth can-i` checks permissions of the active identity. Administrators can check for a specific subject using `--as` or `--as-group`, though impersonation only works when the caller has the corresponding impersonate permission.

Example checking a pipeline's ServiceAccount:

```bash
kubectl auth can-i patch deployments.apps \
  --as=system:serviceaccount:shop:catalog-deployer \
  -n shop

kubectl auth can-i get secrets \
  --as=system:serviceaccount:shop:catalog-deployer \
  -n shop
```

The expected output is `yes` for updating Deployments and `no` for reading Secrets, matching the Role declared in the example. This is an authorization check; it does not prove the pipeline already holds valid credentials to authenticate as that identity.

To inspect the ServiceAccount attached to a Pod:

```bash
kubectl get pod catalog-sync -n shop \
  -o jsonpath='{.spec.serviceAccountName}'

kubectl describe pod catalog-sync -n shop
```

There is no need to print tokens to the terminal to confirm identity. Check `serviceAccountName`, projected volumes, automount settings, and effective permissions.

## 10. Troubleshooting Access Issues

| Symptom | Layer to Check | Possible Causes |
|---|---|---|
| `Unauthorized` | Authentication | Expired credential, wrong issuer/audience, invalid certificate or token |
| `Forbidden` | Authorization | Missing Role/ClusterRole or binding, wrong namespace, missing verb/resource |
| Pod has no token in filesystem | ServiceAccount token projection | Automount disabled, misconfigured projected volume or token audience |
| Workload cloud API call denied | Cloud workload identity/IAM | Incorrect subject mapping, issuer, audience, or IAM policy |
| Developer can view other namespaces | RBAC scope | ClusterRoleBinding or additional binding granting broad permissions |
| Pipeline can read unnecessary Secrets | Least privilege | Role uses wildcards or Secret permissions granted too broadly |
| Pod uses the `default` ServiceAccount | Pod specification | `serviceAccountName` not declared or omitted in chart/manifest |

Investigation workflow:

1. Identify whether the request was sent by a human, pipeline, or Pod; record namespace, resource, verb, and timestamp.
2. Verify client identity using `kubectl auth whoami` or identity provider logs/audits.
3. Distinguish authentication errors (`Unauthorized`) from authorization errors (`Forbidden`).
4. Check the Pod's ServiceAccount, token projection, issuer, and audience if workload identity is used.
5. Inspect relevant Roles, ClusterRoles, RoleBindings, and ClusterRoleBindings; include permissions inherited from groups.
6. Use `kubectl auth can-i` to verify specific actions.
7. Check admission policies or cloud policies if authorization already allows the action yet the request is still denied.
8. After fixing, re-verify both required permissions and permissions that must be denied.

Do not share tokens, kubeconfig client keys, or Secret contents when submitting incident logs. When providing evidence, redact credentials and retain only non-sensitive identity details, resource, verb, namespace, and error code.

## 11. Common Design Mistakes

**Sharing an admin account between humans and pipelines.** Makes it impossible to distinguish actions and hard to revoke access per principal. Separate human and automation identities.

**Letting every Pod use the `default` ServiceAccount.** Workloads can unintentionally share permissions if bindings are granted to the default ServiceAccount. Create task-specific ServiceAccounts and do not grant permissions to `default` unless needed.

**Treating container UID as a Kubernetes identity.** `runAsUser` controls the Linux process user; a ServiceAccount or authenticated user/group is the identity used for the Kubernetes API.

**Granting `cluster-admin` to fix Forbidden errors.** This masks the specific missing permission and widens the blast radius if credentials leak. Add only the exact resource and verb in the right namespace.

**Using long-lived ServiceAccount tokens in CI.** Tokens can be copied and persist after a pipeline no longer needs access. Prefer federation or short-lived tokens.

**Assuming RoleBindings only grant permissions from namespaced Roles.** A RoleBinding can also reference a ClusterRole; permissions remain limited to the binding's namespace for namespaced resources. Read both `roleRef` and the binding kind.

**Assuming RBAC has deny rules to revoke other permissions.** RBAC is an additive model. You must review and remove overly broad bindings rather than adding a deny rule.

**Granting Secret read permissions alongside workload viewing permissions.** Secrets can contain passwords, tokens, or private keys. Grant this permission only to principals that truly need it and enforce audit controls.

## 12. Principles for Operating Identities and Permissions

- **Identify the principal before granting permissions:** Determine whether a human, pipeline, controller, or workload needs access.
- **Separate identity layers:** Kubernetes API, Linux process, node, cloud workload, and application identities serve different purposes.
- **Centralize human authentication:** Use an identity provider and groups; avoid shared kubeconfigs.
- **Use dedicated ServiceAccounts for workloads:** Mount tokens only when calling the Kubernetes API is required.
- **Authorize by task and scope:** Prefer Roles/RoleBindings; use cluster-wide permissions only when genuinely required.
- **Restrict credentials:** Use short-lived tokens, OIDC federation, rotation, and revocation when tasks end.
- **Verify effective permissions:** Use `kubectl auth can-i`, audit logs, and inspection of actual bindings.
- **Track changes:** Record which person or system modified workloads, RBAC, and security configurations.

Operator identities represent humans; automation system identities represent pipelines or controllers; workload identities represent processes running in Pods. When these three groups are clearly separated, properly linked to authentication and RBAC, and granted least-privilege access by namespace and task, the cluster is easier to govern and credential incidents have a smaller blast radius.
