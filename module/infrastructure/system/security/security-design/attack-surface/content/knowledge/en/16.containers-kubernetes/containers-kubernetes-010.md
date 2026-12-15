# ServiceAccount

In Kubernetes, a Pod often needs to call the Kubernetes API or access services outside the cluster. To identify which workload is making a request, Kubernetes provides a ServiceAccount (SA) as an identity for processes running inside a Pod. A ServiceAccount can be bound to in-cluster RBAC permissions or linked to a cloud identity so workloads can access external resources.

**ServiceAccount** is a namespaced identity object in Kubernetes representing a workload or process rather than a human user. A Pod can use a ServiceAccount to obtain tokens and authenticate to the Kubernetes API or external identity systems when proper federation is configured. A ServiceAccount's permissions come from `RoleBinding`/`ClusterRoleBinding`, resource policies, and integrated identity mechanisms.

ServiceAccounts are a critical part of the container and Kubernetes attack surface. A Pod using an over-privileged service account can become an access path to Secrets, other workloads, cluster resources, or cloud accounts. Anyone permitted to create Pods in a namespace may also be able to choose which ServiceAccount a Pod uses. Therefore, govern ServiceAccounts as privileged identities: identify owners, purposes, tokens, trust boundaries, RBAC bindings, cloud roles, lifecycles, and active usage.

## 1. ServiceAccounts in Kubernetes's identity model

Kubernetes distinguishes human or external client identities from workload identities. User identities are typically authenticated via certificates, OIDC, or integrated identity mechanisms. A ServiceAccount is a Kubernetes object stored in the API server and typically used by Pods, controllers, or automation.

A ServiceAccount is identified by its namespace and name. For example, a ServiceAccount named `invoice-worker` in namespace `billing` has a username of the form:

~~~text
system:serviceaccount:billing:invoice-worker
~~~

Kubernetes also provides system groups related to ServiceAccounts, such as groups covering all service accounts or all service accounts in a namespace. Never grant broad permissions to these groups without a verified requirement.

### 1.1. ServiceAccounts vs. Users

| Attribute | User identity | ServiceAccount |
|---|---|---|
| Represents | Human user or external client | Workload or process |
| Scope | Often managed by an external identity provider | Object in the Kubernetes API |
| Lifecycle | Tied to personnel, organization, or client | Tied to applications, Pods, and namespaces |
| Credential | Certificate, OIDC token, or other mechanism | Token issued for the ServiceAccount |
| Permissions | Typically assigned via RBAC or identity provider | Typically assigned via `RoleBinding`/`ClusterRoleBinding` |
| Owner | User or client management team | Workload-owning team |

Never use shared ServiceAccounts for interactive operator logins. Administrators should use individual identities with MFA and auditing; workloads should have dedicated ServiceAccounts so permissions and actions remain traceable.

### 1.2. ServiceAccounts do not automatically carry admin privileges

Creating a ServiceAccount does not automatically grant cluster access. Permissions derive from bindings, policies, and applicable conditions. A newly created ServiceAccount normally lacks permission to read arbitrary resources unless explicitly granted.

However, default configurations, system group bindings, admission policies, or permissions granted via workload identity can make effective scope wider than expected. Always inspect effective permissions rather than looking solely at the ServiceAccount YAML.

## 2. ServiceAccount lifecycle in a Pod

A Pod declares its ServiceAccount via `serviceAccountName`. If unspecified, Kubernetes typically uses the ServiceAccount named `default` in the Pod's namespace.

~~~mermaid
flowchart LR
  workload["Deployment / Job / Pod spec"] --> sa["ServiceAccount in namespace"]
  sa --> token["Projected service account token"]
  token --> pod["Container in Pod"]
  pod --> api["Kubernetes API server"]
  api --> authn["Authentication"]
  authn --> authz["Authorization / RBAC"]
  authz --> resource["Kubernetes resource"]
  pod --> cloud["Cloud identity federation"]
  cloud --> cloudapi["Cloud API / managed service"]
~~~

This flow shows that a ServiceAccount can serve two distinct privilege domains: Kubernetes API access and cloud service access. Holding a valid token does not automatically grant access; the API server or cloud identity provider still validates the token and evaluates policies.

### 2.1. ServiceAccount attached to a Pod

When a Pod is created, Kubernetes resolves the ServiceAccount in the same namespace. Kubelet and related components may supply a token per cluster configuration. The Pod can use that token to call the API server.

Points to review:

- Does the Pod explicitly declare a ServiceAccount?
- Does the ServiceAccount have the proper owner and namespace?
- Does it need to call the Kubernetes API?
- Is a token mounted into the container?
- Which containers actually need the token?
- Can the Pod access cloud identities or metadata endpoints?
- Which Deployments, Jobs, CronJobs, and controllers can create Pods with that ServiceAccount?

### 2.2. The default ServiceAccount

Every namespace has a ServiceAccount named `default`. Pods without an explicit `serviceAccountName` are typically assigned this ServiceAccount. If an application does not need to call the Kubernetes API, disable automatic token mounting and consider using a dedicated minimal-privilege ServiceAccount.

Never grant special permissions to the `default` ServiceAccount merely to make one workload run. Doing so grants those same permissions to every Pod in the namespace that omits an explicit service account.

### 2.3. One ServiceAccount per workload

Separating ServiceAccounts by application, task, environment, and trust boundary limits blast radius. For example, an upload API, a parser worker, and an approval service should not share one ServiceAccount if their permissions differ.

If one workload is compromised, an attacker obtains only that workload identity's permissions provided other boundaries hold. Sharing ServiceAccounts increases lateral movement capability and makes auditing harder when identifying which component took an action.

## 3. ServiceAccount tokens

A token is the credential a workload uses to prove its identity. Kubernetes supports token issuance via the `TokenRequest` API and projected volumes. Token management has evolved across Kubernetes versions; verify the behavior of your live cluster rather than assuming every cluster uses the same token type.

### 3.1. Bound service account tokens

Bound service account tokens typically have these properties:

- Time-limited and automatically refreshed by a supported mechanism.
- Can be bound to a specific Pod or object.
- Include an `audience` to restrict which recipients accept the token.
- Include an `issuer` identifying the issuing source.
- Include a `subject` representing the ServiceAccount.
- Invalidated when the bound object is deleted or the token expires, per version and verifier semantics.

Short-lived tokens shrink the window of abuse if a credential leaks. However, if an attacker controls a Pod or running process, they can still use the token while valid or obtain refreshed tokens if permitted by the workload.

### 3.2. Projected volumes

Kubernetes can inject tokens into Pods via projected volumes. Tokens are issued with an appropriate audience and lifetime, then refreshed by kubelet per cluster mechanisms. Applications should read tokens from the mounted path and handle token updates over time.

Never copy tokens into images, ConfigMaps, logs, source repositories, or broadly shared files. Never assume a token remains static for the Pod's entire lifetime.

### 3.3. Legacy Secret-based tokens

Older clusters or compatibility setups may have ServiceAccount tokens stored in Kubernetes Secrets. Long-lived Secret-based tokens carry higher risk than short-lived bound tokens because credentials persist long-term and copies are harder to track.

Inventory legacy tokens, identify consumers, migrate workloads to `TokenRequest`/projected tokens where possible, and revoke old tokens by procedure. Newer Kubernetes versions changed automatic Secret token creation; verify actual cluster version and configuration.

### 3.4. Audience

`audience` restricts which systems are allowed to accept a token. A token intended for the Kubernetes API should not be accepted as a cloud token unless the cloud identity provider is misconfigured without verifying a dedicated audience.

When using federation:

- Set the exact `audience` required by the receiving provider.
- Allow only the required `audience` in trust policies.
- Reject tokens with overly broad audiences.
- Verify `issuer` and `subject` alongside `audience`.
- Never forward tokens to other services without clearly established semantics.

### 3.5. Protecting tokens inside containers

- Mount tokens only into containers that need to call the API.
- Use read-only mounts where appropriate.
- Never log tokens or include them in exception messages.
- Restrict filesystem read permissions and process inspection.
- Prevent sidecars or helper containers from accessing tokens unnecessarily.
- Restrict `exec`/debugging into sensitive Pods.
- Never reuse a token as a credential outside its defined audience.

## 4. AutomountServiceAccountToken

Kubernetes can automatically mount a ServiceAccount token into Pods. This is convenient, but can place unnecessary credentials into every container.

### 4.1. Disabling automount when unneeded

If an application does not call the Kubernetes API and does not need a ServiceAccount token, disable automounting on the Pod or ServiceAccount per platform capabilities.

Pod example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-renderer
  namespace: reporting
spec:
  automountServiceAccountToken: false
  containers:
    - name: renderer
      image: registry.example.internal/report/renderer@sha256:EXAMPLE_DIGEST
~~~

ServiceAccount example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-renderer
  namespace: reporting
automountServiceAccountToken: false
~~~

Examples use digest placeholders. Pod-level settings can override settings inherited from the ServiceAccount per API rules; verify manifests after admission and controller processing.

### 4.2. Enabling tokens only for required containers

In multi-container Pods, not every container needs Kubernetes API access. Use projected volumes and selective `volumeMounts` to supply the token only to the container that needs it, rather than auto-mounting into all containers.

### 4.3. Testing automount

Inspect the Pod spec post-admission, mount paths inside each container, and token readability. Do not rely solely on source YAML because mutating webhooks or controllers can alter the Pod spec.

## 5. RBAC for ServiceAccounts

RBAC (Role-Based Access Control) determines which identity may perform which action on which resource. ServiceAccounts typically receive permissions through `RoleBinding` or `ClusterRoleBinding`.

### 5.1. Role and ClusterRole

- `Role` defines permissions within a single namespace.
- `ClusterRole` can define cluster-wide permissions or permissions bindable within a namespace.
- `RoleBinding` binds a `Role` or `ClusterRole` to subjects within a specific namespace.
- `ClusterRoleBinding` binds a `ClusterRole` to subjects cluster-wide.

Prefer `Role` and `RoleBinding` when a workload only needs resources inside its namespace. `ClusterRoleBinding` has broad scope and requires careful review.

### 5.2. Example: ConfigMap read permission in a namespace

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: billing
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
~~~

Binding for the ServiceAccount:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: invoice-worker-config-reader
  namespace: billing
subjects:
  - kind: ServiceAccount
    name: invoice-worker
    namespace: billing
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
~~~

This example grants ConfigMap read rights only in namespace `billing`. If a workload needs just one ConfigMap, consider narrower scoping and test actual reachability. RBAC does not always restrict to a single object as expected when `list`/`watch` are granted; understand resource and API semantics.

### 5.3. Verbs requiring close attention

Common verbs include `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, and `deletecollection`. Sensitive permissions that can open escalation paths include:

- `create` on `pods` or workload controllers.
- `create` on `serviceaccounts/token`.
- `get`/`list` on `secrets`.
- `create` or `patch` on `rolebindings` and `clusterrolebindings`.
- `update`/`patch` on `roles` and `clusterroles`.
- `impersonate` on `users`, `groups`, or `serviceaccounts`.
- `bind` or `escalate` in RBAC.
- Updating admission configurations or webhook resources.
- Accessing `nodes`, `pods/exec`, `pods/attach`, or `pods/portforward`.

Never judge permissions by Role name alone. Inspect all rules, aggregation, bindings, system groups, and inherited permissions.

### 5.4. Avoiding wildcards

Permissions such as `apiGroups: ["*"]`, `resources: ["*"]`, or `verbs: ["*"]` create massive scope. If genuinely needed, require justification, owner, expiration, and compensating controls. Avoid granting cluster-admin rights to business applications.

### 5.5. Do not grant permissions to all ServiceAccounts

System groups such as `system:serviceaccounts` or `system:serviceaccounts:<namespace>` encompass many ServiceAccounts. Binding broad permissions to these groups causes newly created identities in the namespace or cluster to inherit unintended privileges.

Bind permissions directly to specific ServiceAccounts whenever possible. If group bindings are needed, document exact members, purpose, and impact when new workloads are added to the namespace.

## 6. Privilege escalation paths via ServiceAccounts

A ServiceAccount may lack dangerous direct permissions, yet a principal may control a workload running with that ServiceAccount. Therefore, analyze who can create, modify, `exec` into, or alter Pods.

### 6.1. Pod creation permissions

A principal permitted to create Pods or controllers in a namespace can specify which ServiceAccount a Pod uses. If the namespace contains a privileged ServiceAccount, workload creation becomes a path to run code under that identity.

Controls:

- Restrict who can create or modify Pods, Deployments, Jobs, CronJobs, and StatefulSets.
- Use admission policies to restrict which ServiceAccounts workloads may use.
- Do not place privileged workloads in namespaces where many teams can create Pods.
- Separate namespaces by trust boundary and owner.
- Review permissions to patch workload templates.

### 6.2. Permission to mint tokens on behalf of a ServiceAccount

Permission to call the `TokenRequest` subresource `serviceaccounts/token` allows principals to request tokens for a ServiceAccount. If a principal can mint tokens for a privileged service account, they can use those tokens to access the API within granted scope.

Do not grant `create` on `serviceaccounts/token` broadly. Restrict principals, audiences, and lifetimes; audit token requests; monitor where tokens are used.

### 6.3. Secret read permissions

`get`/`list` on Secrets can expose application credentials, legacy tokens, or sensitive configuration data. `list` is particularly broad because it can enumerate multiple Secrets in granted scope.

Do not grant read access to all Secrets merely so a workload can fetch one configuration value. Prefer mounting specific Secrets or using an external secret provider with dedicated identities. Remember a Pod can read mounted Secrets even if its ServiceAccount cannot read Secrets via the Kubernetes API; check both Pod spec and RBAC.

### 6.4. Exec and debug permissions

`pods/exec` or `attach` on containers can let users run commands inside the workload and read tokens, secrets, or data accessible to the process. Debugging rights must be treated as workload access rights, not merely support operations.

Restrict `exec` by namespace and workload; audit sessions; govern ephemeral containers; do not allow untrusted users to debug high-privilege Pods.

### 6.5. RBAC modification permissions

Principals able to modify Roles, ClusterRoles, or bindings might try to grant permissions to themselves or another identity. Special verbs `bind`, `escalate`, and `impersonate` require strict governance under Kubernetes RBAC semantics.

Separate IAM/RBAC administration from application deployment. Standard pipelines should not have permission to alter `ClusterRoleBinding` or create privileged principals.

### 6.6. Sample attack path

~~~mermaid
flowchart TD
  user["Principal with workload creation rights"] --> pod["Creates Pod in namespace"]
  pod --> sa["Selects privileged ServiceAccount"]
  sa --> token["Pod receives token"]
  token --> api["Calls Kubernetes API"]
  api --> secrets["Reads Secrets or modifies resources"]
  secrets --> lateral["Accesses other workloads/data"]
~~~

This path exists only if live policy permits each step. Testing should pinpoint exact bindings and admission rules blocking unintended ServiceAccount usage and preserve evidence.

## 7. Namespaces and trust boundaries

ServiceAccounts are namespaced. Namespaces commonly separate applications, environments, or owner groups, yet namespaces are not complete security boundaries by themselves.

### 7.1. Separating namespaces by trust level

Do not co-locate production workloads, untrusted build tools, and test applications in the same namespace if their privileges or data differ.

Consider separating by:

- Development, staging, and production environments.
- Teams or business domains.
- Workloads accessing sensitive data.
- Jobs executing user-supplied code.
- Administrative tools and automation.
- Trust level of image sources or pipelines.

### 7.2. Namespaces do not replace network isolation

Namespaces partition objects and RBAC scopes, yet Pods can still communicate over the network unless restricted by CNI and `NetworkPolicy`. Combine RBAC, `NetworkPolicy`, Pod Security, admission, and node isolation per threat model.

### 7.3. Namespace owners and ServiceAccount creation rights

Permission to create ServiceAccounts can affect the trust model, particularly when cloud federation allows a ServiceAccount with a specific name/namespace to assume a cloud role. Someone permitted to create or alter workloads in the namespace could try to leverage linked identities.

Restrict creating, modifying, and deleting ServiceAccounts; protect annotations used for federation; audit changes; do not treat ServiceAccount names as strong boundaries if principals can alter workloads or related objects.

## 8. Workload identity with cloud providers

Kubernetes ServiceAccounts can be linked to cloud identities so Pods access off-cluster resources without storing long-lived access keys in images or Secrets.

### 8.1. General principles

A typical workload identity flow:

1. Kubernetes issues a token for the ServiceAccount.
2. The token carries a defined `issuer`, `subject`, and `audience`.
3. The cloud identity provider trusts the cluster's issuer.
4. The trust policy restricts `subject` to a specific ServiceAccount and namespace.
5. The workload exchanges the token for temporary cloud credentials.
6. Cloud IAM policies restrict actions and resources accessible to the workload.

Protect both the Kubernetes and cloud sides. If an attacker can launch a Pod with a linked ServiceAccount, they can assume the cloud identity even without direct cloud IAM permissions.

### 8.2. AWS EKS

Amazon EKS supports IAM Roles for Service Accounts (IRSA) via the cluster's OIDC provider. A ServiceAccount can be linked to an IAM role; Pods use the web identity token to obtain temporary credentials from STS.

Review:

- Cluster OIDC issuer and provider trust.
- `subject` condition matching exact namespace and ServiceAccount.
- `audience` matching STS configuration.
- Governance over role-linking annotations.
- Least-privilege IAM role permissions.
- Whether Pods can unintentionally access the node instance profile.
- IMDS protections and node credential access controls.

### 8.3. Google Kubernetes Engine

GKE supports Workload Identity Federation for GKE, letting workloads link Kubernetes ServiceAccounts to Google Cloud IAM principals or service accounts as configured. Inspect workload identity pools, providers, subject mappings, IAM bindings, and impersonation rights.

Review:

- Cluster and workload identity pool matching environment.
- Exact namespace and Kubernetes ServiceAccount mapping.
- `principalSet` or member bindings not overly broad.
- Cloud IAM roles granting only needed permissions.
- Workloads unable to assume another workload's identity.
- Auditing of annotation or binding changes.

### 8.4. Azure Kubernetes Service

AKS can use Microsoft Entra Workload ID to federate tokens from Kubernetes ServiceAccounts with managed identities or Entra applications. Restrict federated identity credentials by `issuer`, `subject`, and `audience`.

Review:

- Cluster OIDC issuer.
- Federated credential `subject` matching exact namespace and ServiceAccount.
- Properly configured `audience`.
- Azure role assignments scoped minimally.
- Controlled ServiceAccount annotations and Pod labels.
- Workloads unable to use another managed identity.

### 8.5. Do not share cloud identities

Create dedicated cloud identities per workload and task. A single ServiceAccount should not hold rights to read customer data, deploy clusters, and modify IAM simultaneously. Separating identities narrows impact if one app is compromised.

## 9. Admission policies and Pod security

RBAC controls who can invoke API actions, while admission control validates objects prior to persistence. This is a key layer preventing workloads from using inappropriate ServiceAccounts.

### 9.1. Policies for ServiceAccounts

Rules can require:

- Workloads explicitly declare a specific ServiceAccount.
- Only approved workloads may use privileged ServiceAccounts.
- Production workloads do not use the `default` ServiceAccount.
- Tokens are not auto-mounted unless needed.
- Federated ServiceAccounts have allowlisted owners and annotations.
- Pods do not run with out-of-policy host namespaces or `hostPath`.
- Sensitive workloads run non-root with appropriate security contexts.

### 9.2. Pod Security Standards

Pod Security Standards provide profiles such as `privileged`, `baseline`, and `restricted`. The `restricted` profile limits runtime privileges such as privileged mode, host namespaces, or unnecessary capabilities.

Pod Security does not replace RBAC. A non-root Pod can still hold a ServiceAccount permitted to read Secrets or alter resources. Assess both Pod configuration and identity permissions.

### 9.3. Admission controllers and policy engines

Kubernetes can use validating/mutating admission webhooks or policy engines to inspect workloads. Version-control, test, and cautiously roll out policies to avoid blocking legitimate workloads or permitting overly broad exceptions.

Document which policies govern:

- Used ServiceAccount.
- Token automounting.
- Image registry and digest.
- Privileged mode, capabilities, and `hostPath`.
- Namespace and workload labels.
- Cloud identity federation annotations.
- Resource requests/limits and security context.

## 10. Secrets and ServiceAccounts

ServiceAccount tokens and application secrets are distinct credential types. Never substitute one mechanism for the other.

### 10.1. Secrets do not automatically confer RBAC rights

A Pod can mount a Secret declared in its Pod spec if Pod creation permissions and policies allow. A workload lacking RBAC `get Secret` rights via the API does not mean it cannot read mounted Secrets.

Review:

- Who can create Pods referencing Secrets?
- Are Secrets mounted only into required containers?
- Are Secrets injected via environment variables where they could leak in debugging?
- Are external secret stores or CSI drivers used?
- Are API-level Secret read permissions present?
- Are Secrets encrypted at rest and audited?

### 10.2. Never store tokens in images

Never `COPY` tokens, kubeconfigs, or credentials into images. Images are distributed via registries and outlive Pods; tokens in images are exposed to everyone with pull permission.

### 10.3. Rotation and revocation

Credentials need lifecycles, expirations, and revocation workflows. For projected tokens, let kubelet and clients handle refreshes via supported mechanisms; applications must not cache tokens indefinitely. For temporary cloud credentials, use secure refresh flows and narrow permissions.

When token exposure is suspected, identify `issuer`, `audience`, ServiceAccount, Pod, and reachable resources; then revoke or invalidate credentials per cluster/provider capabilities, delete compromised workloads, and inspect audit logs.

## 11. Administrative permissions and sensitive operations

The following operations can alter identities or effective privileges:

- Creating, modifying, or deleting ServiceAccounts.
- Changing annotations or labels used in workload identity.
- Minting tokens via the `TokenRequest` API.
- Creating or modifying `Role`, `ClusterRole`, and bindings.
- Creating Pods/Deployments/Jobs with a specific ServiceAccount.
- `exec` or `attach` into Pods.
- Reading Secrets or editing Pod specs.
- Modifying admission webhooks or policies.
- Changing OIDC issuers, cloud federation, or IAM bindings.

Separate identity administration rights from workload deployment rights. Privileged changes require approvals, audits, and rollback plans. Never allow applications to edit policies or create new high-privilege ServiceAccounts.

## 12. ServiceAccount inventory

Inventory must link ServiceAccounts to Pods, owners, RBAC, and cloud identities. Keeping just a list of SA names fails to show where an identity is used or which resources it can reach.

### 12.1. Recommended fields

| Field | Purpose |
|---|---|
| Cluster | Cluster hosting the ServiceAccount |
| Namespace | Owning namespace |
| Name | ServiceAccount name |
| UID | Current object identifier |
| Owner | Responsible team or service |
| Purpose | Workload mission |
| Workloads | Consuming Pods, Deployments, Jobs, CronJobs |
| Automount | Automatic token mount status |
| Token type | Projected/bound or legacy Secret |
| Audience/issuer | Token recipient and issuing source |
| RBAC bindings | `RoleBinding`/`ClusterRoleBinding` |
| Effective permissions | Effective actions, resources, and scope |
| Cloud identity | Linked IAM role, managed identity, or principal |
| Secret access | Secrets mounted or read via API |
| Namespace trust | Workload grouping and trust level |
| Last used | Most recent activity if telemetry exists |
| Last reviewed | Review date |
| Status | Active, deprecated, or unused |

Never store tokens or private keys in the inventory. Store references, UIDs, and metadata needed for traceability.

### 12.2. Inventory example

~~~yaml
service_account:
  cluster: prod-cluster-a
  namespace: billing
  name: invoice-worker
  owner: billing-platform
  purpose: parse-approved-invoice
  automount_service_account_token: false
  token:
    type: projected
    audience: cloud-workload-identity
  rbac:
    bindings:
      - role: invoice-config-reader
        scope: namespace
  cloud_identity:
    provider: workload-federation
    principal: invoice-worker-prod
    permissions:
      - object.read: billing-quarantine/job-scoped
      - object.write: billing-results/job-scoped
  status: active
~~~

Values are illustrative only. Live inventory must be reconciled against the API server, cloud IAM, and running workloads.

## 13. Auditing and monitoring ServiceAccounts

Kubernetes API server and cloud provider audit logs track identity usage, token issuance, RBAC modifications, and resource access.

### 13.1. Events to log

- ServiceAccount creation, modification, and deletion.
- `TokenRequest` or token issuance requests.
- `Role`, `ClusterRole`, and binding creation/modification.
- Creating or modifying Pods with `serviceAccountName`.
- Changing `automountServiceAccountToken`.
- Reading Secrets or creating Pods referencing Secrets.
- `exec`/`attach` into Pods.
- Changing annotations used for workload identity.
- Cloud token exchanges, role assumptions, or managed identity usage.
- Accessing cloud resources using workload principals.

### 13.2. Useful context

- Authenticated username and groups.
- Namespace, ServiceAccount name, and UID.
- Pod UID, owner workload, and node.
- API verb, resource, subresource, and response code.
- Source IP and user agent per policy.
- `audience` and `issuer` where safely loggable.
- Cloud principal, role/session, and target resource.
- Correlation ID, deployment revision, or ticket.

Never log raw tokens or secrets. Audit logs require access controls, retention, and protection against unauthorized modification or deletion.

### 13.3. Anomaly signals

- New Pod using a privileged ServiceAccount.
- ServiceAccount attached to a workload from an unusual namespace or owner.
- Spike in `TokenRequest` calls.
- Workload accessing resources outside baseline.
- New `RoleBinding` granting `secrets`, `pods/exec`, or RBAC administration.
- ServiceAccount token used from an unexpected address or workload.
- Changes to federation annotations or trust conditions.
- Ownerless ServiceAccount still actively used.
- Pod mounting a token despite not needing API access.

Correlate Kubernetes audits, cloud audits, network flows, and runtime telemetry to distinguish legitimate deployments from identity hijacking.

## 14. Secure ServiceAccount design workflow

### Step 1: Identify workloads and identity needs

Determine which workloads need to call the Kubernetes API or cloud APIs. If unnecessary, disable token automounting. Do not rely on ServiceAccounts simply because every Pod gets a default one.

### Step 2: Create dedicated identities

Create ServiceAccounts per workload, namespace, and environment. Assign meaningful names, owners, and purposes. Never use `default` for privileged workloads.

### Step 3: Choose tokens and audiences

Prefer short-lived bound/projected tokens. Set audiences matching the target API or federation provider. Avoid long-lived legacy tokens unless compatibility dictates.

### Step 4: Grant minimal RBAC

Use namespace-scoped `Role`/`RoleBinding` when sufficient. Use `ClusterRole`/`ClusterRoleBinding` only when cluster scope is required. Review sensitive verbs, wildcards, and group bindings.

### Step 5: Link cloud identities if needed

Bind `issuer`, `subject`, namespace, ServiceAccount, and `audience`. Grant cloud permissions scoped to exact resources and actions.

### Step 6: Protect Pod specs and namespaces

Restrict who can create workloads using that ServiceAccount. Apply appropriate admission policies, Pod Security, and `NetworkPolicy`. Never let multi-trust namespaces share privileged roles.

### Step 7: Test

Verify token mounts, RBAC allow/deny, cloud federation, Pod creation permissions, token minting, and escalation paths. Test both legitimate workloads and unauthorized principals.

### Step 8: Monitor and review

Log audits, track usage, review permissions, and remove obsolete identities. When a workload changes owners or is decommissioned, revoke corresponding bindings and cloud trust.

## 15. ServiceAccount security testing

Test only approved clusters, namespaces, and workloads. Use test ServiceAccounts and separate namespaces; never try extracting tokens or escalating in production out of scope.

### 15.1. Testing matrix

| Item | Scenario | Expected result |
|---|---|---|
| Default SA | Pod omits ServiceAccount | Receives no out-of-policy sensitive permissions |
| Automount | Workload needs no API token | Token is not mounted |
| Token audience | Token carries wrong audience | API/provider rejects |
| Token expiry | Expired token | Rejected |
| Namespace | Pod uses ServiceAccount from another namespace | API validation rejects |
| RBAC allow | SA invokes required business action | Permitted |
| RBAC deny | SA attempts out-of-duty action | Denied |
| Secret access | SA does not need Secret reads | API access denied |
| Pod creation | Unauthorized principal creates privileged workload | Blocked |
| TokenRequest | Unauthorized principal mints token for another SA | Blocked |
| RBAC escalation | Principal edits privileged binding or role | Blocked and audited |
| Impersonation | Principal impersonates another SA | Denied |
| Exec/attach | User lacks Pod access rights | Denied |
| Cloud federation | Mismatched `subject`/`issuer`/`audience` | Receives no cloud credential |
| Cloud scope | Workload accesses out-of-allowlist resource | Cloud IAM denies |
| Admission | Pod uses unapproved SA | Admission denies |
| Audit | SA issues requests or policy changes | Traceable events exist |
| Decommission | Unused SA | Bindings and trust revoked |

### 15.2. Checking effective permissions

In authorized environments, Kubernetes tools like `kubectl auth can-i` with impersonation can supplement reading `RoleBinding`, `ClusterRoleBinding`, and policies. Understand that a `can-i` answer does not replace evaluating admission rules, resource policies, or cloud identities.

Example permission checks in a test environment:

~~~bash
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:billing:invoice-worker \
  --namespace=billing

kubectl auth can-i list secrets \
  --as=system:serviceaccount:billing:invoice-worker \
  --namespace=billing
~~~

Impersonation requires appropriate privileges and should be run only by authorized testers. Expected results allow ConfigMap reads if needed while denying Secret listing if the workload has no need.

### 15.3. Testing attack paths

Trace paths from principals permitted to create Pods to sensitive ServiceAccounts. Inspect steps: creating workloads, picking SA, mounting tokens, calling API, reading Secrets, or obtaining cloud credentials. Identify specific guardrails blocking each edge and retain evidence.

## 16. Handling ServiceAccount abuse incidents

When unauthorized token or ServiceAccount usage is detected:

1. Identify cluster, namespace, ServiceAccount, UID, and involved Pods.
2. Determine token type, `issuer`, `audience`, and issuance time if available.
3. Search audit logs for `TokenRequest`, Pod creations, `exec`, Secret access, and RBAC changes.
4. Determine effective Kubernetes and cloud permissions of the identity.
5. Isolate the workload or namespace per procedure.
6. Revoke cloud trust or temporary credentials per provider capabilities.
7. Delete or replace compromised Pods; handle tokens and bindings per cluster mechanisms.
8. Inspect which resources were read, altered, or deleted.
9. Identify which principals could recreate Pods or mint tokens.
10. Restore RBAC and trust policies from verified configurations.
11. Preserve audit logs, manifests, image digests, and runtime evidence.
12. Update inventory, owners, and preventive controls.

Never merely delete a compromised Pod and consider the incident closed. Identify the privilege source that allowed creating the Pod, accessing the token, or altering bindings.

## 17. Common mistakes

- **Using the default ServiceAccount for everything:** permissions accumulate and become hard to control.
- **Auto-mounting tokens in every Pod:** generates unnecessary credentials.
- **Granting broad ClusterRoles to applications:** workloads can impact multiple namespaces or cluster resources.
- **Granting Secret list/get:** can expose credentials of numerous workloads.
- **Allowing arbitrary Pod creation in sensitive namespaces:** principals can choose privileged ServiceAccounts.
- **Allowing token minting on behalf of other SAs:** opens paths to steal workload identities.
- **Using long-lived legacy tokens:** widens abuse windows and complicates revocation.
- **Omitting audience restrictions:** tokens may be accepted outside intended purposes.
- **Sharing a ServiceAccount across multiple applications:** expands blast radius and hinders auditing.
- **Checking only RBAC:** overlooks Secret reads via volumes, `exec`, and cloud federation.
- **Treating namespaces as absolute boundaries:** ignores networking, nodes, admission, and admin rights.
- **Failing to protect federation annotations:** workloads could be linked to unintended cloud identities.
- **Failing to review stale bindings:** ownerless ServiceAccounts retain privileges.

## 18. Design and operations checklist

Before deploying workloads on Kubernetes, verify:

- [ ] Every workload has an explicit ServiceAccount owner and purpose.
- [ ] Workloads not needing the Kubernetes API disable token automounting.
- [ ] `default` ServiceAccount is not used for sensitive workloads.
- [ ] Tokens use projected/bound mechanisms with appropriate lifetimes.
- [ ] `audience` and `issuer` match receiving APIs/providers.
- [ ] Tokens never appear in images, source, logs, or artifacts.
- [ ] ServiceAccounts are separated by workload, namespace, and environment.
- [ ] RBAC grants only required actions/resources.
- [ ] `RoleBinding` is preferred over `ClusterRoleBinding` when sufficient.
- [ ] No wildcards or overly broad group bindings outside policy.
- [ ] `secrets`, `pods/exec`, `serviceaccounts/token`, `bind`, `escalate`, and `impersonate` are reviewed.
- [ ] Pod and controller creation/modification permissions are controlled.
- [ ] Admission policies restrict which ServiceAccounts may be used.
- [ ] Pod Security and `NetworkPolicy` are applied per threat model.
- [ ] Cloud federation binds `issuer`, `subject`, `audience`, and permission scope.
- [ ] Metadata services and node identities are inaccessible to untrusted workloads.
- [ ] Kubernetes and cloud audit logs are centralized and protected.
- [ ] Inventory links SAs to Pods, RBAC, cloud identities, and owners.
- [ ] Rotation, revocation, and decommissioning workflows exist.
- [ ] Allow/deny and attack-path testing is performed within approved scope.

## 19. Practical example: ServiceAccount for an invoice worker

Suppose a Kubernetes platform has an invoice API receiving documents and a worker processing invoices. The worker only needs to read an input object, write results, and post status via a queue. It needs no cluster administration rights.

### 19.1. Create a dedicated ServiceAccount

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-worker
  namespace: billing
automountServiceAccountToken: false
~~~

If the worker needs to call cloud APIs via workload identity, configure a projected token with the `audience` required by the cloud provider. Do not auto-enable Kubernetes API tokens if the worker does not call the API server.

### 19.2. Grant minimal RBAC

If the worker needs to read one configuration ConfigMap, grant a dedicated `Role` and `RoleBinding` in the namespace. Do not grant namespace-wide Secret reads, Deployment edits, or `RoleBinding` creation.

### 19.3. Link cloud identity

The trust policy accepts only the `subject` corresponding to ServiceAccount `invoice-worker` in namespace `billing` and the configured `audience`. Cloud permissions allow only reading job-scoped quarantine objects and writing result objects.

### 19.4. Restrict who can use the identity

- Only approved pipelines or deployment groups can edit workload templates.
- Admission policies permit only the identified `invoice-worker` workload to use this ServiceAccount.
- Regular users lack permission to create arbitrary Pods in namespace `billing`.
- Other workloads cannot alter annotations or federation mappings.
- Tokens are mounted only into worker containers that need them.

### 19.5. Testing

- Pods without Kubernetes API needs do not get auto-mounted tokens.
- Principals outside the pipeline cannot create Pods using `invoice-worker`.
- ServiceAccount cannot read Secrets or alter RBAC.
- Tokens with wrong audiences receive no cloud credentials.
- Cloud role cannot read out-of-scope buckets or tenants.
- Audit logs correlate requests with ServiceAccount, Pod, and cloud principal.
- When the worker is decommissioned, bindings and federation trust are revoked.

This example shows that securing ServiceAccounts requires coordinating Kubernetes RBAC, Pod creation policies, token management, and cloud IAM. Limiting privileges in just one layer is insufficient if another layer still allows workloads to assume privileged identities.

## 20. Self-check

1. How does a ServiceAccount differ from a user identity?
2. Why should `automountServiceAccountToken` be disabled for workloads not calling the Kubernetes API?
3. What advantages do projected/bound tokens have over long-lived Secret tokens?
4. How does `audience` limit where a token can be used?
5. How can Pod creation permissions lead to using a privileged ServiceAccount?
6. Why must `create` permissions on `serviceaccounts/token` be tightly controlled?
7. Is a namespace a complete security boundary? Why or why not?
8. Which attributes should workload identity federation bind?
9. Which privilege paths must be inspected beyond direct RBAC?

A ServiceAccount is a workload's identity in Kubernetes and often the bridge to cluster or cloud permissions. Secure design creates dedicated identities, restricts tokens, uses proper audiences, disables unnecessary automounts, grants least-privilege RBAC, and controls who can launch workloads using that identity. Combined with admission policies, namespace isolation, cloud federation, auditing, and inventory, organizations reduce token abuse and prevent a workload from escalating to sensitive resources.
