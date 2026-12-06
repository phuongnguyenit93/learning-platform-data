# Choosing an Argo CD Version and Checking the Supported Kubernetes Matrix

Choosing an Argo CD version is a decision about an **operational combination**: the Argo CD release, Kubernetes clusters, CLI, installation package, CRDs, and manifest rendering tools. A newer release does not automatically prove that this combination fits your environment.

This lesson opens the **Installation** chapter of the `DEVOPS_ARGO_CD` module. You will build a version-selection record backed by verifiable sources before installing, then use that record when practicing Application, ApplicationSet, Helm/Kustomize, and upgrades.

## 1. Required Outputs Before Running Install Commands

A clear decision must answer:

| Fact | Question to Finalize |
|---|---|
| Argo CD | Which exact release tag is selected and why? |
| Kubernetes | Which versions do the cluster running Argo CD and the destination clusters use? |
| Support window | Does the Argo CD branch still receive patches? |
| Test matrix | Are the relevant Kubernetes minor versions listed in the row for the chosen Argo CD minor? |
| Installation method | Will you use manifests, Kustomize, a Helm chart, or a vendor-managed mechanism? |
| Dependencies | Which CLI, chart, CRDs, Helm/Kustomize/plugins, and integrations need verification? |
| Verification | Which lab will you use and which behaviors will you test before moving to the primary environment? |

The output is not just "use the stable version." It is a specific version, source documentation, verification date, and a list of met/unmet conditions.

## 2. Distinguishing Version Types and Labels

### 2.1. Product, Chart, and CLI Versions

| Type | Example | Meaning |
|---|---|---|
| Argo CD release | `v3.6.3` | Argo CD software version |
| Minor branch | `3.6` | Group of patch releases belonging to the same minor |
| Helm chart version | `10.20.0` | Chart package version used to install Argo CD |
| Chart `appVersion` | `v3.6.3` | Metadata about the application version bundled by the chart |
| Kubernetes server | `v1.35.x` | Cluster API server version |
| Argo CD CLI | Output of `argocd version --client` | Client binary on the operator/CI machine |

Helm defines `version` for the chart and `appVersion` for the application as two separate fields. `kubeVersion`, if present, is the Kubernetes version range that the chart declares compatibility with. Do not treat the chart version number as the Argo CD version number. [Helm Charts](https://helm.sh/docs/topics/charts/)

### 2.2. Stable/Latest Are Time-Dependent References

A URL containing `stable`, the `en/stable` documentation site, or the `latest` release link can point to newer content in the future. They are convenient for finding candidates, but when recording an installation profile you must store the specific tag/version.

For example:

```text
Find candidate: Releases page and stable documentation
      -> cross-check against environment conditions
        -> choose a specific vX.Y.Z
          -> pin manifest/chart/image and record verification sources
```

A specific release tag makes reproduction clearer than a moving branch. In environments requiring stricter artifact verification, add digest/signature/provenance checks according to the release mechanism and your organization's process.

### 2.3. GA and Prereleases Serve Different Goals

A release candidate may be suitable for testing pre-release features in a lab. For the baseline of a hands-on course or production system, start from a maintained GA release and evaluate relevant patches and changes.

Do not look solely at numerical ordering to treat an `rc` build as a better operational choice than a verified GA release. You must know whether the goal of the exercise is evaluating new features or building a stable environment.

## 3. Three Compatibility Concepts to Read Separately

### 3.1. Supported Argo CD Branches

The current release policy states that only the three most recent minor releases are eligible to receive patches; older minor releases are considered EOL and no longer receive bug fixes or security patches under that policy. Therefore, the fact that an old version "still runs" is not enough to choose it as a new baseline. [Argo CD Release Process and Cadence](https://argo-cd.readthedocs.io/en/stable/developer-guide/release-process-and-cadence/)

The list of branches still within the support window changes whenever a new minor is released. Re-check it at decision time rather than inferring support status from the date an old guide was written.

### 3.2. Tested Kubernetes Versions

The Installation documentation titles the table **Tested versions**. Read it accurately: it is evidence of the Kubernetes versions tested by the project for each Argo CD minor. A version outside the table does not automatically become compatible just because one install attempt succeeded; conversely, you should not conclude absolutely that it "cannot run" solely because it is absent from the table. [Argo CD Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/#tested-versions)

If an environment falls outside the published tested scope, evaluate it separately and address the evidence gap before choosing the operational combination.

### 3.3. Workload Compatibility and Kubernetes Lifecycle

The Argo CD matrix does not guarantee that every chart, CRD, operator, or application API will work on that cluster. Kubernetes also has its own support lifecycle and component version-skew policy; for instance, the rule for `kubectl` is not the Argo CD matrix. [Kubernetes Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/)

A combination may appear in the Argo CD table yet still require an upgrade because Kubernetes has reached end-of-support under upstream or provider policy. Conversely, a provider keeping a Kubernetes version in a custom support program does not by itself prove that every Argo CD version has been tested against it.

## 4. Example Matrix Verified at a Point in Time

**Reference point: 2026-11-30.** The official GitHub Releases page at this time marks `v3.6.3` as Latest. This is a date-stamped fact, not an instruction to always install this exact tag whenever you read the lesson. [Argo CD v3.6.3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3)

The matrix file in tag `v3.6.3` itself states:

| Argo CD minor | Tested Kubernetes minors |
|---|---|
| `3.6` | `1.37`, `1.36`, `1.35`, `1.34` |
| `3.5` | `1.36`, `1.35`, `1.34`, `1.33` |
| `3.4` | `1.35`, `1.34`, `1.33`, `1.32` |

Pinned release source: [tested-kubernetes-versions.md at v3.6.3](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/docs/operator-manual/tested-kubernetes-versions.md).

How to use the table:

1. Select the row for the candidate Argo CD minor.
2. Cross-check every Kubernetes minor in the environment to be operated.
3. Check specific patches, release notes, and the remaining conditions.
4. Record the documentation source version and verification date.

Do not use this table to infer "Argo CD 3.6 supports all Kubernetes from 1.34 onward" or "Kubernetes 1.33 can use 3.6 because it is only one minor off." The table lists specific versions; a one-minor skew rule from another tool does not extend the table.

## 5. Building an Inventory Before Choosing a Candidate

### 5.1. Distinguishing Management Cluster and Destination Cluster

The management cluster is where Argo CD components run and where Application/AppProject resources are stored. Destination clusters are where Argo CD deploys workloads. Both roles can reside on the same cluster or be separated.

A minimal inventory:

| Cluster | Role | Kubernetes API server | Distribution/Provider | Planned Changes |
|---|---|---|---|---|
| `mgmt-lab` | Runs Argo CD | Fill in actual version | Fill in details | Fill in roadmap |
| `dev-apps` | Destination cluster | Fill in actual version | Fill in details | Fill in roadmap |
| `prod-apps` | Destination cluster | Fill in actual version | Fill in details | Fill in roadmap |

Checking the entire group of managed clusters helps avoid choosing a release that only matches the cluster where Argo CD is installed while lacking evidence for an older destination cluster.

### 5.2. Reading the API Server Version from the Right Context

```bash
kubectl config get-contexts
kubectl --context mgmt-lab version -o yaml
kubectl --context dev-apps version -o yaml
kubectl --context prod-apps version -o yaml
```

The context names here are examples; replace them with verified names in your kubeconfig. `kubectl version` may print both client and server information; make sure you take the server version to populate the inventory. [kubectl version](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_version/)

Do not run `kubectl version --client` alone and conclude it is the cluster version. When inspecting `kubectl get nodes`, kubelet information also does not replace verifying the API server. During a cluster upgrade, understand control plane/node version skew and cluster management tool constraints.

### 5.3. Recording the Existing Argo CD Version for Upgrades

```bash
argocd version --client
argocd version
```

The first command reads only the client; the second reads client/server information when an appropriate connection exists. Record both so you do not confuse a newly downloaded binary with the running server version. [argocd version](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_version/)

For a running system, also record the current installation method, chart/manifests, image overrides, CRDs, plugins, and customizations. Changing only one component's image does not prove the entire installation has been upgraded consistently.

## 6. Choosing a Version by Intersecting Conditions

A decision model:

```text
Release candidate
  ∩ still maintained
  ∩ has compatibility evidence for relevant Kubernetes versions
  ∩ has required features/patches
  ∩ fits charts, CRDs, plugins, and integrations
  ∩ passes verification in a representative environment
```

### Example A — A Destination Cluster Older Than the Management Cluster

Based on the table in section 4, suppose the management cluster runs Kubernetes `1.36` and a destination cluster runs `1.33`:

| Candidate minor | Is `1.36` in row? | Is `1.33` in row? | Conclusion from matrix alone |
|---|---|---|---|
| `3.6` | Yes | No | Tested scope does not cover both |
| `3.5` | Yes | Yes | Can continue evaluating candidates in this minor |
| `3.4` | No | Yes | Tested scope does not cover both |

This is an inference from the matrix snapshot, not yet a decision to install a specific `3.5.x` patch. You must read current patches, Kubernetes support lifecycles, and weigh the destination cluster upgrade roadmap.

### Example B — Preparing to Upgrade Kubernetes

Suppose all clusters currently run `1.35`, and a group is about to upgrade to `1.37`. According to the snapshot, Argo CD `3.6` has a tested row containing both minors. This provides a candidate to validate for the transition period; it does not replace testing applications on the new Kubernetes version.

From both examples, version selection is a fleet and roadmap problem, not simply "which version is newest today."

## 7. Reading Release Notes at Patch and Minor Levels

Argo CD uses near-SemVer versioning and provides upgrade guides for minor/major steps. When crossing multiple minors, read all intermediate change pages. For example, going from `3.4` to `3.6` requires reviewing `3.4 → 3.5` and `3.5 → 3.6` changes; the exact operation order must follow the guides and test results. [Argo CD Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)

Even for patch releases, you must read the actual release notes. For example, release `v3.6.3` includes a potentially compatibility-affecting change regarding the Helm release name: the value is passed literally and must be a valid name. An Application that previously relied on template syntax in the name may fail to render after this change. [Release notes v3.6.3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3)

That example shows you should not assume behavioral changes only happen in major releases. Security patches can also require checking configurations that relied on older behavior.

Categories of content to review:

| Content in release/upgrade notes | Question for your environment |
|---|---|
| Security and bug fixes | Does the environment use affected features or surfaces? |
| CRDs/schemas/defaults | Do existing Applications have changed, removed, or differently defaulted fields? |
| RBAC/SSO/credentials | Do user roles, projects, and integrations change behavior? |
| Health/diff/tracking | Do observation results or management scopes change? |
| Helm/Kustomize/plugins | Can the same source render different manifests? |
| Topology/parameters | Do the installation and existing overrides remain suitable? |

Map findings to your system's actual configurations. "Read the release notes" without knowing which line affects which application is weak evidence.

## 8. When Installing with Helm, Lock Multiple Version Layers

### 8.1. The Chart Has Its Own Compatibility Metadata

At chart tag `argo-cd-10.20.0`, the metadata states:

```yaml
version: 10.20.0
appVersion: v3.6.3
kubeVersion: ">=1.25.0-0"
```

Source: [Chart.yaml at argo-cd-10.20.0](https://raw.githubusercontent.com/argoproj/argo-helm/argo-cd-10.20.0/charts/argo-cd/Chart.yaml).

The chart's `kubeVersion` range does not become the Argo CD tested matrix. For example, the metadata above is not evidence that Argo CD `3.6` was tested by the project on Kubernetes `1.25`. You must read both the chart metadata and the product matrix.

In addition, image tag overrides in values can cause the actual running images to differ from the application version expected from the chart. After rendering/installation, verify that component images and CRDs match the selected combination.

### 8.2. Checking Metadata Before Deployment

Example using the official Argo community chart repository:

```bash
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update argo
helm search repo argo/argo-cd --versions
helm show chart argo/argo-cd --version 10.20.0
```

This is a step to read/fetch metadata, not yet installing Argo CD into a cluster. `10.20.0` is a specific chart to reproduce the example; when studying at another time, choose a chart according to your newly verified version profile.

Record the chart version, values, and image overrides. A record that only says "Argo CD 3.6.3" does not tell you which chart generated the RBAC, Service, Redis, and CRDs for that installation.

## 9. When Installing with Manifests or Kustomize, Pin the Same Release

Example configuration building the installation from the verified tag:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/manifests/install.yaml
```

Save it under a lab directory, such as `argocd-install/kustomization.yaml`, then render to inspect:

```bash
kubectl kustomize ./argocd-install
```

This step only illustrates pinning the source and inspecting manifests; choices around HA, namespace, permissions, image sources, and apply commands belong to the specific installation plan. If changing the namespace or customizing RBAC, evaluate related references.

When upgrading, the Argo CD guide recommends applying the entire corresponding manifest bundle because changes may include parameters and resources beyond images. Manage components/CRDs under the same release and explicitly document any exceptions. [Argo CD Upgrading](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)

## 10. Verifying the Combination Before Finalizing the Version

The matrix helps filter candidates. A representative lab helps evaluate actual configurations and workloads.

| Check Group | Evidence to Collect |
|---|---|
| Installation | Components reach Ready, CRDs are valid, images match the chosen version |
| Access | UI/CLI, TLS, SSO, and user roles operate as configured |
| Deployment sources | Private repos, chart registries, credentials, and CAs are handled properly |
| Manifests | YAML/Helm/Kustomize/plugins render cleanly, diffs are well understood |
| Application/ApplicationSet | Applications are created/managed with expected templates, projects, and destinations |
| Control loop | Sync, health, drift/self-heal, and prune follow test policies |
| Destination clusters | Sample observation and deployment work across each relevant Kubernetes minor |
| Operations | Logs/metrics, backup/restore, and incident handling plans are prepared |

Choose a small but representative workload: one YAML source, one Helm chart, one Kustomize overlay, one ApplicationSet, and one specific custom resource/operator in use. Testing your system's real dependencies is more valuable than merely opening the login page.

For upgrades, compare rendered manifest output and health/diff results before and after. If a rendering tool change produces different manifests, you must be able to explain whether it is an expected change, requires migration, or is a regression.

## 11. Version-Selection Record Template

The template below is decision-tracking data, not a Kubernetes manifest:

```yaml
checkedAt: "2026-11-30"
purpose: "New lab environment"
argoCDCandidate: "v3.6.3"
installMethod: "Fill in manifest / Kustomize / Helm"
chartVersion: "Fill in version if using Helm"
kubernetesInventory:
  management: "Fill in actual server version"
  destinations:
    - "Fill in each cluster and server version"
matrixEvidence: "Link/file for the verified release"
supportPolicyEvidence: "Policy link and verification date"
releaseNotesReviewed: "Fill in patch and relevant minor steps"
overridesReviewed: "Fill in images, CRDs, plugins, values, and integrations"
validationEvidence: "Fill in environment/runs and results"
decision: "Not finalized until fully filled and evaluated"
```

In the template, `v3.6.3` is only an illustrative candidate based on the lesson's reference point. Learners must fill in their real inventory and evaluate the intersection of conditions before turning a candidate into an installation decision.

### Short Exercise

1. Collect the server version of your lab cluster using the correct context.
2. Open the Releases page, record a specific GA tag and verification date.
3. Find the matrix for that branch/release, and cross-check it against your lab Kubernetes and planned destination clusters.
4. If using Helm, inspect the chart version, `appVersion`, `kubeVersion`, and image overrides.
5. Read the release notes and note at least one change to verify in your environment.
6. Complete the record with a conclusion of "suitable for testing," "change candidate," or "missing evidence," along with the rationale.

## 12. Self-Check Questions

You should be able to explain:

- Why does `kubectl version --client` not tell you the Kubernetes server version?
- Why does a chart accepting a Kubernetes version not mean the Argo CD combination was tested on that version?
- Why can an older destination cluster change the candidate Argo CD minor version?
- Why must you check release notes even for a patch upgrade?
- Why is a URL containing `stable` insufficient to reproduce an installation accurately in the future?
- Why is a successful installation and an accessible UI not enough to prove the entire combination is operationally ready?

An evidence-based version decision starts from an inventory, applies the matrix and support window properly, reviews release changes, and validates in a representative environment. Once finalized, fully pin the installation inputs and archive the evidence so installations, upgrades, and troubleshooting remain reproducible.
