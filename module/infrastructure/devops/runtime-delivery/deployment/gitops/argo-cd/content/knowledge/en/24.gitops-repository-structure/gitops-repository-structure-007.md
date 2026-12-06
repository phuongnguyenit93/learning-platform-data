# Limiting Change Scope and Avoiding Applications Containing Unrelated Resources

An Application should have a clear enough scope for operators to answer: which components does this change affect, who is responsible, and what travels together during rollback or deletion? If one Application bundles an order API, an email sender, an ingress controller, and cluster-wide policies merely because they share a repository, a single sync can affect multiple otherwise independent lifecycles.

Limiting change scope must be reflected in rendered manifest output, project permissions, configuration sources, and operational practices. Splitting folders or naming smaller Applications only helps when the underlying resources are also assigned to the right owners.

## 1. An Application Is a Lifecycle Management Unit

An Application has its own manifest rendering source, destination, project, sync/health status, and operations. Resources belonging to it share the impact of decisions such as sync, prune, revision selection, or cascading Application deletion.

Therefore, the design question is not "what is the maximum number of YAMLs in one app?" but:

- Do these resources share the same owner and review workflow?
- Are they typically released, tested, and rolled back together?
- Do they share the same permission level, environment, and destination?
- If one component fails, do the remaining parts need to deploy independently?
- When retiring this service, which resources must genuinely go with it?

A Deployment, Service, ConfigMap, and migration Job serving the same service can belong to the same Application if lifecycle and workflow call for it. There is no need to split every Kubernetes object into its own Application.

Conversely, a shared ingress controller and a business service may run in the same cluster yet have different owners, permissions, and lifecycles. Sharing a cluster or Git repository is not sufficient reason to merge them.

## 2. Harm of an Overly Broad Application

Suppose you have this structure:

```text
all-production/
├── orders-api/
├── notification-worker/
├── ingress-controller/
├── database-operator/
└── cluster-policy/
```

An Application pointing at `all-production` with recursive scanning pulls all of these resources into one management unit.

| Scenario | Difficulty caused by bundled scope |
| --- | --- |
| Need only to change orders timeout | Reviewers must rule out impacts across many unrelated services/components |
| Notification is failing | Aggregate status obscures whether orders is healthy enough to release |
| Roll back orders | Reverting the whole app's revision may revert unrelated components' configs |
| Remove a directory from source | Prune can delete resources outside the editor's intent |
| Grant sync access to an app team | Operations on the broad Application can affect platform components |
| Cascading deletion of Application | Cleanup blast radius exceeds a single service |
| Add a YAML file to the scanned tree | The new file automatically becomes a desired resource of the app |

A sync should not be treated as an atomic transaction guaranteeing all resources succeed together or roll back entirely. Some resources may already be applied before the operation fails on another resource. The more unrelated parts inside one operation, the harder it is to evaluate intermediate states.

## 3. Choosing Boundaries by Meaningful Units of Change

### 3.1. Decision Matrix

| Characteristic | Usually belongs in the same Application | Usually belongs in separate Applications |
| --- | --- | --- |
| Ownership | Same team owns operations | Different teams/approval authorities |
| Release | Must change and be verified as one unit | Can be released independently |
| Rollback | Must revert together for compatibility | One side needs rollback while the other must stay unchanged |
| Permissions | Same workload privilege level | One needs cluster-wide/admin, the other is namespaced only |
| Destination | Fits same target and namespace scope | Distinct clusters or administrative domains |
| Retirement | Can be cleaned up on the same lifecycle | One side is shared infrastructure/data that must persist |
| Sync policy | Same windows/gates and automation level | Needs separate deployment schedule or process |

These are criteria for evaluation, not an automated formula. Two tightly version-coupled microservices may release on a coordinated plan while still using two Applications. Conversely, splitting tightly co-tested objects into too many Applications can introduce extra dependencies and orchestration overhead.

### 3.2. Example of Reasonable Boundaries

```mermaid
flowchart TD
    P[Platform team] --> I[App ingress controller]
    P --> O[App database operator]
    P --> C[App cluster policy]
    A[Orders team] --> R[App orders prod]
    B[Notifications team] --> N[App notifications prod]
    R --> R1[Orders Deployment Service ConfigMap]
    N --> N1[Notifications Deployment ConfigMap]
```

A database operator and a database Custom Resource have a dependency relationship, yet that does not require putting them in one Application. You can assign the operator to the platform team and service resources to the service-owning team, provided you have designed how dependency readiness is confirmed.

App of Apps or ApplicationSet can help manage sets of Applications. They do not require putting all workloads of that set into a single Application. Keep the Application-management layer distinct from the workload-management layer.

## 4. Render Scope Must Match the Decided Scope

### 4.1. Narrow the Path Instead of Scanning Root

A clear structure:

```text
config-repo/
├── apps/
│   ├── orders/
│   │   └── prod/
│   └── notifications/
│       └── prod/
├── platform/
│   ├── ingress/
│   └── policy/
└── control/
    ├── projects/
    └── applications/
```

The orders Application points to `apps/orders/prod`, rather than `apps` or the repository root. With directory sources, `recurse` does not scan subdirectories by default; enabling it expands the set of files loaded under the chosen path. Directory sources are only for plain manifests. See [Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Include/exclude rules can filter files, but narrow, easy-to-review directory trees typically express scope more clearly than complex patterns. Every file matching the pattern must be treated as deployment input, including files added later.

### 4.2. A Small Path Can Still Render a Broad Scope

With Kustomize, a small overlay can pull in many resources from a base. With Helm, a single chart can create ClusterRoles, CRDs, or optional components. You must inspect rendered output at the actual revision and values, not just count files in the Application directory.

A change to a shared base can affect multiple overlays. Multiple Applications tracking the same branch does not mean each PR affects only one app. To limit impact to a single release, inspect affected apps or use revisions selected independently per promotion policy.

### 4.3. Multiple Sources Are Not for Bundling All Applications

`spec.sources` is useful when multiple sources together produce a single Application, such as a chart and values for that exact chart. Argo CD documentation states explicitly that this feature is not meant for combining unrelated applications; if sources repeat the same resource identity, a later source can win and emit `RepeatedResourceWarning`. See [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

If the goal is "one place to view all services," organize the set of Applications appropriately. Do not trade a dashboard aggregation need for an overly broad prune/rollback unit.

## 5. Permission and Resource Type Limits Go Hand in Hand with Design

### 5.1. AppProject Controls Sources, Destinations, and Kinds

Splitting Applications helps grant clearer per-app/project operational permissions, but it must be enforced by policy. AppProject supports restricting source repositories, destinations, and resource kinds. See [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

A workload project does not need permission to manage ClusterRoles or the Argo CD namespace just to create a service's Deployment. Overly broad permissions allow a rendering mistake to cross intended boundaries.

`sourceRepos` is a repository allow-list, not an ACL by `source.path` within a repository. When multiple teams share a config monorepo, control write/review permissions and Application configs; placing each team in its own folder does not isolate permissions by itself.

### 5.2. Shared Resources Need a Dedicated Owner

| Resource | Typically appropriate ownership |
| --- | --- |
| Orders-specific Deployment/Service | Orders Application |
| Notifications-specific ConfigMap | Notifications Application |
| Shared Namespace | Platform team or agreed namespace management flow |
| Ingress controller, CRDs, cluster policies | Platform Application/flow with corresponding permissions |
| Database shared across multiple services | Data/infrastructure owner with separate lifecycle |

Do not have two Applications both declare a shared Namespace and assume each will manage only its own metadata. A Namespace is a cluster-scoped object, while resources inside it may belong to other apps. Deleting a namespace can affect all resources inside it. See [Kubernetes Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

Separating namespaces reduces confusion and supports authorization, but does not automatically provide complete network, resource, or trust isolation. Those policies must be designed separately.

### 5.3. Detecting Ownership Conflicts

Enable the following option for apps that must halt if they encounter a resource already managed by another Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

This option relies on recognizing resources managed by another app. It is not a distributed lock across every tool writing to the cluster and does not replace Kubernetes permissions. If the guard detects a conflict, check sources, destinations, and ownership before deciding to transfer ownership.

Do not disable this guard by default when splitting an old app; conflicts may be evidence that the same resource is being reconciled by two sources.

## 6. Lab: Two Independent Units of Change in the Same Repository

### 6.1. Goal and Prerequisites

The lab uses two Applications, two projects, and two namespaces. Each app has only one ConfigMap to observe scope; in real systems an Application can contain many related objects.

| Component | Illustrative value |
| --- | --- |
| Repository | `https://git.example.com/platform/scope-demo.git` |
| Kubernetes context | `gitops-lab` |
| Argo CD namespace | `argocd` |
| Argo CD CLI context | `lab-control` |
| Orders Application | `scope-orders-lab` |
| Notifications Application | `scope-notifications-lab` |
| Orders namespace | `scope-orders-lab` |
| Notifications namespace | `scope-notifications-lab` |

You need a running Argo CD, a readable repository, and admin privileges to seed two projects/Applications. Replace URLs/contexts with real values. Namespaces/resources must be dedicated lab resources not belonging to other apps. This exercise does not deploy Pods or verify real service readiness.

Repository structure:

```text
scope-demo/
├── apps/
│   ├── orders/
│   │   └── configmap.yaml
│   └── notifications/
│       └── configmap.yaml
└── control/
    ├── projects.yaml
    ├── orders-app.yaml
    └── notifications-app.yaml
```

`control/` is governed through a separate seed workflow. No Application points to the repository root or scans `control/`.

### 6.2. Create Two Small Workloads

`apps/orders/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  labels:
    learning.example.com/lab: application-scope
    learning.example.com/service: orders
data:
  release: v1
  requestTimeout: "3s"
```

`apps/notifications/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: notification-settings
  labels:
    learning.example.com/lab: application-scope
    learning.example.com/service: notifications
data:
  release: v1
  batchSize: "20"
  retryDelay: "5s"
```

Commit, review, and push both manifests. Retrieve the full SHA on remote, call it `C1`:

```powershell
git fetch origin
git rev-parse origin/main
```

Applications in the next step pin this SHA. The symbol `C1` is for explanation only; replace placeholders with a real fetchable commit.

### 6.3. Projects Scoped to Specific Destinations

Create `control/projects.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: scope-orders-lab
  namespace: argocd
spec:
  description: Pham vi ConfigMap cua orders trong lab
  sourceRepos:
    - https://git.example.com/platform/scope-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: scope-orders-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: scope-notifications-lab
  namespace: argocd
spec:
  description: Pham vi ConfigMap cua notifications trong lab
  sourceRepos:
    - https://git.example.com/platform/scope-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: scope-notifications-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Both projects allow the same repository, but have different destinations and permit only ConfigMaps. Therefore, this does not isolate Git writers per path; Git permissions/reviews must still be governed. Namespaces are prepared outside the Applications because the projects do not permit creating Namespaces.

`https://kubernetes.default.svc` in the lab selects the cluster hosting Argo CD. If using another cluster, change the server and verify registration/connectivity accordingly.

### 6.4. Applications Read Only Their Exact Workload Directories

`control/orders-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scope-orders-lab
  namespace: argocd
  labels:
    learning.example.com/lab: application-scope
spec:
  project: scope-orders-lab
  source:
    repoURL: https://git.example.com/platform/scope-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/orders
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: scope-orders-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

`control/notifications-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scope-notifications-lab
  namespace: argocd
  labels:
    learning.example.com/lab: application-scope
spec:
  project: scope-notifications-lab
  source:
    repoURL: https://git.example.com/platform/scope-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/notifications
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: scope-notifications-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Replace the URL and both placeholders with the real value `C1`. Neither app enables automated sync/prune so each change can be observed. No finalizer is set in the samples; deletion behavior must still be checked against live state and how deletion is invoked.

The commit containing control files can come after `C1`: the apps read workloads at snapshot `C1`, so there is no issue of having to embed a commit's own SHA inside itself. In systems where App of Apps/ApplicationSet already owns these apps, put manifests into that flow rather than applying a competing copy.

## 7. Inspect Inventory Before Deploying

### 7.1. Create the Lab Scope

Confirm context and resource names first:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab -n argocd get applications.argoproj.io
```

Only create namespaces once you are sure they belong to an unused lab scope:

```powershell
kubectl --context gitops-lab create namespace scope-orders-lab
kubectl --context gitops-lab create namespace scope-notifications-lab
```

If namespaces already exist, verify ownership/contents instead of deleting them just to rerun commands. From the repository directory, review and apply the control configuration:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/projects.yaml
kubectl --context gitops-lab -n argocd apply -f control/orders-app.yaml
kubectl --context gitops-lab -n argocd apply -f control/notifications-app.yaml
```

For private repositories, Argo CD needs appropriate read credentials configured; do not place tokens in sample manifests. `kubectl --context` and `argocd --argocd-context` select two different connection types.

### 7.2. Cross-Check Specs and Rendered Manifests

Refresh, inspect manifests, and diff each app:

```powershell
argocd app get scope-orders-lab --refresh --argocd-context lab-control
argocd app manifests scope-orders-lab --argocd-context lab-control
argocd app diff scope-orders-lab --argocd-context lab-control
argocd app get scope-notifications-lab --refresh --argocd-context lab-control
argocd app manifests scope-notifications-lab --argocd-context lab-control
argocd app diff scope-notifications-lab --argocd-context lab-control
```

Expected inventory table:

| Application | Group/kind | Resource name | Target namespace | Must not contain |
| --- | --- | --- | --- | --- |
| Orders | core/ConfigMap | `orders-settings` | `scope-orders-lab` | Notification, Application, Namespace, platform resources |
| Notifications | core/ConfigMap | `notification-settings` | `scope-notifications-lab` | Orders, Application, Namespace, platform resources |

Manifest output lacks `metadata.namespace` in the example; the effective namespace must be verified against the Application destination and resource status. Do not look only at the ConfigMap name while ignoring namespace/server.

You can inspect the inventory Argo CD evaluates using PowerShell:

```powershell
$ordersApp = argocd app get scope-orders-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$ordersApp.status.resources | Select-Object group, kind, namespace, name, status
$notifyApp = argocd app get scope-notifications-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$notifyApp.status.resources | Select-Object group, kind, namespace, name, status
```

Each app must have only its own resource. Live specs must use the exact project, path, SHA `C1`, and destination. With new namespaces, the diff should only create the corresponding ConfigMap; if you see deletions or adoption of existing resources, stop to verify ownership.

The diff command may return a non-zero exit code when differences exist; read the message to distinguish that from render/connection errors. Syntactically valid manifest output can still violate business scope.

## 8. Initial Sync and Recording Baseline

Set the real SHA `C1`, then sync explicitly:

```powershell
$configC1 = 'REPLACE_WITH_CONFIG_COMMIT_C1'
argocd app sync scope-orders-lab --revision $configC1 --argocd-context lab-control
argocd app wait scope-orders-lab --sync --timeout 120 --argocd-context lab-control
argocd app sync scope-notifications-lab --revision $configC1 --argocd-context lab-control
argocd app wait scope-notifications-lab --sync --timeout 120 --argocd-context lab-control
```

Do not run while placeholders remain. If a timeout occurs, read conditions/operations rather than blindly retrying sync.

Read live data:

```powershell
kubectl --context gitops-lab -n scope-orders-lab get configmap orders-settings -o jsonpath='{.data}'
kubectl --context gitops-lab -n scope-notifications-lab get configmap notification-settings -o jsonpath='{.data}'
```

Expect orders `release=v1, requestTimeout=3s`; notifications `release=v1, batchSize=20, retryDelay=5s`. After refreshing, both apps should be `Synced` at the pinned revision.

Save notification state in your PowerShell session for later comparison:

```powershell
$notifyBefore = kubectl --context gitops-lab -n scope-notifications-lab get configmap notification-settings -o json | ConvertFrom-Json
$notifyBefore.metadata.uid
$notifyBefore.data
```

UID helps detect whether the resource was recreated, while data detects whether configuration changed. Do not rely on `resourceVersion` alone as evidence that business content is unchanged, because metadata or other operations can also increment resourceVersion.

## 9. Modify Orders and Prove Notifications Is Untouched

### 9.1. Modify Only Orders' Source

Edit `apps/orders/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  labels:
    learning.example.com/lab: application-scope
    learning.example.com/service: orders
data:
  release: v2
  requestTimeout: "5s"
```

Keep the notifications file unchanged. Review the Git diff, commit, and push; call the new workload/config SHA `C2`.

```powershell
git diff -- apps
git fetch origin
git rev-parse origin/main
```

While apps still pin `C1`, publishing `C2` does not change either app's desired revision yet. Next, edit only `control/orders-app.yaml` so `spec.source.targetRevision` points to SHA `C2`, review, and apply via the exact source owning the orders Application.

For the standalone seeded lab:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/orders-app.yaml
```

Do not change the notifications app, project, or destination. If the Application is managed by a parent/ApplicationSet, update the parent/set source instead; do not use manual apply to create a temporary change that will be overwritten.

### 9.2. Check Both Sides Before Syncing

Refresh/diff for orders must show only the two intended data fields; notifications must have no diff:

```powershell
argocd app get scope-orders-lab --refresh --argocd-context lab-control
argocd app diff scope-orders-lab --argocd-context lab-control
argocd app get scope-notifications-lab --refresh --argocd-context lab-control
argocd app diff scope-notifications-lab --argocd-context lab-control
```

Beyond data, cross-check source/path/destination and live inventory:

| App | Desired revision | Resource inventory | Expected behavior |
| --- | --- | --- | --- |
| Orders | `C2` | Only `orders-settings` in orders namespace | OutOfSync before sync |
| Notifications | `C1` | Only `notification-settings` in notifications namespace | Remains Synced |

If orders shows notification, a cluster-scoped resource, or an unexpected new name, do not sync just because the edit to the orders file looked small. Rendered output and inventory are the actual set of resources the operation can touch.

### 9.3. Sync Only Orders and Verify

```powershell
$configC2 = 'REPLACE_WITH_CONFIG_COMMIT_C2'
argocd app sync scope-orders-lab --revision $configC2 --argocd-context lab-control
argocd app wait scope-orders-lab --sync --timeout 120 --argocd-context lab-control
kubectl --context gitops-lab -n scope-orders-lab get configmap orders-settings -o jsonpath='{.data}'
$notifyAfter = kubectl --context gitops-lab -n scope-notifications-lab get configmap notification-settings -o json | ConvertFrom-Json
$notifyAfter.metadata.uid -eq $notifyBefore.metadata.uid
$notifyAfter.data
```

Orders must show `v2`/`5s`. Notification's UID must remain identical in a lab with no external interference, and data remains `v1`/`20`/`5s`. After refreshing, notifications stays on SHA `C1`, and orders is on `C2`.

This is evidence of a properly scoped change at the lab Kubernetes layer. For real applications, rollout and functional checks are still required; an updated ConfigMap does not prove the program reloaded the config or that other services were unaffected indirectly.

If two apps both track the `main` branch instead of separate SHAs, notifications' observed Git revision may advance to `C2` even though notification manifests did not change. In that case, inspect manifests/live data; do not conclude from a shared SHA that notifications released a new version.

## 10. Splitting Applications Does Not Remove All Dependencies

Orders may call notifications' API or share a database. Two independent Applications provide better operational and permission control, yet changing one service can still affect another through protocols, data, network policies, or shared infrastructure.

Distinguish:

| Scope | Example | Evidence to inspect |
| --- | --- | --- |
| Git scope | A file or overlay modified | Git diff and source dependencies |
| Render scope | Resources whose output changes due to the edit | Manifests at actual app/revision |
| Management scope | Set of resources belonging to an Application | Inventory and resource tracking |
| Runtime scope | Components affected by new behavior | Contracts, dependencies, rollouts, and business checks |

A one-line PR changing a shared ConfigMap can affect multiple consumers. Conversely, a PR updating many files of the same service can still be a cleanly scoped change.

Dependencies must be documented and verified separately. Sync waves order resources within one Application's operation; they do not automatically form a complete dependency graph across independent Applications. See [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

If CRDs/operators must deploy before Custom Resources, plan how to confirm controller/CRD readiness. If API compatibility is needed between two services, use appropriate contract evolution and rollout practices; merging them into one Application does not make two rollouts atomic.

## 11. Do Not Use Selective Sync to Paper Over a Bad Boundary

| Mechanism | Purpose | Limitation to remember |
| --- | --- | --- |
| Splitting Applications | Separates ownership, policies, operations, and lifecycles | Still must manage runtime/dependencies |
| Selecting specific resources to sync | Resource-scoped operation within one app | Does not create separate permissions/lifecycles per resource group |
| `ApplyOutOfSyncOnly=true` | Applies only OutOfSync resources when syncing an app | Does not alter app resource membership or prune scope |
| Source include/exclude | Selects files to render | Does not check business relationships or Git permissions |

Selective sync by picking resources in the UI/CLI does not run hooks and is not recorded as a full sync in history for rollback via that history. Therefore, a deployment workflow that constantly relies on remembering "pick only these three objects, skip all the rest" is a sign to revisit Application structure. See [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

`ApplyOutOfSyncOnly` is a different option. Per current documentation, sync hooks still run and the operation is recorded in history. It helps reduce unnecessary applies, but does not turn a broad Application into independent release units. `FailOnSharedResource` is likewise only a guard detecting resources managed by another app. See [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Do not set ignore differences across entire directories/broad datasets just to keep an app displaying Synced. If a field is managed by another controller, document field ownership and configure a precise ignore scope. If a resource does not belong to this service, revisit its source and ownership.

## 12. Splitting an Existing Large Application

The lab created two new apps, so there was no ownership transfer. In running systems, moving files between folders or renaming an Application can make the old app want to prune resources while the new app wants to adopt the same resources. A dedicated handover plan is required.

### 12.1. Inventory Before Migrating

For each resource, record at least:

```text
cluster, group, kind, namespace, name, UID
Currently owning Application
Intended receiving Application
Current source/revision and target source/revision
Data lifecycle, ownerReferences, relevant finalizers
```

Do not dump Secret values to build the inventory. Classify per-service resources, shared resources, and controller-generated resources. Resources generated by a Deployment/operator are not necessarily manifests to copy directly into the new app.

Render the new app and compare identities/specs against live state. If the goal is solely handing over management ownership, avoid changing names, namespaces, images, and schemas in the same batch. Separating ownership changes from behavioral changes helps isolate root causes when issues occur.

### 12.2. Check the Active Resource Tracking Mechanism

Argo CD supports tracking by annotation, label, or annotation+label; actual configuration may vary by environment. With annotation tracking, `argocd.argoproj.io/tracking-id` holds app info and resource identity. When using tracking labels, you must know the exact configured label key. See [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Read the relevant configuration keys rather than altering the entire Argo CD ConfigMap for a migration:

```powershell
$argoConfig = kubectl --context gitops-lab -n argocd get configmap argocd-cm -o json | ConvertFrom-Json
$argoConfig.data.'application.resourceTrackingMethod'
$argoConfig.data.'application.instanceLabelKey'
$argoConfig.data.installationID
```

If keys are unset, verify your installed version's defaults and live metadata; do not infer from a guide for another version. Ordinary application label names are not necessarily the active tracking field.

### 12.3. Conditions for a Controlled Handover

A sequence must be tailored to your version and Application-owning tool:

1. Approve the list of resources to transfer and how to recover if handover does not complete.
2. Pause sources capable of triggering sync/prune on the old app, new app, and parent/ApplicationSet; confirm active operations have finished.
3. Prepare the new app's source with identical identities/specs, with automation still disabled.
4. Remove resources from the old app's desired state per plan, keeping the old app blocked from syncing/pruning during the handover window.
5. Transfer tracking/ownership of only approved resources using your environment's procedure, then sync the new app and verify.
6. Refresh both sides' inventories, confirming the old app no longer marks resources for pruning and the new app manages them cleanly.
7. Re-enable automation only after checking UIDs, data, health, and rollback path.

Step 5 is not a command deleting all labels/annotations. For instance, in an environment verified to use annotation tracking, the procedure may require removing the old tracking annotation on specific resources while the old app is blocked from reconciling, so the new app establishes its tracking. With tracking labels/custom keys or multiple Argo CD instances, follow the corresponding procedure. Do not strip selector labels, ownerReferences, or managedFields to "clean up" in bulk.

If `FailOnSharedResource` blocks the new app, that is a checkpoint to verify old tracking and the freeze state. Do not disable the system-wide guard by default and let two apps write the same resource. Even a deleted old app can leave tracking metadata on resources; an Application name disappearing from the list does not by itself prove ownership handover succeeded.

For stateful resources or complex controllers, rehearse in an equivalent environment first. If you cannot guarantee the handover window, choose a migration plan with an acceptable downtime/recovery window rather than hoping a folder move is harmless.

### 12.4. Prune and Cascade Must Be Evaluated Separately

Disabling automated prune does not prevent someone from invoking a manual sync with prune or a cascading Application deletion. If adding `Prune=false`/confirmation safeguards during migration, confirm they are active on the right resource/layer before changing sources.

Per Argo CD documentation, deleting an app via CLI cascades by default; `--cascade=false` preserves resources. Resource deletion finalizers and tracking metadata are two different concepts: keeping workloads after deleting an app does not mean the new app has taken over managing them. See [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

When rolling back a migration, first stop the new app from reconciling before restoring sources/tracking to the old app per plan. Do not turn both sides on and let them fight to push resources toward two different desired states.

## 13. Scope Checks in Review and CI Workflows

A configuration review should be able to answer:

- Which Applications are affected directly or via shared bases/charts/values?
- Which resources are added, modified, or deleted in rendered output, and are destinations right?
- Are there new cluster-scoped resources, Namespaces, CRDs, or RBAC permissions?
- Are there duplicate identities across Applications?
- Does a source path/pattern change expand inventory?
- On rollback, which resources will change and which must remain intact?

A pipeline can render affected Applications and compare identity lists by cluster/group/kind/namespace/name. If a manifest lacks a namespace, compute the effective namespace from destination and kind characteristics; do not treat two resources in different namespaces as duplicates just because they share a name.

Checking modified paths is an input for selecting render scope, not final proof. Editing a base or library chart can affect many apps; editing policies or bootstrap can affect management privileges. Record the set of affected apps so reviewers see propagation clearly.

A good PR might explicitly state:

```text
Application: scope-orders-lab
Source: C1 -> C2, path apps/orders
Expected resource changed: ConfigMap orders-settings in orders namespace
Data: release v1 -> v2, timeout 3s -> 5s
No identity changes or added/deleted resources
Observed evidence: notifications retained UID and prior data in lab
Rollback: return orders to approved revision, check diff before sync
```

In real systems, supplement with appropriate runtime checks. Do not turn this template into a promise that an application change cannot affect its consumers.

## 14. Signs You Should Revisit Application Structure

| Sign | Question to resolve |
| --- | --- |
| Multiple teams must coordinate every sync of one app | Do these resources genuinely need the same lifecycle? |
| Constantly using selective sync to avoid unrelated parts | Should release units be split? |
| An app needs cluster-wide permissions for a single object | Does that object belong to a separate platform flow? |
| Deleting one service risks deleting shared resources | Are ownership and retirement policies right? |
| Any base change creates diffs across every product | Are shared parts versioned/rolled out with proper scope? |
| Multiple apps declare the same resource | Who is the sole owner and how do consumers use it? |
| Dashboard shows one giant app as Degraded | Are separate status/operations needed for independent parts? |
| Splitting so many apps that every file is one app | Are co-lifecycle components overly fragmented? |

Resource count is only an operational signal. An app with many resources sharing one responsibility and lifecycle can make more sense than an app with a few resources mixing platform privileges and business workloads.

## 15. Completion and Lab Cleanup

You reach the goal when you demonstrate:

- Each Application renders and manages only its own ConfigMap at the approved destination.
- Both projects prevent workloads from creating resources outside granted kinds/namespaces.
- Orders moves from `C1` to `C2`; notifications stays on `C1` and keeps its data/UID in the lab.
- You can explain why narrowing paths, splitting Applications, and restricting projects are complementary layers.
- You distinguish selective sync from `ApplyOutOfSyncOnly` and from lifecycle-unit design.
- When splitting a running app, you have a plan for prune, tracking, and ownership transfer.

When cleaning up the lab, check what owns the Applications to avoid recreation. Decide explicitly whether to keep or delete workloads, inspect live finalizers, and use the matching deletion mode. Once both apps have stopped managing them and no source recreates them, clean up only the two lab-owned ConfigMaps. Do not delete namespaces containing other resources or shared Git/cluster credentials. Projects should only be removed when no apps still use them.