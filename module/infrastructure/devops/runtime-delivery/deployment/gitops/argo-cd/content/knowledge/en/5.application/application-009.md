# Choosing Application Scope by Resource Ownership and Lifecycle

## Lesson Objectives

After this lesson, you will be able to determine which resources should belong to the same Application, distinguish configuration owners from resource consumers, separate differing lifecycles, and evaluate the impact of sync, prune, or Application deletion.

This lesson belongs to the **Application** chapter of the `DEVOPS_ARGO_CD` module. Application boundaries define the scope within which a Git change is reconciled and operated, so they must be chosen based on real responsibilities and lifecycles rather than folder layout or YAML file count alone.

## 1. An Application Is an Operational Boundary

An Application connects a manifest source with a Kubernetes destination and associated policies. When choosing its scope, you select a set of resources to observe, synchronize, authorize, and lifecycle-manage together.

For example, the Application `catalog-prod-east` might manage:

```text
Deployment/catalog-api
Service/catalog-api
ConfigMap/catalog-config
Ingress/catalog-api
```

This set typically shares an owning team and release cadence. However, a shared Namespace, a database holding long-lived data, or a multi-team operator may call for different management decisions.

The key question is:

> If this Application is updated, retired, or deleted, which resources should genuinely change together under that same decision?

One Application does not have to map 1:1 to a repository, a namespace, or a Pod. Nor is there a rule requiring every microservice to use the exact same Application split.

## 2. Distinguish Three Types of Ownership Relationships

| Relationship | Question | Example |
| --- | --- | --- |
| Organizational responsibility | Which team approves changes and owns incidents? | The catalog team approves API configuration |
| Configuration control source | Which Application/controller manages the object or field? | Argo CD manages Deployment; HPA manages replica count by design |
| Kubernetes owner/dependent | Which objects are linked via Kubernetes lifecycle mechanics? | ReplicaSet owns the created Pods |

Argo CD supports resource tracking via annotations or labels depending on configuration. Tracking links resources to an Application; it does not mean every workload has a Kubernetes `ownerReference` pointing directly to the Application. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

A team consuming a resource does not necessarily own that resource. For instance, many services share an ingress controller, yet each service Application should not manage the ingress controller's Deployment.

Clarify ownership at both the object level and the field level. A clean Application boundary can still hit conflicts if manifests pin `replicas` while an autoscaler continuously changes that field.

## 3. Start from Owner and Release Unit

A sensible grouping brings together resources that share:

- The party responsible for reviewing and operating them.
- Release cadence or environment promotion flow.
- Compatible permission and destination requirements.
- Similar sync and recovery policies.
- Expectation of being retired together at end of lifecycle.

| Design question | If answers diverge sharply |
| --- | --- |
| Who approves changes? | Consider splitting so permissions reflect responsibility |
| Are they released and rolled back together? | Consider separating independent cadences |
| Do they live and die together? | Consider separating longer-lived resources |
| Do they share cluster and permission scope? | Design matching destinations/projects |
| Should failure in one part block the rest? | Re-evaluate synchronization scope |

These are decision criteria, not a rigid formula forcing a separate Application for every difference. Splitting too finely also increases relationships, configs, and operational coordination overhead.

## 4. Example Scope Split for a Product

Suppose an e-commerce system has catalog, checkout, a database, and shared platform components:

```mermaid
flowchart TD
    PLATFORM[Platform team] --> FOUNDATION[Per-cluster foundation Application]
    FOUNDATION --> NS[Namespaces and baseline policies]
    FOUNDATION --> OPER[Operators, CRDs, or shared services]
    CATALOG[Catalog team] --> CA[Per-env catalog Application]
    CA --> CW[Catalog Deployment, Service, ConfigMap]
    CHECKOUT[Checkout team] --> CH[Per-env checkout Application]
    CH --> CHW[Checkout Deployment, Service, ConfigMap]
    DATA[Data team or responsibility] --> DB[Database and data management scope]
    CA -.->|Uses| DB
    CH -.->|Uses| DB
```

This diagram illustrates one possible design, not a mandate to always isolate databases into a separate Application. Decisions depend on actual ownership, the controller managing data, and recovery capabilities.

| Group | Typical resources | Reason to consider shared scope |
| --- | --- | --- |
| `catalog-dev` | Catalog dev workloads and private config | Single release cadence for the catalog team |
| `checkout-dev` | Checkout dev workloads and private config | Can release independently |
| `cluster-platform` | Cluster-wide shared components | Platform team governs permissions and lifecycle |
| `data-services` or fitting data scope | Database and storage declarations per design | Longer lifecycle than a single app deployment |

A catalog API change should not accidentally carry permission to upgrade cluster-wide operator CRDs when those two belong to separate decisions.

## 5. Shared Resources Need One Clear Source of Control

Resource identity depends on cluster, group/kind, namespace (if namespaced), and name. Two files in two separate repositories can still describe the exact same live object.

Conflict example:

```text
Application catalog-prod:
  ConfigMap shared-settings in namespace shop-prod

Application checkout-prod:
  ConfigMap shared-settings in namespace shop-prod
```

If two Applications manage the same object, syncing one can overwrite configuration expected by the other. Even if current contents match, lifecycle and ownership remain ambiguous.

Design options:

- Place the shared object in a single scope managed by its true owner; consuming apps reference it through standard Kubernetes mechanisms.
- Create separate objects with distinct identities when configurations do not need to be a single shared object.
- Reuse templates/bases to generate distinct per-environment resources rather than having multiple Applications own one object.

Reusing configuration code and sharing a single live resource are two different things. Two different namespaces can hold ConfigMaps with the same name while remaining independent objects.

Argo CD provides an option to detect and fail sync when encountering a resource already belonging to another Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

This option is a useful safeguard where appropriate, though it does not divide ownership for you. [FailOnSharedResource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

## 6. Namespaces and Cluster-Scoped Resources Have Broader Blast Radius Than Application Names

### Shared Namespaces

When multiple Applications run in the same namespace, decide who manages the Namespace object, `ResourceQuota`, `LimitRange`, and shared policies.

A service Application can deploy into a platform-prepared namespace without owning the Namespace object's lifecycle. Setting `destination.namespace` also does not mean the Application manages every resource inside that namespace.

If an Application manages a Namespace object and that Namespace is deleted, the impact extends beyond resources you considered unique to that service Application. Deletion boundaries must therefore be evaluated at the namespace level, not only by listing workload files.

### Cluster-Scoped Resources

CRDs, ClusterRoles, or StorageClasses do not belong to a namespace. Placing them in the source of `catalog-dev` does not confine their impact to catalog dev.

Such resources typically require broader permissions and change processes than an individual app. They can be separated into a platform scope when owners, upgrade cadence, or blast radius differ from team workloads.

A single Application can contain both namespaced and cluster-scoped resources when permitted. Technical validity does not automatically make it a good operational boundary.

## 7. Deployment Lifecycle Differs from Data Lifecycle

Deployments can usually be recreated from Git. Database data or persistent storage often cannot be recreated from the same YAML alone.

For example, a team may want to delete a demo environment while keeping data for investigation, or replace an application without replacing its database. Bundling everything into a single deletion cycle means retiring a workload can drag along unapproved data deletion.

Clarify separately:

- Who owns PVCs, database custom resources, and backup configurations?
- Who is authorized to decide data deletion?
- How long must data persist after the workload Application is retired?
- How will StorageClass/PV reclaim policies and data controllers handle deletion?
- Has the restore procedure been tested and verified?

Kubernetes has distinct PVC/PV lifecycles and reclaim policies. For provisioners supporting `Delete`, releasing/deleting a claim can trigger deletion of underlying storage assets; `Retain` behaves differently. Always read the actual configuration. [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Separating a data Application is an organizational tool, not a substitute for backups or a guarantee against deletion. Align policies across Argo CD, Kubernetes, and operators/storage providers.

## 8. Distinguish Pruning from Application Deletion

Distinguish two events:

| Event | Question |
| --- | --- |
| Resource disappears from desired manifests | Should the corresponding live object be pruned? |
| The Application object itself is deleted | Should its managed resources be cascade-deleted? |

Pruning is governed by sync requests/policies and related options. Application deletion also involves deletion mode and finalizers. An Application carrying `resources-finalizer.argocd.argoproj.io` can perform cascading deletion of managed resources. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Example resource annotation requiring dedicated retention settings:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
```

This excerpt illustrates two separate choices: preventing pruning and preventing cleanup during the corresponding Application deletion flow. They do not shield a resource from every deletion path, such as direct commands or deleting its containing namespace. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Do not use retention annotations to paper over unclear ownership. If a resource survives after an Application disappears, someone must clearly continue managing, monitoring, and eventually handling it.

For critical resources, confirmation steps before deletions can be designed per version capabilities and processes. Such decisions must be paired with concrete permissions and accountability.

## 9. AppProjects Help Enforce Permission Boundaries

AppProject groups Applications and can restrict repositories, destinations, resource kinds, and application operation permissions. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Example boundaries:

```text
Project catalog-team:
  trusted sources of the catalog team
  allowed catalog namespaces on permitted clusters
  needed workload resource kinds

Project platform:
  platform sources
  cluster-scoped resources per role
  appropriate operators and reviewers
```

If one Application contains both one team's Deployment and cluster-wide RBAC managed by another team, granting least-privilege permissions for both responsibilities becomes difficult. Separating Applications under appropriate projects makes the permission model far clearer to explain.

However, a project does not create a shared lifecycle transaction across its Applications. Deleting one Application does not automatically delete all Applications in the same project. Nor should UI restrictions be assumed to replace Kubernetes RBAC of Argo CD's identity on the target cluster.

## 10. Choosing Application Granularity: Avoid Over-Bundling or Over-Fragmenting

### Over-Bundling

A single Application holding an entire platform and all services can cause:

- Huge diffs where identifying who should review each part is hard.
- Broader permissions than any single team needs.
- Sync or deletion policies that poorly fit heterogeneous resources.
- One failing component obscuring overall synchronization status.
- Coupled release and rollback decisions across independent teams.

### Over-Fragmenting

Turning every ConfigMap, Service, or Deployment into its own Application can increase:

- Source/destination configs and policies to maintain.
- Dependencies needing coordination.
- Statuses and operations operators must monitor.
- Risk of out-of-step updates between resources that genuinely belong together.

A helpful starting point is a workload unit with a clear owner, environment, destination, and lifecycle. Split further where genuine differences in permissions or lifecycles exist, rather than splitting by file count.

Grouping multiple resources in one Application also does not create an "all-or-nothing" database transaction. A sync can partially succeed and partially fail; application design must tolerate transitional states.

## 11. Inter-Application Dependencies Must Be Modeled and Operated

For instance, a service Application may require an operator/CRD beforehand, or a Secret provisioned by a secrets manager. Splitting scope clarifies ownership without eliminating dependencies.

Decide:

- Which platform prerequisites must be ready first?
- How are those prerequisites verified?
- If a dependency is upgraded or temporarily unavailable, how does the workload behave?
- Who coordinates breaking compatibility changes?

Sync phases and waves order resources within a sync per configuration. Do not assume two independent Applications automatically form a system-wide dependency graph simply because they live in the same repository. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

ApplicationSet generates multiple Applications from a template, yet each generated Application still has its own resources and reconciliation loop. Multiple sources combine inputs for a single Application; it is not a general way to merge unrelated applications into one lifecycle. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

## 12. ApplicationSet and Parent Applications Extend Lifecycle Scope

With an ApplicationSet, generated Applications may carry an `ownerReference` to the ApplicationSet along with configured finalizers. When generator output changes or the ApplicationSet is deleted, child Applications and workloads can be affected. `preserveResourcesOnDeletion` is an option concerning retaining workloads, not preserving every Application object across all deletion paths. [ApplicationSet Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Similarly, a parent Application managing child Application manifests can prune them when the parent source removes their declarations and policy allows. Downstream effects depend on each child Application's lifecycle configuration.

Always trace the full management chain:

```text
Parent management source
  → ApplicationSet or parent Application
    → child Application
      → workload resources
        → dependent resources and data
```

Do not evaluate only permission to delete a Deployment. Permission to alter generator data or a parent layer's source can impact many child scopes simultaneously.

## 13. Evaluate a Boundary with a Decision Matrix

Before creating or splitting an Application, build a table:

| Resource/group | Owner | Change cadence | On workload deletion? | Required permissions |
| --- | --- | --- | --- | --- |
| Catalog Deployment/Service | Catalog team | Per catalog release | Usually cleaned up with service | Catalog namespace |
| Catalog-private ConfigMap | Catalog team | Per config/release | Usually cleaned up with service | Catalog namespace |
| Shared Namespace | Platform | Per environment | Not tied to one service | Namespace create/delete |
| Shared Operator/CRD | Platform or dedicated team | Per platform upgrade | Not cleaned up with catalog | Cluster-scoped |
| PVC/database | Designated data owner | Per data plan | Follows separate retain/delete decision | Data resource permissions |

This is an example for discussion. Whenever one row differs significantly from the rest, consider whether it warrants a separate scope, distinct policy, or different management mechanism.

A clear decision answers: **who edits, who approves, who syncs, who can delete, and who recovers**. If answers conflict, tidy folder names will not fix the underlying problem.

## 14. Changing Existing Boundaries

Moving a resource from Application A to Application B is not just moving a Git file. Argo CD also tracks resources, history, pruning policies, and existing live objects.

A handover plan should cover:

1. Inventory resource identities and dependents.
2. Identify the new managing source/team after migration.
3. Evaluate prune, finalizers, and data policies before removing from the old source.
4. Plan how to stop managing on the old side and adopt on the new side without triggering conflicting reconciliation loops.
5. Verify permissions, desired manifests, and tracking after handover.
6. Verify data, service availability, and rollback path.

No single command sequence is safe for every migration: Namespaces, CRDs, PVCs, and Deployments carry different consequences. Shared-resource detection options may also require resolving ownership before the new Application adopts the resource.

During scope splits, keep organizational management changes separate from application configuration changes. Changing object names, namespaces, images, and owners all at once makes evaluation much harder.

## 15. Design Exercise

An Application currently contains a frontend, an API, Namespace `shop-prod`, a database operator CRD, and a PVC holding data. The frontend is released daily by the web team; the API is released independently by the commerce team; the operator is upgraded by platform; data must survive after retiring the frontend.

Propose:

1. Which resource groups share an owner and lifecycle?
2. Which scope should the Namespace and CRD belong to?
3. Who should be authorized to decide retaining/deleting the PVC and underlying data?
4. If the frontend Application is deleted, which objects should be affected?
5. Which dependencies need coordination after splitting?
6. Which policies should be reviewed before migrating existing resources to new Applications?

A reasonable approach might separate web, commerce, and platform, and design dedicated data responsibility or matching policies. What matters is demonstrating clear justification for permissions and lifecycles—not hitting a fixed number of Applications.

You complete this lesson when you can choose Application boundaries by **ownership, permissions, release cadence, and delete/retain expectations**, while identifying dependencies that still require coordination. Clear boundaries make diffing, syncing, and incident response in GitOps far easier to reason about.
