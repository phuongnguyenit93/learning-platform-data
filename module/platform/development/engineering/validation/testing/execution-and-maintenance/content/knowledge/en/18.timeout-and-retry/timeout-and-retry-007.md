# Preserving First-Attempt Results Along with Full Retry History

A test may fail on its first attempt and then pass when retried. If the system keeps only the final result, the team loses crucial information: the initial error, the conditions under which it happened, the collected evidence, and the rationale for retrying. Reports may then show the test as green even though the first run exposed a stability or infrastructure problem.

Two separate data layers must be maintained. An **attempt record** stores the immutable result of each individual execution; an **execution summary** aggregates the status of the entire execution sequence. On retry, the system appends a new attempt and updates the summary without overwriting earlier attempts. If the first attempt fails and the second passes, the aggregate outcome can be passed-after-retry, while history still shows the first attempt failed.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, keeping first-attempt results alongside full retry history enables flaky test analysis, identification of recurring bugs, evaluation of retry effectiveness, and traceability of changes across executions. This lesson covers the data model, retry workflow, artifact preservation, and reporting rules so the initial signal is never lost.

## 1. Why Must First-Attempt Results Be Preserved?

The first attempt reflects the exact conditions the test encountered when execution began. Subsequent retries may encounter altered environments, data, system load, or dependency states. Therefore, a passing retry does not erase the original failure event.

If only final outcomes are saved, teams can miss:

- A test that frequently times out yet occasionally passes on rerun.
- Race conditions that appear only when workers run concurrently.
- Dependencies that start slowly or drop connections intermittently.
- Assertions failing on stale data and passing only because a retry generated fresh data.
- Tests leaving side effects not properly cleaned up before subsequent runs.
- Code changes that spike retry counts even while final pass rates stay high.

Keeping complete history answers three distinct questions: what happened on the first run, how retries changed across attempts, and what the final state of the logical test execution is.

## 2. Distinguishing Test Case, Logical Execution, and Attempt

Never use a single ID for both the test case and its individual executions.

- **Test case ID:** stable identifier of a test in the suite, e.g., `TC-ORDER-014`.
- **Logical execution ID:** identifier for one requested execution of a test case within a specific run.
- **Attempt ID:** unique identifier for each individual execution inside a logical execution.
- **Run ID:** identifier for the entire test run, potentially spanning many test cases and workers.
- **Retry parent ID:** links a new attempt back to the logical execution and initial attempt.

Example:

| Field | Illustrative value | Meaning |
|---|---|---|
| `run_id` | `RUN-2026-120` | Test run |
| `test_case_id` | `TC-ORDER-014` | Test case in the suite |
| `execution_id` | `EXE-RUN120-TCORDER014` | One requested execution of the test |
| `attempt_id` | `ATT-EXE014-01` | First execution attempt |
| `attempt_number` | `1` | Execution sequence number |
| `retry_of` | `null` | First attempt has no parent attempt |
| next `attempt_id` | `ATT-EXE014-02` | Second attempt (retry) |
| `retry_of` | `ATT-EXE014-01` | Links to the first attempt |

A manual rerun on another day may be a new logical execution even though it shares the same test case ID. If it is a retry within the same execution sequence, keep the same execution ID and increment `attempt_number`. This rule separates automatic retries from manual re-executions triggered for investigation.

## 3. Two-Layer Model: Attempt History and Execution Summary

Attempt history is the log of individual executions. Each record should be appended once an attempt finishes and never mutated into another attempt's result.

Execution summary is an aggregate view updated as new attempts arrive. It can hold the first status, final status, attempt count, classification, and retry decisions.

| Data | Attempt history | Execution summary |
|---|---|---|
| First-attempt outcome | Stored completely | References the first attempt |
| Each retry outcome | Separate record per attempt | Attempt count and final status |
| Stack trace | Preserved per attempt | May reference first error and last error |
| Artifacts | Path per attempt | Highlighted artifact list |
| Retry reason | Reason recorded for next attempt | Applied retry policy |
| Flaky classification | Never mutates attempt outcome | Execution-level classification status |
| Final outcome | Never overwritten | Updated after each attempt |

Never overwrite the first attempt's `result` field with the final result. If your current schema has only a single status column, expand it into an attempt list or a separate related table linked to executions.

## 4. Lifecycle of a Logical Execution

A logical execution may transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running: start attempt 1
    Running --> Passed: attempt passes
    Running --> Failed: attempt fails
    Running --> TimedOut: deadline exceeded
    Running --> Cancelled: cancellation confirmed
    Failed --> RetryDecision
    TimedOut --> RetryDecision
    RetryDecision --> Running: retry allowed
    RetryDecision --> Exhausted: retry denied or limit reached
    Passed --> [*]
    Exhausted --> [*]
    Cancelled --> [*]
~~~

Every state transition should log a timestamp and the actor or component triggering the event. `Queued`/`Running` belong to the execution lifecycle; `Passed`/`Failed`/`TimedOut`/`Cancelled` belong to the attempt result. `RetryDecision` is a distinct decision step storing policy, reason, and remaining attempt allowance.

If the first attempt fails and the second passes, the execution summary must reflect `passed-after-retry`. If all attempts fail, the summary is `failed-after-retries` or `exhausted`. If the result cannot be determined because the runner lost connectivity, use `inconclusive` or `lost` instead of inferring pass/fail.

## 5. Minimum Contents of an Attempt Record

Each attempt needs enough data to be understood independently without relying on mutable state from other attempts.

Recommended fields:

- `run_id`, `test_case_id`, `execution_id`, `attempt_id`, and `attempt_number`.
- `started_at`, `finished_at`, and `duration`.
- Outcome: `passed`, `failed`, `timed_out`, `cancelled`, `infrastructure_error`, or `lost`.
- Failure category and sanitized exception/stack trace.
- Trigger: `initial`, `automatic_retry`, `manual_retry`, or `CI_rerun`.
- Retry reason and policy version if spawned by a retry.
- Build ID, commit, suite revision, environment, and config fingerprint.
- Worker ID, host/container identity, and concurrency setting.
- Seed, test data namespace, dependency versions, and correlation IDs if available.
- Artifact references: test report, logs, screenshots, redacted requests/responses, thread dumps.
- Cleanup outcome and resources remaining after the attempt.

Never store tokens, passwords, or raw secrets in attempt records. Use approved principal aliases, secret versions, or fingerprints when linking configuration.

## 6. Append-Only History and Data Integrity

Attempt history should be append-only: each attempt is added as a new record. When metadata corrections are needed due to recording bugs, store a correction event or audit record rather than silently editing the original result.

Conceptual storage schema:

~~~text
test_execution
  execution_id
  run_id
  test_case_id
  first_attempt_id
  latest_attempt_id
  attempt_count
  aggregate_status
  flaky_classification

test_attempt
  attempt_id
  execution_id
  attempt_number
  trigger
  started_at
  finished_at
  result
  failure_category
  failure_summary
  artifact_manifest
  cleanup_status

retry_decision
  decision_id
  execution_id
  source_attempt_id
  allowed
  reason
  policy_version
  decided_at
~~~

This can reside in a relational database, document store, or artifact index. What matters is that every attempt has its own ID, links clearly to its execution, and is persisted before the summary updates.

If stronger integrity guarantees are needed, store event sequence numbers or manifest checksums. You do not need to turn every test report into a heavyweight audit ledger; match immutability rigor to traceability needs.

## 7. JSON Example for Initial Attempt and Retry

The example below depicts an execution with two attempts: the first times out, the second passes:

~~~json
{
  "execution_id": "EXE-RUN120-TCORDER014",
  "run_id": "RUN-2026-120",
  "test_case_id": "TC-ORDER-014",
  "first_attempt_id": "ATT-EXE014-01",
  "latest_attempt_id": "ATT-EXE014-02",
  "attempt_count": 2,
  "aggregate_status": "PASSED_AFTER_RETRY",
  "attempts": [
    {
      "attempt_id": "ATT-EXE014-01",
      "attempt_number": 1,
      "trigger": "INITIAL",
      "result": "TIMED_OUT",
      "failure_category": "DEPENDENCY_TIMEOUT",
      "started_at": "2026-12-11T09:10:00Z",
      "finished_at": "2026-12-11T09:10:30Z",
      "artifacts": [
        "attempt-01/test-report.xml",
        "attempt-01/application.log",
        "attempt-01/dependency-state.json"
      ]
    },
    {
      "attempt_id": "ATT-EXE014-02",
      "attempt_number": 2,
      "trigger": "AUTOMATIC_RETRY",
      "retry_of": "ATT-EXE014-01",
      "retry_reason": "Dependency recovered; operation was safe to retry",
      "result": "PASSED",
      "started_at": "2026-12-11T09:10:42Z",
      "finished_at": "2026-12-11T09:10:51Z",
      "artifacts": [
        "attempt-02/test-report.xml",
        "attempt-02/application.log"
      ]
    }
  ]
}
~~~

This structure is illustrative. Actual timestamps, IDs, and paths must come from the run. `aggregate_status` never replaces individual attempt results.

## 8. Persist the First Attempt Before Deciding to Retry

Processing order after a test finishes matters greatly. If a retry starts before the first attempt is saved, logs or reports can be overwritten by the new run.

Workflow should be:

1. Collect test outcome and exceptions.
2. Stop any leftover activities from the attempt if needed.
3. Save test reports, logs, and diagnostics.
4. Persist an immutable attempt record.
5. Verify the attempt record was saved.
6. Evaluate the retry policy.
7. Record the retry decision.
8. If allowed, generate a new attempt ID and launch the retry.

If artifacts upload to external storage, confirm upload completion or mark artifacts as pending. Do not mark an attempt as having complete evidence if files have not been saved successfully.

When persistence spans multiple steps, use transactions or `capture_pending`/`capture_complete` states. If the collector fails, keep a minimal failure record and explicitly mark which evidence sources could not be captured.

## 9. Preserve the First Error and Stack Trace

The first failure is usually the strongest evidence of initial conditions. Subsequent retries can fail differently: timeout on attempt 1, connection reset on attempt 2, assertion mismatch on attempt 3.

Do not collapse stack traces into one overwritten text field. Every attempt should save:

- Exception type and message.
- Full sanitized stack trace.
- Root cause chain.
- Failure category.
- Request/operation/correlation ID.
- Associated test step or assertion.
- Timestamp and duration.
- Artifact containing corresponding logs.

Execution summaries may expose `first_failure` and `latest_failure` for quick reading. However, those fields should reference the attempt records rather than serving as independently mutable copies.

Even if a retry passes, keep the first error for flaky test analysis. Never clear `first_failure` to null simply because the final outcome passed.

## 10. Collect Artifacts Separately per Attempt

Each attempt needs its own directory or namespace. If every run writes to the same `test-report.xml` or `application.log`, newer attempts overwrite older evidence.

Directory layout example:

~~~text
artifacts/
  RUN-2026-120/
    TC-ORDER-014/
      EXE-RUN120-TCORDER014/
        attempt-01/
          result.json
          test-report.xml
          stdout.log
          application.log
          dependency-state.json
          failure-screenshot.png
          cleanup-summary.json
        attempt-02/
          result.json
          test-report.xml
          stdout.log
          application.log
          cleanup-summary.json
        execution-summary.json
        attempt-history.json
~~~

Artifact paths should include the execution ID and attempt number or attempt ID. Avoid using only the test case name, since the same test can run multiple times within a single run.

Retain original files for each attempt. You may generate an aggregated human-readable summary report, but it must never replace the original per-attempt artifacts.

## 11. Record Timestamps and Durations Consistently

Timestamps help correlate attempts and align with system logs. Use ISO 8601 format with timezone, preferring UTC for centralized storage.

Each attempt should record:

- `started_at`: when the runner began the attempt.
- `test_started_at`: when the framework started the test, if different.
- `finished_at`: when the attempt ended.
- `duration_ms`: duration measured via an in-process monotonic clock.
- `captured_at`: when artifacts were saved, if different from test end.

Never compute duration solely by subtracting two wall-clock timestamps if the system clock can adjust during execution. Use monotonic clocks to measure elapsed time; use wall clocks to correlate logs across systems.

Note clock skew if runners and services have unsynchronized clocks. A discrepancy of a few seconds can cause teams to misread the ordering between timeouts, retries, and events.

## 12. Retries Must Never Overwrite or Reuse Attempt IDs

Every retry must receive a new attempt ID and a monotonically increasing attempt number within the logical execution. Never reuse an ID even if the prior attempt aborted mid-setup.

If a runner crashes before writing a complete attempt, create an attempt record marked `LOST` or `INCOMPLETE` from available lease/heartbeat and metadata. Upon re-execution, the new attempt gets a new ID; never pretend the lost attempt never happened.

To prevent two workers from issuing the same attempt number, allocate attempt numbers via transaction or atomic counter in the execution store. A unique constraint on `(execution_id, attempt_number)` catches races. If two retries are requested concurrently, only one retry decision/claim may create the next attempt.

## 13. Distinguishing Retry, Rerun, and Resume

These actions carry distinct meanings:

| Action | Meaning | History linkage |
|---|---|---|
| Retry | Re-run the same logical execution per policy | Same execution ID, new attempt |
| Manual retry | User requests a retry after inspecting a failure | Same execution if continuing investigation of the same event |
| Rerun | Create a new execution of a test or suite | New execution ID, optionally referencing prior execution |
| Resume | Continue an interrupted workflow or run | Same run/workflow ID, logging a resume event |
| Rebuild/retest | Run against a different build or commit | New execution linked to the old build for comparison |

Never merge a rerun after a code fix into the retry sequence of an older build. If the commit or test suite revision changed, start a new logical execution so results remain properly comparable.

## 14. Base Retry Decisions on Failure Category

Not every error warrants retrying. Retries fit best for transient errors backed by evidence where operations can be repeated safely.

| Failure category | Retry? | Conditions |
|---|---|---|
| Temporary dependency unavailability | Possibly | Dependency recovered and data can be reset |
| Network timeout | Conditional | Verify whether the request may already have processed |
| HTTP 429 | Possibly | Honor `Retry-After` and overall deadline |
| Transient HTTP 5xx | Conditional | Side effects and idempotency have been assessed |
| Assertion mismatch | Usually no | Retry only under an explicit flaky-investigation policy |
| Deterministic validation/4xx error | No | Fix input or test expectations |
| Authentication/authorization error | Not automatically | Check credentials, scopes, and configuration |
| Test data collision | Never blindly | Isolate or generate a valid namespace |
| Runner crash/lost | Rerun possible | Preserve incomplete state and check side effects |
| Cleanup failure | Do not re-run immediately | Handle leftover resources first |

Failure categories must follow evidence rather than exception names alone. A `SocketTimeoutException` can happen before the server receives the request or after the server committed side effects while the response dropped.

## 15. Limiting Retry Counts and Total Time

A retry policy should constrain:

- Maximum attempts.
- Overall deadline for the entire logical execution.
- Wait duration between attempts.
- Backoff and jitter.
- Per-attempt timeout.
- Maximum time spent on diagnostics and cleanup.

Policy example:

~~~yaml
retry:
  max_attempts: 3
  retryable_categories:
    - DEPENDENCY_TIMEOUT
    - TRANSIENT_NETWORK
    - HTTP_429
  backoff:
    initial_ms: 500
    multiplier: 2
    max_ms: 4000
    jitter: true
  execution_deadline_ms: 90000
  preserve_first_failure: true
  preserve_all_attempt_artifacts: true
~~~

In this example, `max_attempts` includes the initial attempt. An execution runs at most three times, not one initial attempt plus three retries. Document this convention explicitly in the policy so operators do not misinterpret it.

The overall deadline covers attempt execution, artifact collection, cleanup, and backoff if those fall inside the execution budget. Never give each attempt its own timeout while allowing the retry sequence to stretch without end.

## 16. Backoff and Jitter

If many tests retry immediately after an outage, they can trigger a traffic spike against a recovering dependency. Exponential backoff spaces out intervals between attempts; jitter adds variation to spread requests.

Example:

~~~text
attempt 1 fails
wait about 500 ms
attempt 2 fails
wait about 1000 ms plus/minus jitter
attempt 3 starts if deadline and policy allow
~~~

Actual parameters must align with SLAs, `Retry-After`, and the overall deadline. When a server sends `Retry-After`, the policy must honor it within configured limits.

Never use backoff to mask persistent bugs or enable unlimited retries. If the dependency does not recover before the deadline, terminate the execution with an explicit status and preserve evidence.

## 17. Timeouts and Undetermined Outcomes

A timeout does not always mean the operation failed. The client may stop waiting while the server is still processing or has already committed data.

On timeout:

1. Record the timeout phase: connect, response, async operation, test framework, or cleanup.
2. Save request ID, correlation ID, operation ID, and idempotency key.
3. Verify whether the server received or processed the request.
4. If an operation status endpoint exists, query status before re-issuing commands.
5. If outcome cannot be determined, mark the attempt `TIMED_OUT` or `OUTCOME_UNKNOWN`.
6. Retry only when side effects are controlled and policy allows.

Never flatten timeouts into a generic `FAILED` and blindly retry every request. A POST processed by the server whose response dropped can create duplicate records if retried with a fresh idempotency key.

## 18. Do Not Let a Timed-Out Attempt Run Concurrently with a Retry

A serious hazard occurs when an old attempt times out in the runner while its thread/process or server-side request keeps running. If a new attempt begins right away, two attempts can concurrently mutate the database, queue, or test resources.

Before retrying:

- Cancel the old task or process if possible.
- Wait for cancellation confirmation or lease expiration of the old attempt.
- Close the old attempt's connections/subscriptions.
- Check server-side operation status by operation ID.
- Use a separate attempt namespace if data can be isolated.
- Use fencing/versioning to stop the old attempt from writing after a new attempt begins, if supported.

If you cannot prove the old attempt stopped, do not launch a side-effecting retry against the same resources. Mark the execution `inconclusive` or needing investigation. Client-side timeout alone does not prove server-side workers stopped.

## 19. Idempotency and Data Across Attempts

Retrying write operations requires understanding idempotency. For the same business intent, keep the idempotency key stable if supported by the API. Creating a new key on every retry can cause the server to create multiple resources.

Distinguish two identifiers:

- Logical operation key: stable across retries of the same business action.
- Attempt resource namespace: dedicated per attempt for storing logs, screenshots, reports, and diagnostic data.

Test data can be reused or freshly created depending on the goal:

| Case | Data strategy |
|---|---|
| Replay same failure with identical state | Keep the same fixture/seed and saved namespace |
| Retry an idempotent operation | Preserve logical idempotency key |
| Test needs a clean environment | Create a new attempt namespace and link it to the execution |
| Prior attempt created unclear side effects | Query and reconcile before re-creating |
| Cleanup incomplete | Hold retries until residue is resolved |

Never delete the first attempt's data before collecting artifacts and checking side effects. If a new attempt uses fresh data, state so clearly in the report so readers do not mistake the two runs for identical conditions.

## 20. Classifying Flaky Tests Without Erasing Initial Signals

A test passing on retry may be classified as `passed-after-retry` or `flaky-candidate`. Do not automatically label every pass-after-retry as confirmed flaky; examine failure categories, multi-run history, and environmental changes.

Useful classifications:

- **Stable pass:** initial attempt passed.
- **Stable fail:** initial attempt failed and no retries ran or all retries failed.
- **Passed after retry:** initial attempt failed, a subsequent attempt passed.
- **Flaky confirmed:** evidence shows non-deterministic outcomes under equivalent conditions.
- **Infrastructure transient:** failure tied to a confirmed transient infrastructure fault.
- **Inconclusive:** insufficient evidence due to lost runner or unknown outcome.
- **Retry exhausted:** attempt limit spent without passing.

Keep classification separate from individual attempt results. An attempt remains `FAILED` even if the execution is later classified `PASSED_AFTER_RETRY`. This lets dashboards show final status while measuring stability accurately.

## 21. Reporting Both First and Final Results

Reports should display at minimum:

- First attempt result.
- Final/aggregate result.
- Attempt count.
- Retry reason and policy.
- Total duration and per-attempt durations.
- First failure category and latest error.
- Per-attempt artifact links.
- Flaky classification or investigation status.
- Cleanup status per attempt.

Example display table:

| Attempt | Outcome | Duration | Reason |
|---|---|---:|---|
| 1 | `TIMED_OUT` | 30 s | Dependency timeout |
| 2 | `FAILED` | 8 s | Assertion mismatch |
| 3 | `PASSED` | 7 s | Final retry succeeded |

Here the execution summary is `PASSED_AFTER_RETRY`, yet the test had two failed attempts and requires investigation. Never render this simply as a green `PASS` omitting retry details.

## 22. Aggregating JUnit XML and CI Reports

Many test frameworks emit a JUnit XML report per execution. This format lacks a single universal standard for representing retries and their history. If retries overwrite earlier XML files, initial results vanish.

Safe organization:

1. Write each attempt's report to a separate path.
2. Preserve original framework report files.
3. Generate an attempt manifest containing execution ID, attempt ID, and report paths.
4. Build a separate aggregated report with explicit rules for final status and retry history.
5. Never delete the first report when creating the summary report.
6. Use always-run conditions on artifact upload steps even when tests fail or time out.

If exporting a single aggregated JUnit XML for CI, embed retry notes inside properties, `system-out`, or structures supported by your CI tool. Keep the attempt manifest as the complete source of truth since one XML file may not capture all history.

## 23. Analyzing Retry Trends

Attempt history enables tracking stability across builds and environments.

Key metrics:

| Metric | Interpretation |
|---|---|
| First-attempt pass rate | Share of logical executions passing on attempt 1 |
| Passed-after-retry rate | Share of executions passing only after at least one retry |
| Retry rate | Share of executions with more than one attempt |
| Retry exhaustion rate | Share of executions spending all attempts without passing |
| Attempts per execution | Average attempts per logical execution |
| Retry recovery rate | Share of retried executions that eventually passed |
| First-failure category distribution | Breakdown of causes for initial failures |
| Artifact completeness | Share of attempts having all required artifacts |

Define the denominator explicitly. For instance, first-attempt pass rate uses logical executions with a valid first attempt as its denominator; never count each attempt as a separate test case. If computing a pass rate from final attempts, name it differently to avoid confusion with first-attempt pass rate.

Slice trends by suite, build, worker, dependency, and environment. A sudden jump in retry rate may signal degrading infrastructure even while final pass rates remain high.

## 24. Artifact Retention and Protection

Attempt history and artifacts grow rapidly under heavy retries. Apply retention policies matched to investigation needs and artifact contents.

Principles:

- Retain full attempt history as long as needed for trend analysis and audits.
- Retain artifacts from initial failures and flaky-classified executions longer.
- Shorten retention on artifacts for stable passes while keeping metadata.
- Redact tokens, cookies, passwords, personal data, and sensitive payloads.
- Scope artifact access permissions to authorized investigation teams.
- Store checksums or manifests if tamper verification is needed.
- Never save raw secrets merely to aid replay.
- Record clearly when artifacts have expired or failed to upload.

When expiring artifacts per retention rules, keep attempt metadata. Replace artifact references with an expired status so history still records that the event occurred.

## 25. Manual Retries and Recording Decision Makers

Manual retries must be distinguished from automatic retries. Record:

- Actor or role requesting the retry.
- Timestamp and reason.
- Source attempt chosen for retry.
- Whether build/commit stayed identical or changed.
- Any policy overrides.
- Decision regarding data reuse vs. a fresh namespace.

If an operator changes the commit or configuration before re-running, that is a new execution rather than a retry under identical conditions. Link the new execution to the prior one via `rerun_of` or `investigation_reference` to preserve historical lineage.

Never delete old attempts or alter original outcomes to reflect subsequent manual decisions.

## 26. Example Retry Orchestrator

The Java example below illustrates appending attempt records while preserving the initial outcome. The store, runner, and policy interfaces represent project components:

~~~java
public final class RetryCoordinator {
    private final AttemptStore attemptStore;
    private final ExecutionStore executionStore;
    private final RetryPolicy retryPolicy;
    private final AttemptRunner runner;

    public RetryCoordinator(
            AttemptStore attemptStore,
            ExecutionStore executionStore,
            RetryPolicy retryPolicy,
            AttemptRunner runner) {
        this.attemptStore = attemptStore;
        this.executionStore = executionStore;
        this.retryPolicy = retryPolicy;
        this.runner = runner;
    }

    public ExecutionSummary execute(ExecutionRequest request) {
        ExecutionSummary summary =
            executionStore.createIfAbsent(request.executionId());

        int nextAttempt = summary.attemptCount() + 1;

        while (true) {
            AttemptResult result = runner.run(
                request,
                nextAttempt
            );

            AttemptRecord record = AttemptRecord.from(
                request,
                nextAttempt,
                result
            );

            attemptStore.append(record);

            summary = executionStore.recordAttempt(
                request.executionId(),
                record
            );

            if (result.isPassed()) {
                return summary;
            }

            RetryDecision decision = retryPolicy.evaluate(
                request,
                record,
                summary
            );

            executionStore.recordRetryDecision(
                request.executionId(),
                decision
            );

            if (!decision.allowed()) {
                return executionStore.markExhaustedOrFailed(
                    request.executionId(),
                    decision.reason()
                );
            }

            nextAttempt++;
        }
    }
}
~~~

This is orchestration pseudocode omitting deadlines, backoff, cancellation, and diagnostics. In production implementations, the runner must ensure the prior attempt ended or is isolated before starting the next. `attemptStore.append` should enforce unique constraints on attempt ID and attempt number; `executionStore.recordAttempt` must keep `first_attempt_id` immutable.

If the process crashes after appending an attempt but before updating the summary, rebuild the summary from attempt history or update atomically via transaction/outbox. Never launch a new attempt using a stale summary if the store already recorded the latest attempt.

## 27. Example Retry Policy and Retry Decision Record

A retry decision must carry auditable reasoning:

~~~json
{
  "decision_id": "DEC-EXE014-01",
  "execution_id": "EXE-RUN120-TCORDER014",
  "source_attempt_id": "ATT-EXE014-01",
  "allowed": true,
  "reason": "DEPENDENCY_TIMEOUT",
  "policy_version": "retry-policy-v3",
  "attempt_limit": 3,
  "attempts_used": 1,
  "remaining_deadline_ms": 48000,
  "decided_at": "2026-12-11T09:10:31Z"
}
~~~

Do not log only `retry_allowed=true`. Store the category, policy version, and active limits at decision time. If the policy changes later, investigators still see why the second attempt was permitted.

## 28. When a Retry Passes Yet the First Failure Needs a Defect

Not every fail-then-pass requires a product defect. Still, initial failures should never be ignored.

Create or link a defect when:

- The first failure reveals a reproducible functional bug.
- Flaky behavior frequently disrupts users or pipelines.
- Dependencies or test infrastructure miss SLOs.
- Race conditions or data leakage surface during parallel runs.
- Retries mask a severe error or wrong side effect.
- First-attempt failure rate climbs after a change.

Defect records should cite specific execution and attempt IDs, especially attempt 1. If a defect already exists, attach the new execution as evidence instead of filing duplicates.

## 29. Common Pitfalls

**Saving only the final outcome:** loses the initial failure and skews stability metrics. Keep attempt history immutable.

**Retries overwriting `test-report.xml`:** old artifacts disappear. Use separate directories per attempt.

**Counting each attempt as a separate test case:** corrupts pass-rate denominators. Compute metrics per logical execution.

**Labeling every pass-after-retry as flaky:** it could be a confirmed transient infra outage or data glitch. Classify using evidence and history.

**Unconditionally retrying assertion failures:** slows pipelines and masks product bugs. Retry strictly by failure category and policy.

**Generating a new idempotency key per retry:** creates duplicate side effects. Keep the key stable for the same business intent.

**Retrying while a timed-out attempt still runs:** two attempts mutate shared resources. Confirm cancellation or isolate first.

**Not saving retry decisions:** hides why the system retried. Record policy version, reason, and actor.

**Using a new build inside the same retry chain:** conditions are no longer identical. Start a new execution linked via `rerun_of`.

**Deleting artifacts after a passing retry:** discards evidence of the initial fault. Apply distinct retention for failure artifacts.

**Letting cleanup errors mask test failures:** hides root causes. Keep test errors primary and log teardown errors separately.

**Leaving total time unbounded:** retries stretch pipelines endlessly. Enforce max attempts and execution deadlines.

## 30. Checklist for Preserving First-Attempt Results and Retry History

**Before running**

- [ ] Generate run ID, test case ID, and logical execution ID.
- [ ] Enforce unique attempt IDs and attempt numbers.
- [ ] Define separate schemas for attempt history and execution summary.
- [ ] Configure retryable failure categories and max attempts.
- [ ] Set total deadline, per-attempt timeout, and backoff.
- [ ] Specify mandatory artifacts for initial and retry attempts.
- [ ] Define idempotency keys and test-data isolation rules.
- [ ] Set retention, redaction, and artifact access controls.

**After each attempt**

- [ ] Save result, exception, stack trace, and failure category.
- [ ] Collect logs, reports, screenshots, and dependency states.
- [ ] Append a new attempt record without overwriting prior records.
- [ ] Keep `first_attempt_id` and first failure immutable.
- [ ] Record cleanup outcome and remaining resources.
- [ ] Create a retry decision with reason and policy version.
- [ ] Confirm the old attempt stopped or was isolated before retrying.

**When summarizing execution**

- [ ] Display first result and final result separately.
- [ ] Display attempt count and complete history.
- [ ] Distinguish `passed-after-retry` from `stable pass`.
- [ ] Retain per-attempt artifact links.
- [ ] Calculate first-attempt pass rate per logical execution.
- [ ] Link defects to exact attempt IDs.
- [ ] Explicitly note if outcomes are inconclusive or artifacts missing.

**After the run**

- [ ] Verify manifests and artifacts were persisted.
- [ ] Check no retries exceeded max attempts or deadlines.
- [ ] Verify no duplicate side effects occurred from retries.
- [ ] Retain attempt metadata even after artifacts expire.
- [ ] Monitor retry rate, recovery rate, and failure categories.
- [ ] Review tests with `passed-after-retry` to address flakiness.

## 31. Operational Principles

Preserving initial results alongside full retry history requires following these principles:

1. **Each attempt is a separate record:** never overwrite prior outcomes or artifacts.
2. **Separate execution from attempt:** one logical execution can span multiple attempts.
3. **Preserve the first failure:** persist exceptions, stack traces, timestamps, and diagnostics before retrying.
4. **Retry with justification:** log failure category, policy version, actor, and decision.
5. **Bound retries:** enforce max attempts, backoff, and total deadlines.
6. **Control side effects:** verify timeout outcomes, idempotency, and cleanup before re-running.
7. **Prevent overlapping attempts:** confirm old attempts stopped or isolate resources.
8. **Report two results:** display first result and aggregate/final result separately.
9. **Measure stability:** distinguish stable pass, passed-after-retry, flaky, and inconclusive.
10. **Retain evidence safely:** isolate artifacts per attempt, redact sensitive data, and enforce clear retention.

When each run is stored as an individual event and the execution summary simply aggregates history, teams can see how tests failed before passing, whether retries are genuinely needed or masking bugs, and which changes degraded stability. Retries become diagnostic data for improving the suite rather than a way to erase traces of the first failure.
