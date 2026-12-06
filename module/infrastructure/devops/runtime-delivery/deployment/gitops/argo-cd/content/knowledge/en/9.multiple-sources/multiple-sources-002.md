# Declaring sources and Distinguishing Them from the source Field

## Lesson Objectives

After this lesson, you will be able to convert a single-source declaration to a list of sources, read the role and revision of each source, and inspect the combined manifest set. You will also distinguish resource-generating sources from sources that only provide Helm values and identify resources declared in duplicate.

This lesson belongs to the **Multiple Sources** chapter of the `DEVOPS_ARGO_CD` module. Multiple sources serve to combine related inputs to form a single Application; they do not automatically create multiple Applications or separate destinations.

## 1. source is an object; sources is a list of objects

Single-source form:

```yaml
spec:
  source:
    repoURL: https://git.example.com/platform/catalog.git
    targetRevision: main
    path: manifests
```

Source-list form:

```yaml
spec:
  sources:
    - repoURL: https://git.example.com/platform/catalog.git
      targetRevision: main
      path: manifests
    - repoURL: https://git.example.com/platform/catalog-settings.git
      targetRevision: main
      path: environments/lab
```

The `-` creates an element in the YAML list. `repoURL`, `targetRevision`, `path`, and tool configurations live inside their respective element.

When an Application uses `sources`, Argo CD ignores the singular `source` field. Do not treat `source` as an implicit additional source preceding the list. To keep configurations easy to review, keep only the active form rather than declaring both and relying on one part being ignored. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

The URLs in this lesson are illustrative. Replace them with real sources that have appropriate content and access permissions before practicing.

## 2. Shared fields still belong to the Application

| Field | Scope |
| --- | --- |
| metadata.name | Name of one Application |
| spec.project | Project of the Application |
| spec.sources | List of source inputs |
| spec.destination | Shared destination of the Application |
| spec.syncPolicy | Sync policy of the Application |
| Each element in sources | URL/revision/path/tool settings for that source |

Do not put a `destination` under each source expecting one Application to distribute simultaneously to multiple clusters. Generated resources still need to be checked for specific namespaces, but a source does not become a child Application with its own policy. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

If the actual goal is multiple applications with separate lifecycles, permissions, or targets, evaluate the appropriate Application or ApplicationSet structure. Do not use a long list of sources to mask distinct operational boundaries.

## 3. Argo CD renders each source and then combines manifests

```mermaid
flowchart TD
    S1[Source 1: core config] --> R1[Render source 1]
    S2[Source 2: environment config] --> R2[Render source 2]
    R1 --> M[Combined Application manifests]
    R2 --> M
    M --> D[Compare with live]
    D --> Y[Sync per policy]
```

This combines **manifest outputs**. Do not assume two repositories are joined into a shared filesystem or that files with the same name are automatically merged key-by-key.

For example, source 1 has a Kustomization and source 2 has an independent YAML patch. Putting both into `sources` does not automatically cause source 2's patch to be applied by Kustomize onto source 1. Each source must be configured to produce valid output via a supported mechanism.

A purpose-built exception is a Helm source referencing value files from a Git source via `ref`. That is a specific capability, not arbitrary access to any file of any source across all tools.

## 4. Each element must specify its own source

Example with two Git sources:

```yaml
sources:
  - name: core
    repoURL: https://git.example.com/platform/catalog-core.git
    targetRevision: main
    path: manifests
  - name: environment
    repoURL: https://git.example.com/platform/catalog-settings.git
    targetRevision: main
    path: environments/lab
```

Points to read carefully:

- Both say `main`, but they are two references in two different repositories.
- `path` is resolved inside each element's own repository.
- Tool configuration from one source is not automatically inherited by another.
- `name` helps identify the source in features/CLI commands that support it; it is not the name of the generated Kubernetes resource.

Do not omit `repoURL` on the second source assuming it will reuse the first source's URL. Likewise, do not place a shared `targetRevision` outside the list expecting it to apply to all entries.

Field support and UI/CLI operations must match the running Argo CD version. When working on older systems, check the CRD/schema and command reference for the exact version before using newer options.

## 5. A complete two-source Application

This lab uses two ConfigMaps related to the same application, separated into two repositories so the combination behavior is clear.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-multi-lab
  namespace: argocd
spec:
  project: platform-lab
  sources:
    - name: core
      repoURL: https://git.example.com/platform/catalog-core.git
      targetRevision: main
      path: manifests
      directory: {}
    - name: environment
      repoURL: https://git.example.com/platform/catalog-settings.git
      targetRevision: main
      path: environments/lab
      directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Prerequisites to prepare:

1. Argo CD is running and supports multi-source configuration.
2. Both real repositories exist, contain the expected paths, and are readable by Argo CD.
3. AppProject `platform-lab` permits the required sources, destination, and resource kinds.
4. Namespace `catalog-lab` has been prepared.
5. No other Application manages the two ConfigMaps with the same identities.

The example explicitly specifies `directory` because the lab files are plain manifests. If an actual source is Kustomize or Helm, select the corresponding tool configuration instead of keeping a `directory` block out of habit.

Automated sync is disabled in the example so learners can inspect manifests and diffs before syncing.

## 6. Prepare dedicated resources for each source

In repository `catalog-core`, file `manifests/core-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-core-config
  namespace: catalog-lab
data:
  component: catalog
  configSchema: "1"
```

In repository `catalog-settings`, file `environments/lab/environment-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-env-config
  namespace: catalog-lab
data:
  environment: lab
  featureMode: passive
```

The two objects have different names, so both are expected to appear in the combined manifest set. This exercise does not yet include a workload reading them; the goal is to verify how the Application combines outputs, not to prove a business application is running.

Put the files into the exact revision tracked by the Application following your Git workflow. Files residing only on a laptop do not automatically become inputs to the repo-server.

If creating your own test sources, keep the scope isolated to the lab. Do not use a new multi-source setup to accidentally take over management of resources already owned by a production Application.

## 7. Create the Application from a full manifest and observe

You can place the Application under your system's declarative management source. If the lab uses the CLI directly, the documentation supports creating from a full file:

```bash
argocd app create catalog-multi-lab --file catalog-multi-lab.yaml
```

Single-source flags such as `repo` and `path` cannot fully express a multi-source configuration; the Application file is a concrete artifact to review. [Creating multi-source Applications with the CLI](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#creating-with-the-cli).

Run the command only after replacing the file with real lab URLs/project/destination and confirming the configuration is allowed. Then inspect:

```bash
argocd app get catalog-multi-lab --refresh
argocd app get catalog-multi-lab -o yaml
argocd app manifests catalog-multi-lab
argocd app diff catalog-multi-lab
```

Locate the two ConfigMaps, verify their namespace/data, and check for warnings or generation errors. The `manifests` command prints the Application's rendered output; `diff` compares target against live according to Argo CD's mechanism.

Once the manifests/diff are approved in the lab, sync per your workflow and then read the resources in the correct kubeconfig context:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-core-config catalog-env-config
```

Substitute your real context. Connecting to both repositories is not a substitute for evidence of rendering/syncing and confirming the resources exist at the target.

## 8. A values-only source differs from a manifest-generating source

A common case is an external chart and values in Git:

```yaml
sources:
  - repoURL: https://charts.example.com/platform
    chart: catalog
    targetRevision: 1.4.2
    helm:
      valueFiles:
        - $values/environments/lab/catalog.yaml
  - repoURL: https://git.example.com/platform/catalog-values.git
    targetRevision: main
    ref: values
```

`ref: values` creates the `$values` reference for value files. When that Git source has no `path`, it only supplies values through this mechanism and does not generate a set of Kubernetes resources from the repository root.

If you add `path` to the `ref` source, Argo CD will also try to generate resources from that path. `$values` still starts from the root of the referenced repository and does not shift its root to the added `path`. References may only be used according to supported rules, including placement at the beginning of a value file path. [Helm value files from external Git repository](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

Distinguish `name` from `ref`: `name` identifies the source, while `ref` enables referencing as shown. Do not rename `name` to `values` and expect `$values` to work without the corresponding `ref`.

Chart/version/value keys here are illustrative; you must use a real chart and values matching its schema. A source with `ref` cannot simultaneously be used as another chart source acting as a value-file store.

## 9. Revisions are a combination, not a single point

With two Git sources, the desired state might be:

```text
Core:        commit A
Environment: commit B
```

Later, only the environment source advances to C:

```text
Core:        commit A
Environment: commit C
```

The Application's desired state can change even if core does not change. With a chart and values, you must record both the chart version and the corresponding values commit.

Two repositories merged at two different times do not produce a single atomic Git commit. If a tested combination needs to be promoted, the workflow must specify the revisions selected together and review the manifests of that combination.

You can pin each source with an appropriate identifier or manage refs through a release workflow. Do not enter fake SHAs; revisions must resolve in the real source. Likewise, do not assume identical tag names across two repositories share the same content or approval status.

When investigating a deployment, record the actual resolved/synced revisions, not merely a convenient branch name displayed in the UI.

## 10. Read and select sources via the CLI carefully

To inspect parameters of a specific source by position:

```bash
argocd app get catalog-multi-lab --show-params --source-position 1
argocd app get catalog-multi-lab --show-params --source-position 2
```

Positions are 1-indexed according to the command reference. If the list is reordered, the positions change meaning; do not let automation assume source 2 is always values without checking the configuration. [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

The `manifests` command supports revision pairs with source position or source name to observe a specific combination. Use real revisions matching the selected source and the capabilities of your CLI/server version. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Viewing manifests at a specific revision is an observation action; it does not mean the Application spec changed or that revision has been synced. Distinguish requested configuration, current comparison result, and successful deployment history.

For operations that change sources/revisions, review the source mapping as well, not only the revision value. A valid chart version placed on the Git source by mistake is still a misconfiguration.

## 11. Duplicate resources have specific rules

If multiple sources generate the same resource by group, kind, name, and namespace, the source appearing later takes precedence. Argo CD raises `RepeatedResourceWarning` but can still sync that resource set. [Repeated resource rules](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

For example, two sources both generate ConfigMap `catalog-shared` in `catalog-lab`. Do not assume the data of the two ConfigMaps automatically merges like a patch; read the final resource to know what it actually contains.

```text
Source 1: catalog-shared with keys A and B
Source 2: catalog-shared with new key B
→ Do not assume key A definitely remains in the final resource
```

This mechanism can be used intentionally to override a resource, but it must be controlled: know which source wins, why an override is needed, and which fields must be provided.

In the initial lab, use two differently named ConfigMaps so you do not depend on this rule. If testing duplicate names, prioritize inspecting manifests/warnings within the lab scope before syncing.

## 12. Source order is not deployment order

The source list describes inputs and matters when resolving duplicate resources. It does not express "finish deploying all of source 1 before deploying source 2."

After combining, Argo CD works with the Application's resource set and supported sync rules. If ordering between resources is needed, evaluate appropriate phase/wave/hook mechanisms; do not use repository order as an implicit dependency graph.

Similarly, a multi-source Application does not create an atomic transaction for all cluster changes. A sync operation can fail on some resources, and migrations/data have their own recovery boundaries.

Designing related inputs, checking manifests, and setting observation criteria prevent the number of sources from hiding the application's actual dependencies.

## 13. Permissions and generation errors must be checked per source

An Application with two sources requires both sources to be accessible and allowed by the project. The project controls allowed sources/destinations and resource kinds; credentials answer a separate question about actual access. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Concrete preparation checklist:

- Do the repository/registry and exact URL exist for each source?
- Are the revision/path/chart of that source of the right type and still available?
- Are credentials, DNS, network, and TLS on the repo-server satisfied?
- Does the AppProject allow all required sources?
- Is the tool for each source supported and properly configured?
- Is the combined manifest set within the expected resource scope?

Do not treat source 1 connecting successfully as proof that source 2 works. When one source fails to build, read the error on that specific source before trusting that the new combined desired state is ready.

Refreshing does not grant extra permissions or create a missing file. Do not open up all `sourceRepos` merely to mask a misconfigured source.

## 14. Migrating from source to sources can be reviewed step by step

One way to prepare the change:

1. Record the old source, revision, manifests, and current policy.
2. Move the old `source` object into the first element of `sources`, preserving relevant fields.
3. Remove the old `source` field from the declarative configuration to avoid confusion.
4. Verify an equivalent desired state when the new list contains only the initial source.
5. Add the source to be combined and prepare its permissions/path/revision.
6. Review added/removed manifests, duplicate resource warnings, and prune impact.
7. Apply the change to the owning source following the environment's sync workflow.

Do not test these steps directly on a production Application with automated sync before proper review. You can prepare manifests/previews in a branch or test environment to assess impact before changing the running desired state.

If the Application is generated by an ApplicationSet or managed by another Application from Git, edit the template/data or the true owning source. Direct edits on a child Application can be overwritten.

## 15. When to split into multiple Applications

Multiple sources fit when inputs together build an application with a shared management goal, such as a chart and values or core manifests with related environment config.

Evaluate splitting Applications when you see:

| Signal | Design question |
| --- | --- |
| Multiple unrelated workloads | Why should they share a lifecycle and permissions? |
| Destination/policy needs independence | Are multiple Applications needed instead of multiple sources? |
| Source list grows long | Is the application boundary still clear? |
| Multi-layer duplicate resource overrides | Can this move to cleaner configuration/overlays for review? |
| Unclear which revision produced which resource | Should coupling be reduced and provenance recorded more clearly? |

Argo CD documentation advises against using this feature to arbitrarily bundle different applications. Decisions should be grounded in lifecycles, permissions, and operability, not merely having fewer YAML files.

## 16. Self-check

An Application keeps the old `source` field and adds `sources` containing a chart and a values repository with `ref` but no `path`. An operator assumes there are three resource-generating sources, the first source will sync first, and two identically named resources will merge their data.

Correct each assumption:

1. Does the old `source` field participate when `sources` is used?
2. What role does a Git source with `ref` and no `path` play?
3. Why does list order not substitute for sync order?
4. If two sources emit the same identity, how should you read the warning and final resource?
5. Which revisions must be recorded to reproduce the desired state?

You complete this lesson when you can read **what each source provides, whether it renders or only supplies data, which revision is selected, and how the final resource set is formed**. The `sources` list then becomes a verifiable declaration for an Application rather than an unexplained list of URLs.