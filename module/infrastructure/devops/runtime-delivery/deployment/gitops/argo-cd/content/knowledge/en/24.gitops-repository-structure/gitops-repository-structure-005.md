# Distinguishing App of Apps and ApplicationSet by Application Generation Source

App of Apps and ApplicationSet can both create multiple Applications, but they use two different mechanisms. With App of Apps, a parent Application renders and syncs child Application objects like ordinary resources. With ApplicationSet, a dedicated controller pulls parameters from generators, applies a template, and manages the generated set of Applications.

Distinguishing them properly tells you which source to edit, which controller will rewrite a child Application, and which changes can create or delete apps. This is also the foundation for organizing GitOps repositories, controlling bootstrap permissions, detecting drift, and managing lifecycles.

Avoid oversimplifying this as "App of Apps is static, ApplicationSet is dynamic." App of Apps can use Helm or Kustomize to render an Application list; ApplicationSet can use a static List generator. The key distinction is the input source, the transformation step, and the actor reconciling the Applications.

## 1. Two Flows for Creating Applications

### App of Apps: Applications Are Output Resources of a Parent Application

~~~mermaid
flowchart LR
    G["Git: YAML / Helm / Kustomize"] --> R["Render parent Application source"]
    R --> C["Child Application manifests"]
    C --> P["Application controller syncs parent"]
    P --> A["Child Applications exist"]
    A --> W["Application controller syncs each child's workload"]
~~~

The parent Application points to a path containing Application YAML or configuration that renders them. The parent uses the exact same source, diff, and sync mechanisms as a normal Application.

There is no separate `AppOfApps` kind. It is a pattern using `kind: Application`.

Example:

~~~text
root-app
    → payments-dev Application
    → payments-prod Application
    → reporting Application
~~~

The source can list each child manifest or use Helm values/loops to generate them. The number of hand-written files is not what defines the pattern.

### ApplicationSet: Generators Produce Parameters, Templates Create Applications

~~~mermaid
flowchart LR
    I["List / Git inventory / cluster Secret / SCM API"] --> G["Generator and selectors"]
    G --> V["Parameter sets"]
    T["ApplicationSet template"] --> S["ApplicationSet controller"]
    V --> S
    S --> A["Generated Applications"]
    A --> W["Application controller syncs workloads"]
~~~

Example:

~~~text
Cluster generator:
    west → name/server/labels
    east → name/server/labels

Template:
    Application for one cluster

Result:
    payments-west Application
    payments-east Application
~~~

The ApplicationSet controller manages Application objects. It does not replace the Application controller in syncing Deployments, Services, or ConfigMaps of applications. [ApplicationSet integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

You do not "sync an ApplicationSet" as a workload operation like `argocd app sync`. When an ApplicationSet CR is created/updated, the controller reconciles generators, templates, and policies. Generated Applications have their own sync cycles.

## 2. Comparison by Generation Source and Control Loop

| Aspect | App of Apps | ApplicationSet |
|---|---|---|
| Primary control object | Parent Application | ApplicationSet CR |
| Direct input | Parent source renders Application manifests | Generators provide parameters, template defines Application structure |
| Who manages child Applications? | Application controller when parent syncs | ApplicationSet controller according to policy |
| Generation tools | YAML, Helm, Kustomize, or suitable source tools | List, Cluster, Git, PR, SCM, and supported generators |
| Changing child list | Update parent source output and sync parent | Update generator/template input or inventory |
| Fixed list | Possible | Possible, e.g., List |
| Data-driven input | Possible via appropriate workflow/rendering | Generators reconcile corresponding sources |
| Workload sync | Child's own operation/policy | Child's own operation/policy |
| Child management link | Argo CD resource tracking for parent | Owner reference to ApplicationSet and controller logic |
| Child edit/delete limits | Parent sync/prune/resource policies | `applicationsSync`, ignore/preserve fields, and controller settings |
| Combination | Root can manage ApplicationSet | Set can be managed by root |

A folder containing 50 Application YAML files is not enough to call it App of Apps. There must be a parent Application actually managing that output. If a pipeline applies 50 files directly, that is a different workflow.

A YAML file listing 50 environments is also not enough to call it App of Apps. If that is `generators.list.elements`, it is an ApplicationSet input.

## 3. Which Source Is Responsible for a Field?

### With App of Apps

Suppose root's source is:

~~~text
bootstrap/children/
├── payments-dev.yaml
└── payments-prod.yaml
~~~

To change `payments-prod`'s namespace, edit the child manifest or the data/template rendering that child. After publishing the source, root needs to sync per its operation/policy to update the child Application.

Editing a live child can create drift against root output. A subsequent sync may overwrite the field. If using ignore differences, understand both diff and sync behavior; do not assume ignoring diff prevents all overwrites.

### With ApplicationSet

Suppose a List element supplies the namespace:

~~~yaml
generators:
  - list:
      elements:
        - environment: prod
          namespace: payments
~~~

Template usage:

~~~yaml
destination:
  namespace: '{{.namespace}}'
~~~

To change the namespace, update the element or element-producing source and update the ApplicationSet object via its owning source. If the namespace is hardcoded in the template, edit the template. If it comes from a cluster label, that label is a privileged deployment input.

Editing a live child can be overwritten by ApplicationSet if policy permits updates and no corresponding exception exists.

### Trace the Field Before Editing

Know where the field originates:

~~~text
Hand-written child manifest
Root Helm values/Kustomize patch
ApplicationSet template
Generator parameter set
Cluster metadata or API inventory
Exceptions permitting live edits
~~~

Reading the child's live YAML alone is usually insufficient to identify the ultimate controlling source.

## 4. Generating Applications, Syncing Workloads, and Health Are Three Separate Things

Both models can create Applications while workloads still fail due to Git, source path, project, target permissions, API version, image, or runtime.

Check in sequence:

~~~text
Was the Application created properly?
    → are desired source/destination right?
    → did workload sync succeed?
    → do resources and services reach health?
~~~

### Syncing Root Does Not Automatically Sync Every Child

Root can be Synced because child Application manifests match Git. A child remains OutOfSync because its workload has not been synced yet.

If the child has autosync, it may start on its own cycle. If the child does not have autosync, a separate operation or orchestration mechanism is needed.

ApplicationSet is similar: a successful generation/update condition does not mean all workloads in the set are Healthy.

### Tree Health Must Be Designed

Do not assume root's health is the logical AND of all descendants. Argo CD documentation notes that built-in health assessment for `argoproj.io/Application` is no longer a default since a past change; if using App of Apps and sync waves for orchestration, evaluate version-appropriate customization. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Waves on child Applications pertain to resource ordering during root sync. To wait for a child's workload to become healthy at a new revision, you need a gate reflecting that revision's sync/health. The order in which Application CRs are written is not a cross-application deployment transaction.

With ApplicationSet, Progressive Syncs/RollingSync is a separate orchestration feature when supported by your version and configuration. It does not come automatically merely from using a Cluster generator.

## 5. Lab: Two Generation Sources, Four Separate Namespaces

The lab uses the same ConfigMap workload for both models, but separates namespaces to avoid overlapping ownership:

| Generation source | Application | Workload namespace |
|---|---|---|
| App of Apps | aoa-dev | aoa-dev |
| App of Apps | aoa-prod | aoa-prod |
| ApplicationSet | set-dev | set-dev |
| ApplicationSet | set-prod | set-prod |

The names dev/prod are lab names only, not instructions to target production.

### Prerequisites

Needed:

- Argo CD lab with the ApplicationSet controller.
- Test repo readable by Argo CD.
- Four namespaces bootstrapped.
- Project `workloads-lab` permitting the exact repo, target, namespaces, and ConfigMap kind.
- Project `bootstrap-lab` for admin-managed sources and Application CRs in the management namespace.
- Appropriate target permissions.
- The set's `create-update` policy confirmed effective.
- No other automation writing the four Applications.
- Initial examples do not have autosync enabled.

Permission to write Applications/ApplicationSets in the Argo CD namespace is sensitive. A bootstrap project restricting kind does not automatically restrict every field inside child Applications. Bootstrap sources must be governed and reviewed.

Repo tree:

~~~text
comparison-lab/
├── workload/
│   └── configmap.yaml
├── app-of-apps/
│   └── children/
│       ├── aoa-dev.yaml
│       └── aoa-prod.yaml
├── application-sets/
│   └── workload-factory.yaml
└── bootstrap/
    └── aoa-root.yaml
~~~

Do not unintentionally place the root manifest inside root's own source.

Illustrative repo URL is `https://github.com/example/argo-pattern-comparison.git` and branch `main`. Replace the URL before practicing. Tracking a branch makes change cycles easier to observe; for controlled releases, pin revisions according to plan.

### Shared Workload

`workload/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: delivery-demo
data:
  version: "one"
~~~

The manifest does not hardcode a namespace; each Application picks its own namespace. The ConfigMap verifies generation source and sync, not HTTP service runtime.

## 6. Branch A: Parent Application Renders Children

### Two Application Manifests in Git

`app-of-apps/children/aoa-dev.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: aoa-dev
  namespace: argocd
  labels:
    lab.example.com/pattern: app-of-apps
spec:
  project: workloads-lab
  source:
    repoURL: https://github.com/example/argo-pattern-comparison.git
    targetRevision: main
    path: workload
  destination:
    server: https://kubernetes.default.svc
    namespace: aoa-dev
~~~

`app-of-apps/children/aoa-prod.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: aoa-prod
  namespace: argocd
  labels:
    lab.example.com/pattern: app-of-apps
spec:
  project: workloads-lab
  source:
    repoURL: https://github.com/example/argo-pattern-comparison.git
    targetRevision: main
    path: workload
  destination:
    server: https://kubernetes.default.svc
    namespace: aoa-prod
~~~

Neither child enables automated sync. The lab does not declare a resources finalizer yet; still inspect live state before deleting because the system or an operator may have changed it.

### Root Application

`bootstrap/aoa-root.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: aoa-root
  namespace: argocd
spec:
  project: bootstrap-lab
  source:
    repoURL: https://github.com/example/argo-pattern-comparison.git
    targetRevision: main
    path: app-of-apps/children
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
~~~

The root project must allow the source and kind `argoproj.io/Application` in the management namespace. Child projects are not automatically inherited from root.

Commit/push sources, then create and sync root:

~~~bash
kubectl --context=argocd-lab apply -f bootstrap/aoa-root.yaml

argocd app diff aoa-root
argocd app sync aoa-root
~~~

Expected to create `aoa-dev` and `aoa-prod`, while workloads do not necessarily exist yet:

~~~bash
kubectl --context=argocd-lab -n argocd \
  get applications -l lab.example.com/pattern=app-of-apps

kubectl --context=argocd-lab -n aoa-dev get configmaps
kubectl --context=argocd-lab -n aoa-prod get configmaps
~~~

Sync each child:

~~~bash
argocd app sync aoa-dev
argocd app sync aoa-prod

kubectl --context=argocd-lab -n aoa-dev get configmap delivery-demo
kubectl --context=argocd-lab -n aoa-prod get configmap delivery-demo
~~~

Evidence to record: root sync creates Applications; child sync creates ConfigMaps following the lab workflow.

### Replacing YAML with Helm/Kustomize Is Still App of Apps

You can render the same two Applications from a chart or kustomization:

~~~text
Values/patches in source
    → renderer generates Application CRs
    → root syncs the Application CRs
~~~

That is still App of Apps. Templates or loops do not turn a source into an ApplicationSet. Always inspect renderer output rather than looking only at input values.

## 7. Branch B: Generator and Template Create Children

`application-sets/workload-factory.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: workload-factory
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - environment: dev
            namespace: set-dev
          - environment: prod
            namespace: set-prod
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'set-{{.environment}}'
      labels:
        lab.example.com/pattern: applicationset
    spec:
      project: workloads-lab
      source:
        repoURL: https://github.com/example/argo-pattern-comparison.git
        targetRevision: main
        path: workload
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

The parameter list lives directly inside the object. There is no separately written Application manifest per element.

Preview, then apply:

~~~bash
argocd appset generate application-sets/workload-factory.yaml -o yaml

kubectl --context=argocd-lab \
  apply -f application-sets/workload-factory.yaml
~~~

Expect the controller to generate `set-dev` and `set-prod`. No root sync operation is needed for each element to become an Application once the set is applied.

Inspect conditions and owners:

~~~bash
kubectl --context=argocd-lab -n argocd \
  get applicationset workload-factory -o json |
  jq '.status.conditions // []'

kubectl --context=argocd-lab -n argocd \
  get applications -l lab.example.com/pattern=applicationset -o json |
  jq '.items[] | {
    name: .metadata.name,
    ownerReferences: .metadata.ownerReferences,
    source: .spec.source,
    destination: .spec.destination,
    finalizers: .metadata.finalizers
  }'
~~~

Owner references must point to the set's exact UID. Policies in YAML must be checked against effective controller policies/overrides.

Sync workloads separately:

~~~bash
argocd app sync set-dev
argocd app sync set-prod

kubectl --context=argocd-lab -n set-dev get configmap delivery-demo
kubectl --context=argocd-lab -n set-prod get configmap delivery-demo
~~~

Four identically named ConfigMaps sit in four namespaces without ownership contention.

## 8. Test Changing Workload vs Changing Application List

### Changing Only Workload Source

Update the ConfigMap:

~~~yaml
data:
  version: "two"
~~~

Commit/push, then refresh and inspect diff:

~~~bash
argocd app get aoa-root --refresh
argocd app diff aoa-root

argocd app diff aoa-dev
argocd app diff set-dev
~~~

Expected model behavior:

- Root may remain Synced because the Application manifests did not change.
- The set needs no added elements/template edits for children to see the changed workload branch.
- Children tracking `main` detect that the desired ConfigMap differs from live.
- Without autosync, children must be synced to update.

If children pin a SHA, new commits on main are not picked up automatically. You must update `targetRevision` at the right control source: the child manifest or the set template/input.

### Adding a Child

With App of Apps:

1. Add child manifest or rendering data.
2. Preview output.
3. Have root sync per workflow.
4. Inspect the new child and sync its workload.

With ApplicationSet List:

1. Add a List element.
2. Update the set object through its owning source.
3. The controller generates the child.
4. Inspect the new child and sync its workload.

If you only commit the List YAML to Git while the set object is manually applied with no root/automation managing it, the commit will not update the live set automatically. You must know the set's writer.

With Cluster/PR generators, cluster membership or PRs can change the child set without changing the template. Those runtime inputs must be controlled and observed. [Generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/).

### Editing a Live Child

| Modified object | Loop that can restore desired state |
|---|---|
| Root's child Application | Root diff/sync per configuration |
| Application generated by set | Set reconciliation per update policy and ignore/preserve rules |
| Workload resource | Child Application sync/self-heal |

Disabling child autosync does not stop root or the set from modifying the child's spec. Stopping root sync does not stop children that have their own automation. [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 9. Shrinking Input Sets and Deletion Policies

### App of Apps

When a child is no longer in root's output:

- The child is no longer a desired resource of root.
- A root sync with prune can delete the child.
- Without prune, the child may remain depending on the operation/policy.
- The child's finalizer governs workload cleanup when the child is deleted.

Disabling child prune is not general protection against root deleting the child Application object.

### ApplicationSet

When a generator stops producing a child:

- A policy permitting delete can cause the set to delete the child.
- `create-update` shields the child from shrinking-set deletion if effective.
- Retained children can still sync workloads per their old spec.
- Deleting the set itself also triggers Kubernetes garbage collection via owner references; blocking shrinking-set deletion does not block all deletion paths.

| Removed input | Configuration | Expected result |
|---|---|---|
| Child dropped from root output | Root sync without prune | Child may remain |
| Child dropped from root output | Root sync with prune | Child may be deleted |
| Child dropped from generator | `create-update` effective | Child preserved from shrink deletion |
| Child dropped from generator | Policy allows delete | Child may be deleted |

"App of Apps always deletes, ApplicationSet always preserves" is a false conclusion. You must read the policies and deletion actors.

If testing in the lab, pick only one child, record its UID/finalizer, verify the right namespace, and decide whether to retain/delete the workload. The App of Apps branch has not declared a child finalizer; the set chose preserve resources. Read live state before acting, then inventory remaining resources.

## 10. Ownership and Deletion Chains

### App of Apps

~~~text
Root Application
    --Argo CD resource tracking/sync/prune-->
Child Application
    --resources finalizer if present-->
Workload
~~~

Do not assume root has Kubernetes ownerReferences to every child. Argo CD resource tracking differs from native garbage collection.

### ApplicationSet

~~~text
ApplicationSet
    --ownerReference and controller-->
Generated Application
    --resources finalizer if present-->
Workload
~~~

The Application's ownerReference to the set is not a direct ownerReference from remote workloads to the set. Argo CD manages the workload step through the Application.

`preserveResourcesOnDeletion` adjusts the resources finalizer mechanism on Applications generated by the set. It does not make the set read-only and does not prevent all child deletion. [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Inspect actual finalizers and deletion timestamps. Do not bulk-strip finalizers just to clear terminating states; doing so can leave workloads unmanaged.

## 11. Combining Them: Root Managing ApplicationSet

~~~mermaid
flowchart TD
    G["Governed bootstrap Git"] --> R["Root Application"]
    R --> S["ApplicationSet CR"]
    I["Inventory / cluster labels / Git / API"] --> S
    S --> A["Generated Application A"]
    S --> B["Generated Application B"]
    A --> W1["Workload A"]
    B --> W2["Workload B"]
~~~

Here:

- Root manages the set manifest.
- The set controller manages generated Applications.
- The Application controller manages workloads.

Example repo tree:

~~~text
bootstrap/render/
├── appproject.yaml
└── application-set.yaml
inventory/targets/
workloads/payments/
~~~

If root renders AppProjects/ApplicationSets as well, this is a bootstrap layer managing control-plane resources; it is not strictly a pure App of Apps consisting only of child Applications.

### One Child Should Not Have Two Writers

Avoid:

~~~text
Root source contains Application payments-prod
    while simultaneously
ApplicationSet also generates Application payments-prod
~~~

Both sides can write source, destination, labels, or sync policy. One controller overwriting the other's output makes drift and ownership hard to explain.

When combining them, root should manage the set, not simultaneously manage duplicates of children generated by that set.

If Helm renders an ApplicationSet containing Go Templates, there are two templating layers. Inspect root output to verify expressions meant for the set remain intact and were not mishandled by Helm. Check output at each layer.

### Stopping Root Does Not Stop the Factory

Once the set exists, external generator inputs can keep changing. Disabling root autosync only affects one update path for the set manifest; it does not automatically stop the set controller.

Children can also continue syncing workloads even if root/set do not change. Each control loop needs its own hold/stop mechanism during incidents.

## 12. Permissions of the Application-Generating Source

### App of Apps

Someone editing the root source can affect:

- Child projects.
- Repo/path/revision.
- Destinations.
- Sync policies/finalizers.
- Which new Applications are bootstrapped.

Merge rights to the root source must be governed like bootstrap privileges. Argo CD documentation emphasizes strict review, especially for child projects. [Cluster bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

### ApplicationSet

Someone editing sensitive templates/inputs can affect similar fields. Inventory or cluster labels that can select overly broad projects can exceed intended boundaries.

Considerations:

- Pin project/destination when input editors are not authorized to choose them.
- Schema, allowlists, unique names, and create/delete set previews.
- Write permissions on sets, inventory, and cluster metadata.
- Argo CD RBAC, AppProjects, and target authorization.
- Do not put real credentials in public inputs.

A set does not automatically register clusters, create target namespaces, or grant target permissions just because a generator mentions them. That bootstrap requires a separate mechanism. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 13. Choose Based on Data Source and Responsibility

| Need | Starting direction |
|---|---|
| Small catalog, children vary widely, admin lists explicitly | App of Apps can be simpler |
| One Application pattern deployed to many clusters | ApplicationSet Cluster/List/Git fits well |
| PR-lifecycle previews | ApplicationSet PR with clear permissions/cleanup |
| Git chart rendering specialized bootstrap Applications | App of Apps remains valid |
| Changing inventory, standardized template | ApplicationSet reduces duplication and manages membership |
| Git manages the ApplicationSet definition | Root Application manages the set |
| Health/business-based rollout gates | Design orchestration separately; do not infer from parent-child tree |
| Strong isolation | Design sources/projects/credentials/instances and verify |

App of Apps does not become an anti-pattern just because a list rarely changes. ApplicationSet does not become overkill just because a List is static. Choose based on where data is generated, ownership, and reconciliation mechanics.

The bootstrapping docs cover ApplicationSet with cluster labels and App of Apps depending on context. Do not turn recommendations into claims that one pattern is deprecated.

## 14. Investigate Using the Right Source and Controller

| Symptom | App of Apps | ApplicationSet |
|---|---|---|
| Child has not appeared | Root render/source/project/sync | Generator/selector/template/condition/policy |
| Child was overwritten | Root output and sync run | Template/input/update policy/ignore rules |
| Child exists but workload missing | Check child source/operation/policy | Same: check child source/operation/policy |
| Parent looks healthy but workload fails | Child health/sync and gates | Set conditions differ from workload health |
| Child vanished after input changed | Root output/prune/finalizer | Generator set/delete policy/owner reference |
| Parent paused yet workload still changes | Independent child automation | Independent child automation |
| Child count dropped unexpectedly | Which manifest disappeared from root output? | Did generator error or succeed returning incomplete/empty set? |

Evidence-gathering workflow:

1. Identify the child by name/UID.
2. Inspect owner references and tracking metadata.
3. Find the controlling source of the field.
4. Check rendered output or params/template.
5. Check effective controller/policy.
6. Separate Application changes from workload operations.
7. Check deletion timestamp/finalizers before restoring.
8. Confirm desired revision after remediation.

Do not edit multiple places until drift stops. Identify the single responsible source per field and close temporary exceptions with verification.

## 15. Migrating Between the Two Models

Moving from App of Apps to a set is transferring Application management ownership, not just changing YAML format.

~~~text
Inventory Applications/resources
    → build template/inputs for equivalent output
    → preview names/projects/sources/destinations
    → prepare write freezes and deletion policies
    → withdraw children from old source without accidental pruning
    → establish new source per verified semantics
    → verify owner/tracking/spec
    → restore automation
    → clean up old config
~~~

You must evaluate adoption/update behavior for your version. Do not assume a set adopts any Application with the same name regardless of owner, project, or policy. Renaming a child to avoid conflict can create a new Application managing the old workload.

Migrating in reverse must handle owner references and garbage collection risks from the old set. Deleting the set does not guarantee children stay; preserving resources does not mean preserving Applications.

Rehearse in a lab with non-critical resources. Evidence includes Application UID, owner/tracking, source/destination, finalizers, and resource identities before/after.

## 16. Lab Criteria and Cleanup

The lab passes when you demonstrate:

1. Root sync generates children from Application manifests.
2. Set controller generates children from params/template.
3. Children sync workloads via separate operations.
4. The two groups do not overlap in ownership.
5. Changing workload source differs from changing the Application list.
6. Root Synced / healthy set condition does not substitute for workload evidence.
7. You know whether to edit root source, template, or generator input.
8. You can explain policies and deletion chains.
9. Combining root managing a set creates no duplicate writers.
10. Bootstrap/input permissions are controlled.

Before cleanup, inventory the four ConfigMaps and Application finalizers. Decide whether to retain or delete workloads, then act within scope while connectivity and permissions remain active. Resources retained after Applications are gone must be cleaned up deliberately.

Do not delete the `argocd` namespace to clean up the lab. Do not delete root/set before understanding child lifecycles. Clean up sources or automation so they do not recreate manually deleted objects.

## 17. Self-Check Questions

1. Why does using Helm to render Applications not turn App of Apps into ApplicationSet?
2. At which reconciliation step does a static List differ from a list of child YAMLs?
3. What two sets are Root Synced and child OutOfSync comparing?
4. Which loops do changing workload source vs changing Application-generating source affect?
5. Why does removing an element not mean the child is always deleted?
6. How does resource tracking differ from ownerReferences pointing to a set?
7. Does disabling root autosync stop a set from pulling new inputs?
8. Why is permission to create Applications in the Argo CD namespace sensitive?
9. When combined, which object should root manage directly?
10. What must be verified before migrating a child to a new generation source?

## References

- [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/): App of Apps, source rendering, and bootstrap permissions.
- [ApplicationSet Integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/): roles of the two controllers.
- [Generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/): parameter sources.
- [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/): templates/inputs and authorization.
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): policies for modifying/deleting children.
- [ApplicationSet Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/): owner references/finalizers.
- [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/): Application health and bootstrapping.
- [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): workload sync loop.