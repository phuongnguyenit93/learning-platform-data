# Distinguishing OCI Artifacts Containing Manifests from Helm Charts Stored in OCI

An OCI registry can store application container images, Kubernetes manifest bundles, and Helm charts. Sharing the same registry does not mean those contents have the same structure or use the same source configuration in Argo CD. Choosing the wrong way to read a source can cause errors even before comparing against or syncing to the cluster.

This lesson focuses on two questions: **what does the artifact contain** and **how does Argo CD fetch, extract, and render that content**. After studying, you should be able to read an Application configuration, identify the active OCI access path, inspect package structure, and explain which digests must be recorded on release.

The domain `registry.example.com`, project name `orders`, and versions in examples are illustrative data. Replace them with resources from your practice environment. Push and sync commands should only be run against registries and clusters you are authorized to use.

## 1. Separating Storage Location from Content and Deployment Method

OCI is a set of standards for describing, storing, and distributing content. An OCI manifest describes associated blobs, including config and layers; registries store these objects by content address. The standard also permits packaging content other than container images. Thus, seeing an artifact in a registry web UI is not enough to conclude it runs as a container or reads as a Helm chart. See [OCI Image Manifest Specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md).

Distinguish three common types:

| Content in registry | Primary consumer | Meaning at deployment |
| --- | --- | --- |
| Application container image | Container runtime on Kubernetes nodes | Contains the program and environment to run a container |
| Manifest bundle or Kubernetes config tree | Argo CD repo-server via matching OCI source | Provides inputs to generate desired manifests |
| Helm chart packaged in Helm OCI format | Helm or Argo CD with Helm capability | Provides chart, templates, and defaults to render manifests |

A Deployment can be generated from a Helm chart in OCI, while the Deployment's `spec.template.spec.containers[].image` field references a different container image. Two artifacts can share a registry yet differ in repository, version, access permissions, and lifecycle.

Example naming layout:

~~~text
registry.example.com/
├── images/orders-api:2.8.0
├── bundles/orders-runtime:2026.11.30
└── charts/orders:1.4.2
~~~

In this example, `2.8.0` is the application image tag, `2026.11.30` is the config bundle tag, and `1.4.2` is the chart version. There is no rule forcing the three values to match.

## 2. Two Classification Axes That Must Be Used Together

The first axis is **content**: rendered YAML bundle, Kustomize tree, or Helm chart. The second axis is **source mechanism**: Argo CD's direct (native) OCI source or a Helm source with OCI enabled.

Direct OCI source support was added in beta in Argo CD 3.1. That an older Argo CD release could read Helm charts from OCI does not prove that release supports all OCI manifest artifacts. In operations, verify against documentation for your exact Argo CD version, CRDs, and bundled tools. See [Argo CD 3.1.0 release notes](https://github.com/argoproj/argo-cd/releases/tag/v3.1.0).

~~~mermaid
flowchart TD
    A["Content in OCI registry"] --> B{"What is inside?"}
    B --> C["Manifests or config tree"]
    B --> D["Helm chart"]
    C --> E["Direct OCI source"]
    D --> F["Helm source with OCI"]
    D --> G["Direct OCI source reading chart, if version and package fit"]
    E --> H["Generate desired manifests"]
    F --> H
    G --> H
    H --> I["Argo CD compares and syncs Kubernetes"]
~~~

Because a Helm chart is also an OCI artifact, the two phrases “OCI artifact” and “Helm chart in OCI” can overlap. In this lesson, “OCI manifest bundle” refers to a package containing Kubernetes configuration for distribution; “Helm OCI” refers to a chart with Helm structure and metadata.

Clear phrasing in operational docs is: “YAML bundle via native OCI”, “chart via Helm OCI”, or “chart via native OCI”. Writing only “app uses OCI” omits details needed to reproduce the source.

## 3. Package Structure Dictates How Content Is Read

A simple manifest bundle might contain:

~~~text
archive.tar.gz
├── deployment.yaml
├── service.yaml
└── configmap.yaml
~~~

A Kustomize bundle might contain:

~~~text
archive.tar.gz
├── base/
│   ├── deployment.yaml
│   ├── service.yaml
│   └── kustomization.yaml
└── overlays/
    └── dev/
        └── kustomization.yaml
~~~

In both cases, the path selected after extraction must point to the exact location to render. Archiving an extra parent folder can introduce an unexpected path level. `path: .` does not automatically discover every application nested deep inside the bundle.

A Helm chart has its own structure:

~~~text
orders/
├── Chart.yaml
├── values.yaml
├── templates/
│   ├── deployment.yaml
│   └── service.yaml
└── charts/
~~~

`Chart.yaml` describes the chart; `values.yaml` holds default values; `templates/` must be rendered by Helm. A pre-rendered Deployment YAML file and a template file containing Helm expressions may both end in `.yaml`, yet have different processing requirements.

Argo CD can auto-detect tools from directory contents or use explicit tool configuration in the Application. Therefore, when packaging, proactively control the input directory and renderer choice. Read [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/) to understand how Helm, Kustomize, and directory are selected.

## 4. Configuring a Manifest Bundle via Direct OCI Source

Example of a YAML bundle with resources sitting at the archive root:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-bundle-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: oci://registry.example.com/bundles/orders-runtime
    targetRevision: "2026.11.30"
    path: .
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Here, `repoURL` includes the repository name holding the artifact, without appending a tag to the URL. `targetRevision` selects the artifact tag or digest; `path` selects the directory inside the extracted content. `directory` expresses the intent to read manifests in directory mode, fitting the YAML bundle in the example.

Do not use the same `directory` configuration for a bundle that actually needs Kustomize or Helm. For a Kustomize tree, you can choose `path: overlays/dev` and appropriate `kustomize` config instead of `directory`. References such as `../../base` must exist inside the bundle; external references introduce different dependencies and connection requirements.

Direct OCI sources currently require a single layer and accept specific default layer media types, including `application/vnd.oci.image.layer.v1.tar+gzip` and Helm chart content media types. An ordinary multi-layer Docker image does not become a manifest source just because it contains a YAML directory. URL, revision, path rules, and packaging limits are described at [Argo CD OCI](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

The example does not enable auto-sync. Destination namespace, AppProject, registry access permissions, and Kubernetes permissions must be prepared separately before syncing.

## 5. Configuring a Chart via an OCI-Enabled Helm Source

For the `orders` chart stored at `registry.example.com/charts/orders:1.4.2`, the common Helm source form is:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-chart-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: registry.example.com/charts
    chart: orders
    targetRevision: "1.4.2"
    helm:
      releaseName: orders
      valuesObject:
        replicaCount: 2
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Identifying characteristics:

- `chart: orders` is present to select the chart.
- `repoURL` in this Helm source form omits the `oci://` prefix.
- `targetRevision` selects the chart version, not a Git branch and not `appVersion`.
- `helm` contains render parameters; for example, `replicaCount` only takes effect if the chart actually uses that key.

Argo CD uses Helm to render the chart and manages resource lifecycles via Argo CD's mechanisms. Do not infer that an Application like the above is equivalent to an operations team running `helm install` and managing the release independently with Helm. See [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

The URL format in this Application also differs from some Helm CLI commands: `helm pull` uses a full reference with `oci://`. Each field belongs to a different interface; read the syntax of the exact interface in use.

## 6. A Chart Can Also Be Read via a Direct OCI Source

On Argo CD versions with appropriate support, the same chart can be declared as a direct OCI source:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-chart-native-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: oci://registry.example.com/charts/orders
    targetRevision: "1.4.2"
    path: .
    helm:
      releaseName: orders
      valuesObject:
        replicaCount: 2
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

In this form, the `chart` field is omitted, the URL already includes the chart artifact name, and `path` is set to `.` for artifacts carrying the Helm chart layer media type. This is an alternative way to access the chart, not proof that the chart has turned into pre-rendered YAML. The [Argo CD OCI documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/) provides examples for this case.

Do not create both example Applications simultaneously to manage the same set of resources in `orders-dev`. The examples are for comparing configurations; during practice, choose only one management approach.

Comparison table:

| Check point | Manifest via native OCI | Chart via Helm OCI | Chart via native OCI |
| --- | --- | --- | --- |
| Illustrative URL | `oci://registry.example.com/bundles/orders-runtime` | `registry.example.com/charts` | `oci://registry.example.com/charts/orders` |
| Chart selection field | None | `chart: orders` | None |
| `path` | Path inside archive | Not used to select chart in this example | `.` |
| Input for rendering | Packaged YAML/config tree | Helm chart | Helm chart |
| Credentials in lesson examples | `type: oci` | `type: helm`, `enableOCI: "true"` | `type: oci` |

The table summarizes the forms selected in this lesson. Avoid arbitrarily mixing cells from different columns into a new configuration.

## 7. Packaging Manifests and Charts with the Right Tools

With a `manifests` directory containing only a ConfigMap to test the pipeline:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-oci-demo
data:
  channel: dev
  release: "2026.11.30"
~~~

You can create an archive and push it as a single layer:

~~~powershell
tar -czf orders-runtime.tar.gz -C manifests .
tar -tzf orders-runtime.tar.gz
oras push registry.example.com/bundles/orders-runtime:2026.11.30 orders-runtime.tar.gz:application/vnd.oci.image.layer.v1.tar+gzip
~~~

The listing command lets you check filenames inside the archive before pushing. `-C manifests .` packages the directory's contents so YAML files sit at the root upon extraction. Authenticate to the registry via your prepared mechanism; do not embed real tokens in examples or shell history.

When passing an archive file to ORAS, specify the layer media type explicitly so you do not rely on defaults. Pushing individual YAML files separately can create a multi-layer structure, violating the single-layer contract of the source in use. Syntax for attaching media types to files is described in [oras push](https://oras.land/docs/commands/oras_push/).

For charts, use the Helm workflow:

~~~powershell
helm lint ./orders
helm package ./orders --destination ./dist
helm push ./dist/orders-1.4.2.tgz oci://registry.example.com/charts
~~~

Package name and version come from chart metadata. The destination argument of `helm push` is the repository holding charts; Helm appends the chart name and matching tag. Do not substitute an arbitrary tarball for a chart package and expect Helm tools to recognize it.

Helm uses specific config and chart content media types. A chart may include provenance creating an extra layer; therefore inspect the actual artifact before feeding it through a read path limited to a single layer. That a registry stores the chart successfully does not confirm every Argo CD source path can read it. Refer to [Helm OCI registries](https://helm.sh/docs/topics/registries/).

## 8. Reading Metadata to Identify the Actual Artifact

Do not treat repository name or file extension as sole proof. Query the OCI manifest:

~~~powershell
$artifact = oras manifest fetch registry.example.com/bundles/orders-runtime:2026.11.30 | ConvertFrom-Json
$artifact.mediaType
$artifact.config.mediaType
$artifact.layers.Count
$artifact.layers | Select-Object mediaType, digest, size
~~~

This command reads the OCI manifest from the registry. It does not yet display the Deployment, Service, or ConfigMap inside the archive. `ConvertFrom-Json` is a PowerShell step to inspect the target fields.

Notably, there are two different meanings of the word “manifest”:

| Term | Content | Question answered |
| --- | --- | --- |
| OCI manifest | JSON describing artifact config, layers, digests, and metadata | Which package and format is the registry returning? |
| Kubernetes manifest | YAML/JSON describing Kubernetes objects | Which resources does Argo CD intend to create or update? |

`mediaType` at the OCI manifest level and `layers[].mediaType` are not the same field. When diagnosing repo-server layer errors, check the layer field. Also do not confuse `artifactType` or descriptive package annotations with proof that the payload itself has the right structure.

Use [oras manifest fetch](https://oras.land/docs/commands/oras_manifest_fetch/) to read metadata and inspect the response format of your ORAS version. If `manifests` is present instead of `layers`, you may be looking at an index; identify the exact object Argo CD will read rather than assuming an index is a config archive.

For a chart accessed through the Helm interface, you can inspect declared contents:

~~~powershell
helm show chart oci://registry.example.com/charts/orders --version 1.4.2
helm show values oci://registry.example.com/charts/orders --version 1.4.2
~~~

The output shows metadata or default values. Successful rendering still depends on the values you pass and the Kubernetes API versions used.

## 9. Configuring Credentials per Selected Source Path

For a direct OCI source, the repository Secret can be declared as:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-native-oci
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  name: orders-runtime
  type: oci
  url: oci://registry.example.com/bundles/orders-runtime
  username: orders-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

For the Helm OCI source in the example with `chart: orders`:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-helm-oci
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  name: orders-charts
  type: helm
  url: registry.example.com/charts
  enableOCI: "true"
  username: orders-reader
  password: REPLACE_WITH_REGISTRY_TOKEN
~~~

Both Secrets illustrate structure and contain placeholders that must be replaced via your environment's secret management mechanism. Do not commit files filled with plaintext tokens to Git. `type: Opaque` is the Kubernetes Secret type; `stringData.type` is the repository type used by Argo CD.

Helm OCI configuration and the `enableOCI` requirement are described at [Declarative Setup — Helm](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#helm). Direct OCI credential types are described at [OCI repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/#oci-repositories-special-cases). Place the Secret in the Argo CD control plane namespace; the examples assume that namespace is `argocd`.

Repo-server artifact pull permissions differ from CI push permissions and node container image pull permissions. An `imagePullSecret` in `orders-dev` does not automatically grant repo-server permission to read private charts. Logging into Helm or ORAS on a personal machine likewise does not configure credentials for Argo CD.

Beyond credentials, check TLS trust, network connectivity, and AppProject policy. A URL allowed by the project does not mean the registry accepts the token, and a valid token does not expand the project's deployment permissions. For registries using a private CA, configure the CA properly in Argo CD instead of treating skipping TLS verification as a normal deployment step. Private repository and TLS mechanisms are covered in [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

## 10. Recording the Right Revision and Right Digest

An OCI artifact has multiple digests that must be distinguished:

| Value | Identifies which object? | Usage in deployment records |
| --- | --- | --- |
| OCI manifest digest | The package's OCI manifest | Records the content identity of the released artifact |
| Layer digest | A blob or archive referenced by the manifest | Investigates packaging and inspects layers |
| Container image digest | Application runtime image artifact | Pins the image content the workload should run |
| Git commit | Source config or Application version in Git | Links reviewed changes to the chosen artifact |

Do not grab `layers[0].digest` and record it as if it were the OCI manifest digest. One registry may hold both application images and lookalike config bundles, so record the full registry, repository, and digest.

You can resolve the digest of an artifact reference:

~~~powershell
oras resolve registry.example.com/bundles/orders-runtime:2026.11.30
~~~

This command returns the resolved target digest; syntax is described in [oras resolve](https://oras.land/docs/commands/oras_resolve/). Record the value from the actual registry; do not construct hashes from version names yourself.

For direct OCI sources, a digest-pinned configuration looks like:

~~~yaml
source:
  repoURL: oci://registry.example.com/bundles/orders-runtime
  targetRevision: "sha256:REPLACE_WITH_VERIFIED_MANIFEST_DIGEST"
  path: .
~~~

This is an illustrative snippet with a placeholder. When used for real, replace everything after `sha256:` with a valid manifest digest. Do not add the repository name or `@` character into `targetRevision` in this form.

For Helm source configurations, use a verified chart version in `targetRevision` and apply appropriate tag immutability policies. Do not assume every Helm CLI digest syntax is accepted verbatim across all versions of Argo CD's Helm source fields; if you want to pin a chart digest via native OCI, verify that source path on your running version.

A digest identifies content; it does not prove who published it or whether the package was approved. Signing, provenance verification, and push access controls require their own enforcement processes. Similarly, a config bundle's digest does not pin remotely fetched dependencies or images still referenced by mutable tags.

## 11. Keeping the GitOps Process Clear When Artifacts Live Outside Git

You can store Applications and environment configs in Git while published artifacts live in an OCI registry. Git then records **which artifact the environment accepts**, and the registry distributes **the content of that artifact**.

Example release flow:

1. CI checks out an identified source commit, runs checks, and builds the config bundle or chart.
2. CI pushes the package to an authorized repository, saving the manifest digest and source info.
3. A pull request updates the reference in the dev environment's Application config.
4. Reviewers inspect the reference, rendered content, permissions, and change scope.
5. Argo CD reads the approved config, fetches the artifact, and compares it against the cluster.
6. After dev meets criteria, the next environment is updated to the same verified artifact.

This is a recommended example workflow, not a sequence Argo CD performs automatically on behalf of the release team. Argo CD does not build new artifacts merely because code was committed, nor does it edit Applications in Git when a new tag appears in the registry.

Two content strategies have different consequences:

- A pre-rendered YAML bundle for dev preserves dev's rendered result. To use it in prod, you must prove that configuration is appropriate or produce a separate traceable prod artifact.
- A chart or config tree retains per-environment rendering capability. You must record the artifact as well as values, overlays, and render parameters to reproduce desired manifests.

Changing a chart version while keeping values constant can still change resources significantly. Changing values while keeping the chart version constant is also a deployment change. Approval records should capture all influential inputs.

When rolling back, update the configuration source to a known reference and recheck the diff. That the registry still retains the old artifact is critical; artifact cleanup policies must align with release retention windows. Do not treat reverting to an old manifest as undoing all data changes or migrations.

## 12. Verifying from Package to Desired Manifests Before Syncing

Break verification down into evidence-backed questions:

1. Does the artifact exist at the declared repository and revision?
2. Can the repo-server's credentials read the right artifact?
3. Are layer count, media type, and archive structure valid?
4. Does the selected renderer generate the desired resources?
5. Does the diff match the approved namespace, names, and change scope?

Reference commands for an existing Application:

~~~powershell
argocd version
argocd repo list
argocd app get orders-bundle-dev --hard-refresh
argocd app manifests orders-bundle-dev
argocd app diff orders-bundle-dev
~~~

`argocd app manifests` displays Kubernetes manifests generated by Argo CD; contents may contain sensitive data and must be viewed and stored under appropriate permissions. Refer to [app manifests command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Refresh updates source reading; it is not a manual sync request. However, on an Application with auto-sync enabled, a new comparison result can trigger automated actions under existing policy. For this exercise, use an Application without auto-sync enabled and check policy before refreshing.

A passing `repo list` is only partial evidence. A readable repository can still lack a revision, have a broken archive, or fail to render due to values. Conversely, manifest generation errors happen before applying resources; increasing Kubernetes permissions cannot fix a wrong media type.

If deeper investigation is needed, record the Application, Argo CD version, URL, requested revision, resolved digest, timestamp, and error message with sensitive info removed. Do not attach tokens or entire repository Secrets to reports.

## 13. Classifying Errors by Layer

| Symptom | Possibility to check | Handling direction |
| --- | --- | --- |
| `index.yaml` not found when reading OCI registry | Source is being treated as a standard HTTP Helm repository | Check source path, repository type, and `enableOCI` if using Helm OCI |
| Unauthorized or denied | Wrong token, missing repository permissions, or credential mismatch with source | Check repo-server identity and read permissions on the right repository |
| URL looks right yet chart not found | Chart name wrongly appended to URL or `chart` missing in Helm form | Match full artifact URL against each Application field |
| Artifact does not exist | Wrong tag, version, or artifact was pruned/cleaned up | Verify reference in registry; check retention policy |
| Layer or media type rejected | Packaging differs from direct OCI source contract | Inspect OCI manifest; build a proper bundle instead of just relabeling media type |
| No manifests found in package | Wrong `path` or archive has an extra parent folder | List archive contents and verify post-extraction path |
| YAML containing Helm expressions fails to parse | Reading a chart/template in directory mode | Choose the right renderer and chart structure |
| Chart render error | Invalid values, dependencies, or incompatible APIs | Inspect chart, render inputs, and specific error |
| Chart readable yet Pod is `ImagePullBackOff` | Node cannot pull application image | Check image reference and workload image pull credentials |
| Local ORAS/Helm succeeds yet Argo CD fails | Different network, trust, tools, or credentials | Inspect repo-server environment and version, not just personal machine |

For custom media types, repo-server has a mechanism to configure accepted layer media types via `ARGOCD_REPO_SERVER_OCI_LAYER_MEDIA_TYPES`. Change this only once the ops team understands the actual format and impact of the global setting. Allowing a media type does not turn an arbitrary payload into a valid chart or archive. Refer to limits at [OCI usage guidelines](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/#usage-guidelines).

A source error must be fixed at the source or source-reading config. Do not use `Force=true`, `Replace=true`, or increased retries as a blanket workaround for registry or extraction errors.

## 14. Practice Exercise and Completion Criteria

Prepare a test registry, a project allowing the right sources, an existing target namespace, and an Argo CD version supporting your chosen read method. Use an illustrative ConfigMap instead of a workload with external dependencies to focus on the source path.

Perform in sequence:

1. Package the ConfigMap file at the archive root, check filenames with `tar -tzf`, and push as a single-layer artifact.
2. Use ORAS to read the manifest; record layer count, layer media type, and manifest digest.
3. Create a native OCI Application using the pushed tag, without enabling auto-sync.
4. Check desired manifests: only the expected ConfigMap exists, with right data and target namespace.
5. Switch the reference to the verified digest, inspect the diff, and explain why content stays the same.
6. If a test chart is available, create another Application in a different namespace using a Helm OCI source; check `repoURL`, `chart`, `targetRevision`, and values config.
7. Cross-check final manifests, then sync only the resources verified as part of the exercise scope.

You can test a controlled failure such as setting a wrong `path` in the native OCI Application, observing the message, and restoring the config via the authoritative source. Do not mutate shared release tags to induce errors.

The exercise is complete when you can explain:

- Whether the artifact contains rendered YAML, a config tree, or a chart.
- Whether Argo CD uses native OCI or Helm OCI to fetch the source.
- Which reference the repository URL and revision combine into.
- Whether the recorded digest is an artifact digest or a layer digest.
- Who has permission to push, who has permission to read the package, and what pulls container images.
- All inputs that must be retained to reproduce the deployment.

Secret-free recording template:

~~~text
Application:
Argo CD version:
Content kind:
Source mode:
Registry/repository:
Requested tag or version:
Resolved manifest digest:
Path or chart:
Values/overlay reference:
Rendered resource summary:
Registry credential owner:
Validation result:
~~~

The core takeaway is identifying the right content and source path before editing configuration. Once those two factors are clear, packaging, selecting credentials, pinning revisions, and verifying desired manifests become steps verifiable with concrete evidence.
