# Aggregating New Code and Overall Code Without Conflating Them

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate continuous code quality inspection into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. Quality reports need to help two groups of readers answer two questions: does the current change introduce additional risk into the codebase, and what is the overall quality of the codebase?

These two questions are related, yet not identical. **New Code** reflects the portion of code identified as new relative to a baseline; **Overall Code** reflects the entire analyzed code scope. New Code is usually a subset of Overall Code. Therefore, reports must present these two scopes separately, explain their definitions and comparison milestones, and avoid summing the two datasets as if they were disjoint.

Looking only at Overall Code in a long-lived project can bury every new change under legacy technical debt metrics. Looking only at New Code can keep new changes clean while letting teams miss rising overall technical debt or unaddressed legacy hotspots. A useful report places both perspectives side by side, explains how metrics are computed, and points out actions suited to each scope.

This lesson explains how to distinguish New Code and Overall Code, choose baselines, aggregate issues and metrics, read trends, avoid double counting, and design dashboards and reports for PRs, modules, and entire projects.

## 1. Two Scopes Answering Two Different Questions

### 1.1. What Is New Code?

New Code is the portion of code identified by the tool as new according to a reference point (baseline) and project policy. This scope can be determined from:

- Lines added or modified compared to the PR's target branch.
- Changes since a commit or release version.
- Code created within a configured time window.
- Platform-specific New Code determination rules.

Exact definitions depend on the tool and configuration. Some platforms count added and modified lines; some focus on new lines; some metrics only support New Code under certain analysis types. Do not assume all scanners use the same algorithm.

New Code is typically used to evaluate the quality of current changes, such as:

- Are there new severe issues?
- Does coverage of the changed portion meet requirements?
- Does the PR introduce duplication?
- Are critical rules violated in the new portion?
- Did the PR's Quality Gate pass?

### 1.2. What Is Overall Code?

Overall Code is the entire code scope included in the current analysis run, based on source scope, languages, exclusions, and project configuration.

This scope may include:

- Unchanged legacy code.
- Recently added or modified code.
- Code across analyzed modules.
- Files included in the corresponding metrics.
- Areas still carrying issues from prior analyses.

Overall Code helps answer:

- How many open issues remain in the project?
- What is the coverage of all eligible code?
- Is overall duplication trending up or down?
- Which modules have high complexity or issue density?
- Where is legacy technical debt concentrated?
- How has codebase quality changed across releases?

### 1.3. New Code Typically Resides Inside Overall Code

The analyzed codebase can be conceptualized as follows:

~~~text
Overall Code
+--------------------------------------------------+
|                                                  |
|   Legacy / Existing Code                         |
|   +------------------------------------------+   |
|   |                                          |   |
|   |       New Code per baseline              |   |
|   |       +--------------------------+       |   |
|   |       | Added or modified lines  |       |   |
|   |       +--------------------------+       |   |
|   |                                          |   |
|   +------------------------------------------+   |
|                                                  |
+--------------------------------------------------+
~~~

This diagram illustrates only the conceptual relationship. Depending on how a platform classifies lines and issues, exact boundaries may vary. The key point is that New Code is not an independent set to be added on top of Overall Code. When reporting both, state the subset relationship and the active definition.

### 1.4. Two Scopes Require Two Kinds of Action

| Scope | Key Question | Typically Appropriate Action |
|---|---|---|
| New Code | Does the current change degrade quality or create new problems? | Fix in PR, add tests, review rules, meet Quality Gate |
| Overall Code | Where are technical debt and overall quality standing? | Build backlog, prioritize hotspots, plan module-level improvements |
| Both | How do new changes affect overall health? | Compare before/after snapshots and note scope changes |

A PR can pass the New Code Gate while Overall Code still contains many legacy issues. There is no contradiction: the PR did not increase issues under the new-code policy, while legacy technical debt still needs management.

## 2. The Baseline Determines the New Code Scope

The baseline is the reference point for determining what counts as new code. Choosing an unclear baseline makes New Code reports inconsistent, causing the same change to be classified differently across runs.

### 2.1. Ways to Define a Baseline

| Definition Method | Meaning | Common Use Case |
|---|---|---|
| Compare against target branch | Measures PR changes relative to target branch | PR validation |
| Compare against commit | Uses a specific revision as the milestone | Branches or migrations with a fixed reference point |
| Compare against release | Measures changes since a released version | Tracking quality within a release cycle |
| By time window | Defines new code by days or duration | Periodic dashboards |
| Platform automatic mechanism | Platform picks milestone per project config | Projects using product defaults |

Teams should choose a baseline aligned with their Git workflow, release cadence, and how quality gates are enforced. Never shift baselines merely to make New Code figures look better.

### 2.2. PR Baselines and Dashboard Baselines Can Differ

PRs usually compare the source branch against the target branch. A project dashboard might use a release baseline or time window. Consequently, New Code numbers on a PR do not necessarily equal New Code numbers on the project-wide dashboard.

When presenting a report, clearly state:
- Project and branch scope.
- Baseline or target branch.
- Reference commit or release.
- Time period if applicable.
- Analysis timestamp.
- The tool's New Code definition.

If a report omits the baseline, readers cannot tell which changes a metric is measuring.

### 2.3. A Wrong Baseline Can Skew the Entire Report

Some causes:

- Pipeline checks out the wrong target branch.
- Shallow clone lacks Git history or merge base.
- Main branch changed but project config was not updated.
- Release baseline was not updated after a release.
- SCM metadata was not passed to the scanner.
- File renames or moves were not detected as expected.
- A formatter caused diffs to show many unintended changed lines.

When New Code spikes unexpectedly, check diffs, SCM history, branch metadata, and baseline before concluding that recent code introduced many issues.

### 2.4. Logging Baseline Changes

Each time a baseline changes, record:

- Old milestone and new milestone.
- Reason for change.
- Affected projects and branches.
- Effective date.
- Approver.
- Which metrics or issues might be reclassified.

Time-series reports need to annotate these changes. Otherwise, readers may mistake baseline-driven shifts for improvements or regressions in code quality.

## 3. Do Not Sum New Code and Overall Code Into One Total

This is a common interpretation error. If New Code is a subset of Overall Code, adding the two counts double-counts part of the data.

Example:

- Overall Code has 120 open issues.
- Of these, 18 issues are classified under New Code.

You cannot conclude the project has 138 issues by adding 120 and 18. The 18 are already included in the 120 if both reports use the same scope and issue definitions.

Appropriate presentation:

| Metric | New Code | Overall Code | Interpretation |
|---|---:|---:|---|
| Open issues | 18 | 120 | 18 is the New Code portion within the total of 120 |
| Coverage | 86% | 74% | Two ratios using different line scopes |
| Duplication density | 2.1% | 9.4% | New Code reflects new parts; Overall reflects entire scope |
| Complexity | Per tool reporting capability | Per tool reporting capability | Must state metric and unit; not every platform computes identically |

Not all tools provide New Code metrics for every indicator. If data is unavailable, write "not supported" or "not applicable" for the exact reason; do not derive it by subtracting one portion from Overall.

### 3.1. Distinguishing Newly Introduced Issues from Existing Open Issues

A report can contain at least three types of issue counts:

- **New issues introduced:** issues newly created during the period or within the change.
- **Open issues in New Code:** issues currently open that belong to the New Code scope per baseline.
- **Open issues in Overall Code:** all issues currently open within the analysis scope.

These three numbers are not interchangeable. An issue created in an earlier PR may remain a new issue in the release scope yet no longer belong to the current PR. A new issue fixed and closed within the same period may appear in newly introduced counts but not in end-of-period open counts.

When reporting, clarify whether a figure is flow (introduced during the period) or stock (existing at the snapshot timestamp).

### 3.2. Avoiding Summing Issues Across Analysis Runs

A PR can be analyzed multiple times as a developer pushes more commits. The same finding can appear in multiple analysis snapshots. Summing issue counts across all runs causes duplicate counting.

To aggregate occurrences, choose a rule:
- Count only the final analysis of each accepted revision.
- Track issues via stable identifiers if the platform supports them.
- Distinguish created, updated, transitioned, and closed issues.
- Do not sum snapshots as though they were independent events.

## 4. How to Aggregate Metrics Across Each Scope

Not every metric aggregates with the same calculation. Counts, ratios, complexity scores, and distributions need separate handling.

### 4.1. Issue Count

For issue counts, unique issues can be counted by project or module if:

- The same status filter is used.
- Severity and category definitions match.
- The snapshot timestamp is the same.
- Issues do not overlap across modules or branches.
- There is a rule determining whether an issue belongs to New Code or Overall.

If the same finding appears across multiple branches or analyses, choose a single scope to avoid double counting.

### 4.2. Coverage

Coverage is the ratio of eligible code executed by tests, per the tool's definition. When aggregating across multiple modules, do not average module coverage percentages if module sizes differ.

Example:

| Module | Lines to cover | Covered lines | Coverage |
|---|---:|---:|---:|
| A | 100 | 60 | 60% |
| B | 400 | 360 | 90% |
| Total | 500 | 420 | 84% |

The arithmetic mean of 60% and 90% is 75%, which does not reflect the ratio across total lines. Total coverage is calculated as:

\[
\text{Total coverage} =
\frac{\sum \text{Covered lines}}
{\sum \text{Lines to cover}}
\times 100\%
\]

\[
= \frac{60 + 360}{100 + 400} \times 100\% = 84\%
\]

When calculating New Code coverage, you must use the numerator and denominator belonging strictly to the New Code scope. Do not subtract New Code coverage from Overall coverage or average the two percentages.

### 4.3. Duplication

Duplication density typically relies on the number of lines counted as duplicated and total eligible lines within scope. Exact counting rules depend on the platform.

When aggregating modules, if the metric provides clear numerators and denominators, sum the components and recompute the ratio:

\[
\text{Duplication density} =
\frac{\sum \text{Duplicated lines}}
{\sum \text{Eligible lines}}
\times 100\%
\]

Do not average duplication percentages across modules of differing sizes. Also ensure cross-module clone groups are neither double-counted nor missed according to the tool's definition.

### 4.4. Complexity

Complexity comes in multiple types: cyclomatic, cognitive, nesting, or analyzer-specific metrics. Always specify:
- Complexity type.
- Unit of measurement (function, method, class, or module).
- Aggregation method.
- Thresholds or categorization.
- New Code or Overall scope.

Summing complexity points across many functions does not automatically express maintainability. Averages can also obscure a few very high hotspots. Reports should look at distributions, counts of functions exceeding thresholds, maximum values, and hotspot locations.

If the platform only reports complexity issues per function, do not fabricate a "total complexity" by summing points and treating it as a standalone measure.

### 4.5. Not Every Metric Can Be Aggregated

Some metrics have specialized formulas or denominators. Before aggregating, determine:
- Whether the metric is a count, ratio, duration, score, or status.
- Whether it has a numerator/denominator.
- Whether components can be summed.
- Whether modules overlap.
- Whether the analyzer and version are identical.
- Whether source scope and exclusions match.

If meaningful aggregation is impossible, report by module or use distributions rather than creating an artificial total.

## 5. Reporting Issues by New Code and Overall Code

Issue reports should separate views while preserving links between them.

### 5.1. New Code Issues

New Code issues show reviewers what problems the current change introduces. They can be grouped by:
- Severity or impact.
- Category: bug, vulnerability, code smell, or platform category.
- Rule ID.
- Module and file.
- Status.
- Owner.
- PR or commit that introduced the issue.

For PRs, prioritize new issues and directly modified issues. Do not force reviewers to read through the entire legacy backlog to understand the current gate.

### 5.2. Overall Issues

Overall issue reports serve technical debt management. They should display:
- Total open issues.
- Distribution by severity/category.
- Modules with many or severe issues.
- Issue aging.
- Issues created, handled, and closed during the period.
- Issues with owners and tickets.
- Active exceptions or accepted risks.

Total issue count alone does not indicate good or bad quality without size and risk context. A large module may have more issues than a small module yet lower density; one severe security issue may outweigh dozens of minor code smells.

### 5.3. Distinguishing Stock and Flow

- **Stock:** number of issues open at a point in time.
- **Flow:** number of new issues, handled issues, or closed issues during a time window.

For example, the month begins with 100 open issues; during the month, 15 new issues appear and 22 are closed. Without classification or scope changes, 93 issues remain at month end. Reports should show both inflow and resolution, not just an end-of-period snapshot.

### 5.4. Existing Issues Can Still Affect New Code When Edited

An edited legacy line may be treated as New Code by the tool's definition. Related findings might then be reclassified or appear in the new scope. This does not mean every existing issue in the file automatically becomes a new issue.

Reports must state the baseline and detection rules. When issues transition states, distinguish:
- Existing finding that was fixed.
- New finding introduced in the changed portion.
- Existing finding that still remains.
- Finding moved or whose fingerprint changed.
- Finding suppressed or accepted under an exception.

## 6. Reporting Coverage Without Obscuring Legacy Debt

Coverage is easily misinterpreted if only a single percentage is displayed.

### 6.1. New Code Coverage

New Code coverage answers: how thoroughly has code classified as new been executed by tests? This metric is useful for PRs and releases because it encourages testing newly added or modified logic.

Check:
- Lines to cover or conditions needing coverage.
- Covered lines.
- Branch coverage if reported.
- Whether the report belongs to the right commit.
- Whether the New Code scope is accurate.
- Whether files were excluded from coverage.

High coverage does not prove strong test assertions or that every business case was tested. Inspect test cases and logic risk.

### 6.2. Overall Coverage

Overall coverage reflects eligible code across the entire project. It helps track legacy test debt and long-term trends.

Overall coverage can drop when:
- Large amounts of untested code are added.
- Scope is expanded.
- Exclusions are narrowed.
- A more complete report brings more source files into the denominator.

Overall coverage can rise when:
- Tests are added for existing code.
- Unused code is deleted.
- Scope or exclusions change.
- A previously missing report is restored.

Therefore, read percentages alongside eligible line counts and covered lines, not percentages alone.

### 6.3. Example: New Code Passes While Overall Is Low

Suppose a service has:
- Overall coverage: 58%.
- New Code coverage in PR: 92%.
- New Code Quality Gate: Passed.

This can be an expected outcome: the PR is well-tested, while much existing code still lacks tests. The report needs to show two facts:
- The current PR meets the coverage target for its changes.
- The project carries coverage debt that needs planning.

Do not fail a PR merely because all legacy code has not met a new threshold if team policy focuses on New Code. Equally, do not consider 58% Overall coverage solved just because the PR passed.

### 6.4. When Overall Rises While New Code Drops

This happens when a team adds tests for legacy code, yet a new PR leaves part of its logic uncovered. The two trends do not contradict each other because their scopes differ.

The report should point out:
- Overall coverage increased from covering more existing code.
- New Code coverage fell because recent changes lack tests.
- The PR needs added tests if the gate or policy requires it.
- Legacy backlog is still improving.

## 7. Reporting Duplication Across Both Scopes

Duplication on New Code prevents PRs from adding fresh copies. Overall duplication reveals the degree of repetition across the whole codebase.

### 7.1. New Code Duplication

Determine:
- Number of duplicated lines or blocks in New Code.
- Total eligible lines in New Code.
- Gate threshold.
- Clone locations.
- Whether it is boilerplate or generated code.
- Whether clones share the same business rule and reason to change.

Low duplication on a PR does not guarantee good overall design. Identical business logic written with different structures may go undetected by the tool.

### 7.2. Overall Duplication

Overall duplication identifies modules with many clone groups and maintenance debt. Prioritize by:
- Duplication level.
- Number of duplicate locations.
- Frequency with which duplicates are modified together.
- Bug history caused by inconsistent behavior.
- Business criticality.
- Feasibility of extracting an appropriate abstraction.

Do not refactor merely to lower a percentage. Two similar blocks belonging to independent business domains that evolve separately may be better left separate.

### 7.3. Same Percentage, Different Scale

Module A has 5% duplication across 1,000 lines—roughly 50 duplicated lines. Module B has 5% across 20,000 lines—roughly 1,000 lines. The percentages match, while the scale and areas needing investigation differ.

Reports should allow drilling down to line counts, clone groups, and locations instead of showing density alone.

## 8. Reporting Complexity by New Code and Overall Code

Complexity can be reported per function, method, class, or rule issue. Not every tool provides the same metrics on New Code.

### 8.1. New Code Complexity

Where supported, New Code complexity helps review new or modified functions that introduce hard-to-follow branches and control flow. Check:
- New or modified functions.
- Complexity type.
- Branch count and nesting depth.
- Function responsibility.
- Tests for critical paths.
- Whether complexity grew due to necessary business logic or unclear design.

### 8.2. Overall Complexity

The Overall view helps locate long-standing hotspots. Do not sort solely by the highest score. Combine:
- Complexity.
- Change frequency.
- Defect history.
- Coverage.
- Coupling/fan-out.
- Business impact.

A complex function that is stable and well-tested may rank below a moderately complex function that changes frequently and repeatedly causes bugs.

### 8.3. Avoid Creating Meaningless Composite Scores

If a report blends cyclomatic and cognitive complexity into one number without a clear normalization scheme, readers cannot interpret it. Display each metric separately with its unit and threshold.

If an internal hotspot index is needed, publish its formula, weights, and limitations; do not label it as a native scanner metric.

## 9. Structure of a Useful Quality Report

A good report is more than a table of numbers. It must convey scope, timestamp, baseline, changes, and actions.

### 9.1. Executive Summary Section

Should summarize:
- Project and branch.
- Revision or release.
- Analysis timestamp.
- New Code baseline.
- Quality Gate status.
- Notable new risks.
- Overall Code trends.
- Decisions or actions needed.

The summary should answer "is anything needing attention?" before diving into details.

### 9.2. New Code Table

Example structure:

| Metric | Value | Threshold/Policy | Status |
|---|---:|---:|---|
| New severe issues | 0 | 0 | Passed |
| New Code coverage | 88% | Minimum 80% | Passed |
| New Code duplication | 1.4% | Maximum 3% | Passed |
| New Code complexity violations | 1 | Review per rule | Review required |
| Analysis status | Completed | Completed | Passed |

Numbers are illustrative only. Real reports should link to source reports and confirm which metrics the tool supports.

### 9.3. Overall Code Table

| Metric | Current Snapshot | Previous Snapshot | Trend | Action |
|---|---:|---:|---|---|
| Open issues | 120 | 134 | Decreasing | Continue addressing hotspots |
| Overall coverage | 74% | 71% | Increasing | Prioritize modules lacking tests |
| Duplication density | 9.4% | 10.1% | Decreasing | Monitor remaining clone groups |
| Functions exceeding complexity threshold | 17 | 19 | Decreasing | Review frequently changing hotspots |

Values must share definitions, scope, analyzer, and comparison conditions. If baselines or exclusions changed, annotate them so readers do not misinterpret the trend.

### 9.4. Variance Explanation Section

Reports should state why numbers changed:
- Code changes.
- Modules added or removed.
- Tests added.
- Baseline changed.
- Source scope or exclusions changed.
- Scanner or rule profile upgraded.
- Issue statuses updated.
- Missing reports restored.

Not every metric shift reflects code quality. Some result from configuration or measurement adjustments.

### 9.5. Action Section

Each action should include:
- Problem description.
- Evidence.
- Scope.
- Owner.
- Priority.
- Related ticket or PR.
- Completion criteria.
- Review date.

New Code issues typically tie directly to PRs. Overall debt can tie to module backlogs or engineering plans.

## 10. Comparing Snapshots and Trends Over Time

A snapshot shows the state at a point in time. A trend shows how that state evolves. Both are needed.

### 10.1. Comparing Within the Same Scope

When comparing two snapshots, keep constant:
- Project and branch.
- Source scope and exclusions.
- Baseline or New Code definition.
- Analyzer and rule profile.
- Metric definitions.
- Counted issue statuses.
- Aggregation method.

If constancy cannot be maintained, note the changes and avoid causal claims.

### 10.2. Per-PR New Code Differs from Release New Code

New Code for a single PR is typically the diff against its target branch. New Code for a release may be all changes since the previous release. An issue may appear in multiple PR analyses yet should only be counted once in an inflow report per chosen rules.

If aggregating New Code across multiple PRs:
- Define which final head revision represents each PR.
- Avoid double-counting issues across pushes.
- Distinguish merged PRs from closed PRs.
- Pick a release milestone or time window for the aggregate report.
- Track unique issues via platform identifiers whenever possible.

### 10.3. Issue Inflow and Resolution Rate

A report can track:
- New issues created in the period.
- Issues fixed or closed in the period.
- Issues remaining open at period end.
- Reopened issues.
- Issues transitioned to false positive or accepted risk.
- Issues recreated due to fingerprint or location shifts.

State clearly which statuses are included in totals. If a finding moves from Open to Accepted Risk, the Open count drops even though the risk may persist. Do not report it as if the problem were fixed.

### 10.4. Annotating Events That Shift Numbers

Examples:
- Day 05: updated baseline to new release.
- Day 10: added payment module to source scope.
- Day 15: upgraded analyzer and quality profile.
- Day 20: excluded generated folder from coverage.

Annotate these events on trend charts or inside the report. Otherwise, readers might blame new code for a coverage drop whose denominator actually grew due to scope expansion.

## 11. Aggregating from Module to Project and Portfolio

When reporting across multiple modules, avoid losing meaning through improper aggregation.

### 11.1. Aggregating Counts

Issue counts can be summed across modules if each issue belongs to a single module in report scope and is not double-counted across branches or clones. Keep severity, category, and status filters consistent.

### 11.2. Aggregating Ratios

Coverage and duplication density require combined numerators/denominators if the tool provides the needed components. Do not average percentages across differently sized modules.

Coverage example:
- Module A: 60/100 = 60%.
- Module B: 360/400 = 90%.
- Project: 420/500 = 84%.

The arithmetic mean of 75% is not total coverage.

### 11.3. Aggregating Complexity

Do not mechanically sum or average complexity. Instead report:
- Number of functions exceeding thresholds.
- Distribution by complexity bands.
- Top hotspots.
- Modules with many hotspots.
- Hotspots combined with change frequency and defect history.

### 11.4. Portfolios Require Context

Across multiple repositories in an organization, do not compare ratios without accounting for language, analyzer, rule profile, and product type. Portfolio reports should group by project type and display measurement metadata.

### 11.5. Avoid Simplistic Rankings

Ranking teams by raw issue counts or coverage can encourage metric gaming. Teams with large codebases or long-lived legacy systems may be unfairly disadvantaged. Use reports to spot needed support, risks, and trends—not as a single metric for evaluating individual performance.

## 12. End-to-End Example: A PR and a Service-Wide Report

A payment service has 40,000 eligible lines of code. Its current Overall report shows:
- 72% coverage.
- 8.5% duplication density.
- 95 open issues.
- 14 functions exceeding the internal complexity threshold.

A PR adds a refund flow with 180 lines of New Code against the target branch baseline. PR analysis shows:
- 90% New Code coverage.
- 1.1% New Code duplication.
- No new severe issues.
- One low-severity code smell requiring review.

### 12.1. Proper Interpretation

The PR can pass the Quality Gate if mandatory conditions are met. That means the current change satisfies policy. It does not mean:
- Overall coverage rose to 90%.
- Service-wide duplication dropped to 1.1%.
- Total service issues dropped to one.
- The 14 complex functions were fixed.

The New Code figures describe the PR's changes. The Overall figures describe the entire service.

### 12.2. Side-by-Side Reporting Table

| Metric | PR New Code | Service Overall |
|---|---:|---:|
| Coverage | 90% | 72% |
| Duplication density | 1.1% | 8.5% |
| Issues | 0 new severe issues; 1 code smell to review | 95 open issues |
| Complexity | One new finding to review | 14 functions exceeding internal threshold |
| Conclusion | Gate passed per hypothetical policy | Remaining debt requires planning |

Do not sum the columns. New Code is a slice of Overall and uses a different scope.

### 12.3. Post-PR Actions

- Review the new code smell and decide whether to fix or document with justification.
- Preserve tests for the refund flow.
- Create backlog items for low-coverage modules.
- Prioritize high-complexity functions that change frequently.
- Inspect clone groups causing divergence in payment rules.
- Monitor Overall trends over upcoming releases.

## 13. Designing a Two-View Dashboard

Dashboards should guide users from overview to action.

### 13.1. New Code Area

May display:
- Quality Gate status.
- New issues by severity/category.
- New Code coverage and duplication.
- Rule violations in the PR.
- Commit, branch, baseline, and analysis time.
- Links to specific findings.

The goal is supporting merge decisions and reviewing current changes.

### 13.2. Overall Code Area

May display:
- Total open issues and severe issues.
- Overall coverage.
- Overall duplication.
- Complexity hotspots.
- Issue aging.
- Trends by release or over time.
- Modules with prioritized debt.

The goal is managing codebase health and improvement plans.

### 13.3. Essential Filters

- Project/repository.
- Branch.
- Module.
- Release.
- Time range.
- Baseline.
- New Code or Overall Code.
- Severity and category.
- Status.
- Analyzer or quality profile version.

Filters should clearly display the active scope. When a user switches from New Code to Overall, the dashboard should update labels and explain how metrics shift with scope.

### 13.4. Avoid Color-Only Dashboards

Green/red colors aid quick recognition but are not enough to understand results. Include:
- Value and unit.
- Threshold.
- Scope.
- Baseline.
- Timestamp.
- Trend.
- Evidence link.
- Next action.

Do not use a Passed badge to obscure high Overall debt or missing metric data.

## 14. Common Mistakes When Reading Reports

1. **Summing New Code and Overall Code:** double-counts New Code already contained in Overall.
2. **Treating New Code as all recent code by date:** ignores the tool's baseline definition.
3. **Treating Overall Code as legacy code only:** Overall usually includes both new and old code.
4. **Comparing two PRs with different baselines as the same scope:** yields wrong trend conclusions.
5. **Averaging module coverage percentages:** ignores denominator size.
6. **Averaging duplication densities:** ignores eligible line counts.
7. **Summing complexity into a total score:** loses distributions and hotspots.
8. **Counting every analysis snapshot:** duplicates issues across multiple pushes.
9. **Treating Accepted issues as Fixed issues:** open counts fall while risk remains.
10. **Assuming lower metrics mean better code:** exclusions or source scope may have changed.
11. **Looking only at the Quality Gate:** overlooks Overall technical debt.
12. **Looking only at Overall:** misses new problems introduced by PRs.
13. **Omitting analyzer/profile versions:** makes fluctuations unexplainable.
14. **Ranking teams by a single ratio:** ignores codebase size and characteristics.
15. **Not distinguishing stock from flow:** confuses currently open issues with issues introduced during a period.

## 15. New Code and Overall Code Aggregation Checklist

When creating or reviewing quality reports, verify:

- [ ] Report specifies project, branch, commit, and analysis time.
- [ ] Baseline and New Code definition are clearly stated.
- [ ] Overall Code is described as the full analyzed scope.
- [ ] New Code and Overall Code are presented separately.
- [ ] Two scopes are never summed as disjoint sets.
- [ ] Issue counts distinguish newly introduced, currently open, and closed issues.
- [ ] Same finding is not double-counted across multiple analysis snapshots.
- [ ] Coverage uses numerators/denominators matching the exact scope.
- [ ] Duplication density uses the proper denominator and tool definition.
- [ ] Complexity specifies metric type, unit, and aggregation method.
- [ ] Module ratios are not averaged when module sizes differ.
- [ ] Overall debt has an owner or tracking action.
- [ ] New Code issues link to PR/commit and resolution decision.
- [ ] Metrics are compared on matching scopes and configurations.
- [ ] Baseline, exclusions, source scope, and analyzer changes are annotated.
- [ ] Dashboard allows drilling down to modules and findings.
- [ ] Accepted, suppressed, and resolved states are distinguished.
- [ ] Report traces back to artifacts and analysis ID.
- [ ] Conclusions do not infer overall quality from a single metric.
- [ ] Next actions have owners, priorities, and completion criteria.

## Conclusion

New Code and Overall Code are two complementary perspectives, not two independent datasets to be added together. New Code keeps changes clean relative to a baseline; Overall Code reveals the current state of the entire analyzed scope and remaining technical debt. Reports need to state baseline, source scope, timestamp, and metric definitions; distinguish inflow from open stock; aggregate ratios via numerators and denominators rather than averaging percentages; and read complexity through distributions and hotspots. By placing both scopes side by side, linking findings to PRs or backlogs, annotating configuration changes, and assigning actions to owners, teams can keep new code healthy while improving the codebase with evidence without conflating the two goals.
