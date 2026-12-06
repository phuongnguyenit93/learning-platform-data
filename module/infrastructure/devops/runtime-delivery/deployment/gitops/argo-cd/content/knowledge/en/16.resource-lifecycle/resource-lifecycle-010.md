# Handing Over Resources to Another Application or Management System

Resource handover means transferring reconciliation accountability while keeping control over running objects' lifecycles. The typical goal is preserving name, namespace, UID, and data while changing the managing Application or tool. Copying manifests into a new repository alone does not complete handover; merely changing tracking annotations does not transfer configuration source, write permissions, or incident ownership either.

A sound workflow has three clear parts: prepare the receiver, stop the old writer within the exact scope, then confirm the receiver manages existing resources. During the transition window there may be a brief period without GitOps reconciliation, yet there should never be two configuration sources competing over the same state.

## 1. Define What Is Being Handed Over

The Kubernetes identity to preserve is described by cluster, API group, kind, namespace, and name. UID distinguishes an intact object from a same-named object that was deleted and recreated. [Kubernetes: Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

Example:

```text
Cluster: training-cluster
Group: core, i.e. empty group
Kind: ConfigMap
Namespace: handover-lab
Name: handover-demo
Pre-handover UID: read from API, never invented
```

Two manifests with the same ConfigMap name but different destination namespaces are two different objects. Renaming an Application can keep resource identity; changing `metadata.name`, namespace, or target cluster is usually a different change requiring a separate plan.

Several accountability layers must be separated:

| Layer | Question to Answer |
|---|---|
| Desired state source | Which repository, chart, values, overlay, or state/config is authoritative? |
| Application/controller | Who renders, diffs, and issues apply operations? |
| Resource tracking | Which Application/installation does Argo CD associate the object with? |
| Field ownership | Which managers govern specific fields via the API? |
| Dependent lifecycle | Which owner references, finalizers, or operators can create/delete the object? |
| Operational permissions | Who can still sync, prune, delete, or trigger related pipelines? |
| Data and service | Is keeping the object enough to preserve data, endpoints, and availability? |

Not every layer needs to change at once. For instance, moving between two Applications inside one Argo CD instance may change tracking while keeping the same controller field manager. Moving to Terraform or Helm adds state/release models and the target tool's adoption rules.

## 2. Conditions to Maintain Throughout the Transition

This lesson applies the following practical conditions:

1. **Preserve exact object identity.** Do not allow unintended name, namespace, or prefix/suffix changes.
2. **Keep functional configuration unchanged on initial adoption.** Separate handover from image upgrades, selector edits, storage adjustments, or chart refactoring whenever possible.
3. **Maintain only one primary reconciliation source for the migrating scope.** Controllers like HPA may still manage agreed fields; what must be avoided is two conflicting desired sources writing the same config fields.
4. **Ensure no unplanned deletion paths from the old side stay active.** Check prune, Application deletion, ApplicationSet, and parent Applications.
5. **Prove the receiver manages the resource.** Correct tracking, explainable diff, preserved UID, and one controlled test change applied.
6. **Have stop points and rollback plans.** Know what to do if adoption fails or unexpected changes occur.

These conditions matter more than squeezing every step into one commit. Multiple commits and a short operational window keep every intermediate state easy to inspect.

```mermaid
flowchart LR
    A[A managing] --> B[Prepare B, do not sync yet]
    B --> C[Stop writer A and keep resources]
    C --> D[B adopts with verification]
    D --> E[Confirm B, retire old source]
```

## 3. Pre-Handover Inventory

Build a list beyond just top-level resources visible in the Application tree:

| Info Group | Examples to Record |
|---|---|
| Old Application | Namespace/name, UID, project, source, revision, destination |
| Application generator | Standalone, ApplicationSet, parent Application, bootstrap, or pipeline |
| Policies | Automated sync, self-heal, prune, sync options, finalizers |
| Direct resources | Group/kind/namespace/name, UID, contents to preserve |
| Dependent resources | ReplicaSets/Pods, PVCs, operator-generated objects, or off-cluster assets |
| Tracking | Method, instance label key, installation ID if present |
| Receiver | Source path, chart version, values, destination, and needed API permissions |
| Service criteria | Endpoint, replica, data, or read checks suited to the service |

Do not export Secrets or sensitive data into general reports just to build an inventory. Record identities and verification evidence per system policy; data needing backup should use appropriate storage and access controls.

### Inspect Rendered Manifests, Not Only Input Files

Sides A and B may use different tools yet render the exact same object. Conversely, two directories that look alike may differ in output due to Helm release name, Kustomize name prefix, namespace transformer, build options, or Application parameters.

When comparing, focus on:

- List of resource identities.
- Fields meaningful to workloads and data.
- Labels and selectors that must match.
- Immutable fields risking recreation by the target tool.
- Retention/deletion policies and hooks with side effects.

Do not use a raw live dump as a desired manifest without stripping API/controller-managed fields such as `status`, UID, or managed fields. Those are observational evidence, not automatically inputs to re-apply.

## 4. Tracking and Field Ownership Are Not the Same Ownership

Argo CD can track via annotation, label, or both. With annotation tracking, `argocd.argoproj.io/tracking-id` holds the Application link and resource identity. With label tracking, the configured key and Application name must also be reviewed. [Argo CD: Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Handing over A to B can cause tracking metadata to be updated by the controller on B's first sync. Do not make manually editing annotation strings the adoption procedure. Editing metadata before disabling A can even cause both sides to interpret the same object differently.

Meanwhile, `metadata.managedFields` tracks managers per field. Server-Side Apply has conflict resolution and field ownership transfer mechanics. Inspect the receiver's actual apply configuration; do not treat a conflict-free sync as proof no ownership change occurred. [Kubernetes: Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Do not wipe `managedFields`, force `--force-conflicts`, or turn on replace/force just to get past the first step. Those actions can alter field ownership or recreate objects. If the receiver needs to overwrite a field managed by HPA, an operator, or another tool, decide responsibility for that field first.

### When the Application Name Changes but Helm Release Must Stay

Argo CD uses Helm to render charts; lifecycle is managed by Argo CD, which does not mean a live Helm release object exists. When changing Applications, inspect `releaseName` and chart output. Letting the default release name follow the new Application name can alter resource names or labels unintentionally during handover.

Argo CD documentation also warns that tracking instance labels can interact with chart selectors when the release name differs from the Application name. Thus, keeping `releaseName` alone is not enough: compare rendered manifests and live metadata under the installation's tracking method. [Argo CD: Helm and Helm Release Name](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

## 5. Stopping the Old Side Within the Exact Scope

### Handing Over an Entire Application

If all of A's resources are being handed over and A is standalone, one way to terminate A while keeping resources is non-cascade delete:

```bash
argocd app delete source-app --cascade=false
```

The Application is deleted and deployed resources stay under the non-cascade choice. Do not use cascade delete for an in-place handover goal. [Argo CD: App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Beforehand, address whatever generates A. If an ApplicationSet or parent Application still generates A, manually deleting A can cause it to be recreated. Disabling automated sync on A also does not prevent manual syncs and can be overwritten by an upper controller; pausing must happen at the appropriate configuration source. [Argo CD: Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Handing Over Only a Subset of Resources

Do not delete all of A when A still manages other resources. A plan may include:

1. Add required retention policies to the exact migrating resource set, apply, and verify live before removing them from A's desired state.
2. Pause related writers during the transition window.
3. Remove the exact resource set from A's source while keeping the rest valid.
4. Verify A does not prune or accidentally clean up the transitioning set.
5. Let B adopt management per the reviewed plan.
6. Confirm B manages properly and A no longer declares that set, then restore reconciliation for what A still keeps.

`Prune=false` and `Delete=false` address two distinct deletion paths. Both may be needed during a transitional state depending on the plan. They do not block indirect deletion if an external Namespace or owner is deleted, and do not replace stopping writers. [Argo CD: Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Propagate protection annotations live first. Adding an annotation and deleting the file in the same commit does not guarantee the live resource received it. After handover, B decides long-term policy; do not let temporary retention options become forgotten permanent defaults.

## 6. `FailOnSharedResource` During an Intentional Adoption Pass

`FailOnSharedResource=true` stops sync when detecting a resource already applied by another Application. By default, Argo CD can apply the current Application's manifest even if another Application already applied the resource. [Argo CD: Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

During handover, understand this situation: A was non-cascade deleted, yet the resource still carries A's tracking metadata. B may encounter `SharedResourceWarning` from that metadata. Source code compares tracking Application on the live object against the Application under evaluation; that warning does not prove Application A is still active. [Argo CD reconciliation source](https://github.com/argoproj/argo-cd/blob/stable/controller/state.go).

However, do not see a warning and disable the guard out of habit. Verify:

- Resource identity matches the handover inventory.
- Old Application and its generator genuinely stopped per plan.
- No other writer or Application also claims the resource.
- B's manifest renders the right object with reviewed functional changes.
- B's sync scope contains no resources outside the approved adoption list.

In the single-ConfigMap lab, we allow one adoption pass with the guard explicitly turned off, then turn it back on after tracking moves to B. That is a scoped exception in the exercise. On multi-resource Applications, an Application-level option can widen scope beyond expectation; review the entire sync set rather than treating it as an exception for a single warning line.

## 7. Lab: Migrating a ConfigMap from A to B

This lab migrates an entire standalone Application within **the same Argo CD installation**, preserving the ConfigMap and its UID. No workloads consume the ConfigMap, no Secrets exist, and no Namespaces/PVCs/CRDs or shared resources need cleanup.

### 7.1. Prepare Git and Two Applications

Target namespace `handover-lab` already exists and is not among resources managed by A or B. Project `training` and registered cluster `training-cluster` are prepared. Replace URLs and environment names with real values.

Suggested layout:

```text
bootstrap/
  source-application.yaml
  target-application.yaml
lab/
  handover-source/
    configmap.yaml
  handover-target/
    configmap.yaml
```

Initially, both `configmap.yaml` files contain identical functional configuration:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: handover-demo
  namespace: handover-lab
  labels:
    training.example.com/lab: handover
data:
  message: "Keep this object and its data during handover"
```

Do not put tracking annotations or instance labels in these two manifests. B will adopt the same object rather than creating a differently named ConfigMap.

Application A in `bootstrap/source-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: handover-source-lab
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: training
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/handover-source
  destination:
    name: training-cluster
    namespace: handover-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Application B in `bootstrap/target-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: handover-target-lab
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: training
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/handover-target
  destination:
    name: training-cluster
    namespace: handover-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Neither has automated sync. Bootstrap manifests sit outside Application resource paths and are created via the lab bootstrap workflow; no parent Application or ApplicationSet auto-syncs them.

You may create B to inspect render/diff, but **do not sync B yet** while A remains the managing source. Creating an Application without automated sync is not permission to apply workloads.

### 7.2. Set Contexts and Verify Baseline A

Commands use Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-target
ARGO_CONTEXT=training-argocd
APP_NAMESPACE=argocd
TARGET_NAMESPACE=handover-lab
SOURCE_APP=handover-source-lab
TARGET_APP=handover-target-lab

argocd version --argocd-context "$ARGO_CONTEXT"
argocd app get "$SOURCE_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$SOURCE_APP" -o yaml
```

Verify destination, revision, path, sync policy, owner references, and finalizers. Record the installation's tracking method, instance label key, and installation ID if present. `CONTROL_CONTEXT` is the cluster storing Applications; `TARGET_CONTEXT` is the cluster deploying the ConfigMap—the two contexts need not point to the same cluster.

Once Git baseline is pushed to the repository, sync A:

```bash
argocd app diff "$SOURCE_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$SOURCE_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$SOURCE_APP" --sync --timeout 120 \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Diff should show only the lab ConfigMap. If permission errors, render errors, or other resources appear, stop to fix scope; do not enable force/replace to push past.

Record initial UID and data:

```bash
UID_BEFORE=$(kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o jsonpath='{.metadata.uid}')

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o yaml
```

Only non-sensitive data is present, so reading YAML in this lesson is fine. In real environments, do not make a habit of printing full contents of Secrets or ConfigMaps holding sensitive data.

### 7.3. Prepare B Without Allowing Writes

Inspect B's output and diff:

```bash
argocd app manifests "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app get "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

`app manifests` lets you inspect an Application's manifests; verify exact revision and source. [Argo CD CLI: app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Expect ConfigMap identity and `data.message` to match baseline. A shared-resource warning may appear because A currently manages the ConfigMap. That is why B is not synced yet and the guard remains enabled. `app diff` may return an exit code showing differences; read output rather than treating every non-zero exit code as a render error.

No failed sync needs to be forced to prove the guard works. The important evidence is knowing the current managing source and preventing two sides from applying simultaneously.

### 7.4. Terminate A While Keeping the ConfigMap

Confirm A manages only this lesson's ConfigMap, with no sync running and no other pipeline invoking sync during the transition window. Mark A's bootstrap source retired or remove it from subsequent apply workflows; prevent someone else from recreating A automatically.

Run non-cascade:

```bash
argocd app delete "$SOURCE_APP" --cascade=false --wait \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Read the name in the prompt before confirming. Afterward:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$SOURCE_APP"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o yaml
```

Expect A to return `NotFound`; the ConfigMap retains UID `UID_BEFORE`, unchanged data, and no `deletionTimestamp`. If the ConfigMap is deleting or gone, halt adoption to investigate; do not continue and call a recreated object an in-place handover.

During this gap, A no longer reconciles the ConfigMap. Keep the transition window explicit and avoid unplanned manual configuration edits.

### 7.5. Permit B's Exact Adoption Pass

Refresh B to read the latest state:

```bash
argocd app get "$TARGET_APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

If a tracking warning referencing A remains, verify A's name matches inventory and A is truly gone. If the warning names a different Application or different resource, stop and investigate. Do not assume every ownership warning is stale metadata from this lesson.

In B's bootstrap manifest, update just the option:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=false
```

Record the change through the lab's Git workflow, then re-apply the **reviewed Application B manifest** to the management cluster. Using the example layout:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  apply -f bootstrap/target-application.yaml
```

This only updates Application B, not applying the ConfigMap directly from your workstation. Confirm B remains manual sync, on the right path, with only one ConfigMap in adoption scope.

Sync B, without prune and without force/replace:

```bash
argocd app sync "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$TARGET_APP" --sync --timeout 120 \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

B applies the desired manifest and writes tracking according to installation configuration. Do not strip tracking labels/annotations before syncing; do not edit `managedFields` to erase traces of the old source.

### 7.6. Verify B Adopted the Same Object

```bash
UID_AFTER=$(kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o jsonpath='{.metadata.uid}')

if [ "$UID_BEFORE" != "$UID_AFTER" ]; then
  printf '%s\n' 'STOP: ConfigMap UID changed; investigate recreation before continuing'
  exit 1
fi

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o yaml

argocd app get "$TARGET_APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app resources "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Expectations:

- UID stays unchanged; `resourceVersion` may change because metadata updated.
- ConfigMap retains exact namespace/name and baseline data.
- Tracking represents B per effective method; installation ID still matches the installation.
- B lists the ConfigMap in its resources, reconciliation status is explainable, and no unexpected ownership warnings remain.
- A was not recreated by another source.

Once verified, put `FailOnSharedResource=true` back into B's bootstrap manifest, apply that exact manifest, and refresh/sync B once more. If the guard still flags a shared resource, read the current warning; do not leave the guard disabled to mask an incomplete handover.

### 7.7. Make One Small Change to Prove the New Source Works

Edit only `data.message` in **B's path**:

```yaml
data:
  message: "Managed by the target Application after verified handover"
```

Commit/push, review B's diff, then manually sync. Re-read ConfigMap and UID:

```bash
argocd app get "$TARGET_APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o yaml
```

Now `message` updates from source B while UID remains unchanged. Do not edit files in A to create a conflicting change. The old source remaining in Git history is fine; what must be ensured is that it is no longer used as a write source for this ConfigMap.

### 7.8. Wrap Up the Lab

Record baseline revision and adoption revision, before/after UIDs, tracking result, guard exception during transition window, and evidence the guard was re-enabled. Decide whether to keep B for further study or clean up lab resources intentionally.

If cleaning up, verify B still manages only this lesson's ConfigMap, then use cascade delete to clean up the exact scope. Do not recreate A to delete a ConfigMap managed by B. Update bootstrap sources and lab files per repository process so a retired write source is not recreated.

## 8. Handing Over to Another Argo CD Installation

Do not apply the same-instance lab verbatim across two installations. Add these checks:

- Target cluster credentials and permissions for the receiving installation are properly scoped.
- Tracking method, instance label key, and installation ID of both installations are understood.
- Old installation and its Application generators cannot continue syncing or cascade-deleting resources.
- Repositories, credential references, config management tools, and render versions are equivalent.
- Application namespace and Application naming conventions per installation config are checked.

Installation ID helps distinguish installations sharing a cluster, yet it is not a lock blocking other writers. When IDs differ, the receiver not reporting a shared resource is not enough to prove the old source stopped writing. Require proof the old source stopped plus independent inventory, rather than relying on a single warning type. [Argo CD: Installation ID](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/#installation-id).

Do not change instance-wide `installationID` or tracking method just to move one Application without assessing all other Applications. That is an operational change broader than handing over one set of resources.

## 9. Handing Over to Helm, Terraform, or Another Controller

### Direct Helm

An Application using a Helm source does not automatically equal an existing stateful Helm release. Argo CD renders charts and manages lifecycle; before using Helm CLI to take over, design release name/namespace, chart version, values, output, and ownership metadata per your Helm version.

Some Helm versions offer `--take-ownership`; documentation notes it bypasses Helm annotation checks to adopt existing resources. This is not proof the chart is compatible or the operation makes zero changes. Inspect diff/render, upgrade rules, and recovery plans rather than copying that flag as a default step for every handover. [Helm: upgrade](https://helm.sh/docs/helm/helm_upgrade/).

### Terraform

Terraform requires linking real resources to resource addresses in state and matching configurations. Import support, import IDs, and update behavior depend on provider/resource type. Importing does not replace inspecting the plan; avoid importing the same object into multiple addresses or multiple states outside design. [Terraform: import command](https://developer.hashicorp.com/terraform/cli/commands/import).

Workflow must ensure state is protected and properly locked, providers target the right cluster/namespace, config does not require replace, and only then allow the new source to apply. Do not delete running objects to "fix" import or mismatched plans.

### Operators or Controllers Using Server-Side Apply

Read adoption mechanics, field managers, and the scope of fields the controller will manage. A new Custom Resource may cause an operator to recreate differently named objects, overwrite parts of config, or attach new owner references/finalizers. That is a lifecycle change requiring assessment, not merely changing apply tools.

If field conflicts occur, decide which fields belong to the new controller and which remain with HPA/existing operators. Force conflict is a real field-ownership transfer with actual impact, not a harmless check bypass. [Kubernetes: Conflict resolution and transferring ownership](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

## 10. Rolling Back According to Actual State

| State When Incident Occurs | Way Forward Before Continuing |
|---|---|
| B prepared, A still managing and not stopped | Keep B unsynced, fix manifests/permissions, or cancel B's plan |
| A retired, B not yet applied | Keep resources as-is; A can be restored from recorded source after confirming B made no writes |
| B adopted management, UID and data intact | If rolling back, execute controlled reverse handover: stop B before letting A re-adopt |
| B made unintended config changes | Stop further writes, identify actual fields and revision, prepare restorative change with diff |
| Object deleted/recreated or data altered | Switch to appropriate recovery workflow; editing tracking metadata does not restore old objects or data |

Do not turn A back on immediately while B can still sync or prune. Rolling back a Git source does not revoke write permissions, state, or finalizers of the new system. Rolling back must account for Application generators and cleanup policies just like the forward move.

## 11. Signs Requiring Stopping and Investigating

| Sign | Possible Cause to Inspect |
|---|---|
| UID changed during adoption | Delete/recreate, replace, or another tool intervened |
| B wants to create new namespace/name | Different destination, render prefix/suffix, Helm release name, or namespace transformer |
| `SharedResourceWarning` names an unplanned Application | Incomplete inventory or real overlapping management |
| ConfigMap/Deployment alternates between two values | Old source or pipeline has not stopped |
| Source Application reappears | ApplicationSet, parent Application, or bootstrap still generates it |
| Source stuck `Terminating` with cascade finalizer | Entered resource deletion path; assess state before adopting |
| B reports Synced yet unexpected fields changed | Check apply strategy, field ownership, ignore differences, and admission mutation |
| After switching Applications, Service loses endpoints | Check instance label, selectors, and chart output |

## 12. Check Your Understanding

**1. Do two manifests with the same `metadata.name` but different namespaces hand over the same object?**

No. Target identities differ; the receiver may create a new object. Compare cluster, group/kind, namespace, and name.

**2. A was non-cascade deleted yet B still sees an ownership warning; does that mean A is definitely still writing?**

No. Old metadata may remain on the resource. Verify A's source stopped and check exact resource scope before permitting adoption.

**3. Does an unchanged UID prove service suffered no disruption?**

No. It proves that Kubernetes object was not recreated. You must still verify Pods, endpoints, data, and service behavior per handover scope.

**4. Is disabling self-heal enough to stop all writes from A?**

No. Manual syncs, automated syncs on source changes, retries, or upper controllers must still be addressed. Stop the exact write source and terminate A as designed.

**5. Should you have B adopt management at the same time as upgrading charts or changing storage?**

Separate them whenever possible. An equivalent baseline helps spot handover errors and provides a clearer rollback point. Make functional changes after the receiver is verified.

Handover is complete when the old source no longer makes unplanned changes, the receiver manages existing resources accurately, and evidence confirms configuration, UID, data, and operational accountability. New tracking is part of that evidence, not the entire transfer.
