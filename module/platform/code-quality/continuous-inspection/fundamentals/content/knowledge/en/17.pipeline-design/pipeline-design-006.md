# Handling Asynchronous Analysis Servers and Waiting for Terminal Status

## 1. Why Do Analysis Servers Typically Process Asynchronously?

In continuous inspection, a scanner usually runs in CI to collect source code, build metadata, test reports, and other analysis data. After sending data to the server, the pipeline needs to know the analysis results and quality gate before deciding whether to allow merging or continue releasing.

For small projects, the server can handle requests within a single call. However, code analysis often involves heavy work: unpacking data, detecting languages, executing rules, computing measures, updating databases, creating issues, and evaluating the quality gate. Large projects or multiple concurrent pipelines can push work beyond how long an HTTP request should wait.

Therefore, many platforms adopt an **asynchronous processing** model:

1. CI sends analysis data to the server.
2. The server confirms receipt of the request and returns a task reference ID.
3. The task is placed in a queue.
4. A server-side worker picks up the task and executes the analysis.
5. CI or an integration component monitors the task status.
6. When processing completes, the server publishes results and quality gate status.
7. The pipeline uses the terminal result to decide the next step.

The key point is that **submitting a task successfully does not mean analysis has finished**. The pipeline must wait until the server confirms a terminal status before reading the gate result.

## 2. Components in an Asynchronous Model

A typical architecture includes these components:

| Component | Responsibility |
|---|---|
| CI runner | Builds, tests, runs the scanner, and orchestrates pipeline steps |
| Scanner/client | Collects data, packages, and uploads analysis reports |
| Analysis API | Authenticates requests, ingests data, and creates tasks |
| Task queue | Stores pending tasks and distributes work |
| Analysis worker | Picks up tasks, runs rules, computes measures, and generates findings |
| Result store/database | Stores task state, issues, measures, and metadata |
| Quality gate evaluator | Evaluates results against gate conditions |
| Status API | Lets clients query task status and results |
| Webhook/event service | Sends notifications when a task or gate yields a new result |
| CI status/check | Displays results and allows the pipeline to proceed or stop |

Conceptual flow:

~~~mermaid
flowchart TD
    A[CI runner] --> B[Scanner collects and uploads report]
    B --> C[Analysis API]
    C --> D[Task ID and receipt confirmation]
    D --> E[Task queue]
    E --> F[Analysis worker]
    F --> G[Run rules and compute measures]
    G --> H[Result store]
    H --> I[Quality gate evaluator]
    I --> J[Terminal status and gate result]
    J --> K[Status API]
    J --> L[Webhook / event]
    K --> M[CI polling]
    L --> N[CI callback receiver]
    M --> O[Pipeline decision]
    N --> O
~~~

Products may combine the API, queue, worker, or gate evaluator into a single service. The diagram describes logical responsibilities rather than claiming every deployment requires separate servers.

## 3. Distinguishing Three Important Status Milestones

When integrating a scanner into CI, separate three questions:

1. **Did the scanner submit data successfully?**
2. **Did the server finish processing the task?**
3. **Did the analysis result pass the quality gate?**

These are three distinct milestones.

### 3.1. Successful Scanner Submission

A scanner may exit with code 0 once the server has received the payload or created a task. That outcome only confirms the submission step under the scanner's contract.

The task may still be waiting in the queue, actively processing on a worker, or fail later due to an analysis error.

### 3.2. Server-Side Task Completion

The server must complete task processing: reading data, executing rules, computing measures, persisting results, and performing required steps to publish the analysis status.

A task can succeed technically while the quality gate still fails. That is not a task processing error; it is the outcome of quality evaluation.

### 3.3. Quality Gate Passed or Failed

The quality gate is evaluated on processed analysis results. The gate can pass or fail based on conditions such as new findings, coverage, or duplication.

Example:

| Milestone | Outcome | Meaning |
|---|---|---|
| Scanner upload | Succeeded | Server received the data |
| Server task | Succeeded | Analysis completed and results were published |
| Quality gate | Failed | Results did not satisfy quality policy |

The pipeline must distinguish gate failed from task failed. Gate failed is typically an intentional quality decision; task failed is a technical problem leaving no trustworthy analysis result.

## 4. Task ID and Relationship to the Commit

Upon receiving data, the server typically returns a task ID or equivalent reference. CI must store this ID to query the exact task.

The task ID should be linked to:

- Project or project key.
- Branch and pull request.
- Analyzed commit SHA.
- Build number or pipeline run ID.
- Submission timestamp.
- Scanner version and relevant configuration.

Do not simply look up the "latest task of the project." When multiple pipelines run concurrently, the latest task might belong to a different commit. Using the wrong task can cause a PR to receive another build's gate result.

A reliable linkage method is storing the task ID directly in the submission job and passing it to the wait/poll step and the gate-reading step. Each pipeline run must maintain its own reference.

### 4.1. Example Metadata Attached to a Task

~~~text
project_key: payment-service
branch: feature/new-checkout
pull_request: 482
commit_sha: 8f2c...
pipeline_run: 19027
analysis_task_id: task-abc123
submitted_at: 2026-12-13T10:15:00Z
~~~

This is an illustrative structure. Actual field names depend on the CI and analysis platform. Never include authentication tokens or secrets in this metadata.

## 5. Task Lifecycle and States

An asynchronous task typically passes through several states. Exact names depend on the platform, but they map to these groups:

| State Group | Meaning | What Should CI Do? |
|---|---|---|
| Submitted / Accepted | Server received the request | Store task ID and start tracking |
| Pending / Queued | Task is waiting for a worker | Keep waiting per polling schedule |
| In progress / Processing | Worker is processing | Wait; do not resubmit the same task |
| Success / Completed | Analysis completed | Read analysis result and quality gate |
| Failed / Error | Task processing failed | Stop per policy, collect errors, and diagnose |
| Canceled / Aborted | Task was cancelled | Identify cause and decide whether to rerun |
| Expired / Unknown | Task no longer queryable or ID is invalid | Check retention, task ID, and pipeline history |

Not every platform exposes all of these states. Some systems have only PENDING, IN_PROGRESS, SUCCESS, and FAILED; others use separate states for the gate.

### 5.1. Intermediate States Are Not Final Results

Pending, Queued, or In progress only indicate the task has not finished. CI must not treat them as passed or failed.

If the pipeline proceeds right after receiving Accepted, deployment could run before the quality gate is evaluated. If the pipeline fails immediately upon seeing In progress, every analysis taking noticeable time gets falsely flagged as an error.

### 5.2. Task Success Does Not Guarantee Gate Passed

Task Success usually means the server finished processing. CI must then fetch the gate status for that exact analysis. The gate may be:

- Passed: all configured conditions are met.
- Failed: at least one condition is unmet.
- Not evaluated / no gate: no gate conditions configured or not applicable.
- Pending: gate not yet evaluated or results not yet published.

State names and update order vary across platforms. Clients must use officially documented APIs or mechanisms to determine the final gate state.

## 6. Polling: CI Actively Queries Status

Polling is when CI periodically calls the Status API to check whether a task has completed.

A general cycle:

1. Scanner uploads data and receives a task ID.
2. CI calls the status endpoint with the task ID.
3. If the task is pending or processing, CI waits for an interval.
4. CI calls the Status API again.
5. Upon receiving a terminal status, CI exits the loop and handles the result.
6. If the maximum wait time is exceeded, CI terminates per timeout policy.

Illustrative pseudocode:

~~~text
task_id = submit_analysis(report)

deadline = now() + MAX_WAIT

while now() < deadline:
    task = get_task_status(task_id)

    if task.status == SUCCESS:
        gate = get_quality_gate(task.analysis_id)
        handle_gate(gate)
        exit

    if task.status in [FAILED, CANCELED]:
        fail_pipeline_with_task_error(task)

    sleep(POLL_INTERVAL)

fail_pipeline_with_timeout(task_id)
~~~

This is conceptual logic, not a universal API or syntax across all products.

### 6.1. Choosing Reasonable Polling Intervals

Polling too frequently increases load on the Status API and CI runner without speeding up server workers. Polling too infrequently increases latency in detecting terminal results.

Increasing intervals (backoff) can be used, for example:

| Check Attempt | Suggested Wait Interval |
|---|---:|
| 1 | 5 seconds |
| 2 | 10 seconds |
| 3 | 15 seconds |
| Subsequent checks | Up to 20–30 seconds |

Actual values should reflect platform SLA, typical analysis duration, and API limits. If the server returns Retry-After, the client should respect that guidance.

### 6.2. Avoiding Busy Polling

Never call the API continuously in a tight loop without sleep or with tiny intervals. Busy polling causes:

- Unnecessary request volume.
- Heavy load when many jobs run concurrently.
- Higher risk of hitting rate limits.
- Noisy, hard-to-read pipeline logs.
- Zero reduction in server-side processing time.

Log status only on state transitions or at sparse intervals rather than printing on every high-frequency loop iteration.

## 7. Webhooks and Events: Server Proactively Notifies

Webhooks let the server send notifications to an endpoint when a task finishes or a gate produces a result. Compared to polling, webhooks can reduce Status API calls and lower event latency.

General flow:

~~~mermaid
sequenceDiagram
    participant CI as CI runner
    participant API as Analysis API
    participant Q as Queue/Worker
    participant WH as Webhook receiver
    CI->>API: Submit report
    API-->>CI: Task ID
    API->>Q: Enqueue task
    Q->>Q: Process analysis
    Q->>WH: Notify task completion
    WH->>CI: Deliver event / update check
    CI->>API: Fetch final result and gate
    API-->>CI: Task result + gate status
~~~

Webhooks typically require an endpoint reachable from the analysis server. In many hosted CI environments, runners are ephemeral processes without stable inbound endpoints. In those cases, polling may be simpler, or an intermediary service is needed to receive webhooks and update PR statuses.

### 7.1. Authenticating Webhooks

Webhooks must be authenticated to prevent untrusted parties from injecting spoofed events. Depending on the platform, use:

- HMAC signatures on the payload.
- Secret tokens in headers.
- Mutual TLS or endpoint authentication mechanisms.
- IP allowlists as an additional control layer, never as sole proof.

The receiver should verify signatures, timestamps or replay protection if supported, confirm the event belongs to the right project/task, and parse payloads according to published schemas.

Do not trust a payload solely because it reached the endpoint. After receiving an event, CI can call the Status API by task ID to fetch the authoritative terminal result.

### 7.2. Handling Duplicate and Out-of-Order Webhooks

Webhooks may be redelivered if the server misses an acknowledgment, or arrive delayed/out of order. The receiver should:

- Process idempotently: receiving the same event multiple times does not trigger duplicate actions.
- Use event IDs or task IDs to detect duplicates.
- Never revert a terminal state back to processing due to a late event.
- Cross-check commit SHA and pipeline run.
- Fetch the latest state from the API if payloads conflict or arrive late.

Webhooks are event notifications; the Status API serves as the authoritative source of truth depending on product design.

## 8. Choosing Polling or Webhooks

| Criterion | Polling | Webhooks |
|---|---|---|
| Who initiates the check? | CI runner | Analysis server pushes event |
| Needs inbound CI endpoint? | Usually no | Usually yes, or needs an intermediary service |
| Latency | Depends on polling interval | Usually lower once task finishes |
| Request volume | Multiple status calls | Fewer status calls, plus event deliveries |
| Operations | Easy to implement inside a CI job | Requires endpoint, authentication, and retry handling |
| Receiving events after runner exits | Not applicable | Requires a receiver living independently of the runner |
| Best fit | Ephemeral CI runners, simple integrations | Platforms with event services and stable receivers |

Both can be combined: webhooks for fast notification with polling as a fallback if an event does not arrive within the expected window. Ensure the two mechanisms do not trigger duplicate pipeline or deployment actions.

## 9. Setting Timeouts and Wait Limits

A pipeline should never wait indefinitely. Set maximum wait times based on:

- Median and high-percentile analysis durations of the project.
- Source size and module count.
- Server queue load and worker capacity.
- Analysis service SLA.
- Overall job and pipeline timeouts.
- Remaining time before PR or release deadlines.

The task-wait step timeout must be less than or equal to the overall CI allowance, leaving headroom for reading the gate and saving logs.

### 9.1. Distinguishing Client-Side and Server-Side Timeouts

- **Client wait timeout:** CI stopped waiting; the server-side task may still be running.
- **Server task timeout:** the server cancelled or failed the task because processing exceeded limits.
- **HTTP request timeout:** a single Status API call was slow; does not mean the task failed.
- **Pipeline timeout:** the entire job or pipeline was terminated by CI.

When a client times out, do not automatically resubmit right away. First check the old task ID or confirm server-side status to avoid spawning duplicate analyses.

### 9.2. When a Timeout Occurs

Record:

- Task ID.
- Project, commit, and pipeline run.
- Submission timestamp and timeout timestamp.
- Last status observed by CI.
- Polling count and wait intervals.
- HTTP status/errors if any.
- Link to logs or the task page on the platform.

Then inspect queue delay, worker health, task duration, and server errors. If the task is still processing, policy may allow waiting further or monitoring outside the pipeline, but an unknown result must never be treated as passed.

## 10. Retries: When Is Retrying Safe?

Not every error should be retried. Distinguish transient failures from deterministic failures.

| Scenario | Handling |
|---|---|
| HTTP 429 or rate limit | Respect Retry-After or back off |
| Transient HTTP 5xx on status check | Bounded retry |
| Transient network error | Retry status request with backoff |
| HTTP 401/403 | Check tokens and permissions; do not retry repeatedly |
| Task ID not found | Verify ID, project, and retention |
| Task FAILED due to invalid data | Fix root cause; do not resend identical invalid data |
| Task FAILED due to worker/server transient error | Follow platform retry policy |
| Gate FAILED | Do not retry hoping for green; address quality conditions |
| Task CANCELED | Determine who/what cancelled it and whether a new submission is needed |

### 10.1. Retrying Polling Differs from Retrying Submission

This is a critical distinction:

- **Retrying polling:** calling the Status API again for the same task ID when a request hits a transient error.
- **Retrying submission:** re-uploading data, potentially creating a new analysis task.

Retrying polling is generally low-risk if status reads are idempotent. Retrying submission can create duplicate tasks or overwrite related state if the client lacks an idempotency key or deduplication mechanism.

If a submit request times out after sending, the client does not know whether the server accepted the task. Before resubmitting, use platform-supported lookup or idempotency mechanisms.

### 10.2. Never Retry Indefinitely

Every retry strategy requires:

- Maximum attempt count.
- Wait interval and backoff.
- Classification of retryable errors.
- Logs and correlation IDs.
- Final behavior once retries are exhausted.

Infinite retries hold onto runners and CI resources for extended periods while worsening load on an already overloaded server.

## 11. Reading the Terminal Result and Handling the Quality Gate

Once the task completes successfully, CI must fetch the gate result tied to that exact analysis or task. Never infer the gate from the scanner's exit code or from the server task having a success status.

A standard sequence:

1. Confirm the task is in a successful terminal state.
2. Retrieve the analysis ID or result reference.
3. Query the quality gate for that exact analysis.
4. Read the gate status and any unmet conditions.
5. Record the result in the PR/check or pipeline summary.
6. If the gate passed, proceed per policy.
7. If the gate failed, mark the pipeline as failed and surface the causes.
8. If the gate is unevaluated or missing data, handle per missing-result policy.

Example:

| Task Status | Gate Status | Interpretation | Typical Pipeline Outcome |
|---|---|---|---|
| SUCCESS | PASSED | Analysis completed, quality conditions met | Proceed |
| SUCCESS | FAILED | Analysis completed, conditions unmet | Fail on gate |
| FAILED | No result | Analysis did not complete | Fail on technical error |
| CANCELED | No result | Task was cancelled | Stop or controlled rerun |
| SUCCESS | PENDING / UNKNOWN | Gate result not ready or unreachable | Short bounded wait or fail per policy |

Status names and availability vary across platforms. Do not assume SUCCESS always includes the gate result instantaneously if the product evaluates gates in a separate step.

### 11.1. Displaying Gate Failure Reasons

A helpful message should state:

- Gate status.
- Which conditions failed.
- Actual measures and thresholds.
- Corresponding commit and PR.
- Link to the detailed report.

Example:

~~~text
Quality Gate: FAILED
Commit: 8f2c...
Conditions not met:
- New-code coverage: 72% (required >= 80%)
- New blocker issues: 1 (required = 0)
Analysis: <link to analysis page>
~~~

This is illustrative content. Never write secrets, tokens, or sensitive data into pipeline logs.

## 12. Handling Concurrent Pipelines and Late Results

Multiple commits in the same PR can spawn multiple tasks. If the pipeline does not bind results to specific commits, an older task can overwrite status after a newer task finishes and display stale results on the PR.

Design so that:

- Each submission stores its own task ID.
- Tasks link to a specific commit SHA.
- PR statuses/checks distinguish commits or runs.
- Late events never overwrite newer results.
- Deployment steps consume results only for the exact commit/artifact being released.
- Job retries never accidentally read another run's task.

If a PR receives a new commit while an old task is still running, define a policy: either let the old task finish without using it to approve the new commit, or cancel the old task if supported by the platform and safe to do so. Never use an old commit's gate to decide for a new commit.

## 13. Fail-Open and Fail-Closed Policies

When the analysis server is unavailable or results cannot be retrieved, the pipeline needs an explicit policy.

- **Fail-closed:** block merge/deploy until trustworthy analysis results exist. Appropriate for workflows requiring strict controls.
- **Fail-open:** allow proceeding during certain service outages, typically accompanied by exceptions, approvals, and risk tracking.

Never allow fail-open to happen silently just because a polling script swallowed errors or timeouts. If the organization permits proceeding during analysis outages, specify:

- Which branches, projects, or release types qualify.
- Who has approval authority.
- Maximum exception duration.
- Evidence and justification that must be recorded.
- How catch-up analysis runs after service recovery.
- How deployment is blocked if severe risks are discovered in the catch-up scan.

For a failed gate outcome, fail-open should never be used as a routine way to bypass quality conditions. Infrastructure outages and quality policy violations are two separate cases.

## 14. Security and Reliability of the Integration Flow

Task statuses and reports may expose code structure, issues, dependencies, and project configuration. CI must protect both uploaded data and returned results.

Key controls:

- Use TLS when transmitting data and calling the Status API.
- Scope scanner tokens strictly to necessary project permissions.
- Store tokens in the CI secret store; never log them.
- Restrict read access to tasks/results by project and identity.
- Authenticate webhooks and protect against replay where supported.
- Never trust externally supplied task IDs without verifying access rights.
- Never place reports or logs containing secrets into public artifacts.
- Audit who or which pipeline created tasks and read results.

Never embed credentials in scripts, repositories, or URL query strings when the platform supports safer headers or token stores.

## 15. Observing and Diagnosing Analysis Performance

To identify why pipelines wait too long, break down time across stages:

- **Upload duration:** time spent by the scanner uploading data.
- **Queue wait:** time the task sits waiting for a worker.
- **Processing duration:** time the worker spends executing analysis.
- **Gate evaluation duration:** time to evaluate quality conditions.
- **Result fetch duration:** time CI takes to retrieve the final result.

Useful operational metrics:

| Metric | Meaning |
|---|---|
| Queue depth | Number of waiting tasks |
| Queue wait time | Wait time before a worker starts |
| Task duration | Processing time from start to finish |
| Success/failure rate | Ratio of completed vs. failed tasks |
| Timeout rate | Rate at which CI hits wait timeouts |
| Retry count | Number of client retry attempts |
| API latency / 429 rate | Latency and rate-limit frequency on Status API |
| Webhook delivery latency | Delay between completion and receiver delivery |

If every project is slow, the queue or workers may be overloaded. If only one project is slow, inspect report size, file count, active rules, and build config. If upload is fast but queue wait is long, the bottleneck likely lies in server capacity rather than CI runners.

## 16. Common Errors and Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Scanner reports success, but pipeline has no gate | Client only confirmed upload/task creation | Capture task ID and wait for terminal status |
| Pipeline reads gate too early | Did not wait for worker completion or gate publishing | Poll task first, then read gate |
| Task stays pending indefinitely | Queue backlog, dead worker, or stuck task | Inspect queue, worker health, and server logs |
| Task processing is very slow | Large project, expensive rules, or overloaded worker | Compare queue wait vs. processing duration |
| Status API returns 404 | Wrong task ID, expired retention, or missing permissions | Verify metadata and access rights |
| Status API returns 401/403 | Expired token or insufficient scope | Check secrets and project permissions |
| Frequent 429 responses | Polling too aggressively or many concurrent jobs | Back off, honor Retry-After, and reduce polling |
| CI times out while server keeps running | Client timeout shorter than task duration | Query existing task before resubmitting |
| Pipeline picks up wrong result | Queries latest task instead of run's task ID | Pass task ID and commit SHA per job |
| Webhook never arrives | Unreachable endpoint, bad signature, or delivery failure | Check receiver, delivery logs, and fallback mechanism |
| Gate status unknown after task success | Gate evaluation unfinished or separate API | Query by analysis ID with bounded wait |
| Task failed due to malformed report | Invalid XML/schema, source mapping, or metadata | Inspect server task error and validate report |

## 17. General Pipeline Example

A pipeline can be divided into logical steps as follows:

~~~text
1. Checkout commit and build
2. Run tests, generate coverage/test reports
3. Run scanner and upload data
4. Store task ID tied to commit and pipeline run
5. Wait for server task completion:
   - pending/processing -> sleep and re-query
   - failed/canceled -> stop with technical error
   - success -> retrieve analysis result
6. Read quality gate:
   - passed -> proceed
   - failed -> stop and display unmet conditions
   - unknown/not evaluated -> handle per policy
7. Save logs, report links, and status on PR
8. Release artifacts only when bound to the inspected commit
~~~

Illustrative pseudocode:

~~~bash
set -euo pipefail

# Scanner command and task ID extraction are product-specific.
TASK_ID="$(submit_analysis_and_return_task_id)"

# Poll only the task created by this pipeline run.
wait_for_analysis_task "$TASK_ID" --timeout 15m

# Read the gate for the completed analysis, not the latest project task.
GATE_STATUS="$(read_quality_gate_for_task "$TASK_ID")"

case "$GATE_STATUS" in
  PASSED)
    echo "Quality gate passed"
    ;;
  FAILED)
    echo "Quality gate failed"
    exit 1
    ;;
  *)
    echo "Quality gate result is unavailable"
    exit 2
    ;;
esac
~~~

This is pseudocode illustrating ordering and responsibility boundaries. Commands `submit_analysis_and_return_task_id`, `wait_for_analysis_task`, and `read_quality_gate_for_task` are not standard commands; replace them with the CLI, plugin, or API supported by your platform. In Bash, `set -euo pipefail` is a common choice; syntax and exit codes should be adapted to your actual CI setup.

## 18. Checklist for Designing the Terminal-Status Wait Step

### When Submitting a Task

- [ ] Scanner uploads data for the exact project, branch, PR, and commit.
- [ ] Client receives a task ID or equivalent reference.
- [ ] Task ID is stored specifically for the current pipeline run.
- [ ] Tokens and sensitive metadata do not appear in logs.

### When Waiting for a Task

- [ ] Polling queries only the submitted task ID.
- [ ] Intermediate states are treated as in-progress waiting.
- [ ] Sleep intervals, backoff, and request limits are configured.
- [ ] Overall timeout and sufficient diagnostic logs exist.
- [ ] Polling retries are separated from submission retries.
- [ ] Client-side timeouts are not treated as server task failures without verification.

### When Reading Results

- [ ] Gate is read only after the task completes successfully.
- [ ] Gate binds to the exact analysis and commit.
- [ ] Task failures are handled as technical errors.
- [ ] Gate failures are surfaced as quality outcomes.
- [ ] Unknown or missing gate data has an explicit policy.

### For Long-Term Operations

- [ ] Correlation IDs and logs link CI to the server.
- [ ] Queue, workers, task duration, and API latency are monitored.
- [ ] Webhooks are authenticated and processed idempotently if used.
- [ ] Policies exist for concurrent pipelines and late events.
- [ ] Fail-open/fail-closed rules are explicitly defined and approved.
- [ ] Catch-up mechanisms or post-timeout task lookups exist.

## 19. Key Principle to Remember

In an asynchronous analysis model, CI submits data and receives a task ID first; the server processes it afterward via a queue and workers. Accepted or In progress states only mean work was received or is running. The pipeline must wait for a terminal status, fetch results for that exact task/commit, and only then read the quality gate.

Designing the wait step requires suitable polling or webhooks, timeouts, backoff, bounded retries, correlation IDs, and clear policies for service unavailability. Above all, separate successful scanner upload, completed server task, and passed quality gate. Maintaining these three boundaries prevents CI from using stale results, deploying before analysis finishes, and ensures consistent decisions based on exact commit results.
