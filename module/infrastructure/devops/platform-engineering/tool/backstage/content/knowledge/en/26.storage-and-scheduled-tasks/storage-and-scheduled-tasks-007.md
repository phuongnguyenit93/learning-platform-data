# Coordinating Scheduled Tasks Across Multiple Backend Replicas

## Lesson Objectives

After this lesson, you will be able to:

- Explain why each backend replica should not independently run a copy of the same shared task.
- Distinguish Backstage's Scheduler Service from per-process cron timers and Kubernetes CronJobs.
- Choose `scope: global` or `scope: local` based on workload scope.
- Configure task IDs, frequencies, `initialDelay`, and `timeout` appropriately when scaling the backend.
- Understand how replicas coordinate through shared resources, especially the database.
- Design idempotent tasks to handle retries, timeouts, crashes, and rolling deployments.
- Monitor, trigger, cancel, and test scheduled tasks.
- Apply these principles to Catalog sync, Search indexing, and the Runbooks plugin in DEVOPS_BACKSTAGE.

## 1. The Problem When the Backend Runs Multiple Replicas

When DEVOPS_BACKSTAGE runs a single backend process, periodic code executes as expected. For example, a Runbooks plugin fetches a documentation index every 15 minutes; Catalog syncs entities; Search rebuilds indexes; another job sends notifications or cleans up stale data.

When deploying the backend with multiple replicas behind a load balancer, every replica runs the exact same code. If each process uses its own `setInterval` or local cron timer, the same task can run concurrently across all replicas.

Suppose three replicas are deployed:

```mermaid
flowchart TD
    LB[Load balancer] --> A[Backend replica 1]
    LB --> B[Backend replica 2]
    LB --> C[Backend replica 3]
    A --> T1[Local timer: sync runbooks]
    B --> T2[Local timer: sync runbooks]
    C --> T3[Local timer: sync runbooks]
    T1 --> R[Shared repository / Catalog API]
    T2 --> R
    T3 --> R
```

If each replica runs once every 15 minutes, the system may generate three sync runs instead of one. The consequences depend on the workload:

- Repeatedly calling GitHub/GitLab APIs, exhausting rate limits.
- Concurrently writing to the database or search index, causing contention and extra load.
- Sending the same email or notification multiple times.
- Concurrently creating resources or triggering deployments, resulting in duplicate side effects.
- Competing runs overwriting newer results with stale results.

Increasing replica count is meant to increase request capacity and fault tolerance. It does not mean every batch job should multiply its execution count by the replica count.

## 2. How Does Scheduler Service Coordinate Work?

Backstage provides Scheduler Service for scheduled tasks requiring coordination across multiple instances of a backend plugin. The Scheduler is scoped per plugin and coordinates execution across workers.

In a horizontally scaled deployment, Backstage replicas share an external database. Backend plugins use this shared database to share state and coordinate work. The Scheduler uses the platform's coordination mechanism to select a worker to run a task according to its configured scope.

```mermaid
flowchart TD
    A[Backend replica 1] --> S[Scheduler Service]
    B[Backend replica 2] --> S
    C[Backend replica 3] --> S
    S <--> DB[(Shared database)]
    S --> W[Selected worker on one replica]
    W --> JOB[Task function]
    JOB --> EXT[Shared resource / external API]
```

The diagram illustrates the coordination concept. Each replica runs its own scheduler worker, yet global tasks are coordinated so only one worker executes at a time under normal operating conditions. Which worker runs may change between invocations; no single fixed pod is required to stay the leader.

### 2.1. Infrastructure Requirements for Horizontal Scaling

With identical multiple replicas, ensure:

- All replicas connect to the same external database or shared database cluster.
- The database has availability and connection capacity sized for the replica count.
- Replicas run the same scheduler configuration and application version within rolling deployment bounds.
- Every replica has access to the same data sources, secrets, and services required by tasks.
- External cache/search services are shared when plugins require consistent state.

Do not use SQLite or per-container local database files in a deployment needing task coordination across multiple replicas. Each replica would have isolated state and could not coordinate through the same database.

### 2.2. Scheduler Is Not Application-Wide Leader Election

The Scheduler coordinates individual tasks by ID and scope. It does not elect a single leader for the entire Backstage deployment forcing all plugins to execute on that node.

For a `global` task, the worker might be replica 1 on one run and replica 3 on the next. For a `local` task, every replica can execute its own run. Choose `scope` per job rather than building assumptions around a fixed leader pod.

## 3. Choosing Scope: `global` or `local`

The `scope` field controls the concurrency control/locking boundary of a task.

| Scope | Execution Behavior | Suitable For |
| --- | --- | --- |
| `global` | Scheduler attempts to ensure only one worker cluster-wide runs the task at a time per cadence. This is the default. | Syncing Catalog, refreshing Runbooks into shared DB, calling external APIs with side effects, cleaning shared data. Search indexing uses `global` only when the index is shared across replicas. |
| `local` | Each worker runs the task on its own cadence; no coordination across hosts, though overlap within the same worker is prevented. | Refreshing each replica's in-memory cache, local health checks, or work that must run separately on each node. |

### 3.1. Using `global` for Shared Work

Suppose the Runbooks plugin reads a repository and writes results to a shared table. If all three replicas synced concurrently, they would fetch and write duplicate data. Set `scope` to `global` so only one worker executes each pass:

```ts
await scheduler.scheduleTask({
  id: 'sync-runbook-index',
  frequency: { minutes: 15 },
  timeout: { minutes: 5 },
  initialDelay: { seconds: 30 },
  scope: 'global',
  fn: async () => {
    await syncRunbookIndex();
  },
});
```

Although `global` is the default, declaring it explicitly signals to reviewers that the job is designed to run once across the deployment.

### 3.2. Using `local` When Each Replica Needs Its Own Work

Suppose each replica maintains its own in-memory cache and needs to refresh it. If only one replica ran a `global` task, the other two replicas would not update their local caches. Here, `local` scope is appropriate:

```ts
await scheduler.scheduleTask({
  id: 'refresh-local-service-cache',
  frequency: { minutes: 5 },
  timeout: { minutes: 1 },
  scope: 'local',
  fn: async () => {
    await refreshThisReplicaCache();
  },
});
```

Task IDs must remain stable and unique within the plugin. Recognize that with three replicas, a `local` task can generate three calls to the data source per cycle.

### 3.3. Do Not Choose Scope by Replica Count

There is no rule like "few replicas use local, many replicas use global." Scope depends on the semantics of the work:

- Once against a shared resource: `global`.
- Once per process/host because state resides in local memory: `local`.
- If a task processes a queue where multiple workers must share individual items, use a queue/consumer pattern with message claiming; do not use a single `global` task to simulate a distributed worker pool.

## 4. Registering Scheduled Tasks in a Backend Plugin

### 4.1. Injecting Scheduler Service

In the New Backend System, declare the core service in the plugin's dependencies:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const runbooksPlugin = createBackendPlugin({
  pluginId: 'runbooks',
  register(env) {
    env.registerInit({
      deps: {
        scheduler: coreServices.scheduler,
        logger: coreServices.logger,
      },
      async init({ scheduler, logger }) {
        logger.info('Runbooks scheduler initialized');
      },
    });
  },
});
```

Scheduler Service is provided by the backend framework. Do not create separate timers inside request handlers or manually open database connections to build custom distributed locks when Scheduler Service meets the requirement.

### 4.2. `scheduleTask`: Register and Execute in One Call

`scheduleTask` takes the schedule definition, task ID, and function `fn`:

```ts
await scheduler.scheduleTask({
  id: 'sync-runbook-index',
  frequency: { minutes: 15 },
  timeout: { minutes: 5 },
  initialDelay: { seconds: 30 },
  scope: 'global',
  fn: async () => {
    await syncRunbookIndex();
  },
});
```

Task IDs must be unique within the plugin. Every replica of the same plugin must register the same ID and compatible schedule so the scheduler recognizes it as the same job.

### 4.3. `createScheduledTaskRunner`: Separating Schedule from Execution

When another API accepts a schedule runner, use `createScheduledTaskRunner` to create a runner and pass it to that component. For example, Search `IndexBuilder` takes a runner per collator:

```ts
const runbooksSchedule = scheduler.createScheduledTaskRunner({
  frequency: { minutes: 15 },
  timeout: { minutes: 5 },
  initialDelay: { seconds: 30 },
  scope: 'global',
});

indexBuilder.addCollator({
  schedule: runbooksSchedule,
  factory: runbooksCollatorFactory,
});
```

The runner is created dormant and started by the receiving component when needed. This decouples outer schedule definition from inner execution logic.

### 4.4. Schedule Definition Fields

| Property | Meaning | Notes |
| --- | --- | --- |
| `id` | Task identifier within the plugin. | Stable and unique within the plugin. |
| `frequency` | Interval or cron expression. | Scheduler attempts to follow cadence; best effort. |
| `timeout` | Maximum duration for one invocation before it is marked timed out and eligible for another worker to pick up. | Must exceed normal runtime with a safety margin. |
| `initialDelay` | Delay before the first run on each worker. | Not a cluster-wide pause mechanism. |
| `scope` | Concurrency coordination scope. | `global` or `local`. |
| `fn` | Task execution function. | Can accept `AbortSignal` to stop work on cancel/shutdown. |

### 4.5. Frequency Types

The Scheduler supports:

- Durations like `{ minutes: 15 }` or `{ hours: 1 }`.
- Cron expressions via `{ cron: '0 */15 * * * *' }`.
- Manual triggers via `{ trigger: 'manual' }`.

Cron expressions may include a seconds field depending on supported formats. Do not assume the scheduler is an exact-second timer; database load, task runtime, and worker state can delay invocations.

## 5. Timeouts, Cadence, and Handling Worker Failures

### 5.1. Frequency Is Best Effort

Frequency expresses desired cadence, not a strict execution timestamp guarantee. If a task runs longer than `frequency` without exceeding `timeout`, the next invocation may be delayed until the prior run ends.

For instance, a task has a 5-minute frequency but runs for 8 minutes. The Scheduler does not spawn an overlapping run just because the 5-minute mark arrived. The task resumes its cadence once the current run finishes and a worker can claim the next turn.

Therefore:

- Measure actual runtime before choosing `frequency`.
- Choose a `timeout` large enough for normal runs, including when upstream sources are slow.
- Do not set `frequency` much shorter than runtime without good reason.
- If a task processes large volumes, split into batches with checkpoints rather than running one unbounded invocation.

### 5.2. Timeout Is Not a Rollback

Timeout defines the maximum time an invocation can remain running before the scheduler treats it as timed out and releases it for another worker to claim. It cannot undo sent emails, completed API calls, or committed transactions.

If an old worker hangs or loses connectivity while an external request is still in flight, the new run may repeat part of the work. Never build logic assuming a `global` task executes strictly once under every failure mode.

### 5.3. Supporting `AbortSignal`

Task functions can accept an `AbortSignal`. When the scheduler cancels a task or the backend shuts down, the task should halt work and return promptly:

```ts
await scheduler.scheduleTask({
  id: 'sync-runbook-index',
  frequency: { minutes: 15 },
  timeout: { minutes: 5 },
  scope: 'global',
  fn: async signal => {
    await syncRunbookIndex({ signal });
  },
});
```

Propagate the signal down to HTTP requests, streams, or processing loops:

```ts
async function syncRunbookIndex(options: { signal: AbortSignal }) {
  const response = await fetch(
    'https://github.com/acme/platform-runbooks/archive/refs/heads/main.zip',
    { signal: options.signal },
  );

  if (!response.ok) {
    throw new Error('Unable to download runbook repository');
  }

  await processRunbookArchive(response, options.signal);
}
```

If a library does not support `AbortSignal`, set separate timeouts or check `signal` between steps. Signaling by the scheduler does not automatically terminate a synchronous function or a library that ignores signals.

### 5.4. `initialDelay` Is Per-Worker

`initialDelay` helps give each replica time to stabilize after startup before beginning heavy batch jobs. However, it is a per-worker delay.

For example, replica 1 just deployed and is waiting in `initialDelay`, while replica 2 has been running longer and can still claim the `global` task. Hence, `initialDelay` is not a cluster-wide pause button during rollouts.

To pause a job system-wide, use an intentional operational mechanism such as disabling the task via a feature-flag config read identically by all replicas, or stopping the task via scheduler APIs and verifying state. Do not rely on `initialDelay` for that.

## 6. Designing Tasks Safe for Reruns

The Scheduler coordinates workers, but plugins must still handle task reruns. This is essential when timeouts, crashes, deployments, or connection drops occur.

### 6.1. Idempotency

An idempotent operation can be executed multiple times with the same final outcome. For example:

- Use upserts by stable ID instead of inserting a fresh record every time.
- Define unique constraints on business keys.
- Persist checkpoints to track which cursor has been processed.
- Send idempotency keys when external APIs support them.
- Update state only when the source version is newer than the stored version.

Example runbook sync using upsert:

```ts
for (const runbook of runbooks) {
  await database('runbooks')
    .insert({
      source_id: runbook.id,
      title: runbook.title,
      source_revision: runbook.revision,
    })
    .onConflict('source_id')
    .merge({
      title: runbook.title,
      source_revision: runbook.revision,
    });
}
```

This example illustrates the principle; exact database APIs depend on the plugin's database client. The `source_id` column needs a unique constraint so multiple sync passes do not create duplicate rows.

### 6.2. External Side Effects

For operations like sending emails, creating incidents, or triggering deployments, database upserts alone are not enough to prevent repeated side effects. You can:

- Derive a deterministic idempotency key from the business operation ID.
- Write an outbox record with a unique key in the same transaction as the state change.
- Have a dedicated worker dispatch outbox records and mark them delivered once confirmed by the provider.
- Pass the exact same idempotency key across every retry of the same operation if the provider supports it.

Do not generate a fresh random key on every retry, or the provider will treat each request as a distinct operation.

### 6.3. Checkpoints and Batches

For tasks processing many entities or files:

1. Split data into bounded batches.
2. Process a batch.
3. Commit results and the checkpoint once the batch completes.
4. On rerun, resume from the committed checkpoint.
5. Use stable keys to handle repeated batches safely.

Do not hold a database transaction open across multiple network API calls. Instead, use short transactions per batch and persist progress state.

### 6.4. Choosing Grounded Timeouts

Measure p50/p95/p99 runtimes under realistic load. Choose a timeout above normal high-percentile execution time, leaving room for API and database variance. Too short a timeout allows another worker to claim the task while prior work is still running; too long delays failover after a worker crash.

Timeouts do not replace HTTP client or database query timeouts. Set limits on every I/O call so the task can finish before the scheduler timeout.

## 7. Multi-Replica Deployment on Kubernetes

### 7.1. Sharing the Database Across Replicas

A Deployment can scale replica counts:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage-backend
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage-backend
  template:
    metadata:
      labels:
        app: backstage-backend
    spec:
      containers:
        - name: backend
          image: registry.acme.example.com/backstage:stable
          env:
            - name: POSTGRES_HOST
              valueFrom:
                secretKeyRef:
                  name: backstage-database
                  key: host
```

This manifest illustrates only the replica count and sourcing database configuration from a Secret; remaining container config depends on your organization's Backstage build/deployment setup. All three replicas must use the same database endpoint and logical database.

### 7.2. Do Not Run Manual Cron Timers in Every Pod

If every pod starts its own cron timer, scaling replicas from 2 to 5 multiplies run count accordingly. For shared tasks, use Scheduler Service with `global` scope.

A Kubernetes CronJob can still fit if the job is an independent workload outside Backstage needing its own container, dedicated resources, or Kubernetes-managed schedules. In that case, configure concurrency policy and idempotency on the workload; do not simultaneously register the same job in the Backstage Scheduler.

### 7.3. Rolling Deployments

During a rolling deployment, old and new replicas coexist temporarily. To keep scheduler coordination stable:

- Keep task IDs unchanged across versions if it represents the same job.
- Keep schedules and task semantics compatible during the rollout window.
- Never let old and new versions interpret the same task ID incompatibly.
- When changing data schemas, use backward/forward-compatible migrations during transition.
- Ensure tasks can resume or rerun safely after a pod terminates.

If a major contract change is needed, plan an explicit transition: introduce a new task ID, retire the old task after verifying no workers remain on it, and only then remove legacy logic.

### 7.4. When Splitting the Backend into Multiple Deployments

Advanced architectures may run Catalog, Scaffolder, and other plugins on separate backend services. In that setup, ingress routing and internal traffic must direct requests to the right backend by plugin ID; Discovery Service must be configured accordingly. This is a split-backend topology, distinct from running identical replicas behind one load balancer.

Do not configure multiple independent deployments to register the same task ID against the same logical scheduler namespace unless they are designed to participate in one cluster. Explicitly define which deployment owns each plugin/task.

### 7.5. Special Note on Backstage Search and In-Memory Lunr

Not all search engines share indexes across backend replicas. Lunr defaults to keeping its index in each process's memory. With three Search backend replicas, each replica serves queries from its own index.

In that setup, using a `global` task to rebuild the index on only one replica leaves the other two replicas with stale or empty indexes. Backstage Search documentation recommends using a non-distributed `SchedulerServiceTaskRunner` for Lunr when running multiple Search backend nodes, or configuring a non-distributed search storage like SQLite matching your deployment model.

If Search uses a shared engine/index like Elasticsearch, OpenSearch, or suitable shared storage, rebuild tasks can be coordinated globally to prevent multiple nodes from rebuilding the same index concurrently. Always check where the index lives before choosing `scope`:

| Search Storage | Appropriate Scheduler |
| --- | --- |
| In-memory Lunr, per-process index | Every node must refresh its local index; use a non-distributed runner per Search docs. |
| Search index shared across replicas | `global` to avoid multiple replicas rebuilding the shared index concurrently. |
| Dedicated Search backend with a single replica | Schedule according to that Search backend's topology. |

This example demonstrates that `scope` depends on where plugin state lives, not just total Backstage replica count.

## 8. Observing, Triggering, and Cancelling Tasks

### 8.1. Listing Task Statuses

The Scheduler exposes a REST API under each plugin's base URL:

```http
GET /api/runbooks/.backstage/scheduler/v1/tasks
```

The response lists tasks registered by the plugin and their current states. Common fields:

| Field | Meaning |
| --- | --- |
| `taskId` | Unique ID within the plugin. |
| `pluginId` | Plugin owning the task. |
| `scope` | `global` or `local`. |
| `settings.cadence` | Serialized frequency, e.g., ISO duration, cron, or manual. |
| `settings.timeoutAfterDuration` | Configured timeout. |
| `taskState.status` | Task status, typically `running` or `idle`. |
| `taskState.startsAt` | Expected next run time when idle and scheduled. |
| `taskState.lastRunEndedAt` | Timestamp when the latest run ended. |
| `taskState.lastRunError` | Error from the latest run if any. |
| `workerState.status` | Worker status: `initial-wait`, `running`, or `idle`. |

Abbreviated example response:

```json
{
  "tasks": [
    {
      "taskId": "sync-runbook-index",
      "pluginId": "runbooks",
      "scope": "global",
      "taskState": {
        "status": "idle",
        "startsAt": "2026-11-30T10:15:00.000Z",
        "lastRunEndedAt": "2026-11-30T10:00:02.000Z"
      },
      "workerState": {
        "status": "idle"
      }
    }
  ]
}
```

Actual responses also include `settings` and potentially `lastRunError`. Do not infer from this illustrative output which specific replica pod is running a task; the endpoint exposes scheduler task/worker state, not a pod assignment list.

Calling `SchedulerService.getScheduledTasks` in code returns only tasks initialized in the current scheduler instance. To observe a multi-replica deployment's state, query the Scheduler REST API endpoint and correlate with backend node logs.

### 8.2. Triggering a Task Manually

To request an immediate run, send a `POST`:

```bash
curl -X POST \
  "https://backstage.acme.example.com/api/runbooks/.backstage/scheduler/v1/tasks/sync-runbook-index/trigger"
```

Responses:

- `200 OK`: trigger request accepted.
- `404 Not Found`: plugin has not registered that task ID.
- `409 Conflict`: task is currently running.

A worker may pick up the request after a short polling delay upon detecting the task is due. Manual triggers do not bypass `scope`; `global` tasks remain coordinated across replicas.

### 8.3. Cancelling a Running Task

You can cancel via REST API:

```bash
curl -X POST \
  "https://backstage.acme.example.com/api/runbooks/.backstage/scheduler/v1/tasks/sync-runbook-index/cancel"
```

Or via Scheduler Service:

```ts
await scheduler.cancelTask('sync-runbook-index');
```

Cancellation does not necessarily stop synchronous work the instant the request arrives. Workers need time to receive the signal; the task implementation must process `AbortSignal` and halt cancellable operations. If a task ignores the signal, cancelling may not stop in-flight I/O.

Cancel returns `409 Conflict` if the task is not `running` and `404 Not Found` if the task ID does not exist.

### 8.4. Operational Logging and Alerting

Each task should emit structured logs containing:

- task ID and plugin ID.
- start/end timestamps and duration.
- counts of records read, created, updated, skipped, and failed.
- cursor/checkpoint or source revision if needed for tracing.
- error codes and origins without leaking secrets.

Configure alerts when tasks fail to complete across multiple cycles, `lastRunError` appears persistently, runtime spikes abnormally, or tasks time out. Do not monitor pod health alone; a healthy backend replica does not guarantee batch tasks succeeded.

## 9. Testing Scheduler in Backend Plugins

### 9.1. Using `mockServices.scheduler`

`@backstage/backend-test-utils` provides `mockServices.scheduler`. The mock scheduler is used by default in `startTestBackend` and may run registered tasks immediately unless they use manual triggers or `initialDelay`.

Testing example:

```ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';

it('triggers the runbook synchronization task', async () => {
  const scheduler = mockServices.scheduler();

  await startTestBackend({
    features: [
      scheduler.factory(),
      runbooksPlugin,
    ],
  });

  await scheduler.triggerTask('sync-runbook-index');

  expect(runbookRepository.upsert).toHaveBeenCalled();
});
```

This example assumes the test injected a mock for `runbookRepository`. For tasks that should not auto-run at test startup, use `manual` frequency or `initialDelay` and call `triggerTask` explicitly.

### 9.2. Testing Distributed Scenarios

Unit tests with the mock scheduler do not simulate full multi-process database coordination. Supplement them with integration or staging tests covering:

- Booting at least two backend replicas sharing the same database.
- Registering the same task ID with `global` scope and verifying only one invocation runs at a time.
- Registering a `local` task and verifying each replica executes its own run.
- Terminating a replica mid-task and observing another worker pick up the next run.
- Intentionally delaying a task past `timeout` and verifying logic creates no duplicate side effects.
- Triggering manually while running and verifying Conflict responses.
- Performing a rolling deploy while tasks are running.

Do not rely solely on one pod's logs to confirm global coordination. Inspect all replicas plus shared database/scheduler API states.

### 9.3. Verifying Task Idempotency

Run the same task twice against the same input data. Expected outcomes:

- No duplicate records created.
- No duplicate notifications sent for the same business operation.
- Newer data is not overwritten by stale data.
- Checkpoints do not move backward.
- The second run completes cleanly without corrupting state.

## 10. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Every replica runs the task | Task uses `local` scope or local `setInterval`/cron | Use Scheduler Service with `global` scope for shared tasks |
| Task does not run on any replica | Plugin did not register task or scheduler service not injected | Check plugin init, `coreServices.scheduler`, and startup logs |
| Task runs multiple times post-deploy | Task ID or config differs across coexisting versions | Keep task ID stable and deploy compatible schedules during rollouts |
| Global task misses regular cadence | Prior run took long, timeout unreached, or workers busy | Measure runtime, set reasonable timeout, or batch work |
| Task repeatedly times out | Timeout too short, slow API/database, or oversized batches | Measure p95/p99, set I/O timeouts, and split into batches |
| Task repeats side effects after crash | Non-idempotent logic or missing idempotency key | Use upserts, unique keys, outbox, or provider idempotency keys |
| Local task fails to refresh caches across pods | `global` scope selects only one worker | Switch to `local` if caches truly reside per replica |
| Global task moves to another pod post-rollout | Selected worker changes over time | Make tasks pod-independent; avoid local files/caches |
| Task missing from scheduler REST API | Plugin hasn't registered task or querying wrong plugin base URL | Query the right plugin's endpoint and check task ID |
| Trigger returns 404 | Task ID not registered in plugin | Check exact ID and confirm plugin initialized |
| Trigger returns 409 | Task is currently running | Check task state; avoid repeated triggers |
| Cancel succeeds yet task keeps running | Task ignores `AbortSignal` or I/O library lacks cancellation | Pass signal to fetch/streams and check between steps |
| Replicas fail to coordinate state | Replicas use separate databases or inconsistent DB config | Share the same external database and verify connection strings/secrets |
| Database connection pool overloaded | Replicas scaled up without scaling pool/DB capacity | Calculate combined connections across replicas and adjust pools/DB |
| Old and new tasks overwrite each other | Rolling deploy changed logic/schema incompatibly | Use compatible migrations, keep task contract stable, plan task ID transitions |
| `initialDelay` does not pause cluster-wide | `initialDelay` applies per worker | Use a cluster-wide pause/feature flag if global pause is needed |

## 11. Practice Lab: Syncing Runbooks Across Three Backend Replicas

### Problem Statement

DEVOPS_BACKSTAGE runs three backend replicas. The Runbooks plugin reads an index from a Git repository every 15 minutes and writes metadata to a shared database. Configure a `global` task to prevent all three replicas from syncing simultaneously, while ensuring the task can rerun safely after failures.

### Step 1. Determine Work Scope

- Output data lives in the shared database.
- Only one sync run is needed per cycle.
- Task ID is `sync-runbook-index`.
- Use `global` scope.

### Step 2. Register the Task

- Inject `coreServices.scheduler`.
- Call `scheduleTask` in plugin `init`.
- Configure a 15-minute `frequency`.
- Set a 5-minute `timeout` after measuring runtime.
- Set a short `initialDelay` so new replicas have time to stabilize.

### Step 3. Make the Task Idempotent

- Use the runbook source ID as a unique key.
- Upsert instead of blind inserts.
- Store source revision or ETag.
- Update checkpoints only after batch completion.
- Do not send duplicate notifications when the task reruns.

### Step 4. Deploy Three Replicas

- Use the same image/version within a single rollout.
- Provide the same database endpoint via secrets.
- Register the same task ID and schedule across all three replicas.
- Observe scheduler task state and logs on all three pods.

### Step 5. Test Failover

- Wait for a sync cycle to begin.
- Terminate the replica currently executing the task.
- Observe another worker pick up the task on the appropriate turn.
- Verify no duplicate or corrupted records exist.
- Perform a manual trigger and verify Conflict while the task is running.

### Step 6. Compare `local` Scope

Create an experimental task refreshing an in-memory cache and set `scope` to `local`. Observe each replica executing its own run. Explain why this cache task needs `local` while the database sync task needs `global`.

### Completion Criteria

- [ ] All three replicas share the same database.
- [ ] Task `sync-runbook-index` is registered on every replica with the same ID.
- [ ] `global` scope is explicitly declared.
- [ ] One sync cycle does not produce three duplicate side effects.
- [ ] `timeout` is grounded in measured runtime.
- [ ] Task handles `AbortSignal` and I/O timeouts.
- [ ] Data uses unique keys/upserts or equivalent idempotency mechanisms.
- [ ] Scheduler REST API displays task state and `lastRunError`.
- [ ] Can trigger/cancel tasks and understand 200/404/409 responses.
- [ ] `local` tasks are reserved for work that truly must run per replica.

### Self-Check Questions

**1. Why does `setInterval` inside each backend replica cause problems?**

Because each process creates its own timer, execution count scales with replica count and can cause duplicate side effects.

**2. What does `global` scope mean?**

The Scheduler attempts to coordinate so only one worker cluster-wide executes the task at a time per cadence. This is the default scope.

**3. When is `local` scope appropriate?**

When each replica must perform its own work, such as refreshing a cache that lives solely in that replica's memory.

**4. Why must replicas share a database?**

Backend plugins coordinate state and work via shared external resources, especially the database. Per-pod databases eliminate coordination.

**5. Does `initialDelay` pause a task cluster-wide?**

No. It is a per-worker delay; longer-running workers can still pick up the `global` task.

**6. Does `timeout` guarantee the old task has stopped?**

You cannot assume every I/O operation or side effect stopped or rolled back. Timeout releases the task so another worker can claim it; tasks must have I/O timeouts, cancellation, and idempotency.

**7. Why does `global` not mean exactly-once?**

A worker can crash after side effects occur but before recording completion. The next run may repeat work; idempotency keys, upserts, or an outbox are required.

**8. Does the Scheduler pin a single pod as leader?**

No. Workers can vary across runs. Plugins should not rely on a specific replica's identity.

**9. How does `createScheduledTaskRunner` differ from `scheduleTask`?**

`scheduleTask` both registers the schedule and attaches the execution function. `createScheduledTaskRunner` creates a dormant runner to hand off to another component managing startup, such as Search `IndexBuilder`.

**10. Where can scheduled task statuses be inspected?**

Via `GET /api/<pluginId>/.backstage/scheduler/v1/tasks` or `SchedulerService.getScheduledTasks` within a scheduler instance.

## References

- [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/): task registration, scope, state, trigger/cancel, and testing.
- [Backstage — SchedulerServiceTaskScheduleDefinition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html): `frequency`, `initialDelay`, `scope`, and `timeout`.
- [Backstage — SchedulerService API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerService.html): `scheduleTask`, `createScheduledTaskRunner`, `triggerTask`, `cancelTask`, and `getScheduledTasks`.
- [Backstage — Scaling Deployments](https://backstage.io/docs/deployment/scaling/): multi-replica deployments, database sharing, and backend plugin coordination.
- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/): core services and dependency injection.
- [Backstage — Search Getting Started](https://backstage.io/docs/features/search/getting-started/): using `SchedulerServiceTaskRunner` with Search collators and notes on in-memory Lunr across multiple backend nodes.
- [Backstage — Scheduler Task Invocation Definition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskInvocationDefinition.html): task ID and `AbortSignal`.

## Conclusion

When Backstage runs multiple backend replicas, Scheduler Service coordinates scheduled tasks instead of letting every process run its own cron timer. `global` scope suits jobs operating on shared resources; `local` scope suits jobs that must execute on every replica. All replicas must share a database and register compatible task IDs and schedules. For Search, consider where the index is stored: in-memory Lunr must refresh independently on each node, whereas shared indexes can be rebuilt via a `global` task. Because timeouts, crashes, and rolling deployments can still trigger reruns, tasks need idempotency, checkpoints, I/O timeouts, and `AbortSignal` handling. In DEVOPS_BACKSTAGE, this design aligns Catalog sync, Search indexing, and Runbooks refresh with your deployment topology.
