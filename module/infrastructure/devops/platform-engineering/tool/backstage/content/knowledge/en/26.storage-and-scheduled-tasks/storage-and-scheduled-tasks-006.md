# Configuring Frequency, Timeout, Initial Delay, and Execution Scope

## Learning Objectives

After this lesson in the **Storage and Scheduled Tasks** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Explain the role of Scheduler Service in Backstage backends and how it coordinates periodic tasks across multiple backend instances.
2. Choose an appropriate `frequency` using duration, cron, or manual trigger.
3. Set `timeout` based on execution duration and recovery behavior when a task hangs.
4. Use `initialDelay` to stagger load on backend startup and understand its per-worker limitation.
5. Choose `global` or `local` scope according to the type of resource the task accesses.
6. Read schedule config from `app-config.yaml` and register tasks via `coreServices.scheduler`.
7. Distinguish `scheduleTask` from `createScheduledTaskRunner` in plugins and modules.
8. Understand the relationship between Scheduler Service, database persistence, and task state.
9. Monitor tasks via the Scheduler REST API, trigger, cancel, and test with `mockServices.scheduler`.
10. Design tasks with idempotency, error handling, cancellation, and safe checkpoints.

## 1. Why Does the Backend Need Scheduler Service?

Backstage often needs to run background jobs without waiting for a user to open a page:

- Syncing Users and Groups from an HR Directory.
- Scanning repositories and updating the Software Catalog.
- Collecting cloud resources from AWS, Azure, or GCP.
- Reading TechDocs documentation and building Search indexes.
- Aggregating metrics, costs, or operational reports.
- Cleaning up expired cache data.
- Sending notifications or performing scheduled maintenance tasks.

If each plugin independently uses `setInterval` or a separate cron process, when Backstage runs multiple replicas, every replica may execute the same task simultaneously. A Catalog sync could run repeatedly, a report could be generated multiple times, or source APIs could be over-called.

Scheduler Service provides a mechanism to register and coordinate tasks per plugin. It supports recurring schedules, time limits, startup delays, and coordination scopes across workers.

~~~mermaid
flowchart TD
    PLUGIN["Backend plugin / module"] --> SCHED["Scheduler Service"]
    CONFIG["app-config.yaml<br/>frequency / timeout / initialDelay / scope"] --> SCHED
    SCHED --> STATE["Task state and coordination"]
    STATE --> W1["Backend worker A"]
    STATE --> W2["Backend worker B"]
    STATE --> W3["Backend worker C"]
    W1 --> TASK["Task function"]
    W2 --> TASK
    W3 --> TASK
    TASK --> SOURCE["API / Catalog / Search / Storage"]
    TASK --> DB["Plugin database and checkpoints"]
~~~

Tasks are registered inside backend plugins. The Scheduler selects a worker to execute according to cadence and scope. The task function performs actual work such as calling APIs, processing data, or updating databases.

The Scheduler controls execution timing and state. Business logic, persisted data, checkpoints, and error handling remain the plugin's responsibility.

## 2. Task Schedule Structure

Backstage defines `SchedulerServiceTaskScheduleDefinition` with four main fields:

| Field | Required | Meaning |
| --- | --- | --- |
| `frequency` | Yes | When the task is invoked next |
| `timeout` | Yes | Maximum duration before an invocation is deemed timed out and eligible for retry |
| `initialDelay` | No | Wait interval before each worker's first run |
| `scope` | No | Coordination scope across backend workers |

Example schedule syncing an organization every 30 minutes:

~~~ts
const schedule = {
  frequency: { minutes: 30 },
  timeout: { minutes: 8 },
  initialDelay: { seconds: 45 },
  scope: 'global' as const,
};
~~~

These values are a starting example. Adjust them based on actual runtime, source API rate limits, data volume, and backend replica count.

## 3. Configuring `frequency`

`frequency` determines the cadence the Scheduler uses to schedule the next invocation. It supports durations, cron expressions, and manual triggers.

### 3.1. Using Duration

Use duration when a task should repeat at an interval:

~~~ts
const schedule = {
  frequency: { minutes: 30 },
  timeout: { minutes: 5 },
};
~~~

Common forms:

| Config | Meaning |
| --- | --- |
| `{ seconds: 30 }` | Every 30 seconds |
| `{ minutes: 5 }` | Every 5 minutes |
| `{ minutes: 30 }` | Every 30 minutes |
| `{ hours: 2 }` | Every 2 hours |
| `{ days: 1 }` | Every day |

Duration objects are readable and fit TypeScript configs. In `app-config`, plugins may also support human durations or ISO duration strings via the schedule parser.

### 3.2. Using Cron Expressions

Cron fits tasks that must run at specific calendar times:

~~~yaml
schedule:
  frequency:
    cron: "0 2 * * *"
  timeout:
    minutes: 20
  scope: global
~~~

This example represents running daily at 02:00 using a five-field cron expression. The Scheduler API also notes cron expressions can include a seconds field depending on supported formats.

Some cron examples:

| Expression | Meaning |
| --- | --- |
| `0 * * * *` | Top of every hour |
| `0 2 * * *` | Daily at 02:00 |
| `30 1 * * 1` | Every Monday at 01:30 |
| `0 0 1 * *` | 00:00 on the first day of every month |

When using cron, check the backend environment's timezone and verify actual run times in staging. Do not assume cron always runs in the timezone of a user viewing the portal.

### 3.3. Using Manual Triggers

You can register a task without automatic scheduled runs:

~~~yaml
schedule:
  frequency:
    trigger: manual
  timeout:
    minutes: 15
  scope: global
~~~

Manual triggers are useful for:

- Operator-initiated data synchronization.
- Migration tasks requiring deliberate operator activation.
- Index rebuilds after major changes.
- Support or incident remediation tasks.

The task must still be registered and have a task ID. It runs only when invoked via `SchedulerService.triggerTask` or the trigger REST API.

### 3.4. Frequency Is Not a Real-Time Clock

The Scheduler tries to avoid overlapping invocations and adhere to the declared cadence, but execution timing is best-effort.

If a task takes 12 minutes while `frequency` is 10 minutes and `timeout` has not expired, the next run may wait until the current run finishes. Therefore, do not design business logic that relies on tasks starting at exact-second boundaries.

If a task must react nearly in real time to events, consider an event bus or message queue. Scheduler is better suited for polling, reconciliation, indexing, and batch work.

## 4. Configuring `timeout`

`timeout` is the maximum duration for a single invocation before the Scheduler considers it timed out and releases it so a new invocation can execute, potentially on another worker.

Example:

~~~ts
const schedule = {
  frequency: { minutes: 30 },
  timeout: { minutes: 8 },
};
~~~

### 4.1. Choosing Timeout Based on Execution Time

Do not pick a timeout based solely on average runtime. Measure runtime under large-dataset and slow-API conditions.

A practical approach:

1. Measure runtime in staging with near-production data.
2. Collect p50, p95, and p99 durations.
3. Set `timeout` above normal p95/p99 duration with a safety margin.
4. Set individual limits for external API requests.
5. Monitor timeouts and refine based on real metrics.

For example, a sync normally takes 2 minutes, with p99 at 5 minutes. An 8-minute timeout is a reasonable starting point. If the data source grows several-fold, re-measure.

### 4.2. Timeout Does Not Kill Running Operations

When an invocation exceeds `timeout`, the Scheduler releases the task so another run can be claimed. That does not guarantee every promise, HTTP request, or database operation in the old process stopped automatically.

Therefore:

- Set explicit timeouts on HTTP requests and database queries.
- Use `AbortSignal` when a task is asked to cancel or the worker stops.
- Check the signal across long-running processing points.
- Design write operations to be idempotent.
- Use locks or unique constraints if two invocations could update the same resource concurrently.
- Avoid side effects that cannot be safely repeated.

If an old invocation keeps running after the Scheduler releases the timeout, a new invocation can start on another worker. Your task must tolerate that situation.

### 4.3. Timeout and Retries

Failed or timed-out tasks may be retried by the Scheduler according to state and cadence. Do not assume retries always happen immediately or on the same worker.

The task function should:

- Log errors with task ID and correlation ID.
- Throw errors when work is incomplete so the failure state is recorded.
- Not report success after partial processing.
- Use checkpoints to resume from a safe position on long tasks.
- Avoid duplicating data or notifications on reruns.

Do not catch an error, log it, and simply return if the system needs to know the invocation failed. If an error was handled and the task truly succeeded per policy, explicitly record that outcome.

## 5. Configuring `initialDelay`

`initialDelay` is how long a worker waits before its first invocation after starting up.

Example:

~~~yaml
schedule:
  frequency:
    minutes: 30
  timeout:
    minutes: 8
  initialDelay:
    seconds: 45
  scope: global
~~~

Initial delay helps when a backend has just started and needs time to:

- Establish database connections.
- Initialize caches or clients.
- Complete warm-up.
- Stagger heavy batch jobs so they do not all start simultaneously.
- Wait for internal dependencies to become ready.

### 5.1. `initialDelay` Is Per-Worker

This is important to understand accurately: `initialDelay` applies to each worker, not as a cluster-wide pause.

Suppose Backstage has three backend replicas:

- Worker A has been running steadily.
- Worker B just deployed and is in its initial delay.
- Worker C also just deployed and is in its initial delay.

If the task uses `global` scope, Worker A can still execute the task while B and C are waiting. Initial delay does not stop other workers from continuing processing.

If you need to pause a task across the whole system during maintenance, use a dedicated disable/maintenance mechanism or controlled schedule change. Do not use `initialDelay` as a global pause switch.

### 5.2. When Is `initialDelay` Unnecessary?

If a task is lightweight, has no warm-up dependencies, and adds negligible startup load, you can omit `initialDelay`. When omitted, the first run occurs as soon as cadence allows.

Do not set an overly long `initialDelay` just to mask dependency initialization failures. If an API or database is not ready yet, handle retries and readiness properly.

## 6. Choosing Scope: `global` or `local`

`scope` determines concurrency control boundaries across workers.

| Scope | Behavior |
| --- | --- |
| **`global`** (default) | Scheduler coordinates across backend hosts so only one worker runs the task at a time per cadence. |
| **`local`** | Each backend host runs the task on its own cadence. No lock coordination between hosts. |

### 6.1. `global` Scope

When `scope` is `global` or omitted:

- The Scheduler attempts to ensure only one worker host runs the task at a time.
- Scaling backend replicas does not multiply task execution frequency per cadence.
- The selected worker may vary between runs.
- Suitable for tasks accessing shared resources.

Examples:

- Syncing Catalog from GitHub.
- Importing Users/Groups from HR.
- Rebuilding a shared Search index.
- Generating organization-wide summary reports.
- Cleaning up shared database records.

~~~ts
await scheduler.scheduleTask({
  id: 'refresh-software-catalog',
  frequency: { minutes: 30 },
  timeout: { minutes: 10 },
  scope: 'global',
  fn: async () => {
    await refreshCatalogFromSources();
  },
});
~~~

### 6.2. `local` Scope

When `scope` is `local`:

- Each backend host executes the task on its own cadence.
- No concurrency control exists across hosts.
- The Scheduler prevents overlapping invocations within the same worker.
- With multiple replicas, total invocations grow with the number of hosts.

For example, with three backend replicas and a 10-minute frequency, a `local` task can run on all three hosts in each cycle. If the task writes to the same shared record, duplicate updates or conflicts may occur.

`local` fits work strictly tied to each instance, such as:

- Refreshing an in-memory cache on each host.
- Checking local process state.
- Cleaning temporary files residing only on that host's disk.
- Work that must execute separately on every worker.

~~~ts
await scheduler.scheduleTask({
  id: 'refresh-local-cache',
  frequency: { minutes: 5 },
  timeout: { minutes: 2 },
  scope: 'local',
  fn: async () => {
    await refreshThisWorkerCache();
  },
});
~~~

### 6.3. Comparing `global` and `local`

| Criterion | `global` | `local` |
| --- | --- | --- |
| Cross-host coordination | Yes | No |
| Workers running per cadence | One worker at a time | Every host |
| Cross-host overlap prevention | Yes | No |
| Same-host overlap prevention | Yes | Yes |
| Tasks updating shared resources | Suitable | Requires custom idempotency/locking |
| Host-specific caches | Usually unnecessary | Suitable |
| Impact of scaling replicas | Does not increase overall runs per cadence | Runs scale with host count |

### 6.4. Do Not Confuse Task Scope with Service Scope

Backstage also has the concept of backend service scope:

- Plugin-scoped service: each plugin gets its own service instance.
- Root-scoped service: a service instance is shared at the backend level.

That is dependency injection scope. It differs from task scope:

- Scheduler task scope (`global`/`local`) governs how workers coordinate.
- Backend service scope (`plugin`/`root`) governs how service instances are created and shared.

For example, `coreServices.scheduler` is a service plugins depend on; tasks registered through that service can still use either `global` or `local` scope.

## 7. Storing Schedule Configuration in `app-config.yaml`

Plugins typically read schedules from `app-config` so each environment can use a different cadence.

Example configuration for an org-sync plugin:

~~~yaml
orgSync:
  schedule:
    frequency:
      minutes: 30
    timeout:
      minutes: 8
    initialDelay:
      seconds: 45
    scope: global
~~~

Production may sync every 30 minutes, while staging runs every 60 minutes:

~~~yaml
orgSync:
  schedule:
    frequency:
      minutes: 30
    timeout:
      minutes: 8
    initialDelay:
      seconds: 45
    scope: global
~~~

~~~yaml
# app-config.staging.yaml
orgSync:
  schedule:
    frequency:
      hours: 1
    timeout:
      minutes: 8
    initialDelay:
      seconds: 60
    scope: global
~~~

Config files are merged in Backstage's load order. Verify start/deployment commands load `app-config.yaml` and `app-config.staging.yaml` as intended.

### 7.1. Reading Schedules with the Config Parser

Backstage provides `readSchedulerServiceTaskScheduleDefinitionFromConfig` to convert a `Config` object into a schedule definition.

~~~ts
import {
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';

const schedule = readSchedulerServiceTaskScheduleDefinitionFromConfig(
  config.getConfig('orgSync.schedule'),
);
~~~

Use Backstage's parser to handle duration, cron, and scope formats per the Scheduler Service contract. Avoid writing custom duration string parsing logic.

### 7.2. Setting Default Values

You can allow operators to omit the schedule and fall back to defaults:

~~~ts
import {
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 30 },
  timeout: { minutes: 8 },
  initialDelay: { seconds: 45 },
  scope: 'global' as const,
};

const schedule = config.has('orgSync.schedule')
  ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
      config.getConfig('orgSync.schedule'),
    )
  : DEFAULT_SCHEDULE;
~~~

Keep defaults aligned with data source characteristics. A job syncing large repositories may need a longer timeout than a cache-cleanup job.

### 7.3. Declaring a Config Schema

A plugin package can declare `config.d.ts` to describe supported keys. Schemas tell operators:

- Whether `frequency` is duration, cron, or manual.
- Whether `timeout` is required.
- Whether `initialDelay` is optional.
- That `scope` accepts only `global` or `local`.
- Which config belongs to which plugin.

After adding a config schema, run the following command in the Backstage workspace to generate the application's config documentation:

~~~bash
yarn backstage-cli config:docs
~~~

Inspect the output to ensure new keys are discovered and do not collide with other plugins' configs.

## 8. Registering Tasks with `SchedulerService`

The new backend system provides Scheduler Service via `coreServices.scheduler`.

Example plugin registering a task:

~~~ts
import {
  coreServices,
  createBackendPlugin,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';

export const orgSyncPlugin = createBackendPlugin({
  pluginId: 'org-sync',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
      },
      async init({ config, logger, scheduler }) {
        const schedule = config.has('orgSync.schedule')
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
              config.getConfig('orgSync.schedule'),
            )
          : {
              frequency: { minutes: 30 },
              timeout: { minutes: 8 },
              initialDelay: { seconds: 45 },
              scope: 'global' as const,
            };

        await scheduler.scheduleTask({
          ...schedule,
          id: 'refresh-directory',
          fn: async signal => {
            logger.info('Starting organization directory refresh');
            await refreshDirectory({ signal });
            logger.info('Organization directory refresh completed');
          },
        });
      },
    });
  },
});
~~~

Task IDs must be unique within the plugin. If a plugin has multiple tasks, use descriptive IDs such as `refresh-directory`, `cleanup-expired-records`, or `rebuild-report`.

### 8.1. Passing `AbortSignal` into the Work

A scheduler task function can receive an `AbortSignal`. When triggered, the task should stop work as soon as possible.

Example with `fetch`:

~~~ts
async function refreshDirectory(options: {
  signal: AbortSignal;
}) {
  const response = await fetch(
    'https://directory.example.internal/api/users',
    { signal: options.signal },
  );

  if (!response.ok) {
    throw new Error(
      'Directory API returned HTTP ' + response.status,
    );
  }

  const users = await response.json();
  await saveUsers(users);
}
~~~

The signal helps the task respond to cancellation requests or worker shutdown. Additionally, set timeouts on HTTP clients, database queries, and external dependencies. Do not rely solely on Scheduler's timeout to halt every operation.

### 8.2. When to Use `createScheduledTaskRunner`?

Some plugins do not register the task function directly. The plugin creates a `SchedulerServiceTaskRunner` and passes the runner to an inner component.

Example:

~~~ts
const taskRunner = scheduler.createScheduledTaskRunner(schedule);

await taskRunner.run({
  id: 'refresh-directory',
  fn: async () => {
    await refreshDirectory();
  },
});
~~~

`createScheduledTaskRunner` creates a dormant recurring runner. The inner component calls `run` to bind the task ID and execution function.

This pattern fits:

- Catalog Entity Providers.
- Search Collators.
- Components receiving schedules from external modules.
- Multi-instance providers where each instance needs its own schedule.

If a plugin has a single straightforward task, `scheduler.scheduleTask` is usually clearer because it accepts both schedule and function in one call.

## 9. Scheduler and Database Persistence

The Scheduler is not merely an in-RAM timer. To coordinate tasks across multiple backend hosts, Scheduler Service must store and coordinate task state.

Backend Scheduler Service creates tables prefixed with `backstage_backend_tasks__` inside the system's logical database. These tables belong to scheduler infrastructure; do not manually alter their schema or delete records via SQL without understanding the impact.

### 9.1. Using a Persistent Database in Production

If `backend.database` is not configured, Backstage may use in-memory SQLite per plugin. Data in that database is lost on service restart.

That works for local development, but is not an option for multi-replica production environments needing shared task state.

In production:

- Configure a persistent database for the backend.
- Backend replicas must access the same database system aligned with the deployment architecture.
- Verify connectivity and permissions to create/read/update scheduler tables.
- Monitor database latency and connection pools.
- Back up per general database policy.
- Do not edit scheduler tables directly to change `frequency` or `scope`; use `app-config` and Scheduler APIs.

### 9.2. Scheduler State Differs from Business State

The Scheduler manages task execution state and scheduling. It does not automatically store all business data processed by the task.

For example, a task syncing 500,000 records may need to store:

- Current cursor or page being processed.
- Timestamp of the last successful sync.
- ID of the last processed event.
- Per-batch checkpoints.
- Idempotency keys.
- Outcomes or errors per batch.

That information belongs in the plugin's database or storage. If a task restarts midway, the plugin can resume from the checkpoint without reprocessing everything.

### 9.3. Do Not Store Large Data in Scheduler Settings

Schedule settings only describe how to run, such as cadence, initial delay, and timeout. Do not place large payloads, lists of thousands of IDs, or sensitive data into schedule config.

Store payloads/checkpoints in the plugin's database or source system. The schedule serves solely to control execution timing.

## 10. Triggering and Cancelling Tasks

Scheduler Service provides APIs to inspect and control registered tasks.

### 10.1. Listing Tasks

REST endpoint:

~~~http
GET /api/<pluginId>/.backstage/scheduler/v1/tasks
~~~

Example for Catalog:

~~~http
GET /api/catalog/.backstage/scheduler/v1/tasks
~~~

The response may contain:

| Field | Meaning |
| --- | --- |
| `taskId` | ID of the task within the plugin |
| `pluginId` | Plugin that registered the task |
| `scope` | `global` or `local` |
| `settings` | Cadence, initial delay, timeout, and settings version |
| `taskState` | Task status, previous run, and next run time |
| `workerState` | Status of the worker managing the task |

Common statuses:

- `taskState.status`: `idle` or `running`.
- `workerState.status`: `initial-wait`, `running`, or `idle`.
- `lastRunError`: error from the previous run if any.
- `lastRunEndedAt`: timestamp when the previous run ended.
- `startsAt`: timestamp when the task is next scheduled to run while idle.
- `timesOutAt`: timestamp when the current invocation is considered timed out.

### 10.2. Triggering a Task Immediately

You can call `SchedulerService.triggerTask`:

~~~ts
await scheduler.triggerTask('refresh-directory');
~~~

Or use the REST endpoint:

~~~http
POST /api/<pluginId>/.backstage/scheduler/v1/tasks/<taskId>/trigger
~~~

Example:

~~~http
POST /api/org-sync/.backstage/scheduler/v1/tasks/refresh-directory/trigger
~~~

The Scheduler queues the task to run early instead of waiting for the next cadence. A worker may take a short time to pick up the task. If the task does not exist, the endpoint returns `404`; if the task is running, it may return `409 Conflict`.

### 10.3. Cancelling a Running Task

`SchedulerService` provides `cancelTask`:

~~~ts
await scheduler.cancelTask('refresh-directory');
~~~

REST endpoint:

~~~http
POST /api/<pluginId>/.backstage/scheduler/v1/tasks/<taskId>/cancel
~~~

The task must honor `AbortSignal` to stop work. Ensure requests, loops, and long processing steps respond to cancellation.

Cancel applies only to running tasks. If the task does not exist or is not in the `running` state, the Scheduler may return `NotFoundError` or `ConflictError`.

### 10.4. Securing the Scheduler REST API

The REST API can trigger or cancel backend jobs. Do not expose these endpoints to users lacking operational permissions.

- Use appropriate backend authentication.
- Restrict trigger/cancel permissions to operational roles.
- Do not place trigger endpoints in public UIs without permission policies.
- Record audit logs for manual trigger/cancel operations.
- Never pass secrets or sensitive payloads in URLs.

## 11. Testing Scheduled Tasks

Backstage provides `mockServices.scheduler` from `@backstage/backend-test-utils`.

The mock scheduler often runs tasks immediately when registered, except tasks using `manual` trigger or `initialDelay`. Therefore, tests should explicitly specify intended behavior.

### 11.1. Triggering Tasks in Tests

~~~ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';

describe('scheduled organization sync', () => {
  it('runs when manually triggered', async () => {
    const scheduler = mockServices.scheduler();

    const { server } = await startTestBackend({
      features: [scheduler.factory()],
    });

    await scheduler.triggerTask('refresh-directory');

    // Verify updated data or state.
    // For example: call test API or assert against a mock repository.
  });
});
~~~

This is an illustrative skeleton. In real tests, register the plugin containing the task in the test backend and inject the mock scheduler into the plugin.

### 11.2. Test Cases to Cover

| Case | Expected Outcome |
| --- | --- |
| Task registered | Task appears in scheduler task list |
| Frequency is duration | Task has correct cadence |
| Frequency is cron | Task is parsed and scheduled per expression |
| Manual trigger | Task does not auto-run on a cadence |
| Initial delay | Worker waits before first invocation |
| `global` scope | Test verifies single invocation per coordinator |
| `local` scope | Test verifies per-worker behavior in multi-instance tests |
| Task completes | `taskState` transitions back to `idle` |
| Task throws error | `lastRunError` is recorded |
| Task exceeds timeout | Scheduler permits new invocation per timeout policy |
| Task cancelled | Task honors `AbortSignal` and stops safely |
| Task restarts | Checkpoint resumes processing without duplicate side effects |

### 11.3. Avoiding `sleep` in Unit Tests

Do not wait 30 minutes or use long `setTimeout` delays to test cadence. Use the mock scheduler and `triggerTask` to control execution timing.

For integration tests verifying cron parsing or distributed locking, isolate them into dedicated tests with appropriate environments and databases.

## 12. Choosing Schedules by Workload Type

The table below serves as a starting point for discussion, not a universal default:

| Task | Suggested Frequency | Suggested Timeout | Suggested Scope |
| --- | --- | --- | --- |
| HR User/Group sync | 30–60 minutes | 5–10 minutes | `global` |
| GitHub repository discovery | 30–60 minutes | 5–15 minutes | `global` |
| Large Catalog ingestion | 15–60 minutes | Based on actual runtime | `global` |
| Search index rebuild | 1–6 hours | 15–45 minutes | `global` |
| Daily cost report | Daily cron | 10–30 minutes | `global` |
| In-memory cache cleanup | 5–15 minutes | 1–3 minutes | `local` |
| Host temporary file check | 10–30 minutes | 1–5 minutes | `local` |
| Manual migration or rebuild | `manual` | Based on volume | `global` |

### 12.1. Sizing Frequency by Freshness

If source data changes hourly and developers need updates within 30 minutes, a 15–20 minute frequency can be a starting point. Account for processing time, API latency, and delay before a worker picks up the task.

Do not set `frequency` too short if the source has rate limits or the task consumes heavy resources.

### 12.2. Avoiding Simultaneous Spikes of Heavy Tasks

If many plugins all run at minute 00, they can cause spikes in database and source API load.

Use `initialDelay` to stagger initial runs, pick different cron minutes, or vary frequencies. Monitor aggregate backend load rather than optimizing one plugin in isolation.

### 12.3. When a Task Takes Longer Than `frequency`

If a task takes 25 minutes to finish while `frequency` is 10 minutes, the Scheduler does not launch a new overlapping invocation while the prior run is still within its timeout. The next run will be delayed. If `timeout` is 15 minutes, the task may be released after 15 minutes and a new invocation can be picked up by another worker.

Consider increasing `timeout`, reducing batch size, breaking the task into steps, or using a queue/incremental processing if the work is too long.

## 13. Common Design Mistakes

### 13.1. Using `local` Scope for Shared Data

With four replicas, a `local` task can run four times per cadence. If the task sends notifications, creates invoices, or updates shared data, users may receive duplicate outcomes.

Use `global` for shared work, or add idempotency keys/business locking if per-host execution is strictly necessary.

### 13.2. Setting Timeout Below Normal Runtime

Tasks that repeatedly time out may be released and retried while previous invocations have not fully stopped. This increases load and can cause duplicate side effects.

Measure actual runtime and choose a timeout with headroom.

### 13.3. Using `initialDelay` as a Global Pause

Initial delay applies only to the starting worker. Other workers may continue running the task.

Use a maintenance flag or task administration mechanism when needing to pause the entire system.

### 13.4. Swallowing Errors and Returning Success

If a task catches an error and returns normally, the scheduler may assume the invocation succeeded even though data was not synced.

Only catch errors when you can resolve them completely. If retry is needed, let the error be recorded or implement bounded retries with explicit status tracking.

### 13.5. Non-Idempotent Tasks

A task can rerun after a timeout, restart, or manual trigger. If every run creates a new record without checking a business ID, data will be duplicated.

Use stable IDs, upserts, unique constraints, event IDs, or idempotency keys so the same work can rerun safely.

### 13.6. Relying on In-Memory State

Variables in RAM vanish when a worker restarts and are not shared across replicas. Never store cursors, checkpoints, or critical business state solely in global variables.

Use the plugin's database or persistent storage if work must resume after restarts.

## 14. Monitoring and Troubleshooting

### 14.1. Metrics to Monitor

- Task duration and p95/p99 runtime.
- Last successful run.
- `lastRunError` and consecutive failure count.
- Count of running vs. idle tasks.
- Next scheduled run timestamp.
- Timeout/cancellation counts.
- Database latency and connection errors.
- Source API rate limits.
- Lag between source data changes and Backstage updates.

A task with a 10-minute frequency whose last successful run was 5 hours ago is an operational signal requiring investigation.

### 14.2. Troubleshooting Table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Task never runs | Plugin did not register task or module not loaded | Check backend startup logs and task list |
| Task runs immediately on startup | No `initialDelay` declared | Add `initialDelay` if startup load needs staggering |
| Task runs multiple times across hosts | `local` scope | Change to `global` if task updates shared resources |
| Task runs slower than frequency | Long runtime or timeout not reached | Measure duration, increase timeout, or batch work |
| Task times out repeatedly | Low timeout or slow dependency | Measure API/DB latency and set appropriate timeout |
| Task repeats side effects | Non-idempotent task or `local` scope | Add idempotency/unique keys or use `global` |
| Task fails to run after restart | Database state/connection error or config not loaded | Check `backend.database` and scheduler logs |
| Manual trigger returns 404 | Wrong task ID or plugin didn't register task | Check task list and plugin ID |
| Manual trigger returns 409 | Task is currently running | Wait for completion or check state before triggering |
| Cancel does not stop immediately | Worker hasn't received cancel or function ignores signal | Handle `AbortSignal` inside task |
| Inconsistent task state | Database coordination issue or hung invocation | Check DB, timeouts, and worker liveness |
| Task misses expected cron schedule | Wrong cron expression or timezone | Verify expression and runtime environment |
| Task loses checkpoints | Progress kept only in memory | Persist checkpoints in plugin database |
| All heavy tasks run simultaneously | Overlapping cadences | Stagger cron/frequency and `initialDelay` |

### 14.3. Inspecting Status via REST API

Start with the task list endpoint:

~~~http
GET /api/catalog/.backstage/scheduler/v1/tasks
~~~

Look for task ID, plugin ID, scope, settings, `taskState`, and `workerState`. Check `lastRunError`, `startsAt`, and `timesOutAt` to determine whether the task is waiting, running, or failed.

To test-run a task, use the trigger endpoint after confirming it is not already running. Do not trigger repeatedly because the endpoint may return Conflict while an invocation is active.

### 14.4. Checking the Database

If multiple tasks experience coordination errors simultaneously:

- Verify the backend database is reachable.
- Check connection pools and timeouts.
- Check permissions to create/read/update scheduler tables.
- Verify backend replicas point to the same logical database.
- Check database failover and network latency.
- Do not manually edit scheduler tables to force task state.

If using in-memory SQLite, task state may be lost on restart and it is unsuitable for multi-replica backend clusters needing durable coordination.

## 15. Practice Exercise for DEVOPS_BACKSTAGE

Platform Engineering needs to sync Users/Groups from an HR Directory every 30 minutes. The job runs across three backend replicas and updates shared Catalog data.

Configure and test the task:

1. Create a backend plugin or module depending on `coreServices.scheduler`.
2. Register task ID `refresh-directory`.
3. Read the schedule from `orgSync.schedule` in `app-config.yaml`.
4. Configure a 30-minute `frequency`, 8-minute `timeout`, and 45-second `initialDelay`.
5. Set `scope` to `global` so only one worker executes per cycle.
6. Pass `AbortSignal` into the HR Directory HTTP request.
7. Save checkpoints if the API requires reading multiple pages.
8. Use upserts or stable IDs so the task can rerun safely.
9. Use `mockServices.scheduler` to trigger the task in tests.
10. Verify the task appears in `GET /api/org-sync/.backstage/scheduler/v1/tasks`.
11. Trigger manually once and inspect the result.
12. Simulate the API returning 500 and verify the error is recorded.
13. Simulate a timeout and check that rerunning does not duplicate data.
14. Switch `scope` to `local` in a multi-replica test environment and observe invocation counts.
15. Restore `global` scope and confirm only one worker executes per cadence.
16. Verify persistent database storage and task state after restarting the backend.

**Reference takeaways:**

- `frequency` is a best-effort cadence, not real-time execution.
- `timeout` releases an invocation after the limit; it does not replace API/database timeouts.
- `initialDelay` applies per worker.
- `global` coordinates across hosts; `local` runs on every host.
- Default scope is `global`.
- Task IDs are unique within a plugin.
- Scheduler REST API is used to inspect, trigger, and cancel tasks.
- Tasks must respect `AbortSignal` and idempotency.
- Business checkpoints belong in the plugin database, not schedule settings.
- Multi-replica production needs a persistent shared database per deployment architecture.

## 16. Production Checklist

- [ ] Task has a clear purpose and owner.
- [ ] Task ID is unique within the plugin.
- [ ] Frequency matches freshness requirements and source load limits.
- [ ] Cron expressions are verified against deployment timezone.
- [ ] Timeout exceeds normal runtime with safety headroom.
- [ ] HTTP/database timeouts are configured independently.
- [ ] Task can stop upon receiving `AbortSignal`.
- [ ] Task is idempotent or prevents duplicate side effects.
- [ ] `initialDelay` is used to stagger per-worker startup load.
- [ ] `global`/`local` scope matches the resources accessed.
- [ ] Task scope is not confused with backend service scope.
- [ ] Schedules are parsed using Backstage's parser.
- [ ] Config schema is declared and documented.
- [ ] Production database is persistent and sized for replica count.
- [ ] Checkpoints and business state are stored in plugin storage.
- [ ] Manual trigger/cancel endpoints are access-controlled.
- [ ] Tests exist using `mockServices.scheduler`.
- [ ] Monitoring covers `lastRunError`, duration, and last successful run.
- [ ] Alerts exist for consecutive failures or stale runs.
- [ ] Contingency plan exists for data source or database outages.

## 17. Key Takeaways

- Scheduler Service coordinates background tasks for backend plugins.
- `frequency` supports durations, cron, and manual triggers.
- `frequency` is best-effort; long-running tasks can delay subsequent runs.
- `timeout` defines when an invocation is considered timed out and eligible for retry.
- Timeout does not replace dedicated API or database timeouts.
- `initialDelay` is a per-worker delay, not a global pause.
- `global` scope coordinates tasks across backend hosts and is the default.
- `local` scope runs tasks on every host without cross-host lock coordination.
- Task IDs are unique within a plugin.
- `scheduleTask` fits direct tasks; `createScheduledTaskRunner` fits passing schedules into providers/collators.
- Scheduler stores coordination state; plugins must store checkpoints and business data themselves.
- Use a persistent database in multi-replica production.
- Use `mockServices.scheduler`, the REST API, and monitoring for testing and operations.
- Tasks must be idempotent, handle errors, and respond to cancellation.

## References

1. [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/) — `scheduleTask`, REST API, task state, trigger, cancel, and testing.
2. [Backstage — SchedulerServiceTaskScheduleDefinition API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html) — `frequency`, `timeout`, `initialDelay`, and `scope`.
3. [Backstage — SchedulerService API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerService.html) — `scheduleTask`, `createScheduledTaskRunner`, `triggerTask`, and `cancelTask`.
4. [Backstage — SchedulerServiceTaskInvocationDefinition API](https://backstage.io/api/next/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskInvocationDefinition.html) — task ID, function, and `AbortSignal`.
5. [Backstage — SchedulerServiceTaskFunction API](https://backstage.io/api/next/types/_backstage_backend-plugin-api.index.SchedulerServiceTaskFunction.html) — handling `AbortSignal` in task functions.
6. [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/) — `coreServices`, service dependency injection, and plugin/root service scope.
7. [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/) — registering Scheduler Service in backend plugins and modules.
8. [Backstage — Database Service](https://backstage.io/docs/backend-system/core-services/database/) — database persistence, in-memory SQLite, and connection pool configuration.
9. [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/) — `app-config`, environment overrides, and config merging.
10. [Backstage — Integrating Search into a Plugin](https://backstage.io/docs/plugins/integrating-search-into-plugins/) — using `createScheduledTaskRunner` to schedule Search collators.
11. [Backstage — Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/) — using scheduler for Catalog Entity Providers.
12. [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/) — `frequency`, `timeout`, and `initialDelay` examples for Search indexing.
