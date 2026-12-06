# Applying App of Apps for a Governed Bootstrap Scope

App of Apps uses one Application to manage the manifests of other Applications. A root Application can set up an initial set of platform applications for a cluster, while each child Application continues reconciling its own workload. This organization is useful when the bootstrap scope is clear, the number of components is finite, and the configuration source is controlled by the administrative team.

The most important point is permissions: a change in the parent Application's repository can alter the project, source, and destination of child Applications. Bootstrap must therefore be treated as system control configuration. This lesson builds a root that manages only two child Applications, separates workload permissions from bootstrap permissions, and observes each sync layer separately.

## 1. When to Use App of Apps?

Suitable when you want to:

- Declare a set of foundational Applications with stable names and scope.
- Route adding, editing, or removing Applications through administrative team reviews.
- Store reproducible bootstrap configuration with explicit source revisions and policies.
- Keep workload lifecycles separate per Application rather than stuffing all resources into one app.

Argo CD's documentation currently recommends ApplicationSet, especially the cluster generator, for many bootstrapping scenarios; App of Apps is an alternative pattern. When generating a large number of Applications from inventory/cluster labels, evaluate ApplicationSet. This lesson focuses on a small, directly governed bootstrap set. See [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

App of Apps cannot install Argo CD itself onto a cluster that does not yet have a controller simply by creating a root Application. An initialization step outside that reconciliation loop is needed: install Argo CD, prepare required permissions/connections, and then create root. If Argo CD later self-manages its installation, that is an additional operational scope requiring its own recovery plan.

## 2. Management Tree and Two Layers of Desired State

```mermaid
flowchart TD
    S[Administrator creates root Application] --> R[Root Application]
    G[Protected bootstrap repository] --> R
    R --> A[Child Application A]
    R --> B[Child Application B]
    W[Workload repository] --> A
    W --> B
    A --> X[Workload resources A]
    B --> Y[Workload resources B]
```

In this tree:

| Layer | What is the desired state? | What does sync change? |
| --- | --- | --- |
| Root | `Application` manifests of child apps | Creates/updates or prunes Applications managed by root |
| Child app | Kubernetes manifests of the workload | Creates/updates or prunes workload resources |
| Runtime | Actual controller/Pod/service state | Depends on the workload, cluster, and respective controllers |

Syncing root does not mean recursively invoking sync for every child app. If a child app does not have automated sync enabled, root can successfully create the child Application while the workload remains undeployed.

Conversely, if a child app has automated sync enabled, root updating its source revision can lead to a subsequent workload deployment. That belongs to the child app's reconciliation loop, with its own permissions, sync windows, and errors.

The parent-child relationship is manifest management through Argo CD resource tracking. You should not assume it always equals a chain of Kubernetes `ownerReferences` automatically deleting all descendants. Deletion lifecycles also depend on pruning, finalizers, and how deletion is invoked.

## 3. How Must the Bootstrap Scope Be Governed?

### 3.1. The Parent Source Carries Administrative Privileges

Argo CD documentation defines App of Apps as an administrator tool: the ability to create Applications in arbitrary projects is an administrative capability, and a project permitted to target the namespace where Argo CD is installed holds admin-equivalent power. Reviewers must pay special attention to the `spec.project` field of child apps. See [App Of Apps Pattern](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/#app-of-apps-pattern-alternative).

Design implications:

- Only trusted people/bots may write or merge into the bootstrap source used by root.
- Protect root manifests, child Applications, pipelines generating manifests, and files used to render them.
- Treat changes to `project`, `repoURL`, `targetRevision`, `path`, destination, sync policy, and finalizers as control-plane changes.
- Do not allow untrusted users to pass project/destination/repository directly into bootstrap templates.
- Do not point root at an experimental branch that untrusted pipelines can modify.

These measures must be enforced via Git permissions, mandatory reviews, and platform policies. An `admin-only` label or a `platform/` folder name does not automatically create a permission restriction.

### 3.2. Parent Project and Child Project Serve Different Roles

In the lab:

| Project | Used for | Allowed destination | Allowed resource kinds |
| --- | --- | --- | --- |
| `bootstrap-root-lab` | Root Application | `argocd` namespace on lab cluster | `argoproj.io/Application` |
| `bootstrap-workloads-lab` | Two child Applications | `bootstrap-managed-lab` namespace | `ConfigMap` |

The root project restricts the sources and resource kinds that root directly manages. It **does not verify on your behalf that every `spec` field inside a child Application is safe**. For instance, an Application manifest still has the right kind even if its inner project field is edited to a broader project.

The workload project restricts sources, destinations, and kinds for apps using it. Do not grant the workload project access to the `argocd` namespace. See [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

If the organization needs enforcement on Application names, selected projects, or destinations inside child Applications, add appropriate policy/admission checks and CI validations. The kind list in an AppProject is not a policy inspecting all nested fields inside a Custom Resource.

### 3.3. A Resource Should Have One Reconciliation Owner

A child Application should not simultaneously have the same fields modified by root, an ApplicationSet, and another apply tool. Similarly, avoid having two child apps manage the same workload group/kind/namespace/name.

Root names, child app names, and source paths should remain stable. Renaming an Application is not a routine revision upgrade; it can turn a config change into adding a new app and dropping the old one, raising ownership and workload deletion questions.

Keep the bootstrap tree shallow when possible. Many nested root layers make tracing permissions, revisions, and deletion impact harder. One root for a clear administrative scope is usually easier to operate than a deep tree built solely to mirror an org chart.

## 4. Narrowly Scoped Lab Design

### 4.1. Prerequisites

You need a lab cluster with Argo CD installed, working Application/AppProject CRDs, accessible Git repositories, and an admin account with bootstrap permissions. This exercise does not create clusters, re-register credentials, or reinstall Argo CD.

Illustrative values:

| Component | Value |
| --- | --- |
| Kubernetes context | `gitops-lab` |
| Argo CD namespace | `argocd` |
| Argo CD CLI context | `lab-control` |
| Bootstrap repository | `https://git.example.com/platform/platform-bootstrap.git` |
| Workload repository | `https://git.example.com/platform/bootstrap-demo-workloads.git` |
| Root Application | `bootstrap-root-lab` |
| Child Applications | `bootstrap-demo-a`, `bootstrap-demo-b` |
| Workload namespace | `bootstrap-managed-lab` |

Replace URLs/contexts with real lab values. `https://kubernetes.default.svc` in the Applications selects the cluster running Argo CD. If using a remote cluster, update destinations and project permissions accordingly.

The lab only deploys two ConfigMaps containing no secrets; there are no Pods, databases, or shared resources to delete. Names must not already belong to other apps. The `kubectl --context` flag selects the Kubernetes context, while `argocd --argocd-context` selects the Argo CD CLI connection.

Check the environment:

```powershell
kubectl --context gitops-lab -n argocd get applications.argoproj.io
kubectl --context gitops-lab -n argocd get appprojects.argoproj.io
argocd cluster list --argocd-context lab-control
```

If using private repositories, configure read access for both repositories using your platform mechanism. Do not put Git tokens, kubeconfigs, or passwords in sample repositories.

### 4.2. Separate Three File Areas

Bootstrap repository:

```text
platform-bootstrap/
├── seed/
│   ├── projects.yaml
│   └── root.yaml
└── roots/
    └── lab/
        ├── child-a.yaml
        └── child-b.yaml
```

Workload repository:

```text
bootstrap-demo-workloads/
└── workloads/
    ├── a/
    │   └── configmap.yaml
    └── b/
        └── configmap.yaml
```

Assignment:

- `seed/`: administrators initialize projects and root; root does not read this directory.
- `roots/lab/`: root reads exactly two child Applications; does not contain root self-managing itself.
- `workloads/a`, `workloads/b`: each child app reads its own resources.

Do not point root at the repository root and enable recursive scanning to auto-discover everything. That could pull in seed, workloads, or YAML files outside the bootstrap scope.

## 5. Create Workload Source and Pin W1

In the workload repository, `workloads/a/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: bootstrap-demo-a
  labels:
    learning.example.com/lab: managed-bootstrap
data:
  component: a
  release: v1
```

`workloads/b/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: bootstrap-demo-b
  labels:
    learning.example.com/lab: managed-bootstrap
data:
  component: b
  release: v1
```

Do not hardcode a namespace in these two manifests so the child apps use the prepared target namespace. The two apps manage differently named ConfigMaps, so they do not contend over the same resource.

Commit, review, and push the workload. Get the full SHA of the approved commit from remote, call it `W1`:

```powershell
git fetch origin
git rev-parse origin/main
```

Run in the workload repository after changes have merged. In the manifests below, replace `REPLACE_WITH_WORKLOAD_COMMIT_SHA` with the real SHA `W1`. Do not use the symbol `W1` as a fake branch or run while placeholders remain.

## 6. Declare Two Child Applications

In the bootstrap repository, `roots/lab/child-a.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bootstrap-demo-a
  namespace: argocd
  labels:
    learning.example.com/bootstrap: managed-lab
spec:
  project: bootstrap-workloads-lab
  source:
    repoURL: https://git.example.com/platform/bootstrap-demo-workloads.git
    targetRevision: REPLACE_WITH_WORKLOAD_COMMIT_SHA
    path: workloads/a
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: bootstrap-managed-lab
  syncPolicy: {}
```

`roots/lab/child-b.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bootstrap-demo-b
  namespace: argocd
  labels:
    learning.example.com/bootstrap: managed-lab
spec:
  project: bootstrap-workloads-lab
  source:
    repoURL: https://git.example.com/platform/bootstrap-demo-workloads.git
    targetRevision: REPLACE_WITH_WORKLOAD_COMMIT_SHA
    path: workloads/b
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: bootstrap-managed-lab
  syncPolicy: {}
```

Replace both revisions with `W1` and URLs with real sources. These folders hold plain manifests; do not place `Chart.yaml` or `kustomization.yaml` here when `source.directory` is selected.

Two namespaces must be distinguished:

| Field | Meaning |
| --- | --- |
| `metadata.namespace: argocd` of child Application | Where the Application object is stored for Argo CD to manage |
| `spec.destination.namespace: bootstrap-managed-lab` of child Application | Where the child app deploys the ConfigMap |

The lab declares no resource deletion finalizer on root or child apps, and enables no automated sync/prune. This helps observe each step, but is not a mechanism preventing all deletion paths. Before cleanup, still check live finalizers and verify the behavior of the chosen delete operation.

Review, then commit/push both child Applications. Call the bootstrap SHA containing these files `R1`.

## 7. Seed Projects and Root Application

### 7.1. Two Projects with Different Direct Permissions

Create `seed/projects.yaml` in the bootstrap repository:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: bootstrap-root-lab
  namespace: argocd
spec:
  description: Root bootstrap duoc nhom quan tri so huu
  sourceRepos:
    - https://git.example.com/platform/platform-bootstrap.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: Application
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: bootstrap-workloads-lab
  namespace: argocd
spec:
  description: Workload ConfigMap cua lab bootstrap
  sourceRepos:
    - https://git.example.com/platform/bootstrap-demo-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: bootstrap-managed-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

The root project only allows root to apply Applications, not directly create AppProjects/Secrets/Deployments. This narrows the example's direct scope; root still belongs to the administrative domain because it can manage Applications in the Argo CD namespace.

The workload project has no permission to create Applications or manage the `argocd` namespace. Nor does it allow creating Namespaces, so the lab namespace is prepared separately by the administrator.

### 7.2. Root Reads Only the Path Containing Child Apps

Create `seed/root.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bootstrap-root-lab
  namespace: argocd
  labels:
    learning.example.com/bootstrap: root-lab
spec:
  project: bootstrap-root-lab
  source:
    repoURL: https://git.example.com/platform/platform-bootstrap.git
    targetRevision: REPLACE_WITH_BOOTSTRAP_COMMIT_SHA
    path: roots/lab
    directory:
      recurse: false
      include: '*.yaml'
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Replace `targetRevision` with SHA `R1`. Root does not automatically move its pin when the branch receives new commits; to use a new bootstrap snapshot, seed/root must be updated via the administrative workflow. Pinning a SHA fixes that source's Git contents; see [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

`directory.recurse: false` and the narrow path limit the set of files read. They are render source selections, not an ACL against someone with permission to edit root. Directory sources are for plain manifests; see [Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

`FailOnSharedResource=true` fails a sync if it detects a resource already managed by another Application, helping catch ownership conflicts. It does not replace access control or block external tools from modifying resources. See [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

The commit containing `seed/root.yaml` can come after `R1`. There is no requirement to create a commit that predicts its own SHA: root will read `roots/lab` at `R1`, while the seed file simply references that already-existing snapshot.

## 8. Bootstrap and Inspect Root Before Syncing

### 8.1. Create the Approved Seed

After confirming the workload namespace does not belong to another system:

```powershell
kubectl --context gitops-lab create namespace bootstrap-managed-lab
```

If the namespace already exists, verify ownership and contents before using it. Do not delete the namespace just to rerun sample commands.

From the bootstrap repository root, after reviewing the seed files:

```powershell
kubectl --context gitops-lab -n argocd apply -f seed/projects.yaml
kubectl --context gitops-lab -n argocd apply -f seed/root.yaml
```

This is an initialization step carried out by an administrator. If the organization already has a tool owning projects/root, route the change through that flow; do not simultaneously use two tools reconciling the same resources.

At this point root exists, but child apps do not need to exist yet. Root does not have automated sync enabled. Read the live spec:

```powershell
$root = kubectl --context gitops-lab -n argocd get application bootstrap-root-lab -o json | ConvertFrom-Json
[pscustomobject]@{
  Project = $root.spec.project
  Repository = $root.spec.source.repoURL
  Revision = $root.spec.source.targetRevision
  Path = $root.spec.source.path
  Server = $root.spec.destination.server
  Namespace = $root.spec.destination.namespace
  Finalizers = ($root.metadata.finalizers -join ',')
}
```

Results must show the root project, bootstrap repository, SHA `R1`, path `roots/lab`, and destination namespace `argocd`. If values differ, fix them via the source owning root before proceeding.

### 8.2. Inspect Manifests Root Will Apply

```powershell
argocd app get bootstrap-root-lab --refresh --argocd-context lab-control
argocd app manifests bootstrap-root-lab --argocd-context lab-control
argocd app diff bootstrap-root-lab --argocd-context lab-control
```

The manifest output must contain exactly two `Application` objects:

| Name | Object namespace | Child project | Workload revision | Workload path |
| --- | --- | --- | --- | --- |
| `bootstrap-demo-a` | `argocd` | `bootstrap-workloads-lab` | Real `W1` | `workloads/a` |
| `bootstrap-demo-b` | `argocd` | `bootstrap-workloads-lab` | Real `W1` | `workloads/b` |

Both have destination namespace `bootstrap-managed-lab`, no auto-sync enabled, and no finalizer in the sample manifests. Root output must not contain root, AppProjects, Secrets, Namespaces, or ConfigMaps.

If the diff reports deleting or modifying pre-existing Applications, stop to verify ownership. The fresh lab expects only adding two child apps. An exit code indicating a diff must be distinguished from render/connection errors by reading the message content.

## 9. Syncing Root and Syncing Children Are Two Steps

### 9.1. Root Creates Child Applications

Set the real bootstrap SHA `R1` and start the operation:

```powershell
$bootstrapR1 = 'REPLACE_WITH_BOOTSTRAP_COMMIT_SHA'
argocd app sync bootstrap-root-lab --revision $bootstrapR1 --async --argocd-context lab-control
kubectl --context gitops-lab -n argocd get applications.argoproj.io -l learning.example.com/bootstrap=managed-lab
```

Do not run while the variable still holds a placeholder. `--async` returns control once the sync request is submitted; it is not evidence the operation succeeded. Wait for exactly two child apps to appear, then inspect root and each app:

```powershell
argocd app get bootstrap-root-lab --refresh --argocd-context lab-control
argocd app get bootstrap-demo-a --refresh --argocd-context lab-control
argocd app get bootstrap-demo-b --refresh --argocd-context lab-control
```

In an environment without custom health for Applications, root may finish syncing while both child Applications are `OutOfSync` because the ConfigMaps do not exist yet. If the platform already has custom health/gates waiting on child apps, the root operation may still be waiting. Inspect the reason and continue syncing children per the designed policy; do not strip system-wide health checks just to make the lab display completed.

Before syncing children, verify each app's live spec matches the reviewed project/repository/revision/path/destination. Example:

```powershell
$child = kubectl --context gitops-lab -n argocd get application bootstrap-demo-a -o json | ConvertFrom-Json
[pscustomobject]@{
  Name = $child.metadata.name
  Project = $child.spec.project
  Revision = $child.spec.source.targetRevision
  Path = $child.spec.source.path
  Namespace = $child.spec.destination.namespace
  Sync = $child.status.sync.status
  Operation = $child.status.operationState.phase
}
```

Repeat for `bootstrap-demo-b`. Labels only help locate the set of apps; they do not verify the sources and destinations inside those apps.

### 9.2. Child Apps Deploy Workloads

Inspect each app's diff individually. Output may only create the respective ConfigMap:

```powershell
argocd app diff bootstrap-demo-a --argocd-context lab-control
argocd app diff bootstrap-demo-b --argocd-context lab-control
```

Set the real workload SHA `W1`, then sync:

```powershell
$workloadW1 = 'REPLACE_WITH_WORKLOAD_COMMIT_SHA'
argocd app sync bootstrap-demo-a --revision $workloadW1 --argocd-context lab-control
argocd app wait bootstrap-demo-a --sync --timeout 120 --argocd-context lab-control
argocd app sync bootstrap-demo-b --revision $workloadW1 --argocd-context lab-control
argocd app wait bootstrap-demo-b --sync --timeout 120 --argocd-context lab-control
```

If a timeout occurs, inspect actual conditions and operations instead of blindly retrying sync. For lab ConfigMaps, verify the data:

```powershell
kubectl --context gitops-lab -n bootstrap-managed-lab get configmap bootstrap-demo-a -o jsonpath='{.data}'
kubectl --context gitops-lab -n bootstrap-managed-lab get configmap bootstrap-demo-b -o jsonpath='{.data}'
```

Results must show `component=a, release=v1` and `component=b, release=v1`. Refresh both root and the two child apps, and inspect operation statuses. Bootstrap is only considered complete when both apps have their approved specs, each app has synced its workload at the right revision, and live data sits in the right place.

Do not enable a single selector-based sync command across the whole set just to finish the lab. Targeted syncs help observe and control both layers. When using selector-based automation later, verify the matched set of app names prior to acting.

## 10. Changing Workloads Across Two Revision Layers

### 10.1. Root Pin and Workload Pin Are Independent

| Symbol | Repository | Pinned content |
| --- | --- | --- |
| `R1`, `R2` | Bootstrap | Child Application manifests, including source/path/project/destination/policy |
| `W1`, `W2` | Workload | ConfigMap or workload manifests deployed by child apps |

Root reading bootstrap `R1` does not mean child apps take workload `R1`. The root pin controls Application declarations; child pins control workload contents. Updating one layer while forgetting the other is a common reason for "merged, yet changes aren't showing up."

### 10.2. Upgrade A, Keep B on W1

In the workload repository, change only ConfigMap A:

```yaml
data:
  component: a
  release: v2
```

Leave metadata and ConfigMap B unchanged. Review, commit, push, and record the new workload SHA `W2`. Since A/B still pin `W1`, publishing `W2` does not make them select the new revision yet.

In the bootstrap repository, edit `roots/lab/child-a.yaml`:

```yaml
spec:
  source:
    targetRevision: REPLACE_WITH_WORKLOAD_COMMIT_W2
```

This is only the field to change in the full file, not a standalone manifest to apply. Keep all other fields of A unchanged, and keep B at `W1`. Review, commit, and push the bootstrap change; call it `R2`.

Next, update the pin in `seed/root.yaml` to SHA `R2`, review, and deploy root through the exact seed workflow owning it. Merely merging `R2` onto the branch without updating the root pin will not move root off `R1`.

Refresh and inspect root's manifests/diff. The only allowed change is A's revision moving from `W1` to `W2`; no added/deleted apps, and no changes to project, repository, path, namespace, or server. Then sync root with the real SHA `R2`:

```powershell
$bootstrapR2 = 'REPLACE_WITH_BOOTSTRAP_COMMIT_R2'
argocd app sync bootstrap-root-lab --revision $bootstrapR2 --async --argocd-context lab-control
```

Wait for `bootstrap-demo-a.spec.source.targetRevision` to become `W2` and confirm B remains `W1`. Because child apps do not have auto-sync enabled, ConfigMap A does not change immediately when the app's spec updates.

Inspect A's diff: only `release` from v1 to v2. Sync only A with the real SHA `W2`:

```powershell
$workloadW2 = 'REPLACE_WITH_WORKLOAD_COMMIT_W2'
argocd app sync bootstrap-demo-a --revision $workloadW2 --argocd-context lab-control
argocd app wait bootstrap-demo-a --sync --timeout 120 --argocd-context lab-control
```

Read both ConfigMaps again. A must be v2, B remains v1. The lab does not require modifying B just so every app shares the same revision.

### 10.3. Reverting Requires Editing the Source That Owns the Configuration

To return A to `W1`, create a new bootstrap commit setting A back to SHA `W1`, update the root pin to the new bootstrap commit, review/sync root, and then review/sync A. Keep B and other fields according to current operational decisions.

Editing Application A directly or using History/Rollback on A does not update the manifest managed by root. Root can overwrite A's old config on the next sync. If root has self-heal enabled, live edits may be reverted even sooner.

For incidents affecting the root pin, fix the seed/root owning workflow. For workload-only incidents, still reflect the desired revision in the child app manifest. Manifest rollback does not restore application data or database migrations.

## 11. Understanding Health and Bootstrap Ordering Correctly

### 11.1. Root Synced Does Not Confirm Workloads Are Healthy

Root `Synced` describes whether child Applications match root manifests. Workload health is the assessment result of resources belonging to the child app. These are two different questions.

Argo CD removed built-in health assessment for `argoproj.io/Application` starting in version 1.8. If you want root to use child app health to orchestrate App of Apps, configure an appropriate health customization. The documentation provides a Lua example reflecting child Applications' `status.health`; see [Resource Health: Argo CD App](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#argocd-app).

Do not infer that root being green means all workloads are ready. Even with custom health, check whether that health reflects the current revision or stale data, whether the app is OutOfSync, and whether new operations have been processed.

For real systems, bootstrap completion criteria should directly verify:

- The exact set of child Applications, with proper projects/sources/destinations.
- Each child has processed its approved desired revision.
- Critical resources and dependent controllers are ready.
- Relevant functional checks pass, if bootstrap creates components with runtime impact.

ConfigMaps in the lab help observe data and ownership, not measure a service's readiness.

### 11.2. Sync Waves on Root Do Not Automatically Become a Workload Dependency Graph

You can add a wave annotation to a child Application manifest:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "10"
```

If A is at wave `0` and B is at wave `10`, root will process them in wave order within root's operation. This orders the Application resources root manages. It does not automatically trigger a sync operation for a manual child app, and does not automatically confirm controllers inside A have processed all custom resources.

To use waves to wait on layered bootstrap, design both child sync policies and meaningful health gates. If a gate waits for A to be ready while A cannot auto-sync and no person/automation syncs A, root can wait indefinitely. See [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Operator/CRD example:

1. Install CRDs and operator with approved permissions.
2. Verify CRDs are served and the operator/webhook is ready.
3. Only then deploy dependent Custom Resources.

Merely creating the operator Application before the Custom Resource Application does not prove step 2 is complete. Options skipping dry-run for missing CRDs also do not make the operator ready. This lab uses neither waves nor `argocd-cm` edits; it observes and syncs each app explicitly.

## 12. Automation Policies Must Be Separated by Layer

| Setting | Which scope does it control? | Example consequence |
| --- | --- | --- |
| Root auto-sync | Child Application resources | Child manifest changes can be applied automatically by root |
| Root prune | Applications no longer in root desired state | Child apps removed from the managed set can be deleted |
| Child auto-sync | Child workloads | Newly selected revisions can deploy automatically |
| Child prune | Workloads no longer in child desired state | ConfigMaps/Deployments removed from source can be deleted |
| Root self-heal | Drift in child Application manifests | Manual edits to child can be reverted by root |
| Child self-heal | Drift in workload resources | Manual edits to ConfigMap can be reverted by child |

Enabling auto-sync on root does not simultaneously enable auto-sync on children. Likewise, disabling child auto-sync does not stop root from modifying child specs. Automated sync policies are described in [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

If a temporary incident-handling mode is needed, clarify whether root, child, or both must be paused. A temporary change on a child can be reconciled back by root. Using ignore differences to allow editing a field requires explicit scope, owner, and restoration plan; do not ignore the entire `spec` just to keep root Synced.

Automated sync's prune and `allowEmpty` policies are not a blanket safety lock for all deletion paths. Manual syncs with prune, Application deletion operations, and finalizers are mechanisms that must be evaluated separately.

## 13. Deletion Lifecycles Can Span Multiple Layers

### 13.1. Three Distinct Actions

1. **Removing a child file from Git:** alters root's desired resource set.
2. **Pruning/deleting the child Application object:** removes the child app in Kubernetes/Argo CD.
3. **Deleting the child's workloads:** can occur due to resource deletion finalizers or separate operations.

A root without prune enabled may leave orphaned children behind after files are removed. That child app does not vanish merely because its file is gone from Git.

When a child Application is deleted, the `resources-finalizer.argocd.argoproj.io` finalizer instructs Argo CD to clean up resources managed by that child. Without an appropriate cascade mechanism, workloads may remain. Root and children have separate finalizers, so both layers must be inspected.

General scenarios, assuming no other GC/ownerReference mechanism alters the lifecycle:

| Operation and policy | Child Application | Child workload |
| --- | --- | --- |
| Non-cascading root deletion | Retained | Continues being managed by child |
| Cascade root, child has no deletion finalizer | May be deleted by root | May remain, no longer managed by child |
| Cascade root, child has deletion finalizer | Marked for deletion | Child controller cleans up workload |
| Child removed from Git without pruning root | May still exist | Child continues managing per live spec |
| Child pruned by root | Child receives deletion request | Result depends on child's finalizer/policy |

Inspect live finalizers and inventory before acting. Do not rely on the initial YAML file lacking a finalizer: tooling or operators may have added it later.

### 13.2. How Deletion Is Invoked Can Change Behavior

According to Argo CD documentation, `argocd app delete APPNAME` cascades by default; the `--cascade=false` flag chooses to retain resources managed by the app. When cascade is requested, the CLI may add the resource deletion finalizer automatically. Therefore, you cannot conclude "the manifest lacks a finalizer, so every delete command preserves workloads." See [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Kubernetes `--cascade=orphan` refers to owner references/garbage collection and does not automatically replace Argo CD finalizer handling. If an Application is stuck terminating, check remaining resources, controller permissions, cluster connectivity, and actual errors before stripping finalizers.

If you want extra approval gates for pruning/deletion on certain resources, you can evaluate `Prune=confirm`/`Delete=confirm` depending on version and operational workflow. This is an optional safeguard to verify at the right layer; do not assume it protects every descendant resource. See [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

### 13.3. Retiring an App Should Be a Reviewed Change

Before removing child A from bootstrap:

- Decide whether to retain or clean up workloads.
- List the exact resources A manages and resources holding data that must be kept.
- Check whether child A has finalizers, active operations, or protective policies.
- Update root source/pin via workflow, verifying the review diff affects only child A.
- Perform the chosen prune/delete step and verify both the Application and workloads on destination.

Do not bundle adding a new component and bulk-deleting old components into one hard-to-inspect bootstrap PR. Keep change scopes small enough for reviewers to assess impact and recovery.

## 14. Diagnosing at the Right Layer

| Symptom | Check | Interpretation / remediation |
| --- | --- | --- |
| Root exists but no child | Root source/path/revision, diff, operation, and project permissions | Root may not have synced yet or source fails to render |
| Root reports child app rejected by project | Does root project allow Applications in Argo CD namespace? | Update governance policy with review; do not switch to broad project arbitrarily |
| Child exists but no ConfigMap | Child sync policy, diff, and operation | Root creating child does not mean child has synced workloads |
| Root Synced, child ComparisonError | Child's repository/path/revision and credentials | Root applied child manifest; workload error belongs to child/child source |
| Root waiting in wave | Health customization and status of apps in earlier wave | Check whether gate can progress under current sync policy |
| Manual child edit gets reverted | Root self-heal or new root operation | Update manifest/pin in root source owning the config |
| Pushed R2 but root still reconciles R1 | Live pin and owning workflow of `seed/root.yaml` | Update pin with review; new branch commits do not bypass SHA pin |
| Pushed W2 but child still on W1 | Revision in child manifest and root pin | Update both layers per promotion plan |
| Sync reports shared resource | Resource tracking and other Application owning it | Resolve ownership; do not disable guards just to apply |
| Deleted child reappears | Child still in root source; root auto-sync/self-heal | Retire via owning source before deleting live |
| Root gone but child still running | Root deletion mode and finalizer used | May be expected retention mode; verify owner and ongoing management plan |
| Application stuck Terminating | Finalizers, permissions, cluster connectivity, remaining resources | Fix root cause before choosing to strip cascade protection |

When reporting investigation details, state root/child names, Application namespace, workload cluster/namespace, root revision, child revision, and current operations. Never dump Secrets or full credentials to prove connectivity.

## 15. Deliberate Lab Cleanup

You can keep the lab to test revision updates. If cleaning up, first determine whether a higher-level source recreates root and stop the recreation loop through that source. The sample lab has no root self-managing itself.

To remove management while keeping workloads before cleaning up individual resources, after confirming the exact three lab apps, explicitly use non-cascading mode:

```powershell
argocd app delete bootstrap-root-lab --cascade=false --argocd-context lab-control
argocd app delete bootstrap-demo-a --cascade=false --argocd-context lab-control
argocd app delete bootstrap-demo-b --cascade=false --argocd-context lab-control
```

This is an optional cleanup step, performed only after verifying ownership and ensuring no source recreates them. Confirm the three Applications are gone and both ConfigMaps remain without belonging to other apps before deleting by exact name:

```powershell
kubectl --context gitops-lab -n bootstrap-managed-lab delete configmap bootstrap-demo-a bootstrap-demo-b
```

Do not delete the namespace just to clean up two ConfigMaps if other resources live in it. Both AppProjects should only be removed after confirming no Applications still use them. Keep shared repository/cluster credentials per platform policy.

## 16. Completion Evidence

The exercise meets its goal when you can show:

- Root renders only the two Applications in the approved path, without scanning seed or workloads.
- Root source belongs to administrative privilege; reviewers check child project/source/destination/policy.
- The workload project only permits child apps to manage ConfigMaps in the lab namespace.
- Root sync creates/updates child Applications; child sync deploys ConfigMaps at the exact revision.
- You can distinguish root pins `R1/R2` from workload pins `W1/W2`.
- Upgrading A to W2 does not change B or unintended destinations.
- Root Synced alone is insufficient to conclude all workloads are ready.
- Deletion plans explicitly state behavior at root, child, and workload levels, including actual finalizers and deletion flags.

A well-governed bootstrap scope clarifies who has permission to change the application tree, what each layer owns, and what evidence confirms components are ready. The App of Apps tree is a way of expressing those decisions in Git and Argo CD.