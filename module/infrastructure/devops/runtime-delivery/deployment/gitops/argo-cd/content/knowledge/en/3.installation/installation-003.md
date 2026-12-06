# Choosing the Right Installation Manifest or Managed Helm Chart

There are two common ways to deploy Argo CD onto Kubernetes: using a release's manifest bundle or using a maintained Helm chart for Argo CD. Both create Kubernetes resources, but they differ in how customizations are expressed, versions are managed, changes are tracked, and lifecycles are handled.

A sound decision should answer: where the installation source comes from, which version has been approved, who owns the resources after installation, and how the next upgrade will be executed.

This lesson belongs to the **Installation** chapter. It provides selection criteria and a practical framework for dev environments; it does not hardcode a "latest" version because releases, Kubernetes support, and chart structures evolve over time.

After this lesson, you will be able to:

- Choose between manifests and Helm based on your team's capabilities and workflows.
- Distinguish chart version, Argo CD version, and running images.
- Pin installation inputs so results are reproducible.
- Define how CRDs, values, overlays, and ownership are managed.
- Plan upgrade and rollback paths before installing.

## 1. Choose the Management Mechanism Before Choosing Commands

A short install command does not describe an entire operational system. Before running commands, decide:

| Question | Why Answer It? |
|---|---|
| Installing for learning, testing, or serving multiple teams? | Affects component topology and availability level |
| Which cluster will Argo CD be deployed into? | Affects controller permissions and cluster connectivity |
| Who updates the installation config? | Establishes the long-term source of management |
| Which version is used and why? | Reproducibility, support, and compatibility assessment |
| Who manages the CRDs? | Prevents two tools from upgrading simultaneously or missing schemas |
| Where are customizations stored? | Prevents manual edits from being lost during upgrades |
| How are removals or tool migrations handled? | Prevents accidentally deleting active resources and configs |

For example, a team already using Kustomize for infrastructure can manage upstream manifests with overlays. A team with an established Helm release workflow can use the chart with reviewed values.

Both models can be stored in Git. GitOps neither mandates choosing Helm nor excludes Helm.

## 2. Three Things Often Lumped Together as "The Install"

### 2.1. The Argo CD Distribution

The Argo CD project provides manifest bundles for different installation models. They define components, permissions, services, and related resources.

You must choose the right variant for API/UI, permission, and availability requirements. A Core installation has a different feature scope than a full installation; a non-HA installation has different goals than an HA installation.

### 2.2. The Helm Chart Package

A chart is a package of templates and default values to render resources. Charts have their own versioning lifecycle and can offer options for integrations, ingress, resources, replicas, and other settings.

The Argo CD installation docs point to the chart in the `argoproj/argo-helm` repository and note that it is community-maintained. You should review both Argo CD release notes and changes in the selected chart. [Argo CD Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/)

### 2.3. Organization-Specific Configuration

These are decisions tailored to your environment:

- Namespace and release name.
- Permission model.
- Availability level and Pod placement.
- Requests/limits.
- TLS and UI/CLI/API access methods.
- SSO, RBAC, and trusted configuration sources.
- Repository connections, clusters, and credential provisioning.
- Metrics, alerting, and recovery plans.

Do not equate "using the chart" with "already having all production settings." Likewise, do not treat upstream manifests as a final configuration fit for every organization.

## 3. Comparing Manifests and Helm Charts

| Criterion | Release Manifests | Version-Pinned Helm Chart |
|---|---|---|
| Primary inputs | Upstream manifests and patches/overlays | Chart, values, and chart dependencies |
| Customization method | Edit managed copy or use Kustomize/patches | Override values per chart configuration API |
| Reproducibility | Pin release/commit and store customizations | Pin chart, values, and effective overrides |
| Operation history | Git plus chosen deployment mechanism | Git and, if using Helm CLI, release history |
| Upgrades | Diff old/new manifests and apply overlays | Review chart changes, bump version, inspect rendered output |
| CRDs | Follows manifest bundle and management workflow | Depends on how that specific chart packages CRDs |
| Team responsibility | Direct understanding of resources and patches | Understanding values, templates, defaults, and chart behavior |
| Common pitfalls | Hand-editing upstream, forgetting to pin, missing patches | Confusing chart/app versions, stale values, release ownership conflicts |

### When Manifests Fit Well

- The team wants to track upstream resources directly.
- Customizations can be expressed cleanly via overlays.
- The team already has a YAML/Kustomize review workflow.
- No extra Helm release layer is needed for lifecycle management.

### When Helm Fits Well

- The team already manages platform components with Helm.
- Many chart-supported settings need parameterization.
- Processes exist to manage values and track releases.
- Someone reviews chart changes and inspects rendered output on upgrades.

If the team is unfamiliar with both, manifests can be used in the first lab to observe raw resources, followed by evaluating Helm in a separate environment. That is a learning choice, not a mandatory production sequence.

## 4. Pinning Versions to Know Exactly What You Are Installing

### 4.1. With Manifests

A URL containing a moving branch such as `stable` or `main` can return different contents at two different times. This is useful for illustrative documentation but insufficient for long-term operational inputs.

Select a specific release or commit approved by the team. You can:

- Reference a URL with a specific release tag.
- Store verified manifests in a `vendor` directory of the management repository.
- Record the source, revision, and artifact integrity verification details.
- Keep patches/overlays separate for easy comparison when upstream changes.

A team-recorded checksum helps detect file modifications relative to the reviewed copy; it does not by itself prove the original release source is trustworthy if the initial retrieval step was uncontrolled.

### 4.2. With Helm

There are at least three pieces of information:

| Field | Meaning |
|---|---|
| Chart `version` | Version of the template and defaults package |
| `appVersion` | Application version metadata declared by the chart |
| Effective image tag/digest | Actual artifact that will run after merging values and overrides |

The chart version is not the Argo CD version. A chart bump can alter templates or defaults even when the image stays unchanged. Conversely, image overrides can cause the running image to differ from what a reader infers from `appVersion`.

Helm specifies `version` and `appVersion` as separate fields in `Chart.yaml`; `appVersion` does not play the same role as the chart `version`. [Helm Charts](https://helm.sh/docs/topics/charts/)

### 4.3. Recording an Input Set

~~~text
Mechanism: manifest or Helm
Source:
Manifest/chart version:
Expected Argo CD version:
Effective images:
Kubernetes version:
Deployment tool version:
Overlay/values path:
CRD management approach:
Owner:
~~~

Having only a single line saying "Argo CD installed" leaves you without the data needed for reproduction or upgrade assessment.

## 5. Selecting Installation Variants and Permission Scope

Packaging format and deployment topology are two independent decisions. Whether using manifests or a chart, you must still select appropriate components and permissions.

### Questions to Evaluate

- Are the API server, Web UI, and SSO required?
- Does one instance need to serve multiple teams?
- Are workloads in the same cluster or external clusters?
- What boundary does the namespace represent in the permission model?
- Which components need multiple replicas or multi-node distribution?
- How are Redis and dependencies managed?

Installing into a dedicated namespace does not mean all permissions of the installation are restricted to that namespace. You must inspect ClusterRoles, ClusterRoleBindings, CRDs, and destination cluster credentials.

`namespace-install.yaml` has different characteristics from `install.yaml` and omits CRDs. Using a non-default namespace also requires checking role binding subjects and related namespace references. [Argo CD Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/)

For HA requirements, design appropriate topology and dependencies. Simply increasing API server replicas does not automatically make the whole system HA.

## 6. Hands-On Workflow with Release Manifests

The commands below are a PowerShell practice framework for a newly authorized environment. They are not run automatically in the lesson. Placeholder values must be replaced with versions verified against your environment's Kubernetes version and support policy.

### 6.1. Downloading the Exact Artifact for Review

~~~powershell
$argoCdVersion = '<ARGO_CD_VERSION>'

if ($argoCdVersion -notmatch '^v\d+\.\d+\.\d+$') {
    throw 'Please set a specific release version, e.g., in the form vX.Y.Z.'
}

New-Item -ItemType Directory -Force -Path './vendor/argo-cd' | Out-Null

$argoManifestUrl = "https://raw.githubusercontent.com/argoproj/argo-cd/$argoCdVersion/manifests/install.yaml"

Invoke-WebRequest -Uri $argoManifestUrl -OutFile './vendor/argo-cd/install.yaml'

Get-FileHash -Algorithm SHA256 -LiteralPath './vendor/argo-cd/install.yaml'
~~~

This is the full non-HA installation variant to illustrate the workflow. For different needs, select the appropriate manifest bundle before downloading.

After downloading, inspect components, permissions, and images. Do not manually edit multiple places inside the vendored file and forget to record differences from upstream.

### 6.2. Separating Customizations into an Overlay

A usable structure:

~~~text
argo-cd-installation/
├── vendor/
│   └── argo-cd/
│       └── install.yaml
└── overlays/
    └── dev/
        └── kustomization.yaml
~~~

File `overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - ../../vendor/argo-cd/install.yaml
~~~

Reviewed patches can be added when customization is needed. For instance, keeping the default namespace avoids introducing namespace-renaming problems during a first install.

Render before applying:

~~~powershell
kubectl kustomize ./overlays/dev
~~~

Rendering shows the output, though it does not prove the cluster has enough permissions, APIs, or resources to accept and run every component.

### 6.3. Applying in the Target Environment

After reviewing inputs and verifying the right kubecontext:

~~~powershell
kubectl config current-context

kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -

kubectl apply --server-side --namespace argocd --kustomize ./overlays/dev
~~~

Server-Side Apply is suitable for avoiding client-side apply annotation size limits on large CRDs. If field ownership conflicts occur on an existing system, investigate the field manager and ownership transition plan before forcing overrides.

Upstream upgrade guides may use specific flags for their upgrade paths; incorporating those flags into your team's process should be based on actual installation state. [Argo CD Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)

### 6.4. Keeping the Management Mechanism Consistent

Once using an overlay as the management source, long-term changes should go into the overlay or an upgraded vendored base. Editing Deployments directly in the cluster creates drift that the next apply may overwrite.

## 7. Hands-On Workflow with a Helm Chart

### 7.1. Adding the Source and Inspecting the Chosen Version

~~~powershell
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update

$argoChartVersion = '<CHART_VERSION>'

if ($argoChartVersion -notmatch '^\d+\.\d+\.\d+$') {
    throw 'Please set a specific chart version in the form X.Y.Z.'
}

helm show chart argo/argo-cd --version $argoChartVersion
helm show values argo/argo-cd --version $argoChartVersion
~~~

Read the chart version, `appVersion`, Kubernetes requirements, and documentation for the **exact chart version**. A README on the main branch may describe values keys that do not exist in your chosen version.

This framework uses stable releases in `X.Y.Z` format. If your team is evaluating prereleases, adjust version selection and testing processes accordingly.

### 7.2. Saving Values Intentionally

Minimal `values-dev.yaml` example expressing internal access intent and chart-managed CRDs:

~~~yaml
crds:
  install: true
  keep: true

server:
  service:
    type: ClusterIP
  ingress:
    enabled: false
~~~

This example is not designed as HA or a complete production configuration. Confirm these keys exist in the pinned chart and inspect the rendered output.

Recording only the values your team intends to control makes diffs easier to read. Copying all defaults into a custom values file can cause future upgrades to silently retain many old decisions whose purpose nobody remembers.

Credentials and secrets should not be copied in plaintext into values files for committing. Use a secret management mechanism appropriate for your environment.

### 7.3. Rendering for Review

~~~powershell
helm template argocd argo/argo-cd --namespace argocd --version $argoChartVersion --include-crds --values ./values-dev.yaml
~~~

Inspect at least:

- Namespaces and resource names.
- Effective images.
- CRDs and RBAC scope.
- Enabled/disabled components.
- Service types and access paths.
- Storage, replicas, and related topology requirements.
- ConfigMaps, Secrets, and sensitive data that may appear in output.

Local rendering does not substitute for all Kubernetes API validations. If saving rendered output to a file for review, protect that file according to the sensitivity of the data inside.

### 7.4. Installing with Helm CLI

After verifying the environment and approving rendered output:

~~~powershell
kubectl config current-context

helm upgrade --install argocd argo/argo-cd --version $argoChartVersion --namespace argocd --create-namespace --values ./values-dev.yaml --wait --timeout 10m
~~~

`--version` pins the chart. `--values` passes the reviewed configuration. `--wait` and timeout instruct Helm to monitor conditions it supports within a bounded duration; they do not replace post-install functional verification of Argo CD.

Verify flags against the Helm version used in your environment. Command documentation describes upgrade behavior, values handling, and wait/rollback options for the corresponding tool version. [Helm Upgrade](https://helm.sh/docs/helm/helm_upgrade/)

Observe the release:

~~~powershell
helm list --namespace argocd
helm status argocd --namespace argocd
helm history argocd --namespace argocd
~~~

A successful release status alone is not enough to prove Git connectivity, SSO, destination clusters, and applications are all working.

## 8. CRDs Require a Separate Lifecycle Decision

Application, AppProject, and ApplicationSet are custom resources. Their schemas are registered via CRDs, which are cluster-scoped.

Three decisions must be stated explicitly:

1. Which tool installs the CRDs initially?
2. Which tool upgrades the CRDs on version changes?
3. Are CRDs and custom resources kept or deleted when uninstalling components?

Helm handles CRDs placed in the `crds/` directory specially; that mechanism does not share the same upgrade and deletion behavior as regular templated resources. Do not apply a single generic Helm rule and assume all charts manage CRDs identically. [Helm: Custom Resource Definitions](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)

The Argo CD chart documents its own CRD management, including `crds.install` and `crds.keep` options; chart versions that moved CRDs into templates behave differently from older packaging styles. Read the documentation for your selected version. [Argo CD Chart README](https://raw.githubusercontent.com/argoproj/argo-helm/main/charts/argo-cd/README.md)

### Two Usable Models

| Model | Condition for Clear Operation |
|---|---|
| CRDs managed by the same mechanism installing Argo CD | Know exact upgrade, retention, and deletion behavior of the manifests/chart |
| CRDs managed by a separate platform workflow | Compatible versioning, deployment ordering, and a single owner |

If managing CRDs outside the chart, configure the chart not to compete for ownership of them. If the chart manages CRDs, avoid a separate job periodically applying schemas from a moving branch.

Deleting a CRD can cascade into deleting custom resources of that kind. Never treat uninstalling and reinstalling CRDs as a routine troubleshooting step.

## 9. Helm CLI and Argo CD Rendering Helm Are Two Different Models

The phrase "install with Helm" can refer to two things:

~~~mermaid
flowchart TD
    Chart["Chart and values"]
    HelmCLI["Helm CLI"]
    Release["Helm release and resources"]
    Argo["Argo CD renders chart"]
    Managed["Resources reconciled by Argo CD"]
    Chart --> HelmCLI
    HelmCLI --> Release
    Chart --> Argo
    Argo --> Managed
~~~

### Helm CLI Manages the Release

You run install/upgrade via Helm. Helm stores release metadata, and release lifecycle operations happen through that tool.

### Argo CD Uses Helm for Rendering

An Application references a chart; Argo CD uses Helm to render manifests and then manages resource lifecycles via Argo CD reconciliation. This is not the same model as operating releases with the Helm CLI. [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)

Consequently, a chart deployed by Argo CD does not automatically appear as a Helm CLI release in `helm list`.

### Choosing One Long-Term Owner

If the Helm CLI manages a set of resources and an Application also reconciles that exact same set, the two paths can overwrite each other's values.

Before migrating tools, you need to:

- Inventory resources and ownership metadata.
- Render with the expected names and configuration.
- Check for diffs or ownership conflicts.
- Decide how to handle release history.
- Agree on which tool stops writing.
- Hand over with monitoring and a rollback plan.

Running Helm install over existing manifests is not a risk-free migration. Similarly, applying upstream manifests over chart-managed resources can wipe out chart customizations.

## 10. What to Verify After Installation?

Inspect live resources first:

~~~powershell
kubectl --namespace argocd get deployment,statefulset,pod,service
kubectl --namespace argocd get events --sort-by=.metadata.creationTimestamp
kubectl get crd applications.argoproj.io appprojects.argoproj.io applicationsets.argoproj.io
~~~

The component set depends on the chosen installation type. Do not treat a missing API server as an error if you intentionally installed Core; conversely, do not pick Core and wait for the full Web UI to appear.

### Verification Levels

| Level | What to Check |
|---|---|
| Resources | Correct components, namespaces, CRDs, and permissions |
| Runtime | Pods Ready, no scheduling/image/config errors |
| Access | UI/CLI/API per designed access method |
| Identity | Login, groups, and effective permissions work properly |
| Sources | Repositories are readable and configs render |
| Destination clusters | Read/write permissions within approved scope |
| GitOps | A dev Application reconciles and reports expected results |
| Operations | Metrics, alerts, secrets, and owners have clear procedures |

Testing a small dev Application validates the path from source to cluster. There is no need to put production workloads onto a freshly installed instance just to verify the UI.

## 11. Planning Upgrades and Rollbacks From the First Install

### With Manifests

- Update the pinned upstream version in a dedicated, easy-to-review change.
- Diff old and new resources.
- Re-apply overlays and confirm patches still match.
- Inspect CRD schemas, RBAC, and added/removed components.
- Test in a representative environment and roll out per plan.

### With Helm

- Read release notes for both the chart and target `appVersion`.
- Compare defaults and changed values keys.
- Render with saved values.
- Inspect CRDs, resource names, and dependencies.
- Execute through the proper release owner or Application mechanism.

Do not treat bumping only the chart's image tag as equivalent to upgrading to the appropriate chart. Templates, schemas, and parameters in the new version may also require changes.

### Rollback Has Multiple Layers

Helm rollback or reverting manifests can restore part of the resources to prior inputs, but does not automatically guarantee restoring all state after schema changes, secrets updates, or out-of-band configuration changes.

You need proper backups and recovery procedures for Argo CD administrative data, credentials, necessary keys, and off-Git components. Application workloads and data have their own protection plans.

## 12. Common Selection Mistakes

| Practice | Possible Consequence | Correction |
|---|---|---|
| Installing from a moving branch without recording version | Hard to reproduce inputs | Pin release/commit or chart version |
| Treating chart version as Argo CD version | Misjudging changes | Record chart, appVersion, and effective images |
| Using values from a newer README on an old chart | Keys ignored or misrendered | Read documentation for the exact version |
| Upgrading only images while skipping chart/manifests | Missing schema or parameter changes | Evaluate the install as a complete configuration bundle |
| Two processes managing CRDs simultaneously | Conflicts or schema reversion | Choose a single owner |
| Hand-editing Deployments post-install | Customizations lost on next update | Put changes into overlays/values |
| Increasing replicas and calling it full HA | Dependencies or topology remain single points of failure | Evaluate each component and node constraints |
| Uninstalling to retry without inventorying | May lose configs or custom resources | Design migration and preservation first |
| Committing credentials into values | Exposing sensitive data via Git/rendering | Use managed secret mechanisms |
| Checking only Pod Running status | Missing permissions, connectivity, and reconciliation issues | Verify all required functional levels |

## 13. Exercise: Making a Decision and Saving the Install Inputs

Choose an authorized dev environment or lab cluster.

### Part A: Record the Selection

Complete a short record:

~~~text
Goal:
Chosen mechanism: manifest / Helm
Rationale:
Source and version:
Target Kubernetes:
Installation variant:
Access method:
CRD management approach:
Overlay/values location:
Long-term owning tool:
Upgrade procedure:
Verification criteria:
Rollback plan:
~~~

### Part B: Prepare Reviewable Outputs

1. Fetch the exact pinned manifests or chart.
2. Store customizations using the chosen mechanism.
3. Render and inspect components, permissions, images, and CRDs.
4. Clearly explain which settings rely on defaults.
5. Identify in advance any outputs that may contain secrets.
6. Assess compatibility and environment resources.

### Part C: Install and Verify Within Practice Scope

Use one workflow from the lesson on a clean environment. Then compare live resources against rendered output, verify access, and run one dev Application reconciliation.

The saved result should be reproducible inputs paired with operational evidence. A good selection is one the team can explain, review, and maintain through the next upgrade.
