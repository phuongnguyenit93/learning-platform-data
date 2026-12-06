# Designing Reliable Idempotent Behavior and Preventing Duplicate Resources

## 1. Lesson Objectives

Custom Scaffolder Actions frequently call external APIs to create repositories, cloud projects, Kubernetes namespaces, databases, DNS records, or pipelines. A workflow can be re-executed when a worker restarts, a task recovers, a user chooses Start Over, or an external system delivers duplicate requests. If an action blindly runs a create command without checking prior outcomes, a single logical operation can provision multiple resources, incur duplicate charges, or leave inconsistent state behind.

An action exhibits **idempotent** behavior when repeating the same request produces no unintended additional side effects. Given the same operation key and input data, repeated invocations should return the same resource or logical outcome. Achieving this requires designing stable resource identifiers, combining Scaffolder checkpoints with target-system deduplication, handling concurrency, and testing timeouts that occur after the API has already created the resource.

This lesson belongs to the **Custom actions** chapter of the **DEVOPS_BACKSTAGE** module. The module builds a developer portal with Software Catalog, ownership metadata, Software Templates, and TechDocs; custom actions therefore bridge self-service workflows to Git providers, clouds, clusters, and operational systems. After this lesson, you will be able to:

- Explain idempotency and the scenarios that cause a Scaffolder action to run multiple times.
- Distinguish task recovery, retries within the same task, and Start Over creating a new task.
- Design stable idempotency keys scoped by business logic and resource boundaries.
- Use `ctx.checkpoint` to persist successful results within a single task.
- Combine checkpoints with idempotency keys in external APIs or databases.
- Handle naming collisions, concurrent requests, timeouts, and ambiguous responses.
- Design create-or-get, upsert, and rules for recognizing existing resources.
- Write custom actions with clear input/output schemas and consistent outcomes.
- Design safe cleanup/compensation when a workflow fails.
- Test repeated runs, recovery, and multiple tasks requesting the same resource simultaneously.

## 2. Why Do Custom Actions Need Idempotency?

### 2.1. A Workflow Can Be Invoked Again

Suppose a service-creation template executes the following steps:

1. Create a cloud project.
2. Create a Kubernetes namespace.
3. Create a repository.
4. Register the Component in the Catalog.
5. Configure a pipeline.

If a worker stops after the cloud project is created but before Scaffolder records the step as completed, the action may execute again during task recovery. If the second call creates a different project, the workflow leaves duplicate resources behind.

Common scenarios:

| Scenario | Why the action may re-run | Risk |
| --- | --- | --- |
| Worker restart or crash | Task recovery resumes from steps not yet recorded as complete | Create API is called a second time |
| Network timeout | Provider processed the request, but the response failed to reach the backend | Backend assumes failure and retries |
| Manual retry | Operator or system retries the operation | Additional resources are created |
| Start Over | Scaffolder creates a new task with the same parameters | Old checkpoints do not apply to the new task |
| Two users run the template simultaneously | Two requests attempt to create the same service or project | Race condition, name collision |
| Webhook or client sends duplicate requests | A single event is delivered multiple times | Same business operation runs repeatedly |

### 2.2. Idempotency Does Not Mean Executing Only Once

In distributed systems, the backend cannot always know whether an external API completed an operation when a connection breaks. For example, a cloud provider may have created a project while the response was lost; a retry cannot conclude from a network error alone that the operation never happened.

The practical goal is **allowing a request to be sent multiple times while producing only one business effect**. An action may run multiple times; subsequent executions must recognize the same operation, query the prior result, or rely on the target system to deduplicate.

Do not promise "exactly once" just because you added a check before calling the API. Backstage's database and external systems rarely share a distributed transaction. Reliable designs typically combine controlled retries, idempotency keys, unique constraints, and reconciliation.

### 2.3. Layers of Protection

```mermaid
flowchart TD
    T["Scaffolder task / retry / recovery"]
    A["Custom action"]
    C["Task-scoped checkpoint"]
    K["Stable idempotency key"]
    D["Dedup store or provider API"]
    R["Find existing resource"]
    X["Create or update once"]
    O["Return same logical result"]

    T --> A --> C
    C -->|"Successful result exists"| O
    C -->|"No result yet"| K
    K --> D
    D -->|"Key already processed"| R --> O
    D -->|"New key"| X --> D
    X --> O
```

Each layer addresses a different scope:

- Checkpoints keep Scaffolder from re-running a completed callback within the same task.
- Target-system idempotency keys deduplicate across separate tasks or clients.
- Reconciliation checks actual resource state when a request's outcome is unknown.
- Unique constraints/locks prevent two concurrent requests from creating the same resource.

## 3. Understanding Scaffolder Task Recovery and Checkpoints

### 3.1. Task Recovery Can Re-execute Actions

Scaffolder provides task recovery to restore tasks when workers restart or crash. When recovery is enabled, in-progress tasks with stale heartbeats can be re-queued and resumed from incomplete steps. Steps already recorded as completed are skipped and saved step outputs are restored.

However, there is a critical failure window: an action may finish an external side effect, yet the task engine fails before persisting the step's completed state. In that case, the action can still run again. Therefore, Backstage documentation recommends that actions used with task recovery be idempotent or use checkpoints.

Example configuration enabling recovery:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
```

Task recovery must be enabled intentionally. If a workflow manipulates workspace files and needs those files restored after a restart, a separate workspace provider must be installed and configured; enabling task recovery alone does not automatically persist the workspace filesystem.

### 3.2. Checkpoints Store Results per Task

The custom action context provides a `checkpoint` method to run a callback and store its successful result. If the same checkpoint key already completed in an earlier run of that task, Scaffolder skips the callback and returns the saved result.

Current API pattern:

```ts
const result = await ctx.checkpoint?.({
  key: 'acme.project.create.v1',
  fn: async () => {
    return await projectClient.createProject({
      name: ctx.input.projectName,
    });
  },
});
```

Meaning:

- `key` identifies the checkpoint within the Scaffolder task scope.
- `fn` contains the operation whose outcome needs to be recorded.
- When the checkpoint succeeds, the return value of `fn` is persisted.
- When task recovery replays and the checkpoint already has a saved success result, `fn` is skipped and the prior value is returned.

A checkpoint is not an organization-wide uniqueness database. It does not automatically deduplicate two separate tasks attempting to create the same project. Therefore, external idempotency keys remain necessary to prevent duplicates across independent template runs.

### 3.3. Choosing Stable and Task-Unique Checkpoint Keys

A checkpoint key must be:

- Stable across recovery attempts of the same task.
- Distinct across independent operations within the same task.
- Versioned when the return structure or callback semantics change.
- Free of secrets or tokens.
- Never randomly generated on each execution.

For example, suppose a template has two steps creating a staging project and a production project using the same action. Both invocations must have distinct keys:

```yaml
steps:
  - id: createStaging
    name: Create staging project
    action: acme:project:create
    input:
      operationKey: create-staging-project
      projectName: payments-staging

  - id: createProduction
    name: Create production project
    action: acme:project:create
    input:
      operationKey: create-production-project
      projectName: payments-production
```

If both invocations shared the same checkpoint key, the second call could receive the first checkpoint's cached result within the same task. Pass a stable per-step operation key or design distinct actions for different operations.

When changing the shape of data returned by a checkpoint, update the key version—for example, from `acme.project.create.v1` to `acme.project.create.v2`. Keeping the old key with a changed return shape can cause task recovery to return stale data incompatible with newer code.

### 3.4. Checkpoints Do Not Replace Provider Idempotency

Checkpoints only skip the callback once the checkpoint result has been saved. A race still exists:

1. The callback calls the provider and the provider creates the resource.
2. The process terminates before the checkpoint saves the result.
3. Task recovery invokes the callback again.
4. The provider receives another create request.

In this situation, the checkpoint has no saved result to return yet. Final protection must reside in the provider API, database, or the custom action's reconciliation logic.

## 4. Designing Business-Scoped Idempotency Keys

### 4.1. Do Not Use Task ID as a Business Idempotency Key

A Task ID identifies a single Scaffolder run. When a user selects Start Over, the new task receives a brand-new ID even if parameters match the previous task. Therefore:

- Task ID is suited for tracing an execution.
- Checkpoint key is suited for deduplication within a single task.
- Business idempotency key is suited for identifying the same resource-creation request across multiple tasks.

For example, the `payments-api` service owned by Group `payments` in `staging` might have a business key derived from:

```text
tenant=acme
operation=service-provision
owner=group:default/payments
service=payments-api
environment=staging
version=v1
```

From normalized fields, the backend computes a deterministic key. The same service, owner, environment, and operation produce the exact same key even if a user reruns the template in a new task.

### 4.2. Normalizing Inputs Before Generating Keys

Values should be normalized according to business rules before hashing:

- Convert service names to consistent lowercase rules.
- Canonicalize entity references to full form, e.g., `group:default/payments`.
- Normalize environment values via an enum.
- Sort object keys and array elements when order is insignificant.
- Distinguish missing fields, `null`, and empty strings clearly.
- Never include secrets in keys or request hashes.

Illustrative example:

```ts
import { createHash } from 'node:crypto';

type ProvisionRequest = {
  tenant: string;
  owner: string;
  serviceName: string;
  environment: 'development' | 'staging' | 'production';
};

export function createProvisionKey(input: ProvisionRequest): string {
  const canonical = [
    input.tenant.trim().toLowerCase(),
    input.owner.trim().toLowerCase(),
    input.serviceName.trim().toLowerCase(),
    input.environment,
  ].join('|');

  return createHash('sha256')
    .update('service-provision:v1|' + canonical)
    .digest('hex');
}
```

The `service-provision:v1` prefix distinguishes the operation type and key version. The same resource name in a different tenant, owner, or environment must be treated as a separate request if the business model separates them.

### 4.3. Enforcing Clear Rules for Same Key with Different Payloads

An idempotency key identifies a single logical operation. If a key is reused with a different payload, the backend must not silently return the old resource as though the requests were equivalent.

Store a request hash alongside the key:

- Same key, same request hash, status succeeded: return the saved result.
- Same key, same request hash, in progress: wait, return in-progress status, or allow client polling per design.
- Same key, different request hash: return a conflict so the caller decides whether an update was intended.
- New key: start the operation.

If users want to alter the configuration of an already-created resource, define an update operation or a new version/generation rather than reusing a create key with an incompatible payload.

### 4.4. Keys Must Be Properly Scoped

A global idempotency key lacking tenant/provider/project scope can cause two organizations to accidentally share results. Key scope should include all distinguishing identifiers:

| Component | Reason |
| --- | --- |
| Tenant or organization | Isolates customers/business units |
| Provider/account/project | Identical resource names in two cloud accounts are not the same resource |
| Operation | Distinguishes create, update, delete, or publish |
| Business resource identity | Identifies the target service/project |
| Schema/version | Controls semantics changes |

Never use tokens, passwords, private keys, or sensitive data to derive keys.

## 5. Protecting Creation Operations on the Target System

### 5.1. Prefer Provider-Supported Idempotency Keys

If the external API supports an idempotency key header or field, send the stable key on every retry. The provider recognizes duplicate requests and returns the previous operation's outcome per its API contract.

General example:

```ts
const result = await cloudClient.createProject(
  {
    displayName: input.projectName,
    region: input.region,
  },
  {
    idempotencyKey: businessKey,
  },
);
```

Option names in the example are illustrative; use the exact header/field and key retention window specified by the provider. Some APIs retain keys only for a bounded duration or support them only on specific endpoints.

### 5.2. Create-or-Get Using Deterministic Identifiers

If the provider lacks native idempotency keys, the action can use a deterministic resource ID or business-unique name:

1. Normalize the resource name and scope.
2. Look up the resource by deterministic ID or name.
3. If it exists, verify ownership markers and configuration.
4. If everything matches, return the existing resource.
5. If it does not exist, create it using the deterministic identifier.
6. If creation returns a conflict due to concurrent requests, re-read and verify the resource.
7. If the resource belongs to another owner or has an incompatible configuration, return a conflict error.

Example:

```ts
async function createOrGetNamespace(input: {
  cluster: string;
  namespace: string;
  owner: string;
}) {
  const existing = await kubernetes.getNamespace(
    input.cluster,
    input.namespace,
  );

  if (existing) {
    const owner = existing.metadata?.labels?.['platform.example.com/owner'];

    if (owner !== input.owner) {
      throw new Error('Namespace already exists and belongs to a different owner');
    }

    return { namespace: existing.metadata?.name, created: false };
  }

  try {
    const created = await kubernetes.createNamespace({
      cluster: input.cluster,
      name: input.namespace,
      labels: {
        'platform.example.com/owner': input.owner,
      },
    });

    return { namespace: created.metadata?.name, created: true };
  } catch (error) {
    if (!isAlreadyExists(error)) {
      throw error;
    }

    const raced = await kubernetes.getNamespace(
      input.cluster,
      input.namespace,
    );

    if (!raced) {
      throw error;
    }

    const owner = raced.metadata?.labels?.['platform.example.com/owner'];

    if (owner !== input.owner) {
      throw new Error('Namespace was just created by a different owner');
    }

    return { namespace: raced.metadata?.name, created: false };
  }
}
```

This example illustrates create-or-get. Reading before creating alone does not eliminate race conditions: two requests can both observe "does not exist." Thus, you must handle `AlreadyExists`/`Conflict` errors or enforce unique constraints/locks in the state store.

### 5.3. Never Claim a Resource Based on Name Match Alone

A resource with the same name may already have been created by another team. Before reusing it, verify trustworthy markers such as:

- Tenant/account/project scope.
- Owner entity reference.
- Platform-managed annotations/labels.
- External resource ID persisted in the Catalog or database.
- Request hash or operation record.

If a resource exists without proof that it belongs to the current operation, return a conflict and require manual resolution. Never overwrite configurations or delete resources solely because their names match.

## 6. Combining Checkpoints with External Idempotency Keys

### 6.1. Example Custom Action Creating a Project

The following example uses a task-scoped checkpoint alongside a business idempotency key in the client/provider. `projectClient.createOrGetByIdempotencyKey` represents an adapter implemented by the platform team to perform deduplication against the target system or an internal database.

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

type ProjectResult = {
  projectId: string;
  projectUrl: string;
  created: boolean;
};

export const createProjectAction = (deps: {
  projectClient: {
    createOrGetByIdempotencyKey(input: {
      idempotencyKey: string;
      projectName: string;
      owner: string;
      environment: string;
    }): Promise<ProjectResult>;
  };
}) =>
  createTemplateAction({
    id: 'acme:project:create',
    description: 'Create or retrieve a project using an idempotency key',
    schema: {
      input: {
        operationKey: z => z.string().min(1),
        projectName: z => z.string().min(3).max(50),
        owner: z => z.string().min(1),
        environment: z =>
          z.enum(['development', 'staging', 'production']),
      },
      output: {
        projectId: z => z.string(),
        projectUrl: z => z.string().url(),
        created: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const businessKey = createProvisionKey({
        tenant: 'acme',
        owner: ctx.input.owner,
        serviceName: ctx.input.projectName,
        environment: ctx.input.environment as
          | 'development'
          | 'staging'
          | 'production',
      });

      const createOrGet = () =>
        deps.projectClient.createOrGetByIdempotencyKey({
          idempotencyKey: businessKey,
          projectName: ctx.input.projectName,
          owner: ctx.input.owner,
          environment: ctx.input.environment,
        });

      const result = ctx.checkpoint
        ? await ctx.checkpoint({
            key: 'acme.project.create.v1.' + ctx.input.operationKey,
            fn: createOrGet,
          })
        : await createOrGet();

      ctx.output('projectId', result.projectId);
      ctx.output('projectUrl', result.projectUrl);
      ctx.output('created', result.created);

      ctx.logger.info(
        'Project provision operation completed',
        {
          operation: 'project.create',
          environment: ctx.input.environment,
          created: result.created,
        },
      );
    },
  });
```

This code assumes `createProvisionKey` and the `projectClient` adapter are implemented, and that schema helper `z` matches the installed `createTemplateAction` version. In production code, add checks for permissions, cloud account scope, request hashes, timeouts, and provider errors.

`operationKey` must differ across independent invocations in the same task—for instance, `create-staging-project` and `create-production-project`. The business key is derived from the resource identity and therefore stays consistent across a new task if the user re-runs the same logical request.

### 6.2. Template Passing a Stable Operation Key

```yaml
steps:
  - id: createStaging
    name: Create staging project
    action: acme:project:create
    input:
      operationKey: create-staging-project
      projectName: payments-staging

  - id: createProduction
    name: Create production project
    action: acme:project:create
    input:
      operationKey: create-production-project
      projectName: payments-production
```

Never generate a random `operationKey` inside the handler on every run. If the key changes across recovery, the checkpoint will fail to recognize the prior operation. Never reuse the same key across two distinct steps in one task.

### 6.3. Handling Missing Checkpoints

In certain versions or test contexts, `ctx.checkpoint` may be unavailable. You can check for its presence and run the callback directly when absent. However, the fallback path must still invoke the create-or-get API with the idempotency key; never skip the external deduplication layer.

## 7. Preventing Concurrent Requests and Persisting Operation State

### 7.1. Why GET Then CREATE Is Still Not Enough

Two workers can simultaneously execute:

1. Request A checks and sees the resource does not exist.
2. Request B checks and sees the resource does not exist.
3. Request A creates the resource successfully.
4. Request B also sends a create command.

This is a race condition. You need an atomic mechanism at a single authoritative decision point:

- Provider supporting idempotency keys.
- Unique constraint in a database.
- Distributed lock keyed by resource identity.
- Conditional create or compare-and-set API.
- Handling conflict errors followed by re-reading the resource.

### 7.2. Idempotency Record Table

If the target system lacks adequate deduplication, you can implement an operational table on the backend:

```sql
CREATE TABLE action_idempotency (
  scope             TEXT NOT NULL,
  idempotency_key   TEXT NOT NULL,
  request_hash      TEXT NOT NULL,
  state             TEXT NOT NULL,
  resource_id       TEXT,
  response_json     JSONB,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (scope, idempotency_key)
);
```

A transactional flow can:

1. Attempt to insert a record in state `IN_PROGRESS`.
2. If insert succeeds, the current request owns the operation.
3. On unique conflict, read the existing record.
4. Compare the request hash.
5. If `SUCCEEDED`, return the stored response.
6. If `IN_PROGRESS`, wait, return an in-progress status, or let the client poll.
7. If `FAILED_RETRYABLE`, acquire a lease/lock so one worker can retry.
8. Upon creating the resource successfully, persist the resource ID and response alongside state `SUCCEEDED`.

Do not hold a database transaction open during long cloud API calls. Use leases, fencing tokens, or timed processing states so a crashed worker does not hold a lock indefinitely.

### 7.3. Lifecycle of an Idempotency Record

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Claim new key
    IN_PROGRESS --> SUCCEEDED: Save resource ID and response
    IN_PROGRESS --> FAILED_RETRYABLE: Transient error
    IN_PROGRESS --> FAILED_FINAL: Invalid input or policy violation
    FAILED_RETRYABLE --> IN_PROGRESS: Retry acquires lease
    SUCCEEDED --> SUCCEEDED: Duplicate request, return cached result
    FAILED_FINAL --> FAILED_FINAL: Duplicate request, preserve error
```

Retry rules must clearly specify which errors are retryable. Validation, permission, and payload-conflict errors are typically terminal; rate-limit or connectivity errors may be retried after verifying operation state.

### 7.4. Key Retention Window

Do not purge idempotency records too early. Retention must exceed the retry window, recovery window, Start Over actions, and duplicate delivery window from clients/webhooks. For long-lived resources, maintain business mappings long-term or store them in the Catalog/business database.

If a provider retains idempotency keys only briefly, the backend needs its own record to handle retries occurring after that expiration.

## 8. Create, Update, and Admitting Existing Resources

### 8.1. Choosing Clear Semantics

An action should explicitly state which semantics it implements:

| Behavior type | When resource already exists | Best suited when |
| --- | --- | --- |
| Create-only | Return conflict | Creating a brand-new resource; must not adopt an old one |
| Create-or-get | Verify owner/scope and return existing resource | Retries or repeated requests for the same resource |
| Upsert | Update state to match desired state | Declarative configuration synchronization |
| Ensure-present | Create if missing, reconcile permitted drift | Desired-state provisioning |
| Delete-if-owned | Delete only if owned marker is present | Cleanup/compensation |

Never use the word "idempotent" to mask ambiguous semantics. If an action is create-or-get, define what constitutes the same resource; if it is upsert, specify which fields may be modified.

### 8.2. Distinguishing Create from Update

Suppose a template first creates namespace `payments-staging` with 2 replicas, and a user later changes the configuration to 4 replicas:

- If the action is create-only, the new payload must conflict or require a different resource name.
- If the action is ensure-state/upsert, it may update replicas to the desired state.
- If updates require approval, use a separate operation and permission.

Never reuse the same create key to silently mutate an already-created configuration. Consider desired-state versions/generations to separate new change requests from retries of an older request.

### 8.3. Verifying Ownership Before Reuse

Finding an existing resource with the same name is insufficient to conclude it resulted from the current request. Verify owner, tenant, project, cluster, and platform-managed markers. On mismatch, return a conflict rather than adopting or overwriting the resource.

## 9. Retries, Timeouts, and Error Handling

### 9.1. A Timeout Does Not Mean the Operation Failed

When a provider request times out:

- Do not immediately send a new create request with a different key.
- Query status by the idempotency key or deterministic resource ID.
- If the provider reports it was created, retrieve the resource and return the result.
- If the provider confirms it was not created, retry with the same key.
- If state cannot be determined, leave the operation awaiting reconciliation instead of creating a second resource.

### 9.2. Bounded Retries

For transient errors like rate limits, network errors, or service unavailability:

- Use exponential backoff with jitter.
- Cap the retry count and total duration.
- Honor `Retry-After` if supplied by the provider.
- Reuse the exact same idempotency key across all attempts for that operation.
- Log attempt counts and error codes, never credentials.

Never retry indefinitely or retry every error class. Permission, validation, and request-hash conflict errors must be handled differently from network errors.

### 9.3. Reconciliation When Outcomes Are Unknown

You can implement a reconciliation step:

1. Read the idempotency record.
2. Query the provider by external resource ID or deterministic name.
3. Compare owner markers and the request hash.
4. If the resource is ready, update the record to `SUCCEEDED`.
5. If the resource does not exist, permit a controlled retry.
6. If the resource exists with a mismatched configuration or owner, transition to conflict for operator intervention.

Reconciliation recovers cases where the provider created the resource before the backend persisted the result.

## 10. Cleanup and Compensation When a Workflow Fails

### 10.1. Multi-Step Workflows Are Not Distributed Transactions

For example, a template may have created a repository and namespace before the pipeline-creation step fails. Scaffolder cannot automatically roll back external systems simply by marking a task as failed.

Two options exist:

- Keep created resources and return details so the user can resume/retry.
- Run compensation to reclaim resources created exclusively for the failed run.

The choice depends on business context. Not every created resource should be auto-deleted; a repository might already contain commits, or a namespace might already be in use by a team.

### 10.2. Using failure() or always() for Cleanup Steps

Scaffolder supports status check functions in step `if` conditions. For instance, running cleanup only when a preceding step fails:

```yaml
steps:
  - id: createNamespace
    name: Create namespace
    action: acme:kubernetes:ensureNamespace
    input:
      name: payments-staging

  - id: publishPipeline
    name: Create pipeline
    action: acme:pipeline:create
    input:
      service: payments-api

  - id: cleanupNamespace
    name: Reclaim namespace if workflow fails
    if: ${{ failure() }}
    action: acme:kubernetes:deleteIfOwned
    input:
      name: payments-staging
      owner: group:default/payments
```

`failure()` allows the cleanup step to run after an earlier step fails. `always()` can be used for tasks that must run regardless of prior status, such as writing audit logs or releasing locks. Cleanup actions must themselves be idempotent because cleanup itself can be retried.

### 10.3. Only Clean Up Workflow-Owned Resources

Before deleting, a cleanup action must verify:

- Resource markers indicate it was created by this operation or service.
- Tenant/project/cluster matches the scope.
- The resource has not been handed off or consumed by another workload.
- Policy permits deletion.
- The resource has not already been cleaned up.

If ownership cannot be verified, preserve the resource and throw an error requiring manual handling. Repeated cleanup calls should succeed if the resource is already deleted or absent within the action's owned scope.

### 10.4. Recording Each Side Effect's Output

In multi-step workflows, every action should output created resource IDs and necessary metadata. Templates can pass those IDs to compensation steps. Avoid deriving resource IDs from display names if providers normalize or alter names.

## 11. Logging, Security, and Observability

### 11.1. Log by Operation, Never Log Secrets

Useful logs should include:

- Operation name and version.
- Hashed or non-sensitive abbreviated business key.
- Resource ID and provider scope when permitted.
- Outcome: `created`, `reused`, `updated`, `conflict`, or `retry`.
- Attempt count and execution duration.
- Error code and traceable correlation ID.

Never log client secrets, access tokens, refresh tokens, private keys, or payloads containing sensitive data. Avoid logging raw idempotency keys if they could expose tenant/resource identities; log a truncated hash instead.

### 11.2. Validating Inputs and Permissions Before Side Effects

Before calling a provider, a custom action should:

1. Validate inputs with its Zod schema.
2. Normalize the resource identity.
3. Resolve tenant/project/cluster scope from trusted data.
4. Enforce user permissions or backend policies as designed.
5. Verify service account credentials and permissions.
6. Compute the idempotency key and request hash.
7. Execute create-or-get or upsert.
8. Verify the outcome and emit outputs.

Do not treat idempotency as an authorization mechanism. A duplicate request must still verify that the caller is authorized to read the result or request that operation.

### 11.3. Separating Credentials from Idempotency State

Never store secrets inside idempotency records or outputs. If credential references are needed, store a secret/credential profile identifier and resolve the actual value from a secret manager at runtime. Checkpoint outputs should likewise omit tokens and unnecessary private data.

## 12. Testing Idempotency

### 12.1. Scenarios to Test

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Call action twice with same input | Resend same business key | Only one resource exists, same resource ID |
| Recovery after callback succeeds | Simulate task restart after side effect | Checkpoint or provider returns prior result |
| Timeout after provider creates resource | Simulate lost response | Reconciliation finds resource, avoids creating a second |
| Start Over with same parameters | Run a new template task | External business key deduplicates |
| Two tasks run concurrently | Send two requests with same key | One creates, the other receives result or in-progress status |
| Same key, different payload | Change owner or environment | Returns conflict |
| Same name resource, different owner | Pre-create resource owned by another team | Does not adopt or overwrite resource |
| Duplicate checkpoint key across two steps | Call same action twice in one task | Test catches accidental checkpoint collision |
| Cleanup called twice | Re-run `deleteIfOwned` | Does not delete wrong resource or throw false error |
| Provider returns rate limit | Simulate 429/`Retry-After` | Bounded retry preserving same key |
| Provider terminal error | Simulate permission/validation error | Does not retry futilely |
| Output after retry | Compare outputs from two calls | Stable resource ID/URL matching schema |

### 12.2. Unit and Integration Testing

Unit tests should mock the provider client to verify:

- Same key invokes create only once.
- Second invocation returns the stored result.
- Same key with a different request hash returns conflict.
- Checkpoint is called with a stable key.
- Checkpoint callback emits schema-valid outputs.
- Retryable and terminal errors are classified properly.

Integration tests require a provider sandbox or test database with unique constraints to prove behavior under concurrent requests. Mocks alone cannot verify the atomicity of deduplication on the target system.

### 12.3. Operational Metrics

Track metrics such as:

- Count of newly created requests.
- Count of deduplicated/reused requests.
- Count of payload-mismatch conflicts.
- Count of operations stuck in `IN_PROGRESS` too long.
- Count of successful/failed reconciliations.
- Count of orphaned resources after workflow failures.
- Processing latency and retry rate per provider.

An unusual spike in deduplicated requests can indicate duplicate client submissions, overly frequent worker recovery, or users repeatedly launching the same template.

## 13. Lab Exercise: Creating a Retry-Safe Namespace Action

### Context

The platform team provides a template that creates namespaces for services. Users may re-run the template after a task failure. Two independent tasks may also request the `payments-staging` namespace simultaneously. Namespaces must belong to the correct owner Group and must never be duplicated.

### Implementation Steps

1. Define the resource identity comprising cluster, namespace, and owner entity reference.
2. Write a function to normalize inputs and compute a stable business idempotency key.
3. Build a `createOrGetNamespace` provider adapter that reads the resource, verifies the owner marker, and handles `AlreadyExists`.
4. If an operations database exists, store the idempotency key alongside request hash and status.
5. Create custom action `acme:kubernetes:ensureNamespace` with Zod input/output schemas.
6. Use `ctx.checkpoint` with a unique key per namespace-creation invocation in the task.
7. Forward the business key to the adapter/provider across all retries.
8. Return `namespace`, `cluster`, `created`, and `resourceUrl` if available.
9. Add a subsequent step to create a pipeline; if it fails, run cleanup per agreed policy.
10. Cleanup must only delete the namespace if the owner marker matches and it is managed by this workflow.
11. Test running the template twice with identical parameters in two separate tasks.
12. Test two concurrent tasks attempting to create the same namespace.
13. Simulate a timeout after the Kubernetes API has already accepted the create request.
14. Simulate an existing namespace owned by a different Group.
15. Verify zero duplicate resources, zero accidental deletions, and stable outputs.

### Completion Criteria

- Business idempotency key is stable and scoped by cluster/tenant/owner.
- Checkpoint key is unique for each invocation within the same task.
- Provider adapter implements create-or-get and handles conflicts/race conditions.
- Same key and payload return the same resource ID.
- Same key with different payload returns a conflict.
- Start Over in a new task is still deduplicated at the external layer.
- Cleanup is repeatable and deletes only workflow-owned resources.
- Output schema is clear and free of credentials.
- Unit and integration tests cover retries, concurrency, timeouts, and pre-existing resources.

### Self-Check Questions

1. Why can task recovery cause an action that already created a resource to run again?
2. Within what scope does `ctx.checkpoint` persist results?
3. Why cannot checkpoints deduplicate a Start Over run in a new task?
4. What scopes should a business idempotency key include?
5. What happens if the same key is sent with a different payload?
6. Why does GET before CREATE still suffer from race conditions?
7. When should you use create-or-get versus upsert?
8. Why is a timeout insufficient to conclude the provider failed to create the resource?
9. How should a cleanup action verify ownership before deleting?
10. Why are mock tests insufficient to prove concurrent deduplication?

## 14. Design Principles for Duplicate-Safe Actions

- Treat every external API call as potentially retried or re-sent.
- Distinguish Task ID, checkpoint key, and business idempotency key.
- Keep checkpoint keys stable, unique per invocation in a task, and versioned when output shapes change.
- Use provider-supported idempotency keys or persist dedup state with unique constraints/locks.
- Normalize resource identity before computing keys.
- Handle same-key different-payload requests as conflicts or separate update operations.
- Handle timeouts via reconciliation before issuing a new create request.
- Never adopt or delete a resource on name match alone; verify owner and scope.
- Use bounded retries with backoff while preserving the same key.
- Make cleanup/compensation idempotent and restrict it to workflow-owned resources.
- Never place secrets in keys, checkpoint outputs, database records, or logs.
- Test recovery, Start Over, concurrency, timeouts, and partial failures.

## References

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): `createTemplateAction`, context, `ctx.output`, and checkpoints.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): task recovery, step recovery, and workspace providers.
- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): step conditions, `failure()`, and `always()` for cleanup.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): task retry, Start Over, success, failure, and cancellation.
- [Backstage — Scaffolder Node Changelog](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-node/CHANGELOG.md): history of checkpoints and task recovery in `scaffolder-node`.
