# Managing Installation Configuration in Git by Pinned Version

## Lesson Objectives

After this lesson, you will be able to organize Argo CD installation configurations in Git, pin installation source versions, separate customizations from upstream, validate manifests before applying, and design upgrade workflows that are reviewable, traceable, and recoverable.

This lesson belongs to the **Installation** chapter of the `DEVOPS_ARGO_CD` module. GitOps should manage both workloads and the delivery layer's own configuration when appropriate. The focus here is making clear which source an Argo CD installation uses, which version it runs, and which customizations have been approved.

## 1. Why Pin Versions Instead of Only Saving Commands?

An install command pointing to a moving branch like `stable` can fetch different content on a later run. If Git only stores that command, you have not fully described the tested installation.

Compare:

```text
Moving source:
  .../argo-cd/stable/manifests/install.yaml

Source choosing a release:
  .../argo-cd/v3.6.3/manifests/install.yaml

More strictly identified source:
  .../argo-cd/<verified commit SHA>/manifests/install.yaml
```

`v3.6.3` in this lesson is a real release used to illustrate pinning; it is not a claim that this version is always the latest or suitable for every cluster. In practice, choose an approved release and verify compatibility. [Illustrative release v3.6.3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3).

Pinning versions helps answer:

- Which configuration was reviewed and applied?
- Can we re-render the exact same inputs?
- Which resources and parameters change in an upgrade?
- Has the live installation drifted from the approved configuration?

Pinning does not mean stopping updates. It turns updates into explicit changes rather than letting external sources change silently between installs.

## 2. Multiple Version Layers Must Be Distinguished

| Layer | Example | What to Control |
| --- | --- | --- |
| Team configuration repository | Commit holding overlays and policies | Approved customization revision |
| Argo CD manifest source | Upstream release tag or commit | Installation resource set |
| Helm chart if used | Specific chart version | Templates, defaults, and values schema |
| Component images | Tag/digest of server, controller, Redis, or sidecars | Actual running binaries |
| Rendering/apply tools | kubectl, Kustomize, or Helm | Manifest generation and apply behavior |
| Kubernetes | Management cluster API version | Compatibility with the installation bundle |

If using Helm, chart `version` and metadata `appVersion` are different concepts. Chart version identifies the chart package; image overrides can also make the actual running binary differ from `appVersion`. [Helm Chart Format](https://helm.sh/docs/topics/charts/).

For an Application reading Git, `targetRevision` is the configuration source revision, not automatically an image tag. Branch tracking and commit pinning are two distinct strategies. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

A useful mental model:

```text
Configuration commit C
  → pinned upstream release R
  → environment overlay E
  → rendered manifest M
  → actual images and resources in cluster
```

For strict reproducibility, external dependencies and tools must also be controlled. Pinning a URL while a plugin still pulls the "latest" dependency leaves the output non-deterministic.

## 3. Choosing One Way to Manage the Installation

Argo CD supports installing via manifests, combining with Kustomize, and using the community-maintained Helm chart. [Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

| Organization Pattern | Strengths | What Must Be Maintained |
| --- | --- | --- |
| Remote manifest at fixed release/commit + Kustomize | Separates upstream and customizations clearly, easy patch review | Source reachability and referenced version |
| Vendored verified manifests in Git | Keeps source copy inside team's repository | Update workflow, source verification, and upstream diffs |
| Fixed Helm chart version + values in Git | Separates install package and environment values | Chart version, dependencies, values, and image overrides |

Choose one owner for the same resources. Mixing `helm upgrade`, `kubectl apply` of another manifest bundle, and an Application syncing those same objects causes ownership and reconciliation conflicts.

You do not need to change install methods just to pin. What matters is that sources, versions, and customizations are explicit and go through the same review workflow.

## 4. Kustomize Repository Example

Suppose the management repository has this layout:

```text
platform-bootstrap/
├── argocd/
│   ├── base/
│   │   └── kustomization.yaml
│   └── overlays/
│       └── lab/
│           ├── kustomization.yaml
│           └── argocd-cm.patch.yaml
└── bootstrap/
    └── argocd-self.yaml
```

This is an illustrative layout in a learner's config repository. Bootstrap resources are separated from the install path to make initial Application creation clear.

### 4.1. Base Pinning the Upstream Manifests

File `argocd/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/manifests/install.yaml
```

The source in this example is the standard non-HA installation at a specific release. If HA is needed, pick the proper bundle and topology, then review that change as a separate decision.

Kustomize combines resources with patches to build final configurations. [Managing Kubernetes Objects Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

Git tags are commonly used as release markers, though under Git governance a tag can still be moved if the upstream permits it. When stricter source identity is required, use a verified commit SHA or vendor verified contents alongside provenance details. Also ensure actual artifacts/images follow appropriate immutability policies.

### 4.2. Overlay Holding Environment Customizations

File `argocd/overlays/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - ../../base
patches:
  - path: argocd-cm.patch.yaml
```

File `argocd/overlays/lab/argocd-cm.patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.lab.example.test
```

The URL value is an example; replace it with a real configured endpoint if used. The patch's purpose is to illustrate keeping environment-specific configs outside upstream manifests. Real settings like SSO, RBAC, resources, and ingress must be chosen per requirements.

Do not manually edit remote/vendored upstream content without tracking differences. On upgrades, you must know which parts come from the project and which are team decisions.

If changing the installation namespace away from `argocd`, check ServiceAccount references in RBAC and related fields; changing `-n` on a single command does not guarantee all references align. [Install in a Custom Namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

## 5. Rendering and Reviewing Before Writing to Cluster

From the config repository root, inspect Git changes and render:

```bash
git status --short
git diff
kubectl kustomize argocd/overlays/lab
```

The rendered output is what needs evaluation, not just a few lines in the overlay. Reviews should focus on:

- Resource kinds, names, namespaces, and CRDs.
- Images and flags/parameters for each component.
- RBAC, ServiceAccounts, and permission scope.
- Replica counts, Redis config, and topology if changed.
- ConfigMaps, ingress, TLS, and Secret references.
- Resources appearing, disappearing, or changing identity.

Inspect diffs against the lab cluster with:

```bash
kubectl --context kind-argocd-lab -n argocd diff --server-side -k argocd/overlays/lab
```

Diff requires proper access permissions and a live cluster API. In automation, distinguish exit codes indicating diffs from exit codes indicating execution failures; do not treat every non-zero exit code as the same condition.

A clean render does not prove the API will accept all resources or Pods will become ready. It verifies one stage of the install pipeline. You must still check permissions, admission policies, and post-apply behavior.

## 6. Applying the Approved Configuration

Assuming the namespace and lab cluster are prepared, a current manifest install workflow can use server-side apply:

```bash
kubectl --context kind-argocd-lab -n argocd apply --server-side --force-conflicts -k argocd/overlays/lab
```

Current Argo CD documentation requires server-side apply for manifest bundles because certain CRDs exceed client-side apply limits, and provides examples using `--force-conflicts`. The force flag affects field ownership during conflicts, so understand which tool manages existing resources before using it on a running install. [Upgrade and Apply Guide](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/).

Do not treat a successful apply exit code as the sole criterion. Check workloads using the actual names of your installation:

```bash
kubectl --context kind-argocd-lab -n argocd get pods
kubectl --context kind-argocd-lab -n argocd get deployments,statefulsets
kubectl --context kind-argocd-lab -n argocd rollout status deployment/argocd-server --timeout=180s
kubectl --context kind-argocd-lab -n argocd get events --sort-by=.lastTimestamp
```

Continue verifying API/UI access, login, repo-server manifest generation, and one test Application passing through observation/sync. That provides operational proof beyond configuration merely sitting in Git.

A manual `kubectl apply` from Git is still version-controlled. For continuous automated reconciliation of the installation itself, add a management layer such as a self-managing Application or another management system.

## 7. Two Pinning Layers When Argo CD Manages Itself

Argo CD can use an Application to manage the installation resources of the instance itself. Documentation describes this pattern and requires `ServerSideApply=true` in the corresponding sync options. [Manage Argo CD Using Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Example Application pointing to the config repository:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: argocd-installation
  namespace: argocd
spec:
  project: platform-admin
  source:
    repoURL: https://git.example.com/platform/platform-bootstrap.git
    targetRevision: main
    path: argocd/overlays/lab
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
```

This example assumes a `platform-admin` project is prepared with suitable permissions and limits for managing the installation. The URL is a sample address. Automated sync and prune are omitted so learners can inspect the flow before enabling automation.

There are two layers to read separately:

```text
Application.targetRevision = main of config repository
base.resources            = pinned upstream release
```

Branch `main` changes when PRs merge, yet upstream binaries do not change unless a PR changes the pin or image. If your process requires locking environment config revisions too, pin the Application to a commit SHA and update that revision when promoting new builds.

Do not confuse two requirements: pinning the upstream software version and pinning the customization repository revision. Both can be used together depending on your chosen release model.

### Bootstrapping Still Needs a Starting Point

Argo CD cannot self-sync its initial install before it exists. You need a bootstrap path, such as applying the approved configuration with `kubectl`, then creating the self-managing Application and transitioning ownership in a controlled manner.

If a configuration change breaks Argo CD itself, you must have Kubernetes access and a recovery procedure that does not depend entirely on the broken UI. Self-management does not eliminate bootstrap, backup, and recovery responsibilities.

For an Application managing the CD layer itself, carefully design whether prune is enabled and how deletion lifecycles behave. Deleting a management resource can affect the very tool performing reconciliation.

## 8. When Using Helm: Pin the Chart and Store Values

With a Helm workflow, the same principle applies: keep a specific chart version and values in Git. A selection record may include:

```text
Chart: argo/argo-cd
Chart version: specific approved version
Values: argocd/values/lab.yaml at config commit
Image overrides: state explicitly if any
Helm/tool version: version used for verification
```

This is an informational template, not a literal runnable command. In practice, substitute real versions and verify chart metadata/schemas for that version.

Upgrading a chart from version A to B can simultaneously alter templates, defaults, CRDs, and how values are interpreted. Keeping the values file unchanged does not mean the rendered manifests stay unchanged.

If an Application pulls a chart from a Helm repository, `targetRevision` selects the chart version; if an Application reads a chart stored in Git, it selects the Git revision. Identify the source type before interpreting the version field. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Do not merely edit an image tag to simulate a full Argo CD upgrade while skipping release manifest changes. Upgrade guides recommend applying the complete manifest set after reviewing corresponding notes. [Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/).

## 9. Upgrade Workflow Through Git

```mermaid
flowchart LR
    V[Select new release or chart] --> N[Read release notes and upgrade guide]
    N --> PR[PR updating pin and needed customizations]
    PR --> R[Render and review diff]
    R --> LAB[Test in lab or staging]
    LAB --> MERGE[Merge per policy]
    MERGE --> APPLY[Sync or apply to environment]
    APPLY --> OBS[Verify functionality and observe]
```

An upgrade PR should tell reviewers:

- Which pin changed and why that version was selected.
- Whether minor/major boundaries requiring upgrade guides are crossed.
- Notable CRD, RBAC, image, and configuration changes.
- Which patches or values had to be adjusted for upstream changes.
- Which functions were tested and what limitations remain.
- How rollback was evaluated for these specific changes.

In multi-environment workflows, the same pin change can be promoted after lab/staging pass checks. There is no need to copy an untracked manifest bundle to install production.

Argo CD docs require checking breaking changes when upgrading across relevant versions. Changing one version line is a brief edit, but the real change scope depends on release contents. [Upgrade Guide](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/).

## 10. Reverting a Commit Does Not Guarantee Safe Downgrade

Git helps recover old configurations and create a revert change with clean history. However, returning to an older pin still requires checking CRD compatibility, migrated configurations, data behavior, and supported downgrade paths.

| What Git Can Retrieve | What Still Must Be Evaluated |
| --- | --- |
| Old config commit | Can the older binary read current state? |
| Old overlay/values | Have any fields or defaults changed meaning? |
| Old manifest pin | Are CRDs/APIs and converted data compatible? |
| Approver history | Do operators have permissions and access paths to execute recovery? |

When an incident renders Argo CD unavailable, merging a revert alone will not self-apply; the reconciler must be healthy. You need an execution plan using a suitable bootstrap/recovery path.

Backing up management configs and required data complements Git pinning. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/).

## 11. Managing Drift of the Installation Itself

If someone scales or edits a ConfigMap directly, the cluster can drift from the Git overlay. When the installation is managed by an Application, diff and sync policies can detect or revert changes back to declared state.

When emergency intervention is necessary, document the edited fields and move valid decisions back into the managed source before re-enabling automation per process. A change living only in live objects can be lost on the next sync or cluster rebuild.

Do not export full live YAML and commit it verbatim as canonical config. Strip Kubernetes-managed fields and sensitive data, and define precisely which parts Git owns.

Secrets do not become safe simply because `data` fields are base64-encoded. For credentials, private keys, or tokens, use an appropriate secret management mechanism and store only references or data protected by design.

## 12. Criteria for a Reproducible Installation Config

| Question | Evidence Needed |
| --- | --- |
| Know which upstream version? | Specific release/commit or artifact |
| Know which customizations? | Overlay/values in an approved commit |
| Know what rendered it? | Recorded tools and inputs |
| Any moving dependencies? | Checked remote references, chart dependencies, and plugins |
| Know where it applies? | Clear context/cluster, namespace, and apply method |
| Does it function? | Checked API, auth, rendering, and appropriate Application flows |
| Are upgrades traceable? | PR, diff, and test results |
| Is there a recovery path? | Compatible workflow and required data/credentials |

Pinning is one link in the chain of evidence. It delivers value when sources are reviewed, outputs are tested, and live configuration can be traced back to a commit.

## 13. Analysis Exercise

A repository contains a `kustomization.yaml` reading `stable/manifests/install.yaml`, yet the team says "it is pinned because our repo has a commit." Later, an operator edits an image directly on the cluster without updating Git.

Answer:

1. Which inputs can still change without the team's commit changing?
2. How does replacing `stable` with a specific release improve traceability?
3. When is a commit SHA or storing verified source contents needed?
4. Why is editing only an image insufficient to represent an Argo CD upgrade?
5. If Argo CD manages itself with self-heal active, how may the live edit be handled?

Hint: upstream sources and dependencies can float; releases/commits make source selection explicit; stricter identity needs proper immutability policies; releases also include CRDs/RBAC/params; the reconciliation loop may revert live fields back to the managed config.

Manage installations along the chain **pin source → store customizations → render → review → apply → verify**. This chain turns Argo CD installations and upgrades into explainable, repeatable, and traceable changes in Git.
