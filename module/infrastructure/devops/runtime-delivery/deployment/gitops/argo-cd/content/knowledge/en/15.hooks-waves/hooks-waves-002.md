# Using PreSync, Sync, PostSync, and SyncFail

## 1. Hooks Place Tasks into the Sync Operation Lifecycle

A deployment often requires more than applying manifests. You may need to verify prerequisites before making changes, run a task during the deployment stage, validate after the workload is healthy, or collect diagnostic data when the operation fails.

Argo CD provides hooks to bind resources to phases of a sync operation. A Kubernetes Job is a common choice because it provides clear completion/failure results, but creating a Job does not automatically make it a hook. The hook annotation is what expresses that role.

This lesson focuses on the four phases `PreSync`, `Sync`, `PostSync`, and `SyncFail`. The goal is to choose the right timing, understand transition conditions, and verify with a lab Application containing only a ConfigMap and log-printing Jobs.

Hooks orchestrate tasks; they do not create an atomic transaction or an automatic rollback mechanism for all data. Every script still needs an input contract, timeouts, permissions, and a safe way to re-run.

## 2. Comparing the Four Phases

| Phase | Position in flow | Illustrative task |
|---|---|---|
| PreSync | Before applying the main deployment manifests | Verify a dependency is ready |
| Sync | After PreSync succeeds, during the main manifest apply stage | Task coordinated with deployment according to designed waves |
| PostSync | After Sync succeeds and required health conditions are met | Smoke test against a specific criterion |
| SyncFail | Handler flow when the sync process enters a corresponding failure | Collect diagnostics or clean up a clearly scoped temporary task |

Annotation on the resource:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
```

Change the value to the corresponding phase for other roles. The documentation also covers hooks for other lifecycles such as Application deletion; do not use them in place of sync phases in this lesson. See [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

A resource can be assigned multiple phases under supported mechanisms, but reusing a fixed-name Job must be checked together with its lifecycle. For beginners, using one dedicated hook per role makes operations and logs easier to read.

## 3. PreSync Is a Precondition Before the Main Deployment

PreSync is suitable when a step must finish before Argo CD proceeds to apply the main manifests. If a PreSync hook fails, the main deployment flow does not proceed as a normal successful run.

For example, a Job verifying connectivity to an existing dependency can be placed before the rollout. However, that Job itself still needs its image, namespace, network configuration, ServiceAccount, and required Secrets ready by design.

A common mistake is putting the PreSync Job's ServiceAccount or ConfigMap in the regular Sync phase and expecting them to exist on the first install. PreSync happens first, so those dependencies must be provisioned at an appropriate earlier step. An upgrade succeeding because the resource already existed does not prove the fresh bootstrap flow is complete.

Do not assume every database migration belongs in PreSync. If the currently running code is not compatible with the new schema, a pre-rollout task can break the old service. Compatibility, safe re-execution, and data recovery must be designed before attaching a script to this phase.

A passing precheck only confirms the condition it actually checked at that point in time. It does not guarantee the dependency will stay in that state throughout the rollout.

## 4. A Sync Hook Does Not Implicitly Run Before Same-Phase Manifests

After PreSync succeeds, Sync hooks are processed in the same stage as the main manifest deployment. If you need Job A to finish before Deployment B, adding `hook: Sync` alone is not enough to express the full ordering between them.

You can combine the phase with `argocd.argoproj.io/sync-wave` to express ordering within the phase:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/sync-wave: "-1"
```

Lower waves go first within the corresponding phase according to Argo CD rules. However, phase remains the outer ordering layer: a PostSync hook with a negative wave does not become PreSync. YAML filenames and document order inside a file are not dependency contracts.

A Sync hook failure can occur after some regular resources have already been applied. Therefore, inspect live state and per-task results; do not conclude that a failed operation means no changes happened.

When you need exact ordering, inspect target manifests, phases/waves, and the actual operation. Do not infer order from when log lines appear in a terminal, because log retrieval has latency and does not describe every API request.

## 5. PostSync Ties Verification to Post-Deployment Conditions

PostSync is suitable for a check after the main deployment and its related health conditions have been satisfied. If the workload has not yet met health criteria, PostSync may not have started yet; do not immediately diagnose that the hook was forgotten.

For example, a smoke test can verify that an endpoint returns the expected result through the designed access path. It needs bounded timeouts, explicit retry handling, and clear success criteria. Printing a line saying "test passed" does not test a real service.

A PostSync failure can mark the operation as failed even though the main manifests were applied. This is a signal to investigate the deployed state and test results; it does not automatically cause Argo CD to redeploy all old manifests.

You must distinguish Kubernetes resource health from application functionality. A healthy Deployment does not guarantee all business logic works, and a smoke test only covers the paths and data designed into that test.

If the smoke test calls external services, limit test data, credentials, and repeatable side effects. Hooks are a task execution mechanism; script responsibilities do not disappear just because the script runs in PostSync.

## 6. SyncFail Handles Failures, Not General-Purpose Undo

SyncFail lets you run a task when the sync flow fails under the hook mechanism. For example, collecting diagnostic data or cleaning up a temporary lock belonging to that specific operation may be necessary.

Do not assume SyncFail handles every failure at every layer: an unreachable repository, rendering errors before valid hooks exist, a rejected dry run, client timeouts, or a terminate request must be analyzed along their own handling paths.

The gitops-engine v3.6.3 code distinguishes early validation branches from the branch that executes SyncFail when sync tasks fail. Therefore, if a workflow must reliably detect every deployment failure, use appropriate observability/alerting mechanisms rather than relying solely on a hook. See [sync_context.go at v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/sync/sync_context.go).

Even when SyncFail succeeds, the original operation remains a failed operation. If the error-handling hook itself fails, there is no infinite automatic chain of "hook failed, so run another hook to fix the hook".

Do not write broad cleanup logic such as deleting a namespace, deleting all Pods, or resetting data without knowing what state existed before the operation. A cleanup task must know what it created itself, what is currently in use, and what is safe to re-run.

## 7. Job Success Must Be Evaluated by Execution Outcome

For a Job-based hook, creating the object is not enough to prove the script succeeded. You must check Job conditions, Pods, exit codes, and relevant logs. A Pod failing to pull an image is different from a container running and returning a deliberate non-zero exit code.

Fields commonly worth considering:

| Field or mechanism | Purpose |
|---|---|
| `restartPolicy` | How the Pod handles a container exiting with an error |
| `backoffLimit` | Pod retry limit enforced by the Job controller |
| `activeDeadlineSeconds` | Time limit for the Job's execution |
| Resource requests/limits | Resource envelope required by the task |
| ServiceAccount and permissions | Actual permissions used by the script |
| Argo CD retry policy | An operation-level retry layer separate from the Job controller |

Kubernetes notes that Job programs must handle re-execution, even under configurations that look like they run only once. Therefore, sending emails, calling transaction-creating APIs, or running migrations cannot rely on a hook name to achieve an "exactly once" guarantee. See [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

The lab below uses `restartPolicy: Never`, `backoffLimit: 0`, and scripts with no external side effects to make root causes easy to read. This is a choice for the exercise, not a universal optimal policy for all production hooks.

## 8. Hook Name and Delete Policy Determine the Next Run

There are two separate concerns: identifying the hook resource and deciding when to clean up the old object. With a fixed name, you need a lifecycle that lets the next sync recreate the hook when that is the goal.

| Hook delete policy | Basic purpose |
|---|---|
| BeforeHookCreation | Clean up an existing hook before creating the new run |
| HookSucceeded | Clean up the hook according to the corresponding success outcome |
| HookFailed | Clean up the hook according to the corresponding failure outcome |

When a deletion policy is evaluated is also tied to the phase and operation result of your Argo CD version. Do not assume every hook type has a lifecycle identical to Helm events or a regular Job.

In the lab, declare `BeforeHookCreation` explicitly so the old hook remains available for observation until the next creation. Save logs before syncing again, because the old object/Pod may be deleted. Per current documentation, use `hook-delete-policy` for hook cleanup; avoid arbitrarily combining Job TTLs that could delete the object before Argo CD reads its result.

`generateName` can produce different names across creations, but a new name does not automatically solve object accumulation or safe task re-execution. You must maintain a retention plan and operation traceability.

## 9. Operation Scope Can Prevent Hooks from Running

Selective sync targeting specific resources does not run hooks as described in the documentation. If the deployment workflow relies on prechecks or smoke tests, operators must understand that picking a single Deployment can skip those steps. See [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

In the CLI, there are also strategies and options that affect the sync flow. Read your version's command help/documentation so you do not pick an apply path that skips hooks while expecting PreSync/PostSync to run. Refer to [the `argocd app sync` command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

This lesson uses a full Application sync with the normal hook-running strategy. Do not pass `--resource`, do not use a selector to deploy multiple Applications in bulk, and do not change strategy between test runs.

Also distinguish resources rendered from a chart with Helm hooks from directly declared Argo CD annotations. If a real deployment uses charts, check the mapping and rendered output per [Argo CD's Helm documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/), rather than assuming Argo CD executes the exact lifecycle of a standalone Helm release.

## 10. Preparing the Lab Application and Baseline State

Use an existing `hooks-lab` Application pointing to the Git directory `labs/hook-phases`, with the destination namespace `hooks-lab` already created. The Application uses manual sync, has no running operation, and has no other automation deploying the same resources.

Disable automatic retries for the observation runs using an appropriate configuration, such as the following snippet under `syncPolicy`:

```yaml
spec:
  syncPolicy:
    retry:
      limit: 0
```

Keep existing source/destination and other fields; do not treat this snippet as a complete Application manifest. If the Application is managed via Git/ApplicationSet, update the authoritative source and inspect the live policy.

The contexts `lab-argocd` and `lab-cluster` are illustrative names. Replace them with your real contexts and run operations only in the prepared lab environment. The hooks in this lesson do not call the Kubernetes API, do not send notifications, and do not access real data.

Create `configmap.yaml` in the source directory:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: hook-phase-demo
  namespace: hooks-lab
data:
  release: baseline-a
```

The Jobs below use the shell image `busybox:1.37` as an example. If your environment requires a mirror or digest, prepare an equivalent image with `/bin/sh` before committing. Do not misinterpret image or admission errors as the script errors this lesson deliberately introduces in later runs.

## 11. Declaring Four Independent Hook Jobs

Create `hooks.yaml` containing the four documents below. Distinct names help differentiate logs and UIDs across roles. All use the lab namespace, a restricted security context, and a bounded deadline.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: hooks-precheck
  namespace: hooks-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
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
        - name: task
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "PreSync lab check passed"
              exit 0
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
---
apiVersion: batch/v1
kind: Job
metadata:
  name: hooks-sync-task
  namespace: hooks-lab
  annotations:
    argocd.argoproj.io/hook: Sync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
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
        - name: task
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Sync lab task completed"
              exit 0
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
---
apiVersion: batch/v1
kind: Job
metadata:
  name: hooks-postcheck
  namespace: hooks-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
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
        - name: task
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "PostSync lab check passed"
              exit 0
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
---
apiVersion: batch/v1
kind: Job
metadata:
  name: hooks-failure-task
  namespace: hooks-lab
  annotations:
    argocd.argoproj.io/hook: SyncFail
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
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
        - name: task
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "SyncFail lab task observed a failed sync"
              exit 0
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

These log lines are purely milestones. None of the Jobs reads the ConfigMap or verifies a real application. SyncFail in this example also does not delete or modify resources; it lets you observe the failure-handling branch without unintended side effects.

Do not use an infinite `sleep` container as a test hook. A hook that never finishes can keep the operation waiting until another limit kicks in.

## 12. Run A: Verifying the Success Path

Commit/push the ConfigMap and four hooks, and record revision A. Before syncing, verify that target manifests contain the exact lab objects, destination, and phase annotations:

```sh
argocd app get hooks-lab --argocd-context lab-argocd --refresh
argocd app manifests hooks-lab --argocd-context lab-argocd
argocd app diff hooks-lab --argocd-context lab-argocd
argocd app sync hooks-lab --argocd-context lab-argocd
argocd app get hooks-lab --argocd-context lab-argocd --show-operation
```

Inspect Jobs and logs:

```sh
kubectl --context lab-cluster -n hooks-lab get jobs,pods
kubectl --context lab-cluster -n hooks-lab logs job/hooks-precheck
kubectl --context lab-cluster -n hooks-lab logs job/hooks-sync-task
kubectl --context lab-cluster -n hooks-lab logs job/hooks-postcheck
kubectl --context lab-cluster -n hooks-lab get configmap hook-phase-demo -o yaml
```

Expect PreSync, Sync, and PostSync to have matching completion results; the operation succeeds; and the ConfigMap contains `baseline-a`. SyncFail is not created for a successful run unless an old object remains from another attempt.

Record Job timestamps/UIDs when needed. If an old hook resource remains from a previous run, its existence does not prove it ran in the current operation. Cross-check operation details against the specific Job/Pod.

Flags for displaying operation and YAML output are described in [the `argocd app get` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

If the baseline fails due to image, scheduling, permission, or policy errors, resolve that root cause first. Do not proceed to the intentional failure runs until a success path has been verified.

## 13. Run B: A PreSync Failure Must Block the Main Deployment

In the source, change the ConfigMap to `blocked-b`. In the `hooks-precheck` Job, change only the script section to:

```yaml
args:
  - |
    echo "PreSync intentional failure at B"
    exit 1
```

Keep the other hooks succeeding. Commit/push B, inspect the rendered manifests, and sync the full Application. The sync command is expected to report a failed operation; do not put it in an infinite self-retrying shell loop.

Then inspect:

```sh
argocd app get hooks-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n hooks-lab get configmap hook-phase-demo -o yaml
kubectl --context lab-cluster -n hooks-lab get job hooks-precheck -o yaml
kubectl --context lab-cluster -n hooks-lab logs job/hooks-precheck
kubectl --context lab-cluster -n hooks-lab get jobs,pods
```

Expect the new PreSync to fail due to `exit 1`, the main manifest stage not to update the ConfigMap to `blocked-b`, and the operation to reflect that branch's failure. Along the task-failure path of the verified version, SyncFail may be processed; cross-check the operation and Job of run B itself to confirm.

Sync/PostSync Jobs from run A may still remain due to the policy keeping them until the next creation. Do not use their existence to conclude those phases ran during B. Read timestamps, UIDs, and operation results.

If the ConfigMap became B, check whether automation, another operation, revision, or strategy outside the exercise's assumptions intervened. The goal is to explain the evidence, not ignore unexpected results.

## 14. Run C: PostSync Failure After the ConfigMap Has Already Changed

Before re-running, save any needed logs from B because `BeforeHookCreation` may clean up old Jobs. Restore PreSync to `exit 0`, change the ConfigMap to `applied-c`, and change the `hooks-postcheck` script to:

```yaml
args:
  - |
    echo "PostSync intentional failure at C"
    exit 1
```

Keep the Sync hook succeeding. Commit/push C, check the revision/diff, and sync the full Application. After the operation handles the failure, read:

```sh
argocd app get hooks-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n hooks-lab get configmap hook-phase-demo -o yaml
kubectl --context lab-cluster -n hooks-lab logs job/hooks-postcheck
kubectl --context lab-cluster -n hooks-lab get job hooks-failure-task -o yaml
kubectl --context lab-cluster -n hooks-lab logs job/hooks-failure-task
```

Evidence to cross-check includes the live ConfigMap already having `applied-c`, the new PostSync Job ending in failure, the corresponding SyncFail Job reflecting the failure branch, and the final operation not becoming successful simply because SyncFail exited with `0`.

Seeing ConfigMap C still present after the failure clearly illustrates that a PostSync failure does not automatically roll back the main manifests. In a real system, you must evaluate fixing forward, rolling back, or restoring data via a separate procedure.

Do not treat the lab's SyncFail as proof that data was cleaned up. The script only logs a message and performs no actions on the ConfigMap.

### Extension Run: Sync Hook Failure

To verify Sync, first restore PreSync/PostSync to succeeding. In a new commit, change the ConfigMap to a distinct identifying value and make `hooks-sync-task` exit with `exit 1`.

Observe the operation and the live ConfigMap. A Sync hook in the same phase does not guarantee preventing the main manifests from being applied before it reports an error. Do not assume the live result is "guaranteed old" or "guaranteed new" without checking the strategy, wave, and actual operation.

This run helps distinguish a precheck standing before the main deployment from a coordinated task within the Sync phase.

### Restoring the Lab to the Success Path

Restore all scripts to `exit 0`, choose a clear final ConfigMap value, commit/push, and verify no operation is still running before syncing again. Read the results of all relevant phases and the live ConfigMap.

This exercise does not require deleting the namespace or Application. When cleaning up hooks, use the designed lifecycle and keep sufficient diagnostic evidence; do not delete all Jobs in a shared namespace.

## 15. Diagnosing Hooks and Planning Next Steps

| Symptom | Question to answer |
|---|---|
| PreSync Pending | Are the namespace, image, scheduling, permissions, and the Job's own dependencies ready? |
| PostSync not created yet | Which step are Sync hooks/manifests and health still waiting on? |
| Old hook did not re-run as expected | Are the name, UID, deletion policy, and current operation right? |
| Operation runs long even though main task failed | Is another hook/task still running or is the failure branch waiting? |
| No SyncFail when an error occurred | Which execution path did the error occur in, did the hook render validly, and did the operation run hooks? |
| Job vanished before logs were retrieved | What did hook delete policy, TTL, or another cleanup tool do? |
| Fixed hook and retried, still same error | Did the new revision and operation parameters pick up the fix? |
| Live resource changed even though operation Failed | Which tasks succeeded before the error, and what needs to be kept/restored? |

Do not bypass a failing PreSync via selective sync and then record that the release passed all checks. If the verification process needs to change, make an explicit decision about success criteria and impact scope.

Do not increase `retry-limit` without knowing whether the task is safe to repeat. A Job that failed after calling an external API may create duplicate side effects on the next run. A new hook name or new object does not make that task safer.

A report should include the Application/destination, revision, failing phase, relevant Job/Pod/UIDs, script results, applied manifests, and corrective actions. State explicitly what SyncFail actually did, rather than writing "cleanup succeeded" for a script that did not verify any outcome.

## 16. Self-Check Questions

1. Which annotation causes Argo CD to process a Job as a PreSync hook?
2. Why can a PreSync Job on initial install not assume a ConfigMap created only in the Sync phase is available?
3. Does a Sync hook automatically run before all regular manifests in the same phase?
4. Does a PostSync failure guarantee the ConfigMap or Deployment reverted to the previous revision?
5. If SyncFail succeeds, does the original operation become successful?
6. Why must you distinguish an existing old Job from a Job that ran in the current operation?
7. How does selective sync affect a workflow that depends on hooks?
8. Why are timeouts and safe re-execution needed even when a hook is intended to run only once per release?
9. What evidence proves run B was blocked before deployment while run C failed after the manifest had already changed?

Hooks place tasks into the right deployment stage when the task contract and phase transition conditions are clear. An operable flow links phases, actual resources, revisions, and test results into a chain of evidence that the next engineer can understand.
