# Designing Compensating Actions and Verifying Results in Target Systems

## 1. Objectives and Context

A Software Template in Backstage can create repositories, initialize CI/CD configs, provision Kubernetes namespaces, deploy workloads, register entities in the Software Catalog, and call internal platform APIs. These operations affect multiple independent systems. A workflow might create a repository successfully yet fail during Kubernetes deployment; a deployment might have been created while the request timed out; the Catalog might accept a registration before entity processing finishes.

Scaffolder executes actions sequentially. When a step fails, subsequent steps are skipped by default and the task is marked failed. Changes already made on the Git provider, cloud, or Kubernetes are not automatically undone. Therefore, templates with side effects must explicitly design:

- **Forward actions:** create or modify resources in target systems.
- **Verification:** read state back from target systems to prove the desired outcome actually exists.
- **Compensation:** repair state or undo impacts of already-succeeded steps when the workflow cannot finish.
- **Reconciliation:** handle cases with unknown outcomes, failed compensations, or tasks halted mid-flight.

This lesson belongs to the **Scaffolder Workflows** chapter of the `DEVOPS_BACKSTAGE` module. It applies the Saga pattern to design multi-system workflows combining `failure()`, `always()`, custom actions, checkpoints, and target-system state verification.

After this lesson, you will be able to:

1. Explain why Scaffolder does not provide distributed transactions spanning Git, Kubernetes, cloud, and Catalog.
2. Build sequences of forward actions and compensations in dependency order.
3. Use `failure()` for compensating steps and `always()` for post-processing.
4. Design idempotent actions so task recovery or retries do not duplicate resources.
5. Distinguish API request acceptance from resource readiness.
6. Verify results by reading state back from authoritative target system APIs.
7. Handle timeouts, partial successes, cancellations, and failed compensations.

## 2. Why Is Compensation Needed?

### 2.1. Scaffolder Runs Steps Sequentially

Templates declare a `spec.steps` list. Each step invokes an action, passes inputs, and may produce outputs consumed by later steps. Basic example:

```yaml
steps:
  - id: fetch
    name: Create initial contents
    action: fetch:template
    input:
      url: ./skeleton

  - id: publish
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    name: Register Catalog entity
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

If `publish` succeeds but `register` fails, the repository still exists on the Git provider. Task failure does not make the repository vanish. Likewise, if a step created a namespace or cloud resource before a later step errored, that resource may still remain.

Scaffolder can stop the step chain, record logs, and let users view or retry the task. These capabilities do not replace procedures for undoing external impacts.

### 2.2. There Is No Shared Transaction Across Multiple Systems

A workflow may call:

| System | Example Side Effect | How to Verify |
| --- | --- | --- |
| Git provider | Create repository, branch, or pull request | Read repository via API and check default branch/commit |
| Kubernetes | Create namespace, apply Deployment | Read object and rollout status from Kubernetes API |
| Cloud provider | Create database, bucket, or IAM binding | Read resource ID and provisioning status from cloud API |
| Software Catalog | Register Location or entity | Query Catalog to confirm entity was processed |
| CI/CD platform | Create pipeline or trigger deployment | Read pipeline run and terminal status from API |

Systems have different APIs, processing latencies, and error semantics. A request can succeed in system A yet fail in system B. Backstage cannot use a single rollback command to restore every system to its original state.

### 2.3. Compensation Is a Business Operation, Not an Undo Button

Compensation is typically a new operation aimed at bringing systems back to an acceptable state. It is not necessarily a perfect inverse of the initial operation:

- Creating a new namespace can be compensated by deleting the namespace if it was created solely for the task and holds no data to keep.
- Deploying a new version can be compensated by rolling back to the previous revision.
- Granting permissions can be compensated by revoking the newly granted permissions.
- Creating a repository can be compensated by archiving or deleting it according to organizational policy.
- Sending emails or notifications cannot be unsent; you can send a correction notice or log an incident.

Before writing a template, define a safe compensating action for each side effect. For shared resources or resources existing prior to the task, compensation must usually restore the prior state or skip, never delete the resource.

## 3. Designing Workflows with the Saga Pattern

### 3.1. Phases of a Side-Effecting Workflow

A self-service workflow can be split into phases:

1. **Preflight:** check inputs, permissions, quotas, hosts, resource names, and prerequisites.
2. **Execute:** run forward actions sequentially and record resource identifiers.
3. **Verify:** read state from target systems, wait for asynchronous state transitions, and check expected conditions.
4. **Finalize:** register metadata, create Catalog links, and publish verified outputs.
5. **Compensate:** if a step fails, execute compensating actions in reverse order of created dependencies.
6. **Audit/Reconcile:** record outcomes and create manual follow-up tracks if full compensation is not possible.

Flow diagram:

```mermaid
flowchart TD
    A["Receive input from Software Template"] --> B["Preflight: check conditions"]
    B --> C["Forward actions: create repository / namespace / deployment"]
    C --> D["Verify: read state back from target system"]
    D --> E{"Desired state reached?"}
    E -->|Yes| F["Finalize: register Catalog and publish results"]
    E -->|No or timeout| G["Task failed"]
    C -->|An action errors| G
    F --> H["Audit: completed"]
    G --> I["Compensation in reverse order"]
    I --> J{"Compensation complete?"}
    J -->|Yes| K["Audit: rolled back"]
    J -->|No| L["Record reconciliation needed"]
    L --> M["Operations handles remainder"]
```

### 3.2. Recording Resource State and Ownership

Each forward action should return or persist:

- Stable ID of the resource in the target system.
- Name/namespace/project/repository needed by subsequent steps.
- Revision or version before and after changes if applicable.
- Task ID that initiated the change.
- Whether the resource was newly created or pre-existing before the task.
- Verified status and verification timestamp.

The Scaffolder Task ID is accessible in templates via `context.task.id` and in custom actions via `ctx.task.id` in versions supporting this field (added in Backstage 1.35.0). You can attach the task ID to labels, annotations, or idempotency keys to identify which run owns a resource.

Never rely solely on resource names when deciding to delete. A namespace may have existed before the task ran; deleting by name without checking ownership can destroy another team's resources.

### 3.3. Executing Compensation in Reverse Order

If a workflow creates a repository, then a namespace, and then deploys a workload, dependencies typically follow:

```text
Repository -> Namespace -> Deployment
```

When rolling back, process in reverse order:

1. Roll back or delete the Deployment.
2. Delete the namespace if the task created it and it qualifies for deletion.
3. Archive or delete the repository if the task created it and policy allows.

Reverse order avoids deleting a foundational resource while dependent resources above it still exist. Compensations must be designed independently and idempotently so they can re-run if a rollback is interrupted.

## 4. Using failure() and always() in Software Templates

### 4.1. Default Behavior After a Step Fails

By default, when a step fails, subsequent steps are skipped and the task is marked `failed`. A standard boolean condition will not cause later steps to run after an error.

Scaffolder provides two status-check functions:

| Function | Behavior |
| --- | --- |
| `failure()` | Runs the step when an earlier step has failed |
| `always()` | Runs the step regardless of whether earlier steps succeeded or failed |

Once an error has occurred, Scaffolder only attempts to run subsequent steps whose `if` calls `failure()` or `always()`. Both functions must reside inside a template expression in the `if` field.

### 4.2. failure() for Compensation

Minimal example:

```yaml
steps:
  - id: createRepo
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: deploy
    name: Deploy application
    action: acme:kubernetes:deployment:apply
    input:
      namespace: ${{ parameters.namespace }}
      name: ${{ parameters.name }}

  - id: cleanupRepo
    name: Compensate: delete task-created repository
    action: acme:scm:repository:delete
    if: ${{ failure() }}
    input:
      repoUrl: ${{ parameters.repoUrl }}
      taskId: ${{ context.task.id }}
```

If `deploy` fails, `cleanupRepo` runs to compensate for the created repository. `acme:scm:repository:delete` in the example is an organization custom action; it must verify the repository belongs to the current task before deleting and treat an absent repository as a safe no-op.

### 4.3. always() for Auditing and Post-Processing

Use `always()` for tasks that must run whether the task succeeds or fails:

```yaml
- id: audit
  name: Record workflow outcome
  action: acme:workflow:audit
  if: ${{ always() }}
  input:
    taskId: ${{ context.task.id }}
    template: create-service
    repository: ${{ parameters.repoUrl }}
```

The audit action should record task ID, template, initiator if available, involved resources, individual compensation results, and correlation ID. Never log tokens, private keys, secrets, or sensitive payloads.

Do not use `always()` for routine deletion/rollback actions, because they will also execute when the workflow succeeds. Reserve `failure()` for compensation and `always()` for auditing, notifications, or recording final state.

### 4.4. Cancellation Is Not Equivalent to Failure

When a user cancels a task, Scaffolder sends an abort signal to the task and does not execute subsequent steps. The current step stops only if that action supports cancellation. Thus, do not assume `failure()` steps will always run when a task is cancelled.

For long-running actions or actions creating external resources:

- Design the action to handle cancellation and clean up any resource it just created if feasible.
- Pass task ID/idempotency key to target systems for traceability.
- Maintain external reconciliation outside Scaffolder for operations halted mid-way.
- Do not rely on `always()` as a `finally` block guaranteed to run across every shutdown or process crash.

## 5. Principles for Designing Safe Compensation

### 5.1. Compensate Only Workflow-Owned Resources

Before deleting or rolling back, the action must verify whether the resource was actually created or modified by the current task. Ways to mark ownership:

- Attach a label/annotation such as `backstage.io/scaffolder-task-id` with the task ID value.
- Store operation records in an internal ledger containing task ID, resource ID, owner, and status.
- Use target-supported idempotency keys.
- Record the prior revision before changing so it can be restored accurately.

If a resource already existed before the task, never delete it simply because a later step failed. Actions can return an `alreadyExists` status and skip creation; compensation then only restores what the workflow actually altered.

### 5.2. Compensation Must Be Idempotent

Compensations may run multiple times due to task retries, repeated operator actions, or network errors obscuring previous outcomes. Design so that:

- Deleting an already-deleted resource returns success/no-op if policy permits.
- Rolling back to an already-applied revision makes no extra changes if the resource is already at that revision.
- Revoking an already-revoked permission does not produce a new business error.
- Unregistering a nonexistent location does not accidentally delete a different location.
- Only resources matching the task ID or operation ID are touched.

Never swallow every exception and claim rollback succeeded. If final state cannot be confirmed, the action must clearly report an error so the workflow or reconciliation process knows work remains.

### 5.3. Compensate in Reverse Order and Separate Individual Actions

Each forward action should have a matching compensation or a documented reason why it cannot be compensated. Do not lump all deletions into one monolithic action that is hard to inspect. Separate steps allow:

- Seeing which rollback steps succeeded or failed in task logs.
- Continuing cleanup of other resources if one compensation fails.
- Retrying only the missing compensation.
- Keeping dependency ordering clear.

When one compensation fails, subsequent cleanup steps should still be designed to run if safe. Steps with `failure()` continue to be evaluated after errors; hence one failed cleanup action does not necessarily block later cleanup actions from running.

### 5.4. Use Stable Inputs for Cleanup Steps

A `failure()` step may run even if the resource-creation step never executed or failed before returning outputs. Therefore, do not rely exclusively on `steps.create.output.resourceId` for every cleanup. Prefer:

- Resource/namespace/repository names deterministically derived from parameters.
- Reconstructible task ID or idempotency key.
- An external ledger queryable by task ID.
- Cleanup actions checking resource existence and ownership before acting.

If prior step output is needed, the action must handle missing outputs and return a safe no-op instead of deleting the wrong target or breaking the rest of the compensation chain.

## 6. Idempotency, Checkpoints, and Task Recovery

### 6.1. Why Might an Action Run Multiple Times?

Scaffolder supports Task Recovery to resume `processing` tasks after a worker restart or crash. When recovery is enabled:

- Tasks with stale heartbeats can be returned to a resumable state.
- Completed steps are skipped.
- Outputs from completed steps are restored for subsequent steps.
- Steps not yet recorded as completed may be re-executed.

There is a critical failure window: an action may have created a resource in the target system, yet the process stops before Scaffolder records step completion. When the task resumes, that action may be called again. If every call creates a new resource, retries produce duplicates.

### 6.2. Using Idempotency Keys at Target Systems

For APIs supporting idempotency keys, send a stable key for the same operation:

```text
scaffolder:<task-id>:namespace.create:v1
```

The target system should return the same operation/resource upon receiving that key again, rather than creating another resource. If the API lacks idempotency keys, use deterministic names, task ID labels, and read-before-create:

1. Look up the resource by name/operation ID.
2. If it exists and is marked as owned by the current task, return the existing ID.
3. If it exists and belongs to another owner/task, fail with a conflict error.
4. If absent, create the resource and attach the ownership marker.
5. Read back the resource to confirm.

Read-before-create should be combined with target-side uniqueness constraints or idempotency to handle race conditions between concurrent requests.

### 6.3. Using ctx.checkpoint in Custom Actions

Custom actions can use `ctx.checkpoint` so Scaffolder persists the result of a completed operation. When task recovery re-runs and that checkpoint has already succeeded, the callback is skipped and the stored result is returned.

Abbreviated example for a namespace creation action:

```typescript
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createNamespaceAction = (client: KubernetesClient) =>
  createTemplateAction({
    id: 'acme:kubernetes:namespace:create',
    schema: {
      input: {
        name: z => z.string(),
        taskId: z => z.string(),
      },
      output: {
        namespaceUid: z => z.string(),
        createdByTask: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const createOrFind = async () => {
        const existing = await client.getNamespace(ctx.input.name);

        if (existing) {
          const ownerTask = existing.labels?.['backstage.io/scaffolder-task-id'];
          if (ownerTask !== ctx.input.taskId) {
            throw new Error('Namespace already exists and is not owned by this task');
          }
          return { uid: existing.uid, createdByTask: true };
        }

        const created = await client.createNamespace({
          name: ctx.input.name,
          labels: {
            'backstage.io/scaffolder-task-id': ctx.input.taskId,
          },
          idempotencyKey:
            'scaffolder:' + ctx.input.taskId + ':namespace.create:v1',
        });

        return { uid: created.uid, createdByTask: true };
      };

      const result = ctx.checkpoint
        ? await ctx.checkpoint({
            key: 'namespace.create.v1',
            fn: createOrFind,
          })
        : await createOrFind();

      ctx.output('namespaceUid', result.uid);
      ctx.output('createdByTask', result.createdByTask);
      ctx.logger.info('Namespace creation confirmed', {
        namespace: ctx.input.name,
        taskId: ctx.input.taskId,
      });
    },
  });
```

`KubernetesClient`, `z`, and return types in the example are dependencies supplied by the actual module; replace them with the corresponding client/schemas. The key insight is that checkpoints persist results, while idempotency keys and markers at the target system guard the failure window between the side effect and checkpoint persistence.

Checkpoint keys must be unique within the task scope. When changing return data types or checkpoint semantics, bump the key version, e.g., from `namespace.create.v1` to `namespace.create.v2`.

### 6.4. Configuring Task Recovery

Recovery can be enabled in `app-config.yaml`:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
```

Task Recovery does not automatically guarantee workspace files survive restarts. If a workflow needs files in `ctx.workspacePath` to persist after a worker stops, install and configure an appropriate workspace provider. Current Backstage documentation lists database and GCS providers; the database provider has size limits and is recommended primarily for development.

Even when Task Recovery is off, users can still re-run templates or perform similar creation actions. Thus, idempotency must still be designed into custom actions and target systems rather than relying solely on checkpoints.

## 7. Verifying Results in Target Systems

### 7.1. Distinguishing Request Acceptance from Resource Readiness

An API returning `200`, `201`, or `202` only states what the API contract specifies:

- `201 Created` typically indicates the resource was created, not that the workload is healthy.
- `202 Accepted` typically indicates the system accepted an asynchronous operation, not that it finished.
- An action completing without error may only confirm the request was sent successfully.

For example, the Kubernetes API accepting a Deployment manifest does not mean Pods are Ready. A cloud API returning an operation ID does not mean a database can accept connections yet. The Catalog accepting a Location does not mean the entity has appeared in a successfully processed state.

Therefore, define the **target state to reach** before writing the action. Example:

| Task | Verification Criteria |
| --- | --- |
| Create repository | Repository is readable, owner/name match, default branch exists, and initial commit is recorded |
| Kubernetes deployment | Deployment observed in exact namespace/name, generation updated, and ready replicas meet requirement |
| Create database | Resource status is ready/available and connection check passes |
| Create pipeline | Run exists, has finished, and outcome is success |
| Register Catalog | Entity reference is queryable and processing status has no actionable errors |

### 7.2. Reading Back from Authoritative APIs

A verification action should query the target system after the create/update action completes. Do not rely solely on:

- "Request sent" logs.
- Self-reported outputs from the creation action without reading back.
- A URL assembled from parameters.
- Task status `completed`.

Retrieve the actual ID, generation, revision, or status from the target API. For eventually consistent systems, waiting briefly may be required before read-back reflects the new change.

### 7.3. Bounded Polling and Error Classification

For asynchronous operations, a verification action should:

1. Submit or receive the operation ID from the creation step.
2. Poll the status endpoint using the operation ID.
3. Enforce an overall deadline/timeout.
4. Increase wait intervals between polls (backoff) and respect rate limits.
5. Stop early if status reaches a terminal failure.
6. Return success only when all expected criteria are true.
7. On timeout, explicitly report the outcome as unverified; do not assume the target system never created the resource.

Pseudo-code:

```typescript
const deadline = Date.now() + timeoutMs;
let delayMs = 1000;

while (Date.now() < deadline) {
  const observed = await targetApi.getDeployment(namespace, name);

  if (observed.status?.failedReason) {
    throw new Error(
      'Deployment reached a terminal failure: ' +
      observed.status.failedReason,
    );
  }

  if (
    observed.status?.observedGeneration >= observed.metadata.generation &&
    observed.status?.readyReplicas >= expectedReplicas
  ) {
    ctx.output('deploymentUid', observed.metadata.uid);
    ctx.output('readyReplicas', observed.status.readyReplicas);
    ctx.output('verifiedGeneration', observed.status.observedGeneration);
    return;
  }

  await sleep(delayMs);
  delayMs = Math.min(delayMs * 2, 10000);
}

throw new Error('Timed out before the target deployment became ready');
```

This is illustrative pseudo-code; actual status structures depend on the target system's API/client. In production custom actions, bound call counts, handle HTTP 429/5xx responses, distinguish authentication errors from terminal errors, and use cancellable waits when appropriate.

### 7.4. Timeouts Can Represent Unknown Outcomes

If a resource-creation request times out, two possibilities exist:

- The system never received or executed the operation.
- The system executed the operation but the response was lost on the return path.

Do not immediately re-send the create command or delete speculatively. Query using the idempotency key, operation ID, deterministic name, or task label. If a resource belonging to the current task is found, proceed from the existing state. If it cannot be determined, record status `unknown` for reconciliation to resolve.

### 7.5. Publish Outputs Only After Verification

`ctx.output` should contain data read from the target system after verification, such as:

- Resource ID/UID.
- Actual repository or dashboard URL.
- Observed revision/generation.
- Ready replica count or operation status.
- Entity reference read from the Catalog.

A template's `spec.output` can generate links to the repository or Catalog entity using outputs from publish/register steps. To avoid presenting an unready result as successful, place verification steps before building final outputs or publish outputs only after verification actions succeed.

## 8. Multi-System Workflow Example with Compensation

### 8.1. Scenario

A template creates a new service in order:

1. Preflight check for preconditions and permissions.
2. Create repository on SCM.
3. Create Kubernetes namespace.
4. Deploy workload.
5. Read back Deployment until sufficient replicas are Ready.
6. Register entity in the Software Catalog.
7. Read back Catalog to confirm entity appeared.

Actions prefixed with `acme:` below are illustrative custom actions that must be implemented and registered in the Scaffolder backend. They must persist task IDs/operation IDs and clearly identify which resources were created by the task.

### 8.2. Template YAML

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service-with-rollback
  title: Create service with verification and compensation
  description: Create repository, deploy Kubernetes, and register Catalog.
spec:
  owner: group:default/platform-team
  type: service

  parameters:
    - title: Service Information
      required:
        - name
        - namespace
        - image
        - repoUrl
      properties:
        name:
          title: Service name
          type: string
        namespace:
          title: Kubernetes namespace
          type: string
        image:
          title: Container image
          type: string
        repoUrl:
          title: Repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

  steps:
    - id: preflight
      name: Check prerequisites
      action: acme:workflow:preflight
      input:
        name: ${{ parameters.name }}
        namespace: ${{ parameters.namespace }}
        repoUrl: ${{ parameters.repoUrl }}

    - id: publishRepo
      name: Create repository
      action: acme:scm:repository:create
      input:
        repoUrl: ${{ parameters.repoUrl }}
        taskId: ${{ context.task.id }}
        description: Service ${{ parameters.name }} created from Backstage

    - id: createNamespace
      name: Create namespace
      action: acme:kubernetes:namespace:create
      input:
        name: ${{ parameters.namespace }}
        taskId: ${{ context.task.id }}

    - id: deploy
      name: Deploy workload
      action: acme:kubernetes:deployment:apply
      input:
        namespace: ${{ parameters.namespace }}
        name: ${{ parameters.name }}
        image: ${{ parameters.image }}
        taskId: ${{ context.task.id }}

    - id: verifyDeployment
      name: Verify Deployment readiness
      action: acme:kubernetes:deployment:verify
      input:
        namespace: ${{ parameters.namespace }}
        name: ${{ parameters.name }}
        expectedReplicas: 2
        timeoutSeconds: 180

    - id: registerCatalog
      name: Register Catalog entity
      action: acme:catalog:location:register
      input:
        repoUrl: ${{ parameters.repoUrl }}
        catalogInfoPath: /catalog-info.yaml
        taskId: ${{ context.task.id }}

    - id: verifyCatalog
      name: Verify entity in Catalog
      action: acme:catalog:entity:verify
      input:
        entityRef: ${{ steps.registerCatalog.output.entityRef }}
        timeoutSeconds: 120

    # Compensations run in reverse order of forward actions.
    - id: unregisterCatalog
      name: Compensate Catalog registration
      action: acme:catalog:location:unregister
      if: ${{ failure() }}
      input:
        repoUrl: ${{ parameters.repoUrl }}
        catalogInfoPath: /catalog-info.yaml
        taskId: ${{ context.task.id }}

    - id: rollbackDeployment
      name: Compensate Deployment
      action: acme:kubernetes:deployment:rollback
      if: ${{ failure() }}
      input:
        namespace: ${{ parameters.namespace }}
        name: ${{ parameters.name }}
        taskId: ${{ context.task.id }}

    - id: deleteNamespace
      name: Compensate namespace
      action: acme:kubernetes:namespace:delete
      if: ${{ failure() }}
      input:
        name: ${{ parameters.namespace }}
        taskId: ${{ context.task.id }}

    - id: deleteRepository
      name: Compensate repository
      action: acme:scm:repository:delete
      if: ${{ failure() }}
      input:
        repoUrl: ${{ parameters.repoUrl }}
        taskId: ${{ context.task.id }}

    - id: auditSuccess
      name: Record workflow success
      action: acme:workflow:audit
      if: ${{ !failure() }}
      input:
        taskId: ${{ context.task.id }}
        outcome: succeeded

    - id: auditFailure
      name: Record workflow failure
      action: acme:workflow:audit
      if: ${{ failure() }}
      input:
        taskId: ${{ context.task.id }}
        outcome: failed

  output:
    links:
      - title: Repository
        url: ${{ steps.publishRepo.output.remoteUrl }}
      - title: Catalog entity
        entityRef: ${{ steps.registerCatalog.output.entityRef }}
    text:
      - title: Deployment verification
        content: Deployment reached Ready status per verification action result.
```

### 8.3. Responsibilities of Each Custom Action

| Action | Required Responsibilities |
| --- | --- |
| `acme:workflow:preflight` | Check permissions, quotas, name conflicts, connectivity, and prerequisites; create no side effects |
| `acme:scm:repository:create` | Create or look up repository by idempotency key; record task ID in ledger/metadata and return URL/ID |
| `acme:kubernetes:namespace:create` | Create namespace, attach task ID, return UID, and distinguish new vs. pre-existing resource |
| `acme:kubernetes:deployment:apply` | Apply manifest, store revision/operation ID and task ID |
| `acme:kubernetes:deployment:verify` | Read Deployment status from Kubernetes API, verify generation and Ready replicas within timeout |
| `acme:catalog:location:register` | Register location, record registration origin and task ID so cleanup identifies the right location |
| `acme:catalog:entity:verify` | Poll Catalog API until entity reference is queryable without actionable processing errors |
| Rollback/delete/unregister actions | Compensate only task-owned resources; no-op when never created or already compensated |
| `acme:workflow:audit` | Log task ID, outcome, resource IDs, compensation results, and correlation ID; never log secrets |

Cleanup actions are invoked with stable inputs from parameters and task ID, so they can still run if a resource-creation step failed before producing outputs. They must check the ledger/markers themselves and avoid deleting resources not owned by the task.

### 8.4. Why Does Catalog Cleanup Run First?

The forward flow registers the Catalog after Deployment verification. If Catalog registration or Catalog verification fails, compensation must unregister the Location first, then roll back the workload, delete the namespace, and finally handle the repository. This order prevents the Catalog from continuing to reference a cleaned-up service.

In the example, `unregister` is a custom action backed by a ledger so it only removes Locations created by the current task. If using built-in `catalog:register`, design an equivalent ownership mechanism before writing cleanup; never unregister a Location solely by URL if another team could have registered that URL beforehand.

### 8.5. Auditing Success and Failure

`auditSuccess` uses `!failure()` so it runs only when no step has failed. `auditFailure` uses `failure()` to run after errors. If a single general event is needed regardless of outcome, add a step with `if: ${{ always() }}` that solely records that the task reached post-processing.

If a compensation fails, the task must still be considered failed and the audit must explicitly record which resources remain uncleaned. Never turn the task into a success just because cleanup steps ran.

## 9. When Compensation Does Not Complete

### 9.1. Distinguishing Task Failure from Complete Rollback

A task with `failed` status only indicates the workflow did not complete normally. It does not prove every side effect was undone. Track separately:

- Results of forward actions.
- Results of target system verification.
- Whether each compensation ran.
- Whether compensation succeeded, failed, or was unnecessary.
- Which resources still exist and who owns them.

Example of a simple ledger:

| Task | Resource | Forward State | Compensation State |
| --- | --- | --- | --- |
| `task-123` | `repo:payments-api` | created | deleted |
| `task-123` | `namespace:payments-dev` | created | deleted |
| `task-123` | `deployment:payments-api` | apply accepted | rollback failed |

In this example, the task remains `failed` and requires reconciliation for the Deployment. Do not record "rollback succeeded" merely because the repository and namespace were cleaned up.

### 9.2. Reconciling the Remainder

When compensation fails:

1. Record task ID, resource ID, error, and timestamp in the ledger/audit.
2. Retain sufficient information to identify the resource and owner.
3. Generate an alert or ticket for the operations team if the remaining resource impacts the system.
4. Allow re-running only the missing compensation.
5. After reading back target system state, mark the ledger entry as reconciled.

Never retry a potentially data-destructive operation indefinitely. Separate transient errors (network, rate limits, 5xx) from errors requiring intervention (permission denied, resource ownership conflict, policy block).

### 9.3. Do Not Confuse Task Status with Target Status

The Scaffolder Task API and event stream show task status, step logs, cancel/retry state, and outputs. They reflect Scaffolder's execution. The state of Kubernetes, cloud, Git providers, or the Catalog must still be read from those systems' APIs.

A `completed` task proves steps finished according to template logic; verification quality depends on whether the template genuinely read back target state. Similarly, a `failed` task does not indicate resources were rolled back if the template lacks compensation or reconciliation.

## 10. Security and Permissions When Running Compensating Actions

Compensations often hold privileges to delete repositories, namespaces, or deployments, or revoke IAM bindings. Therefore:

- Use backend credentials with least privilege required for each system.
- Restrict cleanup actions to resource IDs/task IDs recorded in the ledger.
- Verify owner/markers before deleting or unregistering.
- Never allow users to pass arbitrary endpoints, clusters, or resource selectors that expand deletion scope.
- Check permissions before forward actions and also before compensations if organizational policy requires.
- Never log tokens, secrets, or private keys in `ctx.logger`, task outputs, or audit payloads.
- Separate read/verify permissions from create/delete permissions when platforms support distinct credentials.

If using `scaffolder.requireScmUserCredentials`, supported built-in SCM mutation actions require user-supplied tokens. Custom actions must define how they accept and validate credentials themselves; this setting does not automatically protect custom actions.

Compensations should not rely on untrusted client-submitted inputs. Fetch resource IDs and owners from the ledger/target API, match them against the current task, and only then execute destructive operations.

## 11. Testing Workflows and Custom Actions

### 11.1. Unit Testing Custom Actions

Backstage provides `createMockActionContext` in `@backstage/plugin-scaffolder-node-test-utils` to create a mock context when testing handlers. For resource-creating actions, test:

- Fresh creation succeeds and outputs the correct resource ID.
- Calling again with the same task ID returns the existing resource without creating a duplicate.
- Resource exists but belongs to a different task, so the action fails with a conflict error.
- Compensation encountering an already-deleted resource returns a safe no-op.
- Compensation does not delete resources lacking the matching ownership marker.
- Target API times out after the side effect may have succeeded, so the action looks up the resource before retrying.

### 11.2. Testing Workflows at Each Failure Point

Do not test only the happy path. Intentionally force each forward action to fail to verify the compensation chain:

| Simulated Failure Point | Verification Needed |
| --- | --- |
| Preflight fails | No side effects are created |
| Create repository fails | Repository cleanup is a safe no-op; pre-existing resources are untouched |
| Create namespace fails | Repository is compensated; namespaces owned by other tasks are untouched |
| Deploy fails | Namespace and repository are compensated |
| Verify Deployment times out | Read back state; if task owns the resource, roll back per policy |
| Register Catalog fails | Unregister is no-op if location was not created; clean up prior resources |
| Verify Catalog fails | Remove task-created location, roll back deployment, delete namespace and repository |
| First compensation fails | Subsequent compensations still execute if safe; audit records remainder |
| Task recovery/retry | Action creates no duplicates and outputs are restored properly |
| User cancels task | Running action handles cancellation; reconciliation locates leftover side effects |

### 11.3. Testing Verification in Target Systems

For every verification action, include tests for:

- Desired state has appeared.
- State is not ready yet but still progressing.
- Terminal failure state.
- Timeout reached.
- API returns transient errors/rate limits.
- Resource exists but belongs to a different task or owner.
- API accepts operation while resource has not yet reached Ready state.

In integration tests, use dedicated sandbox projects/namespaces/repositories. Never run compensation tests against production or shared resources that the test does not own.

## 12. Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Task failed yet repository still exists | No compensation or cleanup step did not execute | Check `failure()` and cleanup action |
| Cleanup step skipped after error | `if` did not call status-check function or misplaced condition | Use `failure()` condition for compensation |
| Cleanup runs even when workflow succeeds | Used `always()` for rollback action | Switch to `failure()` |
| Repository/namespace duplicated on retry | Action is not idempotent or lacks idempotency key | Use task ID, checkpoints, and read-before-create |
| Task completed yet workload not Ready | Only checked that apply API returned success | Add a verification action reading the Kubernetes API |
| Verify timed out yet resource was created | Asynchronous response/operation was not observed | Query by operation ID/task label before retrying or cleaning up |
| Accidentally deleted shared resource | Cleanup relied solely on resource name | Check task ownership and ledger before deleting |
| Catalog entity absent after register | Catalog processing asynchronous or errored | Poll Catalog API and inspect processing errors |
| Task recovery repeats resource creation | Side effect succeeded before step completion was recorded | Use `ctx.checkpoint` paired with target-system idempotency |
| Cancellation leaves resources behind | Action lacks abort support or task skipped subsequent cleanup | Design cancellation handling and external reconciliation |
| Compensation failed yet task marked rolled back | Action swallowed errors or audit did not log per-step outcomes | Propagate explicit errors, persist compensation state, and trigger reconciliation |

## 13. Hands-On Exercise

A Software Template creates the `inventory-api` service with these resources:

- Git repository.
- Kubernetes namespace.
- Deployment with two replicas.
- Catalog entity with owner and System.

Workflow design requirements:

1. List forward actions and the target state that must be verified after each side effect.
2. Propose corresponding compensations, identifying when deletion is permitted and when restoring/skipping is required.
3. Write the compensation sequence in reverse order of the forward flow.
4. Use `failure()` for cleanup and `always()` for auditing.
5. Design an idempotent custom action to create namespaces using task ID and checkpoints.
6. Write a verification action polling the Kubernetes API until two replicas are Ready or timeout occurs.
7. Describe how to verify the Catalog entity was processed and how to remove the Location if the workflow fails.
8. Design a ledger recording forward state, compensation state, and resource ownership.
9. List test cases for timeout after the API already created a resource, task retry, and cancellation.

**Completion Criteria:** the workflow leaves no unexpected side effects after errors, compensations act only on task-owned resources, retries create no duplicates, outputs are published only after verifying target systems, and incomplete rollbacks are recorded for reconciliation.

## Official References

- [Backstage – Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Software Template Configuration and Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage – Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage – Scaffolder Task API](https://backstage.io/docs/features/software-templates/api/scaffolder/)
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
