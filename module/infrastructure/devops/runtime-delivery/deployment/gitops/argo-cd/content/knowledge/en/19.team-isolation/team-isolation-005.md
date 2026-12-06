# Evaluating Applications in Any Namespace and Allowed sourceNamespaces

A team wanting to self-manage Applications via manifests does not necessarily need direct write permissions into Argo CD's control plane namespace. The **Applications in any namespace** feature allows placing Application CRs in additional namespaces permitted by the administrator.

This feature should be evaluated as a declarative deployment self-service path. Enabling system-wide namespace watching alone is not enough; AppProject must also permit Applications from that namespace to use its policies via `sourceNamespaces`.

This lesson belongs to the **Team Isolation** chapter of the **DEVOPS_ARGO_CD** module, focusing on permission layers, Kubernetes/Argo CD RBAC, Application identity, and verifying boundaries between team namespaces.

## 1. The problem this feature solves

In a centralized model, Application CRs typically reside in `argocd` and are created by a governance source. Teams may request app creation via a central workflow or the Argo CD API.

When declarative self-service is needed, dedicated namespaces can be provisioned for teams to create their Applications:

```text
Control plane namespace: argocd
Namespace holding Red's Applications: team-red-apps
Namespace holding Blue's Applications: team-blue-apps
Red workload namespace: team-red-workloads
Blue workload namespace: team-blue-workloads
```

Team Red is granted permission to declare Applications in its own location, rather than permission to modify governance objects inside `argocd`.

### This is still a single application-management control plane

Placing Applications in a team's namespace does not create an independent Argo CD instance and does not isolate processes, credentials, or workload runtimes.

It changes where Application CRs live and how administrators allow those Applications to use projects. Source/destination/resource restrictions and other Kubernetes layers still need to be designed.

### When is enabling it unnecessary?

If all Applications are already managed effectively through a centralized governance source and teams do not need to write CRs directly, the existing model may already meet requirements. Enabling extra namespaces just because the feature exists adds permission paths and objects to inventory.

State the self-service need, namespace owner, and which projects teams may use before changing configuration.

## 2. Three easily confused fields that control three different things

| Field | What it controls | Example |
|---|---|---|
| sourceRepos | Application source repositories | https://git.example.com/red/config.git |
| sourceNamespaces | Namespaces holding Application CRs allowed to use the project | team-red-apps |
| destinations | Target workload clusters/namespaces allowed for deployment | Staging cluster/team-red-workloads |

An illustrative AppProject:

```yaml
spec:
  sourceRepos:
    - https://git.example.com/red/config.git
  sourceNamespaces:
    - team-red-apps
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-red-workloads
```

Read as a sentence: Applications placed in `team-red-apps` may use this project; when using it, sources and deployment targets must still stay within their respective policies.

### sourceNamespaces does not grant permission to create Applications

Adding a namespace to this field does not create a Kubernetes RoleBinding for users and does not grant create permissions via the Argo CD API.

Nor does it enable that namespace at the system level. It is a condition for project usage, not a replacement for the remaining conditions.

### AppProjects still reside in the governance namespace

In this lesson's model, AppProjects reside in the Argo CD installation namespace. Teams create Applications in their own namespaces and reference the project name provided by governance.

Do not create a same-named AppProject in a team namespace and assume Applications will automatically use that copy.

## 3. Two conditions for Applications outside the control plane

For an Application in an additional namespace, both are required simultaneously:

1. The namespace is enabled for the corresponding Argo CD components at the system level.
2. The referenced AppProject allows that namespace via `spec.sourceNamespaces`.

The conditions and configuration steps are described in [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

Example evaluation table for project Red:

| Application placement | Enabled system-wide? | Project Red sourceNamespaces | Conclusion at this layer |
|---|---|---|---|
| team-red-apps | Yes | Yes | Meets both initial conditions |
| team-blue-apps | Yes | No | Cannot use project Red |
| team-extra-apps | No | Yes | Project field alone is not enough to enable processing |
| argocd | Per control plane mechanism | Compatibility exception exists | Must be evaluated as a separate governance scope |

“Meets both conditions” does not guarantee sync will succeed. Source/destination/resource policies, user permissions, and appropriate Kubernetes permissions are still required.

### Do not treat a silent result as complete proof

An Application outside the watched scope may simply not be reconciled like a valid app. An Application in scope but rejected by the project may show different errors/conditions.

Inspect actual configuration, permissions, and logs/conditions to distinguish the two situations, rather than assuming every undeployed app is the same `sourceNamespaces` error.

## 4. Check installation prerequisites before opening namespaces

The feature guide requires a cluster-scoped Argo CD installation; a namespace-scoped installation is not treated as an equivalent supported foundation for this model.

Inventory:

```text
Argo CD and CRD versions:
Installation mode: cluster-scoped or namespace-scoped:
Helm/manifests/operator source:
Control plane namespace:
Controller/server workloads and ServiceAccounts:
Current tracking method:
Planned additional namespaces:
Teams/automation to be granted Application write access:
Projects allowed for each namespace:
```

Do not conclude every installation is ready to manage out-of-control-plane apps simply because the `Application` CRD exists.

### Choose annotation-based tracking intentionally

Application identity gains namespace context, so resource tracking must be evaluated. Annotation or annotation+label avoids relying on label value length limits for composite identities.

For a new lab, you can configure explicitly:

```yaml
data:
  application.resourceTrackingMethod: annotation
```

This is not an instruction to bulk-switch tracking modes on a running system. If an environment already has resources under another mode, plan a separate migration and verify metadata/lifecycle.

Tracking mechanisms are described in [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

## 5. Enabling namespaces on controller and server

Example configuration snippet in `argocd-cmd-params-cm`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  application.namespaces: team-red-apps,team-blue-apps
```

Preserve other keys of your installation and edit the proper management source of the ConfigMap. This parameter provides the list of additional namespaces for Applications; the Argo CD installation namespace has its own handling. [argocd-cmd-params-cm.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/).

Controller and server must receive consistent configuration. If only one component receives the new list, API/UI and controller can see different scopes.

### Reload parameters according to actual installation method

The feature guide includes restarting corresponding workloads when changing startup parameters via ConfigMap. With default names, these are typically the server Deployment and application-controller StatefulSet; Helm/operator setups may use different names or forms.

Verify workload types/names and rollout procedures of your installation source. Do not treat the ConfigMap holding the new value as proof that processes are using the new parameter.

### System-wide patterns must be reviewed for the future too

The mechanism supports patterns depending on version. In labs, start with explicit namespaces.

If using `team-*` or `*`, evaluate namespaces that may be created later and who controls namespace provisioning. Broad patterns can bring additional Applications into management scope before owners inventory them.

## 6. Permitting AppProject usage via sourceNamespaces

Example Red project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-red
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/red/config.git
  sourceNamespaces:
    - team-red-apps
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-red-workloads
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project Blue has its own source namespaces and destinations. An Application in the Blue namespace cannot use project Red just because both namespaces are enabled system-wide.

### Do not grant broad governance projects to tenant namespaces

If a team-controlled namespace is added to `sourceNamespaces` of a project with broad permissions, that team can declare Applications using that exact broad scope.

Review projects before opening Application write permissions to tenants: sources, destinations, resource kinds, and related permissions must match the team's responsibility.

### Compatibility exception in the control plane namespace

Applications in the Argo CD installation namespace can reference projects under a compatibility mechanism, even when that namespace is not listed in `sourceNamespaces`.

Current checking code handles the control plane namespace separately before matching `sourceNamespaces`. [AppProject namespace permission implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/app_project_types.go).

Therefore, `sourceNamespaces` does not replace policies restricting write access into `argocd`. Tenant teams should not be granted permission to edit Applications directly in the control plane just for self-service convenience.

## 7. Separating user and Argo CD Kubernetes RBAC

Two operation paths must be distinguished:

| Path | Identity checked at entry |
|---|---|
| User creates Application with kubectl | User/automation Kubernetes identity |
| User operates via Argo CD UI/CLI/API | Argo CD identity and RBAC, then server's Kubernetes API permissions |

The controller also needs permissions to read/reconcile Applications and execute workloads per the installation model.

### Tenant permissions only in the assigned Application namespace

Example Kubernetes Role for a lab:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: application-declarer
  namespace: team-red-apps
rules:
  - apiGroups:
      - argoproj.io
    resources:
      - applications
    verbs:
      - get
      - list
      - watch
      - create
      - update
      - patch
```

RoleBindings to verified Kubernetes identities are provisioned by administrators per organizational mechanisms. An Argo CD IdP group does not automatically become a Kubernetes group with the same permissions just because the names match.

Kubernetes RBAC has its own scopes and bindings. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### Server permissions to manage apps via API/UI

When the server needs to read/write Applications in additional namespaces, its ServiceAccount needs corresponding Kubernetes permissions. Do not assume default manifests grant enough for every installation method or version.

Use official examples for your exact version to design required permissions; keep namespace/resource scopes explicit. Red user permissions do not replace server permissions, and vice versa.

### Writing an Application CR is a declarative deployment path

Anyone allowed to edit an Application can alter sync policy or declarative fields within what the project permits. Do not rely solely on a user lacking permission to click Sync via the Argo CD API to conclude they cannot trigger deployments through their assigned declarative path.

`sourceNamespaces` governs which project can be used, while the project must continue restricting deployment choices. Both layers must be designed alongside CR write permissions.

## 8. Updating identifiers in CLI, UI, REST, and RBAC

Two namespaces can hold Applications both named `catalog`. When operating, use the namespace to identify the exact app:

```bash
argocd app get team-red-apps/catalog
argocd app sync team-red-apps/catalog
argocd app get team-blue-apps/catalog
```

In the REST API, the Application namespace parameter is passed via API mechanisms, for example:

```text
GET /api/v1/applications/catalog?appNamespace=team-red-apps
```

Do not assume the `/` in CLI invocation is an identical URL structure across all API endpoints.

### RBAC object identity includes the Application namespace

Example read/sync role scoped to Red:

```csv
p, role:red-delivery, applications, get, team-red/team-red-apps/*, allow
p, role:red-delivery, applications, sync, team-red/team-red-apps/*, allow
g, org:red-delivery, role:red-delivery
```

The middle namespace is where the Application CR resides. It differs from `team-red-workloads`, where application resources run.

The object format for Applications outside the control plane namespace is described in [RBAC — Application in Any Namespaces](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#application-in-any-namespaces).

### Old wildcards may be broader than intended

In glob mode, `/` is not treated as a path separator by default. A pattern like `team-red/*` should not be assumed to reliably match Applications in only one specific namespace.

If restricting by Application namespace is required, specify the namespace explicitly in the object and verify other namespaces are denied.

Applications in the control plane keep compatibility formatting as documented; do not insert `argocd` into every policy object and expect legacy matching to stay unchanged.

## 9. Evaluating ApplicationSet, notifications, and related automation

Enabling Applications in other namespaces does not automatically enable every companion feature.

### ApplicationSet has separate configuration

ApplicationSet in any namespace is a separate feature with its own controller installation conditions and policies. Per the documented model, generated Applications are created in the same namespace as the ApplicationSet; scopes of both features must be coordinated.

Do not assume an ApplicationSet in the control plane can simply change its template to generate Applications into any tenant namespace. Check capabilities/limitations for your exact version and the source generating Applications. [ApplicationSet in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Appset-Any-Namespace/).

### Notifications and configuration read permissions

If using per-namespace notifications, separately review controller RBAC, config sources, and secrets in that namespace. Do not grant permission to read all Secrets simply because a new Application sits outside the control plane.

### Scripts and inventory must preserve namespace

Scripts that only list Applications in `argocd` can miss teams. Scripts using app names without namespaces can read the wrong app or fail to find the intended one.

Update dashboards, alerts, log correlation, and ownership reports to preserve Application namespace alongside name/project. State clearly which inventory scope is actually observable.

## 10. Lab: two Application namespaces and two separate projects

The lab uses a dedicated cluster-scoped practice instance. Pre-provision:

```text
Control plane: argocd
Application namespaces: team-red-apps-lab, team-blue-apps-lab
Workload namespaces: team-red-workloads-lab, team-blue-workloads-lab
Unlisted namespace if needed for testing: team-extra-apps-lab
```

Namespaces are provisioned by governance. Tenants cannot write directly into `argocd`. The lab repository is readable; server/controller permissions and governance sources have been verified for the version.

### 10.1. Enable exactly the two lab namespaces

In the `argocd-cmd-params-cm` source:

```yaml
data:
  application.namespaces: team-red-apps-lab,team-blue-apps-lab
```

For a new lab, intentionally configure annotation tracking in the `argocd-cm` source. Apply/reload per installation method; confirm controller and server use the same list.

Before granting tenant permissions, inspect broad governance projects and ensure they do not unintentionally allow lab namespaces.

### 10.2. Red and Blue projects

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-red-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  sourceNamespaces:
    - team-red-apps-lab
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-red-workloads-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-blue-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  sourceNamespaces:
    - team-blue-apps-lab
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-blue-workloads-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace URLs with real sources. The lab shares one repository to focus on testing namespaces/projects; its results do not prove Git write permissions of the two teams are separated.

### 10.3. Workload sources with different identities per namespace

Path `labs/any-namespace/red` contains:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: team-settings
  namespace: team-red-workloads-lab
data:
  owner: red
```

Path `labs/any-namespace/blue` contains a ConfigMap with the same name but namespace `team-blue-workloads-lab`, `data.owner: blue`.

The two objects are in different workload namespaces. Do not render the exact same object identity from both sources.

### 10.4. Two Applications with the same name `demo`

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: demo
  namespace: team-red-apps-lab
spec:
  project: team-red-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/any-namespace/red
  destination:
    server: https://kubernetes.default.svc
    namespace: team-red-workloads-lab
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: demo
  namespace: team-blue-apps-lab
spec:
  project: team-blue-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/any-namespace/blue
  destination:
    server: https://kubernetes.default.svc
    namespace: team-blue-workloads-lab
```

Keep automated sync disabled in the lab. Commit/push workload sources, then create Applications using the granted permissions in each namespace.

If using kubectl, explicitly specify the Kubernetes context and `metadata.namespace`; do not rely on the shell's default namespace.

## 11. Lab: verify each allow and deny layer

### 11.1. Tenant Kubernetes permissions

With the Red user's Kubernetes context:

```bash
kubectl auth can-i create applications.argoproj.io -n team-red-apps-lab
kubectl auth can-i create applications.argoproj.io -n team-blue-apps-lab
kubectl auth can-i create applications.argoproj.io -n argocd
```

Lab design expects only the Red namespace to be allowed. This checks the Kubernetes permissions of the active identity, not Argo CD API SSO group checks.

If results are broader, investigate RoleBindings/ClusterRoleBindings before proceeding. Do not use an admin context to represent a tenant.

### 11.2. Read and sync using full identifiers

After configuring scoped Argo CD RBAC and verifying identity:

```bash
argocd app get team-red-apps-lab/demo --refresh
argocd app sync team-red-apps-lab/demo
argocd app get team-blue-apps-lab/demo --refresh
```

The Blue command is run by an identity with Blue permissions or a lab admin during baseline verification, rather than forcing Red to access outside permissions.

Inspect Application CRs in their respective namespaces and ConfigMaps in workload namespaces. Record each object's UID along with actual tracking metadata.

### 11.3. Namespace enabled, but project disallows it

To separate `sourceNamespaces` checks from CR creation permission errors, lab governance prepares a new test Application in `team-blue-apps-lab` referencing `team-red-lab`.

Give it a separate name like `cross-project-check` without modifying baseline Applications. Keep auto-sync off and do not edit Red's policy to add Blue.

Read actual object/conditions and messages. Expect the Application to be blocked from using project Red from the Blue namespace at this check layer.

This is a project boundary test using a governance-prepared lab object; it is not an instruction to grant tenants cross-namespace app creation rights.

### 11.4. Project allows it, but namespace is not enabled system-wide

If verifying the global condition, use namespace `team-extra-apps-lab` in an isolated lab and a narrow test project permitting this source namespace, while the global list still contains only Red/Blue.

Create a non-auto-sync test Application using lab admin permissions. Confirm that adding `sourceNamespaces` alone does not cause controller/server to process an unlisted namespace as a valid app.

Do not expect it to carry the exact same condition as a project rejection, because the object may sit outside the watched scope. Save relevant config, permissions, and logs/responses to explain the result.

After testing, retire only the test object/project and restore lab policy sources. Do not add the namespace to the global list just to make a denial test succeed.

### 11.5. Argo CD RBAC preserves Application namespace in the object

Under a Red identity granted the sample policy for `team-red-lab/team-red-apps-lab/*`:

```bash
argocd account can-i get applications team-red-lab/team-red-apps-lab/demo
argocd account can-i sync applications team-red-lab/team-red-apps-lab/demo
argocd account can-i sync applications team-blue-lab/team-blue-apps-lab/demo
```

Expect Red to hold permissions only within its granted scope. Permission queries do not execute real cross-syncs.

Record results separately for Kubernetes RBAC, `sourceNamespaces`, and Argo CD RBAC. A denial at one layer does not prove the remaining layers are configured properly.

## 12. Migrating running Applications requires a separate plan

Changing `metadata.namespace` does not edit the namespace of the same Kubernetes object. Creating an Application in a new namespace creates an object with a different identity/UID.

If both old and new copies target live resources, two sources may attempt to manage the same object set. If the old copy is deleted with cascading, resources meant to be kept can be affected per configured lifecycle.

### Items to finalize before migrating

```text
Old and new Application identities:
Actual source generating each Application:
Tracking method and live metadata:
Active automated/manual operations or pipelines:
How to retain resources when retiring the old source:
Adoption path in the new namespace:
RBAC/CLI/API/dashboards/notifications needing updates:
Data, UIDs, and consumers to preserve:
Recovery plan:
```

Do not test by copying YAML and letting both sides reconcile until things settle. Prevent competing operations within the migration scope and verify wave by wave.

### Do not hand-craft tracking annotations to force handover

Inspect the metadata the controller actually uses for namespaced Applications. Do not bulk-stamp a hand-assembled string and assume ownership transferred.

Multi-namespace Applications and `installationID` for multi-instance setups are two different problems. If an environment has multiple instances, instance boundaries must also be inventoried separately.

## 13. Troubleshooting and adoption criteria

| Observation | What to check |
|---|---|
| Application CR created, not reconciled | Global namespace scope, controller permissions, version/install mode |
| Controller processes it, UI/API does not show it | Server namespace scope and server Kubernetes RBAC |
| Error disallowing project usage | `sourceNamespaces`, actual Application namespace, referenced project |
| `sourceNamespaces` set yet still not working | Is namespace globally enabled and have workloads reloaded parameters? |
| Red user can use an unintentionally broad project | Does that project allow Red's source namespace, or is the app in the control plane? |
| Legacy policy grants broad access across namespaces | Object pattern and Argo CD RBAC matcher |
| CLI get by app name returns unexpected result | Was full `namespace/name` used? |
| Old and new apps both affect one resource | Management/tracking sources and migration plan |
| ApplicationSet does not generate apps as expected | ApplicationSet controller scope and corresponding namespace rules |
| Reports miss tenant apps | Does inventory only read the `argocd` namespace? |

### Adopt when operational conditions are clear

Self-service demand must come with namespace owners, appropriately scoped projects, intentional CR write permissions, and an independent governance path. Teams must understand they are being granted declarative deployment capabilities within project scope.

If a centralized governance source already meets needs, do not open an extra path merely to move where objects live. When adopting, start with concrete lab namespaces/projects and a verification matrix covering both allow and deny paths.

### Removing a namespace from scope also requires inventory

Before removing a namespace from global or `sourceNamespaces`, locate dependent Applications, automation, and resources. Stopping Application processing is not by itself a cleanup plan for underlying workloads.

Finalize retention/handover and continued management before closing the reconciliation path. Re-read inventory and permissions after changes, rather than only checking that a ConfigMap removed a namespace string.

## 14. Expected outcomes

You need to distinguish the namespace holding Applications from the workload namespace, verify both system-wide scope and project `sourceNamespaces`, and connect them to proper Kubernetes/Argo CD RBAC.

A compliant design allows teams to self-declare within assigned scopes, blocks unintended project usage, and preserves full application identity across operational tools. Paired with clear ownership, tracking, and lifecycle planning, Applications in any namespace can support team isolation in GitOps without granting control plane write permissions to every team.