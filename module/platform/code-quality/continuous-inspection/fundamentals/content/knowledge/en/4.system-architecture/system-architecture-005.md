# Distinguishing Scanner Completion from Server-Side Processing Completion

## 1. Why Distinguish These Two States?

In a continuous code quality inspection workflow, the scanner typically runs in a commit, pull request (PR), or CI environment. The scanner reads source code, collects test data, applies relevant rules, and generates an analysis report. The report is then sent to the code quality server for processing and result storage.

These two pieces of work can happen in different processes and at different times. The scanner may have finished creating and submitting the report while the server is still queuing or computing the results. The server may need time to parse the report, reconcile against the quality profile, update issues and measures, and evaluate the quality gate.

Therefore, a message stating the scanner exited successfully does not necessarily mean final analysis results are ready. If CI marks a PR as passing the moment the scanner exits with success, the pipeline may overlook server-side processing failures or read the quality gate from a previous analysis run.

To design a reliable pipeline, distinguish:

- **Scanner completion:** work on the runner side finished according to the scanner's contract. Typically, the report was generated and the server received or accepted the processing request.
- **Server-side processing completion:** the analysis task on the server reached a terminal state; results for that specific analysis run have been computed and stored, including the quality gate status if the system includes that step.

Status names and wait behavior can vary across products, versions, and configurations. Rely on the documentation of your scanner and the server API to determine the exact meaning of exit codes and upload responses.

## 2. Two Sides Handling Two Kinds of Work

### 2.1. Scanner Running in the CI Environment

The scanner is typically installed or downloaded inside a CI runner. Depending on the ecosystem, the scanner may be a standalone CLI, a build plugin, or a step integrated with an analysis tool. Its work usually includes:

1. Reading project configuration, branch, commit, and server connection details.
2. Determining the source scope to analyze and excluded files.
3. Collecting build info, dependencies, program structure, or compilation data if needed.
4. Analyzing code according to scanner capabilities and client-side rules.
5. Reading test reports, coverage reports, or supplemental data supplied by the pipeline.
6. Packaging results into a report in a format supported by the server.
7. Submitting the report and run identification metadata to the server.

Upon finishing these steps, the scanner process may terminate. Its final output typically indicates whether the upload succeeded or returns a task identifier for tracking. Some integrations can wait for server processing within the same CI step; others exit immediately after submitting the report. Do not infer this behavior merely from a command name or a "success" log line.

### 2.2. Server Receiving and Processing Reports

A code quality server typically has components handling the following tasks:

- **Ingestion API:** authenticates project details, access permissions, report format, and uploaded payload.
- **Task queue:** records the request and places the task into a processing queue.
- **Background processor:** reads the report, applies server-side analysis configuration, computes metrics, and updates issues.
- **Data store:** stores analysis results, history, issues, measures, and related statuses.
- **Quality gate evaluator:** checks results against gate conditions configured for the project or new code.
- **Results API/pages:** serves task status, analysis results, and quality gates to CI, the web UI, or other integrations.

This is a common logical model. A product may bundle components into a single service, use multiple workers, or include extra indexing and data synchronization steps. What matters is that report receipt and report processing are two distinct milestones.

## 3. Lifecycle of an Analysis Run

A generalized flow can be described as follows:

```mermaid
sequenceDiagram
    participant CI as CI Runner
    participant Scanner as Scanner
    participant API as Server API
    participant Queue as Task Queue
    participant Worker as Analysis Worker
    participant Store as Result Store
    participant Gate as Quality Gate

    CI->>Scanner: Run analysis for commit
    Scanner->>Scanner: Read code, build data, test reports
    Scanner->>Scanner: Generate report
    Scanner->>API: Upload report and metadata
    API->>API: Authenticate and accept
    API->>Queue: Create task
    API-->>Scanner: Accept upload and return task ID
    Scanner-->>CI: Scanner process exits
    Queue->>Worker: Dispatch task for processing
    Worker->>Worker: Parse report and compute measures/issues
    Worker->>Store: Store analysis results
    Worker->>Gate: Request gate evaluation
    Gate->>Store: Read measures and gate conditions
    Gate->>Store: Store gate status
    Worker->>Store: Mark task complete
    CI->>API: Query status by task ID
    API-->>CI: Task complete and gate result
```

The diagram shows a common layout. In actual implementations, gate evaluation may happen inside the worker or a separate service; the task may be marked complete once all required results are stored. CI may also receive notifications via webhook instead of polling continuously.

### 3.1. Milestones to Recognize

| Milestone | Responsible Component | Required Evidence |
|---|---|---|
| Scanner started | CI runner | Command log, project key, branch, and commit |
| Local analysis finished | Scanner | Log showing analysis steps finished and report created |
| Upload accepted | Server API | Valid upload response, typically with task ID or reference code |
| Task queued | Server | Task exists in pending or equivalent state |
| Server processing | Worker/server | Task in running/in-progress state |
| Results saved | Server/store | Analysis ID or result record matching the task |
| Quality gate evaluated | Gate service/server | Gate status for that exact analysis |
| Task finished | Server | Terminal state: success, failed, or canceled |

Not every system exposes each milestone publicly. When only a task ID and terminal status are available, CI should rely on those two pieces along with the gate result linked to the task.

## 4. Meaning of "Scanner Succeeded"

Scanner success usually proves that the scanner execution step completed according to the tool's contract. Depending on the tool, this may include reading configuration, analyzing code, generating a report, and uploading the report successfully.

It does not automatically prove that:

- The server has finished processing the report.
- All metrics and issues have been updated in the result store.
- The quality gate for the new analysis run has been computed.
- The PR is displaying results for the current commit.
- All quality gate conditions passed.

For example, the scanner uploads a report and receives an "accepted" response with a task ID. Afterward, a server-side worker starts processing. If the worker fails while parsing the report, updating data, or computing metrics, the scanner may have exited successfully earlier, yet the analysis run still failed.

Some scanners or plugins offer an option to wait for the server-side task to finish. When properly enabled and confirmed by documentation, the CI step can cover background processing time. However, verify exactly which milestone that option waits for: upload accepted, task finished, or quality gate available. These milestones are not necessarily identical.

## 5. Meaning of "Server-Side Processing Completed"

Server-side processing completion means the analysis task has reached a terminal state per the system's protocol. When the terminal state is success, the system has typically:

- Read and validated the ingested report.
- Computed issues and measures within supported scope.
- Linked results to the corresponding project, branch, pull request, or commit.
- Saved results and the analysis run identifier.
- Evaluated the quality gate if required by configuration and analysis type.

The key distinction is separating **task processing succeeded** from **quality gate passed**. These are two different outcomes:

| Processing Status | Quality Gate | Interpretation |
|---|---|---|
| Success | Passed | Analysis finished and gate conditions passed |
| Success | Failed | Analysis finished, but one or more gate conditions failed |
| Success | Not applicable/unavailable | Analysis finished, but analysis type or config does not produce a corresponding gate; check CI policy |
| Failed | No reliable result | Server failed to finish analysis; investigate task error |
| Pending/in progress | No final result yet | Cannot conclude whether gate passed or failed |

A failed quality gate does not mean the scanner or server crashed. The system may have processed everything accurately and detected that code quality missed thresholds. Conversely, a successful processing task does not mean the gate passed.

## 6. State Model and Failure Branches

Status names vary by platform, but can map onto the following conceptual model:

```mermaid
stateDiagram-v2
    [*] --> ScannerRunning
    ScannerRunning --> ReportReady: Local analysis succeeded
    ScannerRunning --> ScannerFailed: Configuration or analysis error
    ReportReady --> Uploading
    Uploading --> UploadAccepted: Server accepted
    Uploading --> UploadFailed: Network, auth, or payload error
    UploadAccepted --> Queued
    Queued --> Processing
    Processing --> ServerSucceeded: Results stored
    Processing --> ServerFailed: Worker processing error
    Processing --> Canceled: Task canceled
    ScannerFailed --> [*]
    UploadFailed --> [*]
    ServerSucceeded --> [*]
    ServerFailed --> [*]
    Canceled --> [*]
```

In this model, `UploadAccepted` only means the server received the request. It is not `ServerSucceeded`. Names in the diagram are illustrative; when implementing, map to actual status values provided by the API.

Failures should be categorized separately:

1. **Scanner failure:** missing config, unreadable source, build integration error, failure to generate report, or local scanner crash.
2. **Upload failure:** invalid token, insufficient permissions, missing project, malformed payload, size limits, or network errors.
3. **Queue/processing failure:** task accepted but not processed, worker out of resources, invalid report, or server internal error.
4. **Quality gate failure:** task completed with valid results that fail quality conditions.
5. **Timeout/unknown:** CI exceeded its wait limit before observing a terminal status. This is an inconclusive state, not proof of a passing gate.

Accurate classification routes incidents to the right owner: pipeline maintainers, server administrators, tool developers, or code owners.

## 7. CI Must Wait for the Exact Result Before Deciding

A reliable pipeline must accomplish three things: submit the analysis, track the exact task, and retrieve the quality gate of that specific analysis run.

Generalized flow:

1. Run the scanner for a specific commit.
2. Check the scanner exit code and confirm the upload was accepted.
3. Extract the task ID or reference code returned from the upload.
4. Poll task status via API or wait for a configured webhook.
5. Proceed only once the task reaches a terminal state.
6. If the task succeeded, retrieve the quality gate linked to that analysis.
7. Feed the gate result into CI status: if passed, proceed per policy; if failed, mark the quality check as failed.
8. If the task errored or timed out, report an incomplete analysis status for investigation.

Illustrative pseudocode:

```text
task = run_scanner_and_upload(commit_sha)

if task.upload_not_accepted:
    fail_pipeline("Failed to submit analysis report")

deadline = now() + configured_timeout

while now() < deadline:
    status = get_server_task_status(task.id)

    if status == "PENDING" or status == "IN_PROGRESS":
        wait_with_backoff()
        continue

    if status == "FAILED" or status == "CANCELED":
        fail_pipeline("Server failed to complete analysis")

    if status == "SUCCESS":
        gate = get_quality_gate(task.analysis_id)
        if gate == "PASSED":
            pass_quality_check()
        elif gate == "FAILED":
            fail_quality_check()
        else:
            mark_result_inconclusive()

if now() >= deadline:
    mark_result_inconclusive("Timed out waiting for server-side processing")
```

This is pseudocode, not an API or syntax for a specific product. Status names, how `analysis_id` is fetched, and how the gate is read must follow the contract of the integrated platform.

### 7.1. Do Not Use Scanner Exit Code as a Proxy for Quality Gate

A scanner's exit code usually reflects the execution outcome of the scanner process. If the scanner merely uploads a report and exits, code `0` may only prove the scanner step succeeded. CI needs a separate step to wait for the server-side task and evaluate the gate.

If the tool offers a quality-gate wait mode, check documentation for the version in use and verify in logs that the pipeline actually waits until the gate result arrives. Never assume every plugin or scanner version behaves identically.

### 7.2. Handle Timeouts Under Explicit Policy

Processing time can grow when the server has a large backlog, large reports, many modules, or resource-constrained workers. CI should configure an appropriate timeout and report clearly upon expiration.

On timeout, the pipeline can mark the status inconclusive, retry status queries within limits, or fail the job under a fail-closed policy. Never transition to passed simply because no error response arrived. If an organization allows merging when the analysis system is temporarily unavailable, that must be an approved, separately recorded exception policy.

### 7.3. Polling Must Be Bounded

If CI polls status itself, it should:

- Use increasing intervals (backoff) or a cadence suited to normal processing duration.
- Set an overall deadline and maximum query count.
- Log the latest status and task ID on timeout.
- Handle transient network errors differently from a failed task status.
- Avoid spawning multiple concurrent polling loops for the same task.

Overly aggressive polling increases API load without making workers faster. For systems supporting webhooks, webhooks can reduce continuous polling; still authenticate senders and provide a fallback lookup when notifications are lost.

## 8. Binding Results to the Right Commit and PR

A subtle bug is CI waiting on the wrong task or reading results from an earlier analysis run. This often happens when multiple commits on the same branch are analyzed close together, multiple PRs share a project, or pipelines run concurrently.

To prevent mismatches, bind and store:

- Task ID returned by the server upon accepting the report.
- Analysis ID or result key produced by the task.
- Commit SHA analyzed by the scanner.
- Branch or pull request key.
- Project key and server environment.
- Upload timestamp and task completion timestamp.

CI should query by the task ID or analysis ID of the current run. Never ask merely "has the latest analysis for the project finished?", because another pipeline may have just created a newer analysis. If querying by project or branch is unavoidable, verify the commit SHA in the result before using its gate for a decision.

Example: pipeline A analyzes commit `a1b2c3`, while pipeline B analyzes commit `d4e5f6` on the same branch. If A simply reads the latest result, it may accidentally pick up B's gate. Each pipeline must retain its own task ID from the upload response and use that ID throughout the wait step.

## 9. Webhooks and Polling

### 9.1. Polling

Polling is when CI periodically asks the server for task status. It is straightforward to implement and suits short pipelines, provided backoff, deadlines, and network error handling are present.

Advantages:

- CI controls wait duration and retry logic.
- No need for an externally reachable callback endpoint.
- Can resume querying after a transient API failure.

Limitations:

- Generates additional requests while waiting.
- Detects completion slightly delayed by the polling interval.
- Can create unnecessary load if many jobs poll frequently.

### 9.2. Webhooks

A webhook is a notification sent by the server to a CI endpoint or integration when an event happens, such as task completion. This fits setups where the server can send callbacks and CI has a reliable receiver.

When using webhooks:

- Validate signatures, tokens, or platform-supported authentication.
- Verify the task ID and associated commit/analysis.
- Handle duplicate callbacks idempotently.
- Do not assume notifications always arrive in order or never get dropped.
- Maintain a fallback status lookup path when a callback never arrives.

A webhook may indicate task completion, yet CI may still need to fetch quality gate details if the payload omits full results. "Task complete" notifications must also be separated from "gate passed."

## 10. Server Finished Processing but UI Has Not Updated

In some architectures, after a task finishes processing, results are further synced to search indexes, caches, dashboards, or PR integration systems. Consequently, a brief lag may appear between terminal task status and the UI displaying fresh data.

This is a presentation milestone distinct from analysis processing. When encountering it:

1. Check task status and analysis ID via the official API.
2. Verify results belong to the right commit and branch.
3. Check the quality gate via the recommended endpoint or integration.
4. If the API already has results while the UI lags, check caches, indexes, or UI synchronization jobs.
5. If the API also lacks results, investigate the task or background processing service.

Do not conclude a server task failed merely because a dashboard has not refreshed. Conversely, do not rely on a stale dashboard to claim a new gate passed. CI must select a status source with a clear, stable contract.

## 11. Diagnosing by Symptom

| Symptom | Possibilities to Check | Evidence to Collect |
|---|---|---|
| Scanner fails before upload | Config, source read permissions, build, dependencies, or local analysis failure | Exit code, scanner logs, commit, and runner config |
| Scanner succeeds but no task ID | Upload response, integration version, or logging behavior | HTTP/API response, upload log, and project key |
| Task ID exists but task stays pending long | Queue backlog, worker load, resource limits | Task status, wait time, queue depth if available |
| Task transitions to failed | Invalid report, worker error, incompatible data, or server error | Task error details, server logs, and task ID |
| Task succeeds but gate failed | Gate conditions genuinely failed | Analysis ID, gate conditions, issues, and measures |
| Gate missing or indeterminate | Gate not evaluated yet, analysis type has no gate, or config not applied | Analysis type, project config, and gate API |
| CI passed but UI shows stale results | CI may have read wrong task/gate or UI not yet synced | Task ID, commit SHA, analysis ID, and UI update timestamp |
| Timeout though task later succeeded | CI deadline too short or polling stopped too early | Processing duration, polling history, and configured timeout |

When investigating, preserve both scanner-side logs and server-side reference IDs. A log stating only "scanner success" is insufficient to find root causes when background tasks fail.

## 12. Design Practices for Reliable Pipelines

### 12.1. Use End-to-End Identifiers

Create a record or log entry for every analysis run containing task ID, analysis ID, project key, commit SHA, branch/PR, and timestamp. Retain these details in CI logs to correlate scanner, API, and worker events.

### 12.2. Separate Three Pipeline Outcomes

At minimum, distinguish:

- **Analysis submission:** could the scanner send the report and did the server accept it?
- **Server processing:** did the server finish processing the task?
- **Quality decision:** did final results pass the quality gate?

These three outcomes should appear separately in logs or job statuses. That way, teams know whether the pipeline failed due to infrastructure, analysis processing, or code quality.

### 12.3. Ensure Controlled Retries

Network failures may prevent CI from receiving a response even though the server accepted the report. Blindly re-running the entire scanner can flood the system with multiple tasks for the same commit. Understand platform retry behavior, persist the task ID as soon as received, and query status before re-submitting when possible.

Do not assume the server automatically deduplicates all reports. If multiple tasks exist for the same commit, CI still needs to know which task belongs to the current pipeline and which serves as the authoritative decision basis.

### 12.4. Keep Analysis Configuration Consistent

Results can diverge if scanner and server run incompatible versions, quality profiles change between runs, or coverage data belongs to another commit. Record scanner, server, profile, and gate versions along with test report origins. When comparing results, verify measurement conditions are equivalent.

### 12.5. Do Not Ignore Indeterminate States

If a task cannot be found, the API is unreachable, or a timeout occurs, the pipeline should surface an "inconclusive" status. Organizational policy may decide to block merges or require authorized exception handling, but a technically indeterminate state must never be converted into quality gate passed.

## 13. Example: A PR Where Scanner Succeeded While Server Is Processing

Suppose a PR modifies a billing module. CI runs the scanner and logs show:

```text
Scanner analysis completed.
Report uploaded successfully.
Server task: task-7f31
```

At that moment, CI knows the scanner finished and the server accepted the report. CI does not yet know whether the PR's quality gate passed or failed.

Moments later, the API returns:

```text
task_id: task-7f31
status: IN_PROGRESS
```

The pipeline continues waiting on its configured cadence. Afterward, the API returns:

```text
task_id: task-7f31
status: SUCCESS
analysis_id: analysis-91ac
```

CI uses `analysis-91ac` to fetch the quality gate. If the result is `FAILED`, the pipeline marks the quality check step as failed and displays violated conditions. If `PASSED`, the pipeline can proceed with remaining release checks.

In this example, the scanner finished before the server completed processing. The pipeline can only render a quality verdict after obtaining the terminal status of the exact task and corresponding gate. If the API still returns `IN_PROGRESS` when the deadline expires, the outcome must be recorded as inconclusive or failed due to timeout per defined policy.

## 14. Scanner-to-Server Integration Checklist

- [ ] Identified whether the scanner performs local analysis, uploads, or also waits for server-side processing.
- [ ] Read documentation on exit code semantics and final responses for the scanner version in use.
- [ ] Confirmed upload acceptance and saved the task ID or reference code.
- [ ] Tracked task status to a terminal state using API or webhook.
- [ ] Distinguished task success from quality gate passed.
- [ ] Retrieved gate by the task/analysis of the exact commit, branch, and PR.
- [ ] Implemented timeouts, backoff, retry limits, and handling for indeterminate states.
- [ ] Classified scanner failure, upload failure, server processing failure, and gate failure separately.
- [ ] Logged task ID, analysis ID, commit SHA, project key, and timestamps.
- [ ] Verified behavior when multiple pipelines analyze the same project concurrently.
- [ ] Provided a fallback plan when webhooks are lost or UI sync lags.
- [ ] Never mark a quality gate as passed based solely on scanner exit code or upload accepted status.

## 15. Core Principles to Remember

The scanner and the server are two halves of a distributed analysis workflow. The scanner collects data and submits reports from the CI environment; the server ingests, queues, processes, stores results, and evaluates quality gates. One part can finish while the other is still running.

When integrating into commits, PRs, and CI, track the exact task of the current analysis run, wait for the server-side terminal state, and read the quality gate of that exact analysis. Doing so lets pipelines separate tool bugs, infrastructure failures, and code quality issues while preventing merge decisions from relying on stale or incomplete results.
