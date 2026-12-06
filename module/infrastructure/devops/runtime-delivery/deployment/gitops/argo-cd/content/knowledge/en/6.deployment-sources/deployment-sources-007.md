# Using a Helm Repository or OCI Registry as a Source

## Lesson Objectives

After this lesson, you can recognize three ways to retrieve deployment packages: HTTP(S) Helm repositories, Helm charts in an OCI registry, and OCI artifacts used directly as a source. You will read `repoURL`, `chart`, `path`, and `targetRevision` accurately, select the matching credential mechanism, and inspect manifests before syncing.

This lesson belongs to the **Deployment Sources** chapter of the `DEVOPS_ARGO_CD` module. Domains `charts.example.com`, `registry.example.com`, and chart `catalog` below are design examples, not live services ready to run. Replace them with sources, charts, and versions that actually exist in your practice environment.

## 1. Deployment Packages Still Need a Declarative Source of Desired State

Git can store Applications, values, and version selections, while packaged charts or manifests are distributed via repositories/registries. This model fits when a platform team publishes versioned packages and application teams select those packages for each environment.

```mermaid
flowchart LR
    G[Git: Application and version selection] --> A[Argo CD]
    R[Repository or registry: deployment package] --> A
    A --> M[Render desired manifests]
    M --> C[Compare and sync to cluster]
```

For example, Git records that production uses chart `catalog` version `1.4.2` with a set of values. The registry provides the corresponding package. Reviewing a change in Git can shift the selection to `1.4.3`; that is a traceable deployment decision.

A registry does not replace every part of the GitOps workflow. You still need to know who may update the Application, who publishes packages, and how to prove the deployed package is the approved one.

## 2. Distinguish the Three Source Forms Before Writing YAML

| Source type | Illustrative repoURL | Package selection field | targetRevision | path |
| --- | --- | --- | --- | --- |
| HTTP(S) Helm repository | `https://charts.example.com/platform` | `chart: catalog` | Chart version | Not used to select chart |
| Helm source fetching chart via OCI | `registry.example.com/platform` | `chart: catalog` | Chart version | Not used instead of chart |
| Direct OCI artifact | `oci://registry.example.com/platform/catalog-bundle` | Artifact is already in `repoURL` | Artifact tag or digest | Path inside extracted artifact |

The two OCI rows do not share the same configuration convention. For a Helm source using OCI, official examples omit `oci://` and use `chart`. For a direct OCI source, `oci://` signals the source and `path` selects content inside. [Argo CD Helm examples](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/), [direct OCI source](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Do not mix half a configuration from each approach. First answer: “Am I asking Argo CD to fetch a Helm chart via Helm's mechanism, or fetch an OCI artifact and process that artifact's contents?”

## 3. HTTP(S) Helm Repositories Have an Index and Packaged Charts

A traditional Helm repository serves an `index.yaml` describing charts and versions along with package download locations. It is not a Git repository simply because its URL contains the word repository. [Helm Chart Repository Guide](https://helm.sh/docs/topics/chart_repository/).

Illustrative Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-helm-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://charts.example.com/platform
    chart: catalog
    targetRevision: 1.4.2
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Read the configuration in order:

1. Locate the repository at the declared URL.
2. Select the chart named `catalog` in that repository.
3. Select chart version `1.4.2`.
4. Render into Kubernetes manifests.
5. Compare manifests against the specified destination.

The example assumes AppProject `platform-lab` already exists and allows the source/destination, the target namespace is prepared, and Argo CD has the required permissions. Automated sync is absent in the example; learners check status and diff before requesting a sync.

A URL pointing directly to a chart landing web page or to `index.yaml` does not automatically carry the same meaning as the base repository URL the configuration expects. When encountering index download errors, check the source provider's guidance.

## 4. Charts in Git vs. Charts in Repositories Use Different Locators

A chart stored in Git is usually located by Git revision and path:

```yaml
source:
  repoURL: https://git.example.com/platform/charts.git
  targetRevision: main
  path: charts/catalog
```

A chart published to a Helm repository is located by chart name and version:

```yaml
source:
  repoURL: https://charts.example.com/platform
  chart: catalog
  targetRevision: 1.4.2
```

Therefore, do not migrate an Application from Git to a Helm repository by merely changing the URL while assuming `path: charts/catalog` still picks the chart. Fields carry meaning according to source type. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

This is also why a Git SHA is not a suitable version for every `targetRevision`. The same field name selects a commit, a chart version, or an OCI artifact reference depending on the source.

## 5. Using a Helm Chart from an OCI Registry via Helm Mechanism

An OCI registry can distribute packaged Helm charts. Helm leverages the registry's artifact storage capabilities; this does not require serving charts through a traditional HTTP `index.yaml`. [Helm and OCI registries](https://helm.sh/docs/topics/registries/).

With Argo CD's common Helm source form:

```yaml
source:
  repoURL: registry.example.com/platform
  chart: catalog
  targetRevision: 1.4.2
```

Here:

- The repository URL omits the `oci://` prefix.
- `chart` carries the name of the chart to fetch.
- `targetRevision` selects the chart version.
- The Helm OCI repository credential must enable the corresponding OCI capability.

Simply stripping or adding a scheme on a URL without fixing the source type and credentials often leads to confusing errors. For example, an HTTP Helm repository trying to fetch an index from an address serving only the OCI API will not become an OCI source just because both use HTTPS at the transport layer.

When testing downloads with the Helm CLI, URL syntax may differ from Application fields. That a Helm CLI command uses `oci://.../catalog` does not mean you should copy that exact string into `repoURL` of the Helm source form using `chart` above.

## 6. Direct OCI Artifacts: Locating the Entire Artifact in repoURL

Argo CD also supports direct OCI sources. Example of a bundle containing manifests:

```yaml
source:
  repoURL: oci://registry.example.com/platform/catalog-bundle
  targetRevision: 1.4.2
  path: .
```

`path: .` selects the root of the extracted content. If the bundle has a suitable subdirectory, `path` can select that directory. For an artifact that is an OCI Helm chart per Helm media type, Argo CD guidance requires `path: .`.

A verified real tag or digest can be used as `targetRevision` for a direct OCI source. The digest must be the artifact identity actually provided by the registry; do not use a random string as a live configuration.

Not every container image is a valid manifest package. Under current guidance, OCI sources require a single layer and an accepted media type on the repo-server. Defaults include OCI tar+gzip layers and Helm chart contents. If you encounter an incompatible artifact, inspect how it was packaged rather than merely renaming files. [OCI source rules](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Direct OCI source support depends on the Argo CD version in operation. Check the documentation for your exact version before applying it to older systems; do not assume every release that supported Helm OCI also supported every form of direct OCI artifact.

## 7. Argo CD Uses Helm to Render, Then Manages Resource Lifecycles

When using a Helm source, Argo CD invokes Helm to generate manifests. The application lifecycle is managed by Argo CD. Thus, syncing a Helm Application does not mean you ran an independent `helm install` and can operate it in parallel with a separate Helm release. [How Helm integrates](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Practical consequence: to check desired state or sync history, read Argo CD's Application, manifests, diff, and operations. Do not treat `helm list` on a personal machine showing no release as proof that the workload has not been deployed.

Avoid having two mechanisms modify the same set of resources. If a deployment is currently managed by a separate Helm workflow and you want to move it to Argo CD, plan the ownership handover, resource identities, and deletion policies appropriately.

## 8. Selecting a Package Version Is Different from Selecting an Application Version

A chart can have:

```text
Chart version:          1.4.2
Declared appVersion:    3.8.0
Image in manifest:      registry.example.com/apps/catalog:3.8.1
```

These three values can differ by design. `targetRevision: 1.4.2` in a Helm source selects the chart version; it does not force every image to `1.4.2` and does not prove the active image equals `appVersion`.

Inspect the rendered manifests to see the actual image and environment overrides. A new chart release might only fix templates or defaults; a values change can alter the workload while the chart version stays unchanged.

To keep deployments traceable, record a complete set of information:

```text
Package source + package version/digest
+ revision of Application/values config
+ relevant render inputs
+ application image/artifact identity
+ operation result and workload verification
```

This is how you design a release record, not a built-in single field guaranteeing all of the above. When a registry permits overwriting a tag, a tag name alone is insufficient to prove immutable content.

## 9. Values Must Be Placed in the Right Spot and Match the Chart Schema

You can supply configuration via `source.helm`, such as `valuesObject`. Keys must be supported by the actual chart. There is no universal rule that every chart accepts `replicaCount`, `image.tag`, or `service.type` with the exact same structure.

A review-friendly design stores environment values alongside the Application or in a configuration repository at an explicit revision. When multiple override layers exist, know which value wins and inspect the final manifest; looking only at the chart's default values file can miss changes.

For a chart fetched from a Helm repository, an ordinary `valueFiles` entry does not automatically read an arbitrary file on your laptop or another Git repository. To combine an external chart with values in Git, Argo CD provides multiple sources and value file references. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Example `spec` snippet:

```yaml
project: platform-lab
sources:
  - repoURL: https://charts.example.com/platform
    chart: catalog
    targetRevision: 1.4.2
    helm:
      valueFiles:
        - $values/environments/lab/catalog.yaml
  - repoURL: https://git.example.com/platform/env-values.git
    targetRevision: main
    ref: values
destination:
  server: https://kubernetes.default.svc
  namespace: catalog-lab
```

`$values` originates from `ref: values`; the following path is relative to that Git repository's root. The Git source in the example only provides values because it declares no `path` to generate manifests. With multiple sources, use `sources`; do not rely on a legacy `source` alongside it. In environments requiring pinned inputs, select an appropriate Git revision instead of leaving a moving branch out of habit.

## 10. Credentials Must Match the Active Source Type

The three source forms have corresponding registration types:

| Source | Credential registration type | What must match |
| --- | --- | --- |
| HTTP(S) Helm repository | `helm` | Repository URL and HTTP auth mechanism |
| Helm OCI | `helm`, OCI enabled | URL per Helm OCI convention, no OCI scheme |
| Direct OCI source | `oci` | OCI URL matching the artifact/source |

For a private Helm OCI repository, illustrative Secret structure:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: platform-helm-oci
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: helm
  name: platform-oci
  url: registry.example.com/platform
  enableOCI: "true"
  username: REPLACE_WITH_READ_ONLY_IDENTITY
  password: REPLACE_WITH_REGISTRY_TOKEN
```

This is a configuration template, not a Secret ready to apply. Supply the real token through your organization's secret management mechanism. Grant only the read/pull permissions needed for deployment sources and do not commit plaintext credentials to Git.

The private repositories doc covers Helm OCI with `enableOCI`; the OCI doc covers repository type `oci` for direct sources. Do not treat “already added a registry with the same hostname” as proof that every source type and every sub-repository is properly authenticated. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/), [OCI credentials](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Networking, CA/TLS, token permissions, and repository read permissions are distinct check layers. Do not switch to skipping TLS verification to deal with an under-permissioned token. For internal CAs, configure appropriate trust for Argo CD per system policy.

## 11. Chart Pull Credentials and Image Pull Credentials Serve Two Different Sides

Suppose repo-server pulls a chart from `registry.example.com/platform/catalog`. After rendering, the Deployment requests image `registry.example.com/apps/catalog`.

```text
repo-server → reads source chart/artifact
kubelet on node → pulls container image to run Pod
```

Registering a repository in Argo CD does not automatically provide image pull credentials for Pods. If the Application renders successfully yet Pods show `ImagePullBackOff`, check the image reference, workload/node registry permissions, and the corresponding pull secret/identity configuration.

Conversely, that the current Pod is still running does not prove repo-server has permission to fetch the next chart version. Separating these two flows during investigations helps avoid rotating the wrong token or editing the wrong service account.

## 12. AppProject Still Controls Allowed Sources and Destinations

Credentials answer “can Argo CD access this source?”. AppProject still controls which sources, destinations, and resource kinds an Application is allowed to use. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

A repository with a successful connection status can still be rejected in an Application because the project does not allow the corresponding source URL or destination. With multiple sources, check both the chart source and the values source.

Sensible preparation workflow:

1. Identify specific sources and read permissions to grant.
2. Register credentials of the right type and URL when required by the source.
3. Declare needed source/destination scopes in the project.
4. Confirm permissions for resource kinds generated by the chart, especially cluster-scoped resources.
5. Verify render and diff in the Application before syncing.

Do not open up all sources/destinations merely to silence an error message. Fix the rejecting condition according to what the application genuinely needs.

## 13. Practicing with Observable Verification Gates

### Preparation

You need a working Argo CD instance, permissions to view/manage the lab Application, an appropriate AppProject, and a destination namespace. Pick an existing chart in an allowed environment; record the URL, name, real version, values schema, and expected resource list.

If you want to test both HTTP and OCI, use separate Application/namespace names or separate practice runs to avoid two Applications managing the same resources. The lesson does not require publishing a package into a registry yourself.

### Create a Reviewed Configuration

Pick exactly one source type, replace example addresses, declare an explicit version, and save the Application in your authoritative source. Prepare credentials via an appropriate secret channel if needed. Apply the configuration into Argo CD following your lab workflow.

### Observe Before Syncing

```bash
argocd repo list
argocd app get catalog-helm-lab --refresh
argocd app manifests catalog-helm-lab
argocd app diff catalog-helm-lab
```

The Application name must match your practice instance. Check that the source resolved, there are no render errors, and namespaces/resources/images match expectations. In particular, check whether the chart creates CRDs, ClusterRoles, or resources outside the lab scope.

### Sync and Verify

Once the diff is approved, sync per lab workflow and observe the operation and workload. A passing repository connection confirms only part of the path; you need render, sync, health, and appropriate functional checks to assess a deployment.

### Try Changing One Input

Select another prepared chart version or edit one valid value. Review the change at the Application/values owner and inspect the new diff. Clearly distinguish whether the change came from the package or the configuration rather than conflating both.

## 14. Investigating Errors by Failing Step

| Symptom | Priority check |
| --- | --- |
| Failed to load index | Is the source an HTTP Helm repository; base URL, network, and TLS |
| Chart/version not found | Chart name, published version, and read permissions on the right repository |
| OCI read as HTTP Helm | Source form, credential type, and `enableOCI` configuration |
| Unauthorized/denied | Identity, pull permissions, expired token, and repository path |
| Artifact cannot be extracted/read | Packaging, layers, media type, and path |
| Values file not found | Source containing the file, reference, and path from the corresponding root |
| Manifest render error | Values schema, dependencies, and actual renderer tool |
| Project rejects source/destination | AppProject rules rather than only checking credentials |
| Sync rejected for resource | Kubernetes permissions, project, and resource kinds generated by the chart |
| Renders fine yet Pod fails to pull image | Workload/node image pull flow |

Read the exact error message and operation status before editing configuration. A hard refresh can help when clearing manifest cache, but does not create an unpublished version, does not grant missing permissions, and does not turn a malformed artifact into a valid one.

## 15. Upgrades and Rollbacks Require Controlling Both Package and Values

Before changing a chart version, review template changes, defaults, Kubernetes APIs, dependencies, and the package's migration notes. A small version number bump does not guarantee a small resource diff.

If rolling back, the authoritative source must reflect the previously chosen package/values combination again. Reverting the chart to an older version while keeping values formatted for a new schema can still mis-render or produce a different desired state than before.

Also consider data state. An older Helm chart or manifest does not automatically undo database migrations, written data, or storage resource changes. Selecting a revision is one part of a rollback plan; operational outcomes must be verified separately.

For high-traceability environments, record the resolved artifact content, publishing source, and values set. Apply immutability policies and provenance verification fitting your system, and check which features are actually supported by your Argo CD/registry.

## 16. Self-Check

A team declares `repoURL: oci://registry.example.com/platform/catalog` while keeping `chart: catalog` from an old Helm source example. The repository was registered as type Helm without OCI enabled. Pods of the current release are still running.

Explain:

1. Which two configuration styles are being mixed?
2. If using a Helm OCI source, what should `repoURL` and the chart-selection field look like?
3. If using a direct OCI source, what must be checked for artifact URL, `path`, and credential type?
4. Why does a running Pod not prove the repo-server can pull the new package?
5. When changing chart version, how should you record values and images?

You have completed the lesson when you can identify **which package is fetched from where, which mechanism Argo CD uses to fetch it, and which inputs produce the final manifests**. Review, upgrades, and troubleshooting can then rest on concrete evidence.
