# Distinguishing Cluster-Admin Permissions from Assigned Namespace Scope

Assigning a team the `team-a` namespace does not mean that team, or the Argo CD credential used for that team, needs cluster-wide administrative permissions. Granted permissions must specify exact operations on exact resources within exact namespaces. Saying "Argo CD needs permissions to deploy" is not sufficient justification for a ClusterRoleBinding to `cluster-admin`.

In the **DEVOPS_ARGO_CD** module, GitOps-based Kubernetes delivery still passes through permission layers: the user instructs Argo CD; the Application belongs to an AppProject; Argo CD uses a credential to connect to the target cluster; Kubernetes authorizes the request and applies admission policies. Git is the source of desired state, but contents in Git do not inherently hold permission to write everything onto the cluster.

This lesson designs a small probe: Argo CD can only read/write ConfigMaps in `team-a`, and cannot write to `team-b`, create Namespaces, or manage CRDs. The examples use two clusters: `management` running Argo CD and `workload-dev` as the target cluster. Names, URLs, and credential data must be replaced with real lab information.

## 1. Identifying who needs permissions, on which cluster

A GitOps system typically has multiple identities. Lumping them into one "Argo CD account" easily leaks bootstrap permissions into steady-state operations.

| Subject | Typical responsibility | Permission scope to define |
|---|---|---|
| Platform administrator | Create namespaces, install CRDs/operators, grant RBAC | Assigned cluster-scoped operations |
| Cluster registration bootstrapper | Create identities and connection configuration | Temporary permissions needed for preparation |
| Argo CD credential on target cluster | Read state and manage application resources | Specific namespaces, API groups, resources, and verbs |
| Team Argo CD user | View diffs, request sync on assigned applications | Corresponding Argo CD RBAC and project |
| Application Pod ServiceAccount | Call APIs when the application needs them | Application runtime needs, distinct from deployment identity |

An administrator may create initial RoleBindings that the deployment ServiceAccount itself is not permitted to create. Similarly, the ServiceAccount used to deploy a Deployment does not automatically become the ServiceAccount that application Pods run under.

Identify the target cluster when inspecting RBAC. A RoleBinding in `management` does not grant resource write permissions on `workload-dev`. The token in the Cluster Secret must be accepted by the target API server and authorized by the target cluster's own RBAC.

## 2. Namespaced resources and cluster-scoped resources

Kubernetes has namespaced resources and cluster-scoped resources. `Namespace` is a cluster-scoped resource, even though it contains namespaced resources inside it.

| Resource | Scope | Common decision |
|---|---|---|
| Deployment, Service, ConfigMap | Namespace | Application team can be granted appropriate permissions |
| Secret, ServiceAccount | Namespace | Assess credential impact; do not grant by habit |
| Role, RoleBinding | Namespace | Still carries authorization impact within the namespace |
| Namespace | Cluster | Platform provisions and manages lifecycle by procedure |
| CustomResourceDefinition | Cluster | Alters API schema cluster-wide; does not belong to each app namespace |
| ClusterRole, ClusterRoleBinding | Cluster | Defines and grants permissions per designed scope |
| Node, StorageClass, PersistentVolume | Cluster | Typically belongs to infrastructure administration |
| Custom resource of an operator | Depends on CRD | Must check scope and operator behavior |

You can check API scope with:

```bash
kubectl --context workload-dev api-resources --namespaced=true
kubectl --context workload-dev api-resources --namespaced=false
```

Do not infer scope solely from a `metadata.namespace` field in YAML. Putting a namespace on a cluster-scoped resource does not turn that resource into an object confined to that namespace.

A Helm chart can simultaneously contain namespaced Deployments and cluster-scoped CRDs/ClusterRoles. `destination.namespace: team-a` does not automatically turn everything in the chart into `team-a` resources. Inspect rendered manifests and split out cluster-scoped bootstrap parts when needed.

## 3. What do Role, ClusterRole, and Binding type determine?

`Role` defines permissions inside a single namespace. `ClusterRole` is a non-namespaced object, though its contents can describe permissions on either namespaced or cluster-scoped resources. The binding determines to whom those permissions are granted and at what scope.

| Configuration | Effective permission scope granted |
|---|---|
| Role in `team-a` + RoleBinding in `team-a` | Corresponding permissions inside `team-a` |
| ClusterRole with Deployment rules + RoleBinding in `team-a` | Corresponding namespaced permissions only inside `team-a` |
| ClusterRole with Deployment rules + ClusterRoleBinding | Corresponding permissions across the entire cluster |
| ClusterRole allowing only SelfSubjectAccessReview create + ClusterRoleBinding | Only the described self-assessment permission; does not become cluster-admin |

Therefore, **having a ClusterRole does not mean having `cluster-admin`**. Conversely, a Role named `viewer` can still be overly broad if its rules grant `*`. Inspect API groups, resources, subresources, and verbs, and inspect every relevant binding.

Kubernetes RBAC is additive across granted permissions; there are no deny rules for a narrow Role to revoke an existing broad ClusterRoleBinding. If a ServiceAccount both has a ConfigMap-only Role and appears in a binding to `cluster-admin`, its effective permissions remain broad. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

In the example, the deployment identity is `system:serviceaccount:argocd-access:argocd-team-a`. A RoleBinding can reside in `team-a` and reference the ServiceAccount in `argocd-access`; the ServiceAccount's own namespace is not the only namespace where it can be granted permissions.

## 4. Three control layers in the Argo CD flow

```mermaid
flowchart LR
    U[User or token requesting sync] --> R{Argo CD RBAC}
    R --> P{AppProject for repo, target, and resource kinds}
    P --> C[Target cluster credential]
    C --> K{Kubernetes RBAC}
    K --> A{Admission and workload policies}
    A --> W[Resource written to cluster]
```

Argo CD RBAC decides who can view, edit, or sync Applications. AppProject decides which repos, destinations, and resource kinds an Application can use. Kubernetes RBAC decides whether the connecting identity can perform a verb on a resource at the target.

| Scenario | Outcome to understand |
|---|---|
| User lacks sync permission, target credential is very strong | Argo CD must reject that user's request; target credential still needs separate narrowing |
| AppProject allows only `team-a`, credential has `cluster-admin` | Argo CD flow is bounded by project, yet credential still holds broad power if used outside that flow |
| AppProject permits destination, credential lacks create ConfigMap permission | Kubernetes rejects the operation |
| RBAC allows create Pod, admission forbids that Pod configuration | Resource can still be rejected |

Keep the layers consistent: the project allows only the assigned namespace, the registration manages only the intended namespace, and the credential holds only required permissions. Do not use a broad scope in one layer as an excuse to skip checking the remaining layers.

People who can edit AppProjects, Cluster Secrets, or Argo CD configs have different impact than people who can only sync. Letting a team modify the namespace hosting Argo CD can let them alter credentials or deployment controllers; treat that as GitOps system administration, not a regular application namespace.

## 5. Namespace restriction in registration is not Kubernetes RBAC

A Cluster Secret can declare:

```yaml
stringData:
  name: workload-dev-team-a
  server: https://api.workload-dev.example.com:6443
  namespaces: team-a
  clusterResources: "false"
  config: '<CONNECTION_JSON_WITH_ISSUED_CREDENTIAL>'
```

This is a registration configuration fragment, not a complete Secret to apply. `namespaces` limits Argo CD's management scope; when that list is set, `clusterResources` controls whether cluster-scoped resources are also managed. Do not use `clusterResources: "false"` on its own while leaving `namespaces` blank and conclude writes are restricted to a namespace.

These fields do not replace RoleBindings on the target cluster. If the token inside `config` has `cluster-admin` and is used directly against the Kubernetes API, the API server does not enforce `namespaces: team-a` from the Argo CD Secret as an authorization rule for that token.

Similarly, `argocd cluster add --namespace team-a` selects the CLI's registration/bootstrap scope, not sole proof of actual permissions. Inspect the ServiceAccount, Roles/ClusterRoles, and every binding created or already existing.

In multi-team environments, avoid arbitrarily creating multiple registrations for the same endpoint with broad credentials and treating project names as a Kubernetes fence. Design the relationship among projects, registrations, namespaces, and target identities according to your version's actual features. Field structures are documented in [Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

## 6. Distinguishing state-reading permissions from application-writing permissions

Argo CD needs to read live state to build cache, compute diffs, and track health. Read requirements can differ from write requirements. A broad read setup for observation does not inherently require broad writes; conversely, a write-only setup lacking needed reads may fail to reconcile.

[Cluster RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#cluster-rbac) describes tuning permissions to restrict writes to managed namespaces/resources. On versions supporting RBAC-respecting resource discovery, read scope can also be narrowed, though cache and corresponding config must be verified.

Do not treat wildcard reads as a harmless detail: `get/list/watch` on Secrets can expose credential values within the granted scope. If tenant isolation requires not reading another tenant's Secrets, read permissions are part of the boundary that must be verified.

Three design directions to distinguish:

| Approach | Trade-off to evaluate |
|---|---|
| Broad read, narrow write | Easy to observe diverse state, yet may read sensitive data outside app scope |
| Per-namespace/resource read and write | Requires designing cache/discovery, auxiliary reads, and health matching actual needs |
| Separate Argo CD instances by trust domain | Reduces shared credentials, increases operational overhead |

There is no single least-privilege Role usable unchanged across every chart, custom resource, and version. Start from the rendered resource list, your installation's observation mechanism, and actual isolation requirements.

## 7. Dividing platform responsibilities and application responsibilities

A common split has the platform manage Namespaces, quotas, policies, CRDs, and shared operators, while application teams manage Deployments, Services, ConfigMaps, and permitted app resources within their namespaces.

| Change | Owner to designate |
|---|---|
| Create `team-a`, set quotas and namespace policies | Platform or namespace provisioning pipeline |
| Install required CRDs and operators | Platform, with cluster-wide scope review |
| Deploy team workloads | Team via restricted project and credential |
| Modify RBAC to open permissions to another team | Dedicated access governance workflow |
| Reclaim namespace or delete data | Lifecycle workflow with an accountable owner |

`CreateNamespace=true` asks Argo CD to create the Namespace if missing; this remains a cluster-scoped operation and does not automatically grant permission to do so. If teams may only use pre-provisioned namespaces, create the namespace ahead of time and leave this option off. `managedNamespaceMetadata` can also require permission to modify Namespace metadata; do not treat it like editing a Deployment. See [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

If a Helm chart bundles CRDs/ClusterRoles alongside workloads, consider splitting platform installation into a platform-managed Application and keeping the team Application focused on its assigned pieces. Stripping resources from a chart without understanding dependencies can also break the application; clarify which component provides those dependencies.

A custom resource being namespaced does not guarantee its side effects stay inside the namespace. An operator with broad permissions can provision cloud resources or cluster-wide resources from a namespaced request. Evaluate controller behavior and CR policies, not just the `NAMESPACED` column in API discovery.

## 8. Lab: granting ConfigMap permissions in a single namespace

Prepare a dedicated lab Argo CD or an instance where administrators allow adjusting observation settings. Cluster `workload-dev` must be a test environment containing two namespaces `team-a`, `team-b`, and namespace `argocd-access` holding the deployment identity. The bootstrapper creates these namespaces if absent:

```bash
kubectl --context workload-dev create namespace team-a
kubectl --context workload-dev create namespace team-b
kubectl --context workload-dev create namespace argocd-access
```

If a namespace already exists, verify it matches lab scope and skip creating it. Do not grant Namespace creation permission to the ServiceAccount merely to run this bootstrap step.

Manifest `team-a-access.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argocd-team-a
  namespace: argocd-access
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: team-a-configmap-manager
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: [configmaps]
    verbs: [get, list, watch, create, update, patch, delete]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-a-configmap-manager
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: argocd-team-a
    namespace: argocd-access
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: team-a-configmap-manager
```

Apply with the bootstrap identity on the target cluster:

```bash
kubectl --context workload-dev apply -f team-a-access.yaml
```

There are no rules for Secret, Pod, Deployment, Namespace, or CRD. This intentionally keeps the probe limited to managing ConfigMaps. When extending to real workloads, add each read/write and observation requirement explicitly rather than replacing everything with wildcards.

The lab uses strict RBAC-respect mode in the next section. If the target identity does not already have SelfSubjectAccessReview creation permission via existing bindings, the platform can grant this narrow permission:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: team-a-self-access-review
rules:
  - apiGroups: [authorization.k8s.io]
    resources: [selfsubjectaccessreviews]
    verbs: [create]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: team-a-self-access-review
subjects:
  - kind: ServiceAccount
    name: argocd-team-a
    namespace: argocd-access
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: team-a-self-access-review
```

This binding only grants the API for the identity to query its own permissions. It grants no permission to create Namespaces or read cluster-wide Secrets. It is a concrete example of a cluster-scoped object holding narrow permissions without granting cluster administration. Only an authorized bootstrapper should apply this RBAC.

## 9. Preparing cache behavior and credentials for the lab identity

So the controller stops trying to watch resource kinds that the lab identity cannot list, supported installations can set this fragment in `argocd-cm`:

```yaml
data:
  resource.respectRBAC: strict
```

This is an Argo CD configuration change affecting observation behavior, not just one Application. Merge it into the source managing the ConfigMap, deploy per installation procedures, and verify it takes effect in the lab. Do not replace the entire `argocd-cm` with this fragment.

Documentation describes `strict` as checking list errors and cross-checking with SelfSubjectAccessReview; `normal` skips that extra cross-check; leaving it unset disables the feature by default. Strict requires SelfSubjectAccessReview create permission, and the evaluation covers the `list` verb rather than verifying `create/patch/delete`. It handles permission-aware discovery/caching and grants no extra write permissions. See [Auto respect RBAC for controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#auto-respect-rbac-for-controller).

If your installation does not support or has not configured this mechanism, do not assume the lab ConfigMap Role guarantees every cache path works. Design appropriate resource inclusions/exclusions or observation configuration for your installation; never switch to `cluster-admin` to bypass the issue.

Lab cluster registration must use **the `argocd-team-a` ServiceAccount itself**. Do not reuse an old registration holding an admin token and test another ServiceAccount's Role. One illustrative method is issuing a short-lived token and creating a Cluster Secret. The PowerShell example below is for a fresh lab registration that does not collide with registrations managed by another source:

```powershell
$teamAToken = (kubectl --context workload-dev -n argocd-access `
  create token argocd-team-a --duration=1h).Trim()
if ($LASTEXITCODE -ne 0 -or -not $teamAToken) {
  throw 'Failed to retrieve lab credential'
}

$targetServer = (kubectl --context workload-dev config view --minify `
  -o jsonpath='{.clusters[0].cluster.server}').Trim()
$targetCa = (kubectl --context workload-dev config view --minify --flatten --raw `
  -o jsonpath='{.clusters[0].cluster.certificate-authority-data}').Trim()
if ($LASTEXITCODE -ne 0 -or -not $targetServer -or -not $targetCa) {
  throw 'Valid endpoint and CA required for lab'
}

$targetConfig = @{
  bearerToken = $teamAToken
  tlsClientConfig = @{ insecure = $false; caData = $targetCa }
} | ConvertTo-Json -Depth 5 -Compress

$targetSecret = @{
  apiVersion = 'v1'
  kind = 'Secret'
  metadata = @{
    name = 'workload-dev-team-a'
    namespace = 'argocd'
    labels = @{ 'argocd.argoproj.io/secret-type' = 'cluster' }
  }
  type = 'Opaque'
  stringData = @{
    name = 'workload-dev-team-a'
    server = $targetServer
    namespaces = 'team-a'
    clusterResources = 'false'
    config = $targetConfig
  }
} | ConvertTo-Json -Depth 8

$targetSecret | kubectl --context management -n argocd apply -f -
if ($LASTEXITCODE -ne 0) { throw 'Failed to store lab Cluster Secret' }
Remove-Variable teamAToken, targetConfig, targetSecret
```

The endpoint must be reachable from Argo CD, not only from a laptop. The example expects a private CA defined in kubeconfig; if using a public trust store, design TLS accordingly rather than adding a dummy CA. `--raw` accompanies only the JSONPath selecting the CA; do not dump the full kubeconfig.

A one-hour token is requested, though actual lifetime is decided by the API server. Static tokens in Secrets do not auto-renew; complete the lab within the window or update the credential properly. Never record tokens in Git, logs, or transcripts. `automountServiceAccountToken: false` does not stop someone authorized for TokenRequest from issuing a token for the lab.

## 10. AppProject restricting repo, namespace, and resource kinds

Create a platform-owned AppProject in the Argo CD namespace. Replace repo and server URLs with real lab values:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/team-a/access-lab.git
  destinations:
    - server: https://api.workload-dev.example.com:6443
      namespace: team-a
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: deployer
      groups:
        - team-a-deployers
      policies:
        - p, proj:team-a-lab:deployer, applications, get, team-a-lab/team-a-probe, allow
        - p, proj:team-a-lab:deployer, applications, sync, team-a-lab/team-a-probe, allow
```

The lab project forbids cluster-scoped resources and allows only ConfigMaps at namespace scope. The role policies illustrate get/sync permissions on one specific Application; SSO groups must be configured properly, and check any broader permissions users already inherit from global config. Do not pre-grant AppProject or cluster registration management rights to a group that only needs to deploy apps.

The project permitting a namespace does not mean the credential already has a Role. Conversely, a Role permitting writes does not open the destination in the project. Both configurations must align. See [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

The lab repo contains `probe/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: team-a-probe
data:
  owner: team-a
  marker: v1
```

Application created in the management namespace:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: team-a-probe
  namespace: argocd
spec:
  project: team-a-lab
  source:
    repoURL: https://git.example.com/team-a/access-lab.git
    targetRevision: '<ACTUAL_LAB_COMMIT_SHA>'
    path: probe
  destination:
    name: workload-dev-team-a
    namespace: team-a
```

Replace the commit placeholder before applying. No `automated`, `CreateNamespace=true`, or Namespace in the repo. `team-a` was pre-created by the platform. The Application uses the registration name declared by the lab Secret; AppProject uses the corresponding actual server.

Before syncing, the designated user should inspect destination and diff. Even if an Argo CD admin sets things up, still verify the flow with a team account to prove Argo CD RBAC matches the design.

## 11. Verifying granted permissions and successful operations

First, verify permissions of the target ServiceAccount. These commands use a bootstrap identity with impersonation rights:

```bash
kubectl --context workload-dev auth can-i create configmaps -n team-a \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i list configmaps -n team-a \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create configmaps -n team-b \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i get secrets -n team-a \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create namespaces \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create customresourcedefinitions.apiextensions.k8s.io \
  --as=system:serviceaccount:argocd-access:argocd-team-a
```

With exact lab bindings and no extra permissions, expected results are `yes`, `yes`, `no`, `no`, `no`, `no` respectively. If you see an out-of-scope `yes`, inspect other bindings, group memberships, and the active authorizer policy. A new narrow Role does not revoke an existing broad binding.

`--as` requires impersonation permission on the caller. It tests authorization for the simulated identity, not whether the Secret's token is valid or whether Argo CD can connect. If the system grants permissions by specific groups, reproduce exact users/groups or test with the real credential in a protected session.

Next, use Argo CD to sync the probe:

```bash
argocd cluster list
argocd app get team-a-probe
argocd app diff team-a-probe
argocd app sync team-a-probe
argocd app wait team-a-probe --sync --timeout 120
kubectl --context workload-dev -n team-a get configmap team-a-probe \
  -o jsonpath='{.data.marker}'
```

The final result must be `v1` on the target cluster. Change `marker` to `v2` in Git, update the desired revision via the Application's managing source, inspect diff, and sync again. Read the live ConfigMap to prove update operations work too, not just initial creation.

Do not use an admin kubeconfig to apply the ConfigMap and treat that as proof that the Argo CD credential has sufficient permissions. Evidence must pass through the designed sync flow itself.

## 12. Testing operations that must be denied

An authorization model is not fully verified with positive tests alone. Confirm that other namespaces and cluster-scoped resources receive no unintended permissions.

To test that Kubernetes rejects writes to `team-b` without persisting a resource, the bootstrapper can run server-side dry-run with impersonation:

```bash
kubectl --context workload-dev -n team-b \
  --as=system:serviceaccount:argocd-access:argocd-team-a \
  create configmap negative-probe --from-literal=marker=blocked \
  --dry-run=server -o name
```

Expect a `Forbidden` error for creating a ConfigMap in `team-b`. Server-side dry-run still traverses the API server and checks authorization; do not use `--dry-run=client` because client-only rendering will not query the target cluster's authorizer. This remains a simulated-identity check, to be read alongside the real-credential sync test from the previous section.

At the AppProject layer, create a separate test copy of the Application targeting `team-b` while keeping project `team-a-lab`, then inspect conditions; the project must reject the destination. Do not modify the baseline Application in use for a "quick test", as that can alter an already managed app's target.

If a test repo contains a Namespace or CRD, the lab project must not allow those resource kinds. Before running this test, ensure the repo and Application are dedicated to the lab; do not widen the whitelist just to watch Kubernetes RBAC block it next. The `can-i` and dry-run checks already verify the Kubernetes layer separately without loosening the project.

| Test | Layer expected to block | Evidence |
|---|---|---|
| Unauthorized user requests sync | Argo CD RBAC | Permission denied at Argo CD |
| Application picks `team-b` under current project | AppProject | Destination not permitted |
| Deployment identity creates ConfigMap in `team-b` | Kubernetes RBAC | Forbidden or `can-i` returns `no` |
| Deployment identity creates Namespace/CRD | Kubernetes RBAC | `can-i` returns `no` |
| Role permits ConfigMap, valid manifest in `team-a` | Permitted flow | Sync succeeds, resource on right target |

Testing passes when unauthorized operations are blocked at the right layer and valid operations still succeed. A Helm render error, expired token, or API timeout is not evidence that RBAC enforced the intended scope.

## 13. Namespaced permissions still carry major impact

Namespace scope is an important boundary, yet broad permissions inside a namespace must also be understood accurately. Reading Secrets can expose credentials; creating workloads can allow workloads to use a ServiceAccount or mount existing data in the namespace; Pod exec permission can expose process data.

Therefore, a namespace holding privileged ServiceAccounts, shared secrets, or powerful Pods is not a safe zone for arbitrary write access. Pair RBAC with admission, Pod policies, ServiceAccount management, and namespace segmentation. See [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Also scrutinize permissions such as `bind`, `escalate`, `impersonate`, editing RoleBindings, or issuing tokens for other ServiceAccounts. Do not add them to a generic deploy role merely because a chart includes RBAC resources. Kubernetes enforces anti-escalation checks when creating/binding roles, yet designs must still define who may change authorization and why.

In multi-team GitOps management, distinguish write access to application repos from write access to platform repos. Anyone able to introduce manifests into a privileged Application can act with that Application's deployment permissions. Git reviews, path ownership, and narrow projects/credentials must all align with assigned boundaries.

Do not place the namespace hosting Argo CD, cluster management credentials, or platform controllers inside the write scope of a team that only needs to manage applications. A namespace-scoped installation of Argo CD, if used, is also a choice about instance installation/authority; it does not automatically prove every remote cluster's credentials are equally constrained.

## 14. Diagnosing and maintaining permissions after changes

When sync fails, identify which layer failed before modifying RBAC:

| Symptom | Check first | Do not infer |
|---|---|---|
| User cannot sync | Argo CD RBAC, groups, and project roles | Kubernetes credential lacks permissions |
| Repo/destination/resource not permitted | AppProject and rendered manifests | Need to grant `cluster-admin` |
| HTTP 401 | Token, audience, expiration, and auth mechanism | RoleBinding must be wrong |
| HTTP 403 citing specific user/resource/verb | RBAC of the exact target identity | Open wildcard across all API groups |
| Cache list resource denied | Read scope, `respectRBAC`, version discovery/cache | All write permissions must also open cluster-wide |
| Namespace does not exist | Namespace provisioning workflow and sync options | Team must be allowed to create Namespaces |
| CRD missing | Bootstrap source and operator owner | Workload Application should manage CRDs itself |
| Resource rejected by admission | Policy and manifest contents | Broader RBAC will solve it |

Read operation messages, Application conditions, controller logs, and Kubernetes audit logs when available. Record the ServiceAccount name, server, API group, resource/subresource, verb, and namespace involved; never paste tokens or full Cluster Secrets into reports.

When a chart is upgraded, review rendered manifests: the new version may add resources, change API groups, add hook Jobs, or start managing RBAC. Grant permissions per assessed new requirements, then repeat both positive and negative tests. Rolling back an application does not automatically revert newly opened permissions or platform-deployed cluster-scoped resources.

When revoking team permissions, consider Argo CD users/tokens, Git sources, Applications/ApplicationSets, cluster credentials, and Kubernetes bindings. Deleting a target RoleBinding can cause future reconciliations or prunes to fail; deleting an Application with finalizers can trigger workload deletion. Decide workload retention/deletion and ownership handover before revoking each layer.

A clearly assigned namespace scope must answer: who can request sync, which Applications can use which repos/targets, who the target credential is, what resources it can read/write, whether it can manage Namespaces/CRDs, and what evidence shows out-of-scope actions are blocked. When answered with both configuration and hands-on results, application teams can operate their assigned scope without carrying cluster-wide administrative privileges.