# Reproducing Asynchronous Analysis State or Stale-Commit Results

In continuous inspection, scanners typically submit an analysis request to a service and receive an analysis ID to track status. Analysis may complete seconds or minutes later, while developers keep pushing new commits and triggering additional PR runs. Because results return asynchronously via polling, webhooks, or callbacks, completion order can differ from commit order.

A common bug occurs when a pipeline stores only the "latest status of the PR" without verifying the corresponding commit and analysis. For instance, commit C1 is submitted first but takes longer to process. A developer pushes C2; C2's analysis finishes quickly and its quality gate passes. Later, C1's delayed callback arrives, returns Failed, and overwrites the PR status. The PR now displays results from an old commit as if they applied to the current commit.

This hands-on exercise reproduces that bug, traces asynchronous metadata, defines the conditions under which a result is permitted to update PR status, and verifies the fix. The goal is to ensure every result binds to the exact repository, PR, commit, merge revision, analysis run, and inspection configuration. Old analysis history is retained for auditability, yet stale results must never represent a newer revision.

## 1. Practice Objectives

After this lab, learners will be able to:
- Describe the submit, queue, execute, persist, and publish-status flow of an asynchronous analysis.
- Distinguish commit SHA, PR ID, CI run ID, analysis ID, and policy revision.
- Reproduce out-of-order callbacks and stale results overwriting newer status.
- Distinguish analysis lifecycle state from quality gate result.
- Recognize stale, pending, failed, canceled, and unavailable reports.
- Design validation guards before updating a required status.
- Handle duplicate callbacks, delayed callbacks, and out-of-order events.
- Write deterministic tests reproducing the race condition.
- Verify both source head SHA and merge-result SHA when pipelines analyze synthetic merge commits.
- Preserve evidence explaining why a PR was marked Passed or Failed.

This guide uses a hypothetical CI platform and analyzer. API names, fields, and statuses are conceptual examples; map them to your specific product when implementing.

## 2. Scenario and Input Data

A repository has PR #42. A developer pushes consecutive changes to the same PR.

| Property | First Run | Second Run |
|---|---|---|
| PR | 42 | 42 |
| Commit head | C1 = a1b2c3 | C2 = d4e5f6 |
| CI run | run-701 | run-702 |
| Analysis ID | analysis-9001 | analysis-9002 |
| Profile revision | java-profile-12 | java-profile-12 |
| Gate revision | pr-gate-4 | pr-gate-4 |
| Initial status | Queued | Queued |

C1 is submitted before C2. However, `analysis-9001` spends longer in the queue. `analysis-9002` finishes faster.

~~~text
Time             Event
10:00:00         PR #42 is at commit C1
10:00:05         run-701 submits analysis-9001 for C1
10:00:06         analysis-9001 = QUEUED
10:02:00         Developer pushes commit C2
10:02:05         run-702 submits analysis-9002 for C2
10:02:06         analysis-9002 = QUEUED
10:03:10         analysis-9002 completes, Quality Gate = PASSED
10:03:12         PR status updated to PASSED for C2
10:05:30         analysis-9001 completes, Quality Gate = FAILED
10:05:32         old callback overwrites PR status to FAILED
~~~

The final outcome is wrong: the PR sits at C2, yet its status displays C1's result.

## 3. Identifiers That Must Not Be Used Interchangeably

Before reproducing, understand each identifier's role.

| Identifier | Represents | Used For |
|---|---|---|
| Repository/project key | Analyzed project | Scoping the resource |
| PR ID | Change request | Grouping commits inside a PR |
| Head commit SHA | Latest commit on source branch | Identifying what developers are reviewing |
| Target tip SHA | Latest commit on target branch | Identifying the merge base target |
| Merge-result SHA | Synthetic commit for integration checks | Identifying the exact analyzed candidate |
| CI run ID | Single workflow execution | Tracing jobs and logs |
| Analysis ID | Specific service-side analysis run | Polling/callbacks and fetching reports |
| Generation/attempt | Intended run sequence inside the PR | Distinguishing newer runs from older runs |
| Profile/gate/scope revision | Applied policy | Explaining findings and gate outcomes |
| Status check SHA | Commit receiving the status | Preventing results from attaching to wrong commits |

Never use PR ID alone as the key for updating status. A single PR can have multiple commits, runs, and pending analyses simultaneously.

Nor should completion timestamp be used as the sole criterion for the latest result. An older analysis can finish after a newer one; callback arrival time does not prove a result belongs to the current revision.

## 4. Distinguishing Analysis State from Quality Gate Result

Analysis lifecycle and quality gate result are two distinct status layers.

### 4.1. Analysis Lifecycle

An illustrative lifecycle:

~~~text
SUBMITTED -> QUEUED -> RUNNING -> COMPLETED
                         |           |
                         |           +-> report + gate result
                         |
                         +-> FAILED / CANCELED / EXPIRED
~~~

Exact state names depend on the analyzer. Some platforms use `PENDING`, `IN_PROGRESS`, `SUCCESS`, or `ERROR`.

### 4.2. Quality Gate Result

Only when analysis completes with valid reports can the gate be evaluated:

- PASSED: analysis completed, policy satisfied.
- FAILED: analysis completed, policy unmet.
- ERROR: result undetermined due to analyzer/infrastructure failure.
- PENDING: no terminal result yet.
- STALE: result no longer matches the revision under inspection.
- CANCELED: analysis was canceled.
- MISSING: required report absent.

Never convert `ERROR`, `PENDING`, or `MISSING` into `PASSED`. Never present infrastructure errors as Quality Gate Failed, since the two require different responses.

## 5. Preparing the Reproduction Environment

You can use a mock analyzer or test harness to emit results on a controlled schedule. No connection to a production analyzer is needed.

Prepare hypothetical objects:

~~~json
{
  "repository": "payments-service",
  "pullRequest": 42,
  "currentHeadSha": "d4e5f6",
  "currentMergeSha": "m-222",
  "latestGeneration": 2,
  "analyses": [
    {
      "analysisId": "analysis-9001",
      "runId": "run-701",
      "headSha": "a1b2c3",
      "mergeSha": "m-111",
      "generation": 1,
      "state": "QUEUED"
    },
    {
      "analysisId": "analysis-9002",
      "runId": "run-702",
      "headSha": "d4e5f6",
      "mergeSha": "m-222",
      "generation": 2,
      "state": "QUEUED"
    }
  ]
}
~~~

This is an illustrative fixture. Each analysis must keep its own metadata. Never overwrite `analysis-9001`'s record with `analysis-9002`'s details.

### 5.1. Environment Prerequisites

- Ability to trigger two independent runs for the same PR.
- Ability to delay the first run's callback.
- Ability to return results in an operator-specified order.
- Ability to observe PR status and individual analysis states.
- Logs or event records for submission, queuing, completion, and status updates.
- Ability to reset test data to replay the scenario.

If testing against a real system, use a sandbox repository and never alter production branch required checks during reproduction.

## 6. Reproducing the Bug with Out-of-Order Callbacks

Execute in sequence:

1. Create PR #42 at commit C1.
2. Trigger `run-701` and submit `analysis-9001`.
3. Hold `analysis-9001` in `QUEUED` state.
4. Push C2 to the same PR.
5. Trigger `run-702` and submit `analysis-9002`.
6. Complete `analysis-9002` with gate `PASSED`.
7. Confirm PR status shows `PASSED` attached to C2.
8. Only then complete `analysis-9001` with gate `FAILED`.
9. Observe PR status after the stale callback.

### 6.1. Expected Outcome When Reproducing the Bug

In a buggy implementation, the event handler might simply look up the PR ID and overwrite status:

~~~text
onAnalysisCompleted(event):
    pr = findPullRequest(event.pullRequestId)
    pr.status = event.qualityGate
    save(pr)
~~~

This handler never checks commit SHA or generation. C1's callback arrives later and overwrites C2's status.

### 6.2. Observations to Record

| Observation | Value |
|---|---|
| Current PR head | C2 |
| Last-completing analysis | `analysis-9001` |
| Commit of last-completing analysis | C1 |
| PR's commit | C2 |
| PR status after callback | FAILED |
| Status check SHA | Possibly misattached or unclear |
| Conclusion | Stale-result overwrite bug reproduced |

The bug is not that `analysis-9001` returned `FAILED`. That result may be completely accurate for C1. The bug is that the system used C1's result to represent C2.

## 7. Reproducing with a Deterministic Async Test

A reliable approach uses promises/deferred tasks to control which analysis finishes first. Below is JavaScript pseudocode illustrating the concept, independent of any specific framework.

~~~javascript
function deferred() {
  let resolve;
  let reject;

  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}

const first = deferred();
const second = deferred();

const runC1 = submitAnalysis({
  pr: 42,
  headSha: "a1b2c3",
  analysisId: "analysis-9001"
}, first.promise);

const runC2 = submitAnalysis({
  pr: 42,
  headSha: "d4e5f6",
  analysisId: "analysis-9002"
}, second.promise);

// C2 completes first.
second.resolve({ state: "COMPLETED", gate: "PASSED" });
await runC2;

// C1 completes second.
first.resolve({ state: "COMPLETED", gate: "FAILED" });
await runC1;
~~~

The test checks the PR's final status. With the buggy handler, status becomes `FAILED` even though current head remains C2.

### 7.1. Why This Test Is Effective

- Independent of random network timing.
- Requires no long sleeps.
- Event ordering is explicitly controlled.
- Repeatable across runs.
- Allows precise assertions before and after each callback.

In real tests, inject clocks, queue adapters, or event dispatchers to control ordering rather than relying on wall-clock timing.

## 8. Tracing Root Cause in Data and Event Handlers

Once the bug is reproduced, inspect where the system persists and updates state.

### 8.1. Inspect the Analysis Record

Every analysis should retain:
- `analysis_id`.
- `repository_id`.
- `pull_request_id`.
- `head_sha`.
- `target_sha`.
- `merge_sha` if applicable.
- `ci_run_id`.
- `generation` or `attempt`.
- `profile_revision`.
- `gate_revision`.
- `scope_revision`.
- `lifecycle_state`.
- `gate_result`.
- `created_at`/`submitted_at`/`completed_at`.

If records store only PR ID and gate result, the system lacks sufficient data to prevent stale overwrites.

### 8.2. Inspect the Event Payload

A completion callback should carry enough identifiers to trace back to the original analysis:

~~~json
{
  "eventId": "evt-5002",
  "eventType": "analysis.completed",
  "analysisId": "analysis-9002",
  "repository": "payments-service",
  "pullRequest": 42,
  "ciRunId": "run-702",
  "headSha": "d4e5f6",
  "targetSha": "t-222",
  "mergeSha": "m-222",
  "generation": 2,
  "analysisState": "COMPLETED",
  "qualityGate": "PASSED"
}
~~~

Actual payloads may vary. What matters is that callbacks trace back to an immutable analysis record rather than carrying only a PR ID.

### 8.3. Inspect Status Update Paths

Locate:
- Webhook/callback handlers.
- Polling workers writing results.
- Commit status API callers.
- PR status aggregators.
- Database updates/upserts.
- Logic determining "latest analysis."
- Retry handlers and duplicate event handling.

If multiple components update PR status, enforce one consistent rule to prevent races across callbacks, polling, and CI jobs.

## 9. Defining Conditions for Applying a Result

A result may update required status only when it matches the current inspection context.

Conditions typically include:
- Accurate repository/project.
- Accurate PR.
- Analysis ID exists and belongs to the expected run.
- Head SHA matches current source head.
- Target SHA or merge SHA matches current candidate if the pipeline tests merge results.
- Generation/attempt matches the current run.
- Profile/gate/scope revisions belong to accepted policy.
- Analysis reached a valid terminal state.
- Event is not older than state already recorded for that analysis.

Not every system needs every field, yet at minimum it must identify the exact inspected revision and which run holds authority to update status.

### 9.1. Rule for PRs Analyzing Source Head Only

If the analyzer inspects source head:
- Compare `event.headSha` with `PR.currentHeadSha`.
- Only results matching the current head update PR status.
- Status checks must attach to that exact SHA.

### 9.2. Rule for PRs Analyzing Synthetic Merge Commits

If CI builds a merge result for integration checks:
- Store source head SHA.
- Store target tip SHA.
- Store synthetic merge SHA.
- Accept results only for the exact built revision tuple.

When the target branch advances, the merge SHA can change even if the source head stays unchanged. Prior merge results no longer represent the new candidate.

### 9.3. Policy Revisions Can Also Invalidate Results

The same commit may be re-analyzed after rule/profile/gate changes. If current required policy uses a newer revision, reports generated under an older profile may no longer be valid for merge decisions.

Thus, expected analysis context can include both the commit tuple and policy revision. Explicitly define whether policy changes require re-running analysis.

## 10. Fixing the Handler to Ignore Stale Results

A safe handler separates persisting analysis history from updating current status.

Pseudocode:

~~~text
handleAnalysisCompleted(event):
    analysis = findAnalysis(event.analysisId)

    if analysis does not exist:
        recordUnknownEvent(event)
        return

    if event.repository != analysis.repository:
        rejectAndAudit(event, "repository_mismatch")
        return

    if event.headSha != analysis.headSha:
        rejectAndAudit(event, "head_sha_mismatch")
        return

    if event.generation != analysis.generation:
        rejectAndAudit(event, "generation_mismatch")
        return

    persistTerminalResult(analysis, event)

    current = getCurrentPullRequestContext(analysis.pullRequestId)

    if event.headSha != current.headSha:
        markAnalysisAsHistorical(analysis, "stale_head")
        return

    if current.mergeSha exists and event.mergeSha != current.mergeSha:
        markAnalysisAsHistorical(analysis, "stale_merge")
        return

    if event.generation != current.latestGeneration:
        markAnalysisAsHistorical(analysis, "superseded")
        return

    if not policyRevisionIsCurrent(event, current):
        markAnalysisAsHistorical(analysis, "stale_policy")
        return

    updateRequiredStatus(
        commitSha = event.checkedSha,
        result = event.qualityGate
    )
~~~

Function and field names simply express the rules. In real implementations, ensure atomicity between reading `current` context and writing status.

### 10.1. Do Not Delete Old Results

C1's analysis retains historical value:
- Helps investigate findings present at C1.
- Supports auditing.
- Explains why `run-701` failed.
- Enables comparison with C2.

Simply do not treat it as the PR's current status once the PR advances to C2.

### 10.2. STALE/SUPERSEDED Statuses

Record why a result is no longer used:
- `stale_head`.
- `stale_merge`.
- `superseded_by_newer_generation`.
- `stale_policy`.
- `canceled_after_new_commit`.

These statuses help dashboards and logs explain why a callback arrived yet did not update required checks.

## 11. Preventing Older Events Within the Same Analysis from Overwriting Newer State

Beyond races between two commits, a single analysis can also emit events out of order.

Example:
1. A `RUNNING` event is emitted.
2. Analysis finishes and `COMPLETED` is processed.
3. An earlier `RUNNING` event retries and arrives late.
4. The handler reverts state back to `RUNNING`.

Enforce monotonic state transitions or sequence/version numbers.

### 11.1. Event Sequence

If the platform provides event sequence or version numbers:
- Store the highest processed sequence.
- Ignore events with sequence less than or equal to it.
- Verify event IDs to prevent duplicates.
- Allow only valid transitions.

### 11.2. State Transition Guard

A state machine can specify:
- `QUEUED` → `RUNNING`.
- `RUNNING` → `COMPLETED`.
- `RUNNING` → `FAILED`.
- `QUEUED`/`RUNNING` → `CANCELED` per policy.
- `COMPLETED` never reverts to `RUNNING`.
- `FAILED` never reverts to `RUNNING`; retries create a new analysis/generation.

Do not rely on client-sent timestamps for strict ordering because clocks across systems can skew.

## 12. Handling Duplicate Callbacks and Retries

Webhooks/callbacks often retry when consumers fail to acknowledge. An event can arrive multiple times.

### 12.1. Idempotent Event Handling

Store event IDs or unique keys to detect already-processed events. Upon duplicate delivery:
- Do not create duplicate analysis records.
- Do not re-apply side effects.
- Return a success response to halt retries if the event was already validly processed.
- Retain audit logs if required.

### 12.2. Do Not Infer "Latest" from Arrival Time

Callback retries from an older analysis can arrive after newer results. Event arrival order is neither commit order nor submission order.

Prefer:
- System-generated generations.
- Commit/merge SHAs.
- Analysis IDs.
- Event sequences/versions.
- Policy revisions.

Timestamps remain useful for timelines and debugging, yet should not serve as the sole acceptance key.

### 12.3. Polling and Webhooks Coexisting

If CI polls status while webhooks also update it, both paths can write concurrently. Ensure:
- Both share one result-context validation function.
- Both enforce state transition guards.
- Writes use transactions or compare-and-set.
- Events and results are deduplicated.
- Polling paths cannot bypass stale checks.

## 13. Updating Status Atomically

Another bug occurs when the handler reads the current SHA, a new commit arrives immediately after, and the stale callback still writes status based on the read value.

Example:
1. Handler reads PR head = C1.
2. Developer pushes C2.
3. Handler writes C1's result to PR status without re-checking.
4. C2 is already head, yet old status was just published.

This is a check-then-act race condition.

### 13.1. Compare-and-Set

Use optimistic concurrency:
- Read PR generation/version.
- Evaluate acceptance conditions.
- Write status only if generation remains unchanged.
- If version changed, abort the write and mark stale.

Pseudocode:

~~~sql
UPDATE pull_request_status
SET result = :result,
    checked_sha = :checked_sha,
    analysis_id = :analysis_id
WHERE pull_request_id = :pr_id
  AND current_head_sha = :checked_sha
  AND generation = :generation;
~~~

If affected rows equal 0, context changed or mismatched; do not blindly retry the same write. Re-read context and mark the result stale/superseded.

This SQL illustrates the condition only. Use transactions, isolation levels, and schemas suited to your actual system.

### 13.2. Outbox or Event Ordering

In event-driven architectures, transactional outboxes or PR-keyed partitions help process related events in order. Even so, keep SHA/generation guards because events can be replayed or arrive from external sources.

## 14. Status Checks Must Attach to the Inspected Commit

Status checks must not attach merely to a PR number. Many Git providers bind checks/statuses directly to commit SHAs.

Verify:
- Which SHA the check was published to.
- Which SHA the PR currently points to.
- Whether C1's check remains visible historically or gets mistaken for C2's required check.
- Whether check names are stable.
- Which app/integration created the status.
- Whether multiple workflows share the same check name.

### 14.1. Do Not Reuse an Older Commit's Status

When C2 is pushed:
- Required checks for C2 must remain pending until C2 is analyzed.
- C1's result stays on C1.
- Do not copy C1's pass/fail onto C2.
- Do not treat C1's analysis as evidence for C2.

### 14.2. Check Names and Producer Identity

If multiple workflows publish under the same check name, confusion and inconsistent results occur. Identify producers clearly and maintain stable check contexts per check type.

## 15. Handling New Commits While an Older Analysis Is Running

Choose one of these strategies:

### 15.1. Run Concurrently

Pros:
- No waiting on older analyses.
- Easy to retain complete history.

Cons:
- Higher analyzer load.
- More callbacks arriving out of order.
- Requires generation/SHA guards.

### 15.2. Cancel Older Analyses

When a new commit arrives, request cancellation of older analyses if the API supports it.

Pros:
- Reduces compute usage.
- Reduces queue load.

Cons:
- Cancellation may not be instantaneous.
- Completion callbacks may already be in flight.
- Cancel requests do not guarantee workers halt immediately.

Even with cancellation, you must still handle stale callbacks safely.

### 15.3. Coalesce or Debounce

If developers push rapid consecutive commits, the system can wait briefly and submit analysis only for the latest head.

Pros:
- Reduces redundant analyses.

Cons:
- Delays scan start time.
- Must ensure PRs never skip required inspection.
- Full analysis must still run before merging per policy.

Regardless of strategy, required status must bind to the exact SHA and never be inferred from older analyses.

## 16. Lab Exercise: Fixing the Bug and Re-Running the Scenario

After spotting the missing guard in the handler, implement context verification prior to publishing status.

### 16.1. Conditions for Accepting a Result

An event is accepted to update PR status when:
- Analysis ID belongs to the right repository and PR.
- Event matches submitted analysis metadata.
- Analysis completed with a valid terminal status.
- Checked SHA matches the current revision.
- Merge SHA matches if testing merge results.
- Generation is the current run.
- Policy revision remains valid.
- Event is neither duplicate nor out-of-order.
- Update executes atomically.

### 16.2. Re-Running the C1/C2 Scenario

1. Reset the fixture.
2. Submit C1 with generation 1.
3. Submit C2 with generation 2.
4. Complete C2 with `PASSED`.
5. Complete C1 with `FAILED`.
6. Check PR status.
7. Check status check SHA.
8. Confirm `analysis-9001` retains its `FAILED` history.
9. Confirm `analysis-9001` is marked stale/superseded.
10. Confirm no event overwrote C2's status.

### 16.3. Expected Outcomes

| Object | Expected State |
|---|---|
| PR current head | C2 |
| `analysis-9001` | COMPLETED / Gate FAILED / STALE |
| `analysis-9002` | COMPLETED / Gate PASSED / CURRENT |
| PR required status | PASSED for C2 |
| Status check SHA | C2 or corresponding checked merge SHA |
| Analysis history | Both results retained |
| Delayed C1 callback | Persisted, does not overwrite C2 |

## 17. Required Test Suite

A fix handling only one callback order is insufficient. Test multiple interleavings.

| Test Case | Event Order | Expected Outcome |
|---|---|---|
| T1 | C1 completes before C2 | C1 can update while C1 is still current; C2 updates afterwards |
| T2 | C2 completes before C1 | C1 is stale, does not overwrite C2 |
| T3 | Duplicate C1 callback | No duplicate side effects |
| T4 | `RUNNING` arrives after `COMPLETED` | State does not regress |
| T5 | C2 pushed while C1 handler writes | Compare-and-set prevents stale write |
| T6 | Target branch advances, merge SHA changes | Old merge result becomes stale |
| T7 | Same head SHA but new profile revision | Old-policy result invalid if gate requires new revision |
| T8 | Analysis error or timeout | Never turns into Passed |
| T9 | Analysis canceled then complete callback arrives | Handled per policy; never updates status if superseded |
| T10 | Callback missing valid analysis ID | Rejected/audited, does not update PR |
| T11 | Wrong repository or PR in event | Rejected/audited |
| T12 | Two analyses sharing generation due to retry | Deduplicated per attempt/idempotency policy |

### 17.1. Property/Invariant Testing

Beyond concrete test cases, verify invariants:
- Required status always references only an accepted checked SHA.
- A stale result can never mutate current PR status.
- Analysis history is never overwritten.
- Terminal states never regress to non-terminal states.
- Duplicate events produce no duplicate side effects.
- Missing results never turn into Passed automatically.

## 18. Investigating Stale-Commit Results on Dashboards

Bugs are not always in callbacks. Dashboards or PR integrations may query "latest completed analysis" rather than "analysis for current SHA."

### 18.1. Faulty Query

A conceptual query:

~~~sql
SELECT *
FROM analyses
WHERE pull_request_id = :pr_id
ORDER BY completed_at DESC
LIMIT 1;
~~~

This query picks the most recently finished analysis. It can return an old commit's analysis if a callback or worker finished late.

### 18.2. Querying by Current Context

Determine expected context first, then filter by:
- PR ID.
- Current head SHA.
- Current merge SHA if applicable.
- Latest generation.
- Required policy revision.
- Terminal and valid analysis state.

Never filter solely by `completed_at`. Completion timestamp does not identify which commit is under review.

### 18.3. Displaying Stale Status Clearly

Dashboards should display:
- Analyzed commit.
- Current PR head.
- Analysis ID.
- Run ID.
- Policy revision.
- Completion timestamp.
- Current/stale/superseded marker.
- Stale reason.

This helps reviewers recognize stale reports rather than mistaking them for current results.

## 19. Observing and Alerting on Race Conditions

Track:
- Stale callback rate.
- Status updates rejected due to SHA mismatch.
- Duplicate event count.
- Out-of-order event count.
- Time from submission to completion.
- Queue wait and execution duration.
- Concurrent analyses per PR.
- Status mutations occurring after terminal analysis states.
- PRs whose current head lacks a corresponding analysis.

A rising stale callback rate can indicate long queue times or frequent developer pushes. It is not necessarily a bug if stale results are handled safely; however, it may reveal wasted compute or insufficient debouncing.

### 19.1. Logging Update Events

Whenever the handler decides to apply or ignore a result, log:
- Event ID.
- Analysis ID.
- PR ID.
- Event head SHA and current head SHA.
- Event/current generation.
- Event/current merge SHA.
- Policy revision.
- Decision: applied, duplicate, stale, rejected.
- Reason code.
- Timestamp.

Never log secrets or source code.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Updating PR using PR ID alone | Old callback overwrites new result | Verify SHA and generation |
| Picking latest by `completed_at` | Selects an old commit's analysis | Filter by current context |
| Not storing merge SHA | Applies stale merge candidate result | Store source/target/merge SHAs |
| Using timestamps as sole ordering | Clock skew or out-of-order arrival | Use generations/sequences |
| Not deduplicating callbacks | Repeated side effects or status writes | Event ID/idempotency |
| Allowing `COMPLETED` to revert to `RUNNING` | Dashboard displays false pending state | State transition guards |
| Canceling old runs and skipping guards | Post-cancel callback still writes status | Keep stale-context verification |
| Polling and webhooks using different logic | Two update paths behave inconsistently | Share one result validator |
| Not binding status to SHA | Required check attaches to wrong commit | Publish status by checked SHA |
| Conflating Analysis Error with Gate Failed | Misdiagnosis and wrong remediation | Separate lifecycle from gate result |
| Deleting old analyses on new commits | Loses audit evidence | Retain history, mark stale |
| Ignoring policy revisions | Old-rule results treated as current | Verify config context |

## 21. Exercise Completion Checklist

- [ ] Created a fixture with two commits on the same PR.
- [ ] Submitted two analyses with distinct IDs and run IDs.
- [ ] Delayed C1's analysis.
- [ ] Completed C2's analysis before C1.
- [ ] Observed C1's delayed callback arriving.
- [ ] Reproduced status overwrite in the buggy handler.
- [ ] Captured event timeline and metadata.
- [ ] Distinguished analysis state from quality gate result.
- [ ] Identified current head SHA and generation.
- [ ] Verified merge SHA when using synthetic merges.
- [ ] Added guards rejecting stale/superseded results.
- [ ] Handled duplicate and out-of-order callbacks.
- [ ] Protected state transitions against regression.
- [ ] Used compare-and-set or atomic writes.
- [ ] Bound required status to the checked SHA.
- [ ] Retained old analysis history.
- [ ] Tested the C1/C2 race after fixing.
- [ ] Tested target branch updates and policy revision changes.
- [ ] Verified `ERROR`/`PENDING`/`MISSING` never become Passed.
- [ ] Dashboard displays stale results and reasons.
- [ ] Logs include correlation IDs and zero secrets.

## 22. Acceptance Criteria

The exercise is considered complete when:
1. The C1/C2 scenario reproduces the bug repeatably.
2. Evidence proves the stale callback caused the overwrite.
3. The fix verifies repository, PR, commit/merge SHA, and generation.
4. Stale callbacks are persisted in history without altering the new commit's required status.
5. Duplicate and out-of-order callbacks do not regress state or duplicate side effects.
6. Analysis errors, timeouts, and stale results appear separately from Quality Gate Failed.
7. Race condition test suite runs reliably and repeatably.
8. Final status checks bind to the exact commit SHA under inspection.
9. Dashboards and logs explain why any result was applied or ignored.

Reproducing asynchronous analysis states exposes event-ordering bugs that ordinary single-run tests fail to reveal. An analysis can be valid for the commit it inspected yet stale for the current PR head. Therefore, every result must bind to an analysis ID, run ID, source/merge SHA, generation, and policy revision; handlers must verify context before updating status. Retaining history for audits, marking results stale/superseded, handling callbacks idempotently, and guarding state transitions prevent old results from overwriting fresh evidence.
