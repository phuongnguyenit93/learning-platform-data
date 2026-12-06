# Controlling Pruning with `PruneLast` and Propagation Policies

## 1. Two Different Questions During a Deletion

When a resource is no longer in the target manifest set, Argo CD can prune it if the operation permits. Yet two separate decisions remain: when to send the deletion request, and how Kubernetes handles dependent resources.

`PruneLast` relates to ordering within a sync operation. `PrunePropagationPolicy` relates to how deletion requests are passed down to Kubernetes and how garbage collection handles owners and dependents.

For example, a release creates new configuration and then removes old resources. You may need to wait for new resources to reach healthy conditions before pruning old ones. When the old resource is a Job with child Pods, you must also decide whether Pods are cleaned up with the Job or left behind.

Changing one option does not answer the question of the other. `PruneLast` does not automatically keep Pods after a Job is deleted; orphan propagation does not automatically wait for a new rollout to finish.

## 2. Prune Must Be Permitted First

The options in this lesson do not turn a non-pruning operation into one permitted to delete excess resources. You must check automated prune policy or manual sync prune selection, along with per-resource policies.

| Decision Layer | Example |
|---|---|
| Which resources are prune candidates | Resources managed by the Application but no longer in target |
| Whether prune is permitted | Manual `--prune`, automated policy, and applied options |
| Retention/confirmation exceptions | `Prune=false`, `Prune=confirm` |
| When prune is scheduled | `PruneLast`, phase/wave, and task status |
| How deletion affects dependents | Foreground, background, or orphan |

The target set is the post-render output, not just the file list in Git. Renaming a resource, changing namespaces, chart values, or overlays can make an old resource become a prune candidate.

Before testing ordering or propagation, confirm the exact Application, destination, revision, and set of resources being deleted. Do not use an Application containing a `Namespace`, `CRD`, or shared data as a deletion test.

## 3. `PruneLast` Moves Pruning to a Final Wave

Application-level configuration:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
```

Or declared on a specific resource to handle:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: PruneLast=true
```

According to Argo CD documentation, the option allows pruning in an implicit final wave after other resources have been deployed, reached healthy status, and earlier waves have completed successfully. See [Prune Last](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#prune-last).

This is useful when avoiding removal of old resources before replacements pass observed readiness conditions. If earlier deployments are still waiting or fail, the operation may not reach the prune wave.

With a per-resource annotation, deploy the annotation and confirm the live object has it before removing the manifest from source. Once the target no longer contains the object, you cannot assume an annotation that existed only in the deleted file will be applied to the live resource.

`PruneLast` is not a retention policy. Once conditions are met and pruning is permitted, the resource can still be deleted.

## 4. "Last" Must Be Understood Within Operation Phase and Scope

Do not interpret `PruneLast` as "after every task of every Application and every business check." In the v3.6.3 implementation, eligible prune tasks are moved to the final wave of the `Sync` phase; the `PostSync` phase is a separate step. See [`sync_context.go` at v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/sync/sync_context.go).

Therefore, do not use a `PostSync` smoke test as proof that old resources are guaranteed to be kept until that smoke test succeeds. If a prerequisite is needed before deletion, design a gate placed appropriately in phase/wave and verify real behavior.

Waves documentation also describes pruning order as reversed relative to standard creation waves. However, when multiple tasks are grouped into the same final wave, do not infer they will be deleted sequentially in YAML line order. One wave can contain multiple tasks processed in the same stage. See [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

`PruneLast` coordinates only within the current operation. It does not create a transaction or a global deployment queue across separate Applications.

## 5. Health Is a Configured Condition, Not Complete Business Proof

If the new resource is a regular Job in the `Sync` phase, `Job Complete` may be the condition to proceed. If it is a Deployment, the health condition relates to rollout status evaluated by Argo CD. For custom resources, health may depend on built-in checks or customizations.

That condition must match the reason for keeping the old resource. For instance, a healthy Deployment does not prove traffic has shifted properly or users are no longer hitting the old endpoint. A Service existing does not prove its backend serves correct data.

| Guarantee Desired | Evidence Needed Beyond the Option Name |
|---|---|
| New workload rolled out | Controller/health status at the right version |
| Traffic shifted | Routing, connectivity, and real path checks |
| Old config has no remaining consumers | How applications read config and consumer states |
| Data migrated | Migration results plus integrity checks |
| Safe to delete out-of-cluster resources | Operator/finalizer contracts and associated systems |

Do not use `PruneLast` as a reason to skip data migration or traffic draining procedures. It is a coordination tool that must sit inside a complete lifecycle design.

## 6. Propagation Policy Controls Owner/Dependent Relationships

Example configuration:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
      - PrunePropagationPolicy=foreground
```

Argo CD supports `foreground`, `background`, and `orphan` for prune propagation. Current documentation states `foreground` is the default for Argo CD prune. Do not infer this default from a standalone `kubectl delete` command or another API default. See [Resources Prune Deletion Propagation Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#resources-prune-deletion-propagation-policy).

Kubernetes identifies dependents using `ownerReferences`, not merely because two objects share a namespace or labels. `Deployment`/`ReplicaSet`/`Pod` and `Job`/`Pod` are common relationships, yet you must still inspect real metadata.

A ConfigMap referenced by a Pod does not automatically become the Pod's owner. Deleting a ConfigMap does not have the same meaning as deleting a Job that owns a Pod. Verify concrete relationships before selecting propagation.

Argo CD tracking and Kubernetes `ownerReferences` are also distinct. Tracking associates a resource with an Application; `ownerReferences` serves Kubernetes ownership relationships. Appearing on the same object does not turn them into a single mechanism.

## 7. Comparing `foreground`, `background`, and `orphan`

| Policy | Owner/Dependent Level Behavior | What to Check |
|---|---|---|
| `Foreground` | Owner stays in deleting state while dependents requiring wait are cleaned up via GC | Which dependents can block owner, finalizers, and observability |
| `Background` | Owner may disappear first while dependents are cleaned up in the background | Does dependent cleanup actually finish afterward? |
| `Orphan` | Deletes owner while keeping dependents as orphans | Who will manage and clean up the remaining objects? |

`Foreground` does not mean every business-related object is discovered and cleaned up. Blocking dependents rely on `ownerReferences`, `blockOwnerDeletion`, and the garbage collector's ability to observe them. Kubernetes documents these boundaries in [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

`Background` does not mean skipping finalizers or guaranteeing all dependents vanish immediately once the owner is gone. Nor does `Orphan` automatically transfer management to a new Application or create a replacement controller.

`Foreground` and `background` can yield the same final state in a small lab: both owner and Pod are gone by the time you run `get`. To distinguish their progression, observe from before deletion rather than snapping only the final state.

## 8. Finalizers and `deletionTimestamp` Must Be Explained Separately

A deletion request can be accepted by the API while the object remains visible with `metadata.deletionTimestamp`. Finalizers allow controllers to complete cleanup conditions before the API removes the object entirely.

```sh
kubectl --context lab-cluster -n pruning-lab get job example -o yaml
```

When investigating, inspect `deletionTimestamp`, `finalizers`, and `ownerReferences` on both owner and dependents. Do not strip finalizers simply because an operation is waiting; you must know which controller owns them and what work remains unfinished. See [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Turning off auto-prune or changing propagation after a delete has been sent is not enough to conclude the prior request was canceled. An object already undergoing deletion is not restored intact merely by re-adding its YAML.

If recreated with the same name, the new object can have a different UID and will not restore cleaned-up data or external side effects. For storage/operators, evaluate policies and data against their actual contracts.

## 9. Do Not Confuse with Application Deletion or Retention

Prune in this lesson happens while the Application still exists and certain resources are no longer in the target. Application deletion has cascade/finalizers as a separate flow; prune propagation does not configure all Application deletion behavior.

Similarly, `PruneLast=true` does not replace `Prune=false`, `Prune=confirm`, or resource-retention choices during Application deletion. They address timing, execution permission, and lifecycle separately.

`Orphan` is also not a backup. A Pod left behind after a Job is deleted may have no manager; if still running, it can still consume resources or cause side effects. If data remains inside an object, something must still be responsible for its lifecycle.

Do not choose `orphan` as a "safer" approach without a plan for the dependents. If the goal is handoff, design the receiver, ownership, and verification separately.

## 10. Preparing a Reviewable Configuration

Before a prune operation, document:

1. Application, project, server/context, and destination.
2. Revision and the exact set of resources removed from target.
3. Policy permitting prune and any keep/confirm exceptions.
4. Whether `PruneLast` applies Application-wide or to a specific resource.
5. Chosen propagation and actual `ownerReferences`.
6. Health/gate conditions required before reaching the final wave.
7. How owner and dependents are verified after the operation.

Inspect rendered manifests, diff, and live resources before acting. Renaming a Job can create a new Job and prune the old one; that differs from updating a ConfigMap in place with the same name.

If the Application is managed by an `ApplicationSet` or parent Application, update options in the proper policy source and re-read live config. Do not rely on a UI edit that may be overwritten.

The hands-on lab uses manual sync to isolate timing and scope clearly. Do not run bulk actions by selector while learning propagation.

## 11. Lab Part A: Wait for Job `Complete` Before Pruning a ConfigMap

### Prerequisites

A lab Application named `pruning-lab` already exists, pointing to Git directory `labs/pruning-order`, with destination namespace `pruning-lab` created. The Application uses manual sync, with no hooks or other automation creating/deleting the lesson's objects.

Contexts `lab-argocd` and `lab-cluster` are illustrative names to replace with real values. The lab uses only ConfigMaps and a Job whose Pod runs a simple command, with no critical data.

Application configuration:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
      - PrunePropagationPolicy=foreground
```

Keep automated sync disabled, and do not add `Force`/`Replace`. Update via the place managing the Application and verify live config.

### Step 1: Create Baseline State with Two ConfigMaps

Create `keep.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: pruning-keep
data:
  release: baseline
```

Create `old.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: pruning-old
data:
  purpose: observe-prune-timing
```

Commit/push A, verify manifest/destination, and sync. Confirm both ConfigMaps exist in the lab namespace.

### Step 2: Replace Target with a New Job and Remove the Old ConfigMap

Keep `keep.yaml`, remove `old.yaml` from Git, and add `gate-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: pruning-readiness-gate
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 180
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: gate
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "lab gate started"
              sleep 45
              echo "lab gate completed"
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

This is a regular Job with no hook annotation. It simulates a completion condition in the `Sync` phase; it does not test a real application. The image needs `/bin/sh`; use a prepared mirror/digest if required by your environment.

Commit/push B. Before the operation, check the diff to confirm only the old lab ConfigMap needs pruning and the new Job needs creating. If unexpected objects appear, pause the test run to investigate scope.

### Step 3: Trigger the Operation and Observe While the Gate Runs

```sh
argocd app get pruning-lab --argocd-context lab-argocd --refresh
argocd app diff pruning-lab --argocd-context lab-argocd
argocd app sync pruning-lab --argocd-context lab-argocd --prune --async
```

`--async` prevents the CLI from blocking the terminal waiting for the whole operation, allowing continued observation. It does not mean the operation has finished.

While the Job is not yet `Complete`:

```sh
argocd app get pruning-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n pruning-lab get job pruning-readiness-gate -o yaml
kubectl --context lab-cluster -n pruning-lab get configmap pruning-old
```

Expect the old ConfigMap is still present while the gate is being processed and the operation has not yet reached the prune wave. If the Job has not started due to image/scheduling/policy, record that cause; do not confuse it with the intentional sleep duration.

### Step 4: Observe After the Gate Completes

```sh
kubectl --context lab-cluster -n pruning-lab wait --for=condition=Complete --timeout=180s job/pruning-readiness-gate
argocd app get pruning-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n pruning-lab get configmap pruning-old
kubectl --context lab-cluster -n pruning-lab get configmap pruning-keep
```

Once the operation finishes processing prune, `pruning-old` should be gone while `pruning-keep` remains. Distinguish an object `NotFound` from connection/forbidden errors when interpreting output.

If you missed observing before the Job finished, the final state alone does not prove ordering. Try a new run with a distinct Job name and suitable observation window instead of asserting from memory.

Do not arbitrarily edit the old Job's Pod template to re-run it: Jobs have a lifecycle and immutable fields that must be respected. A new test run should have a clear identity and an inspected diff.

## 12. Lab Part B: Comparing Propagation via Job and Pod

### Why Not Just Use a ConfigMap?

The ConfigMaps in Part A have no dependents via `ownerReferences` in this lesson. Switching `foreground` to `background` on them will not clearly show differences in Pod cleanup. This part uses a completed Job and its created Pod to observe owner/dependent relationships.

Run each policy in a separate iteration with a new Job name, such as `gc-foreground-demo`, `gc-background-demo`, and `gc-orphan-demo`. Do not combine all three into one operation and switch policies mid-way.

### Step 1: Create a Regular Job for the Run

Use the Job structure from Part A, renaming per run and changing the script to:

```yaml
args:
  - |
    echo "garbage collection lab pod"
    exit 0
```

Do not declare TTL or `hook-delete-policy`. The Job is a regular resource in Git managed by Argo CD; the completed Pod needs to remain long enough to observe.

Keep one `keep` ConfigMap in target, commit/push, and sync. Wait for Job `Complete`, then fetch the Job/Pod:

```sh
kubectl --context lab-cluster -n pruning-lab get jobs,pods
kubectl --context lab-cluster -n pruning-lab get job gc-foreground-demo -o yaml
kubectl --context lab-cluster -n pruning-lab get pods -l batch.kubernetes.io/job-name=gc-foreground-demo -o yaml
```

Substitute the name per run. Check the Pod's actual labels if your environment version uses a different label. Record the Job name/UID, Pod name/UID, and that the Pod's `ownerReferences` points to the exact Job UID.

### Step 2: Set Propagation for the Run Before Removing the Job from Source

For the foreground run:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
      - PrunePropagationPolicy=foreground
```

For the next two runs, replace the value with `background` or `orphan`. Confirm the live policy is right, and only then remove the corresponding Job manifest file from source.

Each time, check that the diff selects only the intended lab Job for deletion. Keep other resources unchanged so results are not confused with another release change.

### Step 3: Observe Starting Before Sending Prune

To watch progression, open a Job/Pod watch in another terminal before syncing. You can watch scoped to the lab namespace:

```sh
kubectl --context lab-cluster -n pruning-lab get jobs,pods --watch
```

After committing the Job removal, run a manual sync with prune on that exact Application. Read the operation and query directly by the recorded Pod name, not just by label after the owner disappears.

General expectations:

| Run | Owner Job | Dependent Pod |
|---|---|---|
| `Foreground` | Deleted via foreground flow | Cleaned up per corresponding dependency relationship |
| `Background` | May disappear before background cleanup finishes | Cleaned up afterward via GC; observe through completion |
| `Orphan` | Deleted per policy | May be retained; inspect `ownerReferences` afterward |

In a fast cluster, foreground/background can complete before your next `get`. Record accurately that you observed the final state rather than turning it into unrecorded proof of step-by-step ordering.

With `orphan`, the remaining Pod does not automatically become a resource managed by a new Application. It requires its own cleanup or handoff plan. This run uses a completed Pod so an unbounded task is not left running intentionally.

### Step 4: Clean Up Only the Known Scope

Record any orphaned Pods from the lab run by name and UID. If cleanup is needed, target only the confirmed objects from this lesson per lab procedures—never run a command deleting all Pods in a shared namespace.

Do not delete the namespace or Application as a shortcut for understanding propagation. Those actions can go through a different lifecycle flow and erase evidence from the experiment.

The mechanics of observing/deleting owners and dependents are presented in [Use Cascading Deletion in a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/use-cascading-deletion/). This lesson uses Argo CD prune to send the deletion request; `kubectl` observation commands do not replace that operation.

## 13. When an Operation Waits or Results Differ from Expected

| Symptom | What to Investigate |
|---|---|
| Prune has not started | Earlier resources/waves still waiting on health, Job not `Complete`, wrong revision, or prune not permitted |
| Prune skipped | `Prune=false`, resource still in target, or resource lacks expected tracking |
| Waiting for confirmation | `Prune=confirm` and candidates awaiting confirmation |
| Owner stuck in `Terminating` | Deletion timestamp, finalizers, blocking dependents, and involved controllers |
| Owner gone yet Pod remains | Background cleanup in progress, `orphan` selected, or ownership differed from expected |
| Pod recreated | Another controller/owner or source still generates that workload |
| Sync succeeded yet unintended objects remain | Directly inspect dependents, propagation, and other management sources |

Do not treat a single "pruned" line as proof all out-of-cluster resources finished cleaning up. Requests, owner lifecycle, dependent lifecycle, and external side effects must be checked against their own contracts.

If a gate is failing, fix its root cause. Do not turn off `PruneLast` just to get old resources deleted and let the operation finish without verifying whether the new state works.

If an unintended delete request has already been sent, inspect the real object and any side effects that occurred. Re-adding the manifest or turning off the policy is not a general undo for deletion.

## 14. Choosing a Policy by Lifecycle Rather Than Screen Speed

`Foreground` suits cases needing to track cleanup of dependents attached to an owner, though it can surface finalizers/dependencies that require handling. `Background` suits flows accepting asynchronous cleanup with post-check verification. `Orphan` suits only cases where retaining dependents is an understood design with an ongoing manager.

Do not pick `background` merely so owners vanish faster from the UI. Do not pick `orphan` to avoid reading a cleanup error. Do not add `PruneLast` as a promise of data preservation when no real backup or recovery procedure exists.

A brief record should note pruned resources, revision, gate conditions, passed propagation policy, before/after owners and dependents, and remaining cleanup items. If finalizers exist, record the controller and wait reason instead of writing only "Argo CD is stuck."

After changing application structure, review the policy again. A resource that previously had no dependents may gain lifecycle relationships from a new operator or controller, making deletion impact differ from earlier deployments.

## 15. Self-Check Questions

1. Which two different questions do `PruneLast` and `PrunePropagationPolicy` answer?
2. Does enabling `PruneLast` automatically enable prune permission for manual/automated operations?
3. Why should you not assume `PruneLast` waits for a `PostSync` smoke test to succeed?
4. Is a Pod referencing a ConfigMap automatically a dependent under that ConfigMap's `ownerReferences`?
5. At which progression stage do `foreground` and `background` differ, and why can their final snapshots look identical?
6. After `orphan`, who is responsible for the remaining Pod?
7. What does `deletionTimestamp` prove, and what does it not prove?
8. Why should you not strip finalizers or disable `PruneLast` just to make an operation stop waiting?

Controlling pruning requires connecting deployment order, health conditions, deletion requests, and dependent relationships. The two options in this lesson support different parts of that chain; their value lies in a workflow with clear inputs and evidence.
