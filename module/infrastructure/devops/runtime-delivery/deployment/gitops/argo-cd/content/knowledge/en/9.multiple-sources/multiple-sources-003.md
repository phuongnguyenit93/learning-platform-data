# Combining an External Chart with Helm Values in a Separate Git Repository

An operations team may want to use a Helm chart published by another party unmodified while reviewing environment configuration in their own Git repository. Argo CD supports this setup with a single Application that has multiple sources: a Helm source providing the chart, and a Git source providing values files.

This lesson walks through declaring `sources`, linking `ref` with `$values`, preparing permissions for each source, and verifying the revision set that generates manifests. You will also distinguish a values-only source from a source that creates additional Kubernetes resources.

The example uses the `hello-world` chart from Helm examples and a separate values Git repository. The Git repository is illustrative data; replace it with a real practice source. The chart is used to observe the mechanism; before syncing, choose an image tag approved for your environment.

## 1. Separating chart ownership and environment configuration

The model has two inputs:

~~~mermaid
flowchart LR
    A["Helm repository: chart and version"] --> C["Helm render"]
    B["Separate Git: common + dev values"] --> C
    C --> D["Desired Kubernetes manifests"]
    D --> E["Argo CD compare and sync"]
~~~

The chart publishing team manages templates, defaults, and package versions. The consuming team manages values, chart version selection, and deployment destinations.

Practical benefits include:

- No need to fork/copy a chart just to change replicas or Service type.
- Values can be reviewed alongside environment policies in Git.
- Chart updates and configuration updates can be tested separately.
- Different authentication mechanisms can be used for the chart repository and the values Git repository.

In return, deployments depend on more sources. You must record both the chart version and the Git revision, along with permissions, trust, and connectivity of the rendering environment.

This remains a single Application deploying one set of related resources. Multi-source does not automatically give each source an independent lifecycle and is not a mechanism for arbitrarily grouping unrelated applications.

## 2. Checking Argo CD and CRD capabilities

Argo CD supports reading Helm values from a separate Git repository via multiple sources starting in version `v2.6`. The system needs a compatible server, CRDs, and tools; do not rely solely on the CLI version on a laptop. See [Argo CD Helm — Values Files](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#values-files).

Reference checks:

~~~powershell
argocd version
kubectl explain application.spec.sources --api-version=argoproj.io/v1alpha1
~~~

`kubectl explain` reads the installed CRD schema. If the cluster does not recognize `sources` or related fields, resolve installation compatibility before troubleshooting values paths.

In the Application, use `spec.sources` as an array of sources. When `sources` is declared, the singular `source` configuration is not used to add one more source. Avoid keeping a chart in `source` while placing only Git values in `sources` and expecting them to combine automatically.

## 3. Selecting an external chart and reading its values contract

This lesson uses:

~~~text
Repository: https://helm.github.io/examples
Chart: hello-world
Chart version: 0.1.0
~~~

The official repository documents using that endpoint, and its index publishes `hello-world 0.1.0`. See [Helm examples](https://github.com/helm/examples) and [chart index](https://github.com/helm/examples/blob/gh-pages/index.yaml).

The chart defines keys such as `replicaCount`, `image`, `fullnameOverride`, `service`, and `serviceAccount`. Read the values and templates of the package you choose; do not assume all charts share the same structure. Refer to [hello-world values](https://github.com/helm/examples/blob/main/charts/hello-world/values.yaml).

You can inspect the package with Helm:

~~~powershell
helm show chart hello-world --repo https://helm.github.io/examples --version 0.1.0
helm show values hello-world --repo https://helm.github.io/examples --version 0.1.0
~~~

These commands access the chart source from the machine running them. The repo-server needs corresponding network access when Argo CD renders.

Do not use `appVersion` to pick the chart version in the Application. The two fields have different meanings. The workload image is also a separate input; a fixed chart version does not guarantee an image meets current operational requirements.

## 4. Organizing the values Git repository

Recommended structure for the hands-on exercise:

~~~text
runtime-values/
├── helm/
│   └── hello-world/
│       └── common.yaml
├── environments/
│   ├── dev/
│   │   └── hello-world.yaml
│   └── prod/
│       └── hello-world.yaml
└── applications/
    └── hello-multi-dev.yaml
~~~

`helm/hello-world/common.yaml`:

~~~yaml
replicaCount: 1

fullnameOverride: multi-source-demo

image:
  repository: nginx
  tag: REPLACE_WITH_APPROVED_NGINX_TAG
  pullPolicy: IfNotPresent

serviceAccount:
  create: false

service:
  type: ClusterIP
  port: 80
~~~

`environments/dev/hello-world.yaml`:

~~~yaml
replicaCount: 2

service:
  port: 8080
~~~

`environments/prod/hello-world.yaml` may target another destination and is not read by the dev Application in this lesson. Directory names do not make Argo CD automatically pick an environment; only explicitly referenced files become inputs.

Replace the image tag placeholder with a verified value before syncing. Output can render cleanly even if the image string cannot be pulled, because Helm does not verify image registries on behalf of the Kubernetes runtime.

`serviceAccount.create: false` keeps the lab using the namespace's default ServiceAccount rather than creating an extra ServiceAccount from the chart. If a workload requires a dedicated identity, its configuration and permissions must be designed accordingly.

Values files are purely data for the chart. They do not need Kubernetes resource fields such as `apiVersion`, `kind`, and `metadata`.

## 5. Declaring the Application with two sources

`applications/hello-multi-dev.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: hello-multi-dev
  namespace: argocd
spec:
  project: multi-source-lab

  sources:
    - repoURL: https://helm.github.io/examples
      chart: hello-world
      targetRevision: "0.1.0"
      helm:
        releaseName: hello-multi-dev
        skipTests: true
        valueFiles:
          - $values/helm/hello-world/common.yaml
          - $values/environments/dev/hello-world.yaml

    - repoURL: https://git.example.com/labs/runtime-values.git
      targetRevision: main
      ref: values

  destination:
    server: https://kubernetes.default.svc
    namespace: hello-multi-dev
~~~

Replace the Git URL with the repository containing the files you created. The target namespace must already exist or be managed via a separate mechanism. This manifest does not enable auto-sync yet.

The two sources have different roles:

| Source | Role | Meaning of targetRevision |
| --- | --- | --- |
| Helm repository | Fetch the `hello-world` package to render | Chart version `0.1.0` |
| Git repository with `ref: values` | Supply values file contents | Git branch `main` in this example |

`skipTests: true` excludes Helm test manifests from the output per the supported option in the running version. It does not turn rendering output into proof that the application has been fully tested.

Helm is used to generate manifests; Argo CD manages the Application and resource lifecycle. Setting `releaseName` does not create an independent Helm release history to manage via `helm upgrade`.

## 6. Understanding ref and $values accurately

`ref: values` assigns a reference name to the Git source. That name creates the `$values` path variable for the Helm source to select files.

Example:

~~~text
$values/helm/hello-world/common.yaml
    │
    └── root of the repository with ref: values
~~~

The path is resolved from **the root of the Git repository referenced by `ref`**. It is not resolved from:

- The directory containing the Application YAML.
- The unpacked chart root.
- A user's environment directory name.
- An imaginary `path` field on the Helm source.

The ref variable may only appear at the beginning of a values file path. For example, `helm/$values/common.yaml` is not an equivalent syntax.

The name `values` is an example choice, not a mandatory name. If you change the Git source to `ref: config`, paths must correspondingly change to `$config/...`.

Ref rules, root path resolution, and using Git as a values source are documented in [Helm value files from external Git repository](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

`$values` in the Application is Argo CD syntax. There is no need to create an environment variable named `VALUES` on the repo-server. If using a shell or templating system to generate manifests, ensure the `$values` string is preserved intact for Argo CD to process.

## 7. Do not set path when a source only supplies values

The Git source in the example has no `path`:

~~~yaml
- repoURL: https://git.example.com/labs/runtime-values.git
  targetRevision: main
  ref: values
~~~

Its purpose is solely to provide values files. If you add `path` to this source, Argo CD will also attempt to generate Kubernetes manifests from the selected directory.

Example:

~~~yaml
- repoURL: https://git.example.com/labs/runtime-values.git
  targetRevision: main
  ref: values
  path: environments/dev
~~~

This is not a way to change the root of `$values`. It requests an additional resource generation pass on `environments/dev`. Ordinary values files in that directory might not be valid Kubernetes resources or could cause unintended behavior.

If a Git source genuinely needs to provide both values and resources such as a dedicated ConfigMap, clearly specify the manifests directory and inspect the output of that additional role.

A source with `ref` cannot simultaneously declare `chart` to use another Helm chart as a values file store. This lesson's case is sourcing values from Git.

## 8. Checking valueFiles order and other overrides

In the sample Application:

~~~yaml
valueFiles:
  - $values/helm/hello-world/common.yaml
  - $values/environments/dev/hello-world.yaml
~~~

The dev file comes later, so it wins for overlapping keys. Prediction:

| Key | Value for render | Deciding source |
| --- | --- | --- |
| `replicaCount` | `2` | dev file |
| `fullnameOverride` | `multi-source-demo` | common file |
| `service.type` | `ClusterIP` | common file |
| `service.port` | `8080` | dev file |
| `image.tag` | Value replacing placeholder | common file |
| `serviceAccount.create` | `false` | common file |

The `service` map retains `type` from common and takes `port` from dev. Do not treat the dev file as replacing the entire common values structure.

The general precedence order also includes inline layers and parameters:

~~~text
chart values.yaml
    < valueFiles
    < values
    < valuesObject
    < parameters
~~~

When `valuesObject` is present, the string `values` field is ignored. Higher-precedence parameters can still shadow changes in Git files. See [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

The order of sources in `sources` does not substitute for `valueFiles` order. The Git values entry appearing after the Helm source does not mean it is a Kubernetes manifest merged field-by-field into the Deployment.

When a value does not change as expected, check `helm.parameters`, `helm.valuesObject`, and any override sources managing the Application before continuing to edit the environment file.

## 9. Allowing the right sources and destinations in AppProject

Example project for the lab:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: multi-source-lab
  namespace: argocd
spec:
  description: Practice external chart and values in separate Git
  sourceRepos:
    - https://helm.github.io/examples
    - https://git.example.com/labs/runtime-values.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: hello-multi-dev
~~~

The project must permit the sources declared by the Application, including values-only sources. If the Git URL changes, update the list accordingly.

The manifest above focuses on sources and destinations; add resource kind policies, roles, and environment restrictions as required by governance. Do not use it as a complete policy for all workloads.

AppProject permitting a URL does not automatically provide credentials to read that URL. Likewise, valid credentials do not expand the project's destination list or Argo CD's Kubernetes permissions. Project roles are described in [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

A private chart source and a private values Git repository may require different identities. These are explicitly declared Application sources and can have per-repository credentials configured—unlike assuming a tool inside a build downloads arbitrary dependencies using its own Secret.

## 10. Configuring a private values Git repository

For HTTPS username/token, a Secret can have the structure:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: runtime-values-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/labs/runtime-values.git
  username: values-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

The Secret resides in the Argo CD control plane namespace, assumed to be `argocd`. Real credentials should be managed through an appropriate secrets mechanism; do not commit plaintext tokens to Git.

In the public chart example, there is no need to add username/password for the chart source. If the chart moves to a private repository, configure a Helm repository with appropriate credentials for that URL; do not place Git tokens inside `valueFiles` or URLs.

Repository definitions and authentication details are documented in [Declarative Setup — Repositories](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#repositories).

Beyond auth, verify:

- CA certificates or SSH known hosts for the Git provider.
- Connectivity from repo-server to the Git host, Helm repository, and package download host.
- Token expiration and read scopes.
- Whether the actual URL matches the repository configuration or credential template.

A Helm index may point to packages hosted on another domain. The repo-server must be able to download the package, not merely reach the index page. Do not enable sending credentials to every domain as a blanket fix without understanding the download source.

## 11. Recording both revisions to reproduce deployments

In the example, the chart is pinned to version `0.1.0`, while Git values track `main`. A new commit on Git values can change desired manifests even though the chart version has not changed.

To lock the input set for an environment, you can update the values source:

~~~yaml
- repoURL: https://git.example.com/labs/runtime-values.git
  targetRevision: REPLACE_WITH_VERIFIED_FULL_COMMIT_SHA
  ref: values
~~~

This is a placeholder template and must be replaced with a real commit. The chart source still records its chart version separately.

A deployment record should capture:

~~~text
Chart repository:
Chart name/version:
Chart package identity, if tracked:
Values Git repository:
Resolved values commit:
Ordered valueFiles:
Inline values/parameters:
Release name:
Target cluster/namespace:
~~~

The two sources are not committed atomically as one Git commit. If a new release requires both a new chart and new values, update both references in a reviewed Application configuration, then test that combination.

Locking chart version and values commit reproduces inputs, but does not lock every external factor. Mutable image tags, remotely fetched chart dependencies, or replaced packages still require separate management policies.

When rolling back, re-identify both the chart reference and the values commit along with any related overrides. Rolling back only the chart version while keeping incompatible values can cause rendering to fail.

## 12. Verifying locally with Helm

After checking out the values repository at the target revision, you can render locally:

~~~powershell
helm template hello-multi-dev hello-world --repo https://helm.github.io/examples --version 0.1.0 --namespace hello-multi-dev --skip-tests -f ./runtime-values/helm/hello-world/common.yaml -f ./runtime-values/environments/dev/hello-world.yaml
~~~

The two `-f` paths above are local files after you prepare the checkout. Do not pass the literal string `$values/...` to the Helm CLI expecting Helm to query Argo CD's repository; that syntax is resolved by Argo CD before invoking Helm.

For a meaningful comparison, use the exact same:

- Chart package/version and dependencies.
- Git values revision, file contents, and file order.
- Release name, namespace, and render parameters.
- Helm version and API capabilities context if the chart branches on capabilities.

Local output helps confirm the Deployment uses two replicas and the Service uses port `8080` in this lesson. See the [chart's Deployment template](https://github.com/helm/examples/blob/main/charts/hello-world/templates/deployment.yaml) to understand how values are used.

Rendering does not install a release and does not confirm the image can be pulled or that Pods will serve traffic. Argo CD still needs to verify permissions, apply resources, and monitor workloads in subsequent steps.

Do not use `helm upgrade` to validate against the same resources managed by an Argo CD Application. Reading desired manifests and diffs is the proper step before syncing.

## 13. Creating the Application from a full manifest

Once the Application file and both sources are ready:

~~~powershell
argocd app create hello-multi-dev --file ./applications/hello-multi-dev.yaml
~~~

Creating an Application modifies Argo CD configuration; perform it only within the prepared lab scope. For Applications managed by Git, an ApplicationSet, or a parent Application, update the true owning source rather than creating a competing object.

Multi-source should be represented by a full manifest. Single-source flags like `--repo` and `--path` do not fully describe the two sources in this lesson. See [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/) and the multiple-sources guide.

Continue observing:

~~~powershell
argocd app get hello-multi-dev
argocd app manifests hello-multi-dev
argocd app diff hello-multi-dev
~~~

Verify the real manifests before syncing:

- The desired Deployment has `2` replicas.
- Generated names match `fullnameOverride`.
- The image placeholder has been replaced as intended.
- The Service uses port `8080`, with a `targetPort` matching the container.
- No unexpected resources appear from accidentally adding `path` to the values source.
- No unintended warnings about multiple sources producing the same identity.

`argocd app manifests` shows the rendered manifests, not a merged values table or a copy of live state. See [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

## 14. Understanding values-only sources and duplicate resources correctly

Distinguish two cases:

**Git supplying values only.** The source has `ref` and no `path`, and files are referenced via `$values/...`. It does not create a ConfigMap corresponding to the values file.

**Git also creating resources.** The source has a `path` pointing to a manifests directory. Argo CD generates resources from this source and combines them with resources from the chart.

If two sources create the same group, kind, namespace, and name, the resource from the later source is selected and Argo CD reports `RepeatedResourceWarning`. This is resource selection during source combination, unlike merging values for Helm. Do not expect Argo CD to automatically perform a strategic merge on two identically named Deployments.

For instance, using a supplementary Git source to provide a Deployment with the chart's name to override the entire resource must be deliberately designed and reviewed. When you only need to change replicas or images already supported by the chart, values usually express intent more clearly.

A single Application sync evaluates the combined resource set. A values-only source is not a separate sync step that runs prior to the Helm source.

## 15. Troubleshooting errors by source and stage

| Observation | Possibility to check | Remediation |
| --- | --- | --- |
| `sources` or `ref` not recognized | Incompatible CRD/server | Check installed version and schema |
| Values file not found | Wrong ref, wrong path, or file missing at revision | Resolve from Git source root; verify exact commit |
| Edited Git `path` but file still missing | Confused resource `path` with ref root | Fix `$values/...` path from repository root |
| Unable to resolve `$values` | Missing `ref: values` or mismatched name | Match alias and ensure variable is at start of path |
| Chart loads, Git values reports auth error | Incorrect Git credentials | Check separate Git source and read permissions |
| Git values readable, chart fails to download | Repo/package URL, version, or chart auth | Check Helm source index and package download |
| Project rejects a source | URL missing from `sourceRepos` | Update allowed source policy appropriately |
| Values file changed but desired unchanged | Higher override or chart does not use key | Check `parameters`, `valuesObject`, and templates |
| Desired correct but live remains old | Not synced yet or operation failed | Check diff, operation, and apply permissions |
| Values file treated as resource | Values source has unintended `path` | Remove `path` if source only supplies values |
| `RepeatedResourceWarning` present | Multiple sources emit same resource identity | Verify order and intent; do not assume values merge |
| Pod `ImagePullBackOff` | Image reference or image pull permissions | Investigate workload; do not blindly edit Git credentials |

A missing values file can be ignored if `ignoreMissingValueFiles` is enabled. For the required dev file in this lesson, letting a missing file fail rendering helps catch errors. Enable ignoring only when an optional override is intentionally designed.

If a hard refresh is needed to re-read sources, check the auto-sync policy first. An Application deploying automatically may trigger a sync when the new comparison detects a diff. This lesson uses a manifest with auto-sync disabled for previewing.

Do not paste credentials or values containing secrets into bug reports. Rendered manifests, messages, and values files must be handled according to appropriate sharing boundaries.

## 16. Hands-on exercise and completion check

Perform on your lab repository and namespace:

1. Inspect metadata and values of the chosen chart, confirming the version.
2. Create common and dev files in Git values, replacing the image placeholder.
3. Configure the project, Git credentials if needed, and target namespace.
4. Create the two-source Application as shown, without enabling auto-sync.
5. Check desired manifests against the prediction table.
6. Change replicas solely in the dev file, commit, and observe changes while the Git source tracks a branch.
7. Pin the values source to a verified commit and record the chart/version/commit set.
8. Sync only after the diff matches scope and the image is appropriate.

Run a controlled error test: mistype the `ref` name or a path segment for values on a lab branch, read the error message, and then restore it. There is no need to alter permissions on a real repository to verify the mechanism.

You should be able to explain:

- Why an external chart and separate values need two sources.
- What `targetRevision` means on each source.
- Where `$values` points and why it is not an environment variable.
- When `path` should be omitted on a Git source.
- Why the two sources can use different credentials.
- How `valueFiles` order differs from `sources` order.
- Which references must be preserved for a verified rollback.

Handover report template:

~~~text
Application:
Argo CD server/CRD compatibility:
Chart repository/name/version:
Values repository/ref alias:
Resolved values commit:
Ordered valueFiles:
Effective overrides:
Project and destination:
Credential owners:
Expected rendered resources:
Validation result:
~~~

The exercise is complete when you can reproduce manifests from the chosen chart and exact values commit, explain every input file, and pinpoint the exact source to modify when an environment configuration changes.