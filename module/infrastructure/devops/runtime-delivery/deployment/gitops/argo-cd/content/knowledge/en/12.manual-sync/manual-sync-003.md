# Tracking progress, per-resource results, and operation history

After starting a manual sync, an operator needs to track which version is deploying, how far the operation has progressed, which resources succeeded or failed, and what evidence remains afterward. A single resource showing applied does not prove the entire operation succeeded; a history line is also not a complete log of every attempt.

This lesson belongs to the **Manual Sync** chapter of module **DEVOPS_ARGO_CD**, focusing on observation and operation traceability. You will use the UI, CLI, and Application status to read progress, isolate per-resource outcomes, and link a deployment to its revision and change record.

## 1. Identifying four distinct information objects

| Information | Question to answer | Do not confuse with |
|---|---|---|
| Sync request | What deployment was requested, with which options and scope? | Final outcome |
| Operation | How is the current or just-finished execution doing? | Configuration status forever after |
| Current state | Do desired and live match, and are resources healthy? | Result at the time of an old operation |
| Deployment history | Which deployed revisions are still retained in history? | Complete audit of every action and error |

For example, an operation at 09:00 succeeded. At 09:10, someone edited the live state and the Application became OutOfSync. The historical operation result still describes the 09:00 run; current state must be read at 09:10.

If you simply take a green screenshot and reuse it for another release, the evidence is no longer tied to the exact action being verified.

## 2. Recording a baseline before starting

Before a manual sync approved under your environment's process, it is recommended to record:

- The Argo CD instance and the Application's name/namespace.
- Cluster, target namespace, and project.
- Source revision or revision set for multi-source Applications.
- Scope: full sync or a subset of resources.
- Influential options such as prune, apply strategy, or retry.
- Change/incident ticket link and the person responsible for monitoring.

Illustrative read commands:

```bash
argocd app get payments-staging --refresh --show-operation
argocd app diff payments-staging
argocd app history payments-staging
```

The name `payments-staging` is an example. Use the correct context/application namespace for your environment, especially when multiple systems share Application names.

If another operation is already running, understand it before triggering a new action. Do not treat someone else's closed terminal as proof that the controller has finished its work.

## 3. Monitoring via CLI after requesting sync

A typical invocation:

```bash
argocd app sync payments-staging
```

The CLI displays progress and results per the command's behavior. If intentionally running asynchronously:

```bash
argocd app sync payments-staging --async
```

`--async` lets the command return without waiting for the application to finish syncing. The exit code of submitting the request should not be interpreted as proof that deployment completed. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Monitor afterward using read operations:

```bash
argocd app get payments-staging --show-operation
argocd app get payments-staging -o tree
argocd app wait payments-staging --operation --sync --health --timeout 300
```

`app get` provides operation details and a resource tree; `app wait` waits for selected conditions within a time limit. Upon timeout, inspect the actual status rather than assuming the operation stopped. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/), [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

### Refresh means updating observation

`--refresh` requests updating information when reading. `--hard-refresh` also refreshes related source/target manifest caches. Do not use hard refresh as a substitute for sync or to force resources to succeed.

When investigating an operation, you usually need to read messages and resource statuses first; repeated hard refreshes do not fix quota, readiness, or hook errors.

## 4. Reading operation phase with message and timestamps

Common operation phases:

| Phase | How to read |
|---|---|
| `Running` | The operation is processing or waiting on a condition |
| `Terminating` | Operation termination has been requested and is being processed |
| `Succeeded` | Operation ended successfully according to its scope and executed steps |
| `Failed` | Operation ended with a failure outcome |
| `Error` | Operation ended in an error state; read the message to determine the cause |

Do not determine the root cause from the label Failed or Error alone. Messages, resource results, and logs tell you whether the failure occurred during apply, checks, connectivity, or processing at a given step. Operation statuses and result codes are defined specifically within Argo CD's sync engine. [Operation and sync result definitions](https://github.com/argoproj/argo-cd/blob/stable/gitops-engine/pkg/sync/common/types.go).

Read alongside:

- `startedAt`: when the operation started.
- `finishedAt`: when the operation ended, if available.
- `message`: explanation of the current stage or error.
- The sync result revision.
- Retry info if the operation has a retry mechanism.

An operation Running for a long time does not automatically mean the controller is stuck. It may be waiting for a Deployment to become Available, a Job to complete, a hook to be cleaned up, or previous-wave resources to reach health.

## 5. Individual resource results have their own role

When reading the results table, first fully identify each resource by group, kind, namespace, and name. Two resources with the same name in two namespaces are not the same object.

Common result codes for regular resources:

| Result | Meaning to check |
|---|---|
| `Synced` | Resource was applied successfully in the corresponding operation |
| `SyncFailed` | Processing the resource failed; read the message |
| `Pruned` | Resource was deleted as part of the prune action |
| `PruneSkipped` | Pruning was not performed; the reason is in the message/options |

`Synced` on a resource result is the outcome of the apply action, not proof that every capability provided by that resource is working. A Deployment may have been applied while still waiting on rollout; a Service existing does not prove requests through it behave as expected.

Hooks include additional fields for hook type, sync phase, and hook status. The status field of a resource result may not be populated the same way as for regular resources; a blank field does not prove a hook was skipped or failed. Read the exact hook/result structure and message. [ResourceResult structure in Argo CD](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/types.go).

### A missing result row does not necessarily mean an isolated error

Resources in a later wave may not have had their turn yet because an earlier wave is waiting. A sync scoped to only a few selected resources also does not produce the same result set as a full sync. Before troubleshooting each missing row as an error, check the operation scope and ordering.

## 6. Distinguishing operation phase from hook sync phase

Both fields can contain the word “phase” while describing two different axes:

```text
Operation phase: Running, Succeeded, Failed...

Resource/hook sync phase: PreSync, Sync, PostSync...
```

A hook can belong to `PostSync` while the current execution state is `Running`. The Application may have already applied many resources during Sync and now be waiting for that hook to finish.

```mermaid
flowchart LR
    A[PreSync hook] --> B[Sync-phase resources by wave]
    B --> C[Wait for health conditions]
    C --> D[PostSync hook]
    D --> E[Operation outcome]
```

Argo CD organizes steps by phase, wave, and resource conditions. A failure in an earlier step can prevent subsequent resources from being applied. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

When the message indicates it is waiting for a Job's completion, inspect that Job's status/logs rather than only seeing the Deployment is Healthy and concluding the operation should be done.

## 7. Tracking in the UI without depending on a fixed layout

On the Application page, look for these groups of information regardless of your UI version:

1. Source and tracked revision.
2. Current sync status and health.
3. Active operation or most recent operation outcome.
4. Resource list with messages/results.
5. History and retained deployments.

When opening a resource, check the live manifest, desired/diff when available, events, and logs of the relevant workload. Button labels and panel positions can change across versions; the content to verify remains the operation, revision, resource identity, and specific errors.

Do not confuse the current resource tree colors with a snapshot of an old operation's result. A resource may have changed health after the operation ended or been updated by another operation.

When preparing evidence for handover, include the Application/instance name, revision, and timestamp. Screenshotting a table without identifiers easily causes the recipient to associate it with the wrong environment.

## 8. Reading Application status via structured data

You can view the complete data when permissions allow:

```bash
argocd app get payments-staging -o yaml
kubectl get application payments-staging -n argocd -o yaml
```

Important paths:

| Path | Content |
|---|---|
| `status.sync` | Current comparison result and related revision |
| `status.health` | Current health |
| `status.conditions` | Current conditions/warnings/errors |
| `status.operationState` | Recorded operation details |
| `status.operationState.syncResult.resources` | Per-resource results of the operation |
| `status.history` | Retained deployment history |

Do not edit status to alter results. This is controller-recorded data, not a place to manually enter a success label.

### Example extracting details with PowerShell

```powershell
$appState = argocd app get payments-staging -o json | ConvertFrom-Json
$appState.status.operationState |
    Select-Object phase, startedAt, finishedAt, message

$appState.status.operationState.syncResult.resources |
    Select-Object group, kind, namespace, name, syncPhase, status, hookType, hookPhase, message
```

Using structured data avoids parsing fixed-width terminal columns. However, confirm the read command succeeded before using the output in scripts and verify the schema of your actual version.

If a field is absent, distinguish “no corresponding operation/result yet” from “failed to read Application”. Do not let a null value in a script silently evaluate to success.

## 9. Isolating failures using per-resource results

| Symptom | Additional evidence to gather | Next step |
|---|---|---|
| `SyncFailed` and `Forbidden` | API message, sync identity/permissions | Fix permissions or allowed scope |
| Apply rejected by admission | Rule/policy and resource content | Adjust manifest or resolve policy with owner |
| Waiting on Deployment health | Deployment conditions, ReplicaSet, and Pods | Check readiness, image, scheduling, volumes |
| Hook Running for long time | Job status, Pods, events, logs, and deadline | Determine whether work is running or stuck on a dependency |
| PostSync Failed | Check results and connectivity paths | Inspect deployed parts; do not assume automatic rollback |
| `PruneSkipped` | Prune options, resource policy, and message | Confirm whether intentional or incomplete |
| Resource absent from results | Scope, earlier phase/wave, and active operation | Check if not reached yet or outside sync scope |
| CLI timeout | Operation phase and current resources | Determine whether cluster is still processing or finished |

An illustrative read sequence for a waiting workload:

```bash
kubectl describe deployment payments -n payments-staging
kubectl get pods -n payments-staging -l app=payments
kubectl get events -n payments-staging --sort-by=.metadata.creationTimestamp
```

For a hook Job:

```bash
kubectl describe job payments-smoke -n payments-staging
kubectl logs job/payments-smoke -n payments-staging
```

Substitute the real resource names and selectors. Jobs may already have been cleaned up; Events have retention limits; old Pod logs may no longer exist. Plan to collect them during the operation if this data is needed for handover.

## 10. What does Deployment history tell you?

```bash
argocd app history payments-staging
```

This command lists retained Application deployment history, with IDs and revision/timestamp details depending on the output. [argocd app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/).

Distinguish three identifiers:

| Identifier | Scope |
|---|---|
| Argo CD Application History ID | One entry in that Application's history |
| Git commit SHA or chart version | The selected source content |
| Kubernetes Deployment rollout revision | That workload's Pod template history |

A History ID is not a Git SHA. A Deployment revision is also not the release number of the entire application.

For multi-source Applications, keep the revision set aligned with each source. A single chart version alone does not describe the values or additional manifests used in the same deployment.

### Checking the right source in a history entry

Cross-check history with the Application configuration and operation. If the Application now points to a new source, do not attribute the current source to an old entry without verifying the source recorded inside that entry.

With Git branches, the branch name indicates tracking intent; the SHA resolved at deployment time identifies the exact content. Two deployments of `main` can belong to two different commits.

## 11. Limitations: history is not a complete audit log

`revisionHistoryLimit` caps the number of stored deployment history entries. The Application documentation states the default is `10`; setting `0` retains no history. This setting serves retention and recovery purposes and should not be increased indefinitely to replace an operations logging system. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Beyond the entry limit:

- Do not assume every failed attempt produces a complete deployment history entry.
- `operationState` is the operation state held on the current object, not an immutable list of every operation ever run.
- Resource/hook logs can be cleaned up under their own lifecycles.
- Deleting and recreating an Application can lose the historical context of the old object.

Selective sync has an explicit limitation: Argo CD documentation notes that this action is not recorded in deployment history and does not run hooks. Therefore, an empty history entry does not prove nobody synced a resource. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

When long-term evidence is needed, combine Git/PR records, Argo CD logs, appropriate audit trails, and your organization's change records. Aggregate metrics are useful for trends but do not replace detailed results of a specific operation.

## 12. Linking operations to change records

You can attach operation metadata during sync if supported by your CLI:

```bash
argocd app sync payments-staging --info change=CHG-204 --info incident=INC-318
```

These IDs are examples. Info metadata helps link operations; do not enter tokens, passwords, or secrets into it. Verify how it is stored/displayed in your running version and continue maintaining the primary source of truth in your change process.

Suggested short record format:

```text
Application: payments-staging on staging Argo CD
Scope: full sync, options reviewed
Source: specific revision or revision set
Ticket: CHG-204
Start/End: observed timestamps
Operation: phase and final message
Failed/Waiting resources: identities and reasons if any
Post-deploy: sync status, health, and service check
Handover: owning team per process
```

Traceability is good when someone else can determine what was deployed and the actual outcome without guessing from “sync finished”.

## 13. Lab: monitoring a successful operation and a failed hook

This lab uses an existing namespace `gitops-manual-lab` and a separate repository. Only operate in a test environment you manage.

### 13.1. Resource and hook in Git

Manifest file in directory `labs/manual-observe`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: manual-observe
  namespace: gitops-manual-lab
data:
  release: lab-v1
---
apiVersion: batch/v1
kind: Job
metadata:
  name: manual-observe-check
  namespace: gitops-manual-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 60
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: check
          image: busybox:stable
          command:
            - sh
            - -c
            - echo observing-lab-operation; sleep 20; exit 0
```

This is a simulated hook to provide time for observation, not proof of any real business criterion. The image tag is illustrative; replace with an approved artifact and pin according to lab rules if required.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: manual-observe-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/manual-observe
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-manual-lab
```

Replace the repository with your real source and ensure project/permissions are appropriate. The lab leaves automated sync disabled so actions and observation points are explicit.

### 13.2. Success run: observing while the hook is running

After creating the Application and reviewing the diff:

```bash
argocd app sync manual-observe-lab --async --info change=LAB-OBSERVE-01
argocd app get manual-observe-lab --show-operation
kubectl get jobs -n gitops-manual-lab
kubectl logs job/manual-observe-check -n gitops-manual-lab
```

While the Job is still running, record how the ConfigMap was processed, the operation phase, the hook's sync phase, and the waiting message. Then wait for the result:

```bash
argocd app wait manual-observe-lab --operation --sync --health --timeout 120
argocd app get manual-observe-lab --show-operation
argocd app history manual-observe-lab
```

Verify the source revision, start/end timestamps, and the history entry if created by the operation. A succeeded hook may already have been cleaned up, so reading logs afterward may no longer return live data.

### 13.3. Failure run: resource updated but hook fails

Make an intentional Git change:

```diff
 data:
-  release: lab-v1
+  release: lab-v2
```

At the same time, change the end of the hook command to `exit 1`. Review and sync the new lab revision, monitoring with the same set of commands.

Questions to answer:

1. Is the live ConfigMap already `lab-v2`?
2. The hook is PostSync, yet what is its final execution status?
3. How do the operation phase and message reflect the error?
4. Does history retain the failed attempt as completely as you assumed?
5. What additional evidence must be collected before the next operation?

Do not assume all resources are rolled back when a hook fails. This run demonstrates that individual resource results and overall operation outcome must be read separately.

### 13.4. Traceable fix and verifying the new state

Create a commit restoring the hook to a passing result per the lab goal, then sync again. Record this as a separate operation with its corresponding revision/configuration rather than editing the old report to say “never failed”.

Compare `operationState` before/after and retained history to see why evidence must be saved when an incident happens instead of relying solely on the latest status.

## 14. Pitfalls that produce inaccurate reports

| Hasty conclusion | Proper verification |
|---|---|
| `--async` command succeeded so release is complete | Monitor operation alongside health and service checks |
| One ConfigMap row Synced so whole app succeeded | Check waiting resources/hooks and final operation phase |
| No new history so no action occurred | Check selective sync, failed results, and other audit sources |
| History ID matches rollout number so same version | Cross-check Git/chart revision and scope of each ID |
| CLI timeout means cluster stopped | Read current operation/Job status |
| Hook missing means it never ran | Check cleanup policy and collected logs |
| Old operation Succeeded means live is still fine | Read current sync/health with timestamp |
| Immediate re-sync will clarify the error | Collect current results first so context is not lost |
| Keeping only a green screenshot is enough | Keep identity, revision, timestamps, and partial results |

## 15. Concluding monitoring with a scoped summary

A manual sync monitoring pass meets its goal when you can state: what deployment was requested, which operation executed it, which resources applied or failed, why there was a wait, the final outcome, and the Application's state afterward.

History helps trace back deployed revisions, operation status helps investigate an execution, and current state plus service tests confirm what is happening now. Using all three together with change records keeps manual actions accountable and explainable inside a GitOps workflow.