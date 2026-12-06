# Monitoring Status, Logs, and Step-Level Errors

## 1. Why Monitor Scaffolder Tasks?

In the **DEVOPS_BACKSTAGE** module, Software Templates provide golden paths for developers to create services, websites, libraries, APIs, or infrastructure resources. A single template run can involve multiple steps: fetching a skeleton, rendering files, creating a repository, configuring CI, opening a pull request, registering the Component in the Software Catalog, and deploying to a test environment.

These steps may call multiple external systems and take anywhere from a few seconds to several minutes. If the interface only shows a generic "creating" or "failed" message, users cannot tell:

- Is the task waiting for a worker or actively running?
- Which steps have finished, and which step is currently executing?
- Which action produced the first error?
- Were subsequent steps skipped?
- Can it be safely cancelled or retried?
- Which repositories or external resources were already created before the task failed?

Scaffolder manages each template execution as an **independent task** with its own ID. The backend persists task state and events emitted during execution; the frontend tracks progress, per-step logs, and final outputs.

This lesson explains how to read the task lifecycle, monitor step statuses, inspect live logs and event history, diagnose failures, cancel/retry tasks, enable recovery when workers encounter issues, and design actions that can recover safely.

## 2. Task Execution and Monitoring Architecture

Basic flow:

~~~mermaid
flowchart TD
    USER["User selects Template<br/>and submits parameters"]
    FRONT["Scaffolder Frontend"]
    API["Scaffolder Backend API"]
    BROKER["Task Broker / Task Store"]
    WORKER["Task Worker"]
    ACTIONS["Sequential actions<br/>fetch / publish / register / deploy"]
    EVENTS["Task events and step logs"]
    UI["Task Page / Task List"]
    EXT["Git provider / Catalog / Cloud"]

    USER --> FRONT --> API --> BROKER
    BROKER --> WORKER --> ACTIONS
    ACTIONS <--> EXT
    WORKER --> EVENTS
    BROKER --> EVENTS
    EVENTS --> API --> UI
    UI --> FRONT
~~~

Components:

| Component | Responsibility |
| --- | --- |
| Scaffolder Frontend | Collects parameters, sends task creation requests, and renders progress |
| Scaffolder Backend | Validates templates, parameters, and permissions, and creates tasks |
| Task Broker | Stores/reads tasks, dispatches tasks to workers, records events, and handles cancel/retry |
| Task Worker | Claims tasks and runs steps/actions sequentially |
| Template Action | Performs a specific task such as fetching files, publishing a repository, or calling an API |
| Task Event | Records logs, step state changes, completion, cancellation, or recovery |
| Task Page | Displays task status, step progress, logs, and outputs to users |

Every task has a unique ID. This ID is returned when Scaffolder creates the task successfully; users can reopen the details page to inspect the task and logs after leaving the template creation page.

## 3. Task and Step Lifecycle

A task has an overall status; each step also has its own status. Do not confuse the task status with the status of an individual step.

### 3.1. Task Status

Common statuses:

| Status | Meaning | What to Check |
| --- | --- | --- |
| `open` | Task created and waiting to be claimed by a worker, or re-queued after recovery | Is a worker running and picking up tasks? |
| `processing` | A worker has claimed the task and is executing it | Current step, latest logs, and heartbeat |
| `completed` | Task finished successfully | Output links, repository, and Catalog registration |
| `failed` | A step failed and the task ended along the error path | First failed step, exception, and side effects already created |
| `cancelled` | Task received a cancel request and stopped | Which steps ran before cancellation? |

The Scaffolder status schema also includes `skipped`; this value is most meaningful at the step level when an `if` condition is unmet or a step does not run following an earlier error.

~~~mermaid
stateDiagram-v2
    [*] --> open: Task created
    open --> processing: Worker claims
    processing --> completed: All required steps succeed
    processing --> failed: Step fails
    processing --> cancelled: Cancel requested
    processing --> open: Recovery after worker crash / stale heartbeat
    completed --> [*]
    failed --> [*]
    cancelled --> [*]
~~~

This diagram illustrates the typical flow. Task recovery can move a `processing` task back to `open` when its heartbeat becomes stale and recovery is enabled.

### 3.2. Step Status

Each step has an `id`, `name`, `action`, and execution status:

| Step Status | Meaning |
| --- | --- |
| `open` | Step has not executed yet |
| `processing` | The step's action is currently running |
| `completed` | Action finished |
| `failed` | Action threw an error |
| `cancelled` | Action was cancelled |
| `skipped` | Step did not run due to a condition or error flow |

Example service creation template:

~~~yaml
steps:
  - id: fetch
    name: Fetch service skeleton
    action: fetch:template
    input:
      url: ./skeleton

  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

Task details may display:

| Step ID | Step Name | Status | Log |
| --- | --- | --- | --- |
| `fetch` | Fetch service skeleton | completed | Fetched skeleton and rendered files |
| `publish` | Publish repository | processing | Creating repository on GitHub |
| `register` | Register in Catalog | open | Waiting for publish step to complete |

If `publish` fails, `register` is typically skipped because it lacks valid output from the preceding step.

### 3.3. Conditional Steps

The `if` field in `spec.steps` determines whether a step runs:

~~~yaml
steps:
  - id: deploy
    name: Deploy to staging
    action: acme:deploy
    if: ${{ parameters.deployToStaging }}
    input:
      environment: staging
~~~

If the condition is not met, the step is marked `skipped`. When reading logs, distinguish a step skipped due to a condition from a step skipped because an earlier step failed.

## 4. Monitoring Tasks in the Backstage UI

### 4.1. Template Creation Page

Users visit `/create`, select a Template, enter parameters, review the summary, and click Create. Once the backend creates the task, the frontend receives the task ID and transitions to the task tracking page.

The task page typically displays:

- Overall status.
- Steps in declared order.
- Currently running step and start/end timestamps.
- Logs for each step.
- Cancel button while the task can still be cancelled.
- Output links when the task completes, such as repository or Catalog entity links.

If the task fails, select the failed step to inspect its logs. Look for the **first error that caused the task to fail**; subsequent skipped steps are usually just consequences.

### 4.2. Task List

From the Create page, open the top-right context menu and choose **Task List** to view previous template runs. Each run has a unique task ID, even when the user picks the same Template and enters the same parameters.

Task List helps to:

- Filter tasks by creator or status within granted permissions.
- Reopen completed or failed tasks.
- Inspect logs and outputs from past runs.
- Choose Start Over to launch a new task from the beginning with pre-filled parameters.

**Start Over** differs from **Retry**. Start Over creates a new execution; Retry re-runs the existing task using Scaffolder's retry mechanism.

### 4.3. Frontend Hook for Streaming Events

`@backstage/plugin-scaffolder-react` provides the `useTaskEventStream(taskId)` hook. It returns aggregated state for rendering the UI:

| Property | Meaning |
| --- | --- |
| `loading` | Loading initial state or connecting to the stream |
| `error` | Error fetching or streaming task events |
| `task` | Task metadata and overall status |
| `steps` | Step states grouped by step ID |
| `stepLogs` | Log lines grouped by step ID |
| `completed` | Whether the task finished successfully |
| `cancelled` | Whether the task was cancelled |
| `output` | Final task outputs if available |

Component example:

~~~tsx
import { useTaskEventStream } from '@backstage/plugin-scaffolder-react';

export function TaskProgress({ taskId }: { taskId: string }) {
  const stream = useTaskEventStream(taskId);

  if (stream.loading) {
    return <Progress />;
  }

  if (stream.error) {
    return <ErrorPanel error={stream.error} />;
  }

  return (
    <div>
      <h2>Task status: {stream.task?.status ?? 'unknown'}</h2>

      {Object.entries(stream.steps).map(([stepId, step]) => (
        <section key={stepId}>
          <h3>{stepId}</h3>
          <p>Status: {step.status}</p>
          <pre>
            {(stream.stepLogs[stepId] ?? []).join('\n')}
          </pre>
        </section>
      ))}

      {stream.completed && <p>Scaffolder task completed.</p>}
      {stream.cancelled && <p>Scaffolder task cancelled.</p>}
    </div>
  );
}
~~~

`Progress` and `ErrorPanel` are illustrative UI components and can be replaced with your application's components. In production UIs, also handle missing task metadata, stream reconnects, and tasks that finished before the user opened the page.

## 5. Task API: Querying Status and Events

The endpoints below belong to the Scaffolder backend. The base URL is typically:

~~~text
{backend.baseUrl}/api/scaffolder
~~~

In local environments, URLs usually start with `http://localhost:7007/api/scaffolder`. Reverse proxies or organizational backend base URLs may alter the path.

### 5.1. Core Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/v2/tasks` | Create a task from a Template and parameters |
| GET | `/v2/tasks` | List tasks |
| GET | `/v2/tasks/:taskId` | Retrieve task metadata and status |
| GET | `/v2/tasks/:taskId/eventstream` | Receive live events/logs via SSE |
| GET | `/v2/tasks/:taskId/events` | Fetch a snapshot of recorded events |
| POST | `/v2/tasks/:taskId/cancel` | Send a cancellation signal to the task |
| POST | `/v2/tasks/:taskId/retry` | Retry a failed task |

Example checking status:

~~~http
GET /api/scaffolder/v2/tasks/9e82d7b0-4e6a-4c4d-9e8b-7f1d9c1f42a1
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

A task response typically contains:

~~~json
{
  "id": "9e82d7b0-4e6a-4c4d-9e8b-7f1d9c1f42a1",
  "createdAt": "2026-11-30T09:30:00.000Z",
  "lastHeartbeatAt": "2026-11-30T09:30:18.000Z",
  "status": "processing",
  "spec": {
    "templateInfo": {
      "entityRef": "template:default/nodejs-service"
    },
    "steps": []
  }
}
~~~

This is an abbreviated response illustrating the structure; actual `spec` contents include steps, parameters, and template metadata.

### 5.2. Listing and Filtering Tasks

Task API v2 supports filtering by creator and status, along with pagination:

~~~http
GET /api/scaffolder/v2/tasks?createdBy=user:default/jane-doe&status=failed&limit=20&offset=0
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

Common query parameters:

| Parameter | Meaning |
| --- | --- |
| `createdBy` | Creator's EntityRef |
| `status` | One or more statuses to filter |
| `limit` | Maximum tasks per page |
| `offset` | Number of records to skip |
| `order` | Sort order on API-supported fields |

The frontend also provides `ScaffolderApi.listTasks` with `filterByOwnership: 'owned' | 'all'`, `limit`, and `offset`. Actual results remain constrained by the Permission Framework; filtering by `all` does not mean a user can automatically see everyone else's tasks.

### 5.3. Snapshot Events and Event Stream

Two endpoints provide two ways to retrieve logs:

- **Event stream:** keeps an SSE connection open to receive new events while the task runs.
- **Events snapshot:** returns the list of events recorded at the moment of the query.

Example fetching an event snapshot:

~~~http
GET /api/scaffolder/v2/tasks/9e82d7b0-4e6a-4c4d-9e8b-7f1d9c1f42a1/events?after=12
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

`after` is an event ID used to fetch events following a known checkpoint, which is helpful when a client resumes reading after reconnecting or paginates through event history.

General event structure:

~~~json
{
  "id": 13,
  "taskId": "9e82d7b0-4e6a-4c4d-9e8b-7f1d9c1f42a1",
  "type": "log",
  "createdAt": "2026-11-30T09:30:19.000Z",
  "body": {
    "message": "Repository created successfully",
    "stepId": "publish",
    "status": "completed"
  }
}
~~~

Event types used in the task stream include:

| Event Type | Meaning |
| --- | --- |
| `log` | Log message or step-related status change |
| `completion` | Task emitted a completion event |
| `cancelled` | Task was cancelled |
| `recovered` | Task was recovered after a worker incident when recovery is enabled |

Not every event includes both `stepId` and `status`; both fields are optional in the event body.

### 5.4. SSE and Long Polling

By default, the frontend can use `EventStream` to receive logs continuously. If SSE connections are closed prematurely by proxies or networks, Scaffolder offers long polling as an alternative.

Current frontend docs describe registering `ScaffolderClient` with `useLongPollingLogs: true` in `packages/app/src/apis.ts` when encountering premature event stream disconnections. Depending on your Backstage version, `ScaffolderClient` may be imported from `@backstage/plugin-scaffolder` or moved to `@backstage/plugin-scaffolder-common`; use the API matching your installed packages.

## 6. Logging Inside Custom Actions

Custom actions receive `ctx.logger` as a `LoggerService` to log progress during execution. These logs help users and Platform teams understand what an action is doing.

Example:

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createRepositoryCheckAction = () =>
  createTemplateAction({
    id: 'acme:repository:check',
    description: 'Check whether the requested repository is available',
    schema: {
      input: {
        repository: z => z.string(),
      },
      output: {
        available: z => z.boolean(),
      },
    },
    async handler(ctx) {
      ctx.logger.info('Checking repository availability');

      const available = await checkRepository(ctx.input.repository);

      if (!available) {
        ctx.logger.warn('Repository name is already in use');
        throw new Error('Repository name is unavailable');
      }

      ctx.logger.info('Repository name is available');
      ctx.output('available', true);
    },
  });
~~~

`checkRepository` is an illustrative domain function that must be implemented. The example shows logging useful milestones and letting errors propagate to the task engine. Never log raw requests, tokens, or secret contents when debugging.

### 6.1. Writing Useful Logs

Good logs answer:

- What work is the action currently doing?
- Which resource is being acted upon (using non-sensitive IDs/slugs)?
- Did it succeed or fail?
- If it failed, what should be checked next?

Example:

~~~ts
ctx.logger.info('Creating repository', {
  repository: repositorySlug,
  visibility: 'private',
});

ctx.logger.info('Repository created', {
  repositoryUrl,
});
~~~

Do not log:

- Access tokens, refresh tokens, passwords, or API keys.
- Secret values passed via `environment.secrets`.
- Full headers or request bodies that might contain credentials.
- Configuration file contents containing private keys or connection credentials.

Backstage automatically masks secrets in Scaffolder logs, and secrets are available only to backend actions and never sent to the frontend. However, masking does not replace safe log design: custom actions must not interpolate secrets into messages, errors, or URLs.

### 6.2. Do Not Swallow Errors

When an action encounters a failure, throw an error so the task engine marks the step `failed`:

~~~ts
try {
  await publishRepository();
} catch (error) {
  ctx.logger.error('Publishing repository failed');
  throw new Error('Unable to publish repository');
}
~~~

The example intentionally throws a sanitized message. In practice, you can wrap errors with non-sensitive technical causes and preserve causes for backend log/monitoring investigation. Never just log an error and return normally; returning normally causes Scaffolder to mark the step `completed` even though the work failed.

### 6.3. Distinguishing Task Logs and Backend Logs

| Log Destination | Purpose | Audience |
| --- | --- | --- |
| Task events/logs | Step-specific progress and notifications | Template runner and users permitted to read the task |
| Backend application logs | Stack traces, database errors, worker errors, integrations, and infrastructure | Operations/platform team |
| Audit events | Who created, viewed, cancelled, retried, or streamed tasks; when and with what outcome | Security/Compliance/Platform |
| External system logs | Requests and states in Git providers, cloud, CI/CD | Owners of the external systems |

Task logs do not replace backend logs or audit logs. When investigating production incidents, correlate task ID, step ID, and timestamps across all log sources.

## 7. When a Step Fails

By default, when a step errors:

1. Scaffolder logs the error and marks the step `failed`.
2. The task is marked `failed`.
3. Subsequent steps do not run and usually show `skipped`.
4. Users can open the failed step to inspect logs.
5. Operators identify the root cause before retrying or using Start Over.

Example:

~~~text
Task: nodejs-service
Status: failed

fetch       completed
publish     failed
register    skipped
notify      skipped
~~~

If `publish` fails because the repository already exists, `register` lacks a valid repository URL to register. Its `skipped` status is not a second independent error.

### 7.1. Running Cleanup After Errors

Templates can use the status check functions `failure()` and `always()` in the `if` field to run cleanup or audit steps after a failure:

~~~yaml
steps:
  - id: createRepo
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: deploy
    name: Deploy to staging
    action: acme:deploy
    input:
      repositoryUrl: ${{ steps.createRepo.output.remoteUrl }}

  - id: cleanup
    name: Cleanup partial resources
    action: acme:cleanup
    if: ${{ failure() }}
    input:
      repositoryUrl: ${{ parameters.repoUrl }}

  - id: audit
    name: Record workflow result
    action: debug:log
    if: ${{ always() }}
    input:
      message: 'Scaffolder workflow reached its final stage'
~~~

`failure()` runs a step only when an earlier step failed; `always()` runs regardless of whether earlier steps succeeded or failed. Use cleanup to handle partially created resources, keeping in mind that cleanup itself can fail and needs dedicated logging.

Do not place a destructive cleanup step under `always()` if it could delete resources created by a successful run. Design conditions carefully and verify resource state before acting.

### 7.2. Step-by-Step Diagnosis

When seeing a `failed` step:

1. Identify the `stepId` and action ID.
2. Look for the first log entry with an error message, not just the final line.
3. Review inputs passed to the action without exposing secrets.
4. Check outputs from preceding steps if the current action depends on them.
5. Cross-reference backend logs at the same timestamp and task ID.
6. Check external systems: Git provider, Catalog, cloud APIs, registries, or deployment platforms.
7. Assess side effects that already occurred before choosing Retry or Start Over.

## 8. Cancelling Tasks and Limitations of Cancellation

Users can click Cancel on the task page or call:

~~~http
POST /api/scaffolder/v2/tasks/{taskId}/cancel
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

The backend sends a cancel signal to the Task Broker. When a task is cancelled:

- Subsequent steps will not be executed in the normal flow.
- The currently running step stops immediately only if the action supports cancellation.
- If an action is calling an external API without passing an abort signal or lacking stop handling, the external request may continue.
- Side effects already completed before cancellation are not automatically rolled back.

### 8.1. Supporting Cancellation in Custom Actions

The action context provides `signal?: AbortSignal`. Custom actions should pass the signal to APIs/`fetch` or libraries supporting cancellation:

~~~ts
async handler(ctx) {
  ctx.logger.info('Starting external operation');

  const response = await fetch(externalApiUrl, {
    method: 'POST',
    signal: ctx.signal,
  });

  if (!response.ok) {
    throw new Error('External operation failed');
  }

  ctx.logger.info('External operation completed');
}
~~~

If an external library does not accept `AbortSignal`, the action needs timeouts, state checks, and proper cleanup mechanisms. Never promise that Cancel reverses operations already delivered to GitHub, cloud providers, or deployment systems.

## 9. Retry, Start Over, and Task Recovery

These three mechanisms serve distinct purposes:

| Mechanism | Behavior | When to Use |
| --- | --- | --- |
| Retry | Re-runs a failed task per backend retry behavior | Transient failures or after root cause is fixed |
| Start Over | Creates a new task execution from scratch with previous parameters pre-filled and editable | Wanting to re-run the entire workflow or modify inputs |
| Task Recovery | Backend automatically recovers tasks affected by worker crash/timeout when configured | Improving task resilience across infrastructure incidents |

### 9.1. Retry Does Not Always Share Identical Semantics

The Scaffolder API provides the endpoint:

~~~http
POST /api/scaffolder/v2/tasks/{taskId}/retry
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

The API returns a task ID for the retried execution. API docs describe retry as restarting the task from the point of failure. However, exact behavior depends on task recovery:

- When task recovery is enabled, completed steps are skipped; Scaffolder resumes from the incomplete step and restores step outputs.
- When task recovery is disabled (default), retry re-runs steps under legacy behavior; secrets are cleared when the task is claimed and steps may execute again from the start.

Therefore, before retrying a task that published a repository or provisioned cloud resources, check which side effects the prior run already created. Retry is not a substitute for verifying external resource state.

### 9.2. Task Recovery

Basic configuration:

~~~yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout: { seconds: 30 }
~~~

When recovery is enabled:

- Tasks in `processing` with a stale heartbeat can be returned to `open`.
- Secrets are retained until the task reaches a terminal state (`completed` or `failed`).
- Completed steps are skipped upon resumption.
- Outputs from completed steps are restored for subsequent steps.
- A `recovered` event may be emitted so the UI knows the task was recovered.

`lastHeartbeatAt` on a task helps identify when a worker last reported a heartbeat. If a task stays in `processing` too long without heartbeat updates, inspect workers, database, processes, and recovery configuration before concluding an action is hung.

### 9.3. Workspace Serialization Is Configured Separately

Enabling `taskRecovery.enabled` does not automatically persist the entire workspace filesystem. If a task creates files in the workspace and needs them preserved after a worker restart, install and configure a workspace provider separately:

~~~yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout: { seconds: 30 }
    workspaceProvider: gcpBucket
    gcsBucket:
      name: acme-scaffolder-workspaces
~~~

The provider must be installed and registered in the backend. Documented options include:

| Provider | Characteristics |
| --- | --- |
| `database` | Stores workspaces in the database; 50 MB limit, suitable for development, not recommended for production |
| `gcpBucket` | Stores workspaces in Google Cloud Storage; requires workload identity and bucket configuration |

Example installing the GCP module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-gcp
~~~

~~~ts
// packages/backend/src/index.ts
backend.add(import('@backstage/plugin-scaffolder-backend-module-gcp'));
~~~

Do not configure `workspaceProvider` without installing and registering its corresponding module; the backend may reject unregistered providers.

### 9.4. Designing Idempotent Actions

When tasks can be retried or recovered, an action may be invoked again even if the previous call already produced a side effect. For example, a repository creation action may succeed at the Git provider before the worker crashes prior to Scaffolder recording step completion.

Actions should:

- Check whether the resource already exists before creating it.
- Use idempotency keys or external operation IDs if supported by the API.
- Checkpoint results of completed side effects.
- If the resource already exists and belongs to the right task, return the existing result instead of creating a duplicate.
- Never delete resources that existed prior to the task without proving the task owns them.

Example using a checkpoint:

~~~ts
const repository = await ctx.checkpoint({
  key: 'createRepository.v1',
  fn: async () => {
    return await createRepository({
      name: ctx.input.name,
    });
  },
});

ctx.output('repositoryUrl', repository.url);
~~~

Checkpoints persist successful results by key within the task's scope. If the task is recovered and the key has already completed, the callback can be skipped and the stored value returned. When changing the output type or semantics of a checkpoint, bump the key version, such as `createRepository.v2`.

## 10. Permissions to Read, Cancel, and Retry Tasks

Task logs can contain information about repositories, resource names, and deployment status. Thus, not every user should be allowed to view all tasks.

Scaffolder integrates with the Permission Framework via these core permissions:

| Permission | Purpose |
| --- | --- |
| `scaffolder.task.read` | Read tasks and task logs/events |
| `scaffolder.task.cancel` | Cancel tasks |
| `scaffolder.task.create` | Create new tasks and used during retry checks |

These permission exports are currently provided through the alpha entry point `@backstage/plugin-scaffolder-common/alpha`; check your installed package/version before importing. The plugin enforces permissions on the backend, while the policy decides which users can read, create, or cancel tasks.

The backend enforces task-level authorization by principal and policy:

- `GET` task and reading event streams require task read permission.
- Cancel requires cancel permission and task read permission.
- Retry requires task create permission and read permission on the original task.
- Listing tasks can be filtered by ownership conditions so users see only permitted tasks.

For example, a policy can allow users to read/cancel tasks they created; the Platform team can view all tasks; an operations group can retry tasks belonging to services they manage. Define these rules in the Permission Policy instead of merely hiding Cancel/Retry buttons in the frontend.

## 11. Audit Events and Traceability

Task logs describe progress inside a workflow; Audit Events record access and operations performed on Scaffolder.

The Scaffolder backend emits audit events with `eventId: task` and corresponding `actionType`:

| actionType | Activity |
| --- | --- |
| `create` | Create task |
| `list` | List tasks |
| `get` | View task |
| `cancel` | Cancel task |
| `retry` | Retry task |
| `stream` | Open task event stream |
| `events` | Read event snapshot |
| `dry-run` | Run dry-run task |
| `stale-cancel` | System automatically cancels stale task |
| `execute` | Start/end real task execution; not emitted for dry-runs |

For dry-run audit events, metadata includes `meta.isDryLog: true` to distinguish them from real executions.

To investigate a run:

1. Obtain the task ID from the UI/API.
2. Inspect task metadata and `createdAt`.
3. Inspect step statuses and event logs.
4. Note the failing `stepId`, `eventId`, and timestamp.
5. Locate `create`/`execute`/`cancel`/`retry` audit events sharing the task ID.
6. Correlate backend logs and external system logs.

Do not treat task logs as the sole immutable audit trail. If your organization requires long-term history, forward audit events and operational logs to an observability/SIEM system aligned with retention policies.

## 12. Protecting Secrets in Logs and Task Details

Scaffolder supports secret parameters and `scaffolder.defaultEnvironment.secrets`. Secrets are supplied only to backend actions and never displayed in frontend forms. Backstage automatically masks secrets in task logs.

Example:

~~~yaml
scaffolder:
  defaultEnvironment:
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      REGISTRY_TOKEN: ${REGISTRY_TOKEN}
~~~

Actions can consume them:

~~~yaml
steps:
  - id: publish
    name: Publish package
    action: acme:package:publish
    input:
      token: ${{ environment.secrets.REGISTRY_TOKEN }}
~~~

Rules:

- Never log secrets even though masking exists.
- Never put secrets into outputs, URLs, error messages, or generated files.
- Never put raw parameters containing secrets into audit events.
- Pass secrets only to actions that genuinely need them.
- Restrict who holds permission to read tasks and event logs.
- When task recovery is enabled, recognize that secrets persist until terminal state; secure databases/workspaces and restrict operator access accordingly.

## 13. Troubleshooting by Symptom

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Task stays `open` too long | Worker has not claimed task, worker stopped, or concurrency limit | Check worker logs, processes, and queue |
| Task `processing` with no new logs | Action waiting on external API, hung worker, or broken stream | Check heartbeat, backend logs, and external systems |
| Task reports `failed` at publish step | Token lacks permissions, repo already exists, branch/ruleset, or API error | Open publish step logs and check Git provider |
| Subsequent step is `skipped` | Earlier step failed or `if` condition unmet | Check the first error and step condition |
| Cancel does not stop action immediately | Action lacks `AbortSignal` support or external request already sent | Check `ctx.signal` and external resource state |
| Retry creates duplicate repository | Action is not idempotent or task recovery disabled | Check side effects and idempotency/checkpoints |
| Task does not recover | `taskRecovery.enabled` off, heartbeat not stale, or bad workspace provider | Check config, worker, and provider module |
| Task recovery skips completed steps | Expected behavior when recovery is enabled | Check step outputs and checkpoints |
| Task loses workspace files after restart | Recovery enabled without workspace serialization | Install and configure a workspace provider |
| Event stream closes prematurely | Proxy/network closing SSE | Check EventStream; consider `useLongPollingLogs: true` |
| Cannot view task/logs | Missing `scaffolder.task.read` or task-level condition unmet | Check identity and Permission Policy |
| Cannot cancel task | Missing `task.cancel` or task no longer in a cancellable state | Check permissions and task status |
| Cannot retry task | Missing `task.create` or no read permission on original task | Check policy and ownership |
| Task completed but repository missing | Wrong output link or publish action returned different URL | Check outputs and Git provider |
| Logs lack action details | Custom action does not use `ctx.logger` | Add logging at key domain milestones |
| Error visible only in backend logs | Exception wrapped/not logged to task logs | Throw sanitized safe errors and correlate by task ID |

### 13.1. Event Stream Closes Prematurely

If the task page stops updating logs while the task is still running:

1. Open Developer Tools -> Network.
2. Locate the `/api/scaffolder/v2/tasks/{taskId}/eventstream` request.
3. Check whether the response has `Content-Type: text/event-stream`.
4. Check whether reverse proxies/load balancers time out or buffer SSE.
5. Inspect backend logs when the client disconnects.
6. If necessary, configure the Scaffolder client to use long polling instead of EventStream.

Do not conclude a task failed simply because the browser lost connection. You can reload the Task Page or fetch the task/event snapshot via API.

### 13.2. Stale Tasks

If a task stays in `processing` without heartbeat updates:

1. Identify which worker claimed the task.
2. Check worker logs around `lastHeartbeatAt`.
3. Check external APIs for hung requests or timeouts.
4. If recovery is enabled, verify `staleTimeout` and workspace provider.
5. If recovery is disabled, evaluate side effects before cancelling or starting a new task.

Do not delete a task automatically just because there are no new logs; an action might be waiting on a long-running external operation.

## 14. Operational Checklist for DEVOPS_BACKSTAGE

### Progress Tracking

- [ ] Every run has a persisted task ID that can be revisited.
- [ ] Task List filters appropriately by ownership/status.
- [ ] Task details show statuses, steps, and logs.
- [ ] Event stream or long polling works after reload/reconnect.
- [ ] `failed`, `skipped`, and `cancelled` steps are clearly distinguishable.
- [ ] Output links are verified after the task becomes `completed`.

### Error Handling and Recovery

- [ ] Custom actions log helpful business milestones.
- [ ] Error messages are clear without exposing secrets.
- [ ] Cleanup steps use `failure()` or `always()` appropriately.
- [ ] Custom actions support `AbortSignal` where possible.
- [ ] Side effects are designed to be idempotent.
- [ ] Checkpoints are used for expensive or resource-creating operations.
- [ ] Task recovery is tested across worker restarts.
- [ ] Workspace provider is configured separately if files must survive restarts.

### Security and Auditing

- [ ] Task read/cancel/create permissions are configured.
- [ ] Task-level ownership conditions are tested.
- [ ] Secrets do not appear in task logs, outputs, or audit events.
- [ ] Audit events are forwarded to appropriate storage.
- [ ] Log retention and backups meet operational requirements.
- [ ] Task ID, step ID, and timestamps are used to correlate logs across systems.

## 15. Guided Hands-On Exercise

Build a `nodejs-service` template for DEVOPS_BACKSTAGE with steps to fetch a skeleton, publish a repository, register in the Catalog, and deploy to staging.

1. Create a template with stable step IDs and clear step names.
2. Run the task and observe `open`, `processing`, and `completed` statuses.
3. Add a custom action that logs with `ctx.logger` at start, success, and error milestones.
4. Force the publish step to fail in a test environment; identify which step is `failed` and which steps are `skipped`.
5. Add a cleanup step with `if: ${{ failure() }}` to handle partially created resources.
6. Cancel a running task and verify the custom action responds to `ctx.signal`.
7. Open Task List, query the task via API v2, and fetch an event snapshot.
8. Test the event stream; try long polling if the test environment closes SSE early.
9. Retry a failed task after verifying side effects from the previous run.
10. Enable `scaffolder.taskRecovery.enabled` in staging and simulate a worker restart.
11. Add a checkpoint to the resource-creation action to avoid duplicates after recovery.
12. Configure task permissions so users can only read/cancel tasks within their allowed scope.
13. Correlate task logs, backend logs, and audit events by task ID.
14. Verify no tokens or secrets appear in logs or outputs.

**Expected Outcome:** Learners can monitor task and step statuses, read events/logs, identify the root cause of the first failure, use cancel/retry/recovery properly, build custom actions with logging and cancellation support, and protect task history and secrets in DEVOPS_BACKSTAGE.

## References

- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage – Tasks API](https://backstage.io/docs/next/features/software-templates/api/tasks/)
- [Backstage – Scaffolder API](https://backstage.io/docs/features/software-templates/api/scaffolder/)
- [Backstage – Software Template Configuration and Task Recovery](https://backstage.io/docs/next/features/software-templates/configuration/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/next/features/software-templates/writing-custom-actions/)
- [Backstage – Writing Templates and Step Conditions](https://backstage.io/docs/next/features/software-templates/writing-templates/)
- [Backstage – Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/next/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage – useTaskEventStream API](https://backstage.io/api/stable/functions/_backstage_plugin-scaffolder-react.index.useTaskEventStream.html)
- [Backstage – TaskStream API](https://backstage.io/api/stable/types/_backstage_plugin-scaffolder-react.index.TaskStream.html)
- [Backstage – LogEvent API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-common.index.LogEvent.html)
- [Backstage – ScaffolderTask API](https://backstage.io/api/stable/types/_backstage_plugin-scaffolder-common.index.ScaffolderTask.html)
