# Understanding ownerReferences and the Deletion Chain When an ApplicationSet Disappears

## Objectives and Opening Scenario

An ApplicationSet is deleted from the cluster. A few seconds later, its child Applications disappear too, and some workloads in the destination cluster are cleaned up. In another scenario, the parent is gone yet the Applications remain, continuing to manage resources. Why do these two outcomes differ?

Two sequential mechanisms must be distinguished:

1. **Kubernetes garbage collection** uses `ownerReferences` to handle the ApplicationSet → Application relationship.
2. **The Argo CD application controller** uses the Application's `resources` finalizer to handle the resources managed by that Application.

These two mechanisms are not a single recursive deletion. They have different policies, timing, failure modes, and responsible actors.

This lesson falls within the scope of DEVOPS_ARGO_CD: using Git as the source of desired state, delivering to Kubernetes with Argo CD, and reconciling against the cluster. The goal is to accurately predict the impact when a parent disappears, retain exactly the components meant to be kept, and verify lifecycle behavior rather than just seeing a delete command return success.

After this lesson, learners will be able to:

- Read an Application's `ownerReferences` using the exact parent UID.
- Distinguish labels, owner references, and finalizers.
- Explain foreground, background, and orphan propagation at the right layer.
- Distinguish keeping an Application from keeping a workload.
- Understand the limits of `applicationsSync`, `preserveResourcesOnDeletion`, and `prune`.
- Practice all three deletion outcomes on disposable lab ConfigMaps.
- Investigate a parent or child stuck in pending deletion without blindly stripping finalizers.
- Assess risks when recreating a parent with the same name, losing cluster connectivity, or deleting a namespace.

Lab outcomes are expectations to be verified on the learner's own version and configuration. This lesson does not claim to have executed deletion operations on a specific cluster.

## 1. Reading the Ownership Chain Accurately

### 1.1. The ApplicationSet → Application Relationship

Applications created by the ApplicationSet controller typically carry an owner reference pointing to their parent:

~~~yaml
metadata:
  name: owner-demo-cascade
  namespace: argocd
  ownerReferences:
    - apiVersion: argoproj.io/v1alpha1
      kind: ApplicationSet
      name: owner-cascade
      uid: "<actual-parent-UID>"
      controller: true
      blockOwnerDeletion: true
~~~

The snippet above illustrates the shape; do not copy a UID manually into a manifest to fabricate management relationships.

Fields to understand:

| Field | Role |
|---|---|
| `apiVersion`/`kind` | Owner resource type |
| `name` | Owner name for identification |
| `uid` | Unique identifier of the specific owner object instance |
| `controller` | Marks the owner relationship acting as the controller |
| `blockOwnerDeletion` | Participates in foreground owner-deletion blocking under Kubernetes mechanics |

The UID is critical. An ApplicationSet deleted and recreated with the same name receives a new UID; matching names do not make it the exact same object.

Kubernetes uses `ownerReferences` for owner/dependent relationships and garbage collection, not labels as a substitute for that relationship. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

### 1.2. Labels Are Not Owner References

A label such as:

~~~yaml
app.kubernetes.io/part-of: owner-demo
~~~

helps locate and categorize objects. It does not cause Kubernetes to clean up objects when an ApplicationSet of the same name is deleted.

Conversely, removing that label does not prevent GC if the owner reference still exists. When inventorying children, use the parent UID and `ownerReferences`, not just label selectors.

### 1.3. The Application → Workload Relationship Usually Uses Another Mechanism

An Application may reside in the `argocd` namespace while its Deployments/ConfigMaps live in an application namespace or a remote cluster. Kubernetes does not support arbitrary cross-namespace or cross-cluster owner references.

Argo CD tracks resources via its tracking mechanism and performs cleanup via its controller and finalizer. Do not imagine that every remote Deployment holds a valid direct `ownerReference` pointing to an Application CR in the management cluster.

Inside the destination cluster, native Kubernetes ownership chains still exist, such as Deployment → ReplicaSet → Pod. When Argo CD deletes a Deployment, Kubernetes handles the Deployment's dependents under its own GC rules.

## 2. Two Controllers in the Deletion Chain

~~~mermaid
flowchart TB
    A[DELETE ApplicationSet] --> B[Kubernetes GC evaluates ownerReferences]
    B --> C[Application receives delete request if cascade applies]
    C --> D{Does Application have resources finalizer?}
    D -->|Yes| E[Argo CD cleans up managed resources]
    E --> F[Kubernetes and target controllers handle dependents/finalizers]
    F --> G[Argo CD finishes cleanup and removes finalizer]
    G --> H[Application disappears]
    D -->|No| I[Application can be deleted without Argo CD running this cleanup]
~~~

This diagram illustrates the basic case. Additional controllers/finalizers, resource retention policies, connectivity failures, and version-specific configurations can pause the chain or alter outcomes.

The ApplicationSet controller maintains Applications; Argo CD processes the resources of each Application. [ApplicationSet integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

You cannot conclude "parent is gone, so everything is clean." The parent can disappear before dependents and remote resources finish processing.

## 3. A Finalizer Is a Completion Condition, Not a Backup

### 3.1. The Resources Finalizer on an Application

Two common forms:

~~~yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
~~~

Or:

~~~yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io/background
~~~

When an Application is being deleted and holds the corresponding finalizer, the application controller deletes the resources managed by that Application using that mechanism. [Argo CD Application deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Do not combine both keys into one operational example without a reason. Inspect the live value and your release's documented semantics.

### 3.2. deletionTimestamp Indicates Deletion Has Been Requested

Kubernetes sets `metadata.deletionTimestamp` upon receiving a delete request for an object with finalizers. The object remains visible in a terminating state until all conditions are cleared.

A finalizer is a key recognized by a controller; it does not contain cleanup code itself. If the controller is down or cannot finish cleanup, the object stays pending. [Kubernetes finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

An object already marked for deletion cannot be "undeleted" by editing `deletionTimestamp`. Nor can you arbitrarily add new finalizers after that point. Do not delete an object hoping to add a retention finalizer later after seeing unintended effects.

### 3.3. Do Not Strip Every Finalizer Just to Clean Up the UI

Removing finalizers allows the object to disappear before cleanup finishes. If remote resources or data remain, they can lose their tracking owner.

Before any decision to remove a finalizer, determine:

~~~text
Which finalizer is holding the object?
Which controller is responsible?
Which cleanup steps have finished or remain unfinished?
Which resources and data are still live?
Who will manage what remains if the object disappears?
~~~

Do not use `metadata.finalizers: null` as a default action in lab exercises or incident runbooks.

## 4. Foreground, Background, and Orphan at the Parent Layer

### 4.1. Foreground

When deleting an ApplicationSet with foreground propagation, Kubernetes keeps the owner while processing dependents under GC rules. Dependents carrying `blockOwnerDeletion` that are known to GC can keep the owner from completing deletion.

If child Applications hold a finalizer waiting for Argo CD to clean up workloads, the parent can remain pending due to that relationship.

Do not assume foreground guarantees a strict linear ordering for every remote resource. It is a GC policy at one layer coordinating with other controllers.

### 4.2. Background

With background propagation, the owner can disappear first while GC processes dependents in the background. Any finalizers directly on the owner, if present, can still hold it pending.

The parent disappearing from the API does not prove Applications or remote workloads are gone. Check every layer against your pre-captured inventory.

### 4.3. Orphan

When deleting a parent with orphan propagation, the goal is to leave dependents behind rather than cascade-deleting them. For a basic lab:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset owner-orphan --cascade=orphan
~~~

Once completed, child Applications can remain, with the owner reference pointing to that parent handled according to orphan policy.

However, the `resources` finalizer on the child is not automatically removed just because the parent was orphaned. If a child carrying that finalizer is deleted later, its workload can still be cleaned up.

Child Applications also remain active Argo CD Applications. Auto-sync, manual sync, and other workload actions do not stop automatically when the parent vanishes.

Kubernetes documents foreground, background, and orphan propagation with specific conditions; check your cluster version. [Garbage collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

## 5. Do Not Confuse Propagation Across the Two Layers

There can be:

~~~text
ApplicationSet → Application:
  Kubernetes propagation policy of the parent delete request.

Application → workload resources:
  Resources finalizer and Argo CD deletion behavior.

Deployment → ReplicaSet/Pod:
  Kubernetes GC in the destination cluster.
~~~

For example:

- The parent is orphaned, so the Application remains.
- The Application still carries its `resources` finalizer.
- A week later, the Application is cascade-deleted.
- Argo CD cleans up the workload.

This outcome is completely consistent even though the initial parent deletion used orphan.

Similarly, running:

~~~bash
kubectl delete application owner-demo-orphan --cascade=orphan
~~~

does not automatically strip Argo CD's `resources` finalizer. Kubernetes orphan propagation on an Application delete request is not an option that disables finalizer-driven cleanup.

If your goal is to delete the Application while preserving the workload, use Argo CD's non-cascade mechanism or a properly reviewed finalizer workflow—do not infer behavior from similarly named flags in another tool.

## 6. Four Retention/Deletion Mechanisms to Distinguish

| Mechanism | Primary Effect | What It Does Not Guarantee |
|---|---|---|
| Delete parent with orphan | Retains dependent Applications under GC | Stopping sync or removing child finalizers |
| `applicationsSync: create-update`/`create-only` | Restricts controller actions on the child set per policy | Preventing all GC if the parent is deleted |
| `preserveResourcesOnDeletion` | Controls adding the `resources` finalizer via ApplicationSet | Keeping the Application, backing up data, or blocking other deletion paths |
| Child `automated.prune` | Deletes resources absent from source during sync | Determining cascade cleanup when the Application itself is deleted |

### 6.1. Verify Preservation on Live Children

Example:

~~~yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
~~~

This field belongs in `ApplicationSet.spec.syncPolicy`. It differs from a child Application's `template.spec.syncPolicy`.

Documentation states that `preserve: true` prevents adding the `resources` finalizer through that mechanism. For pre-existing children, controller policy, template finalizers, and version can affect reconciliation. Always inspect live children before concluding workloads are preserved.

Do not glance at a commit changing `preserve` to `true` and immediately delete the parent.

### 6.2. Policies Blocking Deletion Do Not Replace All GC

An ApplicationSet policy can prevent the controller from deleting Applications no longer generated. But when the parent is deleted, Kubernetes owner references follow a separate path.

Documentation covers workflows using a parent finalizer paired with appropriate delete policies and background propagation so the controller processes ownership before the parent vanishes; foreground has specific limitations. This is a design requiring preparation and pre-testing, not a reason to slap finalizers onto every parent mechanically. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

If the goal is to keep children during an intentional parent removal, explicit orphan plus post-operation inventory is usually the clearest approach in a basic lab.

### 6.3. Parent Finalizers Differ from Child Finalizers

The same `resources-finalizer` string can appear on different resource kinds depending on release features. Always verify the object kind and responsible controller.

Some deletion order configurations or controller policies require a parent finalizer to coordinate before the parent disappears. Do not strip a parent finalizer assuming it performs the same job as an Application finalizer.

When using Progressive Syncs or special deletion ordering, read the release-specific documentation and test cases. The lab below uses simple configurations that do not rely on those features.

## 7. Inventory Before the Parent Disappears

### 7.1. Capture Parent Identity

~~~bash
kubectl --context platform-lab -n argocd get applicationset owner-cascade -o yaml
~~~

Record namespace, name, UID, finalizers, `deletionTimestamp`, policy, and the Git source managing the parent.

If a management Application is auto-syncing the parent from Git, deleting it live may cause it to be recreated. Handle the authoritative source properly before an intentional parent removal.

### 7.2. Capture Children by UID

Labels speed up searches, but use UID to identify children accurately. Bash and `jq` example:

~~~bash
PARENT_UID=$(kubectl --context platform-lab -n argocd get applicationset owner-cascade -o jsonpath='{.metadata.uid}')

kubectl --context platform-lab -n argocd get applications -o json | jq --arg uid "$PARENT_UID" '
  .items[]
  | select(any(.metadata.ownerReferences[]?; .uid == $uid and .kind == "ApplicationSet"))
  | {
      name: .metadata.name,
      namespace: .metadata.namespace,
      ownerReferences: .metadata.ownerReferences,
      finalizers: .metadata.finalizers,
      deletionTimestamp: .metadata.deletionTimestamp,
      destination: .spec.destination,
      syncPolicy: .spec.syncPolicy
    }
'
~~~

Only proceed if the UID lookup succeeds and the UID is non-empty. In operational scripts, handle errors and store the full snapshot in a protected location.

Once the parent is gone, you can no longer fetch its UID from the API. That is why pre-operation snapshots—including child lists and related resources—are essential.

### 7.3. Capture Workloads and Data

For each child:

~~~text
Destination cluster and namespace:
Resources tracked by Argo CD:
Resources spawned by other controllers:
Is the Namespace itself managed by the Application?
PVCs/PVs, reclaim/retention policies, and backups:
External out-of-cluster resources:
Special delete/retention options:
Cluster connectivity health:
~~~

Do not capture only Deployments. Deleting a namespace or PVC can have data impacts far beyond what a lab ConfigMap demonstrates.

## 8. Lab: Three Deletion Outcomes on Disposable ConfigMaps

### 8.1. Preparation

Use a lab cluster without real data, working Argo CD/ApplicationSet controllers, and two contexts:

~~~text
Kubernetes: platform-lab
Argo CD: lab
Control namespace: argocd
~~~

Prepare a real repository containing `demo/config/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: owner-canary
data:
  purpose: applicationset-deletion-lab
~~~

Do not declare a namespace in the source manifest.

Pre-create three disposable namespaces:

~~~bash
kubectl --context platform-lab create namespace asg-cascade

kubectl --context platform-lab create namespace asg-orphan

kubectl --context platform-lab create namespace asg-preserve
~~~

If a name already exists, verify ownership and contents first; do not delete an existing namespace just to start over.

The `owner-lab` AppProject must allow the repository, lab cluster, all three namespaces, and the `ConfigMap` kind. Do not grant `Namespace` resource rights or the management namespace to the lab.

The lab parent must not be recreated automatically by another system during testing. Confirm controller policy; the cases assume suitable delete/update permissions and no special parent finalizers/logic beyond what was inspected.

### 8.2. Cascade Case Manifest

Save `owner-cascade.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: owner-cascade
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - caseName: cascade
            targetNamespace: asg-cascade
  syncPolicy:
    preserveResourcesOnDeletion: false
  template:
    metadata:
      name: 'owner-demo-{{.caseName}}'
      labels:
        app.kubernetes.io/part-of: owner-demo
        lab.example.com/case: '{{.caseName}}'
    spec:
      project: owner-lab
      source:
        repoURL: https://github.com/example/owner-lab.git
        targetRevision: main
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.targetNamespace}}'
~~~

Replace the URL with your real repository in both the source and project.

Create two copies for the other cases, adjusting only the listed values:

| File | Parent Name | `caseName` | `targetNamespace` | Preserve |
|---|---|---|---|---|
| `owner-cascade.yaml` | `owner-cascade` | `cascade` | `asg-cascade` | `false` |
| `owner-orphan.yaml` | `owner-orphan` | `orphan` | `asg-orphan` | `false` |
| `owner-preserve.yaml` | `owner-preserve` | `preserve` | `asg-preserve` | `true` |

The three children are named `owner-demo-cascade`, `owner-demo-orphan`, and `owner-demo-preserve`.

Auto-sync is left disabled to control deployment steps. In the lab, each namespace holds only its case's disposable ConfigMap.

### 8.3. Create and Sync All Three Cases

Apply each verified parent and inspect the children:

~~~bash
kubectl --context platform-lab apply -f owner-cascade.yaml

kubectl --context platform-lab apply -f owner-orphan.yaml

kubectl --context platform-lab apply -f owner-preserve.yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=owner-demo -o yaml
~~~

Verify owner UIDs and finalizers:

~~~text
owner-demo-cascade:
  Has owner reference to the right parent.
  Has resources finalizer per lab config.

owner-demo-orphan:
  Has owner reference to the right parent.
  Has resources finalizer per lab config.

owner-demo-preserve:
  Has owner reference to the right parent.
  Lacks resources finalizer due to the lab preserve setting.
~~~

If live state differs from expectations, stop before deleting and investigate. Do not patch finalizers on or off to force an outcome without explaining the cause.

Sync:

~~~bash
argocd app sync owner-demo-cascade --argocd-context lab

argocd app sync owner-demo-orphan --argocd-context lab

argocd app sync owner-demo-preserve --argocd-context lab
~~~

Verify the ConfigMap exists in all three namespaces before starting deletions. If the ConfigMap does not exist yet, subsequent cases lack evidence that cleanup occurred.

### 8.4. Case A: Delete Parent and Clean Up Workload

Snapshot parent UID, child, and ConfigMap first. Then:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset owner-cascade --cascade=foreground --wait=false
~~~

Observe:

~~~bash
kubectl --context platform-lab -n argocd get applicationset owner-cascade -o yaml

kubectl --context platform-lab -n argocd get application owner-demo-cascade -o yaml

kubectl --context platform-lab -n asg-cascade get configmap owner-canary
~~~

Expected behavior under lab config:

1. Parent receives deletion request.
2. Child is requested for deletion via owner relationship.
3. Application finalizer instructs Argo CD to clean up the ConfigMap.
4. Child and parent complete deletion once their respective conditions are satisfied.
5. Namespace `asg-cascade` remains because it was created separately, outside the child's source.

Do not rely on the display order of three read commands to infer a strict chronological sequence; processing is asynchronous. Record timestamps and events when needed.

### 8.5. Case B: Orphan Parent, Keep Application

Capture state, then:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset owner-orphan --cascade=orphan
~~~

Expected state:

~~~text
Parent owner-orphan is gone once deletion completes.
Application owner-demo-orphan remains.
Owner reference to the parent has been handled per orphan policy.
The child's resources finalizer still needs checking and may remain.
ConfigMap owner-canary in asg-orphan remains.
~~~

Inspect both the child and the ConfigMap to prove this, rather than checking only that the parent vanished.

If a child had auto-sync enabled, it could still act on workloads per its policy. In the lab auto-sync is off; this isolates the GC test from rollouts.

To demonstrate "delete Application while keeping workload" now that the parent is gone, you can use Argo CD's non-cascade path:

~~~bash
argocd app delete owner-demo-orphan --cascade=false --argocd-context lab
~~~

Confirm the right target at the prompt and inspect the ConfigMap again. Expect the Application to disappear while the ConfigMap stays behind.

Do not substitute `kubectl delete application --cascade=orphan` for the command above and treat both options as equivalent for Argo's `resources` finalizer.

### 8.6. Case C: Cascade Parent While Retaining Workload

For the preserve case—freshly created and verified to have no corresponding `resources` finalizer on the child:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset owner-preserve --cascade=background --wait=false
~~~

Expected state upon completion:

~~~text
Parent owner-preserve is gone.
Application owner-demo-preserve is garbage-collected via owner relationship.
ConfigMap owner-canary in asg-preserve remains.
Namespace asg-preserve remains.
~~~

This preserves the workload, not the Application. The remaining ConfigMap is no longer managed by that deleted child through that flow.

If resources are self-managed by other controllers, they keep their own lifecycles. Do not extrapolate from a ConfigMap that every PVC, cloud resource, or operator CR will behave identically.

### 8.7. Clean Up Remaining Lab Objects

After all three cases, inventory:

- Which parents/children remain.
- Which ConfigMaps remain as expected.
- Which namespaces belong strictly to the lab.
- Whether any unlisted resources were created.

Delete disposable ConfigMaps and namespaces only after confirming exact targets. Do not delete the `argocd` namespace or shared namespaces.

If a case failed expectations, preserve evidence and investigate before cleaning up; wiping everything erases failure clues.

## 9. Same Parent Name Does Not Mean Same UID

### 9.1. Recreating a Parent Does Not Cancel Old Deletion Requests

When an old parent is deleted and recreated with the same name, the new object gets a different UID. Children may still reference the old UID or already have a `deletionTimestamp`.

Do not expect re-applying the same YAML to clear a child's deletion request. Kubernetes does not "resurrect" an object pending deletion just because a new owner with the same name appears.

### 9.2. A Complex Ownership Transition May Occur

Depending on version and live state, the controller may have to handle identically named resources, orphans, or conflicts. Never manually patch UIDs to adopt children without assessing:

~~~text
Is the child pending deletion?
Does the old owner reference still exist?
Does the new parent intend to generate that exact child?
Does the live spec contain exceptions that must be kept?
Has the workload already been partially deleted?
Is another writer managing the child?
~~~

Recovering from an accidental deletion is an investigation task, not a single `kubectl apply`.

### 9.3. GitOps Can Recreate a Parent Unexpectedly

If Git still declares the ApplicationSet and a management Application has self-heal enabled, a live-deleted parent can be recreated. A new UID and new child set may appear while old resources are still cleaning up.

Before an intentional parent removal, handle the managing source and sync plan properly. Do not engage in repeated live deletes trying to "outpace" the controller.

## 10. Parent or Child Stuck Pending Deletion

### 10.1. Identify the Waiting Layer

| Remaining Object | What to Inspect |
|---|---|
| ApplicationSet | `deletionTimestamp`, parent finalizers, dependents, and delete policy |
| Application | `resources` finalizer, deletion operation, target cluster, remaining resources |
| Workload | Resource-type finalizers, dependents, target controller |
| Namespace | Remaining contents, namespace finalization, unavailable APIs |
| PVC/PV | Protection, retention/reclaim policies, and active usage |

Do not call every case "Argo CD is stuck." Kubernetes may be waiting on another operator's finalizer, or the target cluster may be unreachable.

### 10.2. Target Cluster Is Unreachable

The Application finalizer may require cluster access to clean up resources. If connectivity, credentials, or permissions were lost, cleanup may stall.

Do not unregister the cluster or delete its registration Secret to "unblock" the Application. Behavior for invalid destinations in some versions varies and can leave orphaned resources behind; it is not a general safe recovery procedure.

Restore observability/credentials properly, or build an owned cleanup plan. Explicitly document resources not yet confirmed deleted.

### 10.3. Child Resource Finalizers

A lab ConfigMap usually deletes trivially. In real systems, operator CRs, cloud resources, or PVCs can hold finalizers waiting on other tasks.

Inspect the responsible controller and its errors. Stripping the Application's finalizer may merely hide the management object while leaving underlying resources intact.

If a resource must be intentionally retained, use proper retention policies and verify via inventory rather than reflexively removing finalizers.

### 10.4. Inspection Order

An investigation sequence:

1. Snapshot objects, UIDs, and `deletionTimestamp`s.
2. Identify owner references and finalizers at every layer.
3. Cross-check policy and controller version.
4. Check connectivity, permissions, and responsible controllers.
5. List the exact remaining resources.
6. Determine which cleanup must finish or which retention is approved.
7. Touch finalizers only under an evidence-backed decision.
8. Re-verify both management and destination clusters.

Do not use `--force --grace-period=0` as a generic fix for finalizer chains. It does not perform pending cleanup work.

## 11. Data and Namespaces Beyond the ConfigMap Example

### 11.1. Namespaces Can Drag Along Non-Child Resources

If an Application manages a Namespace and that namespace is deleted, Kubernetes cleans up everything inside it via namespace deletion mechanics. Even resources configured for retention at the Application layer must be evaluated against namespace deletion paths.

Therefore, know whether a namespace was pre-created by the platform, by a child, or via `CreateNamespace`/metadata options. Do not assume ownership just because a namespace shares the Application's name.

### 11.2. PVCs and PVs Require Separate Decisions

Deleting a PVC can affect PVs and external storage depending on reclaim policy. Keeping the Application, keeping the workload, or keeping the PV are three distinct decisions.

Before acting on stateful applications:

~~~text
Are valid backups and tested restores in place?
Which PVCs can be deleted?
What is the actual PV reclaim policy?
How does StatefulSet retention behave?
Could namespace deletion touch data?
Who cleans up external out-of-cluster resources?
~~~

Do not apply "preserve is true, so data is safe" universally across systems.

### 11.3. Retained Resources Need a New Owner

If you remove an Application while keeping its workload, decide:

- Which tool or team monitors drift.
- Who updates or deletes the workload going forward.
- How long existing credentials and secrets stay valid.
- How to re-attach management if needed later.
- Which resources carry ongoing cost or critical data.

Orphaning is an intentional lifecycle state, not the end of operational responsibility.

## 12. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| Parent is gone means everything is clean | Cleanup is asynchronous and multi-layered |
| Removing a label prevents GC | GC relies on `ownerReferences` |
| A parent with the same name is the old owner | A new UID means a different object |
| Orphaning parent removes child finalizers | Two separate mechanisms |
| Disabling prune keeps workloads on Application delete | Cascade finalizer is a different path |
| `preserve: true` keeps the Application | It governs workload cleanup via the finalizer mechanism |
| `create-update` blocks all child deletions | GC upon parent deletion must be evaluated separately |
| Background always deletes objects immediately | Object-level finalizers can hold objects pending |
| Foreground guarantees every remote item deletes in desired order | Guarantees are scoped to each specific mechanism |
| Deleting owner references is a safe pause | Can alter ownership and lifecycle unexpectedly |
| Stripping finalizers equals cleanup | May skip cleanup and leave orphaned resources |
| Deleting a namespace is a simple app cleanup | Can wipe out resources and data outside the app's scope |

## 13. Report Template for Removing an ApplicationSet

~~~text
Goal:
  Keep Application or delete Application?
  Keep workload or clean up workload?
  Which data to retain?

Parent:
  Namespace/name/UID:
  Declarative source:
  Finalizers:
  Delete policy and related features:

Children:
  List of namespace/name/UID:
  Owner references:
  Resources finalizers:
  Active auto-sync/operations:
  Cluster/destination:

Plan:
  Parent propagation policy:
  Application handling:
  Workload/namespace/data handling:
  Owner of retained components:

Post-operation Evidence:
  Parent:
  Children:
  Workloads:
  PVCs/PVs and external resources:
  Blockers/pending cleanup:
~~~

The report must enable someone else to answer "what was kept and who manages it" without guessing from a delete command.

## 14. Self-Check Questions

1. Does Kubernetes use labels or `ownerReferences` to handle dependents when an owner is deleted?
2. Why does UID matter more than just the parent's name?
3. Does an Application in `argocd` hold valid direct owner references to every remote workload?
4. Which controller does the `resources` finalizer on an Application instruct, and to do what?
5. Does orphaning a parent automatically stop child auto-sync?
6. How do foreground and background at the parent layer differ from child finalizer choices?
7. Why does `kubectl delete application --cascade=orphan` not automatically disable Argo cleanup?
8. Does `preserveResourcesOnDeletion` retain the Application?
9. Why is `create-update` policy insufficient to bypass GC when the parent disappears?
10. Can you cancel `deletionTimestamp` by re-applying an object with the same name?
11. When a cluster loses connectivity, why shouldn't you unregister the cluster to unblock finalizers?
12. What information must be known before removing a finalizer?
13. How can namespace deletion change a decision to retain PVCs?
14. After orphaning, who is responsible for remaining workloads?

The lab succeeds when learners can predict and prove three outcomes: deleting a parent triggers workload cleanup, orphan preserves the Application, and deleting an Application retains the workload under verified configuration.

## Reference Documentation

Verify against your exact Argo CD/Kubernetes version and live policies, especially when using parent finalizers, deletion ordering, or advanced Application management features.

- [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)
- [Application deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/)
- [ApplicationSet controller integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/)
- [Kubernetes Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/)
- [Kubernetes Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/)
- [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
