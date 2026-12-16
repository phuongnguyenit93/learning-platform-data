# Tracking New Issues, Existing Backlog, and Reopened Regressions

Continuous code quality inspection creates value only when teams track which issues just appeared, which issues already existed, and which bugs returned after being fixed. These three groups reflect different states of software quality. Merging them all into a single total count makes it hard to tell whether new changes are degrading quality, whether old technical debt is shrinking or growing, and whether a previous fix was truly durable.

In a workflow with rules, quality profiles, and quality gates, each analysis run must be tied to the right commit, branch, pull request (PR), baseline, and configuration version. New findings must be detected within the scope of changes; backlog findings must be tracked over time; and reopened regressions must be linked back to previously resolved findings or defects. Metrics must have clear definitions, be traceable to evidence, and be used for process improvement rather than individual ranking.

## 1. Distinguishing the three issue groups

Before measuring, the team must agree on naming and classification conditions.

### New issues

A new issue is a finding detected for the first time within the current tracking scope, or determined by the tool to originate from new changes compared to the baseline. Examples:

- A PR adds a conditional branch that could cause a null dereference.
- New code constructs an unparameterized query.
- A new method exceeds the complexity threshold.
- A new line of code lacks test execution according to the project's coverage conditions.
- A new change introduces duplicated code blocks.

Distinguish "newly detected" from "newly created". A finding may appear on the dashboard for the first time today yet have existed for a long time because the rule was not enabled previously or the analyzer did not yet support that file. When possible, use the introduced or first-seen timestamp together with configuration history to avoid misattributing the cause.

### Existing/backlog issues

An existing/backlog issue is a finding that existed prior to the scope of changes or prior to the current measurement period and has not yet been fully resolved. Examples:

- A complex method from months ago that still has not been refactored.
- An exception handling warning that has not been fixed.
- A duplicated code block still present across two modules.
- A confirmed security finding awaiting a remediation plan.

Backlog does not mean harmless findings. It is a set of work that must be evaluated, prioritized, and managed. An old finding can become a severe risk when usage context changes or when a vulnerability becomes more widely exploited.

### Reintroduced/regressed issues

A reintroduced issue occurs when a previously fixed or closed issue reappears. Two cases must be distinguished:

- **The same finding is reopened:** the tracking system recognizes the same issue identity and transitions its status from resolved/closed to reopened.
- **An equivalent finding reappears:** the tool does not recognize the same identity, but analysis or review determines that the same root cause or bug pattern returned after a change.

For example, a PR fixes a null check in an order-processing method. A later PR replaces the logic and accidentally drops that check. If the system recognizes the same issue, the finding is reopened; if location or structural changes yield a different identity, the team must link the new finding to the old defect to track recurrence.

| Group | When formed | Common status | Management question |
|---|---|---|---|
| New issue | Introduced in new changes or first detected relative to baseline | New/Open | Which change introduced the issue? |
| Existing/backlog | Already existed and not yet resolved | Open/Existing | What are the risk and age of the issue? |
| Reintroduced/regressed | Fixed/closed and then reappeared | Reopened/Regressed or linked new finding | Why was the fix not sustained? |

A finding can change groups over time. Today's new issue becomes backlog if left unresolved in the next period. When fixed and then returning, it is tracked as a reintroduced issue.

## 2. Defining tracking units and finding identity

To measure reliable trends, teams must know when two detections represent the same issue. You cannot rely solely on line numbers or file locations because refactoring, renaming, and moving code shift positions.

A finding typically has these attributes:

- Project or repository.
- Rule ID and issue type.
- File, module, and code location.
- Message or technical description.
- Severity/priority per tool convention.
- First-seen or introduced date, if available.
- Associated commit SHA, branch, PR, and baseline.
- Current status and transition history.
- Assignee, owning team, and due date if managed.
- Tool-generated fingerprint or issue key.

### Fingerprints and issue keys

Analyzers may generate fingerprints based on rule, location, code structure, or internal metadata. Some platforms provide stable issue keys to link findings across multiple analysis runs. Identity generation differs across tools and versions.

When a finding moves due to refactoring, identity may be preserved or altered. Therefore:

- Prefer official issue keys/fingerprints when supported by the tool.
- Check behavior on file renames, moves, or splits.
- Do not automatically merge two findings just because they share a rule name.
- When a tool creates a new issue after refactoring, save a link to the previous finding if the team confirms the same root cause.
- Record rule or analyzer changes that might alter identities.

### Counting findings or counting defects?

One defect can produce multiple findings across multiple locations; one finding can also reflect a broad problem. For example, the same design flaw might be reported at several call sites. Teams should standardize the reporting unit:

- **Finding count:** number of issues/findings managed by the tool.
- **Defect count:** number of human-confirmed bug root causes, which may link multiple findings.
- **Affected file count:** number of files with at least one finding.
- **Affected change count:** number of PRs/commits that introduced or reintroduced issues.

Do not mix these units in the same chart without labeling. If the counting method changes, update the metric definition and annotate the timeline to avoid creating artificial trends.

## 3. Defining baselines to classify new issues

A baseline is the reference point used to define new code scope or prior state. Depending on the tool, the baseline may be the main branch, a release version, a PR's merge base, a timestamp, or a selected analysis run.

An appropriate baseline must:

- Identify a specific commit or revision.
- Be consistent across the analysis runs being compared.
- Fit the analysis type: branch, PR, or whole project.
- Be updated through an intentional process.
- Be traceable when results change.

### PR baseline

For PRs, the scope of changes is usually determined by source commit and target/base commit. Scanners need sufficient Git history to find the merge base and compute the diff accurately. If a shallow clone is used or the target branch has not been fetched, the tool may fail to identify new code accurately. Old findings may then be misclassified as new or vice versa.

### Main branch baseline

For main branch analysis, the tool may track new issues against a New Code Period or configured baseline. The team needs to know when the baseline changes and by what rules. If the baseline shifts automatically over time, dashboards must clearly show the measurement period for fair comparisons.

### Do not alter baselines to polish metrics

Changing a baseline can cause new issue counts to drop or rise without any change in source code. Any baseline change requires a reason, approver, effective date, and note in reports. Never reset a baseline just to turn a quality gate green.

## 4. Finding lifecycle

Issue tracking requires a consistent status lifecycle. Specific status names depend on the platform, yet teams can standardize their meaning.

| Status | Meaning | Next action |
|---|---|---|
| New | Finding just detected in the new scope | Verify and classify |
| Open | Finding confirmed or accepted for handling | Assign owner and plan |
| Confirmed | Verified as a genuine issue | Prioritize remediation |
| In progress | Currently being worked on | Track changes and evidence |
| Resolved/Fixed | Fix confirmed via analysis/tests | Monitor subsequent analysis runs |
| Closed | Verified no longer requiring tracking or process completed | Retain history |
| Reopened | Previously closed finding reappeared | Investigate root cause of recurrence |
| False positive | Finding does not reflect a real issue based on evidence | Record reason and validator |
| Accepted risk | Issue intentionally accepted | Record approver, scope, and review expiration |

Some tools use `Resolved` for Fixed, Won't Fix, and False Positive alike. Do not infer meaning solely from the status name; inspect how the product stores resolutions and how dashboards compute counts.

### Status transitions require evidence

- Transition to Fixed when the fix is in source and an appropriate analysis run confirms the finding is gone.
- Transition to False Positive after checking the rule, code path, and actual conditions, with a clear rationale.
- Transition to Accepted Risk when an authorized person approves the risk within a specific scope and timeframe.
- Transition to Reopened when the same issue reappears or the fix is no longer effective.
- Do not close a finding simply because the code line was excluded or the rule disabled without recording the reason.

If the tool automatically transitions statuses based on scan results, understand the transition conditions and how deleted, renamed, or out-of-scope files are handled.

## 5. Tracking new issues by commit and pull request

For CI and PRs, the goal is to catch issues introduced by the current change before merging. A workflow can proceed as follows:

1. Check out the exact source commit and target/base commit.
2. Fetch sufficient Git history to determine the merge base.
3. Run build, tests, and analyzer with pinned rules/profiles.
4. Generate coverage reports from the current test run.
5. Submit analysis results tagged with PR key and commit SHA.
6. Compare findings against the right baseline.
7. Classify new findings, existing findings, and reopened findings.
8. Evaluate the quality gate on new code per project policy.
9. Retain logs, reports, and metadata for traceability.

PRs should display new findings inline at code locations if the platform supports it. Reviewers can see issues in diff context and request fixes before merging. Pre-existing findings outside the diff can be shown separately to avoid cluttering the review.

### Causes of misclassification

- Missing target branch or merge base.
- Shallow checkout lacking sufficient history.
- Scanner running on a different commit than the test report.
- Source/test paths or exclusions changed.
- Baseline updated between runs.
- Different rule/profile or analyzer version.
- PR rebased or force-pushed without replacing stale results.
- A file left unanalyzed due to build error or missing binaries.

When PR results look anomalous, inspect commit metadata and diff scope before concluding that finding counts genuinely increased or decreased.

## 6. Tracking backlog by age, severity, and scope

Total backlog finding count reveals backlog size but is insufficient for prioritization. Teams need to know which issues are severe, how long they have existed, which areas they affect, and whether they are slowing down changes.

Useful analysis dimensions:

- **Severity:** impact level or priority per the tool's model.
- **Age:** time from first-seen/introduced to present.
- **Module/component:** affected area.
- **Rule/type:** bug category or maintainability issue.
- **Owner/team:** group responsible for handling.
- **Exposure:** whether the code is called in production or sits on sensitive data paths.
- **Trend:** whether the backlog is growing, shrinking, or flat.
- **SLA/target date:** handling deadline per team policy.

### Finding age

Finding age can be computed as:

\[
AgeDays = CurrentDate - FirstSeenDate
\]

If the tool has a reliable introduced date, use that date. If only first-seen date exists, note that it represents when the system detected it, not necessarily when the issue entered source code.

Track age distribution in buckets, for example:

- 0–7 days.
- 8–30 days.
- 31–90 days.
- Over 90 days.

These buckets are examples only. Choose them based on release cadence, risk level, and team handling capacity.

### Do not use average age alone

A few very old findings can pull the average age up; many new findings can lower the average age even as total backlog grows. Examine median age, bucket distributions, and overdue finding counts. Maintain consistent definitions when findings reopen: track both age from initial first-seen and time since the latest reopen.

## 7. Tracking reopened regressions and fix quality

A reintroduced issue signals that the previous fix may not have addressed the root cause, tests did not adequately protect the behavior, or later changes removed safety checks.

Common scenarios:

- The fix addressed only one call site while the same bug remained elsewhere.
- Tests verified the happy path but missed boundary/error paths.
- Refactoring replaced old logic and inadvertently dropped validation.
- A maintenance branch did not receive the fix from main.
- Cherry-picking missed a dependent commit.
- Rule or analyzer updates caused the finding to be detected again.
- A file was excluded for one analysis period and later brought back into scope.

### Confirming recurrence

Before recording a reintroduced issue, check:

1. Does the old finding have the same issue key/fingerprint?
2. Did the rule ID or rule definition change?
3. Did code locations shift due to rename/refactor, or is the logic genuinely new?
4. Is the old fix still present in the history of the analyzed branch?
5. Was the finding hidden by exclusions or a baseline shift?
6. Are there regression tests protecting the fixed behavior?
7. Does the new bug share the same root cause, or just the same message?

If the same issue reopens, keep the link to prior history. If it is a new finding with the same root cause, create a recurrence/related-issue link according to tool or work-tracking capabilities.

### Recurrence rate

Recurrence rate in a period can be defined as:

\[
RecurrenceRate =
\frac{ReopenedIssuesDuringPeriod}
{IssuesPreviouslyResolvedAndEligible}
\times 100\%
\]

The denominator must be clearly defined. Another approach divides reopened issues by issues closed in the same period, though both carry different meanings. Do not compare rates across teams if eligible issue definitions differ.

Analyze recurrence by rule, module, fix type, and root cause category. The objective is to identify weaknesses in testing, review, or release processes, not to assign individual blame.

## 8. Metrics for measuring new issues and backlog

A useful dashboard combines counts, rates, ages, and trends. A single metric can create false impressions.

| Metric | Suggested calculation | Meaning |
|---|---|---|
| New issues | New findings in period or PR | Impact of new changes |
| Existing backlog | Open/Confirmed findings at measurement time | Current debt size |
| Resolved issues | Findings verified Fixed in period | Volume handled |
| Reopened issues | Closed findings that returned in period | Durability of fixes |
| Net backlog change | New + Reopened - Resolved - valid administrative closures | Net backlog growth/reduction |
| Backlog age median | Median age of open findings | Typical duration in backlog |
| Overdue issues | Findings past policy deadline | Work not handled on time |
| New issue density | New findings per unit of change | Issue density relative to change volume |
| Recurrence rate | Reopened divided by eligible resolved issues | Extent to which bugs return |
| Fix lead time | Time from first-seen/open to fixed | Speed of resolving findings |

### Net backlog change

A simple calculation:

\[
NetBacklogChange = New + Reopened - Resolved
\]

Agree on how to handle false positives, accepted risks, duplicates, and out-of-scope findings. If a team moves findings to False Positive, visible backlog shrinks without fixing code. Therefore, report fixed items separately from items closed by administrative decisions.

### New issue density

Can be normalized by change size:

\[
NewIssueDensity =
\frac{NewIssues}
{ChangedLOC} \times 1000
\]

The unit is findings per 1,000 changed lines of code. This metric helps compare changes of different sizes, though it depends on how the tool counts LOC, handles file renames/generated code, and which finding types are counted. For very small PRs, the rate fluctuates sharply; inspect alongside absolute counts and multi-period trends.

### Fix lead time

\[
FixLeadTime = FixedAt - FirstSeenAt
\]

If a finding is reopened, store multiple intervals: total age since initial detection, open duration of the current cycle, and time from reopen to subsequent fix. Do not change definitions between periods without notation.

## 9. Measuring new quality alongside coverage, duplication, and complexity

Quality metrics are commonly used in quality gates, but should be viewed alongside new findings and backlogs.

### Coverage on new code

New code coverage indicates how much changed code is executed by tests according to the chosen coverage type. Specify whether it is line coverage or branch coverage, source scope, and report import method. Coverage drops may reflect missing tests, or ungenerated reports, wrong paths, or new files omitted from reports.

### New duplication

Tracking duplication introduced by PRs prevents duplicated code growth. Distinguish new duplication on diffs from overall project duplication rate. A change can reduce the overall project rate simply by adding many new non-duplicated lines, even while the actual number of duplicated blocks rises.

### New complexity

Tracking new methods or components exceeding complexity thresholds helps reviewers focus on poorly maintainable code. Metrics must specify definitions, units, and thresholds. Do not compare scores across different analyzers if complexity definitions differ.

### Combining metrics with findings

A PR can have high coverage yet still carry critical security findings; a PR can have few findings yet increase duplication; a PR can lower complexity yet accidentally drop validation. Never use one metric to replace inspecting remaining evidence.

| Situation | Appropriate interpretation |
|---|---|
| New issues rise, coverage drops | Check new logic, tests, and report scope |
| New issues drop while exclusions rise | Check whether findings were hidden by scope changes |
| Backlog drops, false positives rise | Separate genuine fixes from classification closures |
| Reopened rises after refactor | Check regression tests and behavior preservation |
| New duplication rises while overall rate drops | Inspect duplicated block counts and denominator |
| Complexity drops while runtime errors rise | Structural metrics do not replace behavioral tests |

## 10. Designing dashboards from multiple perspectives

A dashboard showing only total issues may not help teams make decisions. Organize by different perspectives.

### PR perspective

Display:

- New findings by severity.
- New findings on diff and code locations.
- New code coverage.
- New duplication and complexity.
- Findings reopened in the PR.
- Quality gate and unmet conditions.

### Backlog perspective

Display:

- Total open findings.
- Distribution by severity and age.
- Backlog by module/team.
- Overdue findings.
- Fixed, accepted risk, and false positive counts.
- Weekly or sprint backlog growth/reduction trends.

### Fix durability perspective

Display:

- Reopened issues per period.
- Recurrence rate by rule/module.
- Time from reopen to fixed.
- Root cause categories for recurrence.
- Share of issues with corresponding regression tests, if collectible.

### Configuration and data reliability perspective

Display:

- Scanner/analyzer version.
- Quality profile and gate revision.
- Baseline, source SHA, and base SHA.
- Successful/failed analyses.
- Missing or unimported report counts.
- Changes to exclusions and source scope.

Do not build a dashboard from multiple sources without synchronizing timestamps and definitions. If the issue tracker, CI, and quality platform update asynchronously, display the timestamp and source for each metric.

## 11. Workflow for handling new findings

New findings should follow a consistent flow:

1. **Intake:** record issue key, rule, location, commit, and PR.
2. **Verify:** read the code path, understand trigger conditions, and assess whether the finding is real.
3. **Classify:** severity, impact, scope, confidence, and exploitability if security-related.
4. **Prioritize:** handle immediately, before merge, in sprint, or on a time-bound backlog.
5. **Assign ownership:** designate owner/team and review date.
6. **Remediate:** fix the root cause, not merely silence the alert.
7. **Add verification:** regression tests, boundary tests, or supplemental analysis.
8. **Confirm:** rerun analyzer on the new commit and verify the finding disappears.
9. **Monitor:** observe subsequent analysis runs for recurrence.

Do not close a finding simply because the alert disappeared after excluding the file. If a finding becomes invalid due to architectural or rule changes, record evidence and the appropriate status.

## 12. Managing backlog by risk and capacity

Backlogs are usually larger than capacity in a single sprint. Prioritize based on impact and evidence.

A prioritization model may consider:

- Analyzer-assigned severity.
- Impact on users or data.
- Exploitability and exposure for security findings.
- Frequency the code path executes.
- Blast radius when failure occurs.
- Age and overdue status.
- Fix cost and regression risk.
- Relationship to ongoing changes.

Items can be grouped into:

- **Fix immediately:** critical, high-risk, or release-blocking issues.
- **Fix in current change:** findings in the code path being edited that can be safely addressed.
- **Schedule in sprint:** significant-impact issues requiring planning.
- **Time-bound monitoring:** accepted risks or findings needing more evidence.
- **Justified dismissal:** false positives or inapplicable findings.

Do not use severity alone as the handling order. A medium finding in a payment flow may take priority over a high finding in unreachable code, depending on evidence and the system's risk model.

### Boy Scout Rule and scope boundaries

When editing an area, teams can clean up a few nearby old issues if risk is low and test protection is sufficient. However, do not turn every PR into a massive refactoring project. Keeping changes well-scoped makes review, testing, and rollback easier.

## 13. Investigating reopened regressions by root cause

When a finding returns, fixing only the new location may not suffice. Find out why the previous fix did not hold.

Investigation questions:

- Did the previous fix address the root cause or only block a symptom?
- Was there a test reproducing the bug before fixing?
- Do tests assert the failure condition or only check general output?
- Did another release branch or module fail to receive the fix?
- Did refactoring alter control flow or drop validation?
- Did reviews miss the finding due to alert fatigue?
- Was a rule/profile altered or disabled between the two analyses?
- Did a suppression/exclusion hide the finding temporarily?

### Categorizing recurrence causes

| Cause category | Example | Improvement action |
|---|---|---|
| Incomplete fix | Fixed only one call site | Inspect other call sites and shared abstractions |
| Missing regression test | No test for recurrence condition | Add reproduction and boundary tests |
| Missing merge/cherry-pick | Maintenance branch missed fix commit | Audit branch synchronization strategy |
| Refactor stripped protection | Validation dropped during structural change | Add contract tests and review checklist items |
| Rule/config drift | Rule disabled or different profile | Govern configuration and audit |
| Identity shift | Tool created new issue key after rename | Link old/new findings with evidence |
| False closure | Finding closed before verification | Tighten status transition conditions |

Every serious recurrence should record its root cause and preventive action. The goal is to improve tests, reviews, configurations, or fixing practices, not merely reduce reopened counts on a dashboard.

## 14. Real-world example: null-handling finding fixed and returning

Suppose the analyzer detects a method that may dereference a null object in an order-creation flow.

### First detection

- Finding generated on PR 142.
- Issue key is Q-381.
- Rule warns about null dereference.
- Team confirms an execution path where input data is missing.
- Developer adds validation and a test for null input.
- Analyzer reruns on the new commit; finding is gone.
- Issue Q-381 is marked Fixed.

### Recurrence

A later PR refactors the order-creation method and changes how customer info is fetched. The old validation is bypassed in a new branch. The analyzer detects the issue again.

If the tool recognizes the same identity, Q-381 transitions to Reopened. If the fingerprint differs because the file or structure changed, the team creates a new finding Q-527 and links it to Q-381 after verifying the same root cause.

### Remediation steps

1. Compare the diff of the previous fix with the refactoring change.
2. Identify the input condition causing validation to be skipped.
3. Add tests covering both the old call path and the new call path.
4. Centralize validation into a shared point if design permits.
5. Run unit tests, module tests, and the analyzer.
6. Verify the finding disappears on the new commit.
7. Record recurrence with root cause noted as missing test coverage for the refactored branch.
8. Revisit review checklists for changes touching the order-creation flow.

In reports, distinguish reopened findings from new findings. Counting only total open issues hides whether previous fix quality is problematic.

## 15. Interpreting trends without creating perverse incentives

Quality metrics can be inadvertently manipulated if turned into individual quotas. Examples:

- Reducing findings by adding broad exclusions.
- Increasing resolved counts by bulk-marking false positives.
- Shrinking backlogs by shifting baselines.
- Increasing coverage with tests lacking meaningful assertions.
- Reducing complexity by splitting methods while increasing coupling.
- Reducing recurrence by failing to link new findings to old ones.

To curb perverse incentives:

- Measure at the team, module, or product level instead of individual rankings.
- Publish metric definitions and exception handling rules.
- Report both absolute counts and rates.
- Track changes to exclusions, profiles, and baselines.
- Separate fixed, false positive, accepted risk, and duplicate.
- Inspect test quality and code reviews alongside metrics.
- Read trends across multiple periods rather than concluding from one snapshot.

Metrics are signals to ask questions and choose actions. They do not automatically prove causes or overall quality.

## 16. Setting improvement goals and quality gates

Teams can set phased goals:

- Introduce no new critical findings into new code.
- Prevent new code coverage from dropping below an agreed threshold.
- Reduce overdue backlogs per module.
- Reduce reopened findings by adding regression tests.
- Shorten resolution time for high-risk findings.
- Prevent new duplication or complexity from exceeding policy.

Quality gates should focus on measurable, meaningful conditions for current changes. For instance, gates can check new findings by severity, new code coverage, and new duplication where supported. Legacy backlogs should be managed under separate goals and plans to avoid blocking every PR with historical technical debt.

### Setting verifiable goals

A good goal requires:

- Specific metric and definition.
- Baseline or initial measurement period.
- Target value and deadline.
- Project/module scope.
- Data source.
- Action owner.
- Exception handling approach.

Example: "Over the next three sprints, reduce overdue high-severity findings in the order module from 18 to under 10, introduce zero new critical findings on PRs, and add regression tests for every confirmed reopened finding." This goal has clearer scope, timeframe, and actions than a generic goal like "improve code quality".

## 17. Controlling data quality and tool changes

Trends are meaningful only when data collection is sufficiently stable. When analyzers, profiles, or source scopes change, finding counts can shift even if source code is unchanged.

Record in every analysis run:

- Commit SHA and branch/PR key.
- Base commit or baseline.
- Scanner/analyzer version.
- Quality profile and quality gate revision.
- Source/test scope and exclusions.
- Coverage report identity and creation timestamp.
- Analysis task/run ID.
- Report upload and processing status.

When upgrading an analyzer or enabling new rules, run test analyses on the same before/after commit to gauge impact. If findings rise due to better tool detection, record that as a change in detection capability rather than concluding the team introduced more bugs. Similarly, fewer findings from dropped rules or excluded files do not prove code improved.

### Handling missing data

If a scanner failed to run, a coverage report is missing, or the server did not receive the report, do not record finding count as 0. A value of 0 means analysis succeeded and found zero issues by definition; missing data means no conclusion is available. Dashboards should distinguish:

- Analysis completed with zero findings.
- Analysis completed with findings.
- Analysis failed or incomplete.
- Report missing or stale.
- Data unavailable for the selected scope.

Do not convert an analysis error state into a pass or use an old snapshot to fill missing data without explicit notation.

## 18. Checklist for tracking new, backlog, and reopened issues

- [ ] Agreed definitions for new, existing/backlog, resolved, and reopened.
- [ ] Findings have issue keys/fingerprints and metadata for traceability.
- [ ] Distinguished finding count from defect count.
- [ ] Baselines defined by specific commits or clear rules.
- [ ] PR analysis uses exact source SHA, target/base SHA, and merge base.
- [ ] New findings displayed inline on diff when supported by tool.
- [ ] Backlog analyzed by severity, age, module, and owner.
- [ ] Fixed confirmed only after appropriate analysis/test verification.
- [ ] False positives and accepted risks have rationale, approver, and scope.
- [ ] Reopened issues linked to prior handling history.
- [ ] Regression tests added for reopened bugs.
- [ ] Dashboard separates new, backlog, resolved, and reopened.
- [ ] Metrics have clear formulas, denominators, timestamps, and data sources.
- [ ] Coverage, duplication, and complexity measured over exact new code scope.
- [ ] Analyzer/profile/baseline changes annotated when interpreting trends.
- [ ] Analysis failures or missing reports are not treated as zero findings.
- [ ] Improvement goals have baselines, deadlines, owners, and actions.
- [ ] Metrics used to improve teams and processes, not rank individuals.

Tracking new issues, backlog issues, and reopened regressions helps teams understand both the impact of current changes and the durability of previous fixes. When findings have stable identities, clear baselines, evidence-backed status transitions, and dashboards separating each issue group, teams can prioritize backlogs, protect new code with quality gates, and uncover why bugs return. Combining counts with age, severity, coverage, duplication, complexity, and fix lead time establishes a stronger foundation for continuous code quality improvement.
