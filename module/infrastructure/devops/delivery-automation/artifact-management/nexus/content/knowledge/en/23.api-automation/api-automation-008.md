# Managing Tasks and Tracking Automation Results

> **Chapter:** API and Automation. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage, distribute, and govern artifacts across build/release pipelines, covering hosted/proxy/group repositories, Maven, npm, Docker registry, retention, access permissions, CI/CD, backup, and troubleshooting.

## 1. Problem Statement: Automating Maintenance While Confirming Completion

An organization operates Nexus Repository with dozens of Maven, npm, NuGet, Docker, and Raw repositories. The platform team needs to run periodic tasks such as cleanup, metadata reconciliation, browse/search index rebuilds, or repository maintenance. Creating tasks manually in the UI per environment causes configuration drift; calling an API to run a task without checking the outcome causes pipelines to report success even when the task fails server-side.

The Nexus REST API lets you list, create, update, run, stop, and delete scheduled tasks. Proper automation manages both the configuration lifecycle and execution outcomes: identifying the exact task type, fetching the template, configuring frequency, storing the task ID, triggering execution, tracking state/result, collecting logs/metrics, and handling errors.

After this lesson, you will be able to:

1. Discover the REST API and task templates matching your running Nexus version.
2. List/filter tasks, read statuses, and identify running or failed tasks.
3. Create/update tasks with `manual`, `once`, `hourly`, `daily`, `weekly`, `monthly`, or `cron` frequency.
4. Run/stop tasks via API and understand the HTTP response of each operation.
5. Build a workflow that tracks tasks by ID, polls within bounds, and stores execution records.
6. Protect API credentials, apply least privilege, and avoid duplicate execution of destructive tasks.
7. Monitor automation through logs, status/metrics endpoints, and alerts.

Hostnames, task names, type IDs, repositories, and configuration values are examples. The running instance's API contract is the final authority.

## 2. Automation Control Architecture

A Nexus task has two parts: its **definition** (type, configuration, schedule, enabled state) and its **execution** (current state, last run, result, message). The API manages both parts, though a run request normally finishes before background work completes.

```mermaid
flowchart TD
    A["CI / Scheduler / Ops automation"] --> B["Authenticate to Nexus REST API"]
    B --> C["Discover templates and tasks"]
    C --> D["Create or update task definition"]
    D --> E["Store task ID and configuration"]
    E --> F["POST run or wait for schedule"]
    F --> G["GET task status by ID"]
    G --> H{"Current state / last result"}
    H -- "Running" --> G
    H -- "Success" --> I["Record success + execution evidence"]
    H -- "Failure" --> J["Collect logs, alert, incident"]
    H -- "Unexpected state" --> K["Inspect task schedule and history"]
```

Do not equate an HTTP `204` from the Run endpoint with a successful task outcome. `204` indicates the run request was accepted; you must track the task to its final state/result and cross-check logs when needed.

## 3. REST API, Swagger, and Access Permissions

### 3.1. API Base Path

For Nexus Repository 3, the REST API typically uses the base path:

```text
https://nexus.example.internal/service/rest/v1/
```

The instance-specific OpenAPI document can be retrieved from:

```text
https://nexus.example.internal/service/rest/swagger.json
```

Swagger UI is available in Nexus, typically under **Settings → System → API**. Instance docs let you verify endpoints, schemas, required fields, and response codes for your exact version. Starting in Nexus Repository 3.81.0, Jetty 12 enforces stricter URL parsing; query parameters containing special characters must be percent-encoded per RFC 3986. See [Automation](https://help.sonatype.com/en/automation.html).

### 3.2. Authentication and Least Privilege

The Task API requires appropriate permissions to view/create/update/delete tasks. Tasks documentation notes the `nexus-tasks` privilege for task configuration access. Specific endpoints may still require distinct privileges depending on the operation and version.

Operational rules:

- Use a dedicated service account for automation; never use the default admin account.
- Grant only the privileges needed for the workflow: reading tasks, creating/updating tasks, or running tasks by responsibility.
- Protect tokens/passwords in a CI secret store or vault.
- Never write `Authorization` headers, passwords, or tokens to logs.
- Use HTTPS with a trusted certificate chain.
- Rotate/revoke credentials per governance procedures.
- Separate read-only monitoring credentials from credentials that can modify or delete tasks.

Example setting credentials in a runner environment:

```bash
export NEXUS_URL="https://nexus.example.internal"
export NEXUS_USER="ci-task-operator"
export NEXUS_PASSWORD="$SECRET_FROM_CI"
```

In real pipelines, `SECRET_FROM_CI` must be injected from a secret manager; never commit values or echo them to the console. Never place secrets directly in URL query strings, as URLs can be logged.

### 3.3. Task API and Task-Specific Payloads

The Task API exposes generic endpoints, while payloads depend on the task type. Before creating a task, fetch the task template and use the exact fields returned by the instance. Never guess field names, enums, repository IDs, or default values from examples for another version.

## 4. Discovering Tasks and Templates

Primary endpoints:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/service/rest/v1/tasks` | List tasks |
| `GET` | `/service/rest/v1/tasks/{id}` | Get task by ID |
| `GET` | `/service/rest/v1/tasks/templates` | List templates |
| `GET` | `/service/rest/v1/tasks/templates/{typeId}` | Get template for a type |
| `POST` | `/service/rest/v1/tasks` | Create task |
| `PUT` | `/service/rest/v1/tasks/{taskId}` | Update task |
| `POST` | `/service/rest/v1/tasks/{id}/run` | Run task |
| `POST` | `/service/rest/v1/tasks/{id}/stop` | Request task stop |
| `DELETE` | `/service/rest/v1/tasks/{id}` | Delete task definition |

### 4.1. Listing Tasks

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks"
```

Can filter by `type`:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks?type=assetBlob.cleanup"
```

Sample response:

```json
{
  "items": [
    {
      "id": "3f0173a8-c379-44c3-8ba3-2f0d0290bbfa",
      "name": "Rebuild all browse trees",
      "type": "create.browse.nodes",
      "message": null,
      "currentState": "WAITING",
      "lastRunResult": null,
      "nextRun": null,
      "lastRun": null
    }
  ],
  "continuationToken": null
}
```

Key fields:

- `id`: task identifier; save it to run, read, or update the task.
- `name`: display name assigned by an administrator.
- `type`: task type ID; used to look up the template.
- `currentState`: current scheduler/execution state.
- `lastRunResult`: result of the most recent run.
- `lastRun`: timestamp of the most recent run.
- `nextRun`: next scheduled run.
- `message`: additional details if available.
- `continuationToken`: continuation token when results are paginated.

If the response has a non-null `continuationToken`, follow your instance's OpenAPI contract to fetch subsequent pages; never assume the list is complete in one request. Do not invent pagination parameters if not declared by your version's API.

### 4.2. Getting a Task by ID

```bash
TASK_ID="3f0173a8-c379-44c3-8ba3-2f0d0290bbfa"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks/$TASK_ID"
```

Use this endpoint after Run to monitor progress. Task list is for inventory; `GET` by ID is for polling a triggered execution.

### 4.3. Fetching Templates Before Creating a Task

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks/templates"
```

Fetching a specific template:

```bash
TASK_TYPE="tags.cleanup"
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks/templates/$TASK_TYPE"
```

Templates describe required fields for the task type, data types, defaults, and specialized fields. Cleanup, Repair, Rebuild, and plugin tasks all have different configurations. Fetch the template before creating/updating rather than copying payloads from old blog posts.

## 5. Creating Tasks via REST API

The task creation API is documented by Sonatype starting in Nexus Repository 3.70.0. Endpoint:

```text
POST /service/rest/v1/tasks
```

Task payloads typically include `type`, `name`, `enabled`, `frequency`, and task-specific fields from the template. The example below illustrates the basic structure; task-specific fields must come from your instance's template:

```json
{
  "type": "tags.cleanup",
  "name": "Cleanup unused tags - weekly",
  "enabled": true,
  "frequency": {
    "schedule": "weekly",
    "startDate": 0,
    "timeZoneOffset": "+07:00",
    "recurringDays": [1]
  }
}
```

This is a skeleton illustrating `frequency`. If the template returns additional required fields, supply those exact fields. For example, `tags.cleanup` may require version-specific fields; do not send the payload above as a complete production config.

### 5.1. Creating a Task with `curl`

Save the reviewed request body as a JSON file, then send it:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --request POST \
  --data-binary @task-create.json \
  "$NEXUS_URL/service/rest/v1/tasks"
```

Sonatype documentation illustrates create/update examples with `NX-ANTI-CSRF-TOKEN` and `X-Nexus-UI` headers. Some UI-originated requests require these headers; the instance's API contract and auth mechanism determine which headers are needed. Use the exact Swagger/examples provided by your instance and never copy static CSRF tokens from examples. A CSRF token is not an API credential.

### 5.2. Idempotent Creation

REST create should not be called blindly on every pipeline run if the task already exists. Creating duplicate tasks can cause the scheduler to run multiple identical cleanup/rebuild jobs.

Safe reconciliation workflow:

1. `GET` task list.
2. Search for the task by stable naming convention and type ID.
3. If missing, fetch template and `POST` create.
4. Persist the task ID in your configuration/state store.
5. If present, `GET` task by ID and compare against desired configuration.
6. `PUT` update only when configuration actually differs.
7. Never create a new task solely because a prior create request timed out; search by name/type before retrying.

A task name does not replace a task ID. Two distinct tasks can share a display name; automation should maintain a mapping between task name, type, ID, environment, and owner.

## 6. Configuring Run Schedules

The Task API uses the `frequency` field. Schedules listed by Sonatype:

| Schedule | Meaning |
| --- | --- |
| `manual` | Run manually or via API only |
| `once` | Run once at the start time |
| `hourly` | Repeat hourly |
| `daily` | Repeat daily |
| `weekly` | Repeat on specified days of the week |
| `monthly` | Repeat on specified days of the month |
| `cron` | Schedule via CRON expression; corresponds to Advanced in the UI |

Common properties:

| Field | Meaning |
| --- | --- |
| `schedule` | Schedule type |
| `startDate` | Unix timestamp in milliseconds for start time; not applicable to `manual` |
| `timeZoneOffset` | Timezone offset; defaults to GMT/0 if omitted |
| `recurringDays` | Recurring days; `weekly` uses 1–7, `monthly` uses 1–31 per documentation |
| `cronExpression` | CRON expression when `schedule` is `cron` |

### 6.1. Timezone Considerations

Never assume tasks run in the operator's or browser's local timezone. API documentation states GMT (`0`) is the default if `timeZoneOffset` is omitted. For systems in Vietnam, if you want local-time scheduling, pass `+07:00` if accepted by the instance and verify in the UI/`GET` task response.

A `once` schedule does not run immediately if `startDate` is in the future. For `manual`, use the Run endpoint when execution is needed.

### 6.2. Cron Expressions

Example Quartz CRON configuration illustrated by the Nexus UI/API:

```json
{
  "schedule": "cron",
  "timeZoneOffset": "+07:00",
  "cronExpression": "0 0 2 * * ?"
}
```

This expression runs at 02:00 in the configured timezone. Verify CRON syntax and timezone handling against your version's template/help; do not copy a 5-field Linux cron expression and assume compatibility with 6-field Quartz syntax. Check `nextRun` after saving the task.

### 6.3. Maintenance Windows and Operational Impact

Avoid scheduling heavy tasks simultaneously, such as blob cleanup, index rebuilds, compaction/maintenance, and backups. Before scheduling:

- Check whether long-running tasks overlap peak hours.
- Avoid overlapping backup/restore or migration windows.
- Assign a maintenance window and owner.
- Assess task impact on blob stores, database, CPU, heap, and I/O.
- For data-modifying tasks, test on staging and review release notes.

## 7. Running, Tracking, and Stopping Tasks

### 7.1. Running a Task

Endpoint:

```text
POST /service/rest/v1/tasks/{id}/run
```

Example:

```bash
curl --include --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/tasks/$TASK_ID/run"
```

Tasks API documentation shows a `204 No Content` response. This response confirms only that the Run request was accepted; it does not contain the final task outcome.

### 7.2. Tracking Execution

After Run, call `GET` task by ID and inspect:

- `currentState`: whether the task is `WAITING`, `RUNNING`, or your version's equivalent state.
- `lastRunResult`: outcome of the last run when available.
- `lastRun`: timestamp of the most recent run.
- `message`: progress or error details if provided by the task.
- `nextRun`: next scheduled run if the task has a schedule.

Do not hardcode the entire state enum if newer API versions add states. Treat unknown states as requiring investigation rather than assuming success.

### 7.3. Polling with Deadline and Backoff

```text
run task → record accepted time
repeat until deadline:
    GET task by ID
    record currentState, lastRunResult, lastRun, message
    if task is running or waiting for execution:
        sleep with bounded backoff
        continue
    if lastRunResult indicates success for this run:
        mark execution successful
        stop
    if lastRunResult indicates failure:
        collect logs and alert
        stop
if deadline exceeded:
    mark execution timed out/unknown
    inspect Nexus logs and state before retry
```

Use increasing backoff with jitter and an overall deadline. For example, poll at 2, 5, 10, 20, then 30 seconds instead of hammering the API every 100 ms. For multi-hour tasks, poll less frequently and supplement with monitoring/alerts.

A `GET` response may still show `lastRunResult` from the previous run if the task has only just received the Run request. Therefore, record a baseline before triggering, log timestamp/request ID, and confirm `lastRun` advanced and the result belongs to the new run. Never just check `lastRunResult == OK` without comparing timestamps.

### 7.4. Stopping a Task

Endpoint:

```text
POST /service/rest/v1/tasks/{id}/stop
```

Example:

```bash
curl --include --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/tasks/$TASK_ID/stop"
```

Not every task responds immediately to cancellation. Sonatype documents HTTP `409 Conflict` when sending Stop to a non-running task. `409` in this case means the task was not in a running state when the stop request was processed; it is not necessarily a server error.

Stop is a cancellation request and does not guarantee rolling back changes already performed. For cleanup or data-writing tasks, verify repository state after stopping.

## 8. Updating and Deleting Tasks Safely

### 8.1. Updating

Endpoint:

```text
PUT /service/rest/v1/tasks/{taskId}
```

Example updating schedule:

```json
{
  "name": "Cleanup unused tags - weekly",
  "enabled": false,
  "frequency": {
    "schedule": "weekly",
    "startDate": 0,
    "timeZoneOffset": "+07:00",
    "recurringDays": [1]
  }
}
```

This payload illustrates common fields; use the `GET`/template schema for the actual task type. Task type may be immutable on update. Preserve task-specific fields required by the template; do not send partial payloads assuming Nexus retains all prior settings.

Before `PUT`:

1. `GET` the current task and save a configuration snapshot.
2. Fetch the template if any fields are unclear.
3. Compare desired state against current state.
4. If the task is `RUNNING`, consider waiting for completion or performing a controlled stop.
5. `PUT` update, then re-`GET` to verify schedule/enabled state.

### 8.2. Deleting

Endpoint:

```text
DELETE /service/rest/v1/tasks/{id}
```

Delete a task definition only after confirming the exact task ID/name/type, confirming the task is not running, confirming with the owner that it is unused, saving its configuration, and assessing impact. Deleting a task does not delete artifacts or undo work previously performed by the task.

Never use `DELETE` as a reset mechanism when a task reports an error. Preserve the task and execution evidence for investigation first.

## 9. Task Management Workflow via Automation Client

```mermaid
flowchart TD
    A["Load desired task config"] --> B["GET task list / templates"]
    B --> C{"Task exists?"}
    C -- "No" --> D["POST create from template"]
    C -- "Yes" --> E["GET task by ID"]
    E --> F{"Config drift?"}
    F -- "Yes" --> G["PUT update"]
    F -- "No" --> H["Keep existing task"]
    D --> I["Persist task ID"]
    G --> I
    H --> I
    I --> J{"Run now?"}
    J -- "Yes" --> K["POST run"]
    J -- "No" --> L["Wait for schedule"]
    K --> M["Poll GET task"]
    L --> N["Monitor next/last run"]
    M --> O["Record result"]
    N --> O
```

### 9.1. Execution Records

| Field | Purpose |
| --- | --- |
| Nexus instance/environment | Distinguish dev/staging/prod |
| Task ID, name, type | Identify the task |
| Config hash/version | Know which configuration ran |
| Trigger source | Manual, CI pipeline, schedule |
| Requested at/by | Audit trail |
| Run accepted response | HTTP status and timestamp |
| `lastRun` before/after | Verify new execution |
| Current state/result/message | Outcome |
| Duration | Detect long-running tasks |
| Log reference | Error investigation |
| Correlation/build ID | Link to CI release |

Store records in an organization-approved monitoring database, artifact store, or logging system. Never store secrets or sensitive response data beyond what is necessary.

### 9.2. Preventing Duplicate Runs and Race Conditions

Two pipelines may simultaneously determine a task needs to run and both `POST` Run. If the task forbids concurrent execution, one request may be rejected; if the task allows overlap, the repository takes unnecessary load.

Controls:

- Use a distributed lock in the orchestration layer keyed by `Nexus instance + task ID`.
- Before Run, `GET` the task and verify an appropriate state.
- Record an execution intent/idempotency key in the calling system, even though the task endpoint itself does not supply an idempotency key.
- Never blindly retry `POST` Run after a network timeout; `GET` the task first to verify whether the initial request was received.
- Limit how many heavy tasks execute in parallel.

Never assume repeated `POST` calls are idempotent. For cleanup/rebuild tasks, duplicate runs increase load or cause storage contention.

## 10. Monitoring Results, Logs, and Metrics

The Task API reports state/result at the task level. When a task fails, correlate timestamps with Nexus application logs, request logs, database/blob store metrics, and system status.

Metrics/fields to monitor: `currentState`, `lastRunResult`, `message`, `lastRun`, `nextRun`; consecutive failure count; duration; tasks `RUNNING` longer than baseline; tasks stuck `WAITING` past `nextRun`; tasks disabled outside plans; CPU, heap/GC, thread pools, database latency, and blob store free space/IOPS.

### 10.1. System Status and Metrics API

Sonatype publishes status and metrics endpoints by version:

| Endpoint | Available Since | Used For |
| --- | --- | --- |
| `/service/rest/v1/status` | 3.16.0 | Readiness for read operations |
| `/service/rest/v1/status/writable` | 3.16.0 | Whether instance accepts writes (not frozen) |
| `/service/rest/v1/status/check` | 3.20.0 | System status checks; requires permissions |
| `/service/rest/metrics/data` | 3.81.0 | JSON metrics |
| `/service/rest/metrics/ping` | 3.81.0 | HTTP connector ping |
| `/service/rest/metrics/threads` | 3.81.0 | Thread dump |
| `/service/rest/metrics/prometheus` | 3.81.0 | Prometheus-formatted metrics |

Prior to 3.81.0, metrics endpoints used `/service/metrics/...` per Sonatype documentation. Metrics endpoints require administrator or `nx-metrics-all` privileges. `/status/check` also requires permissions; HTTP `200` does not mean every check passed—read the detailed body. `/status` and `/status/writable` indicate errors with `503`. Check your version before integrating. See [System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository).

### 10.2. Alerts

| Condition | Response |
| --- | --- |
| `lastRunResult` is failure | Alert owner and attach task ID/log reference |
| Task `RUNNING` exceeds baseline timeout | Check progress, resources, and task logs |
| Task `WAITING` abnormally past `nextRun` | Check scheduler/lifecycle and server state |
| Task disabled outside change window | Verify change and owner |
| Consecutive repeated task failures | Halt auto-retries, open incident |
| Nexus writable status `503` | Halt write/publish workflows and inspect instance |
| Blob store nearly full | Escalate before cleanup tasks or new uploads fail |

## 11. Scripts and Automation: Choose the REST API First

Some legacy use cases used Groovy scripts inside Nexus to create repositories, users, tasks, or administrative logic. Sonatype announced Groovy scripting support is scheduled for end-of-life in December 2026 and recommends using the UI/REST API as the supported approach for configuration automation. If a capability lacks an API/UI, submit a feature request rather than building new long-term dependencies on scripts.

When maintaining legacy scripts during migration:

- Inventory scripts, tasks invoking scripts, owners, and impacts.
- Identify API/UI replacements.
- Never run scripts with overly broad admin permissions unnecessarily.
- Version-control source code, review, and audit execution.
- Set a migration deadline aligned with Sonatype announcements.

The Task API manages task schedules/execution; it does not turn arbitrary scripts into long-term supported APIs. See [Managing and Running Scripts](https://help.sonatype.com/en/managing-and-running-scripts.html).

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `401 Unauthorized` | Wrong/expired credentials or endpoint requires different auth | Check service account, token, and HTTPS |
| `403 Forbidden` | Missing `nexus-tasks` or operation privilege | Check role and endpoint permissions |
| `404` when calling API | Wrong path/base URL, nonexistent task ID, or bad URL encoding | Cross-check `swagger.json` and task ID |
| `400` on create/update | Payload missing fields or wrong type | `GET` task template and compare schema |
| `409` on stop | Task was not running at Stop time | `GET` task state; do not treat as server failure by default |
| `204` from Run, no success yet | `204` means accepted only; task still running or later failed | `GET` by ID and inspect `lastRunResult` |
| Duplicate task created | Pipeline retried after response timeout | List tasks, search by name/type before re-POSTing |
| Task runs at wrong hour | Wrong `timeZoneOffset`/`startDate` | `GET` task, check `nextRun`/timezone |
| Task does not fire on cron | Wrong dialect or timezone | Fetch template, check `cronExpression`/`nextRun` |
| Task fails to stop | Task type lacks cancellation support or already finished | Read task docs/logs and state |
| Task list missing items | Response has `continuationToken` | Continue per pagination contract |
| `GET` task shows stale result | New Run hasn't started/`lastRun` unchanged | Compare baseline and timestamps |
| API query returns `404` on newer Nexus | URL not RFC 3986 compliant | Percent-encode special characters |
| Metrics endpoint `404` | Path mismatches Nexus version | Verify version and endpoint path |

### Quick Investigation Procedure

1. Read the instance's `swagger.json` and confirm the endpoint.
2. `GET` task list; filter by exact type/name and retrieve task ID.
3. `GET` task template if create/update payload fails.
4. Check `nexus-tasks` and specific permissions.
5. Compare `currentState`, `lastRun`, `lastRunResult`, `nextRun`, and `message`.
6. Open Nexus application logs at the execution timestamp.
7. Check system status, database, and blob store if the task failed due to backend issues.
8. Fix the root cause before retrying; never create a new task to mask failures.

## 13. Lab: Creating and Tracking a Cleanup Task via API

**Lab scenario:** A self-hosted Nexus instance has a dedicated test repository, a `ci-task-operator` service account with appropriate task permissions, and a test cleanup task. Operate only on test repositories/data; never run experimental cleanup against production.

### Execution

1. **Discover:** download `/service/rest/swagger.json` and `/service/rest/v1/tasks/templates`; record Nexus version and available type IDs.
2. **Inventory:** `GET /service/rest/v1/tasks`; record ID/name/type/state/last result/next run.
3. **Template:** `GET` template for the chosen cleanup task; identify required fields and specialized fields.
4. **Create task:** `POST` task with a clear identifying name, `manual` or `daily`/`cron` schedule in lab, targeting the test repository.
5. **Persist:** store task ID, type, desired config hash, and owner in your automation system.
6. **Run:** `POST /tasks/{id}/run`; record HTTP response and accepted timestamp.
7. **Poll:** `GET /tasks/{id}` with backoff and deadline; save `currentState`, `lastRun`, `lastRunResult`, and `message`.
8. **Verify effect:** verify functional outcome on the test repository; do not rely solely on status fields.
9. **Failure test:** apply an invalid config on a lab task to observe failure; collect logs and alerts.
10. **Stop test:** on a long-enough lab task, `POST` stop and observe behavior; also test stop when idle to observe `409`.
11. **Update:** `PUT` to change frequency or `enabled`; re-`GET` to confirm the updated config.
12. **Delete:** delete the test task after confirming it is idle; save execution evidence before deletion.
13. **Monitoring:** call version-appropriate status/metrics endpoints and test task failure alerting.
14. **Runbook:** document task owner, purpose, schedule/timezone, repository scope, privileges, timeout, and rollback/disable steps.

### Acceptance Sheet

| Code | PASS Condition | Evidence |
| --- | --- | --- |
| API-TASK-01 | Discovered exact instance OpenAPI | `swagger.json` and version |
| API-TASK-02 | Listed tasks and handled `continuationToken` | Complete inventory |
| API-TASK-03 | Fetched template for exact task type | Template response |
| API-TASK-04 | Created task with valid payload | HTTP response and task ID |
| API-TASK-05 | Task schedule/timezone matches requirement | `GET` task and `nextRun` |
| API-TASK-06 | Run request succeeded | HTTP `204` response or contract |
| API-TASK-07 | Tracked exact new execution | `currentState`/`lastRun`/`lastRunResult` |
| API-TASK-08 | Verified actual cleanup effect | Test repository evidence |
| API-TASK-09 | Handled Stop/`409` properly | Task state and request logs |
| API-TASK-10 | Updated/deleted exact task ID | Post-update `GET` and deletion record |
| API-TASK-11 | Least-privilege credentials/roles | Service account and permission review |
| API-TASK-12 | Alerts, dashboard, and runbook present | Monitoring evidence |

**Self-check questions:** Why must you fetch the task template before `POST` create? What does HTTP `204` from Run prove? Why must you compare `lastRun` before and after running a task? What is `nexus-tasks` used for? How does a `cron` schedule in the API differ from schedules displayed in the UI? Why must you store task ID rather than only name? When is a `409` response from Stop expected? How do metrics endpoints differ from task status endpoints? Why should you never blindly retry `POST` Run after a network timeout?

The learner passes when able to create a schema-compliant task, trigger execution, track the exact new run to its terminal outcome, verify effects on a test repository, and retain auditable operational evidence.

## 14. Official References

- [Sonatype — Tasks API](https://help.sonatype.com/en/tasks-api.html): listing/getting/creating/updating/running/stopping/deleting tasks, templates, frequency, and response fields.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): `nexus-tasks` privilege, states, schedules, last run, and task maintenance.
- [Sonatype — Automation](https://help.sonatype.com/en/automation.html): REST API, per-instance OpenAPI/Swagger, and URL parsing.
- [Sonatype Support — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository): status and metrics endpoints by version.
- [Sonatype — Managing and Running Scripts](https://help.sonatype.com/en/managing-and-running-scripts.html): current script execution and Groovy scripting EOL timeline.