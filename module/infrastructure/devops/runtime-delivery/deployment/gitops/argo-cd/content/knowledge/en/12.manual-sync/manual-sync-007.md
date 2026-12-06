# Terminating a running operation and checking remaining live state

When a sync deploys the wrong revision, waits too long on a hook, or needs to yield control back to an operator, you may need to terminate the running operation. In Argo CD, this action is performed via `argocd app terminate-op` or the corresponding UI action.

Stopping an operation does not restore the cluster to its pre-deployment state. Some manifests may already have been applied, some resources may already have been pruned, and Kubernetes controllers may continue processing configurations they already received. Therefore, the required outcome has two parts: the target operation is no longer running, and the actual state remaining after termination has been inventoried well enough to choose the next step.

## 1. Distinguishing the layers that can be stopped

A deployment involves several distinct processes. Each action affects only one scope:

| Action | Primary scope | What still must be checked |
| --- | --- | --- |
| Pressing Ctrl+C in terminal | The running or waiting CLI process | Whether the server-side operation continues |
| Wait timing out | The caller's wait step | What sync, hooks, and workloads are still doing |
| Terminate operation | The Application's operation in Argo CD | Applied changes and ongoing cluster work |
| Pausing auto-sync | Ability to trigger automatic syncs per policy | Already-running operations and workload controllers |
| Pausing a Deployment | Rollout behavior of that Deployment | Argo CD, Jobs, operators, and other resources |
| Canceling a task in an external system | That service's task | Kubernetes state and side effects already produced |

For example, closing a CLI running `app wait` does not automatically send a terminate request. Conversely, terminating an operation may cause Argo CD to handle stopping hooks, but it does not mean a database transaction sent by a hook will be rolled back.

Before acting, state the target accurately: “terminate the operation of Application X” is different from “stop every process using data Y”.

## 2. Understanding how terminate-op works

Syntax:

~~~shell
argocd app terminate-op APPNAME --app-namespace APPLICATION_NAMESPACE
~~~

With the illustrative Application:

~~~shell
argocd app terminate-op catalog-dev --app-namespace argocd
~~~

`argocd` here is the namespace containing the Application, not the namespace of all workloads. The CLI sends the request to Argo CD; required permissions and behavior depend on your installation. [terminate-op reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/)

In the current implementation, the API marks the operation as `Terminating`, and then `application-controller` handles ending it. The API checks sync permission on the Application. If no eligible operation remains, the API may return a message stating no operation is in progress. [TerminateOperation handling in the API server](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go)

This is an asynchronous process. The command returning success confirms the request was handled at the API step; it is not enough to conclude all related resources stopped running. Re-read the operation and the cluster.

The final phase name can surprise newcomers: an operation terminated by an operator usually ends in `Failed` with a message confirming termination, or `Error` if ending it encountered an error. Do not expect the phase to be `Succeeded` to recognize that the stop request took effect.

## 3. What already happened is not automatically rolled back

An operation can perform many actions before receiving terminate:

~~~text
New ConfigMap applied
        |
        v
Deployment Pod template changed
        |
        v
Job running
        |
        v
A subsequent wave not yet executed
        |
        v
Terminate request sent
~~~

The remaining state can be a mix of old and new versions. This must be inspected directly, not assumed to be a single uniform failure state inferred from the operation phase.

Examples:

- An updated ConfigMap keeps its new values.
- A Deployment that received a new template may continue rolling out under the Kubernetes controller.
- A regular Job already created may continue running under the Job controller.
- A running hook may be deleted by Argo CD during termination handling.
- A resource that received a delete request may remain Terminating due to finalizers.
- A request to provision a database or run an external workflow may already have been accepted.
- Modified volumes or external data do not revert to the old version via terminate.

Terminate is also not a command to delete all resources of an Application. If specific resources need deletion or restoration, that is a subsequent decision based on an actual inventory.

## 4. Inspecting the operation before requesting termination

First verify the right context and Application:

~~~shell
argocd context
argocd app get catalog-dev --app-namespace argocd --show-operation -o yaml
~~~

In the output, read:

| Field or information group | What to record |
| --- | --- |
| Application name and namespace | Correct target to stop |
| Project and destination | Correct cluster, namespace, and management scope |
| `operation` | Whether a request is currently being processed |
| `status.operationState.phase` | Running, Terminating, or already finished |
| `startedAt`, `finishedAt` | Timestamps to distinguish deployment runs |
| `syncResult.revision` or `revisions` | Exact source the operation is executing |
| `syncResult.resources` | Processed resources, hooks, phases, and messages |
| `operationState.operation` | Dry-run, prune, sync options, and retries of the operation |

Do not rely on old terminal output if someone else could have acted on the Application. A newer sync may have replaced the operation you had in mind.

For multi-source Applications, record the full revision set and corresponding source mapping of that operation. Do not mechanically pair a newly modified `spec.sources` with the `revisions` list from an older operation.

Start time, revision, and waiting resources help the operator explain why termination was needed and verify afterward that the exact intended run stopped.

## 5. Preserving needed evidence while time permits

If an emergency stop is needed to limit further impact, prioritize submitting the stop request appropriately and capture diagnostics immediately after. When time allows observation, capture state before terminating so hook details are not lost when cleanup runs.

Useful evidence includes:

- Application YAML or JSON.
- Resource list with operation messages.
- Source manifests at the revision the operation is using.
- Logs of the blocking hook or workload.
- Status of related custom resources, Jobs, or Deployments.
- Timestamp when terminate was sent and who performed it.

You can list resources with:

~~~shell
argocd app resources catalog-dev --app-namespace argocd
~~~

When using kubectl to fetch logs or statuses, verify kube-context independently from the Argo CD context. A Kubernetes client pointing to the wrong cluster returns unrelated data even if namespace and Deployment names match.

Store evidence where access controls are appropriate. Logs and manifests can contain connection info or sensitive data; include only what is needed in incident records.

## 6. Submitting terminate and checking the CLI outcome

PowerShell example:

~~~powershell
$application = 'catalog-dev'
$applicationNamespace = 'argocd'

argocd app terminate-op $application --app-namespace $applicationNamespace
$terminateExitCode = $LASTEXITCODE

if ($terminateExitCode -ne 0) {
    argocd app get $application --app-namespace $applicationNamespace --show-operation -o yaml
    throw "Terminate request failed. Original code: $terminateExitCode"
}
~~~

Check `$LASTEXITCODE` immediately after the terminate command. Save it before running read commands because those overwrite the held exit code.

If you receive “no operation in progress”, re-read status rather than repeating terminate in a loop. The operation may have just finished, may not have been fully initialized by the controller when sent, or you may be pointing at the wrong Application. Base conclusions on updated status and workload state, not just the message string.

If permission is denied, verify the account, project, and Application being targeted. Read permission does not imply terminate permission. Do not switch to editing status directly just to bypass API authorization.

In the UI, open the right Application, check the displayed operation, and select the corresponding terminate action. Button placement may differ by version, but re-reading state afterward remains necessary.

## 7. Waiting for the operation to finish properly

After sending the request, you can wait until the operation is no longer processing:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --operation --timeout 120
~~~

Choosing `--operation` alone is deliberate. A default wait may also wait for Synced and Healthy; after termination, those conditions may not be met because the Application was left partially deployed. Waiting for all conditions would mislead an operator into thinking the stop request was not processed.

Read back afterward:

~~~shell
argocd app get catalog-dev --app-namespace argocd --refresh --show-operation -o yaml
~~~

Confirm:

- The target operation has an appropriate terminal phase.
- The message indicates termination or another ending error.
- A finish time is present and the target operation request is no longer active.
- No new operation just started and replaced it.
- Any cleaned-up resources have been checked separately.

`wait --operation` does not require the operation to be Succeeded and does not confirm all external processes stopped. It is solely a step to observe operation status. [app wait reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

The wait timeout only limits how long the CLI waits. If it expires, fetch fresh status and diagnose the cause; do not conclude the whole system stopped simply because the wait timed out.

## 8. Understanding how Argo CD handles hooks

Do not say “terminate only stops waiting; hooks definitely keep running”. The current sync engine implementation handles stopping running hooks, including associated cleanup and deletion requests when needed. This process is asynchronous and can encounter errors. [Sync engine Terminate mechanism](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

Nor should you say “terminate guarantees everything the hook did stops”. Distinguish:

| Object | What may be observed after terminate |
| --- | --- |
| Hook Job in Kubernetes | Requested for deletion, deleting, deleted, or cleanup failed |
| Hook Pod | May still be terminating or not yet cleaned up |
| Non-hook Job | Not governed by the same hook cleanup rules |
| External task created by a hook | Must be checked in the system that accepted the task |
| Committed data changes | Require a dedicated data procedure if correction or reversal is needed |

If a hook already sent a remote migration request, deleting the Pod only stops the process on the Pod side as Kubernetes executes termination. The database or remote service may continue, have partially completed, or have committed results.

Hook documentation notes that out-of-cluster work and long-running tasks need progress reporting and idempotent/repeatable handling. Ending the operation does not automatically stop side effects the hook already initiated. [Hook notes in Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

## 9. Inventorying remaining Kubernetes state

After the operation ends, read live state rather than inferring from source manifests:

~~~shell
kubectl -n catalog-dev get deployments,replicasets,pods,jobs,services
kubectl -n catalog-dev get configmaps
~~~

The resource types listed above are examples only. Add PVCs, custom resources, Ingresses, or cluster-scoped resources if the Application manages them. `kubectl get all` also does not list every relevant object kind.

For each affected resource, record a row:

| Identity | What changed | Current state | Remaining active work | Decision needed |
| --- | --- | --- | --- | --- |
| API Deployment | Template changed | New Pods Progressing | Deployment controller still rolling out | Keep new version or recover |
| ConfigMap | New data applied | Present | Application may already read new values | Verify compatibility |
| Hook Job | Created | Deleting or deleted | Check Pods and external tasks | Confirm cleanup |
| Pruned resource | Deletion requested | Absent or Terminating | Finalizer/controller still processing | Assess recoverability |

An operation output line showing Synced for a Deployment only reports that the apply action was recorded; it does not describe full Pod progress. Read the Deployment and ReplicaSet to see how far the new template has progressed.

For custom resources, inspect `generation`, `observedGeneration`, and conditions per the operator's contract. Terminating Argo CD's operation does not turn off that operator; the controller may continue creating, updating, or deleting child resources according to the spec it received.

## 10. Inspecting Jobs, Pods, and deleting objects individually

For a specific Job:

~~~shell
kubectl -n catalog-dev get job catalog-check -o yaml
kubectl -n catalog-dev get pods -l batch.kubernetes.io/job-name=catalog-check
kubectl -n catalog-dev describe job catalog-check
~~~

Names and labels must come from actual Jobs/Pods; examples do not prove every cluster has a Job with that name. If logs are needed, read them before Pods are cleaned up when conditions permit.

Kubernetes Jobs have a controller managing Pods and task completion. A regular Job can continue under its own policy even after the Argo CD operation ends. [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/)

An object with `metadata.deletionTimestamp` can still exist. Read `metadata.finalizers`, ownerReferences, events, and the responsible controller. Kubernetes uses finalizers to finish required cleanup before removing the object completely. [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)

Do not strip finalizers as a default step to “make termination finish”. Doing so can skip cleanup or resource protection. First identify which component owns the finalizer and why it has not completed.

Also do not bulk-delete every Job/Pod carrying the Application label to stop a hook. Labels can be shared; resource identity and ownership must be verified before targeted action.

## 11. Checking automation that might trigger a follow-up operation

Terminate targets only the running operation. It does not edit Git sources or disable every path that can start a new sync.

Inspect control sources:

| Source | What to check |
| --- | --- |
| Auto-sync | Whether it is enabled and whether new revision/parameters exist |
| Self-heal | Whether live differing from desired could trigger reconciliation |
| Retry | Whether the target operation is retrying or has stopped completely |
| CI/CD | Which jobs could submit another sync request |
| ApplicationSet | Which template/controller manages the Application spec |
| Parent Application | Whether the Application definition could be reverted to an old config |
| Other operators | Whether concurrent actions are hitting the same Application |

Do not claim auto-sync will definitely re-run the same commit immediately after terminate. Argo CD has rules covering revision, parameters, previous results, and automated policies. Conversely, do not treat terminate as a guarantee no other sync will happen. New revisions, other source changes, or CI requests still must be controlled. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Distinguish retries of the current operation from a new operation. Current controller code does not send an operation through the normal retry branch while handling termination, yet that is not a kill switch for all external automation. [Operation and retry handling in the controller](https://github.com/argoproj/argo-cd/blob/master/controller/appcontroller.go)

If an incident requires preventing further deployments during an investigation window, apply the appropriate pause mechanism at the true management source and verify the active configuration. For Applications managed by an ApplicationSet, editing the child Application directly may be overwritten. Document how to re-enable afterward.

## 12. Why terminate does not replace pause or rollback

If a Deployment already received a new Pod template, the Deployment controller is responsible for executing the rollout. Terminating a sync does not set `spec.paused` on the Deployment. When a rollout pause is needed, that is a separate action with Kubernetes semantics and must be coordinated with GitOps so it is not reconciled back. [Paused Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#paused)

Similarly, terminate does not pick an old revision and re-apply it. Recovery usually requires an explicit choice:

| Recovery direction | When appropriate |
| --- | --- |
| Fix the issue and proceed to desired state | The new version is still the right target and the error is fixable |
| Revert the change in Git source | Need to bring desired state back to a known configuration |
| Re-select the source revision set | Need to re-establish a specific config, possibly across multiple sources |
| Restore data | Data was altered or deleted and old manifests are not enough |
| Clean up remaining resources | Specific temporary objects or leftover tasks have been identified |

If the desired definition still requests the broken version, a manual cluster fix may only last temporarily. If rolling back manifests leaves an incompatible data schema, the application may still fail. Therefore, choose the recovery step after knowing what state resources and data are in.

Do not require the Application status to turn green right after terminate to consider stopping complete. OutOfSync or Degraded may accurately describe a partially deployed state that needs follow-up action.

## 13. Practice lab: creating a controlled partial state

This lab uses a dedicated Application named `terminate-lab`, workload namespace `terminate-lab`, and a repository you manage. Do not use business data or hooks calling external services.

The goal is to observe three things:

1. A ConfigMap in an earlier wave already changed.
2. A hook Job in a middle wave is running when terminated.
3. A Deployment in a later wave still keeps the old configuration if not yet processed.

Prepare a test branch, such as `lab-terminate`, and a `terminate-lab` directory holding manifests. Create an Application pointing to that directory with manual sync; verify no ApplicationSet, parent Application, or CI modifies it automatically. The namespace should already exist or the installation should have a lab-approved namespace creation option.

An illustrative Application definition, replacing repository and destination with real values:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: terminate-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/argocd-labs.git
    targetRevision: lab-terminate
    path: terminate-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: terminate-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

The repository above is an illustrative address, not a pre-hosted source. The project must permit the source, cluster, namespace, and resources used. The lab only uses ConfigMap, Deployment, and Job in the lab namespace.

Before starting, re-check the effective Application: no auto-sync, no custom retry, no force/replace, and no hooks outside the lab scope.

## 14. Creating initial state A

In the source directory, create a ConfigMap and Deployment:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: termination-marker
  namespace: terminate-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
data:
  stage: A
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: termination-demo
  namespace: terminate-lab
  annotations:
    argocd.argoproj.io/sync-wave: "1"
spec:
  replicas: 1
  selector:
    matchLabels:
      app: termination-demo
  template:
    metadata:
      labels:
        app: termination-demo
      annotations:
        lab.example.com/stage: A
    spec:
      containers:
        - name: sleeper
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - sleep 3600
~~~

The image is an example for a lab environment; confirm the registry is reachable and the image meets cluster policies before practicing. The workload simply sleeps to illustrate Kubernetes state, not a tested user-serving service. The ConfigMap is an observation marker and is not mounted into the Deployment.

Commit and push state A, recording the full commit. Inspect manifests/diff and sync in the verified lab Application:

~~~shell
argocd app sync terminate-lab --app-namespace argocd --prune=false --dry-run=false
argocd app wait terminate-lab --app-namespace argocd --sync --health --operation --timeout 300
~~~

Proceed only after reading ConfigMap A and annotation A on the Deployment's Pod template:

~~~shell
kubectl -n terminate-lab get configmap termination-marker -o yaml
kubectl -n terminate-lab get deployment termination-demo -o yaml
~~~

If the baseline is not reached, resolve image, permission, or manifest issues before creating the terminate scenario.

## 15. Creating state B with a waiting hook

Edit two values in the Git source:

~~~text
ConfigMap termination-marker: data.stage from A to B
Deployment termination-demo: Pod template annotation lab.example.com/stage from A to B
~~~

Add a Job hook in wave 0:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: termination-hold
  namespace: terminate-lab
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/sync-wave: "0"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  template:
    metadata:
      labels:
        app: termination-hold
    spec:
      restartPolicy: Never
      containers:
        - name: hold
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo lab-hook-started; sleep 600; echo lab-hook-finished
~~~

The Job command only logs and sleeps without calling external systems. The 600-second duration creates an observation window; this is not a hook pattern to use in production workflows.

Commit and push B, recording the full commit. Verify the branch points to B with no intervening changes. Check the diff, then submit an asynchronous sync to real commit B:

~~~powershell
$revisionB = 'YOUR_FULL_COMMIT_B'

if ($revisionB -eq 'YOUR_FULL_COMMIT_B') {
    throw 'Please replace with full commit B from the lab repository'
}

argocd app sync terminate-lab --app-namespace argocd --revision $revisionB --async --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) {
    throw 'Could not start lab operation'
}
~~~

Monitor until ConfigMap is B, the Job is active, and the Deployment Pod template is still A. If the hook has already finished or the Deployment moved to B, do not use that run to conclude terminate failed; the mid-wave pause scenario was not caught at the right moment.

## 16. Terminating and cross-checking lab state

Save the operation state and hook logs if still readable:

~~~shell
argocd app get terminate-lab --app-namespace argocd --show-operation -o yaml
kubectl -n terminate-lab logs job/termination-hold
~~~

Submit terminate and wait for the operation:

~~~shell
argocd app terminate-op terminate-lab --app-namespace argocd
argocd app wait terminate-lab --app-namespace argocd --operation --timeout 120
argocd app get terminate-lab --app-namespace argocd --refresh --show-operation -o yaml
~~~

In scripts, check the exit code of each command, not just the last line. Cross-check revision B and the start timestamp of the terminated operation.

Read actual state:

~~~shell
kubectl -n terminate-lab get configmap termination-marker -o yaml
kubectl -n terminate-lab get deployment termination-demo -o yaml
kubectl -n terminate-lab get job termination-hold -o yaml
kubectl -n terminate-lab get pods
~~~

With proper timing, expected observations are:

| Object | Observation to verify |
| --- | --- |
| Operation B | Ended with termination message or recorded cleanup error |
| ConfigMap | Still has stage B; did not automatically revert to A |
| Deployment | Pod template still has stage A if wave 1 did not execute |
| Hook Job | May be absent or deleting per the running version's cleanup behavior |
| Hook Pod | Check separately whether still running or terminating |
| Application | May be OutOfSync since desired B still differs from Deployment A |

A NotFound response for the Job is observation data showing the object is gone, not an error to fix by immediately recreating the Job. If the Job still exists, inspect `deletionTimestamp`, finalizers, status, and cleanup messages before deciding action.

The lab achieves its goal when it demonstrates the difference between a stopped operation and a cluster state that already received part of B.

## 17. Choosing the next step from remaining state

After the lab, there are two clear paths to continue learning:

**Keep state B.** Edit or remove the waiting hook in Git, review the diff, and create an intentional new revision. Then run a full planned sync so the Deployment reaches state B. Re-running must account for hooks potentially running again; do not assume the old operation resumes line-by-line from where it stopped.

**Return to intent A.** Revert the lab changes in Git so both ConfigMap and Deployment request A again, while removing the waiting hook from the source per plan. Review the diff and sync the recovery revision. Do not expect terminate to perform this branch automatically.

In real systems, the decision also depends on data, version compatibility, and pruned resources. Before the next sync, re-check scope, revision, and options; do not blindly add prune or force just to erase all traces of the previous operation.

For leftover temporary hooks, confirm the exact name and ownership, then handle per a verified cleanup plan. Do not use a namespace deletion command to finish the observation step: that action has a far wider scope than stopping an operation and destroys evidence needed for analysis.

## 18. Diagnosing when an operation stays Terminating

If `Terminating` persists, classify where it is blocked:

| Cause group | Evidence to inspect |
| --- | --- |
| Application-controller unable to process | Pods, logs, leader/shard, and related queues per installation |
| Cannot build sync state | Source, repo-server, manifest, or project errors in messages |
| Cannot reach destination cluster | Cluster connection, API server, and auth errors |
| Hook cleanup denied | Get/update/delete permissions on the specific hook resource |
| Finalizer or deletion incomplete | deletionTimestamp, finalizers, events, owning controller |
| Another operation arrived | New startedAt, revision, and initiatedBy |
| UI or data is stale | Re-read Application via CLI and compare timestamps |

Restarting the controller is not a substitute for rollback or terminate. Once back up, the controller may resume reconciling stored state. If a component restart is needed to fix an infrastructure issue, state the purpose clearly and continue verifying the operation afterward.

Do not delete `status.operationState` or `operation` directly as a first troubleshooting step. Erasing operation traces does not prove cleanup ran, hooks stopped, or data state is consistent. Manual state-repair steps should only be considered with evidence and version-specific operational guidance after understanding the root cause.

## 19. Completion criteria and state handover

A useful outcome record should answer:

- Which Application, cluster, and operation were requested to terminate?
- Which revision or revision set did the operation use?
- Did the API request succeed, and what are the final phase and message?
- Which resources changed, were deleted, or remain unprocessed?
- Which hooks, Pods, Jobs, and external tasks are still active?
- Which auto-sync, CI, or controllers can still trigger further changes?
- Is the post-handling desired state keeping the new version or returning to a specific config?
- Were recovery steps completed or what still needs to be done?

The exercise is complete when there is evidence the target operation ended, actual state was inspected, and a next decision was made based on that inventory. Do not use the word Failed on the operation alone to conclude the entire system is broken, nor use Healthy alone to ignore a new configuration applied only halfway.

The key skill is reading the boundary accurately between a stop request, Argo CD's handling, and remaining work inside Kubernetes or external systems. That boundary enables operators to stop the right target and recover from actual existing state.