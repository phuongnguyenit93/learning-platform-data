# Pinning Charts, Images, and Dependencies for Reproducible Deployment Releases

Pinning a Git commit is an important GitOps step, but it is not enough if that commit still references mutable charts, images, or remote bases. The exact same Application and Git revision can still render or run differently whenever an external input changes.

To reproduce a deployment release, you need the full set of inputs: source revision, charts and dependencies, values/overrides, image artifacts, rendering tools, and target info that affects rendering. Then you must ensure those inputs remain retrievable when recovery is needed.

In Argo CD, the goal is to reproduce the approved desired state and artifacts. This does not mean every runtime behavior or application data state can be rolled back merely by picking an older Git commit.

## 1. Four Levels of Reproducibility to Distinguish

| Level | Question |
|---|---|
| Source identity | Can we retrieve the exact selected source contents? |
| Render | Given the same inputs and tooling, does it produce meaningful identical manifests? |
| Runtime artifacts | Do pulled images and artifacts match the exact approved contents? |
| System behavior | Do workloads, data, infrastructure, and dependent services behave accordingly? |

Examples:

~~~text
Fixed Git commit
    → fixed chart version yet package replaced
    → different manifests

Identical manifests
    → image tag moved to a different digest
    → new container runs different code

Identical image digest
    → Secret or database schema changed
    → application behavior can still differ
~~~

Therefore, "version pinned" must specify what is pinned, by which identifier, and which remaining inputs can still change.

## 2. Input Chain of a Deployment

~~~mermaid
flowchart TD
    G["Git revision and source path"] --> R["Renderer"]
    C["Chart and chart dependencies"] --> R
    V["Values / parameters / patches"] --> R
    B["Remote bases / plugin inputs"] --> R
    T["Tool versions and render options"] --> R
    K["KubeVersion / API capabilities when used"] --> R
    R --> M["Desired manifests"]
    M --> I["Image references and runtime artifacts"]
    I --> W["Workload on target"]
    E["Secrets / data / admission / external services"] --> W
~~~

A release record might capture:

~~~yaml
releaseId: payments-2026-12-lab
sources:
  applicationConfigCommit: "<FULL_GIT_COMMIT>"
  valuesCommit: "<FULL_VALUES_COMMIT>"
chart:
  name: payments
  version: "2.8.1"
  packageChecksum: "sha256:<TRUSTED_PACKAGE_CHECKSUM>"
images:
  application: "registry.example.com/payments@sha256:<IMAGE_MANIFEST_OR_INDEX_DIGEST>"
dependencies:
  sharedBaseCommit: "<FULL_BASE_COMMIT>"
render:
  argocdVersion: "<TESTED_ARGOCD_VERSION>"
  helmVersion: "<TESTED_HELM_VERSION>"
  kustomizeVersion: "<TESTED_KUSTOMIZE_VERSION>"
~~~

This is a team-defined record, not a built-in Argo CD Application schema. Do not arbitrarily add these fields into a CR and expect the controller to use them.

Placeholders must be replaced with real identifiers. Do not use fake digests as evidence of a verified artifact.

## 3. Git Branches, Tags, and Commits Do Not Have the Same Properties

| Reference | What to understand |
|---|---|
| `main`, `release` | Branches can advance to new commits |
| Git tag | Can be moved if workflow/permissions allow |
| Full commit ID | Identifies specific Git contents; objects must still remain accessible |
| Remote base tracking a branch | Can change even if root repo commit does not |
| Submodule | Must know recorded commit and how the system fetches that content |

Git source example:

~~~yaml
source:
  repoURL: https://github.com/example/payments-config.git
  targetRevision: "<FULL_GIT_COMMIT>"
  path: environments/prod/payments
~~~

`targetRevision` here selects the Git repository's revision. It does not automatically pin images referenced by manifests or packages fetched externally by a plugin.

If a root Application manages child Applications or ApplicationSets, check revisions at child layers too. Pinning the root source does not make children using `main` pinned.

Full commit IDs should be captured from the actual repository, for example:

~~~bash
git rev-parse HEAD
~~~

Do not assume a tag containing the word `immutable` or a branch named after a release is immutable. Immutability is a policy that must be enforced, not a property of a name.

Argo CD recommends ensuring manifests at a Git revision are truly immutable, including dependent sources. [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

## 4. Chart Version, appVersion, and Image Version

Three values commonly confused:

~~~yaml
apiVersion: v2
name: payments
version: 2.8.1
appVersion: "5.4.0"
~~~

| Value | Role |
|---|---|
| `Chart.yaml.version` | Chart package version |
| `Chart.yaml.appVersion` | Metadata about the app version per chart author |
| Image tag/digest in output | Actual container artifact requested by the manifest |

Changing `appVersion` does not automatically guarantee the image changes. It only affects output where templates use that value or related logic. A chart can use `.Values.image.tag` completely independently.

Likewise, pinning chart `2.8.1` does not guarantee the chart's image is digest-pinned. That chart's default values may still contain a mutable tag.

With a Helm repository:

~~~yaml
source:
  repoURL: https://charts.example.com
  chart: payments
  targetRevision: "2.8.1"
  helm:
    valueFiles:
      - values-production.yaml
~~~

Here `targetRevision` selects a chart version, not a Git SHA. Using a specific version instead of a range reduces resolving to a different version.

However, a specific version is only as strong as the repository keeping the exact package under that version and controlled publishing mechanisms. If a publisher replaces `payments-2.8.1.tgz` or points the index to different contents, the version string alone does not stop changes.

For a chart stored in Git:

~~~yaml
source:
  repoURL: https://github.com/example/payments-deploy.git
  targetRevision: "<FULL_GIT_COMMIT>"
  path: charts/payments
~~~

In this case, the commit pins the chart source in Git. Additional dependencies downloaded by the chart still need separate control. [Helm with Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/), [Helm Charts](https://helm.sh/docs/topics/charts/).

## 5. Choosing the Right Chart Artifact Identifier

Options may include:

| Delivery method | What must be preserved |
|---|---|
| Chart in Git | Source commit, selected dependencies, and toolchain |
| Governed Helm repository | Version, package checksum/provenance, and non-overwrite policy |
| Vendored package | Exact package file stored/retained per artifact policy |
| Supported native OCI source | OCI artifact digest and matching layer/path format |
| Rendered manifests | Git/artifact holding output plus input/tool record to regenerate |

### Native OCI Digest Is Not the Same as Chart Version

On Argo CD versions supporting native OCI sources, documentation allows `targetRevision` to be a tag or digest:

~~~yaml
source:
  repoURL: oci://registry.example.com/gitops/payments
  targetRevision: "sha256:<OCI_ARTIFACT_MANIFEST_DIGEST>"
  path: .
~~~

The digest must be the OCI artifact identifier used by the registry and source handler, not an arbitrary tar checksum or a single inner layer digest.

For OCI Helm charts in native OCI mode, check your version's path and media type rules; documentation specifies `path: .` for chart artifacts under that mechanism. [OCI source](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Do not mix the two configuration styles:

- Native OCI sources use `oci://` and OCI source semantics.
- Helm OCI repositories have their own credential config and Helm syntax, typically using `chart` and chart version.

Do not invent a `helm.digest` field or put a digest string where only a version is supported and call it pinned. If you need to pin a chart digest, choose a source mechanism that genuinely supports it and test on your release.

### Checksums, Digests, and Signatures Answer Different Questions

- Digests/checksums identify content.
- Signatures/provenance support verifying origin and integrity against trust policies.
- Registry policies determine whether content can be overwritten or deleted.
- Retention determines whether the artifact can still be retrieved later.

Pinning the wrong malicious artifact still reliably reproduces that exact malicious artifact. Pinning does not replace reviews, provenance verification, and vulnerability patching.

## 6. Helm Dependencies: Lock Selections, Preserve Contents Too

Example `Chart.yaml`:

~~~yaml
apiVersion: v2
name: payments-stack
version: 1.0.0
dependencies:
  - name: shared-service
    version: "1.4.2"
    repository: https://charts.example.com
~~~

A range like `~1.4` lets the resolver choose different patch versions across update runs. Ranges can be used when actively selecting a version, but a release must record the resolved selection.

### dependency update and dependency build

With the corresponding Helm workflow:

~~~bash
helm dependency update ./charts/payments-stack
~~~

`update` resolves dependencies and writes the lockfile accordingly. This alters release inputs and requires review.

When rebuilding from the lock:

~~~bash
helm dependency build ./charts/payments-stack
~~~

`build` uses the existing lock to reconstruct dependencies. If no lock exists, Helm can fall back to update behavior; never assume running `build` automatically implies locked inputs. Pipelines can enforce that the lockfile exists whenever a chart has dependencies. [dependency update](https://helm.sh/docs/helm/helm_dependency_update/), [dependency build](https://helm.sh/docs/helm/helm_dependency_build/).

### Chart.lock.digest Is Not a Checksum of Every .tgz File

In the referenced Helm `v3.19.0`, the lock digest is computed from requirement metadata and the list of resolved dependencies. It is not content-checksum proof of each downloaded package archive.

Thus:

~~~text
Chart.lock still picks shared-service 1.4.2
    +
package 1.4.2 in the repository was replaced
    ≠
proven receipt of the exact prior package bytes
~~~

Check the implementation for your tool version. [Helm dependency manager v3.19.0](https://github.com/helm/helm/blob/v3.19.0/pkg/downloader/manager.go), [HashReq](https://github.com/helm/helm/blob/v3.19.0/internal/resolver/resolver.go).

Reinforcements:

- Internal registries/repositories disallow overwriting published artifacts.
- Retain verified packages and checksums per policy.
- Vendor dependencies in a controlled way if size/workflow fits.
- Package complete release artifacts and retain digests/provenance.
- Verify checksums against a trusted source, rather than hashing after download and accepting anything.

Do not silently run dependency updates on every render if the goal is reproducing an approved release. Use tools/versions matching the Argo CD runtime; Helm 3 examples/implementations should not be assumed to describe every change in Helm 4.

## 7. Pin Images by Digest and Inspect Actual Output

An image tag is a mutable reference name. A registry can point a tag to different content if policy allows.

~~~yaml
image: registry.example.com/payments:stable
~~~

Even a tag shaped like `5.4.0` is not inherently immutable. To identify the artifact by content:

~~~yaml
image: registry.example.com/payments@sha256:<REAL_MANIFEST_OR_INDEX_DIGEST>
~~~

Use the manifest/index digest returned by the registry. Do not substitute a local Docker image ID or an arbitrary single layer checksum.

### imagePullPolicy Does Not Make Tags Immutable

- `Always` makes kubelet perform pull/resolution checks per policy; it does not lock a tag to an old artifact.
- `IfNotPresent` can use Node caches per its semantics; it does not give a mutable tag identical content across all Nodes.
- Changing content behind a tag does not modify the Deployment's Pod template to trigger a new rollout.
- Pods started at different times can end up running different code if the input remains mutable.

Digest pinning specifies the artifact explicitly. The registry must still be reachable and the image must exist. [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/).

### Check Every Container, Not Just the Main Container

In output, inspect:

- Main containers and sidecars.
- Init containers.
- Jobs/hooks/migrations.
- Operators or custom resources with their own image fields.
- Images injected by admission webhooks.
- Startup scripts downloading additional binaries/artifacts from other URLs.

If only the main image is pinned while a migration Job uses `latest`, the release is not fully identified.

### Multi-Architecture

A digest can identify an image index containing manifests for multiple platforms. `amd64` and `arm64` Nodes can receive different platform manifests under the same pinned index; that is not by itself a discrepancy.

If you need to prove a platform-specific artifact, record the platform and relevant digest, and verify the set of architectures the release supports. Do not promise that sharing an index digest means every Node executes identical bytes regardless of architecture.

## 8. Values and Overrides Must Be Locked Together

An immutable chart with changing values still produces changing manifests. Control:

- Default values inside the chart.
- Value files and their order.
- Inline `values`/`valuesObject`.
- `parameters` and `fileParameters`.
- Image overrides or Kustomize patches.
- Allowed live configuration overrides.
- Release name, namespace, and environment inputs used during rendering.

Argo CD documentation defines Helm precedence across configuration groups. Do not pin only a values file in Git while ignoring higher-precedence parameters sitting directly on the Application. [Helm values](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Multiple sources example:

~~~yaml
sources:
  - repoURL: https://charts.example.com
    chart: payments
    targetRevision: "2.8.1"
    helm:
      valueFiles:
        - $values/environments/prod/payments.yaml
  - repoURL: https://github.com/example/payments-values.git
    targetRevision: "<FULL_VALUES_COMMIT>"
    ref: values
~~~

These are two source identifiers; they cannot be fully captured by a single shared Git SHA. The chart version still needs a mechanism keeping the package unchanged as analyzed earlier.

The values source with `ref: values` provides the `$values` reference root per multiple-sources semantics. Adding `path` can also cause that source to generate manifests; do not add `path` just to point at a values folder if that alters output unintentionally. When using `sources`, configure the plural model properly; do not expect singular `source` to be evaluated alongside it. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

With ApplicationSet, check revisions of inventory and generated Application templates. Pinning a child's chart does not freeze the set of clusters/PRs selected by generators.

## 9. Remote Bases and Externally Fetched Sources

Example Kustomize remote resource:

~~~yaml
resources:
  - https://github.com/example/platform-base.git//payments?ref=<FULL_BASE_COMMIT>
~~~

A branch ref like `main` can change even while the root config repo pins a commit. Use a specific commit or host dependencies in an appropriate immutable internal source.

Also inventory:

- Kustomize remote bases/components.
- Git submodules per enabled settings.
- Helm subcharts/library charts.
- Plugins fetching files over HTTP, Git, or object storage.
- Jsonnet libraries/imports per configuration.
- Tools/plugins downloaded by init containers at startup.
- Manifest build scripts fetching dynamic data.

Do not assess reproducibility solely from fields immediately visible on the Application. If the renderer makes network calls to pull inputs outside your controlled list, add those sources to the release record or change how they are supplied.

Vendoring keeps content alongside the commit/artifact, at the cost of update and review overhead. It does not by itself replace source verification or patch management.

## 10. Toolchain and Render Options Are Also Inputs

The same chart and values can still yield different output if any of these differ:

- Helm/Kustomize version or plugins.
- Argo CD repo-server image and configuration.
- Kustomize build options.
- Helm release name, namespace, `kubeVersion`/`apiVersions`.
- Plugin/env settings used by templates.
- Target cluster capabilities when used during rendering.
- Random/time-dependent template functions.

For instance, a chart using `randAlphaNum` can generate a new value on every render unless a stable value is supplied. Pinning the package does not eliminate randomness inside templates. Argo CD has dedicated guidance for this case. [Random data in Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#random-data).

Do not handle randomness by ignoring diffs on all sensitive fields just to make the dashboard green. Identify the field, supply a stable value appropriately, and protect secrets if it is a secret.

Record the release toolchain and test rendering after upgrading Argo CD/plugins. A control-plane upgrade can change rendered output even when applications did not touch their sources.

## 11. Lab: A Chart Requiring an Image Digest and Rendered Twice

The lab tests output stability without deploying or building images. Before real deployment, replace repository/digest with an approved, reachable artifact.

Structure:

~~~text
pinning-lab/
├── chart/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/
│       └── deployment.yaml
└── values-release-a.yaml
~~~

### 11.1. Chart Metadata

`chart/Chart.yaml`:

~~~yaml
apiVersion: v2
name: pinning-lab
type: application
version: 0.1.0
appVersion: "1.0.0"
~~~

`chart/values.yaml`:

~~~yaml
replicaCount: 1
image:
  repository: registry.example.com/learning/pinning-demo
  digest: ""
~~~

Default digest is empty to require users to explicitly choose an artifact.

### 11.2. Template Enforcing Digest Format

`chart/templates/deployment.yaml`:

~~~yaml
{{- $digest := required "image.digest is required" .Values.image.digest -}}
{{- if not (regexMatch "^sha256:[a-f0-9]{64}$" $digest) -}}
{{- fail "image.digest must be sha256 followed by 64 lowercase hex characters" -}}
{{- end -}}
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  annotations:
    release.example.com/chart-version: {{ .Chart.Version | quote }}
    release.example.com/app-version: {{ .Chart.AppVersion | quote }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app.kubernetes.io/name: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app.kubernetes.io/name: {{ .Release.Name }}
    spec:
      containers:
        - name: application
          image: "{{ .Values.image.repository }}@{{ $digest }}"
          imagePullPolicy: IfNotPresent
~~~

Regex checks format only; it does not verify that the digest exists, is safe, or came from the right origin. That evidence must come from registry/trust workflows.

`values-release-a.yaml`:

~~~yaml
replicaCount: 1
image:
  repository: registry.example.com/learning/pinning-demo
  digest: "sha256:<64_HEX_CHARACTERS_OF_REAL_DIGEST>"
~~~

Replace the placeholder with a real digest before rendering. Do not fill in a fake string just to pass the gate and call it a verified release.

### 11.3. Test Missing Digest

~~~bash
helm template pinning-lab ./chart --namespace pinning-lab
~~~

Expect failure because the digest is missing. This is a policy defined by the lab chart, not a default across all Argo CD charts.

For third-party charts, check which keys are actually supported and inspect output. An `image.digest` field may be ignored if the chart does not use it.

### 11.4. Render Twice with Identical Inputs

After filling in a real artifact:

~~~bash
helm version --short

helm template pinning-lab ./chart \
  --namespace pinning-lab \
  --values values-release-a.yaml > rendered-a-1.yaml

helm template pinning-lab ./chart \
  --namespace pinning-lab \
  --values values-release-a.yaml > rendered-a-2.yaml

diff -u rendered-a-1.yaml rendered-a-2.yaml
~~~

Ensure each render command succeeds before comparing. Two empty files from two failed renders are not proof of reproducibility.

With the lab chart and unchanged render environment, expect zero diff. In real systems, if ordering or serialization varies, canonicalization rules may be needed; do not strip meaningful fields just to make hashes match.

Check the image line:

~~~bash
rg 'image:' rendered-a-1.yaml
~~~

Expect output containing `repository@sha256:...` matching the chosen artifact. This proves the value was actually used by the template.

### 11.5. Prove appVersion Does Not Automatically Change Image

Change only `Chart.yaml.appVersion` to `1.0.1` and re-render with the same values.

In the lab template:

- The `app-version` annotation changes.
- The image digest remains unchanged.
- `Chart.yaml.version` remains `0.1.0` unless changed.

This proves `appVersion` and `image` are independent in this chart design. When publishing new packages, follow versioning discipline and do not publish altered content under a version treated as immutable.

Never use this test to republish over a production chart package.

### 11.6. Intentionally Create Release B

Create `values-release-b.yaml` with another verified real digest. Render and diff A/B.

Check:

~~~text
Image switches to exact digest B.
Replicas/namespace/name do not change unexpectedly.
No resources are lost.
No sidecars/hooks use uncontrolled floating tags.
Release B record captures complete source/toolchain/artifact details.
~~~

Promotion should carry the exact same tested artifact across environments, alongside approved per-environment configuration differences. Do not silently rebuild and call the new artifact "still release A."

## 12. Using the Lab Chart Through Argo CD

Place chart and values in Git with structure:

~~~text
charts/pinning-lab/
├── Chart.yaml
├── values.yaml
├── values-release-a.yaml
└── templates/deployment.yaml
~~~

Illustrative Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: pinning-lab
  namespace: argocd
spec:
  project: pinning-lab
  source:
    repoURL: https://github.com/example/pinning-lab-config.git
    targetRevision: "<FULL_CONFIG_COMMIT>"
    path: charts/pinning-lab
    helm:
      releaseName: pinning-lab
      valueFiles:
        - values-release-a.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: pinning-lab
~~~

Replace placeholders and prepare repo credentials, project, namespace, target rights, and registry access before deploying. The example leaves autosync disabled for deliberate verification.

Inspect actual output rendered by Argo CD:

~~~bash
argocd app manifests pinning-lab
argocd app diff pinning-lab
~~~

Compare against local rendering using matching inputs/toolchain/options. If they differ, investigate source commit, values precedence, release name, namespace, capabilities, and tool versions.

After a controlled lab sync, inspect both spec images and runtime reports:

~~~bash
kubectl --context=target-lab -n pinning-lab get pods \
  -o json |
  jq '.items[] | {
    pod: .metadata.name,
    requestedImages: [.spec.containers[].image],
    imageIDs: [.status.containerStatuses[]? | {
      name: .name,
      image: .image,
      imageID: .imageID
    }]
  }'
~~~

`imageID` is runtime-reported information whose format depends on runtime/platform. Do not naively string-compare it against the index digest and declare a mismatch; inspect platform manifests and runtime reporting behavior.

The lab succeeds when the desired reference is right, runtime pulls the corresponding artifact, and relevant operational checks pass. A Deployment merely being Running does not prove business correctness.

## 13. Release Records Must Capture Full Sources and Preserve Artifacts

A useful record:

| Group | Data |
|---|---|
| Control config | Application/AppSet manifest revision and required params |
| Git sources | Repo, full commit, path |
| Chart | Source, version, and artifact identity/checksum per mechanism |
| Dependencies | Lockfile and selected package/base contents |
| Values | Revision, file order, inline/parameter overrides |
| Images | Repo, digest, relevant platforms |
| Renderer | Argo CD/Helm/Kustomize/plugins and options |
| Target context | Impactful API/capabilities; destination |
| Outcomes | Approved manifests, diffs, sync/runtime evidence |
| Availability | Retention, mirrors, and fetch permissions for rollback |

Do not put secret values in general records. If Secrets from external systems evolve on their own lifecycle, record references/versions or policies in an approved way and explicitly note what is not frozen.

### Retaining Artifacts Matters as Much as Pinning

A digest is a content address, not a backup copy. Artifacts can be garbage-collected or lose access permissions. An old Git commit may still exist while old charts/images have been deleted.

Retention/mirrors must match rollback and recovery windows. Verify re-downloadability from the target environment, not just from a developer laptop with a local cache.

Do not rely on Node caches as long-term artifact storage. When clusters replace Nodes or undergo disaster recovery, those caches may be gone.

## 14. Roll Back by Full Input Set, Not Just a Version Label

Suppose release B changed:

~~~text
chart 2.8.1 → 2.9.0
values commit V1 → V2
image digest I1 → I2
remote base B1 → B2
~~~

Rolling back only the chart to `2.8.1` while keeping V2/I2/B2 is not returning to release A.

A recovery plan must identify the complete prior known-good input set and its owning control sources. With GitOps, you typically update/revert desired config to the selected set and run a controlled sync. If an ApplicationSet/root manages the child, edit at the right source so automation does not re-apply the faulty release.

Also verify:

- Older artifacts still exist and are fetchable.
- Schema/database migrations are backward-compatible.
- Out-of-Git Secrets/configs have changed or stayed compatible.
- Admission webhooks/operators/CRDs have changed.
- Current toolchain renders the older release identically.
- Any in-flight operations/hooks are incomplete.

Pinning helps reconstruct configuration and artifacts. It does not automatically undo migrated data or side effects outside the cluster.

## 15. Drift Scenarios Despite Partial Pinning

| Symptom | Causes to examine |
|---|---|
| Git SHA unchanged, manifests changed | Remote bases, dependencies, randomness, plugin inputs, toolchain/capabilities |
| Manifest image tag unchanged, new Pods run different code | Mutable tag or external artifact fetch inside container |
| Chart version unchanged, output differs | Replaced package, different values/overrides, render environment |
| Values file pins SHA yet image differs | Chart ignores that key or higher-precedence parameter overrides it |
| Dev/prod share chart yet behave differently | Different values, image artifacts, data, secrets, or targets |
| Git rollback causes ImagePullBackOff | Old artifact deleted or registry credentials/route broken |
| Two renders have zero diff yet both failed | Empty output, unchecked pipeline errors |
| Identical Chart.lock yet different package | Lock metadata does not verify package bytes |
| Same index digest yet different imageID | Different platform or runtime reporting format |
| New diff after Argo CD upgrade | Toolchain/options or API capabilities affected rendering |

Do not use broad `ignoreDifferences` to mask changes before knowing their source. First identify which input is uncontrolled and whether the change is legitimate.

## 16. Controlled Pin Update Workflow

Pinning does not mean freezing updates indefinitely. A solid workflow can be:

1. Detect a new version/artifact from a trusted source.
2. Resolve to a specific identifier and verify the artifact.
3. Update pins/locks/values in a pull request.
4. Render and compare all affected leaves.
5. Evaluate permissions, resource deletions, and data impacts.
6. Test in an appropriate environment/canary.
7. Promote the exact verified artifact.
8. Record results and retain the previous set for rollback.

Image/chart update bots should create reviewable changes or operate under approved policies, rather than turning floating tags into silent out-of-Git deployments.

Document any exceptions that remain floating, along with owner, purpose, and expiration. Do not describe a release as fully reproducible when you know it depends on an unrecorded dynamic URL.

## 17. Lab Completion Criteria

Learners must demonstrate:

- Distinguishing chart version, appVersion, Git commit, and image digest.
- The lab chart rejects missing digests per its chart policy.
- Two successful renders with identical inputs yield identical output.
- Values are genuinely reflected in output images.
- `appVersion` does not automatically change the image in the lab template.
- Release B switches to the right selected artifact with a clear diff.
- Dependencies outside the root commit are inventoried.
- Lockfiles are not mistaken for checksums of every package archive.
- Artifacts remain retrievable.
- Rollback accounts for the full input set as well as data/runtime limits.

If deploying the lab, clean up resources/Applications per your chosen lifecycle policy in the right namespace, keeping credentials until cleanup finishes. Records containing secrets must be handled through protected channels.

## 18. Self-Check Questions

1. Why is a full Git commit insufficient if a Kustomize base still tracks `main`?
2. How do chart `version` and `appVersion` differ?
3. Why does `imagePullPolicy: Always` not make a tag immutable?
4. What does `Chart.lock.digest` prove in the referenced implementation?
5. How does an OCI artifact digest differ from a `.tgz` file checksum or a layer digest?
6. How do you verify `image.digest` in values was actually used by the chart?
7. Why can the same chart/values yield different output after upgrading the renderer?
8. With multiple sources, how many revisions must be recorded?
9. Why does digest pinning not replace artifact retention and registry permissions?
10. During rollback, what must be checked beyond Git and manifests?

## References

- [Argo CD Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/): manifest immutability and dependent sources.
- [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/): chart sources, values precedence, and randomness.
- [Argo CD OCI](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/): native OCI tags/digests and source format.
- [Argo CD Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/): independent revisions of charts/values and multiple sources.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/): tags, digests, pull policies, and multi-platform images.
- [Helm Charts](https://helm.sh/docs/topics/charts/), [dependency build](https://helm.sh/docs/helm/helm_dependency_build/), [dependency update](https://helm.sh/docs/helm/helm_dependency_update/): metadata and dependency workflows.
- [Helm v3.19.0 dependency manager](https://github.com/helm/helm/blob/v3.19.0/pkg/downloader/manager.go), [resolver HashReq](https://github.com/helm/helm/blob/v3.19.0/internal/resolver/resolver.go): reference for lock digest semantics in a specific release.