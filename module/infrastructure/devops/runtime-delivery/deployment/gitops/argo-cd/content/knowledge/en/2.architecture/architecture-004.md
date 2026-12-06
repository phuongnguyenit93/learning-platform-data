# The Role of the ApplicationSet Controller in Generating Applications

## Lesson Objectives

After this lesson, you will be able to explain how the ApplicationSet controller turns generator data into `Application`s; distinguish the two reconciliation loops; read an `ApplicationSet` manifest; and predict the impact of changes to templates, selectors, and create/update/delete policies.

This lesson belongs to the **Architecture** chapter of the `DEVOPS_ARGO_CD` module. `ApplicationSet` scales the GitOps model from a manually written `Application` to a set of `Application`s sharing common rules, while Kubernetes resource delivery continues to be handled by other Argo CD components.

## 1. Why Add ApplicationSet?

Suppose the platform team needs to deploy `catalog-api` to dev, staging, and multiple production clusters. Each `Application` shares a similar structure: repository, revision, path, destination, and policy. Only certain values such as environment, cluster, or namespace differ.

Manually duplicating many `Application`s creates two problems:

- Shared changes must be updated repeatedly in many places.
- The list of `Application`s can drift out of sync with the actual environments or clusters that need to be managed.

`ApplicationSet` describes **how to generate a set of `Application`s** using input data and a template. The controller watches this declaration and creates or adjusts the corresponding `Application`s according to the active policy. [ApplicationSet Introduction](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/).

The key point to remember is that the primary output of the ApplicationSet controller is `Application` resources. It does not directly create `Deployment`s or send workload deployment commands to each target cluster. [Integration with Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

## 2. Two Sequential Reconciliation Loops

```mermaid
flowchart TD
    DATA[Data: list, Git, cluster, or other sources] --> GEN[Generator produces parameter sets]
    SET[ApplicationSet: template and policy] --> TM[Render Application template]
    GEN --> TM
    TM --> ASC[ApplicationSet controller reconciles Applications]
    ASC --> A1[Application catalog-dev]
    ASC --> A2[Application catalog-staging]
    A1 --> AC[Application controller]
    A2 --> AC
    AC --> RS[Repo-server generates workload manifests]
    RS --> AC
    AC --> K[Target Kubernetes: Deployment, Service, and other resources]
```

| Management Loop | Desired State | Reconciled Object |
| --- | --- | --- |
| ApplicationSet controller | `Application`s generated from data and template | `Application` CR |
| Application controller | Workload manifests from each `Application`'s source | Target Kubernetes resources |

For example, `ApplicationSet` accurately generates `catalog-dev`, but that `Application` points to a nonexistent path. The `Application`-generation loop has done its job correctly; the `Application`'s manifest-generation step still fails. Both outcomes must be observed separately.

Similarly, if you directly edit `spec.source.targetRevision` on a generated `Application`, that change may be reverted by the ApplicationSet controller back to the template value. If you directly edit the workload's `Deployment`, the loop that can detect and handle drift is the Application controller loop per its policy.

## 3. Generators Produce Parameters, Templates Create Applications

One way to describe the generation flow:

```text
Generator returns:
  {env: dev, namespace: catalog-dev}
  {env: staging, namespace: catalog-staging}

Template uses:
  name: catalog-<env>
  path: apps/catalog/overlays/<env>
  destination.namespace: <namespace>

Result:
  Application/catalog-dev
  Application/catalog-staging
```

The generator is responsible for discovering or producing parameter sets. The template uses each set to create an `Application` configuration. Parameter sets must include required keys and yield valid, stable, non-colliding `Application` names within the managed scope.

Common generators:

| Generator | Input Data | Use Case |
| --- | --- | --- |
| List | Key/value list written inline | Small, explicit set of environments |
| Cluster | Clusters registered with Argo CD and related metadata | Selecting clusters by labels |
| Git directory/file | Directory structure or file data in Git | Generating `Application`s from a config repository |
| Pull Request | Pull requests matching criteria | Per-PR preview environments |
| Matrix | Combines parameters from two generators | Cross product of apps and appropriate clusters |
| Merge | Merges data by key rules | Applying base config with conditional overrides |

Not all generators share the same data retrieval mechanism, authentication info, and refresh cycle. Read the documentation for the specific generator in use. [Generator Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/).

For example, Matrix combining 12 applications with 4 clusters can produce 48 `Application`s if every combination is included. Output volume must be calculated before changing selectors or expanding patterns.

## 4. A Complete Declarative ApplicationSet Example

The following example generates two `Application`s on the same cluster with different namespaces and overlays. Assumptions:

- Argo CD and the ApplicationSet controller are installed in namespace `argocd`.
- `AppProject` `catalog-team` exists and allows the required repository and destinations.
- Both target namespaces exist; Git and cluster permissions are configured.
- The sample repository is replaced with a real repository containing `dev` and `staging` overlays.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: catalog-environments
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: dev
            namespace: catalog-dev
            server: https://kubernetes.default.svc
          - env: staging
            namespace: catalog-staging
            server: https://kubernetes.default.svc
  template:
    metadata:
      name: 'catalog-{{.env}}'
      labels:
        appset: catalog-environments
    spec:
      project: catalog-team
      source:
        repoURL: https://git.example.com/platform/catalog-deploy.git
        targetRevision: main
        path: 'apps/catalog/overlays/{{.env}}'
      destination:
        server: '{{.server}}'
        namespace: '{{.namespace}}'
      syncPolicy: {}
```

Reading top to bottom:

1. `generators.list.elements` provides two parameter sets.
2. `goTemplate: true` selects Go template syntax.
3. `missingkey=error` helps catch templates referencing missing keys.
4. `template.metadata` defines the names and labels of the `Application`s.
5. `template.spec` becomes each `Application`'s `spec` after substitution.
6. `template.spec.syncPolicy: {}` does not yet enable automated sync for workloads.

Standard Go templating applies per string field. Do not extrapolate from string substitution examples to assume every boolean field or entire object can be templated identically. [Go Template and Limitations](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

The `spec` of the generated dev `Application` will correspond to:

```yaml
project: catalog-team
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
destination:
  server: https://kubernetes.default.svc
  namespace: catalog-dev
syncPolicy: {}
```

Successfully creating an `ApplicationSet` and two `Application`s does not mean `Deployment`s are running yet. Each `Application` still must fetch its source, generate manifests, and sync according to its configuration.

## 5. Distinguishing the Two syncPolicy Locations

A common mistake is reading every field named `syncPolicy` as the same control layer.

| Location | Scope |
| --- | --- |
| `ApplicationSet.spec.syncPolicy` | Policy managing the generated `Application`s |
| `ApplicationSet.spec.template.spec.syncPolicy` | Configuration copied into each `Application`, controlling workload sync |

An excerpt showing both layers:

```yaml
spec:
  syncPolicy:
    applicationsSync: create-update
  template:
    spec:
      syncPolicy:
        automated:
          prune: true
          selfHeal: true
```

This is a snippet explaining field placement, not a complete resource. If these policies are active:

- `applicationsSync: create-update` allows the ApplicationSet controller to create and update `Application`s while preventing `Application` deletion due to changes in generated results.
- `automated` in the template enables the `Application`'s automated sync policy; `prune` and `selfHeal` act on workload resources in that loop.

Whether a policy applies to a given `ApplicationSet` also depends on controller-level policy settings and overrides. Verify the effective policy rather than looking at a single YAML field. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Disabling automated sync for workloads does not stop the ApplicationSet controller from updating `Application` specs. Conversely, restricting `Application` updates from `ApplicationSet` does not turn off the workload reconciliation loop of existing `Application`s.

## 6. What Changes Do Input Changes Produce?

The ApplicationSet controller continuously tries to align the set of `Application`s with its declaration and generator data, within policy limits.

| Change | Possible Action Needed |
| --- | --- |
| Adding a List element with a new output name | Create an additional `Application` |
| Changing revision in template | Update affected `Application`s |
| Removing an environment from generator output | Delete no-longer-desired `Application` if policy allows |
| Changing naming rule | May become creating new `Application`s and removing old ones |
| Modifying a cluster label used in a selector | Change the set of selected clusters |
| Directly editing a child `Application` spec | May be reconciled back to template if fields are not ignored and policy permits |

Common `Application` management policies:

| Policy | Create | Update | Delete on Generated Result Change |
| --- | --- | --- | --- |
| `sync` | Yes | Yes | Yes |
| `create-only` | Yes | No | No |
| `create-update` | Yes | Yes | No |
| `create-delete` | Yes | No | Yes |

The table describes `Application` management behavior of the ApplicationSet controller. It does not cover every deletion path in Kubernetes, especially when the `ApplicationSet` itself is deleted. [Policies](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Suppose `catalog-{{.env}}` is renamed to `catalog-api-{{.env}}`. Changing the output name can make the system see two different sets of `Application`s. Review `Application` identity and workload ownership to avoid a rename creating two controllers managing the same resources simultaneously.

## 7. Ownership and Deletion Chains Must Be Understood Separately

Generated `Application`s carry `ownerReferences` pointing to the `ApplicationSet`. In addition, Argo CD's finalizer on an `Application` can cause deleting the `Application` to cascade into deleting the resources it manages.

```text
ApplicationSet
   └─ owner reference → Application
                           └─ Argo CD finalizer/deletion flow → workload
```

Arrows in the diagram depict lifecycle relationships; not every `Deployment` has a direct Kubernetes owner reference to an `Application`.

`ApplicationSet.spec.syncPolicy.preserveResourcesOnDeletion: true` is used to preserve workload resources by preventing the related finalizer from being added via this mechanism. It does not mean keeping the `Application` object itself when the `ApplicationSet` is deleted. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Three questions to keep separate:

1. If the generator stops returning this `Application`, is the controller allowed to delete it?
2. If the `ApplicationSet` is deleted, how do owner references and cascading deletion act?
3. If the `Application` is deleted, does an active finalizer cause workloads to be deleted along with it?

A policy like `create-update` primarily answers the first question; it is not a blanket guarantee for the second question. When changing policies on an existing system, inspect actual `ownerReferences` and `finalizers` on the objects involved.

Non-cascading deletion procedures may leave `Application`s behind, after which they still have their own lifecycle and finalizers. Therefore, "preserving the `Application`" and "preserving workloads when the `Application` is deleted" are two different goals that must be designed explicitly.

## 8. Generator Data Is Also High-Impact Configuration

### With the Cluster Generator

The Cluster generator uses the list of clusters managed by Argo CD and their metadata. Selectors can pick a set of clusters by labels. Editing labels can add or remove clusters from results. It does not create new Kubernetes clusters or guarantee applications are compatible with every selected cluster. [Cluster Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

For example, adding `environment=prod` to a cluster can cause it to be selected by multiple `ApplicationSet`s using that selector. Reviewers must check which `ApplicationSet`s consume that label.

### With the Git Generator

The Git generator can produce parameters from directories or files. Two sources must be distinguished:

```text
Git generator source → Decides which Applications are generated
Application source   → Decides workload manifests for each Application
```

Both sources may reside in the same repository, yet they serve distinct roles and can use different revisions. Changing generator data is not necessarily changing workload code; changing workload code does not necessarily alter the `Application` list. [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

A generator cleanly returning empty results and a generator encountering an error are two different states to check in status and logs. When output changes unexpectedly, verify patterns, selectors, data, revisions, and access permissions before concluding that an environment was intentionally marked for removal.

## 9. Authorizing by Actual Control Sources

Permission to modify an `ApplicationSet` can simultaneously affect many `Application`s, destinations, and projects. Write access to generator data can also alter outputs even if that person cannot directly edit the `ApplicationSet` resource.

In particular, if `project` is templated from external data, whoever controls that data can influence the project of generated `Application`s. Documentation requires strict control over data sources and `ApplicationSet` management permissions. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

In the lesson example, `project` is fixed to `catalog-team`. That helps review permission boundaries, yet the project must still enforce appropriate restrictions on repositories, destinations, and resource kinds.

For PR preview environments, content controlled by PR authors should not implicitly hold authority to pick privileged projects or clusters. Git permissions, Kubernetes RBAC, Argo CD RBAC, and `AppProject`s must reflect a unified authorization model.

## 10. Observing Each Layer Properly

Before letting changes affect the system, you can preview generated `Application`s using the version-appropriate CLI:

```bash
argocd appset generate ./catalog-environments.yaml
```

This command helps generate output from an `ApplicationSet` manifest for inspection; it does not prove workloads have rendered or deployed successfully. Generators requiring external sources still depend on the environment and corresponding access configuration. [appset generate Command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Once the `ApplicationSet` exists, observation commands can include:

```bash
kubectl -n argocd get applicationset catalog-environments -o yaml
kubectl -n argocd describe applicationset catalog-environments
kubectl -n argocd get applications -l appset=catalog-environments
kubectl -n argocd get application catalog-dev -o yaml
argocd app get catalog-dev
```

The selector `appset=catalog-environments` works because the example placed that label in the template; it is not a label guaranteed to appear automatically in every system.

For logs and Deployment names under standard configurations:

```bash
kubectl -n argocd logs deployment/argocd-applicationset-controller --since=10m
```

Namespaces and workload names may vary by installation. For `ApplicationSet` configurations outside the default namespace, inspect enabled features and permissions; do not assume resources in any namespace are automatically watched by the controller.

### Separating Error Types

| Symptom | Layer to Inspect First |
| --- | --- |
| No output `Application`s | Generator, template, naming, policy, and `ApplicationSet` status |
| `Application` exists with wrong path/revision | Parameter values and `Application`-generation template |
| `Application` configured properly but no manifests generated | Source, credentials, and `repo-server` |
| Manifests right but not synced | Policy, permissions, sync operation, and Kubernetes API |
| Workload synced but not ready | Kubernetes resources and application |
| Child `Application` edited and then overwritten | Template source, policy, and ignore rules |

`ignoreApplicationDifferences` exists to allow certain fields not to be reconciled normally. If used for temporary actions, scope it strictly to the exact fields and understand its effects; do not ignore broadly just to make editing child `Application`s easier. [Controlling Application Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

## 11. Limits of Application Generation

Batch-generating `Application`s standardizes declarations, but does not by itself create an ordered release pipeline across environments. If auto-sync is enabled across them and a shared revision changes, multiple `Application`s may advance per their own policies. Promoting dev then staging then production requires corresponding orchestration controls.

Nor does `ApplicationSet` replace Helm or Kustomize. It templates `Application` resources; Helm/Kustomize inside an `Application`'s source templates or transforms workload manifests. Configuration generation occurs twice at two separate layers.

If the ApplicationSet controller pauses temporarily, existing `Application`s continue to be managed by the Application controller. Changes requiring generating or updating the `Application` set will be delayed. If the Application controller fails, successfully creating `Application`s is still not enough to produce new workloads.

## 12. Change-Prediction Exercise

Using the example `ApplicationSet`, analyze:

1. Adding an `env: qa` element when the repository does not yet have a `qa` overlay—what happens at each layer?
2. Changing the shared `targetRevision` in the template affects how many `Application`s?
3. Is disabling auto-sync directly on a child `Application` durable if the template and policy manage that field?
4. Does changing policy to `create-update` guarantee workloads survive every way of deleting the `ApplicationSet`?
5. To have dev and staging use different revisions, where do generator data and template need to express that difference?

Hints: creating an `Application` and generating manifests are two steps; a shared template impacts every generated output; direct edits may be reconciled away; output-deletion policies differ from owner references/finalizers; revision can become a per-environment parameter when properly controlled.

When using `ApplicationSet`, trace **data source → parameter sets → generated Application → workload manifests → cluster**. Identifying the exact layer owning a configuration makes changes durable and impacts predictable when automating across multiple environments.
