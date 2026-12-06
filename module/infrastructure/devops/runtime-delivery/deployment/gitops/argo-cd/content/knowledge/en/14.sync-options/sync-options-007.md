# Using `ApplyOutOfSyncOnly` and Distinguishing It from Selective Sync

`ApplyOutOfSyncOnly` helps reduce unnecessary apply calls by relying on diff results to skip regular resources that already match desired state. Selective sync by resource list, by contrast, limits the scope of an operation according to the operator's selection.

Both approaches can result in fewer resources being processed, yet their meanings for hooks, deployment history, and Application completeness differ. Understanding this difference helps optimize syncs while still reading deployment outcomes accurately.

This lesson belongs to the **Sync Options** chapter of the **DEVOPS_ARGO_CD** module, focusing on configuration, scope, and verifying behavior in a GitOps workflow.

## 1. Distinguishing Diff-Based Filtering from Scope Selection

Suppose an Application has three resources:

```text
ConfigMap A: Synced
ConfigMap B: OutOfSync
ConfigMap C: OutOfSync
```

The following two requests answer two different questions:

| Approach | Question Answered | Intent |
|---|---|---|
| `ApplyOutOfSyncOnly` in an Application-wide operation | Which resources need applying based on diff? | Sync the Application, skipping applies for already-matching resources |
| Selecting only B to sync | Which resources do I want this operation to touch? | Execute only on the selected scope |

With the first approach, both B and C are within consideration scope. With the second, C can remain out of sync even though the operation for B finishes successfully.

### Names Alone Are Not Enough to Identify Semantics

Some descriptions may use the word "selective" loosely to mean filtering resources. In operations, be explicit:

```text
Application-wide operation with ApplyOutOfSyncOnly=true

or

Operation selecting a subset of resources via UI/CLI
```

Writing it this way avoids assuming identical behavior just because both features involve selection.

## 2. Configuring `ApplyOutOfSyncOnly` on an Application

Relevant configuration snippet:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ApplyOutOfSyncOnly=true
```

This option is useful when an Application contains many objects but each change affects only a small subset. Current documentation clearly distinguishes it from selective sync by resource: hooks are still evaluated to run and the operation still follows normal history recording. [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only).

It can be configured via CLI:

```bash
argocd app set catalog-staging --sync-option ApplyOutOfSyncOnly=true
```

If the Application is managed by Git, an `ApplicationSet`, or a parent layer, edit the authoritative source so the setting persists. A live change may be reverted by the upstream source.

### Option on a Single Sync Request

The CLI also has a flag for a sync request:

```bash
argocd app sync catalog-staging --apply-out-of-sync-only
```

This is a request to apply only out-of-sync resources; it does not select a single resource name on its own. Check the options supported by the CLI/server version in use. [`argocd app sync`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

### Do Not Confuse with Enabling Automated Sync

`syncOptions` changes how an operation processes resources. `automated` controls whether the controller proactively triggers operations. An Application using manual sync can still use `ApplyOutOfSyncOnly`.

## 3. How Is Selective Sync by Resource List Requested?

Example CLI selecting a single Deployment:

```bash
argocd app sync catalog-staging --resource apps:Deployment:catalog
```

When distinguishing same-named resources across different namespaces, use the namespace identifier matching the command syntax:

```bash
argocd app sync catalog-staging --resource apps:Deployment:catalog-staging/catalog
```

In the UI, an operator can check a subset of resources when preparing a sync. What must be recorded is the exact list requested, not just the Application name.

Selective sync by resource scope has documented limitations: it does not run hooks and does not record that action into deployment history for rolling back from a corresponding entry. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

### Selecting One Resource Is a Deployment Decision

If you select only a Deployment while leaving out a ConfigMap or Service that must change with the same release, the operation can create a transitional state that violates release goals.

Before choosing a subset, you must know whether the selected resource can be updated independently. That is a scope responsibility of the operation, not an automatic benefit gained from making fewer API calls.

## 4. Comparing Hooks, History, and Post-Operation State

The table below assumes an Application-wide operation using standard strategy, without other options actively suppressing hooks:

| Criterion | Whole Application with `ApplyOutOfSyncOnly` | Selective Sync by Resource |
|---|---|---|
| Source deciding resources to apply | Diff results plus sync logic | User-selected scope, combined with other conditions |
| Already-matching resources | Can be skipped at the apply step | Only considered if inside selected scope |
| Sync hooks | Still evaluated per hook mechanism | Do not run per selective sync semantics |
| Deployment history | Handled via full sync history mechanism | Subset action is not recorded as a full deployment |
| Other out-of-sync resources | Still within Application scope | Can remain out of sync after the action |
| Concluding success | Must read operation and subsequent state | Only proves the selected scope was executed |

In the current controller, diff-based filtering and the operation's resource list are handled through separate branches. History recording conditions also examine operation scope, outcome, and dry-run. [Sync operation implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync.go).

Do not promise every command invocation creates a new history entry preserved forever. Operation outcome, history retention limits, and actual configuration still matter.

### Other Options Can Still Change Behavior

If you change strategy, select resources, use dry-run, or alter how hooks run, read the entire operation. Do not take a single `ApplyOutOfSyncOnly` line as certainty about which hooks ran.

## 5. Filtering Relies on Diff, Not Just UI Colors

You can use this conceptual model:

```text
Application scope / selected resource scope
        ↓
Render output and resource comparison
        ↓
Apply filter by change status when option is enabled
        ↓
Remaining sync steps per hooks, phases, waves, and options
```

In the current sync engine, regular resources that have both desired and live states and are determined to have no changes can be omitted from tasks needing apply. Hooks, resources missing live state, or tasks with special traits are not treated identically to a normal matching resource. [Diff-based resource filter](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

This is why the option should not be described as "take only the yellow lines on screen and skip everything else." Operations involve additional coordination and special resources.

### Do Not Turn `Synced` into `Healthy`

`Synced` describes a comparison result. A Deployment whose configuration matches can still hit runtime errors or fail to serve traffic.

`ApplyOutOfSyncOnly` targets apply demand based on configuration differences. It is not a policy for restarting every unhealthy workload, nor does it fix out-of-cluster dependencies by automatically reapplying matching resources.

## 6. Hooks Still Need Design and Observation

Suppose an Application has a `PostSync` Job verifying a deployment criterion. When running an Application-wide operation with `ApplyOutOfSyncOnly`, regular resources needing no apply do not automatically disable the hook.

Things to determine:

| Question | Why Know It? |
|---|---|
| Which phase does the hook belong to? | Identifies the milestone when it executes |
| Can the hook run multiple times? | A new sync may process the hook again |
| How long does the delete policy retain logs? | The Job may be cleaned up upon success |
| What criterion is the hook checking? | A succeeded Job needs concrete meaning |
| Does the operation select a subset? | Subsets have different hook semantics |

Phases and waves coordinate deployment steps per configuration. Read them alongside the operation instead of merely counting applied resources. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### A Small Set of Changes Can Still Involve Significant Hook Work

If `PreSync` runs migrations or `PostSync` runs long test suites, reducing regular resource applies may not reduce total duration by much. Measure which work actually takes time.

Hooks must have deadlines, completion criteria, and proper evidence collection. Optimizing API writes does not replace managing those tasks.

## 7. `ApplyOutOfSyncOnly` Does Not Automatically Disable Pruning

Deleting resources no longer in desired state is a separate decision from skipping applies for matching resources. When an operation allows pruning, you must still evaluate the set of resources eligible for deletion.

Example:

```text
ConfigMap A: desired/live match → apply can be skipped
ConfigMap B: desired/live differ → update processing needed
ConfigMap C: live exists, desired gone → evaluate prune
```

Do not interpret the name `ApplyOutOfSyncOnly` as "update only, never delete." Check `prune`, per-resource protection options, confirmation, propagation, and operation scope separately.

A preview run after revision review might use:

```bash
argocd app sync catalog-staging --apply-out-of-sync-only --prune --dry-run
```

This is an illustrative command to preview an operation permitting prune. Before executing for real, understand both updates and deletions for that exact Application/environment.

### When Combined with Resource Selection

If you both select a subset and enable diff-based filtering, do not expect the option to expand scope back to the whole Application. Resource selection intent and apply conditions must be read together.

Everything outside the selected scope can remain `OutOfSync`. After the action, always re-read the overall Application status.

## 8. The Option Increases the Importance of Accurate Diff Configuration

When the system relies on diff results to decide applies, rules that ignore differences influence which resources are deemed needing updates.

For example, an overly broad ignore rule on an important field can make a resource appear matching under comparison rules, even when operators expect it to be corrected.

When investigating "resource was not applied," inspect:

- Final desired manifest, including values and overrides.
- Application `ignoreDifferences` paths.
- System-level normalization or exclusion configurations.
- Live values and diff results at operation time.
- Options such as `RespectIgnoreDifferences` when analyzing submitted contents.

Argo CD supports diff customization by field and manager; rules should have specific scope and clear justification. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### An `OutOfSync` Resource May Still Contain Ignored Fields

If a resource needs applying due to another field, you must still evaluate which fields are actually sent during sync. Enabling `ApplyOutOfSyncOnly` alone does not express the entire field management boundary.

Resource-level filtering and field-level policy are two layers that must work together, especially when HPA or operators also write to the object.

## 9. Performance Gains Must Be Measured at the Right Layer

This option helps most when many objects already match yet normal operations still apply them. However, the system still needs source data and comparison to recognize which objects match.

Do not assume it eliminates all costs of Helm/Kustomize rendering, repository reading, cluster watching, or health assessment.

| Work Item | Measurement Question |
|---|---|
| Rendering and source fetching | Is this currently the slowest part? |
| Diff/comparison | How do rules and resource counts affect it? |
| Apply API writes | Do write calls drop when few resources change? |
| Hooks | Do they account for most of the operation time? |
| Rollout/health | How long do resources that genuinely changed take to become ready? |
| Operation state persistence | How do result sets and status data change? |

Compare operations with equivalent workloads and conditions. Record total resource count, resources actually changed, revision, options, and cluster state.

### Do Not Use `resourceVersion` as Sole Proof

An unchanged `resourceVersion` does not automatically prove no apply request occurred; requests making no content changes can behave differently depending on the API and operation. `managedFields` timestamps or local file times are also not reliable counters for all API writes.

If you need to prove reduced write requests, use audit/metrics/log data matching existing permissions and observability tools, and correlate resource identities with operation time windows.

## 10. Reading the Operation to Know What Action Was Requested

Inspection commands:

```bash
argocd app get catalog-staging --show-operation
argocd app get catalog-staging -o json
argocd app history catalog-staging
```

Useful data fields:

| Location | What to Read |
|---|---|
| `spec.syncPolicy.syncOptions` | Currently declared options |
| `status.operationState.operation.sync.syncOptions` | Options recorded for the operation |
| `status.operationState.operation.sync.resources` | Resource scope if requested |
| `status.operationState.syncResult.resources` | Recorded resource/hook results |
| `status.operationState.phase/message` | Overall progress or result |
| `status.sync` and `status.health` | Current status after the action |
| `status.history` | Retained deployment history |

PowerShell example:

```powershell
$appState = argocd app get catalog-staging -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Could not read Application' }
$appState.status.operationState.operation.sync
$appState.status.operationState.syncResult.resources |
    Select-Object group, kind, namespace, name, syncPhase, status, hookType, hookPhase, message
```

Cross-check schemas and fields present on your actual version. A missing entry in results may be out of scope, skipped, or not yet reached; read the operation before concluding an error.

History limit is a retention setting on the Application, not an infinite audit log. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 11. Lab: Three ConfigMaps and One `PostSync` Hook

The lab uses a dedicated Application, pre-existing namespace `gitops-filter-lab`, and a repository you control. Keep automated sync disabled so each run can be compared cleanly.

### 11.1. Create Initial Source

In path `labs/apply-filter`, declare three ConfigMaps:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: filter-a
  namespace: gitops-filter-lab
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: filter-b
  namespace: gitops-filter-lab
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: filter-c
  namespace: gitops-filter-lab
data:
  release: lab-v1
```

Add a dedicated hook:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: filter-observe
  namespace: gitops-filter-lab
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
        - name: observe
          image: busybox:stable
          command:
            - sh
            - -c
            - echo observing-apply-filter; sleep 10; exit 0
```

The hook only simulates observation time and does not verify a business criterion. Replace the image with a lab-permitted artifact and pin appropriately if required by your environment.

### 11.2. Complete Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: apply-filter-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/apply-filter
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-filter-lab
  syncPolicy:
    syncOptions:
      - ApplyOutOfSyncOnly=true
```

Replace the repository, check project/permissions, and create the Application following lab procedures. Commit the initial source, review, and sync:

```bash
argocd app diff apply-filter-lab
argocd app sync apply-filter-lab
argocd app get apply-filter-lab --show-operation
argocd app history apply-filter-lab
```

Confirm all three ConfigMaps have `lab-v1`, the hook was processed, and the operation succeeded before the next run.

### 11.3. Change Only B, Then Sync the Whole Application

In Git, change `filter-b.data.release` to `lab-v2`, keeping A and C unchanged. Commit and record the new SHA.

```bash
argocd app get apply-filter-lab --refresh --show-operation
argocd app diff apply-filter-lab
argocd app sync apply-filter-lab
argocd app get apply-filter-lab --show-operation
argocd app history apply-filter-lab
```

Collect evidence:

- The revision with the change to B was picked up.
- B was updated while A/C retained their initial contents.
- The operation did not request a resource subset.
- The `PostSync` hook was still processed per configuration.
- History reflects the mechanism of a successful full sync in the lab configuration.

If the Job has already been cleaned up, read the hook result in the operation or logs captured while it ran. Do not use the Job's absence to conclude the hook was skipped.

### 11.4. Change A and C, Yet Select Only A

Create a new commit changing A and C to `lab-v2`. Confirm both resources are out of sync, record history before the action, and run:

```bash
argocd app history apply-filter-lab
argocd app sync apply-filter-lab --resource :ConfigMap:gitops-filter-lab/filter-a
argocd app get apply-filter-lab --show-operation
argocd app history apply-filter-lab
kubectl get configmap filter-a filter-c -n gitops-filter-lab -o yaml
```

Analyze:

1. Was A updated per the selected scope?
2. Does C still hold `lab-v1` even though desired is `lab-v2`?
3. On which resource does the Application remain `OutOfSync`?
4. Was the hook skipped per selective sync?
5. Was a deployment history entry created specifically for this subset action?

The `ApplyOutOfSyncOnly` option remains on the Application, yet selecting A gives the operation its own scope. Do not use the diff-filtering option to assume C was also processed in that run.

### 11.5. Complete the Application with an Appropriate Operation

Review the full diff again and sync the Application without selecting a subset:

```bash
argocd app sync apply-filter-lab
argocd app get apply-filter-lab --show-operation
kubectl get configmap filter-a filter-b filter-c -n gitops-filter-lab -o yaml
```

Compare remaining drifted resources, hooks, and final state. Record results for each run separately so it is clear a subset action can succeed while the Application has not yet completed desired state.

## 12. When Should Each Approach Be Used?

| Goal | Direction to Choose |
|---|---|
| Sync a large Application where most objects are unchanged | Evaluate `ApplyOutOfSyncOnly` alongside measured data |
| Keep hook workflow for an app-wide deployment run | Whole-app operation with verified options |
| Intentionally handle an independent resource | Selective sync after dependency assessment |
| Want to bypass an error that other resources depend on | Investigate dependencies before choosing a subset |
| Want to reduce render time when apply is already small | Investigate render/source costs instead of assuming option fixes it |
| Need to reapply matching resources for a specific goal | Evaluate temporarily toggling filter and run a clearly scoped operation |
| Need to guarantee no resource deletion | Review prune/options and scope separately |

If temporarily changing persistent options, update the authoritative source and inspect effective config before acting. Afterward, return policy to the desired state with a record of reason and outcome.

## 13. Interpretations That Easily Cause Operational Errors

| Hasty Interpretation | Proper Way to Check |
|---|---|
| `ApplyOutOfSyncOnly` is the same as selecting one resource | Read operation scope and filter source |
| Enabling the option stops hooks from running | Inspect strategy/scope and hook results |
| Resource subset creates history like full deploy | Check selective sync limitations |
| Operation selecting A succeeded so app is finished | Check other resources still out of sync |
| Fewer result lines mean the controller failed | Check resources filtered out or out of scope |
| Option automatically protects against prune | Check pruning separately |
| `Synced` resource is definitely serving well | Check health and appropriate probes |
| Ignoring diff on a field always prevents writing it | Inspect sync payload when another field changes |
| Fewer API writes mean render dropped proportionally | Measure each stage of work separately |

When a business check lives only in a hook, a subset action requires an explicit decision on how to verify the outcome. Do not describe skipping hooks as having performed the same deployment workflow faster.

## 14. Outcomes to Achieve When Using Apply Filtering

You should be able to explain which resources were in operation scope, which resources skipped apply because they already matched, which hooks were processed, and which portions of desired state remain incomplete after the action.

`ApplyOutOfSyncOnly` reduces apply work within a defined sync workflow. Selective sync expresses a decision to narrow deployment scope. When both intents are explicitly documented and verified via operation, history, and live state, optimization still preserves GitOps traceability.
