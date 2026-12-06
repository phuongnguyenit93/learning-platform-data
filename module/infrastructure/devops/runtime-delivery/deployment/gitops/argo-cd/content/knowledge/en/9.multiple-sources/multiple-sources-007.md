# Choosing Multi-Source, ApplicationSet, or App of Apps by Application Relationship

## Lesson Objectives

After this lesson, you will be able to select a pattern based on actual relationships: multiple inputs forming one application, multiple Applications generated from templates/data, or a parent Application managing declarations of child Applications. You will also evaluate permissions, lifecycles, sync scope, and component deletion impact.

This lesson belongs to the **Multiple Sources** chapter of the `DEVOPS_ARGO_CD` module. The three patterns can be combined, yet they address different layers. The starting point is identifying what needs to be managed, not choosing the shortest YAML.

## 1. Ask about relationships before choosing a tool

A requirement can sound deceptively similar: "Manage catalog across multiple environments along with supporting components." Clarify with design facts:

- Is there one application needing a chart and values from two sources?
- Are there multiple similar installations, each needing its own Application?
- Is there a set of Applications that need to be declared and bootstrapped from one place?
- Do the components share owners, permissions, destination, and release cadence?
- When one part changes or is deleted, which other parts are allowed to change with it?

For example, the `catalog` chart and production values are two inputs to one installation. Production `catalog` and staging `catalog` usually need separate Applications. `catalog`, observability, and ingress may be three applications with distinct lifecycles even on the same cluster.

## 2. Compare the three patterns at the right layer

| Pattern | What is combined/generated? | Primary operational unit | Typical use case |
| --- | --- | --- | --- |
| Multi-source Application | Multiple sources form desired state of one Application | One Application with a combined resource set | External chart and values in Git |
| ApplicationSet | Templates and data generate multiple Applications | Each generated Application | Same service across multiple environments/clusters |
| App of Apps | Parent Application manages child Application manifests | Parent manages declarations; children manage workloads | Set of bootstrap Applications declared centrally |

A multi-source Application does not create child Applications. ApplicationSet does not replace `application-controller` to deploy Pods directly. App of Apps does not turn all child applications into a single atomic rollout.

Separating these layers clarifies where to edit configuration, where to inspect errors, and which permissions to grant.

## 3. Multi-source: one application needing multiple related inputs

```mermaid
flowchart LR
    C[Chart catalog] --> A[Application catalog-prod]
    V[Production values in Git] --> A
    A --> W[Catalog resource set at destination]
```

Example source structure:

```yaml
sources:
  - repoURL: https://charts.example.com/platform
    chart: catalog
    targetRevision: 1.4.2
    helm:
      valueFiles:
        - $values/environments/prod/catalog.yaml
  - repoURL: https://git.example.com/platform/catalog-values.git
    targetRevision: main
    ref: values
```

URLs/charts/versions are illustrative and must be replaced with real sources. Here, the Git source only supplies values if it has no resource-generating `path`. The Application retains its own project, destination, and `syncPolicy`.

Multi-source fits when inputs together define the desired state of a single deployment unit. Argo CD documentation warns against using it to arbitrarily bundle unrelated applications. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

If each component needs independent permissions, release schedules, or destinations, stuffing more sources into the same Application can obscure change scope and troubleshooting.

## 4. Constraints to accept when using multi-source

Each source has its own revision; a deployment is a combination of inputs. Upgrading the chart without changing values differs from changing values while keeping the chart fixed.

Sources generate manifests separately and are then combined. Do not assume they form a shared filesystem or patch across repositories. If they emit the same group/kind/name/namespace, the later source takes precedence with `RepeatedResourceWarning`; that is not a field-by-field merge mechanism.

One Application shares policy/history/observability across its resource set. If one source fails to read or render, resolve that error before trusting that the new combined desired state is complete.

Practical decision rule: reserve multi-source for inputs tied to the same deployment intent; record revisions tested together and review final manifests.

## 5. ApplicationSet: one rule generating multiple Applications

```mermaid
flowchart TD
    G[Environment or cluster data] --> S[ApplicationSet template]
    S --> A1[Application catalog-lab]
    S --> A2[Application catalog-staging]
    A1 --> W1[Lab resources]
    A2 --> W2[Staging resources]
```

The ApplicationSet controller creates/updates Application objects from generators and a template. `application-controller` continues managing each Application's workloads. [Generating Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/application-set/).

This pattern fits when Applications share a repetitive structure: the same service across multiple clusters, a set of application directories, or environments generated from controlled data. The generator determines which instances exist; the template determines how each instance is declared.

Editing a child Application directly can be reverted by ApplicationSet back to the template/data. For durable changes, identify where the value is owned.

## 6. ApplicationSet illustrating two test environments

Assuming a real repository has `lab` and `staging` overlays, target namespaces are prepared, and the project permits both:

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
          - env: lab
            namespace: catalog-lab
          - env: staging
            namespace: catalog-staging
  template:
    metadata:
      name: 'catalog-{{.env}}'
    spec:
      project: platform-lab
      source:
        repoURL: https://git.example.com/platform/gitops-demo.git
        targetRevision: main
        path: 'apps/catalog/overlays/{{.env}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

This example generates two Applications on the local cluster corresponding to the installation; it does not register new clusters automatically. For multiple clusters, prepare appropriate generator data and cluster credentials. [List Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/).

ApplicationSet can still generate Applications even when the template has not enabled automated sync for workloads. Distinguish the policy controlling Application modification/deletion from `syncPolicy` inside `template.spec` controlling workloads. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Do not apply example URLs verbatim or use these two test environments as an unreviewed production design. The goal here is reading the two control layers.

## 7. App of Apps: parent Application managing child Application declarations

```mermaid
flowchart TD
    R[Git containing child Application manifests] --> P[Parent Application bootstrap]
    P --> A[Application object catalog-lab]
    P --> B[Application object observability-lab]
    A --> W1[Catalog workloads]
    B --> W2[Observability workloads]
```

With App of Apps, the resources generated/managed by the parent Application are Application objects. Once created, each child Application has its own source, destination, and policy to manage its resources.

The parent source can be plain YAML, Helm, or Kustomize by design. Creating a Helm chart is not mandatory just to use this pattern.

This is an option for declaring a set of Applications with distinct configurations. Current Argo CD bootstrapping guidance recommends evaluating ApplicationSet/cluster generators for many common scenarios while presenting App of Apps as an alternative. [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

## 8. App of Apps illustrated with plain manifests

The bootstrap repository might contain:

```text
bootstrap/applications/lab/
├── catalog.yaml
└── observability.yaml
```

Parent Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bootstrap-lab
  namespace: argocd
spec:
  project: bootstrap-lab
  source:
    repoURL: https://git.example.com/platform/cluster-bootstrap.git
    targetRevision: main
    path: bootstrap/applications/lab
    directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
```

A child file `catalog.yaml` could be:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog/overlays/lab
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

The observability file must be a separate Application pointing to that component's real source/destination—not a copy of catalog leaving duplicate names/resources.

The parent deploys Application objects into where Argo CD manages them; children deploy workloads to each child's destination. The example omits auto-sync or finalizers to avoid obscuring intent with lifecycle defaults copied without understanding. Full policies and permissions still need to be designed before real use.

## 9. App of Apps carries administrative permission boundaries

The ability to create/modify Applications can allow choosing powerful projects and destinations. The bootstrapping documentation describes App of Apps as an administrator tool requiring controlled write/review access on the parent repository and particular attention to the `project` field. [App of Apps and admin permissions](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/#app-of-apps-pattern-alternative).

Therefore, choosing this pattern is a permissions decision, not just a directory layout choice. Anyone who can edit child files in the parent repo can influence Application declarations; scope must be restricted to fit the organizational model.

ApplicationSet also requires controlling generator data and templates. If unauthorized users can alter values determining `project`, `source`, or `destination`, a convenient generator can unintentionally expand scope. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

For both, ask who can modify input data, which changes require review, and what permissions bound the resulting Applications.

## 10. Two reconciliation loops must be observed separately

| Pattern | Declaration management loop | Workload management loop |
| --- | --- | --- |
| Multi-source | Declared Application receives multiple sources | Same Application reconciles resource set |
| ApplicationSet | Controller generates/updates Applications | Each Application reconciles its resources |
| App of Apps | Parent Application reconciles child Applications | Each child Application reconciles workloads |

A `Synced` parent may only prove the child Applications were declared properly. It does not prove all child workloads are `Healthy` or pass functional checks. Likewise, an ApplicationSet generating the expected number of Applications does not prove they all rendered/synced successfully.

When investigating, trace the chain: generator/declaration data → specific Application → source/render → operation → live workload. Stopping at the first layer misses actual failures in later layers.

## 11. List order does not substitute for orchestration

Multi-source does not mean finishing sync on the first source before moving to the second. Nor does an ApplicationSet list generator create a YAML-line rollout order.

App of Apps can be paired with appropriate sync/health mechanisms, yet do not assume file order or a label on a child Application guarantees business dependencies are ready. Check health assessments and orchestration features of your actual version/installation.

If an application depends on CRDs/controllers, database migrations, or backing services, design explicit readiness conditions, ordering, and failure handling. Do not treat any pattern as an atomic transaction across all workloads/data.

Strong sequential deployment needs may require dedicated supported orchestration features and verification; switching from multi-source to App of Apps does not automatically solve all dependencies.

## 12. Evaluate deletion at both declaration and workload levels

| Change | What to check |
| --- | --- |
| Remove a source from multi-source | Which resources drop from desired state and prune policy |
| Remove a generator element | Which Application stops being generated; controller policy |
| Delete ApplicationSet | `ownerReferences`, child Applications, and workload finalizers |
| Remove child Application file from parent repo | Does parent prune delete the child object? |
| Delete child Application | Finalizers and deletion policy on child's resources |

With ApplicationSet, `ownerReferences` and resource finalizers participate in different lifecycle layers. Choosing to retain workloads on deletion does not mean retaining the Application objects; read the active policy and current state carefully. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

With App of Apps, the parent can delete a child Application object via prune, and the child's finalizer can then cascade to workloads. Do not copy finalizers/auto-prune from examples while ignoring cascading effects.

When migrating between patterns, check ownership and retention first. Do not delete the old controller/parent hoping the new pattern will safely adopt resources on its own.

## 13. The three patterns can combine when each layer has clear responsibilities

A sensible example:

```text
ApplicationSet over cluster data
    → generates catalog Application per cluster
        → each Application uses multi-source chart + values
```

Or a bootstrap source manages the ApplicationSet declaration; the ApplicationSet in turn generates Applications from data. Each layer must have documented ownership, permissions, and lifecycle.

What to avoid is having two mechanisms manage the same Application object—for example, both letting an ApplicationSet generate `catalog-lab` and letting a parent App of Apps declare that same object. They can overwrite each other's intent.

Similarly, separate Applications must still avoid contending for the same workload resource. Separating Application counts is not enough; check the namespaced and cluster-scoped resource identities emitted by each Application.

Add a layer only when it solves a concrete relationship. More parent/template layers mean tracing more sources during incident investigation or recovery.

## 14. Choose patterns across concrete scenarios

| Scenario | Pattern to consider first | Rationale |
| --- | --- | --- |
| One `catalog` instance using external chart and Git values | Multi-source | Multiple inputs for the same desired state of one Application |
| Same `catalog` across multiple clusters from one template | ApplicationSet | Generates Applications from data/generators |
| Multiple environments with identical structure but different revisions | ApplicationSet with controlled data | Keeps an independent sync unit per environment |
| Set of bootstrap Applications with distinct declarations | ApplicationSet or App of Apps per design | Needs declaration management at the Application level |
| Three independent services with different teams/permissions | Separate Applications | Operational/permission boundaries must remain independent |
| One chart needing a few environment field tweaks | Appropriate values/overlay/patch | May not need multiple sources or parent layers |

These are relationship-based guidelines, not a rule that each scenario has only one valid configuration. You must substantiate configuration ownership, blast radius, access control, and observability.

When the source list in one Application grows long or every change must pass the same policy despite independent components, revisit the application boundary before adding workarounds.

## 15. Practice choosing and inspecting declarative results

You do not need to deploy all three patterns to complete this lesson. For a lab system, write out the expected mapping:

```text
Which inputs?         Charts, values, manifests, cluster/environment data
How many Apps?        Name and destination of each Application
Who owns the spec?    Application file, ApplicationSet template, or parent repo
Who can edit?         Source, project, and generator data permissions
What changes/deletes? Application scope and related workloads
Where to observe?     Controller/parent, child Applications, and live resources
```

If you have an environment you are permitted to inspect, use read-only commands substituting your real context/namespace:

```bash
kubectl --context management-cluster -n argocd get applicationsets
kubectl --context management-cluster -n argocd get applications
argocd app get catalog-lab --refresh
```

For ApplicationSet, check whether the generated Applications have the right names, sources, destinations, and policies. For App of Apps, inspect the parent manifests to confirm it emits the Applications, then inspect each child's status separately. For multi-source, inspect all source revisions and combined manifests.

The expected outcome is being able to explain the management chain; you do not need to modify live resources or delete a component just to test cascading effects.

## 16. Self-check

A team wants to deploy `catalog` across 20 clusters, each with its own values. They plan to put 20 sources into one Application, then add three independent backing services into the same list for bootstrapping. They also want deleting one entry to delete the corresponding workloads and wait for all components to become ready in YAML order.

Propose a better design:

1. What is the right Application unit, and which inputs does each instance need?
2. How do generators/templates handle the repetitive part?
3. Do the backing services need separate Applications, permissions, and lifecycles?
4. Is a bootstrap layer needed, and who should manage that layer?
5. What must be designed outside the pattern to handle ordering and deletion lifecycles?

You complete this lesson when you choose patterns by **input relationships, Application cardinality, and permissions/lifecycles to manage**, while identifying where to inspect each reconciliation loop. Your GitOps structure then reflects the real system and remains operable during changes or incidents.