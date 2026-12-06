# Distinguishing Pruning During Sync from Deleting an Application

In Argo CD, removing a resource from desired state and syncing with prune enabled is a different operation from deleting the `Application` object. The former continues the Application's lifecycle and aligns live resources with Git. The latter terminates the management object; whether deployed resources are cleaned up depends on the deletion method, finalizers, and retention policies.

This distinction is critical when retiring a service, restructuring a repository, handing over management rights, or preserving data. `automated.prune: false` does not mean resources will survive when an Application is cascade-deleted. Conversely, `Delete=false` on a resource does not prevent that resource from being pruned from a still-existing Application.

## 1. Two Operations, Two Questions

Let **D** be the set of desired resources rendered at the current revision, and **L** be the set of live resources associated by Argo CD with the Application. A helpful model for reasoning about pruning is:

```text
Prune candidates = resources in L that are no longer in D
```

This is a set model to explain intent, not the entire algorithm. Tracking, managed scope, sync options, resource policies, and API permissions still affect the outcome.

For example, Application `store-staging` manages a Deployment, a Service, and a ConfigMap. A new commit removes the ConfigMap:

- The Application still exists.
- The Deployment and Service remain in desired state.
- The live ConfigMap becomes an extraneous resource to evaluate.
- Syncing with prune can delete the ConfigMap if no blocking policy exists and the controller has permissions.

Deleting `store-staging` asks a different question: should management terminate and clean up the Application's resources, or only remove the Application object while keeping running workloads?

| Aspect | Pruning During Sync | Cascade Application Deletion | Non-Cascade Application Deletion |
|---|---|---|---|
| Primary target | Resource state during sync | `Application` object and controller-handled resource cleanup | `Application` object |
| Does Application still exist afterward? | Yes | No | No |
| Which resources are evaluated for deletion? | Managed resources no longer in desired state | Resources within the Application's deletion scope, even if still in Git | Does not instruct Argo CD to clean up workloads per the Application |
| Role of current Git state | Defines desired set for reconciliation | Resources still in Git can still be deleted under the Application lifecycle | Git stops reconciling automatically once no Application manages it |
| Core mechanism | Prune in sync operation or automated sync | Argo CD resource deletion finalizer | Removes resource cleanup lifecycle link when deleting Application |
| What to verify afterward | Resource list and sync status | Application is gone and which resources were deleted/kept | Application is gone, resources remain, and next accountable owner |

## 2. Pruning Is Part of Reconciliation

A commit deleting a manifest is not itself a Kubernetes resource deletion call. Argo CD must render desired state, compare it with live state, and execute sync according to policy.

With manual sync, the `--prune` flag enables deleting extraneous Application resources. Thus, the same revision can first be synced without cleaning up extraneous resources, and then synced with prune after reviewing scope. [Argo CD CLI: app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

```bash
# Sync desired resources; do not request prune in this pass
argocd app sync store-staging

# Can delete confirmed extraneous resources of the Application
argocd app sync store-staging --prune
```

The short examples above assume the context and Application namespace are already set correctly. The lab section below passes them explicitly.

### Automated Sync and Automated Prune Are Different

Illustrative configuration:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

`prune: false` does not enable automatic cleanup of extraneous resources. `selfHeal` serves to automatically fix drift against desired state, not as a substitute for the prune flag. Automated prune can be enabled with `prune: true`; `allowEmpty` controls whether automated sync with prune is allowed to proceed to an empty target set. [Argo CD: Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Those options are not a universal barrier against every deletion path. They do not prevent an authorized user from issuing a direct delete command to Kubernetes, and they do not govern cascading upon Application deletion.

If deleting or misconfiguring a path prevents manifests from rendering, distinguish a **desired-state generation error** from a **valid desired state with fewer resources**. Do not treat every repository error as proof Argo CD accepted an empty set. Read error conditions, revision, and render output before acting.

## 3. Deleting an Application and the Role of Finalizers

Argo CD can delete an Application with two explicit intents:

```bash
# Delete the Application and request cascade cleanup of managed resources
argocd app delete store-staging --cascade=true

# Delete the Application, keeping deployed resources
argocd app delete store-staging --cascade=false
```

The current CLI defaults cascade to enabled. In operational work, specify the value explicitly so readers of the command see the intent. `--propagation-policy` on the delete command accepts `foreground` or `background`. [Argo CD CLI: app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

### Argo CD Finalizer

An Application object may contain:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Or use the background variant:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io/background
```

When an Application is requested for deletion with this resource finalizer, the application controller performs the resource cleanup work. CLI cascade uses the finalizer mechanism; non-cascade handles avoiding resource cascade per Application. [Argo CD: App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Inspect **live metadata** before running `kubectl delete application`. You cannot infer the outcome merely from the command lacking the word `cascade`: an Application with a finalizer can still trigger Argo CD workload cleanup.

Conversely, without a resource cleanup finalizer, deleting the Application object via the Kubernetes API does not automatically instruct Argo CD to clean up all deployed resources. Other Kubernetes relationships, other controllers, and other finalizers must still be reviewed.

### A Finalizer Is Not Code Running Inside the API Server

Upon receiving a delete request for an object with finalizers, Kubernetes sets `metadata.deletionTimestamp` and retains the object while waiting for conditions to finish. The responsible controller performs the corresponding work and then removes its finalizer. Therefore, API acceptance of a delete command does not prove cleanup has finished. [Kubernetes: Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Example state requiring investigation:

```yaml
metadata:
  name: store-staging
  deletionTimestamp: "2026-11-30T09:00:00Z"
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

That is an Application in the middle of deletion, not a normal Application where you just click sync again. Do not treat manually deleting the finalizer as a default fix: it can skip cleanup work and leave managed resources behind.

## 4. Two Meanings of Cascade to Separate

Two layers are often conflated under the same word:

1. **Argo CD cleaning up the Application's resources.** This is performed by the application controller per finalizers and deletion policy.
2. **Kubernetes cleaning up dependents of a deleted resource.** For example, deleting a Deployment can remove ReplicaSets and Pods per `ownerReferences` and propagation policy.

```mermaid
flowchart TD
    A[Application delete request] --> B{Perform Argo CD cascade?}
    B -->|Yes| C[Controller identifies resources to clean up]
    C --> D[Send delete requests to target cluster]
    D --> E[Kubernetes handles finalizers and dependents]
    B -->|No| F[Keep workloads and terminate Application object]
```

Kubernetes foreground/background/orphan policies describe dependent handling via owner references. They do not replace the decision of whether Argo CD performs a cascade. [Kubernetes: Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Example misunderstanding to avoid:

```bash
kubectl delete application store-staging --cascade=orphan
```

That flag instructs Kubernetes regarding dependents of the Application object itself. It does not remove `resources-finalizer.argocd.argoproj.io` and is not an equivalent substitute for `argocd app delete ... --cascade=false`. If the Argo CD finalizer remains present, the controller still has work to process resources under that mechanism.

Similarly, `PrunePropagationPolicy=orphan` configures propagation when pruning extraneous resources. It does not mean "pruning leaves the pruned resource intact," nor does it decide whether workloads stay when deleting an Application.

## 5. `Prune=false` and `Delete=false` Protect at Different Moments

On a resource, you can declare:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
```

Under this option, the resource is not pruned when it becomes extraneous. The Application may remain `OutOfSync` because the resource still exists outside desired state.

Another configuration:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
```

This configuration requests retaining the resource during cleanup triggered by Application deletion. It does not mean forbidding pruning while the Application still exists. Both options can be combined with a comma in one annotation. [Argo CD: Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

| Annotation on Resource | When Removed from Desired State and Synced with Prune | When Deleting Application with Cascade |
|---|---|---|
| Neither option | Can be pruned | Can be cleaned up |
| `Prune=false` | Retained per prune policy | Can still be cleaned up |
| `Delete=false` | Can still be pruned | Retained per Application deletion policy |
| `Prune=false,Delete=false` | Retained per prune policy | Retained per Application deletion policy |

The table assumes an ordinary managed resource with no other retention mechanism or indirect impact from a parent resource. This is why the lab uses dedicated ConfigMaps rather than Namespaces, PVCs, or CRDs to demonstrate the matrix.

### The Annotation Must Be Present at the Right Moment

To add `Prune=false`, put the annotation in the manifest and sync while the resource is still in desired state; verify the live annotation, and only then remove the manifest in a subsequent change. Adding the annotation to a file and deleting that same file in the same commit does not make the annotation appear on the live resource.

Similarly, retaining a resource upon Application deletion requires ensuring `Delete=false` has been applied and observed on the resource prior to the delete request. Unsynced intent in Git is not proof the controller will read that policy on the live object.

### Keeping the Object Is Not Absolute Data Protection

For example, marking a ConfigMap `Delete=false` while allowing the Namespace containing it to be deleted can still lose the ConfigMap through Namespace cleanup. For volumes, keeping a PVC does not replace inspecting reclaim policy, the storage controller, and data backups.

Indirect deletion paths must be checked: Namespaces, owner references, operators, or off-cluster systems. An Argo CD option cannot forbid every subject authorized to delete Kubernetes objects.

## 6. Policies Requiring Confirmation

Besides full retention, two options require confirmation:

```yaml
# Wait for confirmation before pruning
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm
```

```yaml
# Wait for confirmation during cleanup on Application deletion
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Delete=confirm
```

They still apply at their respective moments. Approval is performed via UI/CLI or the `argocd.argoproj.io/deletion-approved` annotation on the **Application** with an ISO-formatted timestamp. [Argo CD: Resource Pruning With Confirmation and Resource Deletion With Confirmation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Inspect the exact list of pending resources and revision before approving. Do not treat confirmation as a static line to copy into templates for every deployment. If operating via CLI, check `argocd app confirm-deletion --help` for your running version and understand that Application-level approval has a scope that must be fully reviewed. [Official confirmation command source](https://github.com/argoproj/argo-cd/blob/stable/cmd/argocd/commands/app.go).

The `--yes` flag on the delete command skips the interactive CLI prompt; do not confuse it with an evaluation workflow for resources requiring `Prune=confirm` or `Delete=confirm`. The lab below omits confirmation options so keep/delete outcomes are easy to observe.

## 7. ApplicationSet and App of Apps Introduce an Upper Management Layer

An Application may be the output of an ApplicationSet or a resource managed by a parent Application. Before deleting manually, know whether an upper controller will recreate it or delete it upon a source change.

### ApplicationSet

Applications created by an ApplicationSet carry an owner reference back to the ApplicationSet. An ApplicationSet can configure:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: training-apps
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
  # generators and template configured separately as needed
```

This is an option in `spec.syncPolicy` of the **ApplicationSet**. It preserves deployed resources when Applications are deleted by preventing addition of the resource deletion finalizer via the ApplicationSet mechanism. Inspect actual finalizers on existing Applications, especially when changing settings on a running system. [Argo CD: Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Deleting an ApplicationSet with Kubernetes orphan propagation may keep child Applications, yet finalizers on each child Application must still be evaluated when those child Applications are deleted later. Do not treat orphaning one layer as a guarantee that resources are preserved across all layers.

Additionally, policies restricting ApplicationSet from updating/deleting Applications and policies preserving workloads solve different parts. To genuinely stop management, adjust the generator or corresponding authoritative source; manually deleting a child Application while a generator still emits it may only cause a temporary management gap.

### App of Apps

A parent Application may declare child Applications in Git. Removing a child Application's manifest and pruning on the parent will delete the **child Application object**. If the child Application has a resource deletion finalizer, that event can cascade into cleaning up the child's workloads.

Hence, an action described as "pruning on the parent" can still become "cascade-deleting on the child." Inspect the entire chain, not just the button label on the parent Application. [Argo CD: Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

## 8. Lab: One Application and Five ConfigMaps

This lab clarifies three outcomes: pruning extraneous resources; cascade-deleting an Application; non-cascade-deleting an Application. The deletion branches at the end are **two alternative choices from the same baseline**, not two commands to run sequentially.

### 8.1. Prepare a Dedicated Scope

Prepare a lab cluster and an existing target namespace `lifecycle-lab`, an authorized repository, Argo CD, and an AppProject `training` permitting this repository/cluster/namespace. Do not put the Namespace inside this lesson's Application resources.

The Application must be standalone, not recreated by an ApplicationSet or parent Application. Its path contains only the five lab ConfigMaps. No automated sync, automated prune, hooks, or default sync options altering the examples. The ConfigMaps hold no secrets, serve no real workloads, and have no other managing controller.

Suggested repository layout:

```text
bootstrap/
  lifecycle-lab-application.yaml
lab/
  lifecycle/
    anchor.yaml
    candidates.yaml
```

Place the Application manifest outside `lab/lifecycle` to avoid accidentally having the Application manage itself:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: lifecycle-lab
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: training
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/lifecycle
  destination:
    name: training-cluster
    namespace: lifecycle-lab
  syncPolicy: {}
```

Replace repository URL and registered cluster with actual lab values. `training-cluster` is the Argo CD registered cluster name, not necessarily the Kubernetes context name. Namespace `argocd` is where the Application lives in the example, not the ConfigMaps' target namespace.

### 8.2. Two Resource Files

`lab/lifecycle/anchor.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-anchor
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
data:
  purpose: "Keep desired state non-empty during the prune exercise"
```

`lab/lifecycle/candidates.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-normal
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
data:
  policy: "No retention options"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-prune-protected
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  policy: "Keep during prune, eligible during Application deletion"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-delete-protected
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
data:
  policy: "Eligible during prune, keep during Application deletion"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-both-protected
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
data:
  policy: "Keep in both Argo CD lifecycle paths"
```

Push both files through the repository's commit/push workflow. Record the baseline commit SHA, e.g., in `BASELINE_COMMIT`, to restore the file after the prune exercise. Store the Application manifest outside the workload path and create the Application via the agreed lab bootstrap process.

### 8.3. Pin Down Three Contexts and Check Before Sync

The commands below use Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-target
ARGO_CONTEXT=training-argocd
APP_NAMESPACE=argocd
APP=lifecycle-lab
TARGET_NAMESPACE=lifecycle-lab

argocd version --argocd-context "$ARGO_CONTEXT"
argocd app get "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP" -o yaml
```

`CONTROL_CONTEXT` points to the cluster hosting the Application; `TARGET_CONTEXT` points to the target cluster; `ARGO_CONTEXT` points to the Argo CD server. Verify repository, revision, path, destination, `ownerReferences`, `finalizers`, and sync policy of the live Application. Stop if any resource or management layer falls outside the lab scope.

Baseline sync:

```bash
argocd app diff "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$APP" --sync --timeout 120 \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

`app diff` may return an exit code indicating differences; read the output to separate expected diffs from render errors. The baseline must have exactly five ConfigMaps, with no Namespace or other data resources slated for deletion.

Inspect live resources and UIDs:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap -l training.example.com/lab=lifecycle-lab \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap lifecycle-prune-protected lifecycle-delete-protected \
  lifecycle-both-protected -o yaml
```

Verify the annotations appeared on the live resources. Record UIDs to distinguish retained resources from deleted-and-recreated ones.

### 8.4. Remove the Four Candidates from Git, Sync Without Prune

Delete only `lab/lifecycle/candidates.yaml` from Git and commit/push, keeping `anchor.yaml`. The new commit renders one anchor ConfigMap, not an empty desired state.

```bash
argocd app get "$APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Expect all four candidates to remain when the sync does not request prune and no other deletion automation is active. The Application has differences because desired state contains only the anchor. Read the operation result rather than concluding "sync succeeded means all extraneous resources are gone."

### 8.5. Sync with Prune

Check the diff: only the four candidate ConfigMaps became extraneous resources. After confirming the exact revision and lab scope:

```bash
argocd app sync "$APP" --prune --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap -l training.example.com/lab=lifecycle-lab

argocd app get "$APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Expectations:

| ConfigMap | After Sync with Prune | Reason |
|---|---|---|
| `lifecycle-anchor` | Remains | Still in desired state |
| `lifecycle-normal` | Gone | Extraneous resource, no `Prune=false` |
| `lifecycle-prune-protected` | Remains | Has `Prune=false` |
| `lifecycle-delete-protected` | Gone | `Delete=false` does not block prune |
| `lifecycle-both-protected` | Remains | Has `Prune=false` |

The Application still exists. It may remain `OutOfSync` because two resources are kept outside desired state. The CLI may report not fully synced; use the resource table and skip reasons to explain it, rather than repeating prune with force to force `Synced`.

### 8.6. Restore Baseline Before the Application Deletion Exercise

Restore `candidates.yaml` from the baseline commit via a new commit on the tracked branch. For example, when `BASELINE_COMMIT` holds the exact SHA recorded initially:

```bash
git restore --source="$BASELINE_COMMIT" -- lab/lifecycle/candidates.yaml
git add -- lab/lifecycle/candidates.yaml
git commit -m "Restore ConfigMaps for Application deletion exercise"
git push
```

Review diff and sync without prune:

```bash
argocd app get "$APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$APP" --sync --timeout 120 \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

All five ConfigMaps and exact annotations must be visible before continuing. The two pruned ConfigMaps will be recreated with new UIDs; the two prune-protected resources can retain their old UIDs. This is evidence of the difference between retaining a resource and recreating it.

### 8.7. Branch A: Delete Application with Cascade

This branch requires the lab Application to still contain all five verified ConfigMaps. Git still has the baseline manifests, yet the operation below can clean up resources even though they have not been removed from Git:

```bash
argocd app delete "$APP" --cascade=true \
  --propagation-policy foreground --wait \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Read the CLI prompt and Application name before confirming. Do not use selectors or multiple Application names in the lab.

After completion, check both the management cluster and target cluster:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap -l training.example.com/lab=lifecycle-lab
```

Expect the Application to be gone; `get application` returns `NotFound`. On the target cluster, only `lifecycle-delete-protected` and `lifecycle-both-protected` remain. `lifecycle-prune-protected` is cleaned up because prune protection does not apply to this Application deletion. The target namespace remains because the exercise did not assign it to the Application.

If the Application is `Terminating`, investigate section 9 instead of assuming the exercise finished. `--wait` may wait on deletion conditions, so observe from another terminal if the command does not return.

### 8.8. Alternative Branch B: Delete Application Without Cascade

This branch starts from the baseline with all five ConfigMaps and an existing Application. Do not run it right after Branch A on the already-deleted state.

```bash
argocd app delete "$APP" --cascade=false --wait \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Re-read the Application on the management cluster and the ConfigMap list on the target cluster. Expect the Application to be gone, while all five ConfigMaps still exist with the UIDs observed at baseline.

From that point onward, the deleted Application no longer reconciles the five resources. Decide who manages them next: an ownership-checked handover workflow, or intentional cleanup. Do not leave resources behind simply because they are "still running" without an accountable person, configuration source, and end-of-life plan.

### 8.9. Clean Up Remaining Lab Artifacts

Record the chosen branch and remaining ConfigMaps before cleaning up. Since the Application is gone, removing workload files from Git alone will not delete retained ConfigMaps.

Practitioners can directly delete **the confirmed lab ConfigMaps**, targeting the right context and namespace. Do not run a command deleting the whole namespace as a cleanup shortcut, do not delete resources outside the lab label, and do not reuse the Application name for another purpose before checking old management metadata.

Update or remove the bootstrap manifest following repository workflow so another operator does not accidentally recreate the lab Application. The report includes the baseline commit, candidate-removal commit, restore commit, UIDs, and results at each step.

## 9. When Pruning or Application Deletion Does Not Complete

### 9.1. Read State Before Making Further Changes

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP" -o yaml

kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  describe application "$APP"
```

Inspect `deletionTimestamp`, `finalizers`, conditions, operation state, and events. For remaining resources, inspect on the **target cluster**:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap lifecycle-delete-protected -o yaml
```

The ConfigMap command is just a lab example. In a real incident, use the exact kind/namespace/name reported as pending, avoiding unnecessarily broad listing or actions.

### 9.2. Classify Causes

| Observation | Questions to Answer |
|---|---|
| Application remains, extraneous resources not deleted | Was prune enabled for the operation? Is `Prune=false` or confirmation pending? |
| Application stuck deleting | Which finalizers remain? Is the Argo CD controller running and able to reach destination? |
| Resource has `deletionTimestamp` but has not vanished | Which finalizer on the resource itself or dependent is waiting? |
| `Forbidden` error during cleanup | Are target cluster credentials and delete permissions valid? |
| Workload remains after cascade | Is `Delete=false`, another retention policy, out-of-scope resource, or version-specific handling involved? |
| Application reappears after deletion | Which ApplicationSet, parent Application, or bootstrap workflow still generates it? |
| Only one child Application deleted, yet many workloads vanished | Were child finalizers and the upper management chain evaluated beforehand? |

If permissions are missing or target cluster connectivity is lost, fix that cause first. If waiting for a resource's controller to clean up off-Kubernetes systems, understand the controller's work before touching finalizers. Background deletion is not proof resources are clean, and removing finalizers does not restore already-deleted resources.

### 9.3. You Cannot Undo a Delete Request via Simple Git Revert

Once an object has a `deletionTimestamp`, do not treat restoring the manifest in Git as canceling the delete request. Kubernetes does not resurrect an object being deleted back into a normal object; after deletion, a similar object must be created anew if recovery is intended. The new UID reveals the difference. [Kubernetes: Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

For stateless ConfigMaps in a lab, recreation may suffice to resume testing. For databases, PVCs, or off-cluster infrastructure, the manifest is not a copy of the data. Recovery procedures must rely on actual state and corresponding restore mechanisms.

## 10. Choosing Actions by Goal

| Goal | Action to Design |
|---|---|
| Remove an old Service while continuing to manage the app | Remove from desired state, review diff, and prune with exact scope |
| Retire the entire application and clean up workloads | Check inventory/retention policies, then cascade-delete Application |
| Stop Argo CD management while keeping workloads running | Address Application generator, choose non-cascade, and plan handover |
| Keep resource when removed from Git | Apply and verify prune policy before removing manifest |
| Keep resource when terminating Application | Apply and verify delete policy before delete request |
| Prevent deleting critical resources without review | Choose confirmation mechanism at prune or Application deletion time |
| Application stuck deleting | Investigate finalizers, controller, permissions, and destination before intervening |

Self-check with four questions:

1. If `automated.prune: false` yet the Application has a finalizer and is cascade-deleted, can a Deployment still in Git be cleaned up? **Yes**; that is the Application deletion path.
2. If a ConfigMap has `Delete=false` and is removed from Git, can manual sync with prune delete it? **Yes**; `Prune=false` is needed to keep it at prune time.
3. If non-cascade delete keeps workloads, will the old Application still automatically fix drift on them? **No**; that management object has terminated.
4. If pruning on a parent Application deletes a child Application, is looking only at the workload's prune configuration enough? **No**; you must also check the child's finalizers and delete policies.

Before each operation, name the event accurately: reconciliation with prune, cascade Application deletion, or deleting the Application while keeping resources. Afterward, verify results via both the Application object and resources on the target cluster; state on one side alone is not enough to describe the whole lifecycle.
