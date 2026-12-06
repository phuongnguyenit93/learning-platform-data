# Limiting Unnecessary Credentials Provisioned to Workloads

Every workload in Kubernetes runs under a specific identity. That identity can be used to call the Kubernetes API, access external services, retrieve secrets, or perform actions in a cloud platform. If all Pods share a single account and receive broad credentials, a compromised container can become an entry point into resources the application never needed.

The safe principle is that **each workload receives only the identity and credentials necessary for its task**. A workload that does not call the Kubernetes API does not need to automatically receive a ServiceAccount token. A workload that only reads one ConfigMap does not need permission to modify Deployments or read other Secrets. An application accessing cloud storage should use a workload identity restricted to the required bucket rather than using node-level access keys or a shared static key.

## 1. Distinguishing Process Identity and Kubernetes Identity

A container involves several distinct identity concepts:

| Identity Type | Scope | Purpose | Example |
| --- | --- | --- | --- |
| Linux UID/GID | Inside the container and filesystem | Determines user/group running the process and file read/write permissions | `runAsUser: 10001`, `runAsGroup: 10001` |
| Kubernetes ServiceAccount | Within the cluster | Identifies the workload when calling the Kubernetes API or using workload identity integration | `system:serviceaccount:payments:payment-api` |
| External service credentials | In the target system | Authenticates the application to a database, object storage, message broker, or API | Database password, OAuth token, cloud workload identity |
| Node identity | Worker machine and infrastructure components | Allows kubelet/runtime to perform infrastructure operations such as pulling images or calling provider APIs | Node role or node service identity |

These identities are not interchangeable. `runAsUser` controls the process's permissions on the container filesystem; it does not determine RBAC permissions when the application calls the Kubernetes API. A ServiceAccount identifies the workload within Kubernetes; it does not automatically grant access to read a database or bucket unless the target system has configured matching permissions.

## 2. ServiceAccount Is the Workload's Identity

### 2.1. Each Workload Should Have Its Own ServiceAccount

A ServiceAccount (SA) is an API identity for processes running inside a Pod. A Pod can declare `serviceAccountName` to use a ServiceAccount in the same namespace. If unspecified, the Pod typically uses the namespace's `default` ServiceAccount.

Sharing `default` across multiple applications makes permissions hard to control: if extra bindings are granted to that SA for one application, other Pods sharing the same SA also receive those permissions. Creating a dedicated SA per workload or functional group of workloads limits blast radius when credentials leak and makes audit logs clearly show which application performed an action.

Example creating a dedicated ServiceAccount for a payment API:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payment-api
  namespace: payments
automountServiceAccountToken: false
```

`automountServiceAccountToken: false` disables automatically mounting an API token into Pods using this ServiceAccount. This is the right setting when the application does not need to call the Kubernetes API with a default token. If a specific Pod requires different behavior, the Pod's `spec.automountServiceAccountToken` field can override the ServiceAccount setting.

### 2.2. Disable Automatic Token Mounting When Unnecessary

Kubernetes normally supplies a ServiceAccount token to a Pod so processes can authenticate with the API server. A token is a bearer credential: anyone possessing the token and able to send matching requests can attempt to use that identity. If the application does not call the Kubernetes API, mounting a token brings no benefit to the application while creating an extra credential that can be stolen.

Automatic mounting can also be disabled at the Pod level:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payment-api
  namespace: payments
spec:
  serviceAccountName: payment-api
  automountServiceAccountToken: false
  containers:
    - name: api
      image: example/payment-api:1.0
```

When automount is disabled, the application does not receive the default token path. Kubernetes client libraries inside the application will no longer authenticate automatically; if the application genuinely needs to call the API, a token must be provisioned intentionally with appropriate restrictions.

Do not keep tokens mounted merely because a library attempts to auto-discover them. Clarify whether the workload genuinely needs to read or modify Kubernetes resources.

### 2.3. Projected, Bound ServiceAccount Tokens

In modern Kubernetes versions, tokens issued to Pods are typically short-lived, bound to object identity and lifecycle (bound tokens), and provisioned by kubelet via a projected volume. Tokens can include an audience and expiration time; kubelet rotates tokens before expiration.

If a workload needs the Kubernetes API or needs to prove its identity to an external system via workload identity federation, declare a projected ServiceAccount token with a specific audience. Audience restricts where the token is accepted. A token issued for the Kubernetes API should not be used arbitrarily against another service unless that service is configured to verify that matching audience.

Example projected token for an external authentication service:

```yaml
spec:
  serviceAccountName: payment-api
  automountServiceAccountToken: false
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: payments.example.internal
              expirationSeconds: 3600
  containers:
    - name: api
      image: example/payment-api:1.0
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/workload-identity
          readOnly: true
```

This is an illustrative configuration. The receiving system must trust the cluster's issuer, verify signature, audience, subject, and required conditions. `expirationSeconds` is the requested lifetime; the API server enforces limits per version configuration and policy. The application must re-read rotated tokens rather than caching an old token indefinitely.

### 2.4. Avoid Static Tokens in Secrets

Do not manually create Secrets containing long-lived ServiceAccount tokens for new workloads. Static token issuance allows credentials to outlive Pods and makes revocation or rotation difficult. Prefer projected bound tokens issued and rotated by Kubernetes.

If legacy ServiceAccount token Secrets are discovered, identify which Pods or workflows still depend on them before revoking. Never delete credentials currently in use without a replacement and verification plan.

## 3. RBAC Restricts What a Workload Is Allowed to Do

ServiceAccount answers "who is the workload"; Role-Based Access Control (RBAC) answers "what is that identity allowed to do with the Kubernetes API." Holding a token does not equate to cluster administrative privileges. Permissions are granted via Role/ClusterRole and RoleBinding/ClusterRoleBinding.

### 3.1. Role and ClusterRole

| Object | Scope | Purpose |
| --- | --- | --- |
| `Role` | Single namespace | Defines permissions on namespaced resources within that namespace |
| `ClusterRole` | Cluster-wide or bindable within a namespace | Defines permissions on cluster-level resources, non-resource URLs, or reusable permission sets |

A Role is usually appropriate when a workload only needs to access resources in its own namespace. A ClusterRole is required for cluster-level resources such as Nodes or PersistentVolumes, or to define a permission set reused across multiple namespaces. A ClusterRole can be referenced by a RoleBinding so permissions take effect only within that RoleBinding's namespace.

### 3.2. RoleBinding and ClusterRoleBinding

A RoleBinding attaches a Role or ClusterRole to a User, Group, or ServiceAccount within one namespace. Permissions granted via a RoleBinding apply only within that namespace for namespaced resources.

A ClusterRoleBinding attaches a ClusterRole to subjects cluster-wide. Binding a ServiceAccount with a ClusterRoleBinding can grant the workload matching permissions across the entire cluster, including other namespaces or cluster-level resources depending on rules. Therefore, never use a ClusterRoleBinding when a RoleBinding meets the requirement.

Example Role allowing API reads of only one specific ConfigMap:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-payment-settings
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["payment-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payment-api-read-settings
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: payment-api
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-payment-settings
```

In this example, ServiceAccount `payment-api` can only `get` ConfigMap `payment-settings` in the `payments` namespace. It cannot list all ConfigMaps, read Secrets, create Pods, or modify Deployments. If the application can receive configuration via a volume mount, it does not even need API read permissions on ConfigMaps; the Role and RoleBinding can be omitted entirely.

### 3.3. Understanding `apiGroups`, `resources`, and `verbs`

An RBAC rule typically specifies:

- `apiGroups`: API group containing the resource. The core group uses empty string `""`, e.g., Pod, Service, ConfigMap, and Secret.
- `resources`: Resource type, e.g., `pods`, `services`, `configmaps`, `secrets`, or subresources like `pods/log`.
- `verbs`: Actions such as `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete`.
- `resourceNames`: Limits certain operations to specific resource names when the API request supports name-based checks.

Grant only the verbs needed. An application reading one object may only need `get`; a controller watching a set of objects may need `list` and `watch`. Avoid granting `*` for `apiGroups`, `resources`, or `verbs` because permissions expand automatically when the API adds new resources or actions.

Certain special permissions carry high impact:

| Permission | Impact |
| --- | --- |
| `get`, `list`, `watch` on `secrets` | Can expose credentials within the permitted scope |
| `create`, `update`, `patch`, `delete` on workloads | Can modify or disrupt applications and configurations |
| `create` on `pods/exec` or equivalent permissions | Can allow executing commands inside containers |
| `create` on `serviceaccounts/token` | Can request tokens for ServiceAccounts |
| `bind`, `escalate`, `impersonate` | Can create privilege escalation paths or act under other identities |
| Permission to modify Role/RoleBinding or ClusterRole/ClusterRoleBinding | Can expand one's own access if uncontrolled |

Do not grant RBAC management permissions to ordinary application workloads. Those permissions belong to evaluated administrative workflows or specialized controllers.

### 3.4. RBAC Is Additive

Kubernetes RBAC grants permissions through allow rules; there are no deny rules to negate permissions granted by another binding. Therefore, reducing permissions requires auditing and removing redundant bindings or rules. Creating an additional restrictive Role cannot revoke broad permissions granted to the same ServiceAccount by another ClusterRoleBinding.

## 4. Provisioning Credentials for Each Specific Need

Not every workload needs the same kind of credential. Choose the mechanism according to what the application needs to access.

| Need | Appropriate Provisioning | Avoid |
| --- | --- | --- |
| Calling Kubernetes API to read one resource | Dedicated ServiceAccount and restricted Role/RoleBinding | Admin token or broad ClusterRoleBinding |
| Not calling Kubernetes API | Disable `automountServiceAccountToken` | Mounting default token merely for convenience |
| Accessing cloud object storage | Workload identity federation or provider workload identity mechanism | Shared static access key in image or ConfigMap |
| Connecting to database | Application-specific credentials stored in a Secret manager/appropriate Secret with rotation | Sharing a database admin account across all services |
| Pulling private images | `imagePullSecrets`, ServiceAccount image pull secret, or node credential provider per platform design | Putting registry passwords into application environment variables |
| Calling SaaS APIs | OAuth client/credentials with minimal scopes, short lifetime, and rotation process | Using an org-wide token for a small workload |

### 4.1. Workload Identity for Cloud Services

Many cloud platforms support linking a Kubernetes ServiceAccount identity to a cloud identity via OIDC federation or an equivalent mechanism. The workload receives a token with an appropriate audience; the provider verifies issuer, subject, and audience, then issues short-lived credentials or permits resource access.

Example high-level flow:

1. Pod runs with ServiceAccount `report-worker` in the `analytics` namespace.
2. Kubelet provides a projected token with the audience configured for the identity provider.
3. The workload or SDK sends the token to the identity exchange service.
4. The identity provider verifies issuer, subject, audience, and policy.
5. The workload receives short-lived credentials permitted only to read the reports bucket.

The subject is typically bound to namespace and ServiceAccount name. Restrict trust policies to the exact cluster, namespace, ServiceAccount, and audience; never trust every token from an issuer without additional conditions.

### 4.2. Do Not Rely on Node Permissions for Applications

Some legacy environments allow any Pod to reach the node's metadata service and obtain credentials attached to the node role. If the node role has broad permissions, a compromised container can use those credentials to access cloud resources outside the application's scope.

Prefer dedicated workload identities per application. Restrict access to metadata endpoints from Pods where supported by the platform, and never assign broad cloud permissions to nodes just so one workload can read a bucket.

### 4.3. `imagePullSecrets` Are Not Application Runtime Credentials

`imagePullSecrets` are used by kubelet/container runtime to authenticate with registries when pulling images. These credentials serve image retrieval; they do not need to be injected into application process environments.

If multiple workloads use the same registry, pull secrets can be configured per namespace or appropriate ServiceAccount. However, Secret read permissions still require restriction because registry credentials can allow accessing private images.

## 5. Secrets Should Be Mounted with Narrow Scope

When an application needs credentials, prefer mounting the Secret only into the container that needs it, at the exact path, and with appropriate filesystem permissions. Do not inject Secrets into every container in a Pod if sidecars or init containers do not need them.

Example:

```yaml
spec:
  containers:
    - name: api
      image: example/payment-api:1.0
      volumeMounts:
        - name: db-credentials
          mountPath: /var/run/db-credentials
          readOnly: true
  volumes:
    - name: db-credentials
      secret:
        secretName: payment-db
        defaultMode: 0440
```

`defaultMode` sets file permissions for mounted contents; check UID/GID and `fsGroup` if the application must read the file as a non-root user. Do not assume `readOnly: true` hides contents from processes in the same container. Any process with read permissions on the file can obtain the credentials.

Environment variables can also supply Secrets, though values can appear in child process environments, diagnostic dumps, or process inspection tools. Choose file mounts or environment variables based on application capabilities, threat model, and log management; no single approach fits every case.

## 6. Least Privilege in Workload Design

To systematically minimize permissions, follow these steps:

1. **List genuinely required operations:** Does the application need to call the Kubernetes API or only connect to Services? Does it need to read a ConfigMap, write status, or manage Pods?
2. **Separate workloads by responsibility:** APIs, workers, migration jobs, and controllers typically need different permissions. Never share one ServiceAccount when permission needs differ.
3. **Disable unneeded default credentials:** Set `automountServiceAccountToken: false` when Pods do not need API tokens.
4. **Choose the smallest scope:** Prefer Roles/RoleBindings in a single namespace; use ClusterRoles/ClusterRoleBindings only with explicit justification.
5. **Restrict resources and verbs:** Avoid wildcards; avoid Secret read permissions or Pod exec unless required.
6. **Use short-lived credentials with audiences:** Prefer projected tokens/workload identity over long-lived static keys.
7. **Limit where credentials appear:** Mount only into containers that need them, avoid logs, and keep them out of images.
8. **Test effective permissions:** Use `kubectl auth can-i` or audit logs to confirm both allowed and denied actions.
9. **Audit periodically:** Remove ServiceAccounts, RoleBindings, Secrets, and credentials no longer used by workloads.

## 7. Checking Permissions Before Deployment

### 7.1. Using `kubectl auth can-i`

Permissions of a ServiceAccount can be checked via impersonation:

```bash
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:payments:payment-api \
  -n payments

kubectl auth can-i list secrets \
  --as=system:serviceaccount:payments:payment-api \
  -n payments

kubectl auth can-i create deployments \
  --as=system:serviceaccount:payments:payment-api \
  -n payments
```

The first command returns `yes` if the example Role has been bound. The next two should return `no` if the ServiceAccount has no other bindings granting those permissions. Anyone running `kubectl auth can-i --as` needs permission to impersonate the target subject; otherwise, ask an administrator with appropriate permissions to perform the check.

You can check a Pod's active identity by inspecting `serviceAccountName` in the Pod spec. Avoid printing tokens to the terminal for verification; use authorization APIs rather than reading bearer token contents.

### 7.2. Auditing RoleBindings and ClusterRoleBindings

```bash
kubectl get serviceaccounts -n payments
kubectl get roles,rolebindings -n payments
kubectl get clusterroles,clusterrolebindings
kubectl describe role read-payment-settings -n payments
kubectl describe rolebinding payment-api-read-settings -n payments
```

When investigating a ServiceAccount, locate all RoleBindings in the namespace and ClusterRoleBindings whose subjects reference that SA. Reading only a Role while overlooking other bindings can lead to false conclusions about effective permissions.

### 7.3. Inspecting Pod and Container Permissions

```bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

Inspect `serviceAccountName`, `automountServiceAccountToken`, projected token volumes, Secret volumes, `env`/`envFrom`, and which containers receive mounted credentials. Do not share outputs if they might expose Secrets or sensitive details.

## 8. Common Failure Scenarios

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Application receives `401 Unauthorized` calling Kubernetes API | Token not mounted, expired, wrong audience, or unverified token | Check ServiceAccount, projected token, audience, and how the client reloads tokens |
| Application receives `403 Forbidden` | Identity authenticated, but RBAC denies the operation | Check Role/ClusterRole, bindings, namespace, `apiGroup`, resource, and verb |
| Pod has no token at default path | `automountServiceAccountToken: false` set on Pod or ServiceAccount | If API access is genuinely needed, provision an explicit projected token with bounded audience and permissions |
| Pod has broader permissions than expected | Shared ServiceAccount or another ClusterRoleBinding grants permissions | Audit all bindings and separate ServiceAccounts per workload |
| Workload accesses unrelated Secrets | RBAC `get`/`list`/`watch` `secrets` too broad or Secret mounted into Pod | Narrow RBAC, remove unneeded mounts, and rotate exposed credentials |
| Cloud API returns access denied | Workload identity trust policy or cloud permissions incorrect | Check issuer, subject, audience, and target resource policy |
| Image pull fails before application reaches authentication | Missing, wrong, or unauthorized `imagePullSecrets` | Check pull secrets/credential provider and registry pull permissions |
| `kubectl auth can-i --as` denied | Tester lacks `impersonate` permission | Use an authorized administrative account to perform the check |

Distinguishing `401` and `403`: `401` usually indicates an authentication or credential issue; `403` usually indicates the identity was recognized but lacks permission for the action. Target systems may use different response conventions, so cross-check logs on the API server or target service.

## 9. Design Mistakes to Avoid

- **Using the `default` ServiceAccount for all applications.** Permissions across multiple workloads get tangled, making narrowing and auditing difficult.
- **Auto-mounting tokens into every Pod.** Tokens become unnecessary credentials for applications that never call the Kubernetes API.
- **Using ClusterRoleBindings for convenience.** A cluster-scoped binding can grant permissions far wider than the namespace the workload needs.
- **Granting `cluster-admin` to an application to fix one resource error.** Create a Role containing only the required resources and verbs.
- **Using wildcards in RBAC.** Permissions automatically expand when the API adds new resources or verbs.
- **Giving workloads read access to all Secrets.** A bug in one application can expose credentials for other services in the namespace.
- **Storing long-lived cloud keys in images or ConfigMaps.** Images and configs can be copied, cached, or committed to repositories.
- **Using the node role instead of workload identity.** A Pod can access broad node cloud permissions if the metadata endpoint is unprotected.
- **Failing to check effective permissions across all bindings.** One narrow Role does not remove broad permissions granted by another binding.
- **Treating `runAsNonRoot` as a substitute for RBAC.** Linux filesystem permissions and Kubernetes API permissions are two separate control layers.

## 10. Comprehensive Example: API and Worker with Distinct Permissions

A payment system has an API handling requests and a worker processing background jobs. The API only needs to read one ConfigMap for operational parameters; the worker needs to access a queue and database but does not need to call the Kubernetes API. It can be designed as follows:

| Component | ServiceAccount | Kubernetes API Token | Needed Permissions |
| --- | --- | --- | --- |
| Payment API | `payment-api` | Do not auto-mount if only reading ConfigMap via volume | No RBAC needed for ConfigMap if using volume mount |
| Payment worker | `payment-worker` | Disable automount if not calling Kubernetes API | No RBAC needed; queue/database credentials provisioned separately |
| Migration Job | `payment-migrator` | Grant only if job needs to read API resources | Database credentials with migration privileges for job runtime |
| Deployment controller/operator | Dedicated ServiceAccount | Token enabled | Only permissions managing resources within controller scope |

API and worker should never share one database admin account or ServiceAccount when their needs differ. If the worker only needs read/write access to one schema, database credentials should also be restricted to that schema and those operations. Kubernetes RBAC does not replace database privileges.

## 11. Credential Provisioning and Revocation Workflow

When a workload needs new credentials, clearly establish owner, purpose, scope, lifetime, and revocation method:

1. Identify the target system and minimum operations the workload needs to perform.
2. Select the right identity: ServiceAccount, workload identity, database user, or OAuth client.
3. Grant permissions in the target system at the smallest scope; avoid default administrative privileges.
4. Deliver credentials via projected tokens, Secret manager, or Secret mounts per design.
5. Verify the workload receives the right identity and can perform only permitted operations.
6. Record the owner and rotation/expiry process.
7. When the workload is retired or changes responsibility, revoke associated bindings and credentials.
8. Check audit logs to confirm old credentials are no longer in use.

When credentials leak, treat them as compromised: revoke or rotate, search for anomalous usage, inspect permission scope, and verify the workload is running on new credentials. Simply deleting a Secret from a manifest does not invalidate old credentials at the target system.

## 12. Hands-On Labs

### Lab 1: Disable Token Automounting

Create a lab Pod using a dedicated ServiceAccount with `automountServiceAccountToken: false`. Verify the Pod has no token at the default path. Attempt to call the Kubernetes API from inside the Pod and record the result.

Answer: Why can the Pod no longer use a client that auto-discovers the token? When should an explicit projected token be provisioned?

### Lab 2: Create a Restricted Role

Create a Role allowing only `get` on a specific ConfigMap in the lab namespace, then bind it to the Pod's ServiceAccount. Use `kubectl auth can-i` to verify ConfigMap read is allowed and Secret list is denied.

Answer: What is the difference between a Role and a ClusterRole? How does a RoleBinding constrain permission scope?

### Lab 3: Compare Shared vs. Dedicated ServiceAccounts

In a test namespace, create two workloads with different responsibilities. Initially share one ServiceAccount, then split into two SAs and two RoleBindings. Compare auditability and impact if one workload is compromised.

### Lab 4: Design Workload Identity

Diagram the flow from a Pod to an identity provider and cloud service. Specify issuer, subject, audience, cloud permission scope, and token/credential expiration times. Do not use real access keys in the lab.

## 13. Pre-Identity-Grant Checklist

- [ ] Does the workload genuinely need to call the Kubernetes API?
- [ ] If not, is `automountServiceAccountToken` disabled?
- [ ] Does each workload have its own ServiceAccount by function?
- [ ] Do tokens have an appropriate lifetime and audience?
- [ ] Does RBAC use Roles/RoleBindings within a namespace wherever possible?
- [ ] Are resources and verbs restricted; are there any wildcards or excess administrative permissions?
- [ ] Do any other bindings grant additional permissions to the same ServiceAccount?
- [ ] Does the workload have unnecessary Secret read access or mount credentials into unneeded containers?
- [ ] Does cloud access use workload identity instead of static keys where supported by the platform?
- [ ] Do database, queue, and SaaS credentials have dedicated scopes and rotation processes?
- [ ] Are `imagePullSecrets` separated from application runtime credentials?
- [ ] Is there a way to verify effective permissions and audit the identity's actions?
- [ ] Is there a revocation procedure when the workload is deleted or credentials leak?

Learners master this topic when they can determine which workloads need a ServiceAccount token, disable automatic mounting when unneeded, create Roles/RoleBindings at the smallest scope, and choose appropriate credentials for each target service. The goal is to limit impact when a workload suffers an incident while keeping identities and access permissions verifiable, rotatable, and cleanly revocable.
