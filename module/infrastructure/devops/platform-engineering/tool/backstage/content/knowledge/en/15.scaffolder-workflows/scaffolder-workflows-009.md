# Evaluating Retries, Task Cancellation, and Already-Created External Resources

> **Chapter: Scaffolder Workflows.** In **DEVOPS_BACKSTAGE**, a Software Template can create repositories, provision cloud projects, deploy workloads, or register entities in the Catalog. When a task fails, is cancelled, or needs to be re-run, the task state and external system state can diverge. This lesson explains how to inspect state, choose the right retry method, design controlled cancellation, and reclaim resources created by a task without accidentally deleting pre-existing or shared resources.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish Retry, Start Over, Cancel, and Task Recovery.
2. Evaluate task state, step logs, outputs, and actual resources before re-running.
3. Explain why cancelling a Scaffolder task does not automatically roll back repositories, cloud resources, or deployments.
4. Use status-check functions to perform post-failure cleanup and record audits.
5. Write custom actions that support `AbortSignal` to respond to cancellation requests.
6. Design idempotency keys, ownership markers, and checkpoints to prevent duplicate resource creation.
7. Configure task recovery and workspace persistence per Backstage version.
8. Enforce permissions for reading, cancelling, and retrying tasks; verify task ownership.
9. Track audit events and handle cleanup failures.
10. Build reconciliation to locate and handle orphaned resources.

## 2. Why Does Task State Not Equal Resource State?

Scaffolder orchestrates a sequence of actions. Each action may invoke external systems via APIs, SCM integrations, cloud SDKs, or Kubernetes clients. Task status reflects Scaffolder's execution progress; it is not a distributed transaction spanning every external system.

Example workflow:

1. Create a GitHub repository.
2. Create a cloud project.
3. Deploy a workload to Kubernetes.
4. Register the Component in the Catalog.

If step 3 fails, the task may enter the `failed` state while the repository and cloud project already exist. If the user cancels while step 2 is calling an API, the cloud may have already created the project before the response reaches the action. Scaffolder cannot infer and safely delete that resource on its own.

### 2.1 Distinguishing the Concepts

| Concept | Meaning | What It Does Not Guarantee |
|---|---|---|
| Task failure | A step errors and the task ends as failed | Does not mean all side effects were undone |
| Task cancellation | Sends a signal asking the task to stop | Does not guarantee external systems cancelled in-flight operations |
| Retry | Requests re-execution of a failed task via the task broker | Does not guarantee resource-creating actions are safe to run multiple times |
| Start Over | Creates a new execution pre-filled with previous inputs | Does not automatically delete resources from the old task |
| Task recovery | Recovers tasks when a worker/backend restarts or crashes | Does not automatically detect all external orphaned resources |
| Compensation / cleanup | Executes compensating actions to reclaim or fix side effects | Not an atomic rollback across all systems |

### 2.2 Task and Resource Model

```mermaid
flowchart TD
  START["Create Scaffolder task"] --> REPO["Create repository"]
  REPO --> CLOUD["Create cloud project"]
  CLOUD --> DEPLOY["Deploy workload"]
  DEPLOY --> CATALOG["Register Catalog entity"]
  DEPLOY -->|Error| FAILED["Task failed"]
  CLOUD -->|User cancels| CANCEL["Task cancellation"]
  FAILED --> REVIEW["Read logs, outputs, and task state"]
  CANCEL --> REVIEW
  REVIEW --> CHECK["Inspect SCM / Cloud / Kubernetes state"]
  CHECK --> DECIDE{"Choose action"}
  DECIDE -->|Safe to re-run| RETRY["Retry or Start Over"]
  DECIDE -->|Temporary resource to reclaim| CLEAN["Cleanup / compensation"]
  DECIDE -->|Resource should be kept| KEEP["Keep and record"]
  CLEAN --> VERIFY["Verify cleanup"]
  RETRY --> VERIFY
  KEEP --> VERIFY
```

Before clicking Retry or Start Over, you must know which steps completed, which actions may have caused side effects, and which resources belong to that execution.

## 3. Distinguishing Cancel, Retry, Start Over, and Task Recovery

### 3.1 Cancel — Asking a Running Task to Stop

When a user clicks Cancel in the Scaffolder UI, the frontend sends a cancel request to the backend. The backend forwards the signal to the task broker. An abort signal is passed to the currently executing step if the action supports cancellation.

According to Backstage documentation:

- Subsequent steps will not execute.
- The current step is cancelled only if the action handles cancellation signals.
- Actions without cancellation support may continue running until completion or timeout.
- Cancelling a task does not automatically delete repositories, cloud resources, deployments, or entities created by earlier steps.

Closing a browser tab or losing the log stream connection is not a cancellation/cleanup procedure. To cancel, use the Cancel action/API and verify task status afterward.

### 3.2 Retry — Re-Running a Failed Task

Scaffolder provides a retry API for eligible tasks, typically used when a task fails and the root cause has been fixed. Retry operates on the existing task through the task broker; check task state and permissions before calling it.

When Task Recovery is enabled, the task can resume from the incomplete step while completed steps and stored outputs are restored. When recovery is disabled, legacy behavior may re-run all steps in the retried task. Therefore, actions still need idempotency to be safe when re-executed.

Retry does not fix errors by itself. Before retrying, confirm that the failure cause has been resolved, inspect the current state of resources created by earlier steps, verify actions can recognize already-existing resources, ensure credentials remain valid, and check whether the task is in a retryable state for your version.

The task broker and Scaffolder version dictate which states are eligible for retry. Confirm the task has reached a terminal state and review the API contract for your version; do not send a retry while the task is still `processing`.

### 3.3 Start Over — Creating a New Task

In the Task List, the Start Over option creates a new execution from the previously run template and pre-fills the prior parameters. Users can edit inputs before running.

Start Over is helpful when you want to change the repository name, owner, namespace, or cloud region, or run a fresh execution with a new task ID. It does not resume the old task and does not clean up resources created by the old task. If a repository already exists from the previous run, the new run may hit a naming conflict or provision separate resources.

### 3.4 Task Recovery — Recovering After Crash/Restart

Task Recovery automatically recovers `processing` tasks when a worker/backend restarts or crashes and the heartbeat becomes stale. This is an operational recovery mechanism, not a user-facing Retry button and not a rollback.

When recovery is enabled, Backstage can transition `processing` tasks with stale heartbeats back to `open`, preserve task secrets until the task reaches a terminal state, skip steps recorded as completed, and restore step outputs. An action may have executed an external side effect without being marked completed if the worker stopped between action success and workspace/state persistence. Hence actions must be idempotent.

### 3.5 Action Selection Table

| Situation | Appropriate Action | Pre-Checks |
|---|---|---|
| Want to stop a running workflow | Cancel | Does the current step support abort; check created side effects |
| Task failed due to transient error | Retry | Task state, permissions, idempotency, and outputs |
| Want to change inputs or create an independent execution | Start Over | Check if old resources conflict by name or still exist |
| Backend restarted while task was running | Task Recovery | Recovery config, workspace provider, and idempotency |
| Task ended but cloud resources remain | Cleanup / reconciliation | Ownership markers and reclamation policies |
| Unclear whether external API created resource | Reconcile first | Idempotency keys, resource tags, and provider state |

## 4. Evaluating a Task Before Re-Running

Do not re-run based solely on a "Task failed" message. Inspect step history and resource states in target systems.

### 4.1 Reading Task and Step Logs

On the Create page, open Task List, select the task, and review the task ID, template ref, initiator, run timestamp, task status, failing step, logs before/after the failing step, recorded outputs, and error messages from SCM/cloud/Kubernetes/Catalog.

Task List shows past executions. Scaffolder audit events can also record `create`, `list`, `get`, `cancel`, `retry`, `stream logs`, `events`, `dry-run`, `stale-cancel`, and `execute`.

### 4.2 Mapping Resources by Step

| Step | Side Effect | Details to Inspect |
|---|---|---|
| publishRepo | Create Git repository | Repository URL, owner, visibility, initial commit |
| createProject | Create cloud project | Project ID, account/subscription, labels |
| deployWorkload | Create deployment/service | Cluster, namespace, workload UID, rollout status |
| registerCatalog | Register entity | Entity ref, location, processing status |

Do not rely solely on task outputs. If an action succeeded at the provider but crashed before outputs were saved, task outputs may omit the resource ID even though the external resource exists. Query target systems by deterministic name, idempotency key, or ownership marker.

### 4.3 Classifying Resources

| Category | Example | Handling |
|---|---|---|
| Created by current task | Project tagged with task ID in labels | Can be resumed or cleaned up per policy |
| Existed before task | Repository created earlier by a team | Do not delete as a task side effect |
| Created by an older task | Repository left behind from a prior failed run | Verify owner and intent before reusing/cleaning up |
| Shared resource | Namespace, cluster, shared database | Do not delete the whole resource; reclaim only workflow-owned parts |
| Unknown ownership | Resource lacking tags/ledger entry | Halt automated cleanup and escalate for investigation |

### 4.4 Retry Decision Checklist

- [ ] Read logs of the failing step and identified root cause.
- [ ] Task is in an appropriate terminal state for retry.
- [ ] Verified actual repository/project/deployment state.
- [ ] Identified which resources were created by the task versus pre-existing.
- [ ] Actions can re-run without creating duplicates or unintended overwrites.
- [ ] Secrets and credentials remain valid.
- [ ] Permission policy allows the user to read and retry the task.
- [ ] Cleanup plan is in place if a subsequent step fails again.

If resource state cannot be determined, reconcile first before retrying.

## 5. Cancelling Tasks and Handling Abort Signals

### 5.1 Cancel Is Not Rollback

Cancel sends a stop signal. It cannot reverse an API call already accepted by a provider, a Git commit already pushed, or a deployment already rolled out.

Example:

1. Action calls API to create a cloud project.
2. Cloud provider receives the request and creates the project.
3. Scaffolder backend receives a Cancel signal before the action receives the response.
4. The task stops, yet the cloud project may still exist.

As a result, the task is cancelled while the resource has been created. Therefore, actions need idempotency keys and lookup procedures by marker, even when the action never received a returned ID.

### 5.2 AbortSignal in Custom Actions

Scaffolder's `ActionContext` includes an optional `signal` property of type `AbortSignal`. Custom actions must actively pass `signal` to APIs/clients supporting abort, or inspect signal state during execution.

Illustrative example of a custom action creating a project. `cloudProvider` is a hypothetical client for a cloud system, not a built-in Backstage API:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { z } from 'zod';

export const createProjectAction = createTemplateAction({
  id: 'acme:cloud:createProject',
  schema: {
    input: z =>
      z.object({
        name: z.string().min(1),
      }),
  },
  async handler(ctx) {
    const taskId = ctx.task.id;
    const stepId = ctx.step?.id ?? 'createProject';
    const idempotencyKey =
      'scaffolder:' + taskId + ':' + stepId + ':v1';

    if (ctx.signal?.aborted) {
      throw ctx.signal.reason ?? new Error('Task cancelled');
    }

    const project = await cloudProvider.ensureProject({
      name: ctx.input.name,
      idempotencyKey,
      ownerTaskId: taskId,
      signal: ctx.signal,
    });

    ctx.output('projectId', project.id);
  },
});
```

In this example, `ctx.task.id` identifies the running task, `ctx.step?.id` distinguishes each step, `idempotencyKey` helps the provider recognize duplicate requests, `ownerTaskId` serves as a marker to locate the resource, and `signal` is forwarded to the SDK if it supports cancellation.

If an SDK does not accept `AbortSignal`, the action must check `ctx.signal?.aborted` at safe boundaries between operations. Do not assume every HTTP library or cloud client stops automatically when a task is cancelled.

### 5.3 Handling Cancelled Requests Where Resources Were Already Created

A resource creation request may succeed at the provider while the client disconnects before receiving the response. Actions must not treat network/cancellation errors as proof that the resource does not exist. When a request outcome is unknown, look up by idempotency key before retrying.

Procedure:

1. Create the resource with an idempotency key or deterministic name.
2. Attach an ownership marker containing task ID/operation ID.
3. If the request errors or is aborted, look up the resource using the idempotency key.
4. If found, verify the ownership marker before reusing or cleaning up.
5. If ownership by the task cannot be confirmed with certainty, record an unknown state and escalate to reconciliation.

Pseudo-code for the handler branch:

```ts
try {
  const resource = await cloudProvider.createProject({
    name,
    idempotencyKey,
    ownerTaskId: ctx.task.id,
    signal: ctx.signal,
  });

  ctx.output('projectId', resource.id);
} catch (error) {
  const partial = await cloudProvider
    .findByIdempotencyKey(idempotencyKey)
    .catch(() => undefined);

  if (ctx.signal?.aborted) {
    if (partial && partial.ownerTaskId === ctx.task.id) {
      await cloudProvider.deleteProjectIfEmpty(partial.id);
    }
  }

  throw error;
}
```

`findByIdempotencyKey` and `deleteProjectIfEmpty` are example methods on an organization-implemented integration client. Clean up only after verifying ownership and safe deletion criteria. If the resource already holds data or is shared, route to manual handling.

### 5.4 Do Not Rely on Cleanup Steps After Cancel

When a user cancels a task, subsequent steps will not run. Therefore, a cleanup step positioned after a deploy step cannot be relied upon as a cancellation cleanup mechanism.

To handle cancellation, the running action itself must support abort and release any temporary resources it controls; resources created in earlier steps must carry ownership markers; and an independent reconciliation job is needed to locate orphaned resources if a process is killed or cleanup is incomplete.

## 6. Cleanup and Compensation When Workflows Fail

### 6.1 failure() and always() Differ

By default, when a step fails, subsequent steps are skipped and the task is marked failed. Status-check functions let certain steps run after an error:

| Function | When It Runs | Used For |
|---|---|---|
| `failure()` | When an earlier step has failed | Cleanup/compensation for failed workflows |
| `always()` | Whether earlier steps succeeded or failed | Audit events, outcome logging, non-destructive finalization |

After a failed step, Scaffolder runs only subsequent steps whose condition invokes a status-check function. Do not use a regular condition that simply returns `true` expecting a step to run after an error.

`failure()` handles the step failure branch. Do not rely on it for cleanup when users click Cancel, because cancellation halts subsequent steps and must be handled via abort-aware actions or reconciliation.

### 6.2 Workflow Example with Cleanup and Audit

The example below creates a temporary project, runs a test deployment, and cleans up the task-owned project if a step fails:

```yaml
steps:
  - id: createProject
    name: Create temporary project
    action: acme:cloud:createProject
    input:
      name: ${{ parameters.projectName }}

  - id: deploy
    name: Test deployment
    action: acme:cloud:deploy
    input:
      projectId: ${{ steps.createProject.output.projectId }}

  - id: cleanupOnFailure
    name: Reclaim project created by task
    action: acme:cloud:cleanupTaskResources
    if: ${{ failure() }}

  - id: audit
    name: Record audit outcome
    action: debug:log
    if: ${{ always() }}
    input:
      message: 'Scaffolder workflow finished'
```

The custom action `acme:cloud:cleanupTaskResources` should use the current task ID (`ctx.task.id`) to look up resources bearing the matching ownership marker. The action must verify the resource is a temporary resource created by the task before deleting it.

This example only performs cleanup when the workflow enters the `failure` branch. If the workflow is cancelled, cleanup steps are not guaranteed to run. If the cleanup step itself fails, task logs must clearly record which resources remain and require follow-up.

### 6.3 Cleanup Is Compensation, Not Transaction Rollback

A workflow may call multiple providers with independent commit states. There is no shared transaction to roll back GitHub, cloud, Kubernetes, and Catalog simultaneously.

| Side Effect | Possible Compensation | Safety Condition |
|---|---|---|
| Create new repository | Archive/delete repository | Repository created by task and has no data to preserve |
| Create cloud project | Delete project or mark for deletion | No dependent resources or data to preserve |
| Create namespace | Delete temporary workload/namespace | Namespace belongs solely to task and holds no other workloads |
| Deploy workload | Roll back revision or scale to 0 | Previous revision is known and rollback policy exists |
| Register Catalog location | Remove location added by task | Location was created by task and is not shared |
| Create secret | Revoke/delete secret version | No active consumers exist |

In some cases, compensation means updating status or creating a ticket for operator action rather than deleting. For example, once a project contains real data, deleting it is no longer safe.

### 6.4 Do Not Let Cleanup Hide the Original Error

Cleanup can fail due to API outages, revoked permissions, or changed resource states. When that happens, preserve the original error, log the cleanup error/resource ID/next steps separately, do not log secrets, and do not mark cleanup succeeded just because a delete API returned HTTP 202 if the provider processes asynchronously.

## 7. Idempotency: The Foundation for Retry and Recovery

An idempotent action can be called multiple times without producing duplicate side effects. In Scaffolder, this is essential when users retry, task recovery re-runs a step, or a worker fails at a point where it is unclear how far the action progressed.

### 7.1 Idempotency Strategies

**Idempotency keys derived from task and step**

Use the `(task ID, step ID)` pair to identify a resource-creation operation:

```text
scaffolder:<taskId>:<stepId>:<operationVersion>
```

Providers must store the key or natively support idempotency keys to return the same operation/resource when the request is re-sent.

**Deterministic resource names**

For example, repository or cloud project names generated from normalized parameters. Before creating, query for a resource with that name:

- If absent: create it and attach the owner marker.
- If present and marker matches task/operation: proceed per policy.
- If present and marker belongs to someone else: stop and report a conflict.
- If pre-existing and confirmed as a shared resource: update only permitted parts, never auto-delete.

**Ownership markers**

Attach metadata/labels/tags indicating which workflow created the resource. Example:

```yaml
labels:
  mycompany.com/scaffolder-task-id: "task-123"
  mycompany.com/scaffolder-template: "node-service"
  mycompany.com/managed-by: backstage
```

Key names and label restrictions vary by provider. For Git repositories, markers can be recorded in repository metadata, an ownership file, or an external resource ledger.

**Checkpoints in custom actions**

Backstage provides `ctx.checkpoint` to persist the result of a successful operation. When task recovery re-runs and a checkpoint is already complete, the callback can be skipped and the stored value returned:

```ts
const project = await ctx.checkpoint({
  key: 'create-project-' + (ctx.step?.id ?? 'project') + '.v1',
  fn: async () =>
    cloudProvider.ensureProject({
      name: ctx.input.name,
      idempotencyKey:
        'scaffolder:' + ctx.task.id + ':' + (ctx.step?.id ?? 'project') + ':v1',
      ownerTaskId: ctx.task.id,
      signal: ctx.signal,
    }),
});

ctx.output('projectId', project.id);
```

Checkpoint keys are scoped per task, so use distinct keys for each operation/step. When changing return types or semantics, bump the key version, e.g., from `v1` to `v2`, so stale checkpoint schemas are not reused.

Checkpoints support task recovery. They do not replace idempotency at external systems: providers still need to recognize duplicate requests, especially if an external side effect succeeds before the worker crashes prior to checkpoint persistence.

### 7.2 Retry and Start Over Have Different Idempotency Scopes

- Retry/recovery within the same task can rely on the task ID and stored checkpoints.
- Start Over creates a new task, hence a new task ID and new checkpoint scope.
- To prevent duplicates across two Start Over runs, use a business key or an idempotency key independent of task ID, and verify ownership before reusing.

For instance, two Start Over runs both creating `payments-service` must be governed by repository policy: verified reuse, conflict error, or distinct naming. Do not delete the previous run's repository just so the new run can proceed.

## 8. Configuring Task Recovery

Task Recovery is a stable feature in recent Backstage releases; current configuration uses `scaffolder.taskRecovery`. Recovery is disabled by default, so enable it explicitly after auditing action idempotency.

Example enabling recovery and configuring timeout:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
```

`staleTimeout` is the interval after which a heartbeat is considered stale; current docs default to 30 seconds. Choose a value appropriate for heartbeat intervals, worker load, and deployment infrastructure.

### 8.1 Workspace Serialization Must Be Configured Separately

Enabling task recovery does not automatically persist the workspace filesystem. If tasks rely on files and must resume after restarts, install and register a workspace provider.

Example using GCS:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
    workspaceProvider: gcpBucket
    gcsBucket:
      name: ${SCAFFOLDER_WORKSPACE_BUCKET}
```

Install the module and register it in the backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-gcp
```

```ts
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-gcp'),
);
```

Backstage documentation also includes a database workspace provider suited for development with a 50 MB limit and not recommended for production. For production, pick an appropriate object storage/provider, configure access permissions, and test workspace recovery.

### 8.2 What to Verify When Enabling Recovery

- Any task can be recovered; audit custom actions with side effects.
- Actions must be idempotent or use checkpoints properly.
- Workspace provider must be installed, registered, and configured properly.
- Storage must have backups, retention, and appropriate access controls.
- Task secrets are retained until terminal state when recovery is enabled; protect databases/storage and logs as sensitive data.
- Never use the task workspace as the sole store for external resource ownership. Use provider metadata or a durable ledger.

Legacy experimental flags such as `EXPERIMENTAL_recoverTasks` and `EXPERIMENTAL_workspaceSerialization` have been replaced by `taskRecovery` config. Follow the migration guide for your running Backstage version.

## 9. Permissions for Reading, Cancelling, and Retrying Tasks

Scaffolder integrates with the Backstage Permission Framework. Reading tasks, cancelling tasks, and creating tasks are separate permissions.

| Action | Primary Permission | Meaning |
|---|---|---|
| Read tasks and logs/events | `scaffolder.task.read` | View statuses and logs |
| Cancel task | `scaffolder.task.cancel` alongside task read permission | Send cancel request for permitted tasks |
| Create new task | `scaffolder.task.create` | Execute templates |
| Retry task | Task read permission and task create permission | Read existing task and request task broker retry |

In the current implementation, cancel requires both `taskCancelPermission` and `taskReadPermission`. Retry requires `taskCreatePermission` and checks `taskReadPermission` on the source task. This means users who can view a task do not necessarily have permission to cancel or retry it.

### 9.1 Restricting Permissions by Task Owner

The `isTaskOwner` rule can allow task creators to read or cancel only their own tasks. Admins can be granted broader permissions via policy.

Notes:

- Rules must be registered in the permission registry.
- Registering a rule does not automatically grant access; policies must return conditions using that rule.
- Read permission and cancel permission are separate.
- If allowing retries, the policy must evaluate both read permission on the source task and create permission.
- Do not assume every Platform Admin should be able to view secrets or logs with sensitive data.

### 9.2 Testing Authorization

| Principal | Action | Task | Expected Result |
|---|---|---|---|
| Task creator | Read | Own task | ALLOW |
| Task creator | Cancel | Own running task | ALLOW if granted by policy |
| Task creator | Retry | Own failed task | ALLOW if read + create granted |
| Other user | Read | Another user's private task | DENY |
| Other user | Cancel | Another user's task | DENY |
| Auditor | Read | Task within audit scope | ALLOW per policy |
| Auditor | Cancel | Running task | DENY by default |
| Service principal | Retry | User's task | Allow only if explicitly stated by policy/service scope |

## 10. Auditing, Logging, and Managing External Resources

The Scaffolder backend emits audit events for operations such as `create`, `list`, `get`, `cancel`, `retry`, `stream logs`, `events`, `dry-run`, `stale-cancel`, and `execute`. These provide evidence of who requested which operation on a task.

### 10.1 Recording Tasks and Resources

For every critical side effect, record traceable metadata: Task ID, template entity ref, step ID, initiator, provider/account/project, external resource ID, idempotency key, ownership marker, timestamp, and cleanup status.

For critical workflows, maintain a durable external resource ledger in a managed database/service. Task outputs and workspaces may be insufficient when a task is cancelled, recovered, or exceeds workspace retention.

### 10.2 Safe Logging

- Record task ID, step ID, action ID, provider, resource ID, and outcome.
- Never log access tokens, passwords, private keys, cookies, or secrets.
- Redact sensitive input data before logging.
- Log cleanup attempts and cleanup failures separately.
- Record both audit actor and initiator if they differ.
- Retain logs long enough for operational needs, without retaining secrets longer than policy permits.

### 10.3 Reconciliation Procedure

A periodic job can locate resources created by Scaffolder whose tasks are terminal and lack cleanup completion:

1. Read the ledger or query resources by ownership marker.
2. Fetch the associated task status and task ID.
3. Verify the resource still belongs to the task and was not transferred to another owner.
4. Apply retention policy, e.g., clean up preview/test resources only after a grace period.
5. Clean up or file a ticket if approval is required.
6. Update the ledger and audit the result.

Never delete a resource solely because the task status is `failed` or `cancelled`. The resource may have been accepted by the user and kept in use after that run.

## 11. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cancel succeeds but repository still exists | Cancel does not roll back side effects of completed steps | Check ownership markers and cleanup policy |
| Clicked Cancel but action keeps running | Current custom/built-in action does not support `AbortSignal` | Check signal, timeouts, and SDK cancellation |
| Task failed yet cloud project was created | Provider created resource before action errored or response was lost | Look up by idempotency key/task marker |
| Retry creates duplicate repository/project | Action is not idempotent or task recovery off caused steps to re-run | Use ensure/create-if-absent and idempotency keys |
| Start Over reports repository name already exists | Start Over creates a new execution without cleaning old task | Verify old resource, controlled reuse, or rename |
| Retry rejected | Task not terminal or missing read/create permissions | Check task state and policy |
| Cancel returns 403 | Missing cancel/read permissions | Check permission policy and task ownership |
| Cannot see another user's task logs | Task read permission is restricted | Check `isTaskOwner` and audit scope |
| Recovery resumes but files are missing | Workspace serialization disabled or provider unregistered | Configure `workspaceProvider` |
| Recovery runs resource-creation action again | Action lacks idempotency/checkpoints | Fix action and provider idempotency |
| Cleanup step did not run after error | Step condition omits status-check function | Check `failure`/`always` expression |
| Cleanup did not run when user cancelled | Cancellation halts subsequent steps | Handle in abort-aware actions and reconciliation |
| Cleanup deleted wrong pre-existing resource | Did not verify ownership marker | Clean up only resources proven created by the task |
| Task logs contain secrets | Action logged inputs or unredacted exceptions | Use redacting logger and strip secrets from logs |
| Audit lacks expected events | Auditor service/config not integrated or event failed | Check audit backend and event errors |

## 12. Hands-On Exercise: Recovering a Service Creation Workflow Safely

### Context

DEVOPS_BACKSTAGE has a template creating a new service. The workflow includes steps: create a GitHub repository, create a cloud project, deploy a workload to Kubernetes, and register the entity in the Software Catalog. Suppose the repository and cloud project were created, but deployment failed.

### Part A — Evaluate the Failed Task

1. Open Task List and select the failed task.
2. Record the task ID, template ref, initiator, and failing step.
3. Read the logs of `publishRepo`, `createProject`, and `deployWorkload`.
4. Query GitHub to verify the repository.
5. Query the cloud provider to verify the project.
6. Check resource markers and the ledger if present.
7. Determine whether deployment left a partial workload behind.

### Part B — Choose How to Re-Run

1. If the error was due to quota/network issues that are now resolved and actions are idempotent, use Retry when the task is eligible.
2. If you want to change the project name or region, use Start Over and check old resources first.
3. If the workflow should not proceed, clean up temporary resources owned by the task.
4. If the task was cancelled mid-creation of the cloud project, look it up via idempotency key rather than assuming the project does not exist.

### Part C — Add Cleanup and Idempotency

1. Attach task ID and step ID to resource metadata.
2. Use idempotency keys for create operations.
3. Use checkpoints for custom actions needing recovery.
4. Build a cleanup action that deletes only resources bearing markers for the current task and meeting deletion criteria.
5. Use the `failure` status check for cleanup after step errors.
6. Use the `always` status check for non-destructive audit/finalization.
7. Support `signal` in long-running actions to respond to Cancel.
8. Create a reconciliation job to handle leftover resources after cancellation or process crashes.

### Part D — Testing

| Scenario | Expected Result |
|---|---|
| Retry task after deployment error | Repository/project are not duplicated |
| Start Over with same inputs | Old resource detected; reused/conflicted per policy |
| Cancel before creating resources | No new resources created |
| Cancel after creating repository | Task stops; repository recorded, not auto-deleted outside policy |
| Cancel during cloud creation | Action aborts if SDK supports it; reconciliation finds resource by key |
| Cleanup after step failure | Only temporary task-owned resources are reclaimed |
| Cleanup hits provider outage | Task/audit clearly logs cleanup pending/failed |
| Backend restarts while task processing | Recovery resumes from right step without creating duplicates |
| Another user cancels task | Permission policy denies |
| Creator retries task | Allowed only with task read + create permissions |

### Completion Criteria

- Can distinguish Cancel, Retry, Start Over, and Task Recovery.
- Knows how to read task state, logs, outputs, and inspect external resources.
- Understands that cancel does not automatically roll back side effects.
- Custom actions respond to `AbortSignal` where possible.
- Resources carry ownership markers and idempotency keys.
- Cleanup steps properly use `failure`; audit/finalization properly use `always`.
- Retry/recovery does not produce duplicate resources.
- Permission policies govern read/cancel/retry independently.
- A ledger or reconciliation exists for orphaned resources.
- Audits contain no secrets.

### Self-Check Questions

1. Why can a `cancelled` task still leave behind a cloud project?
2. What is the difference between the Retry API and Start Over in the UI?
3. When is `failure` more appropriate than `always`?
4. Why is a cleanup step after Cancel not guaranteed?
5. What role does `signal` play in a custom action?
6. Why must an idempotency key be tied to the task and step?
7. What problem does `checkpoint` solve when Task Recovery re-runs?
8. Why does Start Over need a business key or existence check for existing resources?
9. Which permissions are required to cancel and retry a task?
10. When cleanup fails, what details must be stored for reconciliation to process?
11. Why should resources not be auto-deleted based solely on task status?
12. How does workspace serialization differ from task recovery?

## 13. References

- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage — Software Template Configuration and Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Writing Templates: Status Check Functions](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage — Writing Custom Actions and Checkpoints](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Authorizing Scaffolder Tasks](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage — ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html)
- [Backstage — Release v1.55.0](https://backstage.io/docs/releases/v1.55.0/)
- [Backstage — Release v1.55.0 Changelog](https://backstage.io/docs/releases/v1.55.0-changelog/)

> **Version Note:** Task Recovery and workspace providers depend on the `@backstage/plugin-scaffolder-backend` version and corresponding modules. `signal`, `checkpoint`, retry APIs, permission exports, and the Task List UI may change across versions. Cloud provider methods in examples are hypothetical custom integration APIs; implement them according to your target system's SDK and ownership model. This lesson focuses on evaluating retries/cancellations and external resources; a specialized Content QA pass has not yet been performed.
