# When an Application Needs Multiple Configuration Sources

An `Application` should use multiple sources when inputs need to live in independent locations yet together form a single deployment unit. A typical case is pulling a published Helm chart from a vendor or platform team while pulling organization values from Git. This decision should be based on the operational boundary of the application, rather than merely on having multiple repositories.

This lesson belongs to the **Multiple Sources** chapter of the **DEVOPS_ARGO_CD** module and helps you choose between a single source, multiple sources in one Application, and multiple Applications managed together. You will identify suitable scenarios, understand the manifest combination model, and evaluate the impact on sync, access permissions, releases, and recovery.

## 1. What two problems do single-source and multi-source solve?

With a single source, the Application points to one location providing the application configuration:

```yaml
spec:
  source:
    repoURL: https://git.example.com/team/payments-delivery.git
    targetRevision: main
    path: overlays/staging
```

That location can be a directory of manifests, a Kustomize overlay, or a chart in Git. A single source can also be a Helm repository with a chart name and version.

With multiple sources, the Application declares a `spec.sources` list. The sources contribute manifests or provide referenced input data, and Argo CD reconciles the combined resource set of the same application. When `sources` is used, the singular `source` field is ignored; do not keep both and expect Argo CD to combine them. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

A multi-source Application still has one project, one destination configuration, and one sync policy at the Application level. Entries in `sources` do not become child applications with independent lifecycles. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 2. The first question: is this a single deployment unit?

Before choosing syntax, answer the following operational questions:

| Question | Signals fitting the same Application | Signals suggesting separate Applications |
|---|---|---|
| Who owns incident response? | One team or one clear coordination mechanism | Separate teams with independent permissions and responsibilities |
| When are releases made? | Parts together serve a single release | Each part has its own release schedule |
| How are sync and approval handled? | Can be reviewed and deployed as one set of changes | Requires different sync windows or policies |
| What lifecycle governs deletion and pruning? | Can be managed as resources of the same application | One part needs to persist after the application is deleted |
| What coordination does recovery require? | A compatible set of versions can be identified | Needs independent rollback or incident handling |
| What is the deployment target? | Same cluster and an appropriate application boundary | Multiple clusters or multiple independent environments |

Not every answer needs to be identical, but differences must be justified. For example, a database shared by multiple services usually has its own lifecycle and data policy; serving `payments` is not enough reason to put the entire database into the `payments` Application.

A quick check: if you want to pause sync for one part while continuing to release the remaining part as a routine workflow, the Application boundary may be too broad.

## 3. Best-fit scenario: external chart, values in Git

Suppose an organization uses the `payments-api` chart published by the platform team. The chart lives in a Helm repository, while staging configuration lives in Git and is reviewed by the application team.

```text
Helm repository
└── payments-api, version 1.4.2

Git repository environment-values
└── environments/
    └── staging/
        └── payments.yaml
```

The two sources are separated because they have two content lifecycles:

- The chart provider team manages templates and chart versions.
- The application team manages environment-specific configuration values.

At deployment time, they still need to be combined to produce manifests for a specific application. This is where multiple sources preserve content boundaries without having to copy the entire chart into the values repository.

```mermaid
flowchart LR
    A[Helm repository: published chart] --> C[Helm render]
    B[Git: staging values] --> C
    C --> D[Manifests payments-staging]
    D --> E[One Application]
    E --> F[Reconcile with cluster]
```

### Minimal Application example

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  sources:
    - repoURL: https://charts.example.com/platform
      chart: payments-api
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $values/environments/staging/payments.yaml
    - repoURL: https://git.example.com/team/environment-values.git
      targetRevision: refs/tags/config-2026.11.0
      ref: values
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

URLs, charts, and versions in this lesson are illustrative data. For hands-on practice, replace them with real sources, check that your Argo CD version and CRDs support this configuration, and ensure the project, credentials, and namespace are appropriate.

The `payments.yaml` file might contain:

```yaml
replicaCount: 2
image:
  tag: "2026.11.0"
```

Assume the chart supports these keys. For other charts, the values structure must follow the contract of that chart itself.

### The two sources have different roles

The first source is a resource-generating source. The second Git source declares `ref: values`, so `$values` references the root of that repository. It has no `path` because its purpose is to provide values files, not to generate an additional set of manifests from Git.

The path `$values/environments/staging/payments.yaml` is resolved from the root of the referenced repository. `$values` is Argo CD's source-referencing mechanism and must appear at the start of the path; it is not an environment variable for a shell to substitute. [Helm values from external Git repository](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

## 4. Another suitable scenario: supplementary resources for the same application

An application may need both its main resources and some supplementary resources owned by another repository, such as an application-specific ConfigMap or a NetworkPolicy following platform team conventions.

Abbreviated source configuration example:

```yaml
spec:
  sources:
    - repoURL: https://git.example.com/team/payments-workloads.git
      targetRevision: refs/tags/release-2026.11.0
      path: manifests/staging
    - repoURL: https://git.example.com/platform/application-settings.git
      targetRevision: refs/tags/settings-2026.11.0
      path: payments/staging
```

In this model, both sources generate resources. The second source differs from the values-only repository in the previous section.

This scenario makes sense when:

1. The supplementary resources serve only that application.
2. Names, namespaces, and references between resources are clearly defined.
3. Resources are reviewed in the same deployment batch or under an agreed compatibility contract.
4. The operations team accepts sharing the same sync policy and incident handling at the Application level.

If a ConfigMap or platform policy is shared across multiple applications, a separate owner should be designated. Having multiple Applications manage the same shared resource easily leads to controllers trying to reconcile the same object toward different states.

## 5. Multiple sources are not an automatic cross-repository patch step

For resource-generating sources, Argo CD generates manifests from each source using its respective tool and then combines the outputs. The `sources` list does not implicitly feed the manifests of the first source into the Kustomize build tree of the second source.

For example, a second repository containing only a patch targeting a Deployment from the first source is not enough for that patch to have a target during its own build. If the goal is Kustomize composition, the overlay needs to declare valid bases/resources within that build model itself.

Distinguish the three mechanisms:

| Mechanism | What does it combine? |
|---|---|
| Kustomize base and overlay | Resources and transformations within a single Kustomize build graph |
| Helm chart and values | Templates with input data for the Helm rendering process |
| Multi-source Application | Declared inputs to produce a combined resource set at the Application level |

Choose the mechanism based on the transformation needed, not the number of repositories on hand. If all configuration is already well organized in one overlay and one source, adding `sources` just to keep a patch in another location can make the data flow harder to follow.

## 6. Cases where a single source should be kept

One source is usually enough when:

- Application manifests and environment configurations already reside in a clearly structured single repository.
- A chart in Git lives alongside its values and shares the same review workflow.
- A Kustomize overlay already references all required bases.
- Only a few small Helm overrides are needed, which can be clearly managed in the Application's `valuesObject`.

For example, if a public chart only needs two small overrides and the organization does not yet have a separate values repository, `valuesObject` can meet the need without introducing a new source. Conversely, when environment configuration spans many independently managed files, values in a separate Git repository may be more appropriate.

There is no rule that splitting configuration across repositories is always better. Each new source adds overhead for managing read permissions, traceability, revisions, compatibility, and deployment evidence.

## 7. When multiple Applications are needed instead of multiple sources

### Multiple independent services

If you want to group `payments`, `catalog`, `search`, and `monitoring` in one place for visibility, that is a need to organize multiple Applications. It does not prove that those services should share a single multi-source Application.

The services may require different projects, permissions, deployment windows, and recovery schedules. Separating Applications keeps those boundaries clearer.

### Multiple environments or clusters

An Application has one destination cluster. Deploying the same application to dev, staging, and production or across multiple clusters usually requires multiple Applications; an ApplicationSet can generate and maintain Applications from a set of inputs.

ApplicationSet creates/updates Application objects, while Argo CD deploys the resources of each Application. It solves generating multiple deployment units, not combining multiple sources into one unit. [ApplicationSet integration with Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

### Managing a set of Applications

App-of-apps is a pattern where one Application manages the manifests of other Applications. It can fit bootstrapping or organizing applications by system, but permissions and child Application lifecycles must be carefully designed. [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

| Problem | Tool to consider |
|---|---|
| External chart + Git values for one environment | One Application with multiple sources |
| Supplementary resources belonging to the same application | Multiple sources if they share the same operational boundary |
| Generating the same Application pattern for multiple clusters | ApplicationSet |
| Organizing or bootstrapping multiple Applications | ApplicationSet or app-of-apps depending on system design |
| Patching a base with Kustomize | Base/overlay in the appropriate build graph |
| One repository already holds all configuration | Single-source Application |

The two patterns can be combined: an ApplicationSet generates multiple Applications, each using a chart and values from two sources. You do not need to pick a single pattern for all layers of the system.

## 8. Same Application means same reconciliation scope

When combining multiple sources, you must accept the following consequences:

### Application state is evaluated on the combined resource set

A Deployment from source A and a ConfigMap from source B do not get two independent sync policies just because they sit in two repositories. When one source fails to fetch or render, treat it as a failure to produce the Application's desired state—do not assume the other source continues to be released as a separate application.

### The source list is not a deployment order

Placing a ConfigMap source before a Deployment source does not declare "finish deploying the first source before starting the second." Ordering requirements must be expressed at the resource level using appropriate mechanisms such as phases, waves, and readiness conditions. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### No cross-repository Git transactions

A commit to the values repository and a chart release are not merged atomically like a single commit. During transition windows, old/new combinations can appear if sources are tracking mutable branches or version ranges.

### No cluster-wide transactional guarantee

Sync is the process of applying resources with deployment conditions and ordering; do not assume a failure on the last resource will automatically roll back all side effects of earlier resources. If a change involves migrations or external data, the recovery plan must handle those side effects separately.

## 9. Duplicate resource identities are a decision that must be visible

If two sources generate the same resource by `group`, `kind`, `namespace`, and `name`, Argo CD prioritizes the resource from the later source and emits a `RepeatedResourceWarning`. This warning does not automatically block sync. [Repeated resource rules across sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Example:

| Source | Output |
|---|---|
| First source chart | ConfigMap `payments-config` in `payments-staging` |
| Second source Git | Also ConfigMap `payments-config` in `payments-staging` |

This is not a field-by-field merge like a strategic merge patch. Do not infer that the second ConfigMap only needs to list one new key and will automatically inherit all keys from the first ConfigMap in the desired manifest.

There may be cases where the precedence rule is intentionally used to replace a resource from a chart, but you must specify:

- Which resource is replaced and why chart values could not satisfy the requirement.
- Which source owns the final declaration.
- How to detect when a chart upgrade changes the resource contract.
- The complete resulting manifest after combination.

If resource duplication is unintentional, fix the name or source design. Do not treat the fact that the application still syncs as proof that the configuration is correct.

## 10. Manage a version set instead of a single revision

With the chart and values example, the deployment state needs to be described by at least two references:

```text
Chart payments-api: 1.4.2
Values Git: config-2026.11.0
```

A tested compatible combination might look like:

| Release | Chart | Values Git | Evaluation result |
|---|---|---|---|
| A | `1.4.2` | `config-2026.11.0` | Verified baseline reference set |
| B | `1.5.0` | `config-2026.11.0` | Needs values schema compatibility check |
| C | `1.5.0` | `config-2026.11.1` | Candidate reference set after values update |

This is hypothetical data for workflow design. Do not assume a new chart can always read old values.

Pinning the chart version while leaving values tracking `main` still allows configuration to change whenever `main` receives a new commit. Similarly, pinning only values while leaving the chart on an open-ended range does not produce a fixed artifact set.

For production, it is recommended to keep reviewed release references in the Application manifest and protect tags according to Git policy. Reproducibility also depends on artifacts being retained and not having their contents modified outside the workflow.

If auto-sync is enabled, changes in one tracked source can cause the Application to sync the shared resource set. Therefore, you must examine the change workflow of all sources, not only the repository directly managed by the application team. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 11. Access permissions and change permissions

A multi-source Application needs access to every involved source. If the chart is public but values are private, credentials for the values Git repository must still be configured in Argo CD.

The project must allow the repositories being used and the required destination. Successfully connecting a repository does not mean the project permits the Application to use it. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

In addition to read access to sources, determine who can alter the desired state:

| Actor | Through what can they affect desired state? |
|---|---|
| Chart release team | Chart templates and default values |
| Values management team | Image, replicas, and environment config supported by the chart |
| Application management team | Selection of sources, revisions, destination, and sync policy |
| Supplementary resource team | Non-chart manifests included in the same application |

Splitting repositories can help organize write permissions by responsibility. However, if all outputs are deployed within the same Application that holds broad permissions, changes in a secondary source still impact that deployment boundary. Review a new source as an operational architecture change, not just an extra URL.

## 12. Decision and verified migration workflow

A recommended workflow before adding a new source:

1. Describe the missing input and why it is not kept in the current source.
2. Determine whether the new source only supplies data or also generates resources.
3. Verify whether it belongs to the same deployment unit, same owner, and compatible lifecycle.
4. Select a compatible revision set and configure access permissions.
5. Compare the combined manifests, identifying duplicate resources and identity changes.
6. Review sync, prune, source failures, and recovery plans before broad rollout.

When migrating a running Application from `source` to `sources`, move the existing source configuration into an equivalent entry first, then intentionally add the new source. Do not leave both fields in place and risk misreading the old field during troubleshooting.

In a lab, you can create it from a complete manifest:

```bash
argocd app create payments-staging --file application.yaml
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

The file must contain the complete `sources` declaration; single-source creation flags such as only `--repo` and `--path` cannot fully express this model. [Creating multi-source Applications with the CLI](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#creating-with-the-cli).

Evidence to gather includes the list of sources and current revisions, combined manifests, added/deleted/modified resources, and warnings. When a new source fails to render, resolve the error on that source before proceeding with sync.

### Prune and recovery

Removing a resource-generating entry from `sources` can cause those resources to disappear from the desired state. If prune is enabled, this can lead to deleting live resources according to the application policy. A values-only source affects output indirectly through rendering, so its changes must be inspected via the rendered chart manifests.

During recovery, record and restore a compatible set of revisions across the related sources. Rolling back only the chart while keeping newer values may produce an untested combination. Do not equate rolling back configuration with undoing business data that has already been modified.

## 13. Signs that the design is more complex than needed

Revisit the Application boundary when:

- The source list grows because every independent service has its own repository.
- On-call responders do not know which source owns a given resource.
- Sync policies frequently need to be changed per source.
- Many duplicate resources have to be overridden to stitch the result together.
- One failing source blocks unrelated releases.
- Too many versions and write permissions must be coordinated for a minor change.

Argo CD documentation also advises revisiting the design when using more than roughly two or three sources. This is a signal to analyze application cohesion, not a hard limit beneath which a design is automatically correct. [Multiple sources scope recommendations](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

## 14. Decision-making practice exercise

For each scenario, choose a structure and justify it using deployment lifecycles:

1. A vendor chart and separate staging values: consider a multi-source Application.
2. The same chart needs to be deployed to ten clusters: consider an ApplicationSet generating multiple Applications; each Application may still use two sources.
3. Deployment, Service, and values already live together in Git reviewed by one team: evaluate keeping a single source.
4. A shared database and three services with independent release schedules: analyze separate Applications and data ownership.
5. A Kustomize patch needs to modify a Deployment from a base: choose valid Kustomize composition, rather than assuming an independent patch source automatically modifies a preceding source.

When a multi-source approach is chosen, document each source's role, the revision set, owners, generated resources, impact of source errors, and recovery procedure. An Application needs multiple sources when combining them clarifies the inputs of the same deployment unit while preserving traceability of the desired state from Git to cluster.