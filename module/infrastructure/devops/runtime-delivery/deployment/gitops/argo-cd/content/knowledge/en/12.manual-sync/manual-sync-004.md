# Waiting for sync or health conditions with argocd app wait

After submitting a sync request, a deployment workflow needs to know when it can move to the next step. Waiting a fixed duration is easily too short when the cluster is busy and too long when the application is already ready. `argocd app wait` waits on the conditions Argo CD is observing, with a timeout and an outcome that can be integrated into scripts.

To use it properly, separate three questions: does the desired state match live state yet, have resources reached desired health yet, and is the operation still processing? Waiting on the right conditions makes the workflow explainable; it still needs to be paired with verifying the revision and operation result of the deployment.

## 1. Distinguishing sync, health, and operation

These three groups of information are related but do not replace one another:

| Group | Question answered | Examples |
| --- | --- | --- |
| Sync status | Does live configuration match desired state under comparison? | `Synced`, `OutOfSync` |
| Health status | Have resources met the health criteria evaluated by Argo CD? | `Healthy`, `Progressing`, `Degraded` |
| Operation | Is the deployment request still executing or has it finished? | `Running`, `Succeeded`, `Failed`, `Error` |

A Deployment may have already received the right image from Git so the Application is Synced, while new Pods are still starting and health remains Progressing. An Application can also be Healthy yet OutOfSync because the live configuration is serving normally even though it differs from the desired configuration.

An operation finishing does not prove it succeeded. A Failed operation has finished; a successful dry-run also has not deployed real workloads. Therefore, do not collapse all outcomes into one word “done”.

In this lesson, `catalog-dev` is the test Application; the Application namespace is `argocd`, while the workload namespace may be `catalog-dev`. Replace these values with those of your real environment.

## 2. Basic syntax and default conditions

Common syntax:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --timeout 300
~~~

This command waits on the Application's state; it does not initiate a new sync. If the Application has not been deployed and auto-sync is inactive, running wait alone will not push manifests to the cluster.

Under the current CLI behavior, when no condition flags are specified, wait combines sync, health, and operation by default. Once you specify a single flag, such as `--health`, do not assume the other two conditions are still included automatically. To make intent explicit in scripts, write them out in full:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --sync --health --operation --timeout 300
~~~

The value 300 is in seconds. Choose it based on the workload's real timing rather than treating it as a universal number for every application.

The CLI documentation lists flags for waiting on sync, health, operation, resources, and timeout. How defaults are applied and conditions checked is implemented in the wait command code; check your version when encountering different behavior. [app wait reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/), [CLI command source](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/app.go)

## 3. Choosing conditions to match your goal

The examples below have different scopes:

~~~shell
argocd app wait catalog-dev --sync --timeout 120
argocd app wait catalog-dev --health --timeout 300
argocd app wait catalog-dev --operation --timeout 300
argocd app wait catalog-dev --sync --health --operation --timeout 300
~~~

| Option | Use when you need to | Does not by itself prove |
| --- | --- | --- |
| `--sync` | Wait for comparison to reach Synced | Workload is ready to serve |
| `--health` | Wait to reach Healthy per health evaluation | Desired state matches or expected commit is deployed |
| `--operation` | Wait until no operation is still processing | Phase Succeeded or a new operation ran |
| All three | Wait for all of the above conditions to hold together | Functional tests passed |

If the goal is to wait for a rollout after a deployment, `--sync` alone usually lacks readiness conditions. If investigating drift while the workload is already healthy, `--health` alone may return immediately even though it is OutOfSync.

Sync, health, and operation conditions are combined to decide completion. Do not interpret a command with both `--sync --health` as “satisfy either one”. Flags for other health states such as suspended or degraded have specific purposes and are covered later.

## 4. Reading a deployment timeline

Suppose an Application is at commit A and you submit a sync to commit B:

~~~text
T0  Sync request is accepted
T1  Manifests of B are applied
T2  Application is compared as Synced
T3  Deployment is still starting new Pods, health Progressing
T4  Resources reach Healthy
T5  Operation and status evaluation finish updating
~~~

This is an illustration to distinguish signals, not a fixed order for every Application. Hooks, waves, and how health assessment works can interleave these milestones.

A command waiting only for sync may complete while the workload is not yet healthy. Waiting for health may continue while Pods are starting up. When also waiting on operation, the CLI must determine that no operation is still processing in Argo CD's observed state.

The CLI test suite includes cases where an Application is Synced and Healthy while an operation request is still pending, or where an operation just finished while the controller has not yet reconciled the corresponding status. These cases explain why looking only at two green columns is not enough for every wait choice. [app wait condition tests](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/app_test.go)

## 5. Using wait after synchronous and asynchronous sync

There are two common ways to organize this.

First approach: run sync in the normal flow, then additionally wait for desired conditions:

~~~shell
argocd app sync catalog-dev --prune=false --dry-run=false
argocd app wait catalog-dev --sync --health --operation --timeout 300
~~~

These lines initiate a real deployment. Use them only with a test Application whose revision, destination, and resource scope have been verified. In real scripts, check the exit result of the sync command before running wait; do not run the whole block and check only the last line's exit code.

Second approach: submit an asynchronous request and use a dedicated step to wait:

~~~shell
argocd app sync catalog-dev --async --prune=false --dry-run=false
argocd app wait catalog-dev --sync --health --operation --timeout 300
~~~

`--async` lets the sync command return without waiting for completion. A successful request submission only confirms the request-initiation step passed, not that the deployment succeeded. [app sync reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/)

The async option is useful when a CI system separates “submit request” and “observe”. However, it also makes correlating the operation more critical: if someone else deploys to the same Application, a wait command does not automatically know which deployment run you meant to track.

## 6. Do not equate operation completion with success

For example:

~~~shell
argocd app wait catalog-dev --operation --timeout 300
~~~

The intent of the flag is to wait until no operation is still in progress. The command is not a dedicated check that `status.operationState.phase` equals `Succeeded`. If there is no operation to wait for, the condition can also be satisfied immediately.

After waiting, inspect the operation:

~~~shell
argocd app get catalog-dev --show-operation -o yaml
~~~

Check at least:

- Is there an operationState corresponding to the deployment being tracked?
- Is `phase` `Succeeded`, `Failed`, or `Error`?
- Does the revision or set of revisions match expectations?
- Was the operation a dry-run?
- Do the timestamps, source, and resource messages match the submitted request?

Do not take a Succeeded operation from yesterday to validate today's request. If a pipeline fails to submit sync and still runs `wait --operation`, the “no active operation” condition can pass and produce a false conclusion.

Keep two checks separate: wait completed on observed conditions, and the target operation produced an acceptable result.

## 7. Understanding what timeout means

Timeout is the time limit for the CLI's wait step. It is not a deadline forcing Kubernetes to roll back or forcing Argo CD to cancel the operation.

For example:

~~~shell
argocd app wait catalog-dev --sync --health --operation --timeout 180
~~~

If 180 seconds elapse without meeting the conditions, the wait step fails. Deployments, operators, or hooks in the cluster may still be working afterward. Stopping the CLI or a CI system canceling a job also does not automatically restore the old configuration.

Choose a timeout based on real work components:

| Time component | Examples |
| --- | --- |
| Rendering and submitting actions | Large source, many resources, busy API server |
| Deployment dependencies | PreSync Jobs, earlier waves needing to meet conditions |
| Workload startup | Image pull, init containers, readiness |
| External controllers | Provisioning volumes, load balancers, certificates, or databases |
| Status reconciliation | Controller updating status for Argo CD to observe |

Set a finite timeout for pipelines, while setting the CI job timeout high enough to capture diagnostics after wait finishes. Do not use an infinite wait to mask a resource that never reaches health.

Certain connectivity, permission, or adverse state-transition errors can cause the command to exit before the timeout. Therefore, a non-zero exit code does not guarantee the full timeout elapsed; read the message.

## 8. Handling exit codes properly in PowerShell

For native commands in PowerShell, check `$LASTEXITCODE` immediately after the command. Do not rely solely on whether PowerShell halts the script.

Example:

~~~powershell
$application = 'catalog-dev'
$applicationNamespace = 'argocd'

argocd app wait $application --app-namespace $applicationNamespace --sync --health --operation --timeout 300
$waitExitCode = $LASTEXITCODE

if ($waitExitCode -ne 0) {
    argocd app get $application --app-namespace $applicationNamespace --show-operation -o yaml
    throw "Wait step failed. Original code: $waitExitCode"
}
~~~

The `$waitExitCode` variable preserves wait's outcome before the diagnostic command overwrites `$LASTEXITCODE`. A subsequent read of the Application succeeding must not turn the overall deployment job into a success.

Do not apply `app diff`'s exit-code interpretation to `app wait`. Diff represents “differences found” with its own exit code; wait should be read as whether wait conditions were met or an error occurred. Do not hardcode every error class to a single number when CLI and environments can differ.

If you need to propagate the exact code to a CI runner, use the script termination mechanism suited to that runner. In this lesson, `throw` fails the step and preserves the original code in the message for diagnosis.

## 9. Tying the wait step to the right revision

`app wait` does not mean “wait for the commit my pipeline just created”. If the Application is already Healthy and Synced at commit A before the pipeline submits commit B, a misordered wait step can complete based on A.

The workflow needs a clear relationship:

~~~text
Identify revision B
        |
        v
Submit deployment request for B and verify submission result
        |
        v
Wait for selected conditions
        |
        v
Read operation result and cross-check revision B
        |
        v
Run application tests as required
~~~

With Git, a full commit describes the source more concretely than a moving branch. However, parameter overrides and render configuration must also be read; a pinned commit does not eliminate external inputs. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/)

If `spec.source.targetRevision` still tracks main, a one-off sync overriding to B does not make the Application track B permanently. The next comparison may point to commit C just pushed to main. The wait command also does not lock main or freeze cluster state.

For workflows that must prove a single revision, manage desired state consistently at the Application's source of truth and avoid overlapping deployments. That is a process-design requirement, not something a wait flag solves.

## 10. Example script for a commit-pinned Git Application

The following example is for a test Application with a single Git source whose `targetRevision` is already declared as the intended commit at the Application's management source. Do not use this script as-is for Helm repository charts or multi-source Applications.

Preconditions before running:

- The Application and destination have been verified.
- No other pipeline or operator is deploying to that Application concurrently.
- The commit exists and its manifests/diff have been previewed.
- Configuration tracks this exact commit, not main.
- Sync options and hooks have been reviewed for a real deployment.

First part verifies configuration:

~~~powershell
$application = 'catalog-dev'
$applicationNamespace = 'argocd'
$expectedRevision = 'YOUR_FULL_GIT_COMMIT_SHA'

if ($expectedRevision -eq 'YOUR_FULL_GIT_COMMIT_SHA') {
    throw 'Please enter a full commit before running'
}

$beforeRaw = argocd app get $application --app-namespace $applicationNamespace -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read Application before deployment'
}
$before = ($beforeRaw -join [Environment]::NewLine) | ConvertFrom-Json

if ($null -eq $before.spec.source -or $before.spec.sources.Count -gt 0) {
    throw 'This example is only for an Application with a single Git source'
}
if (-not [string]::IsNullOrWhiteSpace($before.spec.source.chart)) {
    throw 'Do not use the Git commit example for a Helm repository source'
}
if ($before.spec.source.targetRevision -ne $expectedRevision) {
    throw 'Application is not yet tracking the expected commit'
}
if ($null -ne $before.operation) {
    throw 'Application already has another operation request'
}
~~~

This check does not edit the spec. If targetRevision is not right yet, update the Application definition via the environment's GitOps workflow and restart the preview. Do not silently patch it from the wait script just to make the check pass.

Next part submits the real sync, then waits:

~~~powershell
argocd app sync $application --app-namespace $applicationNamespace --revision $expectedRevision --async --prune=false --dry-run=false
$syncExitCode = $LASTEXITCODE

if ($syncExitCode -ne 0) {
    throw "Could not submit sync. Original code: $syncExitCode"
}

argocd app wait $application --app-namespace $applicationNamespace --sync --health --operation --timeout 300
$waitExitCode = $LASTEXITCODE

if ($waitExitCode -ne 0) {
    argocd app get $application --app-namespace $applicationNamespace --show-operation -o yaml
    throw "Wait conditions not met. Original code: $waitExitCode"
}
~~~

Final part verifies the result:

~~~powershell
$afterRaw = argocd app get $application --app-namespace $applicationNamespace -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read Application after wait'
}
$after = ($afterRaw -join [Environment]::NewLine) | ConvertFrom-Json
$operationState = $after.status.operationState

if ($null -eq $operationState -or $operationState.phase -ne 'Succeeded') {
    throw 'No matching Succeeded operation result found'
}
if ($operationState.operation.sync.dryRun -eq $true) {
    throw 'Result being read is a dry-run'
}
if ($operationState.syncResult.revision -ne $expectedRevision) {
    throw 'Operation revision does not match expected'
}
if ($after.spec.source.targetRevision -ne $expectedRevision) {
    throw 'Target revision has changed'
}
if ($after.status.sync.revision -ne $expectedRevision) {
    throw 'Current comparison revision does not match expected'
}
if ($after.status.sync.status -ne 'Synced' -or $after.status.health.status -ne 'Healthy') {
    throw 'Final state no longer satisfies conditions'
}

Write-Output "Observed Synced and Healthy at revision $expectedRevision"
~~~

This is an illustrative skeleton, not an atomic transaction. The Application can still change after the last read. If concurrent deployments or multiple operators are allowed, add coordination mechanisms along with linking evidence to your system's deployment run.

## 11. Waiting on specific resources

You can limit the resources observed using `--resource`:

~~~shell
argocd app wait catalog-dev --resource apps:Deployment:catalog-dev/catalog-api --sync --health --timeout 300
~~~

The syntax is `GROUP:KIND:NAME`; you can include the namespace in the name portion as shown. Resources in the core API group use an empty group:

~~~shell
argocd app wait catalog-dev --resource :Service:catalog-dev/catalog-api --sync --timeout 120
~~~

The wait command does not sync these resources. Selecting resources here defines the observation scope, unlike `argocd app sync --resource` which performs selective sync.

Before using the filter, cross-check against the real resource list:

~~~shell
argocd app resources catalog-dev --app-namespace argocd
~~~

A typo in a name, wrong namespace, or a resource not yet appearing in Application data can produce meaningless results. Do not use the success of an empty filter as proof that the required resource exists and is ready. If a CI step requires a specific resource, verify its identity and existence separately.

A narrow scope also narrows the conclusion. A healthy API Deployment does not prove workers or migration Jobs in the same Application have met their conditions.

## 12. Understanding health limits of selected resources

Not every kind has a health assessment representing full readiness progress. When a resource lacks an appropriate health status, waiting on health does not synthesize the missing assessment.

For example, waiting for a Service to exist is not equivalent to checking that an HTTP endpoint returns the right response. For custom resources, the operator must publish meaningful status and a health check must interpret that status.

Argo CD computes a resource's health based on that resource's own info. Child resource status does not recursively propagate into the parent's health; if needed, the controller must reflect it into the parent's status for assessment to read. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

When combining resource selection with `--operation`, understand that operation is Application-wide under current CLI behavior. A Deployment meeting its condition does not make another hook or operation of the Application disappear. The `--hydrated` flag, if used, must also be viewed against the Application's hydration state rather than assuming it applies only to the filtered resources. These cases are tested in the [CLI test suite](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/app_test.go).

In critical workflows, state explicitly whether you are waiting for “Application Healthy” or “Deployment catalog-api Healthy”. The two descriptions have different scopes.

## 13. Waiting on multiple Applications and selecting by label

You can specify multiple Applications:

~~~shell
argocd app wait catalog-api-dev catalog-worker-dev --sync --health --operation --timeout 300
~~~

Or use a label on Applications:

~~~shell
argocd app wait -l 'release-group=catalog-dev' --sync --health --operation --timeout 300
~~~

The label selector in the example selects Applications, not Pods with the same label. To restrict resources within an Application, use the resource filter instead.

Before waiting by selector, inspect the selected Application set:

~~~shell
argocd app list -l 'release-group=catalog-dev'
~~~

Verify the count and exact names. An empty set caused by a mistyped label must not be treated as the whole group having finished deploying. For a release with known members, keep the expected list and cross-check completely rather than trusting a runtime selector alone.

Also do not treat wait as a continuous watcher discovering Applications created in the future. If an ApplicationSet is generating new Applications, there must be a step confirming the target set of objects to monitor has been created.

With multiple Applications, total command duration can exceed the timeout you envisioned for a single object, depending on how the CLI handles them by version. Add an overall job timeout and record which targets have not reached conditions. When workflows require dependency ordering, model each wait step explicitly; a list of names does not substitute for an application's dependency graph.

## 14. Waiting for Suspended, Degraded, or other conditions

In a controlled test, you may need to wait for a status other than Healthy:

~~~shell
argocd app wait catalog-dev --suspended --timeout 120
argocd app wait catalog-dev --degraded --timeout 180
~~~

The first example fits when testing a pause operation represented by health assessment as Suspended. The second can serve failure-detection tests; if the command hits the Degraded condition, that is success for the failure-observation step, not success for an application release.

Do not put `--degraded` into normal deployment checks just to make the command stop waiting. Also do not combine multiple different health states without defining the acceptable state set and how your CLI version combines them.

Versions may provide `--delete` to wait for Application deletion or `--hydrated` for source hydration workflows. They have dedicated purposes:

- Waiting for delete does not itself send a request to delete the Application.
- Hydrated does not mean workloads are synced and Healthy.
- Do not add hydrated to every pipeline if the Application does not use that workflow.

Choose flags based on the state to verify, not “the more flags the better”.

## 15. Diagnosing when wait does not succeed

When wait fails, first record the chosen conditions, timeout, Application, expected revision, and final message. Then read actual state:

~~~shell
argocd app get catalog-dev --app-namespace argocd --refresh --show-operation -o yaml
argocd app resources catalog-dev --app-namespace argocd
~~~

Categorize the cause:

| Symptom | Where to read next |
| --- | --- |
| Prolonged OutOfSync | Diff, tracked revision, resources needing prune, drift |
| Synced but Progressing | Health message, controller status, readiness, waiting hooks or waves |
| Degraded | Specific resource, conditions, and workload/controller logs |
| Operation Running too long | Hook Job, previous step in wave, retry, operation message |
| Operation Failed/Error | Resource results, API errors, permissions, manifests, and render source |
| Wait returns immediately | Conditions already met, only one flag passed, wrong filter, or no operation |
| Cannot read/watch Application | Context, Application namespace, auth, RBAC, server connectivity |

For a Deployment, you can additionally check:

~~~shell
kubectl -n catalog-dev get deployment catalog-api -o yaml
kubectl -n catalog-dev describe deployment catalog-api
kubectl -n catalog-dev get pods
~~~

Only use kubectl after confirming kube-context points to the right destination cluster. Argo CD context and kube-context are two different configurations.

A Deployment exposes conditions and progress details; ReplicaSet creation errors, lack of scheduling capacity, image pull issues, or readiness failures can stall rollouts. Find the cause in controller status instead of repeatedly increasing timeouts. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

If Pod or Job logs are needed, identify the exact blocking resource and read its logs. Do not look only at aggregate health while ignoring specific resource messages.

## 16. Conclusions to avoid

The following inferences often cause pipelines to report inaccurate results:

| Inference | Appropriate interpretation |
| --- | --- |
| Wait succeeded so the new commit must be deployed | Cross-check the deployment's operation, revision, and source |
| Synced means users can reach the app | Still must check health and test application paths |
| `--operation` means operation Succeeded | Check phase and whether it is the right operation being tracked |
| Timeout stops the operation | Re-read status; CLI stopping its wait does not cancel cluster work |
| Selecting one resource means whole Application is healthy | State conclusions only within the scope actually observed |
| All extra flags still preserve original defaults | Specify all conditions you want to wait on explicitly |
| Multiple Applications with no error means all members are ready | Cross-check against the expected Application set |
| Dry-run Succeeded means workload changed | Verify dry-run attribute and actual deployment |

Wait is a synchronization point in an observation workflow. It does not automatically roll back, fix manifests, run missing migrations, or test business transactions. If a recovery action is needed, determine the current state and the chosen action in a separate step.

A Healthy result is also only as valuable as the health signals defined. After the wait step, a smoke test can verify HTTP responses, database connectivity, or business flows that resource health checks do not test.

## 17. Practice exercise with verifiable outcomes

Use a test Application with a workload that has clear readiness. If no suitable environment is available yet, plan the observation steps and analyze sample output; there is no need to cause a fault on a live serving system just to learn the wait command.

Run three passes:

**Pass A: distinguish sync and health.** Deploy a valid change with an observable startup time. Wait for sync and wait for health in separate steps, recording completion timestamps. Two distinct timestamps are not always guaranteed; with fast workloads, both conditions may be met almost simultaneously.

**Pass B: timeout limit.** With a known-cause Progressing state in the test environment, run wait with a timeout shorter than expected completion. Record the exit code, status after timeout, and whether the workload or operation is still running.

**Pass C: revision verification.** Submit a sync to a selected commit, wait for conditions, then read operationState and revision. Compare against current sync status to see that operation outcome and state comparison are two pieces of evidence that must be read in their proper context.

Completed deliverables include:

- A wait command with explicit Application, namespace, and conditions.
- A justified timeout choice.
- A script checking exit codes immediately after sync and wait.
- Evidence of an operation at the right revision, appropriate phase, and not a dry-run.
- A diagnostic record when conditions are not met.
- Smoke test results if release goals require confirming application serving.

You have used `argocd app wait` properly when you can explain exactly what was waited on, what caused it to finish, and what evidence still needs to be read before declaring the deployment successful.