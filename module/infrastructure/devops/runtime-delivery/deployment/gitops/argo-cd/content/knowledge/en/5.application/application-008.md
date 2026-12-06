# Reading status, conditions, and operationState in Operations

When an Application has an issue, the information to check is not just `Synced` or `Healthy`. `status` holds observed results, `conditions` describes active error/warning conditions being recorded, and `operationState` shows how a sync operation is progressing or completed.

Reading these sections together distinguishes source fetch errors, configuration differences, apply errors, pending work, and runtime failures. Each section answers a distinct question; never use a single status badge to represent an entire service.

This lesson belongs to the **Application** chapter. After this lesson, you will be able to:

- Read the Application `status` structure by purpose.
- Distinguish comparison status, health, and operation outcomes.
- Use `conditions` to choose the right investigation branch.
- Cross-check revisions and timestamps to avoid misreading a stale operation.
- Capture a snapshot via CLI/JSON and drill down to the failing resource.
- Define operational completion criteria without manually patching `status`.

## 1. Four Questions to Answer First

| Question | Data to inspect first |
|---|---|
| Does the cluster match desired inputs? | `status.sync` |
| How are the resources performing? | `status.health` and resource data |
| Are there active errors or warnings? | `status.conditions` |
| How did the sync operation proceed? | `status.operationState` |

Always read alongside identifying context:

- Argo CD instance.
- Application name and namespace.
- Project.
- Repository/path or sources.
- Workload cluster and namespace.
- Expected revision of the release.

Without this context, you can easily spend deep effort investigating the wrong Application or an unrelated sync run.

### Conceptual Map

~~~mermaid
flowchart TD
    Source["Effective source and parameters"]
    Live["Kubernetes live state"]
    Compare["Comparison"]
    Sync["status.sync"]
    Health["status.health and resource health"]
    Conditions["status.conditions"]
    Operation["Operation execution"]
    OpState["status.operationState"]
    Source --> Compare
    Live --> Compare
    Compare --> Sync
    Live --> Health
    Compare -->|"related errors or warnings"| Conditions
    Operation --> OpState
    Operation -->|"resource outcomes"| Live
    Operation -->|"related conditions"| Conditions
~~~

The diagram shows how these sections reflect different aspects of a changing system. They are not redundant copies of one single state.

## 2. Key `status` Structure to Know

Common groups:

| Field | Purpose |
|---|---|
| `sync` | Comparison outcome along with related source/revision |
| `health` | Overall health assessment |
| `resources` | Information about resources managed by the Application |
| `conditions` | Currently observed conditions, typically errors/warnings |
| `operationState` | State of the active or most recently recorded operation |
| `reconciledAt` | Timestamp related to source reconciliation |
| `history` | Sync history retained per configuration |
| `summary` | Summary metadata supporting display |

Exact fields and storage details may vary by version. When writing integrations, check the schema/API definition of your exact version rather than treating abbreviated examples as a full contract. [Application API Types](https://raw.githubusercontent.com/argoproj/argo-cd/master/pkg/apis/application/v1alpha1/types.go)

### `status` Is Not Where Desired Intent Lives

`spec` expresses Application configuration, while `status` is updated by the system. Never edit `status` to turn a dashboard green or "clear an error" without fixing the underlying cause.

A value patched into `status` can be overwritten by the controller while making operational evidence harder to interpret. Lasting changes must go into the authoritative source or configuration.

## 3. Reading `status.sync`

Abbreviated example:

~~~yaml
status:
  sync:
    status: OutOfSync
    revision: "<resolved-config-commit>"
    comparedTo:
      destination:
        server: https://kubernetes.default.svc
        namespace: orders-dev
      source:
        repoURL: https://git.example.com/platform/orders-runtime.git
        targetRevision: main
        path: apps/orders/overlays/dev
~~~

Data and URLs are illustrative only.

### Primary Comparison Results

| Value | Operational meaning |
|---|---|
| `Synced` | Desired and live match under the active comparison rules |
| `OutOfSync` | Relevant discrepancies exist and need inspection |
| `Unknown` | Reliable comparison result has not been determined |

`Unknown` must not be treated as "no differences." Read `conditions` and source/observation errors first.

### Which Revision Is It?

- `spec.source.targetRevision` may be a branch name like `main`.
- `status.sync.revision` refers to the commit/revision used in that comparison.
- For multiple sources, inspect the corresponding revisions list and map back to each source.

Branches can advance after a snapshot is taken. Therefore, record your task's expected commit and verify the resolved value rather than just comparing branch names.

### `Synced` Does Not Mean the New Rollout Succeeded

An Application can be `Synced` while resources are `Progressing` or `Degraded`. The live spec received the configuration, yet the workload has not met readiness conditions.

In addition, fields ignored during diffing may leave sync status unchanged. When confirming which artifact is actually running, inspect the Deployment/Pods and active diffing rules.

## 4. Reading `status.health`

Health answers what condition the resources are in under the configured assessment logic.

| Common value | How to begin investigating |
|---|---|
| `Healthy` | Verify revision and service criteria outside manifests |
| `Progressing` | Inspect resources/conditions still pending |
| `Degraded` | Look for resource health messages, events, and runtime errors |
| `Missing` | Expected resource has not been observed |
| `Suspended` | Check for an intentional paused state |
| `Unknown` | Check data or corresponding health assessment logic |

Argo CD includes built-in health checks for many standard resource types and customization mechanisms for others. Health of custom resources depends on supplied assessment rules; do not assume all CRDs share identical semantics. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

### Read the Message Too

A `Progressing` status can relate to:

- A Deployment lacking enough updated/ready replicas.
- A Job still running.
- A PVC not yet bound.
- A LoadBalancer/Ingress awaiting required details.
- A custom resource mid-step in an operator workflow.

Same badge, different root causes and fixes.

### Do Not Assume Health Always Sits in the Same Place

Depending on version and storage settings, per-resource health details may be read inline in `status` or via the resource tree. A health field missing from one JSON path does not automatically mean the resource is `Healthy`.

Use your version's CLI/UI tree or appropriate API to inspect detailed resource data.

## 5. `conditions`: Pointers to Causes

Excerpt:

~~~yaml
status:
  conditions:
    - type: ComparisonError
      message: "<source-fetch-or-manifest-generation-error>"
      lastTransitionTime: "2026-11-30T03:00:00Z"
~~~

This is simulated data for reading structure, not output from a live inspected cluster.

Fields to read:

- **type:** condition category.
- **message:** context-specific details.
- **lastTransitionTime:** timestamp when present.

Do not assume Application conditions always follow the `Ready=True/False` structure of other Kubernetes resources. Follow the Application schema.

### Common Condition Types

| Type | Where to look first |
|---|---|
| `InvalidSpecError` | Source/spec/project/destination and configuration validity |
| `ComparisonError` | Source fetching, rendering, and comparison capability |
| `SyncError` | Errors related to auto-sync and corresponding operations |
| `SharedResourceWarning` | Resources referenced by multiple Applications |
| `RepeatedResourceWarning` | Source containing resources with duplicate identities |
| `OrphanedResourceWarning` | Orphaned resources within the watched scope |
| `ExcludedResourceWarning` | Resources excluded by configuration |
| `DeletionError` | Errors during deletion of the Application or related resources |

The type guides investigation rather than serving as the root cause itself. For instance, `ComparisonError` may stem from DNS, credentials, path, chart syntax, or an unreadable dependency.

### Read Messages in Four Parts

1. Which action failed.
2. Which source or resource is involved.
3. Which layer returned the error.
4. Which specific condition needs fixing.

For example, a message stating the destination is not allowed by the project points to checking policy—not increasing retries or restarting application Pods.

### Conditions Are Not a Full Event Log

These represent currently retained conditions, not an archive of every historical error. A resolved error may disappear in the next snapshot.

When investigating, capture evidence before it changes; combine with events, logs, and appropriate audit/logging systems. Empty `conditions` does not prove the service has never errored or meets all requirements.

## 6. `operationState`: Reading Active or Past Operations

Abbreviated excerpt:

~~~yaml
status:
  operationState:
    phase: Running
    message: "<work-currently-running-or-waiting>"
    startedAt: "2026-11-30T03:02:00Z"
    retryCount: 1
    operation:
      initiatedBy:
        username: operator
      sync:
        revision: "<requested-revision>"
    syncResult:
      revision: "<revision-being-executed>"
      resources:
        - group: apps
          version: v1
          kind: Deployment
          namespace: orders-dev
          name: orders
          status: Synced
          message: deployment.apps/orders configured
~~~

This is a simulated example; real output may include other fields, and not all fields appear at every stage.

### Main Phases

| Phase | Interpretation |
|---|---|
| `Running` | Operation is in progress or waiting on a condition |
| `Terminating` | Operation is terminating as requested |
| `Succeeded` | Operation completed successfully under operation mechanics |
| `Failed` | Operation ended without meeting requirements |
| `Error` | Operation processing error requiring detailed inspection |

Phase values are defined separately from sync and health codes. Do not treat health `Degraded` as if it were an operation phase. [Sync Operation Types](https://raw.githubusercontent.com/argoproj/argo-cd/master/gitops-engine/pkg/sync/common/types.go)

### `Running` Does Not Always Mean Stuck

Check:

- When did the operation start?
- What is the message waiting on?
- Which hook or sync wave is currently processing?
- Are resources not yet ready?
- Is retry/backoff active?
- Are timestamps and resource results progressing?

Taking longer than usual is a reason to investigate, not automatic proof that you should terminate or force sync.

### `Failed` and `Error` Alone Do Not Identify the Failing Layer

Both require reading the message, `syncResult`, and contextual logs. Avoid rigid rules like "`Failed` is always user error, `Error` is always infrastructure."

An operation may have successfully applied part of the resources before failing. Inspect live state before deciding the next step.

## 7. Distinguish Operation Request from `operationState`

An Application object can carry a top-level `operation` request field. Inside `status.operationState.operation` is the information about the operation recorded by the controller in status.

Do not treat the two locations as a single field:

| Location | Question |
|---|---|
| `operation` | Is there a requested operation currently submitted/pending? |
| `status.operationState` | Which operation is the controller currently processing or did it most recently process, and with what result? |
| `status.history` | Which history entries are retained under current settings? |

During transitions, a new request may appear while status still reflects the previous operation. Cross-check revision and timestamps.

### Missing `operationState` Can Be Normal

A newly created Application without a recorded operation is not necessarily broken. With manual sync, the system may have compared states while no one has requested an apply yet.

Disallowing policies or invalid source conditions should also be inspected before concluding the controller is down.

## 8. Reading Per-Resource Results in an Operation

In `operationState.syncResult.resources`, note:

- Group, kind, namespace, name.
- Status and message.
- Sync phase if present.
- Hook type and hook phase if present.
- Which resources were processed before the failure point.

Common resource result codes:

| Result | What to understand |
|---|---|
| `Synced` | Resource was processed per the reported sync outcome |
| `SyncFailed` | Error syncing the resource; read message |
| `Pruned` | Resource was deleted during the operation |
| `PruneSkipped` | Pruning was skipped; read reason |

For hooks, `hookPhase` and `hookType` carry specific semantics. Do not assume an empty status on a hook means "no error" or "unknown to the system."

### Example: Apply Rejected

~~~yaml
syncResult:
  resources:
    - group: apps
      kind: Deployment
      namespace: orders-dev
      name: orders
      status: SyncFailed
      message: "<Kubernetes-Forbidden-or-admission-error>"
~~~

The investigation path is the executing identity's permissions or Kubernetes policies based on the actual error content. A caller having Argo CD sync permission does not solve cluster API permissions.

### Example: Hook Still Running

A `PreSync` or `PostSync` Job can keep an operation unfinished. Inspect the hook's phase and check the corresponding Job/Pod, rather than looking only at the running Deployment.

Phases and waves determine application conditions and ordering; file order in Git does not replace this mechanism. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

## 9. `status.resources` and `syncResult.resources` Differ

| Data | Meaning |
|---|---|
| `status.resources` | Current reflected state of managed resources |
| `operationState.syncResult.resources` | Per-resource results from the associated operation |
| Resource tree | Parent/child resource relationships and data for observability |
| Live object in Kubernetes | Actual object and status on the cluster at read time |

A successful resource result from yesterday's operation does not prove current Pods are healthy.

Conversely, live resources may have been fixed or recovered after a failed operation. Past operation results should still be read as historical records of that specific operation.

### Child Resources and Health

ReplicaSets/Pods are typically created by Kubernetes from Deployments rather than each having its own Git manifest. To debug container errors, drill down from the managed resource through the tree or query Kubernetes directly with appropriate permissions.

Depending on project policies, tracking, and filters, the tree may not show everything a user expects. Not seeing a node is insufficient to conclude the object was deleted.

## 10. Reading Revision and Timestamps Together

An operational run has at least these milestones:

~~~text
T0: Configuration commit accepted
T1: Argo CD compares against new revision
T2: Operation starts
T3: Resources are processed
T4: Operation finishes or errors
T5: Health and service outcome observed
~~~

Not every flow exhibits these milestones strictly in sequence. Some updates overlap, and the source may advance further.

### Fields to Cross-Check

| Field | What to use it for |
|---|---|
| Expected revision for the task | Release baseline reference |
| `status.sync.revision/revisions` | Source that was compared |
| `operationState.operation.sync` | Requested revision/parameters |
| `operationState.syncResult` | Recorded operation revision |
| `startedAt/finishedAt` | Operation time window |
| `conditions[].lastTransitionTime` if present | Condition transition time |
| `reconciledAt` if present | Reconciliation timestamp |

A Kubernetes `resourceVersion` is neither a timestamp nor a Git SHA.

### Do Not Treat One Timestamp as an Absolute Heartbeat

Time fields have API- and version-specific semantics. For instance, a reconciliation timestamp does not prove every health check, user request, or external dependency was just tested.

When suspecting stale data, check whether the controller is active, whether observation errors exist, and how an appropriate refresh alters the data.

## 11. Capturing Snapshots via CLI and PowerShell

First inspect current state:

~~~powershell
argocd app get orders-dev --show-operation
argocd app get orders-dev -o json
~~~

The CLI supports displaying operation details alongside JSON/YAML output for deep inspection. `--refresh` and `--hard-refresh` differ in scope; you do not always need a hard refresh for routine inspection. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

### One Snapshot for Multiple Fields

~~~powershell
$applicationJson = argocd app get orders-dev -o json | Out-String

if ($LASTEXITCODE -ne 0) {
    throw 'Failed to fetch Application; read the CLI error before analyzing.'
}

$application = $applicationJson | ConvertFrom-Json

[pscustomobject]@{
    Name = $application.metadata.name
    AppNamespace = $application.metadata.namespace
    Project = $application.spec.project
    Sync = $application.status.sync.status
    ComparedRevision = $application.status.sync.revision
    Health = $application.status.health.status
    ReconciledAt = $application.status.reconciledAt
    OperationPhase = $application.status.operationState.phase
    OperationStarted = $application.status.operationState.startedAt
    OperationFinished = $application.status.operationState.finishedAt
    OperationRevision = $application.status.operationState.syncResult.revision
    OperationMessage = $application.status.operationState.message
}
~~~

This example focuses on a single-source Application. For multiple sources, include the revisions list and corresponding source details.

Some fields may be empty before the first operation or due to version data models. Never treat missing values as proof of success.

### Conditions

~~~powershell
$application.status.conditions |
    Select-Object type, message, lastTransitionTime
~~~

### Operation Resource Results

~~~powershell
$application.status.operationState.syncResult.resources |
    Select-Object group, kind, namespace, name, status, message, syncPhase, hookType, hookPhase
~~~

### Currently Managed Resources

~~~powershell
$application.status.resources |
    Select-Object group, kind, namespace, name, status, requiresPruning
~~~

Application data or messages can expose infrastructure details, source names, and parameters. Share only fields permitted by the environment's security posture, never credentials or full Secret outputs.

## 12. Operational Scenario Matrix

| Sync | Health | Operation | Initial assessment |
|---|---|---|---|
| `OutOfSync` | `Healthy` | No new operation | Workload may still be serving, new config or drift not yet applied |
| `Synced` | `Progressing` | `Running` | May be waiting on rollout/hook or next condition |
| `Synced` | `Degraded` | Check message and time | Spec may match while workload hits runtime error |
| `Unknown` | `Unknown` or stale data | May not have run | Read `conditions` about source/comparison |
| `OutOfSync` | Any | `Failed`/`Error` | Identify partially applied resources and operation cause |
| `Synced` | `Healthy` | Old `Failed` | May have recovered after failure; verify revision and timeline |
| `OutOfSync` | `Healthy` | Previous `Succeeded` | New change or drift occurred after the last success |
| `Synced` | `Healthy` | `Succeeded` | Still verify exact revision and service criteria to close out |

This matrix is not an exhaustive rigid rulebook for every possible combination. It helps pick the next question instead of collapsing distinct states into a binary "green/red" signal.

## 13. Investigation Workflow from Overview to Root Cause

### Step 1: Lock Down Object and Task

Record instance, Application namespace, source/destination, and expected revision. Ask whether you are investigating a new release or an incident on an already-running workload.

### Step 2: Read Conditions Blocking Comparison

If `Unknown` or `ComparisonError` is present, prioritize source, rendering, and observability. Without reliable desired manifests, retrying sync may just repeat the error.

### Step 3: Read the Relevant Operation

Cross-check revision and timestamps. If `Running`, find what it is waiting on. If `Failed`/`Error`, locate the first resource/hook with a helpful message.

Do not draw conclusions from one summary line if detailed per-resource results exist.

### Step 4: Drill Down to Resources and Kubernetes

~~~powershell
argocd app resources orders-dev --output tree=detailed

kubectl --namespace orders-dev get deployment,replicaset,pod
kubectl --namespace orders-dev get events --sort-by=.metadata.creationTimestamp
kubectl --namespace orders-dev describe deployment orders
~~~

`kubectl` commands require the destination kubecontext. If the failure is in a Pod, inspect Pods/events/logs you are authorized to view for the exact container version.

### Step 5: Fix the Right Source and Layer

- Manifest error: fix the active Git/values/overlay input.
- Permission error: fix policy or credentials for the right principal.
- Connectivity error: address network/CA/proxy/credentials accordingly.
- Runtime error: application team resolves configuration, artifact, or dependencies.
- Ownership conflict: redesign where the field or resource is managed.

### Step 6: Verify the New Outcome

After changes, re-read revision, conditions, operation, and health. Do not check only that the old error message vanished.

When using refresh, remember auto-sync may execute per policy once a new evaluation detects differences.

## 14. Waiting on Conditions in Automation

Example:

~~~powershell
argocd app wait orders-dev --sync --health --timeout 180
~~~

The CLI supports waiting for sync, health, operation, and other conditions with a timeout. Pick conditions matching your goal and handle the command's exit code. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

### Not Sufficient If the Branch Is Moving

A job may see the Application `Healthy` at a different revision than the one the job intended to verify.

Automation needs to:

1. Know the expected revision or set of revisions.
2. Verify the matching comparison/operation result.
3. Wait for resource conditions.
4. Run required service verification checks.
5. Report clear reasons if not reached within the deadline.

### Timeout Is Not Itself the Root Cause

If it times out, capture a snapshot and report what was pending. Do not simply raise the timeout or retry indefinitely if a Pod is stuck in `CrashLoopBackOff` or a permission is persistently denied.

## 15. Misreadings to Avoid

| Misreading | Problem |
|---|---|
| Checking only `Synced` | Ignores health, revision, and functional errors |
| Checking only `Healthy` | Can miss new configuration not yet applied |
| Assuming `operationState` is the request just sent | May be reading an older operation result |
| Treating `conditions` as a full log | Conditions can be updated or cleared |
| Mapping every `Error` to an internal Argo CD bug | Check the exact message and failure point |
| Treating missing `operationState` as broken | May simply have no initial operation yet |
| Seeing one resource `Synced` and assuming all succeeded | Operations can partially succeed before failing |
| Using an unclear timestamp to declare the controller dead | Requires broader evidence and knowing field semantics |
| Patching `status` to clear warnings | Hides evidence without fixing the root cause |
| Running `Force`/`Replace` before reading the error | Can alter resource scope and lifecycle |

## 16. Practice: Reading a Snapshot

Use a dev Application or provided simulated data. There is no need to cause an outage on a real system.

1. Record source–destination and expected revision.
2. Capture a JSON snapshot.
3. Explain sync, health, and operation in three separate sentences.
4. Read every condition present in the snapshot.
5. Determine whether the operation is running or a completed outcome.
6. Identify the first resource/hook to investigate.
7. Draw a timeline from actual available timestamps.
8. Pick the next read command and explain its purpose.
9. State the criteria required to consider the issue resolved.

Result template:

~~~text
Application and instance:
Source/destination:
Expected revision:
Compared revision:
Operation revision:

Sync:
Health:
Conditions to address:
Operation phase and time window:
Related resource/hook:
Evidence-backed assessment:
Unknowns:
Next read step:
Completion verification criteria:
~~~

This exercise is complete when you can state clearly whether the system has a configuration mismatch, is waiting on an operation, failed at a specific layer, or meets required service criteria—while pointing to the exact data backing that conclusion.
