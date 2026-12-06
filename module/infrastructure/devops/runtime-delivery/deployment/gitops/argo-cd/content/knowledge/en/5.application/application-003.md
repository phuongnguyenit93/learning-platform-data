# Configuring Source with repoURL, path, chart, and targetRevision

The `spec.source` section tells Argo CD where to pull configuration from, which version to select, and which part of the content to read to generate desired manifests. The four fields `repoURL`, `path`, `chart`, and `targetRevision` must be understood together with the source type. A value that is valid for a Git source can be wrong when used for a Helm repository.

This lesson guides you through reading and writing sources for plain manifests, Kustomize, charts in Git, and charts from Helm repositories. The final sections introduce differences with OCI and hands-on source selection with a ConfigMap before syncing.

Internal URLs are illustrative data. Replace them with real repositories, registries, and revisions accessible to your Argo CD environment.

## 1. Source Is the Input Address for Desired State

Selecting a source can be broken down into four questions:

~~~mermaid
flowchart LR
    A["repoURL: where to fetch content?"] --> B["targetRevision: which version to select?"]
    B --> C["path or chart: which part to select?"]
    C --> D["Reader/renderer: directory, Helm, Kustomize"]
    D --> E["Desired Kubernetes manifests"]
    E --> F["Compare against live cluster"]
~~~

Source does not point to application source code by default. It must provide manifests or inputs that generate manifests. A repository containing application source code without suitable deployment configuration will not automatically be built into container images by Argo CD.

For example, the code repository `orders-api.git` and deployment repository `runtime-config.git` may be separate. CI builds images from code; the Application reads configuration describing the image along with the resources to run.

`source` also does not decide where resources are deployed. Destination information belongs in `spec.destination`. Project permissions and policies are separate layers.

## 2. Role of the Four Fields

| Field | Question | Key notes |
| --- | --- | --- |
| `repoURL` | Which source provides the content? | URL and source type must match the fetching mechanism |
| `targetRevision` | Which version of that source to select? | Can be a Git ref, chart version, or OCI tag/digest |
| `path` | Which directory inside the content to select? | Typically used with Git; direct OCI uses path after unpacking |
| `chart` | Which chart to select from a Helm repository? | Not used to reference a chart stored inside Git |

Basic field usage is covered in [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

For example, the same string `1.4.2`:

- In a Git source, it may be a tag name or Git ref.
- In a Helm repository source, it is the chart version.
- In a direct OCI source, it may be an artifact tag.

Do not interpret `targetRevision` by looking at its value alone. Read `repoURL`, `chart`, and the accompanying source mechanism together.

## 3. Git Source Containing Plain Manifests

Suppose the repository looks like:

~~~text
runtime-config/
├── apps/
│   └── orders/
│       ├── dev/
│       │   ├── deployment.yaml
│       │   └── service.yaml
│       └── prod/
│           ├── deployment.yaml
│           └── service.yaml
└── applications/
    └── orders-dev.yaml
~~~

Sample Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: apps/orders/dev
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

The source selects the contents of branch `main` at directory `apps/orders/dev`. `path` is relative to the root of the repository checked out at that revision, not relative to where the Application file sits on your personal machine.

Do not set `path: apps/orders/dev/deployment.yaml` to pick a single file. Git sources use a path to an input directory. To restrict files for a directory source, use appropriate include/exclude settings or reorganize directories.

The example has auto-sync disabled. Target namespace, project, and repository access permissions must be prepared separately before syncing.

## 4. `repoURL` Must Be an Appropriate Fetch URL

For Git, use the repository's clone URL, such as:

~~~text
https://git.example.com/teams/orders/runtime-config.git
ssh://git@git.example.com/teams/orders/runtime-config.git
~~~

Do not use a browser URL for viewing a folder:

~~~text
https://git.example.com/teams/orders/runtime-config/-/tree/main/apps/orders/dev
~~~

Browser URLs mix repository, ref, and directory into a single web UI address. In an Application, split them into `repoURL`, `targetRevision`, and `path`.

`repoURL` is not a local directory on a user's machine, a credential Secret name, or a Kubernetes API address. Repo-server must be able to reach the URL using the Argo CD environment's network and identity.

Some Git hosts require the `.git` suffix and do not accept web-style redirects the way a browser does. Check the provider's canonical URL. Credential and trust configuration are described in [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Never put tokens or passwords directly in the URL. URLs can appear in Git, the UI, and error messages. Use repository Secrets or a managed credential mechanism.

## 5. `path` Selects the Right Configuration Scope

Too broad a path can pull unintended resources into an Application. Too narrow a path or the wrong revision may lack required inputs.

Choices:

| Path | Meaning in the example | What to evaluate |
| --- | --- | --- |
| `apps/orders/dev` | Dev manifest set | Intended scope of the dev Application |
| `apps/orders` | Parent folder with both dev and prod | Does not automatically infer choosing dev |
| `.` | Repository root | May contain non-manifest files or multiple applications |
| `applications` | Application objects | Can form a different Application management pattern, not direct orders workloads |

Directory sources read files in the selected directory by default and do not automatically recurse into subdirectories. `directory.recurse` can be enabled, but only when all included files belong to the intended scope. See [Directory source](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

For example, enabling recurse on `apps/orders` could read both dev and prod. That is not how to deploy a single environment and can cause duplicate resource identities.

Git paths are case-sensitive according to repository contents and the rendering environment. A path that appears to work on a Windows filesystem is not guaranteed to exist with the same casing in repo-server's checkout.

Changing `path` after an Application already manages resources changes the desired source. Old resources absent from the new output may become candidates for pruning. Review the diff before syncing rather than treating a path change like UI navigation.

## 6. Git `targetRevision`: Branch, Tag, and Commit

For a Git source:

~~~yaml
targetRevision: main
~~~

Argo CD follows the head of that branch. New commits on the branch can change desired manifests.

You can select a tag:

~~~yaml
targetRevision: v1.4.2
~~~

Or pin a specific commit:

~~~yaml
targetRevision: REPLACE_WITH_VERIFIED_FULL_COMMIT_SHA
~~~

The commit example contains a placeholder that must be replaced with an actual SHA. A full commit specifies content more clearly than a branch; source fetchability and retention must still be ensured.

| Choice | When source changes | What to record |
| --- | --- | --- |
| Branch | Branch head advances to a new commit | The resolved and deployed commit |
| Tag | Can change if provider allows moving tags | Actual commit and tag retention policy |
| Commit SHA | Ref selects specific content | Repository, SHA, and external inputs outside the commit |
| Supported Git version range | Can pick a newer matching tag | Actual tag/commit selected |

Revision tracking and pinning are presented in [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Do not use `latest` expecting it to always carry special semantics in Git. If the repository lacks a matching ref, resolution will fail. When a branch and tag share the same name, avoid ambiguous configuration with explicit references matching policy.

Pinning a Git commit does not lock everything. Parameter overrides, remote bases, mutable image tags, or different rendering tooling can affect output. Deployment records should also note non-Git inputs when present.

## 7. Charts in Git: Still Use `path` and Git Revision

Repository containing a chart:

~~~text
runtime-config/
└── charts/
    └── orders/
        ├── Chart.yaml
        ├── values.yaml
        ├── values-dev.yaml
        └── templates/
            └── deployment.yaml
~~~

Source:

~~~yaml
source:
  repoURL: https://git.example.com/teams/orders/runtime-config.git
  targetRevision: main
  path: charts/orders
  helm:
    releaseName: orders
    valueFiles:
      - values-dev.yaml
~~~

This is a chart fetched from Git:

- `repoURL` points to the Git repository.
- `path` points to the directory containing `Chart.yaml`.
- `targetRevision` selects the Git ref.
- Do not set `chart: orders`.

The `version` field in `Chart.yaml` is chart metadata; it does not replace the Git revision the Application tracks. If templates are modified while keeping the chart version the same, a Git commit can still produce new desired state.

`helm` configures render parameters. For example, the values file in the source above is selected from the chart directory. Do not treat `valueFiles` as a list of standalone Kubernetes manifests to apply directly.

Argo CD uses Helm to render the chart and then manages resources through the Application lifecycle. It does not turn this configuration into an independent `helm install` pipeline.

## 8. Charts from a Helm Repository: Use `chart` and Chart Version

For a chart packaged in a Helm repository, the source configuration differs:

~~~yaml
source:
  repoURL: https://charts.example.com/platform
  chart: orders
  targetRevision: "1.4.2"
  helm:
    releaseName: orders
    valuesObject:
      replicaCount: 2
~~~

`https://charts.example.com/platform` is an illustrative endpoint; replace it with a real Helm repository hosting that chart and version.

Here:

- `repoURL` selects the chart distribution repository.
- `chart` selects the chart name.
- `targetRevision` selects the package version.
- Do not use `path` to locate a chart directory as in a Git source.

Do not replace `repoURL` with the GitHub web URL of the chart's source code if the Application uses the Helm repository type. Nor should you put a `values.yaml` file URL into `repoURL` expecting Argo CD to infer the chart.

Check the metadata and values of the selected version before adding overrides. Keys like `replicaCount` only matter if the actual chart uses them. See [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Chart version, `appVersion`, and container image version are three distinct values. `targetRevision: "1.4.2"` does not automatically require container image tag `1.4.2`.

If using a version range, the appearance of a newer matching version can change desired state. Choose an explicit release policy, especially before enabling auto-sync.

## 9. Kustomize: `path` Must Point to the Build Target

Example:

~~~text
apps/orders/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
~~~

Dev source:

~~~yaml
source:
  repoURL: https://git.example.com/teams/orders/runtime-config.git
  targetRevision: main
  path: apps/orders/overlays/dev
~~~

`path` selects the Kustomization of the dev overlay. It does not need to list every base file. Kustomize reads the resources, patches, and components referenced by this build target.

If the Application points to `base`, it builds `base`. There is no mechanism that looks at the Application name `orders-dev` and automatically finds the dev overlay for you.

The tool can be detected from directory contents. If the Application includes Kustomize overrides, account for those values when comparing local builds with desired manifests.

Changing `path` from dev to prod in the same Application can change declared namespaces, images, and resource identities. That must be reviewed as a deployment change, even if the Application's destination has not changed yet.

## 10. Understanding Tool Detection and Explicit Tool Configuration

When a tool is explicitly configured in `source`, Argo CD uses that tool through the supported mechanism. Otherwise, it can detect Helm from `Chart.yaml`, Kustomize from the corresponding Kustomization file, or fall back to directory when no other tool markers are present. See [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

Plain directory example:

~~~yaml
source:
  repoURL: https://git.example.com/teams/orders/runtime-config.git
  targetRevision: main
  path: manifests/dev
  directory:
    recurse: false
~~~

Do not force `directory` onto a directory that actually contains Helm templates needing rendering. Unrendered template strings do not become valid Kubernetes YAML just because the file extension is `.yaml`.

Likewise, do not enable multiple different tool sections in `source` expecting Argo CD to chain them sequentially in YAML order. If a custom rendering pipeline is needed, that design must be explicitly declared and tested separately.

Keep each source target single-purpose: a manifest directory, a Kustomize build target, or a chart root. Mixing `Chart.yaml`, `kustomization.yaml`, and non-resource data YAML in the same directory makes detection and review confusing.

## 11. Quick Comparison of Source Types

| Source type | `repoURL` | `path` | `chart` | `targetRevision` |
| --- | --- | --- | --- | --- |
| Git, plain manifests | Git clone URL | Manifests directory | Omit | Git ref/commit |
| Git, Kustomize | Git clone URL | Kustomization directory | Omit | Git ref/commit |
| Git, Helm chart | Git clone URL | `Chart.yaml` directory | Omit | Git ref/commit |
| Helm repository | Repository endpoint | Omit in this pattern | Chart name | Chart version/range |
| Helm chart via OCI (Helm source) | Registry and repository path per Helm config | Omit in chart pattern | Chart name | Chart version |
| Direct OCI | URL starting with `oci://` to artifact | Directory after unpacking | Omit | Artifact tag/digest |

The table describes each configuration pattern; do not arbitrarily mix cells from different source rows.

For Helm OCI via the Helm interface, the Application URL typically omits the `oci://` prefix, while repository credentials use `type: helm` with OCI enabled in the corresponding configuration. Example:

~~~yaml
source:
  repoURL: registry.example.com/charts
  chart: orders
  targetRevision: "1.4.2"
~~~

For direct OCI sources on Argo CD versions that support them:

~~~yaml
source:
  repoURL: oci://registry.example.com/bundles/orders-runtime
  targetRevision: "2026.11.30"
  path: .
~~~

`path` in this form selects content after unpacking, not a Git directory. The artifact must satisfy the OCI source format and limits. Do not treat an arbitrary runnable application container image as if it were a manifest bundle. See [Argo CD OCI](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Helm OCI support and direct OCI source support are two capabilities that must be checked against your specific version. When writing runbooks, state clearly which source path is being used.

## 12. Access Rights, Project, and Destination Are Not in the URL

A syntactically valid source still requires these conditions:

1. Repo-server has network reachability to the source.
2. Appropriate TLS trust or SSH host key verification.
3. Credentials with read access to the required content.
4. The project allows both the source and corresponding destination.
5. The source at the selected revision has valid renderable content.

A successful repository connection does not prove the path and revision are correct. A project allowing a URL does not create Git credentials.

Private sources should use a read-only identity scoped strictly to what is needed. CI may use a different push identity from repo-server. Never grant write access to a repository just because an Application needs to read manifests.

If the source has dependencies such as Git submodules, remote bases, or chart dependencies, check permissions and network connectivity across the entire fetch chain. A valid primary URL does not unlock every dependency.

Destination governs the target cluster and namespace. Do not edit `repoURL` to fix a Kubernetes permission error when manifests were already generated correctly. Classify errors by fetch, resolve, render, or apply stage.

## 13. Multiple Sources Use a Different Structure from Single Source

If you need an external chart and values in a separate Git repo, use `spec.sources` with corresponding refs. Do not add a second source inside a single `spec.source` object.

General form:

~~~yaml
spec:
  sources:
    - repoURL: https://charts.example.com/platform
      chart: orders
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $values/environments/dev/orders.yaml

    - repoURL: https://git.example.com/platform/runtime-values.git
      targetRevision: main
      ref: values
~~~

Example endpoints and chart names are illustrative. `$values` points to the root of the repository with `ref: values`, not a shell environment variable.

When `sources` is declared, Argo CD ignores singular `source`. A Git source providing only values does not need `path` to generate extra manifests. Rules are described in [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

The main lab exercise continues using a single source to make observing the four fields straightforward. When moving to multiple sources, each source has its own revision and the complete set of inputs must be recorded.

## 14. Hands-On Practice: Selecting the Right Path and Revision

Prepare a lab repository:

~~~text
source-lab/
├── manifests/
│   ├── dev/
│   │   └── configmap.yaml
│   └── prod/
│       └── configmap.yaml
└── applications/
    └── source-lab-dev.yaml
~~~

`manifests/dev/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: source-selection
data:
  ENVIRONMENT: dev
  RELEASE_MARKER: version-1
~~~

`manifests/prod/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: source-selection
data:
  ENVIRONMENT: prod
  RELEASE_MARKER: version-1
~~~

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-lab-dev
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/source-lab.git
    targetRevision: main
    path: manifests/dev
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: source-lab-dev
~~~

Replace the URL, and prepare the namespace, project, and source read permissions. The Application does not have auto-sync enabled. Because the two environment files sit in separate directories, only `manifests/dev` is selected by this source.

After creating the Application in the lab:

~~~powershell
argocd app get source-lab-dev --refresh
argocd app manifests source-lab-dev
argocd app diff source-lab-dev
~~~

Verify that the desired ConfigMap has `ENVIRONMENT: dev`. You do not need to sync yet to confirm the source selected the right content.

On a test branch, change `path` to `manifests/prod` and observe desired manifests before applying. Restore the dev source once you understand the effect; do not accidentally sync prod configuration into the dev namespace.

## 15. Testing Branch Tracking and Commit Pinning

At initial commit A, dev has `RELEASE_MARKER: version-1`. Create commit B changing dev to `version-2`.

With `targetRevision: main` and the branch pointing to B, refresh and inspect desired manifests. Record the resolved commit, not just the word `main`.

Next, update the Application in the management source to the real commit A:

~~~yaml
targetRevision: REPLACE_WITH_VERIFIED_COMMIT_A
~~~

Refresh and observe the desired marker return to `version-1`. This demonstrates which content the source selects; it does not mean the live ConfigMap reverted if you have not synced yet.

Questions to answer:

- Why does changing a file on `main` not affect an Application pinned to A?
- Why does a hard refresh not change A back to B in `spec`?
- Why can the desired marker and live marker differ?
- When can a sync delete a resource that is no longer in a new path?

Do not add parameter overrides or remote dependencies to this test, so the results stay focused on `path` and `revision`.

If the Application is managed by an ApplicationSet or parent Application, edit `targetRevision` at its generating source. Direct edits may be overwritten and make observations confusing.

## 16. Investigating Source Errors by Stage

| Observation | Layer to check | How to handle |
| --- | --- | --- |
| Repository unreachable | URL, network, auth, trust | Check clone URL and repo-server identity |
| Repository readable but revision fails | Nonexistent ref/version | Check the right source and `targetRevision` meaning |
| App path does not exist | Wrong path or different layout at revision | Inspect directory at the exact commit |
| Chart not found | Wrong chart or Helm repository | Cross-check index/package and chart version |
| Helm chart in Git fails to render properly | Confusing `chart` with `path` or forced tool | Omit `chart` in Git source, check chart root |
| Values file read as a resource | Directory source points too broadly | Pick the right tool and file scope |
| Desired missing resources in subdirectories | Directory not recursing or wrong path | Evaluate directory layout before enabling `recurse` |
| Desired is right but sync is rejected | Project/Kubernetes permissions or validation | Read apply error instead of continuing to edit source |
| Desired unchanged despite new commit on `main` | Pinned revision, different repo/path, or cache check needed | Verify real source and resolved commit |
| Live unchanged after refresh | Not synced or policy does not request sync | Inspect operation and diff |
| Pod image pull failure | Runtime/image credentials | Investigate workload, do not confuse with Git auth |

A source error can leave comparison without reliable fresh data. Do not interpret the UI still showing an older revision as proof that the current source was read successfully.

Do not modify multiple fields at once before understanding the error. Keeping `repoURL` valid, then checking `revision`, then `path`/`chart` and renderer helps isolate the failing step.

## 17. Handover Checklist for a Source Configuration

Before syncing, verify:

- The URL points to the right source type and contains no secrets.
- `path` or `chart` is selected according to the source mechanism.
- `revision` has the right meaning and has been verified to exist.
- Render tool and parameters match the content.
- Desired manifests contain the expected resources and namespaces.
- Source access, project permissions, and deployment permissions are ready.
- Auto-sync policy and pruning impact are understood when changing sources.
- References are clear enough to reproduce or roll back to a known configuration.

Recording template:

~~~text
Application:
Source kind:
Repository/registry URL:
Requested revision:
Resolved commit/version/digest:
Path or chart:
Render tool and relevant options:
Dependency references:
Destination:
Credential owner:
Expected resource summary:
Validation result:
~~~

You have completed this lesson when, upon reading a source, you can explain what content will be fetched, which version is selected, which directory or chart will be rendered, and how to verify desired manifests before deploying.
