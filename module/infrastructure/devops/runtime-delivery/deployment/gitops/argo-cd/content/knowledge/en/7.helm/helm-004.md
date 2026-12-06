# Pinning Chart Versions and Managing Chart Dependencies

## Lesson Objectives

After this lesson, you will be able to select the right chart version for an Application, read dependency declarations, explain the roles of `Chart.yaml`, `Chart.lock`, and the `charts/` directory, and distinguish updating dependencies from building already-selected dependencies. You will also build a reviewable and traceable upgrade process.

This lesson belongs to the **Helm** chapter of the `DEVOPS_ARGO_CD` module. The focus is on controlling inputs to manifest generation. Pinning a chart identifies the configuration source, but does not by itself guarantee that the entire system, images, or data are immutable.

## 1. Which Layers Need to Be Pinned?

An Application can pull a parent chart, subcharts, and values from different places:

```mermaid
flowchart TD
    A[Application selects source and revision] --> P[Parent chart]
    P --> D[Dependency: subchart]
    V[Values and overrides] --> R[Helm render]
    P --> R
    D --> R
    R --> M[Desired manifests]
    M --> I[Referenced images and resources]
```

If you pin only the parent chart while dependencies are still resolved from a version range, rendered output can change between builds. Even if the entire chart is held constant, changing values or image tags can alter runtime outcomes.

Therefore, evaluate each layer rather than treating a single version string as a guarantee for the whole deployment.

## 2. Distinguishing Chart Version, appVersion, and Image

| Field | Meaning | Example |
| --- | --- | --- |
| Chart version | Version of the chart package | `catalog` chart `1.4.2` |
| appVersion | Metadata describing the application version as declared by the chart | `3.8.0` |
| Image reference | Container artifact the manifest actually requests | Image tag/digest in Deployment |
| Git revision | Repository version when chart/values come from Git | Verified commit |

`appVersion` does not force the image to share the same tag. A chart may use it via template logic or use another overridden value. Read the rendered manifest to know what is actually deployed. [Chart Metadata and Versions](https://helm.sh/docs/topics/charts/).

Likewise, changing a chart from `1.4.2` to `1.4.3` does not prove only the image changed. Templates, permissions, resource names, defaults, hooks, or dependencies can all change.

## 3. targetRevision Has Meaning Based on Chart Source

### Chart Published to a Helm Repository

```yaml
source:
  repoURL: https://charts.example.com/platform
  chart: catalog
  targetRevision: 1.4.2
```

Here, the Application selects chart version `1.4.2`. A constraint like `1.4.*` is a strategy tracking matching versions, not pinning a single version. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

### Chart Located in a Git Repository

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: charts/catalog
```

Here, `targetRevision` selects a Git revision. The `version` field inside `Chart.yaml` does not stop the Application from tracking the head of the branch. If you need to pin specific Git content, select a real commit verified according to your team's workflow.

Example URLs in this lesson are illustrative. There is no assumption that charts/versions exist at those addresses. With Helm OCI or direct OCI sources, you must also use the exact locator/version format supported by that source mechanism.

## 4. A Parent Chart Declares Dependent Charts

A dependency declaration in `Chart.yaml` might look like:

```yaml
apiVersion: v2
name: catalog
version: 1.4.2
type: application
dependencies:
  - name: sharedconfig
    version: "0.2.3"
    repository: https://charts.example.com/platform
    condition: sharedconfig.enabled
```

Parts to read:

- `name` is the name of the dependent chart.
- `version` is the exact version or accepted constraint.
- `repository` locates where to fetch the chart.
- `condition` allows toggling the dependency during rendering via values.

Helm stores dependent charts in the `charts/` directory. [Dependency Management](https://helm.sh/docs/helm/helm_dependency/).

A dependency is not a running service that Kubernetes discovers automatically. It is part of the chart's input and can contribute additional manifests. If a subchart describes a database, enabling the dependency can introduce database resources into desired state.

Nested dependencies expand the scope beyond a single-tier diagram. Review the entire actual package tree, not just one line in the parent chart.

## 5. Exact Versions and Version Ranges Serve Different Goals

| Declaration | Intended Meaning |
| --- | --- |
| `"0.2.3"` | Select one specific version |
| `"~0.2.3"` | Allow compatible patches from 0.2.3 up to before 0.3.0 |
| `">=0.2.3 <0.3.0"` | An explicitly expressed range |

Version ranges can be useful for chart authors defining compatibility boundaries. A lock file records the specific choice from an approved resolution. A broad constraint does not mean every deployment should automatically pick up the latest dependency without review.

SemVer rules, including prerelease handling, must be understood for the tool version in use. Do not assume a tag with a prerelease suffix is always selected by normal constraints. [Helm dependency best practices](https://helm.sh/docs/chart_best_practices/dependencies/).

The operational question is: "When is re-resolving this range permitted, and where is that result reviewed?" Changing quotes in YAML alone does not create a governance workflow.

## 6. Chart.yaml, Chart.lock, and charts/ Have Different Roles

| Component | Question Answered |
| --- | --- |
| Chart.yaml dependencies | Which dependencies does the chart require, and which versions are accepted? |
| Chart.lock | Which specific versions did the resolution select? |
| charts/ | Which dependency packages/contents are present for rendering? |

One way to remember this:

```text
Dependency requirement
    → approved resolution
        → lock and dependency contents
            → manifest rendering
```

Do not treat the three as interchangeable. Having a lock file when packages are not yet locally available may still require fetching from a repository. Having old archives in `charts/` also does not prove they match the current declaration.

The lock file is generated by Helm. Do not fabricate digests, copy lock files from another chart, or hand-edit them to silence an out-of-sync notice. When dependency requirements change, update using the tool and review the result.

## 7. How Do dependency update and dependency build Differ?

### Update: Re-resolve Requirements

```bash
helm dependency update ./charts/catalog
```

The `update` command reads declarations in `Chart.yaml`, finds matching versions, updates dependencies on disk, and generates a lock file for the resolved result. [helm dependency update](https://helm.sh/docs/helm/helm_dependency_update/).

This is the right operation when a developer intentionally selects or upgrades dependencies on a reviewed change branch. With a broad constraint and a newer matching version in the repository, the resolved result can move forward.

### Build: Reconstruct the Locked Selection

```bash
helm dependency build ./charts/catalog
```

When `Chart.lock` exists, `build` reconstructs dependencies according to the lock without renegotiating versions like `update`. If no lock exists, `build` behaves similarly to `update`. [helm dependency build](https://helm.sh/docs/helm/helm_dependency_build/).

The last point is especially critical: a pipeline merely running a `build` step is not enough to prove dependencies are pinned. You must verify that the lock file actually exists, matches `Chart.yaml`, and is included in the source used for building.

`build` is also not a promise of offline execution. If required packages are not already present, the system still needs network access, credentials, and existing artifacts.

## 8. Choosing How to Supply Dependencies to the Render Environment

### Fetch by Lock During Build/Render

Keep `Chart.yaml` and `Chart.lock` in the managed source. The build environment fetches dependencies according to the locked selection.

The advantage is a lighter source repository. In exchange, build time requires access to the needed repositories/registries, proper CA/TLS, and credentials. A deleted package or expired token can still break rendering even if the parent commit did not change.

### Vendor Dependencies in Source or Parent Package

Teams can store vetted dependencies in `charts/` or package them into the parent chart artifact. When doing so, define clearly which archives/directories are official inputs, who updates them, and how they are verified.

This approach can reduce fetching during rendering if all required dependencies are present. It increases repository size and package content review responsibility. Do not claim a system is completely offline just because a directory named `charts` exists; you must still inspect the entire tree and all other inputs.

Both approaches can work well. What matters is a consistent process, avoiding a laptop using stale cached packages while the repo-server resolves or fetches a different set.

## 9. Repo-Server Needs Access to Dependency Sources Too

Being able to read the parent chart source does not mean every dependency is readable. For example, Git holds the parent chart, while a dependency sits in a private registry requiring different pull credentials.

Argo CD can run a dependency build step when it detects missing dependencies during manifest generation; exact behavior should be checked against your running version. [Helm workflow in repo-server](https://github.com/argoproj/argo-cd/blob/master/reposerver/repository/repository.go).

When preparing sources, explicitly list:

- Dependency repositories/registries and required access scope.
- Proper credential types, URLs, and read permissions needed.
- Repo-server networking, DNS, proxies, and TLS trust.
- Applicable AppProject restrictions.
- Required tools/plugins if using special schemes.

Do not rely on `helm repo add` or registry logins on a laptop to conclude the repo-server has the same configuration. The two environments have separate filesystems, caches, and identities.

## 10. Practicing Local Dependencies to See Generated Files Clearly

The lab does not need an external chart. Prepare two charts in the practice repository:

```text
charts/
├── catalog/
│   ├── Chart.yaml
│   └── values.yaml
└── sharedconfig/
    ├── Chart.yaml
    ├── values.yaml
    └── templates/
        └── configmap.yaml
```

### Parent Chart

File `charts/catalog/Chart.yaml`:

```yaml
apiVersion: v2
name: catalog
version: 0.1.0
type: application
dependencies:
  - name: sharedconfig
    version: "0.2.0"
    repository: file://../sharedconfig
    condition: sharedconfig.enabled
```

File `charts/catalog/values.yaml`:

```yaml
sharedconfig:
  enabled: true
  message: Configuration selected by parent
```

### Subchart

File `charts/sharedconfig/Chart.yaml`:

```yaml
apiVersion: v2
name: sharedconfig
version: 0.2.0
type: application
```

File `charts/sharedconfig/values.yaml`:

```yaml
message: Default child configuration
```

File `charts/sharedconfig/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-shared
  namespace: {{ .Release.Namespace }}
data:
  message: {{ .Values.message | quote }}
  dependencyVersion: {{ .Chart.Version | quote }}
```

`file://../sharedconfig` is resolved relative to the parent chart's location. Both directories must be present in the build environment; do not use paths that exist only on a personal machine. Helm supports dependencies from local directories using file URL syntax. [Local dependencies](https://helm.sh/docs/helm/helm_dependency/).

## 11. Generate Lock, Build, and Observe Lab Manifests

From the repository root, explicitly resolve for the first time:

```bash
helm dependency update ./charts/catalog
helm dependency list ./charts/catalog
```

Observe the newly generated `Chart.lock` and the dependency inside `charts/catalog/charts/`, typically as an archive of the subchart. The `list` command lets you view declared dependencies without modifying the chart. [helm dependency list](https://helm.sh/docs/helm/helm_dependency_list/).

Next, build from the lock and render:

```bash
helm dependency build ./charts/catalog
helm template catalog-deps-lab ./charts/catalog --namespace catalog-lab
```

The expected ConfigMap section contains:

```yaml
data:
  message: "Configuration selected by parent"
  dependencyVersion: "0.2.0"
```

These two fields help distinguish data from parent values and metadata from the subchart. This step only renders locally; no resources have been created in the cluster by these commands.

Before committing into the managed source, review changes:

```bash
git diff -- charts/catalog/Chart.yaml charts/catalog/Chart.lock charts/catalog/values.yaml charts/sharedconfig
```

New untracked files in Git may not show up in a plain diff, so also check workspace status using your workflow. Decide whether to commit archives in `charts/` according to your team's dependency policy; do not accidentally omit the lock file or commit unreviewed packages.

Do not copy an illustrative `Chart.lock` from documentation: a real lock must be generated by the tool from actual files.

## 12. Try an Intentional Dependency Upgrade

On a reviewed practice branch:

1. Bump the subchart to version `0.2.1` and make a small observable change.
2. Update the dependency version in the parent chart to `"0.2.1"`.
3. Run dependency update to produce a new resolution result.
4. Review `Chart.yaml`, `Chart.lock`, subchart contents, and stored dependencies according to policy.
5. Run dependency build then render to verify the final diff.

If you change `Chart.yaml` while leaving an incompatible old lock file, `build` may report an out-of-sync error. Do not delete the lock file in a pipeline just to let that step pass; re-resolve intentionally and review the new selection.

If using a constraint instead of an exact version, updating is the moment a different version within the range can be chosen. Document the actual version in the review outcome rather than just saying "still the same constraint".

Also try changing `sharedconfig.enabled` to `false` and re-rendering. Manifests from the dependency can disappear even though the version remained unchanged. This shows that version is not the only input determining the resource set.

## 13. Bring the Lab into Argo CD with Clear Scope

Assume a real repository holds the files, namespace `catalog-lab`, an appropriate AppProject `platform-lab`, and access permissions are prepared. The Application can point to the parent chart:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-deps-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: charts/catalog
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Replace the illustrative URL with a real source. With local dependencies, confirm that the repository checkout structure and path restrictions of the Argo CD environment permit the chosen build method. Another option is packaging all dependencies inside the parent chart per your packaging workflow.

For repeatable observation, record the resolved commit or choose a verified real commit. Do not fill in a fake SHA. The example leaves automated sync disabled so you can inspect manifests and diffs before requesting synchronization.

```bash
argocd app get catalog-deps-lab --refresh
argocd app manifests catalog-deps-lab
argocd app diff catalog-deps-lab
```

Locate the subchart version in the rendered ConfigMap and verify the expected resource set. If toggling a dependency removes resources from desired state, carefully inspect prune policies before syncing; keeping the chart version unchanged does not prevent resources from being dropped from desired state.

## 14. Locks Do Not Replace Content Identity and Package Provenance

`Chart.lock` preserves the dependency resolution result. Do not treat digests in the lock file as automatic proof that every byte of every artifact has been verified or that the publisher is trusted.

If a repository permits republishing content under the same version, recording only the version is insufficient to prove a subsequent fetch yields the same package. You need immutable release policies and content/provenance verification suited to your system.

Helm has its own provenance and integrity verification mechanisms. Having a mechanism in Helm does not mean Argo CD automatically applies all those verification steps to every source; check the configuration and capabilities of the version actually running. [Helm Provenance and Integrity](https://helm.sh/docs/topics/provenance/).

For deployments requiring traceability, record the package source, selected version/artifact, values revision, and matching image identity. Do not equate package locking, signature verification, and verifying the application runs properly.

## 15. Troubleshooting and Recovery Planning

| Symptom | Priority Check |
| --- | --- |
| Missing dependency | Actual `charts/`, `Chart.lock`, build step, and download source |
| Lock mismatches declaration | Were `Chart.yaml` changes re-resolved and reviewed? |
| No matching version found | Constraint, real published versions, and correct source |
| Unauthorized during build | Dependency credentials, separate from parent chart source |
| Works locally but repo-server errors | Paths, caches, networking, identities, and tools across environments |
| Version unchanged but diff changed | Values, mutated artifact content, dynamic dependency, or render environment |
| Resources vanish from desired | `condition`/`tags` and toggle values |

Recovery requires re-selecting a compatible combination of chart, dependencies, and values. Reverting the parent chart version while keeping newer values/schemas may fail to reproduce the previous release. Also check migrations and current data; old manifests do not automatically reverse all side effects that already occurred.

An upgrade review workflow should demonstrate:

```text
Old and new selected versions
    → actual changed dependencies
        → understood manifest diff
            → appropriate compatibility checks
                → sync and environment verification
```

## 16. Self-Check

An Application pins the parent chart commit. `Chart.yaml` uses dependency `~0.2.3`, while `Chart.lock` is missing from Git. A laptop already has package `0.2.3` in its cache, and the repo-server has to rebuild after `0.2.4` is released.

Answer:

1. Why is pinning the parent commit insufficient to guarantee dependencies will not change?
2. How does building without a lock file differ from building with a valid lock file?
3. Which files and outputs must be reviewed when intentionally upgrading a dependency?
4. When a lock file exists, do you still need to check network, permissions, and artifact availability?
5. If the same version is republished with different content, what controls are needed beyond version?

You have completed the lesson when you can identify **which version is requested, which version was resolved, and what content is actually fed into rendering**. From there, chart pinning becomes a verifiable release decision rather than just a number in YAML.
