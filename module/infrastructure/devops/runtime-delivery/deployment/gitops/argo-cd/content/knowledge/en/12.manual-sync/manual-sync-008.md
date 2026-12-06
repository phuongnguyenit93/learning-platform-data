# Re-running an operation after fixing the root cause instead of assuming rollback

## 1. What state does a failed sync leave behind?

A sync operation may apply several resources and then fail on a subsequent resource or hook. The `Failed` message describes the operation's outcome, not confirmation that every change was undone.

For example, Argo CD updated a ConfigMap from `release-a` to `release-b`, and then a PostSync Job checking the application exited with an error code. The operation failed, yet the ConfigMap may still hold `release-b`. If an operator assumes the system reverted to A and continues acting on that assumption, subsequent handling will rely on a state that does not exist.

The approach must be evidence-driven: identify what changed, read the root cause of the failure, fix the exact input or environment condition, and then execute a new operation with a clear scope and revision. Afterward, verify actual state and related functionality.

This lesson targets Applications using manual sync. Examples illustrate actions in a lab environment only; there is no need to inject faults or alter permissions on a shared cluster.

## 2. Distinguishing retry, new sync, terminate, and rollback

| Action | Goal | What must not be inferred from that action |
|---|---|---|
| Re-run after fixing the cause | Try to reach desired state from current state | Does not guarantee starting from pre-failure state |
| Submit a new sync | Request deploying selected inputs for a new operation | Does not automatically reuse the previous revision and options |
| Policy-based retry | Retry per configured attempt count and backoff | Does not fix manifests or business errors automatically |
| Terminate operation | Request ending a running operation | Does not automatically reverse already-applied changes |
| Rollback | Redeploy a prior deployment state via the rollback mechanism | Not data recovery or reversal of all external effects |
| Refresh / Wait | Update observation or wait for conditions | Does not initiate a deployment fix |

In the UI, you may see a Retry button or a new Sync action depending on version and state. Inspect the revision, resource set, and options of the actual request. Do not assume both buttons select inputs the same way.

The `argocd app rollback APPNAME [ID]` command is a separate action based on deployment history. The [rollback command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/) documentation describes selecting by History ID; it is not an automatic undo mechanism whenever a sync reports an error.

## 3. Why sync is not an atomic transaction

An Application's resources are processed via the Kubernetes API and related controllers. Multiple steps may occur: pre-checks, applying configuration, waiting for rollout, running post-deployment hooks, and pruning per policy. These steps do not form a single transaction spanning all objects, databases, and external services.

A failure can fall into very different cases:

- Rendering failed before applying target resources.
- One API request was rejected while another request already succeeded.
- A workload was created but failed to reach health conditions.
- Main manifests applied, while a PostSync hook failed.
- The client lost connection while the controller was still running the operation.

Do not replace the assumption “everything rolled back” with the opposite assumption “surely everything changed”. The extent of changes must be determined from operation details and live state.

Hooks also have specific boundaries. A failing PreSync can block the main deployment step; a failing PostSync can mark the operation failed after main apply steps completed. The SyncFail mechanism lets you run a task on failure, but that task must be explicitly designed; it does not create a generic undo. See [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

## 4. First step: confirm the right operation and environment

Before re-running, check:

1. Argo CD server/context and account identity.
2. Application, AppProject, and Application namespace.
3. Destination cluster and workload namespace.
4. Actual revision of the failed operation, along with parameter overrides.
5. Resource scope, prune, force, replace, strategy, and retry policy used.

Examples use Application `retry-lab`, Argo CD context `lab-argocd`, and Kubernetes context `lab-cluster`. These are illustrative names to replace with your real lab environment names. The Argo CD context selects the management server in normal CLI mode; the Kubernetes context selects the cluster for corresponding `kubectl` commands.

Inspect the Application and operation:

```sh
argocd app get retry-lab --argocd-context lab-argocd --show-operation
argocd app get retry-lab --argocd-context lab-argocd -o yaml
```

In the output, check phase, message, timestamps, revision, and per-resource results. The `--show-operation` flag is described in the [`argocd app get` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

If the operation is still running, do not immediately send another sync. Understand which resource it is waiting on, whether scheduled retries exist, and whether intervention is needed. Multiple people clicking Retry concurrently makes correlating timestamps and inputs difficult.

## 5. Mapping what has changed

For each important resource, note its pre-incident state if known, its target state, and its current live state. Distinguish unprocessed resources from failed resources and resources that applied but are not yet healthy.

| Resource | Operation result | Current live | What to verify |
|---|---|---|---|
| ConfigMap | Updated | Data B | Is it the intended release input to reach? |
| Deployment | Applied | Rolling out | Are there new Pods, old Pods, scheduling errors, or readiness issues? |
| Service | Unprocessed or failed | Must re-read | Which configuration is traffic currently following? |
| PostSync Job | Failed | Failed Job/Pod still exists per lifecycle | What check failed, and were any side effects produced before failure? |

The table above is a methodology example, not a mandatory order for every Application. Real application waves, hooks, and resource dependencies must be checked individually.

Observation commands may include:

```sh
argocd app get retry-lab --argocd-context lab-argocd --refresh
argocd app diff retry-lab --argocd-context lab-argocd
kubectl --context lab-cluster -n retry-lab get configmap retry-demo -o yaml
kubectl --context lab-cluster -n retry-lab get jobs,pods
```

Do not include Secrets, tokens, or sensitive config contents in shared reports. Preserve error details and sufficient evidence to distinguish hypotheses before deleting hooks or modifying resources.

## 6. Fixing the root cause at the right layer

| Error category | Example | Targeted remediation |
|---|---|---|
| Source/render | Wrong path, chart fails to render, invalid values | Fix source or render config, then inspect new target manifests |
| Repository/artifact | Cannot fetch commit, expired credentials | Restore connectivity and verify exact artifact |
| Kubernetes authorization | Forbidden creating resource | Fix permissions matching destination, resource kind, and required scope |
| Admission/schema | Policy rejected, invalid field | Adjust manifest to API/policy contract |
| Rollout/runtime | Cannot pull image, insufficient resources, app not ready | Fix image, environment, or workload configuration |
| Hook | Check command failed, dependency not ready | Read logs and check performed side effects before re-running |
| Prune/delete | Finalizer or delete policy blocking | Identify ownership, dependencies, and lifecycle workflow |

A transient cause like a recovering endpoint may allow retrying the same revision. A manifest or script bug usually needs a fix commit. If edited outside Git for emergency handling, still bring approved changes back to the authoritative declaration source so future reconciliation does not reintroduce the error.

Do not grant cluster-wide permissions just to clear a single forbidden request. Do not delete finalizers or storage resources before understanding what task is pending. Remediation actions must match the verified cause.

A good diagnosis links error and fix clearly: “Job ran `exit 1`, commit C changed the lab check command to `exit 0`”, rather than “toggled a few options and retried”.

## 7. Locking down inputs for the next run

When target tracks a branch, the source can gain new commits during investigation. Therefore, decide whether the next run retries the old inputs after environment recovery or deploys corrected inputs.

| Situation | Appropriate inputs to verify |
|---|---|
| Transient environment error, manifests still valid | Old revision with verified parameters |
| Manifest/script fixed in Git | New commit containing the fix and accompanying changes |
| Multiple sources | Each revision/chart/values and its corresponding source mapping |
| Parameter overrides present | Actual override values and rendered output |

For a single-source Git Application, you can submit a sync at a specific revision:

```sh
argocd app sync retry-lab --argocd-context lab-argocd --revision VERIFIED_COMMIT
```

Replace `VERIFIED_COMMIT` with a real revision. Beforehand, inspect manifests and diff of that exact chosen revision using the options supported by your CLI version. `--revision` chooses the operation input and preserves parameter overrides; it does not create commits or permanently change `targetRevision`. Revision selection and retry flags are documented in the [`argocd app sync` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

If the branch moved to C yet you re-request B, fixes present only in C will not be used. Conversely, if the goal is repeating one input to test the environment yet the operation picks up a new commit, you just changed another variable in the experiment.

Record the exact revision of each run to distinguish fixing the root cause from accidentally deploying a different change.

## 8. Bounded retries with backoff do not fix bugs by themselves

Argo CD supports retry policies with an attempt limit and exponential backoff. Example configuration structure:

```yaml
spec:
  syncPolicy:
    retry:
      limit: 3
      backoff:
        duration: 10s
        factor: 2
        maxDuration: 1m
```

This is a fragment of an Application and must be merged into existing config through where the Application is managed. It illustrates finite attempts and increasing waits, not a requirement for every system. When retry is active, account for automatic attempts before an operator submits another operation.

The policy also has a refresh option to pick up new revisions during retries. That option allows inputs across attempts to change with the source. Decide based on release and traceability requirements, not just hoping some commit will make an error vanish. See [Automatic Retry and Retry Refresh](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Also distinguish three retry layers: Kubernetes Jobs have Pod retry mechanics, Argo CD has operation retries, and scripts/apps inside containers may retry themselves. If every layer retries multiple times, external actions can be invoked far more times than expected.

For Jobs, `restartPolicy` and `backoffLimit` do not make a task “run strictly once”. Kubernetes requires programs to handle restarts or duplicate runs. This is especially critical for migrations, payment API calls, or data updates. See [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

## 9. Reviewing hooks and repeatable side effects

Before re-running an operation that has hooks, answer:

- Did the hook create/update data or call an external system yet?
- Did the previous run fail before or after that side effect?
- Are there locks, markers, or idempotency guards against duplicate execution?
- Does the old hook still exist, and what is the deletion policy for the next creation?
- Which logs or evidence must be saved before the old hook is cleaned up?

For hooks with fixed names, a lifecycle like `BeforeHookCreation` can cause the old hook object to be deleted before creating the new one. Therefore, capture needed outputs before re-running. Do not assume old logs remain available after a new operation.

An idempotent script must recognize already-completed state and handle partial steps per the task's contract. Giving the Job a different name or raising retry-limit does not create that property.

The lab below only runs a command printing one log line and exiting; it updates no external data. This mechanism lets you test failure/retry behavior without designing a real migration.

## 10. Do not use force, replace, or selective sync as blind trial-and-error

`--force`, `--replace`, and prune change how an operation acts on resources. They need their own rationale. An immutable field error may call for evaluating a recreation procedure, yet that does not mean the whole Application should be replaced to bypass errors.

Force/replace can result in resources being replaced or recreated, causing disruption. Behaviors and limits are described in [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/). Add such a flag only after assessing which resources are affected, what data must be preserved, and how to recover if the action fails.

Selective sync is also not a way to skip past a failing hook and declare the release complete. If the hook is an important verification gate in the workflow, skipping it alters the completion criteria. Fix the cause or revise the verification design through a deliberate decision.

If scoping an operation down is needed for a concrete reason, record what was deployed, what was not, and how to finish. A success within a narrow scope does not substitute for verifying the whole release.

## 11. Connection loss and timeouts

The CLI can time out before the controller finishes the operation. That is different from Kubernetes rejecting a resource or a hook terminating with an error.

After reconnecting, read state with observation commands first:

```sh
argocd app get retry-lab --argocd-context lab-argocd --show-operation
argocd app get retry-lab --argocd-context lab-argocd --refresh
```

If the operation is still running and progressing appropriately, keep monitoring. If it has finished, inspect the outcome instead of re-running simply because the old terminal never received the final line.

When you genuinely need to end a running operation, Argo CD has a dedicated command:

```sh
argocd app terminate-op retry-lab --argocd-context lab-argocd
```

Read the [`argocd app terminate-op` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/) and verify the right operation before using it. After terminate, still verify already-created resources and tasks. Controllers or external services may have accepted requests and continued processing under their own mechanisms.

Do not delete the operation field or directly edit status to make error indicators disappear. Indicators must be explained by actual state and handled through an appropriate procedure.

## 12. Practice lab: ConfigMap changed despite PostSync failure

### Prerequisites

Application `retry-lab` exists, pointing to Git directory `labs/retry`, with pre-created destination namespace `retry-lab`. The Application uses manual sync, has no automatic retry configured in the lab, and no other automation deploys changes.

You have permission to sync and inspect results. Argo CD has permission to manage ConfigMaps, Jobs, and required resources in the lab namespace. The cluster can run containers from the illustrative image or an equivalent shell image permitted by your environment.

The manifests below use `busybox:1.37` as an example providing `/bin/sh`. If your lab requires a mirror or digest, substitute the prepared image before committing. Do not misinterpret image pull or admission errors as the `exit 1` failure this exercise aims to observe.

### Step 1: create passing state A

Create `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retry-demo
data:
  release: release-a
```

Create `post-sync-check.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-demo-check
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
        - name: check
          image: busybox:1.37
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "lab check A passed"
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

Both manifests omit namespaces, so confirm the Application places them into the lab destination. The Job does not use the Kubernetes API, read the ConfigMap, or perform business checks; it only simulates a post-deployment step. Do not treat this `exit 0` as a real application check.

Commit/push state A. Inspect manifests and diff, verify scope, and sync the full Application:

```sh
argocd app get retry-lab --argocd-context lab-argocd --refresh
argocd app diff retry-lab --argocd-context lab-argocd
argocd app sync retry-lab --argocd-context lab-argocd
argocd app get retry-lab --argocd-context lab-argocd --show-operation
```

Verify the ConfigMap has `release-a`, the Job completed, and the operation succeeded. If the baseline fails due to image, scheduling, permissions, or policy, resolve that cause before introducing the intentional failure.

### Step 2: create state B with an intentional hook failure

Edit the ConfigMap to:

```yaml
data:
  release: release-b
```

This is only the field to change, not a replacement for the entire file. In the Job, replace the container `args` content with:

```yaml
args:
  - |
    echo "intentional lab check failure at B"
    exit 1
```

Keep the remaining fields, commit/push, and record commit B. Inspect rendered manifests to confirm both ConfigMap B and the hook command `exit 1` belong to the exact revision you intend to test.

Sync the full Application via the normal flow that runs hooks:

```sh
argocd app sync retry-lab --argocd-context lab-argocd
```

At this step, the command may return an error exit code corresponding to the failed operation; that is expected for the lab. Do not put it inside a continuous deployment script that would delete the environment or retry endlessly on a non-zero exit code.

### Step 3: collect evidence before re-running

Read the operation, ConfigMap, Job, and logs:

```sh
argocd app get retry-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n retry-lab get configmap retry-demo -o yaml
kubectl --context lab-cluster -n retry-lab get job retry-demo-check -o yaml
kubectl --context lab-cluster -n retry-lab logs job/retry-demo-check
kubectl --context lab-cluster -n retry-lab get pods
```

Verify the actual results:

| Evidence | Expected for scenario B |
|---|---|
| Operation | Failed at post-deployment hook |
| Live ConfigMap | Still holds `release-b` |
| Container logs | Contains the intentional lab error line |
| Job/Pod | Reflects container failure, not merely an image pull error |

The Job uses `backoffLimit: 0` to restrict the Job controller from retrying Pods in the lab; it does not control Argo CD retries. `activeDeadlineSeconds` sets the Job's active time limit, not the CLI's wait timeout.

The conclusion from the evidence is: the ConfigMap change was applied, the failing hook kept the operation from meeting success criteria, and the system did not automatically revert the ConfigMap back to `release-a`. You do not need to fail multiple resources at once to see the limits of assuming automatic rollback.

### Step 4: fix the root cause in Git

In the lab, the known root cause is the `exit 1` command. Change `args` to:

```yaml
args:
  - |
    echo "lab check C passed after correction"
    exit 0
```

Keep the ConfigMap at `release-b`. Commit/push as commit C. Document clearly that the fix was the hook and the desired state still includes ConfigMap B.

Do not edit the live Job directly to pretend it succeeded. A Job that finished failed does not become a fresh passing run just because an operator wishes it; here, Argo CD manages hook recreation per the declared lifecycle.

### Step 5: run a new operation with the fixed inputs

Refresh, read manifests/diff of revision C, confirm no operation is still running, and sync the full Application:

```sh
argocd app get retry-lab --argocd-context lab-argocd --refresh
argocd app manifests retry-lab --argocd-context lab-argocd
argocd app diff retry-lab --argocd-context lab-argocd
argocd app sync retry-lab --argocd-context lab-argocd
argocd app get retry-lab --argocd-context lab-argocd --show-operation
```

If the branch could receive other changes during testing, specify the exact inspected revision rather than relying on a moving branch name. Confirm the new operation's revision is actually C or the corresponding fix input.

`BeforeHookCreation` allows a fixed-name hook to be recreated per lifecycle rather than trying to mutate the old Job's Pod template. Ensure failure logs were saved before this step, since the previous hook object may be deleted.

### Step 6: verify the final outcome

Inspect the ConfigMap, Job, logs, and Application:

```sh
kubectl --context lab-cluster -n retry-lab get configmap retry-demo -o yaml
kubectl --context lab-cluster -n retry-lab get job retry-demo-check -o yaml
kubectl --context lab-cluster -n retry-lab logs job/retry-demo-check
argocd app get retry-lab --argocd-context lab-argocd --refresh
```

Expect the ConfigMap to remain B, the new hook to Complete, and operation C to succeed. Pay attention to Job timestamps and UID when checking so you do not mistakenly read results from the old run.

The lab concludes with an explainable remediation: A succeeded; B updated configuration but failed post-checks; C fixed the check and completed the desired state. The exercise does not require deleting the namespace or using rollback.

## 13. Criteria to confirm remediation is complete

Do not check only that the CLI returned a zero exit code. Complete handling must connect cause, fix, and result:

1. The revision and inputs of the new run match what was inspected.
2. The new operation completed successfully, including required hooks.
3. Modified resources have appropriate live state and health.
4. No unintended partial deployment remnants remain outside expected scope.
5. Related functional/data checks meet real application requirements.
6. Source configuration still declares the state meant to be kept post-incident.

You can use wait as a supplementary step:

```sh
argocd app wait retry-lab --argocd-context lab-argocd --sync --health --timeout 90
```

This command waits for the specified sync and health conditions, per the [`argocd app wait` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/). Do not use that wait outcome alone in place of reading operation and hook results. Comparison status may already match while a prior operation still failed at a check step.

If results are not yet satisfactory, preserve the new evidence and return to identifying the concrete cause. Do not endlessly repeat the same command sequence when each run can create additional side effects.

## 14. Documenting enough for the next person to continue from the true state

An incident/remediation record should include Application/destination, failed operation and revision, modified resources, key logs or messages, confirmed root cause, fix commit/configuration, subsequent run revision, and final evidence.

Short example for the lab:

> Operation at B failed on PostSync Job due to lab command `exit 1`. ConfigMap `retry-demo` already held `release-b` and did not revert to A. Commit C changed the hook command to `exit 0`, keeping ConfigMap data B. New sync using C succeeded; new Job Completed and live ConfigMap remains B.

This note shows both the intermediate state and the remediation outcome. Saying “retry succeeded” lacks the detail to distinguish retrying the same inputs, deploying a new commit, or making manual out-of-band changes outside Git.

If data effects or external system calls occurred, document separately what was verified and what still needs checking. Do not treat Kubernetes operation success as confirmation that all such side effects are valid.

## 15. Self-check questions

1. Does an operation failing at PostSync guarantee the earlier ConfigMap was returned to its previous value?
2. How does CLI disconnection during sync differ from a Job already in a failed state?
3. When manifests did not change yet credentials were just fixed, which revision should be specified for the re-run?
4. If the hook was fixed in commit C yet retry still runs B, was the root cause eliminated in that run?
5. Why must Argo CD retries and a Job's `backoffLimit` be treated as two separate layers?
6. Before recreating a fixed-name hook, what evidence needs to be collected?
7. If forced to restore an old release, which effects cannot be assumed to reverse via YAML?

Answers must begin from actual system state. Only then choose to proceed, stop, fix the source, or recover via an appropriate procedure. Every re-run must be tied to an understood cause, confirmed inputs, and outcome evidence.