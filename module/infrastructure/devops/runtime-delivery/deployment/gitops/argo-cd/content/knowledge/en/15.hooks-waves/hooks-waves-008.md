# Handling Failed, Hanging, or Re-Executed Hooks

When a hook does not finish as expected, operators need to know whether the work was never created, failed, is still progressing, or was recreated by another run. These situations can all appear beneath an operation showing `Running`, yet their root causes and recovery paths differ.

This lesson belongs to the **Hooks and waves** chapter of the **DEVOPS_ARGO_CD** module. The focus is collecting evidence, bounding blast radius, and fixing with traceability before retrying, especially when a hook has touched a database or off-Kubernetes system.

## 1. Read Three Types of State Separately

| Layer | Examples | Question it answers |
|---|---|---|
| Argo CD operation | Running, Succeeded, Failed, Error | Where is the overall execution? |
| Hook in workflow | PreSync, Sync, PostSync | Which deployment milestone does this task belong to? |
| Execution resource | Job/Pod conditions, exit code, events | How did Kubernetes run the task? |

A PostSync hook showing `Running` does not mean the Sync workload failed to apply. A PreSync hook that has not succeeded can leave downstream resources unprocessed.

If PostSync fails after the workload has already changed, do not assume Argo CD reverted the workload to the previous version. The phase tells you which parts may already have taken effect before the failure.

### First Triage Classification

```text
Hook resource not seen
Hook exists, no running process yet
Process exists, has not finished yet
Job is Failed or Complete
Another resource exists with the same name but different UID
```

Start from a concrete observation and inspect the related operation, rather than syncing again to see if the error disappears on its own.

## 2. Collect Evidence Before Cleanup or Starting a New Run

A minimal evidence bundle:

- Argo CD instance, Application, and the namespace holding the Application.
- Revision or revision set, source configuration, and operation under investigation.
- Phase, wave, and name/namespace/UID of the hook.
- Job spec, status, conditions, deadline, and Pods belonging to the Job.
- Logs, exit codes, events, and observation timestamps.
- Confirmed or undetermined off-cluster side effects.

Illustrative read commands:

```bash
argocd app get catalog-staging --show-operation
argocd app get catalog-staging -o yaml
kubectl get job catalog-precheck -n catalog-staging -o yaml
kubectl describe job catalog-precheck -n catalog-staging
kubectl get pods -n catalog-staging -l batch.kubernetes.io/job-name=catalog-precheck
```

Substitute the names of your actual resources. `app get` provides operation details and structured output to link results to the exact run. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

### Logs Must Belong to the Right Pod and Container

```bash
kubectl logs POD_NAME -n catalog-staging -c step --timestamps
kubectl describe pod POD_NAME -n catalog-staging
```

If a container in the same Pod restarted and previous logs are still retained, you can also read:

```bash
kubectl logs POD_NAME -n catalog-staging -c step --previous --timestamps
```

`--previous` does not retrieve logs from every old Pod. When a Job has multiple Pods, identify each Pod to read; `logs` on the Job alone may not represent all attempts. [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/).

Cross-check `ownerReferences`/UID so you do not mix up Pods from an old Job and a new Job sharing the same name.

## 3. Use a Short Decision Tree to Pick the Investigation Path

```mermaid
flowchart TD
    A[Hook did not reach expected outcome] --> B{Does Job or hook resource exist?}
    B -- No --> C[Scope, phase, rendering, create permissions, cleanup]
    B -- Yes --> D{Does Job have a final outcome?}
    D -- Failed --> E[Conditions, exit code, events, and existing side effects]
    D -- Not yet --> F{Has the Pod been able to run?}
    F -- No --> G[Scheduling, image, volumes, admission]
    F -- Yes --> H[Progress logs, dependencies, timeouts, locks]
    D -- Complete --> I[Cross-check operation, real outcome, and cleanup]
    E --> J[Decide fix and conditional retry]
    G --> J
    H --> J
    I --> J
```

The tree guides data gathering. A Job can experience multiple errors over time; read messages and timestamps rather than clinging to the initial diagnosis.

When a hook affects off-cluster systems, add a verification step against that target system before concluding a retry is safe.

## 4. Hook Missing: Not Its Turn Yet or Already Cleaned Up?

Possibilities to distinguish:

| Possibility | Evidence to look for |
|---|---|
| Hook absent from final manifests | Render from the exact revision, values, and overlays |
| Wrong annotation location or value | Metadata of the resource Argo CD manages |
| Earlier phase/wave not finished | Operation message and prior task results |
| Syncing a resource subset | Operation scope and selective sync semantics |
| API rejected creating the Job | Sync result, admission/RBAC message |
| Job already cleaned up | Delete policy, operation result, saved logs |
| Waiting to delete old hook before new run | Deletion timestamp, finalizers, Pending deletion message |

If PreSync needs a new Secret while the Secret is still a regular resource in the Sync phase, the hook may lack the right version of its dependency. Changing wave numbers without fixing the lifecycle milestone will probably not solve it.

### Absent Evidence Is Not a Success Outcome

Having no Job and no logs can simply be the result of cleanup. Retrieve the operation result or previously saved observation data instead of filling in a guessed "hook never ran" conclusion.

## 5. Job Failed: Separate the Root Cause from the Stop Mechanism

| Symptom | What to read deeper |
|---|---|
| Non-zero exit code | Which application, input, dependency, or check error occurred? |
| OOMKilled | Resource limits/requests and process behavior |
| BackoffLimitExceeded | Which earlier Pods/containers failed? |
| DeadlineExceeded | Why did the work not finish within the time limit? |
| Forbidden/admission rejected | Identity and policy at which step? |
| ImagePull or volume error | Did the task ever actually execute code? |

`BackoffLimitExceeded` and `DeadlineExceeded` describe the termination mechanism, not the root cause. You need logs and events to find the first actionable error.

A Kubernetes Job can retry per backoff, enforce a deadline, and in some scenarios launch a process more than once. Thus, Jobs do not provide an "exactly once" guarantee for business side effects. [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

### Do Not Force Exit 0 to Bypass a Gate

If a script fails its criteria yet returns 0, Argo CD may accept a hook success while the objective remains incomplete. Fix the criteria and reporting rather than suppressing failure signals.

For a PostSync smoke test, verify the check targets the right endpoint, namespace, revision, and data. A misconfigured test does not prove the workload is broken, yet it still requires a traceable fix.

## 6. Long-Running: Determine Whether the Work Is Making Progress

First find the Pod. If the Pod is not running yet, check scheduling, image pulls, volume mounts, Secrets, and admission. Once the container is running, look for progress signals rather than staring solely at duration.

Investigation table:

| Symptom | Next question |
|---|---|
| No Pod | Could the Job controller create a Pod? |
| Pending | Missing resources, matching nodes, or volumes? |
| ContainerCreating | What mount, image, or runtime step is still waiting? |
| Init container unfinished | Which dependency is blocking the main process? |
| Logs stopped at connection | Network timeout, DNS, credentials, or wrong endpoint? |
| Logs waiting for lock | Who holds the lock, and is an older job still running? |
| Process waiting for input | Is the script prompting for a password or confirmation? |
| Elapsed time rising with no milestones | Are timeouts and progress logs adequate for operations? |

Do not raise the wave number to fix a hanging database connection. Waves set group order; they do not bound the duration of a network request.

### Choose Multi-Layer Time Bounds Purposefully

```text
External action timeout: a single request or specific step
Job deadline:            Kubernetes task limit
CLI command timeout:     how long the caller waits for a response
Operation retry:         Argo CD retry policy
```

Each layer means something different. A CLI command timing out does not prove the Job stopped. Nor does a Job deadline prove external work was canceled if an earlier request was already accepted.

A hook should terminate with a message clear enough to identify which step failed, rather than hanging forever and forcing operators to guess.

## 7. Re-Run at Which Layer? Compare Identities Before Fixing

There are at least three repetition layers:

| Layer | Distinguishing signal | What to inspect |
|---|---|---|
| Container/Pod inside Job | Same Job UID, container restart or another Pod | `restartPolicy`, backoff, node failure |
| Operation retry | Same operation context, retry metadata present | `syncPolicy.retry`, message, inputs used |
| A different operation | New start time/revision/initiator | Manual sync, auto-sync, self-heal, source change |

Same Job name does not mean same run. `BeforeHookCreation` can produce a new Job with the same name but a different UID.

### Keep a Simple Lineage Table

```text
Application + revision/revision set
Operation startedAt + trigger/actor
Hook namespace/name/UID
Pod name/UID + container restart count
Job or migration ID in the target system
```

This table answers whether the same program restarted, the Job was recreated, or another release used the same hook name.

### self-heal and New Revisions Differ from Infinite Retries

Manual sync, deploying new inputs, or self-heal can cause a hook to be re-processed via a new operation. Retry configuration also creates attempts within its own bounds; rules preventing infinite loops on the same revision/parameters must still be understood.

Do not assume enabling auto-sync retries an error forever. Check the policy and prior run results for that specific Application. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 8. Cleanup Policy Affects Both Re-Runs and Evidence

Common choices:

| Policy | Consideration during investigation |
|---|---|
| `BeforeHookCreation` | Old hook may be deleted before creating a new run |
| `HookSucceeded` | Hook is eligible for cleanup after success per lifecycle |
| `HookFailed` | Failed hook may be deleted; another log/evidence source is needed |

Under current mechanics, omitting a policy can trigger the default `BeforeHookCreation` assumption. Do not treat the absence of an annotation line as proof the old object will always be kept. [Hook delete policies](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/hook/delete_policy.go).

Example keeping failed hooks readable until the next run:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
```

Even with this configuration, the next sync can delete the previous failed instance. Collect logs and status before sending a new sync request.

### Do Not Let TTL Race with Reading Hook Results

Kubernetes supports TTL cleanup for finished Jobs. [Automatic Cleanup for Finished Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/).

For hook Jobs, use Argo CD-coordinated lifecycle cleanup. Current documentation notes that a Job can be deleted by TTL before Argo CD reads its result, making hook observation/handling harder. [Hook lifecycle and cleanup](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/#hook-lifecycle-and-cleanup).

For long-term retention, use centralized logging and operation records rather than treating a Job object as the sole store of incident evidence.

## 9. Terminating an Operation Has Its Own Scope

After collecting evidence and deciding not to continue the current operation, you can issue the appropriate control command:

```bash
argocd app terminate-op catalog-staging
argocd app get catalog-staging --show-operation
```

Inspect status after the request; do not treat the command returning as proof that all work has ceased. [argocd app terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

In the current implementation, termination processes running hooks, including cleaning up related hook resources. However, side effects already sent to external systems are not automatically undone by deleting the Pod/Job. [Terminate hook tasks](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

For example, suppose a hook submits a database task and is then terminated: that task may still be running on the database side. Check target state before launching another hook doing the same work.

### Disabling Automation Is Not Cancellation

Changing automated sync policy governs future triggers; it is not a transaction rollback for an already-running operation. If the Application is managed by a parent/ApplicationSet, policy changes must go through the owning source.

Deleting a Job directly can also trigger controller re-processing or destroy evidence. Cleanup decisions must align with operation state and re-run intent.

## 10. Decide on Retries Based on Certainty of Side Effects

| Verified state | Handling direction |
|---|---|
| Code never ran due to image/permission | Fix dependency and re-check scope |
| Purely read-only work failed transiently | Bounded retry with documented root-cause evidence |
| Write work has verified idempotency key | Confirm target state then retry under the same contract |
| Unknown whether external request finished | Reconcile target system state first |
| Partial data written | Recover or continue per application procedure |
| Two processes could do the same work | Resolve concurrency/locking before trying again |
| Hook checked wrong criteria | Fix source and report the old result separately |

A retry needs a start condition, bounds, and a termination criterion. Clicking Sync repeatedly adds no new information if the root cause and side effects remain unknown.

### Fix Source in a Traceable Revision

If the bug is in the script, image, command, or declared dependency, make the change in the owning source. Verify the new manifests and revision before syncing; a new commit has no effect if the Application still points to an old configuration or an overridden value.

Do not edit Application/Job status to turn a failure into a success. Execution outcomes are evidence, not a place to type desired conclusions.

## 11. Designing Hooks to Tolerate Repetition and Contention

Components commonly needed when a hook performs writes:

- A stable business key for a unit of work, such as a migration ID.
- Persistent storage of completed outcomes.
- A mechanism preventing two processes from running non-parallelizable work simultaneously.
- A way to recognize and handle partially completed states.
- Timeouts, progress milestone logs, and post-write verification results.

Pseudocode for an intentional contract:

```text
Read task state by business key
If already completed for the target: return verified success
If currently handled by another run: wait with bound or report clear status
If execution is needed: acquire execution lock per target system mechanism
Perform change and verify result
Persist completion state before reporting success
```

This is a design pattern, not a script guaranteeing transactions across arbitrary databases/APIs. Real mechanisms must rely on the capabilities of the target system.

### Job UID Is Not a Stable Business Key

A new UID on each recreation helps trace runs, but using it as the unique business ID can make the target system treat every retry as brand-new work.

Conversely, using only the Application name for all migrations can cause distinct changes to be mistaken for the same one. Choose the business key per unit of work, and use operation/Job/Pod IDs for lineage.

## 12. Lab: Failure, Deadline, Fix, and Re-Run

The lab uses a PreSync Job and ConfigMap in an existing `gitops-hook-recovery-lab` namespace. The work only prints messages and exits/waits; it calls no external systems.

### 12.1. Intentionally Failing Hook

In path `labs/hook-recovery`, create:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: hook-recovery-step
  namespace: gitops-hook-recovery-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 45
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: step
          image: busybox:stable
          command: ["sh", "-c", "echo lab-attempt-failed; exit 1"]
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: hook-recovery-result
  namespace: gitops-hook-recovery-lab
data:
  release: lab-v1
```

The image is illustrative; substitute an allowed/pinned artifact and add Pod policies per lab environment.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: hook-recovery-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/hook-recovery
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-hook-recovery-lab
  syncPolicy:
    retry:
      limit: 0
```

Replace the repository, check project/permissions/schema, and create the Application per lab model. Do not enable automated sync; retry is set explicitly to isolate the exercise's test runs.

Commit/push and record SHA A, review, then sync:

```bash
argocd app diff hook-recovery-lab --revision REPLACE_WITH_SHA_A
argocd app sync hook-recovery-lab --revision REPLACE_WITH_SHA_A --async
argocd app get hook-recovery-lab --show-operation
kubectl get job hook-recovery-step -n gitops-hook-recovery-lab -o yaml
kubectl logs job/hook-recovery-step -n gitops-hook-recovery-lab -c step --timestamps
kubectl get configmap hook-recovery-result -n gitops-hook-recovery-lab
```

With a fresh name not yet present in the lab, the Sync ConfigMap is not created after PreSync fails. Record Job UID, Pod UID, exit code, and message before the next run.

### 12.2. Long-Waiting Hook Bounded by Deadline

After operation A finishes and evidence is saved, create commit B changing the command:

```yaml
command: ["sh", "-c", "echo lab-waiting; sleep 300; exit 0"]
```

Keep the 45-second Job deadline. Review and sync B. While the Pod is running, collect logs, Job conditions, and the operation message.

If the process reaches `sleep`, the Job deadline is expected to terminate the task before the sleep finishes. Read the actual reason instead of waiting over 300 seconds and assuming the hook hung forever.

If the Pod never ran due to image/scheduling issues, your observation must record that cause. An expired deadline does not prove the main process ran for 45 seconds.

### 12.3. Succeeding Fix via Commit C

Collect evidence from B and verify the operation has ended. Create commit C:

```yaml
command: ["sh", "-c", "echo lab-completed; sleep 5; exit 0"]
```

At the same time, change the ConfigMap to `release: lab-v2`. Review/sync C and cross-check:

```bash
argocd app sync hook-recovery-lab --revision REPLACE_WITH_SHA_C --async
argocd app get hook-recovery-lab --show-operation
kubectl get configmap hook-recovery-result -n gitops-hook-recovery-lab -o yaml
```

The succeeding hook may be cleaned up per policy; capture logs while it runs or use the recorded operation results. Verify the `lab-v2` ConfigMap and final operation rather than merely noting the Job vanished.

### 12.4. Re-Sync Full Application on Same C and Observe Identities

After C succeeds, run another full manual sync in the lab. Do not select only the ConfigMap, since the goal is to observe the hook-enabled workflow again.

Record the new operation timestamp and Job UID/Pod UID while the Job runs. Compare against the previous run of C to see that ConfigMap contents may remain unchanged yet the hook task must still be designed to tolerate repetition under the lifecycle.

Do not use this exercise to assume a script writing real data can be safely repeated. The lab script only runs `echo`/`sleep`; real applications need dedicated idempotency and concurrency contracts.

## 13. Reactions That Easily Lose Control

| Hasty reaction | Remaining problem |
|---|---|
| Syncing repeatedly when a hook fails | Can trigger additional runs without understanding side effects |
| Deleting the Job before reading logs | Destroys investigative data and may trigger re-processing |
| Adding `HookFailed` to clean up immediately | Requires an alternative store to preserve evidence |
| Increasing every timeout | Dependency bugs may still never resolve on their own |
| Raising waves to fix a hanging connection | Ordering does not bound an unbounded network request |
| Returning exit 0 despite failed checks | Gate falsely reports success |
| Using force to fix every immutable Job error | Leaves lifecycle and re-execution unresolved |
| Turning off auto-sync and assuming all processes stopped | Existing operations and external tasks have separate scopes |
| Deleting finalizers out of habit | Can skip cleanup and break ownership tracking |
| Using Pod UID as a new task ID on every retry | Can replay business side effects |

A proper fix must identify which root cause was addressed and why the conditions for the next attempt differ from the failed one.

## 14. Prepare Hooks for Operability Before Incidents Happen

An operable hook should have an owner, a job description, success criteria, and failure handling. Every dependency needs suitable timeouts; all secrets must be supplied through managed mechanisms and never printed to logs.

Logs should contain task IDs, step milestones, and verifiable outcomes. Sensitive data such as credentials, tokens, or private user content does not need to appear to prove the hook is working.

For very long or multi-step stateful work, consider a controller/workflow that exposes progress through an appropriate API rather than keeping a shell hook waiting indefinitely. Argo CD can consume that resource's status in its delivery plan while the task owner manages execution lifecycle.

### Short Handover Record

```text
Hook and phase/wave:
Revision/operation under investigation:
Job/Pod UIDs and identified attempts:
Failure root cause or waiting step:
Confirmed/undetermined side effects on target system:
Remediation applied and change source:
Conditions and limits for retry:
Post-recovery outcome and remaining work:
```

## 15. Expected Outcomes When Handling Hook Incidents

You should be able to explain what state the hook is in, which layer caused re-execution, which side effects occurred, and which conditions allow retrying.

Collecting evidence before cleanup, fixing root causes in the owning source, and verifying actual outcomes keep recovery traceable. Hooks designed to tolerate repetition with explicit bounds make Kubernetes deployments and incident response far more controllable in GitOps.
