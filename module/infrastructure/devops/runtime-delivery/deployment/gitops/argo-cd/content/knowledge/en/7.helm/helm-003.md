# Declaring a Chart from a Helm Repository or from Git

In Argo CD, the same Helm chart can be sourced from a chart release repository or from a source directory in Git. Choosing the right source type helps Argo CD locate the right chart, interpret the version to deploy correctly, and reproduce the desired state when reconciling with Kubernetes.

This lesson belongs to the **Helm** chapter of the **DEVOPS_ARGO_CD** module and focuses on source declarations for an `Application`. After this lesson, you will be able to distinguish `chart` from `path`, choose the right meaning of `targetRevision`, configure values appropriately, and identify whether an error occurs during source retrieval, rendering, or synchronization.

## 1. Helm's Position in the GitOps Flow

Argo CD uses Helm to convert a chart and values into Kubernetes manifests via `helm template`; the application sync lifecycle is managed by Argo CD. Therefore, deploying a chart via Argo CD does not mean Argo CD runs a sequence of `helm install` and `helm upgrade` like an operator using Helm directly. [Helm documentation in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

```mermaid
flowchart LR
    A[Application managed in Git] --> B{Chart source}
    B --> C[Helm repository: chart and version]
    B --> D[Git: revision and chart directory]
    C --> E[Chart plus values]
    D --> E
    E --> F[Render Kubernetes manifests]
    F --> G[Argo CD compares with cluster]
    G --> H[Sync by policy]
```

An organization can still use Git as the review point for desired state when the chart lives outside Git: the `Application` manifest in Git specifies the repository, chart name, version, and values. A pull request modifying these declarations becomes the deployment review unit. You must ensure referenced artifacts remain retrievable and their contents are not altered outside the process.

For example, the application team proposes bumping the chart from `1.4.2` to `1.5.0`; the platform team reviews the resource diff produced by the new version; once merged and the `Application` is updated, Argo CD has a new desired state to reconcile against.

## 2. Two Source Types and the Deciding Fields

| Aspect | Chart from HTTP(S) Helm Repository | Chart Stored in Git |
|---|---|---|
| `repoURL` | Base URL of the Helm repository | Clone URL of the Git repository |
| Chart selection field | `chart: payments-api` | `path: charts/payments-api` |
| `targetRevision` | Chart version, e.g., `1.4.2` | Branch, tag, or commit SHA |
| Retrieved data | Packaged chart | Chart directory at the selected Git revision |
| `chart` | Present | Not declared |
| `path` | Not used to select the chart | Points to directory containing `Chart.yaml` |
| Common mistake | Using image tag as chart version | Using chart version as Git revision |

The difference between `chart`, `path`, and `targetRevision` is a convention of the `Application` source specification. Specifically, a chart stored in Git still uses `path`, even though `Chart.yaml` has a `name` field. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

There are three kinds of versions to keep separate:

- **Git revision:** identifies a snapshot of the repository source code.
- **Chart version:** the `version` field in `Chart.yaml`, used to identify a packaged chart release.
- **Application or container image:** `appVersion` is chart metadata; the actual image tag or digest is determined by templates and values.

All three values can differ. Chart `1.4.2` can deploy image `2026.11.0`; the Git tag holding that chart might be named `delivery-2026.11.0`. There is no automatic mechanism forcing these values to match. [Helm Chart Structure and Metadata](https://helm.sh/docs/topics/charts/).

## 3. Prerequisites for the Examples

URLs under `example.com`, the `payments-api` chart, and versions in this lesson are illustrative data. When practicing, replace them with your real sources. Assume the chart supports `replicaCount`, `image.repository`, and `image.tag`; for other charts, check the schema and values of that specific chart.

The environment needs:

1. Argo CD installed, CLI logged in, and `kubectl` targeting the right cluster.
2. Argo CD management namespace is `argocd`.
3. Project allows the corresponding repositories and deployment destinations.
4. Argo CD has permission to access the sources and create resources in the target namespaces.

The two `Application` manifests below use two different namespaces so they can be compared independently. If a chart declares cluster-scoped resources itself, separate namespaces alone are not enough to avoid conflicts; in that case practice one option at a time or adjust the lab design.

## 4. Declaring a Chart from an HTTP(S) Helm Repository

Traditional Helm repositories serve an `index.yaml` describing charts and versions, along with URLs to chart packages. Packages may be hosted at a different location than the index file. Therefore, `repoURL` must be a repository URL that Helm can consume, rather than a chart webpage URL or Git clone URL. [Helm Chart Repository Guide](https://helm.sh/docs/topics/chart_repository/).

Example `Application` manifest:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-repo
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://charts.example.com/platform
    chart: payments-api
    targetRevision: "1.4.2"
    helm:
      valuesObject:
        replicaCount: 2
        image:
          repository: registry.example.com/team/payments-api
          tag: "2026.11.0"
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-dev-repo
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Here, the business intent of the configuration is: fetch **chart release `payments-api` version `1.4.2`**, render it with two replicas and the selected image, and manage resources in namespace `payments-dev-repo`.

Decisions in the example:

- `chart` is just the chart name; do not write `platform/payments-api`. `platform` is typically a local alias when using the Helm CLI, not a required part of the chart name in Argo CD.
- `targetRevision` pins a specific chart release, making upgrade reviews clear.
- `valuesObject` keeps overrides directly in the `Application` declaration, convenient for small configs.
- There is no `automated` block, so the example uses manual sync.
- `CreateNamespace=true` tells Argo CD to create the target namespace when needed; it does not grant Argo CD extra Kubernetes permissions.

You can register a Helm repository via CLI:

```bash
argocd repo add https://charts.example.com/platform --type helm --name platform
argocd repo list
```

Running `helm repo add` on a laptop only configures Helm on that laptop; it does not configure repositories or credentials for Argo CD inside the cluster. For private sources, use your organization's managed credential method and the right repository type `helm`. Do not embed passwords or tokens in the `Application` `repoURL`. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

### Scope Boundary: HTTP(S) Repositories and OCI

Charts can also be distributed via OCI registries. OCI requires Argo CD's corresponding configuration; do not assume a registry serves `index.yaml` like an HTTP(S) Helm repository. This lesson uses an HTTP(S) repository to clarify the `chart` and `path` branches; when switching to OCI, verify repository configuration and syntax for your running Argo CD version. [Helm in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

## 5. Declaring a Chart from Git

Suppose the repository has the structure:

```text
delivery-config/
├── applications/
│   ├── payments-repo.yaml
│   └── payments-git.yaml
└── charts/
    └── payments-api/
        ├── Chart.yaml
        ├── values.yaml
        ├── values-dev.yaml
        └── templates/
            ├── deployment.yaml
            └── service.yaml
```

Illustrative contents of `Chart.yaml`:

```yaml
apiVersion: v2
name: payments-api
version: 1.4.2
appVersion: "2026.11.0"
```

Illustrative contents of `values-dev.yaml`:

```yaml
replicaCount: 2
image:
  repository: registry.example.com/team/payments-api
  tag: "2026.11.0"
```

`Application` manifest fetching the chart at a released Git tag:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-git
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: refs/tags/delivery-2026.11.0
    path: charts/payments-api
    helm:
      valueFiles:
        - values-dev.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-dev-git
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

In this example:

1. Argo CD resolves Git revision `refs/tags/delivery-2026.11.0`.
2. It locates the chart in `charts/payments-api` at that revision.
3. It takes the default values and override file `values-dev.yaml` to render.
4. Rendered manifests are compared against resources at the declared destination.

Do not add `chart: payments-api` to a Git source. `path` is the path from the repository root to the chart directory, not to `templates/`, not to the `Chart.yaml` file, and not a Git web UI URL. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### Branch, Tag, or Commit SHA?

| Git Revision Choice | Example | Operational Meaning |
|---|---|---|
| Branch | `main` | New commits on the branch can become the new desired state when Argo CD refreshes |
| Tag | `refs/tags/delivery-2026.11.0` | Expresses a release milestone; requires a policy against moving tags |
| Full commit SHA | SHA of a reviewed commit | Pinpoints an exact commit, convenient for traceability |

In development environments, tracking a branch may fit the pace of change. For controlled releases, protected tags or commit SHAs make reviews concrete. When a Git revision is pinned, modifying `version` in `Chart.yaml` on another commit does not move the `Application` to that commit. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

## 6. Values Must Belong to the Right Source

For a chart in Git, `values-dev.yaml` in the example is resolved relative to the chart directory `charts/payments-api`. Thus, do not repeat it as `charts/payments-api/values-dev.yaml` in `valueFiles` for that example.

For a chart fetched from a Helm repository, you cannot assume Argo CD will find `values-dev.yaml` in an arbitrary Git repository just because the `Application` file is stored there. Common options are:

- Using `valuesObject` in the `Application`, as in the Helm repository source example.
- Using a values file packaged inside the fetched chart content.
- Declaring multiple sources via `spec.sources` to combine the chart with values files in Git, when your Argo CD version supports this.

The third option is a distinct model: you must declare the Git source acting as the values source and reference it with the proper syntax. Do not add `path` to a Helm repository source to indicate where values live in Git. [Argo CD Values Files](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#values-files).

To keep configuration easy to review, choose one primary location for each environment's overrides. If the same value is set in multiple places, reviewers must trace precedence rules to know the actual render output. This lesson uses only one override mechanism per example to keep data flow clear.

## 7. Reaching the Source Does Not Mean Deployment Is Allowed

Verification can be separated into four layers:

| Layer | Question to Answer | Failure Symptoms |
|---|---|---|
| Network and source auth | Can the Argo CD component fetching sources reach the repository? | Timeout, TLS error, SSH host key error, `401` or `403` |
| Source content | Do the revision, chart, version, and path exist? | Chart version, Git revision, or directory not found |
| AppProject | Are the source, cluster, namespace, and resource kinds permitted? | Application rejected by project policy |
| Kubernetes | Does Argo CD have permission to create/update resources at the destination? | Sync reports `Forbidden` or admission rejects |

`AppProject` is Argo CD's policy boundary, governing which sources and destinations applications may use. Having valid credentials does not automatically allow a source in a project. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

If using a dedicated project for an application team, explicitly allow the required Helm repository or Git repository URLs. Do not open up all sources just to get past an undiagnosed configuration error.

For internal repositories, configure appropriate CA certificates or SSH known hosts in Argo CD. A successful test from a personal machine only proves that machine can reach the source; the repo-server has its own network, identity, and trust store. [Private Repository Configuration](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

## 8. Checking Before Sync

### 8.1. Checking Local Rendering

The following commands are practice instructions after replacing URLs and preparing a real chart. They are not instructions to run `helm install` into a namespace managed by Argo CD.

For the Helm repository source:

```bash
helm template payments-repo payments-api --repo https://charts.example.com/platform --version 1.4.2 --namespace payments-dev-repo --set replicaCount=2 --set-string image.repository=registry.example.com/team/payments-api --set-string image.tag=2026.11.0
```

For the Git source, run from the repository checkout root after checking out the exact tag used in the `Application`:

```bash
git checkout refs/tags/delivery-2026.11.0
helm lint ./charts/payments-api
helm template payments-git ./charts/payments-api --namespace payments-dev-git --values ./charts/payments-api/values-dev.yaml
```

`helm template` lets you inspect generated manifests, but local rendering does not replace checking from Argo CD's side: Helm versions, dependency accessibility, and Kubernetes info used during rendering can differ. Successful rendering also does not prove the API server will accept the manifests. [helm template command](https://helm.sh/docs/helm/helm_template/).

If a Git chart has dependencies, manage `Chart.lock` and dependency availability in your release workflow. Running `helm dependency build` in the chart directory rebuilds dependencies according to the lock file; if no lock file exists, this command behaves like updating dependencies, so it cannot be considered fully pinned. A fixed Git commit can still depend on external artifacts outside Git. [helm dependency build](https://helm.sh/docs/helm/helm_dependency_build/).

### 8.2. Checking from Argo CD

After saving the example manifest to an appropriate file and updating the real source:

```bash
kubectl apply -f payments-repo.yaml
argocd app get payments-repo --refresh
argocd app manifests payments-repo
argocd app diff payments-repo
```

`argocd app manifests` lets you inspect the manifests Argo CD fetches or generates from the application source. Verify fields directly affecting operations: image, replicas, namespace, Service type, permissions, and storage resources. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

`argocd app diff` helps observe changes between desired state and the cluster. In CI scripts, note that the diff command can return a non-`0` exit code when differences are detected; distinguish "changes pending deployment" from failure to fetch or render the source. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Once you have reviewed the diff and accepted the changes, sync manually in the UI or run:

```bash
argocd app sync payments-repo
argocd app wait payments-repo --sync --health --timeout 180
```

Do the same for `payments-git` if choosing the Git approach. Avoid creating both applications targeting the same destination without analyzing the names and scopes of resources generated by the chart.

## 9. Upgrading and Reverting to a Known Version

Recommended practice workflow for a chart source change:

1. Open a pull request editing the `Application` in Git: chart version for a Helm repository source, or Git revision for a Git source.
2. Test-render the exact configuration and inspect resource changes.
3. After merging, update the `Application` via the system's GitOps management mechanism.
4. Confirm Argo CD has picked up the new configuration, then sync according to environment policy.
5. Verify workload health and business criteria of the application.

For example, a repository source upgrades with this change:

```diff
-    targetRevision: "1.4.2"
+    targetRevision: "1.5.0"
```

A Git source can upgrade with a different change:

```diff
-    targetRevision: refs/tags/delivery-2026.11.0
+    targetRevision: refs/tags/delivery-2026.11.1
```

When needing to revert to a previous desired state, create a Git change restoring the reference and associated values to a known-good version, then go through the deployment workflow. This keeps changes structured so Git history explains which version the cluster is targeting.

Reverting to an older chart must be evaluated alongside data, migrations, and API changes. Manifests from an older version do not automatically reverse data transformed by a newer version. For storage or database changes, recovery criteria must be prepared in the release plan.

## 10. Diagnosing Common Errors

| Symptom | Cause to Check First | Concrete Action |
|---|---|---|
| Chart `payments-api` not found | Wrong `repoURL`, chart name, or index missing the chart | Check the real repository and published versions |
| Version `1.4.2` not found | Used `appVersion`/image tag instead of chart version | Verify chart metadata in the repository |
| Git revision not found | Tag not pushed, wrong branch name, or credentials cannot read ref | Check refs on the Git remote using the same permission scope |
| Chart not found in Git source | Wrong `path` or revision lacks the chart directory | Open the source tree at that exact revision and locate `Chart.yaml` |
| Values file does not exist | Path calculated from wrong directory or file is in another source | Recalculate from the chart directory; if in another Git repo, declare multiple sources |
| Render error: missing dependency | Dependency not packaged/fetched or dependency source unreachable | Check lock file, dependency repositories, and repo-server access |
| Repository connection succeeds but Application rejected | AppProject policy does not permit the source or destination | Read Application error conditions and adjust policy within needed scope |
| Manifests render but sync fails | Kubernetes RBAC, admission, quota, or incompatible API | Read sync errors per resource; do not guess-edit `repoURL` |
| Merged to `main` but application does not change | Application pins a tag/SHA or has not picked up new config | Check current `spec.source.targetRevision` and resolved revision |

When diagnosing, determine the failure boundary first: **source retrieval → chart resolution → rendering → comparison → sync → workload health**. A workload error such as image pull failure occurs after the rendering stage; switching repository types will not fix the root cause.

## 11. Practice Exercise to Verify Understanding

Using a test chart and dedicated namespace, perform two runs with the same business configuration:

1. Repository run: publish a chart with a specific version and declare it using `repoURL`, `chart`, `targetRevision`.
2. Git run: place the chart in Git, create a tag, and declare it using `repoURL`, `path`, `targetRevision`.
3. Before each sync, save the manifests rendered by Argo CD and explain where image, replicas, and namespace were decided.
4. Try declaring a nonexistent chart version and a nonexistent Git tag. Compare the failure stage with a case that renders successfully but fails to run the workload.
5. Change the configuration to the next version via pull request; then revert the configuration to the previous reference and inspect the result.

Results should be explainable through source configuration: why a Helm repository source does not use `path`, why a Git source does not use `chart`, and why a new Git commit does not affect an application pinned to an old tag. If you can trace every value from `Application` to manifest to cluster, you have mastered the fundamentals of declaring Helm via GitOps with Argo CD.
