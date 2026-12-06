# Managing Applications and AppProjects Declaratively

Application and AppProject are both Argo CD Kubernetes custom resources. Declaring them in Git enables operations teams to view diffs, review changes, recreate configurations, and see which repository, revision, destination, and permission scope an application uses. This brings application delivery configuration itself into the GitOps workflow.

In the **DEVOPS_ARGO_CD** module, Git stores the desired state, and Argo CD reconciles that state with Kubernetes. With declarative Applications/AppProjects, there are two reconciliation layers: the layer managing Argo CD configuration and the layer deploying workloads. A parent Application reaching Synced does not prove that the workloads of all child Applications are ready.

This lesson builds a self-contained example for a `shop-dev` application: the control repo stores the AppProject and Application; the workload repo stores a test ConfigMap. The repository names, namespaces, and commits in this lesson are illustrative data that must be replaced with your actual lab environment before running.

## 1. Application Describes Delivery; AppProject Describes the Allowed Scope

An Application answers: where to fetch manifests, which revision, which path/chart to render from, which cluster/namespace to deploy into, and which sync policy to use. An AppProject answers: which sources this group of Applications may use, which destinations they may target, which resource kinds they may manage, and who can operate on them through Argo CD.

| Resource | Key fields | What it does not automatically do |
|---|---|---|
| Application | `project`, `source`/`sources`, `destination`, `syncPolicy` | Does not grant Kubernetes permissions for the target credential |
| AppProject | `sourceRepos`, `destinations`, resource rules, `roles` | Does not create repo credentials or register clusters |
| Repository/cluster Secret | Connection settings and credentials | Does not replace project policy or Git review workflows |

An Application references an AppProject via `spec.project`. The AppProject must exist within the Argo CD scope in use. In this lab, both resources reside in the `argocd` management namespace; the workload resides in the `shop-dev` namespace on the target cluster.

Distinguish the two namespaces:

```yaml
metadata:
  namespace: argocd
spec:
  destination:
    namespace: shop-dev
```

The namespace in metadata is where the Application CR is stored. The namespace in destination is where namespaced workload resources are placed when manifests do not specify another namespace. They do not default to the same value.

The basic structure is documented in [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/) and [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 2. Permission to Edit Deployment Config Must Match Delegated Authority

When a repo holds Applications/AppProjects, anyone editing that repo can alter sources, destinations, projects, or policies. That is deployment control authority, not merely application code editing permission.

In particular, an Application capable of creating other Applications or AppProjects in the Argo CD namespace is an administrative flow. A project permitted to deploy into the namespace hosting Argo CD must be protected as an administrative domain. Someone who only needs to change an application ConfigMap should not be able to edit a project to allow all clusters or move an Application into a broader project.

The [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/#app-of-apps-pattern-alternative) documentation treats App of Apps as an administrator tool and requires controlling write access to the parent repo, especially the `project` field of child Applications.

An illustrative responsibility split:

| Content | Illustrative owner |
|---|---|
| Bootstrap project and root Application | Platform administrators |
| Team AppProjects | Platform in coordination with team owner |
| Application source/revision/destination | Delegated per-environment review flow |
| Workload manifests | Application team within allowed repo scope |
| Repo/cluster credentials | Secret management system and access team |

Directories in Git help organize ownership, but they are not by themselves an access control barrier. You must combine repository permissions, branch protection, review rules, and Argo CD/Kubernetes permissions. Do not rely on a file being under `teams/shop/` to conclude its editor cannot affect elsewhere.

## 3. Declaring a Narrowly Scoped AppProject for the Application

Example `project-shop-dev.yaml` for the workload repo and test namespace. Replace the repo URL with a real repo:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: shop-dev
  namespace: argocd
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  description: Pham vi trien khai ConfigMap lab cua shop-dev
  sourceRepos:
    - https://git.example.com/apps/shop-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: shop-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: deployer
      description: Xem va sync ung dung shop-dev
      groups:
        - shop-dev-deployers
      policies:
        - p, proj:shop-dev:deployer, applications, get, shop-dev/shop-dev, allow
        - p, proj:shop-dev:deployer, applications, sync, shop-dev/shop-dev, allow
```

The lab only deploys ConfigMaps, so the corresponding whitelist excludes Deployments or Secrets. When moving to real workloads, open only the required resource kinds and evaluate the corresponding target Kubernetes permissions; do not use `*` just to bypass a project error.

`sourceRepos` permits using the repo; it does not grant credentials to read that repo. `destinations` permits the target; it does not grant permissions to create resources in Kubernetes. The `deployer` role controls actions through Argo CD; SSO groups must be accurately provided by the authentication system, and users may still hold permissions from other roles.

The finalizer on AppProject helps prevent deleting the project while Applications still reference it. It has a different meaning from the resource deletion finalizer on an Application: one protects project references, while the other can govern workload cleanup.

Do not use the `default` project as a pre-built restricted zone. The default project is created with broad permissions upon initialization; a dedicated project makes desired boundaries explicit. See [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) and [Project Specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/).

## 4. Declaring an Application Referencing a Specific Project and Revision

Example `application-shop-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: shop-dev
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: shop-platform
    environment: dev
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  project: shop-dev
  source:
    repoURL: https://git.example.com/apps/shop-config.git
    targetRevision: '<WORKLOAD_COMMIT_SHA>'
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: shop-dev
```

Replace `<WORKLOAD_COMMIT_SHA>` with a real SHA containing the manifests to deploy. `path` is relative to the root of `source.repoURL` itself, not the repo containing the Application file. This is a common mistake when separating control and workload repos.

The example uses the local cluster where Argo CD runs, via endpoint `https://kubernetes.default.svc`. If deploying workloads to a remote cluster, register the cluster first and then update the server in **both the Application and AppProject** to match. An Application destination uses either `server` or `name`, never both in the same destination.

This Application does not have automated sync enabled yet. Argo CD can read desired state and compute diffs, while writing workloads requires an authorized user to request a sync. No credentials need to be embedded in the Application: they are supplied through appropriate connection configuration.

No resource deletion finalizer has been added to the lab Application yet. That allows focusing on creation/update configuration before choosing a deletion lifecycle. However, a cascading CLI delete operation can add the finalizer to perform cleanup; do not assume lacking a finalizer in Git blocks every cascade path.

## 5. Organizing Repos to Separate Both Configuration Layers Clearly

Control repo `gitops-control`:

```text
gitops-control/
├── bootstrap/
│   ├── project-platform-bootstrap.yaml
│   └── root-dev.yaml
└── clusters/
    └── dev/
        └── control/
            ├── kustomization.yaml
            ├── project-shop-dev.yaml
            └── application-shop-dev.yaml
```

Workload repo `shop-config`:

```text
shop-config/
└── environments/
    └── dev/
        ├── kustomization.yaml
        └── configmap.yaml
```

The project/application files from the previous sections live together in the control folder. `clusters/dev/control/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - project-shop-dev.yaml
  - application-shop-dev.yaml
```

`environments/dev/kustomization.yaml` in the workload repo:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`environments/dev/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-settings
data:
  environment: dev
  releaseMarker: v1
```

The workload manifest does not specify a namespace, so it is placed into destination `shop-dev`. Do not add root bootstrap files into the rendered directory, avoiding having the example self-manage the root Application without a clear ownership plan.

Separating into two repos is an organizational choice for this lesson. A monorepo can be used if review permissions and structure fit. The essential point to understand is that the Application file describes its own source; the repo holding that file and the repo holding workloads can be different, and their revisions are two independent decisions.

## 6. Preparing a Bootstrap Project for the Administrative Layer

Before a root Application can create child projects/applications, the root itself must belong to an existing project. This is the bootstrap point that must be performed using an initial administrative identity or a defined bootstrap tool.

`bootstrap/project-platform-bootstrap.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: platform-bootstrap
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  description: Quan ly cau hinh Application va AppProject cua lab
  sourceRepos:
    - https://git.example.com/platform/gitops-control.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: AppProject
    - group: argoproj.io
      kind: Application
```

This project can create/edit AppProjects and Applications in the management namespace, so it remains an administrative configuration even though its whitelist only includes two kinds. Do not grant control repo edit rights or root sync permissions to people who only need to modify workloads in application namespaces.

There is no need to use this project to also manage Secrets, system ConfigMaps, or the Argo CD installation itself. If expanding scope to self-manage Argo CD, a dedicated design and recovery plan is needed rather than quietly adding wildcards to the bootstrap example.

Prerequisites before bootstrapping:

- Argo CD and Application/AppProject CRDs are installed at compatible versions.
- Read credentials for both the control repo and workload repo are configured if needed.
- The bootstrap operator has permission to create projects/root Applications in the management namespace.
- The `shop-dev` namespace has been created by the platform, and the local cluster credential has permission to read/write lab ConfigMaps.
- Repo/commit placeholders have been replaced; the directory renders the exact expected resources.

An AppProject declaring a repo URL does not create repo credentials. Nor does root install its own CRDs before Argo CD is bootstrapped. There must be a clear starting point outside that reconciliation loop.

## 7. Root Application Managing Child Project and Application

`bootstrap/root-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: root-dev
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: platform-bootstrap
spec:
  project: platform-bootstrap
  source:
    repoURL: https://git.example.com/platform/gitops-control.git
    targetRevision: main
    path: clusters/dev/control
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
```

Root tracks the `main` branch of the control repo to pick up reviewed configuration. Root can be pinned to a commit SHA if promotion workflows require it; in that case, an explicit step to update root's revision is needed to receive new commits. Do not treat a SHA pin as still automatically following future commits.

```mermaid
flowchart TD
    B[Bootstrap project and root-dev] --> R[Root reads gitops-control]
    R --> P[AppProject shop-dev]
    R --> C[Application shop-dev]
    C --> G[Reads shop-config at workload SHA]
    G --> W[ConfigMap in shop-dev namespace]
```

This is App of Apps at a small scale, also managing an AppProject. Root syncs management custom resources; the child Application syncs the workload ConfigMap. The two operations have separate outcomes and errors.

The example has not enabled auto-sync for either root or child so learners can clearly observe each step. Once the flow is understood, automation can be enabled based on environment and ownership. Not every repository structural change needs to become an automatic prune operation during initial bootstrap.

## 8. Bootstrap and Verify Two Separate Operations

In the control repo, check Kustomize output first:

```bash
kubectl kustomize clusters/dev/control
kubectl --context management apply --dry-run=server --validate=strict \
  -k clusters/dev/control
```

The output must contain exactly AppProject `shop-dev` and Application `shop-dev`, with namespace `argocd`. Server-side dry-run checks that the API server accepts the resources and schema; it does not prove Argo CD can read the repo, that project policy allows the workload, or that credentials have permission to sync the target.

In the workload repo, check separately:

```bash
kubectl kustomize environments/dev
```

The output is only ConfigMap `shop-settings` for the lab. The two command blocks above run from the roots of their respective repos, not the same working directory.

Create the workload namespace if it does not exist, then bootstrap the project/root from the control repo:

```bash
kubectl --context management create namespace shop-dev
kubectl --context management apply -f bootstrap/project-platform-bootstrap.yaml
kubectl --context management apply -f bootstrap/root-dev.yaml
```

If the namespace already exists, verify it belongs to the right lab environment and skip creation. `management` is the cluster context running Argo CD and also the local workload cluster in this example. Do not silently switch contexts between steps.

Next, inspect diff and sync root:

```bash
argocd app get root-dev
argocd app diff root-dev
argocd app sync root-dev
argocd app wait root-dev --sync --timeout 120
kubectl --context management -n argocd get appproject shop-dev
kubectl --context management -n argocd get application shop-dev
```

Only after root finishes syncing do the live child project/application configurations exist. Since the child does not have auto-sync enabled, proceed to inspect and sync the child:

```bash
argocd app get shop-dev
argocd app diff shop-dev
argocd app sync shop-dev
argocd app wait shop-dev --sync --timeout 120
kubectl --context management -n shop-dev get configmap shop-settings \
  -o jsonpath='{.data.releaseMarker}'
```

The final output must be `v1`. `app wait --sync` indicates reaching synced state under the wait condition, not turning a ConfigMap into a service readiness check. With real Deployments, wait for health as well and run appropriate application checks.

A successful bootstrap requires evidence in three places: root has applied the management config; the child read the right revision/source and synced; and the live resource resides in the right destination. Do not look only at the Application name in the UI and conclude the workload is deployed.

## 9. Sync Waves Solve Apply Order, Not System-Wide Orchestration

The project in the example has wave `-10`, and the child Application has wave `0`. When root syncs, this ordering helps apply the AppProject before the Application that references it.

| Operation layer | Resources evaluated by root | Meaning of state |
|---|---|---|
| Root sync | AppProject and Application CRs | Management configuration has been applied/reconciled |
| Child sync | Workload ConfigMap | Workload desired state has been applied |
| Kubernetes controllers of real workloads | Pods, replicas, resource conditions | Workload is progressing or ready |

Sync waves only have meaning within the operation of the Application managing those resources. Putting waves on two child Applications does not automatically ensure the first child's workload is Healthy before the second begins across all installations.

The health documentation notes that default health assessment for `argoproj.io/Application` was removed in 1.8; if you want to use child health for App of Apps orchestration, you must design and test an appropriate health customization. Do not add a script that always returns Healthy just to push root forward. See [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#argocd-app) and [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

The lab only needs project-before-Application ordering and separate child verification. For complex multi-Application deployment dependencies, choose a proper orchestration mechanism instead of turning a series of annotations into assumptions of system-wide dependency handling.

## 10. Daily Changes Through Git and Revision Promotion

An update flow can be split into two distinct changes:

1. The team edits workload manifests, verifies rendering, and merges into `shop-config`.
2. The promotion flow updates Application `shop-dev`'s `targetRevision` to the new workload SHA in the control repo, then reviews/merges.

Root tracks the `main` branch, so after receiving the new control commit it shows a diff on the child Application. In the manual sync baseline, run root sync to update the Application CR, then sync the child to roll out the new workload to the cluster.

```bash
argocd app diff root-dev
argocd app sync root-dev
argocd app get shop-dev
argocd app diff shop-dev
argocd app sync shop-dev
```

For example, change `releaseMarker` from `v1` to `v2` in the workload repo, then update the child's `targetRevision` to the SHA containing `v2`. After both sync steps, read the live ConfigMap again to confirm. While the child still pins the old SHA, new commits in the workload repo do not automatically change the child's desired state.

| Revision choice | Behavior | Operational requirement |
|---|---|---|
| Pin commit SHA | Desired state stable at selected commit contents | Must update SHA to promote |
| Track branch | Receives branch changes on Argo CD refresh/reconcile | Branch review and merge permissions are part of release control |
| Track tag | Easy to represent versions | Requires convention ensuring tags are not moved unexpectedly |

Changing an AppProject is a permission or scope change. Reviews must inspect diffs of source repos, destinations, resource kinds, and roles; do not treat it like a routine application marker change.

`sourceRepos` is a repo-level condition, not a mechanism for splitting review permissions per file inside a repo. When permissions must be divided by config section, design appropriate Git permissions and policies rather than assuming an Application's `path` automatically creates an editor boundary.

## 11. Auto-Sync and Drift Across Both Layers

After the baseline, auto-sync can be enabled on root by editing **root's source definition** in `bootstrap/root-dev.yaml` and applying via the bootstrap process. Illustrative fragment:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

This fragment is merged into the existing root, not used to replace a complete Application. `prune: false` in the example enables automatic applying/drift correction without automatically deleting resources when files disappear from Git. Manual syncs requesting prune separately still need evaluation.

If enabling a similar fragment on the child Application, edit `application-shop-dev.yaml` in the control repo. Do not merely modify the live child via CLI and expect it to persist: root can revert the child back to its declared contents.

| Drift | Who reconciles? | Condition for self-correction |
|---|---|---|
| Child Application labels/project/source differ from control Git | Root Application | Root sync/self-heal per active policy |
| Workload ConfigMap differs from workload Git | Child Application | Child sync/self-heal per active policy |
| Live AppProject has broader destination than declared source | Root managing the project | Root sync/self-heal, if field is not ignored |
| Root Application edited live | Bootstrap source or system managing root | Not automatically protected just because root manages children |

You can drill minor drift on a declared label of the child once root `selfHeal` is genuinely enabled:

```bash
kubectl --context management -n argocd label application shop-dev \
  environment=live-test --overwrite
```

Observe root and the live label; expect the label to return to `dev` after reconciliation, unless the installation has ignores/mutations altering behavior. Check the actual field rather than waiting a fixed amount of time and assuming.

To see the difference between the two layers, keep the child on manual mode and modify the live ConfigMap in the lab:

```bash
kubectl --context management -n shop-dev patch configmap shop-settings \
  --type merge -p '{"data":{"releaseMarker":"live-only"}}'
argocd app get root-dev
argocd app get shop-dev
```

Root may remain Synced because the Application CR and AppProject did not change. The child is what reflects the ConfigMap drift. Inspect the child diff and sync to restore the marker according to the pinned workload SHA. After the drill, verify the live value matches desired state.

Do not use broad `ignoreDifferences` to mask all child Application drift. If a temporary operational exception is needed, identify the fields, owning source, expiration, and path back to Git. Ignoring source/project/destination differences can defeat declarative management.

## 12. Designing Prune, Finalizers, and Configuration Deletion

Three types of deletion are easily confused:

- A workload file is removed from the child's source.
- A child Application file is removed from root's source.
- The root Application or AppProject is deleted from Kubernetes.

If root prunes a child Application, that deletes the Application CR. Whether workload resources are subsequently deleted depends on finalizers and the child's deletion path. Setting `child.syncPolicy.automated.prune` to false does not automatically prevent cleanup when **the Application itself is deleted**.

| Change | What to check first |
|---|---|
| Removing ConfigMap from workload repo | Child prune and resource retention policy |
| Removing Application file from control repo | Root prune, child finalizers, whether source recreates it |
| Removing AppProject from root source | Whether Applications still reference it, project finalizer |
| Deleting root via CLI | Cascade/non-cascade and resources root manages |
| Renaming Application file while keeping `metadata.name` | May only move file location; still check rendered output |
| Changing Application `metadata.name` | May create a new Application and drop the old one |

In the baseline without auto-prune and without adding a child resource deletion finalizer, deleting a file does not automatically form an application cleanup plan. Resources may be left behind and will need clear ownership. Conversely, enabling prune/finalizers can turn a Git change into actual deletion across multiple layers.

If cascade lifecycle is desired, declare the finalizer on the Application following a reviewed decision:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Do not add it as harmless boilerplate. On root, it can cascade-delete managed resources including child Applications and projects; on a child, it can cascade-delete workloads. Both levels must be read before deleting.

The AppProject finalizer can keep a project in Terminating while Applications still reference it. Resolve references and teardown order rather than stripping all finalizers just to clean up the UI quickly. The mechanism is described in [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/) and [Project Specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/).

When tearing down the lab, first decide whether to keep or delete the ConfigMap; control root so it does not recreate the child; handle the child per that decision; and finally remove the remaining project/root. Do not run a bulk delete command by folder without knowing each resource's output and lifecycle.

## 13. Migrating Existing Configuration to Declarative Without Overlapping Management

If Applications/AppProjects were created via UI/CLI, moving to Git should start from the current inventory. Record names, namespaces, projects, source/revision/path, destinations, syncPolicy, finalizers, and current owners.

You can use live objects as reference, but do not commit raw API output as desired state. Strip system-generated fields like `status`, UID, resourceVersion, managedFields, and timestamps; inspect any running operation field separately. Retain intentional settings like required finalizers or annotations after verifying their meaning.

Helm/Kustomize values or annotations may contain sensitive data, so inspect them before placing exports in a repo. Repo/cluster credentials must not be imported into an Application just to make config "self-contained."

A possible ownership transfer sequence:

1. Create clean manifests with the same name/namespace and desired spec to retain.
2. Render and compare against live to catch unintended changes.
3. Choose the single source that will manage the object after migration.
4. Add resources to root or the declarative flow, inspecting diffs before syncing.
5. Sync, read live state, and confirm workloads are not unintentionally retargeted or switched in revision.
6. Stop old jobs or periodic operations that might overwrite different configuration.

Do not rename an Application just to match a folder name during the same ownership transfer. A new resource name can spawn a second Application managing the same workload while the old Application gets pruned. If renaming is needed, perform it as a separate lifecycle change.

Changing projects also requires ordering: create the new project with sufficient scope first; update the selected Applications; verify permissions and sync; only then narrow/remove the old project once no references remain. Do not delete the old project first and leave Applications missing a project mid-transition.

A commit revert can restore desired spec, but it does not automatically recover deleted data or undo all side effects of a sync. With source/destination changes, inspect actual state before syncing a revert, especially if the prior revision managed resources in another cluster.

## 14. Pre-Merge Checks and Troubleshooting

Before merging, check rendered output rather than reading individual files in isolation. An overlay can change project, namespace, or revision differently from the base's intent.

| Check category | Questions to answer |
|---|---|
| Resource identity | Are name/namespace unique and targeting the right Argo CD instance? |
| Source | Is the repo real, path/chart right, revision present, credentials available? |
| Destination | Is the cluster managed, and does the namespace exist or have a creation flow? |
| Project | Are repo/target/kind permitted, and are roles scoped correctly? |
| Lifecycle | At which layer do auto-sync, selfHeal, prune, and finalizers act? |
| Ownership | Do root, ApplicationSet, CLI, or other tools also write this object? |
| Render result | Are there unintended resources, sensitive Secrets, or self-bootstrapping loops? |

You can use `kubectl diff -k clusters/dev/control` to compare against the management cluster; the tool may return a non-zero exit code not only on errors, such as when differences exist to apply. When automating, handle exit codes per your tool's documentation. Dry-run/schema checks do not replace verifying Argo CD project policy or repo/cluster connectivity.

| Symptom | Priority check |
|---|---|
| Root cannot read repo | Repo credentials, URL, revision, and repo-server connectivity |
| Root reports AppProject/Application disallowed | Whitelist and destination of the bootstrap project |
| Child cannot find project | Whether project is applied, management namespace, and referenced name |
| Child source disallowed | `sourceRepos` of the right project, actual URL in use |
| Child destination rejected | Server/namespace and effective project scope |
| Workload sync Forbidden | Kubernetes RBAC of target credential, not just project role |
| Root Synced but workload unchanged | Child operation, pinned workload SHA, and child sync mode |
| Live edit reverted | Control Git/root/ApplicationSet still owns that field |
| File deleted but object remains | Prune disabled/not requested, resource retention, or finalizers |
| Project Terminating | Applications still reference the project or cleanup is incomplete |

The exercise is complete when root creates the child project and Application from the control repo, the child deploys the exact workload SHA into the right namespace, a promotion successfully updates the marker, drift is explained at the correct layer, and a deletion plan clearly accounts for retaining/deleting resources.

Declarative management brings reproducibility and reviewability to delivery configuration when every resource has a single owning source, appropriate edit permissions, and evidence across both control and workload layers. Keeping those boundaries clear turns Applications and AppProjects in Git into verifiable operational configuration rather than mere YAML copies of what appears in the UI.