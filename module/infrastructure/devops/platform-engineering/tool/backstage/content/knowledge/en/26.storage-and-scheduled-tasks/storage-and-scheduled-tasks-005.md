# Designing Scheduled Tasks with Scheduler Service

## 1. Role of the Scheduler Service

In the **DEVOPS_BACKSTAGE** module, backend plugins may need to run periodic jobs: syncing data from DevOps systems, refreshing metadata, collecting deployment statuses, updating search indexes, or checking expired resources. These jobs should not depend on a user's HTTP request, because they must run on a schedule, continue operating when no users are active, and coordinate across multiple Backstage backend instances.

Backstage provides the **Scheduler Service** as a core service of the backend system. A plugin registers a task with a schedule and an execution function. The Scheduler is responsible for determining when tasks are due, coordinating execution across backend instances, preventing overlapping runs within the configured scope, and exposing status for operations.

Scheduler Service is suited for background tasks with recurring schedules or manual triggers. It is not a general-purpose queue for storing per-user messages/jobs. If business logic requires per-job payloads, step-by-step progress, complex retry policies, priorities, dead-letter queues, or workflows lasting hours/days, consider a dedicated queue/workflow engine and use the scheduler as a trigger source if needed.

## 2. Architecture and Task Lifecycle

A scheduled task in Backstage has four parts:

1. **Registration:** the backend plugin declares the task during initialization.
2. **Schedule:** defines cadence or trigger mode, initial delay, coordination scope, and timeout.
3. **Invocation:** the function executing the business logic.
4. **State and coordination:** Scheduler Service tracks the task, selects a worker to execute it, and provides operational visibility.

~~~mermaid
flowchart TD
    P["Backend plugin initialization"] --> S["Inject coreServices.scheduler"]
    S --> R["scheduleTask: id + schedule + fn"]
    R --> DB[("Scheduler storage / database")]
    DB --> W1["Backend instance A"]
    DB --> W2["Backend instance B"]
    DB --> W3["Backend instance C"]
    W1 -->|Global lock / task due| RUN["One worker executes task"]
    W2 -.->|Turn not acquired| WAIT["Wait for next turn"]
    W3 -.->|Turn not acquired| WAIT
    RUN --> FN["Task function"]
    FN --> STATE["Update result and state"]
    STATE --> DB
~~~

Scheduler Service is a core service provided via `coreServices.scheduler` from `@backstage/backend-plugin-api`. In the new backend system, the service initializes alongside other core services; plugins simply declare the dependency and invoke the API.

The default Scheduler Service uses Database Service, logger, HTTP router, plugin metadata, and lifecycle service. This allows tasks to coordinate across processes rather than relying on in-memory timers inside a single process.

### 2.1. Task Registration Belongs to the Plugin

Task IDs must be stable and unique within a plugin. When multiple backend instances run the same plugin, all instances register the same task ID and the same schedule definition. The Scheduler uses `scope` to coordinate execution.

Example task IDs:

- `refresh-deployment-inventory`
- `sync-github-metadata`
- `rebuild-service-index`
- `expire-stale-preview-environments`

Do not create a new task ID on every HTTP request or every button click. Registration normally happens once during plugin initialization; users or operators can run a registered task via `triggerTask`.

### 2.2. Scheduler State Differs from Business State

The Scheduler stores coordination state: whether a task is running or idle, next scheduled run time, last run, and last error. This information does not replace the plugin's business state.

For example, the Scheduler can indicate that `sync-deployments` just finished, but does not automatically store which revision `payment-service` synced up to. If checkpoints, cursors, record counts, or per-entity statuses are needed, the plugin must store them in its own business database.

## 3. Declaring `SchedulerService` in a Backend Plugin

In the new backend system, dependencies are declared in `env.registerInit`. Example `deployment` plugin registering a task refreshing inventory every 15 minutes:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        scheduler: coreServices.scheduler,
        logger: coreServices.logger,
      },
      async init({ scheduler, logger }) {
        await scheduler.scheduleTask({
          id: 'refresh-deployment-inventory',
          frequency: { minutes: 15 },
          initialDelay: { seconds: 30 },
          timeout: { minutes: 10 },
          scope: 'global',
          fn: async signal => {
            logger.info('Starting deployment inventory refresh');
            await refreshDeploymentInventory({ signal, logger });
            logger.info('Deployment inventory refresh completed');
          },
        });
      },
    });
  },
});
~~~

`refreshDeploymentInventory` is the plugin's business function. It should live in a separate module so it can be tested independently, reused in manual APIs, and run by the scheduler.

Key points:

- Import `coreServices` and `createBackendPlugin` from `@backstage/backend-plugin-api`.
- Declare `scheduler: coreServices.scheduler` in `deps`.
- Call `await scheduler.scheduleTask(...)` inside `init`.
- Keep `id` stable across the plugin's lifecycle.
- `timeout` is a required field.
- `fn` must return `void` or `Promise<void>` and resolve only once the work is done or cancellation is handled.

Core services are injected via Backstage's dependency mechanism. Do not roll your own `setInterval`, `node-cron`, or separate Scheduler instance inside a plugin for standard scheduled tasks.

## 4. Defining Schedules

`SchedulerServiceTaskScheduleDefinition` provides four primary properties: `frequency`, `initialDelay`, `scope`, and `timeout`.

### 4.1. Interval-Based Execution

`frequency` can be a `HumanDuration`:

~~~ts
frequency: { seconds: 30 }
frequency: { minutes: 15 }
frequency: { hours: 6 }
frequency: { days: 1 }
~~~

Example:

~~~ts
await scheduler.scheduleTask({
  id: 'refresh-service-catalog',
  frequency: { hours: 1 },
  timeout: { minutes: 20 },
  fn: async () => {
    await refreshServiceCatalog();
  },
});
~~~

The Scheduler attempts to follow the cadence and avoid overlapping invocations. This is a best-effort schedule, not a real-time timer. If a run lasts longer than `frequency` without exceeding `timeout`, the next invocation may be delayed until the previous one completes.

### 4.2. Cron Expression Execution

When a time-of-day/calendar schedule is needed, use a `cron` object:

~~~ts
await scheduler.scheduleTask({
  id: 'nightly-service-audit',
  frequency: { cron: '0 0 2 * * *' },
  timeout: { minutes: 30 },
  fn: async signal => {
    await runServiceAudit(signal);
  },
});
~~~

The Scheduler supports crontab-style expressions with an optional seconds field:

~~~text
┌────────────── second (0-60, optional)
│ ┌──────────── minute (0-59)
│ │ ┌────────── hour (0-23)
│ │ │ ┌──────── day of month (1-31)
│ │ │ │ ┌────── month (1-12)
│ │ │ │ │ ┌──── day of week (0-6, 0 is Sunday)
│ │ │ │ │ │
* * * * * *
~~~

Common examples:

| Goal | Cron Expression |
| --- | --- |
| Every minute | `0 * * * * *` |
| Every 15 minutes | `0 */15 * * * *` |
| Every hour, top of the hour | `0 0 * * * *` |
| Daily at 02:00 | `0 0 2 * * *` |
| Every Monday at 08:30 | `0 30 8 * * 1` |

Cron only describes target times. Check the backend environment's timezone and test expressions in development before using them for critical business schedules. Do not assume tasks start at the exact declared second.

### 4.3. Manual Trigger Only

Set `frequency` to `manual` if the task has no automatic schedule:

~~~ts
await scheduler.scheduleTask({
  id: 'rebuild-deployment-index',
  frequency: { trigger: 'manual' },
  timeout: { minutes: 15 },
  fn: async signal => {
    await rebuildDeploymentIndex(signal);
  },
});
~~~

Manual tasks are still registered and tracked by Scheduler Service. The plugin can call `scheduler.triggerTask('rebuild-deployment-index')` on valid requests, or operators can call the scheduler trigger endpoint.

Manual triggers suit administrative operations such as rebuilding indexes or refreshing data. If an operation must return a synchronous result immediately to an HTTP caller, execute business logic directly via an API and reserve the scheduler for true background tasks.

## 5. Initial Delay, Timeout, and Scope

These three fields determine how a task starts up and coordinates across multiple backend instances.

### 5.1. `initialDelay`

`initialDelay` is the wait period before a worker's first invocation:

~~~ts
initialDelay: { seconds: 45 }
~~~

It is useful when the backend just booted and dependencies like databases, caches, or external systems need time to stabilize. It also helps stagger load when multiple instances deploy nearly simultaneously.

`initialDelay` applies per worker. For tasks with `global` scope, a newly started worker may be waiting in its initial delay while an older healthy worker continues processing the task. Thus, `initialDelay` is not a cluster-wide task pause mechanism.

### 5.2. `timeout`

`timeout` is the maximum duration an invocation is permitted to remain in the running state before the scheduler considers it timed out and releases the turn for a new invocation:

~~~ts
timeout: { minutes: 10 }
~~~

Choose `timeout` based on normal processing duration, record volume, and external system latency. Too short a timeout marks tasks expired while work is still happening. Too long a timeout slows recovery when a worker crashes.

Timeout does not replace timeouts on HTTP requests, database queries, or individual processing steps. Set timeouts on dependencies and design tasks to stop when receiving an abort signal.

### 5.3. `global` and `local` Scope

| Scope | Behavior | When to Use |
| --- | --- | --- |
| `global` | Scheduler coordinates so one backend worker executes the task at a time cluster-wide | Syncing shared data, ingesting Catalog, refreshing shared indexes |
| `local` | Each backend instance runs the task on its own schedule; no exclusive coordination across hosts | Work that must run per instance or on local resources |

Default is `global`.

Global example:

~~~ts
await scheduler.scheduleTask({
  id: 'sync-shared-devops-inventory',
  frequency: { minutes: 10 },
  timeout: { minutes: 5 },
  scope: 'global',
  fn: async signal => syncSharedInventory(signal),
});
~~~

If Backstage runs three backend instances, the scheduler distributes runs across workers rather than tripling execution frequency.

Local example:

~~~ts
await scheduler.scheduleTask({
  id: 'refresh-local-runtime-cache',
  frequency: { minutes: 5 },
  timeout: { minutes: 2 },
  scope: 'local',
  fn: async signal => refreshRuntimeCache(signal),
});
~~~

With `local`, each host has its own schedule. The scheduler prevents overlapping runs within the same worker, but does not prevent two hosts from running simultaneously. Do not use `local` for tasks with global side effects without additional locking/idempotency.

## 6. Writing Cancellable Task Functions

A task function can receive an `AbortSignal`. When a task is cancelled or the backend must stop work, the function should check the signal, pass it down to cancellation-aware requests, and exit early.

~~~ts
type RefreshOptions = {
  signal: AbortSignal;
  logger: LoggerService;
};

async function refreshDeploymentInventory({
  signal,
  logger,
}: RefreshOptions): Promise<void> {
  const services = await loadServicesToRefresh();

  for (const service of services) {
    if (signal.aborted) {
      logger.info('Deployment refresh was aborted');
      return;
    }

    const response = await fetch(service.statusUrl, { signal });

    if (!response.ok) {
      throw new Error(
        'Failed to fetch deployment status for ' + service.name,
      );
    }

    const deployment = await response.json();
    await saveDeploymentStatus(service.name, deployment);
  }
}
~~~

If a dependency does not support `AbortSignal`, check `signal.aborted` between steps and keep each step short enough to stop cleanly. For large batches, split work into small chunks.

### 6.1. Distinguishing the Two Abort Signals

The invocation definition has an optional `signal` property to stop recurring execution of the task:

~~~ts
const controller = new AbortController();

await scheduler.scheduleTask({
  id: 'refresh-internal-cache',
  frequency: { minutes: 5 },
  timeout: { minutes: 2 },
  signal: controller.signal,
  fn: async invocationSignal => {
    await refreshCache(invocationSignal);
  },
});

// When needing to stop the recurring schedule:
controller.abort();
~~~

Here:

- `signal` on the registration object controls whether recurring execution continues or stops.
- `invocationSignal` is passed into the function for the current run so it can abort in-flight work.

In most plugins, simply accept `invocationSignal` in `fn` and let Scheduler Service manage lifecycle with the backend. Use a separate registration `signal` when a plugin has an explicit reason to stop scheduling before the backend process exits.

### 6.2. Cancelling a Task Is Not a Force Kill

The cancel API sends a cancellation request. The scheduler may take a brief moment for the worker to receive the signal; the task implementation must actively respond to the signal. A CPU-bound loop or a request lacking a timeout and abort support can keep running longer than expected.

Therefore:

- Pass `signal` to fetch/HTTP clients where supported.
- Do not wait through a huge batch before checking `signal`.
- Set timeouts on external APIs and database queries.
- Clean up resources in `finally`.
- Do not catch an abort error and continue processing the rest as a successful run.

## 7. Idempotency and Multi-Instance Safety

The Scheduler coordinates turn allocation, yet tasks must still be designed to tolerate retries, timeouts, restarts, and backend topology changes.

A task can be interrupted after performing partial side effects. For instance, a task updates 100 deployment records, saves 60 records, and the worker stops. The next run may read the full list again.

### 7.1. Idempotent Design

An idempotent operation can run multiple times without corrupting the final result:

- Use upsert by external resource ID rather than blind insert.
- Use unique constraints on business keys.
- Overwrite state with the latest value rather than unintentionally accumulating.
- Use idempotency keys for resource-creation APIs.
- Save cursors/checkpoints after each chunk is confirmed.
- Check versions/revisions before overwriting newer data.

Example:

~~~ts
async function saveDeploymentStatus(
  serviceName: string,
  deployment: DeploymentSnapshot,
): Promise<void> {
  await database('deployment_status')
    .insert({
      service_name: serviceName,
      revision: deployment.revision,
      status: deployment.status,
      updated_at: new Date(),
    })
    .onConflict('service_name')
    .merge({
      revision: deployment.revision,
      status: deployment.status,
      updated_at: new Date(),
    });
}
~~~

This example uses Knex; table and column names belong to the plugin's data model. Add corresponding migrations and unique keys.

### 7.2. Checkpointing Long Batches

For jobs processing many records, store checkpoints to resume progress:

~~~ts
async function syncInventory(signal: AbortSignal): Promise<void> {
  let cursor = await loadSyncCursor();

  while (!signal.aborted) {
    const page = await fetchNextInventoryPage(cursor);
    if (page.items.length === 0) {
      await markSyncCompleted();
      return;
    }

    await persistInventoryPage(page.items);
    cursor = page.nextCursor;
    await saveSyncCursor(cursor);
  }
}
~~~

Update the cursor only after the page's data has persisted successfully. If the cursor is saved before persisting data, a failure between the two steps can skip records.

### 7.3. Do Not Rely on In-Memory Locks

A boolean variable like `isRunning` only coordinates within one process. When the backend runs multiple instances, each process has its own copy of the variable. Use `global` scope for shared tasks and appropriate database/coordination mechanisms; use unique constraints or business locks if side effects can still repeat.

The Scheduler prevents overlaps via its mechanism, but does not turn tasks into exactly-once transactions. Idempotent design remains an application requirement.

## 8. Storing Business Data with Database Service

The Scheduler stores task coordination metadata. Plugins should store their own data via `coreServices.database` and never write directly to internal tables managed by Scheduler Service.

Example plugin injecting Database Service:

~~~ts
env.registerInit({
  deps: {
    scheduler: coreServices.scheduler,
    database: coreServices.database,
    logger: coreServices.logger,
  },
  async init({ scheduler, database, logger }) {
    const client = await database.getClient();

    await scheduler.scheduleTask({
      id: 'sync-deployment-inventory',
      frequency: { minutes: 10 },
      timeout: { minutes: 8 },
      scope: 'global',
      fn: async signal => {
        await syncInventory({ client, signal, logger });
      },
    });
  },
});
~~~

Plugins manage schemas and migrations for their business tables. Database Service creates per-plugin logical databases and provides Knex clients. In multi-instance production, database configuration must use persistent storage shared per the deployment architecture so the scheduler can coordinate consistently.

In-memory SQLite suits local development/testing, but data is lost on process exit and it is not a production setup for tasks needing multi-instance coordination. Backstage recommends an appropriate production database like PostgreSQL per project database guidelines.

### 8.1. Distinguishing Three Types of Data

| Data | Storage Location |
| --- | --- |
| Schedule, execution state, worker state | Managed by Scheduler Service |
| Business state: inventory, cursor, revision, audit result | Plugin's database |
| Ephemeral rebuildable data: cache | Cache Service or suitable temporary storage |

Do not use scheduler state as storage for business history. If an audit trail is needed, write to a dedicated table with task ID, start/end times, outcome, record counts, and error summary per organizational retention policies.

## 9. Error Handling, Timeouts, and Retries

If a task function rejects/throws, the Scheduler can record the latest error in `taskState.lastRunError`. Subsequent runs still depend on schedule and coordination state. The current API defines cadence, timeout, and task state; it is not a full queue API with retry policies, exponential backoff, priorities, and dead-letter queues.

### 9.1. Logging Errors and Letting the Scheduler Detect Failure

~~~ts
fn: async signal => {
  try {
    await refreshDeploymentInventory({ signal, logger });
  } catch (error) {
    if (signal.aborted) {
      logger.info('Deployment inventory refresh cancelled');
      return;
    }

    logger.error('Deployment inventory refresh failed', {
      error: String(error),
    });

    throw error;
  }
}
~~~

If you log an error without rethrowing, the scheduler may consider the function completed normally. Catch errors only when the plugin can intentionally handle them; if failure must reflect in task state, let the error propagate.

### 9.2. Sizing Timeout to the Workload

Do not set `timeout` equal to the task's average runtime. Account for:

- Maximum expected resource count.
- External API wait times.
- Database latency and connection pool contention.
- Internal retries for brief requests.
- Time needed to flush checkpoints.

The timeout should be long enough for a normal run yet finite so the scheduler can recover if a worker dies.

### 9.3. Retries and Backoff

For transient errors, a plugin can retry small steps within the task using bounded exponential backoff with jitter. For persistent errors, let the invocation fail and wait for the next cadence, or move the work to a queue with an explicit retry policy.

Do not retry indefinitely inside a single invocation, as this holds workers and database locks too long. Do not retry permanent configuration or permission errors such as 401/403 without a credential change.

### 9.4. Avoiding Duplicate Work After Timeout

If a task exceeds `timeout`, the scheduler can release the turn so another worker picks up a new invocation. The old worker might still be waiting on an unresponsive dependency or not yet stopped. That is why timeouts, abort handling, and idempotency must be designed together.

## 10. Triggering and Cancelling Tasks

Scheduler Service exposes a programmatic API:

| Method | Purpose |
| --- | --- |
| `scheduleTask(task)` | Register a task and its schedule |
| `triggerTask(id)` | Trigger a task immediately |
| `cancelTask(id)` | Cancel a running task |
| `getScheduledTasks()` | Retrieve tasks registered on the scheduler instance |
| `createScheduledTaskRunner(schedule)` | Create a scheduled runner without attaching a specific execution function yet |

Manual trigger example:

~~~ts
await scheduler.triggerTask('refresh-deployment-inventory');
~~~

If the task ID is unregistered, `triggerTask` returns a NotFound error. If the task is already running, the scheduler returns Conflict instead of launching an overlapping invocation.

Cancel example:

~~~ts
await scheduler.cancelTask('refresh-deployment-inventory');
~~~

`cancelTask` is valid only while the task is running. If the task does not exist it returns NotFound; if the task is not in the `running` state it returns Conflict. The task function must handle the abort signal to halt ongoing work.

## 11. Scheduler REST API for Operations

Scheduler Service exposes a REST API under each plugin's base URL. This API lets operators inspect state, trigger, or cancel registered tasks.

### 11.1. Listing Tasks

~~~http
GET /api/deployment/.backstage/scheduler/v1/tasks
~~~

Response resembles:

~~~json
{
  "tasks": [
    {
      "taskId": "refresh-deployment-inventory",
      "pluginId": "deployment",
      "scope": "global",
      "settings": {
        "version": 2,
        "cadence": "PT15M",
        "initialDelayDuration": "PT30S",
        "timeoutAfterDuration": "PT10M"
      },
      "taskState": {
        "status": "idle",
        "startsAt": "2026-11-30T02:15:00.000Z",
        "lastRunEndedAt": "2026-11-30T02:00:05.000Z"
      },
      "workerState": {
        "status": "idle"
      }
    }
  ]
}
~~~

This example illustrates structure; timestamps and cadence values depend on actual configuration. Key fields:

| Field | Meaning |
| --- | --- |
| `taskId` | Unique ID within the plugin |
| `pluginId` | Plugin owning the task |
| `scope` | `global` or `local` |
| `settings.cadence` | Registered interval, cron, or manual schedule |
| `settings.initialDelayDuration` | Initial delay if set |
| `settings.timeoutAfterDuration` | Invocation timeout |
| `taskState.status` | `idle` or `running` |
| `taskState.startsAt` | Expected next run time if task has an automatic schedule |
| `taskState.lastRunError` | Error from last run if any |
| `taskState.lastRunEndedAt` | Timestamp when the last run ended |
| `workerState.status` | `initial-wait`, `running`, or `idle` |

When a task is running, `taskState` may include `startedAt` and `timesOutAt`. For manual tasks, `startsAt` is unset because there is no next automatic schedule.

### 11.2. Triggering via REST

~~~http
POST /api/deployment/.backstage/scheduler/v1/tasks/refresh-deployment-inventory/trigger
~~~

No request body is required. The scheduler marks the task ready for a worker to execute; there may be a brief delay before a worker picks it up.

Main responses:

- `200 OK`: trigger accepted.
- `404 Not Found`: task ID is not registered in the plugin.
- `409 Conflict`: task is currently running.

### 11.3. Cancelling via REST

~~~http
POST /api/deployment/.backstage/scheduler/v1/tasks/refresh-deployment-inventory/cancel
~~~

When a task ID contains special characters, encode it as a single path segment using `encodeURIComponent` before building the URL. Main responses:

- `200 OK`: cancel request succeeded.
- `404 Not Found`: no matching task found.
- `409 Conflict`: task is not in the `running` state.

These endpoints are operational tools. Apply backend authentication, authorization, and access controls; do not expose trigger/cancel actions to users without operational responsibilities.

## 12. `createScheduledTaskRunner` for Components Accepting a Schedule

Normally plugins call `scheduler.scheduleTask` providing both schedule and `fn`. Some APIs instead accept a `SchedulerServiceTaskRunner` to decide how to invoke the task while the outer layer defines the schedule.

In that case, use:

~~~ts
const schedule = scheduler.createScheduledTaskRunner({
  frequency: { minutes: 10 },
  initialDelay: { seconds: 3 },
  timeout: { minutes: 15 },
});
~~~

`createScheduledTaskRunner` creates a dormant recurring runner. It can be passed to components like a Search collator, which supplies the task invocation when ready. This separates responsibilities:

- The outer layer decides cadence, initial delay, scope, and timeout.
- The inner layer decides the task function and how work is executed.

This is an advanced pattern, useful when integrating APIs built to accept a scheduler runner. For ordinary plugin scheduled tasks, `scheduleTask` is simpler and easier to read.

## 13. Testing Scheduled Tasks

Backstage provides `mockServices.scheduler` in `@backstage/backend-test-utils`. The mock scheduler lets you test task registration and execution without waiting on real wall-clock time or running a backend cluster.

### 13.1. Testing Task Registration and Triggering

~~~ts
import { mockServices, startTestBackend } from '@backstage/backend-test-utils';
import { deploymentPlugin } from './plugin';

describe('deployment scheduled tasks', () => {
  it('triggers the deployment inventory refresh task', async () => {
    const scheduler = mockServices.scheduler();

    const { server } = await startTestBackend({
      features: [
        deploymentPlugin,
        scheduler.factory(),
      ],
    });

    await scheduler.triggerTask('refresh-deployment-inventory');

    // Verify database or fake API updated by the task.
    // server can be used to call plugin APIs during the test.
  });
});
~~~

By default in `startTestBackend`, the mock scheduler may immediately run registered tasks upon test backend startup if the task does not use a manual trigger or initial delay. This helps test startup behavior, but can make tests harder to control if you want to trigger at an exact point.

### 13.2. Controlling Task Startup

`scheduler.factory` accepts options for testing:

| Option | Meaning |
| --- | --- |
| `skipTaskRunOnStartup` | Do not auto-run tasks immediately on test backend startup |
| `includeManualTasksOnStartup` | Allow processing manual tasks in mock startup behavior |
| `includeInitialDelayedTasksOnStartup` | Allow processing tasks with initial delay in mock startup behavior |

Example:

~~~ts
const scheduler = mockServices.scheduler();

const { server } = await startTestBackend({
  features: [
    deploymentPlugin,
    scheduler.factory({
      skipTaskRunOnStartup: true,
    }),
  ],
});

await scheduler.triggerTask('refresh-deployment-inventory');
~~~

### 13.3. Testing Business Functions Independently

Do not test only that the scheduler called the function. What matters is that business logic behaves properly across varied inputs, provider errors, or abort signals.

Extract the function:

~~~ts
export async function refreshDeploymentInventory(
  options: {
    signal: AbortSignal;
    repository: DeploymentRepository;
    provider: DeploymentProvider;
  },
): Promise<void> {
  const services = await options.repository.listServices();

  for (const service of services) {
    if (options.signal.aborted) {
      return;
    }

    const status = await options.provider.getStatus(
      service.externalId,
      { signal: options.signal },
    );

    await options.repository.upsertStatus(service.name, status);
  }
}
~~~

Tests for the business function can use a fake repository/provider:

~~~ts
it('updates each service status', async () => {
  const controller = new AbortController();
  const repository = createFakeDeploymentRepository([
    { name: 'payment-service', externalId: 'payments-prod' },
  ]);
  const provider = createFakeDeploymentProvider({
    'payments-prod': { status: 'healthy', revision: 'abc123' },
  });

  await refreshDeploymentInventory({
    signal: controller.signal,
    repository,
    provider,
  });

  expect(repository.upsertStatus).toHaveBeenCalledWith(
    'payment-service',
    { status: 'healthy', revision: 'abc123' },
  );
});
~~~

Also test:

- Abort occurring between two batches.
- Provider returning 401/403/429/5xx errors.
- Database write failures.
- Empty input lists.
- One record failing while policy allows continuing with remaining records.
- Repeated runs not creating duplicates.

## 14. Logging, Monitoring, and Operations

Scheduled tasks have no user waiting on a response, so logs and operational state are the main ways to know whether a task is healthy.

### 14.1. Per-Invocation Logging

Each run should log:

- Task ID.
- Start and end timestamps.
- Number of items read/written.
- Processing duration.
- Error count and error categories.
- Outcome: `success`, `partial`, or `failed`.
- Stop reason if an abort signal was received.

Do not log API tokens, authorization headers, secrets, or sensitive data. If logging entity names or external resource IDs, follow portal data policies.

### 14.2. Monitoring Scheduler Status

Use the `GET` tasks REST API to inspect:

- Whether the task was registered after startup.
- Whether the task is `idle` or `running`.
- Whether `startsAt` is set as expected.
- Whether `lastRunEndedAt` is updating.
- Whether `lastRunError` keeps appearing.
- Whether the worker is in `initial-wait`, `running`, or `idle`.

A task having `status: idle` does not mean it has never run; inspect `lastRunEndedAt` and `lastRunError`.

### 14.3. Business Metrics

Beyond scheduler status, plugins should track meaningful metrics:

| Metric/Measurement | Meaning |
| --- | --- |
| Invocation count | Number of times the task ran |
| Duration | Duration of each invocation |
| Success/failure count | Number of successes/failures |
| Items processed | Number of entities/resources handled |
| Last successful run | Timestamp of the most recent successful run |
| Backlog/checkpoint age | Lag of unsynchronized data |

Looking only at `lastRunEndedAt`, a task could run continuously without syncing new data. Therefore also track business outcomes and data lag.

## 15. Multi-Instance Backend Deployment Considerations

Scheduler Service targets distributed tasks across backend instances. For reliable production behavior:

1. Backend instances must share the plugin's logical database and task configuration.
2. Use a persistent database with backup/monitoring; avoid in-memory SQLite in multi-instance environments.
3. Use identical task IDs and schedules across all instances running the same plugin version.
4. Use `global` for tasks operating on shared data.
5. Design idempotently because processes can stop mid-run.
6. Choose timeouts sufficient for the workload without being excessively long.
7. Support `AbortSignal` and controlled shutdowns.
8. Monitor state via APIs and logs.

### 15.1. Rolling Deployments

During rolling updates, old and new backend instances can coexist temporarily. Keep task IDs stable and ensure new versions stay compatible with data/checkpoints written by older versions.

If changing checkpoint formats or business tables:

- Apply backward-compatible migrations during the rolling phase.
- Do not remove old fields while old instances may still be running.
- Avoid changing task IDs solely to force a rerun without understanding stored state.
- Check task state and errors post-deployment.

### 15.2. Multiple Plugins and Databases

Scheduler Service is accessed as a core service, yet tasks are registered per plugin. Each plugin has its own ID namespace; task IDs only need to be unique within that plugin.

Do not query internal scheduler tables with Knex or depend on internal column/schema names. Use `SchedulerService` and public REST APIs to interact with tasks.

## 16. When Not to Use Scheduler Service

| Need | Better-Suited Solution |
| --- | --- |
| Send scheduled emails, periodic syncs | Scheduler Service |
| Refresh Catalog/TechDocs/Search periodically | Scheduler Service |
| Run periodic checks across all services | Scheduler Service |
| Per-user jobs with custom payloads and progress tracking | Database + queue/workflow engine |
| Retries with exponential backoff, dead-letter, and priorities | Queue/workflow engine |
| Long multi-step workflows requiring step resumption | Workflow engine |
| Small request needing an immediate response | Direct HTTP handler/service |
| Local timer solely for one test | Fake clock or test scheduler |

Scheduler Service should orchestrate when recurring jobs execute. Business logic, persistence, and distributed processing remain the plugin's responsibility.

## 17. Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Task missing from GET tasks | Plugin not initialized or `scheduleTask` not called | Check startup logs and `coreServices.scheduler` dependency |
| Task did not run initially | Initial delay, manual frequency, or schedule not yet due | Check settings and `taskState.startsAt` |
| Task runs on every instance | Using `local` scope | Switch to `global` if task touches shared data |
| Task does not run on new instance | Worker still in initial delay or cadence not reached | Check `workerState` and `initialDelay` |
| Task repeatedly times out | Timeout too short or slow dependency | Measure duration, batch work, configure proper timeout |
| Task duplicates data | Non-idempotent side effects or previous worker still running | Use upsert, unique keys, checkpoints, and abort handling |
| Task state shows `lastRunError` | Task function threw/rejected | Read logs and handle provider/database errors |
| `triggerTask` returns NotFound | Wrong ID or plugin did not register task | Check task ID and plugin ID |
| `triggerTask` returns Conflict | Task is currently running | Check status and avoid repeated triggers |
| `cancelTask` returns Conflict | Task is not in `running` state | Check status before cancelling |
| Cancel does not stop immediately | Task ignores `AbortSignal` or dependency lacks abort support | Pass signal to requests and check between batches |
| Instances have differing schedules | Inconsistent config or versions | Compare task settings and deployment configs |
| Task state lost after restart | Database using in-memory or misconfigured persistence | Check production backend database |
| Test task runs before assertions | Mock scheduler ran task on startup | Use manual trigger or `skipTaskRunOnStartup` |

### 17.1. Investigation Order

1. Confirm the backend plugin initialized.
2. Check if the task appears in `GET /.backstage/scheduler/v1/tasks`.
3. Inspect `scope`, `frequency`, `initialDelay`, `timeout`, and worker state.
4. Check `lastRunError` and backend logs.
5. Check network/database/provider dependencies used by the task.
6. Inspect `AbortSignal`, timeouts, and processing duration.
7. Verify idempotency/checkpoints when the task reruns.
8. Trigger manually in a safe environment to isolate the failure.

## 18. Migrating from Legacy Scheduler APIs

Older Backstage projects may still use `TaskScheduler`, `TaskRunner`, or `TaskScheduleDefinition` from `@backstage/backend-tasks`. This package is deprecated, and migration guidance recommends moving to the new backend system and injecting `coreServices.scheduler` from `@backstage/backend-plugin-api`.

| Legacy API | New API |
| --- | --- |
| `TaskScheduler` | `coreServices.scheduler` |
| `TaskRunner` | `SchedulerServiceTaskRunner` |
| `TaskFunction` | `SchedulerServiceTaskFunction` |
| `TaskScheduleDefinition` | `SchedulerServiceTaskScheduleDefinition` |
| `TaskInvocationDefinition` | `SchedulerServiceTaskInvocationDefinition` |

Do not build new plugins on `@backstage/backend-tasks` if your project already uses the new backend system. When migrating, keep the business function intact first, swap the scheduler registration/lifecycle, and then retest scope, cadence, timeout, and cancellation.

## 19. Scheduled Task Design Workflow for DEVOPS_BACKSTAGE

~~~mermaid
flowchart TD
    A["Identify background job"] --> B{"Recurring schedule?"}
    B -->|No| C["Use suitable API or queue"]
    B -->|Yes| D["Choose frequency or cron"]
    D --> E["Choose global/local scope"]
    E --> F["Set initialDelay and timeout"]
    F --> G["Write task function with AbortSignal"]
    G --> H["Design idempotency and checkpoints"]
    H --> I["Register coreServices.scheduler"]
    I --> J["Test with mockServices.scheduler"]
    J --> K["Verify GET tasks and logs"]
    K --> L["Deploy multi-instance and monitor"]
~~~

Recommended steps:

1. Identify the data to sync and its source system.
2. Determine cadence from business SLA; avoid overly frequent schedules if the source has rate limits.
3. Choose `global` for shared inventories/indexes; choose `local` only when each host must run independently.
4. Set `timeout` from measured workloads and add an `initialDelay` if startup load needs staggering.
5. Separate the business function from scheduler registration.
6. Add `AbortSignal`, dependency timeouts, and batch processing.
7. Persist business state/checkpoints with Database Service.
8. Design upserts/idempotency for safe reruns.
9. Test the task using the mock scheduler and fake provider/database.
10. Deploy to staging, inspecting task state, errors, duration, and actual data.
11. Deploy to production with persistent database and monitoring.

## 20. Guided Practice Exercise

Design the `refresh-deployment-inventory` task for DEVOPS_BACKSTAGE:

1. Create a `deployment` backend plugin and inject `coreServices.scheduler`.
2. Register a task running every 15 minutes with `global` scope.
3. Set `initialDelay` to 30 seconds and `timeout` to 10 minutes.
4. Have the task read the list of Components from the business repository.
5. For each Component, call the provider to fetch deployment status.
6. Save results via upsert keyed by entity ref.
7. Save a checkpoint after each batch.
8. Stop when `AbortSignal` is triggered.
9. Log counts of entities read, updated, and failed.
10. Write tests using `mockServices.scheduler` and a fake provider.
11. Trigger the task manually via `scheduler.triggerTask`.
12. Inspect task state via the REST API.
13. Simulate provider failures and timeouts, verifying the next run creates no duplicate records.
14. Run two backend instances in staging and verify `global` does not double execution frequency.

**Expected outcome:** learners can register and operate scheduled tasks in a Backstage backend, choose appropriate cadence/scope/timeout settings, coordinate multiple backend instances, handle cancellation and retries safely, and persist separate business checkpoints in DEVOPS_BACKSTAGE.

## References

- [Backstage – Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/)
- [Backstage – SchedulerService API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerService.html)
- [Backstage – Scheduler Task Schedule Definition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html)
- [Backstage – Scheduler Task Invocation Definition](https://backstage.io/api/next/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskInvocationDefinition.html)
- [Backstage – Scheduler Task Function](https://backstage.io/api/next/types/_backstage_backend-plugin-api.index.SchedulerServiceTaskFunction.html)
- [Backstage – Backend Test Utilities](https://backstage.io/api/stable/interfaces/_backstage_backend-test-utils.index.MockServices.html)
- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage – Release v1.30.0: backend-tasks deprecation](https://backstage.io/docs/releases/v1.30.0-changelog/)
