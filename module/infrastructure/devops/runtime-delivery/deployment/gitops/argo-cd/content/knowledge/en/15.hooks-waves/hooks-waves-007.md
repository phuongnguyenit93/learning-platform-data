# Managing Hook Names, generateName, and Hook Deletion Policies

A hook's name determines which Kubernetes object Argo CD identifies. The hook deletion policy determines when that object is cleaned up or replaced during the sync lifecycle. Both choices must be designed together: a fixed name needs a way to handle previous runs, while a per-operation generated name needs a way to limit leftover historical objects.

The goal is not merely getting a Job to run. You must distinguish runs by name, UID, and operation; retain enough logs for investigation; and prevent re-runs or cleanup from causing unintended side effects. This lesson uses log-only Jobs in a test namespace for observation.

## 1. Three Identities to Track

A hook has at least three contexts:

| Context | Example |
| --- | --- |
| Source declaration | YAML file describing a pre-deployment check Job |
| Kubernetes object | Namespace/name and UID of the live Job |
| Argo CD run | Operation, revision, phase, and start time |

The same declaration can create multiple objects across operations. The same name can be reused after the old object is deleted. Therefore, "a Job named migration still exists" does not tell you which run that Job came from.

Kubernetes assigns a distinct UID to each lifetime of an object. Deleting a Job and recreating it with the same name produces a different UID. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/)

When reading evidence, keep both operation and UID. The same source revision does not prove there was only one run either; an operator may sync the same revision again.

## 2. Hooks with a Fixed metadata.name

Example:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: check-before-release
  namespace: hook-lifecycle-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo fixed-name-hook
~~~

The declaration targets the same `namespace/name` identity. It does not automatically create a sequence of new Jobs just because you change the command or run sync again. The next run's lifecycle depends on the delete-before-creation policy, the prior outcome, and hook processing.

A fixed name is easy to look up:

~~~shell
kubectl -n hook-lifecycle-lab get job check-before-release -o yaml
kubectl -n hook-lifecycle-lab logs job/check-before-release
~~~

The downside is that the old object with the same name may need to be handled before the new run. Kubernetes Jobs also have update immutability constraints, so applying a new Pod template onto an old Job is not a reliable way to re-run it.

Fixed names must be unique within the namespace for that resource kind. Two Applications both creating a fixed-name Job in the same namespace can collide; namespaces and naming conventions must reflect ownership boundaries.

## 3. Hooks Using metadata.generateName

Example replacing the metadata section:

~~~yaml
metadata:
  generateName: check-before-release-
  namespace: hook-lifecycle-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
~~~

The prefix lets names be generated per execution rather than pinning a fixed name in source.

Distinguish Kubernetes API semantics from how Argo CD prepares hooks. Kubernetes can generate a name from `generateName` when a create request has no `name`. However, Argo CD's sync engine can itself construct `metadata.name` from `generateName` and operation context before submitting the resource.

Therefore, do not assume the hook's suffix is always a random string assigned by the API server, and do not write scripts relying on a fixed internal suffix pattern. Read the actual name from the operation result or resource list. [How the sync engine names hooks](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

Choose one of `name` or `generateName`. Setting both is not a way to request "a fixed name with a suffix added each time"; in current handling, the explicit `name` will be used.

Nor does `generateName` mean every refresh or every Git event immediately creates a Job. A hook is processed only when an operation and matching phase actually reach it.

## 4. Comparing the Two Naming Approaches

| Criterion | Fixed `name` | `generateName` |
| --- | --- | --- |
| Looking up the current object | Easy via known name | Requires actual name or label selector |
| Distinguishing historical objects | Relies additionally on UID/saved evidence | Multiple names can coexist |
| Handling collision with prior run | Requires matching policy/lifecycle | Reduces reusing the exact same name across operations |
| Controlling buildup | Can keep one object until the next run | Requires clear cleanup to avoid many old objects |
| Script integration | Do not treat same name as same run | Do not synthesize suffixes on behalf of the controller |
| External side effects | Still needs idempotency | Still needs idempotency |

Use short, valid prefixes that distinguish each declared hook. Two different hooks sharing the same prefix, phase, and operation context may not produce the independent identities you expect.

Do not treat `generateName` as a unique business key guaranteeing exactly-once execution. It supports Kubernetes object identity; it does not solve an external request succeeding while its response was lost.

## 5. The Three Main Hook Deletion Policies

Configured via annotation:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
~~~

Policies:

| Value | Role to understand |
| --- | --- |
| BeforeHookCreation | Handles an existing hook object before creating the new run |
| HookSucceeded | Cleans up along the success branch handled by the hook/sync mechanism |
| HookFailed | Cleans up along the failure branch handled by the hook/sync mechanism |

They can be combined with commas:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
~~~

Do not treat `HookSucceeded` as a promise that every hook object vanishes the instant the Pod exits 0. In a multi-phase pipeline, cleanup timing is tied to sync progress and outcomes; a completed PreSync hook may still remain visible during later steps.

For simple Jobs, hook outcome and operation outcome are usually easy to correlate. Passive resources such as a ConfigMap or ServiceAccount used as a hook do not have the same completion model as a Job. [Hook lifecycle and cleanup](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/#hook-lifecycle-and-cleanup)

## 6. Default Is Not "No Cleanup"

Under current behavior, when no valid deletion policy is recognized, Argo CD defaults to `BeforeHookCreation`. Thus, omitting the annotation does not automatically mean "keep all runs forever."

Example:

~~~yaml
metadata:
  name: check-before-release
  annotations:
    argocd.argoproj.io/hook: PreSync
~~~

When a new operation processes the hook of the same name, the default mechanism can delete the old object before creating the new run. Old logs or status may be lost at that point.

Conversely, once a valid policy such as `HookSucceeded` is declared, do not assume `BeforeHookCreation` is still added implicitly. If you want both, specify both explicitly.

The policy-parsing code adds `BeforeHookCreation` when the parsed list of recognized policies is empty. [Default hook delete policy handling](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/hook/delete_policy.go)

A typo in a policy name can keep the config from expressing what you meant; do not use unverified strings as a way to create a "no-delete policy." Use exact casing and test on your target version.

## 7. BeforeHookCreation Is Not Prefix-Based Cleanup

With a fixed name, `BeforeHookCreation` targets the object with the same identity that the operation needs to process. This is straightforward for re-running a Job with a stable name.

With `generateName`, the new operation's object can carry a different name. `BeforeHookCreation` does not mean "find and delete all Jobs with this prefix." Old hooks with different names can still remain.

Example:

~~~text
check-<run-A>: left over from operation A
check-<run-B>: left over from operation B
Operation C needs check-<run-C>
~~~

`BeforeHookCreation` on C should not be assumed to sweep A and B by prefix. To bound history, choose appropriate cleanup policies and log storage; when clearing backlog, identify the exact historical objects.

Nor should `BeforeHookCreation` be viewed as a distributed lock preventing concurrent actions. It does not replace locking or idempotency on external tasks, especially when multiple Applications can run similar jobs.

## 8. Choosing Policies Based on Observability Goals

Common configurations:

| Configuration | Goal | Trade-off |
| --- | --- | --- |
| Named + `BeforeHookCreation` | Keep object until the next run | Next run can lose old logs |
| Named + `BeforeHookCreation,HookSucceeded` | Clean up successes; failures may remain for reading before next run | Must capture failure logs before re-running |
| Generated + `HookSucceeded` | Clean up when success branch is processed | Failure objects can accumulate |
| Generated + `HookFailed` | Keep successes for observation in suitable designs | Must clean up success history |
| `HookSucceeded,HookFailed` | Clean up both outcome branches | Requires external log/evidence storage |

This table describes operational intent and does not replace testing a specific pipeline. If a PreSync hook completes while a later phase fails, the overall result and cleanup timing must be checked against your version's mechanics.

Do not configure deletion on both success and failure and then expect `kubectl logs job/...` to work after the operation finishes. Once the object is cleaned up, that local log source may be gone.

Deletion policy is part of your evidence policy: when something is deleted must align with where diagnostic data is stored.

## 9. Deleting a Hook Does Not Undo Its Work

A hook Job can do many things:

~~~text
Read inputs
   |
   v
Send request to database/service
   |
   v
Receive result and exit
   |
   v
Argo CD cleans up Job
~~~

Cleaning up the Job does not automatically roll back committed requests, cancel remote workflows, or delete created data. If the Job re-runs via `BeforeHookCreation`, external side effects may repeat.

Design tasks with clear state and criteria:

- Can it safely re-run after a previous success?
- If the previous run completed only partially, how is it handled?
- Is there a lock/idempotency key or migration version table?
- How does the Job timeout relate to the external task timeout?
- Does exit code 0 prove the work met its condition?

Do not use Job name or UID as a substitute for the entire business contract. A UID identifies a Kubernetes object; it does not confirm an external transaction never occurred.

## 10. TTL-After-Finished Is a Separate Mechanism

Kubernetes provides `spec.ttlSecondsAfterFinished` to clean up finished Jobs. The TTL timer starts from the Complete or Failed condition; the TTL controller can delete the Job and its dependent objects under Kubernetes lifecycle rules. [Automatic Cleanup for Finished Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/)

For Argo CD hooks, do not inject short TTLs in the lab as a replacement for `hook-delete-policy`. Argo CD needs to read Job status to determine phase outcomes. If the Job is deleted by another mechanism before the controller observes the result, the operation can be affected.

Argo CD documentation recommends using hook deletion policies for hook Job cleanup rather than TTLs. If an environment's admission controller injects TTL automatically, check that configuration when investigating hooks disappearing early.

Likewise, a cron job or script sweeping completed Jobs in the namespace can race with Argo CD's observation. Document which component owns cleanup; do not let three mechanisms delete the same objects without knowing which one acted.

## 11. Finalizers and Terminating State

Argo CD may add hook-related finalizers to coordinate observation/termination. After a deletion request, an object can linger briefly with `deletionTimestamp` and finalizers.

Do not conflate:

| Observation | What is known |
| --- | --- |
| `deletionTimestamp` present | A deletion request has been issued |
| Object is still readable | Deletion has not finished yet |
| Job is gone | Job no longer exists in the queried API |
| Pods may still appear | Inspect owner and cleanup progress separately |
| Operation Terminating | Argo CD is processing the corresponding terminate request |

Kubernetes finalizers coordinate work before an object is fully removed. Do not strip finalizers by default when `BeforeHookCreation` waits too long. [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)

Read resource results, controller logs, and get/update/delete permissions when needed. A Job carrying another component's finalizer may require that controller to finish its own duty.

## 12. Preparing the Hook Lifecycle Lab

Use:

~~~text
Application: hook-lifecycle-lab
Namespace holding Application: argocd
Workload namespace: hook-lifecycle-lab
Source: dedicated repository/path
Sync: manual, whole Application
~~~

Create the namespace via lab procedure before running PreSync. Do not make hooks depend on a Secret/ConfigMap created only in the Sync phase.

In the application path, keep a regular ConfigMap as an anchor:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-anchor
  namespace: hook-lifecycle-lab
data:
  purpose: hook-lifecycle
~~~

Add the hook for the case under test. When switching cases, save evidence and inventory old hooks; do not assume removing the hook file from Git automatically cleans up all historical objects.

Do not enable auto-sync, custom retries, Force/Replace, or TTL. The `busybox:1.36.1` image must be pullable and comply with cluster policy. Tasks only print logs and call no external systems.

Sync commands are real actions in the lab. Verify Application, destination, manifests, and revision before each run.

## 13. Case A: Fixed Name with Default BeforeHookCreation

Initial hook:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: fixed-check
  namespace: hook-lifecycle-lab
  labels:
    lab.example.com/case: fixed
  annotations:
    argocd.argoproj.io/hook: PreSync
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    metadata:
      labels:
        lab.example.com/case: fixed
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo fixed-run-A; sleep 5; echo fixed-complete-A
~~~

Omit `hook-delete-policy` to observe the default. Commit/push the baseline, inspect manifests, then sync the full Application:

~~~shell
argocd app manifests hook-lifecycle-lab --app-namespace argocd
argocd app sync hook-lifecycle-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n hook-lifecycle-lab get job fixed-check -o yaml
kubectl -n hook-lifecycle-lab logs job/fixed-check
~~~

Record UID and `creationTimestamp`:

~~~powershell
$fixedUidA = kubectl -n hook-lifecycle-lab get job fixed-check -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read fixed-check UID'
}
Write-Output "Run A UID: $fixedUidA"
~~~

Verify that operation A's Job completed and remains inspectable after the operation under the tested policy. Cross-check phase, revision, and logs rather than just seeing a Complete Job.

## 14. Re-Running a Fixed Name and Checking UID

Change the command in source to markers B:

~~~yaml
command:
  - sh
  - -c
  - echo fixed-run-B; sleep 5; echo fixed-complete-B
~~~

Commit/push, record revision B, and sync the full Application. Then:

~~~powershell
$fixedUidB = kubectl -n hook-lifecycle-lab get job fixed-check -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read fixed-check UID after run B'
}

Write-Output "Run A UID: $fixedUidA"
Write-Output "Run B UID: $fixedUidB"
if ($fixedUidA -eq $fixedUidB) {
    throw 'No evidence hook object was recreated'
}
~~~

Read B's logs and `operationState`. Expect the same name but a different UID as default `BeforeHookCreation` runs to create the new hook.

Save A's logs before syncing B. Running `logs job/fixed-check` after B normally reads object B, not an automatic history store of A.

This case also shows that changing the command is not an in-place update to the old Job. The hook lifecycle replaced the old object to produce a fresh run.

## 15. Case B: Clean Up Successes, Keep Failures for Reading

On the `fixed-check` hook, add an explicit policy:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
~~~

Keep a succeeding command long enough to observe:

~~~yaml
command:
  - sh
  - -c
  - echo success-cleanup-demo; sleep 10; echo success-cleanup-complete
~~~

Commit/push and sync. While the Job runs, you can read its logs; after the operation succeeds, observe cleanup per policy. If the Job becomes NotFound, check the operation result and saved logs instead of concluding it never ran.

Next, create an intentional failure revision:

~~~yaml
command:
  - sh
  - -c
  - echo expected-lab-failure; exit 1
~~~

Sync and inspect:

~~~shell
argocd app get hook-lifecycle-lab --app-namespace argocd --show-operation -o yaml
kubectl -n hook-lifecycle-lab get job fixed-check -o yaml
kubectl -n hook-lifecycle-lab logs job/fixed-check
~~~

In this simple PreSync case, expect the failure to be retained for investigation when only `BeforeHookCreation` and `HookSucceeded` are configured. Before re-running, save logs/status; on the next run, `BeforeHookCreation` may delete the retained failed object.

## 16. Case C: Clean Up the Failure Branch Too

Change the policy:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded,HookFailed
~~~

Keep the failing lab command, commit/push, and sync. `BeforeHookCreation` handles the old object before creation; `HookFailed` enables cleanup along the corresponding failure branch.

Results to observe:

| Data | Expected verification |
| --- | --- |
| Operation | Failed because of the hook; does not become successful due to cleanup |
| Hook resource result | Has appropriate name, phase, and message |
| Job after cleanup | May already be deleted |
| Logs | Must be captured beforehand or stored in external logging |
| Sync resources | Do not infer they were just deployed if PreSync failed |

Successful cleanup does not erase the task failure. A PreSync `exit 1` remains a deployment failure even after the Job has been cleaned up.

If a pipeline needs full failure evidence days later, choose log/artifact storage with sufficient retention. `hook-delete-policy` alone does not provide a long-term audit archive.

## 17. Case D: generateName and Historical Objects

After recording the `fixed-check` cases, replace the source hook with a `generateName` declaration for a dedicated case:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  generateName: generated-check-
  namespace: hook-lifecycle-lab
  labels:
    lab.example.com/case: generated
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: HookFailed
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    metadata:
      labels:
        lab.example.com/case: generated
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo generated-success; sleep 5; echo generated-complete
~~~

`HookFailed` is used so succeeding runs remain observable in this lab pipeline. Do not treat it as an unlimited history-retention setting for default use.

Execute two separate successful operations, waiting for the first operation to finish and recording timestamps before sending the second. Do not invent suffixes; read the actual names:

~~~shell
kubectl -n hook-lifecycle-lab get jobs -l lab.example.com/case=generated
argocd app get hook-lifecycle-lab --app-namespace argocd --show-operation -o yaml
~~~

Cross-check name, UID, `creationTimestamp`, and phase/revision of each run. With `generateName`, expect separate operations to leave objects with distinct names.

If no new run appears, check whether sync actually ran hooks, whether selective sync was used, or whether only refresh ran. Do not conclude `generateName` is broken merely because no operation reached PreSync.

## 18. generateName Does Not Solve Buildup by Itself

After Case D, you can change the `generateName` hook's policy to `HookSucceeded` and run a new successful operation in the lab.

Observations to distinguish:

- The new run's object may be cleaned up under the new policy.
- Old Jobs remaining from earlier operations can still exist.
- The policy on the new declaration is not a sweep command over old objects matching a label/prefix.

Build a history table:

| Actual name | UID | Operation/revision | Outcome | Policy at creation | Still exists? |
| --- | --- | --- | --- | --- | --- |
| Run D1 | Record actual | Record actual | Succeeded | `HookFailed` | Observe |
| Run D2 | Record actual | Record actual | Succeeded | `HookFailed` | Observe |
| New run | Record actual | Record actual | Succeeded | `HookSucceeded` | Observe |

This table explains why "having changed the policy" has not made all history vanish.

When multiple Applications share a namespace, labels serve only for initial search and filtering. Before cleaning up, inspect name, tracking annotations, UID, and target object status; do not bulk-delete all Jobs sharing a generic label.

## 19. Retrieving Logs from a Hook with a Generated Name

The reliable approach is to get the name from the operation/resource result and read that exact object:

~~~shell
kubectl -n hook-lifecycle-lab logs job/ACTUAL_GENERATED_JOB_NAME
~~~

Replace the placeholder with the real name; do not run it literally.

If using a selector, list first and pick the object for the right run:

~~~shell
kubectl -n hook-lifecycle-lab get jobs -l lab.example.com/case=generated -o yaml
~~~

Do not assume "the latest Job by sorted name" is always the operation under investigation. Names may encode internal data that differs across versions; `creationTimestamp`, UID, and operation are more reliable than a custom suffix-parsing expression.

For Jobs with multiple Pods/attempts, `logs job/...` may not cover every execution. Check the Pod list and `ownerReferences` to see which logs are needed. In the lab `backoffLimit: 0` simplifies things, whereas real environments must account for retries at both Job and Argo CD levels.

Once an object has been cleaned up, centralized logging or saved artifacts are where you must look. There is no command to recover deleted logs solely from a prefix.

## 20. Re-Runs, Retries, and Terminating Operations

A hook re-run can stem from a new operation, a retry under a specific mechanism, or a manual sync submitted by a user. Do not infer the number of Jobs from the number of commits.

Items to verify:

| Situation | Question |
| --- | --- |
| Re-sync same revision | Is the hook included and does its policy recreate it? |
| Operation retry | How does that version continue names/tasks/results? |
| `BeforeHookCreation` waiting | Has the old object finished deleting, or do finalizers/permissions block it? |
| Terminate operation | Are hooks cleaned up, and what external work remains? |
| Selective sync | Do hooks even run in that type of operation? |

Selective sync does not run hooks per documentation, so do not use it to test the same full-Application sync lifecycle. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Terminate has its own hook-handling flow and is not simply a normal result applying policies like regular success/failure cases. After terminating, inspect real resources and external tasks. Do not promise that setting `HookFailed` will cancel a running database migration.

Do not repeat syncs back-to-back before saving evidence; a named hook can delete the old object as soon as the next run hits creation.

## 21. Policies on Objects Rendered from Helm

If a chart contains Helm hook annotations mapped by Argo CD, the final lifecycle must still be understood in terms of Argo CD's sync phases and outcomes. Do not carry "Helm release event" assumptions directly into how Argo CD applies manifests.

Before choosing cleanup, read the final rendered manifests:

~~~shell
argocd app manifests hook-lifecycle-lab --app-namespace argocd
~~~

Check:

- Are there Argo CD hook annotations, Helm ones, or both?
- What are `name`/`generateName` after rendering?
- Which delete policy is actually recognized?
- Does the chart already include TTLs, finalizers, or other cleanup?
- How many times can this sync run the task?

Do not add a `hook-delete-policy` key to values without knowing whether the chart passes it through to the Job's metadata. Rendered objects are the evidence, not variable names in values.

If the chart needs editing, use supported chart mechanisms or a precisely targeted patch. Avoid common annotations that give unrelated Jobs the same policy.

## 22. Cleaning Up the Lab Within Scope

Before cleanup, save your results table and necessary logs. Confirm no operation is still running.

Return the source to the desired final state: keep the anchor and any hooks meant for later lessons, or remove test hooks as planned. Removing the source does not guarantee all old generated Jobs were cleaned up.

For completed historical Jobs, list and verify each actual name before deleting in the lab namespace. The example illustrates deleting a single chosen object:

~~~shell
kubectl -n hook-lifecycle-lab delete job ACTUAL_COMPLETED_LAB_JOB_NAME
~~~

Do not run with an unsubstituted placeholder, do not use wildcards guessed from a prefix, and do not delete the namespace as a substitute for verifying lifecycle behavior.

If an object stays Terminating, inspect finalizers and the responsible controller. Keep investigation scoped to the specific resource; do not strip finalizers en masse just to empty the list.

Record the final state clearly: which objects were cleaned up, where logs live, and which hooks remain in source.

## 23. Diagnosing Unexpected Cases

| Symptom | Check next |
| --- | --- |
| Named hook has no new UID | Did the operation run hooks, which policy was recognized, and did the old object exist? |
| Job disappeared before logs were read | `HookSucceeded`/`HookFailed`, TTL, or external cleanup |
| No policy declared yet old Job was replaced | Default `BeforeHookCreation` |
| Declared only `HookSucceeded` yet failed run blocks next run | `BeforeHookCreation` is not added automatically when a valid policy is present |
| `generateName` keeps accumulating Jobs | Retention policy keeps history and there is no prefix sweep |
| Two hooks collide on name | Name/prefix, namespace, and creation context |
| Succeeded PreSync still exists mid-operation | Cleanup timing per phase/result; not immediately an error |
| Job NotFound yet operation unclear | Resource results, finalizers, TTL, and controller logs |
| Logs under same name have wrong run's output | UID, timestamp, operation, and Pod/Job retries |
| Cleanup finished yet data stays changed | External side effects are not rolled back by deleting the Job |

Read actual state before switching policies. A change that simply deletes failed objects can destroy evidence without fixing why the task failed.

The lesson is complete when you can explain which name is used, which object belongs to the current run, when it gets cleaned up, and which data must be saved prior to cleanup. Consistency across name, policy, and evidence gives hooks an operable lifecycle rather than just Jobs appearing and disappearing.
