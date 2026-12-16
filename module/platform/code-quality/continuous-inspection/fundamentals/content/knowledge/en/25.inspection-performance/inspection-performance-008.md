# Limiting Wait Times and Preventing Long Analysis Queues

In continuous inspection, the scanner command often simply sends analysis data to a backend processing service. The server may enqueue the task, wait for a worker, analyze source code, compute metrics, and evaluate the quality gate before returning final results. Therefore, a successful scanner upload does not mean analysis is finished. If the pipeline waits indefinitely, polls too aggressively, or submits duplicate tasks, feedback slows down and runners stay occupied just waiting.

To keep wait times under control, measure queue wait and processing time separately, set per-stage timeouts, poll on a schedule with backoff, cap concurrent analyses, and apply backpressure when the service nears saturation. The goal is keeping CI feedback within predictable bounds while ensuring quality gates are never concluded before the server finishes.

## 1. Understanding the Lifecycle of an Asynchronous Analysis

An analysis typically moves through multiple states. Exact state names vary by scanner/server, yet the high-level flow looks like this:

~~~text
CI build + tests + scanner
          |
          v
    Submit analysis
          |
          v
  Server accepts task
          |
          v
     Waiting in queue
          |
          v
   Analysis worker starts
          |
          v
  Index source / compute metrics
          |
          v
  Persist analysis result
          |
          v
  Evaluate quality gate
          |
          v
  Task completed / failed
          |
          v
      CI reads result
~~~

Crucially, submission, queuing, processing, and gate evaluation are distinct phases. An API returning success upon receiving a task merely confirms the request was accepted. The pipeline still needs to track the task to a terminal state.

### 1.1. Intervals to Distinguish

| Interval | Start | End | Meaning |
| --- | --- | --- | --- |
| Submit latency | CI sends request | Server accepts or rejects task | Upload and task-creation duration. |
| Queue wait | Task accepted | Worker begins processing | Time spent waiting for analysis resources. |
| Processing time | Worker starts | Analysis results persisted | Time the scanner engine processes source and metrics. |
| Gate evaluation time | Analysis ready | Gate result available | Time spent evaluating quality conditions. |
| Polling overhead | First poll | CI receives terminal status | Delay introduced by poll cadence and API latency. |
| End-to-end analysis time | CI submits | CI receives final result | Total analysis-related duration. |

Do not call total end-to-end time "scanner processing time." If queue wait grows while processing time stays flat, the issue typically lies in capacity or concurrent load. If processing time grows, check source size, rules/profile, server resources, or engine changes.

### 1.2. Task States Must Be Explicitly Modeled

A general state model may include:

| State | Meaning | CI Action |
| --- | --- | --- |
| Submitted/Accepted | Server received task and issued an identifier. | Save task ID, start tracking. |
| Queued/Pending | Task is waiting for a worker. | Poll on schedule; monitor queue age. |
| Processing | Worker is analyzing. | Continue waiting within deadline. |
| Completed | Analysis finished. | Read results and gate for that exact task. |
| Failed | Server reported processing error. | Capture error, decide retry by error type. |
| Cancelled | Task was cancelled. | Never count as pass; verify reason and revision. |
| Expired/Unknown | Task can no longer be queried or state is unknown. | Cross-check server/logs before submitting a new task. |

Some systems do not expose a dedicated queued state. In that case, queue wait can be inferred from accepted and processing-start timestamps if APIs/logs provide them. If unavailable, note the observability limitation rather than claiming exact queue wait figures.

## 2. Why Do Analysis Queues Grow Long?

Long queues usually indicate an imbalance between task creation rate and processing capacity. Causes can stem from traffic, configuration, analysis size, or downstream faults.

### 2.1. Creating Tasks Faster Than Processing Capacity

When many pull requests are pushed simultaneously, each event can trigger an analysis. If the server processes only a limited number concurrently, the rest must wait. A large merge wave or mass retries after an outage can trigger burst traffic.

### 2.2. Obsolete Tasks Remaining in the Queue

A pull request often receives rapid successive commits. If analyses for every commit run to completion, the queue fills with old tasks whose results no longer help reviewers decide. Old runs can also consume workers ahead of the latest task.

### 2.3. Heavy Analyses or Growing Scope

Queues grow when each task takes longer:

- File or module counts grow.
- The scanner enables more rules or analyzers.
- Builds produce more generated source or bytecode.
- The dependency graph expands.
- Coverage reports or test artifacts grow larger.
- Full branch scans run on every pull request.
- The server re-analyzes large datasets due to ineffective caches/indexes.

### 2.4. Reduced Server or Worker Capacity

CPU, memory, disk I/O, databases, network, or license/concurrency limits can throttle throughput. Worker restarts, long garbage collection pauses, database locks, or slow storage also raise processing times.

### 2.5. Polling and Retries Adding Load

If every pipeline polls every second, status requests can vastly outnumber actual analyses. When the API slows down, CI jobs may retry concurrently and amplify load. Retrying submissions after ambiguous timeouts can spawn duplicate tasks.

## 3. Setting Timeouts per Stage

A single overall timeout makes diagnosis difficult. Define limits for submission, queue wait, processing wait, gate retrieval, and the overall job. Specific values should reflect observed metrics and service SLAs.

### 3.1. Timeout Layers

| Timeout | Scope | What to Do on Expiration |
| --- | --- | --- |
| Submit timeout | Upload report and create task | Verify whether the server received the request before resubmitting. |
| Queue wait timeout | Time task waits in queue | Record queue timeout, review server load and cancellation policy. |
| Processing wait timeout | Time worker spends processing | Inspect server-side task; do not assume the task stopped. |
| Gate retrieval timeout | Fetch quality gate result post-analysis | Poll/retry result reads with bounds using task identity. |
| API request timeout | Single call to status/result endpoint | Retry with backoff if transient error. |
| Job/workflow timeout | Entire analysis portion of CI | End job with an inconclusive status if deadline expires. |

A client timeout does not necessarily cancel the server-side task. For example, CI stops waiting after 10 minutes, yet the worker keeps analyzing and finishes at minute 12. If the pipeline immediately submits a new task, the server may process both. Separate stopping wait from cancelling tasks, and inspect status before creating a replacement analysis.

### 3.2. Allocating a Timeout Budget

Illustrative example for a PR pipeline:

| Stage | Illustrative Budget |
| --- | ---: |
| Submit/upload | 2 minutes |
| Queue wait | 4 minutes |
| Processing | 8 minutes |
| Read quality gate and finish callback | 1 minute |
| Reserve for API retries/overhead | 2 minutes |
| Total analysis wait budget | 17 minutes |

These are not universal thresholds. A small repository may need far less; a full branch scan may need more. Measure p50/p90/p95 by analysis type and size budgets accordingly.

### 3.3. Overall Deadline and Sub-Timeouts

Each step should respect remaining time under the overall deadline. If a job has only 30 seconds left, do not initiate a poll request with a 2-minute timeout. Sub-timeouts must never exceed remaining budget.

Conceptual logic:

~~~text
deadline = start_time + total_budget

while current_time < deadline:
    remaining = deadline - current_time
    request_timeout = min(api_timeout, remaining)
    status = poll_task(task_id, request_timeout)

    if status is completed:
        return fetch_gate(task_id)
    if status is failed:
        return ANALYSIS_FAILED

    wait(min(next_poll_delay, remaining))

return ANALYSIS_WAIT_TIMEOUT
~~~

In real code, use a monotonic clock to measure intervals so system clock adjustments never shift deadlines backward or forward. Propagate the deadline across steps so retries cannot accidentally extend total duration past the budget.

### 3.4. Timeout Is Not a Quality Outcome

When a timeout expires, the result must report INCOMPLETE or an equivalent infrastructure status. Never automatically treat an unreturned analysis as gate pass or gate fail. Gates may be evaluated only with a final result and sufficient evidence.

## 4. Controlled Task Polling Schedules

Polling is how CI asks the server whether a task has completed. Polling too frequently creates unnecessary load; polling too rarely leaves users waiting after analysis finishes.

### 4.1. Avoid Tight Fixed-Interval Polling Loops

Do not hammer the status endpoint in a zero-delay loop. Five hundred pipelines polling every second generate 500 requests/second just asking for status, even with far fewer active analyses.

Instead:

- Set a reasonable initial poll interval.
- Gradually lengthen the wait while the task remains pending.
- Add jitter so pipelines do not poll in lockstep.
- Honor `Retry-After` if the server provides it.
- Cap total time and request count.
- Stop polling immediately once the task hits a terminal state.

### 4.2. Exponential Backoff and Jitter

An illustrative poll schedule:

| Poll Attempt | Wait Before Next Attempt |
| --- | --- |
| 1 | 2 seconds |
| 2 | 4 seconds |
| 3 | 8 seconds |
| 4 | 12 seconds |
| 5 onward | Up to 15 seconds, with jitter |

You can apply the formula:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + \text{jitter}
\]

Where \(d_0\) is the initial interval, \(d_{\max}\) is the upper cap, and jitter is a random offset within a chosen range. Clamp delays against remaining deadline time.

Backoff cuts request volume on slow tasks. Jitter prevents herds of pipelines from polling simultaneously right after server recovery.

### 4.3. Honor `Retry-After` and Rate Limits

If the status API returns `Retry-After` or rate-limit headers, obey them. Never retry faster just because CI wants results sooner. On HTTP 429, throttle call rates and log throttling metrics.

### 4.4. Distinguish Poll Errors from Task Status

A timed-out status API call does not mean the analysis task timed out. These are distinct events:

- API request timeout: CI failed to read status.
- Task wait timeout: overall budget for waiting on analysis expired.
- Task failed: server confirmed processing failed.

Keeping these three states separate lets you decide properly whether to retry the API call, keep waiting, or investigate the scanner engine.

## 5. Preventing Duplicate Analysis Submissions

One major cause of rapid queue inflation is multiple pipelines submitting equivalent analyses concurrently.

### 5.1. Use Task Identity

Upon successful submission, immediately persist the task ID alongside:

- Project key.
- Branch or pull request ID.
- Commit SHA.
- Analysis type (PR, main, full scan).
- Scanner/tool version.
- Build/run ID.
- Submission timestamp.

If CI drops connection right after submitting and misses the response, query server/task history using this metadata before resubmitting. Never assume a request was unreceived simply because the client missed the response.

### 5.2. Idempotency and Deduplication

If the API supports idempotency keys, supply a key bound to project, revision, and analysis type. Otherwise, implement deduplication at the orchestration layer by checking for active tasks matching the same identity.

Never deduplicate solely on branch name. Two different commits on the same branch must remain distinct. Conversely, two duplicate webhooks for the same commit and analysis type generally need not spawn two tasks.

### 5.3. Avoid Blind Submit Retries

Retrying a submission is safe only when you know the request was never accepted or the operation is idempotent. When state is uncertain:

1. Preserve the request/run ID and send timestamp.
2. Query tasks by project/revision if the API allows.
3. Wait a short bounded interval for the server to register the task.
4. Resubmit only after confirming no matching task exists or an explicit replacement decision was made.

If verification fails, report `UNKNOWN_SUBMISSION` for investigation rather than spawning extra tasks.

## 6. Managing Concurrency and Backpressure

Timeouts and polling govern waiting on a single task. Concurrency and backpressure govern how many tasks are created and pushed to the server.

### 6.1. Limit Concurrent Analyses

Concurrency can be scoped by:

- Repository.
- Pull request.
- Project key.
- Runner pool.
- Analysis type.
- Scanner server capacity.

Limits set too low grow CI queues; limits set too high push queues onto the scanner server and slow every task down. Measure throughput and queue wait before adjusting concurrency.

### 6.2. Latest-Wins for Pull Requests

On PRs, new commits typically supersede older commits in the same pull request. Keep only the latest active analysis per PR and cancel/supersede older runs when supported by the platform.

Do not apply latest-wins to every task type. Nightly scans, release analyses, audits, and benchmarks may require retaining every run. Use distinct concurrency groups by workflow type.

### 6.3. Backpressure on the CI Side

When the scanner server is overloaded, CI can:

- Cap simultaneously submitted tasks.
- Queue submissions at the orchestration layer.
- Pause creating new tasks when queue age breaches a threshold.
- Prioritize PRs needing review or releases per policy.
- Coalesce triggers on the same revision.
- Reduce full-scan frequency and move non-urgent checks to scheduled runs.

Backpressure needs timeouts and fairness. Blocking new tasks without fair queuing lets one large repository monopolize all slots.

### 6.4. Separate Analysis Types by Feedback Urgency

| Analysis Type | Suggested Policy |
| --- | --- |
| PR analysis | Prioritize fast feedback; keep only the latest run per PR. |
| Main branch analysis | Guarantee execution after merge; protect from starvation by PR bursts. |
| Nightly/full scan | Schedule off-peak with dedicated concurrency caps. |
| Release analysis | Reserve slots and deadlines aligned with release schedules. |
| Ad hoc/manual scan | Cap quotas or assign lower priority than mandatory work. |

Never let manual or full scans exhaust workers and force PR checks into long waits.

## 7. Estimating Processing Capacity

To avoid persistent queues, understand the relationship between arrival rate, worker count, and processing time.

### 7.1. Arrival Rate and Service Rate

Let:

- \(\lambda\): average number of incoming analyses per unit time.
- \(\mu\): average processing capacity of one worker in the same time unit.
- \(c\): number of concurrent workers.

Theoretical total capacity is \(c\mu\). When \(\lambda\) approaches or exceeds \(c\mu\), queues grow. In practice, processing-time variance and shared resources push real throughput below this simple estimate.

Approximate utilization factor:

\[
\rho = \frac{\lambda}{c\mu}
\]

As \(\rho\) approaches 1, even a tiny load increase can spike queue wait dramatically. Avoid running continuously near 100% capacity if PR feedback must remain steady.

### 7.2. Little's Law

In a stable system, Little's Law states:

\[
L = \lambda W
\]

Where \(L\) is the average number of tasks in the system, \(\lambda\) is throughput/arrival rate, and \(W\) is the average time a task spends in the system. If throughput holds nearly constant while backlog grows, average wait time increases proportionally.

Illustrative example: if the server processes an average of 12 analyses per hour and holds an average of 6 tasks in the system, average residence time is roughly 0.5 hours. This figure spans queuing and processing across the measured boundary, not worker processing time alone.

### 7.3. Use Percentiles Rather Than Averages Alone

Averages conceal very slow tasks. Track:

- p50: typical experience.
- p90/p95: duration of most slower tasks.
- p99: tail distribution and extreme slow cases.

Measure queue wait and processing time separately by PR/main/nightly, project size, scanner version, and branch. Base timeouts on percentiles plus headroom, never on a single mean value.

## 8. Defining SLOs for Analysis Duration

An SLO is an operational target evaluating service quality, such as the percentage of PR analyses finishing within a window. SLOs should align review needs with realistic capacity.

Illustrative SLO:

| Indicator | Example Target |
| --- | --- |
| PR analysis completed within 10 minutes | 90% |
| PR analysis completed within 15 minutes | 98% |
| Queue wait p95 | Under 3 minutes |
| Analysis tasks failed by server | Under 1% |
| Stale/superseded tasks | Tracked, not counted as failed analyses if intentionally cancelled |

These figures are examples, not universal standards. Teams must agree on:

- Does timing start at submission or build start?
- Is runner queue time included?
- Are superseded tasks included in the denominator?
- Do full scans share SLOs with PR analyses?
- How are infrastructure failures categorized?

Never silently change SLO definitions between months without documentation, or trend lines lose meaning.

### 8.1. Error Budgets

If SLOs are missed, teams can temporarily prioritize stability and capacity over adding new rules or expanding scan scope simultaneously. Error budgets quantify how much slowness/failure is tolerable before operational action is needed.

For instance, if PR analysis p95 consistently breaches SLO, you can:

- Cut duplicate tasks from webhooks/retries.
- Move full scans to dedicated schedules.
- Add workers or tune the database if bottleneck evidence supports it.
- Optimize scanner configuration and caching.
- Adjust concurrency by analysis type.

## 9. Optimizing Processing Time

Queue wait is not always the culprit. When processing time grows, cut unnecessary work or improve resources and configuration.

### 9.1. Pick the Right Analysis Scope

- PR analyses focus on new code/diffs as supported by the scanner.
- Main branch analyses follow branch policy.
- Full scans run on schedule or after major configuration changes.
- Independent modules can be analyzed in parallel if the scanner and report aggregation support it.

Never shrink source scope until required code is skipped just to meet a timeout. Scope must comply with quality policy.

### 9.2. Caching and Incremental Analysis

Caching cuts dependency download, build, or indexing times. Verify cache keys cover inputs affecting outcomes such as commits/sources, tool versions, rule profiles, compilers, and dependency lockfiles.

Caches never replace mandatory evidence. If a scanner lacks safe incremental support or caches invalidate, re-run cleanly via supported paths.

### 9.3. Optimize Uploaded Data

- Do not upload artifacts unrelated to analysis.
- Avoid sending duplicate reports or reports from stale revisions.
- Use compression/transport options supported by the scanner.
- Split reports per module when the server aggregates them accurately.
- Retain bytecode and coverage reports needed for semantic analysis.

### 9.4. Profile and Rule Cost

Certain rules/analyzers cost more to run. Never disable critical rules solely to cut runtime. You can tier them:

- Mandatory rules in PRs.
- Deeper rules on main/nightly.
- Dependency/security checks on dedicated cadences if release requirements permit.

All adjustments must maintain policy compliance. Moving a control from PRs to nightly runs requires assessing the risk window before detection.

## 10. Handling Stale Tasks and Cancellation

Old tasks may keep processing after pipelines time out or new commits arrive. Establish an explicit task lifecycle policy.

### 10.1. Do Not Confuse Client Timeout with Server Cancellation

A client timeout ends only client waiting. Cancelling a server task requires a scanner-supported cancellation API or mechanism. Without it, the task continues consuming capacity.

### 10.2. Check Before Submitting a Replacement Task

If an older task is pending or processing:

- Check which commit the task belongs to.
- Determine whether the task is still needed.
- If its revision was superseded, mark it stale/superseded per policy.
- Cancel server-side if supported and safe.
- If un-cancellable, block old results from updating the newer revision's status.

### 10.3. Prevent Stale Results

When a task completes, compare the commit SHA in analysis metadata against the current head SHA of the PR/branch. Publish gates only for the matching revision. A late-finishing old task must never overwrite a newer commit's status.

### 10.4. Cleanup and Retention

Cancelled or expired tasks can still leave logs, temporary files, or server records. Understand retention policies, querying old tasks, and cleaning up resources per platform guidance. Never delete audit data needed for investigations.

## 11. Example CI Orchestration with Timeouts and Backoff

Conceptual YAML example:

~~~yaml
inspection:
  submit:
    request-timeout-seconds: 120
    idempotency-key: PROJECT-COMMIT-ANALYSIS_TYPE

  wait:
    total-timeout-seconds: 900
    initial-poll-seconds: 2
    max-poll-seconds: 15
    backoff: exponential
    jitter: true
    respect-retry-after: true

  concurrency:
    pr-group: PROJECT-PULL_REQUEST_ID
    max-active-per-pr: 1
    cancel-superseded: true

  result:
    require-task-completed: true
    require-revision-match: true
    missing-result: INCOMPLETE
    timeout-result: INCOMPLETE
~~~

Field names only illustrate the design, not any specific CI provider's syntax. In implementation, map these to the concurrency, timeout, and cancellation primitives your platform supports.

Pseudocode:

~~~text
task = submit_analysis(revision, idempotency_key)

if task is accepted:
    save(task.id, revision, submitted_at)
else if submission_state_is_unknown:
    task = lookup_existing_task(project, revision)
    if task is not found:
        return UNKNOWN_SUBMISSION

deadline = monotonic_now() + total_wait_budget
delay = initial_poll_delay

while monotonic_now() < deadline:
    remaining = deadline - monotonic_now()
    response = get_task_status(task.id, min(api_timeout, remaining))

    if response.status == completed:
        if response.revision != expected_revision:
            return STALE
        return get_quality_gate(task.id)

    if response.status in [failed, cancelled]:
        return map_terminal_status(response)

    wait_with_jitter(min(delay, remaining))
    delay = min(delay * 2, max_poll_delay)

return INCOMPLETE
~~~

In production implementations, handle HTTP 429, 5xx, authentication failures, and unknown task statuses distinctly. Never apply the same retry policy to permanent auth errors as to transient network glitches.

## 12. Observing Queues and Finding Bottlenecks

To shrink queue wait, instrument both CI and the server.

### 12.1. Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Queue depth | Number of tasks waiting to be processed. |
| Oldest queue age | Age of the longest-waiting task. |
| Queue wait p50/p95/p99 | Distribution of worker wait times. |
| Processing time p50/p95/p99 | Actual engine processing duration. |
| End-to-end latency | From submission to final result. |
| Arrival rate | Tasks submitted per time window. |
| Completion throughput | Tasks completed per time window. |
| Active workers | Number of workers actively processing. |
| Worker utilization | Worker resource consumption level. |
| Failure/timeout rate | Rate of failed or timed-out tasks/requests. |
| Poll request rate | Volume of status-checking requests. |
| Duplicate task rate | Rate of duplicate tasks for same project/revision/type. |
| Superseded task count | Tasks replaced before finishing. |

### 12.2. Analyzing Queue Age

Queue depth alone shows how many tasks are waiting, not how long the oldest task has been stuck. Twenty brand-new queued tasks may be less severe than two tasks sitting for 40 minutes.

Track oldest queue age and counts exceeding thresholds. Low depth paired with high queue age may mean hung workers, locked tasks, or an analysis class starved by the scheduler.

### 12.3. Correlate by Task ID

Every CI-side log should include:

- Pipeline/workflow run ID.
- Commit SHA and branch/PR.
- Project key.
- Analysis task ID.
- Timestamps for submit, accepted, first processing, and completed if available.
- Poll attempt count and API status.
- Timeout budget and remaining time.
- Scanner, server, and adapter versions.

Task ID is the correlation key joining CI logs, scanner logs, and server processing records. Without a task ID, distinguishing request timeouts from task failures becomes difficult.

## 13. Diagnosing Long-Queue Scenarios

### Scenario A: Queue Wait Rises, Processing Time Holds Steady

Symptoms:

- p95 queue wait jumps from 1 minute to 12 minutes.
- Processing time stays around 5 minutes.
- Arrival rate climbed after several teams enabled PR analysis.

Likely cause: tasks arrive faster than worker capacity. Actions:

1. Audit duplicate tasks and stale runs.
2. Cap concurrency per PR/repository.
3. Split full scans out of the PR queue.
4. Evaluate adding workers or capacity.
5. Track queue age and p95 after changes.

### Scenario B: Queue Wait Is Low, Processing Time Rises

Symptoms:

- Tasks begin processing promptly.
- Processing time jumped after upgrading the scanner or enabling rules.
- CPU/memory/DB load increased.

Likely cause: each task is heavier or server resources are constrained. Actions:

1. Compare tool/profile versions.
2. Check source file/LOC/module counts.
3. Inspect expensive rules/analyzers.
4. Check database, storage, and worker resources.
5. Benchmark on the same revision to isolate regressions.

### Scenario C: CI Times Out While Task Keeps Running on Server

Symptoms:

- CI job exits with timeout.
- Task ID remains in processing state.
- Retries spawn extra tasks for the same commit.

Likely cause: client timeout confused with server cancellation. Actions:

1. Look up tasks by ID and revision.
2. Do not resubmit while prior task state is unknown.
3. Use cancellation APIs if available and allowed.
4. Enforce idempotency/deduplication.
5. Separate wait timeout state from task failure.

### Scenario D: Queue Floods After a Retry Wave

Symptoms:

- Scanner server recovers from an outage.
- Many CI jobs retry simultaneously.
- Queue grows faster than throughput.

Likely cause: retry storm. Actions:

1. Apply exponential backoff and jitter.
2. Honor rate limits/`Retry-After`.
3. Cap retry attempts and concurrency.
4. Prioritize tasks critical for merges/releases.
5. Halt automatic retries when circuit breakers open.

## 14. Retries, Circuit Breakers, and Service Protection

Retries overcome transient errors yet worsen overload if all clients retry simultaneously.

### 14.1. Retry Only Appropriate Errors

| Error | Action |
| --- | --- |
| HTTP 429 / rate limit | Wait per `Retry-After`, slow call rate. |
| Transient HTTP 5xx | Bounded retries with backoff and jitter. |
| Network timeout during poll | Retry polling within overall deadline. |
| Authentication/authorization failure | Do not keep retrying; fix credentials/permissions. |
| Invalid project/scope/configuration | Do not retry; fix configuration. |
| Analysis task failed due to source/tool error | Inspect specific error; do not resubmit blindly. |
| Client wait timeout while task still processing | Look up old task before submitting a new one. |
| Quality gate failed | Do not retry as infrastructure failure; fix findings/metrics. |

### 14.2. Circuit Breakers

A circuit breaker pauses calls to a service once error rates exceed a threshold, letting the system recover without extra load. Common states:

- Closed: requests flow normally.
- Open: new requests are blocked for a cooldown period.
- Half-open: a few probe requests test whether the service has recovered.

When a circuit breaker opens, CI must record that analysis could not be evaluated and act per policy. Never mark a gate passed simply because the scanner endpoint is down.

### 14.3. Overall Retry Bounds

Retries need:

- Maximum attempt count.
- Overall deadline.
- Backoff and jitter.
- Classification of retryable vs. non-retryable errors.
- Idempotency or state lookup before repeating side effects.
- Logged attempts and reasons.

Never stack uncontrolled retry layers. For example, 3 HTTP client retries × 3 wrapper retries × 3 CI job retries can generate 27 requests/tasks for one operation.

## 15. Designing Operational Dashboards and Alerts

Dashboards should separate queue bottlenecks from processing bottlenecks.

A table segmented by analysis type:

| Type | Queue Wait p95 | Processing p95 | End-to-End p95 | Queued Tasks |
| --- | ---: | ---: | ---: | ---: |
| PR | 3 min | 6 min | 10 min | 18 |
| Main | 4 min | 8 min | 13 min | 7 |
| Nightly | 9 min | 22 min | 34 min | 31 |

Illustrative numbers. Real dashboards should filter by project, repository, branch, scanner version, and time range.

Alerts can trigger when:

- Oldest queue age breaches threshold.
- Queue depth rises steadily across multiple windows.
- Queue wait p95 breaches SLO.
- Completion throughput trails arrival rate persistently.
- Active worker count drops unexpectedly.
- Errors/timeouts or HTTP 429 spike.
- Poll request rate spikes suddenly.
- Duplicate task rate is high.

Do not alert solely on queue depth exceeding a static number. Combine age, throughput, analysis type, and peak-hour context.

## 16. Common Design Pitfalls

**Using one huge timeout for the entire workflow:** hung failures take long to surface and tie up runners. Set per-stage timeouts and an overall deadline.

**Equating upload success with analysis completion:** the server only accepted the task. Wait on the exact task ID to reach a terminal state.

**Polling every second:** generates heavy load across many pipelines. Use backoff, jitter, and `Retry-After`.

**Retrying submission on every timeout:** risks duplicate tasks if the server already accepted the request. Look up the task before resubmitting.

**Confusing API timeout with task timeout:** a failed status request does not prove analysis failed. Keep states separate.

**Setting concurrency too high:** queues shift to the server and slow processing down. Measure throughput and utilization before raising caps.

**Setting concurrency too low:** tasks stall in CI even when server capacity is idle. Tune by analysis type and fairness.

**Letting full scans compete for slots with PRs:** reviewers wait behind work that does not need immediate feedback. Separate queues or schedules.

**Cancelling tasks only because the client stopped waiting:** the task may still be valid or running. Check revision and server-side cancellation semantics.

**Using averages to size timeouts:** long-tail tasks time out repeatedly. Track p90/p95/p99.

**Not measuring queue wait separately:** unclear whether scheduler or engine is slow. Record per-stage timestamps.

**Multi-layer retries:** causes retry storms. Enforce one unified retry policy and attempt cap.

**Passing gates when tasks lack results:** missing evidence gets mistaken for passing. Return INCOMPLETE/ERROR/STALE.

## 17. Checklist for Limiting Wait Times and Preventing Long Queues

- [ ] Every analysis has a task ID and project/branch/commit metadata.
- [ ] Submit, queue wait, processing, gate retrieval, and end-to-end times are measured separately.
- [ ] Separate timeouts exist for requests, queue wait, processing wait, and total job.
- [ ] Overall deadline propagates into poll/retry steps.
- [ ] Client wait timeout is distinguished from server-side task cancellation.
- [ ] Polling uses backoff, jitter, request caps, and honors `Retry-After`.
- [ ] Tight polling loops without delays are eliminated.
- [ ] Accepted, queued, processing, completed, failed, and cancelled task states are distinct.
- [ ] On ambiguous submit responses, existing tasks are looked up before resubmitting.
- [ ] Idempotency/deduplication by project, revision, and analysis type is used if supported.
- [ ] PR concurrency groups limit duplicate runs and handle superseded tasks per policy.
- [ ] Nightly, release, main, and PR analyses have tailored concurrency policies.
- [ ] Backpressure protects the scanner server when queue age or utilization rises.
- [ ] Queue depth, oldest age, arrival rate, throughput, and active workers are monitored.
- [ ] Queue wait and processing time report p50/p95/p99.
- [ ] SLOs are defined per analysis type with clear calculation rules.
- [ ] Retries classify errors and enforce max attempts, backoff, jitter, and deadlines.
- [ ] Circuit breakers never turn infrastructure outages into gate passes.
- [ ] Results publish only for the matching commit/revision and analysis task.
- [ ] Timed-out, stale, or missing-result tasks report insufficient evidence.
- [ ] Dashboards separate queue bottlenecks, processing bottlenecks, and retry storms.

Controlling wait times effectively combines timeouts, controlled polling, deduplication, concurrency limits, and backpressure. Measuring queue wait separately from processing time pinpoints true bottlenecks; task IDs and revisions prevent duplicates and stale results; SLOs and percentiles anchor timeouts in data. When a pipeline fails to receive final results before its deadline, status must explicitly show insufficient evidence to evaluate the quality gate.
