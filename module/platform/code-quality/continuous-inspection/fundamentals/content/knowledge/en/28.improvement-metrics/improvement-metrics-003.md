# Measuring Time to Feedback and Time to Resolution

Continuous inspection creates value when check results reach developers early enough for them to understand and fix issues within the right working context. A scanner that detects bugs very accurately but only returns results after hours or after code is merged increases remediation costs and makes feedback hard to act on. Similarly, a finding displayed immediately in a pull request without an owner, guidance, or handling workflow may linger unresolved for a long time.

Two metrics help observe this feedback loop: **time to feedback** and **time to resolution**. Time to feedback measures the duration from a defined work milestone until the person acting receives actionable check results. Time to resolution measures the time from when an issue is confirmed or recorded under agreed rules until the fix is properly verified and closed.

The two metrics are related but answer different questions: does the team detect and surface issues quickly; and does the team reliably bring issues to a resolved state quickly? Do not merge them into a single number, because a pipeline may return fast feedback while resolution backlogs move slowly, or a team may resolve issues quickly while waiting a long time for CI to report problems.

## 1. Defining the two primary metrics

### Time to feedback

Time to feedback is the elapsed time from a chosen starting event until the first meaningful feedback is generated and displayed to the person who needs to act.

In continuous inspection, one of the following start milestones may be chosen:

- Commit pushed to remote.
- Pull request opened or updated.
- CI job started running.
- An analysis manually requested.

The end milestone must also be clearly defined:

- Scanner completes and report is generated.
- Report is successfully imported into the quality platform.
- Finding or gate result is visible in PR/IDE/dashboard.
- Developer receives an actionable notification.

For the developer experience, the meaningful milestone is typically when results are ready and viewable by the actor, not merely when the scanner process exits. If the scanner finishes but report upload fails or PR annotations have not appeared, feedback has not truly arrived.

A common definition for PRs:

\[
T_{feedback} = t_{first\ actionable\ feedback} - t_{PR\ update}
\]

Where `first actionable feedback` is the first check result containing enough information for the developer to identify the issue, location, and next step. If measuring from commit push rather than PR update, state this explicitly so teams do not compare two metrics with different start milestones.

### Time to resolution

Time to resolution is the time from the start of a finding's lifecycle until the finding is verified as resolved according to defined criteria.

The start milestone can be:

- Finding first created by the scanner.
- Finding successfully imported and displayed to the owner.
- Finding triaged and confirmed as a real issue.
- Issue created in the work management system.

The end milestone can be:

- Fix commit merged.
- Scanner runs again and no longer detects the issue.
- Reviewer confirms remediation and issue transitions to resolved.
- Controlled exception accepted, if the organization defines that as a separate resolution.

To measure technical remediation time, prefer an end milestone with evidence, such as a successful re-analysis confirming the finding is fixed. Simply changing an issue's status to `Done` does not prove the bug was fixed. If exceptions or false positives are accepted, report them separately rather than lumping them into fixed findings.

A definition for confirmed findings:

\[
T_{resolution} = t_{verified\ fixed} - t_{confirmed\ finding}
\]

The `confirmed finding` milestone avoids counting time spent waiting to review an unverified alert. However, if you want to measure the total time from tool detection until team closure, use `first seen` as the start milestone and name the metric accordingly, e.g., `time from first seen to closure`.

## 2. Do not use one vague definition for all teams

Teams may call the same metric "time to feedback" while starting and ending on different events. That makes numbers incomparable.

| Metric | Start milestone | End milestone | Question |
|---|---|---|---|
| Commit-to-feedback | Commit pushed | Actionable result appears | How long does a developer wait after pushing? |
| PR-to-feedback | PR opened/updated | Finding or gate result visible | How quickly does a PR receive initial feedback? |
| CI analysis duration | Analysis job starts | Scanner completes | How long does the analysis tool take? |
| Report delivery latency | Report generated | Report imported and displayed successfully | Do results reach consumers? |
| Finding triage time | Finding first seen | Finding confirmed/classified | How long does the team take to understand the alert? |
| Time to resolution | Finding confirmed | Fix verified | How long does it take to resolve the issue? |
| Active remediation time | Fix work starts | Fix work finishes | How much time is actually spent on remediation? |

These metrics are not interchangeable. For example, CI analysis duration might be 4 minutes, while report delivery latency adds 3 minutes and the developer receives results after 7 minutes. Measuring only scanner runtime underestimates actual feedback time.

Write metric definitions as data contracts: name, start event, end event, timezone, pause/reopen handling, scope, unit, and exclusion rules. Include these definitions in dashboards or metric documentation so readers know what the numbers represent.

## 3. Breaking down time to feedback

Time to feedback can be broken into stages to locate bottlenecks:

1. **Queue time:** time waiting for an available runner or worker.
2. **Checkout/setup time:** time fetching source, restoring caches, and preparing toolchains.
3. **Build/test time:** time compiling or running prerequisite tests.
4. **Analysis time:** time the scanner/analyzer spends processing source and binaries.
5. **Report generation time:** time creating SARIF, XML, or other reports.
6. **Import/delivery time:** time uploading, parsing, mapping, and displaying results.
7. **Notification delay:** time from when results are ready until the developer receives notification, if applicable.

This can be expressed as:

\[
T_{feedback} = T_{queue} + T_{setup} + T_{build/test} + T_{analysis} + T_{report/import} + T_{notification}
\]

This is an operational breakdown. Some stages may run in parallel, so the sum of individual job durations does not always equal the elapsed time of the whole pipeline. When jobs run in parallel, measure the critical path or end-to-end event timestamps instead of summing job durations.

### Example

A PR is updated at 10:00. Quality check results appear at 10:08:

| Stage | Duration |
|---|---:|
| Runner queue | 1 minute 30 seconds |
| Checkout and setup | 45 seconds |
| Prerequisite build | 2 minutes |
| Static analysis | 2 minutes 15 seconds |
| Upload/import report | 1 minute |
| End-to-end time | 8 minutes |

If you optimize only the analyzer from 2 minutes 15 seconds to 1 minute, end-to-end time may drop by just 1 minute 15 seconds. If the queue regularly takes 5 minutes during peak hours, increasing runner capacity may have a larger impact.

## 4. Breaking down time to resolution

Time to resolution must also be decomposed. An issue may stay open for 10 days while the team spends only a few hours fixing it; the rest is waiting for prioritization, owner assignment, review, release, or verification.

Suggested stages:

- **Detection-to-triage:** from first seen until the finding is confirmed and classified.
- **Triage-to-assignment:** from confirmation until an owner is assigned.
- **Assignment-to-start:** from assignment until fix work actually begins.
- **Active remediation:** time spent working on the fix change.
- **Review/validation wait:** time waiting for review, CI, tests, or verification environments.
- **Deployment/verification wait:** time waiting for release/deployment or scanner re-run.

Total elapsed time can be described as:

\[
T_{resolution} = t_{verified\ fixed} - t_{confirmed\ finding}
\]

In operational reporting, elapsed time can be split into active time and waiting time if the system has reliable events. Do not infer active time from how long an issue stays in `In Progress`, because that status may remain open while the assignee works on other tasks.

### Example of finding resolution

A security finding is confirmed on Monday at 09:00 and verified fixed on Thursday at 15:00. Calendar elapsed time is 78 hours. Timeline:

| Event | Timestamp | Duration from previous event |
|---|---|---:|
| Finding confirmed | Monday 09:00 | — |
| Owner assigned | Monday 13:00 | 4 hours |
| Work started | Tuesday 09:00 | 20 hours |
| Fix PR opened | Wednesday 11:00 | 26 hours |
| Review approved | Thursday 10:00 | 23 hours |
| CI + rescan verified | Thursday 15:00 | 5 hours |

Total elapsed time is 78 hours. Looking only at active work logs, the team might record 12 work hours. Both numbers are useful but measure two different things. Do not call 12 hours "time to resolution" if the metric is defined by elapsed time.

## 5. Choosing start and end milestones by finding type

Not all findings follow the same workflow. A style rule may be fixed immediately in the PR; a vulnerability may require security review and release; an architectural debt item may span multiple milestones.

| Issue type | Suggested start milestone | Suggested end milestone |
|---|---|---|
| New finding on PR | Finding created/first displayed | Fix verified in PR or post-merge scan per policy |
| Confirmed bug | Time triage confirms bug | Regression test and re-check confirm fixed |
| Vulnerability | Time confirmed/entered into remediation SLA | Fix or mitigation verified per security policy |
| False positive | Time finding reviewed | False positive decision approved and audit-logged |
| Accepted risk | Time risk acceptance requested | Decision approved; track expiry/review separately |
| Technical debt item | Time debt item accepted into backlog | Acceptance criteria of debt item met and reviewed |
| Legacy finding | First seen at baseline or baseline lock date | Finding verified fixed or managed exception |

For scanner findings, preserve `first_seen_at`, `confirmed_at`, `assigned_at`, `fix_submitted_at`, `verified_fixed_at`, and `closed_at` if the system can provide them. This allows the team to compute multiple stages without altering metric meanings later.

## 6. Choosing measurement unit and cohort scope

Time metrics can be aggregated by several units:

- PR or commit: measures the feedback loop of changes.
- Finding: measures handling time for a specific alert.
- Canonical finding: avoids counting one issue multiple times when multiple scanners detect it.
- Debt item: measures handling time for a debt item with multiple findings/evidence.
- Repository/module/team: analyzes system-level bottlenecks.
- Severity/category: compares by severity and issue type.

When multiple scanners create source findings for the same problem, use the canonical finding to measure the issue's time to resolution. Raw source records remain useful for measuring import time or latency between scanners, but do not count each source record as an independent issue.

### Cohorts must have clear definitions

A cohort is a group of items sharing inclusion criteria, for example:

- All new findings created in a month.
- All PRs in a repository within a quarter.
- High/Critical security findings confirmed in a period.
- Findings in new code on a release branch.
- Debt items opened by a team in a cycle.

Do not compare different cohorts without explaining differences in severity, work type, PR size, module, or release policy. A team handling many critical vulnerabilities cannot be compared directly against a team handling mostly style warnings.

## 7. Use medians and percentiles instead of averages alone

Resolution times typically have a skewed distribution: many findings are fixed quickly, while a few wait very long. Averages are easily pulled up by a few outliers and fail to describe typical experience.

Track:

- **Median (P50):** half of the items have durations less than or equal to this value.
- **P75:** 75% of items are handled within this duration or less.
- **P90/P95:** reflects the slow tail, useful for spotting stuck issues.
- **Average:** can supplement for total cost or trends, but should not be the sole metric.

For example, 10 findings have time to resolution (days) of:

`0.5, 1, 1, 2, 2, 3, 3, 4, 12, 40`

The average is 6.85 days, while the median is around 2.5 days. Two findings dragging out to 12 and 40 days heavily inflate the average. Looking at P90 reveals that the team has a long backlog tail to investigate.

### Track sample size alongside metrics

Percentiles from 3 findings are unstable and misleading. Dashboards should display `n` alongside metrics, e.g., `P50 = 2.5 days (n=10)`. For small cohorts, state the limitation or aggregate over longer periods.

## 8. Handling unresolved findings

A common mistake is computing time to resolution only for closed findings. If the hardest issues remain open, reports omit them and create the impression that resolution time is better than reality. This is survivorship bias from observing only completed cases.

Report in parallel:

- Time to resolution of the resolved cohort.
- Age of findings still open at reporting time.
- Number of findings exceeding SLA or age thresholds.
- Number of findings without an owner.
- Number of findings awaiting exception, review, or verification environment.
- Reopen rate after closure.

For deep statistical analysis, survival analysis methods can handle right-censored data: findings still open at the end of the observation window. Without specialized statistical tools, at minimum display open age separately and never treat open findings as resolved.

### Example

In a month, 50 findings are confirmed. 35 findings are resolved, 15 remain open. Reporting only the median on the 35 closed findings may hide the 15 longest-running issues. Reports should show the median/P90 of the closed group, the age of the 15 open findings, and the count exceeding SLA.

## 9. Distinguishing elapsed time, business time, and active time

An issue created Friday evening and handled Monday morning has an elapsed time of about 60 hours, yet spans only part of working hours. Depending on goals, you can measure:

- **Calendar elapsed time:** continuous time between two timestamps.
- **Business time:** time falling within working hours, optionally excluding weekends/holidays.
- **Active work time:** time actually spent working on the task, reliable only when dedicated time tracking or events exist.

Neither type is universally better. Security SLAs may use calendar hours; capacity planning may care about business hours; effort analysis may use active work logs. Explicitly state which time type a metric uses.

### Pause rules

Certain statuses may pause the clock by policy, for example:

- Waiting for vendor information.
- Waiting for an approved release window.
- Waiting for changes from another team.
- Finding temporarily accepted and awaiting re-evaluation.

Do not pause arbitrarily just to meet SLAs. If pausing is supported, store `paused_at`, `resumed_at`, reason, actor, and policy. Report both raw elapsed time and adjusted time if the organization genuinely needs to exclude wait times.

## 10. Event model for reliable measurement

To calculate time metrics consistently, collect events with clear identifiers and timestamps.

### Events for the feedback loop

- `commit_pushed`
- `pull_request_opened`
- `pull_request_synchronized`
- `ci_job_queued`
- `ci_job_started`
- `analysis_started`
- `analysis_completed`
- `report_published`
- `finding_visible`
- `developer_notified`

### Events for the resolution loop

- `finding_first_seen`
- `finding_confirmed`
- `finding_triaged`
- `finding_assigned`
- `remediation_started`
- `fix_submitted`
- `fix_merged`
- `verification_started`
- `finding_verified_fixed`
- `finding_closed`
- `finding_reopened`
- `exception_requested`
- `exception_approved`

Not every system emits every event. Start with events that can be captured reliably, document missing events, and avoid fabricating timestamps from non-equivalent data.

### Example event record

```json
{
  "event_id": "evt-8f12",
  "event_type": "finding_verified_fixed",
  "occurred_at": "2026-12-13T15:00:00Z",
  "repository": "payment-service",
  "commit_sha": "<commit-sha>",
  "finding_id": "CF-2026-00182",
  "inspection_run_id": "quality-run-1042",
  "actor_type": "automation",
  "source": "quality-platform"
}
```

This is an internal schema example. Timestamps should be stored in UTC or with timezone offsets; dashboards can render in local time. `event_id` must be stable to deduplicate retried webhooks.

## 11. Common data sources

Systems in the development workflow can provide different parts of the timeline:

| Source | Events or data | Calculable metrics |
|---|---|---|
| Git provider | Push, commit, PR opened/updated/merged | Commit-to-feedback, PR-to-feedback, PR cycle context |
| CI platform | Queue, job start/end, retry, status | Queue time, CI duration, pipeline latency |
| Scanner/quality platform | Analysis start/end, finding first seen, report published | Analysis duration, report delivery latency, finding age |
| Issue tracker | Created, triaged, assigned, status transitions, resolved/reopened | Triage time, assignment delay, time to resolution |
| Code review | Review requested, first review, changes requested, approved | Review wait, review cycle time |
| Deployment system | Release/deploy/rollback events | Time from merge to production verification |
| Time tracking (if available) | Work logs or effort entries | Active remediation time |

Do not assume timestamps in the issue tracker match when the scanner detected the issue. There can be delays between first seen, import, ticket creation, and triage. If a system only has issue creation time, name the metric appropriately such as `issue-created-to-resolved`, not `first-seen-to-fixed`.

## 12. Linking results to the right PR, finding, and commit

To compute durations accurately, link events via stable identifiers:

- Repository/project ID.
- Commit SHA and branch/ref.
- Pull request ID and iteration/update number.
- CI workflow/run/job ID.
- Inspection run ID and report ID.
- Source finding ID and canonical finding ID.
- Issue/ticket ID.
- Module/service ID and owner.

Without proper linking, teams may confuse findings from an older run with results from a new commit. For PRs updated multiple times, define whether the metric is measured from the first push, the push introducing the finding, or the last update before feedback arrived.

### Multiple findings in one PR

One PR can produce multiple findings at the same time. You can measure:

- Time to first feedback: time until the first actionable finding.
- Time to complete feedback: time until all required check steps have results.
- Feedback coverage: percentage of PRs receiving all required results.

Do not take the first finding as representative that the entire pipeline has finished. A fast scanner may return results early while security scans or integration checks are still running.

## 13. Calculating metrics with timestamps

### Time to first actionable feedback

For each PR `p`:

\[
TTF_p = t_{first\ actionable\ result,p} - t_{PR\ update,p}
\]

Aggregate by PR cohort using median, P75, and P90. Can be computed separately by feedback type: build failure, unit test, static analysis, security scan, or Quality Gate.

### Time to resolution

For each confirmed canonical finding `f`:

\[
TTR_f = t_{verified\ fixed,f} - t_{confirmed,f}
\]

If policy starts from first seen, replace `t_confirmed` with `t_first_seen` and name it clearly. If a finding is reopened, you can measure both:

- First-cycle resolution: from initial confirmation to initial fix.
- Final resolution: from initial confirmation to final fix after reopening.
- Reopen rate: percentage of closed findings that reappear or are reopened.

### Target attainment rate

If the team sets a 10-minute feedback target:

\[
Feedback\ SLA\ Rate = \frac{PRs\ with\ feedback\ within\ 10\ minutes}{Eligible\ PRs} \times 100\%
\]

Similarly, calculate the rate of findings verified fixed within SLA by severity. Always publish the denominator and exclusion rules.

## 14. Example of calculating time to feedback and time to resolution

Suppose a team tracks 4 PRs and 4 findings in the same week.

### Time to feedback

| PR | PR update | Actionable feedback | Duration |
|---|---|---|---:|
| PR-101 | 09:00 | 09:06 | 6 minutes |
| PR-102 | 10:00 | 10:18 | 18 minutes |
| PR-103 | 13:00 | 13:08 | 8 minutes |
| PR-104 | 15:00 | 15:05 | 5 minutes |

Sorted values: `5, 6, 8, 18` minutes. Median is 7 minutes; P90 highlights the impact of the slowest PR. Against a 10-minute target, 3/4 PRs pass, corresponding to 75% in this small cohort.

### Time to resolution

| Finding | Confirmed | Verified fixed | Elapsed |
|---|---|---|---:|
| F-1 | Monday 09:00 | Monday 15:00 | 6 hours |
| F-2 | Monday 10:00 | Tuesday 10:00 | 24 hours |
| F-3 | Tuesday 09:00 | Friday 09:00 | 72 hours |
| F-4 | Monday 11:00 | Still open | 5 days old at report time |

Do not include F-4 in the resolved group to compute TTR, but report its 5-day open age. Looking only at the 3 closed findings would overlook the issue lingering longer than the rest.

## 15. Stratifying by severity and issue type

Time to resolution should be stratified because different finding types have different workflows and urgency.

Example cohorts:

- Security Critical/High.
- Reliability/Bug.
- Maintainability/Code smell.
- Coverage/test gap.
- Duplication/complexity.
- Legacy debt item.

Do not set the same SLA for every finding. A critical vulnerability may require immediate response and rapid mitigation; an architectural debt item requires design review and may roll out across multiple releases.

When comparing teams or modules, control for severity mix. A team with many complex findings will have longer TTR than a team receiving mostly style warnings. Report median/P90 by category or severity, displaying distribution and sample size.

## 16. Distinguishing new findings and legacy findings

Findings in new code and findings already present in legacy code may follow different workflows:

- **New finding:** detected from new changes; can usually be tied to a PR and the change's author/owner.
- **Legacy finding:** existed at the baseline; may require separate triage, ownership, and debt payoff plans.
- **Reintroduced finding:** previously verified fixed but reappeared.

Time to resolution for new findings can be measured from PR feedback or confirmation. For legacy findings, the start milestone may be historical first seen or the date the finding was confirmed in the baseline. Do not compare the two groups if start milestones differ without explicit notation.

For legacy backlogs, you can track:

- Finding age from first seen.
- Time from triage to owner assignment.
- Time from scheduling into a plan to resolved.
- Overdue finding counts by severity.
- Rate of findings addressed when the team touches the related code area.

## 17. Handling duplicates, false positives, and exceptions

Multiple scanners may detect the same problem. If each source record counts as a separate issue, TTR and backlogs are inflated. Use canonical findings for issue handling duration, while retaining source records to measure per-scanner ingest latency.

Statuses to distinguish:

- **Fixed:** fixed and verified by an appropriate analysis run.
- **False positive:** detector did not reflect an issue in context; review/triage time should be measured separately.
- **Accepted risk:** real issue accepted by an authorized party; do not count as successful remediation.
- **Suppressed:** finding hidden by scope; suppression does not prove the issue disappeared.
- **Won't fix:** decision not to fix after review; report separately by reason.
- **Reopened:** finding reappeared or remediation did not hold.

If the goal is measuring end-to-end alert handling capacity, you can measure `time to disposition` covering fixed, false positive, accepted risk, and won't fix. However, separate each outcome type to prevent fast ticket closures from making TTR look good while risk remains.

## 18. Finding bottlenecks from both metrics

Combining time to feedback and time to resolution helps categorize operational problems:

| Time to feedback | Time to resolution | Possible sign | Investigation direction |
|---|---|---|---|
| Fast | Fast | Feedback loop and remediation operate well | Maintain quality and monitor stability |
| Slow | Fast once received | Pipeline/runner/report delivery is the bottleneck | Queue, build, scanner, import, and notification |
| Fast | Slow | Developers learn early, but backlog/ownership/remediation is slow | Triage, owner, priority, review, and release wait |
| Slow | Slow | Both feedback pipeline and issue handling have issues | Inspect end-to-end, scope, ownership, and team capacity |

This is an investigation guidance matrix, not a causal conclusion. For instance, long TTR may reflect complex issues or waiting on vendor changes, not necessarily slow team execution.

### Stage-level analysis

If time to feedback increases:

- Check queue time and runner saturation.
- Check whether prerequisite builds/tests are duplicated.
- Check scanner runtime and incremental analysis.
- Check report import, API rate limits, and annotation delivery.
- Check peak load times and job distribution.

If time to resolution increases:

- Check how long findings lack an owner.
- Check backlog by severity and age.
- Check review waits, external team dependencies, and release windows.
- Check reopen rates or fixes failing acceptance criteria.
- Check whether remediation guidance is clear and findings are properly confirmed.

## 19. Designing useful dashboards

Dashboards should display trends, distributions, and data quality.

Suggested panels:

1. Time to first actionable feedback: weekly median, P75, P90.
2. Feedback SLA rate by repository and check type.
3. Pipeline stage breakdown: queue, build, analysis, import, and notification.
4. Time to resolution by severity/category and cohort.
5. Open finding age: median/P90 and count exceeding SLA.
6. Percentage of findings without an owner or awaiting triage.
7. Reopen rate and resolution breakdown by fixed/false positive/accepted risk.
8. Sample size, report completeness, and CI/scan failure rates.

### Always display definitions and denominators

A dashboard card should indicate:

- Start and end milestones.
- Timeframe/cohort.
- Calendar hours or business hours unit.
- Sample size and handling of open findings.
- Filters for severity, module, branch, and finding type.
- Metric definition version if changed.

Do not compare charts when filters or definitions change without annotations. If time to feedback dropped because the team removed a required scanner from the pipeline, that is not a service quality improvement.

## 20. Data quality and measurement errors

Time metrics are trustworthy only when event timestamps and identity linkages are accurate.

### Timestamps

- Store timestamps with timezone or in UTC.
- Synchronize clocks across CI, scanners, issue trackers, and Git providers.
- Prefer system-emitted event timestamps over when a user viewed the dashboard.
- Distinguish event time from ingestion time; webhooks can arrive late.
- Deduplicate duplicate events using event IDs/idempotency keys.

### Missing or out-of-order events

Webhooks can arrive out of order or be retried. A `finding_closed` event might arrive before `finding_verified_fixed`. Store event time, ingestion time, and handle state transitions using controlled timestamps/sequences. Never compute negative TTR or alter timestamps to fit charts.

### Inconsistent identifiers

PR ID, commit SHA, report ID, and finding ID must be linkable. When a scanner changes fingerprints, use canonical identity or mapping to maintain continuity. If old and new findings cannot be matched, document the limitation rather than counting one finding as two independent issues.

### Missing data

If `first_seen_at` or `verified_fixed_at` is missing, the corresponding metric must be unknown/not available. Do not substitute missing timestamps with current import time unless the metric is explicitly named import-to-action.

## 21. Avoid turning time metrics into individual KPIs

Time to feedback and time to resolution are affected by many factors: runner capacity, complexity, severity, cross-team dependencies, release schedules, review availability, and detector quality. Using a single number to rank individuals creates perverse incentives.

Behaviors that may emerge when misoptimizing metrics:

- Closing tickets before scanner verification.
- Marking false positives to stop the clock.
- Splitting one issue into many small tickets to improve closure time.
- Skipping logging difficult findings or omitting ticket creation.
- Turning off slow scanners to lower time to feedback.
- Choosing a later start milestone to make TTR look shorter.
- Moving issues to waiting states without real justification.

To reduce gaming:

- Use metrics at the system/team level for process improvement.
- Keep audit trails for statuses and timestamps.
- Report fixed, false positive, accepted risk, and won't fix separately.
- Display open age alongside resolved TTR.
- Maintain required scanner lists and report completeness.
- Review samples of findings and closure outcomes.
- Do not use time metrics as standalone individual evaluation targets.

## 22. Setting meaningful improvement goals

Goals should be based on actual baselines and identified bottlenecks. Examples:

- Reduce P90 PR-to-actionable-feedback from 25 minutes to under 15 minutes in two months.
- Achieve 90% of PRs receiving all required scanner results within 12 minutes.
- Reduce median finding triage time from 2 days to 1 day.
- Reduce P90 time to resolution for High severity findings from 14 days to 7 days.
- Reduce open findings past SLA without increasing false positive or accepted risk rates.

These goals are examples only. Before committing, verify sample size, distributions, data sources, and pipeline capacity for change. Goals must include guardrails: scanner completeness, accuracy, reopen rate, and issue status.

### Improving feedback latency

- Split fast jobs (lint/static checks) from longer jobs when policy allows.
- Run incremental analysis or safe caching.
- Optimize runner queues and concurrency.
- Avoid unnecessarily rebuilding the same artifact.
- Parallelize independent checks.
- Improve report upload/import and PR annotations.
- Display early results while clearly marking which checks are still running.

### Improving time to resolution

- Triage by severity and risk.
- Assign an owner as soon as a finding is confirmed.
- Provide rule rationale, examples, and remediation guidance.
- Link duplicate findings into a canonical issue to avoid duplicated work.
- Provide safe quick fixes for appropriate rules.
- Reduce review waits and clarify acceptance criteria.
- Automatically rerun scanners after fixes for verification.
- Review aging findings and external dependencies.

## 23. Example improvement planning

A team measures over four weeks and observes:

| Metric | Baseline | Observation |
|---|---:|---|
| PR-to-first-feedback P50 | 8 minutes | Good on most PRs |
| PR-to-first-feedback P90 | 31 minutes | Queue builds during peak hours |
| Finding triage P50 | 1.5 days | Owners typically assigned after daily triage |
| TTR P50 (High) | 3 days | Meets internal target |
| TTR P90 (High) | 18 days | Some issues wait on vendor/release |
| Open High findings past SLA | 7 | 4 issues lack clear owners |

The team can structure the plan:

1. Optimize runner pools and queues for P90 feedback latency.
2. Auto-assign owners by module/path and verify assignment upon finding confirmation.
3. Create escalation for High findings lacking an owner after a set period.
4. Categorize issues waiting on vendor/release separately to expose waiting reasons without hiding elapsed time.
5. Review the longest P90 issues to identify missing remediation guidance or dependencies.
6. Re-measure within the same cohort definition and check scanner completeness/reopen rate.

The team should not optimize only the median if P90 and open age keep rising. The objective is to reduce actual wait times and ensure findings are properly handled, not polish a statistic.

## 24. Metric definition template

A metric contract can be stored as follows:

```yaml
metric:
  id: pr_time_to_actionable_feedback
  name: "PR time to actionable feedback"
  start_event: pull_request_synchronized
  end_event: first_required_check_result_visible
  unit: minutes
  clock: calendar_elapsed
  cohort: pull_requests_with_required_checks
  aggregation:
    - median
    - p75
    - p90
  exclusions:
    - draft_pull_requests
    - canceled_before_required_checks_started
  required_dimensions:
    - repository
    - branch
    - check_type
    - runner_pool
  data_quality:
    require_start_and_end_events: true
    report_missing_events_separately: true
```

This is an illustrative schema. Organizations must clearly define `first_required_check_result_visible`, which checks are required, and how to handle PRs opened as drafts before transitioning to ready.

## 25. Common mistakes

1. **Inconsistent start/end milestones:** each dashboard computes differently.
2. **Using scanner runtime as time to feedback:** ignores queues, imports, and notifications.
3. **Using ticket close time instead of verified fix:** closed status does not prove an issue was fixed.
4. **Measuring only closed issues:** omits the longest-running open findings.
5. **Using averages alone:** a few prolonged cases obscure the typical experience.
6. **Not stratifying by severity/category:** compares work of different difficulty.
7. **Counting duplicate source findings:** inflates issue counts and TTR.
8. **Failing to separate false positives/accepted risks:** fast closures are mistaken for remediation.
9. **Mixing calendar hours and business hours:** SLAs become unexplainable.
10. **Ignoring reopens:** non-durable fixes are counted as complete.
11. **Missing or out-of-order timestamps:** creates negative or skewed durations.
12. **Using metrics to rank individuals:** encourages closing tickets early and disabling slow checks.
13. **Optimizing median while ignoring P90/open age:** difficult problems stay stuck.
14. **Hitting targets by removing scanners:** faster feedback at the cost of reduced coverage.

## 26. Implementation checklist for measurement

### Definitions

- [ ] Time to feedback has specific start and end events.
- [ ] Time to resolution distinguishes first seen, confirmed, and verified fixed.
- [ ] Calendar, business, and active time are distinguished.
- [ ] Rules for pause, reopen, false positive, and exceptions are documented.
- [ ] Cohort, scope, and unit of measurement are defined.

### Data

- [ ] Events have ID, timestamp, source, and repository/PR/finding linkage.
- [ ] Timestamps include timezone and systems have synchronized clocks.
- [ ] Webhook retries/duplicates are handled idempotently.
- [ ] Findings across scanners are linked via canonical identity where appropriate.
- [ ] Missing events and import failures are displayed separately.
- [ ] Metrics are traceable back to original events/reports.

### Reporting

- [ ] Displays median, P75/P90, and sample size.
- [ ] Reports resolved TTR alongside open finding age.
- [ ] Stratifies by severity, category, module, and repository.
- [ ] Separates fixed, false positive, accepted risk, won't fix, and reopened.
- [ ] Pipeline stage breakdown helps locate bottlenecks.
- [ ] Metric definitions and cohort filters are published.

### Improvement

- [ ] Goals are based on verified baselines and bottlenecks.
- [ ] Guardrails preserve scanner completeness and detection quality.
- [ ] Resolution time is not used as a standalone individual KPI.
- [ ] Monitors P90, open age, and reopen rate to prevent gaming.
- [ ] Periodically reviews the oldest issues and wait causes.

## 27. Practical principles

- Measure time to feedback at the moment actionable results are actually visible to developers.
- Distinguish pipeline duration, report delivery latency, and end-to-end feedback latency.
- Measure time to resolution from when a finding is confirmed until the fix is verified.
- Preserve first seen, confirmed, assigned, fix submitted, verified fixed, and closed milestones when available.
- Use canonical findings to avoid double-counting issues from multiple scanners.
- Report median/P75/P90 alongside sample size; display open age and findings exceeding SLA.
- Stratify by severity, category, new/legacy, and module.
- Distinguish elapsed, business, and active time; document pause rules.
- Link events to PR, commit, CI run, report, finding, and issue IDs.
- Use both metrics to find bottlenecks and improve processes, not rank individuals.
- Maintain guardrails on scanner completeness, false positives, reopens, and remediation quality.

Time to feedback shows how quickly the system delivers quality information to developers; time to resolution shows how long issues take to be handled and verified. When event milestones are defined consistently, traceable timestamps are stored, waiting time is separated from active work time, and both closed and open issues are reported, teams can pinpoint the right bottlenecks. These metrics are most useful when used to improve pipelines, triage, ownership, and remediation while preserving detection quality and verification evidence.
