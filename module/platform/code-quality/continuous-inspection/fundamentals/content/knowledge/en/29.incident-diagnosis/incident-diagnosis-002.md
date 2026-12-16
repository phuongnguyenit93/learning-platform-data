# Scanner Succeeds but Server Has Not Finished Computing the Gate

In a Continuous Inspection workflow, the scanner typically runs in CI to analyze source code and submit a report to a quality platform such as SonarQube. After submitting the report, the scanner may exit successfully while the server is still queuing or processing the analysis. The Quality Gate only has a final result after server-side processing completes.

Therefore, a message stating the scanner succeeded does not necessarily mean the Quality Gate passed. If the pipeline finishes immediately after the upload step, the PR may not yet have received its gate status; another job might mistakenly read the previous analysis's result; or CI might report green even though the analysis ultimately fails.

This lesson explains the asynchronous lifecycle of an analysis, how to track server-side tasks, how to wait for the Quality Gate properly, and how to diagnose when the scanner reports success before the server finishes computing the gate.

## 1. Distinguishing Successful Scanner Upload from Quality Gate Completion

An analysis run typically has at least three stages:

1. **Analysis and report submission:** the scanner reads sources, collects required data, packages the report, and sends it to the server.
2. **Server processing:** the server receives the report, creates a processing task, queues it, and computes issues/measures.
3. **Quality Gate evaluation:** once analysis processing finishes, the platform evaluates gate conditions and publishes the final status.

The scanner may report success once the report has been accepted by the server. Subsequent processing usually happens asynchronously so the scanner does not have to hold a connection open throughout the entire server computation.

### Three Different Outcomes

| Outcome | Meaning | Can we conclude Quality Gate yet? |
|---|---|---|
| Scanner command succeeded | Scanner finished local steps and sent report per protocol | Not yet |
| Server accepted report/task | Server created or accepted the analysis task | Not yet |
| Analysis finished processing and Quality Gate has final status | Server completed analysis and evaluated gate conditions | Yes |

Messages such as `ANALYSIS SUCCESSFUL` must be interpreted in the context of scanner logs and the version in use. Inspect the generated task/report details and server status before concluding the pipeline meets quality requirements.

## 2. Asynchronous Lifecycle of an Analysis

In SonarQube, the scanner sends an analysis report to the server. The server creates a Compute Engine task to process the report. Compute Engine (CE) may place the task in a queue, after which a worker processes it and updates project results. When the task finishes successfully, the platform can return the corresponding analysis ID and Quality Gate status.

```mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant Scanner as Scanner
    participant Server as SonarQube Server
    participant CE as Compute Engine
    participant Gate as Quality Gate
    CI->>Scanner: Run analysis on commit
    Scanner->>Scanner: Read source and generate report
    Scanner->>Server: Upload analysis report
    Server-->>Scanner: Acknowledge report/task
    Scanner-->>CI: Scanner command completes
    Server->>CE: Enqueue task
    CE->>CE: Wait for worker and process analysis
    CE->>Gate: Update issues/measures
    Gate->>Gate: Evaluate conditions
    Gate-->>CI: Final status via wait/API/webhook
```

The diagram shows that CI can receive the scanner's outcome before CE finishes. This is normal behavior in an asynchronous architecture, not automatically a scanner error.

### Common Task Statuses

When monitoring a Compute Engine task via API or the admin UI, you may encounter statuses such as:

| Status | Meaning | Action |
|---|---|---|
| `PENDING` | Task created and waiting to be processed | Keep waiting; inspect queue if unusually prolonged |
| `IN_PROGRESS` | Worker is processing the task | Monitor processing duration and logs if exceeding baseline |
| `SUCCESS` | Analysis processed successfully | Retrieve analysis ID and read Quality Gate for that exact analysis |
| `FAILED` | Server could not process the task | Read task error and Compute Engine logs, then fix the root cause |
| `CANCELED` | Task was canceled | Verify who/what canceled it and whether a rerun is needed |

Exact status names and sets should be verified against the platform's API/version. Never translate `PENDING` or `IN_PROGRESS` into `SUCCESS` simply because the scanner exited with code 0.

## 3. Linking Data Between Scanner and Server

After uploading, the scanner typically creates a metadata file so CI or subsequent steps can track the task. With SonarScanner, the common file is `report-task.txt`, usually located in the scanner working directory, e.g., `.scannerwork/report-task.txt`.

This file can contain fields such as:

- `projectKey`: the analyzed project.
- `serverUrl`: URL of the SonarQube server that received the report.
- `ceTaskId`: Compute Engine task identifier.
- `ceTaskUrl`: URL to query the task.
- `dashboardUrl`: link to the project dashboard.

Fields may vary by scanner and version. Read the actual file generated in the job rather than fabricating a task ID or URL from the project name.

Illustrative example of metadata contents:

```properties
projectKey=order-service
serverUrl=https://sonarqube.example.org
ceTaskId=AYxExampleTaskId
ceTaskUrl=https://sonarqube.example.org/api/ce/task?id=AYxExampleTaskId
dashboardUrl=https://sonarqube.example.org/dashboard?id=order-service
```

The values above are illustrative placeholders only. Do not commit metadata files containing internal details if repository policy forbids it. In CI, keep this file as a temporary artifact or read it directly in the same job to pass the task ID to the gate-waiting step.

### Why Must You Use the Exact Task ID?

A project can receive multiple concurrent analyses from different branches, PRs, or pipelines. If CI queries only the latest project status, an older job can misread a newer job's result or vice versa.

Link results using:

- Pipeline/run ID.
- Analyzed commit SHA.
- Project key.
- PR/branch metadata if applicable.
- `ceTaskId` of that exact upload.
- `analysisId` returned when the task completes.

Do not use overall dashboard status or "latest analysis" as the sole evidence for a specific pipeline.

## 4. Tracking Tasks via API

In SonarQube, the Compute Engine task API can be used to check a task's status by ID. A general flow is:

1. Read `ceTaskId` from `report-task.txt`.
2. Call the task API with that ID.
3. If the task is `PENDING` or `IN_PROGRESS`, continue waiting at a reasonable interval.
4. If the task is `FAILED` or `CANCELED`, stop and handle the failure.
5. If the task is `SUCCESS`, retrieve `analysisId`.
6. Use `analysisId` to query the Quality Gate status for that specific analysis.

Common example endpoints:

```text
GET /api/ce/task?id=<ceTaskId>
GET /api/qualitygates/project_status?analysisId=<analysisId>
```

APIs may vary by server version and security configuration. Consult the Web API documentation provided by your running server, especially when upgrading SonarQube.

### Example Task Response

Abbreviated illustrative response:

```json
{
  "task": {
    "id": "AYxExampleTaskId",
    "type": "REPORT",
    "componentKey": "order-service",
    "status": "SUCCESS",
    "analysisId": "AYxExampleAnalysisId",
    "submittedAt": "2026-12-13T10:15:00+0000",
    "executedAt": "2026-12-13T10:15:42+0000"
  }
}
```

When a task shows `SUCCESS`, it confirms the server processed the analysis. It does not by itself prove the Quality Gate is `OK`; query the gate status using the corresponding `analysisId`.

### Example Quality Gate Response

```json
{
  "projectStatus": {
    "status": "ERROR",
    "conditions": [
      {
        "metricKey": "new_coverage",
        "status": "ERROR",
        "actualValue": "62.0",
        "errorThreshold": "80.0"
      }
    ]
  }
}
```

This example shows that an analysis can process successfully while the Quality Gate still fails due to a condition. That is a valid quality outcome, distinct from a task processing error.

## 5. Waiting for the Quality Gate Directly in the Scanner

With SonarScanner and supporting versions, you can configure the scanner to wait for the Quality Gate after submitting the report. Two commonly used properties are:

- `sonar.qualitygate.wait=true`: instructs the scanner to wait for the Quality Gate result.
- `sonar.qualitygate.timeout`: maximum wait time, in seconds, as supported by the version.

Maven example:

```bash
./mvnw -B verify sonar:sonar \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=600
```

Scanner CLI example:

```bash
sonar-scanner \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=600
```

These commands must be adapted to the scanner, build tool, and version in use. Check official documentation for your version before putting it into a pipeline. When wait mode is enabled, CI duration includes server processing time; this is intentional when a required check must reflect the final gate.

### Pros and Cons of Wait Mode

**Pros:**

- Simpler configuration than writing a custom polling loop.
- Scanner can return failure if the Quality Gate is not met, depending on version behavior.
- The CI job maintains a direct link between the upload and the gate result.

**Considerations:**

- The job runner must stay occupied while the server processes.
- Scanner timeout and overall CI timeout must be compatible.
- If the server queue grows, pipeline duration can increase significantly.
- Not all scanner/build plugin integrations behave identically.

Wait mode fits when a pipeline needs a synchronous required check. If you want to split upload and gate-waiting into two jobs or receive results via webhook, pass the exact task ID/analysis ID between steps.

## 6. Waiting via Polling in CI

If the scanner lacks a suitable wait mode or the pipeline wants to separate upload and evaluation, CI can poll the task API.

A proper polling loop must:

- Use the exact `ceTaskId` from the submitted report.
- Include a delay interval between calls.
- Enforce an overall deadline/timeout.
- Handle pending, in-progress, success, failed, and canceled states distinctly.
- Query Quality Gate only after the task succeeds and returns `analysisId`.
- Never treat timeouts or API errors as gate pass.
- Never print tokens or authentication data to logs.

### Pseudocode

```text
taskId = read ceTaskId from report-task.txt
deadline = now + configuredTimeout

while now < deadline:
    task = GET ComputeEngineTask(taskId)

    if task.status is PENDING or IN_PROGRESS:
        sleep(pollInterval)
        continue

    if task.status is FAILED or CANCELED:
        fail with task error

    if task.status is SUCCESS:
        analysisId = task.analysisId
        gate = GET QualityGate(analysisId)
        return gate status

fail as TIMEOUT; do not report gate passed
```

### Illustrative Shell Example

The following example illustrates the flow; it requires `curl` and `jq`, verifying API endpoints/auth for your server version, and adding retry handling suitable for your CI.

```bash
set -euo pipefail

TASK_FILE=".scannerwork/report-task.txt"
TASK_ID="$(sed -n 's/^ceTaskId=//p' "$TASK_FILE")"
SERVER_URL="${SONAR_HOST_URL%/}"

if [ -z "$TASK_ID" ]; then
  echo "Missing ceTaskId in $TASK_FILE" >&2
  exit 1
fi

deadline=$((SECONDS + 600))
while [ "$SECONDS" -lt "$deadline" ]; do
  response="$(curl --fail --silent --show-error \
    --header "Authorization: Bearer ${SONAR_TOKEN}" \
    "${SERVER_URL}/api/ce/task?id=${TASK_ID}")"

  status="$(printf '%s' "$response" | jq -r '.task.status')"
  case "$status" in
    PENDING|IN_PROGRESS)
      sleep 5
      ;;
    FAILED|CANCELED)
      printf '%s\n' "$response" | jq '.task.errorMessage // .task'
      exit 1
      ;;
    SUCCESS)
      analysis_id="$(printf '%s' "$response" | jq -r '.task.analysisId')"
      gate="$(curl --fail --silent --show-error \
        --header "Authorization: Bearer ${SONAR_TOKEN}" \
        "${SERVER_URL}/api/qualitygates/project_status?analysisId=${analysis_id}")"
      gate_status="$(printf '%s' "$gate" | jq -r '.projectStatus.status')"
      printf 'Quality Gate: %s\n' "$gate_status"
      [ "$gate_status" = "OK" ]
      exit $?
      ;;
    *)
      echo "Unexpected task status: $status" >&2
      exit 1
      ;;
  esac
done

echo "Timed out waiting for Compute Engine task $TASK_ID" >&2
exit 1
```

This sample code must be tested against your actual environment. Some server versions or configurations may require different authentication; tokens must come from a secret store with least-privilege permissions to read tasks/gates. In production scripts, validate response schemas, empty fields, HTTP 429/5xx handling, backoff retries, URL encoding, and non-`OK` gate statuses per project policy.

## 7. Receiving Results via Webhook

Instead of polling, CI or an intermediary service can receive a webhook when analysis completes. SonarQube supports webhook configuration at appropriate levels depending on version; payloads can include project, task, revision, and Quality Gate details.

General flow:

1. CI creates a pipeline/run record and stores the commit SHA and PR ID.
2. Scanner uploads the report and records `ceTaskId`.
3. Callback service links the task ID to the waiting pipeline.
4. Server sends a webhook when analysis completes.
5. Callback verifies the sender, looks up or confirms the corresponding task/analysis.
6. Callback updates the check status for the right commit/PR.

### Advantages

- Eliminates continuous API calls while the task is waiting.
- Feedback can arrive close to when the server finishes.
- Reduces polling traffic when many pipelines run concurrently.

### Risks to Handle

- Webhooks may arrive late, be retried, or be delivered multiple times.
- The callback service may be temporarily unavailable.
- Payloads can be spoofed if the source is not verified.
- A project can have multiple concurrent analyses, so the callback must map to the right task/commit.
- Events can arrive out of order if a pipeline produces multiple reports.

Use HTTPS, verify webhook secrets/signatures if supported by your version, restrict endpoint permissions, and record event IDs/task IDs for idempotent processing. If the callback misses an event, have a fallback to query the task via API or handle timeouts explicitly.

## 8. Distinguishing Queue Delay from Processing Delay

Not every slow task is due to server processing resource shortages. Distinguish whether a task is waiting in the queue or already executing on a worker.

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| Task stays `PENDING` for long | Busy queue, few workers, many concurrent analyses | Check queue depth, pipeline schedule, and CE capacity |
| Task stays `IN_PROGRESS` for long | Large analysis, expensive plugins/rules, limited resources | Inspect CE task logs, CPU, memory, database, and project size |
| Task `FAILED` quickly | Malformed report, invalid data, plugin or server error | Read error message and CE logs |
| Task `SUCCESS` but gate query is slow | Slow API, database, or network; querying wrong analysis ID | Check response, server health, and analysis ID |
| CI stays pending after task finishes | Polling interval, webhook, or callback failure | Check CI logs, webhook delivery, and deadline |

### Queue Time

Queue time is the duration from when a task is submitted until a worker starts processing it. If many pipelines submit reports simultaneously, the queue can grow even if individual analyses are small.

Investigation steps:

- Check timestamps when multiple jobs run concurrently.
- Check the number of pending tasks.
- Look for pipeline retries or duplicate uploads.
- Check worker/concurrency limits per deployment architecture.
- Inspect server and database resources before adding workers.

### Processing Time

Processing time is how long the worker spends executing the task. It can grow due to large projects, many files, plugins, rules, multi-language analysis, or insufficient server resources.

Compare similar tasks by project, revision size, analyzer version, and plugins. Do not blindly increase worker count, as doing so can worsen CPU, memory, or database contention.

## 9. Diagnosing When Scanner Succeeds Without a Gate Result

Proceed sequentially from the upload data to the server task and gate result.

### Step 1: Confirm the Scanner Created Metadata

- Locate `report-task.txt` in the scanner workspace.
- Verify the file is non-empty.
- Read `serverUrl`, `projectKey`, `ceTaskId`, and `ceTaskUrl`.
- Verify the file belongs to the right job/revision.

If the file is missing, check scanner version, working directory, report path config, and whether the job clears the workspace before reading metadata.

### Step 2: Confirm the Right Server

- Does `serverUrl` in metadata match the server CI is querying?
- Is the pipeline mixing staging and production environments?
- Does a reverse proxy or context path alter the URL?
- Did the scanner send the report to a different instance than the one webhook/API calls?

A task ID is meaningful only on the server that created it. Do not query a task ID on a different instance and conclude the task does not exist.

### Step 3: Check the Compute Engine Task

- Use the exact `ceTaskId` to query the task.
- If `PENDING`, inspect the queue and continue waiting.
- If `IN_PROGRESS`, check processing duration and logs if prolonged.
- If `FAILED`, read the task error message and server logs.
- If `SUCCESS`, extract `analysisId` from the response.

### Step 4: Query the Quality Gate by Analysis ID

Do not query overall project status when you need the result of a specific run. Use the analysis ID from the newly completed task to avoid reading another analysis by mistake.

### Step 5: Verify CI Is Waiting Properly

- Is wait mode enabled in the job?
- If using polling, does the loop handle every status properly?
- If using webhooks, did the callback receive the event?
- Is the job timeout shorter than the server processing timeout?
- Does any script exit the job right after upload?
- Does any step swallow errors or force a pass status?

## 10. Common Configuration and Integration Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Scanner exits 0 without Quality Gate | Wait mode not enabled or no task-waiting step | Track `ceTaskId`, enable wait mode or polling/webhook |
| `report-task.txt` not found | Scanner ran in different workspace, file cleaned, or no upload | Check scanner working directory and artifact handoff |
| `ceTaskId` empty | Report metadata not generated or parser error | Read raw file, verify version and format |
| API returns 401/403 | Wrong/expired token or insufficient permissions | Issue suitable token and verify auth per version |
| API returns 404 for task | Wrong server, task ID, or task no longer retained | Compare `serverUrl`, ID, and retention/task history |
| Task pending long | Compute Engine queue backed up | Check queue, concurrency, and server load |
| Task failed | Server could not process report | Read error message and CE logs, fix and re-analyze |
| Task succeeds but gate ERROR | Quality Gate condition not met | Read condition and actual value; this is not an upload error |
| Pipeline timeout | CI timeout lower than queue/compute time | Set data-driven deadline and separate timeout alerts |
| Pipeline reads wrong gate | Queries latest project status instead of run's analysis ID | Link task ID → analysis ID → gate result |
| Webhook fails to update PR | Wrong endpoint, secret, TLS, or task/commit mapping | Check delivery logs, callback logs, and idempotency |

## 11. Handling FAILED Tasks

If a Compute Engine task is `FAILED`, a successful scanner upload is no longer sufficient evidence to accept the analysis. Read the error message and server-side logs.

Possible cause categories include:

- Report incompatible with server/analyzer version.
- Plugin or analyzer threw an exception.
- Server ran out of memory or hit a processing error.
- Database or Elasticsearch unavailable depending on deployment architecture.
- Invalid project/component metadata.
- Corrupted or incomplete report data.
- Permission, license, or feature configuration error depending on edition.

Procedure:

1. Save task ID, project key, commit SHA, and timestamp.
2. Read the task error message.
3. Cross-check Compute Engine logs and server logs around the same timestamp.
4. Determine whether the fault lies in the report, plugin, resources, or backing services.
5. Fix the cause before rerunning.
6. Rerun analysis on the right revision and verify the new task.
7. Clearly record that the old task failed and the new task is the final evidence.

Do not retry indefinitely when the cause is a configuration or input data error. Retries only help for transient errors and must have limits/backoff.

## 12. Designing Sensible Timeouts and Retries

Timeouts must reflect actual processing times and pipeline criticality.

Timeouts to distinguish:

- **Scanner upload timeout:** limit for sending the report.
- **CE wait timeout:** limit for waiting on the server task/gate.
- **HTTP request timeout:** limit for a single API call.
- **Pipeline/job timeout:** limit for total job or pipeline duration.
- **Webhook delivery/retry window:** window during which the system retries event delivery.

If pipeline timeout is shorter than normal p95 processing time, large PRs may fail intermittently. If timeout is too long, a stuck task can tie up runners and delay feedback.

### Retry Principles

- Retry transient network errors and HTTP 429/5xx with backoff.
- Do not retry indefinitely on 401/403 or data-driven `FAILED` tasks.
- Use the same task ID to track a single upload; do not start a new analysis just to re-check status.
- Enforce an overall deadline and log every retry.
- On timeout, report `TIMEOUT/UNKNOWN`; never treat it as pass.
- You may release the runner and handle callbacks asynchronously if CI architecture permits, but required checks must still await the final result before merge.

## 13. Ensuring CI Does Not Pass Too Early

A common design flaw is a scanner job exiting with code 0 right after uploading the report while the Quality Gate is evaluated later. If that job is a required check, SCM may allow merging before the gate produces a result.

To prevent this:

- Separate scanner upload status from Quality Gate status.
- Place the required check on a step that completes only after the final gate is confirmed.
- If using webhooks, keep the check status pending until a valid callback arrives.
- If using polling/wait mode, return success only when the gate status satisfies policy.
- Distinguish gate `ERROR` from analysis `FAILED` and timeout.
- Tie the check to the exact commit SHA/PR head.
- Prevent other jobs from overwriting the same check's status with stale results.

### Recommended Check Status Model

| CI check status | Condition |
|---|---|
| Pending | Scanner still uploading or server still processing |
| Success | Analysis task succeeded and Quality Gate passed per policy |
| Failure | Quality Gate failed or analysis task failed |
| Error/Timed out | Unable to determine result due to integration error or timeout |

Display status names vary by SCM platform. The critical rule is that indeterminate states must never turn into success.

## 14. Security When Querying APIs and Receiving Webhooks

Task and Quality Gate APIs can expose project details, findings, and internal status. Webhook callbacks are also an external request surface.

- Store tokens in CI's secret store; never write them to files or logs.
- Use tokens with required read permissions; avoid admin tokens for routine jobs.
- Pass tokens via headers using mechanisms supported by the server.
- Use HTTPS and verify TLS.
- For webhooks, verify secrets/signatures if supported by your version.
- Validate project key, task ID, commit SHA, and status before updating a PR.
- Prevent replay/duplicate events via idempotency key or task ID.
- Do not print internal report/task URLs in public logs if they expose sensitive info.
- Write audit logs for check status changes and exceptions.

## 15. Integration Examples in Two Patterns

### Pattern A: Scanner Waits for Quality Gate

```bash
./mvnw -B verify sonar:sonar \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=600
```

The CI job completes only after the scanner receives the gate result or times out. This is simple if supported by the scanner/build plugin and the wait fits within the job timeout.

### Pattern B: Separate Upload and Polling

```text
Job 1: Build + test + scanner upload
       └── outputs report-task.txt or ceTaskId

Job 2: Read ceTaskId
       ├── Poll CE task
       ├── If PENDING/IN_PROGRESS: keep waiting
       ├── If FAILED/CANCELED: fail check
       └── If SUCCESS: extract analysisId and query Quality Gate

Job 3: Update required PR check based on gate result
```

When using separate jobs, the artifact holding the task ID must be transferred securely and tied to the run/commit. Job 2 must never grab a task ID from another run or read overall project status.

### Pattern C: Upload and Webhook

```text
CI upload report ──> Server/Compute Engine
       │                    │
       └── save task mapping └── webhook on completion
                                  │
                                  v
                         Callback service verifies
                                  │
                                  v
                         Updates PR check for exact SHA
```

This approach avoids tying up runners during server processing, but requires operating a callback service, securing its endpoint, and having a recovery mechanism if webhooks are lost.

## 16. Logs and Details to Collect

During investigation, gather details from the same run:

- Pipeline ID, job ID, and start/end timestamps.
- Commit SHA, branch, PR ID, and project key.
- Scanner version and executed command (with secrets masked).
- Scanner logs from start through upload.
- Contents of `report-task.txt` with non-shareable info redacted.
- `ceTaskId`, `ceTaskUrl`, and server URL.
- API responses for CE task and Quality Gate.
- Task submitted, started, and completed timestamps if available.
- Webhook delivery logs or polling logs.
- Server/Compute Engine logs matching the timestamps.

In self-hosted SonarQube deployments, server logs typically include files such as `ce.log`, `web.log`, `es.log`, and aggregate logs; exact locations depend on installation/container/orchestrator setup. `ce.log` is particularly helpful when task processing fails. For managed services, use provider-permitted logs/diagnostics.

Never post tokens, authorization headers, private URLs with credentials, or reports containing sensitive data to public tickets.

## 17. Common Mistakes

| Mistake | Consequence | Proper practice |
|---|---|---|
| Treating scanner exit 0 as gate passed | PR may merge before server finishes processing | Wait for CE task and Quality Gate result |
| Polling latest project status | Reads analysis from another branch/PR by mistake | Use `ceTaskId` then `analysisId` from the exact run |
| Checking only task `SUCCESS` | Misses Quality Gate `ERROR` | Query the gate after CE success |
| Treating timeout as pass | No gate evidence yet CI stays green | Return timeout/error or pending per policy |
| Polling too aggressively | Increases API load and log noise | Use sensible intervals/backoff or webhooks |
| Swallowing all scanner errors | Hides upload/auth/server failures | Separate gate status from technical failures |
| Adding workers without measuring queue | Increases CPU/database contention | Measure queue depth and processing time first |
| Unverified webhook source | Spoofed requests could update PR status | Use HTTPS, secret/signature, task mapping, and idempotency |
| Not binding result to commit SHA | Check status may apply to wrong revision | Verify SHA/PR before updating |
| Retrying a new analysis to check an old task | Adds load and creates hard-to-trace tasks | Track the current task ID; re-upload only when needed |

## 18. Troubleshooting Checklist

- [ ] Confirmed scanner command uploaded the report and recorded task metadata.
- [ ] Read `ceTaskId` from the job's exact `report-task.txt`.
- [ ] Verified `serverUrl` points to the right SonarQube instance.
- [ ] Confirmed project key and commit SHA match the pipeline.
- [ ] Queried the exact Compute Engine task.
- [ ] Distinguished `PENDING`, `IN_PROGRESS`, `SUCCESS`, `FAILED`, and `CANCELED`.
- [ ] If task failed, read error message and CE/server logs.
- [ ] If task succeeded, extracted `analysisId` from that task.
- [ ] Queried Quality Gate using the analysis ID.
- [ ] Distinguished gate `ERROR` from server processing errors.
- [ ] Verified wait mode, polling, or webhook is functioning.
- [ ] Scanner/job/pipeline timeouts are compatible with actual processing times.
- [ ] Timeouts, API errors, or pending tasks are not treated as pass.
- [ ] Required check is updated for the right commit SHA/PR.
- [ ] Tokens/webhooks are secured and absent from logs.
- [ ] After fixing, reran analysis on the right revision and saved the new task ID.

## Conclusion

Scanner success usually confirms only that the report was generated and sent to the server; Compute Engine may still need to queue, process the analysis, and compute the Quality Gate. For CI to make reliable decisions, track the exact `ceTaskId`, wait for the task to complete, extract `analysisId`, and query the gate for that specific analysis. Wait mode, polling, or webhooks can be used depending on architecture, but timeouts and integration errors must be surfaced clearly and never turned into a pass. When the pipeline accurately links tasks, commit SHAs, projects, and PRs, the team can distinguish scanner errors, server processing failures, and failed gates, diagnosing the right root cause without skewing merge decisions.