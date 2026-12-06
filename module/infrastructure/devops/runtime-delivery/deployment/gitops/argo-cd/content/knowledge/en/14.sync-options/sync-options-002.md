# Evaluating Replace and Force for Resource Recreation Capability

`Replace` and `Force` change how Argo CD submits manifests to Kubernetes. They can be appropriate for a resource that needs a different update method or needs to be deleted and recreated, but they are not default choices for fixing every sync error.

What needs to be evaluated is not just whether the operation transitions to `Succeeded`. You must know whether the object keeps its UID, whether dependent resources are deleted, whether jobs are re-run, and whether data or services experience disruption. This lesson uses a ConfigMap and a Job in a test namespace to observe those differences.

## 1. Separating Desired State from the Apply Method

The manifest describes the desired state. Sync options partially determine how that state is sent to the API.

| Method | Basic Understanding |
| --- | --- |
| Client-side apply | Computes and applies changes using the client-side apply mechanism |
| Server-side apply | The API server manages the apply along with field ownership |
| Replace | Replaces the object configuration via a replace/create operation depending on existence |
| Force combined with Replace | Can delete the old object and create a new object with the same name |

The last two options do not turn an invalid manifest into a valid one. Permissions, schema, admission policies, quotas, and workload runnability must still be satisfied.

For example, if an image does not exist, recreating a Job will not make the image pullable. If a custom resource has a spec rejected by admission, deleting the old instance may leave a gap while the new one still cannot be created.

Therefore, before choosing a method, determine whether the failure lies in the apply operation, an immutable field, API permissions, or application runtime.

## 2. `Replace` Does Not Always Mean Delete and Recreate

When `Replace=true` is effective, Argo CD uses the replace branch for an existing resource or create if it does not yet exist, depending on the implementation and resource kind.

Example on a single resource:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Replace=true
~~~

A valid update via replace can preserve the UID. Single `Replace` should not be described as "every sync creates a new object."

However, replace also does not mean applying under a different name. It is an operation that updates configuration through a different method, has requirements on object contents, and remains subject to API rules. An immutable field can still be rejected.

Argo CD documentation cites manifests too large for the `last-applied` annotation mechanism as one reason to consider `Replace`. You should also evaluate server-side apply and field ownership impacts instead of automatically choosing replace for every large object. [Replace Resource Instead Of Applying Changes](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#replace-resource-instead-of-applying-changes)

The phrase "may have to recreate" is something to check by kind, combined options, and version—not a conclusion that every replace changes the UID.

## 3. `Force` Has Meaning in a Specific Context

A common pattern for a resource that needs to be deleted and recreated:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Force=true,Replace=true
~~~

For a regular Job in the lab, this combination allows the force-replace branch to execute and create a new run. The new Job can have the same name but a different UID.

Do not interpret `Force=true` in isolation as a "re-run everything" operation in every mode:

- In the client-side apply branch, force is handled according to the corresponding apply/force mechanism.
- In the replace branch, force can lead to delete and recreate.
- When using server-side apply without `Replace`, force does not become a delete/recreate command.

Argo CD documentation distinguishes the `Force`/`Replace` combination from server-side apply and `--force-conflicts`. [Force Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#force-sync)

The word "force" can appear in CLI flags, sync strategies, or conflict-handling mechanisms. Before predicting impact, read which options are effective and which execution branch is chosen.

## 4. Do Not Confuse `Force` with `force-conflicts`

Server-side apply's `--force-conflicts` relates to field ownership conflicts. It does not have the same meaning as deleting an object and creating a new UID.

Illustrative table for common branches:

| Replace | Force | Server-side apply | What to Expect |
| --- | --- | --- | --- |
| No | No | No | Apply using standard configuration |
| No | Yes | No | Client-side apply force; does not guarantee recreation every time |
| No | Yes | Yes | Do not infer delete/recreate from `Force` alone |
| Yes | No | Any | Replace/create takes precedence; can still fail on immutable fields |
| Yes | Yes | Any | Force-replace branch capable of deleting/recreating eligible resources |

`Replace=true` takes precedence over `ServerSideApply=true` according to documentation. Do not set both and assume server-side apply will protect you from replace behavior.

There is kind-specific handling in the sync engine code. Do not treat a summary table as a promise that every resource, especially `Namespace` or `CRD`, goes through the same delete/create path. [Apply branches in the sync engine](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

If the goal is solely resolving field ownership, investigate `managedFields` and design ownership. Do not immediately jump to recreating the resource just because you see the word "conflict."

## 5. Immutability Remains an API Rule

Some fields cannot be modified directly after an object is created. `Replace` is not a mechanism to bypass all validation.

For example, for a regular Job that has already run, changing the command in the Pod template is typically rejected because the template is subject to immutability constraints. Kubernetes has specific exceptions depending on state and version, but that does not mean every field of a Job can be updated arbitrarily. [Job update validation in Kubernetes](https://github.com/kubernetes/kubernetes/blob/master/pkg/apis/batch/validation/validation.go)

Way of thinking:

~~~text
Need to change an immutable field
          |
          v
Can it be modeled as a new object/run?
          |
          v
If recreation is required: evaluate lifecycle, data, and dependencies
          |
          v
Choose the method with a specific scope, then verify
~~~

You can rename a Job to represent a new run, or use a hook/workflow appropriate to the process. `Force`/`Replace` is one lifecycle design choice, not the only way to "upgrade a Job."

For a Deployment, many Pod template updates are supported via normal rollouts. Deleting and recreating an entire Deployment just to change an image can forfeit the benefits of the rollout mechanism Kubernetes already provides.

## 6. UID Is Key Evidence of Recreation

A Kubernetes name can be reused after the old object is deleted. The UID uniquely identifies a specific lifetime of an object.

~~~text
Before: Job/rerun-demo, UID = U1
After:  Job/rerun-demo, UID = U2
U1 differs from U2 -> a different object with the same name now exists
~~~

Kubernetes assigns a unique UID to each created object to distinguish different lifetimes with the same name identity. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/#uids)

Data to record:

| Field | Diagnostic Value |
| --- | --- |
| `metadata.uid` | Whether it is the same object |
| `metadata.creationTimestamp` | Creation time of the current object |
| `metadata.resourceVersion` | Current storage version; changing does not mean recreation |
| `metadata.ownerReferences` | Which owner dependent resources are attached to |
| Conditions/status | Controller processing results |
| Events and logs | Deletion, creation, execution, or error processes |

Do not rely solely on the name or `Synced` status. A new object with the same name can still be `Pending`, failing, or pointing to a different external resource.

## 7. Impacts to Evaluate Before Recreation

When an object is deleted, effects can propagate along dependency relationships.

| Resource Type | What to Evaluate |
| --- | --- |
| Job | Will the task re-run and repeat external side effects? |
| Deployment/StatefulSet | Pods, availability, identity, and rollout behavior |
| Service | Endpoints, allocated IPs, clients, and external systems |
| PVC/PV | Binding, reclaim policy, data, and storage backend |
| Custom resource | Finalizers, child resources, and operator actions |
| Shared resource | Other Applications or users depending on it |
| Namespace/CRD | Very broad scope and version-specific handling |

Kubernetes uses owner references and garbage collection to handle many dependent resources when an owner is deleted. Matching labels and names do not substitute for the owner's UID. [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/)

For persistent storage, recreating a PVC with the same name does not automatically guarantee reattaching the old data. Reclaim policy and the CSI/controller determine much of the lifecycle. [Persistent Volumes: Reclaiming](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#reclaiming)

Do not use force replace to test directly on a `Namespace`, `CRD`, or data resource just because a lab Job could be recreated. Each kind must be evaluated against its API and controller.

## 8. Delete and Recreate Is Not an Atomic Transaction

The sequence can have a gap:

~~~text
Object U1 exists
       |
       v
Request deletion of U1
       |
       v
Wait for deletion / finalizers / dependents
       |
       v
Create object U2
       |
       v
Controller processes U2 and workload starts
~~~

If the create step fails after the old object is gone, there is no generic mechanism to automatically restore U1 with its previous UID and state.

Reasons a new instance may fail to be created or become active include quotas, admission, permissions, image errors, missing volumes, external services, or a manifest that is no longer valid. A dry-run does not fully simulate the deletion process and everything that occurs between steps.

Even if the new instance is created successfully, it does not prove there was no disruption. A Service may temporarily lack endpoints, a Job may be re-running, or external data may not yet be ready.

When evaluating recreation capability, explicitly ask whether the object can tolerate being absent for a period of time and how the system recognizes the new version.

## 9. Choose a Narrow Option Scope

`Replace` can be set at the Application level:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - Replace=true
~~~

This configuration has a broad scope. If the reason only involves a single Job, prefer declaring the option on that resource itself:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: rerun-demo
  namespace: replace-force-lab
  annotations:
    argocd.argoproj.io/sync-options: Force=true,Replace=true
~~~

Do not confuse annotations on a workload resource with annotations on the `Application` object. To affect how a Job is synced, verify the annotation appears in the final rendered Job manifest.

CLI flags such as `--replace` or `--force` must also be read according to the operation's scope and selected resources. A sync-level flag can affect more resources than the one being addressed.

Do not assume `Replace=false` on a single resource overrides every Application-level `Replace=true` across all versions. You must read how options are actually combined; the surest way to narrow scope is to remove unnecessary broad options and declare them only on the evaluated resources.

## 10. Check Options in Both Desired and Live States

Before an operation, inspect both:

~~~shell
argocd app manifests replace-force-lab --app-namespace argocd
kubectl -n replace-force-lab get job rerun-demo -o yaml
argocd app get replace-force-lab --app-namespace argocd -o yaml
~~~

In the current sync engine code, the `Replace`/`Force` selection branch also checks annotations on the live object alongside the target and operation options. Therefore, removing the annotation from Git is not enough to assert that the very next sync will not use the old behavior.

This is an implementation/version-dependent detail that must be checked when planning option revocation. [How `shouldReplace` and `force` are computed](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

Information to record:

- Application-level options.
- Options/flags of the upcoming operation.
- Annotations in the rendered manifest.
- Annotations remaining on the live resource.
- Other options that could cause the resource to be skipped or change method.

If there are multiple sources, inspect the final manifest after source merging; a single standalone YAML file does not prove what the final annotations on the object are.

## 11. Do Not Equate `Replace`/`Force` with Prune or Hooks

Prune handles managed resources that are no longer in the desired state. Force replace can delete a resource that is still in the desired state in order to recreate it with the same name.

Therefore, `--prune=false` is not a guarantee that "this sync will not delete any objects" if a resource is processed by a method that recreates it.

Hooks are a different lifecycle design:

| Mechanism | Primary Question |
| --- | --- |
| Replace | By which method is the resource updated |
| Force replace | Whether to delete/recreate while processing that resource |
| Prune | Whether resources no longer in desired state are deleted |
| Hook | In which phase the resource runs and under what policy it is cleaned up |
| ApplyOutOfSyncOnly | Which resources are actually applied during the sync run |

A regular Job with a `Force`/`Replace` annotation does not automatically become a `PreSync` or `PostSync` hook. If a migration must run in a specific phase, design a hook and verify task idempotency.

When a resource is skipped by sync scope or optimization mechanisms, do not promise that `Force` will make it re-run in every operation. You must confirm the resource is actually included in the processing step.

## 12. Preparing an Observable Lab

Use a dedicated Application:

~~~text
Application: replace-force-lab
Namespace containing Application: argocd
Workload namespace: replace-force-lab
Source: dedicated test repository and branch
Resources: one ConfigMap and one log-only Job
~~~

Conditions:

- Manual sync; no auto-sync or other CI sending operations.
- Do not set Application-wide `Replace`/`Force`.
- Do not enable server-side apply or `ApplyOutOfSyncOnly` for the baseline cases.
- Do not use PVCs, external systems, hooks, or business data.
- The namespace exists or has a verified `CreateNamespace` mechanism.
- The example image can be pulled and complies with cluster policies.
- Record the revision of each step and the UID before changing.

The lesson does not require reproducing errors on a live serving system. If no suitable environment is available, you can analyze the algorithm alongside the manifests and build an expectation table before practicing.

The sync commands below perform real deployments in the lab. Inspect the Application, destination, and diff before running; do not copy them to another Application just because it also has kind `Job`.

## 13. Baseline: Creating the ConfigMap and Job for the First Time

Initial source manifest:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: replace-marker
  namespace: replace-force-lab
data:
  value: A
---
apiVersion: batch/v1
kind: Job
metadata:
  name: rerun-demo
  namespace: replace-force-lab
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    metadata:
      labels:
        app: rerun-demo
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo lab-run-A
~~~

Do not set TTL cleanup so the Job and its logs are retained for observation. The Job only prints one line; it sends no requests and modifies no data outside the cluster.

Commit/push baseline A, verify the source, and sync:

~~~shell
argocd app sync replace-force-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n replace-force-lab wait --for=condition=complete job/rerun-demo --timeout=120s
kubectl -n replace-force-lab logs job/rerun-demo
~~~

Check the exit code of each command. The baseline passes when the Job completes and its log contains `lab-run-A`.

Record the UIDs:

~~~powershell
$jobUidA = kubectl -n replace-force-lab get job rerun-demo -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read baseline Job UID'
}

$configMapUidA = kubectl -n replace-force-lab get configmap replace-marker -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read baseline ConfigMap UID'
}

Write-Output "Initial Job UID: $jobUidA"
Write-Output "Initial ConfigMap UID: $configMapUidA"
~~~

Keep both values or record them in your lab notes before the next step.

## 14. Case A: `Replace` on an Updatable Field

In the source, modify the ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: replace-marker
  namespace: replace-force-lab
  annotations:
    argocd.argoproj.io/sync-options: Replace=true
data:
  value: B
~~~

Keep the baseline Job unchanged. Commit/push the new revision, inspect the diff, and sync the lab Application.

Read back:

~~~shell
kubectl -n replace-force-lab get configmap replace-marker -o yaml
argocd app get replace-force-lab --app-namespace argocd --show-operation -o yaml
~~~

Compare:

~~~powershell
$configMapUidB = kubectl -n replace-force-lab get configmap replace-marker -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read ConfigMap UID after Replace'
}

Write-Output "UID before: $configMapUidA"
Write-Output "UID after: $configMapUidB"
~~~

For a regular ConfigMap with a valid `data` field update, expect data `B` and an unchanged UID. If the UID changed, check broad options/flags, concurrent operations, or whether the object was deleted by another component before concluding that `Replace` alone always recreates.

This case proves you must measure object identity, not just rely on the method name.

## 15. Case B: Changing the Job's Pod Template via Apply

Keep the ConfigMap from the previous case. Modify the Job's command in Git:

~~~yaml
command:
  - sh
  - -c
  - echo lab-run-B
~~~

Do not add `Replace` or `Force` to the Job yet. Commit/push and run a normal sync in the lab.

For the already-executed Job in this lesson, expect the Pod template update to be rejected by API constraints. Read the resource message in the operation rather than looking only at the overall phase.

Verify:

~~~shell
argocd app get replace-force-lab --app-namespace argocd --show-operation -o yaml
kubectl -n replace-force-lab get job rerun-demo -o yaml
kubectl -n replace-force-lab logs job/rerun-demo
~~~

The Job UID must still be compared against `$jobUidA`. A failed operation does not mean every resource in the Application stayed unchanged: other operations may have completed. The lab must record results per object.

Do not add infinite retries for an immutable error. It is a lifecycle/validation difference, not a transient network error.

## 16. Case C: `Replace` Alone Does Not Bypass Immutability

Add the annotation specifically on the Job:

~~~yaml
metadata:
  name: rerun-demo
  namespace: replace-force-lab
  annotations:
    argocd.argoproj.io/sync-options: Replace=true
~~~

Keep the Pod template requesting `lab-run-B`, commit/push, and sync. Expect that the API can still reject changing the Pod template of an existing Job; `Replace` alone does not disable immutability rules.

Read the effective options and message. If the Job was somehow recreated, check whether `Force` was present in a live annotation, an operation flag, or if another task deleted the Job. That is why the lesson started with a Job without options and manual sync.

Record:

| Data | Question |
| --- | --- |
| Target annotation | Is it strictly `Replace=true` only? |
| Live annotation | Is there a leftover `Force=true`? |
| Operation/CLI flags | Was force enabled at a broader scope? |
| UID | Did it actually change? |
| API result | On which field was it rejected? |
| Logs | Is there a new run or still the old log? |

Reviewing all of this data helps distinguish an immutability error from a recreation that occurred without the practitioner realizing it.

## 17. Case D: `Force` Combined with `Replace` on the Lab Job

Change the Job annotation in the source to:

~~~yaml
metadata:
  name: rerun-demo
  namespace: replace-force-lab
  annotations:
    argocd.argoproj.io/sync-options: Force=true,Replace=true
~~~

Keep the Job body logging `lab-run-B`. Inspect the diff, confirm only the one Job needs recreation, and sync:

~~~shell
argocd app sync replace-force-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n replace-force-lab wait --for=condition=complete job/rerun-demo --timeout=120s
kubectl -n replace-force-lab logs job/rerun-demo
~~~

Compare UIDs:

~~~powershell
$jobUidB = kubectl -n replace-force-lab get job rerun-demo -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read Job UID after Force Replace'
}
if ($jobUidB -eq $jobUidA) {
    throw 'No evidence Job was recreated: UID is still the same as baseline'
}

Write-Output "Old Job: $jobUidA"
Write-Output "New Job: $jobUidB"
~~~

Expected result: the Job with the same name has a new UID, ran with command B, and produced the corresponding output. Also check the new Pod and that its `ownerReferences` point to the new Job UID.

Do not merely look at `status.succeeded: 1` and treat it as run B. That status also existed on Job A; the current object's UID and logs are what allow verification.

The examples are hands-on instructions, not a report from a pre-run cluster.

## 18. What Re-Running the Same Manifest Means

In the manual lab, you can perform another full Application sync while the `Force`/`Replace` Job is still included in processing. Record the before/after UIDs and logs.

If the Job is recreated, this is a new run even though the command did not change. In real work, side effects can include sending duplicate emails, loading duplicate data, re-running migrations, or calling an API again.

A task that tolerates re-execution needs proper design: idempotency keys, persisted completion state, transactions, version checks, or an equivalent system mechanism. The `Force` annotation does not provide those guarantees.

Conversely, if scope or `ApplyOutOfSyncOnly` prevents the resource from being processed, do not expect the annotation alone to make the Job run automatically on a schedule. It remains part of an operation and execution plan.

If the goal is a periodic task, consider a `CronJob` or workflow system. If the goal is a release step, consider a hook with appropriate ordering and cleanup. The choice must be based on the task lifecycle.

## 19. Revoking Options After the Lab or One-Time Operations

If `Force`/`Replace` was only for a single recreation, do not leave the annotation in place indefinitely without intent.

Revocation sequence:

1. Keep manual sync mode to control the next sync.
2. Remove the option from the authoritative source and inspect the rendered manifest.
3. Confirm no Application-level `Replace`/`Force` or planned operation flags remain.
4. Read the annotations remaining on the live Job.
5. If your version considers live annotations, revoke the corresponding live annotation before the next non-recreating sync.
6. Sync using the chosen method and compare UIDs.

In the lab, the key on the Job contains only the two added options. After the source is fixed, you can remove that specific live annotation:

~~~shell
kubectl -n replace-force-lab annotate job rerun-demo argocd.argoproj.io/sync-options-
~~~

The command above modifies that specific live Job. Only use it as written when the key genuinely contains no other options that must be kept. In a real system, read and update the key contents to preserve intentional choices.

Do not merely set target `Force=false` and ignore a `Force=true` remaining on live if your version combines options in a way that still evaluates the live value. Verify after revocation using the manifest, live object, and operation.

To verify non-recreation, you can change a label in the Job metadata, keep the Pod template unchanged, and sync normally. The UID should remain unchanged if there is only a valid update and no other recreation path remains.

## 20. Distinguishing Option Revocation from Resource Recovery

Removing `Force`/`Replace` only changes how subsequent operations are handled. It does not restore:

- The UID of a deleted object.
- Status or run history of the old Job.
- Cleaned-up Pods/logs.
- Data deleted or written by the task.
- IPs or identities reallocated by external systems.
- Dependent resources already removed by garbage collection.

If creating the new instance fails after the old one is lost, inventory the current state and choose recovery via a valid manifest, backup, or the corresponding controller's procedure.

Do not manually edit UID or `ownerReferences` to fake an old object. Those identifiers participate in Kubernetes management mechanisms and must be created/set properly by the API and controllers.

A Git revert can bring the desired manifest back to a previous version, yet still create a new object or re-run a task. For external data, configuration rollback and data rollback are two different problems.

## 21. Diagnosing Unexpected Results

| Symptom | What to Check |
| --- | --- |
| `Replace` still fails on immutability | Does the API allow updating that field? |
| `Force` with SSA does not create a new UID | Is `Replace` present? Are you confusing `force-conflicts`? |
| Removed option in Git but still recreates | Live annotations, operation flags, Application-level options |
| `Prune=false` yet object was deleted | Recreation branch, hook cleanup, or another controller |
| Same-named Job without new logs | UID, Pod owner, rendered command, and actual status |
| Deleted successfully but creation fails | Admission, quota, permissions, manifest, and dependent resources |
| Resource stuck `Terminating` | Finalizers, controller cleanup, dependency relationships |
| Application `Synced` yet workload not running | Health, image, scheduling, and controller status |
| Resource does not re-run | Was it skipped by scope or `ApplyOutOfSyncOnly`? |
| Multiple objects affected unintentionally | Option/flag configured at a broad scope |

Read the exact error before adding multiple options at once. When you change one variable per run and record the UID, you can pinpoint exactly which method produced the result.

The lesson is complete when you have a comparison table for apply, replace, and force replace; UID evidence for ConfigMap/Job; an explanation of limits with SSA, immutability, prune, and data; and have revoked the test options according to plan.

An appropriate choice is one backed by lifecycle rationale, controlled scope, and post-execution evidence. A `Succeeded` operation is only one part of the outcome that must be evaluated.
