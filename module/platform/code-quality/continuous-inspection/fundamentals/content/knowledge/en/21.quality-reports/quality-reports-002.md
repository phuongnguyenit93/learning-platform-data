# Current Status, Trends, and Data Scope

Quality reports help teams understand what state the source code is currently in, how quality is changing, and which part of the system the numbers are calculated on. These three questions are related, yet they cannot replace one another:

- **Current status (snapshot):** analysis results at a specific commit, branch, pull request, or point in time.
- **Trend:** changes in findings and metrics across multiple analyses over time.
- **Data scope:** the set of code, branches, new-code period, modules, finding types, and input data used to generate the report.

A dashboard might show 82% coverage, 3.4% duplication, and 27 open findings. Those numbers are only meaningful when you know which commit and branch they belong to, whether the scope is new code or the overall project, which scanner version and configuration produced them, and how recent the data is.

In Continuous Inspection, reports must support concrete decisions: can a pull request be merged, is a branch healthy enough to release, which area is accumulating technical debt, and which changes should be prioritized. Mixing snapshots, trends, and scopes—or comparing data without a common basis—can lead a team to draw wrong conclusions even when the dashboard shows mathematically accurate numbers.

## 1. Three Information Layers in a Quality Report

| Layer | Question Answered | Example |
|---|---|---|
| Snapshot | What is the current state at which version? | Commit A's Quality Gate is Passed; new-code coverage is 84% |
| Trend | How has quality changed across multiple measurements? | New-code duplication decreased over four releases |
| Scope | Which data is included in the calculation? | Branch main, New Code Period since version 2.8, Java code under src |

All three layers should appear together or be accessible from the report. A trend chart without baseline and scope is hard to interpret. A snapshot without a commit SHA can be mistaken for a newer version's result. An aggregate metric without a denominator can hide shifts caused by excluded files.

### Example: Reading a Number

Suppose a dashboard shows:

- Coverage: 84%.
- Duplication: 3.4%.
- Open findings: 27.
- Quality Gate: Passed.

Before concluding the project has good quality, you need to know:

1. Which branch and commit SHA is this result for?
2. Are coverage and duplication measured on New Code or Overall Code?
3. Do the 27 findings include bugs, vulnerabilities, code smells, or all issue types?
4. Under which statuses and at what point in time are findings counted?
5. Which profile, thresholds, and baseline did the Quality Gate use?
6. Do the test report and coverage report belong to the same commit?
7. When was the data last updated?

A report can answer these questions directly or provide links to metadata and detail pages.

## 2. Snapshot: State at a Point in Time

A snapshot is the result of a single analysis or a selected milestone. It describes the state of the code at a specific version and does not by itself tell whether quality has improved or degraded compared to before.

A useful snapshot should include:

- Project and repository name.
- Branch, pull request, or release.
- Analyzed commit SHA.
- Target/base SHA if it is a PR analysis.
- Analysis timestamp and pipeline run ID.
- Scanner, plugin, and Quality Profile versions.
- Quality Gate along with individual condition results.
- Baseline or New Code Definition.
- File scope, languages, modules, and exclusions.
- Test, coverage reports, and input artifacts.
- Completion status of build, test, and analysis.

### Snapshot Example

| Attribute | Illustrative Value |
|---|---|
| Project | order-service |
| Branch | main |
| Commit | a1b2c3d |
| Analysis time | 2026-12-12 10:30 UTC |
| Scope | Overall project |
| New Code Definition | Since version 2.8 |
| Quality Profile | backend-profile-v3 |
| Quality Gate | new-code-gate-v2 |
| Coverage | 84% |
| Duplication | 3.4% |
| Open bugs | 12 |
| Open vulnerabilities | 2 |
| Open code smells | 13 |
| Gate status | Passed |

The values above merely illustrate presentation. Snapshots must come from an actual analysis run and accurately record that run's metadata.

### The Latest Snapshot Is Not Always the Most Valid Snapshot

A chronologically newer run might:

- Have analyzed an older commit due to a slow job.
- Have used a different scanner or profile.
- Be missing a coverage report.
- Be marked stale because the branch has already moved to a newer commit.
- Have completed the build but not the analysis.
- Lack a Quality Gate result yet.

Therefore, do not pick a snapshot solely by timestamp. Verify commit SHA, analysis status, configuration, and data completeness. For branches, the current result usually must match the HEAD required by policy. For PRs, verify both source and target refs.

## 3. Trend: Changes Across Multiple Analyses

A trend shows how a metric or status changes across multiple snapshots. It helps answer:

- Is new-code coverage rising or falling?
- Is duplication kept under control across pull requests?
- Are open vulnerabilities decreasing after remediation efforts?
- Which module is accumulating complexity?
- Is finding remediation time getting shorter?
- Does the Quality Gate frequently fail on a specific condition type?

A reliable trend requires a consistent data series. If baseline, scope, scanner, profile, or metric definition changed between data points, the chart should annotate that change.

### Trend Example

| Analysis Run | New-Code Coverage | New-Code Duplication | New Findings | Gate |
|---|---:|---:|---:|---|
| A | 72% | 5.1% | 8 | Failed |
| B | 76% | 4.8% | 6 | Failed |
| C | 81% | 3.9% | 3 | Passed |
| D | 84% | 3.4% | 2 | Passed |

The illustrative table shows metrics improving within the same scope. However, to conclude the trend is meaningful, verify that all four analyses used the same metric definitions, appropriate baselines, and equivalent configurations. If run C changed exclusions or the New Code Definition, part of the improvement may come from how the measurement was taken.

### Do Not Interpret Trends Only from Start and End Points

A metric can fluctuate because:

- New commits added or deleted many files.
- The New Code Period baseline was updated.
- The scanner or rule profile changed.
- Exclusions changed.
- A coverage report was missing in one run.
- Findings changed status or were deduplicated.
- The reference branch changed.

Check events during the time window and raw data at anomalous points. A chart line going up or down does not explain its own cause.

## 4. Data Scope: Identifying What the Report Is Measuring

Common scopes in Continuous Inspection:

| Scope | Meaning | Appropriate Question |
|---|---|---|
| Pull request | Diff or new-code portion of a PR as defined by the tool | Does this change meet merge conditions? |
| New Code Period | Code identified as new since baseline or within the period | Do recent changes maintain quality? |
| Branch | Results of a branch at a specific commit | What state is the development or release branch in? |
| Module / component | A part of the repository or system | Which area needs improvement? |
| Overall project | All code belonging to the project in the analysis run | What are overall technical debt and quality like? |
| Organization / portfolio | Aggregation across multiple projects | Where is support or investment priority needed? |

Not all tools support every scope or apply every metric identically. Reports must explicitly state the actual scope used, not just rely on tab or dashboard names.

### PR Diff Is Not the Same as New Code Period

A PR diff is usually determined by source branch, target branch, and the platform's comparison rules. A New Code Period on a branch is determined by a configured baseline and may span multiple commits or pull requests.

A PR may pass its Quality Gate while the branch still has findings from earlier PRs in the same period. Conversely, a branch may satisfy aggregate conditions even though a specific PR has a finding requiring review under PR policy. Read each report within its proper scope.

### New Code Is Not Synonymous with New Files

An edited existing file can contain new lines and belong to the New Code Period. A new file can be excluded if it resides in a generated directory or outside analysis scope. Exact determination depends on SCM, baseline, scanner, and configuration.

## 5. How Scope Affects Each Metric

The same metric name can answer different questions depending on scope.

| Metric | PR / New Code | Overall |
|---|---|---|
| Coverage | Test coverage of new code within the tool's measured scope | Coverage of all eligible code |
| Duplication | Duplicated lines calculated on the new code or PR scope | Duplicated lines across all eligible code |
| Complexity | Complexity of new/changed functions or components if the tool supports this scope | Complexity of components across the entire project |
| Bugs | New findings or those within the changed scope | Tracked bugs across the entire project |
| Vulnerabilities | New detections belonging to PR/New Code | Remaining detections in the overall scope |
| Code smells | New issues in the evaluated code portion | Accumulated maintainability issues |
| Technical debt estimate | Estimated remediation effort for the new-code scope | Estimate for findings across the whole project |

Not every metric has an identical New Code calculation. Some metrics are ratios, some are counts, and some are computed at the function or issue level. Read the tool's metric definition before putting it into an aggregate report.

## 6. Comparing Percentages Requires Keeping the Denominator Consistent

Ratios such as coverage and duplication depend on their denominators. When the denominator changes, the percentage can change even when the numerator stays the same.

### Coverage

A simple model:

`Coverage = Covered executable lines / Coverable executable lines × 100%`

Suppose snapshot A has 800 covered lines out of 1,000 coverable lines: coverage is 80%.

In snapshot B, the team adds 500 fully covered lines of code. Then:

`(800 + 500) / (1,000 + 500) × 100% = 86.7%`

Coverage rises because the new code has tests, yet you still need to check whether the uncovered old lines are critical. An increasing overall ratio does not prove every risky path has tests.

### Duplication

Conceptual model:

`Duplication = Duplicated lines / Eligible lines × 100%`

If duplicated lines stay at 100 while eligible lines grow from 2,000 to 3,000, the ratio drops from 5% to 3.3%. The team has not removed any duplicated code; only the denominator grew.

### Do Not Arbitrarily Average Ratios

Suppose two modules:

| Module | Covered / coverable | Coverage |
|---|---:|---:|
| A | 90 / 100 | 90% |
| B | 10 / 100 | 10% |

The simple average of the two ratios is 50%, which happens to match the combined ratio here because both denominators are equal.

If module A has 900/1,000 lines and module B has 10/100 lines:

- A coverage = 90%.
- B coverage = 10%.
- Simple average = 50%.
- Combined coverage = 910/1,100 = 82.7%.

When aggregating ratios, typically sum the numerators and denominators per the metric definition and recompute, if the tool allows. Do not average percentages of differently sized modules unless the reporting goal is genuinely "unweighted average across modules."

Also note that some metrics cannot be directly summed or aggregated. Average complexity, deduplicated finding counts, or function-level metrics require specific aggregation methods as defined by the tool.

## 7. Choosing a Baseline So Trends Are Comparable

New Code trends depend on the New Code Definition. Common options include:

- Previous version.
- Specific analysis.
- Number of days.
- Reference branch.

If the baseline changes, the set of code considered new can change. Then data points before and after may not share the same scope.

A report should record:

- Baseline type and baseline identifier.
- Reference branch or version if applicable.
- Effective date of the baseline.
- Timestamp when the baseline changed.
- Reason and approver.
- Affected findings or metrics.

When the baseline changes, start a new trend series or mark the transition point on the chart. Do not connect points with mismatched definitions and present them as a continuous trend.

## 8. Data Freshness and Completeness

A report can be accurate at generation time yet outdated relative to the current source code. Therefore, freshness is critical metadata.

Should display:

- Latest analysis timestamp.
- Analyzed commit SHA.
- Current branch HEAD if verifiable.
- Pipeline and analysis status.
- Ingestion time of test reports, coverage reports, and artifacts.
- Which data is missing or unevaluated.
- Whether the result is marked stale/superseded.

### Data Statuses to Distinguish

| Status | Meaning |
|---|---|
| Complete | Required steps and data are present |
| Pending | Analysis or data ingestion is not yet complete |
| Partial | Some data is present while another component is missing |
| Failed | Collection or analysis step errored |
| Stale | Results belong to a commit or configuration that is no longer current |
| Not applicable | Metric does not apply to that scope by definition |
| No data | No data to compute; not synonymous with zero |

Do not display No data as 0%. For instance, lacking a coverage report does not mean coverage is 0; it means there is no data to evaluate. Similarly, a scanner that did not run does not mean the project has zero findings.

## 9. Choosing Time Intervals for Trends

The time interval should fit the development cadence and the question being answered.

| Time Interval | Suitable For |
|---|---|
| Per commit or analysis run | Investigating recent fluctuations and PR feedback |
| Daily or weekly | Monitoring CI operations and finding remediation speed |
| Per sprint | Quality review within a development cycle |
| Per release | Comparing quality across versions |
| Quarterly | Evaluating long-term improvements and debt reduction investments |

Do not choose an interval too short if there are too few analyses or data fluctuates heavily. Nor should you aggregate quarterly if the team needs to catch a failing Quality Gate immediately in a pull request.

A report may offer multiple time granularities, but each chart must state how data is grouped: end-of-period snapshot, average, total new findings, open findings, or events occurring during the period.

### Distinguishing Stock and Flow

- **Open findings (backlog):** number of findings open at a point in time.
- **New findings:** number of new findings introduced during a time window.
- **Resolved findings:** number of findings resolved during the time window.
- **Reopened findings:** number of findings reopened during the time window.

For example, backlog dropping from 100 to 80 does not tell you the team fixed 20 findings if new findings arrived, findings were excluded, or statuses shifted due to tracking rules. Inspect both inflow and outflow to understand the change.

## 10. Reading Finding Trends Correctly

A finding report should distinguish:

- Finding counts by type: bug, vulnerability, code smell, hotspot.
- Severity or priority.
- Status and resolution.
- New, open, fixed, false positive, accepted risk, and reopened findings.
- Finding age and time to resolve.
- Branch, module, and owner.
- Whether findings belong to New Code or Overall.

### Example Backlog Over Time

| Week | Starting Open | New Findings | Resolved | Reopened | Ending Open |
|---|---:|---:|---:|---:|---:|
| W1 | 100 | 12 | 15 | 2 | 99 |
| W2 | 99 | 8 | 20 | 1 | 88 |
| W3 | 88 | 14 | 10 | 3 | 95 |

The table illustrates a simple flow. In real data, counts can also shift due to false-positive reviews, issue deduplication, rule profiles, or analysis scope. Identify the tool's counting rules so that the formula starting backlog + new - resolved + reopened matches ending backlog.

A small backlog does not automatically mean good quality if severe findings remain unaddressed. Analyze by severity, age, and impact.

## 11. Breaking Reports Down by Module and Ownership

An overall report gives the big picture, yet can hide troubled areas. Drill-downs should support:

- Module or component.
- Language.
- Repository and branch.
- Team or CODEOWNERS.
- Finding type and severity.
- New Code and Overall.
- Release or product.

For example, system-wide coverage might be 85%, while the access-control module sits at 55%. An average number can conceal high-risk areas.

When breaking data down, ensure each finding or line of code is counted strictly according to rules. If modules overlap or the same file appears in multiple groups, the sum across groups can exceed the project total. Reports must clarify whether figures are additive.

### Breakdown Is Not People Ranking

Data by team or owner should be used to identify where support, rule tuning, testing, or architectural improvements are needed. Do not use raw finding counts to evaluate individual productivity because complexity, code scope, work types, and risk levels vary across teams.

## 12. Designing Dashboards by User Role

Not everyone needs the same dashboard. Content should match the decision the viewer must make.

| Viewer | Key Question | Content to Prioritize |
|---|---|---|
| Developer | What do I need to fix in this change? | New findings, locations, evidence, actions, tests, and gate |
| Reviewer | Is the PR eligible to merge? | PR diff, Quality Gate, severe findings, new-code coverage |
| Tech lead | Which modules are creating maintenance costs? | Complexity, duplication, hotspots, backlog, and trends |
| Engineering manager | Is quality improving over time? | Trends, risk distribution, remediation time, gate pass rate |
| Security team | Which security risks need handling? | Vulnerabilities, hotspots, severity, exposure, owner, and age |
| Release manager | Which data backs this release? | Commit/tag, snapshot, gate, test status, exceptions, and freshness |

A good dashboard does not just have many charts. It needs to let viewers navigate from aggregate metrics down to modules, findings, commits, and evidence.

## 13. Quality Gate Reports and Release Decisions

A Quality Gate is a decision based on configured conditions. Reports should display:

- Passed, Failed, Pending, or Not Evaluated.
- Which conditions passed and which failed.
- Metric, operator, threshold, and actual value.
- Scope of each condition.
- Baseline and New Code Definition.
- Evaluated commit SHA.
- Exceptions or resolutions affecting calculations.
- Timestamp and policy version.

Example:

| Condition | Scope | Actual | Threshold | Result |
|---|---|---:|---:|---|
| New code coverage | New Code | 84% | >= 80% | Passed |
| New code duplication | New Code | 2.1% | <= 3% | Passed |
| Critical vulnerabilities | New Code | 0 | = 0 | Passed |
| Overall open vulnerabilities | Overall | 2 | Monitor | Informational |

The Overall condition in the table may not belong to a specific gate; it is shown to provide context. Reports need to clearly distinguish gate conditions from informational metrics.

Passed on one commit does not automatically apply to the next commit. If code, target branch, baseline, or policy changes, determine whether re-analysis is required per repository rules.

## 14. Annotating Events That Affect Trend Interpretation

A trend chart should include annotations or notes when the following occur:

- Baseline is updated.
- Quality Profile or rule parameters change.
- Scanner or plugins are upgraded.
- Quality Gate thresholds change.
- Exclusions or inclusions change.
- Modules are added, removed, or split.
- Dependencies or language versions are upgraded.
- Test/coverage report generation processes change.
- Findings are deduplicated or workflow statuses are adjusted.

These milestones help separate code-driven improvements from measurement changes. When possible, run a comparison on the same commit with old and new configurations to understand the effect of policy or tool versions.

## 15. Example: Analyzing a Dashboard with Mixed Numbers

Suppose a quarterly report shows:

- Overall coverage rose from 78% to 83%.
- New Code coverage dropped from 88% to 76%.
- Overall duplication dropped from 6% to 5.2%.
- New Code duplication rose from 2.5% to 4.1%.
- Open vulnerabilities dropped from 12 to 8.
- Main's Quality Gate remains Passed.

Do not immediately conclude that quality improved across the board. Read by scope:

1. Overall coverage rising may be due to tests added for legacy code, while new code this quarter lacked tests.
2. Overall duplication dropping may be due to legacy refactoring or denominator growth; rising New Code duplication shows recent changes are introducing duplicates.
3. Decreasing open vulnerabilities is positive, yet you must inspect severity, accepted risks, and newly introduced findings.
4. Main gate Passed may only evaluate New Code under current conditions; it does not mean the entire backlog is resolved.
5. If baseline or exclusions changed during the quarter, re-check the comparability of measurement points.

Actions might include tightening coverage and duplication checks in PRs, targeting modules with high new duplication for review, and continuing to remediate vulnerabilities by severity and exposure.

## 16. Process for Creating and Reviewing Quality Reports

An applicable workflow:

1. **Define the question:** does the report serve PR review, branch tracking, release, or quality governance?
2. **Choose scope:** PR, New Code, branch, module, or overall.
3. **Identify snapshot:** repository, commit SHA, target SHA, and timestamp.
4. **Select metrics:** use clear definitions aligned with goals.
5. **Confirm baseline:** previous version, specific analysis, number of days, or reference branch.
6. **Verify configuration:** scanner, profile, gate, exclusions, and input reports.
7. **Check freshness/completeness:** do not treat pending, partial, or stale data as current results.
8. **Aggregate:** compute numerators/denominators and aggregation rules properly.
9. **Present trends:** annotate policy or scope change events.
10. **Drill down:** allow opening from charts to modules, findings, and commits.
11. **Make decisions:** tie conclusions to evidence and data limitations.
12. **Preserve history:** retain metadata and snapshots for future traceability.

## 17. Common Mistakes When Reading Reports

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating a snapshot as a trend | Cannot tell whether quality is improving or degrading | Compare multiple snapshots on the same basis |
| Omitting commit SHA | Confusing an old report with the current state | Tie snapshots to specific commits |
| Comparing PR with Overall | Wrong conclusions because scopes differ | Specify PR, New Code, Branch, or Overall |
| Comparing trends after baseline change without annotation | Creates artificial trends | Annotate baseline changes or start a new series |
| Taking unweighted averages of percentages | Wrong aggregation when denominators differ | Sum numerators/denominators per metric definition |
| Treating No data as 0 | Misreading coverage or finding status | Display data status separately |
| Using the latest snapshot by timestamp | May pick an old or stale run | Check SHA, completeness, and policy version |
| Looking only at total finding count | Ignores severity and finding age | Break down by type, severity, status, and age |
| Treating Gate Passed as an entirely clean project | Ignores backlog outside gate scope | Show gate scope alongside overall findings |
| Not recording scanner/profile version | Cannot explain tool-driven shifts | Store configuration and versions with the snapshot |

## 18. Quality Report Review Checklist

- [ ] Report distinguishes snapshot, trend, and scope.
- [ ] Snapshot includes repository, branch/PR, commit SHA, and analysis timestamp.
- [ ] Scanner, Quality Profile, Quality Gate, and baseline are recorded.
- [ ] Scope is clearly stated as PR, New Code, Branch, Module, or Overall.
- [ ] Each metric's definition and unit are explained.
- [ ] Coverage and duplication include sufficient denominator or scope for interpretation.
- [ ] Percentages are not averaged when weighted aggregation is required.
- [ ] Findings are broken down by type, severity, status, and age.
- [ ] Trends annotate changes in baseline, rules, scanner, and exclusions.
- [ ] Data freshness and completeness are displayed.
- [ ] Pending, Partial, Failed, Stale, and No data are not shown as 0.
- [ ] Quality Gate results are tied to the right commit and policy.
- [ ] Dashboards support drill-down to findings, modules, and evidence.
- [ ] Conclusions state data limitations and do not overstate metric meaning.

## Conclusion

Quality reports must distinguish current status, trends, and data scope. A snapshot shows the result at a commit; a trend shows how metrics change across multiple analyses; scope defines which code and findings are included in the measurement. All three elements must be presented alongside metadata on commit, baseline, scanner, profile, gate, and update timestamp.

By keeping metric definitions, denominators, and scopes consistent, teams can compare trends reliably, pinpoint areas needing improvement, and evaluate Quality Gates accurately. Good reports also expose missing or stale data, allow drilling down to evidence, and explain the limits of every number. As a result, review, merge, release, and debt-remediation decisions rest on a single, traceable picture.
