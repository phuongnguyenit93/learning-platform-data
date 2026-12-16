# Time to Triage, Test Repair Time, and Defect Confirmation Time

In test operations, a test failure appearing does not mean the team has understood the error, fixed the test, or confirmed a product defect. These three stages have different cadences and endpoints. If the team only measures total time from when a pipeline turns red to when it turns green, they will not know whether time is being lost in triage, waiting for an assignee, repairing the test, or confirming the defect.

The three metrics to track separately are **time to triage**, **test repair time**, and **defect confirmation time**. They help evaluate process responsiveness, find where work queues up, distinguish test defects from product defects, and drive quality improvements with evidence. For comparisons to be meaningful, start events, end events, waiting-state handling, and denominators must first be clearly defined for each metric.

## 1. Three Clocks Answering Three Different Questions

| Metric | Operational question | Time span to measure |
|---|---|---|
| Time to triage | How long does it take from when a failure is detected until the team classifies it and decides the next step? | Failure detected → triage completed |
| Test repair time | How long does it take from when a test issue is accepted for work until the fix is verified stable? | Test debt/defect ready → fix verified |
| Defect confirmation time | How long does it take from receiving a sufficiently detailed report until the defect is confirmed or rejected? | Valid defect report → confirmed/rejected |

The three clocks may be related, but they should not be collapsed into one metric. A failure can be triaged quickly, identified as a product defect, and confirmed shortly thereafter, while repairing the test harness to reproduce it reliably takes several days. In another case, the test may be fixed quickly while the initial defect report takes longer to confirm because it only occurs on one version or data type.

Definitions must be standardized across the team before putting numbers on dashboards. If each team chooses its own start and end milestones, cross-team comparisons will be untrustworthy.

## 2. What Is Time to Triage?

Triage is the process of receiving a failure, inspecting initial evidence, classifying likely causes, assessing impact, assigning an owner, and deciding the next action.

For CI failures, it can be defined as:

```text
triage_time = triage_completed_at - failure_detected_at
```

**Start:** the timestamp when the system records the first failure of a test or quality check in a Test Run. Use the original event timestamp, not when an on-call engineer happens to open the dashboard.

**End:** the timestamp when the minimum required fields are populated:
- Failure has a preliminary classification: product defect, test defect, environment/infrastructure, flaky/unknown, or duplicate.
- Initial priority/severity is determined.
- An owner or responsible team is assigned.
- Next action is recorded, e.g., reproduce, fix test, check dependency, or file defect.
- Evidence and Test Run ID are linked.

Transition to "triaged" only when the above information is reviewable. Merely assigning a ticket without classifying it should not count as triage completed.

### 2.1. Distinguishing Time to Acknowledge from Time to Triage

Two additional milestones can be tracked:
- **Time to acknowledge:** from failure detected until the responder confirms receipt.
- **Time to triage:** from failure detected until classification, owner, and next action are set.

Time to acknowledge is useful for CI on-call or support rotations. Time to triage measures classification and routing quality. Tracking only initial response time can allow teams to respond quickly while leaving failures ununderstood for hours.

### 2.2. Common Triage Steps

1. Confirm the failure belongs to the right test/run and is not a missing report.
2. Read the assertion, exception, stack trace, and latest logs.
3. Check first-attempt results, retries, and test history.
4. Correlate source revision, seed, order, worker, and environment.
5. Classify the preliminary cause.
6. Assess impact and urgency.
7. Assign owner, link issue, and record next action.
8. Mark triage complete with a timestamp.

You do not need to wait until root cause is found to complete triage. Triage can conclude with "unknown, more evidence needed" as long as the owner and next investigation step are clear. Root cause analysis is subsequent work and can have its own clock.

## 3. What Is Test Repair Time?

Test repair time measures the time required to resolve an issue in test code, fixtures, test data, the test harness, or test configuration and verify that the change meets its goal.

A suitable cycle-time definition for a backlog:

```text
test_repair_time = fix_verified_at - ready_for_work_at
```

**Start:** when the test debt/defect has been triaged, has a clear enough scope, and enters the ready-for-work state. Use this milestone to include backlog wait time, since waiting also affects test suite maintainability.

**End:** when the fix has been merged or integrated per workflow, the test executes under target conditions, and acceptance criteria are verified. For flaky tests, a single pass is usually insufficient; a repeated-run protocol or conditions matching the failure history are required.

Eligible items include:
- Fixing incorrect or missing assertions.
- Isolating fixtures/test data.
- Fixing race conditions or synchronization.
- Replacing fixed sleeps with deadline-bounded wait conditions.
- Updating tests due to API/schema changes.
- Fixing the test harness, plugins, or test discovery.
- Improving logs/evidence so test failures are analyzable.

Do not count product code fixes as test repair time. If a work item contains both a product fix and a test fix, split subtasks or track two workstreams so metrics do not mix.

### 3.1. Separating Lead Time, Active Work Time, and Verification Time

A single total number does not show what caused work to drag out. Also record:
- **Queue time:** from ready for work to work started.
- **Active repair time:** sum of intervals when someone is actively working, if time-tracking data is reliable.
- **Review time:** from pull request opened to reviewed/approved.
- **Build/test wait time:** time spent waiting on CI or dependencies.
- **Verification time:** from fix ready for verification until acceptance criteria pass.
- **Total repair cycle time:** from ready for work to verified.

Example:

```text
queue_time = work_started_at - ready_for_work_at
active_time = sum(active_work_intervals)
verification_time = fix_verified_at - fix_ready_for_verification_at
repair_cycle_time = fix_verified_at - ready_for_work_at
```

Active time is often hard to measure accurately because engineers switch context or handle multiple tasks. If time-tracking data is unreliable, do not present active time as a precise measurement. Cycle time derived from system events is usually more stable and auditable.

### 3.2. When Is a Test Considered Repaired?

Criteria should vary by debt type:
- Deterministic test: test passes and assertions verify the right behavior.
- Flaky test: root cause is resolved, test passes the repetition protocol under target conditions, and first-attempt failure rate is monitored.
- Fixture isolation: test has its own namespace, cleans up safely, and runs in parallel as targeted.
- Runtime: duration decreases relative to the defined baseline without dropping important coverage.
- Test discovery: test is discovered and executed properly in the target pipeline.
- Evidence: reports, logs, and metadata are stored sufficiently for traceability.

"Code merged" does not automatically mean the test is fixed. If CI has not run or acceptance criteria have not been met, the item remains in verification pending.

## 4. What Is Defect Confirmation Time?

Defect confirmation time measures the duration from when the team receives a defect report with minimum sufficient information until an evidence-based decision is recorded: the defect is confirmed, rejected, or reclassified.

```text
defect_confirmation_time = decision_at - valid_reported_at
```

**Start:** when the defect report contains enough data for initial investigation, such as affected version/build, expected vs. actual behavior, reproduction steps, or equivalent evidence. If the initial report lacks details, track the wait for additional information separately; do not silently alter the original report timestamp.

**End:** when a responsible party records a decision:
- Confirmed: evidence shows the defect exists in the stated version/scope.
- Rejected: cannot be reproduced and sufficient evidence exists to reject per process.
- Duplicate: linked to another confirmed defect.
- Not a defect / expected behavior: behavior matches agreed requirements.
- Reclassified: issue belongs to tests, environment, configuration, or data rather than a product defect.

A ticket moving to "in progress" does not mean the defect is confirmed. A decision and supporting evidence are required.

### 4.1. Distinguishing Defect Confirmation from Fix Verification

These are two distinct milestones:

| Activity | Goal | End milestone |
|---|---|---|
| Defect confirmation | Determine whether the report reflects a product bug | Confirmed/rejected/reclassified |
| Fix verification | Verify the fix resolves the bug and introduces no regressions | Fix verified |
| Regression validation | Check related behaviors after the change | Regression scope passed or explicit exception |
| Defect closure | Complete the issue workflow per policy | Closed with evidence and release status |

Do not use defect confirmation time as a proxy for defect fix time. A defect may be confirmed in 30 minutes yet take days to fix and release.

### 4.2. Reports Lacking Sufficient Information

If a report lacks version, logs, or reproduction steps:
- Record `needs_information` and ask specifically for what is missing.
- Measure time waiting for the requester separately.
- Keep the initial report timestamp.
- Record the timestamp when sufficient details arrive to start the confirmation clock if policy uses a valid-report start.
- Also track elapsed time from initial report to decision so the reporter's experience is not hidden.

Publish explicitly whether dashboards use `reported_at` or `valid_reported_at`. The two approaches answer two different questions: end-to-end reporter experience versus confirmation speed once sufficient data exists.

## 5. Standardizing Events and Timestamps

The three metrics can only be calculated accurately when the system logs events consistently. A minimal event record includes:
- Entity ID: Test Run ID, Failure ID, Test Debt ID, or Defect ID.
- Event type: detected, acknowledged, triage completed, ready, work started, fix ready, verified, confirmed/rejected.
- Event timestamp.
- Actor/service emitting the event.
- Source system.
- Branch, commit, release, and environment where applicable.
- Severity/category and owner at the time of the event.
- Correlation ID linking CI runs, issue tracker, and test reports.

### 5.1. Illustrative Event Model

```yaml
failure:
  failure_id: FAIL-8421
  test_run_id: run-2026-12011
  detected_at: "2026-12-11T02:10:00Z"
  acknowledged_at: "2026-12-11T02:18:00Z"
  triage_completed_at: "2026-12-11T02:42:00Z"
  classification: test_defect
  owner: team-checkout
  next_action: isolate_shared_fixture

test_repair:
  debt_id: TD-014
  ready_for_work_at: "2026-12-11T03:00:00Z"
  work_started_at: "2026-12-11T04:00:00Z"
  fix_ready_for_verification_at: "2026-12-12T01:00:00Z"
  fix_verified_at: "2026-12-12T03:30:00Z"

defect:
  defect_id: BUG-4812
  valid_reported_at: "2026-12-11T05:00:00Z"
  decision_at: "2026-12-11T09:15:00Z"
  decision: confirmed
```

Values are illustrative only. Actual events should be append-only or keep an audit history; never overwrite old timestamps when a ticket is reopened.

### 5.2. Using UTC and Handling Clock Skew

Store timestamps in UTC and display in the viewer's timezone. If CI runners, issue trackers, and services use different clocks, clock drift can produce negative or inaccurate durations.

Mitigations:
- Synchronize clocks across runners and services using the infrastructure's standard time mechanism.
- Store source timestamps and ingestion timestamps when events pass through queues.
- Check for negative durations or out-of-order events.
- Prefer timestamps emitted by the system that owns the lifecycle.
- Use monotonic clocks for in-process durations where appropriate; use UTC event timestamps to correlate across systems.
- Never compute durations by subtracting rounded display timestamps.

If a reliable clock cannot be determined, mark the measurement invalid instead of silently substituting the current time.

## 6. State Rules and Waiting Time

A workflow can have the following states:

```mermaid
flowchart LR
    D[Failure detected] --> A[Acknowledged]
    A --> T[Triage completed]
    T --> C{Classification}
    C -->|Test defect| R[Ready for repair]
    C -->|Product defect| V[Defect confirmation]
    C -->|Environment| E[Infrastructure investigation]
    R --> W[Repair work]
    W --> F[Fix ready]
    F --> Q[Verification]
    Q -->|Pass| X[Resolved]
    Q -->|Fail| W
```

Define how to count when an item is blocked:
- **Waiting on reporter:** record time spent waiting for extra info separately.
- **Waiting on dependency/infrastructure:** record blocked duration and reason.
- **Waiting on review:** remains inside cycle time if the goal is lead time.
- **Waiting on CI:** remains inside repair cycle time, broken out as build/test wait.
- **Approved pause:** exclude from business-hours metrics only if specified by policy.
- **Reopen:** preserve initial cycle history and start a new cycle; report both initial cycle and latest cycle when needed.

Do not stop the clock merely because a ticket moves to "blocked". For end-to-end lead time, waiting time is part of the experience and cost. You can publish active time or controllable time additionally, provided exclusion rules are stated explicitly.

## 7. Choosing Time Units and Working Calendars

Two common approaches exist:
- **Elapsed/calendar time:** real elapsed time, including nights, weekends, and holidays.
- **Business time:** time within defined working hours according to the team's timezone and holiday calendar.

Elapsed time suits continuous CI, release readiness, and systems requiring response around the clock. Business time suits workflows with dedicated shifts or business-hours SLAs.

For example, a failure occurs Friday evening and is triaged Monday morning:
- Elapsed time includes the whole weekend.
- Business time may count only working hours starting from the next shift, depending on the published calendar.

Do not compare one team's calendar-time metrics against another team's business-time metrics. Store calendar type, timezone, holiday schedule, and pause policy alongside the dashboard.

## 8. Calculating Metrics Correctly

### 8.1. Calculating individual durations

Example:
- Failure detected: 09:00.
- Triage completed: 10:30.
- Test repair ready: 11:00 Monday.
- Fix verified: 15:00 Tuesday.
- Valid defect report: 08:00.
- Defect confirmed: 12:00.

Results:
- Time to triage = 1 hour 30 minutes.
- Test repair cycle time = 28 elapsed hours if the two milestones are exactly 28 hours apart.
- Defect confirmation time = 4 hours.

These numbers only illustrate the math. In real reporting, use full timestamps and the agreed calendar/business-time rules.

### 8.2. Median and percentiles

Do not use average alone. A few unusually prolonged tickets can spike the mean and hide the majority of work.

Report:
- **Median/P50:** half of items finish at or faster than this value.
- **P75:** reflects items taking longer than typical.
- **P90/P95:** reveals the tail and slow cases.
- **Mean:** useful for estimating total cost, though sensitive to outliers.
- **Count/sample size:** number of items included in the calculation.

For example, if P50 triage is 25 minutes while P90 is 6 hours, most failures are triaged quickly while a small subset waits a long time. Inspect by severity, hour detected, owner, and dependency to find the cause.

### 8.3. Distinguishing completed cohorts from open-item aging

If only closed items are measured, the slowest items may remain excluded from the sample, making metrics look artificially good. Therefore, publish both:
- Cycle time of completed cohorts.
- Aging of currently open items.
- Count of items waiting in each state.
- Percentage of items exceeding SLA/SLO.
- Count of reopened items.

Never assign a final duration to an unfinished item. For open items, report age up to the snapshot timestamp along with current state.

## 9. Segmenting to Find Bottlenecks

A single organization-wide figure is rarely actionable. Segment by:
- Severity/priority.
- Failure type: product, test, environment, flaky, unknown.
- Test layer: unit, component, integration, UI, end-to-end.
- Component/module/service.
- Owning team and support rotation.
- Branch/release line.
- CI runner, OS, JDK/browser.
- Hour/day detected.
- Whether retried/quarantined.
- New vs. reopened.
- Related dependencies.

Do not compare teams with different workloads without checking severity mix and work type. A team handling many severe defects may have a higher median despite strong operational efficiency.

### 9.1. Example breakdown by failure type

| Group | Median triage | P90 triage | Interpretation to check |
|---|---:|---:|---|
| Unit test failure | 12 minutes | 40 minutes | Can be classified quickly thanks to clear logs |
| UI flaky failure | 55 minutes | 5 hours | May lack browser traces or an owner |
| Environment failure | 35 minutes | 8 hours | May depend on the platform team |
| Product defect report | 1 hour | 1 day | May lack reproduction steps or version |

Numbers are hypothetical illustrations. Do not use this example table as a default benchmark; every organization needs to build baselines from its own data.

## 10. Setting SLIs/SLOs and Operational Thresholds

An SLI measures service/process quality; an SLO is an internal target for that indicator. There is no single universal threshold for triage or test repair. Thresholds should reflect severity, on-call schedules, criticality, and team capacity.

Illustrative SLO examples:
- 90% of critical suite failures are triaged within 60 elapsed minutes.
- 90% of P1 test defects have verified fixes within 2 business days.
- 90% of sufficiently detailed defect reports are confirmed or classified within 1 business day.

These thresholds are not universal standards. Start with a baseline, standardize measurement, and then set achievable improvement targets. Separate SLOs can be set by severity and failure type.

### 10.1. SLOs by priority level

| Level | Triage | Test repair | Defect confirmation |
|---|---|---|---|
| Critical/P0 | Respond per on-call policy | Prioritize continuously until mitigated/fixed | Confirm rapidly to decide containment |
| High/P1 | Within published short response window | Prioritize in sprint or hotfix | Prioritize reproduction and identifying affected versions |
| Medium/P2 | On regular triage schedule | Plan by risk/effort | Confirm per team SLA |
| Low/P3 | During backlog review | Bundle into maintenance | Can be handled in batches |

This table is an organizational framework, not fixed hour limits. For P0, use appropriate incident/on-call procedures rather than waiting for standard SLAs.

### 10.2. Tracking SLO attainment and breaches

A simple formula:

```text
SLO_attainment =
    completed_items_within_target
    / eligible_completed_items
    * 100
```

Also report the count of open items already past target and the sample size. Measuring only completed items requires checking open-item aging so unfinished work is not overlooked.

## 11. Operational Dashboard for the Three Metrics

A dashboard should feature three dedicated sections plus a combined overview.

**Triage**
- Median/P90 time to triage.
- Time to acknowledge.
- Untriaged failures and their age.
- Percentage triaged within SLO.
- Unassigned classifications and owners.

**Test repair**
- Median/P90 repair cycle time.
- Queue time, review time, verification time.
- Open test debt and backlog age.
- First-attempt failure rate before/after fix.
- Reopens and fix verification failures.
- Quarantined test count and quarantine age.

**Defect confirmation**
- Median/P90 confirmation time.
- Reports waiting for information.
- Confirmed/rejected/duplicate/reclassified breakdown.
- Defects by severity and component.
- Time from initial report to decision.
- Defects reopened after confirmation.

The combined overview can display volume, weekly/release trends, and SLO attainment. Avoid ranking teams solely by median when workloads, severities, and complexity differ.

## 12. Data Sources and Stitching Across Systems

Timestamps often reside across multiple systems:
- CI provider: run created, job started, test failed, retry, artifact uploaded.
- Test report: test ID, start/end, failure signature.
- Issue tracker: created, accepted, triaged, assigned, ready, in progress, resolved, reopened.
- Git provider: pull request opened, reviewed, approved, merged.
- Test management: defect confirmation, test execution, and evidence.
- Observability: service incidents, dependency degradation, traces, and logs.
- Release system: patch candidates, validation, approvals, and deployments.

Use correlation IDs or foreign keys to link records. Do not join tickets to runs solely by test name or nearby timestamps when multiple concurrent executions exist.

### 12.1. Minimum Data Contract

| Field | Meaning |
|---|---|
| failure_id | Specific failure identifier |
| test_run_id | CI run that produced the failure |
| test_id | Stable test identifier |
| detected_at | First failure timestamp |
| triage_completed_at | Triage completed |
| classification | Product/test/environment/unknown |
| debt_id | Test repair work item, if any |
| ready_for_work_at | Start of repair cycle |
| fix_verified_at | Test fix verified |
| defect_id | Reported product defect |
| valid_reported_at | Report with sufficient details |
| decision_at | Defect confirmed/rejected |
| owner/team | Responsible person or team |
| severity | Impact level |
| reopen_count | Number of times reopened |

One failure can spawn multiple work items: test repair and product defect. Do not force them into the same ID or the same duration.

## 13. Illustrative Data Queries

If event data is stored in tables with normalized timestamps, durations can be calculated with SQL. PostgreSQL example:

```sql
SELECT
    failure_id,
    EXTRACT(EPOCH FROM
        (triage_completed_at - detected_at)
    ) / 60.0 AS triage_minutes
FROM failure_metrics
WHERE detected_at IS NOT NULL
  AND triage_completed_at IS NOT NULL;
```

Calculating repair cycle time:

```sql
SELECT
    debt_id,
    EXTRACT(EPOCH FROM
        (fix_verified_at - ready_for_work_at)
    ) / 3600.0 AS repair_hours
FROM test_debt_metrics
WHERE ready_for_work_at IS NOT NULL
  AND fix_verified_at IS NOT NULL;
```

Calculating defect confirmation time:

```sql
SELECT
    defect_id,
    EXTRACT(EPOCH FROM
        (decision_at - valid_reported_at)
    ) / 3600.0 AS confirmation_hours
FROM defect_metrics
WHERE valid_reported_at IS NOT NULL
  AND decision_at IS NOT NULL;
```

These queries illustrate calculations, not a standard schema. Before using them, check for nulls, out-of-order timestamps, timezones, duplicate events, reopens, and pause policies. Do not treat negative durations or records missing milestones as valid metrics.

### 13.1. Calculating percentiles

PostgreSQL supports ordered-set aggregates:

```sql
SELECT
    percentile_cont(0.50) WITHIN GROUP
        (ORDER BY triage_minutes) AS p50,
    percentile_cont(0.90) WITHIN GROUP
        (ORDER BY triage_minutes) AS p90,
    COUNT(*) AS sample_count
FROM (
    SELECT EXTRACT(EPOCH FROM
        (triage_completed_at - detected_at)
    ) / 60.0 AS triage_minutes
    FROM failure_metrics
    WHERE detected_at IS NOT NULL
      AND triage_completed_at IS NOT NULL
) AS durations;
```

Compute percentiles over completed cohorts and publish sample counts. If comparing by severity or failure type, add a group dimension while avoiding too many groups with tiny samples.

## 14. End-to-End Example from CI Failure to Defect Confirmation

An integration test fails on a release candidate:
- 09:10 CI records the first-attempt failure.
- 09:18 on-call acknowledges the alert.
- 09:42 triage concludes it is likely a product defect and assigns an owner.
- 10:05 defect report has complete version, request ID, and reproduction steps.
- 12:20 the team confirms the bug exists on the release candidate.
- 13:00 a secondary test assertion is identified as needing repair.
- Next day 11:00 the test fix is merged and passes repeated verification.

Calculations:
- Time to acknowledge = 8 minutes.
- Time to triage = 32 minutes.
- Defect confirmation time = 2 hours 15 minutes (from 10:05 to 12:20).
- Test repair cycle time depends on the `ready_for_work_at` recorded for the test assertion; do not arbitrarily take 13:00 if the item had not yet been triaged/marked ready.
- Defect fix time is a different metric and requires its own milestones if tracked.

This example demonstrates why when CI turns green cannot substitute for all three metrics. Each workflow has its own entity, owner, and events.

## 15. Interpreting Figures to Improve Workflows

When metrics degrade, locate the bottleneck in each span:
- Long triage: missing logs, missing owner rotation, insufficient report context, noisy alert queues, or unclear classifications.
- Long repair cycle: low backlog priority, cross-team dependencies, slow reviews, slow CI feedback, or vague acceptance criteria.
- Long confirmation: missing reproduction, unknown affected version, unstable environments, or requirement debates.
- Good P50 but bad P90: a subset of cases with special conditions or missing owners.
- Metric drops while reopens rise: items may be closed prematurely or insufficiently verified.
- Fast triage but rising repair: the team classifies quickly but lacks capacity to fix.
- Fast confirmation but rising rejections: confirmation criteria may be hasty or report intake quality is poor.

Metrics are prompts to ask questions, not self-contained root causes. Combine interviews with practitioners, ticket history, logs, and sample reviews before changing workflows.

## 16. Preventing Metric Gaming and Perverse Incentives

A single metric can encourage unintended behaviors:
- Closing triage early by assigning an owner without classifying.
- Marking reports `needs_information` just to stop the clock.
- Closing test debt immediately upon merge without verifying.
- Splitting one defect into many small tickets to lower cycle time.
- Measuring only completed items and ignoring aging backlogs.
- Downgrading severity to meet SLOs.
- Retrying until pass and recording it as success.
- Skipping ticket creation for hard-to-handle failures to make metrics look cleaner.

Countermeasures:
- Enforce mandatory events and state transitions.
- Periodically audit a sample of records.
- Report completed duration alongside open aging.
- Track reopens, retries, false positives, and defect escapes.
- Preserve raw results and first-attempt results.
- Segment by severity and failure type.
- Never use these metrics as standalone individual productivity KPIs.
- Allow correcting erroneous data with an audit trail rather than silent edits.

## 17. Periodic Metric Review Cadence

A weekly or per-release review can follow this sequence:

1. Check for missing data, negative timestamps, and broken ID mappings.
2. Review volume and sample sizes for each metric.
3. Inspect median, P90/P95, and trends over time.
4. Check open-item aging and SLO breaches.
5. Segment by severity, component, team, and failure type.
6. Pick a few slowest cases to read their full timelines.
7. Identify controllable bottlenecks.
8. Select improvement actions and owners.
9. Schedule a re-measurement period to verify impact.
10. Document definition changes if the metric contract was updated.

Do not change metric definitions mid-period without versioning them. If start/end milestones must change, record the effective date and recalculate the baseline when possible.

## 18. Sample Metric Contract

A metric contract ensures every dashboard and report uses the same definition:

```yaml
metrics:
  - name: time_to_triage
    entity: failure
    start_event: failure_detected
    end_event: triage_completed
    unit: minutes
    calendar: elapsed
    include_reopened: first_triage_cycle
    segment_by:
      - severity
      - failure_class
      - component
    report:
      - p50
      - p90
      - sample_count
      - open_aging

  - name: test_repair_cycle_time
    entity: test_debt
    start_event: ready_for_work
    end_event: fix_verified
    unit: hours
    calendar: elapsed
    report:
      - p50
      - p90
      - queue_time
      - verification_time

  - name: defect_confirmation_time
    entity: defect
    start_event: valid_reported
    end_event: confirmed_or_rejected
    unit: hours
    calendar: business
    report:
      - p50
      - p90
      - decision_breakdown
      - open_aging
```

This is an example contract. Organizations must add timezone, business calendar, pause policy, reopen policy, owner, and data source. Do not alter the semantics behind an existing metric name without bumping the version.

## 19. Implementation Checklist for the Three Metrics

**Definitions**
- [ ] Time to triage has explicit start/end events.
- [ ] Time to acknowledge is separated if needed.
- [ ] Test repair starts at ready state and ends after verification.
- [ ] Defect confirmation is separated from fix verification.
- [ ] Elapsed/business time and pause policies are published.
- [ ] Reopens and duplicates are handled consistently.

**Data**
- [ ] IDs link CI runs, tests, debt items, and defects.
- [ ] Timestamps are stored in UTC with source events.
- [ ] Clock skew, nulls, and negative durations are checked.
- [ ] First-attempt results and retries are kept separate.
- [ ] Open items are tracked via aging.
- [ ] Metrics include sample counts and cohort definitions.

**Reporting**
- [ ] Median, P90/P95, and mean (where appropriate) are reported.
- [ ] Segmentation exists for severity, component, failure type, and owner.
- [ ] SLO attainment and breaches are shown.
- [ ] Reopens, retries, skipped/quarantined items, and defect escapes serve as guardrail metrics.
- [ ] A single aggregate number is never used to rank teams with different workloads.
- [ ] Dashboards link back to tickets and original evidence.

**Improvement**
- [ ] Slowest cases are reviewed to pinpoint bottlenecks.
- [ ] Actions have owners and re-measurement cycles.
- [ ] Acceptance criteria for test repairs are verifiable.
- [ ] Metric definitions are versioned.
- [ ] Post-change results are compared against an equivalent baseline.

Time to triage, test repair time, and defect confirmation time measure three distinct parts of the testing workflow. Define clear start/end milestones, store traceable events, separate queue time from active work, and distinguish defect confirmation from fix verification. Track medians alongside P90/P95, sample sizes, and open-item aging; segment by severity and failure type to locate bottlenecks. Use metrics to improve workflow flow, never letting a single number replace inspecting evidence and evaluating quality.
