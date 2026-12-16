# Waiting for Final Processing Results Before Concluding the Gate

In a continuous inspection workflow, the quality gate typically depends on results from multiple processing steps: checking code, running tests, collecting coverage, analyzing duplication and complexity, scanning security, aggregating findings, and finally evaluating gate conditions. These steps can execute asynchronously and finish at different times.

Consequently, a state with no results yet or still in progress cannot be treated as passed or failed. The system should only conclude the quality gate after receiving all required final results, verifying they belong to the exact commit or pull request (PR) revision, and evaluating every condition. Concluding too early lets CI allow merges before analysis completes, or wrongly blocks PRs while a task is still running.

This lesson explains how to manage processing states, recognize final results, synchronize with CI/PRs, and handle timeouts, retries, stale results, or missing data so quality gate decisions rest on solid ground.

## 1. Why Wait for Final Results?

A quality analysis run does not always return results the moment CI submits a request. The system may need to queue the job, fetch dependencies, compile code, run tests, perform static analysis, scan security, and aggregate reports. Some tools return a task ID immediately and update status later once processing completes.

For example, a pipeline might do:

1. CI submits an analysis request for a commit.
2. The service accepts the request and creates an analysis ID.
3. A worker picks up the task from the queue.
4. Analyzers run in parallel.
5. Results from each component are persisted.
6. The service aggregates data and evaluates the quality gate.
7. The final result is sent back to CI or the PR.

At step 2, the system only knows the request was accepted. It does not yet know whether tests passed, whether critical findings exist, or whether coverage meets the target.

If the pipeline treats receiving an analysis ID as gate success, quality controls have been bypassed. If the pipeline treats an in-progress status as failure, PRs can be blocked even when all final checks would pass.

Three concepts must be kept separate:

- **Processing status:** which stage the task is at, whether it finished or encountered an error.
- **Analysis results:** the test data, metrics, and findings produced.
- **Quality gate conclusion:** whether quality conditions pass on a valid result set.

Only when processing ends validly and the required results are ready can the system deliver a reliable gate verdict.

## 2. Distinguishing Processing Status and Quality Gate Status

Processing status tells how far the analysis job has progressed. Gate status tells whether the change's quality meets policy. Both states are related, not synonymous.

### 2.1. Common processing states

State names depend on the platform, but a common model includes:

| Status | Meaning | Can conclude gate? |
|---|---|---|
| CREATED or QUEUED | Request created and waiting for a worker | Not yet |
| PENDING | Waiting for conditions or resources to start | Not yet |
| RUNNING or IN_PROGRESS | Analysis is executing | Not yet |
| FINALIZING or AGGREGATING | Aggregating results and computing gate | Not yet |
| COMPLETED | Processing task finished | Possible, after verifying gate result |
| FAILED | Task could not complete normally | No valid passing conclusion |
| CANCELLED | Task was canceled | No valid passing conclusion |
| TIMED_OUT | Did not finish within allowed time | No valid passing conclusion yet |

Some systems use SUCCESS or FINISHED instead of COMPLETED. Read the API contract of the integrated tool and map statuses into a consistent internal model.

### 2.2. Quality gate states

Once analysis results exist, the gate can take these states:

- **PASSED:** all mandatory conditions are met.
- **FAILED:** at least one mandatory condition is not met.
- **WARN:** warning conditions triggered, though policy does not block.
- **NOT_EVALUATED:** insufficient data or evaluation has not run.
- **ERROR:** unable to reach a verdict due to system error or invalid data.

Do not equate COMPLETED with PASSED. A task can complete cleanly while the gate is FAILED because of a critical vulnerability or missed coverage target.

Conversely, a RUNNING task cannot yet have a final gate verdict, even if every preceding step looks green.

### 2.3. Two independent status axes

| Processing status | Gate status | Interpretation |
|---|---|---|
| RUNNING | NOT_EVALUATED | Analyzing, waiting for results |
| COMPLETED | PASSED | Analysis finished and conditions met |
| COMPLETED | FAILED | Analysis finished, but conditions missed |
| COMPLETED | WARN | Analysis finished with warnings per policy |
| FAILED | ERROR or NOT_EVALUATED | Incomplete results to conclude |
| TIMED_OUT | ERROR or NOT_EVALUATED | Timed out; handle per policy |
| COMPLETED | ERROR | Task partially completed but unable to evaluate validly |

This model avoids forcing a single status to express both execution progress and quality verdict.

## 3. Determining What Counts as a Final Result

A final result must satisfy conditions for status, completeness, and relevance.

### 3.1. The task has entered a terminal state

First, the processing status must belong to the tool's defined terminal states, such as COMPLETED, FAILED, or CANCELLED. States like QUEUED, PENDING, RUNNING, and FINALIZING are non-terminal.

Do not check just a single status string while ignoring the API contract. Some systems mark FINISHED as soon as a worker stops while still needing a server-side result-processing step. In that case, wait for an aggregation signal or a dedicated gate status.

### 3.2. All mandatory checks have results

A task may mostly finish while missing one mandatory data source. Examples:

- Static analysis completed, but test reports have not been uploaded yet.
- Tests ran, but the coverage artifact is missing.
- Dependency scan has not returned results yet.
- One sub-module analysis worker failed.
- Reports were generated but not yet linked to the commit under check.

Maintain a list of mandatory checks and each check's status. Never infer PASS for a missing check.

Example:

~~~json
{
  "analysisId": "analysis-7842",
  "commitSha": "8a4f2c1",
  "checks": {
    "unitTests": "COMPLETED",
    "coverage": "COMPLETED",
    "staticAnalysis": "COMPLETED",
    "dependencyScan": "RUNNING",
    "duplication": "COMPLETED"
  },
  "gateStatus": "NOT_EVALUATED"
}
~~~

Even though four checks completed, the dependency scan is still running, so the gate lacks enough data to conclude.

### 3.3. Results must belong to the exact revision

Final results must attach to the exact commit SHA, PR head SHA, or revision CI is evaluating. This is critical when a PR is updated mid-analysis.

Example:

1. CI starts analyzing commit A.
2. Developer pushes commit B to the same PR.
3. Analysis A finishes after B has become the new head.
4. System receives result A.

Result A may be valid for commit A, but it must not be used to conclude the gate for commit B. The system must compare revisions before updating PR check status.

Persist at minimum:

- Repository and project ID.
- PR number or change request ID.
- Analyzed commit SHA.
- Analysis ID.
- Profile revision and analyzer version.
- Start and completion timestamps.
- Status of each check.
- Gate status and rationale.

### 3.4. Results must be aggregated and durably persisted

The final status needs to be written somewhere retrievable. If a webhook reports PASSED before the service persists the result, a retry or network glitch can leave CI unable to verify the gate finished.

Maintain a final result record containing:

- Analysis ID and revision.
- Processing status.
- Gate status.
- Passed and failed conditions.
- Missing or errored checks.
- Conclusion timestamp.
- Policy version applied.

Upon receiving a completion notification, CI can query the API for the final result to verify. Do not blindly trust webhook payloads if the contract requires re-verification or if the webhook signature is invalid.

## 4. Asynchronous Handling Flow in CI and Pull Requests

A common workflow uses submit, progress tracking, and final-result retrieval. There are two primary synchronization patterns: polling and callback/webhook.

### 4.1. Overall flow

~~~mermaid
flowchart TD
    A[CI receives commit or PR] --> B[Submit analysis request]
    B --> C[Receive analysis ID]
    C --> D[Track processing status]
    D --> E{Reached terminal state?}
    E -- No --> F[Wait or receive callback]
    F --> D
    E -- Yes --> G{Validly completed?}
    G -- No --> H[Mark check errored or inconclusive]
    G -- Yes --> I[Read final gate result]
    I --> J{Revision matches?}
    J -- No --> K[Discard stale result and analyze new revision]
    J -- Yes --> L{Gate PASSED?}
    L -- Yes --> M[Mark CI check successful]
    L -- No --> N[Mark CI check failed or warning]
~~~

In this flow, receiving an analysis ID merely confirms the request was accepted. CI must wait for the final result or receive a verifiable completion event.

### 4.2. Polling approach

Polling is when CI periodically calls a status API by analysis ID until the task terminates.

Example flow:

1. Submit the analysis request.
2. Receive the analysis ID.
3. Call the status endpoint.
4. If still QUEUED or RUNNING, wait for an interval and call again.
5. If COMPLETED, fetch the gate result and verify revision.
6. If FAILED, CANCELLED, or TIMED_OUT, handle per error policy.

The advantage of polling is simplicity: no callback endpoint needs to be reachable from the analysis service. The drawback is repeated requests and potentially higher completion-detection latency.

Avoid polling continuously at overly short intervals. Use exponential backoff, call caps, and jitter if many pipelines run concurrently.

Pseudocode example:

~~~typescript
type ProcessingStatus =
  | "QUEUED"
  | "RUNNING"
  | "FINALIZING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

type GateStatus =
  | "NOT_EVALUATED"
  | "PASSED"
  | "FAILED"
  | "WARN"
  | "ERROR";

type AnalysisResult = {
  analysisId: string;
  commitSha: string;
  processingStatus: ProcessingStatus;
  gateStatus: GateStatus;
};

async function waitForFinalResult(
  analysisId: string,
  expectedCommitSha: string,
  deadline: number
): Promise<AnalysisResult> {
  let delayMs = 1000;

  while (Date.now() < deadline) {
    const result = await getAnalysisStatus(analysisId);

    if (result.commitSha !== expectedCommitSha) {
      throw new Error("ANALYSIS_REVISION_MISMATCH");
    }

    if (
      result.processingStatus === "FAILED" ||
      result.processingStatus === "CANCELLED"
    ) {
      throw new Error("ANALYSIS_DID_NOT_COMPLETE");
    }

    if (result.processingStatus === "COMPLETED") {
      if (result.gateStatus === "NOT_EVALUATED") {
        throw new Error("FINAL_GATE_RESULT_MISSING");
      }

      return result;
    }

    await sleepWithJitter(delayMs);
    delayMs = Math.min(delayMs * 2, 15000);
  }

  throw new Error("ANALYSIS_TIMEOUT");
}
~~~

This is illustrative pseudocode; fetchers, sleep, and deadline calculations must match the pipeline runtime. If a system returns COMPLETED before the gate is aggregated, the API needs a FINALIZING state or a separate endpoint so CI keeps waiting.

### 4.3. Callback or webhook approach

With callbacks, the analysis service sends a notification to CI when status changes or a final result is ready.

Advantages:

- No need for CI to call the API repeatedly.
- Fast reaction when tasks finish.
- Well-suited to queues and long-running workers.

Ensure you:

- Verify webhook signatures or authentication mechanisms.
- Check event IDs to prevent duplicate processing.
- Verify analysis ID and commit SHA.
- Handle out-of-order events.
- Re-read final results from the API when verification is required.
- Have a fallback if callbacks are lost.

Webhooks do not guarantee at-most-once delivery. An event may be resent due to timeouts or network errors. Handlers must be idempotent: reprocessing the same event must not produce multiple verdicts or overwrite newer results with older ones.

### 4.4. Combining webhooks with fallback polling

A resilient architecture uses webhooks as the primary signal and polling as a fallback. When a callback arrives, CI verifies the analysis ID, revision, and status. If no callback arrives within a reasonable window, CI queries the status API.

Do not let both mechanisms update results simultaneously without version control. Every update must tie to an analysis ID and revision and accept only valid transitions under the state machine.

## 5. State Machine and Valid State Transitions

A state machine defines which states can transition to which others, preventing arbitrary transitions from duplicate callbacks or out-of-order data.

### 5.1. State transition model

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCELLED
    RUNNING --> FINALIZING
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    FINALIZING --> COMPLETED
    FINALIZING --> FAILED
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

State names and counts can vary by platform. What matters is allowing only defined transitions. For example, a late RUNNING callback must not revert a COMPLETED task back to RUNNING.

### 5.2. Terminal states are immutable

Once a task finishes, the terminal state should be treated as immutable for that analysis ID. If analysis needs to be rerun, create a new analysis ID instead of flipping COMPLETED back to RUNNING.

Principles:

- Never allow transitioning from COMPLETED back to RUNNING.
- Never allow stale callbacks to overwrite newer gate results.
- Never treat FAILED as PASSED just because an HTTP retry succeeded.
- Processing retries must carry a new ID or separate attempt ID.
- Keep attempt history for investigation.

If a system supports resuming the same task, clearly specify which states are resumable and which are permanently closed. This behavior belongs in the API contract, not guessed from state names.

### 5.3. Processing attempts and analysis identity

You can separate analysis ID from attempt ID:

- **Analysis ID:** represents one logical analysis on a revision.
- **Attempt ID:** represents one concrete execution, such as a retry after a worker crashes.
- **Event ID:** identifies a status event or callback.
- **Commit SHA:** pinpoints the exact analyzed source code.

This separation keeps retries from producing conflicting final verdicts for the same task.

## 6. Partial Results and Incomplete Checks

Not every tool returns a single aggregated result. Some pipelines run multiple independent checks in parallel and emit partial results.

Example:

| Check | Status | Result |
|---|---|---|
| Unit tests | COMPLETED | PASS |
| Coverage | COMPLETED | 82% |
| Static analysis | COMPLETED | 2 low-severity findings |
| Dependency scan | RUNNING | Not yet available |
| Duplication | COMPLETED | 3.1% |
| Complexity | COMPLETED | Within threshold |

Even though completed checks passed, the dependency scan is still running. If dependency scan is mandatory, the gate must remain NOT_EVALUATED or PENDING.

### 6.1. Distinguishing mandatory and optional checks

Each pipeline should explicitly declare:

- Mandatory checks required to evaluate the gate.
- Informational-only checks.
- Checks permitted to be skipped by policy.
- Checks excludable from scope because language or module does not apply.

Never treat a missing check as a success. If a check does not apply, record NOT_APPLICABLE with a reason. If a check is allowed to be skipped, establish policy and ownership.

### 6.2. Aggregating results

An aggregator can evaluate:

1. Have all mandatory checks reached valid terminal states?
2. Did any check FAIL or lack a report?
3. Do results share the same commit SHA and analysis ID?
4. Were reports produced using the required profile/policy revision?
5. Do gate conditions have sufficient data to evaluate?

Only when the answers satisfy policy does the system transition the gate to PASSED or FAILED.

If a mandatory check hits a technical error, the verdict should usually be ERROR or NOT_EVALUATED rather than FAILED for code quality. This separates code defects from analysis infrastructure failures.

## 7. Timeouts, Retries, and Incident Handling

An analysis task can hang, queues can back up, workers can disconnect, or services can drop callbacks. The system must bound wait times and define behavior when results are absent.

### 7.1. Timeouts

A timeout limits how long CI waits for a task or workflow. There can be multiple tiers:

- **Request timeout:** how long to wait for the API to accept a request.
- **Queue timeout:** how long a task waits for a worker.
- **Processing timeout:** how long analyzers are allowed to run.
- **Aggregation timeout:** how long to wait for result aggregation.
- **Pipeline deadline:** total CI wall-clock time allowed before stopping.

Do not use one identical timeout across every repository if analysis duration scales with size and language. You can use a baseline plus a cap by project type, while ensuring a limit exists so tasks never wait forever.

On timeout, log which step expired. CI can mark the check ERROR or TIMED_OUT, surface the analysis ID, and provide links to logs or rerun instructions.

### 7.2. Retries

Retries fit transient failures like HTTP 503, dropped connections, or unready workers. Never retry indefinitely or retry every error.

Classify failures:

- **Transient errors:** safe to retry with backoff and caps.
- **Input errors:** bad config, invalid commit, or nonexistent profile; fix configuration.
- **Analysis errors:** analyzer crash or unsupported code construct; inspect logs and possibly launch a new attempt.
- **Policy failures:** gate FAILED due to findings; retrying the same inputs will not change quality outcomes.
- **Auth/permission errors:** fix credentials or access; do not hammer retries.

Every retry needs an idempotency key or attempt ID to avoid duplicate tasks and wasted resources.

### 7.3. Timing out is not a PASS

When a pipeline hits its deadline without a final result, never infer that the gate passed. Depending on policy, the system can:

- Keep the check in pending status within CI platform limits.
- Mark the check ERROR/TIMED_OUT and require a rerun.
- Block merges on high-risk changes.
- Allow a time-bound exception if a clear approval process exists.

For mandatory security checks, missing results are rarely grounds to pass. For non-mandatory informational measures, teams can let the pipeline proceed while recording that the check was skipped. Policies must reflect risk levels and never turn infrastructure errors into passing quality outcomes.

## 8. Guarding Against Stale or Out-of-Scope Results

Analysis results are meaningful only when tied to the exact source code and configuration.

### 8.1. A new commit arrives while an old task is still running

A PR can be updated multiple times. If the system receives results for an older commit after a newer commit arrives, it must avoid updating the current head's check status with stale data.

How to handle:

1. Store the commit SHA in the analysis request.
2. When receiving results, read the PR's current head SHA.
3. Compare the two values.
4. If they do not match, archive the old result in history without using it for the new head's gate.
5. Start or wait for the analysis corresponding to the new revision.

### 8.2. Profile or policy changes mid-run

If a quality profile or gate policy changes while a task is running, the result must record which revision was actually used. Never evaluate a report with a new policy while assuming it came from a new profile.

Two common strategies:

- **Snapshot policy:** the task uses the profile and gate policy locked when the run started.
- **Re-evaluation:** retain existing findings while recomputing the gate with the new policy revision, if supported and data is complete.

Whichever approach you choose, the report must record revisions so verdicts remain explainable.

### 8.3. Do not mix results across analyses

If the test report came from commit A while static analysis came from commit B, the aggregator must not merge them into a single result. Every check must bind to the same revision or prove compatibility.

Likewise, do not combine results from different profiles when policy mandates a specific profile. If multiple profiles exist across modules, each result must record its scope and revision before aggregation.

## 9. Integrating Final Results with PR and CI Statuses

CI usually needs a check status that can be updated multiple times:

- Initially: PENDING or IN_PROGRESS.
- Processing: RUNNING.
- Verdict ready: SUCCESS or FAILURE per gate.
- Technical error: ERROR or the CI platform's corresponding failure state.

Status names vary across Git providers and CI servers. What matters is an unambiguous mapping.

### 9.1. Suggested mapping

| Processing status | Gate status | Suggested CI check status |
|---|---|---|
| QUEUED/RUNNING/FINALIZING | NOT_EVALUATED | PENDING |
| COMPLETED | PASSED | SUCCESS |
| COMPLETED | FAILED | FAILURE |
| COMPLETED | WARN | SUCCESS or WARNING depending on branch protection policy |
| FAILED | ERROR | ERROR/FAILURE |
| CANCELLED | NOT_EVALUATED | CANCELLED or FAILURE per policy |
| TIMED_OUT | ERROR | ERROR/FAILURE |

Do not automatically map WARN to SUCCESS if branch protection requires checking warnings. Nor should processing FAILED map to quality gate FAILED, because the cause could be infrastructure. You can use a failed check status to block merges, provided the message clearly states it was a processing error with no quality verdict yet.

### 9.2. Feedback content for developers

Before final results arrive, the PR UI should clearly state:

- Whether analysis has been accepted or is queued.
- Which checks are still running.
- Analysis ID or progress link.
- Start time and current elapsed wait.
- What to do if it exceeds timeout.

Once final results arrive, the message should state:

- Gate PASSED, FAILED, WARN, or ERROR.
- Evaluated commit SHA.
- Which conditions passed or failed.
- Findings to fix and their locations.
- Which checks errored or did not apply.
- Instructions to rerun if needed.

Clear messages help developers distinguish waiting for analysis from failing quality criteria.

## 10. Example: CI Waiting for Quality Gate Results

Suppose CI submits an analysis for the current commit. The service returns an analysis ID and QUEUED status. A safe workflow looks like this:

**Step 1 — Create task and save identifier.**

~~~json
{
  "analysisId": "analysis-7842",
  "commitSha": "8a4f2c1",
  "processingStatus": "QUEUED",
  "gateStatus": "NOT_EVALUATED"
}
~~~

CI saves the analysis ID, repository, PR, and commit SHA for continued tracking.

**Step 2 — Wait for processing results.**

CI receives updates for QUEUED, RUNNING, and FINALIZING. Meanwhile, the PR check stays PENDING. CI does not mark success merely because the request was accepted.

**Step 3 — Inspect final result.**

The service returns:

~~~json
{
  "analysisId": "analysis-7842",
  "commitSha": "8a4f2c1",
  "processingStatus": "COMPLETED",
  "gateStatus": "FAILED",
  "conditions": [
    {
      "key": "new_critical_findings",
      "status": "FAILED",
      "actual": 1,
      "expected": 0
    },
    {
      "key": "new_code_coverage",
      "status": "PASSED",
      "actual": 86,
      "expected": 80
    }
  ]
}
~~~

The task completed, yet the gate FAILED because there is one new critical finding. CI must mark the check failed and surface the failing condition.

**Step 4 — Verify revision.**

Before updating the PR, CI compares the commit SHA in the result with the current head SHA. If the PR already has a newer commit, this result is archived only in the old commit's history.

**Step 5 — Update check status.**

If the revision matches, CI updates the check to FAILURE with a link to the report. When the developer fixes it and pushes a new commit, the pipeline creates a new analysis ID and starts a new cycle.

## 11. Common Design Pitfalls

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating HTTP 202 or analysis ID as gate PASS | Skips unrun analysis steps | Treat response as acceptance and keep waiting |
| Treating RUNNING as FAILED | Blocks PRs while normal tasks run | Use PENDING/IN_PROGRESS for non-terminal states |
| Treating COMPLETED as always PASSED | Task finishes yet findings can still fail gate | Read gate status separately |
| Missing one check yet computing gate | May pass when mandatory check did not run | Declare required checks and handle missing results |
| Polling too frequently | Increases API load and slows systems | Use backoff, jitter, and deadlines |
| Retrying every error | Creates duplicate tasks and wastes resources | Classify errors and use idempotency |
| Accepting unverified webhooks | Completion status can be spoofed | Verify signatures, event IDs, and origin |
| Out-of-order callbacks overwriting state | Completed task gets reverted to RUNNING | Use a state machine and validate transitions |
| Stale results updating new PRs | Gate fails to reflect current commit | Compare commit SHA before updating |
| Treating timeouts as passed | Merges proceed without evidence | Transition to ERROR/TIMED_OUT and apply clear policy |
| Mixing results from multiple revisions | Aggregated report is inconsistent | Bind every check to analysis ID and revision |

## 12. Pre-Conclusion Quality Gate Checklist

- [ ] Analysis request has an analysis ID or equivalent identifier.
- [ ] Processing status has reached a terminal state per API contract.
- [ ] All mandatory checks have valid results.
- [ ] Non-applicable checks are clearly recorded as NOT_APPLICABLE with rationale.
- [ ] No mandatory check is missing, still running, or technically failed.
- [ ] Results belong to the exact repository, PR, and current commit SHA.
- [ ] Profile revision and gate policy revision are recorded.
- [ ] Processing status and gate status are stored separately.
- [ ] Gate status is read from the aggregated final result.
- [ ] Webhooks are authenticated and processed idempotently if callbacks are used.
- [ ] Polling uses backoff, jitter, and deadlines if periodic queries are used.
- [ ] Retries are classified and do not spawn duplicate tasks.
- [ ] Timeouts are never converted into PASS.
- [ ] Old callbacks cannot overwrite newer results.
- [ ] PR clearly shows pending checks, final verdicts, and failure reasons.
- [ ] Result history is sufficient for traceability and incident investigation.

A quality gate is meaningful only when its verdict comes from final, complete analysis results tied to the exact revision. By separating processing status from gate status, tracking mandatory checks, verifying commit SHAs, managing timeouts/retries, and handling callbacks safely, teams avoid premature conclusions or stale results. CI then accurately reflects whether a change finished inspection and meets quality policy.
