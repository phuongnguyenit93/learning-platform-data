# Choosing Foreground, Background, or Workload Retention on Deletion

When terminating an Application in Argo CD, the first critical decision is whether to clean up workloads or keep them running. To clean up, foreground and background control how deletion requests propagate through dependent relationships; to keep them, choose non-cascade and prepare the next manager.

The three options do not simply equate to "slow," "fast," and "safe." Foreground provides a way to wait along owner/dependent relationships; background still honors finalizers; non-cascade ends Application reconciliation while leaving operational responsibility behind. This lesson focuses on selecting a method by goal, observing progress, and determining when sufficient evidence exists to close out the work.

## 1. Two-Layer Deletion Model

An Argo CD Application may manage a Deployment and a ConfigMap. The Kubernetes Deployment controller creates a ReplicaSet, and the ReplicaSet controller creates Pods.

```mermaid
flowchart TD
    A[Argo CD Application] -.tracking.-> D[Deployment]
    A -.tracking.-> C[ConfigMap]
    D -->|ownerReferences| R[ReplicaSet]
    R -->|ownerReferences| P[Pod]
```

The tracking path and the owner reference path serve different roles:

- Argo CD associates resources with the Application to manage their desired state and lifecycle.
- Kubernetes uses owner references to process dependent resources when an owner is deleted.

Do not assume every resource in the UI tree has a direct owner reference to the Application. Kubernetes owner references include name and UID and must be read on live objects. [Kubernetes: Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/), [Argo CD: Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

When cascade-deleting an Application, the application controller identifies resources within scope and sends delete requests to the target cluster. Propagation policy then affects how Kubernetes cleans up dependents of deleted resources. Therefore, the Application disappearing from the UI and all Pods, volumes, or off-cluster assets being cleaned up are not the same piece of evidence.

## 2. Understanding Foreground and Background at the Kubernetes Layer

### Foreground

With foreground cascading deletion, the owner enters a deleting state with `deletionTimestamp` and Kubernetes' foreground finalizer. The owner remains visible via the API while the garbage collector handles dependents that can block owner deletion.

Understand the limitation: only dependents with `blockOwnerDeletion=true` present in the garbage collector's cache participate in blocking under this mechanism. Do not treat foreground as a transaction spanning every object in the cluster or every off-Kubernetes service. [Kubernetes: Foreground cascading deletion](https://kubernetes.io/docs/concepts/architecture/garbage-collection/#foreground-cascading-deletion).

Observation model:

```text
Owner delete request
    -> owner deleting
    -> relevant dependents processed
    -> owner disappears once its deletion conditions finish
```

### Background

With background cascading deletion, the owner may be deleted before the garbage collector finishes cleaning up dependents. If the owner itself has finalizers to complete, those finalizers can still hold it in a deleting state.

Background enables asynchronous progress along dependent relationships. It does not disable finalizers, skip API permission checks, or guarantee every deletion finishes faster. [Kubernetes: Background cascading deletion](https://kubernetes.io/docs/concepts/architecture/garbage-collection/#background-cascading-deletion).

Observation model:

```text
Owner delete request
    -> owner may disappear
    -> dependents continue being cleaned up
    -> leftovers must be tracked separately
```

## 3. Mapping to Argo CD

Argo CD uses finalizers to perform resource cleanup when an Application is deleted:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Background variant:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io/background
```

Use one appropriate choice; do not add both hoping for extra protection. Argo CD documentation states the first finalizer uses foreground and the `/background` variant uses background for cascading deletion. [Argo CD: About The Deletion Finalizer](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/#about-the-deletion-finalizer).

Illustrative commands expressing clear intent:

```bash
# Clean up resources with foreground propagation
argocd app delete example-app --cascade=true --propagation-policy foreground

# Clean up resources with background propagation
argocd app delete example-app --cascade=true --propagation-policy background

# Keep workloads, delete Application object
argocd app delete example-app --cascade=false
```

Current CLI defaults cascade to enabled and propagation to foreground. `--wait` waits for the Application to be deleted; it is not an independent assertion that every resource outside the managed list was cleaned up. The lab below passes context, Application namespace, and deletion method explicitly. [Argo CD CLI: app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

### Background Does Not Mean the Application Always Disappears Instantly

Do not infer directly from "Kubernetes can delete an owner before dependents" to "the Argo CD Application definitely disappears immediately." In the inspected `stable` branch source code, the application controller switches resource deletion requests to background propagation policy yet still checks remaining managed objects before removing the cascade finalizer. A managed resource held by a finalizer can keep the Application waiting. [Official source: finalizeApplicationDeletion](https://github.com/argoproj/argo-cd/blob/stable/controller/appcontroller.go).

This point must be verified against the exact server version when interpreting simplified UI or doc descriptions. Two statements can be true simultaneously:

1. A Deployment vanished under background deletion while dependent Pods are still cleaning up.
2. The Argo CD Application has not disappeared yet because a directly managed ConfigMap is waiting on a finalizer.

Operational decisions must rest on the object list and completion conditions, not fixed timing assumptions from the policy name.

## 4. Keeping Workloads with Non-Cascade

Non-cascade serves the goal of terminating the Application object without asking Argo CD to clean up deployed resources under that lifecycle.

After the Application is gone:

- Deployments and Kubernetes controllers can continue maintaining existing workloads.
- The deleted Application no longer renders Git, compares drift, or syncs to restore configuration.
- Resources may still carry old tracking metadata; that does not prove an active Application still manages them.
- A subsequent accountable owner and a clear cleanup or handover plan are required.

For instance, the ReplicaSet controller can still recreate a Pod if one dies, but if someone alters the Deployment's replica count, the deleted Application no longer reconciles that change back to Git. Keeping Kubernetes self-maintenance and keeping GitOps reconciliation are different goals.

Non-cascade fits when switching to another management system or keeping a service up during transition. It does not automatically transfer ownership to a new Application, update the receiving team's config source, or back up data.

### Do Not Confuse with Kubernetes Orphan Propagation

```bash
kubectl delete application example-app --cascade=orphan
```

That command applies Kubernetes orphan propagation to dependents of the Application object itself. It does not automatically handle Argo CD's cascade finalizer with non-cascade intent. An Application retaining an Argo CD finalizer can still trigger controller resource cleanup.

If the goal is keeping workloads when deleting an Application via Argo CD interfaces, select non-cascade explicitly and verify results on the target cluster. If using the Kubernetes API directly, plan proper handling of existing finalizers; do not copy a command deleting all finalizers without reading what each key means.

## 5. Choosing by Goal and Observability

| Scenario | Typically Appropriate Choice | What Must Be Proven |
|---|---|---|
| Retiring a trial environment and tracking cleanup via owner/dependent | Cascade foreground | Objects slated for cleanup are gone; retained items are documented |
| Cleaning up stateless workloads with monitoring for ongoing deletion | Cascade background | No leftover dependents or billable resources remain after owner vanishes |
| Handing over a running service to another management method | Non-cascade | Workloads intact, old Application not recreated, receiver took accountability |
| Only pausing auto-sync while keeping Application and status info | Adjust sync policy in authoritative source | Do not delete Application just to pause automation |
| Removing only one old resource while continuing to manage the app | Sync with prune within exact scope | Do not delete Application in place of changing desired state |
| Application stuck deleting due to finalizer or missing permissions | Investigate root cause | Do not switch to background expecting it to bypass cleanup conditions |
| Unknown who uses resources or whether data must be kept | Complete inventory and keep/delete goals first | Specific decision per involved resource; do not guess from environment name |

### Three Decision Examples

**Expired preview environment.** Deployment and Service serve a test branch with no data to retain. If you can watch until no environment resources remain, foreground makes it easy to tie progress to the deleting object. Background also fits when operations monitor asynchronous cleanup. Separately check resources such as load balancers if present; losing the Service object is not final proof regarding off-cluster systems.

**Switching management platform for a running service.** The goal is preserving workloads. Pick non-cascade, prepare the receiving party's config source, check resource identities, and allow only one writer at a time. Do not turn on the new Application first and cascade-delete the old one hoping controllers infer handover intent.

**Deleting an environment with stored data.** Do not choose a policy simply to finish faster. First decide which data stays, which resource handles cleanup, and who verifies recovery. Foreground/background describe deletion progress; they cannot replace retention or backup decisions.

## 6. Three Levels of Completion Evidence

A deletion operation may pass early levels without finishing later ones:

| Level | Evidence | What It Does Not Prove Yet |
|---|---|---|
| 1. Request accepted | CLI/API returns or `deletionTimestamp` appears | Does not prove object or dependents are gone |
| 2. Application object gone | Management cluster Kubernetes API returns `NotFound` for exact namespace/name | Does not prove all target-cluster or off-cluster resources are clean |
| 3. Operational goal achieved | Reconciled inventory: resources to delete are gone, resources to keep remain in proper state | Additional data/service checks needed if outside Kubernetes inventory |

For non-cascade, level 3 means preserving resources as intended and completing follow-on management responsibility. Do not apply a "nothing remains" criterion to an operation intentionally keeping workloads.

Record names and UIDs prior to changes when proving resources stayed intact. A Deployment with the same name but a new UID is a recreated object, not evidence the original workload remained untouched.

## 7. Lab: Observing Three Methods in an Isolated Environment

The lab uses a Deployment serving no real traffic and a ConfigMap with a **lesson-specific dummy finalizer**. This finalizer intentionally creates an observable wait point; there is no off-cluster cleanup behind it. The exercise removes only that dummy key after observation, without touching system finalizers.

You can run one case first. To compare all three, create three separate Applications with distinct target namespaces:

| Case | Application Name | Target Namespace |
|---|---|---|
| Foreground | `delete-foreground-lab` | `delete-foreground-lab` |
| Background | `delete-background-lab` | `delete-background-lab` |
| Keep workload | `delete-keep-lab` | `delete-keep-lab` |

Each namespace is provisioned separately with no other workloads or data. Applications do not manage Namespaces. Do not use ApplicationSet, parent Applications, automated sync, hooks, keep/confirm deletion options, or other tools that recreate lab Applications.

### 7.1. Shared Manifests in Git

Place two resources in a dedicated path `lab/delete-policy`. Omit namespaces from them; each Application targets its designated namespace.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: deletion-demo
  labels:
    training.example.com/lab: delete-policy
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: deletion-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: deletion-demo
        training.example.com/lab: delete-policy
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 5
      securityContext:
        runAsNonRoot: true
        runAsUser: 65535
        runAsGroup: 65535
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: 10m
              memory: 8Mi
            limits:
              cpu: 100m
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: deletion-observer
  labels:
    training.example.com/lab: delete-policy
  finalizers:
    - training.example.com/cleanup-required
data:
  purpose: "A lab-only finalizer that the learner releases after observation"
```

The pause image is a minimal workload example; substitute an approved equivalent image if your cluster requires an internal registry or digest. Tag `3.10` exists in Kubernetes' pause build source; the lesson does not require it to be the latest release. [Kubernetes pause source](https://github.com/kubernetes/kubernetes/blob/v1.31.0/build/pause/Makefile).

Push manifests into Git via the repository's commit/push workflow. If admission policies forbid the dummy finalizer, skip observing the wait point after coordinating with the lab instructor; do not alter cluster-wide policies to bypass that restriction.

### 7.2. Sample Application

Save Application manifests outside `lab/delete-policy`. Foreground example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: delete-foreground-lab
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: training
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/delete-policy
  destination:
    name: training-cluster
    namespace: delete-foreground-lab
  syncPolicy: {}
```

Substitute URL, project, and registered cluster per your environment. To test another case, change both Application name and destination namespace per the table. All three Applications can share the same path because target resource identities reside in three distinct namespaces. Never let two Applications declare these resources in the same namespace.

### 7.3. Initialize Variables and Read Baseline

Examples use Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-target
ARGO_CONTEXT=training-argocd
APP_NAMESPACE=argocd

# Example observing foreground; change both for other cases
APP=delete-foreground-lab
TARGET_NAMESPACE=delete-foreground-lab

argocd version --argocd-context "$ARGO_CONTEXT"
argocd app get "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP" -o yaml
```

Confirm `CONTROL_CONTEXT` is the cluster hosting Applications, `TARGET_CONTEXT` is the target cluster, and `ARGO_CONTEXT` is the corresponding Argo CD server. Inspect owner references, finalizers, sync policy, repository, revision, and destination of the live Application.

Sync and wait for baseline:

```bash
argocd app diff "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  rollout status deployment/deletion-demo --timeout=120s
```

Read the diff to confirm only two resources are directly managed. If `app diff` reports differences, distinguish difference exit codes from read or render errors. Proceed only once the Deployment is running and the ConfigMap has the expected dummy finalizer.

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment/deletion-demo configmap/deletion-observer -o yaml

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment,replicaset,pod,configmap \
  -l training.example.com/lab=delete-policy \
  -o custom-columns=KIND:.kind,NAME:.metadata.name,UID:.metadata.uid,DELETING:.metadata.deletionTimestamp
```

Read `ownerReferences` of the ReplicaSet and Pod to trace the chain back to the Deployment. The lab label merely narrows the query; UIDs and owner references explain actual relationships. Record observation timestamp, Deployment UID, and ConfigMap UID.

### 7.4. Foreground: Observe the Wait Point

Use only the foreground Application from the table:

```bash
argocd app delete "$APP" --cascade=true \
  --propagation-policy foreground \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Omit `--wait` here so you can inspect progress right after submitting the request. If the CLI still waits in your environment, use a second terminal for observation commands. Read the Application name in the prompt before confirming.

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP" -o yaml

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap deletion-observer -o yaml

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment,replicaset,pod \
  -l training.example.com/lab=delete-policy
```

ConfigMap `deletion-observer` will wait on the dummy finalizer once requested for deletion. The Application may still exist during cleanup. The Deployment and its dependents may disappear quickly or be terminating; do not require a snapshot catching every layer `Terminating` simultaneously.

What matters to explain is: deletion was requested, yet one managed resource has not finished. Do not record "deletion complete" just because the CLI command returned.

### 7.5. Background: Observe the Same Wait Point

Start from an independent baseline of Application `delete-background-lab`, switch both `APP` and `TARGET_NAMESPACE`, then run:

```bash
argocd app delete "$APP" --cascade=true \
  --propagation-policy background \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Inspect Application, ConfigMap, Deployment, ReplicaSet, and Pod using the observation commands above. Check the Application's propagation finalizer if the object still exists. The dummy ConfigMap can still hold the Application in cleanup even with background policy.

For the Deployment, the owner may vanish while the garbage collector still cleans up dependents. On a fast lab cluster, the entire chain may vanish before the first read; that is not an exercise failure. Do not draw conclusions like "foreground is faster/background is faster" from one measurement on two small objects.

The valuable result is confirming background does not bypass finalizers on managed resources, and final cleanup criteria still require reading the target cluster.

### 7.6. Remove Only the Dummy Finalizer to Complete Both Cascade Branches

Perform this only for the exact ConfigMap of a lab case already requested for deletion. First verify:

- The Application, context, and namespace being read belong to that case.
- The ConfigMap has `deletionTimestamp`.
- The ConfigMap's finalizers contain only `training.example.com/cleanup-required`.
- This is a lesson-created finalizer with no off-cluster cleanup work being skipped.

Read again:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap deletion-observer \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}{.metadata.finalizers}{"\n"}'
```

Remove only that key using a conditional JSON Patch checking the entire current list:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  patch configmap deletion-observer --type=json \
  -p='[{"op":"test","path":"/metadata/finalizers","value":["training.example.com/cleanup-required"]},{"op":"remove","path":"/metadata/finalizers/0"}]'
```

If the `test` fails, stop and read the latest state; do not switch to setting all finalizers to empty. If the object is already gone, verify identity before considering the task done. Removing the key in this lab is valid because we understand and intentionally fulfill its simulated purpose. Do not apply this recipe to storage, cloud resource, or operator finalizers in production.

Wait with a timeout and inspect remaining resources:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  wait --for=delete application/"$APP" --timeout=120s

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment,replicaset,pod,configmap \
  -l training.example.com/lab=delete-policy
```

Expect the Application to be gone and no lab resources remaining in that cascade branch's namespace. If objects remain, record kind/name/UID/deletionTimestamp/finalizers; investigate before repeating deletion or changing policy.

### 7.7. Non-Cascade: Preserve the Baseline

Start from Application `delete-keep-lab` and its corresponding namespace synced to baseline:

```bash
argocd app delete "$APP" --cascade=false --wait \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Afterward:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment,replicaset,pod,configmap \
  -l training.example.com/lab=delete-policy \
  -o custom-columns=KIND:.kind,NAME:.metadata.name,UID:.metadata.uid,DELETING:.metadata.deletionTimestamp
```

Expect the Application to return `NotFound`, while Deployment and ConfigMap remain with baseline UIDs and no `deletionTimestamp` from the non-cascade operation. Pods may change due to independent Kubernetes events; if that happens, check events and owner references to explain it rather than attributing every change to Argo CD.

The ConfigMap in this branch still carries the dummy finalizer but was never requested for deletion. When finishing the lab, re-read that ConfigMap and remove only the dummy key via the `test`-guarded patch above. Since the Application is gone, it will not sync the key back from Git.

To clean up retained resources, reconfirm the exact lab namespace and delete both resources directly by specific identity:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  delete deployment deletion-demo --cascade=foreground

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  delete configmap deletion-observer
```

Do not delete the whole namespace as a substitute for inspecting remaining resources. Update bootstrap manifests per repository process so nobody accidentally recreates the lab Application.

### 7.8. Results Sheet

| Recorded Data | Purpose |
|---|---|
| Argo CD server and Kubernetes versions | Explain implementation differences |
| Application namespace/name, destination cluster/namespace | Prove exact scope |
| Baseline revision and resource list | Separate Git changes from deletion actions |
| Requested policy and observed Application finalizer | Compare intent with actual mechanism |
| Request timestamp, UID, object deletionTimestamp | Describe progress instead of guessing from UI |
| Remaining objects while dummy ConfigMap waited | Prove finalizer still took effect |
| Final inventory or retained inventory | Conclude per each branch's goal |

## 8. Handover When Retaining Workloads

A technically successful non-cascade delete is not yet enough for an operational handover. Minimum preparation:

1. **Identify the Application generator.** If an ApplicationSet, parent Application, or bootstrap still generates it, handle that source by design to prevent unwanted recreation.
2. **Record inventory.** Save identities, UIDs, namespaces, tracking method, retention configs, and off-cluster assets if any.
3. **Establish the next config source.** The receiving team needs to know which manifests or tools become the desired source after handover.
4. **Designate a single writer.** Avoid two Applications or systems applying conflicting configs to the same resources.
5. **Inspect diff before adoption.** Pay special attention to selectors, immutable fields, data, and replace/force options that could recreate objects.
6. **Verify post-handover.** Workloads serve properly, new reconciliation works, and the old tool does not recreate or clean up resources.

Do not manually edit tracking annotations to declare handover finished. Design adoption appropriate for the target version and system, with evidence of desired state and expected changes.

With ApplicationSet, `spec.syncPolicy.preserveResourcesOnDeletion` is a mechanism tied to omitting resource deletion finalizers on generated Applications. It is not equivalent to handing over all existing resources; still inspect actual owner references and finalizers. [Argo CD: Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

## 9. Investigating When Progress Deviates from Expectations

| Symptom | Evidence Reading Direction |
|---|---|
| Background chosen, yet Application stays `Terminating` | Which managed objects remain? Any finalizers, delete confirmation, permission errors, or connectivity issues? |
| Foreground waits a long time | Which owner/dependent is blocking? What are `blockOwnerDeletion` and that object's finalizers? |
| Application gone, yet Pods remain | Are Pods dependents still cleaning up, or owned by another controller? Check UIDs and owner references |
| Non-cascade chosen, yet workloads disappeared | Did another Namespace/owner/controller delete them? Another automation flow? Inspect events and audit if available |
| Application reappears | Check ApplicationSet, parent Application, or known bootstrap sources; fix the right source |
| CLI/API reports `Forbidden` | Check requester permissions and target cluster credentials |
| Want to change policy after sending delete | Inspect actual state; do not treat metadata edits as reversing already-sent delete requests |

A finalizer is a condition allowing a controller to finish work before Kubernetes deletes an object. Once `deletionTimestamp` is set, you cannot simply clear the timestamp to restore the object as before. If the object is gone, recreating yields a new object, requiring checks on data and side effects. [Kubernetes: Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

A good incident workflow specifies what was deleted and what is still waiting. "Switch to background to get unstuck" is not a complete hypothesis unless you identify which condition is blocking and why propagation policy would alter that condition.

## 10. Decision Self-Check

**1. You want to clean up an environment while inspecting resources before closing the ticket; is foreground mandatory to verify them?**

No. Both cascade methods require checking the final inventory. Foreground helps wait along owner/dependent chains, whereas background requires monitoring ongoing cleanup; choice depends on workflow and observability.

**2. Does background bypass a Custom Resource finalizer cleaning up a cloud database?**

No. You must understand that resource's controller and cleanup job. When the Kubernetes owner disappears and the state of the off-cluster database are separate pieces of evidence.

**3. After non-cascade, a dead Pod gets recreated by a ReplicaSet. Can you conclude Argo CD still self-heals?**

No. That can be normal Kubernetes controller behavior. Distinguish replica maintenance from GitOps reconciliation by the Application.

**4. Can you use `kubectl delete application --cascade=orphan` instead of Argo CD non-cascade without reading finalizers?**

No. Kubernetes orphan propagation and the Argo CD resource cleanup finalizer operate at two different layers.

**5. The Application returns `NotFound`; is that enough to conclude no billable off-cluster resources remain?**

No. Reconcile inventory and the provisioning systems involved. A propagation policy name does not replace actual cleanup evidence.

The right choice begins with the target end state: clean up workloads, clean up asynchronously with monitoring, or keep workloads and hand over. Then pick the matching mechanism, document scope, and inspect both management and target clusters to conclude.
