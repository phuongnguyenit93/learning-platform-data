# Distinguishing Hook Phases and Sync Wave Order

Hook phases and sync waves are two axes used to orchestrate a deployment in Argo CD. The phase answers at which point in the workflow a resource participates; the wave answers the group order of resources within that corresponding phase.

Misreading these two axes can cause a hook to wait for a Secret that has not been created yet, a test to run at the wrong milestone, or an operator to increase a wave number without changing the underlying cause blocking the deployment.

This lesson belongs to the **Hooks and waves** chapter of the **DEVOPS_ARGO_CD** module. You will read annotations, predict ordering, explain wait conditions, and verify an operation using phase, wave, and per-resource result information.

## 1. Two Different Questions in the Same Plan

For example, a release needs preparation, deployment, and verification:

```text
Prepare before updating the workload
Deploy configuration and workload in groups
Verify after resources reach the desired condition
```

This can be described using two coordinates:

| Resource | Phase | Wave | Intent |
|---|---|---|---|
| Input condition check Job | PreSync | 0 | Execute before the main deployment |
| ConfigMap for workload | Sync | -10 | Early configuration group in the deployment |
| Deployment | Sync | 0 | Main workload |
| Smoke test Job | PostSync | 0 | Verify after the deployment |

A phase is not a named wave number. Nor does a wave move a resource from one phase to another.

A short way to read it:

```text
phase = milestone in the operation lifecycle
wave  = group order number within that milestone
```

## 2. The Hook Annotation Selects the Phase

Example of a Job performing pre-sync work:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
```

In a normal sync operation, commonly used phases include:

| Hook type | Processing milestone |
|---|---|
| `PreSync` | Before applying the main resources |
| `Sync` | During the sync stage, sharing the main resource orchestration mechanism |
| `PostSync` | After the Sync stage succeeds and health conditions are met |
| `SyncFail` | Handler branch when sync fails |

`Skip` is a directive to skip applying the manifest under the hook mechanism, not a job step waiting to run after PostSync. Hooks for deletion lifecycles such as PreDelete/PostDelete have their own scope and version support; do not treat them as steps that always run during a sync with prune. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### Regular Resources Have the Sync Phase

A Deployment, Service, or ConfigMap without a hook annotation is still orchestrated as a regular resource of the Sync phase. In the phase classification path, non-hook resources are assigned Sync. [Sync phase classification](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_phase.go).

A Job does not automatically become a hook just because its kind is Job. It must declare the appropriate role; otherwise, it is a regular resource and has the corresponding lifecycle of a managed resource.

## 3. The sync-wave Annotation Selects Group Order

Example:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
```

A wave is an integer; the value should be placed in quotes because annotation values are strings. In a typical Argo CD configuration with no other relevant annotation or hook weight, the default wave is `0`.

| Sample wave | How to read within the same phase |
|---|---|
| `-10` | Before `0` |
| `0` | Default group |
| `10` | After `0` |
| `20` | After `10` |

Numbering does not need to be contiguous. Spacing by 10 or 20 simply gives the reader room to insert groups when needed; it does not mean waiting 10 or 20 seconds.

The value is parsed as an integer in the wave mechanism. For charts with Helm hooks/weights, you also need to inspect the mapping of those source annotations; do not mix annotation systems and then read only a single value in isolation. [Reading wave from resource](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/syncwaves/waves.go).

### Waves Apply to Both Hooks and Regular Resources

Regular resource:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
data:
  environment: staging
```

This is a Sync-phase ConfigMap, wave -10. It does not become PreSync.

Hook:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "10"
```

This is a PreSync hook, wave 10. A positive number does not move it into the Sync or PostSync phase.

## 4. Precedence Order Is Phase Before Wave

The nominal order when sorting tasks is:

```text
phase → wave → kind → name
```

When phases differ, do not compare wave numbers as a single independent global list. After phase and wave, kind/name assists sorting; the engine also has special dependency handling for certain resource types such as Namespace and CRD. [Sorting sync tasks](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_tasks.go).

Example of independent resources that already have all foundational prerequisites:

| Name | Phase | Wave |
|---|---|---|
| `prepare` | PreSync | 100 |
| `settings` | Sync | -100 |
| `workload` | Sync | 0 |
| `verify` | PostSync | -1000 |

Expected order:

```text
prepare → settings → workload → verify
```

The verify hook has the numerically smallest wave, yet it still stays in PostSync. The settings resource has a negative wave, yet it still comes after the PreSync stage.

### Example of Two Hooks in the Same Phase

```text
PreSync / -10 / prepare-credentials
PreSync /  10 / check-input
```

Here, the wave determines the preparation order within the same phase. If check-input depends on the first resource, an appropriate completion/health condition must be added rather than merely naming the two in alphabetical order.

## 5. Same Wave Is Not a Contract to Wait for Each Resource to Finish

A wave is a processing group, not a line-by-line sequential step list from YAML. The engine may process tasks in the same group in a way that does not guarantee application dependencies are satisfied merely by name or file position.

Example:

```text
Sync / 0 / Deployment api
Sync / 0 / Job use-api
```

You should not infer that the Job is guaranteed to run only once the API endpoint is serving requests properly. If a gate after the workload is needed, model the appropriate milestone with phase/wave and a meaningful check.

### Kind/Name Does Not Replace Readiness Checks

Whether Kubernetes receives the manifest to create a Service before or after a Deployment does not mean the endpoint has a ready backend. A filename like `01-service.yaml` does not create a serving-readiness gate either.

Set clear ordering for groups that have real dependencies, then define the completion condition for the preceding group. This helps operators understand why the subsequent group has not been processed yet.

### Do Not Confuse Waves with Rollout Progress

A wave does not represent traffic percentage, replica count, or a canary strategy. A Deployment in wave 10 still rolls out according to its spec and controller. If traffic needs to be orchestrated across release stages, there must be a corresponding mechanism and signal beyond the wave number.

## 6. Ordering Also Requires Transition Conditions

A deployment plan usually needs both parts:

```text
Ordering:  which group is evaluated first?
Condition: what evidence allows moving to the next group?
```

In the sync mechanism, tasks can generally be awaited based on health; hooks have their own execution results. A resource without a health assessment does not by itself provide a gate for off-cluster business state. [Task processing loop and health](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

Example:

| Resource in previous step | What needs to be verified |
|---|---|
| Deployment | Rollout and appropriate health condition |
| Job hook | Job outcome, exit code/Job conditions |
| Custom resource | Health defined according to the controller's status contract |
| ConfigMap | Having the object does not prove an external service has consumed the configuration |

For custom resources, the health check must accurately reflect status/conditions. Do not mark it Healthy prematurely just so the next wave can proceed. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

### Inter-Wave Delay Is Not a Dependency Timeout

There is a buffer between waves so other controllers can react and observed data can update. A system-configured duration cannot replace a database check, endpoint check, or migration completion.

Increasing the wave number or increasing the buffer may simply make waiting take longer if the previous resource never meets the required condition.

## 7. PreSync Must Have Its Dependencies on Time

A common design mistake:

```text
PreSync Job needs Secret credentials
Secret credentials is a regular resource at Sync / -100
```

The Secret's negative wave still lies inside Sync. On the first deployment, the PreSync Job may not have the Secret it needs yet. On subsequent updates, the Job may use the old Secret instead of the new revision's data.

Design approaches to consider:

- Provide the hook's dependencies through a foundational source with a clear lifecycle.
- If the dependency belongs to hook work, design it in the same phase with an earlier wave and an appropriate retention/deletion policy.
- If the work truly must use state created during Sync, re-evaluate the phase choice for that work.

Do not turn every resource into a hook just to work around ordering. When changing a resource's role, you must evaluate re-execution, cleanup, ownership, and whether the resource is still needed after the operation.

### Write a Dependency Table Before Adding Annotations

| Task | What must exist? | Which version is needed? | Completion condition |
|---|---|---|---|
| Input check | Dedicated credentials and endpoint | Exact selected configuration | Check produces a clear result |
| Workload deployment | Application configuration | New revision | Resource-level health |
| Smoke test | New serving path | After target rollout | Test criteria pass |

The table helps choose the phase based on the task's meaning first, and then choose the wave within that phase.

## 8. The Failure Branch Is Not Just a Longer Success Chain

You can visualize the normal flow and failure branch as follows:

```mermaid
flowchart LR
    A[PreSync] --> B[Sync by waves]
    B --> C[Health by conditions]
    C --> D[PostSync]
    A -. Execution error .-> E[Failure handling]
    B -. Execution error .-> E
    D -. Check error .-> E
    E --> F[SyncFail per supported context]
```

SyncFail is for handling operation failures. It is not a mandatory step after every successful PostSync, and it does not automatically revert all changes that were already applied.

### Resources May Already Have Changed Before PostSync Fails

If the deployment has already been applied and then the smoke test fails, the operation outcome may be failed while some or all of the new resources still exist. You must inspect the actual live state and choose a remediation option with traceability.

Changing the smoke test's wave does not create an automatic rollback mechanism for data or workloads. It only changes the order within the scope where it takes effect.

### Hooks Need to Be Safe to Re-Run

A manual sync, retry, or self-heal can cause hook work to be processed again depending on configuration. Scripts must define the desired outcome and tolerate repeated execution, especially for migrations or off-cluster actions.

The hook delete policy controls hook resource cleanup, not proof that external side effects have been undone. Treat hook lifecycle as a separate decision from phase/wave. [Hook task and cleanup policies](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_task.go).

## 9. Scope Is the Operation of the Executing Application

Two independent Applications do not form a shared queue simply because they use different wave numbers:

```text
Application A: Deployment / wave 0
Application B: Deployment / wave 10
```

Do not infer that B will wait for A from these two numbers. Orchestrating multiple Applications requires identifying the layer that actually manages them and the health signal at that layer.

If a parent Application contains child Application objects, the parent's wave orders the Application resources that the parent sees. Waiting until the workload inside the child is ready depends on how the child Application's health is evaluated/exposed. Do not assume the parent recursively knows every business criterion of the child.

### Selective Sync Changes the Hook Contract

Selecting a single resource to sync via the UI or CLI is selective sync. The documentation states that hooks do not run in this type of operation and history has corresponding limitations. Therefore, do not use it to test whether PreSync/PostSync in a full deployment works properly. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

When reporting results, record the operation scope as well. "Synced the Deployment" and "ran the full workflow with hooks" are two different pieces of evidence.

## 10. Place Annotations on the Resource at the Right Layer

For a Job hook, annotations must be in the metadata of the Job that Argo CD processes:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: prepare-demo
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "10"
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: prepare
          image: busybox:stable
          command: ["sh", "-c", "echo preparing; exit 0"]
```

This is a minimal example. The image must fit the lab environment; real artifacts should be selected and pinned according to your system's standards.

If you only place annotations in `spec.template.metadata`, you are attaching them to the Pod template, not declaring the phase/wave of the Job itself that the Application manages.

### Inspect After Rendering

Helm/Kustomize may add, modify, or strip metadata. Read the final Argo CD manifests before predicting order.

Annotation names, hook type casing, and numeric wave values must be exact. Do not rely on YAML parsing successfully to conclude that the engine recognized your intent.

## 11. Read Operation Phase, Sync Phase, and Hook Phase Separately

Three types of information can appear close to one another:

| Information | Example | Meaning |
|---|---|---|
| Operation phase | Running, Succeeded, Failed | Status of the entire execution run |
| Sync phase | PreSync, Sync, PostSync | Milestone of the resource/hook in the workflow |
| Hook phase/task result | Running, Succeeded, Failed | Result of the corresponding hook |

A PostSync hook may be Running while many Sync resources have already been processed successfully. Seeing the word PostSync does not mean the hook has finished.

Read commands:

```bash
argocd app get phase-wave-lab --show-operation
argocd app get phase-wave-lab -o yaml
```

The CLI supports operation details and structured output for inspecting specifics. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

PowerShell example:

```powershell
$appState = argocd app get phase-wave-lab -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application' }
$appState.status.operationState |
    Select-Object phase, startedAt, finishedAt, message
$appState.status.operationState.syncResult.resources |
    Select-Object group, kind, namespace, name, syncPhase, hookType, hookPhase, status, message
```

The wave may need to be read from the annotation on the manifest/live resource; do not assume every UI column or result object includes the wave number directly.

## 12. Lab: Phase Beats Wave Even When the Numbers Look Reversed

The lab uses an existing `gitops-phase-wave-lab` namespace, a dedicated repository, and a single-Git-source Application. All hooks in this exercise only print information and sleep briefly for observation; they perform no off-cluster actions.

### 12.1. PreSync with a Large Wave

In path `labs/phase-wave`, create the Job manifest:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: phase-prepare
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "50"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: prepare
          image: busybox:stable
          command: ["sh", "-c", "echo PreSync-wave-50; sleep 15; exit 0"]
```

### 12.2. Two ConfigMaps in Two Sync Waves

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: phase-settings
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: phase-later
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "10"
data:
  release: lab-v1
```

Neither is a hook. Prediction before running: ConfigMap wave -10 is still processed after PreSync wave 50.

### 12.3. Sync Hook Wave 0 Creating an Observation Window

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: phase-middle
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/sync-wave: "0"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: middle
          image: busybox:stable
          command: ["sh", "-c", "echo Sync-wave-0; sleep 15; exit 0"]
```

### 12.4. PostSync with a Negative Wave

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: phase-verify
  namespace: gitops-phase-wave-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/sync-wave: "-100"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: verify
          image: busybox:stable
          command: ["sh", "-c", "echo PostSync-wave-minus-100; sleep 10; exit 0"]
```

This is an ordering observation, not a real smoke test. Choose an allowed lab image and any Pod policies required by the environment before deploying.

### 12.5. Application and First Deployment Run

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: phase-wave-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/phase-wave
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-phase-wave-lab
```

Replace the repository with your real source, verify project/permissions, and create the Application according to your lab procedure. Do not enable automated sync in this example so you have explicit observation checkpoints.

Commit/push the manifests, review, then sync asynchronously:

```bash
argocd app get phase-wave-lab --refresh --show-operation
argocd app diff phase-wave-lab
argocd app sync phase-wave-lab --async
```

`--async` sends the request without waiting for the entire operation to finish. Use it so you can observe while hooks are running; do not treat the command returning as the final outcome. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

### 12.6. Collect Evidence During Execution

```bash
argocd app get phase-wave-lab --show-operation
kubectl get jobs -n gitops-phase-wave-lab
kubectl get configmaps -n gitops-phase-wave-lab
kubectl logs job/phase-prepare -n gitops-phase-wave-lab
```

Repeat reads at appropriate milestones. If a successful hook has already been cleaned up, retrieve the result from the operation state or logs collected while it was running.

Expected observation table for the first run on a clean lab namespace:

| Milestone | Signals to look for |
|---|---|
| PreSync wave 50 is running | Neither lab ConfigMap has been applied yet |
| Sync wave -10 has passed | `phase-settings` is present |
| Sync hook wave 0 is running | `phase-later` at wave 10 has not been processed yet |
| Sync wave 10 has passed | `phase-later` is present |
| PostSync wave -100 is running | Both ConfigMaps are present; operation has not finished yet |
| Operation finishes | Read final phase/message and each hook's result |

Timestamps do not need to match to an exact second. Queues, scheduling, image pulls, and controllers all affect timing. The goal is to prove ordering relationships and transition conditions.

## 13. Failure Lab: Changing the Wave Cannot Rescue a Failing PreSync

After the first run succeeds, create a new commit:

- Change both ConfigMaps from `lab-v1` to `lab-v2`.
- Change the PreSync command to end with `exit 1`.
- Keep the existing phase/wave annotations.

Review, then run a full sync and observe the result. You must distinguish live resources from the previous run from changes of the new run:

```text
Having a live ConfigMap does not prove the new Sync ran.
Inspect data.release to know whether lab-v2 was applied.
```

In this lab scenario, the PreSync failure must be explained before expecting the new Sync stage to proceed. Do not lower the ConfigMaps' wave to -1000 to try to push them past PreSync.

Record the revision, operation phase, hook message, failed Job logs, and the values of both ConfigMaps. Then create a deliberate commit fixing the hook and sync again, recording this as a separate execution run.

### Try One More Prediction Question

If you only change PostSync from wave -100 to -10000, can it run before ConfigMap Sync wave 10? The answer must be based on phase before wave, then verified with an appropriate operation if needed.

## 14. Diagnosing Based on Where Execution Is Waiting

| Observation | What to check |
|---|---|
| Negative wave still has not run | Which phase does it belong to, and has the previous phase finished? |
| PreSync is missing a Secret | Is the Secret a Sync resource or an independently provisioned dependency? |
| Later resource has no result row | Has its phase/wave been reached yet, or is it outside operation scope? |
| Job exists but is not a hook | Are the annotations in the Job's own metadata? |
| PostSync has not been created yet | Have the Sync stage and health met their conditions? |
| Job has disappeared | Hook cleanup policy and previously collected results |
| Hook failed but workload already changed | At which milestone did the error happen—was it PostSync? |
| Two Applications do not wait for each other | Is there actually a shared orchestration layer? |
| Increasing wave does not fix waiting | Can the prior health/dependency ever be satisfied? |
| Syncing a single resource shows no hooks | Is selective sync being used? |

An effective investigation sequence is to read the operation, locate the waiting resource/hook, identify its phase, and only then examine wave and dependencies. This preserves the link between annotations and execution state.

## 15. Expected Outcomes When Reading a Phase and Wave Plan

You should be able to predict the order of groups in an Application, state clearly when each hook's dependencies are present, and point to the evidence that allows the next step to proceed.

Phase expresses the lifecycle milestone, wave expresses the order within that milestone, and health/hook results provide the observable condition. Combining all three correctly makes Kubernetes delivery explainable and troubleshooting grounded in actual data rather than guessing wave numbers.
