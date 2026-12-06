# Pinning Sources and Per-Cluster Configuration Differences

When one Argo CD instance manages multiple clusters, two questions must be answerable for every deployment target: **which version is this cluster running, and which configuration differences are intentional?** If all Applications track the `main` branch together, a single new commit can become the desired state of the entire fleet. If per-cluster differences only exist as manual edits in the UI or `kubectl edit`, the next sync can wipe them out.

This lesson builds a clear representation: each cluster has a record in Git specifying the approved workload revision and corresponding overlay. An ApplicationSet generates Applications from those records. We upgrade one cluster first, hold the other at the older version, and verify both revisions and live data.

## 1. Learning objectives

After this lesson, you can:

- Distinguish the Git generator's revision from the workload revision of generated Applications.
- Choose appropriate pinning for Git, Helm charts, and values in another repository.
- Separate shared configuration from per-cluster differences using Kustomize or Helm.
- Promote cluster by cluster without unintentionally changing Application names or destinations.
- Verify desired configuration, live configuration, and causes of `OutOfSync`.
- Roll back a version through traceable Git changes.

The hands-on scope distributes a non-secret ConfigMap. It makes post-render and post-sync content easy to inspect, though it does not prove readiness of an application with Pods, Services, or databases.

## 2. What exactly are we pinning?

### 2.1. Git references and stability levels

For an Application fetching manifests from Git, `spec.source.targetRevision` is the reference used to resolve source content.

| Value | Expected behavior | Operational consequence |
|---|---|---|
| `HEAD` or branch name | Tracks the tip of the reference whenever Argo CD refreshes | Subsequent commits can change desired state |
| Release tag | Fetches the commit the tag points to | Requires tag protection policy; Git tags can be moved |
| Full commit SHA | Fetches content at a specific commit | Promotion requires updating the SHA in the config managing the Application |

Pinning a SHA fixes the Git content of that source. Application parameter overrides are still another input, so seeing a SHA alone does not mean every configuration input is fixed. Revision tracking is described in [Argo CD Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Where exact reproducibility is required, use the full SHA returned by Git, record approval history, and keep the commit fetchable on the server. Do not invent a SHA-looking placeholder string and run the exercise with dummy data.

### 2.2. Catalog revision vs. workload revision

An ApplicationSet using the Git file generator can read a catalog repository, while child Applications deploy from a separate workload repository.

```mermaid
flowchart LR
    A[Catalog at commit C1] --> B[Git file generator]
    B --> C[Application east]
    B --> D[Application west]
    E[Workload commit W1] --> C
    E --> D
    C --> F[East overlay to east cluster]
    D --> G[West overlay to west cluster]
```

| Field | What content does it select? | Example in this lesson |
|---|---|---|
| `generators[].git.revision` | Catalog files used as parameters to generate Applications | `C1`, then `C2` |
| Rendered `template.spec.source.targetRevision` | Workload manifests each Application deploys | East uses `W2`, west stays on `W1` |
| Rendered `template.spec.source.path` | Manifest folder or overlay within that workload revision | `apps/demo/overlays/east` |
| Rendered `template.spec.destination` | Target cluster and namespace | East API server, `mc-pin-lab` |

The Git file generator reads JSON/YAML data and feeds parameters to the template. It does not assume the catalog revision must also be the workload revision. In this model, two repositories and two review cycles are managed independently. See [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

If the catalog is pinned at `C1`, merging a new cluster file to the main branch **does not yet make the ApplicationSet see that file**. To use catalog `C2`, you must also update the generator's pin in the managed ApplicationSet configuration.

### 2.3. One revision does not lock every input

Desired output can be expressed as:

```text
manifest = render(source, revision, path, values/patches, renderer, API capabilities)
```

The same root SHA is still insufficient to reproduce full output if a remote dependency tracks a branch, a chart has unmanaged dependencies, or renderer options change. Record tool versions, build options, and auxiliary sources in the release record.

Workload images are a separate layer. A tag like `latest` can point to different contents even when YAML in Git is unchanged; an image digest pins exact image content. When extending this lesson to Deployments, manage digests alongside release configuration. See [Kubernetes Container Images](https://kubernetes.io/docs/concepts/containers/images/).

## 3. Different configurations are not necessarily drift

Suppose both clusters run release `v1`, with the following configurations:

| Attribute | East | West | How managed |
|---|---|---|---|
| ConfigMap name | `cluster-config` | `cluster-config` | Shared base |
| Namespace | `mc-pin-lab` | `mc-pin-lab` | Destination record |
| `release` | `v1` | `v1` | Workload base |
| `region` | `east` | `west` | Per-cluster overlay |
| `featureMode` | `standard` | `isolated` | Per-cluster overlay |
| `apiTimeout` | `5s` | `10s` | Per-cluster overlay |

`east` and `west` can both be `Synced` even though ConfigMap contents differ, because each Application compares against its own rendered source output. Conversely, `east` drifts if someone manually edits `region` to `west` on the `east` cluster.

Resource identity must include the cluster. Two ConfigMaps with the same group/kind/namespace/name on two different clusters are two separate objects. Do not append random suffixes to Application names after every release; keep identity stable and change the revision or configuration in source.

Define an owner for each category of value:

- Development team manages manifest structure and valid defaults.
- Operations team manages regional parameters, connectivity, capacity, and per-cluster policies.
- Release approvers manage which revision is permitted to deploy to each site.

This is a reference division of responsibilities for the model in this lesson. Actual permissions should be enforced through branch protection, reviews, and Argo CD permissions rather than remaining mere conventions.

## 4. Hands-on preparation

### 4.1. Prerequisites and naming

You need an Argo CD with the ApplicationSet controller, two registered lab clusters, working TLS/RBAC connectivity, and two Git repositories readable by Argo CD. This lesson does not re-register clusters or change credentials.

| Component | Illustrative value |
|---|---|
| Kubernetes context hosting Argo CD | `mgmt-lab` |
| Argo CD installation namespace | `argocd` |
| Argo CD CLI context | `lab-control` |
| Kubernetes context for cluster east | `lab-east` |
| Kubernetes context for cluster west | `lab-west` |
| East API server | `https://api.lab-east.example:6443` |
| West API server | `https://api.lab-west.example:6443` |
| Workload repository | `https://git.example.com/platform/demo-config.git` |
| Catalog repository | `https://git.example.com/platform/fleet-catalog.git` |

Replace URLs/contexts with real lab values. The two API servers must map to two distinct clusters and match registrations in Argo CD. URLs are not credentials; do not store tokens, kubeconfigs, or passwords in the catalog.

Commands below use PowerShell syntax. `kubectl --context` selects the Kubernetes context; `argocd --argocd-context` selects the Argo CD CLI connection. The two context types are not interchangeable.

Check targets before creating resources:

```powershell
kubectl --context mgmt-lab -n argocd get applicationsets.argoproj.io
argocd cluster list --argocd-context lab-control
kubectl --context lab-east get namespaces
kubectl --context lab-west get namespaces
```

Kubernetes commands from your machine only verify reachability from your workstation. Whether Argo CD can deploy still depends on controller connectivity and permissions to each cluster.

Use only the two test clusters. The Application, AppProject, ApplicationSet, and namespace names below must not belong to other applications. Create dedicated namespaces on each cluster after confirming contexts:

```powershell
kubectl --context lab-east create namespace mc-pin-lab
kubectl --context lab-west create namespace mc-pin-lab
```

If a namespace already exists, check ownership and contents before reusing it. Do not delete a namespace just to make sample commands run cleanly again.

### 4.2. Revision notation in this lesson

We use the following symbols in explanations:

| Symbol | Meaning |
|---|---|
| `W1` | Workload commit with `release: v1` |
| `W2` | Workload commit with `release: v2` |
| `C1` | Catalog commit setting both east and west to `W1` |
| `C2` | Catalog commit setting east to `W2`, west to `W1` |
| `C3` | Catalog commit setting both to `W2` |

These symbols are not Git references to copy into manifests. In YAML, `REPLACE_WITH_WORKLOAD_COMMIT_SHA` and `REPLACE_WITH_CATALOG_COMMIT_SHA` must be replaced with real SHAs that are pushed and fetchable by Argo CD.

## 5. Building a workload with a base and two overlays

In the `demo-config` repository, create the structure:

```text
apps/demo/
├── base/
│   ├── kustomization.yaml
│   └── configmap.yaml
└── overlays/
    ├── east/
    │   ├── kustomization.yaml
    │   └── config-patch.yaml
    └── west/
        ├── kustomization.yaml
        └── config-patch.yaml
```

Kustomize organizes shared parts into a base and uses overlays to create variants via additional resources and patches. Examples below use the `patches` field. See [Declarative Management Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

`apps/demo/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`apps/demo/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cluster-config
  labels:
    learning.example.com/lab: mc-pin
data:
  release: "v1"
  region: "unset"
  featureMode: "unset"
  apiTimeout: "5s"
```

`apps/demo/overlays/east/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: config-patch.yaml
```

`apps/demo/overlays/east/config-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cluster-config
data:
  region: "east"
  featureMode: "standard"
  apiTimeout: "5s"
```

`apps/demo/overlays/west/kustomization.yaml` shares the same structure as east:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: config-patch.yaml
```

`apps/demo/overlays/west/config-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cluster-config
data:
  region: "west"
  featureMode: "isolated"
  apiTimeout: "10s"
```

At the root of the workload repository, render to inspect:

```powershell
kubectl kustomize apps/demo/overlays/east
kubectl kustomize apps/demo/overlays/west
```

Both outputs must yield one ConfigMap `cluster-config` with `release: v1` and the exact three per-cluster values from the table above. `region: unset` must not remain in the selected overlay. These commands only render; no resources are deployed yet.

Commit and push the files per repository workflow. Retrieve the full SHA of the approved commit, called `W1`:

```powershell
git rev-parse HEAD
```

Make sure this SHA contains both overlays and can be fetched from the remote by Argo CD. A local-only commit does not meet that requirement.

Later Applications point `source.path` to the overlay. Argo CD detects Kustomize from `kustomization.yaml`; do not add `source.directory` to force this folder to be treated as plain YAML. Kustomize detection and options are documented in [Kustomize in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

## 6. Building the catalog and ApplicationSet

### 6.1. Two cluster records

In the `fleet-catalog` repository, first create two files under `clusters/`.

`clusters/lab-east.yaml`:

```yaml
clusterKey: lab-east
destination:
  server: https://api.lab-east.example:6443
  namespace: mc-pin-lab
workload:
  revision: REPLACE_WITH_WORKLOAD_COMMIT_SHA
  path: apps/demo/overlays/east
```

`clusters/lab-west.yaml`:

```yaml
clusterKey: lab-west
destination:
  server: https://api.lab-west.example:6443
  namespace: mc-pin-lab
workload:
  revision: REPLACE_WITH_WORKLOAD_COMMIT_SHA
  path: apps/demo/overlays/west
```

Replace both `revision` fields with the same SHA `W1`, then commit and push the catalog. Call that catalog commit `C1`. `clusterKey` is only used for stable naming/labeling; the deployment address lives in `destination.server`. Do not change `clusterKey` when merely upgrading versions.

Keep bootstrap files under `bootstrap/`, outside the `clusters/*.yaml` pattern. These are approved control data, not cluster records.

### 6.2. AppProject boundaries for the lab

Create `bootstrap/mc-pin-project.yaml` in the catalog repository, replacing URLs with real values:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: mc-pin
  namespace: argocd
spec:
  description: Lab pinning revisions and overlays for two clusters
  sourceRepos:
    - https://git.example.com/platform/demo-config.git
  destinations:
    - server: https://api.lab-east.example:6443
      namespace: mc-pin-lab
    - server: https://api.lab-west.example:6443
      namespace: mc-pin-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

This project only lets child Applications take workloads from the stated repository, target the two destinations, and manage ConfigMaps. It does not allow child Applications to manage Namespaces, so namespaces were prepared separately. AppProject supports restricting sources, destinations, and resource kinds; see [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

The catalog repository is read by the Git generator through Argo CD's repository access configuration. If repositories are private, configure appropriate credentials for both catalog and workload repos. Do not add the catalog repository to `sourceRepos` just to allow the generator: that list controls child Applications' sources, which are the workload repository.

### 6.3. Generating Applications with per-cluster revisions

Create `bootstrap/mc-pin-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: mc-pin-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/platform/fleet-catalog.git
        revision: REPLACE_WITH_CATALOG_COMMIT_SHA
        files:
          - path: clusters/*.yaml
  template:
    metadata:
      name: 'mc-pin-{{ .clusterKey }}'
      labels:
        learning.example.com/fleet: mc-pin-lab
        learning.example.com/cluster: '{{ .clusterKey }}'
    spec:
      project: mc-pin
      source:
        repoURL: https://git.example.com/platform/demo-config.git
        targetRevision: '{{ .workload.revision }}'
        path: '{{ .workload.path }}'
      destination:
        server: '{{ .destination.server }}'
        namespace: '{{ .destination.namespace }}'
      syncPolicy: {}
  syncPolicy:
    preserveResourcesOnDeletion: true
```

Replace generator `revision` with catalog SHA `C1`. Nested fields in cluster files are accessed via Go template as `.workload.revision`. `missingkey=error` helps catch missing keys referenced by the template, though it does not confirm URLs are right, SHAs exist, or cluster names are approved. See [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

There are two `syncPolicy` sections at two levels:

- `template.spec.syncPolicy: {}` disables automated sync on child Applications. The lesson uses manual sync to observe promotion.
- `spec.syncPolicy.preserveResourcesOnDeletion: true` controls preserving workloads when Applications are deleted via the ApplicationSet lifecycle. It does not prevent workload edits or destination changes, nor does it replace inspecting live finalizers before deletion.

The two configuration levels are distinguished in [ApplicationSet Specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/).

The ApplicationSet file containing SHA `C1` can be committed in a later catalog commit. There is no need to craft a commit containing its own SHA: the generator reads `clusters/` files at `C1`, while the bootstrap manifest is control configuration referencing that snapshot.

## 7. Previewing and deploying W1

### 7.1. Checking generated Applications

From the root of the catalog repository, use a CLI compatible with the server:

```powershell
argocd appset generate bootstrap/mc-pin-appset.yaml --argocd-context lab-control
```

This command previews Applications rendered from the ApplicationSet. It does not sync workloads; see [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/). Do not take the resulting Applications and apply them standalone, as the ApplicationSet must retain ownership of their configuration.

Verify the full output against the table below before deploying:

| Expected Application name | Source SHA | Source path | Target server | Namespace |
|---|---|---|---|---|
| `mc-pin-lab-east` | Real SHA of `W1` | `apps/demo/overlays/east` | East API server | `mc-pin-lab` |
| `mc-pin-lab-west` | Real SHA of `W1` | `apps/demo/overlays/west` | West API server | `mc-pin-lab` |

Output must contain exactly two Applications, project `mc-pin`, the fixed workload repository, and no automated sync enabled. Stop if there are duplicate names, `west` is missing, both point to `east`, a revision still has a placeholder, or a path points to the wrong overlay. Syntactically valid YAML alone does not confirm these checks.

### 7.2. Creating control configs on the management cluster

For an isolated lab without a parent Application managing these two resources, after review you can apply:

```powershell
kubectl --context mgmt-lab -n argocd apply -f bootstrap/mc-pin-project.yaml
kubectl --context mgmt-lab -n argocd apply -f bootstrap/mc-pin-appset.yaml
```

If the platform already manages AppProject/ApplicationSet with GitOps, place the manifests into the parent Application's source and deploy via that workflow. Use only one configuration ownership flow to avoid manual edits being overwritten by the parent Application.

Wait for the controller to create the Applications and check:

```powershell
kubectl --context mgmt-lab -n argocd get applicationsets.argoproj.io mc-pin-lab
kubectl --context mgmt-lab -n argocd get applications.argoproj.io -l learning.example.com/fleet=mc-pin-lab
```

Inspect conditions if the set does not generate all expected apps:

```powershell
kubectl --context mgmt-lab -n argocd get applicationsets.argoproj.io mc-pin-lab -o jsonpath='{.status.conditions}'
```

Before syncing, read the actual source and destination of each Application. Example checking east with PowerShell:

```powershell
$eastApp = kubectl --context mgmt-lab -n argocd get application mc-pin-lab-east -o json | ConvertFrom-Json
[pscustomobject]@{
  Name = $eastApp.metadata.name
  Project = $eastApp.spec.project
  Repository = $eastApp.spec.source.repoURL
  TargetRevision = $eastApp.spec.source.targetRevision
  Path = $eastApp.spec.source.path
  Server = $eastApp.spec.destination.server
  Namespace = $eastApp.spec.destination.namespace
  Sync = $eastApp.status.sync.status
  ObservedRevision = $eastApp.status.sync.revision
}
```

Repeat for `mc-pin-lab-west`. Before the first sync, `OutOfSync` because the ConfigMap does not exist yet matches this lesson. If the source fails to render, resolve the source error before discussing drift.

### 7.3. Checking diff and syncing each Application

Refresh and inspect diff for each app:

```powershell
argocd app get mc-pin-lab-east --refresh --argocd-context lab-control
argocd app diff mc-pin-lab-east --argocd-context lab-control
argocd app get mc-pin-lab-west --refresh --argocd-context lab-control
argocd app diff mc-pin-lab-west --argocd-context lab-control
```

A diff showing changes normally returns a non-zero exit code to signal differences. Distinguish that result from connection/render errors by reading the message. For a fresh lab, expect only creating one ConfigMap per cluster. If you see old resources being deleted, namespaces changing, or other resource kinds, stop to check ownership and sources.

Set a variable to the real `W1` SHA and sync:

```powershell
$workloadW1 = 'REPLACE_WITH_WORKLOAD_COMMIT_SHA'
argocd app sync mc-pin-lab-east --revision $workloadW1 --argocd-context lab-control
argocd app wait mc-pin-lab-east --sync --timeout 120 --argocd-context lab-control
argocd app sync mc-pin-lab-west --revision $workloadW1 --argocd-context lab-control
argocd app wait mc-pin-lab-west --sync --timeout 120 --argocd-context lab-control
```

Do not run while the variable still holds the placeholder. The revision passed to sync must match the approved revision on the Application. If it times out, read status and errors rather than automatically retrying.

Verify the resource on each cluster with explicit contexts:

```powershell
kubectl --context lab-east -n mc-pin-lab get configmap cluster-config -o jsonpath='{.data}'
kubectl --context lab-west -n mc-pin-lab get configmap cluster-config -o jsonpath='{.data}'
```

Expected output:

```text
east: release=v1, region=east, featureMode=standard, apiTimeout=5s
west: release=v1, region=west, featureMode=isolated, apiTimeout=10s
```

After refresh, both Applications should be `Synced` with observed revision equal to SHA `W1`. Also observe that operations completed with no source/permission errors. Merely seeing a sync command accepted does not confirm the ConfigMap reached the right cluster.

## 8. Promoting east first, west second

### 8.1. Creating W2 without changing pins yet

In the workload repository, change only the base:

```yaml
data:
  release: "v2"
  region: "unset"
  featureMode: "unset"
  apiTimeout: "5s"
```

This is the new `data` block of `apps/demo/base/configmap.yaml`; keep `apiVersion`, `kind`, metadata, and both overlays unchanged. Commit, review, push, and record the full SHA `W2`.

At this point, both Applications still pin `W1`, so publishing `W2` does not automatically change their desired state. To upgrade `east` first, update east's record in the catalog—do not directly edit the generated Application.

### 8.2. Creating C2 for one cluster

In `clusters/lab-east.yaml`, change only `workload.revision` to SHA `W2`. Keep `west` at SHA `W1`. Commit and push the updated catalog state; call the new commit `C2`.

```text
Catalog C2
  lab-east: workload W2, overlay east, destination east
  lab-west: workload W1, overlay west, destination west
```

Next, update `generators[0].git.revision` in `bootstrap/mc-pin-appset.yaml` from SHA `C1` to SHA `C2`, then review this control configuration. Editing only the catalog without this step leaves the generator reading snapshot `C1`.

Re-render with `argocd appset generate`. Compared to the previous state, the output should change only the source revision of `mc-pin-lab-east` to `W2`. Verify:

- The Application name set remains the exact two original names, with no additions or deletions.
- Both destinations, namespaces, project, and source repository retain their approved values.
- East still selects the east overlay; west still selects the west overlay.
- West continues using SHA `W1`.

Then deploy the updated ApplicationSet via the same flow used at bootstrap. For an isolated lab:

```powershell
kubectl --context mgmt-lab -n argocd apply -f bootstrap/mc-pin-appset.yaml
```

Wait for the ApplicationSet controller to update `spec.source.targetRevision` on `east` to `W2`. The controller updating the Application and the application controller syncing the workload are two separate steps. Because automated sync is off, the `east` ConfigMap does not change merely because the Application received the new revision.

### 8.3. Verifying diff and deploying east

Inspect both Applications' specs again, then refresh and diff:

```powershell
argocd app get mc-pin-lab-east --refresh --argocd-context lab-control
argocd app diff mc-pin-lab-east --argocd-context lab-control
argocd app get mc-pin-lab-west --refresh --argocd-context lab-control
argocd app diff mc-pin-lab-west --argocd-context lab-control
```

In a lab without manual edits:

| Application | Desired revision | Live data before sync | Expected result |
|---|---|---|---|
| East | `W2` | `release=v1` | `OutOfSync`, diff only changes `release` to `v2` |
| West | `W1` | `release=v1` | `Synced`, no workload diff |

Set the real `W2` SHA and sync `east`:

```powershell
$workloadW2 = 'REPLACE_WITH_NEW_WORKLOAD_COMMIT_SHA'
argocd app sync mc-pin-lab-east --revision $workloadW2 --argocd-context lab-control
argocd app wait mc-pin-lab-east --sync --timeout 120 --argocd-context lab-control
kubectl --context lab-east -n mc-pin-lab get configmap cluster-config -o jsonpath='{.data}'
kubectl --context lab-west -n mc-pin-lab get configmap cluster-config -o jsonpath='{.data}'
```

`east` must show `release=v2` while `west` remains `release=v1`; both keep their respective `region`, `featureMode`, and `apiTimeout`. After refresh, `east` has observed revision `W2` and `west` has observed revision `W1`.

This is a state where the fleet intentionally runs two different revisions. Do not force `west` to `W2` merely so a dashboard displays one uniform SHA. Acceptance criteria mean each cluster matches its own approved record.

For real workloads, the observation step also checks rollout, readiness, business behavior, and error metrics on `east` before moving `west`. A `Synced` ConfigMap provides no evidence for those criteria.

### 8.4. Promoting west after accepting east

Update `workload.revision` for `west` to `W2`, create catalog commit `C3`, update the generator pin to `C3`, preview, and deploy the ApplicationSet. Wait for west's spec to become `W2`, inspect diff, then sync `west` alone with that SHA.

Do not swap west's overlay to east's overlay during promotion. The goal is to upgrade the same workload version while keeping approved configuration differences.

You can store a release evidence table in your review system:

| Milestone | Catalog pin | East desired/observed | West desired/observed | Conclusion |
|---|---|---|---|---|
| Initial | `C1` | `W1 / W1` | `W1 / W1` | Both on v1 |
| East complete | `C2` | `W2 / W2` | `W1 / W1` | East v2, west v1 per plan |
| West complete | `C3` | `W2 / W2` | `W2 / W2` | Both on v2, overlays still separate |

In real records, replace symbols with full SHAs, review links, and check results. Desired and observed must be read at the right time, after the controller has processed the change.

## 9. Does rollback preserve per-cluster configuration?

Suppose `east` hits an issue on `W2`. Create a new catalog commit setting `east` back to `W1`, keeping the `east` destination and overlay path unchanged. Keep `west` at its revision per current operational decision; do not assume rolling back `east` forces `west` to roll back too.

Workflow:

1. Assess whether the incident belongs to the release or east-specific configuration.
2. Create a catalog change setting east's revision back to a known working SHA, such as `W1`.
3. Update the generator pin to that new catalog commit.
4. Preview and check identity/destination and rendered values.
5. Deploy the ApplicationSet; wait for the `east` Application spec to update.
6. Review diff and sync `east` with the rollback-approved SHA.
7. Verify live contents along with health/business criteria for a real workload.

In the lab, returning `east` to `W1` must restore `release=v1` while retaining `region=east`, `featureMode=standard`, `apiTimeout=5s`.

Rolling back the workload revision can also revert overlay contents from the older revision. If the overlay changed between `W1` and `W2`, read the diff to know which per-cluster values also revert. When you must revert code while keeping new config, create and approve a workload commit representing that exact combination.

Do not rely solely on History/Rollback or editing `targetRevision` on the child Application and consider the incident durably resolved. Configuration generated by ApplicationSet continues following the catalog; the source managing the ApplicationSet can also reconcile the generator pin back. Fix the true owner of the desired state.

Reverting manifests does not restore application data, database schemas, or volume contents. Before rolling back a real workload, check data compatibility and separate recovery procedures.

## 10. Applying the same principles to Helm

### 10.1. Distinguishing chart version from Git SHA

| Helm source type | Fields selecting source | What does `targetRevision` mean? |
|---|---|---|
| Chart in a Helm repository | `repoURL` and `chart` | Chart version, e.g. `2.4.1` |
| Chart inside Git | `repoURL` and `path` | Git reference/SHA containing the chart |

With a chart repository, pick an exact version rather than a range if rolling out cluster by cluster. With a chart in Git, pin a SHA and manage chart dependencies. Ensure the artifact repository and publishing policy prevent mutating content under an existing version without control.

Per-cluster configuration can use explicit values files. The example below is a source for a hypothetical chart at `charts/demo` in Git; create the chart and matching values before use:

```yaml
source:
  repoURL: https://git.example.com/platform/demo-helm.git
  targetRevision: REPLACE_WITH_HELM_GIT_COMMIT_SHA
  path: charts/demo
  helm:
    valueFiles:
      - values-common.yaml
      - values-east.yaml
```

`west` uses `values-west.yaml`. Both values file paths in the example are relative to the chart directory. Put the cluster-specific file after the common file so per-cluster keys take higher precedence.

Argo CD's Helm configuration precedence is `parameters > valuesObject > values > valueFiles > values.yaml` of the chart; across multiple `valueFiles`, later files win on key collisions. Therefore, a `parameter` stored on the Application can explain why editing a values file did not change rendered output. See [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Choose one clear owner for critical values. If multiple override layers are unavoidable, review the final rendered manifest rather than inferring results from one isolated file. Do not enable `ignoreMissingValueFiles` to skip missing required cluster values files; silently falling back to defaults can push wrong configurations into production.

### 10.2. Chart and values in two repositories

When using `spec.sources`, pin each involved source. Illustrative example, not an immediate extension of the ConfigMap lab:

```yaml
sources:
  - repoURL: https://charts.example.com
    chart: demo
    targetRevision: "2.4.1"
    helm:
      valueFiles:
        - $clusterValues/common/demo.yaml
        - $clusterValues/clusters/lab-east/demo.yaml
  - repoURL: https://git.example.com/platform/helm-values.git
    targetRevision: REPLACE_WITH_VALUES_COMMIT_SHA
    ref: clusterValues
```

`$clusterValues` maps to the repository with `ref: clusterValues` starting from that repository's root. The values source has no `path` in this example so it only supplies values. When `sources` is declared, the single `source` field is ignored. See [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

A Helm release record like this must capture at least the chart version and values commit for each cluster. If generated from a catalog, there is also the catalog commit selecting both inputs. Pinning chart `2.4.1` while values still track `main` does not freeze the cluster's configuration.

Do not use multiple sources to cram an entire fleet into one Application. The model here remains one Application per cluster target; ApplicationSet manages the set of Applications.

## 11. Diagnosing common points of confusion

| Symptom | Check first | Direction to resolve |
|---|---|---|
| `W2` pushed yet both still show `W1` | `spec.source.targetRevision` of each Application | Expected if still pinned to `W1`; create promotion via catalog |
| New catalog merged yet Applications unchanged | `generators[].git.revision` on live ApplicationSet | Update pin to new catalog commit via owning config flow |
| Generator pin right yet Application spec stale | ApplicationSet conditions, controller permissions, update policy | Resolve reconciliation error; check for `create-only` policy or ignored fields |
| `east` receives `west` configuration | `source.path`, values files, and rendered content at actual SHA | Fix record/overlay at right source; do not mask with diff ignore |
| Application reports path not found | Does path exist in the exact pinned revision? | Commit overlay first, use SHA containing all files with matching case |
| Revision fails to resolve | SHA on remote, repository URL, read permissions | Restore access or pick valid SHA; do not switch casually to HEAD |
| Sync goes to wrong cluster | Live Application's `destination.server` and cluster registration | Stop sync, fix mapping with review, evaluate resources created on wrong target |
| Values edited yet manifest unchanged | Override layers in Application and actual values sources | Remove conflicts at owning source, verify final manifest |
| Both apps Synced yet data differs | Separate desired manifests and approved catalog | May be valid difference; compare each app against its own source |
| Same SHA yields different output than before | Remote dependencies, renderer, build options, API capabilities | Identify changed input, pin or document it in the release |
| `region` manually edited on `east` | Diff live `east` against `east` overlay | Restore from Git or propose Git change if genuinely needed |

If manifests carry `metadata.namespace` or Kustomize sets a namespace different from `destination.namespace`, do not assume destination rewrites every declared namespace. This lab deliberately omits namespace from base/overlays. When adding namespace transformers or charts, inspect output and project permissions for actual namespaces.

If only one cluster fails, compare that cluster's exact inputs: source revision, overlay, target mapping, API support, and connectivity. The neighboring cluster being `Synced` does not confirm the failing cluster shares the same APIs, permissions, or configuration.

## 12. Operational rules for a cluster fleet

A good catalog helps reviewers see clearly scoped changes. For each cluster record, check stable naming, right server/namespace, fetchable revision, existing overlay, and rendered resource set matching project permissions. `missingkey=error` only catches missing parameters, not these checks.

Separate version changes from destination moves whenever possible. Changing destination moves where resources are managed; it is not a normal upgrade and does not automatically manage resource lifecycles on the old cluster.

Secret configuration requires a dedicated platform-approved mechanism. The catalog, ConfigMap, values files, and diff outputs in this lesson are strictly for non-sensitive data. In real workloads, avoid injecting secrets via overrides where they appear in Git, rendered manifests, or pipeline logs.

During a promotion, useful evidence spans four layers:

1. Approved catalog commit stating which cluster uses which revision.
2. Live Application showing right source, path, and destination after reconciliation.
3. Sync/observed revision reflecting the chosen revision.
4. Live resources and actual behavior on that cluster meeting acceptance criteria.

When enabling automated sync later, changing a pin can immediately drive workload changes once differences are detected. At that point, introduce rollout ordering and halt conditions into the release workflow or chosen rollout mechanism. Pinning revisions still defines what is permitted to deploy; it does not design a fleet rollout schedule by itself.

## 13. Self-checking lab results

The exercise is complete when you can demonstrate:

- At `C1`, both Applications pin `W1`, yet each gets its own configuration.
- Creating `W2` does not change desired state while Applications still pin `W1`.
- At `C2`, only `east` moves to `W2`; `west` stays on `W1`, with no destination or overlay changes.
- At `C3`, `west` also moves to `W2`, while `region`, `featureMode`, and `apiTimeout` remain per-cluster.
- You can explain why changing the workload SHA and changing the catalog SHA are two distinct operations.
- You can prepare a rollback change for `east` without accidentally altering `west` or switching destinations.

Thought question: if `east` and `west` both use chart `2.4.1`, while their values repository still tracks `main`, have we fully pinned configuration? If a new `east` overlay exists only in `W2`, what happens when selecting that overlay together with SHA `W1`? These questions verify consistency across the full combination of sources, revisions, and target configurations.

## 14. Cleaning up the lab according to actual ownership

If keeping the lab for further practice, you can leave the ConfigMaps and two Applications in place. If cleaning up, first check which source manages the ApplicationSet/AppProject and stop auto-recreation through that source.

Inspect live Applications, `ownerReference`, and finalizers before deleting. `preserveResourcesOnDeletion` in the manifest does not substitute for inspecting live state, and delete invocations can specify different cascade behaviors. After removing control configs via your chosen workflow, check separately which Applications still exist and which ConfigMaps remain on each cluster.

Only delete the lab ConfigMaps once sure of the right context, namespace, name, and label. Do not delete namespaces, cluster credentials, or shared resources just to clean up this lesson. The AppProject should only be removed once no Applications depend on it.